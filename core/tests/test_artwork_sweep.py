# SPDX-License-Identifier: GPL-3.0-or-later
"""ADR-0059's two buttons.

George, 2026-09-24: *"there should be a trigger in settings enrichment for a
user to trigger an automatic update of album artists portraits, with a
progress bar and completion status."*
"""
import asyncio

import pytest

from gexis_core.artwork_sweep import (
    ALBUM_NAMESPACE,
    ARTIST_NAMESPACE,
    RUN_NAMESPACE,
    SPECIAL_ARTISTS,
    ArtworkSweep,
    Progress,
    match_title,
    remembered,
)
from gexis_core.enrichment import fold


class FakeStore:
    def __init__(self):
        self.rows = {}

    def remember(self, namespace, key, value):
        self.rows[(namespace, key)] = value

    def recall(self, namespace, key):
        try:
            return self.rows[(namespace, key)]
        except KeyError:
            raise KeyError(key)


class FakeLibrary:
    def __init__(self, artists, albums=None):
        self._artists = artists
        self._albums = albums or {}

    async def album_artists(self):
        return self._artists

    async def album_titles(self, artist_id):
        return self._albums.get(artist_id, [])


class FakeIdentity:
    def __init__(self, answers):
        self.answers = answers
        self.asked = []

    async def resolve(self, folded, raw=None):
        # The sweep asks with the folded key *and* the raw name: the key is
        # ours, the name is what MusicBrainz is searched with.
        self.asked.append((folded, raw))
        return self.answers.get(folded, None)


class FakeHttp:
    def __init__(self, bodies):
        self.bodies = bodies
        self.calls = []

    async def json(self, url, params=None, headers=None):
        self.calls.append(url)
        for fragment, body in self.bodies.items():
            if fragment in url:
                return body
        return None


def build(**kw):
    store = kw.pop("store", FakeStore())
    library = kw.pop("library", FakeLibrary(
        [(1, "Isaac Hayes")],
        {1: ["Hot Buttered Soul", "Black Moses (Deluxe Edition)", "Nothing Fanart Has"]},
    ))
    identity = kw.pop("identity", FakeIdentity({"isaac hayes": ("MB1", 100)}))
    http = kw.pop("http", FakeHttp({}))
    sweep = ArtworkSweep(
        library, identity, http, store,
        fanart_key=kw.pop("fanart_key", lambda: "KEY"),
        confidence=kw.pop("confidence", lambda: 0),
        gap_s=0,
        **kw,
    )
    return sweep, store, identity, http


def artwork(store):
    """The pictures stored, without the run's own record."""
    return {k: v for k, v in store.rows.items() if k[0] != RUN_NAMESPACE}


async def run(sweep, kind):
    assert sweep.start(kind) is True
    await sweep._task


class TestTheProgressSentence:
    """George's own wording: *"X out of Y processed (searched for), Z artist
    portraits found."* The third number is the point: fanart has nothing for
    a real share of any library, so Y of Y with 60% found is a clean run."""

    def test_it_says_all_three_numbers(self):
        p = Progress(kind="portraits", running=True, processed=40, total=870, found=26)
        assert p.sentence == "40 of 870 processed, 26 portraits found"

    def test_a_finished_run_still_says_what_it_found(self):
        p = Progress(kind="portraits", processed=870, total=870, found=612)
        assert "870 of 870" in p.sentence and "612" in p.sentence

    def test_never_run_says_so(self):
        assert Progress().sentence == "Never run"

    def test_a_cancelled_run_does_not_pretend_to_be_complete(self):
        p = Progress(kind="covers", processed=12, total=870, found=3, cancelled=True)
        assert p.sentence.startswith("Stopped at 12 of 870")


