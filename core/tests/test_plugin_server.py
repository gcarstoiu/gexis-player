# SPDX-License-Identifier: GPL-3.0-or-later
"""**The socket a plugin connects to** (ADR-0084).

Driven over a real Unix socket rather than by calling methods: the handshake
*is* the contract, and a test that skips it tests something else. Most of what
is here is refusals, because a plugin author cannot see this device's log and
the wire is the only place they can be told.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from gexis_core.plugin_server import CONTRACT, PluginGone, PluginServer
from gexis_core.plugins import Plugin


RENDERER = Plugin(id="plexamp", name="Plexamp", kind="renderer", unit="plexamp.service")
SERVICE = Plugin(id="beszel", name="Beszel agent", kind="service", unit="beszel.service")


class Harness:
    """A running server and a client socket, torn down together."""

    def __init__(self, tmp_path, **kwargs):
        self.path = tmp_path / "plugins.sock"
        self.events: list[tuple[str, str, dict]] = []
        self.connected: list[str] = []
        self.gone: list[str] = []
        self.server = PluginServer(
            kwargs.pop("plugins", [RENDERER, SERVICE]),
            path=self.path,
            on_event=lambda s, t, m: self.events.append((s.id, t, m)),
            on_connect=lambda s: self.connected.append(s.id),
            on_disconnect=lambda s: self.gone.append(s.id),
            **kwargs,
        )

    async def __aenter__(self):
        self._task = asyncio.ensure_future(self.server.run())
        for _ in range(100):
            if self.path.exists():
                break
            await asyncio.sleep(0.01)
        return self

    async def __aexit__(self, *exc):
        self._task.cancel()
        try:
            await self._task
        except (asyncio.CancelledError, Exception):
            pass

    async def connect(self):
        return await asyncio.open_unix_connection(str(self.path))


async def _say(writer, message):
    writer.write((json.dumps(message) + "\n").encode())
    await writer.drain()


async def _hear(reader):
    line = await asyncio.wait_for(reader.readline(), 3)
    return json.loads(line) if line else None


async def _hello(h, **overrides):
    reader, writer = await h.connect()
    await _say(writer, {"t": "hello", "contract": CONTRACT, "id": "plexamp",
                        "kind": "renderer", **overrides})
    return reader, writer, await _hear(reader)


# ---------------------------------------------------------------------------
# The handshake
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_good_hello_is_welcomed(tmp_path):
    async with Harness(tmp_path) as h:
        reader, writer, answer = await _hello(h)
        assert answer == {"t": "welcome", "contract": CONTRACT, "app_level": True, "start_held": True}
        assert h.connected == ["plexamp"]
        writer.close()


@pytest.mark.asyncio
async def test_a_service_needs_nothing_a_renderer_needs(tmp_path):
    """**The shape the Beszel agent has to fit.** If this cannot be said, the
    contract is a renderer API wearing a plugin's name."""
    async with Harness(tmp_path) as h:
        reader, writer = await h.connect()
        await _say(writer, {"t": "hello", "contract": CONTRACT, "id": "beszel"})
        assert (await _hear(reader))["t"] == "welcome"
        assert h.server.sessions["beszel"].kind == "service"
        writer.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("hello, because", [
    ({"t": "hello", "contract": 2, "id": "plexamp"}, "not served here"),
    ({"t": "hello", "id": "plexamp"}, "not served here"),
    ({"t": "hello", "contract": CONTRACT, "id": "example"}, "not installed"),
    ({"t": "acquire"}, "not 'hello'"),
    ({"t": "hello", "contract": CONTRACT, "id": "plexamp", "kind": "service"},
     "its manifest says"),
    # **ADR-0089: the manifest owns the unit name.** The release ladder
    # attributes a still-busy device to it, so a renderer that could name its
    # own at runtime could point process-level escalation at any unit here.
    ({"t": "hello", "contract": CONTRACT, "id": "plexamp", "unit": "sshd.service"},
     "the release ladder uses"),
])
async def test_what_is_refused_and_why(tmp_path, hello, because):
    """Refused **on the wire**, with a reason. The log is on a device the
    plugin's author cannot read."""
    async with Harness(tmp_path) as h:
        reader, writer = await h.connect()
        await _say(writer, hello)
        answer = await _hear(reader)
        assert answer["t"] == "refused"
        assert because in answer["reason"]
        assert h.connected == []
        writer.close()


