"""ADR-0198 F1-F8: the volume fixes from the full check of 2026-12-15.

`main()`'s closures are run here, taken from its source as
`test_main_wiring.py` takes them, over the real volume module, StateStore,
RemoteVolume, Mute and StartGuard; only the sound card, systemd and the
renderers are fakes.
"""
from __future__ import annotations

import ast
import asyncio
import logging
import time
import types
from pathlib import Path

import pytest

from gexis_core import volume as vol

MAIN = Path(__file__).resolve().parents[1] / "src" / "gexis_core" / "__main__.py"
LOG = logging.getLogger("test")


def _closures(*names: str) -> str:
    tree = ast.parse(MAIN.read_text())
    [main] = [n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "main"]
    found = {}
    for node in ast.walk(main):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            found.setdefault(node.name, ast.unparse(node))
    missing = set(names) - set(found)
    assert not missing, missing
    return "\n\n".join(found[n] for n in names)


def _run(ns: dict, *names: str) -> dict:
    exec(_closures(*names), ns)
    return ns


# --- F8: a mute from a Lyrion app or Home Assistant -------------------------

def _mute_ns(active: str | None) -> tuple[dict, list]:
    told = []

    async def set_mute(muted):
        told.append(muted)
        return True

    ns = dict(asyncio=asyncio, logger=LOG, set_mute=set_mute,
              supervisor=types.SimpleNamespace(active=active))
    return _run(ns, "_renderer_muted"), told


async def test_lyrion_s_mute_mutes_the_output_while_it_plays():
    ns, told = _mute_ns("lms")
    ns["_renderer_muted"]("lms", True)
    ns["_renderer_muted"]("lms", False)
    await asyncio.sleep(0)
    assert told == [True, False]


async def test_lyrion_s_mute_leaves_another_source_alone():
    ns, told = _mute_ns("spotify")
    ns["_renderer_muted"]("lms", True)
    await asyncio.sleep(0)
    assert told == []


def test_every_renderer_that_reports_its_mute_is_heard():
    source = MAIN.read_text()
    assert 'if hasattr(adapter, "on_mute_change"):' in source
    assert "_renderer_muted(rid, muted)" in source


async def test_a_lyrion_player_muted_in_its_app_takes_the_device_muted():
    """Muted in Lyrion while another source played, then played: its level is
    no level to play (`get_volume` says None), and the output starts muted."""
    told = []

    async def set_mute(muted):
        told.append(muted)
        return True

    class Lms:
        capabilities = types.SimpleNamespace(volume_over_bluealsa=False)
        app_muted = True

        async def get_volume(self):
            return None

    ns = dict(asyncio=asyncio, logger=LOG, set_mute=set_mute, adapters={"lms": Lms()},
              report_renderer_volume=lambda *a: pytest.fail("no level while muted"))
    _run(ns, "acquire_volume")
    assert await ns["acquire_volume"]("lms") is True
    assert told == [True]


# --- F5: Maximum volume or the Volume curve changed while muted --------------

class _Bridge:
    """The level control as `VolumeBridge.write_hardware` reports a write:
    the level is published - which is where Mute sees it - then written."""

    def __init__(self, ns: dict) -> None:
        self.ns, self.written = ns, []

    async def write_hardware(self, raw: int) -> None:
        self.ns["mute"].observe(raw)
        self.written.append(raw)


async def _reapply_ns(active: str | None, app_value: int | None) -> dict:
    from gexis_core.remote_volume import RemoteVolume

    ns = dict(asyncio=asyncio, renderer_value_to_hardware_raw=vol.renderer_value_to_hardware_raw,
              slider_percent_to_raw=vol.slider_percent_to_raw)
    ns["volume_bridge"] = _Bridge(ns)
    remote = RemoteVolume(get_active_renderer=lambda: active, on_change=lambda: None)
    remote.register("spotify", steps=100, send=None)
    if app_value is not None:
        remote.report("spotify", app_value)
    ns["remote"] = remote
    playing = vol.renderer_value_to_hardware_raw(40, 100)
    ns["state_store"] = types.SimpleNamespace(state=types.SimpleNamespace(
        volume=types.SimpleNamespace(raw=vol.hardware_silence(), percent=0, muted=True)))

    async def write(raw):
        pass

    mute = vol.Mute(write, lambda: playing)
    ns["mute"] = mute
    await mute.set(True)
    return _run(ns, "_reapply_level")


async def _settled():
    for _ in range(3):
        await asyncio.sleep(0)


@pytest.mark.parametrize("active", ["spotify", None])
async def test_a_new_ceiling_or_curve_keeps_the_mute(active):
    """Saving Maximum volume or the curve while muted re-derived the level
    from the app's value and wrote it, and the write ended the mute: the
    music came back with nobody touching the volume (ADR-0034: mute ends on
    a change of level only)."""
    ns = await _reapply_ns(active, 40 if active else None)
    ns["_reapply_level"]()
    await _settled()
    assert ns["mute"].muted is True
    assert ns["volume_bridge"].written == [], "silence stays on the output"


async def test_unmuting_after_a_new_ceiling_gives_the_level_it_now_means(monkeypatch):
    ns = await _reapply_ns("spotify", 80)
    monkeypatch.setattr(vol, "_ceiling_reader", lambda: 50.0)
    ns["_reapply_level"]()
    await _settled()
    assert ns["mute"].audible_raw(None) == vol.renderer_value_to_hardware_raw(80, 100)
