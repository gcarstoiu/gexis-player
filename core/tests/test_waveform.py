# SPDX-License-Identifier: GPL-3.0-or-later
"""ADR-0201: the song's waveform, from what Lyrion says of a track to what
the screens are told. No Lyrion, no mpv: both are stood in for."""
import array
import asyncio
import json
import math
import sys
from dataclasses import replace

import pytest

from gexis_core import waveform as w
from gexis_core.model import Queue, TrackMetadata
from gexis_core.state import StateStore
from gexis_core.adapters.lms import LmsAdapter

FLAT = [100] * w.POINTS


def said(url="file:///music/a%20song.flac", **more):
    fields = {"id": 7, "url": url, "modificationTime": "1", "filesize": 10, "duration": 240, **more}
    return {"songinfo_loop": [{k: v} for k, v in fields.items()]}


def pcm(seconds, level):
    """A tone of `level(t)`, 0 to 1, as mpv would write it."""
    return array.array("h", (int(32000 * level(i / w.RATE) * (1 if i % 2 else -1))
                             for i in range(int(seconds * w.RATE)))).tobytes()


# ---- what Lyrion says ----------------------------------------------------------

def test_a_library_file_is_a_song_and_a_stream_is_not():
    song = w.song_of(said())
    assert song.duration == 240 and song.start is None and song.end is None
    assert "music" not in song.key and len(song.key) == 32
    assert w.song_of(said("https://example.invalid/a.mp3")) is None
    assert w.song_of(said("qobuz://1.flac")) is None
    assert w.song_of({}) is None
    assert w.song_of({"songinfo_loop": [{"id": 1}, "x"]}) is None


def test_a_changed_file_is_another_song():
    assert w.song_of(said()).key == w.song_of(said()).key
    keys = {w.song_of(said(**c)).key for c in ({}, {"modificationTime": "2"}, {"filesize": 11})}
    assert len(keys | {w.song_of(said("file:///music/b.flac")).key}) == 4


def test_a_cue_sheets_track_has_its_place_in_the_file():
    song = w.song_of(said("file:///music/album.flac#231.4-452"))
    assert (song.start, song.end) == (231.4, 452)
    assert "--start=231.400" in w.command("u", song) and "--end=452.000" in w.command("u", song)
    last = w.song_of(said("file:///music/album.flac#452-"))
    assert (last.start, last.end) == (452, None)
    assert w.song_of(said("file:///music/album.flac#452-231")) is None
    assert w.song_of(said("file:///music/album.flac#--script=x")) is None


def test_the_address_comes_after_every_option():
    argv = w.command("http://lyrion.invalid/music/7/download", w.Song("k"))
    assert argv[:4] == ["nice", "-n", "19", "mpv"]
    assert argv[-2:] == ["--", "http://lyrion.invalid/music/7/download"]


# ---- the values ----------------------------------------------------------------

def test_the_values_follow_the_songs_loudness_whatever_the_pieces():
    data = pcm(20, lambda t: 0.2 if t < 10 else 0.4)
    whole, pieces = w.Loudness(), w.Loudness()
    whole.feed(data)
    for at in range(0, len(data), 1001):
        pieces.feed(data[at:at + 1001])
    values = whole.values()
    assert values == pieces.values()
    assert len(values) == w.POINTS and max(values) == 100
    assert values[10] == 50 and values[-10] == 100
    assert whole.seconds == pytest.approx(20, abs=0.01)


def test_a_short_song_and_silence_still_give_every_value():
    short, silent = w.Loudness(), w.Loudness()
    short.feed(pcm(1, lambda t: 0.5))
    silent.feed(bytes(w.RATE * 4))
    assert len(short.values()) == w.POINTS
    assert silent.values() == [0] * w.POINTS
    assert w.Loudness().values() == []


# ---- decoding ------------------------------------------------------------------

