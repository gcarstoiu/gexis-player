"""Phase 7 step 3: library reads (ADR-0038 §1, §5-7).

The LMS replies here are made up (George, 2026-09-17: no library data from
George's server in this public repository). Their *shape* follows what Finding
029 recorded against LMS 9.1.1: which loop each list arrives in, which
fields are strings, that library playlists are `file:` URLs and plugin
ones are not, that `release_type` comes as LMS's combined values.
"""
from __future__ import annotations

import asyncio

import pytest
from aiohttp.test_utils import TestClient, TestServer

from gexis_core import library as library_module
from gexis_core.library import (
    Gone,
    LibraryRefused,
    LibraryUnavailable,
    LmsLibrary,
    NoPlayer,
    NotFound,
)
from gexis_core.state import StateStore
from gexis_core.wsserver import StateServer

BASE = "http://lms.test:9000"

ALBUMS = [
    {"id": 101, "album": "First Light", "artist": "Aria Nova", "artist_id": 7, "year": 2019,
     "artwork_track_id": "a1b2c3d4", "release_type": "ALBUM"},
    {"id": 102, "album": "Live at the Harbour", "artist": "Aria Nova", "artist_id": 7, "year": 0,
     "release_type": "ALBUM LIVE"},
    {"id": 103, "album": "Second Light", "artist": "Aria Nova", "artist_id": 7, "year": 2024,
     "release_type": "EP"},
]
ARTISTS = [
    {"id": 1, "artist": "4 Winds", "textkey": "4"},
    {"id": 7, "artist": "Aria Nova", "textkey": "N"},
    {"id": 9, "artist": "Çelik Band", "textkey": "Ç"},
    {"id": 11, "artist": "Íñigo Vega", "textkey": "Í"},
]
TRACKS = [
    {"id": 5001, "title": "Opening", "tracknum": "1", "disc": "1", "duration": 201.5,
     "artist": "Aria Nova", "coverid": "a1b2c3d4", "url": "file:///music/opening.flac"},
    {"id": 5002, "title": "Closing", "tracknum": "2", "duration": "180", "artist": "Aria Nova",
     "url": "file:///music/closing.flac"},
]
PLAYLISTS = [
    {"id": 900, "playlist": "Sunday", "url": "file:///playlist/Sunday.m3u"},
    {"id": 901, "playlist": "Streaming Mix", "url": "qobuz://123.qbz"},
    {"id": 902, "playlist": "Empty", "url": "file:///playlist/Empty.m3u"},
]
#: Various Artists as LMS puts it first in its one list: keyed " " (Finding 165 §1).
VARIOUS = {"id": 3, "artist": "Various Artists", "textkey": " "}
#: With tags w and R (Finding 165 §3): a sampler Aria Nova has one track on
#: (ARTIST only), the newest of all; her own best-of, flagged a compilation
#: too; her own album, roles ALBUMARTIST and TRACKARTIST.
DISCOGRAPHY = [
    {"id": 201, "album": "Harbour Sampler", "artist": "Various Artists", "artist_id": 3, "year": 2025,
     "release_type": "ALBUM", "compilation": "1", "role_ids": "1"},
    {"id": 202, "album": "The Best of Aria Nova", "artist": "Aria Nova", "artist_id": 7, "year": 2021,
     "release_type": "ALBUM", "compilation": "1", "role_ids": "5"},
    {"id": 203, "album": "First Light", "artist": "Aria Nova", "artist_id": 7, "year": 2019,
     "release_type": "ALBUM", "compilation": "0", "role_ids": "5,6"},
]


