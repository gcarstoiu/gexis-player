"""ADR-0195: the visualiser's host, which runs Glass for the Peppy screen.
Its rules without Glass or a screen: which skin, what Glass is told, what
the tap is asked for, what the core hears."""
from __future__ import annotations

import asyncio
import importlib.util
import json
import struct
from pathlib import Path

import pytest

HOST = (
    Path(__file__).resolve().parents[2] / "image" / "stage-gexis" / "05-peppy" / "files" / "gexis-glass-host.py"
)


@pytest.fixture()
def host(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("gexis_glass_host", HOST)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, value in {"RUN": tmp_path / "run", "DEMAND": tmp_path / "evotap.demand",
                        "ATTENUATION": tmp_path / "attenuation", "METER_GAIN": tmp_path / "meter-gain",
                        "METER_FOLLOW": tmp_path / "meter-follow", "RUN_FLAG": tmp_path / "glass_running",
                        "PANEL_TOKEN": tmp_path / "token"}.items():
        monkeypatch.setattr(module, name, value)
    return module


def _png(path: Path, width: int) -> None:
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + struct.pack(">II", width, 100) + b"\0" * 8)


def _packs(root: Path) -> Path:
    """Two packs of 1280x800: a needle and a legacy spectrum in one, a
    turntable and a Glass-style spectrum in the other."""
    one = root / "1280x800" / "catalog"
    (one / "templates" / "1280x800").mkdir(parents=True)
    (one / "templates_spectrum" / "1280x800").mkdir(parents=True)
    (one / "templates" / "1280x800" / "meters.txt").write_text(
        "[Needles]\nmeter.type = circular\n\n"
        "[Bars]\nmeter.type = linear\nconfig.extend = True\nspectrum.visible = True\nmeter.visible = False\n"
        "spectrum.name = Kenwood\nspectrum.size = 900,200\n")
    (one / "templates_spectrum" / "1280x800" / "spectrum.txt").write_text(
        "[Kenwood]\norigin.x = 4\nbar.width = 36\nbar.gap = 15\nbgr.filename = k.png\n")
    _png(one / "templates_spectrum" / "1280x800" / "k.png", 1000)
    two = root / "1280x800" / "gelo5"
    (two / "templates" / "1280x800").mkdir(parents=True)
    (two / "templates_spectrum" / "1280x800").mkdir(parents=True)
    (two / "templates" / "1280x800" / "meters.txt").write_text(
        "[Thorens]\nvinyl.filename = v.png\ntonearm.filename = t.png\n\n"
        "[Studio]\nconfig.extend = True\nspectrum.visible = True\nspectrum.name = studio\n\n"
        "[Needles]\nmeter.type = circular\n")
    (two / "templates_spectrum" / "1280x800" / "spectrum.txt").write_text(
        "[studio]\nstyle = bars\nbins = 128\nchannels = 2\nscale = mel\n")
    # Gelo5's meters-and-spectrum set keeps its meters.txt beside its spectrum.
    (two / "templates_spectrum" / "1280x800" / "meters.txt").write_text(
        "[SpecMet]\nconfig.extend = True\nspectrum.visible = True\nspectrum.name = studio\n")
    return one / "templates"


def test_the_corpus_is_every_pack_with_the_configured_first(host, tmp_path):
    base = _packs(tmp_path)
    corpus = host.Corpus.load(base, "1280x800")
    assert set(corpus.skins) == {"Needles", "Bars", "Thorens", "Studio", "SpecMet"}
    assert corpus.theme["SpecMet"] == (tmp_path / "1280x800" / "gelo5" / "templates_spectrum", "1280x800")
    # A name two packs share is the configured pack's.
    assert corpus.theme["Needles"] == (base, "1280x800")
    assert corpus.pool("Turntables") == ["Thorens"]
    assert corpus.pool("Spectrum") == ["Bars"] and corpus.pool("Meters and spectrum") == ["Studio", "SpecMet"]
    assert sorted(corpus.pool("No such word")) == sorted(corpus.skins)


