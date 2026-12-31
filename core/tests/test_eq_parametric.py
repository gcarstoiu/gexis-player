"""Phase 42 (ADR-0197): free bands, each side on its own, balance, loudness,
crossfeed and headphone profiles - the model, the headroom, CamillaDSP's
configuration, the engine's live changes and the controller."""
import asyncio
import json
import math
from dataclasses import replace

import pytest

from gexis_core import eq_engine, headphones, volume
from gexis_core import equaliser as eq
from gexis_core.equaliser import Equaliser, EqualiserError

from test_eq_control import Rig as ControlRig
from test_eq_engine import Rig as EngineRig, contents

PEAK = {"type": "peak", "freq": 1000, "gain": 3, "q": 1.4}


# ---- the model ------------------------------------------------------------------


def test_a_band_is_kept_within_its_limits_and_rounded():
    b = eq.band_from({"type": "low_shelf", "freq": 105.04, "gain": -6.66, "q": 0.704})
    assert b == eq.Band("low_shelf", 105.0, -6.7, 0.7)
    for bad in ({"type": "notch", "freq": 100}, {"freq": 9}, {"freq": 20001}, {"freq": 100, "gain": 20.5},
                {"freq": 100, "q": 0.05}, {"freq": 100, "q": 21}, {"freq": True}, "x"):
        with pytest.raises(EqualiserError):
            eq.band_from(bad)
    with pytest.raises(EqualiserError):
        eq.bands_from([PEAK] * 13)
    assert len(eq.bands_from([PEAK] * 12)) == eq.P_MAX == 12


def test_both_sides_or_each_on_its_own():
    left, right = eq.pbands_from({"both": [PEAK]})
    assert left == right == (eq.Band("peak", 1000.0, 3.0, 1.4),)
    left, right = eq.pbands_from({"left": [PEAK], "right": []})
    assert len(left) == 1 and right == ()
    with pytest.raises(EqualiserError):
        eq.pbands_from({"left": [PEAK]})


def test_make_parametric_keeps_the_sound():
    """G3: *Make parametric* turns the setting in use into free bands that
    sound the same - Custom, from it."""
    e = Equaliser().set_on("dac", True).choose("dac", "rock").make_parametric("dac")
    here = e.output("dac")
    assert here.sel == "custom" and here.source == "rock" and here.kind == eq.PARAMETRIC
    assert len(here.pbands[0]) == 8, "Rock's 250 Hz and 2 kHz bands are at 0 dB and need no filter"
    ten, free = eq.stage_for(e.set_gains("dac", eq.PRESET["rock"].gains).output("dac")), eq.stage_for(here)
    for fs in (44100, 96000):
        for f in (40, 200, 1000, 5000, 15000):
            want = eq.response_db(eq.PRESET["rock"].gains, f, fs)
            got = sum(eq.filter_db(*slot, f, fs) for slot in free.slots[0])
            assert got == pytest.approx(want, abs=0.02)
    assert eq.stage_headroom_db(free) == eq.stage_headroom_db(ten) == eq.headroom_db(eq.PRESET["rock"].gains)


def test_free_bands_moved_are_custom_and_saved_as_one_of_the_owners():
    e = Equaliser().set_on("dac", True).set_pbands("dac", {"left": [PEAK], "right": [{**PEAK, "gain": -2}]})
    assert e.output("dac").sel == "custom"
    e, own = e.save_as("dac", "Desk")
    assert own.kind == eq.PARAMETRIC and own.pbands == e.output("dac").pbands
    assert e.output("dac").sel == own.key
    moved = e.set_pbands("dac", {"both": [PEAK]})
    assert moved.output("dac").sel == "custom" and moved.output("dac").source == own.key
    back = moved.set_pbands("dac", {"left": [PEAK], "right": [{**PEAK, "gain": -2}]})
    assert back.output("dac").sel == own.key, "back to its own bands, that setting again (C12)"
    assert e.choose("dac", "jazz").output("dac").pbands is None, "a preset is ten bands"
    assert e.choose("dac", "jazz").choose("dac", own.key).output("dac").pbands == own.pbands
    gone = e.delete(own.key).output("dac")
    assert gone.sel == "flat" and gone.pbands is None


def test_ten_bands_set_by_hand_leave_free_bands():
    e = Equaliser().set_on("dac", True).set_pbands("dac", {"both": [PEAK]})
    e = e.set_band("dac", 3, 2)
    assert e.output("dac").kind == eq.TEN and e.output("dac").gains[3] == 2


