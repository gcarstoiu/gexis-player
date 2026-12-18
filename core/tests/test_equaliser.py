"""The equaliser's bands, presets, state and CamillaDSP configuration (ADR-0162)."""
import math

import pytest
from pathlib import Path

from gexis_core import equaliser as eq
from gexis_core.equaliser import Equaliser, EqualiserError


def test_bands_an_octave_apart_from_31_hz():
    assert eq.CENTRES[0] == 31.25 and eq.CENTRES[-1] == 16000
    assert all(b / a == 2 for a, b in zip(eq.CENTRES, eq.CENTRES[1:]))
    assert len(eq.BANDS) == len(eq.CENTRES) == 10


def test_presets_as_adr_0162_has_them():
    assert [p.name for p in eq.PRESETS] == ["Flat", "Rock", "Pop", "Jazz", "Classical", "Electronic",
                                            "Hip-hop", "Acoustic", "Vocal", "Late night"]
    assert eq.PRESET["rock"].gains == (4, 3, 2, 0, -1, -1, 0, 2, 3, 4)
    assert eq.PRESET["late"].gains == (5, 4, 2, 0, 0, 0, 0, 1, 2, 3)
    assert all(len(p.gains) == 10 and all(-12 <= g <= 12 for g in p.gains) for p in eq.PRESETS)


@pytest.mark.parametrize("bad", [None, [0] * 9, [0] * 11, [13] + [0] * 9, ["1"] + [0] * 9, [True] + [0] * 9,
                                 [float("nan")] + [0] * 9])
def test_gains_refused(bad):
    with pytest.raises(EqualiserError):
        eq.gains_from(bad)


def test_one_band_peaks_at_its_gain_at_its_centre():
    for i, c in enumerate(eq.CENTRES):
        g = [0] * 10
        g[i] = 6
        assert eq.response_db(g, c) == pytest.approx(6, abs=1e-6)


def test_headroom_is_the_curves_peak_rounded_up_and_the_margin():
    """D3 as amended 2026-12-05: the curve's peak, and `MARGIN_DB` more
    whenever a filter is in the stage - cuts ring too."""
    assert eq.MARGIN_DB == 3.0
    assert eq.headroom_db(eq.FLAT) == 0, "no filter, nothing lowered"
    assert eq.curve_headroom_db((-3,) * 10) == 0
    assert eq.headroom_db((-3,) * 10) == 3, "a cut is lowered by the margin alone"
    # The design's figures (eq-data.js at 48 kHz) for the presets.
    assert eq.curve_headroom_db(eq.PRESET["rock"].gains) == 5
    assert eq.headroom_db(eq.PRESET["rock"].gains) == 8
    assert eq.headroom_db(eq.PRESET["hiphop"].gains) == 9
    for p in eq.PRESETS:
        h = eq.curve_headroom_db(p.gains)
        assert h * 2 == int(h * 2), "in 0.5 dB steps"
        assert h >= max(eq.peak_db(p.gains, fs) for fs in eq.RATES) - 0.05
        assert eq.headroom_db(p.gains) == (h + 3 if any(p.gains) else 0)


def test_the_margin_is_a_hidden_setting_read_at_the_start():
    """George, 2026-12-06 (ADR-0162 C3): `eq_margin`, 0-6 dB in 0.5 dB steps,
    3 by default, hidden; every headroom comes from the one value."""
    rock = eq.PRESET["rock"].gains
    try:
        assert eq.set_margin(1.5) == 1.5 and eq.margin_db() == 1.5
        assert eq.headroom_db(rock) == 6.5, "the cached headroom follows the new margin"
        assert eq.headroom_db((-3,) * 10) == 1.5
        assert eq.set_margin(0) == 0 and eq.headroom_db(rock) == 5, "0: the curve alone, D3 before 2026-12-05"
        assert eq.headroom_db(eq.FLAT) == 0
        assert eq.set_margin(2.3) == 2.5, "to the nearest 0.5 dB"
        for wrong in (None, "4", True, -1, 6.5, float("nan")):
            assert eq.set_margin(wrong) == eq.MARGIN_DB, wrong
    finally:
        eq.set_margin(eq.MARGIN_DB)
    assert eq.headroom_db(rock) == 8


