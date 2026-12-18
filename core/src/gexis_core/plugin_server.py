# SPDX-License-Identifier: GPL-3.0-or-later
"""**The socket a plugin connects to** (ADR-0084, `docs/PLUGIN-CONTRACT.md`).

A Unix socket at `/run/gexis/plugins.sock`, one JSON object per line. The core
listens and plugins connect: they come and go, and the core is the fixed
point.

**Transport only.** This module knows about lines, ids and the handshake, and
nothing about arbitration, adapters or the state store - the same division
`wsserver.py` keeps for the browser. What arrives is handed to `on_event`;
what the daemon wants said goes out through `send`.

**A plugin must already be installed.** Its id has to match a manifest
(ADR-0086), because a plugin the core cannot draw and has no settings rows for
is one the panel would be unable to show. Connecting is how a plugin says it
is *running*, not how it says it exists.

**And it is the plugin its unit runs** (ADR-0199 C5), read from the process
that connected, not from what its `hello` says.
"""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
import socket
import struct
from pathlib import Path

from gexis_core import uploads

logger = logging.getLogger("gexis_core.plugin_server")

DEFAULT_PATH = Path("/run/gexis/plugins.sock")


def unit_from_cgroup(text: str) -> str | None:
    """The systemd unit of a process, from its `/proc/<pid>/cgroup`: the
    first part of its path below the slices. Anything a unit makes below
    itself (a delegated subtree) cannot rename it."""
    path = legacy = None
    for line in text.splitlines():
        hierarchy, _, rest = line.partition(":")
        controllers, _, where = rest.partition(":")
        if hierarchy == "0" and not controllers:
            path = where
        elif controllers == "name=systemd":
            legacy = where
    for part in (path or legacy or "").strip("/").split("/"):
        if part and not part.endswith(".slice"):
            return part
    return None


def peer_pid(sock) -> int:
    """The process at the other end of a Unix socket, as it connected."""
    size = struct.calcsize("3i")
    pid, _, _ = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, size))
    return pid


def unit_of_peer(writer: asyncio.StreamWriter) -> str | None:
    """ADR-0199 C5: the unit the connecting process runs in, or None when
    that cannot be read."""
    try:
        pid = peer_pid(writer.get_extra_info("socket"))
        return unit_from_cgroup(Path(f"/proc/{pid}/cgroup").read_text())
    except (AttributeError, OSError, struct.error, ValueError):
        return None

#: The contract this core serves. A plugin states what it speaks and is
#: refused if that is not this - never downgraded silently, because ADR-0016's
#: own consequence is that plugins in other repositories will lag, and a quiet
#: partial service is worse than a clear refusal.
CONTRACT = 1

#: **The group that may connect** (ADR-0084 as amended). The daemon is root, so
#: `0660` on its own is root-only; a plugin runs as its own unprivileged account
#: and joins this group. Named for what it grants rather than for the project,
#: because that is what an administrator reading `ls -l` needs to know.
GROUP = "gexis-plugins"

#: A line longer than this is not a message, it is a mistake or an attack.
#: The largest thing a plugin legitimately sends is a queue, and LMS's ceiling
#: is a few hundred tracks.
#:
#: **It is the stream's own limit too** (code review, 2026-10-12). The server
#: used to take asyncio's default of 64 KiB, so `readline` raised on a
#: 100 KB queue and the session was dropped before this number was ever
#: compared - a plugin that reconnected and resent its queue looped.
MAX_LINE = 1 << 20

#: What a plugin may send unprompted. Anything else is logged and ignored;
#: nothing is sent back (the contract says so, ADR-0199 C9).
EVENTS = frozenset(
    {"acquire", "release", "available", "metadata", "queue", "volume", "row", "announce", "artwork",
     "software", "library"}
)

#: How long a command waits for its `ok` before the caller is told it failed.
#: Generous: a renderer's own API is on the other side of this.
REPLY_TIMEOUT_S = 10.0


class PluginGone(Exception):
    """The plugin disconnected, or never answered."""


