"""ADR-0199 E4: a D-pad press that hangs gives up after a moment; later
presses do not wait for it or replay in a burst.

The phone's remote sends its D-pad presses one at a time, in order. One that
never answered (a connection dead after a Wi-Fi hiccup) held every later
press until it failed, then they all went at once - the OKs among them
pressing whatever the ring had reached. `key` is run in node against a
stand-in `fetch`, its clock sped up twenty times.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

COMMANDS = Path(__file__).parents[2] / "ui" / "src" / "screens" / "remote" / "commands.js"

SCRIPT = """
const SPEED = 20;
const realTimeout = setTimeout;
globalThis.setTimeout = (f, ms = 0, ...rest) => realTimeout(f, ms / SPEED, ...rest);
const started = performance.now();
const now = () => (performance.now() - started) * SPEED;
const wait = (ms) => new Promise((r) => realTimeout(r, ms / SPEED));
const plans = %(plans)s;
const { key } = await import(%(commands)s);
const out = {};
for (const [name, plan] of Object.entries(plans)) {
  const sent = [];
  // Each press's answer: after `ms`, or never (a hung connection that fails
  // only after `fails` ms), unless the request is given up.
  globalThis.fetch = (url, init) => {
    const pressed = JSON.parse(init.body).key;
    const { ms, fails } = plan.answers[pressed];
    sent.push([pressed, Math.round(now() - t0)]);
    return new Promise((resolve, reject) => {
      const answer = () => resolve({ ok: true, json: async () => ({ key: pressed }) });
      const timer = ms == null ? setTimeout(() => reject(new TypeError('network')), fails) : setTimeout(answer, ms);
      init.signal?.addEventListener('abort', () => { clearTimeout(timer); reject(new DOMException('', 'AbortError')); });
    });
  };
  const t0 = now();
  for (const [at, name] of plan.presses) {
    await wait(at - (now() - t0));
    key(name);
  }
  await wait(plan.until - (now() - t0));
  out[name] = sent;
}
console.log(JSON.stringify(out));
"""

PLANS = {
    # The first press hangs; two are made while it does, one after.
    "hung": {"presses": [[0, "up"], [500, "down"], [1000, "ok"], [4500, "left"]],
             "answers": {"up": {"fails": 20000}, "down": {"ms": 30}, "ok": {"ms": 30}, "left": {"ms": 30}},
             "until": 25000},
    # A swipe of three steps, answered as a player does.
    "swipe": {"presses": [[0, "down"], [10, "down"], [20, "down"]],
              "answers": {"down": {"ms": 40}}, "until": 1000},
    # A slow press that does answer (the screen waking): the ones made
    # meanwhile follow it, in order.
    "slow": {"presses": [[0, "ok"], [300, "down"], [600, "right"]],
             "answers": {"ok": {"ms": 1800}, "down": {"ms": 30}, "right": {"ms": 30}}, "until": 4000},
}


@pytest.fixture(scope="module")
def sent():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    if not (Path(__file__).parents[2] / "ui" / "node_modules" / "svelte").is_dir():
        # The module imports `svelte/store`: only where the UI's packages are.
        pytest.skip("the UI's packages are not installed")
    script = SCRIPT % {"commands": json.dumps(COMMANDS.as_uri()), "plans": json.dumps(PLANS)}
    result = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True,
                            timeout=60, check=True)
    return json.loads(result.stdout)


def test_a_press_that_hangs_holds_no_later_one_and_none_replays(sent):
    keys = [k for k, _ in sent["hung"]]
    assert keys == ["up", "left"], sent["hung"]
    left_at = dict(sent["hung"])["left"]
    assert 4300 <= left_at < 5500, "sent as it is pressed, not when the hung one fails"


def test_presses_still_go_one_at_a_time_in_order(sent):
    assert [k for k, _ in sent["swipe"]] == ["down"] * 3
    times = [t for _, t in sent["swipe"]]
    assert times == sorted(times) and times[2] - times[0] >= 60, "each after the one before answered"
    assert [k for k, _ in sent["slow"]] == ["ok", "down", "right"]
    assert dict(sent["slow"])["down"] >= 1800