class TestPortraits:
    async def test_it_stores_the_thumb_under_the_folded_name(self):
        sweep, store, _, _ = build(http=FakeHttp({
            "fanart.tv": {"artistthumb": [{"url": "https://fan/thumb.jpg"}]},
        }))
        await run(sweep, "portraits")
        assert store.rows[(ARTIST_NAMESPACE, "isaac hayes")] == "https://fan/thumb.jpg"
        assert sweep.progress.processed == 1
        assert sweep.progress.found == 1

    async def test_nothing_found_is_stored_as_nothing(self):
        """*"fanart has no picture for this one"* is an answer, and the
        fallback reads it as "keep LMS's"."""
        sweep, store, _, _ = build(http=FakeHttp({"fanart.tv": {"artistthumb": []},
                                                 "artist-mb.php": {"artists": None}}))
        await run(sweep, "portraits")
        # Both asked - fanart.tv, then TheAudioDB (ADR-0120 §4) - both none.
        assert store.rows[(ARTIST_NAMESPACE, "isaac hayes")] is None
        assert sweep.progress.found == 0

    async def test_a_503_is_never_stored_as_nothing(self):
        """Finding 036's most important line, and on a sweep of 870 it would
        poison the whole library in one press."""
        sweep, store, _, _ = build(http=FakeHttp({}))  # json() answers None
        await run(sweep, "portraits")
        assert (ARTIST_NAMESPACE, "isaac hayes") not in store.rows

    async def test_a_low_score_keeps_lms_picture(self):
        """`Head` resolved at 100 and there is no telling it is the right
        Head; below the threshold nothing is stored at all."""
        sweep, store, _, http = build(
            identity=FakeIdentity({"isaac hayes": ("MB1", 40)}),
            confidence=lambda: 80,
            http=FakeHttp({"fanart.tv": {"artistthumb": [{"url": "u"}]}}),
        )
        await run(sweep, "portraits")
        assert artwork(store) == {}
        assert http.calls == []

    async def test_an_unresolvable_artist_is_not_an_error(self):
        sweep, store, _, _ = build(identity=FakeIdentity({}))
        await run(sweep, "portraits")
        assert sweep.progress.processed == 1
        assert sweep.progress.found == 0


class TestCovers:
    async def test_one_fanart_call_answers_every_album(self):
        """Finding 054 §9: fanart returns the albums in the *artist* call, so
        a cover sweep makes no per-album request."""
        sweep, store, _, http = build(http=FakeHttp({
            "webservice.fanart.tv": {
                "artistthumb": [{"url": "https://fan/thumb.jpg"}],
                "albums": {
                    "RG1": {"albumcover": [{"url": "https://fan/one.jpg"}]},
                    "RG2": {"albumcover": [{"url": "https://fan/two.jpg"}]},
                },
            },
            "musicbrainz.org": {"release-groups": [
                {"id": "RG1", "title": "Hot Buttered Soul"},
                {"id": "RG2", "title": "Black Moses"},
                {"id": "RG3", "title": "Nothing Fanart Has"},
            ]},
            # TheAudioDB, asked for the one fanart.tv lacks, has none either.
            "artist-mb.php": {"artists": [{"idArtist": "7"}]},
            "album-mb.php": {"album": None},
            "album.php": {"album": []},
        }))
        await run(sweep, "covers")
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1fhot buttered soul")] == "https://fan/one.jpg"
        # **The edition suffix is stripped for matching and kept for the key**:
        # the panel looks it up by the name the library has.
        assert store.rows[
            (ALBUM_NAMESPACE, "isaac hayes\x1fblack moses deluxe edition")
        ] == "https://fan/two.jpg"
        # asked for, and neither fanart.tv nor TheAudioDB had one: stored
        # as nothing, not skipped
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1fnothing fanart has")] is None
        # **Only what this library holds.** Their catalogue had a release
        # group we do not own; storing it put 16,391 rows in a large
        # store and none of the extras was ever read.
        assert len(artwork(store)) == 3
        # one fanart call and one MusicBrainz lookup, for three albums
        assert sum("fanart" in c for c in http.calls) == 1
        assert sum("musicbrainz" in c for c in http.calls) == 1