def test_a_legacy_spectrum_keeps_its_bar_count_and_the_tap_measures_what_is_shown(host, tmp_path):
    base = _packs(tmp_path)
    spectrum_dir = base.parent / "templates_spectrum" / "1280x800"
    # (1000 - 8 + 15 + 6) // 51 = 19 bars, as the driver counted them.
    assert host.spectrum_bars(spectrum_dir, "Kenwood") == 19
    corpus = host.Corpus.load(base, "1280x800")
    legacy = host.demand_for(corpus.skins["Bars"], spectrum_dir, 19)
    assert legacy["bins"] == 32 and legacy["scale"] == "log"
    glass_dir = tmp_path / "1280x800" / "gelo5" / "templates_spectrum" / "1280x800"
    native = host.demand_for(corpus.skins["Studio"], glass_dir, None)
    assert (native["bins"], native["scale"], native["channels"]) == (128, "mel", 2)
    # Needles alone: the smallest bank.
    assert host.demand_for(corpus.skins["Needles"], spectrum_dir, None)["bins"] == 32


def test_glass_is_told_the_skin_its_theme_the_screen_and_the_gain(host, tmp_path):
    base = _packs(tmp_path)
    (tmp_path / "attenuation").write_text("20")
    (tmp_path / "meter-gain").write_text("3")
    (tmp_path / "meter-follow").write_text("0.5")
    h = host.Host()
    h.corpus = host.Corpus.load(base, "1280x800")
    h.engine = {"screen.width": "1280", "screen.height": "800", "smooth.buffer.size": "6"}
    h.selection = {"smooth": True, "record_rpm": 45}
    h.write_config("Bars")
    meter = (tmp_path / "run" / "meter.txt").read_text()
    assert "meter = Bars\n" in meter and f"base.folder = {base}\n" in meter
    assert "meter.folder = 1280x800\n" in meter and "screen.driver = wayland\n" in meter
    assert "rotation.quality = custom\n" in meter and "rotation.speed = 1.36\n" in meter
    assert "smooth.buffer.size = 6\n" in meter
    # ADR-0195 C23: pictures in every skin, a format with none still its text.
    assert "playinfo.type.mode = icon\n" in meter
    spectrum = (tmp_path / "run" / "spectrum.txt").read_text()
    assert "spectrum = Kenwood\n" in spectrum and "size = 19\n" in spectrum
    assert json.loads((tmp_path / "evotap.demand").read_text())["bins"] == 32
    # ADR-0146: the needles follow half the 20 dB cut, then the 3 dB gain.
    assert (tmp_path / "run" / "gain-db").read_text().strip() == "-7.0"


def test_the_player_s_state_is_volumio_s_shape(host):
    state = host.state_for_glass({
        "source": "lms", "title": "Aria", "artist": "Bach Ensemble", "album": "Goldberg",
        "artwork": "/artwork/1.jpg", "position": 12.5, "duration": 230.4, "transport": "paused",
        "sample_rate": 44100, "bit_depth": 16, "volume": 40, "muted": False,
        "shuffle": True, "repeat": "one"})
    assert state["status"] == "pause" and state["seek"] == 12500 and state["duration"] == 230
    assert state["albumart"] == "http://127.0.0.1:8090/artwork/1.jpg"
    assert (state["samplerate"], state["bitdepth"]) == ("44.1 kHz", "16 bit")
    assert state["random"] is True and state["repeat"] is True and state["repeatSingle"] is True
    stopped = host.state_for_glass({})
    assert stopped["status"] == "stop" and stopped["samplerate"] == "" and stopped["volume"] == 0


def test_the_sample_rate_leaves_out_the_bit_depth_where_it_would_be_cut(host, tmp_path, monkeypatch):
    """ADR-0195 C20: Glass cuts a line at the box the skin gives it; the old
    engine left out the bit depth first. Measured here at 10 px a letter."""
    monkeypatch.setattr(host, "_width", lambda face, size, line: 10.0 * len(line))
    h = host.Host()
    h.corpus = host.Corpus.load(_packs(tmp_path), "1280x800")
    h.nowplaying = {"source": "lms", "transport": "playing", "sample_rate": 44100, "bit_depth": 16}
    h.current = "Needles"
    h.corpus.skins["Needles"]["playinfo.samplerate.maxwidth"] = "100"
    assert (h.state()["samplerate"], h.state()["bitdepth"]) == ("44.1 kHz", "")
    h.corpus.skins["Needles"]["playinfo.samplerate.maxwidth"] = "200"
    assert h.state()["bitdepth"] == "16 bit"
    del h.corpus.skins["Needles"]["playinfo.samplerate.maxwidth"]
    assert h.state()["bitdepth"] == "16 bit"