class Process:
    def __init__(self, code=0):
        self._code, self.returncode, self.killed = code, None, False
        self._over = asyncio.Event()

    def kill(self):
        self.killed = True
        self._code = -9

    async def wait(self):
        self.returncode = self._code
        return self._code


class Transport:
    closed = False

    def close(self):
        self.closed = True


def stand_in(data, code=0, ends=True):
    made = {}

    async def start(argv):
        reader = asyncio.StreamReader()
        reader.feed_data(data)
        if ends:
            reader.feed_eof()
        made.update(argv=argv, process=Process(code), transport=Transport())
        return made["process"], reader, made["transport"]
    return start, made


async def test_a_song_decoded_whole_gives_its_values():
    start, made = stand_in(pcm(12, lambda t: 0.5))
    values = await w.decode("u", w.Song("k", duration=12), start=start)
    assert len(values) == w.POINTS and min(values) == 100
    assert made["transport"].closed and not made["process"].killed


@pytest.mark.parametrize("data,code", [(b"", 2), (b"", 0), (pcm(12, lambda t: 0.5), 4), (pcm(6, lambda t: 0.5), 0)],
                         ids=["not played", "nothing", "ended badly", "cut short"])
async def test_a_song_not_read_whole_gives_none(data, code):
    start, made = stand_in(data, code)
    with pytest.raises(w.Unreadable):
        await w.decode("u", w.Song("k", duration=12), start=start)
    assert made["transport"].closed


async def test_a_cue_sheets_track_is_measured_against_its_own_length():
    start, _ = stand_in(pcm(12, lambda t: 0.5))
    assert await w.decode("u", w.Song("k", start=100, end=112, duration=600), start=start)


async def test_mpv_is_stopped_when_it_hangs_and_when_nobody_waits(monkeypatch):
    monkeypatch.setattr(w, "TIMEOUT_S", 0.05)
    start, made = stand_in(b"", ends=False)
    with pytest.raises(w.Unreadable):
        await w.decode("u", w.Song("k"), start=start)
    assert made["process"].killed

    monkeypatch.setattr(w, "TIMEOUT_S", 60)
    task = asyncio.ensure_future(w.decode("u", w.Song("k"), start=start))
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert made["process"].killed and made["transport"].closed


async def test_a_real_process_writes_through_the_pipe_by_name(monkeypatch):
    """mpv opens `/dev/stdout` by name; a program that does the same."""
    script = "f = open('/dev/stdout', 'wb'); f.write(b'\\x10\\x20' * 200000)"
    monkeypatch.setattr(w, "command", lambda url, song: [sys.executable, "-c", script])
    values = await w.decode("u", w.Song("k", duration=200000 / w.RATE))
    assert values == FLAT


async def test_without_mpv_there_is_no_waveform(monkeypatch):
    monkeypatch.setattr(w, "command", lambda url, song: ["/nonexistent/mpv"])
    with pytest.raises(w.Unreadable):
        await w.decode("u", w.Song("k"))


async def test_as_root_mpv_is_radios_account_and_so_is_its_pipe(monkeypatch):
    seen = {}
    monkeypatch.setattr(w, "_account", lambda: (990, 991))
    monkeypatch.setattr(w.os, "fchown", lambda fd, uid, gid: seen.update(pipe=(uid, gid)))

    async def refuse(*argv, **how):
        seen.update(how)
        raise PermissionError("not root here")
    monkeypatch.setattr(w.asyncio, "create_subprocess_exec", refuse)
    with pytest.raises(w.Unreadable):
        await w.decode("u", w.Song("k"))
    assert seen["pipe"] == (990, 991)
    assert (seen["user"], seen["group"], seen["extra_groups"]) == (990, 991, [])


# ---- what is kept --------------------------------------------------------------

