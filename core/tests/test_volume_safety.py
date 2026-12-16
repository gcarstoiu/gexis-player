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

from gexis_core import mixer_scale
from gexis_core import volume as vol

MAIN = Path(__file__).resolve().parents[1] / "src" / "gexis_core" / "__main__.py"
LOG = logging.getLogger("test")
#: The Pi's headphone jack's own control, -102.39 to +4 dB.
JACK = mixer_scale.Scale(raw_min=-10239, raw_max=400, db_min=-102.39, db_step=0.01)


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


# --- F1: Fixed belongs to the output it was chosen for -----------------------

def _hat():
    from gexis_core import mixer_scale, outputs
    return outputs.Output(card="sndrpihifiberry", label="HiFiBerry DAC2 HD", control="DAC",
                          scale=mixer_scale.DAC2_HD)


def _jack():
    from gexis_core import outputs
    return outputs.Output(card="Headphones", label="Headphones (3.5 mm)", control="PCM", scale=JACK)


def test_an_output_standing_in_for_a_missing_one_says_so():
    """A USB DAC or optical adapter off, unplugged or not found yet at boot:
    `resolve` falls back to the first output with a control, and nothing
    said it stood in, so Fixed carried over to it (the HDMI stand-in alone
    was exempt, ADR-0141 D5)."""
    from gexis_core import outputs

    here = [_jack(), _hat()]
    assert outputs.in_force("SMSL USB DAC", here) == (here[0], True)
    assert outputs.in_force("HiFiBerry DAC2 HD", here) == (here[1], False)
    assert outputs.in_force(None, here)[1] is False, "nothing stored is nothing missing"


def _settings_ns(monkeypatch, stored: str, mode: str = "Fixed") -> dict:
    from gexis_core import outputs

    monkeypatch.setattr(outputs, "discover", lambda chosen_board=None: [_jack(), _hat()])
    monkeypatch.setattr(outputs, "configured", lambda path=None: None)
    rows = {"output_device": stored, "output_mode": mode}
    return dict(outputs=outputs, VOLUME_KEY="output_mode", FIXED="Fixed",
                settings=types.SimpleNamespace(value=rows.get),
                settings_store=types.SimpleNamespace(get=rows.get))


def test_fixed_is_not_wanted_on_an_output_standing_in(monkeypatch):
    ns = _run(_settings_ns(monkeypatch, "SMSL USB DAC"), "_fixed_wanted")
    assert ns["_fixed_wanted"]() is False
    ns = _run(_settings_ns(monkeypatch, "HiFiBerry DAC2 HD"), "_fixed_wanted")
    assert ns["_fixed_wanted"]() is True


def test_the_output_row_says_which_output_stands_in(monkeypatch):
    ns = _run(_settings_ns(monkeypatch, "SMSL USB DAC"), "_standin_note")
    note = ns["_standin_note"]()
    assert note is not None and "SMSL USB DAC" in note and "Headphones (3.5 mm)" in note
    assert "not Fixed" in note
    ns = _run(_settings_ns(monkeypatch, "HiFiBerry DAC2 HD"), "_standin_note")
    assert ns["_standin_note"]() is None


def _main_if(test_source: str) -> str:
    tree = ast.parse(MAIN.read_text())
    [main] = [n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "main"]
    [node] = [n for n in main.body if isinstance(n, ast.If) and ast.unparse(n.test) == test_source]
    return ast.unparse(node)


