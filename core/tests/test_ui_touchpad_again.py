"""ADR-0199 E3: a reconnecting phone is told when the panel's pointer, or
its D-pad ring, is over a text field.

The panel said `over` and `ring` only when they changed, so a phone that
opened the socket again had forgotten them and its keyboard did not open.
Now the panel says both again when the core says a phone came (`joined`,
test_touchpad.py) and when its own socket opens (a core that restarted).
`openTouchpad` is run in node with a stand-in socket; the pointer's markup
is read, as there is no UI test harness.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

UI = Path(__file__).parents[2] / "ui" / "src" / "lib"
TOUCHPAD = UI / "touchpad.js"
POINTER = UI / "PanelPointer.svelte"

SCRIPT = """
globalThis.location = { protocol: 'http:', host: 'player', hash: '' };
globalThis.document = { visibilityState: 'visible', addEventListener() {}, removeEventListener() {} };
globalThis.window = { addEventListener() {}, removeEventListener() {} };
globalThis.addEventListener = () => {};
class Socket {
  static CONNECTING = 0; static OPEN = 1; static CLOSED = 3;
  constructor() { this.readyState = 0; this.on = {}; this.sent = []; Socket.made.push(this); }
  addEventListener(type, f) { (this.on[type] ??= []).push(f); }
  fire(type, event = {}) { for (const f of this.on[type] ?? []) f(event); }
  open() { this.readyState = 1; this.fire('open'); }
  send(data) { this.sent.push(JSON.parse(data)); }
  close() { this.readyState = 3; this.fire('close'); }
}
Socket.made = [];
globalThis.WebSocket = Socket;
const { openTouchpad } = await import(%(touchpad)s);
const heard = [];
let opens = 0;
const pad = openTouchpad((m) => heard.push(m), () => { opens += 1; pad.send({ t: 'over', field: true }); });
Socket.made[0].open();
Socket.made[0].fire('message', { data: JSON.stringify({ t: 'joined', phones: 1 }) });
Socket.made[0].close();
await new Promise((r) => setTimeout(r, 700));
Socket.made[1].open();
pad.close();
console.log(JSON.stringify({ opens, heard, sent: Socket.made.map((s) => s.sent) }));
"""


def test_the_socket_says_each_time_it_opens():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = SCRIPT % {"touchpad": json.dumps(TOUCHPAD.as_uri())}
    result = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True,
                            timeout=60, check=True)
    got = json.loads(result.stdout)
    assert got["opens"] == 2, "the first open and the one after the core came back"
    assert got["heard"] == [{"t": "joined", "phones": 1}]
    assert got["sent"] == [[{"t": "over", "field": True}], [{"t": "over", "field": True}]]


def _function(source: str, name: str) -> str:
    body = source[source.index(f"function {name}("):]
    return body[:body.index("\n  }\n")]


def test_the_pointer_says_its_field_and_its_ring_again():
    source = POINTER.read_text()
    again = _function(source, "sayAgain")
    assert "pad?.send({ t: 'over', field: over })" in again
    assert "pad?.send({ t: 'ring', field: ringOn })" in again
    # When its own socket opens, and when a phone comes.
    assert "openTouchpad(receive, sayAgain)" in source
    assert re.search(r"case 'joined':\s*sayAgain\(\);\s*break;", _function(source, "receive"))
    # The ring is followed whether or not the touchpad is on, so what is
    # said again is where it is now.
    followed = re.search(r"\$effect\(\(\) => \{\n(.*?)\n  \}\);", source[source.index("let ringOn"):], re.S)
    assert followed and "if (!on)" not in followed.group(1)
    assert "const ringed = (event) => (ringOn = !!event.detail?.field);" in followed.group(1)
    assert "addEventListener('dpadring', ringed);" in followed.group(1)
