"""Unit tests for the parts of LmsAdapter that don't need a network.

signal_stop went through a full revert-then-restore-then-revert,
2026-09-06 through 2026-09-11 - see adapters/lms.py's class-level comment
for the reasoning behind each. As of 2026-09-11 (second time) it always
sends SIGKILL regardless of the ladder rung that called it, relying on
systemd's own Restart=on-failure to bring squeezelite back - a same-day
attempt at an adapter-driven explicit restart (stop_unit/
restart_after_release) was reverted after live use reproduced the exact
residual risk that attempt's own docs had already named. release_ladder
has no override (the supervisor's default grace periods are used, made to
work by -C 1 on squeezelite.service, not by adapter-specific timing).
These tests guard the two independently - a future attempt to "simplify"
by reverting signal_stop again should fail loudly, not silently reproduce
a defect this project already paid for twice.

The CometD/JSON-RPC parts need a real LMS server and are covered by live
hardware sessions instead (see adapters/lms.py's own module docstring).
"""
from __future__ import annotations

import asyncio

import aiohttp
import pytest

from gexis_core.adapters.lms import METADATA_TAGS, QUEUE_CEILING, QUEUE_LIMIT, LmsAdapter
from gexis_core.model import TrackMetadata


async def _done(value):
    """A coroutine that just answers, for stubbing an awaited method."""
    return value


@pytest.mark.asyncio
async def test_signal_stop_always_sends_sigkill_regardless_of_force(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "gexis_core.adapters.lms.kill_unit",
        lambda unit, force: calls.append((unit, force)),
    )

    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")

    await adapter.signal_stop(force=False)  # the ladder's "SIGTERM" rung
    await adapter.signal_stop(force=True)  # the ladder's "SIGKILL" rung

    assert calls == [
        ("squeezelite.service", True),
        ("squeezelite.service", True),
    ]


def test_no_release_ladder_override():
    # -C 1 (squeezelite.service) makes the supervisor's default grace
    # periods work fine for LMS - no per-adapter timing override needed.
    # Escalation frequency and escalation signal are independent
    # decisions; this test is only about the former.
    assert LmsAdapter.release_ladder is None


@pytest.mark.asyncio
async def test_restart_after_release_is_the_inherited_noop():
    # Reverted 2026-09-11 (same day as introduced) - squeezelite's own
    # restart is systemd's job again (Restart=on-failure), not this
    # adapter's. Guards against silently reintroducing the override
    # without also reconsidering signal_stop's mechanism alongside it -
    # the two were designed and reverted as a pair, not independently.
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    assert await adapter.restart_after_release() is None


# --- ADR-0027: pause-then-power-off, and replaying what the user left ------


class FakeRpc:
    """Records the commands `release()`/`device_freed()` send, and answers
    the status queries they make. Stands in for the whole aiohttp session so
    these stay tier-1 tests with no network.

    `mode`/`position` are what the *next* status query reports, so a test can
    change them between `release()` and `device_freed()` to model what LMS
    did in between - restarting the track from zero, say. `timestamp` is
    the queue's `playlist_timestamp`; a test changes it to model a load or
    an edit, and sets it to None for an LMS that does not report one.
    `index` is `playlist_cur_index`, which LMS reports as a string; a test
    changes it to model a skip or a jump within the same queue."""

    def __init__(self, mode="play", position=60.0):
        self.mode = mode
        self.position = position
        self.timestamp = 1789663581.32885
        self.index = "2"
        self.power = 1
        self.commands = []

    async def __call__(self, session, player, command):
        self.commands.append(list(command))
        if command[0] == "status":
            result = {"mode": self.mode, "power": self.power, "time": self.position}
            if self.timestamp is not None:
                result["playlist_timestamp"] = self.timestamp
            if self.index is not None:
                result["playlist_cur_index"] = self.index
            return {"result": result}
        return {"result": {}}


def _adapter(monkeypatch, mode, position=60.0):
    rpc = FakeRpc(mode, position)
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    adapter._player_id = "aa:bb:cc:dd:ee:ff"
    return adapter, rpc


@pytest.mark.asyncio
async def test_release_pauses_before_powering_off(monkeypatch):
    """Order is the whole point (ADR-0027, Finding 018). Powering off a
    *playing* player makes LMS restore it as playing, which fires
    squeezelite's ALSA open 58ms later against a device the incoming
    renderer hasn't released - it fails and then waits out an untunable 5s
    retry tick. Pausing first means it is restored paused and makes no
    attempt at all."""
    adapter, rpc = _adapter(monkeypatch, mode="play")

    assert await adapter.release() is True

    assert rpc.commands == [["status", "-", 1], ["pause", 1], ["power", 0]]


