"""ADR-0199 E1: after a core restart the panel reports what it shows again.

The core forgets the panel's idle, Now playing and lyrics flags when it
restarts, and the panel said them only on a change: Plex's timed lyrics
stopped until the Lyrics tab was opened again, and the phone's toggles
showed the opposite. And the phone's asks are numbered from 1 by each core
start, so the first ask after a restart could carry the number of one the
panel had already applied, and be ignored.

`state.js` is run in node with a stand-in socket; App.svelte's effects are
read, as there is no UI test harness.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

UI = Path(__file__).parents[2] / "ui" / "src"
STATE = UI / "lib" / "state.js"
APP = UI / "App.svelte"

SCRIPT = """
class Socket {
  static CONNECTING = 0; static OPEN = 1; static CLOSED = 3;
  constructor() { this.on = {}; Socket.made.push(this); }
  addEventListener(type, f) { (this.on[type] ??= []).push(f); }
  fire(type, event = {}) { for (const f of this.on[type] ?? []) f(event); }
  close() { this.fire('close'); }
}
Socket.made = [];
globalThis.WebSocket = Socket;
globalThis.location = { protocol: 'http:', host: 'player' };
const { connect, reopened } = await import(%(state)s);
const seen = [];
reopened.subscribe((n) => seen.push(n));
connect();
Socket.made[0].fire('open');
Socket.made[0].fire('close');
await new Promise((r) => setTimeout(r, 700));
Socket.made[1].fire('open');
Socket.made[1].fire('close');
await new Promise((r) => setTimeout(r, 1200));
Socket.made[2].fire('open');
console.log(JSON.stringify({ seen, sockets: Socket.made.length }));
process.exit(0);
"""


def test_the_socket_says_each_time_it_opens_after_losing_the_core():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    if not (Path(__file__).parents[2] / "ui" / "node_modules" / "svelte").is_dir():
        # The module imports `svelte/store`: only where the UI's packages are.
        pytest.skip("the UI's packages are not installed")
    script = SCRIPT % {"state": json.dumps(STATE.as_uri())}
    result = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True,
                            timeout=60, check=True)
    got = json.loads(result.stdout)
    assert got == {"seen": [0, 1, 2], "sockets": 3}, "not on the first open; on each one after a loss"


def _effect_with(source: str, marker: str) -> str:
    at = source.index(marker)
    start = source.rindex("$effect(() => {", 0, at)
    return source[start:source.index("\n  });", at)]


@pytest.mark.parametrize("flag", ["idle", "now", "lyrics"])
def test_each_report_is_made_again_when_the_socket_opens_again(flag):
    source = APP.read_text()
    assert re.search(r"import \{[^}]*\breopened\b[^}]*\} from './lib/state\.js';", source)
    effect = _effect_with(source, f"reportShown({{ {flag}: ")
    assert "$reopened" in effect, effect


@pytest.mark.parametrize("ask", ["idle_request", "view_request"])
def test_a_phone_s_ask_is_known_by_its_number_and_its_time(ask):
    effect = _effect_with(APP.read_text(), f"$panel.{ask}")
    assert re.search(r"`\$\{ask\.seq\}@\$\{ask\.at\}`", effect), effect
    assert not re.search(r"ask\.seq === applied", effect)
