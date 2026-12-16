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
