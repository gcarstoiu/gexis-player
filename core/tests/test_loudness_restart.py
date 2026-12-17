"""ADR-0198 F24: with Hardware volume and loudness on, a restart of the core
never changes the level heard - the core's start (`__main__`'s order: the
give-back in force, the bridge, the engine, the level read) run three times
over a card that keeps its control."""
import asyncio
import types

import pytest

from gexis_core import eq_control, eq_engine, mixer_scale
from gexis_core import equaliser as eq
from gexis_core import volume as vol

DAC = mixer_scale.DAC2_HD
CARD = "sndrpihifiberry"
STORE = {"outputs": {CARD: {"loudness": True}}}
OUT = types.SimpleNamespace(control="DAC", card=CARD, scale=DAC, software=False)


class _Process:
    def __init__(self, out):
        self._out = out

    async def communicate(self):
        return self._out, b""


class _Spotify:
    renderer_id = "spotify"

    def on_volume_change(self, cb):
        pass


class _Camilla:
    async def close(self):
        pass


async def _noop(*a, **k):
    return ""


@pytest.fixture
def card(monkeypatch, tmp_path):
    values = {}

    def write(mixer, value):
        values[mixer._control] = value
        return True

    async def amixer(*args, **kwargs):
        value = values.get(args[4])
        return _Process(b"" if value is None else f"  Front Left: Playback {value} [50%]\n".encode())

    async def look(self):
        return True

    async def watch(self):
        await asyncio.sleep(3600)

    monkeypatch.setattr(vol._Mixer, "set", write)
    monkeypatch.setattr(vol.asyncio, "create_subprocess_exec", amixer)
    monkeypatch.setattr(vol, "GIVE_BACK_PAUSE_S", 0)
    monkeypatch.setattr(vol, "_ceiling_reader", lambda: None)
    monkeypatch.setattr(vol, "_fixed_output_reader", lambda: False)
    monkeypatch.setattr(vol, "HELD_PATH", tmp_path / "give-back.json")
    monkeypatch.setattr(eq_engine.EqEngine, "_watching", watch)
    monkeypatch.setattr(eq_engine.EqEngine, "_look", look)
    vol.use_scale(DAC)
    cards = tmp_path / "cards"
    cards.write_text(f" 9 [{eq_engine.outputs.LOOPBACK}  ]: Loopback\n")
    yield values, cards
    vol.set_give_back(None)
    vol._written_as.clear()
    vol._last_as = None
    vol._MIXERS.clear()


async def _start(values, cards, level_db=None) -> float:
    """One start of the core; `level_db`: set with the slider (the first
    start); returns the level heard (control less the stage's lowering)."""
    vol.set_give_back(None)
    vol._written_as.clear()
    vol._last_as = None
    vol._MIXERS.clear()
    vol.set_give_back(vol.start_give_back(eq_control.give_back_for(STORE, OUT, lift=None), "DAC", DAC))
    bridge = vol.VolumeBridge("DAC", _Spotify(), get_active_renderer=lambda: None)

    async def gives_back(headroom):
        await bridge.give_back(eq_control.give_back_for(STORE, OUT, headroom))

    engine = eq_engine.EqEngine(camilla=_Camilla(), systemctl=_noop, run=_noop, give_back=gives_back, cards=cards)
    here = eq.Equaliser.from_settings(STORE).output(CARD)
    play = eq.stage_for(here, False, loudness_ref_db=vol.percent_db(here.loudness_start))
    await engine.configure(CARD, play)
    if level_db is not None:
        await bridge.write_hardware(vol.db_to_raw(level_db))
        engine.set_level(level_db)
    else:
        engine.set_level(vol.raw_to_db(await vol.get_raw("DAC")))
    for _ in range(20):
        await asyncio.sleep(0.01)
    heard = DAC.db(values["DAC"]) - engine.headroom()
    for task in asyncio.all_tasks():
        if task is not asyncio.current_task():
            task.cancel()
    return heard


def test_a_restart_keeps_the_level_heard_with_loudness_on(card):
    values, cards = card

    async def run():
        first = await _start(values, cards, level_db=-30.0)
        again = [await _start(values, cards) for _ in range(3)]
        return first, again

    first, again = asyncio.run(run())
    assert first == pytest.approx(-30.0, abs=0.6)
    for heard in again:
        assert heard == pytest.approx(first, abs=0.6), "a restart moved the level heard"