@pytest.mark.parametrize("mode, written", [("Fixed", True), ("Hardware", False)])
async def test_a_start_on_an_output_standing_in_for_a_fixed_one_is_at_the_starting_volume(
        monkeypatch, mode, written):
    """At a start with the DAC not there, the output standing in held
    whatever its control had - full scale, after Fixed on it before."""
    from gexis_core.softvol_boot import volume_mode

    monkeypatch.setattr(vol, "_scale", JACK)
    writes = []

    async def write_hardware(raw):
        writes.append(raw)

    ns = dict(asyncio=asyncio, fixed_wanted={"value": False}, standing_in=True, card_output=_jack(),
              volume_mode=volume_mode, VOLUME_KEY="output_mode", FIXED="Fixed",
              settings_store=types.SimpleNamespace(get={"output_mode": mode}.get),
              level_after_fixed=vol.level_after_fixed, _number=lambda key: 60.0,
              volume_bridge=types.SimpleNamespace(write_hardware=write_hardware),
              _apply_output_mode=lambda: pytest.fail("not Fixed"))
    exec(_main_if("fixed_wanted['value']"), ns)
    await _settled()
    assert writes == ([vol.level_after_fixed(None, 60.0)] if written else [])


def test_an_output_found_after_the_start_is_switched_to():
    """A DAC enumerating after the core started but before the watcher's
    first look was taken as in force already, and the player stayed on the
    output standing in."""
    source = MAIN.read_text()
    seen = source.index("output_seen['value'] = (settings.value('output_device'),"
                        .replace("'", '"'))
    assert seen < source.index("_watch_standin(),")


# --- F2, F4: a change of output that ends Fixed --------------------------------

def _closures_here(*names: str) -> str:
    """As `_closures`, leaving out names `main()` does not define."""
    tree = ast.parse(MAIN.read_text())
    [main] = [n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "main"]
    found = {}
    for node in ast.walk(main):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            found.setdefault(node.name, ast.unparse(node))
    return "\n\n".join(found[n] for n in names if n in found)


def _hdmi():
    from gexis_core import outputs
    return outputs.Output(card="vc4hdmi1", label="HDMI 2", control=None)


def _usb_dac(control="PCM"):
    from gexis_core import outputs
    return outputs.Output(card="AUDIO", label="SMSL USB DAC", control=control, scale=mixer_scale.DAC2_HD)