class FakeLms:
    """Answers `LmsLibrary._rpc` from the made-up data and records every
    command, so a test can tell a cached read from a fresh one."""

    def __init__(self):
        self.commands = []
        self.players = []
        self.lastscan = "1700000000"
        self.rescan = False
        self.unreachable = False
        self.control_count = 12
        #: Ids a rescan took away, as `album_id:28`: a lookup finds nothing,
        #: and a `playlistcontrol` closes the connection as Lyrion 9.1.1
        #: does (Finding 165 §2).
        self.gone = set()
        #: An id that goes once the first `playlistcontrol` is sent (a scan
        #: started between the lookup and the load).
        self.goes_at_load = None
        #: `playlistcontrol` refused whatever the id (Lyrion failing on
        #: something else).
        self.refuse_loads = False
        #: Lyrion's `useUnifiedArtistsList`.
        self.unified = False
        #: Whether the library has compilations, so the one list starts
        #: with Various Artists.
        self.various = True
        self.albums = list(ALBUMS)
        self.artists = list(ARTISTS)
        self.genres = {}
        #: The player's queue, as `status <start> <count>` reads it.
        self.queue = [5001, 5002, 5001, 5002, 5001]

    async def __call__(self, command, player=""):
        self.commands.append(list(command))
        self.players.append(player)
        if self.unreachable:
            raise LibraryUnavailable("connection refused")
        what = command[0]
        args = [str(c) for c in command]
        if what == "playlistcontrol":
            if self.goes_at_load:
                self.gone.add(self.goes_at_load)
            if self.refuse_loads or self.gone.intersection(args):
                raise LibraryRefused("Server disconnected")
            return {"count": self.control_count} if self.control_count else {}
        if what in ("titles", "playlists") and self.gone.intersection(args):
            return {"count": 0}
        if what == "serverstatus":
            return {"rescan": 1} if self.rescan else {"lastscan": self.lastscan}
        if what == "pref" and command[1] == "useUnifiedArtistsList":
            return {"_p2": "1" if self.unified else "0"}
        if what == "albums":
            if any(a.startswith("album_id:") for a in args):
                wanted = int(next(a for a in args if a.startswith("album_id:")).split(":")[1])
                loop = [a for a in self.albums if a["id"] == wanted]
            else:
                loop = self.albums[: int(command[2])]
            return {"count": len(self.albums), "albums_loop": loop}
        if what == "artists":
            rows = self.artists
            if self.unified and self.various and not any(a.startswith("role_id:") for a in args):
                rows = [VARIOUS, *rows]
            start, quantity = int(command[1]), int(command[2])
            return {"count": len(rows), "artists_loop": rows[start:start + quantity]}
        if what == "genres":
            wanted = int(next(a for a in args if a.startswith("album_id:")).split(":")[1])
            return {"genres_loop": [{"genre": g} for g in self.genres.get(wanted, [])]}
        if what == "browselibrary":
            return {"item_loop": [{"text": "Aria Nova", "commonParams": {"artist_id": 7}}]}
        if what == "titles":
            return {"count": len(TRACKS), "titles_loop": TRACKS}
        if what == "playlists" and command[1] == "edit":
            return {}
        if what == "playlist" and command[1] in ("shuffle", "index", "delete", "clear"):
            return {}
        if what == "status":
            start, count = int(command[1]), int(command[2])
            return {"playlist_loop": [{"playlist index": n, "id": t}
                                      for n, t in enumerate(self.queue)][start:start + count]}
        if what == "playlists" and command[1] == "tracks":
            pid = int(next(a for a in args if a.startswith("playlist_id:")).split(":")[1])
            tracks = TRACKS if pid == 900 else []
            return {"count": len(tracks), "playlisttracks_loop": tracks[: int(command[3])]}
        if what == "playlists":
            return {"count": len(PLAYLISTS), "playlists_loop": PLAYLISTS}
        raise AssertionError(f"unexpected command {command}")

    def reads(self):
        return [c for c in self.commands if c[0] not in ("serverstatus", "pref")]

    def roles(self):
        return {a for c in self.commands for a in map(str, c) if a.startswith("role_id:")}


@pytest.fixture
def lms(monkeypatch):
    fake = FakeLms()
    monkeypatch.setattr(LmsLibrary, "_rpc", fake)
    return fake


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _lib(clock=None):
    return LmsLibrary(
        "lms.test", 9000, player_id=lambda: "aa:bb:cc:dd:ee:ff", clock=clock or Clock()
    )


# --- the reads -------------------------------------------------------------


@pytest.mark.asyncio
async def test_counts_are_album_artists_and_library_playlists_only(lms):
    counts = await _lib().counts()

    assert counts == {"albums": 3, "artists": 4, "playlists": 2}
    assert ["artists", 0, 1, "role_id:ALBUMARTIST"] in lms.commands


@pytest.mark.asyncio
async def test_new_music_asks_for_ten_newest_and_maps_artwork_as_o_jpg(lms):
    """Thumb-sized: the strip draws 176px cards, and ten 500px covers in
    them made it scroll unevenly on the panel (George, 2026-09-17)."""
    albums = await _lib().new_music()

    assert lms.reads()[0][:4] == ["albums", 0, library_module.NEW_MUSIC_COUNT, "sort:new"]
    assert albums[0] == {
        "id": 101,
        "title": "First Light",
        "artist": "Aria Nova",
        "artist_id": 7,
        "year": 2019,
        "release_type": "ALBUM",
        "artwork": f"{BASE}/music/a1b2c3d4/cover_200x200_o.jpg",
    }


@pytest.mark.asyncio
async def test_an_album_without_artwork_or_year_gets_none_for_both(lms):
    albums = await _lib().new_music()

    assert albums[1]["artwork"] is None
    assert albums[1]["year"] is None


@pytest.mark.asyncio
async def test_the_jump_rail_letter_folds_accents_and_digits(lms):
    """George, 2026-09-18: fold LMS's `Ç` and `Í` into C and I. The design's
    rail is `#` then A-Z, and LMS hands back an accented key for two artists
    on his server and a digit for each numeric name (Finding 029 §2). The
    order stays LMS's own (ADR-0038 §1a); only the rail letter is folded."""
    page = await _lib().artists()

    assert [a["letter"] for a in page["items"]] == ["#", "N", "C", "I"]
    assert page["count"] == 4
    assert "role_id:ALBUMARTIST" in lms.reads()[0]


@pytest.mark.asyncio
async def test_artists_page_passes_offset_and_limit(lms):
    page = await _lib().artists(offset=1, limit=1)

    assert page["offset"] == 1
    assert [a["name"] for a in page["items"]] == ["Aria Nova"]


@pytest.mark.asyncio
async def test_the_discography_is_newest_first_with_undated_albums_last(lms):
    """George, 2026-09-18: by year, newest on top. LMS returns them
    alphabetically; its release types are still taken as given."""
    albums = await _lib().artist_albums(7)

    assert [a["title"] for a in albums] == ["Second Light", "First Light", "Live at the Harbour"]
    assert [a["release_type"] for a in albums] == ["EP", "ALBUM", "ALBUM LIVE"]
    assert "artist_id:7" in lms.reads()[0]
    assert "role_id:ALBUMARTIST" in lms.reads()[0]


