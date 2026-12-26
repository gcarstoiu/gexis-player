# SPDX-License-Identifier: GPL-3.0-or-later
"""LMS (base slot) adapter, per ARCHITECTURE.md §8: "CometD subscribe for
push; JSON-RPC on :9000 for calls."

`/jsonrpc.js` (`{"method": "slim.request", "params": [playerid,
[cmd, ...]]}`) is a stable, widely-documented interface. `players 0 99`
enumerates connected players so the adapter finds squeezelite's playerid
by name (`-n gexis` in squeezelite.service) rather than hardcoding a MAC -
matching the project's standing "never hardcode an identifier that
differs across machines" rule (applied elsewhere to ALSA card indices).

**CometD subscription confirmed live, 2026-09-06.** The earlier "LMS
unreachable" note in HANDOFF.md was a false negative - a bare GET to
`/jsonrpc.js` with no body times out (LMS presumably only handles POST
there), which is what the original reachability check used. A real POST
proved the server was reachable all along, and running this adapter's
`run()` against it end-to-end - handshake, `/slim/subscribe`, then
triggering real playback (`playlist play <url>`) on the live "gexis"
player - produced a genuine `mode -> play` push within 4 seconds and
fired `on_acquire()`. **Not independently reconfirmed:** whether
`release()`'s `pause` call takes effect within any particular time bound
- the JSON-RPC call itself returned success, but the test that exercised
it moved on to clearing the playlist before checking the player's mode
again, so pause's timing specifically wasn't isolated. The acquisition
path (the part criterion 3 actually needs) is the one that was watched
end-to-end.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
import itertools
import logging
from typing import Callable
from urllib.parse import quote

import aiohttp

from gexis_core.adapters.base import Adapter, Capabilities, ReleaseAction, VolumeMechanism
from gexis_core.model import Queue, TrackMetadata
from gexis_core.systemd import kill_unit
from gexis_core.volume import DUMMY_CARD_LMS

logger = logging.getLogger("gexis_core.adapters.lms")

UNIT_NAME = "squeezelite.service"

#: How much of the queue the rail reads **when LMS will not say**. The
#: server has the answer and it is a setting its owner already made:
#: `maxPlaylistLength` (Settings -> Advanced -> Performance), 2500 on
#: George's. Following it is ADR-0063 - a queue longer than this window was
#: not merely cut off on the rail, it broke removing a track, because the
#: window refilled from beyond itself and the row could not see itself
#: leave.
QUEUE_LIMIT = 100

#: Past this, reading the whole queue costs more than a rail can show. LMS
#: allows `maxPlaylistLength` to be set to anything, including 0 for no
#: limit at all, and a queue read happens on every queue change.
QUEUE_CEILING = 2500

#: ADR-0022's `restore_transport` options, as the registry words them.
#: Anything else means ADR-0027's rule: play only if it was playing.
RESTORE_ALWAYS_PLAY = "Always play"
RESTORE_ALWAYS_PAUSE = "Always pause"

#: The size asked of LMS for the *current* track's artwork. The design's now
#: playing well is 500x500 (`design/data-contract.md`) and the Peppy screen
#: scales down from this too; `_o.jpg` is always a JPEG, where the bare
#: resize was a PNG twice the original's size for 5 of 20 albums (Finding
#: 029 §5). Unsized, LMS returns the original - up to 358 KB, blurred at
#: 72px behind the screen, which cost frames on the panel (George,
#: 2026-09-17).
ARTWORK_SIZE = 500

#: The queue rail's rows are 42px, and there can be `QUEUE_LIMIT` of them.
#: They were served the 500px cover above until Phase 7a step 1 - up to a
#: hundred images at more than ten times the size drawn, fetched the moment
#: the rail opens (George, 2026-09-18: everything on the panel is slow).
#: Same ladder as `library.py`'s.
ARTWORK_ROW = 100

#: Requested on every "status" query this adapter makes so pushed frames
#: carry metadata, not just power (Phase 3 criterion 1). Letters per the
#: CLI docs' songinfo tag table (LMS-CLI.md): a=artist, l=album, c=coverid,
#: d=duration, T=samplerate, K=artwork_url (a remote item's own artwork,
#: ADR-0038 §8a), y=year. title/time/duration (top-level, the player's
#: *current* values) come back regardless of tags - only the per-song fields
#: need asking for.
#:
#: `y` added 2026-09-20 for the album year the design puts beside the album
#: name. It was reaching the panel from enrichment, which answers about the
#: *release* a lookup matched rather than about the library's own record.
#:
#: `I` (samplesize, bits) added 2026-10-02 for the visualiser's sample-rate
#: field (ADR-0036 as amended). `T` is in Hz, measured that day against
#: George's server ("44100"), whatever LMS-CLI.md's table says.
#:
#: `o` (type: "flc", "mp3", "dsf"...) added 2026-12-09 for the visualiser's
#: format badge (ADR-0195 C16).
METADATA_TAGS = "aldcTKseyIo"

#: ADR-0053. LMS's volume is 0-100, which is the panel's own scale exactly,
#: so a position makes the round trip without being renamed (Finding 046
#: §6). `mixer volume` in a status result is this scale.
VOLUME_STEPS = 100

#: How far the player's position may drift from what `release()` recorded
#: before `device_freed()` corrects it with a seek.
#:
#: There are two routes back to LMS and they behave differently. *Activating*
#: the player restores it paused at exactly the stored position, so nothing
#: needs correcting. Pressing *play* on a deactivated player makes LMS power
#: it on and **restart the track from zero** - measured on hardware
#: 2026-09-12 with arbitration stopped so nothing could correct it: paused
#: and powered off at 115.1s, pressing play reported time=0 and climbed
#: from there. That is LMS's own
#: documented auto-power-on (ADR-0010), not something this code does, and it
#: happens before our acquisition even reaches us, so it can only be
#: corrected afterwards.
#:
#: The tolerance exists so the correction costs nothing in the route that is
#: already right: a seek makes LMS re-request the stream, which is a
#: plausible source of an audible artefact at the resume point, so it is
#: worth avoiding when there is nothing to fix. A couple of seconds of drift
#: is not worth a re-request.
RESUME_POSITION_TOLERANCE_S = 3.0

_id_counter = itertools.count(1)


def _as_float(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


#: LMS's `playlist repeat` numbers against ADR-0037's names. LMS's order is
#: 0 off, 1 one song, 2 all (Finding 028) - not the design's off/all/one.
REPEAT_FROM_LMS = {0: "off", 1: "one", 2: "all"}
REPEAT_TO_LMS = {name: number for number, name in REPEAT_FROM_LMS.items()}


def _as_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_year(value) -> str | None:
    """LMS's `year` for a track with no year is 0, not absent.

    Published as a string because it is a label, not a quantity - nothing
    computes with it - and because enrichment's `released` is already a
    string, so the panel's fallback does not have to reconcile two types.
    """
    year = _as_int(value)
    return str(year) if year else None


def _shuffle(result: dict) -> bool | None:
    """LMS has three states: 0 off, 1 by song, 2 by album (Finding 028). The
    design's toggle has two, so both 1 and 2 show as on, and turning it on
    from the panel means by song."""
    value = _as_int(result.get("playlist shuffle"))
    return None if value is None else value != 0


def _unavailable_controls(result: dict) -> frozenset[str]:
    """ADR-0037 §3: declared commands that cannot work right now.

    - **A one-item playlist** (a radio station): `jump_fwd` and `jump_rew`
      only restart the stream (Finding 028), and there is nothing to
      shuffle. A longer playlist wraps at both ends, even with repeat off,
      so it never runs out.
    - **A live stream** (`remote` with no duration): it has no end to repeat
      (George, 2026-09-16). A single *song* keeps repeat - looping it is a
      real use.

    Anything not reported disables nothing: a button that works is better
    than one wrongly greyed."""
    unavailable: set[str] = set()
    tracks = _as_int(result.get("playlist_tracks"))
    if tracks is not None and tracks <= 1:
        unavailable |= {"next", "previous", "shuffle"}
    if bool(_as_int(result.get("remote"))) and not _as_float(result.get("duration")):
        unavailable.add("repeat")
    return frozenset(unavailable)


#: How long the first start after a boot waits for squeezelite to connect
#: before it gives up and lets the DAC go (gexis-boot-hold caps it too).
BOOT_CHECK_S = 25.0


def boot_check_due(marker: Path | None) -> bool:
    """Whether this is the first start since the device booted: the marker is
    in `/run`, which only a boot empties."""
    return marker is not None and not marker.exists()


def mark_boot_checked(marker: Path) -> None:
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    except OSError as exc:
        logger.warning("lms: cannot record the boot check: %s", exc)



def own_mac_addresses(sys_net: Path = Path("/sys/class/net")) -> list[str]:
    """This Pi's interface addresses - what squeezelite takes its player id
    from - leaving out the loopback and blank ones."""
    found = []
    try:
        interfaces = sorted(sys_net.iterdir())
    except OSError:
        return found
    for iface in interfaces:
        try:
            mac = (iface / "address").read_text().strip().lower()
        except OSError:
            continue
        if mac and mac != "00:00:00:00:00:00":
            found.append(mac)
    return found

class LmsAdapter(Adapter):
    renderer_id = "lms"
    release_action = ReleaseAction.PAUSE
    unit_name = UNIT_NAME
    # Phase 3 criterion 2. "power_on" is the one acquisition signal this
    # adapter treats as a takeover (ADR-0027 - not "play", which is a
    # separate intention afterwards). Artwork and sample rate both come
    # from the JSON-RPC "status" query's playlist_loop tags (coverid, T) -
    # confirmed against a real library track and a live radio stream,
    # 2026-09-12 (HANDOFF.md).
    capabilities = Capabilities(
        audio_connection="output",
        acquisition_events=frozenset({"power_on"}),
        supports_artwork=True,
        supports_sample_rate=True,
        # The file's own rate: shown on the visualiser (ADR-0036 as amended).
        sample_rate_is_source=True,
        volume_managed=True,
        volume_mechanism=VolumeMechanism.DUMMY_MIXER,
        dummy_mixer_card=DUMMY_CARD_LMS,
        # Phase 4 criterion 7: the first entry `controls` has ever had.
        # Criterion 2 left it deliberately empty in Phase 3 because nothing
        # could act on a user's command; `activate()` below now can, and
        # only for LMS - Spotify and Bluetooth are taken over by a phone
        # connecting, never by us asking.
        controls=frozenset({"activate", "play", "pause", "next", "previous", "shuffle", "repeat", "seek"}),
    )

    # ADR-0027, 2026-09-12: this adapter no longer fights squeezelite for
    # the ALSA device. The player's own LMS *power* state is the
    # arbitration mechanism - `pause` then `power 0` on release, and
    # powering on is the acquisition.
    #
    # Why, in one measurement: a commanded pause takes 1.44s to actually
    # free the device (`-C 1`'s idle timer dominating), while go-librespot
    # attempts its ALSA open about a second after its own acquisition
    # event - so Spotify lost that race every time, retried, and never
    # emitted the `active` event that tells its app the session is real.
    # Powering the player off frees the device in 0.06-0.11s, which wins
    # the race outright. Full evidence and the six approaches that were
    # measured and rejected first: Finding 018.
    #
    # `signal_stop` below is now only an escalation safety net that
    # normal operation never reaches, and the SIGKILL-not-SIGTERM point it
    # encodes remains true if it ever is reached: squeezelite exits
    # *cleanly* on SIGTERM (exit 0), which `Restart=on-failure` never
    # counts as a failure, so it would not come back. That was confirmed
    # twice, including a live reproduction from the ladder's own genuine
    # escalation. Two attempts to route around the same problem by
    # stopping and explicitly restarting the unit were shipped and
    # reverted within a day each (restart storms under real Bluetooth
    # churn) - see ADR-0010's implementation note and Finding 013 §1
    # before proposing a third.

    #: ADR-0053: LMS's own scale, read by the wiring that registers this
    #: adapter as a remote-control channel.
    VOLUME_STEPS = VOLUME_STEPS

    def __init__(self, host: str, port: int, player_name: str,
                 boot_marker: Path | None = None, own_macs=None) -> None:
        self._base = f"http://{host}:{port}"
        #: This Pi's network addresses, which squeezelite takes its player id
        #: from - see `_resolve_player_id`.
        self._own_macs = own_macs or own_mac_addresses
        #: **Nothing resumes by itself when the device starts** (George,
        #: 2026-09-29: after a restart LMS was playing, *"I was expecting it
        #: paused"*). The server remembers a player that was playing when the
        #: power went and carries on when it reconnects. At the first start
        #: after a boot - this file absent; `/run` is emptied at every boot -
        #: a playing player is paused, queue and position kept. A core that
        #: merely restarts does not touch what is playing.
        self._boot_marker = boot_marker
        self._player_name = player_name
        self._player_id: str | None = None
        #: Both set by `release()` from the player's own state and consumed
        #: by `device_freed()`. `_resume_playing` False means "came back
        #: paused, send no play"; `_resume_position` is what the position is
        #: corrected back to if LMS restarted the track (see
        #: RESUME_POSITION_TOLERANCE_S). `_resume_timestamp` is the queue's
        #: `playlist_timestamp` when they were recorded: both are put back
        #: only if it is unchanged (Finding 029, defect A). `_resume_index` is
        #: `playlist_cur_index`, held to the same rule: a skip or a jump within
        #: the queue leaves the timestamp alone, and the position belongs to
        #: the track it was read from (code review, 2026-10-12).
        self._resume_playing = False
        self._resume_position: float | None = None
        self._resume_timestamp: float | None = None
        self._resume_index: int | None = None
        #: **A takeover's power-off that never reached LMS** (code review,
        #: 2026-10-12). Set when `release()` failed against an unreachable
        #: LMS; sent when the connection is back, instead of the seed reading
        #: a player still on as LMS taking the device again. Cleared the
        #: moment the player is seen off, whoever turned it off - and the
        #: moment LMS takes the device back (George, 2026-10-12, answer 9:
        #: "Take it back"), never sent after that.
        self._power_off_owed = False
        #: How many times this adapter has said LMS acquired. A release still
        #: in flight (it is shielded) compares it to what it was when it
        #: began: LMS took the device back in between, so the power-off is
        #: neither sent nor owed.
        self._acquisitions = 0
        self._on_metadata: Callable[[TrackMetadata], None] | None = None
        self._on_queue = None
        #: (playlist_timestamp, current index) when the queue was last read.
        self._queue_stamp: tuple | None = None
        #: LMS's `maxPlaylistLength`, read once per run (ADR-0063).
        self._max_queue: int | None = None
        #: **What to do with the transport on the way back** (ADR-0022's
        #: `restore_transport`, wired 2026-09-25). ADR-0027's rule - play
        #: only if it was playing - is what this answers when nobody has
        #: said otherwise, and it stays the default.
        self._restore_transport = None
        #: Whether nothing holds the device now (`on_device_idle`); None
        #: until the core says how to tell.
        self._device_idle = None
        self._artist_id: int | None = None
        self._album_id: int | None = None
        self._track_id: int | None = None
        self._on_availability: Callable[[bool], None] | None = None
        #: ADR-0053. LMS's own 0-100, as the status push reports it. Kept so
        #: a push that repeats it is not republished as a change.
        self._on_volume: Callable[[int, int], None] | None = None
        self._volume: int | None = None
        #: ADR-0198 F8: whether Lyrion says the player is muted (a negative
        #: volume), and who is told when that changes.
        self.app_muted = False
        self._on_mute: Callable[[bool], None] | None = None
        #: The last reported transport, so `play()` can pick its command.
        self._last_transport: str | None = None
        #: **ADR-0166 D2: this player's sync in Lyrion** - (master, other
        #: players) as the status push says it, and who is told of a change.
        self._sync: tuple[str | None, tuple[str, ...]] = (None, ())
        self._on_sync: Callable[[str | None, tuple[str, ...]], None] | None = None
        #: The server's own id (its uuid), so players can tell whether they
        #: use one server; its address until it has said.
        self.server_id: str | None = None

    @property
    def current_artist_id(self) -> int | None:
        """LMS's artist id for the track playing now, or None. Read by the
        enrichment service's LMS provider.

        A property, like `player_id` beside it: as a method it read as
        truthy at the call site and the LMS provider asked the plugin about
        a bound method, then fell through to Wikipedia without a word
        (found on hardware, 2026-09-18).
        """
        return self._artist_id

    @property
    def current_album_id(self) -> int | None:
        """LMS's album id for the track playing now, or None. A property, for
        the reason `current_artist_id` says."""
        return self._album_id

    @property
    def current_track_id(self) -> int | None:
        """LMS's id for the library track playing now, or None (a stream).
        Read by the waveform (ADR-0201)."""
        return self._track_id

    @property
    def player_id(self) -> str | None:
        """This player's id on the server, resolved from its name at
        startup - `None` until then. The library plays on the same player
        this adapter arbitrates for (ADR-0038 §5)."""
        return self._player_id

    @property
    def sync_group(self) -> tuple[str | None, tuple[str, ...]]:
        """ADR-0166: (Lyrion's sync master, the other players synced with
        this one) - (None, ()) when it plays on its own."""
        return self._sync

    def on_sync_change(self, callback: Callable[[str | None, tuple[str, ...]], None]) -> None:
        self._on_sync = callback

    def _report_sync(self, result: dict) -> None:
        """Lyrion's sync as a status result carries it: `sync_master` and
        `sync_slaves` (comma-separated), absent when not synced."""
        if self._player_id is None or "power" not in result:
            return
        master = result.get("sync_master") or None
        slaves = [s for s in str(result.get("sync_slaves") or "").split(",") if s]
        members = {master, *slaves} - {None, self._player_id}
        sync = (master if members else None, tuple(sorted(members)))
        if sync == self._sync:
            return
        self._sync = sync
        logger.info("lms: synced in Lyrion with %s", ", ".join(sync[1]) if sync[1] else "nobody")
        if self._on_sync is not None:
            self._on_sync(*sync)

    async def sync_with(self, player: str) -> bool:
        """**`player` joins this player's sync** (ADR-0166 D2): Lyrion's
        `<this> sync <player>`."""
        return await self._command(["sync", player])

    async def unsync(self, player: str | None = None) -> bool:
        """`player` (this one by default) out of its sync: `<player> sync -`."""
        target = player or self._player_id
        if target is None:
            return False
        async with aiohttp.ClientSession() as session:
            try:
                await self._rpc(session, target, ["sync", "-"])
            except aiohttp.ClientError as exc:
                logger.warning("lms: unsync of %s failed: %s", target, exc)
                return False
        logger.info("lms: %s unsynced", target)
        return True

    async def power_on(self, player: str) -> bool:
        """Another player of the group switched on in Lyrion, so it plays
        the group's Lyrion with this one (ADR-0166 D2)."""
        async with aiohttp.ClientSession() as session:
            try:
                await self._rpc(session, player, ["power", "1"])
            except aiohttp.ClientError as exc:
                logger.info("lms: could not switch %s on: %s", player, exc)
                return False
        return True

    async def _read_server_id(self, session: aiohttp.ClientSession) -> None:
        try:
            result = (await self._rpc(session, "", ["serverstatus", 0, 0])).get("result") or {}
        except (aiohttp.ClientError, ValueError) as exc:
            logger.info("lms: could not read the server's id (%s)", exc)
            result = {}
        self.server_id = str(result.get("uuid") or self._base)

    @property
    def last_transport(self) -> str | None:
        """The transport this adapter last reported: 'playing', 'paused',
        'stopped', or None before the first report."""
        return self._last_transport

    def on_restore_transport(self, reading) -> None:
        """A callable answering ADR-0022's `restore_transport` row.

        A callable rather than a value, because a setting can change between
        one takeover and the next and the adapter should not hold a stale
        copy of it.
        """
        self._restore_transport = reading

    def on_device_idle(self, reading) -> None:
        """A callable answering whether nothing holds the device now - the
        supervisor's `active` is None - for a play on a player already on."""
        self._device_idle = reading

    def _nothing_holds_the_device(self) -> bool:
        if self._device_idle is None:
            return False
        try:
            return bool(self._device_idle())
        except Exception:  # noqa: BLE001 - a reading that fails takes nothing
            return False

    def on_queue_change(self, callback) -> None:
        """The queue rail's contents (ADR-0038 §1). Read only when LMS says
        the queue changed, not on every status push."""
        self._on_queue = callback

    async def queue_changed_by_us(self) -> None:
        """Re-read the queue now, because *we* just changed it (ADR-0071).

        The rail learns about a change from LMS's own push, which arrives
        about **1.2 seconds** after the command it answers - measured on
        Clear: the daemon replied in 35 ms and the queue emptied at 1,268 ms,
        with LMS able to hand over all 467 rows in 27 ms. Nothing was slow;
        the panel was waiting to be told something it had just done.

        Only for commands this daemon issued. A change made anywhere else
        still arrives by the push, which is the only way to hear about it.
        """
        if self._on_queue is None or self._player_id is None:
            return
        async with aiohttp.ClientSession() as session:
            try:
                status = await self._rpc(
                    session, self._player_id, ["status", "-", 1, f"tags:{METADATA_TAGS}"]
                )
            except aiohttp.ClientError as exc:
                logger.info("lms: could not re-read the queue after our own change: %s", exc)
                return
            # The stamp is what `_report_queue_if_changed` compares against,
            # and LMS has already moved it - so this reads as a change and
            # the push that follows reads as none.
            await self._report_queue_if_changed(session, status.get("result", {}))

    async def _report_queue_if_changed(self, session, result: dict) -> None:
        """LMS's `playlist_timestamp` moves on a load, an add and a shuffle,
        and not on pause, skip or a power cycle (Finding 029, step 1a), so
        it says exactly when the queue is worth re-reading - a second query,
        because the metadata one asks for the current song alone."""
        if self._on_queue is None or self._player_id is None:
            return
        stamp = (_as_float(result.get("playlist_timestamp")), _as_int(result.get("playlist_cur_index")))
        if stamp == self._queue_stamp:
            return
        self._queue_stamp = stamp
        try:
            queued = await self._rpc(
                session,
                self._player_id,
                ["status", 0, await self._queue_limit(session), f"tags:{METADATA_TAGS}"],
            )
        except aiohttp.ClientError as exc:
            logger.warning("lms: could not read the queue: %s", exc)
            return
        queue = queued.get("result", {})
        items = tuple(
            TrackMetadata(
                # LMS's own track id for the row, so the rail can tell one
                # row from another without counting (ADR-0064).
                track_id=str(song["id"]) if song.get("id") is not None else None,
                title=song.get("title"),
                artist=song.get("artist"),
                album=song.get("album"),
                artwork=self._row_artwork(song),
                duration=_as_float(song.get("duration")),
                source_type="lms",
            )
            for song in queue.get("playlist_loop", [])
        )
        self._on_queue(
            Queue(
                items=items,
                index=_as_int(queue.get("playlist_cur_index")) or 0,
                name=queue.get("playlist_name"),
                id=_as_int(queue.get("playlist_id")),
                modified=bool(_as_int(queue.get("playlist_modified"))),
            )
        )

    def _row_artwork(self, song: dict) -> str | None:
        """A queue row's picture. **A stream's own artwork first** (George,
        2026-10-14: a Spotty playlist's queue showed one tower icon per
        track where Lyrion's own app shows covers): a Spotify or Qobuz track
        not yet played has a `coverid` whose cover is Lyrion's generic
        placeholder (`coverart: 0`), and its real picture is `artwork_url`,
        sized here through Lyrion's image proxy. A library track has no
        `artwork_url` and keeps its own cover."""
        url = (song.get("artwork_url") or "").strip()
        size = f"image_{ARTWORK_ROW}x{ARTWORK_ROW}_o.jpg"
        if url.startswith(("http://", "https://")):
            return f"{self._base}/imageproxy/{quote(url, safe='')}/{size}"
        if url.startswith("/imageproxy/"):
            return f"{self._base}{url.rpartition('/')[0]}/{size}"
        if url:
            return f"{self._base}/{url.lstrip('/')}"
        if song.get("coverid"):
            return f"{self._base}/music/{song['coverid']}/cover_{ARTWORK_ROW}x{ARTWORK_ROW}_o.jpg"
        return None

    def on_metadata_change(self, callback: Callable[[TrackMetadata], None]) -> None:
        """state.py hooks in here (Phase 3 criterion 1). Fired on every
        subscribed status push, not just power changes - the "status"
        query's own `subscribe:N` push-on-change behaviour (LMS-CLI.md)
        covers any player-state change, including a new track loading,
        which is exactly the edge criterion 6 needs to measure later.
        """
        self._on_metadata = callback

    def on_volume_change(self, callback: Callable[[int, int], None]) -> None:
        """ADR-0053: LMS's own volume, so the panel can show LMS's number
        rather than a second one derived from the DAC.

        **Not the dummy control.** squeezelite maps LMS's 0-100 onto that
        control through its own curve - measured, LMS 25 lands on dummy 27
        and LMS 10 and LMS 0 both land on 0 (Finding 046 §1) - so the
        control cannot say what LMS says. This does.
        """
        self._on_volume = callback

    def _report_volume(self, result: dict) -> None:
        """Every status push carries `mixer volume`, and LMS pushes one
        when the volume changes and nothing else does - measured at
        523-527 ms after the change (Finding 046 §8).

        That half-second is why `RemoteVolume.send` records what it sent
        rather than waiting for this: it is fast enough to follow somebody
        else's remote and far too slow to drag against.
        """
        value = _as_int(result.get("mixer volume"))
        if value is None or self._on_volume is None:
            return
        # LMS reports a *negative* volume while the player is muted, which
        # is its way of remembering the level to come back to. The sign is
        # not a level: it is the mute (ADR-0198 F8), and the level waits for
        # the unmute, which reports it again.
        unmuted = self.app_muted and value >= 0
        self._note_muted(value < 0)
        if value < 0 or (value == self._volume and not unmuted):
            return
        self._volume = value
        self._on_volume(value, VOLUME_STEPS)

    async def get_volume(self) -> int | None:
        """LMS's own volume, now, on its own 0-100.

        **The fast path** (ADR-0054 §2). squeezelite's write to the dummy
        control is the quickest signal that this player's volume moved - it
        arrives in 0.1 ms - but the value it writes is squeezelite's curve
        of LMS's number, not LMS's number. So the write is the event and
        this is the answer: one RPC, measured at 11.6-15.9 ms (Finding 046
        §2), against the 525 ms the status push takes (§8).
        """
        if self._player_id is None:
            return None
        try:
            async with aiohttp.ClientSession() as session:
                result = await self._rpc(session, self._player_id, ["mixer", "volume", "?"])
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            logger.warning("lms: volume read failed: %s", exc)
            return None
        value = _as_int((result.get("result") or {}).get("_volume"))
        if value is None:
            return None
        # Muted (negative): no level to play until the unmute (ADR-0198 F8).
        self._note_muted(value < 0)
        return None if value < 0 else value

    def on_mute_change(self, callback: Callable[[bool], None]) -> None:
        """ADR-0198 F8: told when a Lyrion app or Home Assistant mutes or
        unmutes this player."""
        self._on_mute = callback

    def _note_muted(self, muted: bool) -> None:
        if muted == self.app_muted:
            return
        self.app_muted = muted
        if self._on_mute is not None:
            self._on_mute(muted)

    async def set_volume(self, value: int) -> bool:
        """ADR-0053: the panel's position, on LMS's own scale.

        Through the server, not the mixer control: squeezelite's `-V` makes
        LMS's commands *reach* the control, and implements nothing in the
        other direction - measured, ten seconds and no change (Finding 046
        §3). Writing the control would leave LMS showing one number and the
        device at another, which is the defect this is here to remove.
        """
        return await self._command(["mixer", "volume", str(int(value))])

    def on_availability_change(self, callback: Callable[[bool], None]) -> None:
        """George's decision, 2026-09-12: "available" means the backend is
        reachable, independent of whether the player is powered on. True
        once the CometD handshake+subscribe succeeds, False while `run()`'s
        outer loop is in its retry sleep after losing the connection.
        """
        self._on_availability = callback

    def _report_metadata(self, result: dict) -> None:
        """`result` is a "status" query's JSON-RPC result, not the raw CLI
        tagged-parameter response LMS-CLI.md illustrates - JSON-RPC nests
        every per-song tag (title/artist/album/coverid/samplerate) inside
        `playlist_loop`, one entry per requested playlist item; player-level
        fields (power, mode, time, duration, current_title, remote) stay at
        the top level. Confirmed against community JSON-RPC examples, not
        against a live LMS server - **the playlist_loop nesting is not yet
        hardware-verified**, see HANDOFF.md.

        With `start="-"` and `itemsPerResponse=1` (every call site here),
        `playlist_loop` holds exactly the current song, so index 0 needs no
        cross-reference against `playlist_cur_index`.
        """
        song = (result.get("playlist_loop") or [{}])[0]
        if result.get("remote"):
            title, album, artwork = self._remote_fields(result, song)
            # A stream's artwork is whatever the station published; there is
            # no second size of it to ask for.
            small = None
        else:
            coverid = song.get("coverid")
            title, album = song.get("title"), song.get("album")
            artwork = (
                f"{self._base}/music/{coverid}/cover_{ARTWORK_SIZE}x{ARTWORK_SIZE}_o.jpg"
                if coverid
                else None
            )
            # **The same cover at row size** (ADR-0070), for the places that
            # draw 64px and were given the 500px one: the mini strip on every
            # library screen, and now playing's release tab. It is the size
            # the queue rows already ask for, so one cached picture serves
            # all three.
            small = (
                f"{self._base}/music/{coverid}/cover_{ARTWORK_ROW}x{ARTWORK_ROW}_o.jpg"
                if coverid
                else None
            )
        # LMS's `mode` is "play"/"pause"/"stop" (LMS-CLI.md's status query).
        # A powered-off player reports no mode at all, which is neither
        # playing nor paused - left as None rather than invented as
        # "stopped", since ADR-0027 makes deactivated a distinct state the
        # UI already learns about from `active`.
        transport = {"play": "playing", "pause": "paused", "stop": "stopped"}.get(
            result.get("mode")
        )
        # Recorded before the no-listener return: `play()` needs it either
        # way, and the volume bridge reads the transport (volume.py's
        # DummyMixerBridge: LMS's pause fade must not be mirrored).
        self._last_transport = transport
        # The `s` tag: LMS's own id for this track's artist, which is what
        # its artist-information plugin is keyed on (ADR-0040 §1). Kept here
        # rather than published in `TrackMetadata`, because it means nothing
        # to the other two renderers and nothing to the enrichment cache,
        # which is keyed on what a track *is* (ADR-0012).
        self._artist_id = _as_int(song.get("artist_id"))
        self._album_id = _as_int(song.get("album_id"))
        # ADR-0201: the track itself, a library file's only.
        self._track_id = None if result.get("remote") else _as_int(song.get("id"))
        if self._on_metadata is None:
            return
        self._on_metadata(
            TrackMetadata(
                title=title,
                artist=song.get("artist"),
                album=album,
                year=_as_year(song.get("year")),
                artwork=artwork,
                artwork_small=small,
                # LMS-CLI.md's songinfo table documents tag T ("samplerate")
                # as "in KHz", but its own worked example returns a raw Hz
                # value (44100 for 44.1kHz content) - a known doc/reality
                # mismatch. Confirmed Hz against George's server, 2026-10-02.
                sample_rate=int(song["samplerate"]) if "samplerate" in song else None,
                bit_depth=_as_int(song.get("samplesize")),
                file_type=song.get("type") if isinstance(song.get("type"), str) else None,
                position=_as_float(result.get("time")),
                duration=_as_float(result.get("duration")),
                source_type="lms",
                transport=transport,
                unavailable=_unavailable_controls(result),
                shuffle=_shuffle(result),
                repeat=REPEAT_FROM_LMS.get(_as_int(result.get("playlist repeat"))),
            )
        )

    def _remote_fields(self, result: dict, song: dict) -> tuple[str | None, str | None, str | None]:
        """Title, album line and artwork for a stream (ADR-0038 §8a, George
        2026-09-17): the song is the title and the station the album line.

        `current_title` is the station for TuneIn today, but has been blank
        (KissFM, Phase 6) and "Artist - Title" (2026-09-08), so it is used
        only where the song fields leave a gap. A Qobuz track through LMS is
        `remote` too and carries a real album, which wins. The `coverid`
        artwork of a stream is LMS's generic radio placeholder (Finding 029),
        so without an `artwork_url` there is none, and the panel shows its
        own pending glyph.
        """
        song_title = (song.get("title") or "").strip() or None
        station = (result.get("current_title") or "").strip() or None
        title = song_title or station
        album = (song.get("album") or "").strip() or None
        if album is None and station and song_title and song_title not in station:
            album = station
        artwork_url = (song.get("artwork_url") or "").strip()
        if not artwork_url:
            artwork = None
        elif artwork_url.startswith(("http://", "https://")):
            artwork = artwork_url
        else:
            artwork = f"{self._base}/{artwork_url.lstrip('/')}"
        return title, album, artwork

    async def _check_after_boot(self, session: aiohttp.ClientSession, sleep=asyncio.sleep) -> None:
        """**Pause what the server resumed, once squeezelite is connected**
        (ADR-0095 as amended 2026-09-29). A pause sent while squeezelite is
        still away is undone when it reconnects - the server restores what the
        player was doing when it dropped (measured). gexis-boot-hold keeps the
        DAC busy meanwhile, so squeezelite connects but cannot play; the marker
        this writes is what lets the hold go."""
        waited = 0.0
        try:
            while waited < BOOT_CHECK_S:
                status = (await self._rpc(session, self._player_id, ["status", "-", 1])).get("result", {})
                if status.get("player_connected"):
                    # The server sets it playing as the handshake completes;
                    # read again a moment later so that is what gets seen.
                    await sleep(1.0)
                    status = (await self._rpc(session, self._player_id, ["status", "-", 1])).get("result", {})
                    if status.get("mode") == "play":
                        await self._rpc(session, self._player_id, ["pause", 1])
                        logger.info("lms: the server resumed playback after the device started; paused it")
                    else:
                        logger.info("lms: nothing playing after the device started")
                    return
                await sleep(0.5)
                waited += 0.5
            logger.warning("lms: squeezelite did not connect within %.0f s of start; not checked", BOOT_CHECK_S)
        finally:
            mark_boot_checked(self._boot_marker)

    async def _rpc(self, session: aiohttp.ClientSession, player: str, command: list) -> dict:
        body = {"id": next(_id_counter), "method": "slim.request", "params": [player, command]}
        async with session.post(f"{self._base}/jsonrpc.js", json=body) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def _queue_limit(self, session: aiohttp.ClientSession) -> int:
        """How many queue rows to read: LMS's own `maxPlaylistLength`
        (ADR-0063).

        **Read once and kept.** It is a server preference someone sets and
        forgets, and this runs on every queue change. A restart re-reads it,
        which is the same cadence as the rest of this adapter's setup.

        `0` means no limit in LMS, and no limit is not a number to put in a
        request, so it becomes the ceiling - as does anything above it.
        """
        if self._max_queue is not None:
            return self._max_queue
        limit = QUEUE_LIMIT
        try:
            result = await self._rpc(session, "", ["pref", "maxPlaylistLength", "?"])
            said = (result.get("result") or {}).get("_p2")
            if said is not None:
                limit = int(said) or QUEUE_CEILING
        except (aiohttp.ClientError, TypeError, ValueError) as exc:
            # Not an error: an older server, or one that will not say. The
            # rail shows what it can rather than nothing.
            logger.info("lms: could not read maxPlaylistLength (%s), using %d", exc, limit)
        self._max_queue = max(1, min(limit, QUEUE_CEILING))
        if self._max_queue != limit:
            logger.info(
                "lms: maxPlaylistLength is %s; reading %d queue rows", limit, self._max_queue
            )
        return self._max_queue

    async def _resolve_player_id(self, session: aiohttp.ClientSession) -> str:
        """**Our player by this Pi's own addresses first, then by name.**
        squeezelite's player id is the MAC address of one of this Pi's
        network interfaces. A name is not an identity (George's bar player,
        2026-10-09): restored from guestpi's backup under the same name, the
        server listed two "GuestPi" - and a stale entry from the setup boot,
        under the cable's address, while our own squeezelite had not yet
        connected - and the first by name was taken, so Play went to a player
        that was not this one. A connected player with one of our addresses
        wins; while none is connected the lookup fails and is retried (the
        caller waits 5 s), rather than settling on a stale one. The name is the
        last resort, for a squeezelite given a MAC of its own."""
        result = await self._rpc(session, "", ["players", 0, 99])
        players = result.get("result", {}).get("players_loop", [])
        ours = {mac.lower() for mac in self._own_macs()}
        mine = [p for p in players if str(p.get("playerid", "")).lower() in ours]
        connected = [p for p in mine if p.get("connected") in (1, True, "1")]
        if connected:
            return connected[0]["playerid"]
        if mine:
            raise RuntimeError(
                f"lms: our player {mine[0]['playerid']} is listed but not connected yet"
            )
        named = [p for p in players if p.get("name") == self._player_name]
        named.sort(key=lambda p: p.get("connected") not in (1, True, "1"))
        if named:
            return named[0]["playerid"]
        raise RuntimeError(
            f"lms: no player of ours or named {self._player_name!r} found in {players!r}"
        )

    async def run(self, on_acquire, on_release) -> None:
        while True:
            try:
                await self._watch(on_acquire, on_release)
            except (aiohttp.ClientError, asyncio.TimeoutError, RuntimeError) as exc:
                logger.warning("lms: connection/subscription failed (%s), retrying in 5s", exc)
                if self._on_availability is not None:
                    self._on_availability(False)
                await asyncio.sleep(5)
            except Exception:  # noqa: BLE001 - keep watching regardless
                # **Anything else too** (code review, 2026-10-12): one empty or
                # malformed reply - `frames[0]` of nothing, a non-numeric
                # samplerate - ended the watch for the life of the process, in
                # silence, with the source still shown as available.
                logger.exception("lms: the watch failed unexpectedly, retrying in 5s")
                if self._on_availability is not None:
                    self._on_availability(False)
                await asyncio.sleep(5)

    async def _watch(self, on_acquire, on_release) -> None:
        reported_acquire = on_acquire

        def on_acquire() -> None:
            # **LMS taking the device cancels what a takeover still owed it**
            # (George, 2026-10-12, answer 9: "Take it back").
            self._power_off_owed = False
            self._acquisitions += 1
            reported_acquire()

        async with aiohttp.ClientSession() as session:
            if self._player_id is None:
                self._player_id = await self._resolve_player_id(session)
                logger.info("lms: resolved player %r to id %s", self._player_name, self._player_id)
            if self.server_id is None:
                await self._read_server_id(session)

            client_id = await self._cometd_handshake(session)
            response_channel = f"/{client_id}/slim/playerstatus/{self._player_id}"

            # Subscribe on the Bayeux side to the channel LMS will publish
            # status pushes to...
            await self._cometd_post(
                session,
                {
                    "channel": "/meta/subscribe",
                    "clientId": client_id,
                    "subscription": response_channel,
                    "id": str(next(_id_counter)),
                },
            )
            # ...then tell LMS, via its own request/response convention, to
            # start pushing this player's status to that channel.
            await self._cometd_post(
                session,
                {
                    "channel": "/slim/subscribe",
                    "clientId": client_id,
                    "data": {
                        "response": response_channel,
                        # "subscribe:0", not "subscribe:1" - LMS-CLI.md's
                        # own wording ("push on player change... the number
                        # indicates the interval between automatic
                        # generations in case nothing happened") means the
                        # digit is a heartbeat period, not an on/off flag.
                        # `subscribe:1` was pushing a fresh frame every
                        # second even when nothing changed - harmless
                        # before this file read anything but `power`, but
                        # once metadata (including a ticking `time`) was
                        # added to every push, that heartbeat alone made
                        # the WebSocket emit a new payload roughly once a
                        # second regardless of real activity. Found live,
                        # 2026-09-12, from George watching the raw output.
                        # `subscribe:0` keeps push-on-real-change (power,
                        # volume, track load - everything this adapter and
                        # criterion 6 depend on) and drops only the
                        # unconditional resend.
                        "request": [
                            self._player_id,
                            ["status", "-", 1, "subscribe:0", f"tags:{METADATA_TAGS}"],
                        ],
                    },
                    "id": str(next(_id_counter)),
                },
            )
            logger.info("lms: subscribed to %s", response_channel)
            if self._on_availability is not None:
                self._on_availability(True)

            # Seed with the player's *actual* current power state, so the
            # first push after connecting isn't read as a fresh edge. The
            # same trap as the old mode-based seeding: a subscription push
            # carries whatever the value currently is, not a statement that
            # it just changed, so starting from None made the first push
            # after any reconnect look like a transition and fire a real,
            # wrong acquisition.
            #
            # Watching `power` rather than `mode` is ADR-0027's acquisition
            # change, and it retires the 0.4s debounce that used to sit
            # here. That debounce existed because LMS's `mode` bounces to
            # "play" on its own while a player is paused for arbitration -
            # the spurious-reclaim problem in Findings 009/010 - which
            # meant re-confirming every edge with a second RPC and paying
            # 0.4s of latency on every genuine acquisition. `power` does
            # not bounce that way, so the whole mechanism goes.
            status = await self._rpc(
                session, self._player_id, ["status", "-", 1, f"tags:{METADATA_TAGS}"]
            )
            result = status.get("result", {})
            last_power = result.get("power")
            #: The transport last seen on the connected player, for a play
            #: while a power-off is owed (below).
            last_mode = result.get("mode") if result.get("player_connected", 1) else None
            self._report_metadata(result)
            self._report_volume(result)
            self._report_sync(result)
            await self._report_queue_if_changed(session, result)

            # If the player is *already* on when we start watching, it has
            # already met this adapter's acquisition condition - so say so,
            # rather than leaving the supervisor believing nobody holds the
            # device. Without this, the first takeover after a daemon start
            # would find no outgoing renderer to release and hand Spotify a
            # device squeezelite was still holding, which is precisely the
            # race ADR-0027 exists to win. The old base-slot model dodged
            # this by assuming LMS was current at all times; with the base
            # slot gone the startup state has to be read, not assumed.
            empty = _as_int(result.get("playlist_tracks")) == 0 and result.get("mode") != "play"
            if last_power and self._power_off_owed:
                await self._pay_power_off(session)
            elif last_power and empty:
                # **On with nothing to play is not taken** (George,
                # 2026-10-18: "Lyrion client shouldn't just take over by
                # itself"). A player that first meets a new Lyrion server -
                # the player's own, installed by part 2 - comes up on with
                # an empty playlist, and the panel opened an empty Now
                # Playing. It is switched off in Lyrion instead, as nobody
                # chose it; a power-on or a play from then is the listener's.
                logger.info("lms: player on at startup with nothing to play - switched off, not taken")
                try:
                    await self._rpc(session, self._player_id, ["power", "0"])
                except Exception as exc:  # noqa: BLE001 - not taking it is what matters
                    logger.info("lms: could not switch the idle player off (%s)", exc)
                last_power = 0
                on_release()
            elif last_power:
                logger.info("lms: player already powered on at startup (acquisition)")
                on_acquire()
            else:
                self._power_off_owed = False
                # **And off is said too** (code review, 2026-10-12): a player
                # powered off while the connection was down produced no edge
                # this loop could see, and LMS stayed active - its old track
                # on the panel - until something else took over. Ignored by
                # the supervisor unless LMS is the active renderer, so a cold
                # start with the player off costs nothing.
                on_release()
            if boot_check_due(self._boot_marker):
                await self._check_after_boot(session)

            while True:
                frames = await self._cometd_post(
                    session,
                    {
                        "channel": "/meta/connect",
                        "clientId": client_id,
                        "connectionType": "long-polling",
                        "id": str(next(_id_counter)),
                    },
                    timeout=aiohttp.ClientTimeout(total=90),
                )
                for frame in frames:
                    if frame.get("channel") != response_channel:
                        continue
                    data = frame.get("data") or {}
                    # Every push is a fresh full status result (the
                    # subscribed request carries the same tags as the seed
                    # query above), so this is the edge criterion 6 will
                    # measure later - not just power changes.
                    self._report_metadata(data)
                    self._report_volume(data)
                    self._report_sync(data)
                    # The queue changes far more often than power does, and
                    # every one of those changes arrives here rather than at
                    # the seed query above: a queue read only at subscribe
                    # time showed the rail a queue that could never grow
                    # (George, 2026-09-18 - two albums added, LMS had 27
                    # tracks, the panel still showed 1). The timestamp gate
                    # inside keeps this to one extra RPC per actual change.
                    await self._report_queue_if_changed(session, data)
                    power = data.get("power")
                    if power is None:
                        continue
                    if not power:
                        self._power_off_owed = False
                    mode = data.get("mode")
                    connected = bool(data.get("player_connected", 1))
                    deliberate_play = (power and last_power and mode == "play"
                                       and last_mode not in (None, "play") and connected)
                    if mode is not None:
                        last_mode = mode if connected else None
                    if deliberate_play and self._power_off_owed:
                        # **Play on a player still on because a takeover's
                        # power-off never reached it** (George, 2026-10-12,
                        # answer 9: "Take it back"): LMS takes the device as it
                        # would from off. There is no power-on edge to say so,
                        # so the play does. Only a play from a pause or stop
                        # seen on the connected player: LMS carrying on to a
                        # squeezelite that reconnects after the ladder is not
                        # the listener's play.
                        logger.info("lms: played on the still-on player (acquisition; the owed power-off is cancelled)")
                        on_acquire()
                    elif deliberate_play and self._nothing_holds_the_device():
                        # **Play on a player already on, while nothing holds
                        # the device** (sofapi, 2026-11-15): Lyrion's sync
                        # keeps a group's players on, so after the group
                        # ended there was no power-on edge; Lyrion played
                        # and the screen showed every source waiting. Only
                        # while the device is free: nothing is taken from
                        # another source this way.
                        logger.info("lms: played on the player, already on, while nothing held the device (acquisition)")
                        on_acquire()
                    elif power and not last_power:
                        # ADR-0027: activating the player is the
                        # acquisition. Play is a separate intention
                        # afterwards - if the user left it playing, the
                        # resume is replayed in device_freed() below,
                        # once the device is actually free.
                        logger.info("lms: player powered on (acquisition)")
                        on_acquire()
                    elif last_power and not power:
                        # Either the user deactivated the player, or this
                        # is the echo of our own release. The supervisor
                        # tells them apart by whether we are still the
                        # active renderer - see Supervisor.relinquish.
                        logger.info("lms: player powered off")
                        await self._note_position_if_unset(session)
                        on_release()
                    last_power = power

    async def _note_position_if_unset(self, session: aiohttp.ClientSession) -> None:
        """Record where the track was, for a power-off we did not make.

        `release()` captures this for a takeover, but the user deactivating
        the player themselves never goes through `release()` - and that is
        the more ordinary action, now that ADR-0027 makes deactivation a
        normal part of using the thing. Without this, pressing play
        afterwards restarts the track from zero with nothing recorded to
        put it back, which is exactly what George hit on 2026-09-12
        (log: `player powered off` with no preceding `paused and powered
        off at Xs`, then a return with no seek).

        Only fills a gap: if `release()` already recorded a position, that
        one is better - it was read *before* the pause, and it carries the
        play/pause state with it, which a powered-off player no longer
        reports. Deliberately does not touch `_resume_playing`: for a
        user's own deactivation LMS restores the transport state natively
        on power-on, so there is nothing for us to impose.
        """
        if self._resume_position is not None or self._player_id is None:
            return
        try:
            status = await self._rpc(session, self._player_id, ["status", "-", 1])
            position = status.get("result", {}).get("time")
        except aiohttp.ClientError as exc:
            logger.warning("lms: could not read the position at deactivation: %s", exc)
            return
        if isinstance(position, (int, float)):
            self._resume_position = float(position)
            self._resume_timestamp = _as_float(status.get("result", {}).get("playlist_timestamp"))
            self._resume_index = _as_int(status.get("result", {}).get("playlist_cur_index"))
            logger.info("lms: noted position %.1fs at deactivation", self._resume_position)

    async def _cometd_handshake(self, session: aiohttp.ClientSession) -> str:
        frames = await self._cometd_post(
            session,
            {
                "channel": "/meta/handshake",
                "version": "1.0",
                "supportedConnectionTypes": ["long-polling"],
                "id": str(next(_id_counter)),
            },
        )
        frame = frames[0]
        if not frame.get("successful"):
            raise RuntimeError(f"lms: CometD handshake failed: {frame}")
        return frame["clientId"]

    async def _cometd_post(self, session, message: dict, timeout=None) -> list:
        kwargs = {"timeout": timeout} if timeout else {}
        async with session.post(f"{self._base}/cometd", json=[message], **kwargs) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def activate(self) -> bool:
        """Power the player on — Phase 4 criterion 7's control.

        **This is the first `power 1` this project has ever sent.**
        ADR-0027 recorded the asymmetry deliberately: "we only ever power
        *off*, and only as part of a takeover; we never power on", which is
        what makes provenance tracking unnecessary there — there is no user
        action we could accidentally undo. That reasoning is unchanged by
        this method, because this *is* the user's action, arriving from
        their own UI rather than being synthesised by arbitration.

        No `on_acquire()` is fired here. The CometD watch in `_watch` sees
        `power` go true and reports the acquisition through exactly the
        same path as the phone app doing it (measured at 0.52s to push,
        Finding 018) — this method deliberately does not shortcut that, so
        there is one acquisition path rather than two that can disagree.
        """
        if self._player_id is None:
            logger.warning("lms: activate() with no resolved player id")
            return False
        async with aiohttp.ClientSession() as session:
            try:
                await self._rpc(session, self._player_id, ["power", 1])
                logger.info("lms: activated (power 1) on request")
                return True
            except aiohttp.ClientError as exc:
                logger.warning("lms: activate failed: %s", exc)
                return False

    async def play(self) -> bool:
        """ADR-0037. `pause 0` resumes a paused player where it stopped; a
        stopped one has nothing to resume and needs `play` (Finding 028)."""
        return await self._command(["pause", 0] if self._last_transport == "paused" else ["play"])

    async def pause(self) -> bool:
        return await self._command(["pause", 1])

    async def next(self) -> bool:
        return await self._command(["button", "jump_fwd"])

    async def shuffle(self, on: bool) -> bool:
        return await self._command(["playlist", "shuffle", 1 if on else 0], read_back=True)

    async def repeat(self, mode: str) -> bool:
        return await self._command(
            ["playlist", "repeat", REPEAT_TO_LMS[mode]], read_back=True
        )

    async def seek(self, position: float) -> bool:
        """ADR-0164 C2: `time`, the same command a release uses to put the
        position back."""
        return await self._command(["time", f"{position:.2f}"])

    async def previous(self) -> bool:
        """`jump_rew`, not `playlist index -1`: the index always goes back a
        whole track, while the button restarts the track unless it is near
        its start - what LMS's own apps do (Finding 028)."""
        return await self._command(["button", "jump_rew"])

    async def _command(self, command: list, *, read_back: bool = False) -> bool:
        """A user's transport command. Like `activate()`, it reports nothing
        itself: the CometD watch sees the result, so there is one path by
        which state changes, whoever caused them.

        **`read_back` asks once, for the toggles** (ADR-0072). Shuffle and
        repeat draw their own state, and LMS's push takes about 560 ms to
        say what it now is - so the fill arrived long after the finger. This
        is not an optimistic guess: it is LMS's own answer, read through the
        same `_report_metadata` the push uses, and the push that follows
        says the same thing.

        Not for play, pause, next or previous: a status read straight after
        a skip can catch LMS between tracks, and those have not been
        measured as late.
        """
        if self._player_id is None:
            logger.warning("lms: %s with no resolved player id", command)
            return False
        async with aiohttp.ClientSession() as session:
            try:
                await self._rpc(session, self._player_id, command)
            except aiohttp.ClientError as exc:
                logger.warning("lms: %s failed: %s", command, exc)
                return False
            if read_back:
                try:
                    status = await self._rpc(
                        session, self._player_id, ["status", "-", 1, f"tags:{METADATA_TAGS}"]
                    )
                    self._report_metadata(status.get("result", {}))
                except aiohttp.ClientError as exc:
                    # The push will bring it in half a second either way.
                    logger.info("lms: could not read back after %s: %s", command, exc)
        logger.info("lms: %s on request", command)
        return True

    async def release(self) -> bool:
        """ADR-0027: record the transport state, pause, then power off.

        The pause is not redundant with the power-off, and the order
        matters. Powering off a *playing* player makes LMS restore it as
        playing when it comes back, which fires squeezelite's ALSA open
        58ms later - long before we are told anything - against a device
        the incoming renderer has not released yet. That attempt fails and
        squeezelite then waits out a fixed, untunable 5s retry tick.
        Pausing first means the player is restored *paused*, makes no
        attempt at all, and its first open lands on a free device
        (0.07-0.17s measured, against 1.98s). `device_freed` below puts the
        playing state back.
        """
        if self._player_id is None:
            return False
        # **Shielded** (code review, 2026-10-12): the supervisor gives this
        # two seconds and then cancels it. An LMS slow to answer had the call
        # cut between the pause and the power-off, and the player stayed on
        # while another renderer held the device - after which LMS could not
        # be acquired at all, because only a power-on edge does that. The
        # supervisor still moves on at two seconds; the power-off lands when
        # LMS answers.
        return await asyncio.shield(self._pause_and_power_off())

    async def _pause_and_power_off(self) -> bool:
        acquisitions = self._acquisitions
        async with aiohttp.ClientSession() as session:
            try:
                status = await self._rpc(session, self._player_id, ["status", "-", 1])
                result = status.get("result", {})
                self._resume_playing = result.get("mode") == "play"
                position = result.get("time")
                self._resume_position = (
                    float(position) if isinstance(position, (int, float)) else None
                )
                self._resume_timestamp = _as_float(result.get("playlist_timestamp"))
                self._resume_index = _as_int(result.get("playlist_cur_index"))
                await self._rpc(session, self._player_id, ["pause", 1])
                if self._acquisitions != acquisitions:
                    # Late, and LMS has taken the device back since (George,
                    # 2026-10-12): its player is not turned off under it.
                    logger.info("lms: taken back during a slow release; not powered off")
                    return False
                await self._rpc(session, self._player_id, ["power", 0])
                logger.info(
                    "lms: paused and powered off at %s (will resume playing: %s)",
                    "?" if self._resume_position is None else f"{self._resume_position:.1f}s",
                    self._resume_playing,
                )
                return True
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                if self._acquisitions != acquisitions:
                    # LMS took the device back while this was failing: nothing
                    # is owed (George, 2026-10-12, answer 9).
                    logger.warning("lms: pause/power-off failed, but LMS has the device again: %s", exc)
                    return False
                logger.warning("lms: pause/power-off failed, owed until LMS is back: %s", exc)
                self._power_off_owed = True
                return False

    async def _pay_power_off(self, session: aiohttp.ClientSession) -> None:
        """The takeover's pause and power-off, sent late - in that order, for
        the reason `release()` gives."""
        self._power_off_owed = False
        try:
            await self._rpc(session, self._player_id, ["pause", 1])
            await self._rpc(session, self._player_id, ["power", 0])
            logger.info("lms: back; paused and powered off as the takeover asked")
        except aiohttp.ClientError as exc:
            logger.warning("lms: the owed power-off failed again: %s", exc)

    async def device_freed(self) -> None:
        """ADR-0027: put back what `release()` recorded - the transport state,
        and the position if LMS threw it away.

        Called by the supervisor on the *incoming* adapter once the outgoing
        renderer's release is confirmed, which is exactly when squeezelite can
        actually open the device.

        Only ever sends `play` for a player that was playing when it lost the
        device; one the user left paused comes back paused and gets nothing
        (George, 2026-09-12: the transport state on return is whatever the
        user left, never something we impose). The position correction is
        separate and *not* conditional on that flag, because LMS's
        auto-power-on restarts from zero whichever state the player was in.

        Neither is put back onto different content. LMS changes the queue's
        `playlist_timestamp` on every load, and on an add or a shuffle, but
        not on pause, skip, repeat or a power cycle (Finding 029). A load
        made while another renderer held the device - which is also what
        brings LMS back - was otherwise seeked to the old content's
        position. An edit while away loses the position too; George chose
        that over any chance of seeking into content just picked
        (2026-09-17, rule A).

        **Nor onto another track of the same queue** (code review,
        2026-10-12). Next, previous and a jump within the queue leave the
        timestamp alone, so track 7 picked in the Lyrion app while Spotify
        played was seeked to where track 3 had been released. The track's
        place in the queue is compared as well; an LMS that does not report
        it is compared on the timestamp alone, as before.
        """
        resume_playing = self._resume_playing
        resume_position = self._resume_position
        resume_timestamp = self._resume_timestamp
        resume_index = self._resume_index
        self._resume_playing = False
        self._resume_position = None
        self._resume_timestamp = None
        self._resume_index = None
        if self._player_id is None:
            return
        # **What the user asked for, where they have asked** (ADR-0022's
        # `restore_transport`). Anything but the two explicit answers is
        # ADR-0027's rule, including a reading that fails.
        wanted = None
        if self._restore_transport is not None:
            try:
                wanted = self._restore_transport()
            except Exception as exc:
                logger.info("lms: could not read restore_transport (%s)", exc)
        resume_playing = {
            RESTORE_ALWAYS_PLAY: True,
            RESTORE_ALWAYS_PAUSE: False,
        }.get(wanted, resume_playing)
        if not resume_playing and resume_position is None:
            return
        async with aiohttp.ClientSession() as session:
            try:
                status = await self._rpc(session, self._player_id, ["status", "-", 1])
                result = status.get("result", {})
                timestamp = _as_float(result.get("playlist_timestamp"))
                if timestamp != resume_timestamp:
                    logger.info(
                        "lms: queue changed since it was released (playlist_timestamp %s -> %s), "
                        "not restoring the old position or play state",
                        resume_timestamp,
                        timestamp,
                    )
                    return
                index = _as_int(result.get("playlist_cur_index"))
                if None not in (index, resume_index) and index != resume_index:
                    logger.info(
                        "lms: another track since it was released (index %s -> %s), "
                        "not restoring the old position or play state",
                        resume_index,
                        index,
                    )
                    return
                if resume_playing and result.get("mode") != "play":
                    await self._rpc(session, self._player_id, ["play"])
                    logger.info("lms: resumed playback the takeover interrupted")

                position = result.get("time")
                if (
                    resume_position is not None
                    and isinstance(position, (int, float))
                    and abs(position - resume_position) > RESUME_POSITION_TOLERANCE_S
                ):
                    await self._rpc(
                        session, self._player_id, ["time", f"{resume_position:.2f}"]
                    )
                    # Deliberately does not claim *why* the position was
                    # wrong. Two different things put it there - LMS
                    # restarting the track from zero on its own
                    # auto-power-on, and LMS briefly reporting
                    # position+away_duration from a stale anchor while
                    # squeezelite catches up - and one reading cannot tell
                    # them apart. Both are corrected the same way, so log
                    # the observation rather than an inference.
                    logger.info(
                        "lms: position was %.1fs, seeked back to the %.1fs it was released at",
                        position,
                        resume_position,
                    )
            except aiohttp.ClientError as exc:
                logger.warning("lms: restoring playback after release failed: %s", exc)

    async def signal_stop(self, force: bool) -> None:
        # Ignores `force` on purpose - see the class-level comment.
        # SIGTERM is a no-op against squeezelite ever coming back on its
        # own, so both ladder rungs use SIGKILL. The second call, if the
        # ladder ever reaches it, is a harmless no-op against an
        # already-dead process. restart_after_release was tried and
        # reverted here the same day - see the class-level comment;
        # Restart=on-failure is what brings squeezelite back again now.
        kill_unit(UNIT_NAME, force=True)