def test_the_margin_s_row_is_hidden_and_restarts_the_core():
    import json
    rows = {r.get("key"): r for g in json.loads(
        (Path(eq.__file__).with_name("settings_registry.json")).read_text()) for r in g["rows"]}
    row = rows["eq_margin"]
    assert row["surfaced"] is False and row["restart"] == "core"
    assert (row["min"], row["max"], row["step"], row["default"]) == (0, eq.MARGIN_MAX_DB, 0.5, eq.MARGIN_DB)


def test_neighbouring_boosts_add_up():
    two = [0, 0, 0, 0, 6, 6, 0, 0, 0, 0]
    assert eq.headroom_db(tuple(two)) > 6


def test_never_less_than_the_peak():
    """Rounded strictly up: the design's drawing lets 0.05 dB through."""
    g = (2, 2, 1, 0, 0, -1, -1, 0, 1, 1)
    assert eq.headroom_db(g) >= eq.peak_db(g)


#: Every rate the stage runs at: a stream's, up to the loopback's 192 kHz,
#: and a card's highest when it converts.
STAGE_RATES = (44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000, 705600, 768000)


def test_no_setting_rises_above_its_headroom_at_any_rate_the_stage_runs_at():
    """**The review of 1.16.1.** The headroom was taken at 44.1 and 48 kHz,
    where the top bands narrow; at 96 kHz and up they keep their width, and
    a treble boost of one's own (+6/+12/+12 at 4, 8 and 16 kHz) rose 1.2 to
    1.6 dB above it - clipped at CamillaDSP's output."""
    lift = (((12000.0, 3.0, 1.0),), ((9000.0, 3.0, 0.8),))
    for gains in [(0,) * 7 + (6, 12, 12), (0,) * 7 + (12, 12, 12), (0,) * 8 + (6, 6), (0,) * 6 + (3, 9, 12, 12)]:
        h = eq.headroom_db(gains)
        assert all(eq.peak_db(gains, fs) <= h for fs in STAGE_RATES), gains
        h = eq.headroom_db(gains, lift)
        assert all(eq.peak_db(gains, fs, channel) <= h for fs in STAGE_RATES for channel in lift), gains
    for p in eq.PRESETS:
        assert all(eq.peak_db(p.gains, fs) <= eq.headroom_db(p.gains) for fs in STAGE_RATES), p.key


def test_the_peak_is_the_filters_summed_at_each_point_of_the_curve():
    gains, extra = (3, -2, 0, 4, 0, 0, 1, 6, 12, -3), ((60.0, -6.0, 4.0), (9000.0, 2.5, 0.9))
    for fs in (44100, 96000, 768000):
        points = [eq.CENTRES[0] * 2 ** (-0.5 + (eq._OCT_END + 0.5) * j / (eq._POINTS - 1))
                  for j in range(eq._POINTS)]
        want = max([0.0] + [eq.response_db(gains, f, fs) + sum(eq.band_db(f0, g, f, fs, q) for f0, g, q in extra)
                            for f in points if f < fs / 2])
        assert eq.peak_db(gains, fs, extra) == pytest.approx(want, abs=1e-9)


def test_choose_a_preset_then_move_a_band_makes_custom():
    e = Equaliser().choose("dac", "rock")
    assert e.output("dac").sel == "rock" and e.output("dac").gains == eq.PRESET["rock"].gains
    e = e.set_band("dac", 2, 5)
    out = e.output("dac")
    assert out.sel == "custom" and out.source == "rock" and out.gains[2] == 5
    e = e.set_band("dac", 3, 1)
    assert e.output("dac").source == "rock", "Custom remembers where it came from"
    e = e.set_band("dac", 3, 0).set_band("dac", 2, 2)
    assert e.output("dac").sel == "rock" and e.output("dac").source is None, "back where it was"


def test_each_output_keeps_its_own():
    e = Equaliser().set_on("dac", True).choose("dac", "jazz")
    assert e.output("hdmi").on is False and e.output("hdmi").sel == "flat"
    assert e.output("dac").on and e.output("dac").sel == "jazz"


def test_save_rename_delete():
    e = Equaliser().choose("dac", "rock").set_band("dac", 0, 6)
    e, own = e.save_as("dac", "  Evening  ")
    assert own.name == "Evening" and own.key == "own-1" and own.gains[0] == 6
    assert e.output("dac").sel == "own-1"
    e = e.choose("hdmi", "own-1")
    e = e.rename("own-1", "Late evening")
    assert e.name_of("own-1") == "Late evening"
    e = e.set_band("dac", 1, 0)
    assert e.output("dac").source == "own-1"
    e = e.delete("own-1")
    assert e.own == ()
    assert e.output("hdmi").sel == "flat" and e.output("hdmi").gains == eq.FLAT, "back to Flat"
    assert e.output("dac").sel == "custom" and e.output("dac").source is None, "Custom keeps its bands"