def test_the_badge_is_lms_s_format_or_the_source(host):
    """ADR-0195 C16: Glass draws the skin's format badge from trackType."""
    def badge(**np):
        return host.state_for_glass({"transport": "playing", **np})["trackType"]
    assert badge(source="lms", file_type="flc") == "flac"
    assert badge(source="lms", file_type="DSF") == "dsd"
    assert badge(source="lms", file_type="xyz") == "" and badge(source="lms") == ""
    assert badge(source="spotify") == "spotify" and badge(source="radio") == "radio"
    assert badge(source="someplugin") == ""
    assert host.state_for_glass({"source": "spotify"})["trackType"] == ""
    # As amended: a plugin standing in for a built-in source is that source.
    assert badge(source="soloist", kind="spotify") == "spotify"
    assert badge(source="someplugin", kind="someplugin") == ""


def test_a_source_s_badge_is_the_skin_s_own_picture_of_its_mark(host, tmp_path):
    """ADR-0195 C23: the pack draws each skin its own picture of each
    source's mark, named for the skin as the pack build names it; the badge
    is that picture's name when it is there, else the source, and a format
    stays its key."""
    import sys
    sys.path.insert(0, str(HOST.parents[4] / "packaging" / "skin-packs"))
    import badges
    base = _packs(tmp_path)
    icons = base / "1280x800" / "format-icons"
    icons.mkdir()
    (icons / badges.mark_name("spotify", "Needles")).write_bytes(b"png")
    h = host.Host()
    h.corpus = host.Corpus.load(base, "1280x800")
    h.current = "Needles"
    h.nowplaying = {"source": "spotify", "transport": "playing"}
    assert h.state()["trackType"] == "spotify_" + badges.mark_id("Needles")
    h.nowplaying = {"source": "soloist", "kind": "spotify", "transport": "playing"}
    assert h.state()["trackType"] == "spotify_" + badges.mark_id("Needles")
    h.nowplaying = {"source": "airplay", "transport": "playing"}
    assert h.state()["trackType"] == "airplay"
    h.nowplaying = {"source": "lms", "file_type": "flc", "transport": "playing"}
    assert h.state()["trackType"] == "flac"
    h.current = "Bars"
    h.nowplaying = {"source": "spotify", "transport": "playing"}
    assert h.state()["trackType"] == "spotify"
    assert badges.mark_id("Ünïcode skin (pack)") == host.hashlib.sha1(
        "Ünïcode skin (pack)".encode()).hexdigest()[:10]


def test_a_named_skin_is_shown_when_not_rotating(host, tmp_path):
    h = host.Host()
    h.corpus = host.Corpus.load(_packs(tmp_path), "1280x800")
    h.selection = {"corpus": "All", "skin": "Thorens", "rotate": False}
    assert h.choose() == "Thorens"
    h.current = "Studio"
    assert h.after_selection() == "Thorens"


def test_rotating_deals_every_skin_once_the_first_too(host, tmp_path):
    """ADR-0195 C17 (George, 2026-12-09: the same first skin every time):
    the hidden Skin setting is not read, and a shuffled deck gives each
    skin of the type once before any comes again, never the one shown."""
    corpus = host.Corpus.load(_packs(tmp_path), "1280x800")
    pool = corpus.pool("All")
    firsts = set()
    for _ in range(60):
        h = host.Host()
        h.corpus = corpus
        h.selection = {"corpus": "All", "skin": "Thorens", "rotate": True}
        firsts.add(h.choose())
    assert len(firsts) > 1 and firsts <= set(pool)
    h = host.Host()
    h.corpus = corpus
    h.selection = {"corpus": "All", "rotate": True}
    dealt = []
    for _ in range(len(pool)):
        h.current = h.choose()
        dealt.append(h.current)
    assert sorted(dealt) == sorted(pool)
    assert h.choose() != h.current


