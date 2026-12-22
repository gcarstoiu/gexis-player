# SPDX-License-Identifier: GPL-3.0-or-later
"""Library reads for the panel's designed screens (Phase 7 step 3,
ADR-0038 §1, §5-7): typed LMS queries, not SlimBrowse (ADR-0030).

The core runs the queries and returns the fields the screens need, never
LMS's reply as such, so the panel sends no LMS command (ADR-0038 §5).

What the queries return, and what they cost, was measured against George's
server on 2026-09-17 (Finding 029): every read 5-26 ms; all 916 album
artists in one 98 KB reply. So lists are paged only where the panel asks
for a page, and nothing here batches or pre-fetches.

**Cache.** Lists are kept in memory (ADR-0020) until LMS's `lastscan`
changes: a full rescan renumbers every album and artist id (Finding 029
§4), so nothing cached before one is valid after it. `lastscan` is read at
most once per `LASTSCAN_CHECK_S`, and Lyrion's one-artists-list setting
with it, which changes what a role query answers without a scan
(ADR-0191 C1). Playlists are not cached: they change from any LMS app
without a scan.
"""
from __future__ import annotations

import asyncio

import itertools
import logging
import time
import unicodedata

import aiohttp

from gexis_core.artwork_sweep import ALBUM_NAMESPACE, remembered
from gexis_core.plex import SWEPT_ALBUMS, swept
from gexis_core.enrichment import fold

logger = logging.getLogger("gexis_core.library")

#: ADR-0022 inventory, "Albums in the New Music strip" [H]: the design's ten.
NEW_MUSIC_COUNT = 10

#: ADR-0022 inventory, "Artwork size requested from LMS" [H]. `_o.jpg` is
#: always a JPEG; the bare resize was a PNG for 5 of 20 albums (Finding 029
#: §5). Ten 500px covers in 176px cards were part of what made the New Music
#: strip scroll unevenly on the panel (George, 2026-09-17).
#:
#: **A ladder, not one size per element** (Phase 7a step 1, 2026-09-18).
#: Each request is the smallest step at or above what the panel actually
#: draws, so no cover is bigger than the box it fills and LMS still keeps a
#: bounded number of resized variants to cache. What the panel draws:
#: now playing's well 500, the album page 264, a New Music card 176, a
#: discography card 132, a queue row 42.
ARTWORK_COVER = 300
ARTWORK_THUMB = 200
#: Rows: the queue rail's 42px thumbnails, and track rows if one ever draws
#: artwork (none does today).
ARTWORK_ROW = 100

#: ADR-0022 inventory, "How long cached library lists are kept" [N]: until
#: a rescan, noticed within this many seconds.
LASTSCAN_CHECK_S = 60.0
#: How long one call to LMS may take, unless the call says otherwise.
SESSION_TIMEOUT_S = 10.0

#: Album fields: l=album, j=artwork_track_id, y=year, a=artist, S=artist_id,
#: W=release_type (Finding 029 §2).
ALBUM_TAGS = "ljyaSW"
#: An artist's albums also want w=compilation and R=role_ids, the artist's
#: roles on each album (ADR-0191 C7).
DISCOGRAPHY_TAGS = ALBUM_TAGS + "wR"
#: Track fields: t=tracknum, d=duration, a=artist, c=coverid, i=disc.
TRACK_TAGS = "tdaci"

#: Album artists, by Lyrion's one-artists-list setting (ADR-0191 C2). With
#: it off, LMS adds ARTIST itself where an album has no album artist, and
#: keeps artists found only on compilations out; with it on it adds
#: nothing, so ARTIST is asked for (Finding 165 §1).
ROLE_BY_LIST = {False: "role_id:ALBUMARTIST", True: "role_id:ALBUMARTIST,ARTIST"}
#: ALBUMARTIST in the `role_ids` tag R hands back.
ALBUMARTIST_ROLE = "5"
#: The release type given to a compilation the artist only appears on: its
#: own group, drawn last (ADR-0191 D2). LMS never stores it as a release
#: type of its own; it drops "compilation" from RELEASETYPE.
APPEARS_ON = "COMPILATION"

_id_counter = itertools.count(1)


class LibraryUnavailable(Exception):
    """LMS could not be reached, or answered with an error."""


class LibraryRefused(LibraryUnavailable):
    """LMS closed the connection without a reply. Lyrion 9.1.1 answers any
    request it fails on this way - an unknown album or artist id in a
    `playlistcontrol` among them (Finding 165 §2)."""