class TestOneAtATime:
    """They share MusicBrainz and fanart, and by Finding 054 §9 they are
    largely the same calls - so a second run would spend its time on the
    first's limiter. Refused, not queued: a button that silently queues is a
    progress bar that lies."""

    async def test_the_second_button_is_refused_while_the_first_runs(self):
        started = asyncio.Event()
        release = asyncio.Event()

        class SlowLibrary:
            async def album_artists(self):
                started.set()
                await release.wait()
                return []

        sweep, _, _, _ = build(library=SlowLibrary())
        assert sweep.start("portraits") is True
        await started.wait()
        assert sweep.start("covers") is False
        assert sweep.progress.kind == "portraits"
        release.set()
        await sweep._task

    async def test_without_a_fanart_key_theaudiodb_alone_is_asked(self):
        """ADR-0120 §5: TheAudioDB answers with its shared key, so a run no
        longer needs a key of any kind."""
        sweep, store, _, http = build(fanart_key=lambda: None, http=FakeHttp({
            "artist-mb.php": {"artists": [{"strArtistThumb": "https://tadb/portrait.jpg"}]}}))
        await run(sweep, "portraits")
        assert store.rows[(ARTIST_NAMESPACE, "isaac hayes")] == "https://tadb/portrait.jpg"
        assert not any("fanart" in c for c in http.calls)


class TestWhatTheCallersRead:
    def test_three_outcomes_are_told_apart(self):
        store = FakeStore()
        store.remember(ARTIST_NAMESPACE, "a", "https://u")
        store.remember(ARTIST_NAMESPACE, "b", None)
        assert remembered(store, ARTIST_NAMESPACE, "a") == "https://u"
        assert remembered(store, ARTIST_NAMESPACE, "b") is None      # asked, nothing
        assert remembered(store, ARTIST_NAMESPACE, "c") is False     # never asked
        assert remembered(None, ARTIST_NAMESPACE, "a") is False


class TestMatchingTwoCatalogues:
    """**43% of George's albums matched nothing** before this (measured
    2026-09-24), and it was the matcher rather than fanart's coverage: LMS
    shows what the tagger wrote and MusicBrainz shows its own title."""

    @pytest.mark.parametrize("theirs, ours", [
        ("Album 2", "Album 2 (2006, Japan Mini LP)"),
        ("Album 4", "[1997] Album 4 [EP]"),
        ("4th & Main", "4th & Main (Deluxe Edition)"),
        ("Abbey Road", "Abbey Road (Remastered)"),
        ("Nevermind", "Nevermind - Deluxe Edition"),
        ("OK Computer", "OK Computer"),
    ])
    def test_an_edition_matches_the_release_group(self, theirs, ours):
        assert match_title(theirs) == match_title(ours)

    def test_it_does_not_collapse_different_albums(self):
        """Stripping too much would hand one cover to two records."""
        assert match_title("Kid A") != match_title("Amnesiac")
        assert match_title("Vol. 1") != match_title("Greatest Hits")

    def test_a_title_that_is_only_an_edition_word_survives(self):
        """`fold` of nothing is nothing, and a key of "" would match every
        other album with an empty key."""
        assert match_title("Remastered") == "remastered"
        assert match_title("(Deluxe Edition)") == "deluxe edition"