@pytest.mark.asyncio
async def test_album_carries_its_tracks_with_numbers_and_durations(lms):
    album = await _lib().album(101)

    assert album["title"] == "First Light"
    # The page draws 264px, so it asks for the 300 step - not the 500 the
    # now playing well needs (Phase 7a step 1).
    assert album["artwork"] == f"{BASE}/music/a1b2c3d4/cover_300x300_o.jpg"
    assert album["tracks"][0] == {
        "id": 5001,
        "title": "Opening",
        "artist": "Aria Nova",
        "tracknum": 1,
        "disc": 1,
        "duration": 201.5,
        # A row's thumbnail, not the page's cover.
        "artwork": f"{BASE}/music/a1b2c3d4/cover_100x100_o.jpg",
    }
    assert album["tracks"][1]["duration"] == 180.0
    assert album["tracks"][1]["disc"] is None
    assert "sort:tracknum" in lms.reads()[1]


@pytest.mark.asyncio
async def test_an_unknown_album_is_not_found(lms):
    with pytest.raises(NotFound):
        await _lib().album(999)


@pytest.mark.asyncio
async def test_playlists_are_library_ones_with_track_counts(lms):
    """George, 2026-09-17: LMS library playlists only, not a plugin's."""
    playlists = await _lib().playlists()

    assert playlists == [
        {"id": 900, "name": "Sunday", "tracks": 2},
        {"id": 902, "name": "Empty", "tracks": 0},
    ]


@pytest.mark.asyncio
async def test_a_plugin_playlist_cannot_be_opened_by_id(lms):
    with pytest.raises(NotFound):
        await _lib().playlist(901)


@pytest.mark.asyncio
async def test_a_playlist_page_has_its_tracks(lms):
    page = await _lib().playlist(900, offset=0, limit=1)

    assert page["name"] == "Sunday"
    assert page["count"] == 2
    assert [t["title"] for t in page["items"]] == ["Opening"]


# --- the cache -------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_second_read_comes_from_the_cache(lms):
    lib = _lib()
    await lib.album(101)
    before = len(lms.reads())

    await lib.album(101)

    assert len(lms.reads()) == before


@pytest.mark.asyncio
async def test_lastscan_is_not_asked_again_within_the_check_interval(lms):
    clock = Clock()
    lib = _lib(clock)
    await lib.new_music()
    clock.now += library_module.LASTSCAN_CHECK_S - 1

    await lib.new_music()

    assert [c[0] for c in lms.commands].count("serverstatus") == 1


@pytest.mark.asyncio
async def test_a_rescan_drops_the_cache(lms):
    """A full rescan renumbers every id (Finding 029 §4)."""
    clock = Clock()
    lib = _lib(clock)
    await lib.album(101)
    lms.lastscan = "1700009999"
    clock.now += library_module.LASTSCAN_CHECK_S
    before = len(lms.reads())

    await lib.album(101)

    assert len(lms.reads()) > before


@pytest.mark.asyncio
async def test_nothing_is_cached_while_a_scan_runs(lms):
    lms.rescan = True
    clock = Clock()
    lib = _lib(clock)
    await lib.new_music()
    clock.now += library_module.LASTSCAN_CHECK_S
    before = len(lms.reads())

    await lib.new_music()

    assert len(lms.reads()) > before


# --- a rescan reaches the panel (ADR-0191 C9) -------------------------------


def _told(lib):
    told = []
    lib.on_library_changed(lambda: told.append(1))
    return told


@pytest.mark.asyncio
async def test_a_scan_that_settled_on_a_new_value_is_told_once(lms):
    """Found on a test player: a scan gave lately added albums new ids, and
    the panel kept Home's row from before it until Home opened again."""
    clock = Clock()
    lib = _lib(clock)
    told = _told(lib)
    await lib.check()
    assert told == [], "the first value after a start is not a change"

    lms.lastscan = "1700009999"
    clock.now += library_module.LASTSCAN_CHECK_S
    await lib.check()
    clock.now += library_module.LASTSCAN_CHECK_S
    await lib.check()

    assert told == [1]


@pytest.mark.asyncio
async def test_a_scan_seen_running_is_told_when_it_settles(lms):
    clock = Clock()
    lib = _lib(clock)
    told = _told(lib)
    await lib.check()
    lms.rescan = True
    clock.now += library_module.LASTSCAN_CHECK_S
    await lib.check()
    assert told == [], "ids are in flux until it settles"

    lms.rescan = False
    lms.lastscan = "1700009999"
    clock.now += library_module.LASTSCAN_CHECK_S
    await lib.check()

    assert told == [1]


@pytest.mark.asyncio
async def test_a_core_started_during_a_scan_tells_when_it_settles(lms):
    """The panel may have read ids that the end of the scan changed."""
    lms.rescan = True
    clock = Clock()
    lib = _lib(clock)
    told = _told(lib)
    await lib.check()

    lms.rescan = False
    clock.now += library_module.LASTSCAN_CHECK_S
    await lib.check()

    assert told == [1]


@pytest.mark.asyncio
async def test_the_one_list_setting_changing_is_told(lms):
    clock = Clock()
    lib = _lib(clock)
    told = _told(lib)
    await lib.check()

    lms.unified = True
    clock.now += library_module.LASTSCAN_CHECK_S
    await lib.check()

    assert told == [1]