def test_the_rotation_is_the_ticked_skins_of_the_type(host, tmp_path):
    """ADR-0195 C18: ticked skins of the type only; none of the type
    ticked, every skin of it; under All a type with none ticked is left
    out; not rotating, the ticks do not matter."""
    h = host.Host()
    h.corpus = host.Corpus.load(_packs(tmp_path), "1280x800")
    h.selection = {"corpus": "All", "rotate": True, "chosen": ["Thorens", "Studio"]}
    assert sorted(h.pool()) == ["Studio", "Thorens"]
    assert {h.choose() for _ in range(20)} <= {"Studio", "Thorens"}
    h.selection = {"corpus": "Turntables", "rotate": True, "chosen": ["Studio"]}
    assert h.pool() == h.corpus.pool("Turntables")
    h.selection = {"corpus": "All", "rotate": False, "chosen": ["Thorens"]}
    assert h.pool() == h.corpus.pool("All")


def test_a_settings_change_waits_for_the_next_track_when_rotating(host, tmp_path):
    h = host.Host()
    h.corpus = host.Corpus.load(_packs(tmp_path), "1280x800")
    h.selection = {"corpus": "All", "skin": "Thorens", "rotate": True}
    h.current = "Studio"
    assert h.after_selection() is None
    h.selection = {"corpus": "Turntables", "rotate": True}
    assert h.after_selection() in h.corpus.pool("Turntables")


def test_the_channel_greets_glass_and_passes_its_controls_to_the_core(host, monkeypatch):
    told = []
    monkeypatch.setattr(host, "tell_core", lambda path, body=None: told.append((path, body)))
    h = host.Host()
    h.nowplaying = {"title": "Aria", "transport": "playing", "muted": False,
                    "next": {"title": "Var. 1", "artist": "B", "album": "G"}}

    async def run():
        reader = asyncio.StreamReader()
        for line in ({"kind": "command", "name": "toggle"}, {"kind": "command", "name": "next"},
                     {"kind": "command", "name": "volume", "value": "toggle"}):
            reader.feed_data((json.dumps(line) + "\n").encode())
        reader.feed_eof()

        class Writer:
            def __init__(self):
                self.data = b""

            def write(self, data):
                self.data += data

            async def drain(self):
                pass

            def close(self):
                pass

        writer = Writer()
        await h.serve_channel(reader, writer)
        return [json.loads(line) for line in writer.data.decode().splitlines()]

    lines = asyncio.run(run())
    assert [line["kind"] for line in lines] == ["hello", "state", "queue", "power"]
    assert lines[0]["protocol"] == 1 and lines[1]["state"]["title"] == "Aria"
    assert [item["title"] for item in lines[2]["items"]] == ["Aria", "Var. 1"]
    assert told == [("/transport/pause", None), ("/transport/next", None), ("/volume/mute", {"muted": True})]


def test_every_control_a_theme_has_reaches_the_core(host, monkeypatch):
    """Glass's controls send play, pause, stop, seek, random and repeat as
    well as toggle, next, previous and the volume (its `controls` crate);
    each was dropped before, and a tap on it did nothing."""
    told, logged = [], []
    monkeypatch.setattr(host, "tell_core", lambda path, body=None: told.append((path, body)))
    monkeypatch.setattr(host, "log", logged.append)
    h = host.Host()
    h.nowplaying = {"transport": "paused", "muted": True}
    sent = [("toggle", None), ("play", None), ("pause", None), ("stop", None), ("next", None),
            ("previous", None), ("prev", None), ("volume", "toggle"), ("volume", 37.6),
            ("seek", 95), ("seek", 12.5), ("random", True), ("random", False),
            ("repeat", "all"), ("repeat", "single"), ("repeat", "off"),
            ("seek", -1), ("seek", True), ("volume", False), ("random", "yes"), ("repeat", ["all"]),
            ("meter", "Needles"), ("meter", "Bars")]

    async def run():
        for name, value in sent:
            message = {"kind": "command", "name": name}
            if value is not None:
                message["value"] = value
            await h.command(json.dumps(message).encode())
        await h.command(b"[1, 2]")
        await h.command(b'{"kind": "state"}')

    asyncio.run(run())
    assert told == [
        ("/transport/play", None), ("/transport/play", None), ("/transport/pause", None),
        ("/transport/pause", None), ("/transport/next", None), ("/transport/previous", None),
        ("/transport/previous", None), ("/volume/mute", {"muted": False}), ("/volume", {"percent": 38}),
        ("/transport/seek", {"position": 95}), ("/transport/seek", {"position": 12.5}),
        ("/transport/shuffle", {"on": True}), ("/transport/shuffle", {"on": False}),
        ("/transport/repeat", {"mode": "all"}), ("/transport/repeat", {"mode": "one"}),
        ("/transport/repeat", {"mode": "off"}),
    ]
    # Malformed values and unknown commands are dropped, each name logged once.
    assert [line for line in logged if "not passed on" in line] == [
        f"a theme's command {name!r} not passed on (unknown, or its value)"
        for name in ("seek", "volume", "random", "repeat", "meter")]