def test_what_is_kept_outlives_the_core_and_is_bounded(tmp_path):
    now = [1000.0]
    path = tmp_path / "waveforms.db"
    store = w.Store(path, keep=2, clock=lambda: now[0])
    for key in ("a", "b"):
        store.put(key, FLAT)
        now[0] += 10
    now[0] += w.USED_AGAIN_S
    assert store.get("a") == FLAT       # used last now
    store.put("c", [0] * w.POINTS)
    again = w.Store(path, keep=2, clock=lambda: now[0])
    assert again.get("a") == FLAT and again.get("b") is None and again.get("c") == [0] * w.POINTS


def test_a_broken_file_costs_what_was_kept_only(tmp_path):
    path = tmp_path / "waveforms.db"
    path.write_bytes(b"not a database" * 100)
    store = w.Store(path)
    store.put("a", FLAT)
    assert store.get("a") == FLAT


# ---- following playback --------------------------------------------------------

class Rig:
    """A store with Lyrion's playback, and the worker on it."""

    def __init__(self, store=None, look="Solid shape"):
        self.state = StateStore({"lms": LmsAdapter.capabilities, "spotify": LmsAdapter.capabilities})
        self.track, self.look = None, look
        self.asked, self.decoded, self.stopped, self.holds = [], [], [], {}
        self.answers = {}
        self.waveforms = w.Waveforms(
            rpc=self.rpc, base_url=lambda: "http://lyrion.invalid:9000", current=lambda: self.track,
            publish=lambda m, key: self.state.set_waveform("lms", m, key),
            enabled=lambda: self.look != "Plain bar",
            store=store or w.Store(":memory:"), decode=self.decode, sleep=lambda _s: asyncio.sleep(0))
        self.state.subscribe(lambda _s: self.waveforms.follow(self.state.own()))

    async def rpc(self, command):
        track = command[3].removeprefix("track_id:")
        self.asked.append(track)
        answer = self.answers.get(track, said(f"file:///m/{track}.flac"))
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def decode(self, url, song):
        track = url.split("/")[-2]
        assert url == f"http://lyrion.invalid:9000/music/{track}/download"
        self.decoded.append(track)
        hold = self.holds.get(track)
        if isinstance(hold, Exception):
            raise hold
        if hold is not None:
            try:
                await hold.wait()
            except asyncio.CancelledError:
                self.stopped.append(track)
                raise
        return FLAT

    def play(self, *ids, title=None):
        """The first plays, the rest follow in the queue."""
        self.track = ids[0]
        self.state.set_active("lms")
        self.state.set_metadata("lms", TrackMetadata(title=title or f"Song {ids[0]}", source_type="lms"))
        self.state.set_queue("lms", Queue(items=tuple(TrackMetadata(track_id=str(i)) for i in ids), index=0))

    @property
    def key(self):
        return (self.state.state.waveform or {}).get("key")


async def rest(times=60):
    for _ in range(times):
        await asyncio.sleep(0)


@pytest.fixture
async def rig():
    made = Rig()
    task = asyncio.ensure_future(made.waveforms.run())
    yield made
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_the_playing_song_then_the_next_and_the_next_is_there_when_it_starts(rig):
    rig.play(1, 2, 3)
    await rest()
    assert rig.decoded == ["1", "2"]
    assert rig.waveforms.values(rig.key) == FLAT
    first = rig.key
    rig.play(2, 3)
    assert rig.key is None, "never the last song's"
    await asyncio.sleep(0)
    assert rig.key not in (None, first), "ready at once"
    await rest()
    assert rig.decoded == ["1", "2", "3"]


async def test_a_song_skipped_is_stopped_and_the_playing_one_comes_first(rig):
    rig.holds = {"1": asyncio.Event(), "3": asyncio.Event()}
    rig.play(1, 2)
    await rest()
    rig.play(2, 3)
    await rest()
    assert rig.stopped == ["1"] and rig.decoded == ["1", "2", "3"]
    rig.play(4, 3)
    await rest()
    assert rig.stopped == ["1", "3"], "the next song gives way to the playing one"
    assert rig.decoded[3:5] == ["4", "3"] and rig.key is not None