class Session:
    """One connected plugin."""

    def __init__(self, plugin, declaration: dict, writer: asyncio.StreamWriter) -> None:
        self.plugin = plugin
        self.declaration = declaration
        self._writer = writer
        self._next_id = 0
        self._waiting: dict[int, asyncio.Future] = {}

    @property
    def id(self) -> str:
        return self.plugin.id

    @property
    def kind(self) -> str:
        return self.plugin.kind

    def _write(self, message: dict) -> None:
        self._writer.write((json.dumps(message, separators=(",", ":")) + "\n").encode())

    async def send(self, t: str, **fields):
        """A command, and its answer. Raises `PluginGone` if there is none."""
        self._next_id += 1
        ident = self._next_id
        waiter: asyncio.Future = asyncio.get_running_loop().create_future()
        self._waiting[ident] = waiter
        try:
            self._write({"t": t, "id": ident, **fields})
            await self._writer.drain()
            return await asyncio.wait_for(waiter, REPLY_TIMEOUT_S)
        except (ConnectionError, asyncio.TimeoutError) as exc:
            raise PluginGone(f"{self.id}: no answer to {t}") from exc
        finally:
            self._waiting.pop(ident, None)

    def _settle(self, message: dict) -> None:
        """An `ok` or `error` arriving for a command."""
        waiter = self._waiting.get(message.get("id"))
        if waiter is None or waiter.done():
            # A reply to something already timed out, or an id we never sent.
            # Dropped rather than raised: a late answer is not an error, and
            # an invented one is the plugin's bug to see in its own log.
            return
        if message["t"] == "ok":
            waiter.set_result(message.get("result", True))
        else:
            waiter.set_exception(PluginGone(message.get("message") or "refused"))

    def close(self) -> None:
        for waiter in self._waiting.values():
            if not waiter.done():
                waiter.set_exception(PluginGone(f"{self.id}: disconnected"))
        self._waiting.clear()
        self._writer.close()


