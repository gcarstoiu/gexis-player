# SPDX-License-Identifier: GPL-3.0-or-later
"""The enrichment service (ADR-0012, ADR-0040): what a track is, beyond what
the renderer said.

**Additive only.** Nothing here ever replaces renderer-supplied text. A fuzzy
match on messy AVRCP strings will sometimes be wrong, and a screen that lies
about what is playing is worse than one that says less (ADR-0012).

**Keyed on (artist, album, title, duration)**, never on LMS ids: a full
rescan renumbers every album and artist id (Finding 029), and the same track
played over Bluetooth has no LMS id at all.

**Three outcomes, not two.** Measured in Finding 036: MusicBrainz's search
answered `503 "the web server is currently busy"` for 4 of 9 searches while
lookups by id answered 4 of 4. ADR-0012 says to cache negative results so an
unmatched track is not re-queried on every play - but if a busy server's 503
lands in that cache, an album loses its enrichment permanently because the
server was busy once. So:

- `FOUND` - cached until the cache is cleared.
- `MISSING` - the provider answered, and has nothing. Cached, for
  `MISSING_TTL_S`, because the answer may change when a provider gains data.
- `UNAVAILABLE` - the provider could not be asked, or could not answer.
  **Never cached**, retried no sooner than `RETRY_AFTER_S`.

Nothing here touches the network; providers do (`providers.py`). This module
decides who to ask, how often, what to believe and what to remember.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import sqlite3
import threading
import time
import unicodedata
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path

logger = logging.getLogger("gexis_core.enrichment")

DEFAULT_PATH = Path("/var/lib/gexis-core/enrichment.db")

#: How long a provider's "I have nothing for this" is believed. Long enough
#: that a track played daily is not re-queried daily; short enough that a
#: biography added upstream shows up in a week.
MISSING_TTL_S = 7 * 24 * 3600

#: How long before a provider that could not answer is asked again. Short,
#: because this is a transient failure, not an answer.
RETRY_AFTER_S = 900.0

#: **How large the cache may grow** (George, 2026-10-12, answer 6: "As large
#: as it can afford without compromising the functioning of the player
#: because of low space"). At least this much is left free on the
#: filesystem that holds it...
FREE_FLOOR_BYTES = 2 * 1024 ** 3
#: ...and it never takes more than this share of that filesystem. Above
#: either, the answers used longest ago go first (`Cache.tidy`).
CACHE_SHARE = 0.10
#: When it is trimmed, it is trimmed to this share of what the two limits
#: allow - so it is not trimmed again on the next answer.
TIDY_TO = 0.8
#: Looked at when the daemon starts and then no oftener than this.
TIDY_EVERY_S = 3600.0
#: Freed pages are handed back to the filesystem from this much on; below
#: it, they are left for the cache's next answers to reuse.
RECLAIM_MIN_BYTES = 1024 ** 2

#: Below this, show nothing (ADR-0012). MusicBrainz scores a search hit 0-100
#: and answered 100 for every correct match in Finding 036, so the bar is set
#: where a wrong answer is unlikely rather than where matches are plentiful.
CONFIDENCE_MIN = 90

#: Warmed as soon as a track starts. The two LMS providers and the lent Plex
#: library (ADR-0184) because they are on this network and cost nothing
#: anyone else pays for - and LRCLIB
#: because the Track tab itself shows synced lyrics when a track has them
#: (George, 2026-09-18), so they are not a tab nobody opened: they are what
#: the main screen draws. LRCLIB publishes no rate limit and asks only for
#: serial requests and a real User-Agent, both of which `Http` does.
PREFETCH_PROVIDERS = ("plex-release", "plex-artist", "lms", "lms-release", "lrclib")

#: **What each provider's answer depends on** (`TrackKey.scoped`). Not in
#: the list: the track itself (lyrics, a recording's cover).
SCOPES = {
    "lms": "artist", "popular": "artist", "fanart": "artist", "tadb-bg": "artist",
    "wikipedia": "artist", "listenbrainz": "artist", "fanart-bgs": "artist",
    "lms-release": "album", "mb-release": "album", "coverart": "album",
    "plex-release": "album", "plex-artist": "artist",
}

#: The providers that find a cover. **Asked only for a track whose renderer
#: sent none, and asked first** (2026-10-06): each began with MusicBrainz
#: behind the biography and release searches on one limiter, and for LMS
#: tracks with their own artwork they spent that allowance on nothing.
#: **The lent Plex library's first** (ADR-0184): on this network, and it
#: holds the cover of every album it has (Finding 086).
ARTWORK_PROVIDERS = ("plex-release", "coverart", "recording-art")

#: **The lyrics move as one set** (ADR-0184, fourth step): the words, their
#: timing, whose they are, and "instrumental". Merged field by field, a
#: later provider's timed words would sit under the first one's credit.
LYRIC_FIELDS = ("lyrics", "lyrics_synced", "lyrics_source", "instrumental")

#: How long a track must have been playing before its enrichment is warmed.
#: Skipping through an album would otherwise cost one lookup per track.
PREFETCH_AFTER_S = 8.0

#: How long `for_track` waits for the slow half before answering with what
#: it has. A provider that is still going keeps going, and what it finds
#: lands in the cache for the next ask - so nothing is wasted, and a screen
#: is not held by MusicBrainz retrying a 503 for ten seconds while the
#: lyrics have been sitting there for one (George, 2026-09-18).
WAIT_S = 4.0


class Outcome(str, Enum):
    FOUND = "found"
    MISSING = "missing"
    UNAVAILABLE = "unavailable"


#: Apostrophes are *deleted*, not turned into spaces like other punctuation.
#: The curly one is dropped by the ASCII fold below and the straight one is
#: not, so treating them like other punctuation splits "Night's Out" from
#: "Night’s Out" into "night s out" and "nights out" - the two
#: spellings Finding 036 saw for the same album, in George's tags and in
#: MusicBrainz's reply.
_APOSTROPHES = str.maketrans("", "", "'‘’ʼ´`")


def fold(text: str | None) -> str:
    """One spelling for a cache key. Case, accents and punctuation must not
    split the cache."""
    if not text:
        return ""
    folded = unicodedata.normalize("NFKD", text.translate(_APOSTROPHES))
    folded = folded.encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", folded.lower()).strip()


#: Everything an edition adds to a title. LMS shows what the tagger wrote -
#: `Album 2 (2006, Japan Mini LP)`, `[1997] Album 4 [EP]`,
#: `4th & Main (Deluxe Edition)` - and MusicBrainz's release group is called
#: `Album 2`, `Album 4`, `4th & Main`. Comparing them as they stand
#: matched nothing for **43% of George's albums** (measured 2026-09-24), and
#: that was the matcher falling short rather than fanart having no cover.
_BRACKETS = re.compile(r"[\(\[\{][^\)\]\}]*[\)\]\}]")

#: Words an edition is usually announced with, when there are no brackets to
#: strip - `Abbey Road Remastered`, `Nevermind Deluxe Edition`.
_EDITION = re.compile(
    r"\b(deluxe|expanded|remaster(ed)?|anniversary|edition|version|reissue|"
    r"mono|stereo|bonus|disc \d+|cd \d+|vol(ume)? \d+)\b.*$"
)


#: The same edition phrase, matched in a title that has *not* been folded -
#: with whatever separator announces it, so `Album 6 - CD 1` loses
#: the dash along with the disc.
_EDITION_RAW = re.compile(
    r"\s*[\-\u2013\u2014:,;]?\s*\b(deluxe|expanded|remaster(ed)?|anniversary|edition|"
    r"version|reissue|mono|stereo|bonus|disc \d+|cd \d+|vol(ume)? \d+)\b.*$",
    re.IGNORECASE,
)


def trim_title(title: str) -> str:
    """`match_title`'s reduction **without the fold** (ADR-0080, amended
    2026-09-25).

    For asking a catalogue rather than for comparing two of them. Folding is
    right for a cache key and wrong for a query: MusicBrainz indexes the
    title's own characters, so a quoted phrase built from a folded title
    misses every album whose name carries one - `4th & Main` folds to
    `4th main` and matches nothing, and a German title loses the `ss`
    entirely. Measured on George's library: **31.2% of thousands of albums**.

    **Never empty**, for the same reason `match_title` is not.
    """
    trimmed = _BRACKETS.sub(" ", title or "")
    trimmed = _EDITION_RAW.sub("", trimmed)
    trimmed = re.sub(r"\s+", " ", trimmed).strip(" -\u2013\u2014:,;/")
    return trimmed or (title or "").strip()


def match_title(title: str) -> str:
    """A title reduced to what two catalogues can agree on.

    Brackets first, then a trailing edition phrase, then the ordinary fold.
    **Only for matching** - what is stored and looked up is still the folded
    title as the library has it, so the panel finds it by the name it knows.
    """
    folded = fold(_BRACKETS.sub(" ", title or "")) or fold(title)
    # **Never empty.** A title that is nothing *but* an edition phrase -
    # `(Deluxe Edition)` - would reduce to "", and an empty key matches every
    # other album that reduced to "" as well. Each step falls back to the one
    # before it rather than to nothing.
    return fold(_EDITION.sub("", folded)) or folded


# **Moved here from `artwork_sweep` on 2026-09-25** (ADR-0080). The sweep
# had it first; the cover providers need the same reduction, and a second
# copy of these two regexes would drift from this one.


@dataclass(frozen=True)
class TrackKey:
    """What a track is, for cache purposes. Duration is rounded to the second
    because renderers disagree in the decimals, and dropped entirely when a
    renderer does not report one (Bluetooth often does not)."""

    artist: str = ""
    album: str = ""
    title: str = ""
    duration: int | None = None
    #: The title as the renderer gave it, punctuation and all. Not part of
    #: the key - two spellings of one track must not cache twice - but a
    #: provider sometimes needs it: "(Take 9)" and "- Remastered 2011" are
    #: invisible once folded, and they are exactly what has to come off a
    #: title before a lyrics site will recognise it.
    raw_title: str = field(default="", compare=False)
    #: The album as the renderer gave it, brackets and all. Not part of the
    #: key, for the same reason as `raw_title` - and needed for the same kind
    #: of reason: `(Deluxe Edition)` and `[EP]` are invisible once folded,
    #: and they are exactly what has to come off before a catalogue
    #: recognises the title (ADR-0080).
    raw_album: str = field(default="", compare=False)
    #: And the artist, for the same reason: `AC/DC` folds to `ac dc`.
    raw_artist: str = field(default="", compare=False)

    @classmethod
    def of(cls, metadata) -> "TrackKey":
        duration = getattr(metadata, "duration", None)
        return cls(
            artist=fold(getattr(metadata, "artist", None)),
            album=fold(getattr(metadata, "album", None)),
            title=fold(getattr(metadata, "title", None)),
            duration=int(duration) if duration else None,
            raw_title=str(getattr(metadata, "title", None) or ""),
            raw_album=str(getattr(metadata, "album", None) or ""),
            raw_artist=str(getattr(metadata, "artist", None) or ""),
        )

    def as_text(self) -> str:
        return json.dumps([self.artist, self.album, self.title, self.duration])

    def scoped(self, scope: str) -> "TrackKey":
        """The key cut to what a provider's answer depends on. **An album's
        cover does not change with the track's length** - but the same
        Whitney Houston track came as 290 s from LMS and 293 s over Bluetooth,
        so it was looked up twice (2026-10-06). An artist's answers depend on
        the artist alone. The raw fields stay: providers query with them."""
        if scope == "artist":
            return replace(self, album="", title="", duration=None)
        if scope == "album":
            return replace(self, title="", duration=None)
        return self

    def is_empty(self) -> bool:
        """Nothing to look anything up with. A stopped renderer, or a stream
        whose text is a single space (Finding 029 §8a)."""
        return not (self.artist or self.title)


@dataclass(frozen=True)
class Enrichment:
    """What was found. Every field is optional and every field is an
    *addition*: the panel keeps showing what the renderer said."""

    biography: str | None = None
    #: Where the biography came from, because Wikipedia's CC BY-SA and
    #: MusicBrainz's CC BY-NC-SA both require it on screen (ADR-0040 §4).
    biography_source: str | None = None
    biography_url: str | None = None
    similar: tuple[str, ...] = ()
    #: Recording names the wider world plays most, most first.
    popular: tuple[str, ...] = ()
    artist_image: str | None = None
    #: Every picture of that kind the provider has, `artist_image` first -
    #: so the idle screen can vary an artist's background rather than show
    #: the same one each time (ADR-0047 §2e, W3).
    artist_images: tuple[str, ...] = ()
    #: Cover art for the release, when the renderer supplies none.
    album_art: str | None = None
    label: str | None = None
    release_type: str | None = None
    track_count: int | None = None
    #: The release's own note - LMS's plugin calls it an album review.
    album_note: str | None = None
    album_note_source: str | None = None
    released: str | None = None
    #: Total playing time of the release, in seconds.
    length_s: float | None = None
    lyrics: str | None = None
    lyrics_synced: str | None = None
    lyrics_source: str | None = None
    instrumental: bool = False
    #: Which providers contributed, in the order they were asked.
    sources: tuple[str, ...] = ()

    def merged_with(self, other: "Enrichment") -> "Enrichment":
        """`self` wins: the first provider to answer a field keeps it, which
        is what makes ADR-0040 §1's "LMS first" mean anything. **The lyrics
        are one set** (`LYRIC_FIELDS`): `other`'s replace `self`'s only when
        theirs are timed, or say instrumental, and `self`'s are neither."""
        fields = {}
        for name, mine in self.__dict__.items():
            if name == "sources" or name in LYRIC_FIELDS:
                continue
            theirs = getattr(other, name)
            fields[name] = mine if mine else theirs
        words = other if _lyrics_rank(other) > _lyrics_rank(self) else self
        fields.update({name: getattr(words, name) for name in LYRIC_FIELDS})
        sources = self.sources + tuple(s for s in other.sources if s not in self.sources)
        return replace(self, **fields, sources=sources)

    def is_empty(self) -> bool:
        return not any(
            getattr(self, name)
            for name in ("biography", "similar", "popular", "artist_image", "album_art", "label",
                         "release_type", "track_count", "album_note", "released",
                         "length_s", "lyrics", "lyrics_synced")
        )

    def to_json(self) -> dict:
        return {
            "biography": self.biography,
            "biography_source": self.biography_source,
            "biography_url": self.biography_url,
            "similar": list(self.similar),
            "popular": list(self.popular),
            "artist_image": self.artist_image,
            "artist_images": list(self.artist_images),
            "album_art": self.album_art,
            "label": self.label,
            "release_type": self.release_type,
            "track_count": self.track_count,
            "album_note": self.album_note,
            "album_note_source": self.album_note_source,
            "released": self.released,
            "length_s": self.length_s,
            "lyrics": self.lyrics,
            "lyrics_synced": self.lyrics_synced,
            "lyrics_source": self.lyrics_source,
            "instrumental": self.instrumental,
            "sources": list(self.sources),
        }