class TestProgressDoesNotFloodThePanel:
    """**279 strip reloads and 279 settings reads in two minutes**, measured
    on George's device during the first run. The panel treats a settings
    revision as a reason to re-read the settings *and* reload the home strip,
    and the first version published one per artist.
    """

    async def test_it_publishes_on_a_timer_not_per_artist(self):
        ticks = {"now": 0.0}
        published = []

        library = FakeLibrary(
            [(i, f"Artist {i}") for i in range(20)],
            {i: [] for i in range(20)},
        )
        sweep, _, _, _ = build(
            library=library,
            identity=FakeIdentity({}),          # nothing resolves; the walk still runs
            on_change=lambda: published.append(ticks["now"]),
            publish_every_s=3.0,
            clock=lambda: ticks["now"],
        )
        assert sweep.start("portraits") is True
        await sweep._task
        # start, the total, the first artist and the end - not twenty
        # (the total and the first artist at once since 2026-10-07: George
        # saw it sit at 0)
        assert len(published) <= 4, published

    async def test_the_total_and_the_first_artist_reach_the_panel_at_once(self):
        """George, 2026-10-07: "the progress seems stuck at 0" - the total
        and the first artist fell inside the publishing gap."""
        seen = []
        sweep, _, _, _ = build(
            library=FakeLibrary([(i, f"Artist {i}") for i in range(5)], {i: [] for i in range(5)}),
            identity=FakeIdentity({}),
            publish_every_s=999.0,
            clock=lambda: 0.0,
        )
        sweep._on_change = lambda: seen.append((sweep.progress.total, sweep.progress.processed))
        assert sweep.progress.sentence == "Never run"
        sweep.start("all")
        assert sweep.progress.sentence == "Starting - reading the library's artists…"
        await sweep._task
        assert (5, 0) in seen and (5, 1) in seen, seen

    async def test_the_end_is_always_published(self):
        published = []
        sweep, _, _, _ = build(
            library=FakeLibrary([(1, "A")], {1: []}),
            identity=FakeIdentity({}),
            on_change=lambda: published.append(1),
            publish_every_s=999.0,
            clock=lambda: 0.0,
        )
        await run(sweep, "portraits")
        assert len(published) >= 2, "the final number must reach the panel"
        assert sweep.progress.running is False

    async def test_the_pictures_signal_fires_once_at_the_end(self):
        """The panel drops every face it holds when this changes, so it must
        not fire per artist."""
        finished = []
        sweep, _, _, _ = build(
            library=FakeLibrary([(i, f"A{i}") for i in range(10)], {}),
            identity=FakeIdentity({}),
            on_finish=lambda: finished.append(1),
            clock=lambda: 0.0,
        )
        await run(sweep, "portraits")
        assert finished == [1]


class TestTheAudioDB:
    """ADR-0120 §4 (George: "The more coverage we have, the better"):
    TheAudioDB after fanart.tv, before LMS's own."""

    async def test_a_portrait_fanart_lacks_comes_from_theaudiodb(self):
        sweep, store, _, _ = build(http=FakeHttp({
            "fanart.tv": {"artistthumb": []},
            "artist-mb.php": {"artists": [{"strArtistThumb": "https://tadb/portrait.jpg"}]}}))
        await run(sweep, "portraits")
        assert store.rows[(ARTIST_NAMESPACE, "isaac hayes")] == "https://tadb/portrait.jpg"
        assert sweep.progress.found == 1

    async def test_fanart_s_portrait_wins_and_theaudiodb_is_not_asked(self):
        sweep, store, _, http = build(http=FakeHttp({
            "fanart.tv": {"artistthumb": [{"url": "https://fan/thumb.jpg"}]}}))
        await run(sweep, "portraits")
        assert store.rows[(ARTIST_NAMESPACE, "isaac hayes")] == "https://fan/thumb.jpg"
        assert not any("theaudiodb" in c for c in http.calls)

    async def test_a_cover_fanart_lacks_comes_from_theaudiodb_by_release_group_or_title(self):
        sweep, store, _, http = build(http=FakeHttp({
            "webservice.fanart.tv": {"albums": {}},
            "musicbrainz.org": {"release-groups": [{"id": "RG1", "title": "Hot Buttered Soul"}]},
            "artist-mb.php": {"artists": [{"idArtist": "7"}]},
            "album.php": {"album": [
                {"strMusicBrainzID": "RG1", "strAlbum": "Hot Buttered Soul", "strAlbumThumb": "https://tadb/hbs.jpg"},
                {"strMusicBrainzID": None, "strAlbum": "Black Moses", "strAlbumThumb": "https://tadb/bm.jpg"},
            ]},
        }))
        await run(sweep, "covers")
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1fhot buttered soul")] == "https://tadb/hbs.jpg"
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1fblack moses deluxe edition")] == "https://tadb/bm.jpg"
        # One TheAudioDB artist call and one album list, for the whole artist.
        assert sum("artist-mb.php" in c for c in http.calls) == 1
        assert sum("album.php" in c for c in http.calls) == 1

    async def test_theaudiodb_unreachable_stores_nothing_rather_than_none(self):
        """Finding 036's rule, for the second source too."""
        sweep, store, _, _ = build(http=FakeHttp({"fanart.tv": {"artistthumb": []}}))
        await run(sweep, "portraits")
        assert (ARTIST_NAMESPACE, "isaac hayes") not in store.rows

    async def test_a_cover_the_album_list_lacks_is_asked_for_alone(self):
        """The shared key's album list holds one album per artist (measured
        2026-10-05); its per-album lookup by release group answers for any."""
        sweep, store, _, http = build(http=FakeHttp({
            "webservice.fanart.tv": {"albums": {}},
            "musicbrainz.org": {"release-groups": [{"id": "RG1", "title": "Hot Buttered Soul"}]},
            "artist-mb.php": {"artists": [{"idArtist": "7"}]},
            "album-mb.php": {"album": [{"strAlbumThumb": "https://tadb/alone.jpg"}]},
            "album.php": {"album": [{"strMusicBrainzID": "OTHER", "strAlbum": "Something Else",
                                     "strAlbumThumb": "https://tadb/other.jpg"}]},
        }))
        await run(sweep, "covers")
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1fhot buttered soul")] == "https://tadb/alone.jpg"
        assert sum("album-mb.php" in c for c in http.calls) == 1, "only for the one with a release group"


