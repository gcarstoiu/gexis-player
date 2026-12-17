#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""**The visualiser's host** (ADR-0195): runs foonerd's Glass for the Peppy
screen, in the place of the PeppyMeter driver it replaces. It does for the
display what Glass's own Volumio plugin does there - the configuration, the
tap's demand, the player's state, start and stop - from the files the core
already writes for the screen:

- `/run/gexis/visualiser-shown` (`1` or `0`): Glass runs while it says 1,
  and is asked to leave when it says 0. Glass starts in a third of a second
  (Finding 133), so nothing runs while the screen is down.
- `/run/gexis/visualisation.json` (ADR-0051): which skins, which one, and
  whether it changes with the track.
- `/run/gexis/nowplaying.json`: the player's state, served to Glass over
  its channel (protocol 1, the wiki's *Contracts*).
- the core's engine file (`ENGINE_CONFIG`): the pack, the screen, the
  needle's smoothing (ADR-0058, ADR-0111).
- `/run/gexis/attenuation`, `meter-gain`, `meter-follow` (ADR-0146): the
  needles follow the volume through Glass's live gain.

A touch that ends Glass is reported to the core, as the driver's touches
were (ADR-0170's token); a theme's own controls reach the core's transport.
Only the standard library: it runs on the image's own python3.
"""
from __future__ import annotations

import asyncio
import configparser
import functools
import hashlib
import json
import os
import random
import signal
import sys
import time
import urllib.request
from pathlib import Path

GLASS = Path(os.environ.get("GEXIS_GLASS", "/opt/gexis-glass/bin/glass"))
GLASS_HOME = Path(os.environ.get("GEXIS_GLASS_HOME", "/opt/gexis-glass/home"))
#: Where this host keeps what it writes for Glass: the kiosk user's own.
RUN = Path(os.environ.get("GEXIS_GLASS_RUN", "/run/user/1000/gexis-glass"))
SHOWN = Path("/run/gexis/visualiser-shown")
SELECTION = Path("/run/gexis/visualisation.json")
NOWPLAYING = Path("/run/gexis/nowplaying.json")
ENGINE_CONFIG = Path("/opt/gexis-peppy/peppymeter/config.txt")
ATTENUATION = Path("/run/gexis/attenuation")
METER_GAIN = Path("/run/gexis/meter-gain")
METER_FOLLOW = Path("/run/gexis/meter-follow")
PANEL_TOKEN = Path("/run/gexis/panel-token")
CORE = os.environ.get("GEXIS_CORE_URL", "http://127.0.0.1:8090")
#: The tap's demand, beside its rings (evotap reads it once a second).
DEMAND = Path("/dev/shm/evotap.demand")
#: Glass's run flag: it leaves within half a second of its going.
RUN_FLAG = Path("/tmp/glass_running")
#: Glass's window title, which the core raises by (peppy.WINDOW_TITLE).
WINDOW_TITLE = "Glass"
#: Where Glass asks "the player" for fanart, as on Volumio.
PLAYER_PORT = 3000
TICK_S = 0.1
#: A Glass that ends on its own this many times a minute is left down.
MOST_RESTARTS = 3
#: A theme's repeat button cycles Glass's words; the core's modes for them.
REPEAT_MODES = {"off": "off", "all": "all", "single": "one", "one": "one"}

METERS, SPECTRUM, BOTH, TURNTABLE, TAPE, FANART = "meters", "spectrum", "both", "turntable", "tape", "fanart"
ALL = "All"
CORPUS = {
    "Meters": (METERS,),
    "Spectrum": (SPECTRUM,),
    "Meters and spectrum": (BOTH,),
    "Turntables": (TURNTABLE,),
    "Tapes": (TAPE,),
    "Fanart": (FANART,),
    ALL: (METERS, SPECTRUM, BOTH, TURNTABLE, TAPE),
    "Random": (METERS, SPECTRUM, BOTH, TURNTABLE, TAPE),
}
#: The bar count's tolerance (George, 2026-10-08), as the driver had it.
MARGIN_TOLERANCE_PX = 6
#: The bars a skin of the previous engine draws at most: the band count the
#: old pipe carried, so a skin keeps the bars it had.
MOST_BARS = 30


def log(message: str) -> None:
    print(f"glass-host: {message}", flush=True)


# --- skins ---------------------------------------------------------------

def kind_of(skin: dict[str, str]) -> str:
    """What a skin shows, from what it declares (the driver's rule)."""
    if any(key.startswith(("vinyl.", "tonearm.")) for key in skin):
        return TURNTABLE
    if any(key.startswith("reel.") for key in skin):
        return TAPE
    if skin.get("spectrum.visible", "False").strip().lower() != "true":
        return METERS
    return BOTH if skin.get("meter.visible", "True").strip().lower() != "false" else SPECTRUM


def sections(path: Path) -> dict[str, dict[str, str]]:
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        parser.read(path, encoding="utf-8")
    except (configparser.Error, UnicodeDecodeError) as exc:
        log(f"{path} unreadable: {exc}")
        return {}
    return {name: dict(parser[name]) for name in parser.sections() if name != "current"}


class Corpus:
    """Every skin of the pack this screen uses, and the theme each is in:
    `(base folder, meter folder)`, Glass's two keys for it. The configured
    pack first, then the rest of the size's packs in name order; a name two
    packs share is the first's (the driver's `load_corpus`)."""

    def __init__(self) -> None:
        self.skins: dict[str, dict[str, str]] = {}
        self.theme: dict[str, tuple[Path, str]] = {}

    @classmethod
    def load(cls, base_folder: Path, meter_folder: str) -> "Corpus":
        corpus = cls()
        pack = base_folder.parent
        root = pack.parent
        others = sorted(p for p in root.iterdir() if p.is_dir() and p != pack) if root.is_dir() else []
        # Both folders, as the driver and the core read them: Gelo5's
        # meters-and-spectrum set keeps its meters.txt beside its spectrum.
        for where in [pack, *others]:
            for templates in ("templates", "templates_spectrum"):
                directory = where / templates / meter_folder
                for name, options in sections(directory / "meters.txt").items():
                    if name not in corpus.skins:
                        corpus.skins[name] = options
                        corpus.theme[name] = (where / templates, meter_folder)
        return corpus

    def pool(self, corpus_word: str) -> list[str]:
        wanted = CORPUS.get(corpus_word) or CORPUS[ALL]
        if wanted == (FANART,):
            chosen = [n for n, s in self.skins.items() if s.get("fanart.pos")]
        else:
            chosen = [n for n, s in self.skins.items() if kind_of(s) in wanted]
        return chosen or list(self.skins)


def png_width(path: Path) -> int | None:
    try:
        header = path.read_bytes()[:24]
    except OSError:
        return None
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return int.from_bytes(header[16:20], "big")


def spectrum_bars(spectrum_dir: Path, section: str) -> int | None:
    """The bars a spectrum section of the previous engine draws: what fits
    its own background, the last bar no nearer the right edge than the first
    is to the left, less the tolerance; at most `MOST_BARS` (the driver's
    `spectrum_bars`, George 2026-09-23 and 2026-10-08)."""
    values = sections(spectrum_dir / "spectrum.txt").get(section)
    if not values:
        return None
    try:
        width, gap, origin = int(values["bar.width"]), int(values["bar.gap"]), int(values["origin.x"])
    except (KeyError, ValueError):
        return None
    area = png_width(spectrum_dir / values.get("bgr.filename", ""))
    if not area:
        return None
    room = (area - 2 * origin + gap + MARGIN_TOLERANCE_PX) // (width + gap)
    return min(room, MOST_BARS) if room > 0 else None


def bins_for_legacy(bars: int) -> int:
    """The bank a skin of the previous engine is measured at: its bar count
    rounded up to 32, 64, 128 or 256 (Glass's plugin, `binsForLegacy`)."""
    return next((n for n in (32, 64, 128, 256) if n >= bars), 256)


def demand_for(skin: dict[str, str], spectrum_dir: Path, bars: int | None) -> dict:
    """What the tap measures for the skin on show: its named spectrum
    sections' most bands, the channels they ask for, the first scale, the
    longest window - Glass's plugin's rule, over the sections this skin
    draws rather than the whole file; a skin of the previous engine at its
    bar count. Without a spectrum, the smallest bank: the needles need only
    the peak."""
    names = [n.strip() for n in skin.get("spectrum.name", "").split(",") if n.strip()]
    if skin.get("spectrum.visible", "False").strip().lower() != "true" or not names:
        return {"bins": 32, "channels": 2, "scale": "log", "window": 0, "ahead_ms": 0}
    all_sections = sections(spectrum_dir / "spectrum.txt")
    bins, channels, scale, window, named = 0, 0, "", 0, False
    for name in names:
        section = all_sections.get(name, {})
        for key, read in (("bins", int), ("channels", int), ("window", int)):
            try:
                value = read(section.get(key, ""))
            except ValueError:
                continue
            if key == "bins" and value > 0:
                bins, named = max(bins, value), True
            elif key == "channels" and value in (1, 2):
                channels, named = max(channels, value), True
            elif key == "window" and value > 0:
                window, named = max(window, value), True
        if section.get("channel", "").strip().lower() in ("left", "right", "l", "r"):
            channels, named = 2, True
        word = section.get("scale", "").strip().lower()
        if not scale and word in ("log", "mel", "linear"):
            scale, named = word, True
    if not named:
        bins = bins_for_legacy(bars or MOST_BARS)
    return {"bins": min(256, max(1, bins or 256)), "channels": channels or 2,
            "scale": scale or "log", "window": window or 0, "ahead_ms": 0}


# --- what the core writes ------------------------------------------------

def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def read_number(path: Path, default: float = 0.0) -> float:
    try:
        return float(path.read_text().strip())
    except (OSError, ValueError):
        return default


def engine() -> dict:
    """The core's engine file: the pack, the screen, the smoothing."""
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        parser.read(ENGINE_CONFIG)
        current = parser["current"]
    except (configparser.Error, KeyError):
        return {}
    return dict(current)


def needle_gain_db() -> float:
    """The needles' gain (ADR-0146): the Gain row, less the share of the
    volume's cut the needles follow. The cut is a positive dB (`volume.py`),
    the follow a share of it (`meters.read_needle_follow`)."""
    follow = read_number(METER_FOLLOW, 0.5)
    return read_number(METER_GAIN) - read_number(ATTENUATION) * max(0.0, min(1.0, follow))


#: ADR-0195 C16: the skins' format badge. LMS's file types (its tag `o`) as
#: Glass's keys; Glass draws the skin's own icon for the key, else its label.
LMS_TYPES = {
    "flc": "flac", "mp3": "mp3", "aif": "aiff", "alc": "alac", "aac": "aac",
    "mp4": "m4a", "ogg": "ogg", "ops": "opus", "wav": "wav", "wma": "wma",
    "wmal": "wma", "wmap": "wma", "dsf": "dsd", "dff": "dsd", "ape": "ape",
    "wvp": "wv", "spt": "spotify",
}
#: The other sources, by the name the core gives them.
SOURCE_TYPES = {"spotify": "spotify", "bluetooth": "bluetooth", "airplay": "airplay",
                "radio": "radio", "roon": "roon"}


def mark_type(key: str, skin: str, icons: Path) -> str:
    """**A source's badge is its renderer's mark** (ADR-0195 C23): the pack
    draws each skin its own picture of each source's mark, the size of its
    badge box, named for the skin (`badges.mark_name`); the badge's type is
    that name when the picture is there, else the source as before."""
    if key not in SOURCE_TYPES.values():
        return key
    name = f"{key}_{hashlib.sha1(skin.encode('utf-8', 'surrogateescape')).hexdigest()[:10]}"
    return name if (icons / f"{name}.png").is_file() else key


def track_type(np: dict) -> str:
    """The badge's key: the file's format for LMS, the source for the
    others - for a plugin standing in for one, the source it stands for
    (`kind`); empty for anything outside the two lists."""
    source = np.get("kind") or np.get("source") or ""
    if source == "lms":
        return LMS_TYPES.get(str(np.get("file_type") or "").lower(), "")
    return SOURCE_TYPES.get(source, "")


#: Glass's sizes for a style without `font.size.<style>`, and its faces.
STYLE_SIZES = {"light": 30, "regular": 35, "bold": 40, "italic": 35, "digi": 40}
STYLE_FACES = {"light": "PeppyFont-Light.ttf", "regular": "PeppyFont-Regular.ttf",
               "bold": "PeppyFont-Bold.ttf", "italic": "PeppyFont-Italic.ttf",
               "digi": "DSEG7Classic-Italic.ttf"}


def rate_fits(options: dict, folder: Path | None, line: str) -> bool:
    """**Whether the sample-rate line fits its box** (ADR-0195 C20): the box
    the skin gives the line, which Glass cuts at, measured in the line's own
    type with Glass's fonts. No box of its own, or no way to measure: it
    fits (Glass never cuts a line without one)."""
    try:
        box = int(options.get("playinfo.samplerate.maxwidth", "0") or 0)
    except ValueError:
        box = 0
    if box <= 0 or not line:
        return True
    parts = [p.strip().lower() for p in str(options.get("playinfo.samplerate.pos", "")).split(",")]
    style = parts[2] if len(parts) > 2 and parts[2] in STYLE_FACES else "light"
    try:
        size = int(options.get("playinfo.samplerate.fontsize") or options.get(f"font.size.{style}")
                   or STYLE_SIZES[style])
    except ValueError:
        size = STYLE_SIZES[style]
    own = str(options.get("playinfo.samplerate.font") or "").strip()
    face = GLASS_HOME / "fonts" / STYLE_FACES[style]
    if own:
        for candidate in (Path(own), (folder / own) if folder else None):
            if candidate is not None and candidate.is_file():
                face = candidate
                break
    return _width(str(face), size, line) <= box


@functools.lru_cache(maxsize=512)
def _width(face: str, size: int, line: str) -> float:
    try:
        from PIL import ImageFont
        return ImageFont.truetype(face, max(1, size)).getlength(line)
    except (ImportError, OSError, ValueError):
        return 0.0


def state_for_glass(np: dict) -> dict:
    """`nowplaying.json` as the Volumio state Glass reads (`NowPlaying::
    from_value`): status, the texts, seek in ms, the rate and depth as
    Volumio words them, the volume, the play modes and the badge's type."""
    transport = np.get("transport")
    status = {"playing": "play", "paused": "pause"}.get(transport or "", "stop")
    art = np.get("artwork") or ""
    if art.startswith("/"):
        art = CORE + art
    rate = np.get("sample_rate")
    depth = np.get("bit_depth")
    repeat = np.get("repeat")
    position = np.get("position")
    written = np.get("written_at")
    if status == "play" and isinstance(position, (int, float)) and isinstance(written, (int, float)):
        position = position + max(0.0, time.time() - written)
    duration = np.get("duration") or 0
    if duration and isinstance(position, (int, float)):
        position = min(position, duration)
    return {
        "status": status,
        "title": np.get("title") or "",
        "artist": np.get("artist") or "",
        "album": np.get("album") or "",
        "albumart": art,
        "seek": round((position or 0) * 1000),
        "duration": round(duration),
        "samplerate": f"{rate / 1000:g} kHz" if rate else "",
        "bitdepth": f"{depth} bit" if depth else "",
        "volume": np.get("volume") if np.get("volume") is not None else 0,
        "mute": bool(np.get("muted")),
        "random": bool(np.get("shuffle")),
        "repeat": repeat in ("all", "one"),
        "repeatSingle": repeat == "one",
        "service": np.get("source") or "",
        "trackType": track_type(np) if status != "stop" else "",
        "uri": "",
    }


def queue_for_glass(np: dict) -> list[dict]:
    """The playing track and the next, for the next-track rows."""
    items = [{"title": np.get("title") or "", "artist": np.get("artist") or "",
              "album": np.get("album") or "", "duration": round(np.get("duration") or 0)}]
    nxt = np.get("next")
    if isinstance(nxt, dict):
        items.append({"title": nxt.get("title") or "", "artist": nxt.get("artist") or "",
                      "album": nxt.get("album") or "", "duration": 0})
    return items


def track_key(np: dict) -> tuple:
    return (np.get("source"), np.get("title"), np.get("artist"), np.get("album"))


def write_whole(path: Path, text: str) -> None:
    part = path.with_name(path.name + ".part")
    part.write_text(text)
    os.replace(part, path)


# --- the core ------------------------------------------------------------

def tell_core(path: str, body: dict | None = None) -> None:
    """A POST to the core as the panel, with this boot's token (ADR-0170)."""
    headers = {"Content-Type": "application/json"}
    try:
        headers["X-Gexis-Panel"] = PANEL_TOKEN.read_text().strip()
    except OSError:
        pass
    data = json.dumps(body).encode() if body is not None else b""
    request = urllib.request.Request(CORE + path, data=data, method="POST", headers=headers)
    try:
        urllib.request.urlopen(request, timeout=3).close()
    except Exception as exc:  # noqa: BLE001 - never fatal: the screen goes on
        log(f"{path} not told: {exc}")


# --- Glass ---------------------------------------------------------------

class Host:
    def __init__(self) -> None:
        self.selection: dict = {}
        self.selection_stamp: int | None = None
        self.engine: dict = {}
        self.corpus = Corpus()
        self.nowplaying: dict = {}
        self.nowplaying_stamp: int | None = None
        self.track: tuple | None = None
        self.current: str | None = None
        self.process: asyncio.subprocess.Process | None = None
        self.leaving_since: float | None = None
        self.restarts: list[float] = []
        self.clients: set[asyncio.StreamWriter] = set()
        self.gain: float | None = None
        #: Dismissed by a touch, until the screen's flag goes down.
        self.held = False
        #: The rotation's deck (ADR-0195 C17): what has not been shown yet.
        self.unseen: list[str] = []
        #: Commands from a theme with no counterpart, each logged once.
        self.unknown: set = set()

    # -- inputs

    def load(self) -> None:
        self.engine = engine()
        base = self.engine.get("base.folder")
        folder = self.engine.get("meter.folder", "")
        self.corpus = Corpus.load(Path(base), folder) if base and folder else Corpus()
        log(f"{len(self.corpus.skins)} skins in {base}/{folder}")

    def read_selection(self) -> bool:
        try:
            stamp = SELECTION.stat().st_mtime_ns
        except OSError:
            return False
        if stamp == self.selection_stamp:
            return False
        self.selection_stamp = stamp
        was = self.selection
        self.selection = read_json(SELECTION)
        return was != self.selection

    def read_nowplaying(self) -> bool:
        try:
            stamp = NOWPLAYING.stat().st_mtime_ns
        except OSError:
            return False
        if stamp == self.nowplaying_stamp:
            return False
        self.nowplaying_stamp = stamp
        self.nowplaying = read_json(NOWPLAYING)
        return True

    @staticmethod
    def shown() -> bool:
        try:
            return SHOWN.read_text().strip() == "1"
        except OSError:
            return False

    # -- choosing

    def rotating(self) -> bool:
        return self.selection.get("rotate") is not False

    def pool(self) -> list[str]:
        """The skin type's skins; rotating, those of them ticked in *Skins
        in rotation*, unless none is (ADR-0195 C18)."""
        pool = self.corpus.pool(str(self.selection.get("corpus") or ALL))
        if not self.rotating():
            return pool
        chosen = set(self.selection.get("chosen") or ())
        return [n for n in pool if n in chosen] or pool

    def choose(self) -> str | None:
        """The skin to show (ADR-0195 C17). Rotating, the first one too: a
        shuffled deck of the type's skins, each once before any comes
        again, never the one on the screen - the *Skin* setting, hidden
        while rotating, is not read. Not rotating: the skin it names, else
        the one on the screen, else one at random."""
        pool = self.pool()
        if not self.rotating():
            named = self.selection.get("skin")
            if named in self.corpus.skins:
                return named
            if self.current in pool:
                return self.current
            return random.choice(pool) if pool else None
        if not pool:
            return None
        self.unseen = [n for n in self.unseen if n in pool and n != self.current]
        if not self.unseen:
            self.unseen = [n for n in pool if n != self.current] or list(pool)
        return self.unseen.pop(random.randrange(len(self.unseen)))

    def after_selection(self) -> str | None:
        """A settings change while Glass shows: the named skin at once when
        not rotating; rotating, nothing until the next track, unless the
        skin on the screen has left the type."""
        if not self.rotating():
            named = self.selection.get("skin")
            return named if named in self.corpus.skins and named != self.current else None
        return None if self.current in self.pool() else self.choose()

    # -- what Glass reads

    def write_config(self, skin: str, *, fade: bool = True) -> None:
        RUN.mkdir(parents=True, exist_ok=True)
        base, folder = self.corpus.theme[skin]
        options = self.corpus.skins[skin]
        spectrum_dir = base.parent / "templates_spectrum" / folder
        names = [n.strip() for n in options.get("spectrum.name", "").split(",") if n.strip()]
        bars = spectrum_bars(spectrum_dir, names[0]) if names else None
        width = self.engine.get("screen.width", "")
        height = self.engine.get("screen.height", "")
        try:
            smooth = int(self.engine.get("smooth.buffer.size", "6"))
        except ValueError:
            smooth = 6
        smooth_turning = self.selection.get("smooth") is True
        rpm = float(self.selection.get("record_rpm") or 33.0)
        # *Animate turntables and tapes* off: Glass has no still, so the
        # slowest it turns - four redraws a second at a tenth of the speed.
        moving = self.selection.get("motion") is not False
        quality = ("custom" if smooth_turning else "medium") if moving else "custom"
        fps = 25 if moving else 4
        vinyl = max(0.1, min(5.0, rpm / 33.0)) if moving else 0.1
        spool = 1 if moving else 0.1
        # The badge as a picture in every skin (ADR-0195 C23): a source's
        # mark; a format with no picture of its own still shows as its text.
        meter = f"""[current]
meter = {skin}
random.change.title = False
random.meter.interval = 0
base.folder = {base}
meter.folder = {folder}
screen.width = {width}
screen.height = {height}
position.type = center
screen.backdrop = color
screen.driver = wayland
screen.pointer.shown = False
frame.rate = 30
exit.on.touch = True
stop.display.on.touch = True
touch.interactive = theme
start.animation = {"True" if fade else "False"}
transition.type = {"fade" if fade else "none"}
transition.duration = 0.5
font.light = builtin
font.regular = builtin
font.bold = builtin
font.italic = builtin
playinfo.type.mode = icon
scrolling.mode = default
queue.mode = track
rotation.quality = {quality}
rotation.fps = {fps}
rotation.speed = {vinyl:.2f}
spool.left.speed = {spool}
spool.right.speed = {spool}
spool.adaptive = {"true" if moving else "false"}
remote.server.enabled = false
use.logging = False

[data.source]
smooth.buffer.size = {max(0, smooth)}
volume.gain.db.source = {RUN / "gain-db"}
"""
        spectrum = f"""[current]
spectrum = {names[0] if names else ""}
base.folder = {base.parent / "templates_spectrum"}
spectrum.folder = {folder}
size = {bars or MOST_BARS}
max.value = 100
frame.rate = 30
exit.on.touch = True
"""
        write_whole(RUN / "meter.txt", meter)
        write_whole(RUN / "spectrum.txt", spectrum)
        demand = demand_for(options, spectrum_dir, bars)
        try:
            write_whole(DEMAND, json.dumps(demand))
        except OSError as exc:
            log(f"demand not written: {exc}")
        self.write_gain()

    def write_gain(self) -> None:
        gain = round(needle_gain_db(), 2)
        if gain != self.gain:
            try:
                RUN.mkdir(parents=True, exist_ok=True)
                write_whole(RUN / "gain-db", f"{gain}\n")
                self.gain = gain
            except OSError as exc:
                log(f"gain not written: {exc}")

    # -- the process

    async def start(self, skin: str, *, fade: bool = True) -> None:
        self.write_config(skin, fade=fade)
        self.current = skin
        dismiss = RUN / "dismissed"
        dismiss.unlink(missing_ok=True)
        env = {
            **os.environ,
            "GLASS_HOME": str(GLASS_HOME),
            "GLASS_CONFIG": str(RUN / "meter.txt"),
            "GLASS_CHANNEL": str(RUN / "channel"),
            "GLASS_DISMISS_FILE": str(dismiss),
            "SDL_VIDEODRIVER": "wayland",
        }
        self.process = await asyncio.create_subprocess_exec(str(GLASS), env=env)
        self.leaving_since = None
        log(f"started {skin} (pid {self.process.pid})")

    def ask_to_leave(self) -> None:
        if self.process is None or self.leaving_since is not None:
            return
        self.leaving_since = time.monotonic()
        RUN_FLAG.unlink(missing_ok=True)

    async def reap(self) -> str | None:
        """What became of Glass: None while it runs; `dismissed`, `asked` or
        `ended` once it has gone."""
        if self.process is None:
            return None
        if self.process.returncode is None:
            if self.leaving_since is not None and time.monotonic() - self.leaving_since > 3:
                self.process.terminate()
            if self.leaving_since is not None and time.monotonic() - self.leaving_since > 6:
                self.process.kill()
            return None
        asked = self.leaving_since is not None
        self.process = None
        self.leaving_since = None
        try:
            dismissed = (RUN / "dismissed").read_text().strip() == "1"
        except OSError:
            dismissed = False
        return "dismissed" if dismissed else "asked" if asked else "ended"

    # -- the channel

    def line(self, value: dict) -> bytes:
        return (json.dumps(value, separators=(",", ":")) + "\n").encode()

    async def serve_channel(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.clients.add(writer)
        try:
            writer.write(self.line({"kind": "hello", "protocol": 1, "plugin": "gexis"}))
            writer.write(self.line({"kind": "state", "state": self.state()}))
            writer.write(self.line({"kind": "queue", "items": queue_for_glass(self.nowplaying)}))
            writer.write(self.line({"kind": "power", "standby": False}))
            await writer.drain()
            while line := await reader.readline():
                await self.command(line)
        except (ConnectionError, OSError):
            pass
        finally:
            self.clients.discard(writer)
            writer.close()

    async def command(self, line: bytes) -> None:
        """A theme's controls ask the player through the channel; the core's
        transport answers, as the panel's buttons do. A command the source
        cannot take is the core's to refuse."""
        try:
            message = json.loads(line)
        except ValueError:
            return
        if not isinstance(message, dict) or message.get("kind") != "command":
            return
        name, value = message.get("name"), message.get("value")
        call = self.core_call(name, value)
        if call is None:
            if isinstance(name, str) and name not in self.unknown:
                self.unknown.add(name)
                log(f"a theme's command {name!r} not passed on (unknown, or its value)")
            return
        await asyncio.get_running_loop().run_in_executor(None, tell_core, *call)

    def core_call(self, name, value) -> tuple[str, dict | None] | None:
        """The core's call for each command Glass's controls send (its
        `controls` crate): toggle, play, pause, stop, next, previous, the
        volume or mute, seek in seconds, random and repeat. The core has no
        stop: a theme's stop pauses. A theme's meter arrows and exit button
        Glass handles itself."""
        number = isinstance(value, (int, float)) and not isinstance(value, bool)
        if name == "toggle":
            playing = self.nowplaying.get("transport") == "playing"
            return f"/transport/{'pause' if playing else 'play'}", None
        if name in ("play", "pause", "next"):
            return f"/transport/{name}", None
        if name == "stop":
            return "/transport/pause", None
        if name in ("previous", "prev"):
            return "/transport/previous", None
        if name == "volume" and value == "toggle":
            return "/volume/mute", {"muted": not self.nowplaying.get("muted")}
        if name == "volume" and number:
            return "/volume", {"percent": max(0, min(100, round(value)))}
        if name == "seek" and number and value >= 0:
            return "/transport/seek", {"position": value}
        if name == "random" and isinstance(value, bool):
            return "/transport/shuffle", {"on": value}
        if name == "repeat" and isinstance(value, str) and value in REPEAT_MODES:
            return "/transport/repeat", {"mode": REPEAT_MODES[value]}
        return None

    def state(self) -> dict:
        """The player's state for Glass, the sample-rate line fitted to the
        skin on the screen (ADR-0195 C20): without the bit depth when the
        whole line does not fit the box the skin gives it; a source's badge
        the skin's own picture of its mark (C23)."""
        state = state_for_glass(self.nowplaying)
        options = self.corpus.skins.get(self.current or "")
        if options:
            base, folder = self.corpus.theme[self.current]
            if state.get("bitdepth"):
                line = f"{state['samplerate']} {state['bitdepth']}".strip()
                if not rate_fits(options, base / folder, line):
                    state["bitdepth"] = ""
            if state.get("trackType"):
                state["trackType"] = mark_type(state["trackType"], self.current, base / folder / "format-icons")
        return state

    async def broadcast(self) -> None:
        if not self.clients:
            return
        payload = self.line({"kind": "state", "state": self.state()})
        payload += self.line({"kind": "queue", "items": queue_for_glass(self.nowplaying)})
        for writer in list(self.clients):
            try:
                writer.write(payload)
                await writer.drain()
            except (ConnectionError, OSError):
                self.clients.discard(writer)

    async def show_meter(self, name: str) -> None:
        for writer in list(self.clients):
            try:
                writer.write(self.line({"kind": "show", "meter": name}))
                await writer.drain()
            except (ConnectionError, OSError):
                self.clients.discard(writer)

    # -- "the player", for fanart

    async def serve_player(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """The one question Glass asks the player itself: an artist's fanart
        (`glass_artistfanart`). The answer is the photos the core keeps for
        the artist playing (ADR-0112), 20 s each with a 1 s fade."""
        try:
            head = await reader.readuntil(b"\r\n\r\n")
            length = 0
            for header in head.split(b"\r\n"):
                if header.lower().startswith(b"content-length:"):
                    length = int(header.split(b":", 1)[1].strip() or 0)
            body = await reader.readexactly(length) if length else b""
            images: list[str] = []
            try:
                asked = json.loads(body or b"{}").get("data", {}).get("artist", "")
            except (ValueError, AttributeError):
                asked = ""
            if asked and asked == self.nowplaying.get("artist"):
                images = [p for p in self.nowplaying.get("fanart") or [] if isinstance(p, str)]
            answer = json.dumps({"success": True, "data": {
                "success": bool(images), "images": images, "interval_ms": 20000,
                "transition": "fade", "transition_ms": 1000, "order": "sequential"}}).encode()
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                         + f"Content-Length: {len(answer)}\r\nConnection: close\r\n\r\n".encode() + answer)
            await writer.drain()
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionError, ValueError, OSError):
            pass
        finally:
            writer.close()

    # -- the loop

    async def run(self) -> None:
        RUN.mkdir(parents=True, exist_ok=True)
        channel = RUN / "channel"
        channel.unlink(missing_ok=True)
        await asyncio.start_unix_server(self.serve_channel, path=str(channel))
        try:
            await asyncio.start_server(self.serve_player, "127.0.0.1", PLAYER_PORT)
        except OSError as exc:
            log(f"no fanart answers: port {PLAYER_PORT} taken ({exc})")
        self.load()
        self.read_selection()
        self.read_nowplaying()
        self.track = track_key(self.nowplaying)
        while True:
            selection_changed = self.read_selection()
            if self.read_nowplaying():
                await self.broadcast()
                track = track_key(self.nowplaying)
                if track != self.track:
                    self.track = track
                    if self.process is not None and self.selection.get("rotate") is not False:
                        await self.rotate()
            self.write_gain()
            shown = self.shown()
            outcome = await self.reap()
            if outcome == "dismissed":
                # A touch ended it: the core lowers the screen, and until the
                # flag says 0 nothing starts again over the person's touch.
                log("dismissed by a touch")
                self.held = True
                await asyncio.get_running_loop().run_in_executor(None, tell_core, "/touch", None)
            elif outcome == "ended" and shown:
                now = time.monotonic()
                self.restarts = [t for t in self.restarts if now - t < 60] + [now]
                log(f"Glass ended on its own ({len(self.restarts)} in the last minute)")
            if not shown:
                self.held = False
                self.restarts = []
                self.ask_to_leave()
            elif self.process is None:
                if not self.held and len(self.restarts) < MOST_RESTARTS:
                    skin = self.choose()
                    if skin:
                        await self.start(skin)
            elif selection_changed:
                await self.switch(self.after_selection())
            await asyncio.sleep(TICK_S)

    async def switch(self, skin: str | None) -> None:
        """Another skin while Glass shows: in the same theme, by the channel;
        in another, Glass again with the new theme (a third of a second)."""
        if not skin or skin == self.current or self.process is None:
            return
        if self.corpus.theme.get(skin) == self.corpus.theme.get(self.current or ""):
            self.write_config(skin)
            self.current = skin
            await self.show_meter(skin)
            # The line fitted to the new skin's box (C20).
            await self.broadcast()
            log(f"showing {skin}")
            return
        # **No gap between two skins** (George, 2026-12-09: the visualiser
        # stopped for a second at each track). The new Glass starts while
        # the old one still shows, without a fade; the old one goes once the
        # new window is there. The run flag is the two Glasses' one file: a
        # Glass that leaves takes it down - asked to stop, SDL makes even a
        # TERM a leaving, and the new one followed it within half a second
        # (sofapi, 2026-12-09) - so the old one is ended outright, and the
        # flag stood up again behind it.
        old = self.process
        self.process = None
        await self.start(skin, fade=False)
        await self.take_over(old)

    async def take_over(self, old: asyncio.subprocess.Process) -> None:
        """Wait for the new window (two of Glass's, at most 3 s), end the old
        process, then full screen and focus on what is left, as the core's
        raise does."""
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and await windows() < 2:
            await asyncio.sleep(0.05)
        if old.returncode is None:
            old.kill()
            await old.wait()
        try:
            RUN_FLAG.touch()
        except OSError as exc:
            log(f"run flag not stood up again: {exc}")
        for action in ("fullscreen", "focus"):
            await wlrctl("toplevel", action, f"title:{WINDOW_TITLE}")

    async def rotate(self) -> None:
        await self.switch(self.choose())


async def wlrctl(*args: str) -> tuple[int, str]:
    """The compositor's tool, as the kiosk's user in its session."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "wlrctl", *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(proc.communicate(), 3)
        return proc.returncode or 0, out.decode(errors="replace")
    except (OSError, asyncio.TimeoutError):
        return 1, ""


async def windows() -> int:
    """How many of Glass's windows the compositor has."""
    code, out = await wlrctl("toplevel", "list")
    # Lines read `app_id: title`; the title alone is compared, whole.
    titles = (line.split(": ", 1)[-1].strip() for line in out.splitlines())
    return sum(1 for title in titles if title == WINDOW_TITLE) if code == 0 else 0


def main() -> int:
    if not GLASS.is_file():
        log(f"{GLASS} is not installed: nothing to show")
        return 0
    host = Host()

    async def runner() -> None:
        # A stop (systemd's TERM) cancels the run, so every channel and the
        # loop close in order rather than under an open connection.
        task = asyncio.current_task()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, task.cancel)
        try:
            await host.run()
        except asyncio.CancelledError:
            pass
        finally:
            RUN_FLAG.unlink(missing_ok=True)
            for writer in list(host.clients):
                writer.close()

    asyncio.run(runner())
    return 0


if __name__ == "__main__":
    sys.exit(main())