@pytest.mark.asyncio
async def test_a_first_line_that_is_not_json_is_refused(tmp_path):
    async with Harness(tmp_path) as h:
        reader, writer = await h.connect()
        writer.write(b"hello there\n")
        await writer.drain()
        assert "not JSON" in (await _hear(reader))["reason"]
        writer.close()


@pytest.mark.asyncio
async def test_the_same_plugin_cannot_connect_twice(tmp_path):
    """Two connections claiming one id means one of them gets commands meant
    for the other."""
    async with Harness(tmp_path) as h:
        r1, w1, first = await _hello(h)
        assert first["t"] == "welcome"
        r2, w2, second = await _hello(h)
        assert second["t"] == "refused"
        assert "already connected" in second["reason"]
        w1.close(); w2.close()


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_events_reach_the_daemon(tmp_path):
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        await _say(writer, {"t": "acquire"})
        await _say(writer, {"t": "metadata", "metadata": {"title": "Song"}})
        for _ in range(100):
            if len(h.events) >= 2:
                break
            await asyncio.sleep(0.01)
        assert [(i, t) for i, t, _ in h.events] == [("plexamp", "acquire"), ("plexamp", "metadata")]
        assert h.events[1][2]["metadata"]["title"] == "Song"
        writer.close()


@pytest.mark.asyncio
async def test_a_cover_of_most_of_a_line_reaches_the_daemon(tmp_path):
    """ADR-0167 T9: the `artwork` event is one the server passes on - it
    dropped every kind it did not list - at the size a plugin may send."""
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        try:
            data = "A" * (900 * 1024)
            await _say(writer, {"t": "artwork", "type": "image/jpeg", "data": data})
            for _ in range(200):
                if h.events:
                    break
                await asyncio.sleep(0.01)
            assert [t for _, t, _ in h.events] == ["artwork"]
            assert len(h.events[0][2]["data"]) == len(data)
        finally:
            # A failed assertion must not leave the connection open: the
            # harness waits for it to close.
            writer.close()


@pytest.mark.asyncio
async def test_something_that_is_not_an_event_is_dropped_not_dispatched(tmp_path):
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        await _say(writer, {"t": "take_over_everything"})
        await _say(writer, {"t": "release"})
        for _ in range(100):
            if h.events:
                break
            await asyncio.sleep(0.01)
        assert [t for _, t, _ in h.events] == ["release"]
        writer.close()


@pytest.mark.asyncio
async def test_a_queue_longer_than_asyncios_default_line_is_delivered(tmp_path):
    """Code review, 2026-10-12: the server used StreamReader's default limit
    of 64 KiB, so a queue of a few hundred tracks with artwork URLs (about
    100 KB) made `readline` raise and cost the plugin its session - looping,
    because the plugin reconnects and sends its queue again. `MAX_LINE` is
    the documented limit, and was never reached."""
    queue = [{"title": f"Track {n}", "artwork": "https://example.invalid/" + "a" * 300}
             for n in range(300)]
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        try:
            await _say(writer, {"t": "queue", "queue": queue})
            for _ in range(100):
                if h.events:
                    break
                await asyncio.sleep(0.01)
            assert [t for _, t, _ in h.events] == ["queue"]
            assert len(h.events[0][2]["queue"]) == 300
            assert h.gone == []
        finally:
            writer.close()


@pytest.mark.asyncio
async def test_a_line_over_max_line_is_dropped_not_the_connection(tmp_path):
    """The contract's promise for a line too long to be a message: it is
    dropped, and the session carries on with the next one."""
    from gexis_core.plugin_server import MAX_LINE

    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        try:
            writer.write(b'{"t":"queue","queue":"' + b"x" * (MAX_LINE + 10) + b'"}\n')
            await _say(writer, {"t": "release"})
            for _ in range(200):
                if h.events:
                    break
                await asyncio.sleep(0.01)
            assert [t for _, t, _ in h.events] == ["release"]
            assert h.gone == []
        finally:
            writer.close()


@pytest.mark.asyncio
async def test_a_handler_that_raises_does_not_drop_the_connection(tmp_path):
    """One bad event must not cost a renderer its session."""
    async with Harness(tmp_path) as h:
        h.server._on_event = lambda *a: (_ for _ in ()).throw(RuntimeError("boom"))
        reader, writer, _ = await _hello(h)
        await _say(writer, {"t": "acquire"})
        await asyncio.sleep(0.05)
        assert "plexamp" in h.server.sessions
        writer.close()


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_command_gets_its_answer(tmp_path):
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        session = h.server.sessions["plexamp"]

        async def plugin():
            command = await _hear(reader)
            assert command["t"] == "release"
            await _say(writer, {"t": "ok", "id": command["id"], "result": True})

        answer, _ = await asyncio.gather(session.send("release"), plugin())
        assert answer is True
        writer.close()


