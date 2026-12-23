"""The equaliser's engine on the loopback (ADR-0162 D1-D7, Finding 138), with
CamillaDSP, systemd and ALSA's tools played by fakes."""
import asyncio
import json
import math
from pathlib import Path

import pytest

from gexis_core import eq_engine, outputs
from gexis_core import equaliser as eq
from gexis_core.eq_engine import EqEngine, Stream, parse_contents


def contents(active="on", rate=44100, fmt=10, channels=2):
    """`amixer -D hw:Loopback contents` as the loopback prints it: device 0's
    controls first (unused), then device 1's, where a stream shows."""
    def block(numid, name, value, where=""):
        return (f"numid={numid},iface=PCM,name='PCM Slave {name}'{where}\n"
                f"  ; type=INTEGER,access=r----v--,values=1,min=0,max=1,step=0\n"
                f"  : values={value}\n")
    return ("numid=1,iface=PCM,name='PCM Rate Shift 100000'\n  : values=100000\n"
            + block(3, "Active", "off") + block(4, "Format", 2) + block(5, "Rate", 48000) + block(6, "Channels", 2)
            + block(59, "Active", active, ",device=1") + block(60, "Format", fmt, ",device=1")
            + block(61, "Rate", rate, ",device=1") + block(62, "Channels", channels, ",device=1"))


def test_the_stream_is_read_from_device_1():
    assert parse_contents(contents()) == Stream(44100, "S32_LE", 2)
    assert parse_contents(contents(rate=96000, fmt=32)) == Stream(96000, "S24_3LE", 2)
    assert parse_contents(contents(fmt=52)).dsd
    assert parse_contents(contents(active="off")) is None
    assert parse_contents(contents(fmt=99)) is None, "a format no renderer sends"
    assert parse_contents("") is None


UNIT = Path(__file__).resolve().parents[2] / "image/stage-gexis/11-equaliser/files/gexis-equaliser.service"


def test_camilladsp_listens_where_plugins_cannot_reach_and_is_spoken_to_there():
    """The review of 1.16.1: its websocket takes any configuration, with no
    credential, from whoever reaches it - a plugin included."""
    unit = UNIT.read_text()
    assert f"--port {eq_engine.PORT} --address {outputs.CONTROL_HOST} " in unit
    assert eq_engine.Camilla().url == f"ws://{outputs.CONTROL_HOST}:{eq_engine.PORT}"


def test_camilladsp_can_write_nothing_and_open_only_the_sound_devices():
    """The review of 1.16.1: a configuration naming a file as its playback
    device wrote wherever pi could - the kiosk's profile, Spotify's sign-in,
    the card until it was full."""
    lines = UNIT.read_text().splitlines()
    for wanted in ("ProtectSystem=strict", "ProtectHome=yes", "PrivateTmp=yes", "DevicePolicy=closed",
                   "DeviceAllow=char-alsa rw", "NoNewPrivileges=yes", "CapabilityBoundingSet="):
        assert wanted in lines, wanted
    assert not any(l.startswith(("ReadWritePaths", "StateDirectory", "RuntimeDirectory", "LogsDirectory"))
                   for l in lines)


class FakeCamilla:
    def __init__(self):
        self.sent = []
        #: What `GetState` answers; None for the tests that never ask.
        self.state = None
        #: How many commands from now fail as a connection gone would.
        self.fail = 0

    async def cmd(self, name, arg=None):
        if self.fail:
            self.fail -= 1
            raise ConnectionError("CamillaDSP: Cannot write to closing transport")
        self.sent.append((name, arg))
        return self.state if name == "GetState" else None

    async def close(self):
        self.sent.append(("close", None))


class Rig:
    def __init__(self, monkeypatch, tmp_path, takes_rate=lambda card, rate: True, give=False):
        self.camilla = FakeCamilla()

        async def give_back(db):
            # Into CamillaDSP's list, so the order between the two is seen.
            self.camilla.sent.append(("give", db))
        self.units = []
        self.amixer = contents(active="off")
        self.spawned = []

        async def systemctl(*args):
            self.units.append(args)

        self.modprobed = []

        async def run(*args, timeout=5):
            if args[0] == "modprobe":
                self.modprobed.append(args)
                return ""
            assert args[:3] == ("amixer", "-D", "hw:Loopback")
            return self.amixer

        self.statuses = []
        self.cards = tmp_path / "cards"
        self.cards.write_text(" 0 [sndrpihifiberry]: HifiberryDacp - snd_rpi_hifiberry_dacplus\n"
                              " 7 [Loopback       ]: Loopback - Loopback\n")
        self.engine = EqEngine(camilla=self.camilla, systemctl=systemctl, run=run,
                               on_change=self.statuses.append, takes_rate=takes_rate, cards=self.cards,
                               give_back=give_back if give else None)

        async def no_watch():
            await asyncio.sleep(3600)
        monkeypatch.setattr(self.engine, "_watching", no_watch)

        class Proc:
            returncode = None
            def terminate(self):
                self.returncode = 0
            def kill(self):
                self.returncode = -9
            async def wait(self):
                return 0

        async def exec_(*args, **kwargs):
            self.spawned.append(args)
            return Proc()
        monkeypatch.setattr(eq_engine.asyncio, "create_subprocess_exec", exec_)
        # The ramps put back at once after a start (their wait has its own test).
        monkeypatch.setattr(eq_engine, "RAMPS_WAIT_S", 0)
        monkeypatch.setattr(eq_engine, "RAMPS_AFTER_S", 0)

    async def look(self):
        """A look, and the ramps put back after a start it made."""
        changed = await self.engine._look()
        if self.engine._ramping is not None:
            await self.engine._ramping
        return changed

    async def settle(self):
        for _ in range(20):
            await asyncio.sleep(0)
        if self.engine._push is not None:
            await self.engine._push