async def _switch(monkeypatch, *, was, now, standing, fixed_before, stored="Fixed", active=None,
                  transport=None, app_value=None, mirror=False, before_fixed_pct=None, available=None):
    """`_switch_output` from `was` to `now` - as the stand-in watcher or the
    Output row runs it - with Fixed in force before or not."""
    from gexis_core import outputs as real_outputs
    from gexis_core.adapters.spotify import SpotifyAdapter
    from gexis_core.model import TrackMetadata
    from gexis_core.multiroom import mirror_of
    from gexis_core.remote_volume import RemoteVolume
    from gexis_core.state import StateStore

    events = []

    async def set_raw(control, value, device=vol.MIXER_DEVICE, scale=None):
        events.append(("raw", control, value))

    monkeypatch.setattr(vol, "set_raw", set_raw)
    monkeypatch.setattr(vol, "publish_attenuation", lambda raw, path=None: None)
    monkeypatch.setattr(vol, "_scale", was.scale or mixer_scale.DAC2_HD)
    fixed_now = {"value": fixed_before}
    monkeypatch.setattr(vol, "_fixed_output_reader", lambda: fixed_now["value"])

    store = StateStore({"spotify": SpotifyAdapter.capabilities})
    store.set_fixed_output(fixed_before)
    if active:
        store.set_active(active)
        store.set_metadata(active, TrackMetadata(title="t", transport=transport, source_type=active))
    if mirror:
        store.set_mirror(mirror_of({"active": "spotify", "capabilities": {"spotify": {}},
                                    "controls": {"available": []},
                                    "metadata": {"title": "T", "transport": "playing"},
                                    "sources": [{"id": "spotify", "label": "Spotify"}]},
                                   "http://leader.invalid:8090/"))

    class Supervisor:
        releasing_for = None

        def __init__(self):
            self.active = active

        async def stop_active(self):
            holder, self.active = self.active, None
            store.set_active(None)
            events.append(("stop", holder))
            return holder

    supervisor = Supervisor()

    async def run(*args, **kwargs):
        events.append(("systemctl",) + args)
        return types.SimpleNamespace(wait=lambda: asyncio.sleep(0))

    async def forget_mixers():
        events.append(("forget",))

    async def noop(*args, **kwargs):
        return None

    rows = {"output_device": "chosen", "output_mode": stored, "start_max": 60}
    in_force = lambda chosen: (now, standing)  # noqa: E731
    if available is not None:
        # The real lookup, over these outputs, for the stored choice.
        monkeypatch.setattr(real_outputs, "discover", lambda chosen_board=None: available)
        monkeypatch.setattr(real_outputs, "configured", lambda path=None: None)
        rows["output_device"] = "SMSL USB DAC"
        in_force = real_outputs.in_force
    fake_outputs = types.SimpleNamespace(
        in_force=in_force, eq_in_path=lambda card: False, needs_plug=lambda card: True,
        write=lambda chosen, tuning=None, fixed=False: events.append(("conf", chosen.card, fixed)),
        SOFTVOL_CONTROL=real_outputs.SOFTVOL_CONTROL, with_software_volume=real_outputs.with_software_volume)
    ns = dict(
        asyncio=types.SimpleNamespace(sleep=lambda s: asyncio.sleep(0), ensure_future=asyncio.ensure_future,
                                      create_subprocess_exec=run),
        logger=LOG, settings=types.SimpleNamespace(value=rows.get, restrict=lambda *a, **k: None),
        settings_store=types.SimpleNamespace(get=rows.get, set=rows.__setitem__),
        _number=lambda key: None if rows.get(key) is None else float(rows[key]),
        outputs=fake_outputs, VOLUME_KEY="output_mode", SOFTWARE="Software", FIXED="Fixed",
        output_seen={"value": None}, software_on={"value": False}, fixed_wanted={"value": fixed_before},
        fixed_now=fixed_now, fixed_muted={"value": False},
        before_fixed={"raw": None if before_fixed_pct is None else _pct(before_fixed_pct)},
        alsa=types.SimpleNamespace(set_card=lambda card: None), config=types.SimpleNamespace(mixer_name="DAC"),
        meters_chain={"ok": True}, _publish_meters=lambda: None, multiroom=None, RENDERER_UNITS=(),
        _plugin_renderer_units=lambda: [], _tuning=lambda: None, forget_mixers=forget_mixers,
        _equaliser_follows=noop, _start_software_volume=noop, get_raw=noop, set_raw=set_raw,
        _hold_the_level_playing=lambda *a, **k: None, RESTART_HOLD_S=30.0, _restart_renderers=noop,
        plugin_server=None, _restrict_output_mode=lambda output: None, publish_attenuation=lambda raw: None,
        use_scale=vol.use_scale, current_scale=vol.current_scale, carry_raw=vol.carry_raw,
        hardware_max=vol.hardware_max, level_after_fixed=vol.level_after_fixed,
        renderer_value_to_hardware_raw=vol.renderer_value_to_hardware_raw,
        slider_percent_to_raw=vol.slider_percent_to_raw, volume_fixed_output=vol.fixed_output,
        state_store=store, supervisor=supervisor, events=events,
        # Phase 42's loudness follows the published level (ADR-0197 G5).
        loudness_follows={"set": None},
    )

    class _NoAdapter:
        renderer_id = "spotify"

        def on_volume_change(self, callback):
            pass

    bridge = vol.VolumeBridge(was.control or "DAC", _NoAdapter(), get_active_renderer=lambda: supervisor.active,
                              on_hardware_level=lambda raw: ns["publish_volume"](raw))
    ns["volume_bridge"] = bridge
    ns["mute"] = vol.Mute(bridge.write_hardware, lambda: store.state.volume.raw if store.state.volume else None)
    remote = RemoteVolume(get_active_renderer=lambda: supervisor.active, on_change=lambda: ns["publish_volume"]())
    remote.register("spotify", steps=100, send=None)
    ns["remote"] = remote
    exec(_closures_here("_switch_output", "_choose_output_mode", "_apply_output_mode", "_fixed_wanted",
                        "_reapply_level", "_carry_levels", "publish_volume", "_publish_cut",
                        "publish_fixed_mute", "_fixed_mute_offered", "_with_software"), ns)
    if app_value is not None:
        remote.report("spotify", app_value)
    await ns["_switch_output"]()
    await asyncio.sleep(0.05)
    return ns