def test_names_are_needed_and_unique():
    e, _ = Equaliser().save_as("dac", "Mine")
    for bad in ("", "   ", "mine", "Rock", "x" * 41, 7):
        with pytest.raises(EqualiserError):
            e.save_as("dac", bad)


def test_ten_at_most():
    e = Equaliser()
    for i in range(10):
        e, _ = e.save_as("dac", f"S{i}")
    with pytest.raises(EqualiserError, match="Ten saved already"):
        e.save_as("dac", "One more")
    e = e.delete("own-3")
    e, own = e.save_as("dac", "Again")
    assert own.key == "own-3", "a free key is reused"


def test_round_trip_through_settings():
    e = Equaliser().set_on("dac", True).choose("dac", "pop").set_band("dac", 9, -4)
    e, _ = e.save_as("hdmi", "Telly")
    back = Equaliser.from_settings(e.to_settings())
    assert back == e


def test_bad_stored_values_are_dropped():
    back = Equaliser.from_settings({
        "outputs": {"dac": {"on": True, "sel": "own-9", "gains": [1] * 10},
                    "hdmi": {"gains": "loud"}},
        "own": [{"key": "own-1", "name": "Ok", "gains": [0] * 10},
                {"key": "own-1", "name": "Twice", "gains": [0] * 10},
                {"key": "bad", "name": "No", "gains": [0] * 10},
                {"name": "No key"}],
    })
    assert [o.name for o in back.own] == ["Ok"]
    assert back.output("dac").sel == "flat" and back.output("dac").gains == eq.FLAT
    assert "hdmi" not in back.outputs
    assert Equaliser.from_settings(None) == Equaliser()



@pytest.mark.parametrize("stored", [
    {"own": 5}, {"own": True}, {"outputs": "x"}, {"outputs": [1]}, {"outputs": 5, "own": {"k": 1}},
    {"outputs": {"dac": {"on": True, "sel": "rock"}}, "own": 7},
    {"outputs": {"dac": {"on": True, "sel": "rock"}, "hdmi": []}},
])
def test_a_malformed_stored_state_is_read_leniently_and_logged(stored, caplog, monkeypatch):
    """ADR-0199 A4: these raised where the core writes the output at its
    start, and it restarted into the same error. Logged once each, as the
    state is read at every request."""
    monkeypatch.setattr(eq, "_logged", set())
    caplog.set_level("WARNING", logger="gexis_core.equaliser")
    Equaliser.from_settings(stored)
    back = Equaliser.from_settings(stored)
    kept = stored.get("outputs") if isinstance(stored.get("outputs"), dict) else {}
    assert back.output("dac").sel == ("rock" if "dac" in kept else "flat")
    assert back.own == () and "hdmi" not in back.outputs
    assert "dropped" in caplog.text
    assert len(caplog.records) == len({r.getMessage() for r in caplog.records}), "once each"


def test_camilla_config():
    c = eq.camilla_config(96000, "S32_LE", 2, eq.PRESET["rock"].gains, "eq_out")
    d = c["devices"]
    assert d["samplerate"] == 96000 and d["chunksize"] == 2048 and d["enable_rate_adjust"] is True
    assert d["capture"] == {"type": "Alsa", "channels": 2, "device": "hw:Loopback,1,0",
                            "format": "S32_LE", "stop_on_inactive": True}
    assert d["playback"]["device"] == "eq_out"
    assert c["pipeline"][0] == {"type": "Filter", "names": ["headroom"]}
    # ADR-0197 C1: each side's twelve slots, the ten bands in the first ten,
    # every one in the pipeline, 0 dB ones and the two spare too.
    assert c["pipeline"][1] == {"type": "Filter", "channels": [0], "names": [f"band_l_{i}" for i in range(1, 13)]}
    assert c["pipeline"][2] == {"type": "Filter", "channels": [1], "names": [f"band_r_{i}" for i in range(1, 13)]}
    assert c["filters"]["headroom"]["parameters"]["fader"] == "Aux1"
    band = c["filters"]["band_l_6"]["parameters"]
    assert band == {"type": "Peaking", "freq": 1000, "gain": -1, "q": math.sqrt(2)}
    assert c["filters"]["band_r_6"]["parameters"] == band
    assert c["filters"]["band_l_11"]["parameters"] == {"type": "Peaking", "freq": 100.0, "gain": 0.0, "q": 1.0}
    assert eq.camilla_config(44100, "S24_3LE", 2, eq.FLAT, "x")["devices"]["capture"]["format"] == "S24_3_LE"
    with pytest.raises(EqualiserError):
        eq.camilla_config(44100, "DSD_U32_BE", 2, eq.FLAT, "x")