async def test_on_starts_camilladsp_and_waits_for_a_stream(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    assert ("start", eq_engine.UNIT) in rig.units
    await rig.look()
    assert not [s for s in rig.camilla.sent if s[0] == "SetConfigJson"], "nothing plays: nothing to start"
    assert rig.engine.status()["running"] is True


async def test_a_stream_starts_it_at_its_own_rate_lowered_first(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    rig.amixer = contents(rate=96000, fmt=6)
    await rig.look()
    names = [s[0] for s in rig.camilla.sent if s[0] != "close"]
    assert names[:5] == ["SetFaderVolume"] * 3 + ["SetFaderExternalVolume", "SetConfigJson"], \
        "the room before the boost; balance's faders and loudness's level before the stage runs"
    assert rig.camilla.sent[1] == ("SetFaderVolume", [1, -8.0]), "Rock's 5 dB and the margin"
    assert rig.camilla.sent[2:4] == [("SetFaderVolume", [2, -0.0]), ("SetFaderVolume", [3, -0.0])], "centred"
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert config["devices"]["samplerate"] == 96000
    assert config["devices"]["capture"]["format"] == "S24_4_RJ_LE"
    assert config["devices"]["playback"]["device"] == "gexis_eq_out"
    assert config["filters"]["band_l_1"]["parameters"]["gain"] == 4
    assert config["filters"]["band_r_1"]["parameters"]["gain"] == 4


async def test_a_dragged_band_is_patched_and_the_headroom_moves_first(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.look()
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", (0, 0, 2, 0, 0, 0, 0, 0, 0, 0))
    await rig.settle()
    assert rig.camilla.sent[0] == ("SetFaderVolume", [1, -5.0]), "a rising headroom first"
    band = {"type": "Peaking", "freq": 125.0, "gain": 2.0, "q": math.sqrt(2)}
    assert rig.camilla.sent[1] == ("PatchConfig", {"filters": {"band_l_3": {"parameters": band},
                                                               "band_r_3": {"parameters": band}}})
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await rig.settle()
    flat = {**band, "gain": 0.0}
    assert rig.camilla.sent == [("PatchConfig", {"filters": {"band_l_3": {"parameters": flat},
                                                             "band_r_3": {"parameters": flat}}}),
                                ("SetFaderVolume", [1, -0.0])], "a falling one after the cut"


async def test_a_change_while_nothing_plays_waits_for_the_next_stream(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["jazz"].gains)
    await rig.settle()
    assert not [s for s in rig.camilla.sent if s[0] in ("PatchConfig", "SetConfigJson")]
    rig.amixer = contents()
    await rig.look()
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert config["filters"]["band_l_1"]["parameters"]["gain"] == 3


async def test_dsd_goes_past_it_untouched(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("AUDIO", eq.PRESET["rock"].gains)
    rig.amixer = contents(rate=352800, fmt=52)
    await rig.look()
    assert not [s for s in rig.camilla.sent if s[0] == "SetConfigJson"]
    alsaloop = rig.spawned[-1]
    assert alsaloop[0] == "alsaloop" and "hw:AUDIO" in alsaloop and "DSD_U32_BE" in alsaloop
    assert rig.engine.status()["dsd"] is True
    rig.amixer = contents(active="off")
    await rig.look()
    assert rig.engine.status()["dsd"] is False


async def test_a_rate_the_card_lacks_is_converted_to_its_highest(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path, takes_rate=lambda card, rate: rate != 88200)
    monkeypatch.setattr(eq_engine.outputs, "top_rate", lambda card: 192000)
    await rig.engine.configure("Adapter", eq.FLAT)
    rig.amixer = contents(rate=88200)
    await rig.look()
    d = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))["devices"]
    assert d["capture_samplerate"] == 88200 and d["samplerate"] == 192000 and d["resampler"]["type"] == "AsyncSinc"


def _below_half_the_rate(config: dict) -> bool:
    """CamillaDSP's own check: it refuses a filter at or above half the rate."""
    rate = config["devices"]["samplerate"]
    return all(f["parameters"]["freq"] < rate / 2
               for f in config["filters"].values() if f["type"] == "Biquad")


async def test_a_rate_the_stage_cannot_run_at_is_converted_to_48_khz(monkeypatch, tmp_path):
    """**The review of 1.16.1.** A 32 kHz radio stream on HDMI, which takes
    every rate behind its conversion, put the 16 kHz band at half the rate:
    CamillaDSP refused the configuration and the stream played silence. To
    48 kHz, not the card's highest, whose cost is not measured above 192."""
    rig = Rig(monkeypatch, tmp_path)
    monkeypatch.setattr(eq_engine.outputs, "top_rate", lambda card: 768000)
    await rig.engine.configure("vc4hdmi0", eq.FLAT, room=((), ()))
    for rate in (32000, 24000, 16000, 12000, 11025, 8000):
        rig.amixer = contents(rate=rate)
        await rig.look()
        config = json.loads([a for n, a in rig.camilla.sent if n == "SetConfigJson"][-1])
        d = config["devices"]
        assert (d["capture_samplerate"], d["samplerate"]) == (rate, 48000), rate
        assert d["chunksize"] == eq.chunksize(48000) and d["resampler"]["type"] == "AsyncSinc"
        assert _below_half_the_rate(config), rate
        rig.amixer = contents(active="off")
        await rig.look()
    rig.amixer = contents(rate=44100)
    await rig.look()
    config = json.loads([a for n, a in rig.camilla.sent if n == "SetConfigJson"][-1])
    assert config["devices"]["samplerate"] == 44100 and "resampler" not in config["devices"], \
        "a rate it runs at plays as it is"
    assert _below_half_the_rate(config)


async def test_a_low_rate_on_a_card_never_asked_goes_to_48_khz(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path, takes_rate=lambda card, rate: None)
    monkeypatch.setattr(eq_engine.outputs, "top_rate", lambda card: None)
    await rig.engine.configure("Headphones", eq.FLAT)
    rig.amixer = contents(rate=32000)
    await rig.look()
    d = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))["devices"]
    assert (d["capture_samplerate"], d["samplerate"]) == (32000, 48000)


