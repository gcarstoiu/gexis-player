# SPDX-License-Identifier: GPL-3.0-or-later
"""ADR-0201: the waveform's shapes (`lib/wave.js`, run in node), and the one
bar all four screens draw."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

UI = Path(__file__).parents[2] / "ui" / "src"
SCREENS = [UI / "screens" / p for p in ("NowPlaying.svelte", "bar/BarNowPlaying.svelte", "remote/RemoteScreen.svelte",
                                        "remote/RemoteNoScreen.svelte")]
SCRIPT = """
import { level, grown, solid, bars } from %s;
const loud = Array(400).fill(100), half = loud.map((v, i) => (i < 200 ? 100 : 20));
const base = { width: 700, height: 50, plain: 12, bar: 4, gap: 3 };
const out = { level: [level(half, 0), level(half, 1)], grown: [grown(0, 0), grown(1, 0), grown(0, 1), grown(1, 1), grown(0, 0.3) > grown(1, 0.3)] };
for (const [name, draw] of [['solid', solid], ['bars', bars]])
  out[name] = [[null, loud, 0], [null, loud, 1], [loud, half, 1], [loud, null, 1], [null, half, 0.4]].map(([from, to, t]) => draw({ ...base, from, to, t }));
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def drawn():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = SCRIPT % json.dumps((UI / "lib" / "wave.js").as_uri())
    done = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=60, check=True)
    return json.loads(done.stdout)


def heights(path):
    """The solid shape's height at each place along it."""
    points = [tuple(map(float, p.split())) for p in path[1:-1].split("L")]
    half = len(points) // 2
    return [round(down[1] - up[1], 1) for up, down in zip(points[:half], reversed(points[half:]))]


def test_the_sweep_starts_at_the_left_and_ends_whole(drawn):
    assert drawn["grown"] == [0, 0, 1, 1, True]
    assert drawn["level"] == [1, 0.2]


def test_the_solid_shape_grows_from_the_plain_bar_and_back(drawn):
    plain, loud, second, back, _ = map(heights, drawn["solid"])
    assert plain[len(plain) // 2] == 12 and max(plain) == 12
    assert set(loud) == {50}
    assert second[10] == 50 and second[-10] == 10
    assert back == plain


def test_the_bars_touch_while_plain_and_stand_apart_after(drawn):
    def edges(path):
        """Each bar's left and right side."""
        found = re.findall(r"M([\d.]+) [\d.]+a([\d.]+) [\d.]+ 0 0 1 [\d.]+ -[\d.]+h([\d.]+)", path)
        return [(float(x), float(x) + 2 * float(a) + float(h)) for x, a, h in found]
    plain, loud = edges(drawn["bars"][0]), edges(drawn["bars"][1])
    assert len(plain) == len(loud) == 100
    assert max(abs(b[0] - a[1]) for a, b in zip(plain, plain[1:])) < 0.03
    assert min(b[0] - a[1] for a, b in zip(loud, loud[1:])) > 2.9


def test_no_shape_has_a_broken_number(drawn):
    assert not re.search("NaN|undefined|Infinity|--", "".join(drawn["solid"] + drawn["bars"]))


@pytest.mark.parametrize("path", SCREENS, ids=lambda p: p.name)
def test_every_screen_draws_the_shared_bar_and_seeks_on_it(path):
    text = path.read_text()
    assert "<WaveBar values={$waveform} look={$waveLook}" in text
    assert 'role="slider"' in text and "seekBar(head" in text
