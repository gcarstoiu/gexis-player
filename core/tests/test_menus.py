"""ADR-0118: Lyrion's own menus, walked by handle. The shapes below are the
ones read from George's server on 2026-10-05 (Finding 111), trimmed."""
from __future__ import annotations

import pytest

from gexis_core.library import Gone, LibraryRefused
from gexis_core.menus import LyrionMenus
from gexis_core.radio import UnknownHandle

HOME = [
    {"node": "home", "id": "myMusic", "text": "My Music", "weight": 11},
    {"node": "home", "id": "favorites", "text": "Favourites", "weight": 30,
     "actions": {"go": {"cmd": ["favorites", "items"], "params": {"menu": "favorites"}}}},
    {"node": "home", "id": "radios", "text": "Radio", "weight": 20},
    {"node": "home", "id": "opmlmyapps", "text": "My Apps", "weight": 45},
    {"node": "home", "id": "globalSearch", "text": "Search", "weight": 50, "input": {"len": 1}},
    {"node": "home", "id": "playerpower", "text": "Turn Off gexis", "weight": 100,
     "actions": {"do": {"cmd": ["power", "0"]}}},
    {"node": "home", "id": "someAppCategory", "text": "Podcasts Plus", "weight": 40,
     "actions": {"go": {"cmd": ["podplus", "items"], "params": {"menu": "podplus"}}}},
    {"node": "myMusic", "id": "myMusicArtistsAlbumArtists", "text": "Album Artists", "weight": 10,
     "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "artists", "role_id": "ALBUMARTIST"}}}},
    {"node": "myMusic", "id": "myMusicGenres", "text": "Genres", "weight": 60,
     "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "genres"}}}},
    {"node": "myMusic", "id": "myMusicPlaylists", "text": "Playlists", "weight": 80,
     "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "playlists"}}}},
    {"node": "myMusic", "id": "myMusicAlbums", "text": "Albums", "weight": 20,
     "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "albums"}}}},
    {"node": "settings", "id": "alarm", "text": "Alarm Clock", "weight": 10,
     "actions": {"go": {"cmd": ["alarm", "items"]}}},
]

QOBUZ_ALBUM_PAGE = {
    "count": 4,
    "base": {"actions": {
        "go": {"cmd": ["qobuz", "items"], "itemsParams": "params"},
        "play": {"cmd": ["qobuz", "playlist", "play"], "itemsParams": "params", "nextWindow": "nowPlaying"},
        "add": {"cmd": ["qobuz", "playlist", "add"], "itemsParams": "params"},
        "add-hold": {"cmd": ["qobuz", "playlist", "insert"], "itemsParams": "params"},
        "set-preset-1": {"cmd": ["jivefavorites", "set_preset", "key:1"], "itemsParams": "params"},
    }},
    "item_loop": [
        {"text": "Gjallarhorn\nAmon Amarth", "style": "itemplay", "goAction": "play",
         "params": {"item_id": "5.2.0"}},
        {"text": "Artist: Amon Amarth",
         "actions": {"go": {"cmd": ["qobuz", "items"], "params": {"menu": "qobuz", "item_id": "5.2.10"}}}},
        {"text": "Add Release 'The Allfather Awakens' to Qobuz favourites",
         "actions": {"go": {"cmd": ["qobuz", "items"], "nextWindow": "parent",
                            "params": {"menu": "qobuz", "item_id": "5.2.11"}}}},
        {"text": "Genre: Metal", "type": "text", "style": "itemNoAction"},
        {"text": "__TAGGEDINPUT__", "actions": {"go": {"cmd": ["qobuz", "items"], "params": {"item_id": "5.9"}}}},
    ],
}

APPS = {
    "count": 2,
    "base": {"actions": {"play": {"cmd": ["playlist", "play"]}, "add": {"cmd": ["playlist", "add"]}}},
    "item_loop": [
        {"text": "Qobuz", "type": "redirect", "icon": "plugins/Qobuz/html/images/qobuz.png",
         "actions": {"go": {"cmd": ["qobuz", "items"], "params": {"menu": "qobuz"}}}},
        {"text": "Spotty", "type": "redirect",
         "actions": {"go": {"cmd": ["spotty", "items"], "params": {"menu": "spotty"}}}},
    ],
}

SPOTTY = {
    "count": 3,
    "base": {"actions": {"go": {"cmd": ["spotty", "items"], "itemsParams": "params"},
                         "play": {"cmd": ["spotty", "playlist", "play"], "itemsParams": "params"}}},
    "item_loop": [
        {"text": "Search", "type": "search", "input": {"len": 1},
         "actions": {"go": {"cmd": ["spotty", "items"], "params": {"menu": "spotty", "search": "__TAGGEDINPUT__"}}}},
        {"text": "Top Tracks", "type": "playlist", "params": {"item_id": "3"}},
        {"text": "Transfer Playback", "type": "link", "icon": "plugins/Spotty/html/images/transfer.png",
         "actions": {"go": {"cmd": ["spotty", "items"], "params": {"item_id": "10"}}}},
    ],
}


MODES = [
    {"id": "myMusicAlbums", "text": "Albums", "weight": 20, "params": {"mode": "albums"}},
    {"id": "myMusicRandomAlbums", "text": "Random Albums", "weight": 21, "params": {"mode": "randomalbums", "sort": "random"}},
    {"id": "myMusicArtistsJazzComposers", "text": "Jazz Composers", "weight": 13, "params": {"mode": "x", "genre_id": "1"}},
    {"id": "myMusicPlaylistFolder", "text": "Playlists Folder", "weight": 80, "params": {"mode": "playlistFolder"}},
]


class Lyrion:
    def __init__(self, material=True):
        self.asked = []
        self.material = material

    async def __call__(self, command, player):
        self.asked.append(list(command))
        if command[0] == "menu":
            return {"item_loop": HOME}
        if command[0] == "material-skin":
            if not self.material:
                raise RuntimeError("no such command")
            return {"modes_loop": MODES}
        if command[0] == "pref":
            return {"_p2": [{"id": "myMusicArtistsJazzComposers", "enabled": "0"}]}
        if command[:2] == ["myapps", "items"]:
            return APPS
        if command[:2] == ["qobuz", "items"]:
            return QOBUZ_ALBUM_PAGE
        if command[:2] == ["spotty", "items"]:
            return SPOTTY
        return {}


def menus(lyrion=None):
    return LyrionMenus(lyrion or Lyrion(), lambda: "aa:bb:cc:00:00:02", lambda: "http://lms:9000")


@pytest.mark.asyncio
async def test_the_tiles_are_my_music_favourites_apps_and_what_an_app_adds():
    """ADR-0118 A, C, F, G: no tile for Lyrion's Radio (ours stays), its
    global Search, or the player's power; a category an app adds gets one."""
    tiles = await menus().tiles()
    assert [(t["key"], t["id"]) for t in tiles] == [
        ("mymusic", "myMusic"), ("favorites", "favorites"), ("other", "someAppCategory"), ("apps", "opmlmyapps")]


@pytest.mark.asyncio
async def test_my_music_leaves_out_what_our_screens_already_are():
    """ADR-0118 C: Album Artists and Playlists, by id; in Lyrion's order."""
    m = menus()
    tiles = {t["key"]: t for t in await m.tiles()}
    page = await m.browse(tiles["mymusic"]["handle"])
    assert [r["label"] for r in page["items"]] == ["Albums", "Random Albums", "Genres"]


@pytest.mark.asyncio
async def test_my_music_has_every_mode_the_server_offers():
    """George, 2026-10-06: entries were missing. The modes Material lists
    join the player menu's - not twice, not one Extended Browse Modes has
    off, not Playlists Folder (C) - and without Material the menu stands."""
    m = menus()
    page = await m.browse(next(t for t in await m.tiles() if t["key"] == "mymusic")["handle"])
    rows = {r["label"]: r for r in page["items"]}
    assert set(rows) == {"Albums", "Random Albums", "Genres"}
    m._handles["x"] = {"kind": "folder", "cmd": ["browselibrary", "items"], "params": {}}
    lyrion = Lyrion()
    m2 = menus(lyrion)
    page = await m2.browse(next(t for t in await m2.tiles() if t["key"] == "mymusic")["handle"])
    random_albums = next(r for r in page["items"] if r["label"] == "Random Albums")
    await m2.browse(random_albums["handle"])
    assert lyrion.asked[-1][:2] == ["browselibrary", "items"] and "sort:random" in lyrion.asked[-1]
    bare = menus(Lyrion(material=False))
    page = await bare.browse(next(t for t in await bare.tiles() if t["key"] == "mymusic")["handle"])
    assert [r["label"] for r in page["items"]] == ["Albums", "Genres"]


@pytest.mark.asyncio
async def test_an_album_page_plays_its_tracks_and_hides_the_entry_that_writes():
    """ADR-0118 D and J: tracks play, add and play next as Lyrion offers;
    the favourites entry (nextWindow: parent) is not a folder and not shown;
    a text line is inert; preset buttons are never offered."""
    m = menus()
    m._handles["album"] = {"kind": "folder", "cmd": ["qobuz", "items"], "params": {"item_id": "5.2"}}
    page = await m.browse("album")
    rows = {r["label"]: r for r in page["items"]}
    assert set(rows) == {"Gjallarhorn", "Artist: Amon Amarth", "Genre: Metal"}
    assert rows["Gjallarhorn"]["kind"] == "play" and rows["Gjallarhorn"]["subtitle"] == "Amon Amarth"
    assert rows["Gjallarhorn"]["can"] == ["add", "next", "play"]
    assert rows["Artist: Amon Amarth"]["kind"] == "folder" and rows["Genre: Metal"]["kind"] == "text"
    # The whole list in one page: the count is what is shown, not Lyrion's.
    assert page["count"] == 3


@pytest.mark.asyncio
async def test_an_album_asked_for_as_a_context_menu_still_plays_its_tracks():
    """Qobuz's Bestsellers hand their albums `isContextMenu` (seen
    2026-10-06): each track then "goes" to Play Control, a list of what to
    do with it. It is a leaf all the same, played by the base's actions."""
    class ContextMenu:
        async def __call__(self, command, player):
            return {"count": 2, "base": {"actions": {
                "playControl": {"cmd": ["qobuz", "items"], "itemsParams": "playControlParams",
                                "params": {"menu": "qobuz", "isContextMenu": "1", "item_id": "5.2"}},
                "play": {"cmd": ["qobuz", "playlist", "play"], "itemsParams": "params", "nextWindow": "nowPlaying"},
                "add": {"cmd": ["qobuz", "playlist", "add"], "itemsParams": "params"},
                "add-hold": {"cmd": ["qobuz", "playlist", "insert"], "itemsParams": "params"},
            }}, "item_loop": [
                {"text": "Gjallarhorn\nAmon Amarth - The Allfather Awakens", "goAction": "playControl",
                 "params": {"isContextMenu": 1, "item_id": "5.2.0"},
                 "playControlParams": {"xmlbrowserPlayControl": "0"}},
                {"text": "Artist: Amon Amarth",
                 "actions": {"go": {"cmd": ["qobuz", "items"], "params": {"menu": "qobuz", "item_id": "5.2.10"}}}},
            ]}
    m = menus(ContextMenu())
    m._handles["album"] = {"kind": "folder", "cmd": ["qobuz", "items"], "params": {"item_id": "5.2"}}
    rows = {r["label"]: r for r in (await m.browse("album"))["items"]}
    assert rows["Gjallarhorn"]["kind"] == "play"
    assert rows["Gjallarhorn"]["can"] == ["add", "next", "play"]
    assert rows["Artist: Amon Amarth"]["kind"] == "folder"


@pytest.mark.asyncio
async def test_apps_are_folders_and_transfer_playback_is_left_out():
    """A list's base offers play to every item in it; an app is still a
    folder. Spotty's Transfer Playback, by its icon."""
    m = menus()
    apps = await m.browse(next(t for t in await m.tiles() if t["key"] == "apps")["handle"])
    assert [(r["label"], r["kind"], r["can"]) for r in apps["items"]] == [("Qobuz", "folder", []), ("Spotty", "folder", [])]
    assert apps["items"][0]["image"] == "http://lms:9000/plugins/Qobuz/html/images/qobuz.png"
    spotty = await m.browse(apps["items"][1]["handle"])
    assert [(r["label"], r["kind"]) for r in spotty["items"]] == [("Search", "search"), ("Top Tracks", "container")]


@pytest.mark.asyncio
async def test_only_what_lyrion_offers_is_done_and_only_by_an_issued_handle():
    lyrion = Lyrion()
    m = menus(lyrion)
    m._handles["album"] = {"kind": "folder", "cmd": ["qobuz", "items"], "params": {}}
    track = next(r for r in (await m.browse("album"))["items"] if r["kind"] == "play")
    await m.act(track["handle"], "next")
    assert lyrion.asked[-1] == ["qobuz", "playlist", "insert", "item_id:5.2.0"]
    folder = next(r for r in (await m.browse("album"))["items"] if r["kind"] == "folder")
    with pytest.raises(UnknownHandle):
        await m.act(folder["handle"], "play")
    with pytest.raises(UnknownHandle):
        await m.act("not-ours", "play")


def _loads(album_id: str) -> dict:
    """A handle for an album row, as Lyrion's own menus give it: a
    `playlistcontrol` with the album's plain id."""
    return {"kind": "play", "actions": {"play": {
        "cmd": ["playlistcontrol"], "params": {"cmd": "load", "album_id": album_id}}}}


class Library:
    """The library's lookup, `(kind, id) -> bool`."""

    def __init__(self, gone=()):
        self.gone = set(gone)
        self.asked = []

    async def __call__(self, kind, item_id):
        self.asked.append((kind, item_id))
        return (kind, item_id) not in self.gone


@pytest.mark.asyncio
async def test_a_gone_id_is_looked_up_before_lyrion_is_asked_to_load_it():
    """Lyrion's load empties the queue before it looks the album up, and a
    handle issued before a rescan still carries the old id (ADR-0191 C6)."""
    lyrion, library = Lyrion(), Library(gone={("album", 28)})
    m = LyrionMenus(lyrion, lambda: "aa:bb:cc:00:00:02", lambda: "http://lms:9000", exists=library)
    m._handles["old"] = _loads("28")
    m._handles["new"] = _loads("35")

    with pytest.raises(Gone):
        await m.act("old", "play")
    assert not [c for c in lyrion.asked if c[0] == "playlistcontrol"]

    await m.act("new", "play")
    assert lyrion.asked[-1] == ["playlistcontrol", "cmd:load", "album_id:35"]
    assert library.asked == [("album", 28), ("album", 35)]


@pytest.mark.asyncio
async def test_a_refused_load_is_looked_up_again_and_never_sent_twice():
    class Refusing(Lyrion):
        async def __call__(self, command, player):
            self.asked.append(list(command))
            library.gone.add(("album", 35))
            raise LibraryRefused("Server disconnected")

    lyrion, library = Refusing(), Library()
    m = LyrionMenus(lyrion, lambda: "aa:bb:cc:00:00:02", lambda: "http://lms:9000", exists=library)
    m._handles["h"] = _loads("35")

    with pytest.raises(Gone):
        await m.act("h", "play")
    assert len(lyrion.asked) == 1


@pytest.mark.asyncio
async def test_without_a_lookup_or_for_an_app_actions_go_straight_through():
    """Only a `playlistcontrol` names a library id; an app's own play does
    not, and a core built without the lookup acts as before."""
    lyrion, library = Lyrion(), Library(gone={("album", 28)})
    plain = menus(lyrion)
    plain._handles["old"] = _loads("28")
    await plain.act("old", "play")
    assert lyrion.asked[-1] == ["playlistcontrol", "cmd:load", "album_id:28"]

    m = LyrionMenus(lyrion, lambda: "aa:bb:cc:00:00:02", lambda: "http://lms:9000", exists=library)
    m._handles["app"] = {"kind": "play", "actions": {"play": {
        "cmd": ["qobuz", "playlist", "play"], "params": {"item_id": "5.2.0"}}}}
    await m.act("app", "play")
    assert library.asked == []


@pytest.mark.asyncio
async def test_a_search_takes_the_typed_text_where_lyrion_asks_for_it():
    """ADR-0118 E: the phone's text in place of __TAGGEDINPUT__."""
    lyrion = Lyrion()
    m = menus(lyrion)
    apps = await m.browse(next(t for t in await m.tiles() if t["key"] == "apps")["handle"])
    spotty = await m.browse(apps["items"][1]["handle"])
    found = await m.search(spotty["items"][0]["handle"], "  daft   punk ")
    assert "search:daft punk" in lyrion.asked[-1] and found["handle"]
    with pytest.raises(UnknownHandle):
        await m.search(spotty["items"][1]["handle"], "x")


class Settings:
    def __init__(self, **values):
        self.values = values

    def value(self, key):
        return self.values.get(key)


@pytest.mark.asyncio
async def test_the_routes_answer_only_with_extended_navigation_on():
    """ADR-0118 B: off by default - no tiles, and browsing refused."""
    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    settings = Settings(lms_enabled=True)
    server = StateServer(StateStore({}), settings=settings, menus=menus())
    async with TestClient(TestServer(server.make_app())) as client:
        assert await (await client.get("/menus")).json() == {"on": False, "tiles": []}
        assert (await client.get("/menus/browse?at=x")).status == 409
        settings.values["lms_extended_nav"] = True
        body = await (await client.get("/menus")).json()
        assert body["on"] is True and [t["key"] for t in body["tiles"]][0] == "mymusic"
        page = await (await client.get(f"/menus/browse?at={body['tiles'][0]['handle']}")).json()
        assert [r["label"] for r in page["items"]] == ["Albums", "Random Albums", "Genres"]
        assert (await client.post("/menus/act", json={"handle": "nope", "action": "play"})).status == 404
        assert (await client.post("/menus/act", json={"handle": "nope", "action": "delete"})).status == 404
        # The Lyrion client off takes Extended navigation with it.
        settings.values["lms_enabled"] = False
        assert (await (await client.get("/menus")).json())["on"] is False



@pytest.mark.asyncio
async def test_entries_say_what_they_are_and_a_menu_says_it_is_one():
    """2026-10-05, George on the screenshots: My Music and Genres in grey.
    The panel draws them by kind; the core says the kind from Lyrion's own
    parameters, and My Music's entries carry their ids."""
    m = menus()
    tiles = {t["key"]: t for t in await m.tiles()}
    page = await m.browse(tiles["mymusic"]["handle"])
    assert page["node"] == "myMusic"
    assert [r["id"] for r in page["items"]] == ["myMusicAlbums", "myMusicRandomAlbums", "myMusicGenres"]
    genres = await m.browse(page["items"][2]["handle"])
    assert genres  # the fake answers nothing for browselibrary; the hint is read from params:
    from gexis_core.menus import _hint
    assert _hint({"commonParams": {"genre_id": "601"}}, {}) == "genre"
    assert _hint({"params": {"year": "1987"}}, {}) == "year"
    assert _hint({"text": "Qobuz"}, {}) is None
    assert _hint({"commonParams": {"genre_id": "601", "album_id": "9"}}, {}) == "album"
    # As George's server sends a genre: its own id, a role beside it.
    assert _hint({"commonParams": {"genre_id": "601"}}, {"params": {"role_id": "1,5", "genre_id": "601"}}) == "genre"
    assert _hint({"type": "redirect", "text": "Qobuz"}, {}) == "app"



@pytest.mark.asyncio
async def test_a_list_says_where_each_letter_starts():
    """The handover's note 6: from each item's textkey, accents folded,
    digits and signs as #; read once per list."""
    class Letters(Lyrion):
        async def __call__(self, command, player):
            if command[:2] == ["browselibrary", "items"]:
                self.asked.append(list(command))
                keys = ["0", "A", "A", "Á", "B", "É", "Z", "Ł"]
                return {"count": len(keys), "item_loop": [{"text": k, "textkey": k} for k in keys]}
            return await super().__call__(command, player)
    lyrion = Letters()
    m = menus(lyrion)
    m._handles["list"] = {"kind": "folder", "cmd": ["browselibrary", "items"], "params": {"mode": "artists"}}
    assert (await m.letters("list"))["letters"] == {"#": 0, "A": 1, "B": 4, "E": 5, "Z": 6, "L": 7}
    asked = len(lyrion.asked)
    await m.letters("list")
    assert len(lyrion.asked) == asked, "read once"
    # A new opening of the same list is a new handle: still not read again
    # (2.7 MB for All Artists, and nothing relayed while it parses).
    m._handles["again"] = {"kind": "folder", "cmd": ["browselibrary", "items"], "params": {"mode": "artists"}}
    assert (await m.letters("again"))["letters"]["Z"] == 6
    assert len(lyrion.asked) == asked
    m._clock = lambda: 10**9
    m._handles["later"] = {"kind": "folder", "cmd": ["browselibrary", "items"], "params": {"mode": "artists"}}
    await m.letters("later")
    assert len(lyrion.asked) == asked + 1, "read again after half an hour"


@pytest.mark.asyncio
async def test_tiles_carry_counts_and_an_empty_favourites_is_none():
    class Counted(Lyrion):
        async def __call__(self, command, player):
            if command[:2] == ["favorites", "items"]:
                return {"count": 1, "item_loop": [{"text": "Empty", "type": "text", "style": "itemNoAction"}]}
            return await super().__call__(command, player)
    tiles = {t["key"]: t for t in await menus(Counted()).tiles()}
    assert tiles["favorites"]["count"] == 0 and tiles["apps"]["count"] == 2 and tiles["mymusic"]["count"] == 3


@pytest.mark.asyncio
async def test_a_library_album_gets_its_tracks_lengths_and_release_facts():
    """George, 2026-10-06: lengths and the release line. Lyrion's menu gives
    a track only its id; the library gives the rest."""
    class Library:
        async def __call__(self, command, player):
            if command[0] == "titles":
                assert "album_id:7241" in command
                return {"titles_loop": [
                    {"id": 1, "duration": 23.4, "genre": "Rock", "year": "2003"},
                    {"id": 2, "duration": 252.9, "genre": "No Genre", "year": "2003"},
                ]}
            return {"count": 2, "base": {"actions": {
                "play": {"cmd": ["playlistcontrol"], "params": {"cmd": "load"}, "itemsParams": "commonParams"},
                "playControl": {"cmd": ["browselibrary", "items"], "itemsParams": "playControlParams"},
            }}, "item_loop": [
                {"text": "Intro", "type": "audio", "goAction": "playControl", "commonParams": {"track_id": 1}},
                {"text": "Apocalypse Please", "type": "audio", "goAction": "playControl", "commonParams": {"track_id": 2}},
            ]}
    m = menus(Library())
    m._handles["album"] = {"kind": "container", "cmd": ["browselibrary", "items"],
                           "params": {"mode": "tracks", "album_id": "7241"}}
    page = await m.browse("album")
    assert [(r["label"], r.get("duration")) for r in page["items"]] == [("Intro", 23), ("Apocalypse Please", 253)]
    assert all("track" not in r for r in page["items"])
    assert page["facts"] == [["Genre", "Rock"], ["Year", "2003"], ["Duration", "4:36"], ["Tracks", "2"]]


@pytest.mark.asyncio
async def test_what_qobuz_cannot_stream_is_said_so_without_its_star():
    """Qobuz's "* " (its _albumItem, _trackItem): not licensed here or not
    yet released. The star goes; the row says unavailable."""
    class Starred:
        async def __call__(self, command, player):
            return {"count": 2, "item_loop": [
                {"text": "* Guardians of the Galaxy: Awesome Mix Vol. 1\nVarious Artists", "addAction": "go",
                 "icon": "/imageproxy/x/image.jpg",
                 "actions": {"go": {"cmd": ["qobuz", "items"], "params": {"menu": "qobuz", "item_id": "9.9.0.8"}}}},
                {"text": "Rubber Soul\nThe Beatles", "type": "playlist",
                 "actions": {"go": {"cmd": ["qobuz", "items"], "params": {"menu": "qobuz", "item_id": "9.9.0.9"}}}},
            ]}
    m = menus(Starred())
    m._handles["list"] = {"kind": "folder", "cmd": ["qobuz", "items"], "params": {"item_id": "9.9.0"}}
    rows = (await m.browse("list"))["items"]
    assert rows[0]["label"] == "Guardians of the Galaxy: Awesome Mix Vol. 1" and rows[0]["unavailable"] is True
    assert "unavailable" not in rows[1]


def test_a_streaming_playlist_is_told_from_an_album():
    """Spotty's and Qobuz's own markers, as read on George's server
    (2026-10-14): the page then says Play playlist."""
    from gexis_core.menus import _hint
    assert _hint({"type": "playlist", "presetParams": {"favorites_url": "spotify:playlist:2wyY"}}, {}) == "playlist"
    assert _hint({"type": "playlist", "icon": "/imageproxy/https%3A%2F%2Fstatic.qobuz.com%2Fimages%2Fplaylists%2F1_r.jpg/image.jpg"}, {}) == "playlist"


def test_a_streaming_album_is_told_as_one():
    """Finding 125 #26 (2026-10-14): a streaming album had no hint, so one
    track crediting a guest artist made its page say Play playlist. The
    marker says album: Spotty's `spotify:album:` link. A Qobuz cover under
    `/images/covers/` does not (2026-10-14): a Qobuz playlist without its own
    image carries an album's cover, and would read "Play album"."""
    from gexis_core.menus import _hint
    cover = "/imageproxy/https%3A%2F%2Fstatic.qobuz.com%2Fimages%2Fcovers%2Fm0.jpg/image.jpg"
    assert _hint({"type": "playlist", "presetParams": {"favorites_url": "spotify:album:16tY"}}, {}) == "album"
    assert _hint({"type": "playlist", "icon": cover}, {}) is None
    assert _hint({"type": "audio", "icon": cover}, {}) is None
    assert _hint({"text": "* Unstreamable\nArtist", "icon": cover}, {}) is None
    assert _hint({"type": "audio", "presetParams": {"favorites_url": "spotify:track:4uLU"}}, {}) is None


@pytest.mark.asyncio
async def test_a_streaming_list_is_not_read_whole_for_letters():
    """Finding 125 #26's other side: albums are among the hints the panel
    asks a letter index for, and a service's list is assumed to carry no
    `textkey` (Finding 029 measured it on the library's lists only) -
    reading up to LETTERS_MAX of it would find none, slowly."""
    lyrion = Lyrion()
    m = menus(lyrion)
    m._handles["list"] = {"kind": "folder", "cmd": ["qobuz", "items"], "params": {"item_id": "9.9.0"}}
    assert (await m.letters("list"))["letters"] == {}
    assert not [c for c in lyrion.asked if c[0] == "qobuz"]


@pytest.mark.asyncio
async def test_a_gone_id_is_404_and_says_it_is_gone():
    """The panel words it itself, instead of Lyrion unreachable (ADR-0191
    C6)."""
    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    m = LyrionMenus(Lyrion(), lambda: "aa:bb:cc:00:00:02", lambda: "http://lms:9000",
                    exists=Library(gone={("album", 28)}))
    m._handles["old"] = _loads("28")
    settings = Settings(lms_enabled=True, lms_extended_nav=True)
    server = StateServer(StateStore({}), settings=settings, menus=m)
    async with TestClient(TestServer(server.make_app())) as client:
        resp = await client.post("/menus/act", json={"handle": "old", "action": "play"})
        assert resp.status == 404
        assert (await resp.json())["gone"] is True