def test_camilladsps_hold_is_two_chunks_at_every_rate():
    """ADR-0166 D7 as amended: the chunk it fills, and its target level (the
    chunk size by default) left in the card's buffer."""
    from gexis_core import equaliser as eq
    for rate in (44100, 88200, 176400):
        assert round(eq.latency_ms(rate), 1) == 46.4
    for rate in (48000, 96000, 192000):
        assert round(eq.latency_ms(rate), 1) == 42.7
    # The chunk stays at 4096 above 192 kHz, so it holds half as long.
    assert round(eq.latency_ms(352800), 1) == 23.2 and round(eq.latency_ms(384000), 1) == 21.3


# ---- ADR-0175: room correction's cuts in the same stage ---------------------------


def test_room_slots_are_fourteen_for_each_speaker_the_rest_idle():
    """Eight for the bass's cuts, six for the broad corrections above it
    (ADR-0177 item 6)."""
    slots = eq.room_slots([(42.1, -4.1, 8.6), (86.2, -8.4, 5.7)])
    assert len(slots) == eq.ROOM_SLOTS + eq.ABOVE_SLOTS == 14
    assert slots[:2] == ((42.1, -4.1, 8.6), (86.2, -8.4, 5.7))
    assert slots[2:] == (eq.ROOM_IDLE,) * 12
    assert eq.room_slots([(50, 3, 2)])[0] == (50.0, 0.0, 2.0), "never a boost in the bass (decision 2)"
    assert len(eq.room_slots([(50, -1, 2)] * 12)) == 14
    above = eq.room_slots([], [(480, 2.5, 1.4), (1800, -3, 0.8), (6000, 5, 1)])
    assert above[:8] == (eq.ROOM_IDLE,) * 8
    assert above[8:11] == ((480.0, 2.5, 1.4), (1800.0, -3.0, 0.8), (6000.0, 3.0, 1.0)), "±3 dB at most above"
    assert eq.room_stage(None) == ((eq.ROOM_IDLE,) * 14, (eq.ROOM_IDLE,) * 14)
    play = eq.RoomPlay(([(42, -4, 8.6)], []), ([], [(480, 2, 1.4)]), None)
    left, right = eq.room_stage(play)
    assert left[0] == (42.0, -4.0, 8.6) and right[8] == (480.0, 2.0, 1.4)
    assert eq.room_stage((left, right)) == (left, right), "the slots again are the same slots"


def test_room_cuts_follow_the_bands_one_step_for_each_speaker():
    c = eq.camilla_config(48000, "S32_LE", 2, eq.FLAT, "eq_out", room=([(42, -4, 8.6)], [(87, -8, 5.7)]))
    steps = c["pipeline"]
    assert steps[0]["names"][0] == "headroom" and "channels" not in steps[0]
    assert steps[3] == {"type": "Filter", "channels": [0],
                        "names": ["room_l_delay", "room_l_level"] + [f"room_l_{i}" for i in range(1, 15)]}
    assert steps[4] == {"type": "Filter", "channels": [1],
                        "names": ["room_r_delay", "room_r_level"] + [f"room_r_{i}" for i in range(1, 15)]}
    assert c["filters"]["room_l_1"]["parameters"] == {"type": "Peaking", "freq": 42.0, "gain": -4.0, "q": 8.6}
    assert c["filters"]["room_r_1"]["parameters"]["freq"] == 87.0
    assert c["filters"]["room_r_2"]["parameters"]["gain"] == 0.0


