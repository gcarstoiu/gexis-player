# SPDX-License-Identifier: GPL-3.0-or-later
"""**The song's waveform** (ADR-0201): how loud a track of Lyrion's library is
from start to end, for the progress bar.

`mpv` reads the file from Lyrion and hands back samples on a pipe; 400 values
are made from them and kept. The playing track first, then the next one in the
queue. Everything here is a nicety: whatever fails, the screens have the plain
bar, and playback is never told.
"""
from __future__ import annotations

import array
import asyncio
import contextlib
import hashlib
import logging
import math
import os
import pwd
import re
import sqlite3
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_PATH = Path("/var/lib/gexis-core/waveforms.db")
#: Values a song, 0 to 100.
POINTS = 400
#: The samples asked of mpv: mono, signed 16 bits, native order.
RATE = 11025
#: Samples in one measured block, 23 ms: 400 values from a song of 10 s.
BLOCK = 256
READ = 64 * 1024
#: Internet radio's account (ADR-0180): mpv never runs as the core's root.
ACCOUNT = "gexis-radio"
#: After a song starts, before it is read: skipping through reads nothing.
SETTLE_S = 0.5
#: Before the next song in the queue is read, clear of this one's start.
NEXT_AFTER_S = 5.0
#: A decode is given a tenth of the song's length, and at least this.
TIMEOUT_S = 120.0
#: Decoded less of the song than this share: the connection was cut.
WHOLE = 0.95
#: Tries for a song in one session.
TRIES = 2
#: Songs kept, about 0.5 KB each.
KEEP = 50_000
#: A kept song's last use is written again only after this long.
USED_AGAIN_S = 86400.0

_CUE = re.compile(r"^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)?$")


class Unreadable(Exception):
    """The song gave no waveform."""


@dataclass(frozen=True)
class Song:
    """What Lyrion says of a track's file."""

    key: str
    #: Where it lies in the file, seconds: a cue sheet's track.
    start: float | None = None
    end: float | None = None
    duration: float | None = None


