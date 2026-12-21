"""ADR-0166 D1 as amended (Finding 139): snapserver reads one pipe per rate,
fed from the group's loopback while something plays into it."""
from __future__ import annotations

import asyncio
import json

import pytest

from gexis_core import outputs, snapcast

PLAYING_44 = """numid=3,iface=PCM,name='PCM Slave Active',device=1
  ; type=BOOLEAN,access=r-------,values=1
  : values=on
numid=4,iface=PCM,name='PCM Slave Format',device=1
  ; type=INTEGER,access=r-------,values=1,min=0,max=52,step=0
  : values=10
numid=5,iface=PCM,name='PCM Slave Rate',device=1
  ; type=INTEGER,access=r-------,values=1,min=8000,max=768000,step=0
  : values=44100
numid=6,iface=PCM,name='PCM Slave Channels',device=1
  ; type=INTEGER,access=r-------,values=1,min=1,max=1024,step=0
  : values=2
"""
IDLE = PLAYING_44.replace(": values=on", ": values=off")


def test_the_server_answers_this_player_only_and_has_a_pipe_per_rate(tmp_path):
    conf = snapcast.server_config(400, run_dir=tmp_path)
    assert "[http]\nenabled = false" in conf, "no web page, no HTTP control"
    # Control on loopback only, and on the address plugins are kept off
    # (the review of 1.16.1: it takes orders from whoever reaches it).
    assert f"bind_to_address = {outputs.CONTROL_HOST}\nport = 1705" in conf
    assert "port = 1704" in conf and "buffer = 400" in conf
    for rate in snapcast.RATES:
        assert f"pipe://{tmp_path}/{rate}?name=r{rate}&mode=create&sampleformat={rate}:32:2" in conf
    assert "initial_volume = 100" in conf, "D6: Snapcast's own volume never scales"


def test_the_buffer_is_a_second(tmp_path):
    # George, 2026-11-12: at 400 ms the bar, on Wi-Fi, came in seconds after
    # the leader at a start, and lost its connection at 88.2 kHz and above.
    assert snapcast.BUFFER_MS == 1000
    assert "buffer = 1000" in snapcast.server_config(run_dir=tmp_path)


def test_the_client_is_told_the_leader_its_id_and_only_a_format_its_card_needs():
    env = snapcast.client_env("192.0.2.7", "abc123", 0, None)
    assert "GEXIS_SNAP_HOST=192.0.2.7\n" in env and "GEXIS_SNAP_ID=abc123\n" in env
    assert "GEXIS_SNAP_OPTS=\n" in env
    assert "GEXIS_SNAP_OPTS=--sampleformat *:16:*" in snapcast.client_env("h", "i", 0, "*:16:*")


def test_a_card_without_32_bits_is_given_the_widest_it_takes(monkeypatch):
    formats = {"Headphones": frozenset({"S16_LE"}), "usb": frozenset({"S16_LE", "S24_LE"}),
               "dac": frozenset({"S16_LE", "S24_LE", "S32_LE"})}
    monkeypatch.setattr(outputs, "formats_of", lambda card: formats.get(card, frozenset()))
    assert snapcast.sample_format_for("Headphones", False) == "*:16:*"
    assert snapcast.sample_format_for("usb", False) == "*:24:*"
    assert snapcast.sample_format_for("dac", False) is None
    assert snapcast.sample_format_for("Headphones", True) is None, "the equaliser's chain takes 32"
    assert snapcast.sample_format_for("unknown", False) is None, "not asked: as it comes"


def test_a_rate_the_card_lacks_is_converted_to_its_highest_unless_the_chain_converts(monkeypatch):
    monkeypatch.setattr(outputs, "formats_of", lambda card: frozenset({"S16_LE", "S24_LE", "S32_LE"}))
    monkeypatch.setattr(outputs, "takes_rate", lambda card, rate: rate <= 192000)
    monkeypatch.setattr(outputs, "top_rate", lambda card: 192000)
    assert snapcast.sample_format_for("dac", False, 96000, any_rate=False) is None
    assert snapcast.sample_format_for("dac", False, 384000, any_rate=False) == "192000:*:*"
    assert snapcast.sample_format_for("dac", True, 384000, any_rate=True) is None, "the equaliser resamples"


class FakeControl:
    def __init__(self, groups):
        self.groups = groups
        self.calls = []

    async def call(self, method, params=None, timeout=3.0):
        self.calls.append((method, params))
        if method == "Server.GetStatus":
            return {"server": {"groups": self.groups}}
        if method == "Group.SetStream":
            for g in self.groups:
                if g["id"] == params["id"]:
                    g["stream_id"] = params["stream_id"]
        return {}