class TestMusicBrainzUnreachable:
    async def test_covers_are_not_stored_as_none_when_the_release_groups_could_not_be_asked(self):
        """Review, 2026-10-12: MusicBrainz's 503 came back as "no release
        groups", so with fanart and TheAudioDB both answering, every album of
        the artist was stored as "asked, neither had one" - over a cover an
        earlier run had found."""
        store = FakeStore()
        store.remember(ALBUM_NAMESPACE, "example artist\x1ffirst album", "https://fan/earlier.jpg")
        sweep, store, _, _ = build(
            store=store,
            library=FakeLibrary([(1, "Example Artist")], {1: ["First Album", "Second Album", "Third Album"]}),
            identity=FakeIdentity({"example artist": ("MB1", 100)}),
            http=FakeHttp({
                "webservice.fanart.tv": {"albums": {"RG1": {"albumcover": [{"url": "https://fan/one.jpg"}]}}},
                "artist-mb.php": {"artists": [{"idArtist": "7"}]},
                "album.php": {"album": [{"strMusicBrainzID": None, "strAlbum": "Second Album",
                                         "strAlbumThumb": "https://tadb/second.jpg"}]},
            }))
        await run(sweep, "covers")
        rows = artwork(store)
        assert rows[(ALBUM_NAMESPACE, "example artist\x1ffirst album")] == "https://fan/earlier.jpg"
        assert rows[(ALBUM_NAMESPACE, "example artist\x1fsecond album")] == "https://tadb/second.jpg", \
            "what a title still finds is kept"
        assert (ALBUM_NAMESPACE, "example artist\x1fthird album") not in rows


class TestOneTileForBoth:
    """George, 2026-10-06: "the lyrion client 3 tiles should be collapsed
    into one. Triggering it enriches both artists and albums, with the status
    being displayed inside the tile itself, which will work also as
    history." """

    BODIES = {
        "musicbrainz.org/ws/2/release-group": {"release-groups": [
            {"id": "RG1", "title": "Hot Buttered Soul"},
            {"id": "RG2", "title": "Black Moses"},
        ]},
        "fanart.tv": {
            "artistthumb": [{"url": "https://fan/isaac.jpg"}],
            "albums": {"RG1": {"albumcover": [{"url": "https://fan/one.jpg"}]},
                       "RG2": {"albumcover": [{"url": "https://fan/two.jpg"}]}},
        },
        "artist-mb.php": {"artists": [{"idArtist": "7"}]},
        "album-mb.php": {"album": None},
        "album.php": {"album": []},
    }

    async def test_one_walk_finds_portraits_and_covers_from_one_fanart_call(self):
        sweep, store, _, http = build(http=FakeHttp(self.BODIES))
        await run(sweep, "all")
        assert store.rows[(ARTIST_NAMESPACE, "isaac hayes")] == "https://fan/isaac.jpg"
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1fhot buttered soul")] == "https://fan/one.jpg"
        assert sum("fanart" in c for c in http.calls) == 1
        p = sweep.progress
        assert (p.processed, p.total, p.found, p.albums, p.covers) == (1, 1, 1, 3, 2)
        assert p.sentence.startswith("Last run") and "1 of 1 artists, 1 portraits · 3 albums, 2 covers" in p.sentence

    async def test_the_last_run_is_read_back_after_a_restart(self):
        sweep, store, _, _ = build(http=FakeHttp(self.BODIES))
        await run(sweep, "all")
        again, _, _, _ = build(store=store)
        assert again.progress.kind == "all" and again.progress.covers == 2 and not again.progress.running
        assert "3 albums, 2 covers" in again.progress.sentence

    async def test_a_new_run_starts_from_scratch(self):
        sweep, store, _, _ = build(http=FakeHttp(self.BODIES))
        await run(sweep, "all")
        await run(sweep, "all")
        assert (sweep.progress.processed, sweep.progress.covers) == (1, 2)