@pytest.mark.asyncio
async def test_an_error_reaches_the_caller(tmp_path):
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        session = h.server.sessions["plexamp"]

        async def plugin():
            command = await _hear(reader)
            await _say(writer, {"t": "error", "id": command["id"], "message": "no can do"})

        with pytest.raises(PluginGone, match="no can do"):
            await asyncio.gather(session.send("release"), plugin())
        writer.close()


@pytest.mark.asyncio
async def test_disconnecting_fails_whatever_was_waiting(tmp_path):
    """The supervisor is on the other end of this. A command that hangs for
    ever is a takeover that never completes."""
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        session = h.server.sessions["plexamp"]
        pending = asyncio.ensure_future(session.send("release"))
        await asyncio.sleep(0.05)
        writer.close()
        with pytest.raises(PluginGone):
            await asyncio.wait_for(pending, 3)


@pytest.mark.asyncio
async def test_a_reply_to_nothing_is_ignored(tmp_path):
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        await _say(writer, {"t": "ok", "id": 999, "result": True})
        await _say(writer, {"t": "acquire"})
        for _ in range(100):
            if h.events:
                break
            await asyncio.sleep(0.01)
        assert [t for _, t, _ in h.events] == ["acquire"]
        writer.close()


@pytest.mark.asyncio
async def test_a_disconnect_is_announced(tmp_path):
    async with Harness(tmp_path) as h:
        reader, writer, _ = await _hello(h)
        writer.close()
        for _ in range(100):
            if h.gone:
                break
            await asyncio.sleep(0.01)
        assert h.gone == ["plexamp"]
        assert "plexamp" not in h.server.sessions


@pytest.mark.asyncio
async def test_the_socket_is_not_world_writable(tmp_path):
    """ADR-0084: the permission on the socket is the authorisation."""
    async with Harness(tmp_path) as h:
        assert h.path.stat().st_mode & 0o007 == 0


@pytest.mark.asyncio
async def test_a_unit_that_matches_the_manifest_is_fine(tmp_path):
    """Saying it is allowed; disagreeing is not. A plugin author who writes it
    twice should not be punished for agreeing with themselves."""
    async with Harness(tmp_path) as h:
        reader, writer = await h.connect()
        await _say(writer, {"t": "hello", "contract": CONTRACT, "id": "plexamp",
                            "unit": h.server._installed["plexamp"].unit})
        assert (await _hear(reader))["t"] == "welcome"
        writer.close()


@pytest.mark.asyncio
async def test_on_connect_can_refuse_the_connection(tmp_path):
    """**ADR-0089.** The daemon builds a renderer's adapter in `on_connect`,
    and a declaration it cannot act on has to cost the plugin its connection
    rather than its arbitration - a renderer registered with wrong capabilities
    would be offered on the panel, chosen, and then fail to do what it said.

    So it runs **before** `welcome`, and this module still knows nothing about
    adapters: it calls a callable and reports what came back.
    """
    async with Harness(tmp_path) as h:
        def refuse(session):
            raise ValueError("unknown controls: ['fly']")

        h.server._on_connect = refuse
        reader, writer = await h.connect()
        await _say(writer, {"t": "hello", "contract": CONTRACT, "id": "plexamp"})
        answer = await _hear(reader)
        assert answer["t"] == "refused"
        assert "unknown controls" in answer["reason"]
        # And it left nothing behind: a refused plugin is not connected.
        assert "plexamp" not in h.server.sessions
        writer.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [ConnectionResetError, ValueError])
