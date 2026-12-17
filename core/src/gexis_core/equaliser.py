# SPDX-License-Identifier: GPL-3.0-or-later
"""**A simple equaliser** (ADR-0162, Phase 20): ten bands an octave apart,
each −12 to +12 dB, the presets, up to ten of the owner's own, and the
choice kept for each output.

What is here touches no device: the bands and presets (the design's
`eq-data.js`, ported as-is), the state for each output and the owner's
list, the operations on them, the headroom (D3) and CamillaDSP's
configuration. `eq_engine.py` runs it on the loopback.

**The bands are ten Peaking filters**, not CamillaDSP's GraphicEqualizer
(Finding 138): the GraphicEqualizer rebuilds its filters on every change,
which clicks, and cannot place a 16 kHz band at 44.1 kHz. A Peaking filter
whose gain changes keeps its state; all ten stay in the pipeline at 0 dB so
that moving a band never changes the pipeline's shape.
"""
from __future__ import annotations

import functools
import logging
import math
from array import array
from dataclasses import dataclass, field, replace

logger = logging.getLogger("gexis_core.equaliser")

#: The bands' labels, low to high, and their centres (31.25 × 2ⁿ Hz).
BANDS = ("31", "63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k")
CENTRES = tuple(31.25 * 2 ** i for i in range(len(BANDS)))
#: One octave wide: the RBJ cookbook's Q for a bandwidth of one octave.
Q = math.sqrt(2)
GAIN_MIN, GAIN_MAX = -12, 12
#: The owner's own settings: one list for every output (decision 3).
OWN_MAX = 10
NAME_MAX = 40

FLAT = (0,) * len(BANDS)


@dataclass(frozen=True)
class Preset:
    key: str
    name: str
    gains: tuple[int, ...]


#: ADR-0162's starting values, low band to high; tuned by ear before the
#: phase closes.
PRESETS = (
    Preset("flat", "Flat", FLAT),
    Preset("rock", "Rock", (4, 3, 2, 0, -1, -1, 0, 2, 3, 4)),
    Preset("pop", "Pop", (-1, 0, 2, 3, 2, 0, -1, -1, 0, 1)),
    Preset("jazz", "Jazz", (3, 2, 1, 2, -1, -1, 0, 1, 2, 3)),
    Preset("classical", "Classical", (3, 2, 1, 0, 0, 0, 0, -1, -1, -2)),
    Preset("electronic", "Electronic", (4, 4, 1, 0, -2, 1, 0, 1, 3, 4)),
    Preset("hiphop", "Hip-hop", (5, 4, 1, 2, -1, -1, 1, -1, 2, 3)),
    Preset("acoustic", "Acoustic", (3, 3, 2, 1, 1, 1, 2, 3, 2, 1)),
    Preset("vocal", "Vocal", (-2, -1, -1, 0, 2, 3, 3, 2, 0, -1)),
    Preset("late", "Late night", (5, 4, 2, 0, 0, 0, 0, 1, 2, 3)),
)
PRESET = {p.key: p for p in PRESETS}

CUSTOM = "custom"
OWN_PREFIX = "own-"

# ---- Phase 42 (ADR-0197): free bands, balance, loudness, crossfeed -----------

#: **The two kinds of setting** (G3): the ten bands, or parametric - up to
#: `P_MAX` free bands on each side, peak or shelf. The presets are ten-band.
TEN, PARAMETRIC = "ten", "parametric"
#: A free band's types, and CamillaDSP's names for them (its `Biquad`s, whose
#: subtype changes in place with the filter's state kept, ADR-0197 Context).
TYPES = ("peak", "low_shelf", "high_shelf")
CAMILLA_TYPES = {"peak": "Peaking", "low_shelf": "Lowshelf", "high_shelf": "Highshelf"}
#: Twelve a side: every OPRA profile but three has ten or fewer, and a
#: profile with a tweak or two still fits (G3).
P_MAX = 12
#: 10 Hz to 20 kHz, ±20 dB (G3 as corrected: 796 of OPRA's 12,594 profiles
#: have a band past ±12, none past ±21), Q 0.1 to 20.
P_FREQ = (10.0, 20000.0)
P_GAIN = (-20.0, 20.0)
P_Q = (0.1, 20.0)
#: Each side's twelve slots in the stage, so a change of setting - ten bands
#: or free ones - changes values only, never the pipeline's shape (C1).
SLOTS = P_MAX
#: An unused slot: a Peaking filter at 0 dB passes its input unchanged.
IDLE = ("peak", 100.0, 0.0, 1.0)
LEFT, RIGHT = 0, 1
SIDES = ("l", "r")

#: **Balance** (G1, G2): up to 12 dB quieter on one side, in 0.5 dB steps;
#: the centre changes nothing. Signed: above 0 leans right, the left turned
#: down by that much; below 0 leans left.
BALANCE_MAX = 12.0
BALANCE_STEP = 0.5

#: **Loudness** (G5): CamillaDSP's own (RME's model): shelves at 70 Hz and
#: 3.5 kHz, 12 dB an octave, scaled with the player's level over 20 dB below
#: the reference - none at or above it on the volume's dB scale, all of it
#: 20 dB lower. **Where it starts and how strong it is are settings** (G8,
#: George 2026-12-14), kept for each output: the start a position of the
#: volume in per cent (turned into dB by the volume's own curve), the
#: strength the bass added at its fullest, the treble following at
#: `LOUDNESS_TREBLE` of it. The defaults are C7's: about −10 dB on the
#: shipped curve, +7 dB bass and +4 dB treble.
LOUDNESS_REF_DB = -10.0
LOUDNESS_SPAN_DB = 20.0
LOUDNESS_START = (10, 100)
LOUDNESS_START_DEFAULT = 65
LOUDNESS_STRENGTH = (1.0, 20.0)
LOUDNESS_STRENGTH_STEP = 0.5
LOUDNESS_LOW_DB = 7.0
LOUDNESS_TREBLE = 4.0 / 7.0
LOUDNESS_HIGH_DB = LOUDNESS_LOW_DB * LOUDNESS_TREBLE
LOUDNESS_LOW_HZ = 70.0
LOUDNESS_HIGH_HZ = 3500.0
SHELF_Q = 1 / math.sqrt(2)  # a 12 dB/oct RBJ shelf (slope 1)

#: **Crossfeed** (G7): bs2b's three presets as CamillaDSP filters, after
#: Wang-Yue's camilladsp-crossfeed (checked against the RME ADI-2): the
#: direct path a low shelf (Q 0.5), the cross path a first-order lowpass at
#: the cut and its gain. (cut Hz, feed dB, shelf Hz, shelf dB, cross dB).
CROSSFEED = {
    "light": (650.0, 9.5, 824.7, -1.4, -10.92),     # Jan Meier
    "medium": (700.0, 6.0, 868.97, -2.0, -8.0),     # Chu Moy
    "strong": (700.0, 4.5, 873.89, -2.25, -6.75),   # bs2b's default
}
CROSSFEED_KEYS = ("off", "light", "medium", "strong")
CROSSFEED_Q = 0.5


class EqualiserError(ValueError):
    """A request the equaliser refuses; its message is for the person."""


@dataclass(frozen=True)
class Band:
    """One free band (G3): its type, frequency (Hz), gain (dB) and width (Q)."""
    type: str
    freq: float
    gain: float
    q: float

    def as_dict(self) -> dict:
        return {"type": self.type, "freq": self.freq, "gain": self.gain, "q": self.q}

    def filter(self) -> tuple[str, float, float, float]:
        return (self.type, self.freq, self.gain, self.q)