class FakePlexLibrary:
    """The lent Plex library, as the sweep asks it."""

    def __init__(self, artists=None, albums=None, ready=True, unavailable=False, by_id=None):
        self.artists = artists or {}
        self.albums = albums or {}
        #: By MusicBrainz id: an artist `mbid`, an album `(mbid, title)`.
        self.by_id = by_id or {}
        self._ready = ready
        self.unavailable = unavailable
        self.asked = []

    def ready(self):
        return self._ready

    async def artist(self, name, mbid=None):
        from gexis_core.enrichment import Outcome
        self.asked.append(("artist", name) if mbid is None else ("artist by id", mbid))
        if self.unavailable:
            return Outcome.UNAVAILABLE, None
        found = self.artists.get(name) if mbid is None else self.by_id.get(mbid)
        return (Outcome.FOUND, found) if found else (Outcome.MISSING, None)

    async def album(self, artist, title, mbid=None):
        from gexis_core.enrichment import Outcome
        self.asked.append(("album", artist, title) if mbid is None else ("album by id", mbid, title))
        if self.unavailable:
            return Outcome.UNAVAILABLE, None
        found = self.albums.get((artist, title)) if mbid is None else self.by_id.get((mbid, title))
        return (Outcome.FOUND, found) if found else (Outcome.MISSING, None)


