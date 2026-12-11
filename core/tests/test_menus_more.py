"""ADR-0118 K-O (Phase 40): a row's More, Lyrion's stations as Radio's, and
the library's own identity behind a row. The shapes are the ones Lyrion
9.1.1 returned on 2026-12-08 for a made-up library in a container (a
track's `trackinfo items`, its *More Info*, *Save to Favorites* and the
confirmation it answers with, `favorites items`), trimmed."""
from __future__ import annotations

import pytest

from gexis_core.library import ACTIONS
from gexis_core.menus import LyrionMenus
from gexis_core.radio import RadioBrowser, UnknownHandle, lyrion_station

PLAYER = "aa:bb:cc:00:00:02"

TRACKINFO = {
    "title": "Aria",
    "count": 12,
    "base": {"actions": {
        "set-preset-0": {"cmd": ["jivefavorites", "set_preset", "key:0"], "itemsParams": "presetParams"},
        "more": {"cmd": ["trackinfo", "items"], "params": {"track_id": "97", "menu": "trackinfo"}},
    }},
    "item_loop": [
        {"text": "Add to End", "type": "text", "style": "item_add",
         "actions": {"go": {"cmd": ["playlistcontrol"], "params": {"track_id": 97, "cmd": "add"}, "nextWindow": "parent"}}},
        {"text": "Play Next", "type": "text", "style": "item_insert",
         "actions": {"go": {"cmd": ["playlistcontrol"], "params": {"cmd": "insert", "track_id": 97}, "nextWindow": "parent"}}},
        {"text": "Play", "type": "text", "style": "itemplay",
         "actions": {"go": {"cmd": ["playlistcontrol"], "params": {"track_id": 97, "cmd": "load"}, "nextWindow": "nowPlaying"}}},
        {"text": "Save to Favorites", "type": "text", "style": "item_fav",
         "actions": {"go": {"cmd": ["jivefavorites", "add"],
                            "params": {"url": "file:///music/05/01.flac", "title": "Aria", "isContextMenu": 1}}}},
        {"text": "Album Artist: Bach Ensemble", "type": "playlist",
         "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "albums", "artist_id": 63, "menu": 1}}}},
        {"text": "Composer: Johann Sebastian Bach", "type": "playlist",
         "actions": {"go": {"cmd": ["browselibrary", "items"],
                            "params": {"mode": "albums", "artist_id": 64, "role_id": "COMPOSER", "menu": 1}}}},
        {"text": "Track Artist: Bach Ensemble", "type": "playlist",
         "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "albums", "artist_id": 63, "menu": 1}}}},
        {"text": "Album: Goldberg Variations", "type": "playlist",
         "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "tracks", "album_id": 39, "menu": 1}}}},
        {"text": "Genre: Classical", "type": "playlist",
         "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "artists", "genre_id": 25, "menu": 1}}}},
        {"text": "Year: 1741", "type": "playlist",
         "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "albums", "year": 1741, "menu": 1}}}},
        {"text": "Show Artwork", "type": "text",
         "actions": {"go": {"cmd": ["trackinfo", "items"], "params": {"track_id": "97", "menu": "trackinfo"}},
                     "do": {"cmd": ["artwork", 97]}}},
        {"text": "More Info",
         "actions": {"go": {"cmd": ["trackinfo", "items"],
                            "params": {"item_id": "6891c1b5.11", "track_id": "97", "menu": "trackinfo"}}}},
    ],
}

MORE_INFO = {
    "title": "More Info",
    "item_loop": [
        {"text": "File Format: FLAC", "type": "text", "style": "itemNoAction"},
        {"text": "Sample Rate: 44.1 kHz", "type": "text", "style": "itemNoAction"},
        {"text": "Play Count: 1", "type": "text", "style": "itemNoAction"},
        {"text": "View Tags", "actions": {"go": {"cmd": ["trackinfo", "items"], "params": {"item_id": "x.1"}}}},
    ],
}

ALBUMINFO = {
    "title": "Goldberg Variations",
    "item_loop": [
        {"text": "Save to Favorites", "style": "item_fav",
         "actions": {"go": {"cmd": ["jivefavorites", "add"], "params": {"url": "db:album.title=G", "title": "G"}}}},
        {"text": "Album Artist: Bach Ensemble", "type": "playlist",
         "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "albums", "artist_id": 63}}}},
        {"text": "Album: Goldberg Variations", "type": "playlist",
         "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "tracks", "album_id": 39}}}},
        {"text": "Duration: 0:08", "type": "text", "style": "itemNoAction"},
        {"text": "Rescan Album", "type": "link", "actions": {"go": {"cmd": ["rescan", "album"], "params": {"album_id": 39}}}},
    ],
}

#: Lyrion's answer to *Save to Favorites*: a confirmation, not a save.
CONFIRM = {
    "count": 2,
    "item_loop": [
        {"text": "Cancel", "actions": {"go": {"cmd": ["jiveblankcommand"]}}, "nextWindow": "parent"},
        {"text": "Add Aria", "nextWindow": "grandparent",
         "actions": {"go": {"cmd": ["favorites", "add"],
                            "params": {"parser": None, "url": "file:///music/05/01.flac", "type": None, "title": "Aria"}}}},
    ],
}

HOME = [
    {"node": "home", "id": "myMusic", "text": "My Music", "weight": 11},
    {"node": "home", "id": "favorites", "text": "Favorites", "weight": 30,
     "actions": {"go": {"cmd": ["favorites", "items"], "params": {"menu": "favorites"}}}},
    {"node": "myMusic", "id": "myMusicAlbums", "text": "Albums", "weight": 20,
     "actions": {"go": {"cmd": ["browselibrary", "items"], "params": {"mode": "albums"}}}},
]

FAVOURITES = {
    "count": 2,
    "base": {"actions": {
        "go": {"cmd": ["favorites", "items"], "params": {"menu": "favorites"}, "itemsParams": "params"},
        "play": {"cmd": ["favorites", "playlist", "play"], "itemsParams": "params"},
        "more": {"cmd": ["favorites", "items"], "params": {"menu": "favorites", "isContextMenu": 1}, "itemsParams": "params"},
    }},
    "item_loop": [
        {"text": "Aria", "type": "audio", "style": "itemplay", "params": {"item_id": "0"},
         "presetParams": {"favorites_url": "file:///music/05/01.flac", "icon": "html/images/cover.png"}},
        {"text": "Example Stream", "type": "audio", "style": "itemplay", "params": {"item_id": "1"},
         "presetParams": {"favorites_url": "http://stream.example.invalid/live.mp3", "icon": "html/images/radio.png"}},
    ],
}

ALBUMS = {
    "count": 1,
    "base": {"actions": {
        "go": {"cmd": ["browselibrary", "items"], "params": {"mode": "tracks", "menu": 1}, "itemsParams": "params"},
        "play": {"cmd": ["playlistcontrol"], "params": {"cmd": "load"}, "itemsParams": "params"},
        "more": {"cmd": ["albuminfo", "items"], "params": {"menu": 1}, "itemsParams": "params"},
    }},
    "item_loop": [
        {"text": "Goldberg Variations\nBach Ensemble", "type": "playlist", "params": {"album_id": 39}, "textkey": "G"},
    ],
}

#: An app's context menu (made up in Qobuz's shapes, Finding 111): a level
#: to open, and an entry that writes to the account and goes back.
APP_MORE = {
    "item_loop": [
        {"text": "Similar artists", "actions": {"go": {"cmd": ["qobuz", "items"], "params": {"item_id": "5.3"}}}},
        {"text": "Add Release to Qobuz favourites",
         "actions": {"go": {"cmd": ["qobuz", "items"], "nextWindow": "parent", "params": {"item_id": "5.4"}}}},
        {"text": "Play next", "actions": {"go": {"cmd": ["playlistcontrol"], "params": {"cmd": "insert"}}}},
    ],
}


class Lyrion:
    def __init__(self):
        self.asked = []

    async def __call__(self, command, player):
        self.asked.append(list(command))
        words = [str(w) for w in command]
        if command[0] == "menu":
            return {"item_loop": HOME}
        if command[0] == "material-skin" or command[0] == "pref":
            raise RuntimeError("no such command")
        if command[:2] == ["trackinfo", "items"]:
            return MORE_INFO if any(w.startswith("item_id:") for w in words) else TRACKINFO
        if command[:2] == ["albuminfo", "items"]:
            return ALBUMINFO
        if command[:2] == ["jivefavorites", "add"]:
            return CONFIRM
        if command[:2] == ["favorites", "items"]:
            return FAVOURITES
        if command[:2] == ["browselibrary", "items"]:
            return ALBUMS
        if command[:2] == ["qobuz", "context"]:
            return APP_MORE
        return {}


def menus(lyrion=None):
    return LyrionMenus(lyrion or Lyrion(), lambda: PLAYER, lambda: "http://lms:9000")


@pytest.mark.asyncio
async def test_a_tracks_more_is_sorted_and_leaves_out_what_its_row_already_does():
    sheet = await menus().context("track", 97)

    assert sheet["title"] == "Aria"
    assert sheet["favourite"]["add"] is True and sheet["favourite"]["handle"]
    # The library's own row: album and track artists, the album; no composer
    # (no page of ours), no genre or year (O), the same artist once.
    assert [(link["kind"], link["id"], link["role"], link["name"]) for link in sheet["links"]] == [
        ("artist", 63, "Album Artist", "Bach Ensemble"), ("album", 39, "Album", "Goldberg Variations")]
    assert sheet["entries"] == []
    # More Info's plain lines are the details; View Tags is not one.
    assert sheet["details"] == [["File Format", "FLAC"], ["Sample Rate", "44.1 kHz"], ["Play Count", "1"]]


@pytest.mark.asyncio
async def test_an_albums_sheet_has_no_link_to_itself_and_no_rescan():
    sheet = await menus().context("album", 39)

    assert [link["kind"] for link in sheet["links"]] == ["artist"]
    assert sheet["details"] == [["Duration", "0:08"]]
    assert sheet["entries"] == []


@pytest.mark.asyncio
async def test_saving_a_favourite_answers_lyrions_confirmation():
    lyrion = Lyrion()
    m = menus(lyrion)
    sheet = await m.context("track", 97)

    assert await m.do(sheet["favourite"]["handle"]) == {"done": True}

    assert lyrion.asked[-2][:2] == ["jivefavorites", "add"]
    # The confirmation's own entry, never its Cancel; its nulls left out.
    assert lyrion.asked[-1] == ["favorites", "add", "url:file:///music/05/01.flac", "title:Aria"]


@pytest.mark.asyncio
async def test_only_a_sheets_own_handles_do_anything():
    m = menus()
    sheet = await m.context("track", 97)

    with pytest.raises(UnknownHandle):
        await m.do(sheet["links"][0]["handle"])  # a link opens, it does nothing
    with pytest.raises(UnknownHandle):
        await m.do("nope")
    with pytest.raises(UnknownHandle):
        await m.context("genre", 25)


@pytest.mark.asyncio
async def test_a_rows_more_in_lyrions_menus_keeps_every_artist_link():
    m = menus()
    tiles = await m.tiles()
    music = await m.browse(tiles[0]["handle"])
    albums = await m.browse(music["items"][0]["handle"])
    row = albums["items"][0]

    assert row["more"] is True
    assert row["library"] == {"kind": "album", "id": 39}
    sheet = await m.more(row["handle"])
    assert [link["kind"] for link in sheet["links"]] == ["artist"]


@pytest.mark.asyncio
async def test_an_apps_own_entries_open_or_do_and_its_play_next_is_left_out():
    m = menus()
    sheet = await m._context(["qobuz", "context"], {"item_id": "5"}, library=False)

    assert [(e["label"], e["opens"]) for e in sheet["entries"]] == [
        ("Similar artists", True), ("Add Release to Qobuz favourites", False)]
    assert m._spec(sheet["entries"][1]["handle"])["kind"] == "do"


@pytest.mark.asyncio
async def test_a_stream_in_favourites_is_a_station_and_a_file_is_not():
    m = menus()
    tiles = await m.tiles()
    favourites = next(t for t in tiles if t["key"] == "favorites")
    rows = (await m.browse(favourites["handle"]))["items"]

    assert "station" not in rows[0]
    station = rows[1]["station"]
    assert station["url"] == "http://stream.example.invalid/live.mp3"
    assert station["id"].startswith("address-") and station["listed"] is False
    # Lyrion's stock radio icon is no logo: Radio draws its own mark.
    assert station["logo"] is None
    assert rows[0]["more"] is True


def test_a_station_needs_an_http_address_and_a_name():
    assert lyrion_station("file:///music/a.flac", "A", None) is None
    assert lyrion_station("http://x.invalid/s", "  ", None) is None
    found = lyrion_station("https://x.invalid/s", "  Some   Radio ", "http://lms:9000/imageproxy/x/image.jpg")
    assert found["name"] == "Some Radio" and found["logo"] == "http://lms:9000/imageproxy/x/image.jpg"
    assert lyrion_station("https://x.invalid/s", "S", None)["id"] == found["id"]


@pytest.mark.asyncio
async def test_lyrions_radio_rows_carry_their_logo_and_station():
    stations = {
        "base": {"actions": {"go": {"cmd": ["local", "playlist", "play"], "itemsParams": "params",
                                    "nextWindow": "nowPlaying"}}},
        "item_loop": [
            {"text": "Example FM\nA song", "type": "audio", "goAction": "play", "params": {"item_id": "1"},
             "icon": "/imageproxy/http%3A%2F%2Fcdn.example%2Fs1.png/image.png",
             "presetParams": {"favorites_url": "http://opml.radiotime.com/Tune.ashx?id=s1"}},
            {"text": "Music", "icon": "/plugins/TuneIn/html/images/radiomusic.png",
             "actions": {"go": {"cmd": ["local", "items"], "params": {"item_id": "2"}}}},
        ],
    }

    async def lms(command, player):
        return stations

    browser = RadioBrowser(lms, lambda: PLAYER, base_url=lambda: "http://lms:9000")
    rows = (await browser.browse(None))["items"]

    assert rows[0]["image"] == "http://lms:9000/imageproxy/http%3A%2F%2Fcdn.example%2Fs1.png/image.png"
    assert rows[0]["station"]["url"] == "http://opml.radiotime.com/Tune.ashx?id=s1"
    assert rows[0]["station"]["logo"] == rows[0]["image"]
    assert "station" not in rows[1]
    # A browser built without Lyrion's address draws no pictures.
    plain = RadioBrowser(lms, lambda: PLAYER)
    assert (await plain.browse(None))["items"][0]["image"] is None


@pytest.mark.asyncio
async def test_a_sheet_for_an_id_lyrion_lacks_is_gone_not_unreachable():
    """Lyrion 9.1.1's info menus close the connection on an id it does not
    hold, as its load does (Finding 165 §2): looked up, a row from before a
    rescan is gone; a closed connection for an id it holds stays an outage."""
    from gexis_core.library import Gone, LibraryRefused
    from gexis_core.menus import MenusUnavailable

    class Refusing(Lyrion):
        async def __call__(self, command, player):
            self.asked.append(list(command))
            raise LibraryRefused("Server disconnected")

    async def exists(kind, item_id):
        return (kind, item_id) == ("album", 39)

    m = LyrionMenus(Refusing(), lambda: PLAYER, lambda: "http://lms:9000", exists=exists)
    with pytest.raises(Gone):
        await m.context("album", 1)
    with pytest.raises(MenusUnavailable):
        await m.context("album", 39)
    with pytest.raises(MenusUnavailable):
        await menus(Refusing()).context("album", 1)


def test_play_next_is_lyrions_insert():
    assert ACTIONS["next"] == "cmd:insert"


class Settings:
    def __init__(self, **values):
        self.values = values

    def value(self, key):
        return self.values.get(key)


@pytest.mark.asyncio
async def test_more_follows_the_library_and_its_menus_follow_extended_navigation():
    """The library's own rows have More with Simple navigation; Lyrion's
    menus' More only with Extended; nothing with the library off."""
    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    settings = Settings(lms_enabled=True)
    server = StateServer(StateStore({}), settings=settings, menus=menus())
    async with TestClient(TestServer(server.make_app())) as client:
        answer = await client.get("/library/more?kind=track&id=97")
        assert answer.status == 200
        sheet = await answer.json()
        assert sheet["favourite"]["add"] is True
        assert (await client.post("/menus/do", json={"handle": sheet["favourite"]["handle"]})).status == 200
        assert (await client.post("/menus/do", json={"handle": "nope"})).status == 404
        assert (await client.get("/library/more?kind=genre&id=1")).status == 404
        assert (await client.get("/library/more?kind=track&id=x")).status == 400
        assert (await client.get("/menus/more?at=x")).status == 409
        settings.values["lms_extended_nav"] = True
        assert (await client.get("/menus/more?at=x")).status == 404
        settings.values["lms_library"] = False
        assert (await client.get("/library/more?kind=track&id=97")).status == 409
        assert (await client.post("/menus/do", json={"handle": "x"})).status == 409