def test_a_headphone_profile_is_one_of_the_owners_marked_and_in_use():
    e, own = Equaliser().add_profile("jack", "Orla One", {"both": [PEAK]}, "AutoEQ · Measured by a lab")
    assert own.origin == "headphones" and own.kind == eq.PARAMETRIC and own.credit.startswith("AutoEQ")
    assert e.output("jack").sel == own.key and e.output("jack").pbands == own.pbands
    e, again = e.add_profile("jack", "Orla One", {"both": [PEAK]})
    assert again.name == "Orla One 2", "names stay unique"
    for _ in range(eq.OWN_MAX - 2):
        e, _own = e.add_profile("jack", "Orla One", {"both": [PEAK]})
    with pytest.raises(EqualiserError):
        e.add_profile("jack", "Orla One", {"both": [PEAK]})


def test_balance_loudness_and_crossfeed_are_kept_for_each_output():
    e = Equaliser().set_balance("dac", 2.24).set_loudness("dac", True).set_crossfeed("jack", "Medium")
    assert e.output("dac").balance == 2.0, "0.5 dB steps"
    assert eq.balance_cuts(2.0) == (2.0, 0.0) and eq.balance_cuts(-3.5) == (0.0, 3.5)
    assert e.output("jack").crossfeed == "medium" and e.output("jack").balance == 0
    for bad in (12.5, -13, "left", True):
        with pytest.raises(EqualiserError):
            e.set_balance("dac", bad)
    with pytest.raises(EqualiserError):
        e.set_crossfeed("dac", "max")
    with pytest.raises(EqualiserError):
        e.set_loudness("dac", "yes")
    back = Equaliser.from_settings(json.loads(json.dumps(e.to_settings())))
    assert back == e


def test_where_loudness_starts_and_its_strength_are_kept_for_each_output():
    """ADR-0197 G8: a per cent of the volume, and the bass at its fullest in
    0.5 dB steps; the defaults are not stored."""
    e = Equaliser().set_loudness_start("dac", 72.4).set_loudness_strength("dac", 9.3)
    assert e.output("dac").loudness_start == 72 and e.output("dac").loudness_strength == 9.5
    assert e.output("jack").loudness_start == eq.LOUDNESS_START_DEFAULT == 65
    assert e.output("jack").loudness_strength == eq.LOUDNESS_LOW_DB == 9.5
    assert "loudness_start" not in eq.OutputEq().as_dict() and "loudness_strength" not in eq.OutputEq().as_dict()
    for bad in (9, 101, "65", True, float("nan")):
        with pytest.raises(EqualiserError):
            e.set_loudness_start("dac", bad)
    for bad in (0.5, 20.5, "7", False):
        with pytest.raises(EqualiserError):
            e.set_loudness_strength("dac", bad)
    # ADR-0197 G12: up to 20 dB, CamillaDSP's own most for the filter.
    assert e.set_loudness_strength("dac", 20).output("dac").loudness_strength == 20.0
    assert e.set_loudness_strength("dac", 10.5).output("dac").loudness_strength == 10.5
    back = Equaliser.from_settings(json.loads(json.dumps(e.to_settings())))
    assert back == e
    odd = Equaliser.from_settings({"outputs": {"dac": {"loudness_start": 500, "loudness_strength": "x"}}})
    assert (odd.output("dac").loudness_start, odd.output("dac").loudness_strength) == (65, 9.5), \
        "read leniently: a bad value is the default"


def test_where_loudness_starts_and_its_strength_shape_the_boost():
    assert eq.loudness_boost(-30.0, -20.0, 10.0) == 5.0
    assert eq.loudness_boost(-20.0, -20.0, 10.0) == 0.0, "nothing at where it starts"
    assert eq.loudness_boost(-60.0, -20.0, 3.0) == 6.0, "it goes on growing past 20 dB lower"
    assert eq.loudness_boost(-60.0, -20.0, 15.0) == eq.LOUDNESS_MAX_DB == 20.0
    here = eq.OutputEq(loudness=True, loudness_strength=10.0)
    play = eq.stage_for(here, loudness_ref_db=-22.04)
    assert (play.loudness_ref_db, play.loudness_low_db) == (-22.0, 10.0)
    assert eq.stage_headroom_db(play, level_db=-15.0) == 0.0, "above where it starts: no room needed"
    stronger = eq.stage_headroom_db(play, level_db=-50.0)
    assert stronger > eq.stage_headroom_db(eq.stage_for(eq.OutputEq(loudness=True), loudness_ref_db=-22.0),
                                           level_db=-50.0)
    loud = eq.camilla_config(44100, "S32_LE", 2, play, "x", loudness_db=eq.loudness_gain(play, -32.0))["filters"]
    assert loud["loudness"] == {"type": "Biquad", "parameters": {"type": "LowshelfFO", "freq": 150.0, "gain": 5.0}}
    assert eq.loudness_gain(eq.stage_for(eq.OutputEq(), loudness_ref_db=-22.0), -50.0) == 0.0, "off"
    strongest = eq.stage_for(eq.OutputEq(loudness=True, loudness_strength=20.0), loudness_ref_db=-22.0)
    assert eq.stage_headroom_db(strongest, level_db=-50.0) >= 20.0 + eq.MARGIN_DB, \
        "the headroom holds the whole boost at its fullest"