class TestPlexFirst:
    """ADR-0184, second step, 4 (George, 2026-11-17): both buttons ask the
    lent Plex library first; fanart is still asked and kept apart, so the
    lists fall back to it when Plex is off or gone."""

    def plex(self, **kw):
        return FakePlexLibrary(
            artists={"Isaac Hayes": ("9", "5", "1")},
            albums={("Isaac Hayes", "Hot Buttered Soul"): ("11", "6"),
                    ("Isaac Hayes", "Nothing Fanart Has"): ("12", "7")},
            **kw)

    async def test_plex_is_stored_apart_and_fanart_is_still_kept(self):
        from gexis_core.plex import SWEPT_ALBUMS, SWEPT_ARTISTS
        sweep, store, _, http = build(http=FakeHttp(TestOneTileForBoth.BODIES), plex=self.plex())
        await run(sweep, "all")
        assert store.rows[(SWEPT_ARTISTS, "isaac hayes")] == "9/5"
        assert store.rows[(SWEPT_ALBUMS, "isaac hayes\x1fhot buttered soul")] == "11/6"
        assert store.rows[(SWEPT_ALBUMS, "isaac hayes\x1fnothing fanart has")] == "12/7"
        plex_albums = {k: v for k, v in store.rows.items() if k[0] == SWEPT_ALBUMS}
        assert len(plex_albums) == 3 and sum(v is None for v in plex_albums.values()) == 1
        # fanart's, as before.
        assert store.rows[(ARTIST_NAMESPACE, "isaac hayes")] == "https://fan/isaac.jpg"
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1fhot buttered soul")] == "https://fan/one.jpg"
        assert sum("fanart" in c for c in http.calls) == 1
        p = sweep.progress
        # Three albums with a cover: two from Plex, two from fanart, one of them both.
        assert (p.found, p.albums, p.covers) == (1, 3, 3)

    async def test_plex_needs_no_musicbrainz_id(self):
        from gexis_core.plex import SWEPT_ALBUMS, SWEPT_ARTISTS
        sweep, store, _, _ = build(identity=FakeIdentity({}), plex=self.plex())
        await run(sweep, "all")
        assert store.rows[(SWEPT_ARTISTS, "isaac hayes")] == "9/5"
        assert store.rows[(SWEPT_ALBUMS, "isaac hayes\x1fhot buttered soul")] == "11/6"
        assert (sweep.progress.found, sweep.progress.covers) == (1, 2)

    async def test_portraits_ask_plex_for_the_artist_only(self):
        from gexis_core.plex import SWEPT_ARTISTS
        plex = self.plex()
        sweep, store, _, _ = build(plex=plex)
        await run(sweep, "portraits")
        assert plex.asked == [("artist", "Isaac Hayes")]
        assert store.rows[(SWEPT_ARTISTS, "isaac hayes")] == "9/5"
        assert sweep.progress.found == 1

    async def test_plex_off_is_not_asked(self):
        from gexis_core.plex import SWEPT_ALBUMS, SWEPT_ARTISTS
        plex = self.plex(ready=False)
        sweep, store, _, _ = build(plex=plex)
        await run(sweep, "all")
        assert plex.asked == []
        assert not [k for k in store.rows if k[0] in (SWEPT_ALBUMS, SWEPT_ARTISTS)]

    async def test_a_plex_that_cannot_be_asked_leaves_what_was_stored(self):
        from gexis_core.plex import SWEPT_ALBUMS, SWEPT_ARTISTS
        store = FakeStore()
        store.remember(SWEPT_ARTISTS, "isaac hayes", "9/4")
        store.remember(SWEPT_ALBUMS, "isaac hayes\x1fhot buttered soul", "11/5")
        plex = self.plex(unavailable=True)
        sweep, store, _, _ = build(store=store, plex=plex)
        await run(sweep, "all")
        assert store.rows[(SWEPT_ARTISTS, "isaac hayes")] == "9/4"
        assert store.rows[(SWEPT_ALBUMS, "isaac hayes\x1fhot buttered soul")] == "11/5"
        assert [a for a in plex.asked if a[0] == "album"] == [("album", "Isaac Hayes", "Hot Buttered Soul")], \
            "one try, then the rest left"

    async def test_what_plex_misses_by_name_is_asked_by_the_artists_id(self):
        """ADR-0184, third step: the id fanart.tv is asked with, after a miss
        by name; a name that finds is never asked again by id."""
        from gexis_core.plex import SWEPT_ALBUMS, SWEPT_ARTISTS
        plex = FakePlexLibrary(albums={("Isaac Hayes", "Hot Buttered Soul"): ("11", "6")},
                               by_id={"MB1": ("9", "5", "1"),
                                      ("MB1", "Black Moses (Deluxe Edition)"): ("13", "8")})
        sweep, store, _, _ = build(plex=plex)
        await run(sweep, "all")
        assert store.rows[(SWEPT_ARTISTS, "isaac hayes")] == "9/5"
        assert store.rows[(SWEPT_ALBUMS, "isaac hayes\x1f" + fold("Black Moses (Deluxe Edition)"))] == "13/8"
        assert store.rows[(SWEPT_ALBUMS, "isaac hayes\x1fhot buttered soul")] == "11/6"
        assert ("album by id", "MB1", "Hot Buttered Soul") not in plex.asked, "found by name"
        assert ("album by id", "MB1", "Nothing Fanart Has") in plex.asked

    async def test_an_id_below_the_threshold_is_not_used_for_plex(self):
        plex = FakePlexLibrary(by_id={"MB1": ("9", "5", "1")})
        sweep, _, _, _ = build(plex=plex, identity=FakeIdentity({"isaac hayes": ("MB1", 80)}),
                               confidence=lambda: 90)
        await run(sweep, "portraits")
        assert plex.asked == [("artist", "Isaac Hayes")]