@pytest.mark.asyncio
async def test_an_album_not_found_looks_at_the_scan_at_once(lms):
    """C11: the panel looks for the album again straight after the 404,
    and must read the library from after the scan, not the minute's cache."""
    clock = Clock()
    lib = _lib(clock)
    told = _told(lib)
    await lib.new_music()
    lms.lastscan = "1700009999"
    clock.now += 1

    with pytest.raises(library_module.NotFound):
        await lib.album(999)

    assert told == [1]
    assert [c[0] for c in lms.commands].count("serverstatus") == 2


@pytest.mark.asyncio
async def test_the_check_keeps_to_the_minute(lms):
    """The core's own loop and a screen's reads share one look a minute."""
    clock = Clock()
    lib = _lib(clock)
    await lib.new_music()
    clock.now += library_module.LASTSCAN_CHECK_S - 1

    await lib.check()

    assert [c[0] for c in lms.commands].count("serverstatus") == 1


@pytest.mark.asyncio
async def test_playlists_are_never_cached(lms):
    """They change from any LMS app without a scan."""
    lib = _lib()
    await lib.playlists()
    before = len(lms.reads())

    await lib.playlists()

    assert len(lms.reads()) > before


# --- Lyrion's one artists list (ADR-0191 D1, C1, C2) -----------------------


async def _every_role_query(lib):
    await lib.counts()
    await lib.played_artists("popular")
    await lib.album_titles(7)
    await lib.album_artists()
    await lib.artists()
    await lib.artist_albums(7)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "unified, role",
    [(False, "role_id:ALBUMARTIST"), (True, "role_id:ALBUMARTIST,ARTIST")],
)
async def test_the_six_role_queries_follow_the_one_artists_list(lms, unified, role):
    """With the list on, LMS stops adding ARTIST to `role_id:ALBUMARTIST`, so
    artists on albums with no album-artist tag went missing (Finding 165
    §1). With it off `ALBUMARTIST,ARTIST` would let in artists found only on
    compilations, so it stays as it was."""
    lms.unified = unified

    await _every_role_query(_lib())

    assert lms.roles() == {role}
    assert sum(1 for c in lms.commands if role in c) == 6


@pytest.mark.asyncio
async def test_the_setting_is_read_with_lastscan_and_a_change_drops_the_cache(lms):
    """`lastscan` does not change when the setting does (ADR-0191 C1)."""
    clock = Clock()
    lib = _lib(clock)
    await lib.artists()
    await lib.album(101)
    clock.now += library_module.LASTSCAN_CHECK_S - 1
    lms.unified = True
    await lib.artists()
    assert lms.roles() == {"role_id:ALBUMARTIST"}, "not asked again within the check interval"
    before = len(lms.reads())

    clock.now += 1
    page = await lib.artists()
    await lib.album(101)

    assert [c[0] for c in lms.commands].count("pref") == 2
    assert "role_id:ALBUMARTIST,ARTIST" in lms.roles()
    assert ["albums", 0, 1, "album_id:101", f"tags:{library_module.ALBUM_TAGS}"] in lms.reads()[before:]
    assert page["items"][0]["name"] == "Various Artists"


@pytest.mark.asyncio
async def test_with_the_one_list_on_various_artists_comes_first_and_counts(lms):
    """D1: album artists as with the list off, Various Artists included.
    LMS leaves it out of any list asked for by role while the list is on,
    and puts it first in its own, keyed " "."""
    lms.unified = True
    lib = _lib()

    page = await lib.artists()

    assert page["items"][0] == {"id": 3, "name": "Various Artists", "letter": "#"}
    assert [a["id"] for a in page["items"][1:]] == [a["id"] for a in ARTISTS]
    assert page["count"] == len(ARTISTS) + 1
    assert (await lib.counts())["artists"] == len(ARTISTS) + 1
    assert (await lib.album_artists())[0] == (3, "Various Artists")


@pytest.mark.asyncio
async def test_pages_with_various_artists_first_join_up_to_the_whole_list(lms):
    """Position 0 is Various Artists, so a later page reads one row earlier
    from LMS, as its own `_fixCount` does."""
    lms.unified = True
    lib = _lib()
    whole = (await lib.artists())["items"]

    paged = []
    for offset in range(0, len(whole), 2):
        page = await lib.artists(offset=offset, limit=2)
        assert page["count"] == len(whole)
        assert page["offset"] == offset
        paged += page["items"]

    assert paged == whole
    assert ["artists", 0, 1, "role_id:ALBUMARTIST,ARTIST", "tags:s"] in lms.commands
    assert ["artists", 1, 2, "role_id:ALBUMARTIST,ARTIST", "tags:s"] in lms.commands


@pytest.mark.asyncio
@pytest.mark.parametrize("unified, various", [(True, False), (False, True)])
async def test_no_various_artists_without_compilations_or_with_the_list_off(lms, unified, various):
    """With the list off the role query already carries it."""
    lms.unified, lms.various = unified, various
    lib = _lib()

    page = await lib.artists()

    assert [a["id"] for a in page["items"]] == [a["id"] for a in ARTISTS]
    assert page["count"] == len(ARTISTS)
    assert (await lib.counts())["artists"] == len(ARTISTS)
    assert (["artists", 0, 1, "tags:s"] in lms.commands) == unified