class NotFound(Exception):
    """No such album, artist or playlist - including one a rescan
    renumbered away."""


class Gone(NotFound):
    """An id the library no longer holds, found by looking it up before
    acting on it (ADR-0191 C3) - a page opened before a rescan, or an album
    whose files went."""


class NoPlayer(Exception):
    """The player has not been found on the server yet, so there is
    nothing to play on."""


#: What the panel asks for, and the LMS command it becomes. Measured against
#: George's server in Finding 029: every kind loads and adds, and a load on a
#: powered-off player makes LMS power it on itself (ADR-0038 §4).
TARGETS = {"album": "album_id", "artist": "artist_id", "track": "track_id",
           "playlist": "playlist_id"}
#: `shuffle` is `play` with LMS's shuffle turned on instead of off - the
#: design's Shuffle all beside Play all (George, 2026-09-18).
ACTIONS = {"play": "cmd:load", "add": "cmd:add", "shuffle": "cmd:load",
           # **Play next** (ADR-0118 N): after the playing track, as Lyrion's
           # own menus do it (`add-hold`).
           "next": "cmd:insert"}
#: Adding to a saved playlist is not a `playlistcontrol` at all: LMS takes
#: one track URL at a time, and ignores `album_id`/`track_id` there without
#: an error (Finding 029 §3). So the tracks are resolved first.
PLAYLIST_ACTION = "playlist"

#: The queue rail acts on a position in the queue, not on a library id:
#: jump to it, or drop it (design/data-contract.md's queue rail).
#: `clear` takes no position, unlike the other two - the rail's Clear
#: button empties the queue where the rows address one track each.
QUEUE_ACTIONS = {"play": ["playlist", "index"], "remove": ["playlist", "delete"], "clear": ["playlist", "clear"]}


def _int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _letter(textkey) -> str:
    """The jump rail's letter for an artist (George, 2026-09-18).

    LMS's own key is kept for the order (ADR-0038 §1a) but not for the rail:
    it hands back `Ç` and `Í` for two artists on George's server and a digit
    for each numeric name, where the design's rail is `#` then A-Z. Accents
    fold onto their base letter - `Ç` into C, `Í` into I - and anything that
    is not a letter files under `#`.
    """
    if not textkey:
        return "#"
    first = unicodedata.normalize("NFKD", str(textkey))[:1].upper()
    return first if first.isalpha() and first.isascii() else "#"