def test_each_speakers_delay_leads_its_step_at_0_ms_unless_measured():
    """ADR-0185 D2: the nearer speaker delayed so both arrive together; in
    the pipeline always, so a new measurement changes a value, not the
    shape."""
    flat = eq.camilla_config(48000, "S32_LE", 2, eq.FLAT, "x")
    assert [flat["filters"][f"room_{s}_delay"] for s in "lr"] == [
        {"type": "Delay", "parameters": {"delay": 0.0, "unit": "ms"}}] * 2
    c = eq.camilla_config(48000, "S32_LE", 2, eq.FLAT, "x", room=eq.RoomPlay(delay=(0.35, 0.0)))
    assert c["filters"]["room_l_delay"]["parameters"]["delay"] == 0.35
    assert c["filters"]["room_r_delay"]["parameters"]["delay"] == 0.0
    assert [s["names"][0] for s in c["pipeline"][3:5]] == ["room_l_delay", "room_r_delay"]


def test_each_speakers_level_follows_its_delay_at_0_db_unless_matched():
    """ADR-0187 D2, C2: the louder speaker turned down by a CamillaDSP Gain
    in its step, after the delay - in the pipeline always, at 0 dB unless
    measured; a cut only, so no headroom; never further than
    `MAX_LEVEL_DB`. (Checked against CamillaDSP 4.1.3's `--check`.)"""
    flat = eq.camilla_config(48000, "S32_LE", 2, eq.FLAT, "x")
    assert [flat["filters"][f"room_{s}_level"] for s in "lr"] == [
        {"type": "Gain", "parameters": {"gain": 0.0, "scale": "dB"}}] * 2
    c = eq.camilla_config(48000, "S32_LE", 2, eq.FLAT, "x", room=eq.RoomPlay(delay=(0.35, 0.0), level=(-1.5, 0.0)))
    assert c["filters"]["room_l_level"]["parameters"]["gain"] == -1.5
    assert [s["names"][1] for s in c["pipeline"][3:5]] == ["room_l_level", "room_r_level"]
    assert eq.room_levels(eq.RoomPlay(level=(2.0, -40.0))) == (0.0, -eq.MAX_LEVEL_DB)
    assert eq.room_levels(None) == (0.0, 0.0)


def test_room_slots_are_there_with_nothing_measured():
    """The pipeline's shape is the same with or without a correction, so
    switching it is a change of gains."""
    c = eq.camilla_config(44100, "S16_LE", 2, eq.FLAT, "x")
    # The headroom, each side's bands, each speaker's room, loudness, each
    # side's balance (ADR-0197): no mixers while crossfeed is off.
    assert [s.get("names", [None])[0] for s in c["pipeline"]] == [
        "headroom", "band_l_1", "band_r_1", "room_l_delay", "room_r_delay", "loudness", "balance_l", "balance_r"]
    assert "mixers" not in c
    assert all(c["filters"][f"room_{s}_{i}"]["parameters"]["gain"] == 0 for s in "lr" for i in range(1, 15))


def test_the_rooms_raises_join_the_headroom():
    """ADR-0177 item 7: room correction's filters as measured join the curve
    the signal is lowered by - beside the bands, or alone."""
    lift = (((42.0, -6.0, 5.0), (480.0, 3.0, 1.4)), ((1800.0, 2.0, 1.0),))
    assert eq.curve_headroom_db(eq.FLAT, lift) == 3.0
    assert eq.headroom_db(eq.FLAT, lift) == 6.0, "and the margin"
    assert eq.headroom_db(eq.FLAT, (((42.0, -6.0, 5.0),),)) == 3, "cuts: the margin alone"
    assert eq.headroom_db(eq.FLAT, (((42.0, 0.0, 5.0),),)) == 0, "a filter at 0 dB does nothing"
    rock = eq.PRESET["rock"].gains
    assert eq.headroom_db(rock, lift) >= eq.headroom_db(rock)
    # A raise where the bands cut adds less than where they boost.
    at_boost = eq.headroom_db(rock, (((31.25, 3.0, 1.0),),))
    at_cut = eq.headroom_db(rock, (((700.0, 3.0, 1.0),),))
    assert at_boost > at_cut >= eq.headroom_db(rock)
    assert eq.room_lift(eq.RoomPlay(lift=lift)) == lift
    assert eq.room_lift(None) is None and eq.room_lift(([(42, -4, 8)], [])) is None


def test_a_mono_stream_has_the_left_speakers_cuts_only():
    c = eq.camilla_config(44100, "S16_LE", 1, eq.FLAT, "x", room=([(42, -4, 8)], [(87, -8, 5)]))
    assert [s.get("channels") for s in c["pipeline"]] == [None, [0], [0], None], "no balance on one channel"
