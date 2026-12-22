"""ADR-0191 C10, C11: the panel after a scan of Lyrion's.

A scan gave albums lately added new ids; Home's row kept the old ones and a
tap on one did nothing until Home was opened again. `library.js` is run in
node against a made-up core; the screens' markup is read, as there is no UI
test harness.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

UI = Path(__file__).parents[2] / "ui" / "src"
LIBRARY = UI / "lib" / "library.js"
STATE = UI / "lib" / "state.js"
SCREENS = [UI / "screens" / "Library.svelte", UI / "screens" / "bar" / "BarLibrary.svelte"]

SCRIPT = """
const asked = [];
const answers = {
  '/library/albums/41': [404, { error: 'album 41 not found' }],
  '/library/counts': [200, { albums: 3, artists: 2, playlists: 0 }],
  '/library/strip': [200, { shape: 'New music', albums: [
    { id: 77, title: 'Second Light', artist: 'Aria Nova' }] }],
  '/library/artists': [200, { count: 2, offset: 0, items: [
    { id: 9, name: 'Aria Nova', letter: 'A' }, { id: 12, name: 'Harbour Lights', letter: 'H' }] }],
  '/library/artists/12/albums': [200, [{ id: 88, title: 'Low Tide', artist: 'Harbour Lights' }]],
  '/library/artists/9/albums': [200, [{ id: 77, title: 'Second Light', artist: 'Aria Nova' }]],
};
globalThis.fetch = async (url) => {
  asked.push(url);
  const [status, body] = answers[url] ?? [404, { error: 'no such route' }];
  return { ok: status === 200, status, json: async () => body };
};
const library = await import(%(library)s);
const { playback } = await import(%(state)s);
const out = {};

try { await library.loadAlbum(41); } catch (err) { out.status = err.status; }

out.inRow = await library.findAlbum('Second Light', 'Aria Nova');
out.byArtist = await library.findAlbum('Low Tide', 'Harbour Lights');
out.gone = await library.findAlbum('Low Tide', 'Nobody Here');
out.notTheFailed = await library.findAlbum('Second Light', 'Aria Nova', 77);

library.artistList.set([{ id: 1 }]);
library.artistPhotos.set({ 1: 'x' });
playback.set({ library_revision: 4 });
out.keptOnFirst = (await new Promise((r) => library.artistList.subscribe(r)())) !== null;
asked.length = 0;
playback.set({ library_revision: 5 });
await new Promise((r) => setTimeout(r, 10));
let list, photos;
library.artistList.subscribe((v) => (list = v))();
library.artistPhotos.subscribe((v) => (photos = v))();
out.afterBump = { list, photos, asked: [...asked].sort() };
console.log(JSON.stringify(out));
"""


def _run():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    if not (Path(__file__).parents[2] / "ui" / "node_modules" / "svelte").is_dir():
        pytest.skip("the UI's packages are not installed")
    script = SCRIPT % {"library": json.dumps(LIBRARY.as_uri()), "state": json.dumps(STATE.as_uri())}
    result = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True,
                            timeout=60, check=True)
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_a_moved_album_is_found_by_title_and_artist():
    out = _run()
    assert out["status"] == 404
    assert out["inRow"] == 77, "Home's row read anew first"
    assert out["byArtist"] == 88, "then the artist's albums"
    assert out["gone"] is None
    assert out["notTheFailed"] is None, "the id that failed is never the answer"


def test_a_new_library_revision_forgets_what_is_held_by_id():
    out = _run()
    assert out["keptOnFirst"], "the first revision seen is not a change"
    assert out["afterBump"]["list"] is None
    assert out["afterBump"]["photos"] == {}
    assert out["afterBump"]["asked"] == ["/library/counts", "/library/strip"]


@pytest.mark.parametrize("screen", SCREENS, ids=lambda p: p.name)
def test_home_s_row_and_an_artist_s_albums_name_their_artist(screen):
    """Only a tap that names the artist can be looked for again."""
    source = screen.read_text()
    calls = re.findall(r"openAlbum\((tile|entry)\.id, [^\n]*\)\}", source)
    assert len(calls) == 2, calls
    assert len(re.findall(r"openAlbum\((?:tile|entry)\.id, [^\n]*, (?:tile|entry)\.artist \?\? ''\)\}", source)) == 2
    assert "if (moved === null) flash(failedText({ gone: true }, label));" in source
    # Lyrion unreachable says so, not "gone".
    assert "if (nav.wanted()) flash(failedText(err, label));" in source
    assert "findAlbum(label, artistName, id)" in source