class PluginServer:
    """Listens; hands every event to `on_event(session, type, message)`.

    `on_connect` and `on_disconnect` bracket a plugin's life, so the daemon
    can register and unregister whatever it wants to - an adapter, a row, a
    nothing.
    """

    def __init__(
        self,
        plugins,
        *,
        path: Path = DEFAULT_PATH,
        on_event=None,
        on_connect=None,
        on_disconnect=None,
        settings_for=None,
        output_fixed=None,
        peer_unit=None,
        contract: int = CONTRACT,
    ) -> None:
        self._installed = {p.id: p for p in plugins}
        #: ADR-0199 C5: `peer_unit(writer) -> unit or None` (the daemon's is
        #: `unit_of_peer`); None checks nothing, for tests of the rest.
        self._peer_unit = peer_unit
        named: dict[str, list[str]] = {}
        for p in self._installed.values():
            named.setdefault(p.unit, []).append(p.id)
        #: Each unit a single manifest names, and the plugin it runs.
        self._runs = {unit: ids[0] for unit, ids in named.items() if len(ids) == 1}
        self._path = path
        self._on_event = on_event
        self._on_connect = on_connect
        self._on_disconnect = on_disconnect
        #: `settings_for(plugin_id) -> dict`. **Handed over in `welcome`**,
        #: because a plugin's rows outlive its process: somebody can change
        #: one while it is stopped, and it has to come up on the answer rather
        #: than on its own default (ADR-0086).
        self._settings_for = settings_for
        #: **ADR-0137: whether the output is Fixed**, told to every plugin as
        #: it connects and whenever it changes (`tell_output`).
        self._output_fixed = output_fixed
        self._contract = contract
        self.sessions: dict[str, Session] = {}

    async def run(self) -> None:
        """Serve for the life of the process."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # A socket left by a daemon that died is not a reason to refuse to
        # start; nothing else may bind this path.
        self._path.unlink(missing_ok=True)
        server = await asyncio.start_unix_server(self._serve, path=str(self._path),
                                                 limit=MAX_LINE)
        # Nothing on the network can reach a filesystem socket, but anyone on
        # the device could: the permission is the authorisation (ADR-0084).
        self._path.chmod(0o660)
        self._give_the_group_access()
        logger.info("plugins: listening on %s (contract %d)", self._path, self._contract)
        async with server:
            await server.serve_forever()

    def _give_the_group_access(self) -> None:
        """**Who may connect** (ADR-0084 as amended 2026-09-25).

        `0660` alone means *root only*, because this daemon runs as root and so
        the socket is `root:root`. That was found by the first plugin written
        outside this repository: it ran as `pi`, as ADR-0087 says a plugin
        should, and got `Permission denied` - so the access model as built was
        "every plugin runs as root", which is the thing that record refused for
        Beszel.

        So the socket is group-owned by `GROUP`, and a plugin's unit runs as a
        user in it. The same shape `docker.sock` has, for the same reason: the
        permission is the authorisation and a group is how a permission names
        more than one account.

        **A missing group is a warning, not a failure.** A device upgraded from
        an image that predates the group would otherwise lose its daemon over a
        socket only root was using anyway.
        """
        try:
            shutil.chown(self._path, group=GROUP)
        except (LookupError, KeyError):
            logger.warning(
                "plugins: no %r group on this device - the socket stays root-only "
                "and any plugin not running as root will be refused by the "
                "kernel before it can say hello", GROUP,
            )
        except OSError as exc:
            logger.warning("plugins: could not give %r the socket: %s", GROUP, exc)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        session = None
        try:
            session = await self._greet(reader, writer)
            if session is None:
                return
            await self._welcome(session)
            # Sent once the listener runs: the answer is read there.
            if self._output_fixed is not None:
                asyncio.ensure_future(self._tell(session, bool(self._output_fixed())))
            await self._listen(session, reader)
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        except Exception as exc:  # noqa: BLE001 - one plugin cannot take the rest
            logger.warning("plugins: %s", exc)
        finally:
            if session is not None:
                self.sessions.pop(session.id, None)
                session.close()
                logger.info("plugins: %s disconnected", session.id)
                if self._on_disconnect is not None:
                    self._on_disconnect(session)
            else:
                writer.close()

    def tell_output(self, fixed: bool) -> None:
        """ADR-0137: Fixed put in force or taken out - every plugin is told."""
        for session in list(self.sessions.values()):
            asyncio.ensure_future(self._tell(session, fixed))

    @staticmethod
    async def _tell(session: Session, fixed: bool) -> None:
        """`output`, added within contract 1 (ADR-0137): a plugin that does not
        know it answers `error`, which is not a fault."""
        try:
            await session.send("output", fixed=fixed)
        except PluginGone as exc:
            logger.debug("plugins: %s did not take output (%s)", session.id, exc)

    async def _refuse(self, writer: asyncio.StreamWriter, reason: str) -> None:
        logger.warning("plugins: refused a connection - %s", reason)
        writer.write((json.dumps({"t": "refused", "reason": reason}) + "\n").encode())
        try:
            await writer.drain()
        except ConnectionError:
            pass
        writer.close()

    def _not_its_unit(self, plugin, unit: str | None) -> str | None:
        """ADR-0199 C5: why this connection is not `plugin`, or None.

        A unit that runs a plugin - an uploaded one's, or the one a manifest
        names - is that plugin and no other. An uploaded plugin connects only
        from its own unit. Any other unit may be a plugin the player ships:
        AirPlay's adapter runs beside the receiver its manifest names."""
        if unit is None:
            return f"{plugin.id}: the unit this connection comes from could not be read"
        runs = uploads.plugin_of_unit(unit) or self._runs.get(unit)
        if runs is not None:
            return None if runs == plugin.id else f"{unit} runs {runs}, not {plugin.id}"
        if plugin.uploaded or uploads.plugin_of_unit(plugin.unit):
            return f"{plugin.id} connects from {plugin.unit}, not {unit}"
        return None

    async def _greet(self, reader, writer) -> Session | None:
        """The handshake. Every refusal says why, on the wire and in the log."""
        # Read as it connects, while the process that did is surely there.
        unit = self._peer_unit(writer) if self._peer_unit is not None else None
        try:
            line = await asyncio.wait_for(reader.readline(), REPLY_TIMEOUT_S)
        except asyncio.TimeoutError:
            await self._refuse(writer, "said nothing")
            return None
        if not line:
            writer.close()
            return None
        try:
            hello = json.loads(line)
        except ValueError:
            await self._refuse(writer, "first line was not JSON")
            return None
        if hello.get("t") != "hello":
            await self._refuse(writer, f"first message was {hello.get('t')!r}, not 'hello'")
            return None
        if hello.get("contract") != self._contract:
            await self._refuse(
                writer, f"contract {hello.get('contract')!r} is not served here "
                        f"(this core speaks {self._contract})")
            return None
        plugin = self._installed.get(hello.get("id"))
        if plugin is None:
            await self._refuse(
                writer, f"{hello.get('id')!r} is not installed - a plugin needs a "
                        f"manifest before it can connect")
            return None
        if self._peer_unit is not None:
            mismatch = self._not_its_unit(plugin, unit)
            if mismatch:
                await self._refuse(writer, mismatch)
                return None
        if plugin.id in self.sessions:
            await self._refuse(writer, f"{plugin.id} is already connected")
            return None
        if hello.get("kind") and hello["kind"] != plugin.kind:
            await self._refuse(
                writer, f"{plugin.id} says it is a {hello['kind']!r} and its manifest "
                        f"says {plugin.kind!r}")
            return None
        if hello.get("unit") and hello["unit"] != plugin.unit:
            # **The manifest owns the unit name** (ADR-0089). The release
            # ladder attributes a still-busy device to it, so a renderer that
            # could name its own at runtime could point process-level
            # escalation at any unit on the device. Refused rather than
            # ignored, because a plugin that believes it named something is
            # a plugin whose author needs to hear otherwise.
            await self._refuse(
                writer, f"{plugin.id} says its unit is {hello['unit']!r} and its "
                        f"manifest says {plugin.unit!r} - the manifest is the one "
                        f"the release ladder uses")
            return None

        session = Session(plugin, hello, writer)
        self.sessions[plugin.id] = session
        if self._on_connect is not None:
            # **Before `welcome`, and allowed to refuse** (ADR-0089). The
            # daemon builds a renderer's adapter here, and a declaration it
            # cannot act on has to cost the plugin its connection rather than
            # its arbitration: a renderer registered with wrong capabilities
            # would be offered on the panel, chosen, and then fail to do what
            # it said. This module still knows nothing about adapters - it
            # calls a callable and reports what came back.
            try:
                self._on_connect(session)
            except Exception as exc:  # noqa: BLE001 - the reason goes on the wire
                self.sessions.pop(plugin.id, None)
                await self._refuse(writer, f"{plugin.id}: {exc}")
                return None
        return session

    async def _welcome(self, session: Session) -> None:
        """**Sent once `_serve` holds the session** (code review, 2026-10-12).

        It used to be the end of `_greet`, after `on_connect` had registered
        the plugin - so a plugin that died between its `hello` and this write
        made the drain raise before `_greet` returned, `_serve`'s cleanup saw
        no session, and the plugin stayed connected as far as the core knew:
        every reconnect refused as "already connected" until a restart.
        """
        # ADR-0193 C4: this core starts a renderer that declares `app_level` at
        # its app's level. ADR-0194 C5: it holds a renderer handed its level
        # itself, so a plugin that sees `start_held` holds nothing; one that
        # does not is on an older core and keeps its own holds.
        welcome = {"t": "welcome", "contract": self._contract, "app_level": True, "start_held": True}
        if self._settings_for is not None:
            welcome["settings"] = self._settings_for(session.id)
        session._write(welcome)
        await session._writer.drain()
        logger.info("plugins: %s connected (%s)", session.id, session.kind)

    @staticmethod
    async def _read_line(reader) -> bytes | None:
        """The next line - `b""` at the end - or None for one longer than
        `MAX_LINE`, which has been read past and thrown away.

        Not `readline`: that raises on an overlong line having discarded an
        unknown part of it, which leaves the rest of the line to be read as
        if it were the next message. `readuntil` leaves the buffer alone, so
        exactly the long line is skipped, up to and including its newline.
        """
        overlong = False
        while True:
            try:
                line = await reader.readuntil(b"\n")
            except asyncio.IncompleteReadError as exc:
                return None if overlong and exc.partial else exc.partial
            except asyncio.LimitOverrunError as exc:
                overlong = True
                await reader.readexactly(exc.consumed)
                continue
            return None if overlong else line

    async def _listen(self, session: Session, reader) -> None:
        while True:
            line = await self._read_line(reader)
            if line is None:
                logger.warning("plugins: %s sent more than %d bytes on one line, dropping",
                               session.id, MAX_LINE)
                continue
            if not line:
                return
            try:
                message = json.loads(line)
            except ValueError:
                logger.warning("plugins: %s sent a line that is not JSON", session.id)
                continue
            t = message.get("t")
            if t in ("ok", "error"):
                session._settle(message)
                continue
            if t not in EVENTS:
                logger.warning("plugins: %s sent %r, which is not an event", session.id, t)
                continue
            if self._on_event is not None:
                try:
                    self._on_event(session, t, message)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("plugins: handling %s from %s: %s", t, session.id, exc)