def test_anything_set_keeps_the_stage_in_the_path():
    """ADR-0197 C4: the equaliser on, or balance off centre, loudness (not
    under Fixed) or crossfeed."""
    here = eq.OutputEq()
    assert not here.stage_wanted()
    assert eq.OutputEq(balance=-1.5).stage_wanted()
    assert eq.OutputEq(crossfeed="light").stage_wanted()
    assert eq.OutputEq(loudness=True).stage_wanted() and not eq.OutputEq(loudness=True).stage_wanted(fixed=True)


def test_what_is_stored_is_read_leniently():
    stored = {"outputs": {"dac": {"on": True, "sel": "custom", "gains": [0] * 10,
                                  "pbands": {"left": [PEAK, {"type": "notch"}], "right": []},
                                  "balance": 40, "loudness": "yes", "crossfeed": "huge"},
                          "jack": {"on": False, "sel": "flat", "balance": -3, "crossfeed": "strong"}},
              "own": [{"key": "own-1", "name": "Bad", "pbands": {"left": "x"}},
                      {"key": "own-2", "name": "Good", "pbands": {"both": [PEAK]}, "origin": "headphones",
                       "credit": "AutoEQ"}]}
    e = Equaliser.from_settings(stored)
    assert "dac" not in e.outputs, "a bad band drops the entry"
    assert e.output("jack").balance == -3 and e.output("jack").crossfeed == "strong"
    assert [o.name for o in e.own] == ["Good"] and e.own[0].origin == "headphones"


# ---- the headroom ------------------------------------------------------------------


def test_ten_bands_keep_their_headroom_as_before():
    for p in eq.PRESETS:
        play = eq.stage_for(eq.OutputEq(True, p.key, gains=p.gains))
        assert eq.stage_headroom_db(play) == eq.headroom_db(p.gains)
    lift = (((120.0, 2.5, 1.0),), ((60.0, -4.0, 6.0),))
    play = eq.stage_for(eq.OutputEq(True, gains=eq.PRESET["jazz"].gains))
    assert eq.stage_headroom_db(play, lift) == eq.headroom_db(eq.PRESET["jazz"].gains, lift)


def _true_peak(play, level_db=None, fs=48000):
    loud = eq.loudness_filters(level_db) if play.loudness else ()
    freqs = [10 * 2 ** (k / 24) for k in range(240) if 10 * 2 ** (k / 24) < fs / 2]
    sides = [[sum(eq.filter_db(*f, x, fs) for f in tuple(play.slots[s]) + loud) for x in freqs] for s in (0, 1)]
    return max(0.0, max(max(s) for s in sides))


def test_free_bands_and_shelves_never_rise_above_their_headroom():
    for bands in ([{"type": "low_shelf", "freq": 40, "gain": 9, "q": 0.7}],
                  [{"type": "high_shelf", "freq": 9000, "gain": 6, "q": 0.7}, {**PEAK, "freq": 3000, "gain": 4}],
                  [{"type": "peak", "freq": 12, "gain": 8, "q": 2}],
                  [{"type": "peak", "freq": 19000, "gain": 12, "q": 4}]):
        play = eq.stage_for(eq.OutputEq(True, pbands=eq.pbands_from({"both": bands})))
        h = eq.stage_headroom_db(play)
        assert h * 2 == int(h * 2)
        for fs in eq.RATES[:6]:
            assert _true_peak(play, fs=fs) <= h - eq.margin_db() + 1e-6, (bands, fs)



def _finest_peak(kind, f0, gain, q, fs):
    """One filter's highest point within the stage's span, searched finely."""
    freqs = (f0 * 2 ** (k / 2000) for k in range(-12000, 12001))
    return max(eq.filter_db(kind, f0, gain, q, f, fs) for f in freqs if 5.0 <= f <= 20000 and f < fs / 2)


@pytest.mark.parametrize("kind, gain, q, at", [
    ("peak", 20.0, 20.0, 100), ("peak", 12.0, 20.0, 200), ("peak", 20.0, 16.0, 230),
    ("low_shelf", 20.0, 20.0, 150), ("low_shelf", -20.0, 10.0, 120),
    ("high_shelf", 6.0, 10.0, 200), ("high_shelf", 20.0, 20.0, 60),
])
def test_a_narrow_band_between_the_curves_points_is_not_missed(kind, gain, q, at):
    """ADR-0199 A3: a band midway between two of the curve's points (1/24.4
    octave apart) was read up to 6 dB under its peak at +20 dB, Q 20 - the
    whole margin and more."""
    f0 = round(eq._FREQS_WIDE[at] * 2 ** (eq._STEP / 2), 1)
    band = eq.band_from({"type": kind, "freq": f0, "gain": gain, "q": q})
    play = eq.stage_for(eq.OutputEq(True, pbands=((band,), (band,))))
    curve = eq.stage_headroom_db(play) - eq.margin_db()
    for fs in (44100, 96000, 192000):
        assert _finest_peak(kind, band.freq, band.gain, band.q, fs) <= curve + 0.02, (fs, curve)