@dataclass
class Answer:
    """What a provider gives back: an outcome, and what it found."""

    outcome: Outcome
    enrichment: Enrichment = field(default_factory=Enrichment)
    #: 0-100 where a provider scores its own match (MusicBrainz does).
    confidence: int = 100


class Limiter:
    """One per provider, not one for the service (ADR-0040 §5; ADR-0012 said
    one shared bucket, when the phase assumed a single provider).

    A minimum interval rather than a bucket: MusicBrainz does not throttle
    when exceeded, it answers 503 to *everything* until the rate drops, so
    there is no benefit in saving up allowance to spend in a burst.
    """

    def __init__(self, interval_s: float, *, clock=time.monotonic, sleep=asyncio.sleep) -> None:
        self._interval = interval_s
        self._clock = clock
        self._sleep = sleep
        self._next_at = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        # The lock is what makes this a limiter rather than a suggestion:
        # without it, ten coroutines all read the same `_next_at`, all decide
        # they may go, and the provider sees ten requests at once.
        async with self._lock:
            now = self._clock()
            delay = self._next_at - now
            if delay > 0:
                await self._sleep(delay)
                now = self._clock()
            self._next_at = now + self._interval


class Cache:
    """Persistent, because the alternative is re-querying the same tracks on
    every restart, and the providers have asked us not to (ADR-0012)."""

    _SCHEMA = """
    CREATE TABLE IF NOT EXISTS enrichment (
        key TEXT NOT NULL,
        provider TEXT NOT NULL,
        outcome TEXT NOT NULL,
        value TEXT NOT NULL,
        stored_at REAL NOT NULL,
        PRIMARY KEY (key, provider)
    )
    """

    def __init__(self, path: Path = DEFAULT_PATH, *, clock=time.time,
                 disk_usage=shutil.disk_usage) -> None:
        self.path = path
        self._clock = clock
        #: `shutil.disk_usage`'s shape - `total` and `free` - for the
        #: filesystem the cache is on (`tidy`).
        self._disk_usage = disk_usage
        #: Answers read since the last write, by row: when each was last used.
        #: Written with the next write rather than on every read, which would
        #: be a commit per panel ask on an SD card.
        self._used: dict[tuple[str, str], float] = {}
        #: Set while `tidy` compacts the file (`_reclaim`): the event loop's
        #: reads miss and its writes are skipped rather than wait on it.
        self._compacting = threading.Event()
        if path != Path(":memory:"):
            path.parent.mkdir(parents=True, exist_ok=True)
            # New files are made so that freed pages can be handed back in
            # small steps (`_reclaim`); existing ones are changed the first
            # time that is needed.
            self._conn = sqlite3.connect(path)
            self._conn.execute("PRAGMA auto_vacuum = INCREMENTAL")
        else:
            self._conn = sqlite3.connect(path)
        self._conn.execute(self._SCHEMA)
        # **The match's score is kept with it** (2026-10-06): a cached answer
        # came back at the default 100, so a match below the threshold was
        # refused the first time and believed from the cache after. Rows
        # from before carry 100, which is what they were read as anyway.
        columns = {row[1] for row in self._conn.execute("PRAGMA table_info(enrichment)")}
        if "confidence" not in columns:
            self._conn.execute("ALTER TABLE enrichment ADD COLUMN confidence INTEGER NOT NULL DEFAULT 100")
        # **When each answer was last used** (George, 2026-10-12, answer 6):
        # what `tidy` drops first. Rows from before were last used, as far
        # as anyone knows, when they were stored - set again on every open,
        # so a migration interrupted between the two statements finishes.
        if "used_at" not in columns:
            self._conn.execute("ALTER TABLE enrichment ADD COLUMN used_at REAL")
        self._conn.execute("UPDATE enrichment SET used_at = stored_at WHERE used_at IS NULL")
        # **A "nothing" no longer believed is not kept** (review, 2026-10-12:
        # the file only ever grew). `get` already ignores one past
        # MISSING_TTL_S, but deleted it only if the same track came up
        # again; most never do. What is FOUND is kept, as before.
        self._conn.execute("DELETE FROM enrichment WHERE outcome = ? AND stored_at < ?",
                           (Outcome.MISSING.value, self._clock() - MISSING_TTL_S))
        self._conn.commit()

    def get(self, key: TrackKey, provider: str) -> Answer | None:
        if self._compacting.is_set():
            return None     # a miss for the few seconds `tidy` compacts
        row = self._conn.execute(
            "SELECT outcome, value, stored_at, confidence FROM enrichment WHERE key = ? AND provider = ?",
            (key.as_text(), provider),
        ).fetchone()
        if row is None:
            return None
        outcome, value, stored_at, confidence = row
        if outcome == Outcome.MISSING.value and self._clock() - stored_at > MISSING_TTL_S:
            # A provider that had nothing a week ago may have something now.
            self.forget(key, provider)
            return None
        self._used[(key.as_text(), provider)] = self._clock()
        return Answer(Outcome(outcome), Enrichment(**_rehydrate(json.loads(value))),
                      confidence=int(confidence))

    def put(self, key: TrackKey, provider: str, answer: Answer) -> None:
        if answer.outcome is Outcome.UNAVAILABLE:
            # **The rule Finding 036 exists for.** A provider that could not
            # be asked has not told us there is nothing; caching that would
            # deny a track its enrichment permanently because a server was
            # busy once.
            return
        if self._compacting.is_set():
            return          # not kept this once: asked again next time
        now = self._clock()
        self._write_used()
        self._conn.execute(
            "INSERT INTO enrichment (key, provider, outcome, value, stored_at, confidence, used_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(key, provider) DO UPDATE SET "
            "outcome = excluded.outcome, value = excluded.value, stored_at = excluded.stored_at, "
            "confidence = excluded.confidence, used_at = excluded.used_at",
            (key.as_text(), provider, answer.outcome.value,
             json.dumps(answer.enrichment.to_json()), now, int(answer.confidence), now),
        )
        self._conn.commit()

    def _write_used(self) -> None:
        """The last-used times `get` noted, into the table (uncommitted: the
        caller commits)."""
        if self._used:
            used, self._used = self._used, {}
            self._conn.executemany(
                "UPDATE enrichment SET used_at = ? WHERE key = ? AND provider = ?",
                [(when, key, provider) for (key, provider), when in used.items()])

    def flush_used(self) -> None:
        if self._used and not self._compacting.is_set():
            self._write_used()
            self._conn.commit()

    # --- how large it may grow ---------------------------------------------

    def tidy(self, playing=()) -> dict:
        """**Keep the cache within what the card can afford** (George,
        2026-10-12, answer 6). Above `CACHE_SHARE` of its filesystem, or with
        less than `FREE_FLOOR_BYTES` free there, the answers used longest ago
        are deleted until it is under `TIDY_TO` of what those limits allow,
        and the space handed back. **Never the answers for `playing`** -
        the track keys playing now.

        Blocking: run off the event loop (`keep_tidy`), on a connection of
        its own. What it found and did is returned, for the log."""
        if self.path == Path(":memory:"):
            return {}
        protected = sorted({k.scoped(scope).as_text()
                            for k in playing if not k.is_empty()
                            for scope in ("artist", "album", "track")})
        conn = sqlite3.connect(self.path, timeout=30.0)
        try:
            page = conn.execute("PRAGMA page_size").fetchone()[0]

            def pages(name):
                return conn.execute(f"PRAGMA {name}").fetchone()[0]
            size = pages("page_count") * page
            disk = self._disk_usage(self.path.parent)
            allowed = min(disk.total * CACHE_SHARE, size + disk.free - FREE_FLOOR_BYTES)
            report = {"size": size, "allowed": max(0, int(allowed)), "deleted": 0, "reclaimed": 0}
            if size <= allowed:
                return report
            target = max(0.0, TIDY_TO * allowed)
            spare = ",".join("?" * len(protected))
            oldest = ("SELECT rowid FROM enrichment"
                      + (f" WHERE key NOT IN ({spare})" if protected else "")
                      + " ORDER BY COALESCE(used_at, stored_at) LIMIT 200")
            # In small steps, each its own transaction: the event loop's own
            # reads and writes wait on one step, not on all of them.
            while (pages("page_count") - pages("freelist_count")) * page > target:
                rows = conn.execute(oldest, protected).fetchall()
                if not rows:
                    break
                conn.executemany("DELETE FROM enrichment WHERE rowid = ?", rows)
                conn.commit()
                report["deleted"] += len(rows)
            if pages("freelist_count") * page >= RECLAIM_MIN_BYTES:
                self._reclaim(conn)
                report["reclaimed"] = size - pages("page_count") * page
            return report
        finally:
            conn.close()

    def _reclaim(self, conn) -> None:
        """Hand freed pages back to the filesystem. A file made before
        `auto_vacuum` was set needs one VACUUM to take it - the whole file
        rewritten, once, while the event loop's reads and writes pass it by
        (`_compacting`); after that, a few pages at a time."""
        try:
            if conn.execute("PRAGMA auto_vacuum").fetchone()[0] != 2:
                self._compacting.set()
                try:
                    conn.execute("PRAGMA auto_vacuum = INCREMENTAL")
                    conn.execute("VACUUM")
                finally:
                    self._compacting.clear()
                return
            while conn.execute("PRAGMA freelist_count").fetchone()[0]:
                conn.execute("PRAGMA incremental_vacuum(256)").fetchall()
        except sqlite3.Error as exc:  # space too short to rewrite it: rows are gone all the same
            logger.info("enrichment: the cache's freed space was not handed back (%s)", exc)

    async def keep_tidy(self, playing=lambda: None, *, sleep=asyncio.sleep) -> None:
        """`tidy` at once and then every `TIDY_EVERY_S`, off the event loop.
        `playing()` gives the `TrackKey` playing now, or None."""
        while True:
            try:
                self.flush_used()
                now = playing()
                report = await asyncio.to_thread(self.tidy, (now,) if now else ())
                if report.get("deleted") or report.get("reclaimed"):
                    logger.info("enrichment: the cache was %d bytes, %d allowed; %d answers "
                                "dropped, %d bytes handed back", report["size"], report["allowed"],
                                report["deleted"], report["reclaimed"])
            except Exception as exc:  # a full cache is kept, never a reason to stop
                logger.warning("enrichment: the cache could not be tidied (%s)", exc)
            await sleep(TIDY_EVERY_S)

    # --- small persistent notes -------------------------------------------
    #
    # Not every answer worth keeping is about a track. Artist photo URLs are
    # about an artist, and were held in memory only: after a daemon restart
    # the first scroll through the grid paid LMS's uncached 500-900 ms per
    # artist all over again (George asked what is cached, 2026-09-18).

    _KV_SCHEMA = """
    CREATE TABLE IF NOT EXISTS notes (
        namespace TEXT NOT NULL,
        key TEXT NOT NULL,
        value TEXT NOT NULL,
        stored_at REAL NOT NULL,
        PRIMARY KEY (namespace, key)
    )
    """

    def recall(self, namespace: str, key: str, *, missing_ttl: float | None = None):
        """The stored value, or `KeyError` - because `None` is itself a value
        worth storing here: "this artist has no photo" is an answer.

        `missing_ttl`: a stored `None` older than this is not believed (a
        `KeyError`), as `MISSING_TTL_S` does for the providers' answers."""
        if self._compacting.is_set():
            raise KeyError(key)     # ADR-0199 B8: a miss while `tidy` compacts
        self._conn.execute(self._KV_SCHEMA)
        row = self._conn.execute(
            "SELECT value, stored_at FROM notes WHERE namespace = ? AND key = ?",
            (namespace, str(key)),
        ).fetchone()
        if row is None:
            raise KeyError(key)
        value = json.loads(row[0])
        if value is None and missing_ttl is not None and self._clock() - row[1] > missing_ttl:
            raise KeyError(key)
        return value

    def forget_missing(self, namespace: str) -> int:
        """Every stored `None` in a namespace: the answers of a search that
        could not have found them."""
        self._conn.execute(self._KV_SCHEMA)
        gone = self._conn.execute(
            "DELETE FROM notes WHERE namespace = ? AND value = 'null'", (namespace,)
        ).rowcount
        self._conn.commit()
        return gone

    def remember(self, namespace: str, key: str, value) -> None:
        if self._compacting.is_set():
            return          # ADR-0199 B8: kept the next time
        self._conn.execute(self._KV_SCHEMA)
        self._conn.execute(
            "INSERT INTO notes (namespace, key, value, stored_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(namespace, key) DO UPDATE SET value = excluded.value, "
            "stored_at = excluded.stored_at",
            (namespace, str(key), json.dumps(value), self._clock()),
        )
        self._conn.commit()

    def forget_keys(self, namespace: str, keys) -> None:
        """Some entries of a namespace: those a rescan gave to someone else."""
        self._conn.execute(self._KV_SCHEMA)
        self._conn.executemany("DELETE FROM notes WHERE namespace = ? AND key = ?",
                               [(namespace, str(k)) for k in keys])
        self._conn.commit()

    def keys(self, namespace: str) -> list[str]:
        """Every key a namespace holds: what a rescan has to look at, not
        only what the names kept from before listed (Finding 125 #21)."""
        self._conn.execute(self._KV_SCHEMA)
        return [row[0] for row in self._conn.execute(
            "SELECT key FROM notes WHERE namespace = ?", (namespace,))]

    def forget_namespace(self, namespace: str) -> None:
        """After an LMS rescan, when every id may mean something else."""
        self._conn.execute(self._KV_SCHEMA)
        self._conn.execute("DELETE FROM notes WHERE namespace = ?", (namespace,))
        self._conn.commit()

    def forget_providers(self, *providers: str) -> None:
        """Every stored answer of these providers. For LMS's own, after a
        rescan or on another server (George, 2026-10-12, answer 8)."""
        self._conn.executemany("DELETE FROM enrichment WHERE provider = ?",
                               [(p,) for p in providers])
        self._conn.commit()

    def forget_misses(self, *providers: str) -> int:
        """Every "nothing" these providers answered: what a better match
        than theirs may now find."""
        gone = sum(self._conn.execute("DELETE FROM enrichment WHERE provider = ? AND outcome = ?",
                                      (p, Outcome.MISSING.value)).rowcount for p in providers)
        self._conn.commit()
        return gone

    def forget(self, key: TrackKey, provider: str) -> None:
        self._conn.execute(
            "DELETE FROM enrichment WHERE key = ? AND provider = ?",
            (key.as_text(), provider),
        )
        self._conn.commit()

    def close(self) -> None:
        try:
            self.flush_used()
        except sqlite3.Error:
            pass
        self._conn.close()