def test_the_rate_camilladsp_plays_at(monkeypatch):
    """One answer for the engine and for the group's latency (ADR-0166 D7)."""
    monkeypatch.setattr(eq_engine.outputs, "top_rate", lambda card: 192000)
    takes = lambda card, rate: rate != 88200  # noqa: E731
    assert eq_engine.playing_rate("Adapter", 96000, takes) == 96000
    assert eq_engine.playing_rate("Adapter", 88200, takes) == 192000
    assert eq_engine.playing_rate("Adapter", 32000, takes) == 48000
    no_48 = lambda card, rate: rate in (44100, 88200, 176400)  # noqa: E731
    assert eq_engine.playing_rate("Adapter", 32000, no_48) == 192000, "a card without 48 kHz: its highest"
    assert eq_engine.playing_rate("Adapter", 44100, lambda card, rate: None) == 44100


async def test_off_stops_it(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await rig.engine.configure(None, eq.FLAT)
    assert rig.units[-1] == ("stop", eq_engine.UNIT)
    assert rig.engine.status()["running"] is False


async def test_another_output_restarts_camilladsp(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await rig.engine.configure("vc4hdmi0", eq.FLAT)
    assert rig.units[-1] == ("restart", eq_engine.UNIT), "it reads output.conf only when it starts"


async def test_the_loopback_is_loaded_when_it_is_not_there(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    assert rig.modprobed == [], "loaded at boot"
    await rig.engine.configure(None, eq.FLAT)
    rig.cards.write_text(" 0 [sndrpihifiberry]: HifiberryDacp - snd_rpi_hifiberry_dacplus\n")
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    assert rig.modprobed == [("modprobe", "snd-aloop")], "updated since the last boot"


# ---- D3 as amended: the volume gives the headroom back ---------------------------


async def test_while_nothing_plays_the_headroom_is_given_back_at_once(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path, give=True)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["late"].gains)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["late"].gains)
    assert [s for s in rig.camilla.sent if s[0] == "give"] == [("give", 8.0), ("give", 9.0)], "once a change"
    await rig.engine.configure(None, eq.FLAT)
    assert rig.camilla.sent[-1] == ("give", 0.0), "off: taken back, after CamillaDSP stopped"


async def test_a_restart_or_a_move_tells_the_volume_again_at_the_same_headroom(monkeypatch, tmp_path):
    """**The review of 1.16.1.** A change of volume type restarts the stage
    with the same headroom, and the volume was not told, so the give-back
    stayed on the control it had left: Rock played 5 dB under Flat. Where
    it goes is the volume's to work out, from the whole target."""
    rig = Rig(monkeypatch, tmp_path, give=True)
    rock = eq.PRESET["rock"].gains
    await rig.engine.configure("sndrpihifiberry", rock)
    await rig.engine.configure("sndrpihifiberry", rock, restart=True)
    await rig.engine.configure("vc4hdmi0", rock)
    await rig.engine.configure("vc4hdmi0", rock)
    assert [s for s in rig.camilla.sent if s[0] == "give"] == [("give", 8.0)] * 3


async def test_a_rising_headroom_is_given_back_after_the_lowering_and_a_falling_one_before(monkeypatch, tmp_path):
    """The quiet side of each change: the volume never gives back what the
    equaliser has not yet lowered, so a change is a short dip, never louder."""
    rig = Rig(monkeypatch, tmp_path, give=True)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.look()
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", (0, 0, 2, 0, 0, 0, 0, 0, 0, 0))
    await rig.settle()
    assert [s[0] for s in rig.camilla.sent] == ["SetFaderVolume", "PatchConfig", "give"]
    assert rig.camilla.sent[-1] == ("give", 5.0)
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await rig.settle()
    flat = {"type": "Peaking", "freq": 125.0, "gain": 0.0, "q": math.sqrt(2)}
    assert rig.camilla.sent == [("give", 0.0),
                                ("PatchConfig", {"filters": {"band_l_3": {"parameters": flat},
                                                             "band_r_3": {"parameters": flat}}}),
                                ("SetFaderVolume", [1, -0.0])]


async def test_a_stream_starts_with_the_headroom_already_given_back(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path, give=True)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    rig.amixer = contents()
    await rig.look()
    sent = [s for s in rig.camilla.sent if s[0] != "close"]
    assert sent[0] == ("give", 8.0) and [s[0] for s in sent[1:6]] == [
        "SetFaderVolume"] * 3 + ["SetFaderExternalVolume", "SetConfigJson"]
    assert [s for s in sent if s[0] == "give"] == [("give", 8.0)]


async def test_a_volume_that_cannot_give_back_does_not_stop_the_equaliser(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)

    async def broken(db):
        raise OSError("no control")
    rig.engine._give_back = broken
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    rig.amixer = contents()
    await rig.look()
    assert any(s[0] == "SetConfigJson" for s in rig.camilla.sent)


async def test_suspended_the_engine_lets_go_of_the_loopback_and_comes_back(monkeypatch, tmp_path):
    """ADR-0166: the group's card is made by loading snd-aloop again, which
    the engine's watch (`alsactl monitor`) kept in use (sofapi, 2026-10-28)."""
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    assert rig.engine._watch is not None
    await rig.engine.suspend()
    assert rig.engine._watch is None and rig.units[-1] == ("stop", eq_engine.UNIT)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, restart=True)
    assert rig.engine._watch is not None and rig.units[-1] == ("restart", eq_engine.UNIT)
    await rig.engine.suspend()



# ---- CamillaDSP stopped under a stream (sofapi, 2026-11-15) -------------------------

def _configs(rig):
    return [a for n, a in rig.camilla.sent if n == "SetConfigJson"]


async def test_camilladsp_stopped_under_the_same_stream_is_started_on_it_again(monkeypatch, tmp_path):
    """Leaving a group, Lyrion's stream stopped and started again between two
    looks: the loopback read as before, CamillaDSP had stopped, and the music
    played into nothing until a pause."""
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.look()
    assert len(_configs(rig)) == 1
    rig.camilla.state = "Inactive"
    await rig.engine._check_running()
    assert len(_configs(rig)) == 2, "started on the stream again"
    assert rig.engine._applied is not None


