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


# --- F3: the Starting-volume guard from the first moment of a takeover -------

class _App:
    """Spotify (its level handed, its steps asked over HTTP), or with
    `app_level` a plugin that says its app's level (ADR-0193)."""

    def __init__(self, renderer_id="spotify", steps_delay=0.0, app_level=False):
        self.renderer_id = renderer_id
        self.capabilities = types.SimpleNamespace(volume_over_bluealsa=False, volume_handed=app_level,
                                                  app_level=app_level)
        self.reports_real_volume = False
        self.steps_delay = steps_delay
        self.told = []
        self.cb = None

    def on_volume_change(self, cb):
        self.cb = cb

    async def get_volume_steps(self):
        await asyncio.sleep(self.steps_delay)
        return 100

    async def set_volume(self, value):
        self.told.append(value)


def _pct(percent: float) -> int:
    return vol.renderer_value_to_hardware_raw(vol.renderer_percent_to_value(percent, 100), 100)


async def _takeover_ns(monkeypatch, app: _App, before_pct: float) -> dict:
    from gexis_core.remote_volume import RemoteVolume
    from gexis_core.start_guard import STEP_POINTS, StartGuard
    from gexis_core.start_level import AppLevels, start_value

    dac = {"raw": None}

    async def set_raw(mixer_name, value, device=vol.MIXER_DEVICE, scale=None):
        await asyncio.sleep(0.005)  # one write on the DAC2 HD's I2C (volume.py)
        dac["raw"] = value

    monkeypatch.setattr(vol, "set_raw", set_raw)
    monkeypatch.setattr(vol, "publish_attenuation", lambda raw, path=None: None)
    rid = app.renderer_id
    state = types.SimpleNamespace(volume=types.SimpleNamespace(raw=_pct(before_pct)))
    ns = dict(
        asyncio=asyncio, time=time, logger=LOG, STEP_POINTS=STEP_POINTS,
        start_guard=StartGuard(hold_s=0.4, untold_max_s=1.0), app_levels=AppLevels(), hold_closers={},
        own_volume_sent={"at": 0.0}, multiroom=None,
        supervisor=types.SimpleNamespace(active=rid, releasing_for=None), adapters={rid: app},
        volume_fixed_output=lambda: False, _number=lambda key: 60.0 if key == "start_max" else None,
        state_store=types.SimpleNamespace(state=state),
        mute=vol.Mute(lambda raw: asyncio.sleep(0), lambda: state.volume.raw),
        renderer_value_to_hardware_raw=vol.renderer_value_to_hardware_raw,
        hardware_raw_to_renderer_value=vol.hardware_raw_to_renderer_value,
        renderer_percent_to_value=vol.renderer_percent_to_value, hardware_max=vol.hardware_max,
        bluetooth_volume=None, bluealsa_volume=None, APP_LEVEL_WAIT_S=0.3, app_start_value=start_value,
        dac=dac,
    )

    def on_hw(raw):
        state.volume = types.SimpleNamespace(raw=raw)

    bridge = vol.VolumeBridge("DAC", app, get_active_renderer=lambda: rid, on_hardware_level=on_hw,
                              on_renderer_value=lambda r, v, m: ns["report_renderer_volume"](r, v, m))
    bridge._last_written = state.volume.raw
    dac["raw"] = state.volume.raw
    ns["volume_bridge"] = bridge
    remote = RemoteVolume(get_active_renderer=lambda: rid, on_change=lambda: None,
                          on_level=lambda value, steps: asyncio.ensure_future(
                              bridge.write_hardware(vol.renderer_value_to_hardware_raw(value, steps))))
    remote.register(rid, steps=100, send=app.set_volume)
    ns["remote"] = remote
    return _run(ns, "report_renderer_volume", "acquire_volume", "_hold_the_level_playing", "hand_level_to",
                "_close_hold_later", "_close_hold", "_start_at_app_level", "_hand_if_app_silent", "_app_level")


async def test_a_report_while_the_dac_comes_down_is_held_to_the_cap(monkeypatch):
    """At 90 % Spotify takes over and the DAC ramps down to 60; the phone's
    100 arriving from Spotify's servers 30 ms in was followed, cancelling the
    ramp at full scale, and the hold armed after it confirmed that level."""
    app = _App()
    ns = await _takeover_ns(monkeypatch, app, 90)
    asyncio.get_running_loop().call_later(0.03, app.cb, 100, 100)
    assert await ns["acquire_volume"]("spotify") is True
    await asyncio.sleep(0.6)
    assert ns["dac"]["raw"] == _pct(60)


async def test_a_report_while_spotify_is_asked_its_scale_is_held(monkeypatch):
    """Not lowered (40 % plays), and Spotify's first `/status` is slow: its
    report of 100 in the meantime reached the DAC."""
    app = _App(steps_delay=0.3)
    ns = await _takeover_ns(monkeypatch, app, 40)
    asyncio.get_running_loop().call_later(0.1, app.cb, 100, 100)
    assert await ns["acquire_volume"]("spotify") is True
    await asyncio.sleep(0.6)
    assert ns["dac"]["raw"] == _pct(40)
    assert app.told and app.told[-1] == vol.hardware_raw_to_renderer_value(_pct(40), 100)


async def test_a_volume_step_cut_off_by_the_supervisor_still_holds(monkeypatch):
    """The first takeover after a boot: `/status` slower than the 2 s the
    supervisor gives the volume step (`arbitration._bounded`), which was
    cancelled with no hold armed, and the next report went to the DAC."""
    app = _App(steps_delay=5.0)
    ns = await _takeover_ns(monkeypatch, app, 40)
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(ns["acquire_volume"]("spotify"), 0.1)
    app.cb(100, 100)
    await asyncio.sleep(0.05)
    assert ns["dac"]["raw"] == _pct(40)


async def test_an_app_s_level_report_during_its_start_is_held_to_the_cap(monkeypatch):
    """ADR-0193 C1: the app at 80 starts at the cap, 60; a report of 100
    while the DAC went there was followed, the hold armed only after."""
    app = _App("airplay", app_level=True)
    ns = await _takeover_ns(monkeypatch, app, 30)
    ns["app_levels"].took("airplay", time.monotonic())
    ns["report_renderer_volume"]("airplay", 80, 100)
    asyncio.get_running_loop().call_later(0.02, ns["report_renderer_volume"], "airplay", 100, 100)
    assert await ns["acquire_volume"]("airplay") is True
    await asyncio.sleep(0.3)
    assert ns["dac"]["raw"] == _pct(60)


# --- F6: two Bluetooth phones --------------------------------------------------

def test_the_bluetooth_level_is_told_which_phone_plays():
    """BluealsaVolume follows the phone that plays (test_bluealsa_volume.py);
    which one that is comes from the BlueZ player's status."""
    assert "bluetooth.on_playing(bluetooth_volume.playing)" in MAIN.read_text()