async def test_the_song_being_made_goes_on_when_it_becomes_the_one_playing(rig):
    rig.holds = {"2": asyncio.Event()}
    rig.play(1, 2)
    await rest()
    rig.play(2, 3)
    await rest()
    assert rig.key is None and rig.stopped == []
    rig.holds["2"].set()
    await rest()
    assert rig.key is not None and rig.decoded == ["1", "2", "3"]


async def test_a_title_that_comes_later_keeps_the_waveform(rig):
    rig.play(1)
    await rest()
    key = rig.key
    rig.state.set_metadata("lms", TrackMetadata(title="Its name", artist="Someone", source_type="lms"))
    await rest()
    assert rig.key == key and rig.decoded == ["1"]


async def test_other_sources_streams_and_nothing_have_none(rig):
    rig.play(1)
    await rest()
    rig.state.set_active("spotify")
    rig.state.set_metadata("spotify", TrackMetadata(title="Song 1", source_type="spotify"))
    await rest()
    assert rig.key is None
    rig.play(-94, title="A stream")
    await rest()
    assert rig.key is None
    rig.play(None, title="Nothing known")
    await rest()
    assert rig.asked == ["1"] and rig.key is None


async def test_a_song_that_fails_is_tried_twice_and_playback_never_hears_of_it(rig):
    rig.holds = {"1": w.Unreadable("damaged")}
    for _ in range(3):
        rig.play(1)
        await rest()
        assert rig.key is None
        rig.play(5)
        await rest()
        assert rig.key is not None
    assert rig.decoded.count("1") == w.TRIES


async def test_lyrion_not_answering_is_no_failure_of_the_song(rig):
    rig.answers["1"] = ConnectionError("away")
    rig.play(1)
    await rest()
    assert rig.key is None
    del rig.answers["1"]
    rig.play(5)
    await rest()
    rig.play(1)
    await rest()
    assert rig.key is not None


async def test_a_song_played_before_a_restart_is_not_read_again(tmp_path):
    path = tmp_path / "waveforms.db"
    for decoded in (["1"], []):
        rig = Rig(store=w.Store(path))
        task = asyncio.ensure_future(rig.waveforms.run())
        rig.play(1)
        await rest()
        assert rig.decoded == decoded and rig.key is not None
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_plain_bar_works_nothing_out_and_the_setting_acts_at_once(rig):
    rig.look = "Plain bar"
    rig.play(1, 2)
    await rest()
    assert rig.asked == [] and rig.key is None
    rig.look = "Separate bars"
    rig.waveforms.refresh(rig.state.own())
    await rest()
    key = rig.key
    assert key is not None
    rig.look = "Solid shape"
    rig.waveforms.refresh(rig.state.own())
    assert rig.key == key, "one look for the other loses nothing"
    rig.look = "Plain bar"
    rig.waveforms.refresh(rig.state.own())
    await rest()
    assert rig.key is None


# ---- the adapter, the state, the route -----------------------------------------

def test_the_adapter_names_a_library_track_and_no_stream():
    lms = LmsAdapter("lyrion.invalid", 9000, "player")
    lms._report_metadata({"playlist_loop": [{"id": 123, "title": "t"}]})
    assert lms.current_track_id == 123
    lms._report_metadata({"remote": 1, "playlist_loop": [{"id": -123, "title": "t"}]})
    assert lms.current_track_id is None


def test_the_state_has_the_key_only_for_its_own_track():
    store = StateStore({"lms": LmsAdapter.capabilities})
    song = TrackMetadata(title="a", artist="b", album="c", position=1.0)
    store.set_active("lms")
    store.set_metadata("lms", song)
    assert store.state.to_json()["waveform"] is None
    store.set_waveform("lms", song, "k")
    store.set_metadata("lms", replace(song, position=9.0))
    assert store.state.to_json()["waveform"] == {"key": "k"}
    store.set_metadata("lms", replace(song, title="d"))
    assert store.state.to_json()["waveform"] is None