def _number(value, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise EqualiserError(f"A band's {what} is a number.")
    return float(value)


def band_from(value) -> Band:
    """A band from `{"type", "freq", "gain", "q"}`, within the limits, or
    EqualiserError. Kept to 0.1 Hz, 0.1 dB and 0.01 of Q."""
    if isinstance(value, Band):
        return value
    if not isinstance(value, dict):
        raise EqualiserError("A band is its type, frequency, gain and width.")
    kind = value.get("type", "peak")
    if kind not in TYPES:
        raise EqualiserError("A band is a peak, a low shelf or a high shelf.")
    freq = _number(value.get("freq"), "frequency")
    gain = _number(value.get("gain", 0), "gain")
    q = _number(value.get("q", 1.0), "width")
    if not P_FREQ[0] <= freq <= P_FREQ[1]:
        raise EqualiserError("A band's frequency is from 10 Hz to 20 kHz.")
    if not P_GAIN[0] <= gain <= P_GAIN[1]:
        raise EqualiserError("A band's gain is from -20 to +20 dB.")
    if not P_Q[0] <= q <= P_Q[1]:
        raise EqualiserError("A band's width (Q) is from 0.1 to 20.")
    return Band(kind, round(freq, 1), round(gain, 1) + 0.0, round(q, 2))


def bands_from(value) -> tuple[Band, ...]:
    if not isinstance(value, (list, tuple)):
        raise EqualiserError("The bands are a list.")
    if len(value) > P_MAX:
        raise EqualiserError(f"At most {P_MAX} bands on each side.")
    return tuple(band_from(b) for b in value)


def pbands_from(value) -> tuple[tuple[Band, ...], tuple[Band, ...]]:
    """**Both sides' free bands** (G4): `{"left": [...], "right": [...]}`, or
    `{"both": [...]}` for the two the same."""
    if isinstance(value, tuple) and len(value) == 2:
        return bands_from(value[0]), bands_from(value[1])
    if not isinstance(value, dict):
        raise EqualiserError("The bands are given for both sides, or for left and right.")
    if "both" in value:
        both = bands_from(value["both"])
        return both, both
    if "left" not in value or "right" not in value:
        raise EqualiserError("The bands are given for both sides, or for left and right.")
    return bands_from(value["left"]), bands_from(value["right"])


def pbands_as_dict(pbands) -> dict | None:
    if pbands is None:
        return None
    return {"left": [b.as_dict() for b in pbands[LEFT]], "right": [b.as_dict() for b in pbands[RIGHT]]}


def pbands_of_gains(gains) -> tuple[tuple[Band, ...], tuple[Band, ...]]:
    """**Ten bands as free ones, the same sound** (*Make parametric*): a peak
    at each band's centre and width that is not at 0 dB."""
    bands = tuple(Band("peak", round(c, 1), float(g), round(Q, 2)) for c, g in zip(CENTRES, gains) if g)
    return bands, bands


def balance_from(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise EqualiserError("Balance is a number of decibels.")
    if not -BALANCE_MAX <= value <= BALANCE_MAX:
        raise EqualiserError(f"Balance is up to {BALANCE_MAX:g} dB to either side.")
    return round(value / BALANCE_STEP) * BALANCE_STEP + 0.0


def balance_cuts(balance: float) -> tuple[float, float]:
    """How far each side is turned down (dB, 0 or more): the side balance
    leans away from, by the balance; the other not at all."""
    return (max(0.0, balance), max(0.0, -balance))


def crossfeed_from(value) -> str:
    key = value.lower() if isinstance(value, str) else None
    if key not in CROSSFEED_KEYS:
        raise EqualiserError("Crossfeed is Off, Light, Medium or Strong.")
    return key


def loudness_start_from(value) -> int:
    """Where loudness starts: a whole per cent of the volume (G8)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise EqualiserError("Where loudness starts is a per cent of the volume.")
    low, high = LOUDNESS_START
    if not low <= value <= high:
        raise EqualiserError(f"Loudness starts between {low} and {high} %.")
    return int(round(value))


def loudness_strength_from(value) -> float:
    """Loudness's strength: the bass added at its fullest, in 0.5 dB steps (G8)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise EqualiserError("Loudness's strength is a number of decibels.")
    low, high = LOUDNESS_STRENGTH
    if not low <= value <= high:
        raise EqualiserError(f"Loudness's strength is {low:g} to {high:g} dB.")
    return round(value / LOUDNESS_STRENGTH_STEP) * LOUDNESS_STRENGTH_STEP + 0.0


def loudness_boost(level_db: float | None, ref_db: float = LOUDNESS_REF_DB,
                   low_db: float = LOUDNESS_LOW_DB) -> tuple[float, float]:
    """**Loudness's two boosts at the player's level** (dB on the volume's
    scale), as CamillaDSP works them out: none at or above the reference
    `ref_db`, all of it (`low_db` bass, the treble `LOUDNESS_TREBLE` of it)
    20 dB lower, linear in dB between."""
    if level_db is None:
        return (0.0, 0.0)
    rel = min(1.0, max(0.0, (ref_db - level_db) / LOUDNESS_SPAN_DB))
    return (rel * low_db, rel * low_db * LOUDNESS_TREBLE)


def loudness_filters(level_db: float | None, ref_db: float = LOUDNESS_REF_DB,
                     low_db: float = LOUDNESS_LOW_DB) -> tuple:
    """Loudness's shelves at the player's level, **each boost rounded up to
    0.5 dB** for the headroom: never less than CamillaDSP applies, and a
    level that moves a little leaves the headroom where it was."""
    low, high = loudness_boost(level_db, ref_db, low_db)
    low, high = math.ceil(low * 2 - 1e-9) / 2, math.ceil(high * 2 - 1e-9) / 2
    return tuple(f for f in (("low_shelf", LOUDNESS_LOW_HZ, low, SHELF_Q),
                             ("high_shelf", LOUDNESS_HIGH_HZ, high, SHELF_Q)) if f[2])


def gains_from(value) -> tuple[int, ...]:
    """Ten whole decibels, each within ±12, or EqualiserError."""
    if not isinstance(value, (list, tuple)) or len(value) != len(BANDS):
        raise EqualiserError(f"Ten bands are needed, low to high.")
    out = []
    for g in value:
        if isinstance(g, bool) or not isinstance(g, (int, float)) or g != g:
            raise EqualiserError("Each band is a number of decibels.")
        if not GAIN_MIN <= g <= GAIN_MAX:
            raise EqualiserError(f"Each band is from {GAIN_MIN} to +{GAIN_MAX} dB.")
        out.append(int(round(g)))
    return tuple(out)


# ---- the curve and the headroom (D3) ---------------------------------------

#: The headroom is the worst of every rate the stage runs at - a stream's, up
#: to the loopback's 192 kHz, and a card's highest it converts to - so the
#: figure shown is one number whatever plays (decision, 2026-10-25). It was
#: the two lowest: for every preset the others come within 0.01 dB, the peak
#: being in the bass and middle, but near half those rates the top bands
#: narrow, and a treble boost of one's own rose up to 1.6 dB above its
#: headroom at 96 kHz and higher (the review of 1.16.1).
RATES = (44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000, 705600, 768000)
#: As the design samples it: 241 points from half an octave below the first
#: band to 20 kHz.
_POINTS = 241
_OCT_END = math.log2(20000 / CENTRES[0])
_FREQS = tuple(CENTRES[0] * 2 ** (-0.5 + (_OCT_END + 0.5) * j / (_POINTS - 1)) for j in range(_POINTS))


def band_db(f0: float, gain: float, f: float, fs: float, q: float = Q) -> float:
    """One Peaking filter's response in dB at `f` (RBJ cookbook)."""
    if not gain:
        return 0.0
    a = 10 ** (gain / 40)
    w0 = 2 * math.pi * f0 / fs
    alpha = math.sin(w0) / (2 * q)
    c = math.cos(w0)
    b0, b1, b2 = 1 + alpha * a, -2 * c, 1 - alpha * a
    a0, a1, a2 = 1 + alpha / a, -2 * c, 1 - alpha / a
    w = 2 * math.pi * f / fs
    cw, sw, c2, s2 = math.cos(w), math.sin(w), math.cos(2 * w), math.sin(2 * w)
    nr, ni = b0 + b1 * cw + b2 * c2, -(b1 * sw + b2 * s2)
    dr, di = a0 + a1 * cw + a2 * c2, -(a1 * sw + a2 * s2)
    return 10 * math.log10((nr * nr + ni * ni) / (dr * dr + di * di))


def response_db(gains, f: float, fs: float = 48000) -> float:
    """The ten filters together, in dB at `f`: neighbouring boosts add up."""
    return sum(band_db(c, g, f, fs) for c, g in zip(CENTRES, gains))


@functools.lru_cache(maxsize=1024)
def _curve(f0: float, gain: float, q: float, fs: float) -> array:
    """One filter's response at the curve's points below half the rate,
    kept: a band takes 25 gains, and ten rates made each new setting cost
    five times what two did."""
    return array("d", (band_db(f0, gain, f, fs, q) for f in _FREQS if f < fs / 2))


def peak_db(gains, fs: float = 48000, extra=()) -> float:
    """The highest point of the bands, and of `extra` filters (freq, gain,
    q) beside them."""
    curves = [_curve(c, g, Q, fs) for c, g in zip(CENTRES, gains) if g]
    curves += [_curve(f0, g, q, fs) for f0, g, q in extra if g]
    return max(0.0, max(map(sum, zip(*curves)), default=0.0))


#: **The margin above the curve** (ADR-0162 D3 as amended 2026-12-05,
#: George): CamillaDSP clipped 119 samples in 50 minutes on sofapi through a
#: correction lowered by its curve's 2.5 dB. The curve bounds steady tones
#: only - narrow cuts ring, and filters shift phase, so loud music mastered
#: at full scale peaks higher; 3 dB is the margin CamillaDSP's author and
#: Roon advise. Practically never clipping, not never. **A hidden setting,
#: `eq_margin`** (George, 2026-12-06): 0-6 dB in 0.5 dB steps, this by
#: default; the core reads it when it starts (`set_margin`, ADR-0162 C3)
#: and restarts for a new value.
MARGIN_DB = 3.0
MARGIN_MAX_DB = 6.0
_margin = MARGIN_DB


def set_margin(value) -> float:
    """The margin from the setting `eq_margin`, read once at the core's
    start: a number from 0 to `MARGIN_MAX_DB`, to the nearest 0.5 dB;
    anything else is `MARGIN_DB`."""
    global _margin
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not 0 <= value <= MARGIN_MAX_DB:
        value = MARGIN_DB
    _margin = round(value * 2) / 2
    headroom_db.cache_clear()
    return _margin


def margin_db() -> float:
    return _margin


@functools.lru_cache(maxsize=256)
def curve_headroom_db(gains: tuple[int, ...], lift: tuple | None = None) -> float:
    """The combined curve's highest point at the worst rate, rounded up to
    0.5 dB; nothing when the curve does not rise. Rounded strictly up, so
    the lowering is never less than the boost (the design's drawing allows
    0.05 dB the other way). Enough for sine waves: a room run's check
    sweeps play this much lower."""
    peak = max(peak_db(gains, fs) for fs in RATES)
    for channel in lift or ():
        peak = max(peak, max(peak_db(gains, fs, channel) for fs in RATES))
    if peak <= 0.05:
        return 0.0
    return math.ceil(peak * 2 - 1e-9) / 2


def filtered(gains, lift: tuple | None = None) -> bool:
    """Whether any filter in the stage does anything: a band off 0 dB, or
    one of room correction's as measured."""
    return any(gains) or any(g for channel in lift or () for _, g, _ in channel)


# ---- the stage's curve with free bands, loudness and crossfeed (ADR-0197) ----

#: The curve's points carried down to 5 Hz at the same spacing: a free band
#: goes down to 10 Hz, and a low shelf there rises below the ten bands' grid.
_STEP = (_OCT_END + 0.5) / (_POINTS - 1)
_FREQS_WIDE = tuple(_FREQS[0] * 2 ** (-_STEP * k) for k in range(
    int(math.log2(_FREQS[0] / 5.0) / _STEP), 0, -1)) + _FREQS


def _coeffs(kind: str, f0: float, gain: float, q: float, fs: float):
    """RBJ cookbook biquads, as CamillaDSP computes them; `lowpass_fo` is its
    first-order lowpass (crossfeed's cross path)."""
    w0 = 2 * math.pi * f0 / fs
    if kind == "lowpass_fo":
        k = math.tan(w0 / 2)
        return (k / (k + 1), k / (k + 1), 0.0), (1.0, (k - 1) / (k + 1), 0.0)
    a = 10 ** (gain / 40)
    c, s = math.cos(w0), math.sin(w0)
    alpha = s / (2 * q)
    if kind == "peak":
        return (1 + alpha * a, -2 * c, 1 - alpha * a), (1 + alpha / a, -2 * c, 1 - alpha / a)
    sq = 2 * math.sqrt(a) * alpha
    if kind == "low_shelf":
        return ((a * ((a + 1) - (a - 1) * c + sq), 2 * a * ((a - 1) - (a + 1) * c), a * ((a + 1) - (a - 1) * c - sq)),
                ((a + 1) + (a - 1) * c + sq, -2 * ((a - 1) + (a + 1) * c), (a + 1) + (a - 1) * c - sq))
    if kind == "high_shelf":
        return ((a * ((a + 1) + (a - 1) * c + sq), -2 * a * ((a - 1) + (a + 1) * c), a * ((a + 1) + (a - 1) * c - sq)),
                ((a + 1) - (a - 1) * c + sq, 2 * ((a - 1) - (a + 1) * c), (a + 1) - (a - 1) * c - sq))
    raise ValueError(kind)


def filter_db(kind: str, f0: float, gain: float, q: float, f: float, fs: float) -> float:
    """One filter's response in dB at `f`."""
    if kind != "lowpass_fo" and not gain:
        return 0.0
    (b0, b1, b2), (a0, a1, a2) = _coeffs(kind, f0, gain, q, fs)
    w = 2 * math.pi * f / fs
    cw, sw, c2, s2 = math.cos(w), math.sin(w), math.cos(2 * w), math.sin(2 * w)
    nr, ni = b0 + b1 * cw + b2 * c2, -(b1 * sw + b2 * s2)
    dr, di = a0 + a1 * cw + a2 * c2, -(a1 * sw + a2 * s2)
    return 10 * math.log10((nr * nr + ni * ni) / (dr * dr + di * di))


@functools.lru_cache(maxsize=4096)
def _fcurve(kind: str, f0: float, gain: float, q: float, fs: float) -> array:
    """One filter's response at the wide grid's points below half the rate."""
    return array("d", (filter_db(kind, f0, gain, q, f, fs) for f in _FREQS_WIDE if f < fs / 2))


_point_db = functools.lru_cache(maxsize=16384)(filter_db)


def _turns(kind: str, f0: float, gain: float, q: float, fs: float) -> tuple[float, ...]:
    """**Where one filter peaks between the curve's points** (ADR-0199 A3):
    a peak at its centre; a shelf that overshoots where its |H|², a ratio of
    quadratics in x = w², turns - c x² + 2(A² + 1) x + c = 0 with
    c = A(1/Q² - 2), at x and 1/x - warped as the biquad warps them."""
    if kind == "peak":
        return (f0,)
    if kind not in ("low_shelf", "high_shelf"):
        return ()
    a = 10 ** (gain / 40)
    c = a * (1 / q ** 2 - 2)
    disc = (a * a + 1) ** 2 - c * c
    if c >= 0 or disc < 0:
        return ()
    x = (-(a * a + 1) + math.sqrt(disc)) / c
    if not x > 0:  # c a hair below 0: no overshoot worth a point, and 1/x unsafe
        return ()
    t = math.tan(math.pi * f0 / fs)
    return tuple(fs / math.pi * math.atan(w * t) for w in (math.sqrt(x), 1 / math.sqrt(x)))


def _points(channels, fs: float) -> tuple[float, ...]:
    """Every filter's own turning points within the curve's span."""
    return tuple(sorted({f for ch in channels for kind, f0, gain, q in ch if gain and f0 < fs / 2
                         for f in _turns(kind, f0, gain, q, fs)
                         if _FREQS_WIDE[0] <= f <= 20000.0 and f < fs / 2}))


def _chain(filters, fs: float, extra: tuple = ()) -> list[float]:
    n = sum(1 for f in _FREQS_WIDE if f < fs / 2)
    total = [0.0] * (n + len(extra))
    for kind, f0, gain, q in filters:
        if gain and f0 < fs / 2:
            for i, v in enumerate(_fcurve(kind, f0, gain, q, fs)):
                total[i] += v
            for j, f in enumerate(extra):
                total[n + j] += _point_db(kind, f0, gain, q, f, fs)
    return total


def stage_peak_db(channels, fs: float = 48000, crossfeed: str | None = None) -> float:
    """**The stage's highest point at `fs`**: each side's filters summed, and
    with crossfeed each ear's bound - its own side through the direct path
    plus the other's through the cross path, in phase (a bound, never
    less than the music can reach). Read on the curve's points and at each
    filter's own turning points (`_points`)."""
    extra = _points(channels, fs)
    sums = [_chain(ch, fs, extra) for ch in channels]
    if not crossfeed or crossfeed == "off" or len(sums) != 2:
        return max(0.0, max((v for s in sums for v in s), default=0.0))
    cut, _, shelf_hz, shelf_db, cross_db = CROSSFEED[crossfeed]
    direct = list(_fcurve("low_shelf", shelf_hz, shelf_db, CROSSFEED_Q, fs)) + [
        _point_db("low_shelf", shelf_hz, shelf_db, CROSSFEED_Q, f, fs) for f in extra]
    cross = list(_fcurve("lowpass_fo", cut, 0.0, 0.0, fs)) + [
        _point_db("lowpass_fo", cut, 0.0, 0.0, f, fs) for f in extra]
    peak = 0.0
    for i in range(len(sums[0])):
        left, right = 10 ** (sums[0][i] / 20), 10 ** (sums[1][i] / 20)
        d, c = 10 ** (direct[i] / 20), 10 ** ((cross[i] + cross_db) / 20)
        peak = max(peak, 20 * math.log10(max(d * left + c * right, c * left + d * right)))
    return peak


@functools.lru_cache(maxsize=512)
def stage_curve_headroom_db(channels: tuple, crossfeed: str | None = None) -> float:
    """`stage_peak_db` at the worst rate, rounded up to 0.5 dB (as
    `curve_headroom_db`)."""
    peak = max(stage_peak_db(channels, fs, crossfeed) for fs in RATES)
    if peak <= 0.05:
        return 0.0
    return math.ceil(peak * 2 - 1e-9) / 2


@functools.lru_cache(maxsize=256)
def headroom_db(gains: tuple[int, ...], lift: tuple | None = None) -> float:
    """**How far the signal is lowered before the bands** (ADR-0162 D3):
    the curve's highest point (`curve_headroom_db`) and the margin more
    whenever a filter is in the stage - bands that only cut too, which ring
    as much (amended 2026-12-05). Nothing with every band at 0 and no
    correction.

    `lift`: room correction's filters for each speaker as measured
    (`room_lift`), joining the curve whatever of them plays (ADR-0177 item
    7) - the bands alone are the most when the room's play less."""
    if not filtered(gains, lift):
        return 0.0
    return curve_headroom_db(gains, lift) + _margin


# ---- the state ---------------------------------------------------------------


@dataclass(frozen=True)
class Own:
    """One of the owner's settings: ten bands, or free ones (`pbands`, both
    sides). `origin` is *headphones* for a profile added from OPRA, with
    `credit` naming its maker (ADR-0197 G6)."""
    key: str
    name: str
    gains: tuple[int, ...] = FLAT
    pbands: tuple | None = None
    origin: str | None = None
    credit: str | None = None

    @property
    def kind(self) -> str:
        return PARAMETRIC if self.pbands is not None else TEN

    def as_dict(self) -> dict:
        out = {"key": self.key, "name": self.name, "kind": self.kind, "gains": list(self.gains)}
        if self.pbands is not None:
            out["pbands"] = pbands_as_dict(self.pbands)
        if self.origin:
            out["origin"] = self.origin
        if self.credit:
            out["credit"] = self.credit
        return out


@dataclass(frozen=True)
class OutputEq:
    """What one output keeps (decision 3): whether the equaliser is on, the
    setting in use, and the bands - ten (`gains`) or free (`pbands`, when
    the setting in use is parametric). `sel` is a preset's key, an own
    setting's key or `custom`; `source` is what Custom was moved from.

    Beside it, the parts that are not the equaliser's switch but share its
    stage (ADR-0197): `balance` (dB, above 0 leaning right), `loudness`,
    where it starts (`loudness_start`, per cent of the volume) and how
    strong it is (`loudness_strength`, dB of bass), `crossfeed` (a key of
    `CROSSFEED_KEYS`)."""
    on: bool = False
    sel: str = "flat"
    source: str | None = None
    gains: tuple[int, ...] = FLAT
    pbands: tuple | None = None
    balance: float = 0.0
    loudness: bool = False
    crossfeed: str = "off"
    loudness_start: int = LOUDNESS_START_DEFAULT
    loudness_strength: float = LOUDNESS_LOW_DB

    @property
    def kind(self) -> str:
        return PARAMETRIC if self.pbands is not None else TEN

    def as_dict(self) -> dict:
        out = {"on": self.on, "sel": self.sel, "from": self.source, "gains": list(self.gains)}
        if self.pbands is not None:
            out["pbands"] = pbands_as_dict(self.pbands)
        if self.balance:
            out["balance"] = self.balance
        if self.loudness:
            out["loudness"] = True
        if self.crossfeed != "off":
            out["crossfeed"] = self.crossfeed
        if self.loudness_start != LOUDNESS_START_DEFAULT:
            out["loudness_start"] = self.loudness_start
        if self.loudness_strength != LOUDNESS_LOW_DB:
            out["loudness_strength"] = self.loudness_strength
        return out

    def stage_wanted(self, fixed: bool = False) -> bool:
        """**Whether the stage is in the path for this output** (ADR-0197
        C4): the equaliser on, or balance off centre, loudness (which has
        nothing to follow under Fixed volume) or crossfeed."""
        return (self.on or bool(self.balance) or (self.loudness and not fixed)
                or self.crossfeed != "off")


@dataclass(frozen=True)
class Equaliser:
    outputs: dict = field(default_factory=dict)   # output key -> OutputEq
    own: tuple[Own, ...] = ()

    def output(self, key: str) -> OutputEq:
        return self.outputs.get(key, OutputEq())

    def own_by_key(self, key: str) -> Own | None:
        return next((o for o in self.own if o.key == key), None)

    def name_of(self, sel: str | None) -> str | None:
        if sel is None:
            return None
        if sel in PRESET:
            return PRESET[sel].name
        own = self.own_by_key(sel)
        return own.name if own else None

    def _with(self, key: str, eq: OutputEq) -> Equaliser:
        outputs = dict(self.outputs)
        outputs[key] = eq
        return replace(self, outputs=outputs)

    # -- the operations; each returns a new Equaliser --

    def set_on(self, key: str, on: bool) -> Equaliser:
        return self._with(key, replace(self.output(key), on=bool(on)))

    def choose(self, key: str, sel: str) -> Equaliser:
        """A preset or one of the owner's, for this output. Custom is not
        chosen: it is where moving a band leads."""
        if sel in PRESET:
            gains, pbands = PRESET[sel].gains, None
        else:
            own = self.own_by_key(sel)
            if own is None:
                raise EqualiserError("That setting is not there any more.")
            gains, pbands = own.gains, own.pbands
        return self._with(key, replace(self.output(key), sel=sel, source=None, gains=gains, pbands=pbands))

    def _moved(self, key: str, eq: OutputEq, new: OutputEq) -> Equaliser:
        """**Bands moved by hand**: Custom, from what was in use - or that
        setting again when they are back to its own (C12)."""
        source = eq.source if eq.sel == CUSTOM else eq.sel
        if source is not None and self._setting_of(source) == (new.gains, new.pbands):
            return self._with(key, replace(new, sel=source, source=None))
        return self._with(key, replace(new, sel=CUSTOM, source=source))

    def set_gains(self, key: str, gains) -> Equaliser:
        """The ten bands as set by hand: Custom, from what was in use. Bands
        that match the setting in use leave it chosen."""
        gains = gains_from(gains)
        eq = self.output(key)
        if gains == eq.gains and eq.pbands is None:
            return self
        return self._moved(key, eq, replace(eq, gains=gains, pbands=None))

    def set_band(self, key: str, band: int, gain) -> Equaliser:
        if not isinstance(band, int) or isinstance(band, bool) or not 0 <= band < len(BANDS):
            raise EqualiserError("There are ten bands, 0 to 9.")
        gains = list(self.output(key).gains)
        gains[band] = gain
        return self.set_gains(key, gains)

    def set_pbands(self, key: str, value) -> Equaliser:
        """**Free bands as set by hand** (G3, G4): both sides, Custom from what
        was in use, as the ten bands are."""
        pbands = pbands_from(value)
        eq = self.output(key)
        if eq.pbands == pbands:
            return self
        return self._moved(key, eq, replace(eq, pbands=pbands))

    def make_parametric(self, key: str) -> Equaliser:
        """**Make parametric** (G3): the setting in use as free bands, the same
        sound - Custom, from it, to be saved as one of the owner's."""
        eq = self.output(key)
        if eq.pbands is not None:
            return self
        source = eq.source if eq.sel == CUSTOM else eq.sel
        return self._with(key, replace(eq, sel=CUSTOM, source=source, pbands=pbands_of_gains(eq.gains)))

    def set_balance(self, key: str, value) -> Equaliser:
        return self._with(key, replace(self.output(key), balance=balance_from(value)))

    def set_loudness(self, key: str, value) -> Equaliser:
        if not isinstance(value, bool):
            raise EqualiserError("Loudness is on or off.")
        return self._with(key, replace(self.output(key), loudness=value))

    def set_crossfeed(self, key: str, value) -> Equaliser:
        return self._with(key, replace(self.output(key), crossfeed=crossfeed_from(value)))

    def set_loudness_start(self, key: str, value) -> Equaliser:
        return self._with(key, replace(self.output(key), loudness_start=loudness_start_from(value)))

    def set_loudness_strength(self, key: str, value) -> Equaliser:
        return self._with(key, replace(self.output(key), loudness_strength=loudness_strength_from(value)))

    def _setting_of(self, sel: str):
        """A setting's bands: (gains, pbands)."""
        if sel in PRESET:
            return PRESET[sel].gains, None
        own = self.own_by_key(sel)
        return (own.gains, own.pbands) if own else None

    def _gains_of(self, sel: str):
        setting = self._setting_of(sel)
        return setting[0] if setting and setting[1] is None else None

    def _clean_name(self, name, keep: str | None = None) -> str:
        if not isinstance(name, str) or not " ".join(name.split()):
            raise EqualiserError("Give it a name.")
        name = " ".join(name.split())
        if len(name) > NAME_MAX:
            raise EqualiserError(f"A name is at most {NAME_MAX} characters.")
        taken = {o.name.casefold() for o in self.own if o.key != keep}
        taken |= {p.name.casefold() for p in PRESETS}
        if name.casefold() in taken:
            raise EqualiserError(f"There is a setting called {name} already.")
        return name

    def _free_name(self, name: str) -> str:
        """A profile's name, made unique as `Name 2`, `Name 3`... (C8)."""
        base = " ".join(name.split())[:NAME_MAX] or "Headphones"
        taken = {o.name.casefold() for o in self.own} | {p.name.casefold() for p in PRESETS}
        if base.casefold() not in taken:
            return base
        for n in range(2, OWN_MAX + 2):
            candidate = f"{base[:NAME_MAX - len(str(n)) - 1]} {n}"
            if candidate.casefold() not in taken:
                return candidate
        return base

    def _new_key(self) -> str:
        used = {o.key for o in self.own}
        return next(f"{OWN_PREFIX}{i}" for i in range(1, OWN_MAX * 10) if f"{OWN_PREFIX}{i}" not in used)

    def save_as(self, key: str, name) -> tuple[Equaliser, Own]:
        """The bands as set on this output, saved as one of the owner's; the
        output then uses it."""
        if len(self.own) >= OWN_MAX:
            raise EqualiserError(f"Ten saved already. Delete one to save another.")
        name = self._clean_name(name)
        here = self.output(key)
        own = Own(self._new_key(), name, here.gains if here.pbands is None else FLAT, here.pbands)
        eq = replace(here, sel=own.key, source=None)
        return replace(self, own=self.own + (own,))._with(key, eq), own

    def add_profile(self, key: str, name: str, pbands, credit: str | None = None) -> tuple[Equaliser, Own]:
        """**A headphone profile added** (G6): one of the owner's, parametric,
        marked *Headphones*, and in use on this output."""
        if len(self.own) >= OWN_MAX:
            raise EqualiserError("Ten saved already. Delete one to add a profile.")
        own = Own(self._new_key(), self._free_name(name), FLAT, pbands_from(pbands), "headphones",
                  (credit or "")[:120] or None)
        eq = replace(self.output(key), sel=own.key, source=None, gains=FLAT, pbands=own.pbands)
        return replace(self, own=self.own + (own,))._with(key, eq), own

    def rename(self, own_key: str, name) -> Equaliser:
        if self.own_by_key(own_key) is None:
            raise EqualiserError("That setting is not there any more.")
        name = self._clean_name(name, keep=own_key)
        return replace(self, own=tuple(replace(o, name=name) if o.key == own_key else o
                                       for o in self.own))

    def delete(self, own_key: str) -> Equaliser:
        """**An output that uses it goes back to Flat** (decision,
        2026-10-25: the design's open point); Custom moved from it keeps its
        bands and forgets where they came from."""
        if self.own_by_key(own_key) is None:
            raise EqualiserError("That setting is not there any more.")
        outputs = {}
        for k, eq in self.outputs.items():
            if eq.sel == own_key:
                eq = replace(eq, sel="flat", source=None, gains=FLAT, pbands=None)
            elif eq.source == own_key:
                eq = replace(eq, source=None)
            outputs[k] = eq
        return replace(self, outputs=outputs, own=tuple(o for o in self.own if o.key != own_key))

    # -- stored as settings --

    def to_settings(self) -> dict:
        return {
            "outputs": {k: v.as_dict() for k, v in sorted(self.outputs.items())},
            "own": [o.as_dict() for o in self.own],
        }

    @classmethod
    def from_settings(cls, value) -> Equaliser:
        """Whatever is stored, read leniently: a bad entry is dropped, not
        fatal, so a hand-edited file cannot stop the core."""
        if value is not None and not isinstance(value, dict):
            _dropped("all of it (not a mapping)")
        value = value if isinstance(value, dict) else {}
        listed = value.get("own") or []
        if not isinstance(listed, list):
            _dropped("the own settings (not a list)")
            listed = []
        own = []
        for i, item in enumerate(listed):
            try:
                key, name = item["key"], item["name"]
                if not (isinstance(key, str) and key.startswith(OWN_PREFIX) and isinstance(name, str)):
                    _dropped(f"own setting {i} (its key or name)")
                    continue
                if any(o.key == key for o in own):
                    _dropped(f"own setting {i} (a key taken)")
                    continue
                pbands = pbands_from(item["pbands"]) if item.get("pbands") is not None else None
                origin = item.get("origin") if item.get("origin") == "headphones" else None
                credit = item.get("credit") if isinstance(item.get("credit"), str) else None
                own.append(Own(key, name[:NAME_MAX], gains_from(item.get("gains", FLAT)), pbands, origin, credit))
            except (KeyError, TypeError, AttributeError, EqualiserError) as exc:
                _dropped(f"own setting {i} ({type(exc).__name__})")
        own = own[:OWN_MAX]
        keys = {o.key for o in own}
        stored = value.get("outputs") or {}
        if not isinstance(stored, dict):
            _dropped("the outputs (not a mapping)")
            stored = {}
        outputs = {}
        for k, item in stored.items():
            try:
                gains = gains_from(item.get("gains", FLAT))
                pbands = pbands_from(item["pbands"]) if item.get("pbands") is not None else None
                sel = item.get("sel", "flat")
                source = item.get("from")
                if sel not in PRESET and sel not in keys and sel != CUSTOM:
                    sel, gains, pbands = "flat", FLAT, None
                if source not in PRESET and source not in keys:
                    source = None
                try:
                    balance = balance_from(item.get("balance", 0.0))
                except EqualiserError:
                    balance = 0.0
                try:
                    crossfeed = crossfeed_from(item.get("crossfeed", "off"))
                except EqualiserError:
                    crossfeed = "off"
                try:
                    start = loudness_start_from(item.get("loudness_start", LOUDNESS_START_DEFAULT))
                except EqualiserError:
                    start = LOUDNESS_START_DEFAULT
                try:
                    strength = loudness_strength_from(item.get("loudness_strength", LOUDNESS_LOW_DB))
                except EqualiserError:
                    strength = LOUDNESS_LOW_DB
                outputs[str(k)] = OutputEq(bool(item.get("on", False)), sel, source, gains, pbands,
                                           balance, item.get("loudness") is True, crossfeed, start, strength)
            except (AttributeError, TypeError, EqualiserError) as exc:
                _dropped(f"output {str(k)[:40]!r} ({type(exc).__name__})")
        return cls(outputs, tuple(own))


#: What a malformed stored state has had dropped, logged once each: it is
#: read at every request (ADR-0199 A4).
_logged: set[str] = set()


def _dropped(what: str) -> None:
    if what not in _logged and len(_logged) < 100:
        _logged.add(what)
        logger.warning("equaliser: dropped from the stored state: %s", what)


# ---- what the stage plays (ADR-0197) -------------------------------------------


@dataclass(frozen=True)
class StagePlay:
    """**What the stage plays for an output, beside room correction**: each
    side's twelve slots, (type, freq, gain, q) each; the balance; whether
    loudness is on; crossfeed's key."""
    slots: tuple = ((IDLE,) * SLOTS, (IDLE,) * SLOTS)
    balance: float = 0.0
    loudness: bool = False
    crossfeed: str = "off"
    #: The ten bands, when that is what the slots hold: their headroom is
    #: worked out as it always was.
    gains: tuple | None = FLAT
    #: Loudness's reference (dB on the volume's scale, from where it starts)
    #: and its bass at the fullest (G8).
    loudness_ref_db: float = LOUDNESS_REF_DB
    loudness_low_db: float = LOUDNESS_LOW_DB


def slots_of(filters) -> tuple:
    filters = [tuple(f) for f in filters][:SLOTS]
    return tuple(filters) + (IDLE,) * (SLOTS - len(filters))


def ten_slots(gains) -> tuple:
    """The ten bands as a side's slots: a peak at each centre (Q √2), then the
    two spare slots idle."""
    return slots_of(("peak", c, float(g), Q) for c, g in zip(CENTRES, gains))


def stage_for(here: OutputEq, fixed: bool = False, bands: bool = True, extras: bool = True,
              loudness_ref_db: float = LOUDNESS_REF_DB) -> StagePlay:
    """**The stage for one output**: its bands if the equaliser is on and
    `bands` (room correction's measuring flattens them), and balance,
    loudness (never under Fixed volume) and crossfeed if `extras` (a
    measurement hears the speakers as they are). `loudness_ref_db` is where
    loudness starts, in dB on the volume's scale (`volume.percent_db` of
    the output's `loudness_start`)."""
    if bands and here.on and here.pbands is not None:
        slots, gains = (slots_of(b.filter() for b in here.pbands[LEFT]),
                        slots_of(b.filter() for b in here.pbands[RIGHT])), None
    else:
        gains = here.gains if (bands and here.on) else FLAT
        slots = (ten_slots(gains),) * 2
    if not extras:
        return StagePlay(slots, gains=gains)
    return StagePlay(slots, here.balance, here.loudness and not fixed, here.crossfeed, gains,
                     round(float(loudness_ref_db), 1), here.loudness_strength)


def stage_headroom_db(play: StagePlay | None, lift: tuple | None = None, level_db: float | None = None) -> float:
    """**How far the signal is lowered before the stage's filters** (ADR-0162
    D3, ADR-0197): ten bands with nothing else as they always were
    (`headroom_db`); otherwise the true curve of each side - the free bands,
    room correction's filters as measured, loudness's shelves at the
    player's level - and crossfeed's bound, rounded up, and the margin
    whenever a filter is in the stage. Balance only cuts: nothing."""
    if play is None:
        play = StagePlay()
    loud = loudness_filters(level_db, play.loudness_ref_db, play.loudness_low_db) if play.loudness else ()
    crossfeed = play.crossfeed if play.crossfeed != "off" else None
    if play.gains is not None and not loud and crossfeed is None:
        return headroom_db(tuple(play.gains), lift)
    alone = tuple(tuple(f for f in play.slots[side] if f[2]) + loud for side in (LEFT, RIGHT))
    if not any(alone) and not lift and crossfeed is None:
        return 0.0
    curve = stage_curve_headroom_db(alone, crossfeed)
    if lift:
        # Room correction's filters as measured, whatever of them plays: the
        # bands alone are the most when the room's play less (`headroom_db`).
        with_room = tuple(alone[side] + tuple(("peak", f, g, q) for f, g, q in lift[min(side, len(lift) - 1)] if g)
                          for side in (LEFT, RIGHT))
        curve = max(curve, stage_curve_headroom_db(with_room, crossfeed))
        if not any(with_room) and crossfeed is None:
            return 0.0
    return curve + _margin


# ---- CamillaDSP ---------------------------------------------------------------

#: The fader the headroom rides on: Aux1, so the lowering ramps instead of
#: stepping (Finding 138: a stepped gain left −53 dBFS).
HEADROOM_FADER = 1
HEADROOM_RAMP_MS = 200

#: ALSA's sample formats, as the loopback reports them, to CamillaDSP's.
FORMATS = {
    "S16_LE": "S16_LE",
    "S24_LE": "S24_4_RJ_LE",
    "S24_3LE": "S24_3_LE",
    "S32_LE": "S32_LE",
    "FLOAT_LE": "F32_LE",
    "FLOAT64_LE": "F64_LE",
}


def runs_at(rate: int) -> bool:
    """**Whether the stage runs at `rate`**: CamillaDSP refuses a filter at
    or above half the rate, so the 16 kHz band needs more than 32 kHz (room
    correction's stop at 14 kHz). A 32 kHz radio stream was refused, and
    played silence (the review of 1.16.1)."""
    return rate > 2 * CENTRES[-1]


def chunksize(rate: int) -> int:
    """About 23 ms a chunk, CamillaDSP's suggestion for each rate."""
    return 1024 if rate <= 48000 else 2048 if rate <= 96000 else 4096


def latency_ms(rate: int) -> float:
    """**How long CamillaDSP holds a sample** at the rate it plays (ADR-0166
    D7 as amended): the chunk it waits to fill, then what it leaves in the
    card's buffer when the next chunk arrives - its `target_level`, which
    defaults to the chunk size (CamillaDSP 4.1.3's README) and which rate
    adjust holds it at. About 43-46 ms up to 192 kHz, half that above (the
    chunk stays 4096). A resampler's own delay, when the card lacks the
    rate, is not in it."""
    return 2 * chunksize(rate) * 1000 / rate


def filter_name(band: int) -> str:
    return f"band_{BANDS[band]}"


def slot_name(side: int, slot: int) -> str:
    """A band slot of one side (ADR-0197 C1): `band_l_1` ... `band_r_12`."""
    return f"band_{SIDES[side]}_{slot + 1}"


#: **The faders** (ADR-0197 C2): the headroom on Aux1 as before; each side's
#: balance on Aux2 and Aux3, a `Volume` filter that ramps; loudness follows
#: the player's level on Aux4, which carries no `Volume` filter and is set
#: with `SetFaderExternalVolume` (CamillaDSP 4.1.3: the only way a Loudness
#: filter follows an Aux fader without one).
BALANCE_FADERS = (2, 3)
LOUDNESS_FADER = 4
BALANCE_RAMP_MS = 200


#: **The stage's three `Volume` filters**: made with no ramp when a stream
#: starts, so each begins where its fader is set; with one they began at
#: 0 dB and ramped down over the stream's first 200 ms, and the loudest
#: settings clipped there (Finding 169). `ramps_on` puts the ramps back once
#: CamillaDSP runs, so every later move ramps.
VOLUME_FILTERS = ("headroom", "balance_l", "balance_r")


def ramps_on() -> dict:
    """PatchConfig's filters giving the three `Volume` filters their ramps."""
    return {"headroom": {"parameters": {"ramp_time": HEADROOM_RAMP_MS}},
            **{f"balance_{SIDES[side]}": {"parameters": {"ramp_time": BALANCE_RAMP_MS}} for side in (LEFT, RIGHT)}}


#: **The largest move a band takes at once without a click** (Finding 169,
#: a 1 kHz tone through CamillaDSP 4.1.3): a third of an octave, 2 dB, its
#: width halved or doubled - each heard as nothing (under −63 dBFS against
#: −24). An octave at once left −54 dBFS, two −36; 6 dB −59, 12 dB −55.
GLIDE_SEMITONES = 4.0
GLIDE_DB = 2.0
GLIDE_Q = 2.0
#: A move past them goes in parts, one every `GLIDE_S` (more than a chunk,
#: so each is heard on its own), up to `GLIDE_PARTS`; a longer one is
#: ducked instead, as a step is.
GLIDE_PARTS = 4
GLIDE_S = 0.03


def _parts(was, now) -> int:
    """How many parts one slot's move from `was` to `now` takes."""
    if was == now:
        return 0
    if was[0] != now[0]:
        return GLIDE_PARTS + 1
    if not was[2] and not now[2]:
        return 1  # both at 0 dB: neither does anything
    _, f0, g0, q0 = was
    _, f1, g1, q1 = now
    return max(1, math.ceil(abs(12 * math.log2(f1 / f0)) / GLIDE_SEMITONES - 1e-9),
               math.ceil(abs(g1 - g0) / GLIDE_DB - 1e-9),
               math.ceil(abs(math.log2(q1 / q0)) / math.log2(GLIDE_Q) - 1e-9))


def stage_moves(was: StagePlay, now: StagePlay, crossfeed_plays: bool = True) -> tuple | None:
    """**How the stage goes from `was` to `now` without a click** (Finding
    169): the plays to send in turn, `now` the last - one when the change is
    small, a few when one band moves far, each part a move a band takes at
    once. None when it is heard as a step, which is ducked instead: a band's
    type, more than one band on a side (another setting, a band taken out),
    a move past `GLIDE_PARTS` parts, loudness on or off, crossfeed's
    strength or crossfeed on or off (`crossfeed_plays`: two channels).
    Balance is the faders' and ramps by itself."""
    if was.loudness != now.loudness:
        return None
    if now.loudness and (was.loudness_ref_db, was.loudness_low_db) != (now.loudness_ref_db, now.loudness_low_db):
        # Where it starts or how strong: a step in its shelves (G8, C22).
        return None
    if crossfeed_plays and was.crossfeed != now.crossfeed:
        return None
    moved = []
    for side in (LEFT, RIGHT):
        changed = [slot for slot, (a, b) in enumerate(zip(was.slots[side], now.slots[side])) if a != b]
        if len(changed) > 1:
            return None
        moved += [(side, slot) for slot in changed]
    parts = max((_parts(was.slots[side][slot], now.slots[side][slot]) for side, slot in moved), default=1)
    if parts > GLIDE_PARTS:
        return None
    if parts <= 1:
        return (now,)
    out = []
    for i in range(1, parts):
        t = i / parts
        sides = [list(was.slots[side]) for side in (LEFT, RIGHT)]
        for side, slot in moved:
            kind, f0, g0, q0 = was.slots[side][slot]
            _, f1, g1, q1 = now.slots[side][slot]
            sides[side][slot] = (kind, f0 * (f1 / f0) ** t, g0 + (g1 - g0) * t, q0 * (q1 / q0) ** t)
        # Its own curve for the headroom, not the ten bands' sum.
        out.append(replace(now, slots=(tuple(sides[LEFT]), tuple(sides[RIGHT])), gains=None))
    return (*out, now)


def slot_filter(slot) -> dict:
    kind, freq, gain, q = slot
    return {"type": "Biquad", "parameters": {"type": CAMILLA_TYPES[kind], "freq": float(freq),
                                             "gain": float(gain), "q": float(q)}}


def loudness_filter(play: StagePlay) -> dict:
    """CamillaDSP's Loudness on Aux4: off is its boosts at 0, so switching it
    changes values, not the pipeline; where it starts and its strength are
    the output's (G8)."""
    on, low = play.loudness, play.loudness_low_db
    return {"type": "Loudness", "parameters": {
        "fader": f"Aux{LOUDNESS_FADER}", "reference_level": play.loudness_ref_db,
        "low_boost": low if on else 0.0, "high_boost": round(low * LOUDNESS_TREBLE, 2) if on else 0.0,
        "attenuate_mid": False}}


def crossfeed_filters(key: str) -> dict:
    """Crossfeed's three filters for a preset (`CROSSFEED`): changed in place
    from one strength to another."""
    cut, _, shelf_hz, shelf_db, cross_db = CROSSFEED[key]
    return {
        "xf_direct": {"type": "Biquad", "parameters": {"type": "Lowshelf", "freq": shelf_hz, "gain": shelf_db,
                                                       "q": CROSSFEED_Q}},
        "xf_cross": {"type": "Biquad", "parameters": {"type": "LowpassFO", "freq": cut}},
        "xf_cross_gain": {"type": "Gain", "parameters": {"gain": cross_db, "scale": "dB"}},
    }


def _mixer(inputs: int, outputs: int, mapping) -> dict:
    return {"channels": {"in": inputs, "out": outputs},
            "mapping": [{"dest": dest, "sources": [{"channel": c, "gain": 0, "inverted": False} for c in sources]}
                        for dest, sources in mapping]}


#: Crossfeed's mixers (Wang-Yue's layout): 0 the left direct, 1 the left
#: crossed to the right, 2 the right crossed to the left, 3 the right
#: direct; summed back to two.
CROSSFEED_MIXERS = {
    "xf_split": _mixer(2, 4, ((0, (0,)), (1, (0,)), (2, (1,)), (3, (1,)))),
    "xf_sum": _mixer(4, 2, ((0, (0, 2)), (1, (1, 3)))),
}


#: **Room correction's filters** (ADR-0175 item 1, ADR-0177 item 6): for each
#: speaker, eight Peaking slots for the bass's cuts, then six for the broad
#: corrections above it, up or down. All in the pipeline whenever it runs, at
#: 0 dB when unused, off, set to *Hear it without*, or (the six) under
#: *Bass*, so switching or comparing changes gains, never the pipeline's
#: shape (as the bands do).
ROOM_SLOTS = 8
ABOVE_SLOTS = 6
ABOVE_DB = 3.0
#: An unused slot: a Peaking filter at 0 dB passes its input unchanged.
ROOM_IDLE = (100.0, 0.0, 1.0)
ROOM_CHANNELS = ("l", "r")


@dataclass(frozen=True)
class RoomPlay:
    """**What room correction plays on the stage**, (left, right) each: the
    bass's cuts, the broad corrections above it, and `lift` - every filter
    as measured, which the headroom is taken from whatever plays (ADR-0177
    item 7). No `lift`: no headroom for it (a run's check plays its sweeps
    lower instead). `delay`: each speaker's, in ms, so both arrive at the
    seat together (ADR-0185 D2); `level`: each speaker's, in dB, the louder
    turned down to the quieter (ADR-0187 D2) - a cut, so no headroom."""
    cuts: tuple = ((), ())
    above: tuple = ((), ())
    lift: tuple | None = None
    delay: tuple = (0.0, 0.0)
    level: tuple = (0.0, 0.0)


def room_filter_name(channel: int, slot: int) -> str:
    return f"room_{ROOM_CHANNELS[channel]}_{slot + 1}"


def room_delay_name(channel: int) -> str:
    return f"room_{ROOM_CHANNELS[channel]}_delay"


def room_level_name(channel: int) -> str:
    return f"room_{ROOM_CHANNELS[channel]}_level"


#: The most a speaker is turned down to match the other (ADR-0187 D2): far
#: past any pair that plays together; a reading beyond it is not a level.
MAX_LEVEL_DB = 12.0


def room_levels(room) -> tuple[float, float]:
    """**Each speaker's level** (dB, ADR-0187 D2) from `room`: a
    `RoomPlay`'s, else none; cuts only. In the pipeline always, at 0 dB when
    unused, as the delay is."""
    if isinstance(room, RoomPlay) and room.level:
        return tuple(max(-MAX_LEVEL_DB, min(0.0, float(g))) for g in room.level)[:2]
    return (0.0, 0.0)


def room_delays(room) -> tuple[float, float]:
    """**Each speaker's delay** (ms, ADR-0185 D2) from `room`: a `RoomPlay`'s,
    else none. In the pipeline always, at 0 ms when unused, so a new
    measurement or *Hear it without* changes a value, never its shape."""
    if isinstance(room, RoomPlay) and room.delay:
        return tuple(max(0.0, float(d)) for d in room.delay)[:2]
    return (0.0, 0.0)


def room_slots(cuts, above=()) -> tuple[tuple[float, float, float], ...]:
    """One speaker's filters as the stage's fourteen slots, (freq, gain, q)
    each: the cuts (never above 0 dB) in the first eight, the broad ones
    (within ±3 dB) in the last six, the rest idle."""
    out = []
    for c in list(cuts or ())[:ROOM_SLOTS]:
        freq, gain, q = (float(v) for v in c)
        out.append((freq, min(gain, 0.0), q))
    out += [ROOM_IDLE] * (ROOM_SLOTS - len(out))
    for c in list(above or ())[:ABOVE_SLOTS]:
        freq, gain, q = (float(v) for v in c)
        out.append((freq, max(-ABOVE_DB, min(gain, ABOVE_DB)), q))
    return tuple(out) + (ROOM_IDLE,) * (ROOM_SLOTS + ABOVE_SLOTS - len(out))


def room_stage(room) -> tuple[tuple[tuple[float, float, float], ...], ...]:
    """Both speakers' slots from `room`: None, a `RoomPlay`, or (left cuts,
    right cuts)."""
    if isinstance(room, RoomPlay):
        return room_slots(room.cuts[0], room.above[0]), room_slots(room.cuts[1], room.above[1])
    left, right = room if room is not None else ((), ())
    if len(left) == len(right) == ROOM_SLOTS + ABOVE_SLOTS:
        # The stage's slots already (the engine keeps them so): as they are.
        return (room_slots(left[:ROOM_SLOTS], left[ROOM_SLOTS:]),
                room_slots(right[:ROOM_SLOTS], right[ROOM_SLOTS:]))
    return room_slots(left), room_slots(right)


def room_lift(room) -> tuple | None:
    """The filters `headroom_db` lifts by, as a key it can cache on."""
    if not isinstance(room, RoomPlay) or not room.lift:
        return None
    return tuple(tuple((float(f), float(g), float(q)) for f, g, q in channel) for channel in room.lift)


def camilla_config(rate: int, fmt: str, channels: int, gains, playback: str, room=None, delays=None,
                   levels=None, ramps: bool = True) -> dict:
    """**CamillaDSP's configuration for one stream**: captured from the
    loopback at the stream's own rate, format and channels (the renderer
    opened it first and set them), lowered on the headroom fader, then each
    side's twelve band slots (`gains`: the ten bands, or a `StagePlay`), room
    correction's filters for each speaker (`room`, as `room_stage` takes it)
    after its delay (`delays`, ms, or `room`'s) and its level (`levels`, dB,
    or `room`'s), loudness, crossfeed while it is on (two channels), and each
    side's balance; played to `playback` (the rest of the output's chain).

    `ramps` False: the `Volume` filters made without their ramps, for a
    stream's start (`VOLUME_FILTERS`).

    Rate adjust tunes the loopback's clock to the card's (*PCM Rate Shift*),
    which passes the samples through unchanged; `stop_on_inactive` lets the
    loopback go when the stream ends, so the next one can open at its own
    rate (Finding 138)."""
    if fmt not in FORMATS:
        raise EqualiserError(f"CamillaDSP does not take {fmt}.")
    play = gains if isinstance(gains, StagePlay) else StagePlay((ten_slots(gains_from(gains)),) * 2,
                                                                gains=gains_from(gains))
    filters = {"headroom": {"type": "Volume",
                            "parameters": {"ramp_time": HEADROOM_RAMP_MS, "fader": f"Aux{HEADROOM_FADER}"}},
               "loudness": loudness_filter(play)}
    for side in (LEFT, RIGHT):
        for slot, value in enumerate(play.slots[side]):
            filters[slot_name(side, slot)] = slot_filter(value)
        filters[f"balance_{SIDES[side]}"] = {"type": "Volume", "parameters": {
            "ramp_time": BALANCE_RAMP_MS, "fader": f"Aux{BALANCE_FADERS[side]}"}}
    pipeline = [{"type": "Filter", "names": ["headroom"]}]
    for channel in range(channels):
        side = RIGHT if channel == 1 else LEFT
        pipeline.append({"type": "Filter", "channels": [channel],
                         "names": [slot_name(side, slot) for slot in range(SLOTS)]})
    delays = room_delays(room) if delays is None else tuple(delays)
    levels = room_levels(room) if levels is None else tuple(levels)
    for channel, slots in enumerate(room_stage(room)[:min(channels, len(ROOM_CHANNELS))]):
        names = [room_delay_name(channel), room_level_name(channel)]
        filters[names[0]] = {"type": "Delay", "parameters": {"delay": delays[channel], "unit": "ms"}}
        filters[names[1]] = {"type": "Gain", "parameters": {"gain": levels[channel], "scale": "dB"}}
        for slot, (freq, gain, q) in enumerate(slots):
            name = room_filter_name(channel, slot)
            filters[name] = {"type": "Biquad",
                             "parameters": {"type": "Peaking", "freq": freq, "gain": gain, "q": q}}
            names.append(name)
        pipeline.append({"type": "Filter", "channels": [channel], "names": names})
    pipeline.append({"type": "Filter", "names": ["loudness"]})
    config = {
        "title": "Gexis Player equaliser",
        "devices": {
            "samplerate": rate,
            "chunksize": chunksize(rate),
            "enable_rate_adjust": True,
            "capture": {"type": "Alsa", "channels": channels, "device": "hw:Loopback,1,0",
                        "format": FORMATS[fmt], "stop_on_inactive": True},
            "playback": {"type": "Alsa", "channels": channels, "device": playback},
        },
        "filters": filters,
    }
    if play.crossfeed != "off" and channels == 2:
        filters.update(crossfeed_filters(play.crossfeed))
        config["mixers"] = dict(CROSSFEED_MIXERS)
        pipeline += [{"type": "Mixer", "name": "xf_split"},
                     {"type": "Filter", "channels": [0], "names": ["xf_direct"]},
                     {"type": "Filter", "channels": [1], "names": ["xf_cross", "xf_cross_gain"]},
                     {"type": "Filter", "channels": [2], "names": ["xf_cross", "xf_cross_gain"]},
                     {"type": "Filter", "channels": [3], "names": ["xf_direct"]},
                     {"type": "Mixer", "name": "xf_sum"}]
    if channels >= 2:
        for channel in (LEFT, RIGHT):
            pipeline.append({"type": "Filter", "channels": [channel], "names": [f"balance_{SIDES[channel]}"]})
    config["pipeline"] = pipeline
    if not ramps:
        for name in VOLUME_FILTERS:
            filters[name]["parameters"]["ramp_time"] = 0
    return config