@pytest.fixture
def pipes(tmp_path, monkeypatch):
    monkeypatch.setattr(snapcast, "RUN_DIR", tmp_path)
    import os
    for rate in snapcast.RATES:
        os.mkfifo(tmp_path / str(rate))
    return tmp_path


async def test_a_stream_into_the_loopback_is_fed_to_its_rates_pipe_and_the_clients_moved_to_it(pipes, monkeypatch):
    import os
    reader = os.open(pipes / "44100", os.O_RDONLY | os.O_NONBLOCK)
    contents = {"text": PLAYING_44}
    started = []

    async def run(*args, timeout=20):
        return 0, contents["text"] if args[:1] == ("amixer",) else ""

    class Proc:
        returncode = None

        def terminate(self):
            self.returncode = 0

        async def wait(self):
            return 0

    async def spawn(*args, **kwargs):
        started.append(args)
        return Proc()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    control = FakeControl([{"id": "g1", "stream_id": "r48000", "clients": []}])
    snap = snapcast.Snapcast(run=run, control=control)
    await snap._look()
    assert snap.rate == 44100
    assert started and started[0][0] == "arecord" and "44100" in started[0]
    assert "Multiroom" in " ".join(started[0]) and "S32_LE" in started[0]
    assert control.groups[0]["stream_id"] == "r44100"
    # The stream ends: the capture is let go, so the next opens at its own rate.
    contents["text"] = IDLE
    await snap._look()
    assert snap.rate is None and snap._feeder is None
    os.close(reader)


class _Feeders:
    """`arecord`s started and ended, for the feeder tests."""

    def __init__(self, monkeypatch):
        self.started = []
        self.ended = 0
        feeders = self

        class Proc:
            returncode = None

            def terminate(self):
                self.returncode = 0
                feeders.ended += 1

            async def wait(self):
                return 0

        async def spawn(*args, **kwargs):
            self.started.append(args)
            return Proc()
        monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)


def _held_snapcast(pipes, contents, changes):
    async def run(*args, timeout=20):
        return 0, contents["text"] if args[:1] == ("amixer",) else ""
    playback = pipes / "hw_params"
    playback.write_text("closed\n")
    snap = snapcast.Snapcast(lambda: changes.append(1), run=run, control=FakeControl([]),
                             playback=playback)
    return snap, playback


async def _until(condition, seconds=1.0):
    for _ in range(int(seconds / 0.01)):
        if condition():
            return True
        await asyncio.sleep(0.01)
    return condition()


async def test_a_stop_that_keeps_its_setup_is_held_and_the_stream_goes_on_with_the_same_feeder(pipes, monkeypatch):
    """Finding 163: a seek or a skip stops the playback side with its setup
    kept; ending the feeder there made every client play the gap late."""
    import os
    reader = os.open(pipes / "44100", os.O_RDONLY | os.O_NONBLOCK)
    feeders = _Feeders(monkeypatch)
    contents, changes = {"text": PLAYING_44}, []
    snap, playback = _held_snapcast(pipes, contents, changes)
    await snap._look()
    assert snap.rate == 44100 and len(feeders.started) == 1
    playback.write_text("access: MMAP_INTERLEAVED\nformat: S32_LE\n")
    contents["text"] = IDLE
    await snap._look()
    await asyncio.sleep(0.1)
    assert snap.rate == 44100 and snap._feeding() and feeders.ended == 0
    # The stream runs again: the same feeder, no second arecord, the hold over.
    contents["text"] = PLAYING_44
    await snap._look()
    assert len(feeders.started) == 1 and feeders.ended == 0 and snap._hold is None
    os.close(reader)


@pytest.mark.parametrize("released", ["closed\n", "no setup\n"])
async def test_a_held_feeder_ends_once_the_stream_lets_its_setup_go(pipes, monkeypatch, released):
    """A held capture refuses any other rate, so the next stream could not
    open at its own: the feeder ends as soon as the setup is gone."""
    import os
    reader = os.open(pipes / "44100", os.O_RDONLY | os.O_NONBLOCK)
    feeders = _Feeders(monkeypatch)
    contents, changes = {"text": PLAYING_44}, []
    snap, playback = _held_snapcast(pipes, contents, changes)
    await snap._look()
    playback.write_text("access: MMAP_INTERLEAVED\n")
    contents["text"] = IDLE
    await snap._look()
    assert snap.rate == 44100
    before = len(changes)
    playback.write_text(released)
    assert await _until(lambda: snap.rate is None)
    assert feeders.ended == 1 and snap._feeder is None and snap._hold is None
    assert len(changes) == before + 1
    os.close(reader)