def _float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class LmsLibrary:
    def __init__(self, host: str, port: int, *, player_id=None, clock=time.monotonic,
                 store=None) -> None:
        self._base = f"http://{host}:{port}"
        #: The queue's check and its command, one action at a time (ADR-0199 E2).
        self._queue_lock = asyncio.Lock()
        #: ADR-0059's sweep leaves fanart covers here, keyed on the folded
        #: artist and title. Optional: without it every cover is LMS's, which
        #: is what shipped before.
        self._store = store
        #: The lent Plex library (ADR-0184, second step, 4): the sweep's Plex
        #: covers come first while it is ready. Set by the daemon.
        self.plex = None
        #: `artist id -> name`, rebuilt when LMS reports a new scan.
        self._names: dict[int, str] | None = None
        self._names_scan: str | None = None
        #: Reads the renderer adapter's own resolved player id: the library
        #: plays on the same player the adapter arbitrates for, and never
        #: hardcodes one (the project's rule for anything that differs per
        #: machine).
        self._player_id = player_id or (lambda: None)
        #: Told after any command that changes the queue, so the rail does
        #: not wait 1.2s for LMS to report back something we just did
        #: (ADR-0071). Optional: without it the push is the only route, as
        #: it was.
        self._on_queue_changed = None
        self._clock = clock
        self._cache: dict[tuple, dict] = {}
        self._http: aiohttp.ClientSession | None = None
        self._lastscan: str | None = None
        self._lastscan_checked: float | None = None
        #: Lyrion's `useUnifiedArtistsList`, read with `lastscan`.
        self._unified: bool | None = None
        #: ADR-0191 C9: the last `lastscan` seen settled, whether a scan was
        #: seen running since, and who is told when the library changed.
        self._settled: str | None = None
        self._scan_seen = False
        self._on_changed = None

    # --- LMS ---------------------------------------------------------------

    async def _session(self) -> aiohttp.ClientSession:
        """One session for the life of the daemon, so a connection is kept
        open. Adding an artist to a playlist is one request per track (LMS
        takes no bulk form, Finding 029 §3), and a session per request meant
        a new connection per track - slow enough for George to notice,
        2026-09-18."""
        if self._http is None or self._http.closed:
            self._http = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=SESSION_TIMEOUT_S)
            )
        return self._http

    async def _rpc(self, command: list, player: str = "", timeout: float | None = None) -> dict:
        body = {"id": next(_id_counter), "method": "slim.request", "params": [player, command]}
        # `timeout` overrides the session's own for one call. The artist
        # information plugin needs it: an artist it has not looked up before
        # costs it 500-900 ms and sometimes more, because it goes to the
        # network, and the session's 10 s was cutting those off (2026-09-18).
        kwargs = {"timeout": aiohttp.ClientTimeout(total=timeout)} if timeout else {}
        try:
            session = await self._session()
            async with session.post(f"{self._base}/jsonrpc.js", json=body, **kwargs) as resp:
                resp.raise_for_status()
                return (await resp.json()).get("result") or {}
        except aiohttp.ServerDisconnectedError as exc:
            raise LibraryRefused(str(exc)) from exc
        except (aiohttp.ClientError, TimeoutError) as exc:
            # A plain timeout has no message of its own (Finding 165 §2).
            reason = str(exc) or f"no answer within {timeout or SESSION_TIMEOUT_S:g} s"
            raise LibraryUnavailable(reason) from exc

    @property
    def base_url(self) -> str:
        """The server's own address, for pictures the menus name by path
        (ADR-0118)."""
        return self._base

    async def rpc(self, command: list, player: str = "", timeout: float | None = None) -> dict:
        """One JSON-RPC call on this library's session. Public because the
        radio browser (radio.py) and the artist-information plugin
        (artistinfo.py) send their own commands and there is no reason for a
        second HTTP session to LMS."""
        return await self._rpc(command, player, timeout)

    async def _check_lastscan(self, force: bool = False) -> None:
        now = self._clock()
        if (not force and self._lastscan_checked is not None
                and now - self._lastscan_checked < LASTSCAN_CHECK_S):
            return
        status = await self._rpc(["serverstatus", 0, 0])
        pref = await self._rpc(["pref", "useUnifiedArtistsList", "?"])
        self._lastscan_checked = now
        lastscan = status.get("lastscan")
        # While a scan runs LMS reports `rescan` and no `lastscan` (seen
        # 2026-09-17); ids are in flux, so nothing is kept until it settles.
        if status.get("rescan") or lastscan != self._lastscan:
            if self._cache:
                logger.info("library: LMS rescanned (lastscan %s -> %s), dropping the cache",
                            self._lastscan, lastscan)
            self._cache.clear()
            self._lastscan = None if status.get("rescan") else lastscan
        # ADR-0191 C9: a scan that has settled on a new value changed ids the
        # panel holds. Not the first value after a start, unless a scan was
        # seen running: the panel reads everything then anyway.
        changed = False
        if status.get("rescan"):
            self._scan_seen = True
        elif lastscan is not None and lastscan != self._settled:
            changed = self._settled is not None or self._scan_seen
            self._settled = lastscan
            self._scan_seen = False
        unified = bool(_int(pref.get("_p2")))
        if unified != self._unified:
            changed = changed or self._unified is not None
            if self._cache:
                logger.info("library: Lyrion's one artists list turned %s, dropping the cache",
                            "on" if unified else "off")
            self._cache.clear()
            # The artwork sweep's names map is built from the role query too.
            self._names = None
            self._unified = unified
        if changed and self._on_changed is not None:
            self._on_changed()

    def on_library_changed(self, callback) -> None:
        """Told when a scan or the one-list setting changed what the ids
        mean (ADR-0191 C9)."""
        self._on_changed = callback

    async def check(self) -> None:
        """The minute's look at Lyrion, from the core's own loop (ADR-0191
        C9): a scan is otherwise seen only when a screen reads, and the
        panel holds Home's ids until it is told."""
        await self._check_lastscan()

    async def _role(self) -> str:
        """The role an album-artist query sends (ADR-0191 C2)."""
        await self._check_lastscan()
        return ROLE_BY_LIST[bool(self._unified)]

    async def _various_artists(self) -> dict | None:
        """Various Artists, when the one list is on and has it.

        LMS leaves it out of every list asked for by role while the one list
        is on, and puts it first in its own, keyed `" "`, when there are
        compilations (Queries.pm, `count_va`). With the list off the role
        query carries it, so this is only asked for with the list on.
        """
        if not self._unified:
            return None
        found = await self._cached(["artists", 0, 1, "tags:s"])
        first = (found.get("artists_loop") or [{}])[0]
        if first.get("textkey") != " " or not _int(first.get("id")):
            return None
        return {"id": _int(first.get("id")), "name": first.get("artist")}

    async def _cached(self, command: list) -> dict:
        await self._check_lastscan()
        key = tuple(command)
        if key not in self._cache:
            result = await self._rpc(command)
            if self._lastscan is not None:
                self._cache[key] = result
            return result
        return self._cache[key]

    def _artwork(self, track_id, size: int) -> str | None:
        if not track_id:
            return None
        return f"{self._base}/music/{track_id}/cover_{size}x{size}_o.jpg"

    def _cover(self, raw: dict, size: int) -> str | None:
        """An album's cover: **the Plex library's if the sweep found one
        there and Plex is on, fanart's if it found one there, LMS's
        otherwise** ([ADR-0059](../../../docs/decisions/0059-artist-portraits-in-the-list.md),
        [ADR-0184](../../../docs/decisions/0184-plex-information-through-plexamps-claim.md)).

        Plex's through the core, scaled by Plex; fanart's through LMS's
        image proxy, so a 1000px cover arrives at the size the grid asked
        for and LMS does the caching.
        """
        lms = self._artwork(raw.get("artwork_track_id") or raw.get("coverid"), size)
        artist, title = raw.get("artist"), raw.get("album")
        if self._store is None or not artist or not title:
            return lms
        key = f"{fold(artist)}\x1f{fold(title)}"
        if self.plex is not None and self.plex.ready():
            from_plex = swept(self._store, SWEPT_ALBUMS, key, size)
            if from_plex:
                return from_plex
        found = remembered(self._store, ALBUM_NAMESPACE, key)
        if not found or found is True:
            return lms
        return f"{self._base}/imageproxy/{found}/image_{size}x{size}_o.jpg"

    # --- shapes ------------------------------------------------------------

    def _album(self, raw: dict, size: int = ARTWORK_COVER) -> dict:
        return {
            "id": _int(raw.get("id")),
            "title": raw.get("album"),
            "artist": raw.get("artist"),
            "artist_id": _int(raw.get("artist_id")),
            "year": _int(raw.get("year")) or None,
            "release_type": raw.get("release_type"),
            "artwork": self._cover(raw, size),
        }

    def _track(self, raw: dict, size: int = ARTWORK_ROW) -> dict:
        return {
            "id": _int(raw.get("id")),
            "title": raw.get("title"),
            "artist": raw.get("artist"),
            "tracknum": _int(raw.get("tracknum")),
            "disc": _int(raw.get("disc")),
            "duration": _float(raw.get("duration")),
            "artwork": self._artwork(raw.get("coverid"), size),
        }

    # --- reads -------------------------------------------------------------

    async def counts(self) -> dict:
        """The library root's cards. "stations" has no source in the radio
        tree (ADR-0038, still open), so it is not reported."""
        albums = await self._cached(["albums", 0, 1])
        artists = await self._cached(["artists", 0, 1, await self._role()])
        various = await self._various_artists()
        playlists = await self._library_playlists()
        return {
            "albums": _int(albums.get("count")) or 0,
            "artists": (_int(artists.get("count")) or 0) + (1 if various else 0),
            "playlists": len(playlists),
        }

    async def new_music(self, limit: int = NEW_MUSIC_COUNT) -> list[dict]:
        result = await self._cached(["albums", 0, limit, "sort:new", f"tags:{ALBUM_TAGS}"])
        return [self._album(a, ARTWORK_THUMB) for a in result.get("albums_loop", [])]

    #: The two orders the home strip's other shapes need, and **the reason
    #: they go through `browselibrary`** (Finding 044): play counts and
    #: last-played times live in `tracks_persistent`, which the flat commands
    #: never hand over. They are not fields and not tags - they are sorts.
    #: Neither needs a plugin; Material Skin is only where they were found.
    STRIP_SORTS = {"popular": "sort:popular", "recent": "sort:recentlyplayed"}

    async def played_artists(self, order: str, limit: int = NEW_MUSIC_COUNT) -> list[dict]:
        """Album artists by plays or by when they were last played.

        **The caption is the album count, for both.** The design asks the
        recently-played card to say *when* - "2 hours ago", "Last week" -
        and that number is not reachable: `browselibrary` gives the ordering
        without the value, and no tag or field on any flat command carries
        it (Finding 044). Same card, same caption, different order.
        """
        sort = self.STRIP_SORTS.get(order)
        if sort is None:
            return []
        result = await self._cached(
            ["browselibrary", "items", 0, limit, "menu:1", "mode:artists",
             sort, await self._role()]
        )
        artists = []
        for item in result.get("item_loop", []):
            name = (item.get("text") or "").strip()
            artist_id = _int((item.get("commonParams") or {}).get("artist_id"))
            if name and artist_id:
                artists.append({"id": artist_id, "name": name})
        # One count each, concurrently: `albums 0 0 artist_id:X` answers with
        # a count and no rows, which is the cheapest question LMS takes.
        counts = await asyncio.gather(
            *(self._cached(["albums", 0, 0, f"artist_id:{a['id']}"]) for a in artists),
            return_exceptions=True,
        )
        for artist, count in zip(artists, counts):
            artist["albums"] = 0 if isinstance(count, BaseException) else (_int(count.get("count")) or 0)
        return artists

    @property
    def base(self) -> str:
        """LMS's own root, which is also its image proxy's."""
        return self._base

    async def artist_name(self, artist_id: int) -> str | None:
        """One album artist's name, from the map the sweep and the grid both
        need. Built once per scan and kept: 917 names is nothing to hold, and
        the alternative is a round trip per tile."""
        if self._names is None or self._names_scan != self._lastscan:
            pairs = await self.album_artists()
            self._names = {i: n for i, n in pairs}
            self._names_scan = self._lastscan
        return self._names.get(artist_id)

    async def album_titles(self, artist_id: int) -> list[str]:
        """The titles this library holds for one album artist.

        **The sweep stores a cover per album we own, not per release group
        MusicBrainz knows** (ADR-0059, corrected 2026-09-24): keying on their
        catalogue put 16,391 rows in the store for a large library, and
        none of the extras is ever read.
        """
        result = await self._rpc(
            ["albums", 0, 2000, f"artist_id:{artist_id}", await self._role()]
        )
        loop = (result or {}).get("albums_loop") or []
        return [row.get("album") or "" for row in loop if row.get("album")]

    async def album_artists(self) -> list[tuple[int, str]]:
        """Every album artist, `(id, name)`, for the artwork sweep.

        **All of them in one call**, which is what a sweep wants and what a
        screen must never do: 917 on George's library against thousands of contributors. Uncached deliberately - a sweep is the one caller that
        wants what LMS has now rather than what it had when the page opened.
        """
        result = await self._rpc(["artists", 0, 100000, await self._role()])
        loop = (result or {}).get("artists_loop") or []
        various = await self._various_artists()
        pairs = [(various["id"], various["name"])] if various and various["name"] else []
        return pairs + [
            (_int(row.get("id")), row.get("artist") or "")
            for row in loop
            if row.get("artist") and not (various and _int(row.get("id")) == various["id"])
        ]

    async def artists(self, offset: int = 0, limit: int = 1000) -> dict:
        """Album artists (George, 2026-09-17), in LMS's order, each with
        LMS's own letter (`textkey`) - ADR-0038 §1a: however LMS files, so do
        we.

        With the one artists list on, Various Artists is position 0, as in
        LMS's own list, and the role query's rows come after it, so a page
        past the first reads one row earlier (Queries.pm `_fixCount` does
        the same).
        """
        role = await self._role()
        various = await self._various_artists()
        items = []
        if various is None:
            result = await self._cached(["artists", offset, limit, role, "tags:s"])
        elif offset == 0:
            result = await self._cached(["artists", 0, max(limit - 1, 0), role, "tags:s"])
            # LMS keys it " ", which the rail files under #.
            items = [{**various, "letter": "#"}][:limit]
        else:
            result = await self._cached(["artists", offset - 1, limit, role, "tags:s"])
        items += [
            {
                "id": _int(a.get("id")),
                "name": a.get("artist"),
                "letter": _letter(a.get("textkey")),
            }
            for a in result.get("artists_loop", [])
            # Also a row when it is album artist of an album not flagged a
            # compilation; listed once.
            if not (various and _int(a.get("id")) == various["id"])
        ]
        return {
            "count": (_int(result.get("count")) or 0) + (1 if various else 0),
            "offset": offset,
            "items": items,
        }

    async def artist_tracks(self, artist_id: int, limit: int = 1000) -> list[dict]:
        """Every track by this artist that is on the device.

        The artist page's Popular list is what the wider world plays *and*
        this library holds: a chart of tracks nobody here can play would be
        an advertisement, not a feature (the design's own note).
        """
        result = await self._cached(
            ["titles", 0, limit, f"artist_id:{artist_id}", f"tags:{TRACK_TAGS}"]
        )
        return [self._track(t) for t in result.get("titles_loop", [])]

    async def artist_genres(self, artist_id: int) -> list[str]:
        """The artist's genres, for the tag pills under their name.

        LMS answers this from its own tables, so no provider and no network
        lookup is involved: this is the library's own record, like the year.
        The enrichment service publishes no tags at all, which is why the
        pills were never drawn.

        **From the artist's own albums only** (ADR-0191 C8): `genres
        artist_id:` counts every track in any role, so one track on a
        sampler brought the sampler's genre. `genres` takes one album id,
        so one query per album, at once, each cached.

        "No Genre" is LMS's placeholder for tracks that carry none. It is a
        real row in its genre table and would render as a pill reading "No
        Genre", which says less than nothing, so it is dropped here rather
        than in the panel - every surface that asks wants the same answer.
        """
        own = [album for album, appears in await self._discography(artist_id) if not appears]
        found = await asyncio.gather(
            *(self._cached(["genres", 0, 50, f"album_id:{album['id']}"]) for album in own)
        )
        names = {
            (g.get("genre") or "").strip()
            for result in found
            for g in result.get("genres_loop", [])
        }
        return sorted((n for n in names if n and n.casefold() != "no genre"), key=str.casefold)

    async def artist_albums(self, artist_id: int) -> list[dict]:
        """The discography, newest first (George, 2026-09-18), each album
        with LMS's own `release_type` for grouping (ADR-0038 §1a).

        LMS returns these alphabetically. Its `release_type` is still taken
        exactly as given; only the order is ours, because a discography
        reads by year. A compilation the artist only appears on is the
        exception: release type `COMPILATION`, after every album of their
        own whatever its year (ADR-0191 D2), so the artist page draws its
        group last and Browse's middle pane, which has no groups, lists it
        last.
        """
        return [album for album, _ in await self._discography(artist_id)]

    async def _discography(self, artist_id: int) -> list[tuple[dict, bool]]:
        """`(album, appears_on)`, in the order `artist_albums` gives.

        Appears on: flagged a compilation, and the artist not its album
        artist (Finding 165 §3) - LMS keeps track artists on a compilation
        as ARTIST, which a role query matches. An artist's own compilation
        (a best-of) keeps its place. No roles at all is Various Artists'
        own page: LMS answers its id with every compilation, whoever is on
        it (Queries.pm).
        """
        result = await self._cached(
            ["albums", 0, 1000, f"artist_id:{artist_id}", await self._role(), f"tags:{DISCOGRAPHY_TAGS}"]
        )
        # An unknown id and an artist with no albums both come back empty;
        # LMS gives no way to tell them apart in this query.
        out = []
        for raw in result.get("albums_loop", []):
            # The discography draws 132px cards, on the artist page and in
            # Browse's middle pane.
            album = self._album(raw, ARTWORK_THUMB)
            roles = [r for r in str(raw.get("role_ids") or "").split(",") if r]
            appears = bool(_int(raw.get("compilation"))) and bool(roles) and ALBUMARTIST_ROLE not in roles
            if appears:
                album["release_type"] = APPEARS_ON
            out.append((album, appears))
        # Undated albums last rather than first, and same-year albums by
        # title, so the order is stable between reads.
        out.sort(key=lambda p: (p[1], -(p[0]["year"] or 0), (p[0]["title"] or "").casefold()))
        return out

    async def album(self, album_id: int) -> dict:
        found = await self._cached(["albums", 0, 1, f"album_id:{album_id}", f"tags:{ALBUM_TAGS}"])
        loop = found.get("albums_loop", [])
        if not loop:
            # ADR-0191 C11: likely an id from before a scan. Looked at now,
            # not within the minute, so what the panel reads next to find
            # the album again is from after it.
            await self._check_lastscan(force=True)
            raise NotFound(f"album {album_id}")
        tracks = await self._cached(
            ["titles", 0, 1000, f"album_id:{album_id}", "sort:tracknum", f"tags:{TRACK_TAGS}"]
        )
        album = self._album(loop[0])
        album["tracks"] = [self._track(t) for t in tracks.get("titles_loop", [])]
        return album

    # --- actions -----------------------------------------------------------

    async def act(
        self, kind: str, item_id: int, action: str, playlist_id: int | None = None,
        track_id: str | None = None,
    ) -> dict:
        """Play something, or add it to the queue (ADR-0038 §3, §5).

        One `playlistcontrol` per action, as measured: a load replaces the
        queue and starts playing, an add appends without interrupting
        (Finding 029 §7). Nothing here powers the player on - LMS does that
        itself, which is what makes the library able to start playback at
        all (ADR-0038 §4, ADR-0027).

        **Play means in order** (George, 2026-09-18): LMS's own shuffle is
        turned off first. With it on, a freshly loaded album starts at a
        random track and an artist starts mid-album, which is what George
        saw. The design gives shuffle its own button, so Play is the
        in-order one; the panel is knowingly changing a player setting that
        LMS's own apps show.

        Returns what LMS reported, which is the number of tracks it acted
        on; a `200` means the command was sent, and what happened is read
        from `/state` (ADR-0037 §1).
        """
        if kind == "queue":
            return await self._queue_action(item_id, action, track_id)
        if kind not in TARGETS or action not in {**ACTIONS, PLAYLIST_ACTION: ""}:
            raise NotFound(f"{action} {kind}")
        if action == PLAYLIST_ACTION:
            return await self._add_to_playlist(kind, item_id, playlist_id)
        player = self._player_id()
        if not player:
            raise NoPlayer("the Lyrion player has not been resolved yet")
        # Looked up before anything is sent: Lyrion's load stops the music
        # and empties the queue before it looks the id up, then closes the
        # connection on an album or artist that has gone (Finding 165 §2).
        if not await self.exists(kind, item_id):
            raise Gone(f"{kind} {item_id}")
        if action in ("play", "shuffle"):
            await self._rpc(["playlist", "shuffle", 1 if action == "shuffle" else 0], player)
        try:
            result = await self._rpc(
                ["playlistcontrol", ACTIONS[action], f"{TARGETS[kind]}:{item_id}"], player
            )
        except LibraryRefused:
            # Gone between the lookup and the load (a scan under way). Never
            # sent again: a second load would empty the queue again.
            if not await self.exists(kind, item_id):
                raise Gone(f"{kind} {item_id}") from None
            raise
        count = _int(result.get("count"))
        if not count:
            # Nothing acted on: an unknown track or playlist id gets a count
            # of 0 rather than a closed connection.
            raise NotFound(f"{kind} {item_id}")
        logger.info("library: %s %s %s -> %s tracks", action, kind, item_id, count)
        # Playing or adding replaces or extends the queue, so the rail wants
        # it now rather than in a second's time (ADR-0071).
        await self._queue_changed()
        return {"tracks": count}

    async def _queue_action(self, index: int, action: str, track_id: str | None = None) -> dict:
        """Jump to a position in the queue, or drop it. The rail addresses
        the queue by position because that is what LMS's own commands take
        and what the rail shows. With the row's `track_id`, only while that
        track is still there (ADR-0199 E2): a position can move under a
        second press before the first one's update arrives."""
        command = QUEUE_ACTIONS.get(action)
        if command is None:
            raise NotFound(f"{action} on the queue")
        player = self._player_id()
        if not player:
            raise NoPlayer("the Lyrion player has not been resolved yet")
        # One at a time (review of E2, 2026-12-17): two presses within one
        # round trip to Lyrion both passed the check, and the second took
        # the track that had moved into the place.
        async with self._queue_lock:
            if track_id is not None and action != "clear":
                there = (await self._rpc(["status", index, 1], player)).get("playlist_loop") or [{}]
                if str(there[0].get("id")) != str(track_id):
                    raise NotFound(f"track {track_id} at position {index}")
            await self._rpc(command if action == "clear" else [*command, index], player)
        logger.info("library: queue %s %s", action, "" if action == "clear" else index)
        await self._queue_changed()
        return {"index": index}

    def on_queue_changed(self, callback) -> None:
        """Called after this daemon changes the queue (ADR-0071)."""
        self._on_queue_changed = callback

    async def exists(self, kind: str, item_id: int) -> bool:
        """Whether the library still holds this album, artist, track or
        playlist: Lyrion answers a lookup of one it does not hold with a
        count of 0, for every kind (Finding 165 §2). Never cached - the point
        is to see a rescan the cache has not seen yet."""
        if kind == "playlist":
            found = await self._rpc(["playlists", "tracks", 0, 1, f"playlist_id:{item_id}"])
            if _int(found.get("count")):
                return True
            # An empty playlist counts 0 too, and is still there.
            return item_id in {p["id"] for p in await self._library_playlists()}
        found = await self._rpc(["titles", 0, 1, f"{TARGETS[kind]}:{item_id}"])
        return bool(_int(found.get("count")))

    async def _queue_changed(self) -> None:
        if self._on_queue_changed is None:
            return
        try:
            await self._on_queue_changed()
        except Exception as exc:
            # The push will bring it along in a moment either way, so this
            # is a lost second, not a lost update.
            logger.info("library: could not re-read the queue at once (%s)", exc)

    async def _add_to_playlist(self, kind: str, item_id: int, playlist_id: int | None) -> dict:
        """Add an album, artist, track or playlist's tracks to a library
        playlist (ADR-0038 §3).

        LMS has no command that adds a whole album: `playlists edit cmd:add`
        takes one `url:` at a time, and silently ignores an `album_id` or
        `track_id` given to it (Finding 029 §3). The tracks are resolved
        first, then added in order.
        """
        if playlist_id is None:
            raise NotFound("a playlist to add to")
        if playlist_id not in {p["id"] for p in await self._library_playlists()}:
            # A plugin's playlist is not ours to write to, and an unknown id
            # is not a playlist at all (ADR-0038 §1).
            raise NotFound(f"library playlist {playlist_id}")
        if kind == "playlist":
            tracks = await self._rpc(
                ["playlists", "tracks", 0, 1000, f"playlist_id:{item_id}", "tags:u"]
            )
            urls = [t.get("url") for t in tracks.get("playlisttracks_loop", [])]
        else:
            query = ["titles", 0, 1000, f"{TARGETS[kind]}:{item_id}", "tags:u"]
            if kind == "album":
                query.append("sort:tracknum")
            found = await self._rpc(query)
            urls = [t.get("url") for t in found.get("titles_loop", [])]
        urls = [u for u in urls if u]
        if not urls:
            raise NotFound(f"{kind} {item_id}")
        for url in urls:
            await self._rpc(["playlists", "edit", "cmd:add", f"playlist_id:{playlist_id}", f"url:{url}"])
        logger.info(
            "library: added %s tracks from %s %s to playlist %s",
            len(urls), kind, item_id, playlist_id,
        )
        return {"tracks": len(urls)}

    # --- playlists ---------------------------------------------------------

    async def _library_playlists(self) -> list[dict]:
        """LMS library playlists only, never a plugin's (George,
        2026-09-17). They are `file:` URLs; Qobuz's are `qobuz:`. LMS's own
        `search:` does not filter playlists and `0 0` returns no count
        (Finding 029 §3), so the whole list is read and filtered here."""
        result = await self._rpc(["playlists", 0, 10000, "tags:su"])
        return [
            {"id": _int(p.get("id")), "name": p.get("playlist")}
            for p in result.get("playlists_loop", [])
            if str(p.get("url", "")).startswith("file:")
        ]

    async def playlists(self) -> list[dict]:
        playlists = await self._library_playlists()
        for playlist in playlists:
            tracks = await self._rpc(["playlists", "tracks", 0, 1, f"playlist_id:{playlist['id']}"])
            playlist["tracks"] = _int(tracks.get("count")) or 0
        return playlists

    async def playlist(self, playlist_id: int, offset: int = 0, limit: int = 1000) -> dict:
        playlists = await self._library_playlists()
        match = next((p for p in playlists if p["id"] == playlist_id), None)
        if match is None:
            raise NotFound(f"playlist {playlist_id}")
        result = await self._rpc(
            ["playlists", "tracks", offset, limit, f"playlist_id:{playlist_id}", f"tags:{TRACK_TAGS}"]
        )
        return {
            "id": playlist_id,
            "name": match["name"],
            "count": _int(result.get("count")) or 0,
            "offset": offset,
            "items": [self._track(t) for t in result.get("playlisttracks_loop", [])],
        }