async def test_a_running_camilladsp_is_left_alone(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.look()
    for state in ("Running", "Paused", "Starting", "Stalled"):
        rig.camilla.state = state
        await rig.engine._check_running()
    assert len(_configs(rig)) == 1


async def test_nothing_is_asked_while_nothing_plays_through_it(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.camilla.state = "Inactive"
    await rig.engine._check_running()
    rig.amixer = contents(fmt=52)  # DSD goes past it
    await rig.look()
    await rig.engine._check_running()
    assert not [s for s in rig.camilla.sent if s[0] in ("GetState", "SetConfigJson")]


async def test_a_stream_that_ended_meanwhile_is_looked_at_not_started_again(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.look()
    rig.camilla.state = "Inactive"
    rig.amixer = contents(active="off")
    await rig.engine._check_running()
    assert len(_configs(rig)) == 1 and rig.engine._stream is None


async def test_the_watch_asks_between_the_loopback_s_events(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    engine = rig.engine
    monkeypatch.setattr(engine, "_watching", EqEngine._watching.__get__(engine))
    monkeypatch.setattr(eq_engine, "CHECK_S", 0.01)
    checks = []

    async def check():
        checks.append(1)
    monkeypatch.setattr(engine, "_check_running", check)

    class Quiet:
        async def readline(self):
            await asyncio.Event().wait()

    class Monitor:
        returncode = None
        stdout = Quiet()

        def kill(self):
            self.returncode = -9

    async def exec_(*args, **kwargs):
        return Monitor()
    monkeypatch.setattr(eq_engine.asyncio, "create_subprocess_exec", exec_)
    task = asyncio.create_task(engine._watching())
    await asyncio.sleep(0.4)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(checks) >= 3

# ---- A stop too short to see, caught at once (Finding 164, 2026-12-04) ------------------

class Lines:
    """`alsactl monitor`'s output: the lines put in, then quiet."""

    def __init__(self):
        self.queue: asyncio.Queue = asyncio.Queue()

    async def readline(self):
        return await self.queue.get()


def _watched(rig, monkeypatch, check_s=30.0):
    """The rig with the engine's real watch on a fake monitor."""
    engine = rig.engine
    monkeypatch.setattr(engine, "_watching", EqEngine._watching.__get__(engine))
    monkeypatch.setattr(eq_engine, "CHECK_S", check_s)
    lines = Lines()

    class Monitor:
        returncode = None
        stdout = lines

        def kill(self):
            self.returncode = -9

    async def exec_(*args, **kwargs):
        return Monitor()
    monkeypatch.setattr(eq_engine.asyncio, "create_subprocess_exec", exec_)
    return lines


EVENT = b"node hw:Loopback, #59 (3,0,0,PCM Slave Active,0) VALUE\n"


def _states(rig):
    return [n for n, _ in rig.camilla.sent if n == "GetState"]


async def test_a_stop_too_short_to_see_is_caught_at_once(monkeypatch, tmp_path, caplog):
    """sofapi, 2026-12-04 10:29: the look after the loopback's event found the
    stream as it was, CamillaDSP had stopped under it, and nothing asked
    again until the check every 2 s - about 2 s of silence."""
    caplog.set_level("INFO", logger="gexis_core.eq_engine")
    rig = Rig(monkeypatch, tmp_path)
    lines = _watched(rig, monkeypatch)
    rig.amixer = contents()
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await asyncio.sleep(0.3)
    assert len(_configs(rig)) == 1, "the stream started at the first look"
    rig.camilla.state = "Inactive"
    await lines.queue.put(EVENT)
    await asyncio.sleep(0.2)
    assert len(_configs(rig)) == 2, "started on the stream again, long before the 30 s check"
    assert "caught" in caplog.text and "had stopped" not in caplog.text
    await rig.engine.configure(None, eq.FLAT)


async def test_after_a_look_that_saw_nothing_wrong_camilladsp_is_left_running(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    lines = _watched(rig, monkeypatch)
    rig.amixer = contents()
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await asyncio.sleep(0.3)
    rig.camilla.state = "Running"
    await lines.queue.put(EVENT)
    await asyncio.sleep(0.4)
    assert len(_states(rig)) == len(eq_engine.QUICK_S), "asked at each quick time"
    assert len(_configs(rig)) == 1
    await rig.engine.configure(None, eq.FLAT)


async def test_a_look_that_started_the_stream_is_not_checked_quickly(monkeypatch, tmp_path):
    """A fresh start may read Inactive for a moment; starting it again then
    would be a stop of its own."""
    rig = Rig(monkeypatch, tmp_path)
    lines = _watched(rig, monkeypatch)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await asyncio.sleep(0.3)
    rig.camilla.state = "Inactive"
    rig.amixer = contents()
    await lines.queue.put(EVENT)
    await asyncio.sleep(0.4)
    assert len(_configs(rig)) == 1 and not _states(rig)
    await rig.engine.configure(None, eq.FLAT)


async def test_the_quick_check_runs_one_at_a_time_and_again_for_a_later_event(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    lines = _watched(rig, monkeypatch)
    rig.amixer = contents()
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    await asyncio.sleep(0.3)
    rig.camilla.state = "Running"
    await lines.queue.put(EVENT)
    await lines.queue.put(EVENT)
    await asyncio.sleep(0.05)
    assert rig.engine._quick is not None and not rig.engine._quick.done()
    await lines.queue.put(EVENT)
    await lines.queue.put(EVENT)
    await asyncio.sleep(0.9)
    assert len(_states(rig)) == 2 * len(eq_engine.QUICK_S), \
        "one for the events before it began, one more for those while it ran"
    await rig.engine.configure(None, eq.FLAT)


async def test_the_check_every_2_s_says_it_found_the_stop(monkeypatch, tmp_path, caplog):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.look()
    rig.camilla.state = "Inactive"
    assert await rig.engine._check_running()
    assert "had stopped under the 44100 Hz stream; started on it again by the check every" in caplog.text


async def test_each_stop_and_return_is_logged_with_its_gap(monkeypatch, tmp_path, caplog):
    caplog.set_level("INFO", logger="gexis_core.eq_engine")
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    assert await rig.look()
    rig.amixer = contents(active="off")
    assert await rig.look()
    await asyncio.sleep(0.05)
    rig.amixer = contents()
    assert await rig.look()
    assert not await rig.look(), "as before"
    rig.amixer = contents(rate=48000)
    assert await rig.look()
    text = caplog.text
    assert "the 44100 Hz stream stopped" in text
    back = [l for l in text.splitlines() if "stream again" in l]
    assert len(back) == 1 and int(back[0].split(", ")[1].split(" ms")[0]) >= 40
    assert "the 44100 Hz stream gave way to 48000 Hz S32_LE at once" in text


# ---- ADR-0175: room correction in the same stage ------------------------------------

ROOM = ([(42.0, -4.0, 8.6), (86.0, -8.0, 5.7)], [(87.0, -6.0, 5.0)])


async def test_a_stream_starts_with_the_rooms_cuts(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=ROOM)
    rig.amixer = contents(rate=48000, fmt=10)
    await rig.look()
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert config["filters"]["room_l_2"]["parameters"]["gain"] == -8.0
    assert config["filters"]["room_r_1"]["parameters"]["freq"] == 87.0


async def test_hear_it_without_is_patched_at_once(monkeypatch, tmp_path):
    """The A/B (ADR-0175): the cuts to 0 dB in the running CamillaDSP, and
    back - no restart, nothing else sent."""
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=ROOM)
    rig.amixer = contents()
    await rig.look()
    rig.camilla.sent.clear()
    without = ([(f, 0.0, q) for f, _, q in ROOM[0]], [(f, 0.0, q) for f, _, q in ROOM[1]])
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=without)
    await rig.settle()
    assert rig.camilla.sent == [("PatchConfig", {"filters": {
        "room_l_1": {"parameters": {"freq": 42.0, "gain": 0.0, "q": 8.6}},
        "room_l_2": {"parameters": {"freq": 86.0, "gain": 0.0, "q": 5.7}},
        "room_r_1": {"parameters": {"freq": 87.0, "gain": 0.0, "q": 5.0}}}})]
    assert ("restart", eq_engine.UNIT) not in rig.units


async def test_the_speakers_delay_starts_with_the_stream_and_is_patched_at_once(monkeypatch, tmp_path):
    """ADR-0185 D2: the nearer speaker's delay is in the stream's
    configuration, and *Hear it without* takes it out in the running
    CamillaDSP - a value, no restart."""
    rig = Rig(monkeypatch, tmp_path)
    aligned = eq.RoomPlay(cuts=ROOM, delay=(0.0, 0.42))
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=aligned)
    rig.amixer = contents()
    await rig.look()
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert config["filters"]["room_r_delay"]["parameters"]["delay"] == 0.42
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=eq.RoomPlay(cuts=ROOM))
    await rig.settle()
    assert rig.camilla.sent == [("PatchConfig", {"filters": {"room_r_delay": {"parameters": {"delay": 0.0}}}})]
    assert ("restart", eq_engine.UNIT) not in rig.units


async def test_the_speakers_level_starts_with_the_stream_and_is_patched_at_once(monkeypatch, tmp_path):
    """ADR-0187 D2: the louder speaker's cut is in the stream's
    configuration, and *Hear it without* takes it out in the running
    CamillaDSP - a value, no restart."""
    rig = Rig(monkeypatch, tmp_path)
    matched = eq.RoomPlay(cuts=ROOM, level=(-1.5, 0.0))
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=matched)
    rig.amixer = contents()
    await rig.look()
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert config["filters"]["room_l_level"]["parameters"] == {"gain": -1.5, "scale": "dB"}
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=eq.RoomPlay(cuts=ROOM))
    await rig.settle()
    assert rig.camilla.sent == [("PatchConfig", {"filters": {"room_l_level": {"parameters": {"gain": 0.0}}}})]
    assert ("restart", eq_engine.UNIT) not in rig.units