def test_cuts_only_still_take_the_margin_and_balance_takes_nothing():
    play = eq.stage_for(eq.OutputEq(True, pbands=eq.pbands_from({"both": [{**PEAK, "gain": -6}]})))
    assert eq.stage_headroom_db(play) == eq.margin_db()
    assert eq.stage_headroom_db(eq.stage_for(eq.OutputEq(balance=6.0))) == 0.0


#: ISO 226:2023's need (Finding 171): dB more than 1 kHz, for music so many
#: dB below 80.
NEED = {10: {31.5: 4.7, 63: 3.7, 125: 2.7, 250: 1.6, 500: 0.6}, 20: {31.5: 9.4, 63: 7.5, 125: 5.3, 250: 3.1, 500: 1.2},
        30: {31.5: 14.0, 63: 11.1, 125: 7.9, 250: 4.6, 500: 1.8}, 40: {31.5: 18.5, 63: 14.6, 125: 10.4, 250: 6.0, 500: 2.3}}


def test_loudness_follows_the_hearing_curves():
    """G13: at the default strength, within 1 dB of what the curves ask for
    from 31.5 Hz to 1 kHz, down to 40 dB lower, and next to nothing above."""
    for down, need in NEED.items():
        gain = eq.loudness_boost(eq.LOUDNESS_REF_DB - down)
        for fs in (44100, 192000):
            shelf = lambda f: eq.filter_db("low_shelf_fo", eq.LOUDNESS_HZ, gain, 0.0, f, fs)
            assert all(abs(shelf(f) - db) <= 1.0 for f, db in need.items()), (down, fs)
            assert shelf(1000) < 1.0 and shelf(5000) < 0.2


def test_loudness_needs_room_only_where_the_volume_is_low():
    """G5: the boost, and its headroom, follow the level: none at or above
    the reference, all of it 20 dB lower."""
    assert eq.loudness_boost(-5.0) == 0.0
    assert eq.loudness_boost(eq.LOUDNESS_REF_DB - 10) == 4.75
    assert eq.loudness_boost(eq.LOUDNESS_REF_DB - 20) == eq.LOUDNESS_LOW_DB
    play = eq.stage_for(eq.OutputEq(loudness=True))
    assert eq.stage_headroom_db(play, level_db=-5.0) == 0.0, "loud: nothing to make room for"
    low = eq.stage_headroom_db(play, level_db=-40.0)
    assert low >= _true_peak(play, -40.0) + eq.margin_db() - 1e-6 and low > eq.margin_db()
    assert eq.stage_headroom_db(eq.stage_for(eq.OutputEq(loudness=True), fixed=True), level_db=-40.0) == 0.0


def test_crossfeeds_bound_covers_both_ears_in_phase():
    for key in ("light", "medium", "strong"):
        play = eq.stage_for(eq.OutputEq(crossfeed=key))
        h = eq.stage_headroom_db(play)
        cut, _, shelf_hz, shelf_db, cross_db = eq.CROSSFEED[key]
        for f in (20, 100, 700, 3000):
            direct = 10 ** (eq.filter_db("low_shelf", shelf_hz, shelf_db, eq.CROSSFEED_Q, f, 48000) / 20)
            cross = 10 ** ((eq.filter_db("lowpass_fo", cut, 0, 0, f, 48000) + cross_db) / 20)
            assert 20 * math.log10(direct + cross) <= h - eq.margin_db() + 1e-6


# ---- CamillaDSP's configuration --------------------------------------------------------


def test_free_bands_fill_each_sides_slots():
    pbands = eq.pbands_from({"left": [{"type": "low_shelf", "freq": 105, "gain": 4, "q": 0.7}],
                             "right": [{"type": "high_shelf", "freq": 10000, "gain": -2, "q": 0.7}]})
    play = eq.stage_for(eq.OutputEq(True, pbands=pbands))
    c = eq.camilla_config(44100, "S32_LE", 2, play, "x")
    assert c["filters"]["band_l_1"]["parameters"] == {"type": "Lowshelf", "freq": 105.0, "gain": 4.0, "q": 0.7}
    assert c["filters"]["band_r_1"]["parameters"]["type"] == "Highshelf"
    assert c["filters"]["band_l_2"]["parameters"]["gain"] == 0.0
    loud = c["filters"]["loudness"]["parameters"]
    assert loud == {"type": "LowshelfFO", "freq": 150.0, "gain": 0.0}
    assert [c["filters"][f"balance_{s}"]["parameters"]["fader"] for s in "lr"] == ["Aux2", "Aux3"]