async def test_a_stop_without_its_setup_ends_the_feeder_at_once(pipes, monkeypatch):
    import os
    reader = os.open(pipes / "44100", os.O_RDONLY | os.O_NONBLOCK)
    feeders = _Feeders(monkeypatch)
    contents, changes = {"text": PLAYING_44}, []
    snap, playback = _held_snapcast(pipes, contents, changes)
    await snap._look()
    contents["text"] = IDLE
    await snap._look()
    assert snap.rate is None and feeders.ended == 1 and snap._hold is None
    os.close(reader)


async def test_a_stop_held_too_long_ends_the_feeder(pipes, monkeypatch):
    import os
    reader = os.open(pipes / "44100", os.O_RDONLY | os.O_NONBLOCK)
    monkeypatch.setattr(snapcast, "HOLD_S", 0.1)
    feeders = _Feeders(monkeypatch)
    contents, changes = {"text": PLAYING_44}, []
    snap, playback = _held_snapcast(pipes, contents, changes)
    await snap._look()
    playback.write_text("access: MMAP_INTERLEAVED\n")
    contents["text"] = IDLE
    await snap._look()
    assert snap.rate == 44100
    assert await _until(lambda: snap.rate is None)
    assert feeders.ended == 1
    os.close(reader)


async def test_the_server_going_down_ends_a_hold(pipes, monkeypatch):
    import os
    reader = os.open(pipes / "44100", os.O_RDONLY | os.O_NONBLOCK)
    feeders = _Feeders(monkeypatch)
    contents, changes = {"text": PLAYING_44}, []
    snap, playback = _held_snapcast(pipes, contents, changes)
    await snap._look()
    playback.write_text("access: MMAP_INTERLEAVED\n")
    contents["text"] = IDLE
    await snap._look()
    hold = snap._hold
    assert hold is not None
    await snap._stop_feeder()
    await asyncio.sleep(0)
    assert hold.cancelled() or hold.done()
    assert snap._hold is None and snap.rate is None and feeders.ended == 1
    os.close(reader)


async def test_the_servers_pipe_made_anew_is_fed_again(pipes, monkeypatch):
    """ADR-0199 B6: snapserver started again (a crash, `Restart=`) makes its
    folder and pipes anew; the feeder wrote on into the old pipe, the group
    silent. Seen when the server next answers: fed again at the same rate,
    the clients pointed at it. A pipe not there yet is waited for."""
    import os
    feeders = _Feeders(monkeypatch)
    contents, changes = {"text": PLAYING_44}, []
    snap, _ = _held_snapcast(pipes, contents, changes)
    snap._serving = True  # as serve(True) leaves it; its poll is what calls _clients
    await snap._look()
    assert snap.rate == 44100 and len(feeders.started) == 1
    held = os.open(pipes / "44100", os.O_RDWR)   # as arecord holds it
    (pipes / "44100").unlink()
    await snap._clients()
    assert len(feeders.started) == 1 and feeders.ended == 0, "not there yet: waited for"
    os.mkfifo(pipes / "44100")
    await snap._clients()
    assert len(feeders.started) == 2 and feeders.ended == 1
    assert snap.rate == 44100 and snap._feeding()
    await snap._clients()
    assert len(feeders.started) == 2, "once"
    os.close(held)


async def test_a_pipe_made_anew_is_not_fed_once_the_server_is_going_down(pipes, monkeypatch):
    """Review of ADR-0199 B6 (2026-12-17): a look from `_notice` can still
    be under way when serve(False) has stopped the feeder; it must not
    start one again."""
    import os
    feeders = _Feeders(monkeypatch)
    contents, changes = {"text": PLAYING_44}, []
    snap, _ = _held_snapcast(pipes, contents, changes)
    snap._serving = True
    await snap._look()
    held = os.open(pipes / "44100", os.O_RDWR)
    (pipes / "44100").unlink()
    os.mkfifo(pipes / "44100")
    snap._serving = False
    await snap._clients()
    assert len(feeders.started) == 1 and feeders.ended == 0
    os.close(held)


@pytest.mark.parametrize("what", ["link", "file", "link to a pipe"])
async def test_only_the_rates_own_pipe_is_fed(pipes, monkeypatch, tmp_path_factory, what):
    """ADR-0198 F19: the folder is the Snapcast account's, so a link or a
    file under a rate's name is refused rather than written into as root."""
    import os
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    victim = elsewhere / "cmdline.txt"
    victim.write_text("root=PARTUUID=abcd-02\n")
    os.mkfifo(elsewhere / "fifo")
    pipe = pipes / "44100"
    pipe.unlink()
    if what == "link":
        pipe.symlink_to(victim)
    elif what == "file":
        pipe.write_text("")
    else:
        pipe.symlink_to(elsewhere / "fifo")
    started = []

    async def spawn(*args, **kwargs):
        started.append(args)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    snap = snapcast.Snapcast(run=None, control=FakeControl([]))
    await snap._feed(44100)
    assert started == [] and snap.rate is None
    assert victim.read_text() == "root=PARTUUID=abcd-02\n"