@pytest.mark.asyncio
async def test_various_artists_is_listed_once_when_the_role_query_has_it_too(lms):
    """An album with Various Artists as album artist but not flagged a
    compilation puts it in the role query's rows as well."""
    lms.unified = True
    lms.artists = [ARTISTS[0], VARIOUS, *ARTISTS[1:]]

    page = await _lib().artists()

    assert [a["id"] for a in page["items"]].count(3) == 1
    assert [p[0] for p in await _lib().album_artists()].count(3) == 1


# --- compilations on an artist's page (ADR-0191 D2, C7, C8) ----------------


@pytest.mark.asyncio
async def test_a_compilation_the_artist_only_appears_on_is_its_own_group_last(lms):
    """Finding 165 §3: LMS keeps track artists on a compilation as ARTIST,
    which the role query matches. Lyrion's own page groups compilations
    apart; ours puts them after every album of the artist's own, whatever
    the year. An own best-of keeps its place and LMS's release type."""
    lms.albums = list(DISCOGRAPHY)

    albums = await _lib().artist_albums(7)

    assert [(a["title"], a["release_type"]) for a in albums] == [
        ("The Best of Aria Nova", "ALBUM"),
        ("First Light", "ALBUM"),
        ("Harbour Sampler", "COMPILATION"),
    ]
    assert f"tags:{library_module.ALBUM_TAGS}wR" in lms.reads()[0]
    assert set(albums[0]) == {"id", "title", "artist", "artist_id", "year", "release_type", "artwork"}


@pytest.mark.asyncio
async def test_various_artists_own_page_keeps_its_compilations_as_they_are(lms):
    """LMS answers Various Artists' id with every compilation, including any
    it is not credited on (no roles at all)."""
    lms.albums = [
        {**DISCOGRAPHY[0], "role_ids": "5"},
        {**DISCOGRAPHY[0], "id": 204, "album": "Club Mix", "role_ids": ""},
    ]

    albums = await _lib().artist_albums(3)

    assert [a["release_type"] for a in albums] == ["ALBUM", "ALBUM"]


@pytest.mark.asyncio
async def test_genre_pills_come_from_the_artists_own_albums_only(lms):
    """`genres artist_id:` counted the sampler's genre in (Finding 165 §3).
    One query per own album; "No Genre" still dropped; each genre once."""
    lms.albums = list(DISCOGRAPHY)
    lms.genres = {201: ["Pop"], 202: ["Jazz", "No Genre"], 203: ["jazz fusion", "Blues", "Jazz"]}
    lib = _lib()

    genres = await lib.artist_genres(7)

    assert genres == ["Blues", "Jazz", "jazz fusion"]
    asked = [c for c in lms.reads() if c[0] == "genres"]
    assert sorted(c[3] for c in asked) == ["album_id:202", "album_id:203"]
    assert all(c[:3] == ["genres", 0, 50] for c in asked)
    before = len(lms.reads())
    assert await lib.artist_genres(7) == genres
    assert len(lms.reads()) == before, "cached"


# --- actions ---------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind, item_id, action, expected",
    [
        ("album", 101, "play", ["playlistcontrol", "cmd:load", "album_id:101"]),
        ("artist", 7, "play", ["playlistcontrol", "cmd:load", "artist_id:7"]),
        ("track", 5001, "play", ["playlistcontrol", "cmd:load", "track_id:5001"]),
        ("playlist", 900, "play", ["playlistcontrol", "cmd:load", "playlist_id:900"]),
        ("album", 101, "add", ["playlistcontrol", "cmd:add", "album_id:101"]),
    ],
)
async def test_each_kind_and_action_sends_one_playlistcontrol(lms, kind, item_id, action, expected):
    """Finding 029 §7 measured all of these on the real player."""
    result = await _lib().act(kind, item_id, action)

    assert lms.commands[-1] == expected
    assert result == {"tracks": 12}


@pytest.mark.asyncio
async def test_play_turns_shuffle_off_first(lms):
    """George, 2026-09-18: Play means in order. With LMS's shuffle on, a
    freshly loaded album starts at a random track and an artist mid-album."""
    await _lib().act("album", 101, "play")

    assert lms.commands[-2:] == [
        ["playlist", "shuffle", 0],
        ["playlistcontrol", "cmd:load", "album_id:101"],
    ]


@pytest.mark.asyncio
async def test_shuffle_turns_it_on_and_loads(lms):
    """The design's Shuffle all: the same load, with LMS's shuffle the other
    way round (George, 2026-09-18)."""
    await _lib().act("playlist", 900, "shuffle")

    assert lms.commands[-2:] == [
        ["playlist", "shuffle", 1],
        ["playlistcontrol", "cmd:load", "playlist_id:900"],
    ]


@pytest.mark.asyncio
async def test_adding_to_the_queue_leaves_shuffle_alone(lms):
    """Adding does not start anything, so it has no business changing how
    the player is set."""
    await _lib().act("album", 101, "add")

    assert not [c for c in lms.commands if c[:2] == ["playlist", "shuffle"]]


@pytest.mark.asyncio
async def test_an_action_goes_to_the_adapter_s_player(lms):
    """The library plays on the player the renderer adapter arbitrates for,
    never one named here."""
    await _lib().act("album", 101, "play")

    assert lms.players[-1] == "aa:bb:cc:dd:ee:ff"