@pytest.mark.asyncio
async def test_release_records_that_it_was_playing_and_device_freed_resumes(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play")
    await adapter.release()
    rpc.mode = "pause"  # LMS restored it paused, as powering on a paused player does
    rpc.commands.clear()

    await adapter.device_freed()

    # A status probe first - device_freed has to see what LMS actually did
    # before deciding what to put back - then the resume itself.
    assert ["play"] in rpc.commands


@pytest.mark.asyncio
async def test_always_play_brings_a_paused_player_back_playing(monkeypatch):
    """ADR-0022's `restore_transport`, wired 2026-09-25. ADR-0027's rule is
    the default; this is somebody choosing otherwise."""
    adapter, rpc = _adapter(monkeypatch, mode="pause")
    adapter.on_restore_transport(lambda: "Always play")
    await adapter.release()
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["play"] in rpc.commands


@pytest.mark.asyncio
async def test_always_pause_leaves_a_playing_player_paused(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play")
    adapter.on_restore_transport(lambda: "Always pause")
    await adapter.release()
    rpc.mode = "pause"
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["play"] not in rpc.commands


@pytest.mark.asyncio
async def test_a_setting_that_cannot_be_read_is_adr_0027s_rule(monkeypatch):
    """A row nobody has answered, or a reading that throws, must not change
    what the device does."""
    adapter, rpc = _adapter(monkeypatch, mode="play")

    def broken():
        raise RuntimeError("settings are not up yet")

    adapter.on_restore_transport(broken)
    await adapter.release()
    rpc.mode = "pause"
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["play"] in rpc.commands


@pytest.mark.asyncio
async def test_a_player_left_paused_comes_back_paused(monkeypatch):
    """George, 2026-09-12: the transport state on return is whatever the
    user left, never something we impose. A paused player gets no play."""
    adapter, rpc = _adapter(monkeypatch, mode="pause")
    await adapter.release()
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["play"] not in rpc.commands


@pytest.mark.asyncio
async def test_the_resume_fires_once_not_on_every_later_acquisition(monkeypatch):
    """Otherwise a user who activates the player themselves, long after an
    unrelated takeover, would have playback start under them."""
    adapter, rpc = _adapter(monkeypatch, mode="play")
    await adapter.release()
    await adapter.device_freed()
    rpc.commands.clear()

    await adapter.device_freed()

    assert rpc.commands == []


@pytest.mark.asyncio
async def test_device_freed_sends_nothing_without_a_preceding_release(monkeypatch):
    """Activating the player with no takeover involved - first boot, or the
    user turning it on after turning it off themselves. LMS restores its own
    transport state natively there; we must not add a play on top."""
    adapter, rpc = _adapter(monkeypatch, mode="play")

    await adapter.device_freed()

    assert rpc.commands == []


# --- ADR-0027: the position re-anchor -------------------------------------


@pytest.mark.asyncio
async def test_position_is_restored_when_lms_restarted_the_track(monkeypatch):
    """The press-play route. Pressing play on a deactivated player makes LMS
    power it on and restart from zero - its own documented auto-power-on,
    which happens before our acquisition even reaches us. Measured on
    hardware 2026-09-12: deactivated at 24.4s, back at 2.3s."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=60.0)
    await adapter.release()          # records playing at 60s
    rpc.position = 1.2               # LMS restarted the track
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["time", "60.00"] in rpc.commands


@pytest.mark.asyncio
async def test_no_seek_when_the_position_survived(monkeypatch):
    """The activate route, which restores the player at exactly the stored
    position. A seek makes LMS re-request the stream, so it is not worth
    spending when there is nothing to correct."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=60.0)
    await adapter.release()
    rpc.position = 60.1              # came back where it left off
    rpc.commands.clear()

    await adapter.device_freed()

    assert not any(c[0] == "time" for c in rpc.commands)


@pytest.mark.asyncio
async def test_position_restored_even_for_a_player_left_paused(monkeypatch):
    """LMS restarts from zero whichever transport state the player was in, so
    the correction cannot be conditional on the play/pause flag. The user
    pressed play, so it stays playing - only the position was wrong."""
    adapter, rpc = _adapter(monkeypatch, mode="pause", position=45.0)
    await adapter.release()          # records paused at 45s
    rpc.mode = "play"                # LMS auto-powered-on and started
    rpc.position = 0.8
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["time", "45.00"] in rpc.commands
    assert ["play"] not in rpc.commands  # it is already playing; don't impose


@pytest.mark.asyncio
async def test_the_seek_fires_once_not_on_every_later_acquisition(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play", position=60.0)
    await adapter.release()
    rpc.position = 1.0
    await adapter.device_freed()
    rpc.commands.clear()

    await adapter.device_freed()

    assert rpc.commands == []


# --- Finding 029 defect A: never put the old queue's state onto a new one --


@pytest.mark.asyncio
async def test_a_load_while_away_is_not_seeked_to_the_old_position(monkeypatch):
    """Measured 2026-09-17: a radio station released at 192.6s, then an album
    loaded from an LMS app while Spotify played. Loading powers LMS on and
    starts track 1 at zero - and the core seeked it to 192.6s. A load changes
    `playlist_timestamp`, so nothing is restored."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=192.6)
    await adapter.release()
    rpc.timestamp = 1789664147.20098  # a new load
    rpc.position = 0.0
    rpc.commands.clear()

    await adapter.device_freed()

    assert not any(c[0] == "time" for c in rpc.commands)
    assert ["play"] not in rpc.commands


@pytest.mark.asyncio
async def test_reloading_the_same_content_is_still_a_new_load(monkeypatch):
    """Loading the album that was already playing changes the timestamp too
    (measured). The user asked for it from the start, so no seek."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=80.0)
    await adapter.release()
    rpc.timestamp += 12.5
    rpc.position = 2.4
    rpc.commands.clear()

    await adapter.device_freed()

    assert not any(c[0] == "time" for c in rpc.commands)


@pytest.mark.asyncio
async def test_a_paused_player_given_new_content_gets_no_play(monkeypatch):
    """Released while playing, then the queue replaced but left stopped:
    playing it would start music the user did not ask for."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=30.0)
    await adapter.release()
    rpc.mode = "stop"
    rpc.timestamp += 40.0
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["play"] not in rpc.commands


@pytest.mark.asyncio
async def test_an_edit_while_away_loses_the_position(monkeypatch):
    """George's rule A, 2026-09-17: an add or a shuffle also changes the
    timestamp, and the position is then not restored. Accepted, because it
    can never seek into content the user just chose."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=60.0)
    await adapter.release()
    rpc.timestamp += 7.5  # cmd:add while another renderer held the device
    rpc.position = 1.2
    rpc.commands.clear()

    await adapter.device_freed()

    assert not any(c[0] == "time" for c in rpc.commands)


@pytest.mark.asyncio
async def test_a_skipped_restore_does_not_linger_for_a_later_acquisition(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play", position=60.0)
    await adapter.release()
    rpc.timestamp += 1.0
    await adapter.device_freed()
    rpc.timestamp -= 1.0  # even if the old value came back
    rpc.position = 1.0
    rpc.commands.clear()

    await adapter.device_freed()

    assert rpc.commands == []


@pytest.mark.asyncio
async def test_same_queue_still_resumes_after_a_takeover(monkeypatch):
    """The ADR-0027 behaviour that must survive: pause, skip and the power
    cycle leave the timestamp alone (measured), so returning to the same
    queue is still put back."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=60.0)
    await adapter.release()
    rpc.mode = "pause"
    rpc.position = 1.2
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["time", "60.00"] in rpc.commands
    assert ["play"] in rpc.commands


@pytest.mark.asyncio
async def test_an_lms_reporting_no_timestamp_behaves_as_before(monkeypatch):
    """Nothing to compare means nothing to learn from it; the ADR-0027
    restore stands rather than silently switching itself off."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=60.0)
    rpc.timestamp = None
    await adapter.release()
    rpc.position = 1.2
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["time", "60.00"] in rpc.commands


@pytest.mark.asyncio
async def test_another_track_of_the_same_queue_is_not_seeked_to_the_old_position(monkeypatch):
    """Code review, 2026-10-12: next, previous and a jump within the queue
    leave `playlist_timestamp` alone (Finding 029's addendum), so track 7
    picked in the Lyrion app while Spotify played was seeked to the 1:55
    track 3 had been released at. A track the user just picked is content
    just chosen (ADR-0027, rule A), so neither the position nor the play
    state is put back."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=115.0)
    await adapter.release()
    rpc.index = "6"
    rpc.mode = "pause"
    rpc.position = 0.4
    rpc.commands.clear()

    await adapter.device_freed()

    assert not any(c[0] == "time" for c in rpc.commands)
    assert ["play"] not in rpc.commands


@pytest.mark.asyncio
async def test_another_track_after_a_deactivation_is_not_seeked_either(monkeypatch):
    """The same, for the user's own power-off: the position noted then
    belongs to the track that was playing, not to the one picked since."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=72.0)
    await adapter._note_position_if_unset(session=None)
    rpc.index = "3"
    rpc.position = 0.4
    rpc.commands.clear()

    await adapter.device_freed()

    assert not any(c[0] == "time" for c in rpc.commands)


@pytest.mark.asyncio
async def test_an_lms_reporting_no_index_behaves_as_before(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play", position=60.0)
    rpc.index = None
    await adapter.release()
    rpc.position = 1.2
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["time", "60.00"] in rpc.commands


# --- the user's own deactivation, not a takeover ---------------------------


@pytest.mark.asyncio
async def test_position_noted_when_the_user_deactivates_the_player(monkeypatch):
    """George, 2026-09-12: "after a deactivation the player starts from 0".
    `release()` only runs for a takeover, so a user powering the player off
    themselves recorded nothing and there was nothing to seek back to.
    ADR-0027 makes deactivation an ordinary user action, so it has to be
    covered too."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=72.0)

    await adapter._note_position_if_unset(session=None)

    assert adapter._resume_position == 72.0
    # The transport state is deliberately untouched: LMS restores that
    # natively on power-on for a deactivation it owns.
    assert adapter._resume_playing is False


@pytest.mark.asyncio
async def test_a_takeover_recording_is_not_overwritten_by_the_power_off_echo(monkeypatch):
    """Our own release powers the player off, so the same edge fires ~0.5s
    later. `release()`'s value is the better one - read before the pause,
    and carrying the play/pause state a powered-off player no longer
    reports - so the echo must not clobber it."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=39.9)
    await adapter.release()
    assert adapter._resume_playing is True

    rpc.position = 0.0  # what a powered-off player might report
    await adapter._note_position_if_unset(session=None)

    assert adapter._resume_position == 39.9
    assert adapter._resume_playing is True


# --- Phase 3 criterion 1: metadata reporting -------------------------------


def _status_result(**overrides) -> dict:
    """A JSON-RPC "status" result shaped the way LMS actually nests it -
    per-song tags inside `playlist_loop[0]`, player-level fields (power,
    mode, time, duration, current_title, remote) at the top level. See
    `_report_metadata`'s own docstring for the sourcing."""
    song = {
        "title": "Song Title",
        "artist": "The Artist",
        "album": "The Album",
        "coverid": "abc123",
        "samplerate": 44100,
    }
    song.update(overrides.pop("song", {}))
    result = {
        "power": 1,
        "mode": "play",
        "time": 30.5,
        "duration": 200.0,
        "playlist_loop": [song],
    }
    result.update(overrides)
    return result


def test_report_metadata_maps_the_current_song():
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    received = []
    adapter.on_metadata_change(received.append)

    adapter._report_metadata(_status_result())

    assert received == [
        TrackMetadata(
            title="Song Title",
            artist="The Artist",
            album="The Album",
            artwork="http://127.0.0.1:9000/music/abc123/cover_500x500_o.jpg",
            # ADR-0070: the same cover at row size, for the 64px places.
            artwork_small="http://127.0.0.1:9000/music/abc123/cover_100x100_o.jpg",
            sample_rate=44100,
            position=30.5,
            duration=200.0,
            source_type="lms",
            transport="playing",
        )
    ]


def test_the_file_type_is_kept_for_the_visualiser_s_badge():
    """ADR-0195 C16: tag `o` is asked for, and its `type` carried."""
    assert "o" in METADATA_TAGS
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    received = []
    adapter.on_metadata_change(received.append)
    adapter._report_metadata(_status_result(song={"type": "flc"}))
    assert received[0].file_type == "flc"


def _radio(song, **top):
    """A stream's status result: only what LMS sends for one (no album,
    duration or samplerate unless a test adds them)."""
    adapter = LmsAdapter("192.0.2.188", 9000, "gexis")
    received = []
    adapter.on_metadata_change(received.append)
    result = {"power": 1, "mode": "play", "time": 6.6, "remote": 1, "playlist_loop": [song]}
    result.update(top)
    adapter._report_metadata(result)
    return received[0]


def test_a_station_shows_the_song_as_title_and_the_station_as_album():
    """Finding 029, measured 2026-09-17 on TuneIn "100% Deutsch": the core
    published the station as the title and dropped the song. ADR-0038 §8a,
    George's option A."""
    meta = _radio(
        {
            "title": "Hand in Hand",
            "artist": "Julian le Play",
            "coverid": "-94298681189064",
            "artwork_url": "/imageproxy/https%3A%2F%2Flastfm.freetls.fastly.net%2Fi%2Fu%2Fb97d5d1f.jpg/image.jpg",
            "remote": 1,
        },
        current_title="SCHLAGERPLANET RADIO Deutsch",
    )

    assert meta.title == "Hand in Hand"
    assert meta.artist == "Julian le Play"
    assert meta.album == "SCHLAGERPLANET RADIO Deutsch"
    assert meta.artwork == (
        "http://192.0.2.188:9000/imageproxy/"
        "https%3A%2F%2Flastfm.freetls.fastly.net%2Fi%2Fu%2Fb97d5d1f.jpg/image.jpg"
    )


def test_a_station_without_artwork_url_gets_no_artwork_not_the_placeholder():
    """The stream's coverid URL is LMS's grey radio tower (George saw it on the
    panel). None lets the panel show its own pending glyph."""
    meta = _radio({"title": "Hand in Hand", "artist": "Julian le Play", "coverid": "-1"},
                  current_title="SCHLAGERPLANET RADIO Deutsch")

    assert meta.artwork is None


def test_an_absolute_artwork_url_is_used_as_is():
    meta = _radio({"title": "T", "artwork_url": "https://cdn.example/logo.png"},
                  current_title="Station")

    assert meta.artwork == "https://cdn.example/logo.png"


def test_a_blank_current_title_keeps_the_song_fields():
    """Phase 6's KissFM case: `current_title` a single space, the names only
    in the song fields."""
    meta = _radio({"title": "#1 Hit Radio", "artist": "KissFM  Live!"}, current_title=" ")

    assert meta.title == "#1 Hit Radio"
    assert meta.artist == "KissFM  Live!"
    assert meta.album is None


def test_a_station_with_no_song_shows_the_station_as_title():
    meta = _radio({"title": "", "artist": None}, current_title="Talk Radio One")

    assert meta.title == "Talk Radio One"
    assert meta.album is None


def test_a_current_title_that_repeats_the_song_is_not_the_album():
    """2026-09-08: `current_title` was "Backstreet Boys - Anywhere for You"."""
    meta = _radio({"title": "Anywhere for You", "artist": "Backstreet Boys"},
                  current_title="Backstreet Boys - Anywhere for You")

    assert meta.title == "Anywhere for You"
    assert meta.album is None


def test_a_remote_track_with_a_real_album_keeps_it():
    """A Qobuz track through LMS is `remote` too, and has an album."""
    meta = _radio({"title": "Bad Guy", "artist": "Billie Eilish", "album": "WHEN WE ALL FALL ASLEEP"},
                  current_title="Bad Guy")

    assert meta.album == "WHEN WE ALL FALL ASLEEP"


def test_local_tracks_still_use_the_coverid():
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    received = []
    adapter.on_metadata_change(received.append)

    adapter._report_metadata(_status_result(song={"artwork_url": "/ignored.png"}))

    assert received[0].artwork == "http://127.0.0.1:9000/music/abc123/cover_500x500_o.jpg"


def test_report_metadata_blanks_artwork_without_a_coverid():
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    received = []
    adapter.on_metadata_change(received.append)

    adapter._report_metadata(_status_result(song={"coverid": None}))

    assert received[0].artwork is None


def test_report_metadata_is_a_noop_without_a_registered_callback():
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    adapter._report_metadata(_status_result())  # must not raise


def test_report_metadata_handles_an_empty_playlist_loop():
    """A status result before anything has ever loaded (fresh boot, nothing
    queued) - must blank the fields, not raise on a missing index."""
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    received = []
    adapter.on_metadata_change(received.append)

    adapter._report_metadata({"power": 0, "playlist_loop": []})

    assert received[0].title is None
    assert received[0].artwork is None


@pytest.mark.asyncio
async def test_deactivate_then_press_play_seeks_back(monkeypatch):
    """The exact sequence George reported: deactivate, then press play -
    LMS powers the player on and restarts from zero."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=72.0)
    await adapter._note_position_if_unset(session=None)  # user deactivated

    rpc.mode = "play"
    rpc.position = 1.1  # LMS auto-powered-on and restarted
    rpc.commands.clear()

    await adapter.device_freed()

    assert ["time", "72.00"] in rpc.commands


@pytest.mark.asyncio
async def test_deactivate_then_load_something_else_does_not_seek(monkeypatch):
    """The user's own deactivation records a position too; loading new content
    afterwards must not be seeked to it either."""
    adapter, rpc = _adapter(monkeypatch, mode="play", position=72.0)
    await adapter._note_position_if_unset(session=None)

    rpc.timestamp += 30.0
    rpc.position = 0.4
    rpc.commands.clear()

    await adapter.device_freed()

    assert not any(c[0] == "time" for c in rpc.commands)


# --- ADR-0037: transport commands -----------------------------------------


@pytest.mark.asyncio
async def test_pause_sends_pause_1(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play")

    assert await adapter.pause() is True

    assert rpc.commands == [["pause", 1]]


@pytest.mark.asyncio
async def test_play_resumes_a_paused_player_with_pause_0(monkeypatch):
    """`play` on some LMS versions restarts the track; `pause 0` resumes
    where it stopped (Finding 028)."""
    adapter, rpc = _adapter(monkeypatch, mode="pause")
    adapter._report_metadata({"mode": "pause", "time": 55.9})

    assert await adapter.play() is True

    assert rpc.commands == [["pause", 0]]


@pytest.mark.asyncio
async def test_play_starts_a_stopped_player_with_play(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="stop")
    adapter._report_metadata({"mode": "stop"})

    assert await adapter.play() is True

    assert rpc.commands == [["play"]]


@pytest.mark.asyncio
async def test_a_command_without_a_resolved_player_fails_rather_than_pretending(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play")
    adapter._player_id = None

    assert await adapter.pause() is False
    assert rpc.commands == []


@pytest.mark.asyncio
async def test_next_and_previous_use_the_buttons_lms_apps_use(monkeypatch):
    """Finding 028: `playlist index -1` always goes back a whole track;
    `jump_rew` restarts the track unless it is near its start."""
    adapter, rpc = _adapter(monkeypatch, mode="play")

    assert await adapter.next() is True
    assert await adapter.previous() is True

    assert rpc.commands == [["button", "jump_fwd"], ["button", "jump_rew"]]


@pytest.mark.parametrize(
    ("result", "unavailable"),
    [
        # a radio station: one live item - nothing to skip, shuffle or repeat
        ({"playlist_tracks": 1, "remote": 1}, {"next", "previous", "shuffle", "repeat"}),
        ({"playlist_tracks": "1", "remote": "1"}, {"next", "previous", "shuffle", "repeat"}),
        # one song: repeat-one loops it, so repeat stays
        ({"playlist_tracks": 1, "duration": 227.6}, {"next", "previous", "shuffle"}),
        # a playlist wraps, even with repeat off
        ({"playlist_tracks": 12, "duration": 227.6}, set()),
        # several stations: skipping and shuffling work, a live stream has no end
        ({"playlist_tracks": 3, "remote": 1}, {"repeat"}),
        # nothing reported: disable nothing
        ({}, set()),
    ],
)
def test_what_cannot_work_on_lms_right_now(result, unavailable):
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    received = []
    adapter.on_metadata_change(received.append)

    adapter._report_metadata({"mode": "play", "playlist_loop": [{"title": "x"}], **result})

    assert received[-1].unavailable == frozenset(unavailable)


@pytest.mark.parametrize(
    ("lms_shuffle", "lms_repeat", "shuffle", "repeat"),
    [
        (0, 0, False, "off"),
        (1, 2, True, "all"),
        ("2", "1", True, "one"),   # by album shows as on; 1 is one song in LMS
        (None, None, None, None),  # not reported
    ],
)
def test_shuffle_and_repeat_map_from_lms_numbers(lms_shuffle, lms_repeat, shuffle, repeat):
    """Finding 028: shuffle 0 off / 1 songs / 2 albums; repeat 0 off / 1 one
    song / 2 all - not the design's off/all/one order."""
    adapter = LmsAdapter("127.0.0.1", 9000, "gexis")
    received = []
    adapter.on_metadata_change(received.append)
    result = {"mode": "play"}
    if lms_shuffle is not None:
        result["playlist shuffle"] = lms_shuffle
    if lms_repeat is not None:
        result["playlist repeat"] = lms_repeat

    adapter._report_metadata(result)

    assert (received[-1].shuffle, received[-1].repeat) == (shuffle, repeat)


@pytest.mark.asyncio
async def test_shuffle_and_repeat_commands_use_lms_numbers(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play")

    await adapter.shuffle(True)
    await adapter.shuffle(False)
    for mode in ("off", "all", "one"):
        await adapter.repeat(mode)

    # ADR-0072: each toggle reads its own state back, so the fill does not
    # wait ~560 ms for LMS's push. The status reads are filtered out here.
    assert [c for c in rpc.commands if c[0] != "status"] == [
        ["playlist", "shuffle", 1],
        ["playlist", "shuffle", 0],
        ["playlist", "repeat", 0],
        ["playlist", "repeat", 2],
        ["playlist", "repeat", 1],
    ]


@pytest.mark.asyncio
async def test_a_toggle_reports_its_new_state_without_waiting(monkeypatch):
    """ADR-0072. The green fill is drawn from what the daemon reports, and
    LMS's push took 558-576 ms to say what shuffle now is - measured, with
    the daemon itself replying in 17-25 ms."""
    adapter, rpc = _adapter(monkeypatch, mode="play")
    seen = []
    adapter.on_metadata_change(seen.append)

    await adapter.shuffle(True)

    assert [c[0] for c in rpc.commands] == ["playlist", "status"]
    assert seen, "the toggle reported nothing"


@pytest.mark.asyncio
async def test_a_skip_does_not_read_back(monkeypatch):
    """A status read straight after a skip can catch LMS between tracks,
    and skips were not measured as late."""
    adapter, rpc = _adapter(monkeypatch, mode="play")

    await adapter.next()
    await adapter.pause()

    assert [c[0] for c in rpc.commands] == ["button", "pause"]


# --- ADR-0038 §1: the queue rail's contents --------------------------------


class QueueRpc(FakeRpc):
    """Answers the metadata query and the queue query differently, the way
    LMS does: `start="-"` is the current song, `start=0` the whole queue."""

    def __init__(self, timestamp=1.0, index=1, max_playlist="2500"):
        super().__init__()
        self.timestamp = timestamp
        self.index = index
        self.queue_reads = 0
        #: What the server says `maxPlaylistLength` is; `None` refuses to
        #: answer, as an older server would.
        self.max_playlist = max_playlist

    async def __call__(self, session, player, command):
        self.commands.append(list(command))
        if command[0] == "pref" and command[1] == "maxPlaylistLength":
            if self.max_playlist is None:
                raise aiohttp.ClientError("no such preference")
            return {"result": {"_p2": self.max_playlist}}
        if command[0] == "status" and command[1] == 0:
            self.queue_reads += 1
            return {
                "result": {
                    "playlist_cur_index": self.index,
                    "playlist_name": "Sunday",
                    "playlist_id": 900,
                    "playlist_modified": 0,
                    "playlist_loop": [
                        {"id": 71, "title": "Opening", "artist": "Aria Nova",
                         "coverid": "abc", "duration": 201.5},
                        {"id": 72, "title": "Closing", "artist": "Aria Nova"},
                    ],
                }
            }
        return {"result": {"mode": "play", "power": 1, "time": 1.0,
                           "playlist_timestamp": self.timestamp,
                           "playlist_cur_index": self.index}}


@pytest.mark.asyncio
async def test_the_queue_is_read_and_reported(monkeypatch):
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc()
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    seen = []
    adapter.on_queue_change(seen.append)

    await adapter._report_queue_if_changed(None, {"playlist_timestamp": 1.0, "playlist_cur_index": 1})

    assert rpc.queue_reads == 1
    queue = seen[0]
    assert [item.title for item in queue.items] == ["Opening", "Closing"]
    # **The rail needs to tell one row from another** (ADR-0064): keyed by
    # position, removing a track rewrites every row below it.
    assert [item.track_id for item in queue.items] == ["71", "72"]
    assert queue.index == 1
    assert (queue.name, queue.id, queue.modified) == ("Sunday", 900, False)
    # A queue row is 42px: it gets the row step, not now playing's 500
    # (Phase 7a step 1 - up to a hundred of them open at once).
    assert queue.items[0].artwork.endswith("/music/abc/cover_100x100_o.jpg")


def test_a_stream_in_the_queue_shows_its_own_artwork(monkeypatch):
    """George, 2026-10-14: a Spotty playlist's queue showed Lyrion's tower
    placeholder on every row. A stream not yet played has a `coverid` whose
    cover is that placeholder; its `artwork_url` is the real one."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    base = adapter._base
    spotty = {"coverid": "-947", "coverart": "0", "remote": 1,
              "artwork_url": "/imageproxy/https%3A%2F%2Fi.scdn.co%2Fimage%2Fab67/image.png"}
    assert adapter._row_artwork(spotty) == f"{base}/imageproxy/https%3A%2F%2Fi.scdn.co%2Fimage%2Fab67/image_100x100_o.jpg"
    direct = {"coverid": "-948", "remote": 1, "artwork_url": "https://static.qobuz.com/images/covers/x_600.jpg"}
    assert adapter._row_artwork(direct) == (
        f"{base}/imageproxy/https%3A%2F%2Fstatic.qobuz.com%2Fimages%2Fcovers%2Fx_600.jpg/image_100x100_o.jpg")
    # A library track keeps its own cover.
    assert adapter._row_artwork({"coverid": "abc"}).endswith("/music/abc/cover_100x100_o.jpg")
    assert adapter._row_artwork({}) is None


@pytest.mark.asyncio
async def test_the_queue_is_read_as_long_as_lms_allows(monkeypatch):
    """ADR-0063: the length of the queue is the server owner's setting, and
    the rail follows it rather than keeping a window of its own."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc(max_playlist="2500")
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter.on_queue_change(lambda queue: None)

    await adapter._report_queue_if_changed(None, {"playlist_timestamp": 1.0, "playlist_cur_index": 1})

    status = [c for c in rpc.commands if c[0] == "status" and c[1] == 0]
    assert status[0][2] == 2500


@pytest.mark.asyncio
async def test_the_playlist_length_is_asked_for_once(monkeypatch):
    """It is a preference someone sets and forgets, and this runs on every
    queue change."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc()
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter.on_queue_change(lambda queue: None)

    for stamp in (1.0, 2.0, 3.0):
        await adapter._report_queue_if_changed(
            None, {"playlist_timestamp": stamp, "playlist_cur_index": 1}
        )

    assert len([c for c in rpc.commands if c[0] == "pref"]) == 1


@pytest.mark.asyncio
async def test_no_limit_in_lms_is_not_no_limit_here(monkeypatch):
    """`0` means unlimited to LMS. A request needs a number, and a rail that
    reads an unbounded queue on every change is its own problem."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc(max_playlist="0")
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter.on_queue_change(lambda queue: None)

    await adapter._report_queue_if_changed(None, {"playlist_timestamp": 1.0, "playlist_cur_index": 1})

    status = [c for c in rpc.commands if c[0] == "status" and c[1] == 0]
    assert status[0][2] == QUEUE_CEILING


@pytest.mark.asyncio
async def test_a_server_that_will_not_say_still_gets_a_queue(monkeypatch):
    """An older server, or one that refuses the preference. The rail shows
    what it can rather than nothing."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc(max_playlist=None)
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    seen = []
    adapter.on_queue_change(seen.append)

    await adapter._report_queue_if_changed(None, {"playlist_timestamp": 1.0, "playlist_cur_index": 1})

    status = [c for c in rpc.commands if c[0] == "status" and c[1] == 0]
    assert status[0][2] == QUEUE_LIMIT
    assert [item.title for item in seen[0].items] == ["Opening", "Closing"]


@pytest.mark.asyncio
async def test_a_queue_we_changed_ourselves_is_read_at_once(monkeypatch):
    """ADR-0071. The rail learned about its own Clear from LMS's push, which
    arrives about 1.2 s later: the daemon replied in 35 ms and the queue
    emptied at 1,268, with LMS able to hand over all 467 rows in 27 ms."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc()
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter._player_id = "aa:bb"
    seen = []
    adapter.on_queue_change(seen.append)

    await adapter.queue_changed_by_us()

    assert [item.title for item in seen[0].items] == ["Opening", "Closing"]
    assert rpc.queue_reads == 1


@pytest.mark.asyncio
async def test_nothing_happens_when_nobody_wants_the_queue(monkeypatch):
    """A renderer with no rail listening asks LMS for nothing."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc()
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter._player_id = "aa:bb"

    await adapter.queue_changed_by_us()

    assert rpc.commands == []


@pytest.mark.asyncio
async def test_the_queue_is_not_re_read_on_every_push(monkeypatch):
    """A status push arrives for every state change; the queue is only
    worth re-reading when LMS says it moved (Finding 029, step 1a)."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc()
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter.on_queue_change(lambda queue: None)
    same = {"playlist_timestamp": 1.0, "playlist_cur_index": 1}

    await adapter._report_queue_if_changed(None, same)
    await adapter._report_queue_if_changed(None, same)

    assert rpc.queue_reads == 1


@pytest.mark.asyncio
async def test_a_new_track_re_reads_the_queue(monkeypatch):
    """The rail shows what is coming up, so which track is playing moves it
    even when the queue itself has not changed."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc()
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter.on_queue_change(lambda queue: None)

    await adapter._report_queue_if_changed(None, {"playlist_timestamp": 1.0, "playlist_cur_index": 1})
    await adapter._report_queue_if_changed(None, {"playlist_timestamp": 1.0, "playlist_cur_index": 2})

    assert rpc.queue_reads == 2


@pytest.mark.asyncio
async def test_a_push_re_reads_the_queue(monkeypatch):
    """**The defect this test exists for.** The queue was read only by the
    seed status query at subscribe time, so a queue that changed afterwards
    never reached the panel: George added two albums on 2026-09-18, LMS held
    27 tracks, and the rail still showed the one it had at startup. The
    three tests above all passed, because they call
    `_report_queue_if_changed` themselves - nothing asserted that the push
    loop does (docs/LESSONS.md)."""
    adapter, _ = _adapter(monkeypatch, mode="play")
    rpc = QueueRpc()
    monkeypatch.setattr(LmsAdapter, "_rpc", rpc)
    adapter.on_queue_change(lambda queue: None)

    channel = "/cid/slim/playerstatus/aa:bb:cc:dd:ee:ff"
    frames = [
        # The queue changed while the player kept playing: no power edge,
        # only a new timestamp.
        [{"channel": channel, "data": {"power": 1, "playlist_timestamp": 2.0, "playlist_cur_index": 1}}],
    ]

    async def fake_post(self, session, message, timeout=None):
        if message["channel"] != "/meta/connect":
            return []
        if not frames:
            raise asyncio.CancelledError
        return frames.pop(0)

    monkeypatch.setattr(LmsAdapter, "_cometd_handshake", lambda self, session: _done("cid"))
    monkeypatch.setattr(LmsAdapter, "_cometd_post", fake_post)

    with pytest.raises(asyncio.CancelledError):
        await adapter._watch(lambda: None, lambda: None)

    # One for the seed query, one for the push.
    assert rpc.queue_reads == 2


async def _watch_once(monkeypatch, adapter):
    """Run `_watch` through its seed and stop at the first long poll."""
    async def fake_post(self, session, message, timeout=None):
        if message["channel"] == "/meta/connect":
            raise asyncio.CancelledError
        return []

    monkeypatch.setattr(LmsAdapter, "_cometd_handshake", lambda self, session: _done("cid"))
    monkeypatch.setattr(LmsAdapter, "_cometd_post", fake_post)
    acquired, released = [], []
    with pytest.raises(asyncio.CancelledError):
        await adapter._watch(lambda: acquired.append(1), lambda: released.append(1))
    return acquired, released


@pytest.mark.asyncio
async def test_a_player_powered_off_while_the_connection_was_down_is_released(monkeypatch):
    """Code review, 2026-10-12. The seed on (re)connecting acquired for a
    player already on, and said nothing for one that was off - so a power-off
    that happened while the connection was lost left LMS active, its old
    track on the panel, until something else took over. Releasing is safe to
    send unconditionally: the supervisor ignores it unless LMS is active."""
    adapter, rpc = _adapter(monkeypatch, mode="stop")
    rpc.power = 0

    acquired, released = await _watch_once(monkeypatch, adapter)

    assert acquired == []
    assert released == [1]


@pytest.mark.asyncio
async def test_a_player_on_with_nothing_to_play_is_switched_off_not_taken(monkeypatch):
    """George, 2026-10-18: "Lyrion client shouldn't just take over by itself".
    A player meeting the player's own new Lyrion server comes up on, its
    playlist empty; that is nobody's choice."""
    adapter, rpc = _adapter(monkeypatch, mode="stop")
    plain = FakeRpc.__call__

    async def empty(self, session, player, command):
        answer = await plain(self, session, player, command)
        if command[0] == "status":
            answer["result"]["playlist_tracks"] = 0
        return answer

    monkeypatch.setattr(FakeRpc, "__call__", empty)
    acquired, released = await _watch_once(monkeypatch, adapter)
    assert acquired == [] and released == [1]
    assert ["power", "0"] in rpc.commands


@pytest.mark.asyncio
async def test_a_player_on_with_a_paused_album_is_still_taken(monkeypatch):
    """Only an empty one is left: a paused album before a restart is the
    listener's, as before."""
    adapter, rpc = _adapter(monkeypatch, mode="pause")
    plain = FakeRpc.__call__

    async def loaded(self, session, player, command):
        answer = await plain(self, session, player, command)
        if command[0] == "status":
            answer["result"]["playlist_tracks"] = 12
        return answer

    monkeypatch.setattr(FakeRpc, "__call__", loaded)
    acquired, released = await _watch_once(monkeypatch, adapter)
    assert acquired == [1] and ["power", "0"] not in rpc.commands


@pytest.mark.asyncio
async def test_a_player_on_at_connection_is_still_an_acquisition(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play")

    acquired, released = await _watch_once(monkeypatch, adapter)

    assert acquired == [1]
    assert released == []


@pytest.mark.asyncio
async def test_a_slow_lms_is_still_powered_off_after_the_supervisor_moves_on(monkeypatch):
    """Code review, 2026-10-12. The supervisor waits two seconds for
    `release()` and then cancels it. An LMS slow to answer - a library scan,
    a remote server - had the call cancelled between the pause and the
    power-off, and the player stayed on while another renderer held the
    device. LMS acquires only on a power-on edge, so after that neither
    `power 1` nor play in the Lyrion app could make it the active renderer
    again. The release carries on to its power-off however long LMS takes."""
    adapter, rpc = _adapter(monkeypatch, mode="play")
    plain = FakeRpc.__call__

    async def slow(self, session, player, command):
        if command[0] == "pause":
            await asyncio.sleep(0.05)
        return await plain(self, session, player, command)

    monkeypatch.setattr(FakeRpc, "__call__", slow)

    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(adapter.release(), 0.01)
    await asyncio.sleep(0.1)

    assert rpc.commands == [["status", "-", 1], ["pause", 1], ["power", 0]]


@pytest.mark.asyncio
async def test_a_power_off_that_failed_is_sent_when_lms_is_back(monkeypatch):
    """LMS unreachable during the release: nothing reached it. When the
    connection comes back the player is still on, and the seed used to read
    that as LMS taking the device again - from the renderer that took over.
    The power-off is owed, and sent instead."""
    adapter, rpc = _adapter(monkeypatch, mode="play")
    plain = FakeRpc.__call__
    down = {"yes": True}

    async def unreachable(self, session, player, command):
        if down["yes"] and command[0] == "pause":
            raise aiohttp.ClientConnectionError("LMS is not answering")
        return await plain(self, session, player, command)

    monkeypatch.setattr(FakeRpc, "__call__", unreachable)
    assert await adapter.release() is False
    down["yes"] = False
    rpc.commands.clear()

    acquired, released = await _watch_once(monkeypatch, adapter)

    assert acquired == []
    assert ["pause", 1] in rpc.commands and ["power", 0] in rpc.commands
    assert rpc.commands.index(["pause", 1]) < rpc.commands.index(["power", 0])


@pytest.mark.asyncio
async def test_a_player_seen_off_owes_nothing(monkeypatch):
    """The user powered the player off and on again themselves: that is an
    acquisition, not a power-off still to send."""
    adapter, rpc = _adapter(monkeypatch, mode="play")
    adapter._power_off_owed = True
    rpc.power = 0
    await _watch_once(monkeypatch, adapter)
    rpc.power = 1
    rpc.commands.clear()

    acquired, _ = await _watch_once(monkeypatch, adapter)

    assert acquired == [1]
    assert ["power", 0] not in rpc.commands


async def _watch_pushes(monkeypatch, adapter, pushes, during=None):
    """Run `_watch` through its seed and then `pushes`, one long poll each;
    `during` is awaited at the first long poll, before any push arrives."""
    channel = "/cid/slim/playerstatus/aa:bb:cc:dd:ee:ff"
    frames = [[{"channel": channel, "data": data}] for data in pushes]
    first = {"yes": True}

    async def fake_post(self, session, message, timeout=None):
        if message["channel"] != "/meta/connect":
            return []
        if first["yes"] and during is not None:
            first["yes"] = False
            await during()
        if not frames:
            raise asyncio.CancelledError
        return frames.pop(0)

    monkeypatch.setattr(LmsAdapter, "_cometd_handshake", lambda self, session: _done("cid"))
    monkeypatch.setattr(LmsAdapter, "_cometd_post", fake_post)
    acquired, released = [], []
    with pytest.raises(asyncio.CancelledError):
        await adapter._watch(lambda: acquired.append(1), lambda: released.append(1))
    return acquired, released


def _lms_unreachable_for_the_release(monkeypatch, rpc):
    plain = FakeRpc.__call__
    down = {"yes": True}

    async def unreachable(self, session, player, command):
        if down["yes"] and command[0] == "pause":
            raise aiohttp.ClientConnectionError("LMS is not answering")
        return await plain(self, session, player, command)

    monkeypatch.setattr(FakeRpc, "__call__", unreachable)
    return down


@pytest.mark.asyncio
async def test_play_on_the_still_on_player_takes_the_device_back(monkeypatch):
    """George, 2026-10-12 (answer 9: "Take it back"). A takeover's pause and
    power-off failed, so the player stayed on, owing its power-off. Play in
    the Lyrion app on that player is LMS taking the device as it would from
    off: an acquisition - there is no power-on edge to give one - and the
    owed power-off is cancelled then, never sent after it (the reconnect's
    seed used to send it, powering off the player being listened to)."""
    adapter, rpc = _adapter(monkeypatch, mode="play")
    down = _lms_unreachable_for_the_release(monkeypatch, rpc)
    rpc.power = 1

    async def takeover_fails():
        assert await adapter.release() is False
        assert adapter._power_off_owed
        down["yes"] = False

    # The user pauses and then plays in the Lyrion app; the player stays on.
    acquired, _ = await _watch_pushes(monkeypatch, adapter, [
        {"power": 1, "mode": "pause", "player_connected": 1},
        {"power": 1, "mode": "play", "player_connected": 1},
    ], during=takeover_fails)

    # The seed's (LMS held the device before the takeover), then the play's.
    assert acquired == [1, 1], "play on the still-on player is LMS acquiring"
    assert not adapter._power_off_owed
    rpc.commands.clear()
    acquired, _ = await _watch_once(monkeypatch, adapter)
    assert ["power", 0] not in rpc.commands and ["pause", 1] not in rpc.commands
    assert acquired == [1], "back on, the player is LMS's as at any start"



@pytest.mark.asyncio
async def test_play_on_a_player_already_on_takes_the_free_device(monkeypatch):
    """sofapi, 2026-11-15: Lyrion's sync kept a group's players on, so after
    the group ended there was no power-on edge; Lyrion stopped, played again,
    and the screen showed every source waiting. A play from a stop on the
    connected player, already on, takes the device while nothing holds it."""
    adapter, rpc = _adapter(monkeypatch, mode="stop")
    adapter.on_device_idle(lambda: True)
    acquired, _ = await _watch_pushes(monkeypatch, adapter, [
        {"power": 1, "mode": "stop", "player_connected": 1},
        {"power": 1, "mode": "play", "player_connected": 1},
    ])
    assert acquired == [1, 1], "the seed's, then the play's"


@pytest.mark.asyncio
@pytest.mark.parametrize("idle", [lambda: False, None, lambda: 1 / 0])
async def test_play_on_a_player_already_on_takes_nothing_another_source_holds(monkeypatch, idle):
    adapter, rpc = _adapter(monkeypatch, mode="stop")
    if idle is not None:
        adapter.on_device_idle(idle)
    acquired, _ = await _watch_pushes(monkeypatch, adapter, [
        {"power": 1, "mode": "pause", "player_connected": 1},
        {"power": 1, "mode": "play", "player_connected": 1},
    ])
    assert acquired == [1], "the seed's alone"


@pytest.mark.asyncio
async def test_lyrion_carrying_on_or_reconnecting_is_not_a_play_even_with_the_device_free(monkeypatch):
    adapter, rpc = _adapter(monkeypatch, mode="play")
    adapter.on_device_idle(lambda: True)
    acquired, _ = await _watch_pushes(monkeypatch, adapter, [
        {"power": 1, "mode": "play", "player_connected": 1},
        {"power": 1, "mode": "stop", "player_connected": 0},
        {"power": 1, "mode": "play", "player_connected": 1},
    ])
    assert acquired == [1], "the seed's alone"

@pytest.mark.asyncio
async def test_lms_resuming_a_reconnecting_player_is_not_a_deliberate_play(monkeypatch):
    """The ladder kills squeezelite after a failed release, and LMS carries on
    playing to a player that reconnects (George, 2026-09-29). That is not
    the listener's play: only a play from a pause or stop seen on the
    connected player is, so nothing is taken from whoever took over."""
    adapter, rpc = _adapter(monkeypatch, mode="play")
    down = _lms_unreachable_for_the_release(monkeypatch, rpc)

    async def takeover_fails():
        assert await adapter.release() is False
        down["yes"] = False

    acquired, _ = await _watch_pushes(monkeypatch, adapter, [
        {"power": 1, "mode": "stop", "player_connected": 0},
        {"power": 1, "mode": "play", "player_connected": 1},
    ], during=takeover_fails)

    assert acquired == [1], "the seed's alone: LMS held the device before the takeover"
    assert adapter._power_off_owed


@pytest.mark.asyncio
async def test_a_release_that_fails_after_lms_took_the_device_back_owes_nothing(monkeypatch):
    """A slow release, shielded and still in flight, that fails only after the
    listener has powered the player on again must not owe a power-off for a
    device LMS now holds - nor send one, if it gets through after all."""
    adapter, rpc = _adapter(monkeypatch, mode="play")
    rpc.power = 0
    plain = FakeRpc.__call__
    gate, waiting = asyncio.Event(), asyncio.Event()
    outcome = {"fail": True}

    async def slow(self, session, player, command):
        if command[0] == "pause":
            waiting.set()
            await gate.wait()
            if outcome["fail"]:
                raise aiohttp.ClientConnectionError("LMS is not answering")
        return await plain(self, session, player, command)

    monkeypatch.setattr(FakeRpc, "__call__", slow)
    for fail in (True, False):
        outcome["fail"] = fail
        gate.clear()
        waiting.clear()
        rpc.power = 0
        rpc.commands.clear()
        release = asyncio.ensure_future(adapter.release())

        async def let_it_finish():
            # The release has sent its pause and waits on LMS.
            await asyncio.wait_for(waiting.wait(), 1)

        acquired, _ = await _watch_pushes(monkeypatch, adapter, [{"power": 1, "mode": "play"}],
                                          during=let_it_finish)
        assert acquired == [1]
        rpc.commands.clear()
        gate.set()
        await release
        assert not adapter._power_off_owed, f"fail={fail}"
        assert ["power", 0] not in rpc.commands, f"fail={fail}"


@pytest.mark.asyncio
async def test_the_current_artist_id_is_a_value_not_a_method(monkeypatch):
    """**The defect this test exists for.** As a method it was truthy at the
    call site, so the enrichment service asked LMS's plugin about a bound
    method, got nothing, and quietly used Wikipedia instead for an artist the
    plugin knew (hardware, 2026-09-18). ADR-0040 §1 is "LMS first", and a
    fallback that silently wins looks exactly like one that was never
    needed."""
    adapter, _ = _adapter(monkeypatch, mode="play")

    assert adapter.current_artist_id is None

    adapter._report_metadata({
        "mode": "play",
        "playlist_loop": [{"title": "Maggie May", "artist": "Rod Stewart", "artist_id": 12316}],
    })

    assert adapter.current_artist_id == 12316


def _boot_adapter(tmp_path, statuses):
    from gexis_core.adapters.lms import LmsAdapter

    marker = tmp_path / "run" / "lms-boot-checked"
    adapter = LmsAdapter("h", 9000, "Sofa PI", boot_marker=marker)
    adapter._player_id = "88:a2"
    sent = []
    queue = list(statuses)

    async def rpc(session, player, command):
        sent.append(command)
        if command[0] == "status":
            return {"result": queue.pop(0) if len(queue) > 1 else queue[0]}
        return {"result": {}}

    adapter._rpc = rpc
    return adapter, marker, sent


async def _no_sleep(_):
    return None


def test_the_first_start_after_a_boot_waits_for_squeezelite_then_pauses(tmp_path):
    """George, 2026-09-29: after a restart LMS was playing. A pause sent while
    squeezelite is away is undone when it reconnects (measured), so the check
    waits for it to connect, then pauses, then lets the DAC go."""
    import asyncio
    adapter, marker, sent = _boot_adapter(tmp_path, [
        {"player_connected": 0, "mode": "play"},
        {"player_connected": 0, "mode": "play"},
        {"player_connected": 1, "mode": "play"},
        {"player_connected": 1, "mode": "play"},
    ])
    asyncio.run(adapter._check_after_boot(None, sleep=_no_sleep))
    assert ["pause", 1] in sent
    assert sent.index(["pause", 1]) > 2, "not before squeezelite has connected"
    assert marker.exists(), "the hold is released only after the check"


def test_nothing_playing_at_boot_pauses_nothing_and_still_releases(tmp_path):
    import asyncio
    adapter, marker, sent = _boot_adapter(tmp_path, [{"player_connected": 1, "mode": "stop"}])
    asyncio.run(adapter._check_after_boot(None, sleep=_no_sleep))
    assert ["pause", 1] not in sent and marker.exists()


def test_squeezelite_that_never_connects_releases_the_dac_anyway(tmp_path):
    import asyncio
    adapter, marker, sent = _boot_adapter(tmp_path, [{"player_connected": 0, "mode": "play"}])
    asyncio.run(adapter._check_after_boot(None, sleep=_no_sleep))
    assert ["pause", 1] not in sent and marker.exists()


def test_a_core_restart_is_not_a_boot(tmp_path):
    from gexis_core.adapters.lms import boot_check_due
    marker = tmp_path / "lms-boot-checked"
    assert boot_check_due(marker)
    marker.touch()
    assert not boot_check_due(marker)
    assert not boot_check_due(None)


def _players(*rows):
    return {"result": {"players_loop": [dict(zip(("name", "playerid", "connected"), r)) for r in rows]}}


def _resolver(players, macs):
    from gexis_core.adapters.lms import LmsAdapter
    a = LmsAdapter("127.0.0.1", 9000, "GuestPi", own_macs=lambda: macs)

    async def rpc(session, player, cmd):
        return players
    a._rpc = rpc
    return a


def test_our_player_is_found_by_our_address_not_by_a_shared_name():
    """George's bar player, 2026-10-09: restored as "GuestPi" beside guestpi,
    with a stale entry from the setup boot under the cable's address. Play
    went to the first "GuestPi" listed - not this player."""
    players = _players(("GuestPi", "aa:bb:cc:00:10:06", 0),      # our stale cable entry
                       ("GuestPi", "aa:bb:cc:00:20:87", 1),      # guestpi
                       ("GuestPi", "aa:bb:cc:00:10:07", 1))      # us, over Wi-Fi
    a = _resolver(players, ["aa:bb:cc:00:10:06", "aa:bb:cc:00:10:07"])
    assert asyncio.run(a._resolve_player_id(None)) == "aa:bb:cc:00:10:07"


def test_while_our_squeezelite_has_not_connected_the_lookup_waits():
    players = _players(("GuestPi", "aa:bb:cc:00:10:06", 0), ("GuestPi", "aa:bb:cc:00:20:87", 1))
    a = _resolver(players, ["aa:bb:cc:00:10:06", "aa:bb:cc:00:10:07"])
    with pytest.raises(RuntimeError, match="not connected yet"):
        asyncio.run(a._resolve_player_id(None))


def test_the_name_is_the_last_resort_and_prefers_a_connected_one():
    players = _players(("GuestPi", "aa:bb:cc:00:00:01", 0), ("GuestPi", "aa:bb:cc:00:00:02", 1))
    a = _resolver(players, ["aa:bb:cc:00:10:07"])
    assert asyncio.run(a._resolve_player_id(None)) == "aa:bb:cc:00:00:02"


def test_own_mac_addresses_reads_the_interfaces(tmp_path):
    from gexis_core.adapters.lms import own_mac_addresses
    for name, mac in (("lo", "00:00:00:00:00:00"), ("eth0", "AA:BB:CC:00:10:06"), ("wlan0", "aa:bb:cc:00:10:07")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "address").write_text(mac + "\n")
    assert own_mac_addresses(tmp_path) == ["aa:bb:cc:00:10:06", "aa:bb:cc:00:10:07"]


# --- ADR-0198 F8: a mute from a Lyrion app or Home Assistant ----------------

def _muting():
    a = LmsAdapter("127.0.0.1", 9000, "test")
    levels, mutes = [], []
    a.on_volume_change(lambda value, steps: levels.append(value))
    a.on_mute_change(mutes.append)
    return a, levels, mutes


def test_lyrion_s_mute_is_told_and_its_level_waits_for_the_unmute():
    """Lyrion reports a muted player's volume as a negative number (Lyrion
    9.1.1); the sign was dropped, so a mute from its app or Home Assistant's
    Squeezebox integration left the music playing."""
    a, levels, mutes = _muting()
    a._report_volume({"mixer volume": 40})
    a._report_volume({"mixer volume": -40})
    assert (levels, mutes, a.app_muted) == ([40], [True], True)
    # Moved while muted: kept for the unmute, not played now.
    a._report_volume({"mixer volume": -55})
    assert (levels, mutes) == ([40], [True])
    a._report_volume({"mixer volume": 55})
    assert (levels, mutes, a.app_muted) == ([40, 55], [True, False], False)
    a._report_volume({"mixer volume": 55})
    assert (levels, mutes) == ([40, 55], [True, False]), "a repeat is no change"
    # Unmuted at the same level: told again, since the core's own mute put
    # back the level that played when the mute came.
    a._report_volume({"mixer volume": -55})
    a._report_volume({"mixer volume": 55})
    assert (levels, mutes) == ([40, 55, 55], [True, False, True, False])


def test_asked_while_muted_lyrion_names_no_level_to_play():
    """The fast path (`renderer_volume_moved`) and a takeover ask
    `mixer volume ?`; a muted player's answer is not a level to play."""
    a, levels, mutes = _muting()
    a._player_id = "aa:bb:cc:00:00:01"
    answers = iter(["-40", "40"])

    async def rpc(session, player, command):
        return {"result": {"_volume": next(answers)}}

    a._rpc = rpc
    assert asyncio.run(a.get_volume()) is None and mutes == [True]
    assert asyncio.run(a.get_volume()) == 40 and mutes == [True, False]