async def test_a_plugin_lost_before_its_welcome_can_connect_again(tmp_path, failure):
    """Code review, 2026-10-12. A plugin that died between `hello` and
    `welcome` - the welcome's write failing, or its settings unreadable - was
    already in `sessions` and already registered by `on_connect`, but the
    cleanup only ran for a session `_greet` had returned. Every reconnect was
    then refused as "already connected" until the core restarted, and the
    panel kept offering a renderer whose process was gone."""
    fail = {"once": True}

    def settings_for(plugin_id):
        if fail.pop("once", False):
            raise failure("the plugin went away")
        return {}

    async with Harness(tmp_path, settings_for=settings_for) as h:
        reader, writer = await h.connect()
        try:
            await _say(writer, {"t": "hello", "contract": CONTRACT, "id": "plexamp"})
            assert await _hear(reader) is None
        finally:
            writer.close()
        assert h.connected == ["plexamp"]
        assert h.gone == ["plexamp"]
        assert "plexamp" not in h.server.sessions

        reader, writer, answer = await _hello(h)
        try:
            assert answer["t"] == "welcome"
        finally:
            writer.close()


def test_the_socket_names_a_group_that_is_not_root():
    """**ADR-0084 as amended 2026-09-25.** The daemon runs as root, so `0660`
    on its own authorised nobody else - and the first plugin written outside
    this repository, running as `pi` the way ADR-0087 says a plugin should, was
    refused by the kernel before it could say hello.

    The name is asserted rather than the mechanism: the image creates this
    group, the unit files put their users in it, and a rename here that did not
    reach those would lock every plugin out again with nothing to say why.
    """
    from gexis_core.plugin_server import GROUP

    assert GROUP == "gexis-plugins"


@pytest.mark.asyncio
async def test_a_missing_group_is_a_warning_not_a_failure(tmp_path, caplog, monkeypatch):
    """A device upgraded from an image that predates the group would otherwise
    lose its daemon over a socket only root was using anyway."""
    import shutil as shutil_module

    from gexis_core import plugin_server as module

    def no_such_group(path, group=None):
        raise LookupError("no such group")

    monkeypatch.setattr(module.shutil, "chown", no_such_group)
    async with Harness(tmp_path) as h:
        reader, writer = await h.connect()
        await _say(writer, {"t": "hello", "contract": CONTRACT, "id": "beszel"})
        assert (await _hear(reader))["t"] == "welcome"
        writer.close()
    assert "gexis-plugins" in caplog.text


@pytest.mark.asyncio
async def test_a_plugin_is_told_whether_the_output_is_fixed_and_when_it_changes(tmp_path):
    """ADR-0137: `output` at connection and on every change; a plugin that does
    not know it answers `error`, and nothing breaks."""
    fixed = {"on": True}
    async with Harness(tmp_path, output_fixed=lambda: fixed["on"]) as h:
        reader, writer, welcome = await _hello(h)
        assert welcome["t"] == "welcome"
        told = await _hear(reader)
        assert told["t"] == "output" and told["fixed"] is True
        await _say(writer, {"t": "error", "id": told["id"], "message": "unknown command"})
        h.server.tell_output(False)
        again = await _hear(reader)
        assert again["t"] == "output" and again["fixed"] is False
        await _say(writer, {"t": "ok", "id": again["id"], "result": True})
        await asyncio.sleep(0.05)
        assert "plexamp" in h.server.sessions
        writer.close()


# ---------------------------------------------------------------------------
# ADR-0199 C5: a connection is the plugin its unit runs
# ---------------------------------------------------------------------------

UPLOADED = Plugin(id="soloist", name="Soloist", kind="renderer",
                  unit="gexis-uploaded-renderer@soloist.service", uploaded=True)
UPLOADED_SERVICE = Plugin(id="beszel", name="Beszel agent", kind="service",
                          unit="gexis-uploaded-service@beszel.service", uploaded=True)
#: Shipped with the player: AirPlay's manifest names the receiver's unit,
#: and its adapter connects from a unit of its own beside it.
AIRPLAY = Plugin(id="airplay", name="AirPlay", kind="renderer", unit="gexis-shairport-sync.service")
ROON = Plugin(id="roon", name="Roon", kind="renderer", unit="gexis-roon.service")