def _written(ns, control):
    return [e[2] for e in ns["events"] if e[0] == "raw" and e[1] == control]


async def test_a_dac_gone_on_fixed_leaves_the_output_standing_in_at_the_starting_volume(monkeypatch):
    """H1 of the full check: the USB DAC on Fixed switched off, the jack
    stood in and was written its full scale."""
    ns = await _switch(monkeypatch, was=_usb_dac("Digital"), now=None, standing=None, fixed_before=True,
                       available=[_jack(), _hat()])
    assert ns["fixed_now"]["value"] is False and ns["state_store"].state.fixed_output is False
    jack = _written(ns, "PCM")
    assert jack and jack[-1] == vol.level_after_fixed(None, 60.0)
    assert vol.hardware_max() not in jack


async def test_a_group_member_s_change_of_output_ends_fixed_while_the_group_plays(monkeypatch):
    """H2: on a member the state is the leader's mirrored "playing", so the
    mode change waited for a stop that never came, and the new card was
    written its full scale, with Fixed left on."""
    ns = await _switch(monkeypatch, was=_hdmi(), now=_jack(), standing=True, fixed_before=True, mirror=True)
    assert ns["state_store"].state.metadata.transport == "playing", "the group plays on"
    assert ns["fixed_now"]["value"] is False and ns["state_store"].state.fixed_output is False
    jack = _written(ns, "PCM")
    assert jack and jack[-1] == vol.level_after_fixed(None, 60.0)
    assert vol.hardware_max() not in jack


async def test_the_jack_standing_in_never_takes_a_paused_app_s_level(monkeypatch):
    """M2 (F4): HDMI on Fixed with Spotify's slider at 100 and Spotify
    paused; the receiver went off and the jack was given the app's 100."""
    ns = await _switch(monkeypatch, was=_hdmi(), now=_jack(), standing=True, fixed_before=True,
                       active="spotify", transport="paused", app_value=100)
    jack = _written(ns, "PCM")
    assert jack and jack[-1] == vol.level_after_fixed(None, 60.0)
    assert max(jack) <= vol.level_after_fixed(None, 60.0)


@pytest.mark.parametrize("before_pct", [90, 30])
async def test_the_output_standing_in_is_no_louder_than_the_starting_volume(monkeypatch, before_pct):
    """The level before Fixed, carried to the new output, is where it
    starts - no louder than the Starting volume (ADR-0198 F1, F2, F4)."""
    ns = await _switch(monkeypatch, was=_usb_dac("Digital"), now=_jack(), standing=True, fixed_before=True,
                       before_fixed_pct=before_pct)
    start = vol.level_after_fixed(None, 60.0)
    jack = _written(ns, "PCM")
    assert jack[-1] <= start
    if before_pct > 60:
        assert jack[-1] == start


async def test_fixed_reaches_full_scale_only_once_the_new_card_is_in_place(monkeypatch):
    """The DAC back after the jack stood in for it: Fixed applied at once,
    before the renderers stopped and the chain was rewritten, wrote full
    scale through `output` - still the jack, with a control of the same name."""
    ns = await _switch(monkeypatch, was=_jack(), now=_usb_dac("PCM"), standing=False, fixed_before=False)
    events = ns["events"]
    full = next(i for i, e in enumerate(events) if e[0] == "raw" and e[2] == vol.hardware_max())
    assert full > max(i for i, e in enumerate(events) if e[0] in ("conf", "forget"))
    assert ns["fixed_now"]["value"] is True and ("conf", "AUDIO", True) in events