@pytest.mark.asyncio
async def test_an_unknown_kind_or_action_is_not_found(lms):
    for kind, action in (("genre", "play"), ("album", "delete")):
        with pytest.raises(NotFound):
            await _lib().act(kind, 1, action)
    assert not [c for c in lms.commands if c[0] == "playlistcontrol"]


@pytest.mark.asyncio
async def test_an_id_lms_acts_on_nothing_for_is_not_found(lms):
    """An unknown track or playlist id gets a count of 0 from Lyrion rather
    than a closed connection (Finding 165 §2)."""
    lms.control_count = 0

    with pytest.raises(NotFound):
        await _lib().act("album", 101, "play")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind, item_id, action, lookup",
    [
        ("album", 28, "play", ["titles", 0, 1, "album_id:28"]),
        ("artist", 28, "shuffle", ["titles", 0, 1, "artist_id:28"]),
        ("track", 28, "add", ["titles", 0, 1, "track_id:28"]),
        ("playlist", 28, "play", ["playlists", "tracks", 0, 1, "playlist_id:28"]),
    ],
)
async def test_a_gone_id_is_looked_up_first_and_nothing_is_sent(lms, kind, item_id, action, lookup):
    """Lyrion's load stops the music and empties the queue before it looks
    the id up (Finding 165 §2): a page opened before a rescan must not get
    that far, and shuffle stays as it was (ADR-0191 C3)."""
    lms.gone.add(f"{library_module.TARGETS[kind]}:{item_id}")

    with pytest.raises(Gone):
        await _lib().act(kind, item_id, action)

    assert lookup in lms.commands
    assert not [c for c in lms.commands if c[0] == "playlistcontrol"]
    assert not [c for c in lms.commands if c[:2] == ["playlist", "shuffle"]]


@pytest.mark.asyncio
async def test_an_empty_playlist_is_not_gone(lms):
    """Its lookup counts 0 tracks as a gone one does; it is still listed."""
    lms.control_count = 0

    with pytest.raises(NotFound) as raised:
        await _lib().act("playlist", 902, "play")

    assert not isinstance(raised.value, Gone)


@pytest.mark.asyncio
async def test_an_id_that_goes_during_the_load_is_gone_and_not_sent_again(lms):
    """A scan between the lookup and the load: Lyrion closes the connection,
    the id is looked up again, and the load is never repeated - a second
    one would empty the queue again (ADR-0191 C4)."""
    lms.goes_at_load = "album_id:101"

    with pytest.raises(Gone):
        await _lib().act("album", 101, "play")

    assert len([c for c in lms.commands if c[0] == "playlistcontrol"]) == 1
    assert [c for c in lms.commands if c[0] == "titles"] == [["titles", 0, 1, "album_id:101"]] * 2


@pytest.mark.asyncio
async def test_a_refused_load_of_an_id_still_there_stays_refused(lms):
    lms.refuse_loads = True

    with pytest.raises(LibraryRefused):
        await _lib().act("album", 101, "play")

    assert len([c for c in lms.commands if c[0] == "playlistcontrol"]) == 1


async def _raw_server(handler):
    """A bare TCP server, for what aiohttp's own test server will not do:
    close without a reply, or never answer."""
    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    return server, server.sockets[0].getsockname()[1]


@pytest.mark.asyncio
async def test_a_connection_closed_without_a_reply_is_refused():
    """Lyrion 9.1.1 answers any request it fails on by closing the socket
    (Finding 165 §2)."""
    async def close(reader, writer):
        await reader.read(1024)
        writer.close()

    server, port = await _raw_server(close)
    library = LmsLibrary("127.0.0.1", port, player_id=lambda: "aa:bb:cc:dd:ee:ff", clock=Clock())
    try:
        with pytest.raises(LibraryRefused):
            await library.rpc(["playlistcontrol", "cmd:load", "album_id:28"])
    finally:
        if library._http is not None:
            await library._http.close()
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_a_call_that_times_out_says_so():
    """A plain timeout had no message, so the panel's error had no reason
    (Finding 165 §2)."""
    done = asyncio.Event()

    async def silent(reader, writer):
        await reader.read(1024)
        await done.wait()
        writer.close()

    server, port = await _raw_server(silent)
    library = LmsLibrary("127.0.0.1", port, player_id=lambda: "aa:bb:cc:dd:ee:ff", clock=Clock())
    try:
        with pytest.raises(LibraryUnavailable) as raised:
            await library.rpc(["serverstatus", 0, 0], timeout=0.2)
        assert not isinstance(raised.value, LibraryRefused)
        assert "0.2" in str(raised.value)
    finally:
        done.set()
        if library._http is not None:
            await library._http.close()
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_nothing_is_sent_before_the_player_is_resolved():
    """The adapter resolves the player from its name at startup; until then
    there is nothing to play on."""
    library = LmsLibrary("lms.test", 9000, player_id=lambda: None, clock=Clock())

    with pytest.raises(NoPlayer):
        await library.act("album", 101, "play")


# --- the routes ------------------------------------------------------------


async def _get(path, library):
    server = StateServer(StateStore({}), library=library)
    async with TestClient(TestServer(server.make_app())) as client:
        resp = await client.get(path)
        return resp.status, await resp.json()