def _leaders(state):
    from gexis_core.multiroom import mirror_of
    return mirror_of({"active": "lms", "capabilities": {"lms": {}}, "controls": {"available": []},
                      "metadata": {"title": "T"}, "sources": [], **state}, "http://leader.invalid:8090/")


class Leader:
    def __init__(self, answer):
        self.answer = answer

    async def leader_waveform(self):
        return self.answer


async def _get(server):
    from aiohttp.test_utils import TestClient, TestServer
    async with TestClient(TestServer(server.make_app())) as client:
        answer = await client.get("/waveform")
        return answer.status, await answer.json()


async def test_the_route_answers_with_the_playing_songs_values(rig):
    from gexis_core.wsserver import StateServer
    server = StateServer(rig.state, waveforms=rig.waveforms)
    assert (await _get(server))[0] == 404
    rig.play(1)
    await rest()
    assert await _get(server) == (200, {"key": rig.key, "values": FLAT})
    rig.state.set_active(None)
    assert (await _get(server))[0] == 404


async def test_a_member_has_its_leaders(rig):
    from gexis_core.wsserver import StateServer
    rig.state.set_mirror(_leaders({"waveform": {"key": "led"}}))
    assert rig.state.state.to_json()["waveform"] == {"key": "led"}
    await rest()
    assert rig.asked == [], "worked out by the leader alone"
    led = {"key": "led", "values": FLAT, "more": 1}
    server = StateServer(rig.state, waveforms=rig.waveforms, multiroom=Leader(led))
    assert await _get(server) == (200, {"key": "led", "values": FLAT})
    server = StateServer(rig.state, waveforms=rig.waveforms, multiroom=Leader(None))
    assert (await _get(server))[0] == 404


@pytest.mark.parametrize("sent", [{}, {"waveform": None}, {"waveform": "x"}, {"waveform": {"key": 3}}])
def test_a_leader_before_this_release_has_none(sent):
    store = StateStore({"lms": LmsAdapter.capabilities})
    store.set_mirror(_leaders(sent))
    assert store.state.to_json()["waveform"] is None


def test_another_players_answer_is_checked():
    assert w.valid({"key": "k", "values": FLAT})
    for body in (None, [], {}, {"key": 1, "values": FLAT}, {"key": "k", "values": FLAT[1:]},
                 {"key": "k", "values": FLAT[1:] + [101]}, {"key": "k", "values": FLAT[1:] + [True]},
                 {"key": "k", "values": FLAT[1:] + [math.nan]}):
        assert not w.valid(body), body


async def test_the_leaders_answer_is_fetched_from_its_address():
    from aiohttp import web
    from aiohttp.test_utils import TestServer
    from types import SimpleNamespace
    from gexis_core.multiroom import Multiroom

    body = {"key": "led", "values": FLAT}
    app = web.Application()

    async def waveform(_request):
        return web.json_response(body)
    app.router.add_get("/waveform", waveform)
    async with TestServer(app) as server:
        leader = SimpleNamespace(id="L")
        record = SimpleNamespace(leader="L", member=lambda _id: leader)
        member = SimpleNamespace(group=SimpleNamespace(record=record, me="M"),
                                 _address=lambda _m: ("127.0.0.1", server.port))
        assert await Multiroom.leader_waveform(member) == body
        body["values"] = []
        assert await Multiroom.leader_waveform(member) is None
        member.group.me = "L"
        assert await Multiroom.leader_waveform(member) is None
    member.group.me = "M"
    assert await Multiroom.leader_waveform(member) is None, "the leader is away"


def test_the_setting_is_one_row_with_the_waveform_as_it_comes():
    from gexis_core.settings_registry import load_registry
    display = next(g for g in load_registry() if g["label"] == "Display")
    row = next(r for r in display["rows"] if r.get("key") == "progress_bar")
    assert row["options"] == ["Solid shape", "Separate bars", "Plain bar"]
    assert row["default"] == "Solid shape"
    assert json.dumps(row).count("your") == 0