class PagedMusicBrainz(FakeHttp):
    """MusicBrainz's release-group browse, a page per offset (ADR-0199 D2);
    everything else from `bodies`."""

    def __init__(self, bodies, groups, *, fail_at=None):
        super().__init__(bodies)
        self.groups = groups
        self.fail_at = fail_at
        self.pages = []

    async def json(self, url, params=None, headers=None):
        if "musicbrainz.org" not in url:
            return await super().json(url, params, headers)
        self.calls.append(url)
        assert url.endswith("/ws/2/release-group") and params["artist"] == "MB1"
        offset, limit = int(params["offset"]), int(params["limit"])
        self.pages.append(offset)
        if offset == self.fail_at:
            return None
        return {"release-group-count": len(self.groups), "release-group-offset": offset,
                "release-groups": self.groups[offset:offset + limit]}


class TestTheWholeCatalogue:
    """ADR-0199 D2: an artist's release groups are read a page at a time,
    not the artist lookup's first 25."""

    BODIES = {
        "webservice.fanart.tv": {"albums": {"RG_LATE": {"albumcover": [{"url": "https://fan/late.jpg"}]}}},
        "artist-mb.php": {"artists": [{"idArtist": "7"}]},
        "album-mb.php": {"album": None},
        "album.php": {"album": []},
    }
    GROUPS = [{"id": f"RG{i}", "title": f"Single {i}"} for i in range(249)] + [
        {"id": "RG_LATE", "title": "Late Album"}]

    async def test_an_album_past_the_first_page_finds_its_cover(self):
        http = PagedMusicBrainz(self.BODIES, self.GROUPS)
        sweep, store, _, _ = build(http=http, library=FakeLibrary([(1, "Isaac Hayes")], {1: ["Late Album"]}))
        await run(sweep, "covers")
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1flate album")] == "https://fan/late.jpg"
        assert http.pages == [0, 100, 200]
        # at MusicBrainz's pace: `Http`'s limiter for the host spaces them
        from gexis_core.providers import RATES
        assert RATES["musicbrainz.org"] >= 1.0

    async def test_a_special_purpose_artist_is_passed_over(self):
        """Various Artists' catalogue would fill every page on each sweep
        (review of D2, 2026-12-17): no source is asked, nothing stored."""
        various = "89ad4ac3-39f7-470e-963a-56509c546377"
        assert various in SPECIAL_ARTISTS
        http = PagedMusicBrainz(self.BODIES, self.GROUPS)
        store = FakeStore()
        store.rows[(ALBUM_NAMESPACE, "various artists\x1fnow 42")] = "https://earlier/now.jpg"
        sweep, store, _, _ = build(http=http, store=store,
                                   identity=FakeIdentity({"various artists": (various, 100)}),
                                   library=FakeLibrary([(2, "Various Artists")], {2: ["Now 42"]}))
        await run(sweep, "all")
        assert http.calls == [] and http.pages == []
        assert store.rows[(ALBUM_NAMESPACE, "various artists\x1fnow 42")] == "https://earlier/now.jpg"
        assert (ARTIST_NAMESPACE, "various artists") not in store.rows

    async def test_it_stops_once_every_album_held_has_its_group(self):
        http = PagedMusicBrainz(self.BODIES, self.GROUPS)
        sweep, _, _, _ = build(http=http, library=FakeLibrary([(1, "Isaac Hayes")], {1: ["Single 3"]}))
        await run(sweep, "covers")
        assert http.pages == [0]

    async def test_a_page_not_answered_leaves_the_rest_as_they_were(self):
        """A catalogue read in part is not "they have none": an album not
        yet matched keeps what an earlier run stored."""
        http = PagedMusicBrainz(self.BODIES, self.GROUPS, fail_at=100)
        store = FakeStore()
        store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1flate album")] = "https://earlier/late.jpg"
        store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1fsingle 3")] = None
        sweep, store, _, _ = build(http=http, store=store,
                                   library=FakeLibrary([(1, "Isaac Hayes")], {1: ["Late Album", "Single 3"]}))
        await run(sweep, "covers")
        assert http.pages == [0, 100]
        assert store.rows[(ALBUM_NAMESPACE, "isaac hayes\x1flate album")] == "https://earlier/late.jpg"