async def test_the_rooms_raises_are_lowered_for_and_given_back(monkeypatch, tmp_path):
    """ADR-0177 item 7: a stream starts lowered by the room's raise, which
    the volume gives back; under *Bass* or *Without* the same - one headroom
    whatever plays - and only the slots' gains move."""
    rig = Rig(monkeypatch, tmp_path, give=True)
    lift = (((42.0, -4.0, 8.6), (480.0, 3.0, 1.4)), ((87.0, -6.0, 5.0),))
    full = eq.RoomPlay(cuts=([(42.0, -4.0, 8.6)], [(87.0, -6.0, 5.0)]), above=([(480.0, 3.0, 1.4)], []), lift=lift)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=full)
    rig.amixer = contents()
    await rig.look()
    assert ("SetFaderVolume", [1, -6.0]) in rig.camilla.sent and ("give", 6.0) in rig.camilla.sent
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert config["filters"]["room_l_9"]["parameters"] == {"type": "Peaking", "freq": 480.0, "gain": 3.0, "q": 1.4}
    rig.camilla.sent.clear()
    bass = eq.RoomPlay(cuts=full.cuts, above=([(480.0, 0.0, 1.4)], []), lift=lift)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=bass)
    await rig.settle()
    assert rig.camilla.sent == [("PatchConfig", {"filters": {
        "room_l_9": {"parameters": {"freq": 480.0, "gain": 0.0, "q": 1.4}}}})], "the gain alone, the headroom kept"
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", eq.FLAT, room=eq.RoomPlay(cuts=full.cuts, above=full.above))
    await rig.settle()
    assert ("SetFaderVolume", [1, 0.0]) in rig.camilla.sent, "no lift (a run's check): no headroom"