def test_a_band_at_20_khz_is_below_half_the_lowest_rate():
    play = eq.stage_for(eq.OutputEq(True, pbands=eq.pbands_from({"both": [{**PEAK, "freq": 20000}]})))
    c = eq.camilla_config(44100, "S16_LE", 2, play, "x")
    assert all(f["parameters"]["freq"] < 22050 for f in c["filters"].values() if f["type"] == "Biquad")


def test_crossfeed_adds_its_mixers_only_while_it_is_on():
    c = eq.camilla_config(48000, "S32_LE", 2, eq.stage_for(eq.OutputEq(crossfeed="medium")), "x")
    assert set(c["mixers"]) == {"xf_split", "xf_sum"}
    steps = [s.get("name") or s["names"][0] for s in c["pipeline"]]
    assert steps[-8:] == ["xf_split", "xf_direct", "xf_cross", "xf_cross", "xf_direct", "xf_sum",
                          "balance_l", "balance_r"], "crossfeed after loudness, balance last"
    assert c["filters"]["xf_cross_gain"]["parameters"]["gain"] == -8.0
    assert c["filters"]["xf_direct"]["parameters"] == {"type": "Lowshelf", "freq": 868.97, "gain": -2.0, "q": 0.5}
    mono = eq.camilla_config(48000, "S32_LE", 1, eq.stage_for(eq.OutputEq(crossfeed="medium")), "x")
    assert "mixers" not in mono, "nothing to cross on one channel"


# ---- the engine's live changes -------------------------------------------------------------


async def _playing(monkeypatch, tmp_path, play):
    rig = EngineRig(monkeypatch, tmp_path)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    await rig.engine.configure("sndrpihifiberry", play)
    rig.amixer = contents()
    await rig.look()
    rig.camilla.sent.clear()
    return rig


async def test_balance_moves_on_its_faders_alone(monkeypatch, tmp_path):
    rig = await _playing(monkeypatch, tmp_path, eq.stage_for(eq.OutputEq()))
    await rig.engine.configure("sndrpihifiberry", eq.stage_for(eq.OutputEq(balance=-2.5)))
    await rig.settle()
    assert rig.camilla.sent == [("SetFaderVolume", [2, -0.0]), ("SetFaderVolume", [3, -2.5])], "a cut: no headroom, no patch"


async def test_a_bands_type_and_frequency_change_in_place(monkeypatch, tmp_path):
    first = eq.stage_for(eq.OutputEq(True, pbands=eq.pbands_from({"both": [PEAK]})))
    rig = await _playing(monkeypatch, tmp_path, first)
    moved = eq.stage_for(eq.OutputEq(True, pbands=eq.pbands_from(
        {"both": [{"type": "high_shelf", "freq": 8000, "gain": 3, "q": 0.7}]})))
    await rig.engine.configure("sndrpihifiberry", moved)
    await rig.settle()
    patch = next(a for n, a in rig.camilla.sent if n == "PatchConfig")["filters"]
    assert patch == {f"band_{s}_1": {"parameters": {"type": "Highshelf", "freq": 8000.0, "gain": 3.0, "q": 0.7}}
                     for s in "lr"}
    assert not [s for s in rig.camilla.sent if s[0] == "SetConfigJson"], "the pipeline's shape stays"
    assert min(a[1] for n, a in rig.camilla.sent if n == "SetFaderVolume" and a[0] == 1) < -60, \
        "a type is a step: ducked (Finding 169)"


def _gains(rig):
    """The gains loudness's shelf was sent, in turn."""
    return [a["filters"]["loudness"]["parameters"]["gain"] for n, a in rig.camilla.sent
            if n == "PatchConfig" and "loudness" in a["filters"]]


