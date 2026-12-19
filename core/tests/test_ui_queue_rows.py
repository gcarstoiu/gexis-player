"""ADR-0199 E2: a queue row is removed by its track, not a position that
moved.

Two quick removals (a double OK on the D-pad's Remove) sent the second by
its old position, which by then held the next track. The rail now sends the
row's own track with the position and the core acts only while it is still
there (test_library.py). `libraryAction` is run in node; the rail's markup
is read, as there is no UI test harness.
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
RAIL = UI / "screens" / "QueueRail.svelte"

SCRIPT = """
const sent = [];
globalThis.fetch = async (url, init) => {
  sent.push([url, JSON.parse(init.body)]);
  return { ok: true, json: async () => ({}) };
};
const { libraryAction } = await import(%(library)s);
await libraryAction('queue', 3, 'remove', null, '5002');
await libraryAction('album', 101, 'play');
console.log(JSON.stringify(sent));
"""


def test_a_queue_action_carries_the_row_s_track():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    if not (Path(__file__).parents[2] / "ui" / "node_modules" / "svelte").is_dir():
        # The module imports `svelte/store`: only where the UI's packages are.
        pytest.skip("the UI's packages are not installed")
    script = SCRIPT % {"library": json.dumps(LIBRARY.as_uri())}
    result = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True,
                            timeout=60, check=True)
    sent = json.loads(result.stdout)
    assert sent[0] == ["/library/action", {"kind": "queue", "id": 3, "action": "remove", "playlist_id": None,
                                           "track_id": "5002"}]
    assert "track_id" not in sent[1][1]


def test_the_rail_names_the_row_s_track_with_every_position():
    source = RAIL.read_text()
    calls = re.findall(r"queueAction\(([^)]*)\)", source)
    acted = [c for c in calls if "'remove'" in c or "'play'" in c]
    assert len(acted) == 3, calls
    # The swipe's removal is sent from `release`, which the row hands its track.
    assert sorted(c.rsplit(", ", 1)[1] for c in acted) == ["item.track_id", "item.track_id", "track"], acted
    assert "async function release(at, track)" in source
    releases = re.findall(r"release\(([^)]*)\)", source.split("async function release", 1)[1])
    assert releases == ["at, item.track_id"] * 2, releases
