"""ADR-0199 A6: a parametric point held moves only once the finger has
travelled a few pixels, and then by the finger's travel, not to its place.

Any move while a knob was held set the band from the finger's place: the
band jumped by where the knob was touched, a tap meant only to choose a band
moved it, and a band past +-12 dB was cut to the graph's edge (C9). The rule
is `screens/eq/pointDrag.js`, run here in node; the graph's markup is read
for its use, as there is no UI test harness.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

EQ = Path(__file__).parents[2] / "ui" / "src" / "screens" / "eq"
RULE = EQ / "pointDrag.js"
GRAPH = EQ / "EqParametric.svelte"

#: A plot 1000 x 240 px at 0, 0; the point at (`at`, 0-1 of the plot); the
#: finger lands 10 px right of it and 10 px below, then moves.
CASES = {
    "a_tap_with_jitter": [(0.5, 0.25), [(510, 70), (513, 72), (507, 67), (515, 70)]],
    "a_drag": [(0.5, 0.25), [(510, 70), (513, 72), (530, 70), (510, 130)]],
    "past_the_edge_moved_across": [(0.3, 0.0), [(310, 10), (360, 10)]],
}

SCRIPT = """
import { holdPoint } from %(rule)s;
const cases = %(cases)s;
const rect = { left: 0, top: 0, width: 1000, height: 240 };
const out = {};
for (const [name, [[x, y], steps]] of Object.entries(cases)) {
  const [[dx, dy], ...moves] = steps;
  const hold = holdPoint({ clientX: dx, clientY: dy }, { x, y }, rect);
  out[name] = moves.map(([mx, my]) => {
    const p = hold.move({ clientX: mx, clientY: my });
    return p && [Math.round(p.x * 1000) / 1000, Math.round(p.y * 1000) / 1000];
  });
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def moved():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = SCRIPT % {"rule": json.dumps(RULE.as_uri()), "cases": json.dumps(CASES)}
    result = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True,
                            timeout=60, check=True)
    return json.loads(result.stdout)


def test_a_tap_that_jitters_does_not_move_the_band(moved):
    assert moved["a_tap_with_jitter"] == [None, None, None]


def test_a_drag_moves_the_point_by_the_fingers_travel(moved):
    """20 px across moves it 20 px from where it was, not to the finger."""
    assert moved["a_drag"] == [None, [0.52, 0.25], [0.5, 0.5]]


def test_a_band_past_the_graphs_edge_stays_on_it_when_dragged_across(moved):
    """C9's limit kept: a real drag puts it within +-12 dB, on the edge."""
    assert moved["past_the_edge_moved_across"] == [[0.35, 0.0]]


def test_the_graph_moves_its_points_with_the_rule():
    source = GRAPH.read_text(encoding="utf-8")
    script = source[source.index("<script>"):source.index("</script>")]
    assert "holdPoint(" in script and "hold.move(" in script
    assert "event.clientX - r.left" not in script, "never to the finger's place"