def test_fanart_is_the_core_s_photos_for_the_artist_playing(host):
    h = host.Host()
    h.nowplaying = {"artist": "Bach Ensemble", "fanart": ["/var/cache/gexis-core/fanart/1.jpg"]}

    async def ask(artist):
        body = json.dumps({"endpoint": "glass_artistfanart", "data": {"artist": artist}}).encode()
        reader = asyncio.StreamReader()
        reader.feed_data(b"POST /api/v1/pluginEndpoint HTTP/1.1\r\nContent-Length: "
                         + str(len(body)).encode() + b"\r\n\r\n" + body)
        reader.feed_eof()

        class Writer:
            data = b""

            def write(self, data):
                Writer.data += data

            async def drain(self):
                pass

            def close(self):
                pass

        Writer.data = b""
        await h.serve_player(reader, Writer())
        return json.loads(Writer.data.split(b"\r\n\r\n", 1)[1])["data"]

    answer = asyncio.run(ask("Bach Ensemble"))
    assert answer["success"] and answer["images"] == ["/var/cache/gexis-core/fanart/1.jpg"]
    assert answer["interval_ms"] == 20000 and answer["transition_ms"] == 1000
    assert asyncio.run(ask("Someone else"))["images"] == []


def test_a_skin_in_another_set_comes_without_a_fade(host, tmp_path):
    """George, 2026-12-09: the visualiser stopped for a second at each track.
    The Glass that takes over from another shows at once; only the first
    after the screen comes up fades in."""
    base = _packs(tmp_path)
    h = host.Host()
    h.corpus = host.Corpus.load(base, "1280x800")
    h.write_config("Needles", fade=False)
    meter = (tmp_path / "run" / "meter.txt").read_text()
    assert "start.animation = False\n" in meter and "transition.type = none\n" in meter
    h.write_config("Needles")
    meter = (tmp_path / "run" / "meter.txt").read_text()
    assert "start.animation = True\n" in meter and "transition.type = fade\n" in meter


def test_only_glass_s_own_windows_are_counted(host, monkeypatch):
    async def listed(*args):
        return 0, "glass: Glass\nchromium: A song called Glass\nglass: Glass\n"
    monkeypatch.setattr(host, "wlrctl", listed)
    assert asyncio.run(host.windows()) == 2


def test_the_last_glass_is_ended_outright_and_the_flag_stands(host, tmp_path, monkeypatch):
    """sofapi, 2026-12-09: asked to stop, the old Glass left as a Glass
    leaves - taking down the run flag the new one shares, which then left
    too. It is killed instead, and the flag stood up again."""
    async def two():
        return 2

    async def quiet(*args):
        return 0, ""

    monkeypatch.setattr(host, "windows", two)
    monkeypatch.setattr(host, "wlrctl", quiet)

    class Old:
        returncode = None
        signals = []

        def kill(self):
            self.signals.append("kill")
            self.returncode = -9

        def terminate(self):
            self.signals.append("term")

        async def wait(self):
            return self.returncode

    old = Old()
    asyncio.run(host.Host().take_over(old))
    assert old.signals == ["kill"] and (tmp_path / "glass_running").exists()