@pytest.mark.asyncio
@pytest.mark.parametrize("unit, says, welcomed", [
    ("gexis-uploaded-renderer@soloist.service", "soloist", True),
    ("gexis-uploaded-service@beszel.service", "beszel", True),
    ("gexis-roon.service", "roon", True),
    ("gexis-airplay.service", "airplay", True),
    # Another uploaded plugin's unit, whatever it names.
    ("gexis-uploaded-service@beszel.service", "soloist", False),
    ("gexis-uploaded-service@other.service", "roon", False),
    ("gexis-uploaded-renderer@other.service", "airplay", False),
    # A unit that runs another plugin.
    ("gexis-roon.service", "airplay", False),
    ("gexis-shairport-sync.service", "roon", False),
    # An uploaded plugin only from its own unit.
    ("session-4.scope", "soloist", False),
    ("gexis-airplay.service", "beszel", False),
    # Its unit unknown: nothing.
    (None, "roon", False),
])
async def test_a_connection_is_the_plugin_its_unit_runs(tmp_path, unit, says, welcomed):
    async with Harness(tmp_path, plugins=[UPLOADED, UPLOADED_SERVICE, AIRPLAY, ROON],
                       peer_unit=lambda writer: unit) as h:
        reader, writer = await h.connect()
        await _say(writer, {"t": "hello", "contract": CONTRACT, "id": says})
        answer = await _hear(reader)
        assert (answer["t"] == "welcome") is welcomed, answer
        assert (says in h.server.sessions) is welcomed
        if not welcomed:
            assert answer["t"] == "refused" and answer["reason"] and h.connected == []
        writer.close()


@pytest.mark.parametrize("text, unit", [
    ("0::/system.slice/system-gexis\\x2duploaded\\x2drenderer.slice/gexis-uploaded-renderer@soloist.service\n",
     "gexis-uploaded-renderer@soloist.service"),
    ("0::/system.slice/gexis-roon.service\n", "gexis-roon.service"),
    # A unit's own sub-groups cannot rename it.
    ("0::/system.slice/gexis-roon.service/x/gexis-uploaded-renderer@soloist.service\n", "gexis-roon.service"),
    ("0::/user.slice/user-1000.slice/session-4.scope\n", "session-4.scope"),
    ("12:cpu,cpuacct:/elsewhere.service\n1:name=systemd:/system.slice/a.service\n0::/system.slice/b.service\n",
     "b.service"),
    ("1:name=systemd:/system.slice/a.service\n", "a.service"),
    ("0::/\n", None),
    ("0::/system.slice\n", None),
    ("", None),
])
def test_the_unit_is_read_from_the_process_cgroup(text, unit):
    from gexis_core.plugin_server import unit_from_cgroup
    assert unit_from_cgroup(text) == unit


@pytest.mark.asyncio
async def test_the_peer_is_read_from_the_socket_itself(tmp_path):
    """SO_PEERCRED: the process that connected, here this one."""
    import os
    from pathlib import Path
    from gexis_core.plugin_server import peer_pid, unit_from_cgroup, unit_of_peer
    seen = []
    path = tmp_path / "s.sock"
    server = await asyncio.start_unix_server(
        lambda r, w: seen.append((peer_pid(w.get_extra_info("socket")), unit_of_peer(w))), path=str(path))
    async with server:
        reader, writer = await asyncio.open_unix_connection(str(path))
        for _ in range(100):
            if seen:
                break
            await asyncio.sleep(0.01)
        writer.close()
    assert seen == [(os.getpid(), unit_from_cgroup(Path("/proc/self/cgroup").read_text()))]


def test_the_core_binds_each_connection_to_its_unit():
    """ADR-0199 C5: the daemon's own server reads the peer's unit."""
    import ast
    from test_main_wiring import _main_body
    calls = [n for n in ast.walk(ast.Module(body=_main_body(), type_ignores=[]))
             if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "PluginServer"]
    assert len(calls) == 1
    assert [ast.unparse(k.value) for k in calls[0].keywords if k.arg == "peer_unit"] == ["unit_of_peer"]


@pytest.mark.asyncio
async def test_the_daemons_reader_welcomes_its_unit_and_no_other(tmp_path):
    """The real reader through the server: a plugin whose manifest names the
    unit this test runs in is welcomed; an uploaded plugin is not."""
    from pathlib import Path
    from gexis_core.plugin_server import unit_from_cgroup, unit_of_peer
    mine = unit_from_cgroup(Path("/proc/self/cgroup").read_text())
    here = Plugin(id="here", name="Here", kind="service", unit=mine or "none.service")
    async with Harness(tmp_path, plugins=[here, UPLOADED], peer_unit=unit_of_peer) as h:
        answers = {}
        for plugin_id in ("here", "soloist"):
            reader, writer = await h.connect()
            await _say(writer, {"t": "hello", "contract": CONTRACT, "id": plugin_id})
            answers[plugin_id] = (await _hear(reader))["t"]
            writer.close()
    assert answers == {"here": "welcome" if mine else "refused", "soloist": "refused"}