async def test_a_stream_the_group_cannot_carry_is_not_fed(pipes):
    async def run(*args, timeout=20):
        return 0, PLAYING_44.replace(": values=44100", ": values=22050")
    snap = snapcast.Snapcast(run=run, control=FakeControl([]))
    await snap._look()
    assert snap.rate is None


async def test_a_client_is_restarted_only_when_what_it_plays_from_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(snapcast, "CLIENT_ENV", tmp_path / "snapclient.env")
    calls = []

    async def run(*args, timeout=20):
        calls.append(args)
        return 0, ""
    snap = snapcast.Snapcast(run=run, control=FakeControl([]))
    await snap.listen("192.0.2.7", "me")
    await snap.listen("192.0.2.7", "me")
    assert calls == [("systemctl", "restart", snapcast.CLIENT_UNIT)]
    await snap.listen(None)
    assert calls[-1] == ("systemctl", "stop", snapcast.CLIENT_UNIT) and not snap.listening


async def test_the_groups_card_is_made_again_when_only_the_equalisers_is_there(tmp_path):
    cards = tmp_path / "cards"
    cards.write_text(" 6 [Loopback       ]: Loopback - Loopback\n")
    calls = []

    async def run(*args, timeout=20):
        calls.append(args)
        if args == ("modprobe", "snd-aloop") and ("modprobe", "-r", "snd-aloop") in calls:
            cards.write_text(cards.read_text() + " 7 [Multiroom      ]: Loopback - Loopback\n")
        return 0, ""
    stopped = []

    async def before():
        stopped.append(True)
    snap = snapcast.Snapcast(run=run, control=FakeControl([]), cards=cards)
    assert await snap.ensure_card(before_reload=before)
    assert stopped and ("modprobe", "-r", "snd-aloop") in calls


async def test_the_control_connection_is_kept_and_passes_the_servers_notices_on():
    connections = []

    async def serve(reader, writer):
        connections.append(1)
        # A notice first, as the server sends one when a client connects.
        writer.write(b'{"jsonrpc":"2.0","method":"Client.OnConnect","params":{"id":"c1"}}\r\n')
        while line := await reader.readline():
            request = json.loads(line)
            writer.write((json.dumps({"id": request["id"], "jsonrpc": "2.0",
                                      "result": {"echo": request["method"]}}) + "\r\n").encode())
            await writer.drain()
    server = await asyncio.start_server(serve, outputs.CONTROL_HOST, 0)
    port = server.sockets[0].getsockname()[1]
    control = snapcast.Control(port=port)
    notices = []
    control.on_notice = lambda method, params: notices.append(method)
    assert await control.call("Server.GetStatus") == {"echo": "Server.GetStatus"}
    assert await control.call("Group.SetStream", {"id": "g"}) == {"echo": "Group.SetStream"}
    await asyncio.sleep(0.05)
    assert connections == [1], "one connection for every call"
    assert notices == ["Client.OnConnect"]
    await control.close()
    server.close()
    await server.wait_closed()


@pytest.mark.parametrize("args", [("192.0.2.1\nLD_PRELOAD=/x.so", "abc"), ("192.0.2.1", "abc\nX=1"),
                                  ("192.0.2.1", "abc", "*:16:*\nX=1"), ("a b", "abc")])
def test_the_client_s_environment_takes_no_line_of_anyone_else_s(args):
    """**The review of 1.16.1** (high): the leader's host was written as it
    came, and a line break in it was a variable of its own for systemd."""
    host, host_id, *fmt = args
    with pytest.raises(ValueError):
        snapcast.client_env(host, host_id, 0, fmt[0] if fmt else None)


def test_a_host_the_client_cannot_take_stops_it_rather_than_writing_it(tmp_path, monkeypatch):
    ran = []
    monkeypatch.setattr(snapcast, "CLIENT_ENV", tmp_path / "snapclient.env")

    async def run(*argv, **_):
        ran.append(argv)
        return 0, ""
    snap = snapcast.Snapcast(run=run)
    asyncio.run(snap.listen("192.0.2.1\nLD_PRELOAD=/x.so", "abc"))
    assert not (tmp_path / "snapclient.env").exists()
    assert not any("restart" in argv for argv in ran)
