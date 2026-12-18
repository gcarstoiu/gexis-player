"""ADR-0199 A5: Loudness's slider (ADR-0197 G10, C25) builds each let-go's
change on the value being applied, not on the core's last word.

Built on the core's, a move back to *Off* while the first move still
reopened the output was dropped (loudness ended on), and a second strength
went only in part. The rule is `screens/eq/loudness.js`, run here in node;
the slider's markup is read for its use, as there is no UI test harness.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

EQ = Path(__file__).parents[2] / "ui" / "src" / "screens" / "eq"
RULE = EQ / "loudness.js"
SLIDER = EQ / "LoudnessQuick.svelte"

#: Each case: the core's word, then let-goes at slider steps (0 Off, 13 is
#: 7 dB, 19 is 10 dB, 39 is 20 dB), with the core heard between where told.
CASES = {
    "off_again_while_the_first_reopens": [("core", False, 7), ("go", 19), ("go", 0)],
    "a_second_strength_while_the_first_applies": [("core", False, 10), ("go", 13), ("go", 19)],
    "on_again_before_off_is_heard": [("core", True, 10), ("go", 0), ("go", 19)],
    "heard_in_turn": [("core", False, 7), ("go", 19), ("go", 0), ("core", True, 10), ("show",),
                      ("core", False, 10), ("show",), ("go", 0)],
    "the_same_place_sends_nothing": [("core", True, 20), ("go", 39)],
    "an_earlier_failure_keeps_the_later_value": [("core", False, 7), ("go", 19), ("go", 0), ("fail", 1),
                                                 ("show",), ("fail", 2), ("show",)],
}

SCRIPT = """
import { loudnessSends } from %(rule)s;
const cases = %(cases)s;
const out = {};
for (const [name, steps] of Object.entries(cases)) {
  const sends = loudnessSends();
  let core = null;
  const got = [];
  for (const [what, a, b] of steps) {
    if (what === 'core') { core = { on: a, db: b }; sends.heard(core); }
    else if (what === 'go') got.push(sends.change(a, core));
    else if (what === 'fail') sends.failed(a);
    else got.push(['shows', sends.wanted]);
  }
  out[name] = got;
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def sent():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = SCRIPT % {"rule": json.dumps(RULE.as_uri()), "cases": json.dumps(CASES)}
    result = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True,
                            timeout=60, check=True)
    return json.loads(result.stdout)


def test_back_to_off_while_the_first_move_reopens_the_output_is_sent(sent):
    assert sent["off_again_while_the_first_reopens"] == [{"loudness": True, "loudness_strength": 10},
                                                         {"loudness": False}]


def test_a_second_strength_is_sent_whole(sent):
    assert sent["a_second_strength_while_the_first_applies"] == [{"loudness": True, "loudness_strength": 7},
                                                                 {"loudness_strength": 10}]


def test_on_again_before_off_is_heard_is_sent(sent):
    assert sent["on_again_before_off_is_heard"] == [{"loudness": False}, {"loudness": True}]


def test_the_slider_shows_what_was_sent_until_the_core_says_it(sent):
    assert sent["heard_in_turn"] == [{"loudness": True, "loudness_strength": 10}, {"loudness": False},
                                     ["shows", 0], ["shows", None], None]


def test_the_same_place_sends_nothing(sent):
    assert sent["the_same_place_sends_nothing"] == [None]


def test_the_slider_builds_its_changes_with_the_rule():
    source = SLIDER.read_text(encoding="utf-8")
    script = source[source.index("<script>"):source.index("</script>")]
    assert "loudnessSends" in script and "sends.change(" in script and "sends.heard(" in script
    assert "sends.failed(mine)" in script, "a failure forgets only its own send"
    assert "k === core" not in script, "never against the core's last word alone"


def test_an_earlier_send_failing_leaves_the_later_one_standing(sent):
    """Review of A5 (2026-12-17): the first let-go's request failing after a
    second was made forgot the second, and the slider snapped back."""
    assert sent["an_earlier_failure_keeps_the_later_value"] == [
        {"loudness": True, "loudness_strength": 10}, {"loudness": False}, ["shows", 0], ["shows", None]]