def _seconds(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def song_of(result: dict) -> Song | None:
    """The file behind a `songinfo` answer; None where there is none (a
    stream) or its address is not understood."""
    said: dict = {}
    for item in result.get("songinfo_loop") or ():
        if isinstance(item, dict):
            said.update(item)
    url = said.get("url")
    if not isinstance(url, str) or not url.lower().startswith("file://"):
        return None
    start = end = None
    _file, mark, place = url.partition("#")
    if mark:
        found = _CUE.match(place)
        if found is None:
            return None
        start = float(found[1])
        end = float(found[2]) if found[2] else None
        if end is not None and end <= start:
            return None
    stamp = "\n".join(str(said.get(k) or "") for k in ("modificationTime", "filesize"))
    key = hashlib.sha256(f"{url}\n{stamp}".encode("utf-8", "surrogatepass")).hexdigest()[:32]
    return Song(key=key, start=start, end=end, duration=_seconds(said.get("duration")))


class Loudness:
    """Samples in, `POINTS` values out; holds one number a block."""

    def __init__(self) -> None:
        self._energy = array.array("d")
        self._rest = b""

    def feed(self, data: bytes) -> None:
        data = self._rest + data
        size = BLOCK * 2
        whole = len(data) // size * size
        self._rest = data[whole:]
        samples = memoryview(data)[:whole].cast("h")
        for at in range(0, len(samples), BLOCK):
            block = samples[at:at + BLOCK]
            self._energy.append(math.sumprod(block, block) / BLOCK)

    @property
    def seconds(self) -> float:
        return (len(self._energy) * BLOCK + len(self._rest) // 2) / RATE

    def values(self) -> list[int]:
        """Empty with nothing fed; all 0 for silence."""
        count = len(self._energy)
        if not count:
            return []
        levels = []
        for i in range(POINTS):
            first = i * count // POINTS
            last = max(first + 1, (i + 1) * count // POINTS)
            levels.append(math.sqrt(math.fsum(self._energy[first:last]) / (last - first)))
        top = max(levels)
        return [round(level / top * 100) if top else 0 for level in levels]


def valid(body) -> bool:
    """Whether another player's `/waveform` answer is one."""
    values = body.get("values") if isinstance(body, dict) else None
    return (isinstance(values, list) and len(values) == POINTS and isinstance(body.get("key"), str)
            and all(type(v) is int and 0 <= v <= 100 for v in values))


def command(url: str, song: Song) -> list[str]:
    place = []
    if song.start is not None:
        place.append(f"--start={song.start:.3f}")
    if song.end is not None:
        place.append(f"--end={song.end:.3f}")
    return ["nice", "-n", "19", "mpv", "--no-config", "--load-scripts=no", "--ytdl=no",
            "--no-terminal", "--no-video", "--cache=no", "--network-timeout=15",
            "--ao=pcm", "--ao-pcm-waveheader=no", "--ao-pcm-file=/dev/stdout",
            f"--audio-samplerate={RATE}", "--audio-channels=mono", "--audio-format=s16",
            *place, "--", url]


def _account() -> tuple[int, int] | None:
    """Radio's account, where the core is root and it exists."""
    if os.geteuid() != 0:
        return None
    try:
        entry = pwd.getpwnam(ACCOUNT)
    except KeyError:
        return None
    return entry.pw_uid, entry.pw_gid


async def _start(argv: list[str]):
    """mpv running, and what it writes. It opens its output by name, which
    for a pipe asks who owns it: so the pipe is its account's."""
    account = _account()
    read, write = os.pipe()
    try:
        who = {}
        if account is not None:
            os.fchown(write, *account)
            who = {"user": account[0], "group": account[1], "extra_groups": []}
        process = await asyncio.create_subprocess_exec(
            *argv, stdin=asyncio.subprocess.DEVNULL, stdout=write,
            stderr=asyncio.subprocess.DEVNULL, **who)
    except BaseException:
        os.close(read)
        raise
    finally:
        os.close(write)
    reader = asyncio.StreamReader(limit=READ)
    pipe = os.fdopen(read, "rb", 0)
    transport, _ = await asyncio.get_running_loop().connect_read_pipe(
        lambda: asyncio.StreamReaderProtocol(reader), pipe)
    return process, reader, transport


async def decode(url: str, song: Song, *, start=_start) -> list[int]:
    """The song's values. Raises `Unreadable`; a cancelled call stops mpv."""
    length = song.duration
    if song.end is not None:
        length = song.end - (song.start or 0.0)
    try:
        process, reader, transport = await start(command(url, song))
    except OSError as exc:
        raise Unreadable(f"mpv did not start: {exc}") from exc
    loudness = Loudness()
    try:
        async with asyncio.timeout(max(TIMEOUT_S, (length or 0.0) / 10)):
            while data := await reader.read(READ):
                loudness.feed(data)
            code = await process.wait()
    except TimeoutError as exc:
        raise Unreadable("mpv took too long") from exc
    finally:
        transport.close()
        if process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()
    values = loudness.values()
    if code != 0 or not values:
        raise Unreadable(f"mpv ended with {code}, {loudness.seconds:.0f} s read")
    if length and loudness.seconds < length * WHOLE:
        raise Unreadable(f"{loudness.seconds:.0f} s of {length:.0f} s read")
    return values


class Store:
    """The waveforms kept, by `Song.key`."""

    _SCHEMA = "CREATE TABLE IF NOT EXISTS waveform (key TEXT PRIMARY KEY, points BLOB NOT NULL, used_at REAL NOT NULL)"

    def __init__(self, path: Path | str = DEFAULT_PATH, *, keep: int = KEEP, clock=time.time) -> None:
        self._keep = keep
        self._clock = clock
        try:
            if str(path) != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            self._db = self._open(path)
        except (OSError, sqlite3.Error) as exc:
            # A file that is no database any more holds nothing worth more
            # than working it out again.
            logger.warning("waveform: %s could not be used (%s); kept until the core restarts", path, exc)
            self._db = self._open(":memory:")

    def _open(self, path) -> sqlite3.Connection:
        db = sqlite3.connect(path)
        try:
            db.execute(self._SCHEMA)
            db.commit()
        except sqlite3.Error:
            db.close()
            raise
        return db

    def get(self, key: str) -> list[int] | None:
        try:
            row = self._db.execute("SELECT points, used_at FROM waveform WHERE key = ?", (key,)).fetchone()
            if row is None or len(row[0]) != POINTS:
                return None
            now = self._clock()
            if abs(now - row[1]) > USED_AGAIN_S:
                self._db.execute("UPDATE waveform SET used_at = ? WHERE key = ?", (now, key))
                self._db.commit()
            return list(row[0])
        except sqlite3.Error as exc:
            logger.info("waveform: could not read what is kept: %s", exc)
            return None

    def put(self, key: str, values: list[int]) -> None:
        try:
            self._db.execute("INSERT OR REPLACE INTO waveform VALUES (?, ?, ?)", (key, bytes(values), self._clock()))
            over = self._db.execute("SELECT COUNT(*) FROM waveform").fetchone()[0] - self._keep
            if over > 0:
                self._db.execute("DELETE FROM waveform WHERE key IN "
                                 "(SELECT key FROM waveform ORDER BY used_at LIMIT ?)", (over,))
            self._db.commit()
        except sqlite3.Error as exc:
            with contextlib.suppress(sqlite3.Error):
                self._db.rollback()
            logger.info("waveform: could not keep one: %s", exc)


def _track(value) -> str | None:
    """A library track's id: digits only, as it goes into an address. A
    stream's is negative."""
    text = str(value) if value is not None else ""
    return text if text.isascii() and text.isdigit() else None


def _named(metadata) -> tuple | None:
    return metadata and (metadata.artist, metadata.album, metadata.title)


class Waveforms:
    """Follows what Lyrion plays. `follow` is a state subscriber; `run` the
    one worker."""

    def __init__(self, *, rpc: Callable[[list], Awaitable[dict]], base_url: Callable[[], str],
                 current: Callable[[], object], publish: Callable[[object, str | None], None],
                 enabled: Callable[[], bool], store: Store | None = None,
                 decode: Callable[[str, Song], Awaitable[list[int]]] = decode,
                 sleep=asyncio.sleep) -> None:
        self._rpc = rpc
        self._base_url = base_url
        self._current = current
        self._publish = publish
        self._enabled = enabled
        self._store = store if store is not None else Store()
        self._decode = decode
        self._sleep = sleep
        #: The playing track and the next one, by Lyrion's id.
        self._playing: str | None = None
        self._next: str | None = None
        #: The playing track's metadata, which the published key goes with.
        self._metadata = None
        #: Of those two: the key of each one's values, or None once given up.
        self._settled: dict[str, str | None] = {}
        self._values: dict[str, list[int]] = {}
        #: Failures by key, this session.
        self._failed: dict[str, int] = {}
        self._wake = asyncio.Event()

    def follow(self, state) -> None:
        """`state` is this player's own (`StateStore.own`), not a leader's."""
        playing = after = None
        if state.active == "lms" and self._enabled():
            playing = _track(self._current())
            queue = state.queue
            if playing is not None and queue is not None and 0 <= queue.index < len(queue.items):
                # The queue is read after the track changes: until it names
                # this track, what follows it is not known.
                here = queue.items[queue.index].track_id
                if here == playing and queue.index + 1 < len(queue.items):
                    after = _track(queue.items[queue.index + 1].track_id)
        if after == playing:
            after = None
        said = playing != self._playing
        if playing is not None:
            # The published key goes with the title, which can come later.
            said = said or _named(state.metadata) != _named(self._metadata)
            self._metadata = state.metadata
        if (playing, after) == (self._playing, self._next):
            if said:
                asyncio.get_running_loop().call_soon(self._tell)
            return
        self._playing, self._next = playing, after
        self._settled = {track: key for track, key in self._settled.items() if track in (playing, after)}
        self._values = {key: self._values[key] for key in self._settled.values() if key in self._values}
        if said:
            # Not from inside the store's own notification.
            asyncio.get_running_loop().call_soon(self._tell)
        self._wake.set()

    def values(self, key: str) -> list[int] | None:
        return self._values.get(key)

    def _tell(self) -> None:
        if self._metadata is not None:
            self._publish(self._metadata, self._settled.get(self._playing) if self._playing else None)

    def _pick(self) -> str | None:
        return next((t for t in (self._playing, self._next) if t is not None and t not in self._settled), None)

    async def run(self) -> None:
        while True:
            self._wake.clear()
            track = self._pick()
            if track is None:
                await self._wake.wait()
                continue
            job = asyncio.ensure_future(self._make(track))
            try:
                await self._attend(track, job)
            finally:
                if not job.done():
                    job.cancel()
                await asyncio.gather(job, return_exceptions=True)

    async def _attend(self, track: str, job: asyncio.Future) -> None:
        """Until the job ends, or another song comes before its own."""
        while not job.done():
            waking = asyncio.ensure_future(self._wake.wait())
            try:
                await asyncio.wait({job, waking}, return_when=asyncio.FIRST_COMPLETED)
            finally:
                waking.cancel()
            self._wake.clear()
            if not job.done() and self._pick() != track:
                return

    async def _make(self, track: str) -> None:
        key = None
        try:
            key = await self._key(track)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - never playback's problem
            logger.info("waveform: %s", exc)
        if track not in (self._playing, self._next):
            return
        self._settled[track] = key
        if track == self._playing:
            self._tell()

    async def _key(self, track: str) -> str | None:
        """The key of the track's values, worked out if they are not kept."""
        song = song_of(await self._rpc(["songinfo", 0, 100, f"track_id:{track}", "tags:ufnd"]))
        if song is None:
            return None
        values = self._store.get(song.key)
        if values is None:
            if self._failed.get(song.key, 0) >= TRIES:
                return None
            waited = 0.0
            while waited < (SETTLE_S if track == self._playing else NEXT_AFTER_S):
                await self._sleep(SETTLE_S)
                waited += SETTLE_S
            began = time.monotonic()
            try:
                values = await self._decode(f"{self._base_url()}/music/{track}/download", song)
            except Unreadable:
                self._failed[song.key] = self._failed.get(song.key, 0) + 1
                raise
            logger.info("waveform: made in %.1f s", time.monotonic() - began)
            self._store.put(song.key, values)
        self._values[song.key] = values
        return song.key

    def refresh(self, state) -> None:
        """The setting changed."""
        if self._playing is not None and self._enabled():
            return  # one look for the other
        self._playing = self._next = None
        self._settled = {}
        self._values = {}
        if self._metadata is not None:
            self._publish(self._metadata, None)
        self._wake.set()
        self.follow(state)