def _rehydrate(raw: dict) -> dict:
    """JSON gives lists where the dataclass holds tuples, and carries fields
    an older version may not know."""
    known = set(Enrichment.__dataclass_fields__)
    out = {k: v for k, v in raw.items() if k in known}
    for name in ("similar", "sources", "artist_images"):
        if name in out and out[name] is not None:
            out[name] = tuple(out[name])
    return out


def _always_ready() -> bool:
    return True


def _lyrics_rank(found: Enrichment) -> int:
    """How much a set of lyrics says: timed words or "instrumental" over
    plain words over none (`Enrichment.merged_with`)."""
    if found.lyrics_synced or found.instrumental:
        return 2
    return 1 if found.lyrics else 0


#: A picture on the LMS server - its image proxy, which LMS's own photos and
#: the fanart and TheAudioDB answers go through - up to the path.
_LMS_IMAGE = re.compile(r"^https?://[^/]+(?=/imageproxy/)")


def rebased(enrichment: Enrichment, base: str) -> Enrichment:
    """A stored answer's pictures at the LMS server's address as it is now
    (review, 2026-10-12): a FOUND answer is kept for good, and the address
    it was written with goes stale with a new DHCP lease, the player's own
    server instead of a NAS's (ADR-0115), or a backup restored elsewhere."""
    base = base.rstrip("/")

    def at(url):
        return _LMS_IMAGE.sub(base, url) if isinstance(url, str) else url
    changed = {"artist_image": at(enrichment.artist_image), "album_art": at(enrichment.album_art),
               "artist_images": tuple(at(u) for u in enrichment.artist_images)}
    if all(getattr(enrichment, k) == v for k, v in changed.items()):
        return enrichment
    return replace(enrichment, **changed)