async def test_loudness_follows_the_level_and_its_room_comes_first(monkeypatch, tmp_path):
    rig = await _playing(monkeypatch, tmp_path, eq.stage_for(eq.OutputEq()))
    monkeypatch.setattr(eq, "GLIDE_S", 0)
    rig.engine.set_level(-12.0)
    await rig.engine.configure("sndrpihifiberry", eq.stage_for(eq.OutputEq(loudness=True)))
    await rig.settle()
    assert _gains(rig) == [0.95], "switched on at its level, in one go: that is ducked"
    before = -[a for n, a in rig.camilla.sent if n == "SetFaderVolume"][-1][1]
    rig.camilla.sent.clear()
    rig.engine.set_level(-40.0)
    await rig.settle()
    play = eq.stage_for(eq.OutputEq(loudness=True))
    room = eq.stage_headroom_db(play, level_db=-40.0)
    assert rig.camilla.sent[0] == ("SetFaderVolume", [1, -room]), "the room before the boost"
    up = _gains(rig)
    assert up[-1] == eq.loudness_gain(play, -40.0) == 14.25
    assert max(b - a for a, b in zip([0.95] + up, up)) <= eq.LOUDNESS_PART_DB + 1e-9, "in parts: no click"
    rig.camilla.sent.clear()
    rig.engine.set_level(-12.0)
    await rig.settle()
    down = _gains(rig)
    assert down[-1] == 0.95 and down == sorted(down, reverse=True)
    last = max(i for i, (n, a) in enumerate(rig.camilla.sent) if n == "PatchConfig")
    raised = [i for i, (n, a) in enumerate(rig.camilla.sent) if n == "SetFaderVolume" and a[1] > -room]
    assert raised and min(raised) > last, "the room stays until the boost is gone"
    assert rig.camilla.sent[-1] == ("SetFaderVolume", [1, -before])


async def test_loudness_turns_round_when_the_volume_does(monkeypatch, tmp_path):
    """The level is read again before each part: a volume put back while the
    boost still moves takes it back from where it is."""
    rig = await _playing(monkeypatch, tmp_path, eq.stage_for(eq.OutputEq(loudness=True)))
    monkeypatch.setattr(eq, "GLIDE_S", 0.001)
    rig.engine.set_level(-40.0)
    while len(_gains(rig)) < 3:
        await asyncio.sleep(0.001)
    rig.engine.set_level(-10.0)
    await rig.settle()
    gains = _gains(rig)
    assert max(gains) < 8 and gains[-1] == 0.0, gains


async def test_the_level_sends_nothing_while_loudness_is_off(monkeypatch, tmp_path):
    rig = await _playing(monkeypatch, tmp_path, eq.stage_for(eq.OutputEq(balance=1.0)))
    rig.engine.set_level(-30.0)
    await rig.settle()
    assert rig.camilla.sent == []


async def test_crossfeed_on_rebuilds_the_stage_and_a_strength_changes_in_place(monkeypatch, tmp_path):
    rig = await _playing(monkeypatch, tmp_path, eq.stage_for(eq.OutputEq()))
    await rig.engine.configure("sndrpihifiberry", eq.stage_for(eq.OutputEq(crossfeed="light")))
    await rig.settle()
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert "xf_split" in config["mixers"]
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", eq.stage_for(eq.OutputEq(crossfeed="strong")))
    await rig.settle()
    assert not [s for s in rig.camilla.sent if s[0] == "SetConfigJson"]
    patch = next(a for n, a in rig.camilla.sent if n == "PatchConfig")["filters"]
    assert patch["xf_cross_gain"]["parameters"]["gain"] == -6.75


# ---- the controller ---------------------------------------------------------------------------


async def test_balance_alone_brings_the_stage_and_the_row_reads_it():
    rig = ControlRig()
    snap = await rig.control.update({"balance": 3})
    assert rig.reopened == ["the stage was needed for balance, loudness or crossfeed"]
    assert snap["on"] is False and snap["stage_kept_by"] == ["balance"]
    assert rig.engine.calls[-1][0] == "sndrpihifiberry" and rig.engine.play.balance == 3.0
    assert rig.engine.calls[-1][1] == eq.FLAT, "the equaliser off: its bands flat"
    assert rig.control.option("balance") == 3.0 and rig.control.option("crossfeed") == "Off"
    await rig.control.set_option("balance", 0)
    assert rig.reopened[-1] == "balance, loudness and crossfeed no longer need the stage"
    assert rig.engine.calls[-1][0] is None


async def test_where_loudness_starts_is_the_volume_s_own_place_in_decibels():
    """ADR-0197 G8: the rows are the output's; the stage gets the start as
    dB through the volume's curve, and the strength as it is."""
    rig = ControlRig()
    snap = await rig.control.update({"loudness": True, "loudness_start": 50, "loudness_strength": 4.5})
    assert snap["loudness_start"] == 50 and snap["loudness_strength"] == 4.5
    assert rig.control.option("loudness_start") == 50 and rig.control.option("loudness_strength") == 4.5
    assert rig.engine.play.loudness_ref_db == round(volume.percent_db(50), 1) == -15.6
    assert rig.engine.play.loudness_low_db == 4.5
    with pytest.raises(EqualiserError):
        await rig.control.set_option("loudness_start", 5)


async def test_loudness_under_fixed_volume_is_not_played():
    rig = ControlRig()
    rig.fixed = True
    await rig.control.update({"loudness": True})
    assert rig.reopened == [] and rig.engine.calls[-1][0] is None, "Fixed: nothing to follow"


