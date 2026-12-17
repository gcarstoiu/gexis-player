"""ADR-0198 F7: the phone's volume bars move the level on a drag along them
or a tap, not on the first touch.

The remote's bar and the group volume sheet's bars set the level where a
finger landed, so a scroll of the Remote page or of the members' list, or a
swipe down to close the sheet, that began on one jumped the volume (M5 of
the full check; Finding 119 ui-8 for the panel's). They take the panel's
decide rule now (`group/panelSlider.js`), run here in node with the events a
finger gives; the bars' markup is read, as there is no UI test harness.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

UI = Path(__file__).parents[2] / "ui" / "src" / "screens"
SLIDER = UI / "group" / "panelSlider.js"
VOLUME_ROW = UI / "remote" / "VolumeRow.svelte"
GROUP_SHEET = UI / "remote" / "GroupSheet.svelte"

#: A bar 200 px wide at x 0; each gesture a list of (type, x, y).
GESTURES = {
    "swipe_up": [("pointerdown", 150, 300), ("pointermove", 151, 290), ("pointermove", 152, 260),
                 ("pointercancel", 152, 260)],
    "swipe_down_to_the_end": [("pointerdown", 40, 100), ("pointermove", 41, 112), ("pointermove", 43, 190),
                              ("pointerup", 43, 190)],
    "tap": [("pointerdown", 100, 20), ("pointerup", 100, 20)],
    "drag": [("pointerdown", 20, 20), ("pointermove", 34, 22), ("pointermove", 100, 24), ("pointerup", 100, 24)],
}

SCRIPT = """
import { track } from %(slider)s;
const gestures = %(gestures)s;
const el = { getBoundingClientRect: () => ({ left: 0, width: 200 }), setPointerCapture() {} };
const out = {};
for (const [name, steps] of Object.entries(gestures)) {
  const got = [];
  const t = track((percent, first) => got.push([percent, first]), () => got.push('done'));
  for (const [type, x, y] of steps) {
    const event = { type, clientX: x, clientY: y, pointerId: 1, currentTarget: el };
    ({ pointerdown: t.down, pointermove: t.move, pointerup: t.up, pointercancel: t.up })[type](event);
  }
  out[name] = got;
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def decided():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = SCRIPT % {"slider": json.dumps(SLIDER.as_uri()), "gestures": json.dumps(GESTURES)}
    result = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True,
                            timeout=60, check=True)
    return json.loads(result.stdout)


def test_a_swipe_that_begins_on_a_bar_sets_no_level(decided):
    assert decided["swipe_up"] == []
    assert decided["swipe_down_to_the_end"] == []


def test_a_tap_sets_the_level_as_it_lifts(decided):
    assert decided["tap"] == [[50, True], "done"]


def test_a_drag_along_the_bar_follows_from_where_it_landed(decided):
    assert decided["drag"] == [[10, True], [17, False], [50, False], "done"]


def _touch_action(source: str, selector: str) -> str | None:
    """The last `touch-action` a rule naming exactly `selector` sets."""
    styles = source[source.index("<style>"):]
    found = None
    for selectors, body in re.findall(r"\n  ([^{}]+?) \{([^}]*)\}", styles):
        if selector in [s.strip() for s in selectors.split(",")]:
            match = re.search(r"touch-action:\s*([^;]+);", body)
            found = match.group(1) if match else found
    return found


@pytest.mark.parametrize("screen, scrolled, own", [
    # On the Remote page, up and down scrolls the page.
    (VOLUME_ROW, [".bar"], []),
    # In the sheet a member's bar sits in the list, which scrolls; the All
    # bar's down is the sheet's own pull, which takes the pointer's moves.
    (GROUP_SHEET, [".bar"], [".all__bar"]),
], ids=lambda v: v.name if isinstance(v, Path) else None)
def test_the_phone_s_bars_take_the_decide_rule(screen, scrolled, own):
    source = screen.read_text()
    assert "import { track } from '../group/panelSlider.js';" in source
    for selector in scrolled:
        assert _touch_action(source, selector) == "pan-y", selector
    for selector in own:
        assert _touch_action(source, selector) == "none", selector
    # The level is set by the rule, never from the first touch.
    assert not re.search(r"function (down|allDown|memberDown)\([^)]*\) \{[^}]*\b(at|ratio|allMove|memberMove)\(",
                         source)


def test_the_sheet_sees_a_swipe_down_that_begins_on_a_bar():
    """The bars stopped the pointerdown, so the sheet's pull never began."""
    source = GROUP_SHEET.read_text()
    for name in ("allDown", "memberDown"):
        body = source[source.index(f"function {name}("):]
        body = body[:body.index("\n  }\n")]
        assert "stopPropagation" not in body, name