async def _post(path, library, body):
    server = StateServer(StateStore({}), library=library)
    async with TestClient(TestServer(server.make_app())) as client:
        resp = await client.post(path, json=body)
        return resp.status, await resp.json()


@pytest.mark.asyncio
async def test_routes_answer_503_when_the_library_is_not_wired():
    status, body = await _get("/library/counts", None)

    assert status == 503


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path, expect",
    [
        ("/library/counts", lambda b: b["albums"] == 3),
        ("/library/new", lambda b: b[0]["id"] == 101),
        ("/library/artists?offset=2&limit=5", lambda b: b["offset"] == 2 and b["items"][0]["id"] == 9),
        ("/library/artists/7/albums", lambda b: len(b) == 3),
        ("/library/albums/101", lambda b: len(b["tracks"]) == 2),
        ("/library/playlists", lambda b: len(b) == 2),
        ("/library/playlists/900", lambda b: b["name"] == "Sunday"),
    ],
)
async def test_each_read_has_a_route(lms, path, expect):
    status, body = await _get(path, _lib())

    assert status == 200
    assert expect(body)


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/library/radio", "/library/albums", "/library/albums/101/tracks"])
async def test_an_unknown_read_is_404(lms, path):
    status, _ = await _get(path, _lib())

    assert status == 404


@pytest.mark.asyncio
async def test_a_missing_album_is_404(lms):
    status, body = await _get("/library/albums/999", _lib())

    assert status == 404
    assert "not found" in body["error"]


@pytest.mark.asyncio
async def test_a_non_numeric_id_is_400(lms):
    status, _ = await _get("/library/albums/abc", _lib())

    assert status == 400


@pytest.mark.asyncio
async def test_lms_unreachable_is_502(lms):
    lms.unreachable = True

    status, body = await _get("/library/new", _lib())

    assert status == 502
    assert "Lyrion unreachable" in body["error"]


@pytest.mark.asyncio
async def test_the_action_route_answers_503_when_the_library_is_not_wired():
    status, _ = await _post("/library/action", None, {"kind": "album", "id": 1})

    assert status == 503


@pytest.mark.asyncio
async def test_the_action_route_plays_an_album(lms):
    status, body = await _post("/library/action", _lib(), {"kind": "album", "id": 101, "action": "play"})

    assert status == 200
    assert body == {"tracks": 12}
    assert lms.commands[-1] == ["playlistcontrol", "cmd:load", "album_id:101"]


@pytest.mark.asyncio
async def test_the_action_route_defaults_to_playing(lms):
    status, _ = await _post("/library/action", _lib(), {"kind": "album", "id": 101})

    assert status == 200
    assert lms.commands[-1][1] == "cmd:load"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "body", [{"kind": "album"}, {"id": 1}, {"kind": "album", "id": "abc"}, {}]
)
async def test_a_malformed_action_is_400(lms, body):
    status, _ = await _post("/library/action", _lib(), body)

    assert status == 400


@pytest.mark.asyncio
async def test_an_unknown_kind_is_404(lms):
    status, _ = await _post("/library/action", _lib(), {"kind": "genre", "id": 1})

    assert status == 404


@pytest.mark.asyncio
async def test_no_player_yet_is_409(lms):
    library = LmsLibrary("lms.test", 9000, player_id=lambda: None, clock=Clock())

    status, body = await _post("/library/action", library, {"kind": "album", "id": 101})

    assert status == 409
    assert "player" in body["error"]


@pytest.mark.asyncio
async def test_a_gone_album_is_404_and_says_it_is_gone(lms):
    """The panel says the item is no longer in the library, in its own
    words, instead of Lyrion unreachable (ADR-0191 C3)."""
    lms.gone.add("album_id:28")

    status, body = await _post("/library/action", _lib(), {"kind": "album", "id": 28})

    assert status == 404
    assert body["gone"] is True


@pytest.mark.asyncio
async def test_lms_unreachable_on_an_action_is_502(lms):
    lms.unreachable = True

    status, _ = await _post("/library/action", _lib(), {"kind": "album", "id": 101})

    assert status == 502


# --- adding to a playlist --------------------------------------------------


@pytest.mark.asyncio
async def test_an_album_is_added_to_a_playlist_one_track_at_a_time(lms):
    """LMS has no command that adds a whole album: `playlists edit cmd:add`
    takes one url, and ignores album_id without an error (Finding 029 §3)."""
    result = await _lib().act("album", 101, "playlist", playlist_id=900)

    added = [c for c in lms.commands if c[:3] == ["playlists", "edit", "cmd:add"]]
    assert [c[-1] for c in added] == [
        "url:file:///music/opening.flac",
        "url:file:///music/closing.flac",
    ]
    assert all(c[3] == "playlist_id:900" for c in added)
    assert result == {"tracks": 2}


@pytest.mark.asyncio
async def test_an_albums_tracks_are_added_in_track_order(lms):
    await _lib().act("album", 101, "playlist", playlist_id=900)

    query = next(c for c in lms.commands if c[0] == "titles")
    assert "sort:tracknum" in query
    assert "album_id:101" in query


@pytest.mark.asyncio
async def test_a_plugin_playlist_cannot_be_added_to(lms):
    """Only the LMS library's own playlists are ours to write to
    (ADR-0038 §1); 901 is a Qobuz one."""
    with pytest.raises(NotFound):
        await _lib().act("track", 5001, "playlist", playlist_id=901)

    assert not [c for c in lms.commands if c[:2] == ["playlists", "edit"]]