async def test_the_adapter_s_missing_rates_are_converted_as_the_card_says(monkeypatch, tmp_path):
    """A rate the card lacks converted, from what the card itself answers
    (the review of 1.16.1): aplay gives the adapter's rates as a range, and
    the range alone said it
    took 88.2 and 176.4 kHz, so nothing was converted and the track was
    silent with the equaliser on."""
    from test_outputs import ADAPTER_DUMP, _Alsa, _asked

    from gexis_core import outputs
    _asked(monkeypatch, {"Adapter": ADAPTER_DUMP})
    monkeypatch.setattr(outputs, "_libasound", lambda: _Alsa({44100, 48000, 96000, 192000}), raising=False)
    assert outputs.needs_plug("Adapter") is False
    rig = Rig(monkeypatch, tmp_path, takes_rate=outputs.takes_rate)
    await rig.engine.configure("Adapter", eq.FLAT)
    for rate, plays in ((88200, 192000), (176400, 192000), (96000, 96000), (44100, 44100)):
        rig.amixer = contents(rate=rate)
        await rig.look()
        d = json.loads([a for n, a in rig.camilla.sent if n == "SetConfigJson"][-1])["devices"]
        assert d["samplerate"] == plays and d.get("capture_samplerate", rate) == rate, rate
        rig.amixer = contents(active="off")
        await rig.look()


# ---- D3 as amended 2026-12-05: clipped samples counted -------------------------


async def test_clipped_samples_are_summed_across_restarts_and_logged_every_ten_minutes(monkeypatch, tmp_path, caplog):
    """CamillaDSP counts for as long as it runs, so the first read is where it
    stands and a lower count is a restarted CamillaDSP's; a total is logged
    once per `CLIPS_S`, a count only."""
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    rig.amixer = contents()
    await rig.look()
    clock = [1000.0]
    monkeypatch.setattr(eq_engine.time, "monotonic", lambda: clock[0])
    counts = iter([324, 327, 329, 2, 2])
    answers = {"GetState": "Running"}

    async def cmd(name, arg=None):
        rig.camilla.sent.append((name, arg))
        return next(counts) if name == "GetClippedSamples" else answers.get(name)
    monkeypatch.setattr(rig.camilla, "cmd", cmd)
    caplog.set_level("WARNING", logger="gexis_core.eq_engine")
    for _ in range(4):
        await rig.engine._check_running()
        clock[0] += 120
    assert not [r for r in caplog.records if "clipped" in r.getMessage()], "not before ten minutes"
    clock[0] += 240
    await rig.engine._check_running()
    logged = [r.getMessage() for r in caplog.records if "clipped" in r.getMessage()]
    assert logged == ["equaliser: 7 samples clipped in the last 12 minutes"], "5 after 324, then 2 from a restart"


async def test_no_clips_nothing_logged_and_a_stopped_stage_is_not_asked(monkeypatch, tmp_path, caplog):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.look()
    clock = [1000.0]
    monkeypatch.setattr(eq_engine.time, "monotonic", lambda: clock[0])
    rig.camilla.state = "Running"
    caplog.set_level("WARNING", logger="gexis_core.eq_engine")
    for _ in range(3):
        await rig.engine._check_running()     # the fake answers None: ignored
        clock[0] += 600
    assert not [r for r in caplog.records if "clipped" in r.getMessage()]
    rig.camilla.sent.clear()
    rig.camilla.state = "Paused"
    await rig.engine._check_running()
    assert ("GetClippedSamples", None) not in rig.camilla.sent


async def test_a_new_configuration_does_not_count_the_clips_again(monkeypatch, tmp_path, caplog):
    """sofapi, 2026-12-06: CamillaDSP's 324, from before, came back at every
    stream's configuration and was added each time - 648, 324 and 1296 logged
    while nothing clipped."""
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    rig.amixer = contents()
    await rig.look()
    clock = [1000.0]
    monkeypatch.setattr(eq_engine.time, "monotonic", lambda: clock[0])
    answers = {"GetState": "Running", "GetClippedSamples": 324}

    async def cmd(name, arg=None):
        rig.camilla.sent.append((name, arg))
        return answers.get(name)
    monkeypatch.setattr(rig.camilla, "cmd", cmd)
    caplog.set_level("WARNING", logger="gexis_core.eq_engine")
    for _ in range(4):
        await rig.engine._check_running()
        await rig.engine._start_stream(eq_engine.Stream(44100, "S32_LE", 2))
        clock[0] += 200
    await rig.engine._check_running()
    assert [name for name, _ in rig.camilla.sent].count("SetConfigJson") >= 4, "a configuration per stream"
    assert not [r for r in caplog.records if "clipped" in r.getMessage()]


# ---- Finding 169: the start's ramps, far moves and steps ---------------------

def _volumes(config):
    return {name: config["filters"][name]["parameters"]["ramp_time"] for name in eq.VOLUME_FILTERS}


async def test_a_stream_starts_without_ramps_and_gets_them_once_running(monkeypatch, tmp_path):
    """The headroom began at 0 dB and ramped down over the first 200 ms: the
    loudest settings clipped there."""
    rig = Rig(monkeypatch, tmp_path)
    monkeypatch.setattr(eq_engine, "RAMPS_WAIT_S", 1.0)
    monkeypatch.setattr(eq_engine, "RAMPS_POLL_S", 0.01)
    rig.camilla.state = "Starting"
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    rig.amixer = contents()
    await rig.engine._look()
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert _volumes(config) == {"headroom": 0, "balance_l": 0, "balance_r": 0}
    await asyncio.sleep(0.05)
    assert ("PatchConfig", {"filters": eq.ramps_on()}) not in rig.camilla.sent, "not before it runs"
    rig.camilla.state = "Running"
    await rig.engine._ramping
    assert rig.camilla.sent[-1] == ("PatchConfig", {"filters": eq.ramps_on()})
    assert eq.ramps_on()["headroom"]["parameters"]["ramp_time"] == eq.HEADROOM_RAMP_MS