class EnrichmentService:
    """Asks the providers in order, remembers what they said, and publishes
    once. Never on a screen's path: `for_track` is awaited by whatever is
    filling a tab, and now playing has already rendered (ADR-0012)."""

    def __init__(self, providers, cache: Cache, *, clock=time.monotonic,
                 confidence_min: int = CONFIDENCE_MIN, gate=None, lms_base=None) -> None:
        #: In the order they are asked. ADR-0040 §1: LMS's own plugin first
        #: where it answers, the key-free set behind it.
        self._providers = list(providers)
        self._cache = cache
        self._clock = clock
        #: An int or a callable returning one. **Callable, because it is a
        #: settings row** (ADR-0022, wired 2026-09-24): a service holding the
        #: number it was built with would answer to yesterday's setting for
        #: as long as the daemon ran.
        self._confidence_min = confidence_min
        #: `name -> bool`: whether this provider may be asked at all.
        #: ADR-0059 wired Enrichment's toggles through here - the master
        #: switch, lyrics and artwork are each a row, and each is a reason
        #: not to ask somebody rather than a reason to ignore their answer.
        self._gate = gate or (lambda _name: True)
        self._unavailable_until: dict[str, float] = {}
        #: Fetches going now, by track and provider (`_ask`).
        self._in_flight: dict[tuple, asyncio.Future] = {}
        #: The LMS server's address now, or a callable giving it: a stored
        #: answer's pictures are moved to it (`rebased`). None leaves them.
        self._lms_base = lms_base

    @property
    def confidence_min(self) -> int:
        value = self._confidence_min
        return int(value() if callable(value) else value)

    async def for_track(self, key: TrackKey, *, renderer: str | None = None,
                        only: tuple[str, ...] | None = None,
                        omit: tuple[str, ...] = (),
                        pending: list | None = None) -> Enrichment:
        """`only` names the providers to ask; the rest are left for when
        somebody actually looks (see `prefetch`).

        `omit` names providers not to ask at all, because the caller can
        already answer for them.

        `pending` collects the names of providers that had not answered
        within `WAIT_S`. A caller that hands one in learns that this answer
        is not the whole answer, and can ask again once they have finished -
        the panel's Release tab stayed empty otherwise, because its fields
        were not among the ones it knew to wait for (George, 2026-09-18).
        """
        if key.is_empty():
            return Enrichment()
        asked = [
            provider for provider in self._providers
            if (only is None or provider.name in only)
            # A provider whose answer the caller already has. The sweep holds
            # fanart's portraits on this device (ADR-0075), and asking for a
            # picture we are looking at is a call fanart has asked us not to
            # make twice (Finding 030).
            and provider.name not in omit
            and provider.serves(renderer)
            # A provider that is not configured has not failed, so it must
            # not start the backoff in `_ask`: a token typed into Settings
            # took up to fifteen minutes to take effect that way (George,
            # 2026-09-18).
            and getattr(provider, "ready", _always_ready)()
            # A row that is off is a provider that is not asked.
            and self._gate(provider.name)
        ]
        # **All at once, merged in order.** Asked one after another, the
        # lyrics waited behind three providers that each begin with the same
        # MusicBrainz search - the one endpoint that answers 503 most often -
        # so a busy MusicBrainz meant no words on screen at all (George,
        # 2026-09-18: still not seeing lyrics on Spotify). Each host still
        # has its own limiter, so this changes what waits for what, not how
        # often anyone is asked.
        # **A provider behind another** (`behind`, ADR-0184, fourth step) is
        # asked only with the one it stands behind, and started once that
        # one has answered (`_ask_behind`). One step: the one ahead stands
        # behind nobody.
        heads = {p.name for p in asked if getattr(p, "behind", None) is None}
        asked = [p for p in asked if getattr(p, "behind", None) in (None, *heads)]
        ahead_of = {p.name: i for i, p in enumerate(asked) if getattr(p, "behind", None) is None}
        if not asked:
            return Enrichment()
        # The covers first: what is started first waits least on a host's
        # limiter. Merged in the providers' own order all the same.
        first = sorted(range(len(asked)), key=lambda i: asked[i].name not in ARTWORK_PROVIDERS)
        started = {i: asyncio.ensure_future(self._ask(asked[i], key))
                   for i in first if getattr(asked[i], "behind", None) is None}
        for i, provider in enumerate(asked):
            if i not in started:
                started[i] = asyncio.ensure_future(
                    self._ask_behind(provider, key, started[ahead_of[provider.behind]]))
        tasks = [started[i] for i in range(len(asked))]
        # Bounded: whatever has not answered keeps going in the background
        # and its result is cached for the next ask.
        await asyncio.wait(tasks, timeout=WAIT_S)
        found = Enrichment()
        for provider, task in zip(asked, tasks):
            if not task.done():
                logger.info("enrichment: %s is still going; answering without it", provider.name)
                if pending is not None:
                    pending.append(provider.name)
                continue
            answer = task.result()
            if answer.outcome is not Outcome.FOUND:
                continue
            if answer.confidence < self.confidence_min:
                # ADR-0012: a confidently wrong biography is worse than a
                # blank panel.
                logger.info("enrichment: %s scored %d for %r, below %d - ignored",
                            provider.name, answer.confidence, key.title, self.confidence_min)
                continue
            found = found.merged_with(answer.enrichment)
        return found

    async def prefetch(self, key: TrackKey, *, renderer: str | None = None) -> None:
        """Warm the cache for a track that has just started, so the Artist
        tab is already filled when somebody opens it (George, 2026-09-18).

        **Only the providers on the local network.** LMS's own plugin costs
        386-1005 ms for a biography and needs no key and no rate limit
        (Finding 035). The key-free providers are a different matter: one
        biography is four requests, MusicBrainz allows one a second and
        answered 503 to 4 of 9 searches (Finding 036), and its own guidance
        discourages speculative polling. Fetching those for every track that
        plays would spend most of that allowance on tabs nobody opens.
        """
        try:
            await self.for_track(key, renderer=renderer, only=PREFETCH_PROVIDERS)
        except Exception as exc:  # a warm cache is a convenience, never a duty
            logger.info("enrichment: prefetch failed: %s", exc)

    def asks(self, name: str, renderer: str | None = None) -> bool:
        """Whether a `for_track` now would ask this provider at all: there,
        serving this renderer, configured, its row on - and not backed off,
        where `_ask` answers "could not ask" without asking (ADR-0184, 9:
        no wait for Plex's lyrics while its allowance is spent)."""
        until = self._unavailable_until.get(name)
        if until is not None and self._clock() < until:
            return False
        return any(
            provider.name == name and provider.serves(renderer)
            and getattr(provider, "ready", _always_ready)() and self._gate(name)
            for provider in self._providers
        )

    async def _ask_behind(self, provider, key: TrackKey, ahead: asyncio.Future) -> Answer:
        """**Asked only when the answer ahead leaves it something to add**
        (`provider.wanted`, given what that one found): Plex's lyrics, about
        five every ten minutes, are not spent on a track LRCLIB has timed words for
        (ADR-0184, fourth step). Not asked is no answer, so nothing is
        stored for it."""
        before = await asyncio.shield(ahead)
        if (before.outcome is Outcome.FOUND and before.confidence >= self.confidence_min
                and not provider.wanted(before.enrichment)):
            return Answer(Outcome.MISSING)
        return await self._ask(provider, key)

    async def _ask(self, provider, key: TrackKey) -> Answer:
        key = key.scoped(SCOPES.get(provider.name, "track"))
        # **Is a stored answer still this provider's?** LMS's are read by its
        # ids, which a rescan renumbers (George, 2026-10-12, answer 8): the
        # provider looks first, and drops them if they are not.
        before = getattr(provider, "before_cached", None)
        if before is not None:
            try:
                await before()
            except Exception as exc:  # unchecked is what it was before
                logger.info("enrichment: %s could not check its stored answers (%s)", provider.name, exc)
        cached = self._cache.get(key, provider.name)
        if cached is not None:
            base = self._lms_base() if callable(self._lms_base) else self._lms_base
            if base and cached.outcome is Outcome.FOUND:
                cached.enrichment = rebased(cached.enrichment, base)
            return cached
        # Backed off per provider, not per track: one that is down is not
        # asked again for every track played meanwhile (the test
        # `..._not_hammered_while_it_is_down`; kept on 2026-10-06 when a
        # per-track backoff was weighed and refused).
        until = self._unavailable_until.get(provider.name)
        if until is not None and self._clock() < until:
            return Answer(Outcome.UNAVAILABLE)
        # **One fetch per track and provider at a time.** The panel, a phone
        # and the daemon's own cover search each ask while a slow provider is
        # still going, and each ask began the same fetch again - the same
        # MusicBrainz searches queued on one limiter, the one host that
        # answers 503 (2026-10-06: 1,819 asks in three days on gexis). A
        # second ask now waits for the first.
        flight = (key, provider.name)
        running = self._in_flight.get(flight)
        if running is not None:
            return await asyncio.shield(running)
        task = asyncio.ensure_future(self._fetch(provider, key))
        self._in_flight[flight] = task
        task.add_done_callback(lambda _t: self._in_flight.pop(flight, None))
        return await asyncio.shield(task)

    async def _fetch(self, provider, key: TrackKey) -> Answer:
        try:
            answer = await provider.fetch(key)
        except Exception as exc:  # a provider must never take the service down
            logger.warning("enrichment: %s failed: %s", provider.name, exc)
            answer = Answer(Outcome.UNAVAILABLE)
        if answer.outcome is Outcome.UNAVAILABLE:
            self._unavailable_until[provider.name] = self._clock() + RETRY_AFTER_S
        else:
            self._unavailable_until.pop(provider.name, None)
        self._cache.put(key, provider.name, answer)
        return answer