@pytest.mark.asyncio
async def test_adding_without_naming_a_playlist_is_not_found(lms):
    with pytest.raises(NotFound):
        await _lib().act("album", 101, "playlist")


@pytest.mark.asyncio
async def test_the_action_route_adds_to_a_playlist(lms):
    status, body = await _post(
        "/library/action",
        _lib(),
        {"kind": "album", "id": 101, "action": "playlist", "playlist_id": 900},
    )

    assert status == 200
    assert body == {"tracks": 2}


# --- the queue rail --------------------------------------------------------


@pytest.mark.asyncio
async def test_the_rail_jumps_to_a_position(lms):
    """The rail addresses the queue by position, which is what LMS's own
    commands take and what the rail shows."""
    result = await _lib().act("queue", 4, "play")

    assert lms.commands[-1] == ["playlist", "index", 4]
    assert result == {"index": 4}


@pytest.mark.asyncio
async def test_the_rail_removes_a_position(lms):
    await _lib().act("queue", 2, "remove")

    assert lms.commands[-1] == ["playlist", "delete", 2]


@pytest.mark.asyncio
@pytest.mark.parametrize("action, command", [("remove", "delete"), ("play", "index")])
async def test_a_row_named_by_its_track_is_acted_on_only_where_it_still_is(lms, action, command):
    """ADR-0199 E2: a second Remove sent before the first one's update
    arrived named a position the next track had moved into."""
    lms.queue = [5001, 5002, 5001]
    result = await _lib().act("queue", 1, action, track_id="5002")
    assert lms.commands[-1] == ["playlist", command, 1] and result == {"index": 1}

    lms.queue = [5001, 5001]
    sent = len(lms.commands)
    with pytest.raises(NotFound):
        await _lib().act("queue", 1, action, track_id="5002")
    with pytest.raises(NotFound):
        await _lib().act("queue", 2, action, track_id="5001")
    assert not [c for c in lms.commands[sent:] if c[0] == "playlist"]


@pytest.mark.asyncio
async def test_two_removes_at_once_take_only_the_row_s_track(lms, monkeypatch):
    """Review of ADR-0199 E2 (2026-12-17): a double press landing within one
    round trip to Lyrion - both checks passed before either delete - took
    the next track too."""
    class Slow:
        async def __call__(self, command, player=""):
            await asyncio.sleep(0.01)
            if command[:2] == ["playlist", "delete"]:
                del lms.queue[int(command[2])]
            return await lms(command, player)

    monkeypatch.setattr(LmsLibrary, "_rpc", Slow())
    lms.queue = [5001, 5002, 5003]
    lib = _lib()
    results = await asyncio.gather(lib.act("queue", 1, "remove", track_id="5002"),
                                   lib.act("queue", 1, "remove", track_id="5002"), return_exceptions=True)
    assert lms.queue == [5001, 5003]
    assert sorted(type(r).__name__ for r in results) == ["NotFound", "dict"]


@pytest.mark.asyncio
async def test_the_route_passes_the_row_s_track_and_a_moved_one_is_not_found(lms):
    lms.queue = [5001, 5001]
    status, body = await _post("/library/action", _lib(),
                               {"kind": "queue", "id": 1, "action": "remove", "track_id": "5002"})
    assert status == 404 and "not found" in body["error"]
    assert not [c for c in lms.commands if c[0] == "playlist"]

    status, _ = await _post("/library/action", _lib(),
                            {"kind": "queue", "id": 1, "action": "remove", "track_id": "5001"})
    assert status == 200 and lms.commands[-1] == ["playlist", "delete", 1]


@pytest.mark.asyncio
async def test_the_rail_clears_the_whole_queue(lms):
    """The design's Clear button. It empties the queue where the rows act on
    one track each, so it is the one queue action that carries no position -
    `playlist clear 0` would be a different command."""
    await _lib().act("queue", 0, "clear")

    assert lms.commands[-1] == ["playlist", "clear"]


@pytest.mark.asyncio
async def test_changing_the_queue_says_so_at_once(lms):
    """ADR-0071: the rail learned about its own Clear from LMS's push, about
    1.2 s after the command - measured, with the daemon replying in 35 ms."""
    told = []

    async def changed():
        told.append(True)

    library = _lib()
    library.on_queue_changed(changed)
    await library.act("queue", 0, "clear")
    await library.act("album", 101, "play")

    assert told == [True, True]


@pytest.mark.asyncio
async def test_a_queue_re_read_that_fails_is_not_the_action_failing(lms):
    """The push brings it along in a moment either way, so this is a lost
    second rather than a lost update - and the tap must not report an
    error."""
    async def changed():
        raise RuntimeError("LMS blinked")

    library = _lib()
    library.on_queue_changed(changed)

    await library.act("queue", 0, "clear")

    assert lms.commands[-1] == ["playlist", "clear"]


@pytest.mark.asyncio
async def test_an_unknown_queue_action_is_not_found(lms):
    with pytest.raises(NotFound):
        await _lib().act("queue", 1, "shuffle")


def test_the_state_carries_the_library_revision():
    """What the panel watches (ADR-0191 C9, C10)."""
    from gexis_core.state import StateStore

    store = StateStore({})
    before = store.state.library_revision

    store.bump_library_revision()

    assert store.state.to_json()["library_revision"] == before + 1