async def test_a_measurement_hears_the_speakers_without_balance_or_crossfeed():
    rig = ControlRig()
    await rig.control.update({"balance": -4, "crossfeed": "Strong"})
    rig.measuring = True
    await rig.control.sync()
    assert rig.engine.play.balance == 0.0 and rig.engine.play.crossfeed == "off"


async def test_free_bands_through_the_controller():
    rig = ControlRig()
    await rig.control.update({"on": True, "sel": "rock", "make_parametric": True})
    snap = rig.control.snapshot()
    assert snap["kind"] == "parametric" and snap["sel"] == "custom" and snap["from"] == "rock"
    assert len(snap["pbands"]["left"]) == 8 and snap["limits"]["bands"] == 12
    snap = await rig.control.update({"pbands": {"left": [PEAK], "right": []}})
    assert snap["pbands"]["right"] == [] and rig.engine.play.slots[1] == (eq.IDLE,) * 12
    out = await rig.control.add_profile("Orla One", {"both": [PEAK]}, "AutoEQ")
    assert out["saved"]["origin"] == "headphones" and out["equaliser"]["sel"] == out["saved"]["key"]


# ---- headphone profiles from OPRA ------------------------------------------------------------


OPRA = [
    {"type": "vendor", "id": "orla", "data": {"name": "Orla"}},
    {"type": "product", "id": "orla::one", "data": {"name": "One", "subtype": "over_the_ear", "vendor_id": "orla"}},
    {"type": "product", "id": "orla::pod", "data": {"name": "Pod", "subtype": "in_ear", "vendor_id": "orla"}},
    {"type": "eq", "id": "orla:one::a", "data": {"author": "AutoEQ", "details": "Measured by a lab",
                                                 "type": "parametric_eq", "product_id": "orla::one",
                                                 "parameters": {"gain_db": -4, "bands": [
                                                     {"type": "low_shelf", "frequency": 105, "gain_db": 4, "q": 0.7},
                                                     {"type": "peak_dip", "frequency": 3000, "gain_db": -2,
                                                      "q": 2}]}}},
    {"type": "eq", "id": "orla:pod::lp", "data": {"author": "X", "details": "", "type": "parametric_eq",
                                                  "product_id": "orla::pod",
                                                  "parameters": {"bands": [{"type": "low_pass", "frequency": 9000,
                                                                            "slope": 12}]}}},
]


def test_opras_list_is_kept_compact_with_what_the_stage_can_play():
    profiles = headphones.parse(json.dumps(line) for line in OPRA)
    assert profiles == [{"id": "orla:one::a", "name": "Orla One", "kind": "Over-ear", "author": "AutoEQ",
                         "details": "Measured by a lab",
                         "bands": [["low_shelf", 105.0, 4.0, 0.7], ["peak", 3000.0, -2.0, 2.0]]}]
    found, count = headphones.matches(profiles, "orl on")
    assert count == 1 and found[0]["band_count"] == 2 and "bands" not in found[0]
    assert headphones.matches(profiles, "ne")[1] == 0, "a word's start, not its middle"


async def test_the_catalogue_keeps_its_copy_and_falls_back_to_an_old_one(tmp_path):
    cache = tmp_path / "opra.json"
    now = {"t": 1_000_000.0}

    class Failing:
        def get(self, *a, **k):
            raise headphones.aiohttp.ClientError("offline")

        async def close(self):
            pass

    catalogue = headphones.Catalogue(user_agent="t", cache=cache, session_factory=Failing, clock=lambda: now["t"])
    with pytest.raises(headphones.HeadphonesError):
        await catalogue.search("orla")
    cache.write_text(json.dumps({"at": now["t"] - 40 * 86400, "profiles": headphones.parse(
        json.dumps(line) for line in OPRA)}))
    catalogue = headphones.Catalogue(user_agent="t", cache=cache, session_factory=Failing, clock=lambda: now["t"])
    found = await catalogue.search("orla")
    assert found["count"] == 1 and found["attribution"]["licence"] == "CC BY-SA 4.0"
    assert (await catalogue.profile("orla:one::a"))["name"] == "Orla One"



class _Serving:
    """OPRA's mirror, from memory."""

    def __init__(self, body):
        self.body = body
        self.status = 200
        self.content = self

    def get(self, *a, **k):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def iter_chunked(self, n):
        for i in range(0, len(self.body), n):
            yield self.body[i:i + n]

    async def close(self):
        pass


async def test_the_list_is_read_by_a_process_of_its_own_and_let_go_when_idle(tmp_path):
    """Read in the core, the download left it about 120 MB larger for good
    (Finding 169)."""
    cache = tmp_path / "opra.json"
    body = "\n".join(json.dumps(line) for line in OPRA).encode()
    catalogue = headphones.Catalogue(user_agent="t", cache=cache, session_factory=lambda: _Serving(body),
                                     clock=lambda: 1_000_000.0)
    assert (await catalogue.search("orla"))["count"] == 1
    kept = json.loads(cache.read_text())
    assert kept["at"] == 1_000_000.0 and [p["id"] for p in kept["profiles"]] == ["orla:one::a"]
    assert [p.name for p in tmp_path.iterdir()] == ["opra.json"], "the download and the part gone"
    catalogue._forget()
    assert catalogue._profiles is None
    assert (await catalogue.profile("orla:one::a"))["name"] == "Orla One", "read again from the kept copy"