async def test_a_change_at_the_start_waits_for_the_ramps(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    monkeypatch.setattr(eq_engine, "RAMPS_WAIT_S", 1.0)
    monkeypatch.setattr(eq_engine, "RAMPS_POLL_S", 0.01)
    rig.camilla.state = "Starting"
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.engine._look()
    await rig.engine.configure("sndrpihifiberry", (0, 0, 2, 0, 0, 0, 0, 0, 0, 0))
    await asyncio.sleep(0.05)
    assert not [a for n, a in rig.camilla.sent if n == "PatchConfig"], "the band waits"
    rig.camilla.state = "Running"
    await rig.settle()
    patches = [a for n, a in rig.camilla.sent if n == "PatchConfig"]
    assert patches[0] == {"filters": eq.ramps_on()} and "band_l_3" in patches[1]["filters"]
    config = json.loads(next(a for n, a in rig.camilla.sent if n == "SetConfigJson"))
    assert _volumes(config) == {"headroom": 0, "balance_l": 0, "balance_r": 0}


async def test_a_far_move_goes_in_parts_under_the_most_headroom_any_needs(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path, give=True)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    monkeypatch.setattr(eq, "GLIDE_S", 0)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    await rig.look()
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", (0, 0, 6, 0, 0, 0, 0, 0, 0, 0))
    await rig.settle()
    assert rig.camilla.sent[0] == ("SetFaderVolume", [1, -9.0])
    gains = [a["filters"]["band_l_3"]["parameters"]["gain"] for n, a in rig.camilla.sent if n == "PatchConfig"]
    assert gains == [2.0, 4.0, 6.0], "2 dB at a time"
    assert rig.camilla.sent[-1] == ("give", 9.0), "given back once, after the last part"


def _one_band(kind="peak", freq=1000.0, gain=6.0, q=2.0, **extras):
    side = eq.slots_of(((kind, freq, gain, q),))
    return eq.StagePlay((side, side), gains=None, **extras)


async def test_a_step_is_ducked(monkeypatch, tmp_path):
    """A band's type, at once, left -36 dBFS against a -23 dBFS tone; under
    the duck, nothing."""
    rig = Rig(monkeypatch, tmp_path, give=True)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    await rig.engine.configure("sndrpihifiberry", _one_band())
    rig.amixer = contents()
    await rig.look()
    h = rig.engine._headroom()
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", _one_band("low_shelf", q=0.71))
    await rig.settle()
    h2 = rig.engine._headroom()
    names = [n for n, _ in rig.camilla.sent]
    assert rig.camilla.sent[names.index("SetFaderVolume")] == ("SetFaderVolume", [1, -(max(h, h2) + 60.0)])
    assert names.index("SetFaderVolume") < names.index("PatchConfig")
    assert [a for n, a in rig.camilla.sent if n == "SetFaderVolume"][-1] == [1, -h2], "back after it"


async def test_loudness_and_crossfeed_s_strength_are_ducked(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    await rig.engine.configure("sndrpihifiberry", _one_band(crossfeed="light"))
    rig.amixer = contents()
    await rig.look()
    for play in (_one_band(crossfeed="strong"), _one_band(crossfeed="strong", loudness=True),
                 _one_band(crossfeed="strong", loudness=True, loudness_low_db=9.5)):
        rig.camilla.sent.clear()
        await rig.engine.configure("sndrpihifiberry", play)
        await rig.settle()
        faders = [a for n, a in rig.camilla.sent if n == "SetFaderVolume" and a[0] == 1]
        assert faders[0][1] < -60 and faders[-1][1] > -60, rig.camilla.sent
        assert [n for n, _ in rig.camilla.sent].count("PatchConfig") == 1
    patch = next(a for n, a in rig.camilla.sent if n == "PatchConfig")["filters"]
    assert patch["loudness"]["parameters"]["low_boost"] == 9.5, "G8: its strength, under the duck"


async def test_crossfeed_on_is_built_again_under_the_duck(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    await rig.engine.configure("sndrpihifiberry", _one_band())
    rig.amixer = contents()
    await rig.look()
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", _one_band(crossfeed="medium"))
    await rig.settle()
    names = [n for n, _ in rig.camilla.sent]
    assert names[:2] == ["SetFaderVolume", "SetConfigJson"] and names[-1] == "SetFaderVolume"
    assert rig.camilla.sent[0][1][1] < -60
    config = json.loads(rig.camilla.sent[1][1])
    assert "xf_split" in config["mixers"]
    assert _volumes(config) == {"headroom": eq.HEADROOM_RAMP_MS, "balance_l": eq.BALANCE_RAMP_MS,
                                "balance_r": eq.BALANCE_RAMP_MS}, "built again with its ramps"


async def test_another_setting_is_ducked_and_a_drag_s_step_is_not(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    rig.amixer = contents()
    await rig.look()
    rig.camilla.sent.clear()
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["classical"].gains)
    await rig.settle()
    assert min(a[1] for n, a in rig.camilla.sent if n == "SetFaderVolume") < -60, "a preset is a step"
    rig.camilla.sent.clear()
    gains = list(eq.PRESET["classical"].gains)
    gains[4] += 1
    await rig.engine.configure("sndrpihifiberry", tuple(gains))
    await rig.settle()
    assert all(a[1] > -60 for n, a in rig.camilla.sent if n == "SetFaderVolume"), "1 dB is not"
    assert [n for n, _ in rig.camilla.sent].count("PatchConfig") == 1



LOUD = eq.StagePlay(gains=eq.FLAT, loudness=True)


@pytest.mark.parametrize("before, change", [
    (eq.FLAT, lambda engine: engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)),
    (LOUD, lambda engine: engine.set_level(-40.0)),
], ids=["another setting", "loudness at a lower level"])
async def test_a_change_while_a_stream_starts_is_given_back_once_the_stage_has_it(monkeypatch, tmp_path, before,
                                                                                  change):
    """ADR-0199 A2: Rock picked while CamillaDSP was loading Flat's stream
    was given back at once - the music 8 dB louder until the push."""
    rig = Rig(monkeypatch, tmp_path, give=True)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    loading, release = asyncio.Event(), asyncio.Event()
    cmd = rig.camilla.cmd

    async def slow_cmd(name, arg=None):
        result = await cmd(name, arg)
        if name == "SetConfigJson":
            loading.set()
            await release.wait()
        return result
    rig.camilla.cmd = slow_cmd
    rig.engine.set_level(-5.0)
    await rig.engine.configure("sndrpihifiberry", before)
    rig.amixer = contents()
    look = asyncio.ensure_future(rig.look())
    await loading.wait()
    await (change(rig.engine) or asyncio.sleep(0))
    release.set()
    await look
    await rig.settle()
    lowered, given, playing = 0.0, 0.0, False
    for name, arg in rig.camilla.sent:
        if name == "SetFaderVolume" and arg[0] == eq.HEADROOM_FADER:
            lowered = -arg[1]
        elif name == "SetConfigJson":
            playing = True
        elif name == "give":
            given = arg
        assert not playing or given <= lowered, rig.camilla.sent
    assert given == lowered == rig.engine.headroom() > 3.0


async def test_a_restart_while_a_stream_starts_gives_back_at_once(monkeypatch, tmp_path):
    """Review of ADR-0199 A2 (2026-12-17): the output restarted while a
    stream was starting ended that stream, and the give-back `_start` asks
    for was left to a stream that might not follow."""
    rig = Rig(monkeypatch, tmp_path, give=True)
    monkeypatch.setattr(eq_engine, "RAMP_S", 0)
    loading, release = asyncio.Event(), asyncio.Event()
    cmd = rig.camilla.cmd

    async def slow_cmd(name, arg=None):
        result = await cmd(name, arg)
        if name == "SetConfigJson" and not release.is_set():
            loading.set()
            await release.wait()
        return result
    rig.camilla.cmd = slow_cmd
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains)
    rig.amixer = contents()
    look = asyncio.ensure_future(rig.look())
    await loading.wait()
    since = len(rig.camilla.sent)
    await rig.engine.configure("sndrpihifiberry", eq.PRESET["rock"].gains, restart=True)
    assert [a for n, a in rig.camilla.sent[since:] if n == "give"] == [rig.engine.headroom()]
    release.set()
    await look
    await rig.settle()


# -- CamillaDSP restarted under the core (sofapi, 2026-12-22) ------------------------

def _free_port():
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _camilla_server(port, seen, conns):
    """A CamillaDSP's websocket that answers Ok to every command."""
    from aiohttp import web

    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        conns.append(request)
        async for msg in ws:
            body = json.loads(msg.data)
            name = body if isinstance(body, str) else next(iter(body))
            seen.append(name)
            await ws.send_str(json.dumps({name: {"result": "Ok", "value": "Running" if name == "GetState" else None}}))
        return ws

    app = web.Application()
    app.router.add_get("/", handler)
    runner = web.AppRunner(app, shutdown_timeout=0.5)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    return runner


async def test_a_camilladsp_restarted_under_the_core_is_spoken_to_on_a_new_connection():
    """CamillaDSP restarted while the core ran: its connection ended with the
    old process, unread, so it still looked open. The next stream's first
    command went to it (*Cannot write to closing transport*), the start
    failed and the music played into nothing."""
    port = _free_port()
    seen, conns = [], []
    old = await _camilla_server(port, seen, conns)
    camilla = eq_engine.Camilla(f"ws://127.0.0.1:{port}")
    try:
        assert await camilla.cmd("GetState") == "Running"
        for request in conns:
            request.transport.close()  # the process gone: no close frame
        await old.cleanup()
        await asyncio.sleep(0.2)
        new = await _camilla_server(port, seen, conns)
        try:
            assert await camilla.cmd("SetFaderVolume", [0, -3.0]) is None
            assert seen == ["GetState", "SetFaderVolume"], "sent once, to the new process"
        finally:
            await new.cleanup()
    finally:
        await camilla.close()


async def test_a_connection_made_for_the_command_is_not_tried_again():
    """Once only, and only on a connection made before the command: a
    CamillaDSP that drops the command it was just sent is not sent it twice."""
    port = _free_port()
    seen = []
    from aiohttp import web

    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for msg in ws:
            seen.append(json.loads(msg.data))
            request.transport.close()
        return ws

    app = web.Application()
    app.router.add_get("/", handler)
    runner = web.AppRunner(app, shutdown_timeout=0.5)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    camilla = eq_engine.Camilla(f"ws://127.0.0.1:{port}")
    try:
        with pytest.raises(ConnectionError):
            await camilla.cmd("GetState")
        assert seen == ["GetState"]
    finally:
        await camilla.close()
        await runner.cleanup()


async def test_a_start_that_did_not_reach_camilladsp_is_made_again_by_the_check(monkeypatch, tmp_path, caplog):
    """sofapi, 2026-12-22: the start failed once and nothing tried again - the
    check every 2 s asked only after a start that had worked."""
    caplog.set_level("INFO", logger="gexis_core.eq_engine")
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    rig.camilla.fail = 1
    await rig.look()
    assert rig.engine._applied is None and not _configs(rig)
    assert await rig.engine._check_running()
    assert rig.engine._applied is not None and len(_configs(rig)) == 1
    assert "could not start on the stream (CamillaDSP: Cannot write to closing transport); tried again" in caplog.text
    assert "started on the stream by the check every 2 s, after 2 tries" in caplog.text


async def test_a_camilladsp_that_keeps_failing_is_warned_of_once(monkeypatch, tmp_path, caplog):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    rig.amixer = contents()
    rig.camilla.fail = 1000
    await rig.look()
    for _ in range(5):
        assert not await rig.engine._check_running()
    assert caplog.text.count("could not start on the stream") == 1
    rig.amixer = contents(active="off")
    await rig.look()
    rig.amixer = contents(rate=48000)
    await rig.look()
    assert caplog.text.count("could not start on the stream") == 2, "a new stream says it again"


async def test_no_start_is_made_again_while_nothing_plays_or_dsd_goes_past(monkeypatch, tmp_path):
    rig = Rig(monkeypatch, tmp_path)
    await rig.engine.configure("sndrpihifiberry", eq.FLAT)
    assert not await rig.engine._check_running()
    rig.amixer = contents(fmt=52)
    await rig.look()
    assert not await rig.engine._check_running()
    assert not _configs(rig)