# ---- Finding 169: how the stage moves ------------------------------------------

def _play(*bands, **extras):
    side = eq.slots_of(bands)
    return eq.StagePlay((side, side), gains=None, **extras)


def test_a_small_move_goes_at_once():
    was = _play(("peak", 1000.0, 6.0, 2.0))
    for now in (_play(("peak", 1000.0 * 2 ** (4 / 12), 6.0, 2.0)), _play(("peak", 1000.0, 8.0, 2.0)),
                _play(("peak", 1000.0, 6.0, 4.0)), _play(("peak", 1000.0, 6.0, 2.0), balance=3.0)):
        assert eq.stage_moves(was, now) == (now,)


def test_a_far_move_goes_in_parts_each_small():
    was, now = _play(("peak", 1000.0, 6.0, 2.0)), _play(("peak", 2000.0, 0.0, 2.0))
    moves = eq.stage_moves(was, now)
    assert len(moves) == 3 and moves[-1] == now, "an octave: three thirds; 6 dB: three 2 dB"
    freqs = [was.slots[0][0][1]] + [m.slots[0][0][1] for m in moves]
    gains = [was.slots[0][0][2]] + [m.slots[0][0][2] for m in moves]
    assert all(12 * math.log2(b / a) <= eq.GLIDE_SEMITONES + 1e-9 for a, b in zip(freqs, freqs[1:]))
    assert all(abs(b - a) <= eq.GLIDE_DB + 1e-9 for a, b in zip(gains, gains[1:]))
    assert all(m.slots[0] == m.slots[1] for m in moves), "both sides together"
    assert all(m.gains is None for m in moves[:-1]), "their own curves for the headroom"


def test_a_step_is_none():
    was = _play(("peak", 1000.0, 6.0, 2.0), ("peak", 3000.0, -2.0, 1.0))
    assert eq.stage_moves(was, _play(("low_shelf", 1000.0, 6.0, 0.71), ("peak", 3000.0, -2.0, 1.0))) is None
    assert eq.stage_moves(was, _play(("peak", 3000.0, -2.0, 1.0))) is None, "a band out: both slots move"
    assert eq.stage_moves(was, _play(("peak", 1000.0 * 2 ** 2, 6.0, 2.0), ("peak", 3000.0, -2.0, 1.0))) is None, \
        "two octaves at once: past four parts"
    assert eq.stage_moves(was, replace(was, loudness=True)) is None
    assert eq.stage_moves(was, replace(was, crossfeed="light")) is None
    assert eq.stage_moves(replace(was, crossfeed="light"), replace(was, crossfeed="strong")) is None
    on = replace(was, loudness=True)
    assert eq.stage_moves(on, replace(on, loudness_low_db=9.0)) is None, "G8: its strength, a step"
    assert eq.stage_moves(on, replace(on, loudness_ref_db=-20.0)) is None, "where it starts, a step"
    off = replace(was, loudness_low_db=9.0, loudness_ref_db=-20.0)
    assert eq.stage_moves(was, off) == (off,), "loudness off: nothing heard"


def test_crossfeed_that_does_not_play_and_a_silent_band_are_no_step():
    was = _play(("peak", 1000.0, 6.0, 2.0))
    now = replace(was, crossfeed="medium")
    assert eq.stage_moves(was, now, crossfeed_plays=False) == (now,), "one channel: no crossfeed"
    added = _play(("peak", 1000.0, 6.0, 2.0), ("peak", 5000.0, 0.0, 1.0))
    assert eq.stage_moves(was, added) == (added,), "a band added at 0 dB does nothing yet"


def test_the_start_s_configuration_has_no_ramps_and_the_patch_puts_them_back():
    config = eq.camilla_config(44100, "S32_LE", 2, _play(("peak", 1000.0, 6.0, 2.0)), "out", ramps=False)
    assert {n: config["filters"][n]["parameters"]["ramp_time"] for n in eq.VOLUME_FILTERS} == \
        {"headroom": 0, "balance_l": 0, "balance_r": 0}
    built = eq.camilla_config(44100, "S32_LE", 2, _play(("peak", 1000.0, 6.0, 2.0)), "out")
    patch = eq.ramps_on()
    for name in eq.VOLUME_FILTERS:
        assert patch[name]["parameters"]["ramp_time"] == built["filters"][name]["parameters"]["ramp_time"] == 200
