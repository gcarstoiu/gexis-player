# SPDX-License-Identifier: GPL-3.0-or-later
"""**Room correction's numbers** (ADR-0175, Phase 29; ADR-0177, Phase 30):
the sweep and what a recording of it says about the room, the average of the
positions, the target, the cuts in the bass and the broad corrections above
it worked out from them.

Pure numpy, no device: `room_run.py` plays and records, this works on the
samples. Everything is in dB on one grid, 1/24 octave from 15 Hz (item 10)
to 20 kHz (Phase 30: the sweeps to 20 kHz, George 2026-11-07), smoothed to
1/6 octave (item 5).

**The cuts are Peaking filters** (item 1), the RBJ cookbook's, as
CamillaDSP computes them (`equaliser.band_db` for one); a cut's response here
is the one the stage plays. So are the broad corrections above the bass
(ADR-0177 item 4), up or down.
"""
from __future__ import annotations

import functools
import math
from dataclasses import dataclass

import numpy as np

#: The microphone's own rate (Finding 124): the sweeps are played and
#: recorded at it.
FS = 48000
#: The band looked at, and the grid on it (item 10: 1/24 octave).
F_LO, F_HI = 15.0, 20000.0
STEPS_PER_OCTAVE = 24
GRID = F_LO * 2 ** (np.arange(int(STEPS_PER_OCTAVE * math.log2(F_HI / F_LO)) + 1) / STEPS_PER_OCTAVE)
#: The bass limit (decision 3) and the lowest a cut is fitted from: below
#: 20 Hz the speakers roll off, which is no room's doing.
LIMIT = 250.0
FIT_LO = 20.0
#: What the chart shows (the design: 15-300 Hz).
CHART_HI = 300.0
#: **The bass's cuts fitted on finer detail** (ADR-0187 C5, kept with D5 on
#: Finding 158): a grid of 1/96 octave to twice the limit, the curves on it
#: smoothed to 1/48 octave below 100 Hz, widening to 1/24 at the limit
#: (REW's variable smoothing), 1/6 above it as everywhere else. Only the
#: cuts are fitted on it; every curve kept and drawn stays on `GRID`.
FINE_STEPS = 96
FINE_GRID = F_LO * 2 ** (np.arange(int(FINE_STEPS * math.log2(2 * LIMIT / F_LO)) + 1) / FINE_STEPS)

#: The sweep (item 4): logarithmic, 10 Hz to 20 kHz (Phase 30). 8 s keeps
#: the bass's time in each octave, so its signal over the room's noise, as
#: Phase 29's 5 s to 1 kHz had it (0.73 s an octave against 0.75); the time
#: is settled after the measurement of George's room.
SWEEP_LO, SWEEP_HI, SWEEP_S = 10.0, 20000.0, 8.0
#: Where the level is read - the noise's and a sweep's alike: the bass, so
#: about 60 dB at the seat means what it did in Phase 29.
LEVEL_BAND = (20.0, 500.0)
#: How much of the room's answer is kept: a second holds the bass's decay
#: and resolves 1 Hz; the harmonics' copies land before the arrival and are
#: left out with what comes before it.
WINDOW_S = 1.0
PRE_S = 0.005

#: The design's limits (item 6, decision 2): cuts only, up to eight per
#: channel, at most 12 dB, Q from 1 to 15; a peak under 1 dB is left.
MAX_CUTS = 8
MAX_CUT_DB = 12.0
Q_MIN, Q_MAX = 1.0, 15.0
PEAK_MIN_DB = 1.0
#: A cut smaller than this is dropped rather than kept as nothing.
CUT_MIN_DB = 0.5
#: Item 6, criterion 2: a position made worse by more than this at a cut
#: counts against it; most positions against it hold it back (George,
#: 2026-11-05: on sofapi one position of five held every cut at the room's
#: main peak to 1-2 dB).
WORSE_DB = 1.0
#: Item 4: two sweeps of a position that differ by more than this somewhere
#: below the limit were disturbed (a door, a voice), and are repeated. To be
#: checked against the microphone's own repeats in a quiet room - from the
#: logs ADR-0185 C4 keeps.
AGREE_DB = 1.5
#: **ADR-0185 C3: two sweeps are compared only where each is this far over
#: its own noise** - there noise alone moves a curve by under 1 dB
#: (20·log10(1 + 10^(-20/20)) = 0.83 dB), so a gap over `AGREE_DB` is a
#: disturbance. Below it the sweeps are averaged, not repeated.
JUDGE_SNR_DB = 20.0
#: A point still under this over the noise once the sweeps are averaged is
#: left uncorrected: nothing is fitted to noise.
TRUST_SNR_DB = 10.0

#: **Above the bass** (ADR-0177). The speaker's own slope (item 2): a straight
#: line on a log axis, fitted to the positions' average at 1/3 octave from
#: 300 Hz to 10 kHz.
SLOPE_FIT = (300.0, 10000.0)
SMOOTH_ABOVE = 1 / 3
#: The broad corrections (item 4): up to six, from the limit to 14 kHz
#: (decision 2), each and all together within 3 dB up or down (George,
#: 2026-11-07), Q 0.5 to 2, a third of an octave apart; a gap under 1.5 dB
#: is left.
ABOVE_HI = 14000.0
MAX_ABOVE = 6
ABOVE_DB = 3.0
ABOVE_Q_MIN, ABOVE_Q_MAX = 0.5, 2.0
ABOVE_APART = 1 / 3
ABOVE_LEAVE_DB = 1.5
#: Less where the positions disagree (item 4): from this standard deviation
#: of theirs at 1/3 octave a gap counts for less, and from this not at all.
SPREAD_DB = (1.5, 3.0)
#: Where *within N dB of the speaker's own balance* is read (the design).
WITHIN = (300.0, 14000.0)


def target_db(f) -> np.ndarray:
    """**The target** (decision 1): a gentle rise below about 80 Hz, +3 dB
    at the bottom, on a level the room sets (`Design.offset`)."""
    f = np.asarray(f, dtype=float)
    return 3.0 / (1.0 + (f / 70.0) ** 4)


# ---- the sweep -------------------------------------------------------------------


def log_sweep(fs: int = FS, f1: float = SWEEP_LO, f2: float = SWEEP_HI, seconds: float = SWEEP_S) -> np.ndarray:
    """An exponential sine sweep at full scale, faded in and out so it
    starts and ends without a click."""
    n = int(round(seconds * fs))
    t = np.arange(n) / fs
    k = math.log(f2 / f1)
    x = np.sin(2 * math.pi * f1 * seconds / k * (np.exp(t * k / seconds) - 1))
    fade_in, fade_out = int(0.1 * fs), int(0.02 * fs)
    x[:fade_in] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(fade_in) / fade_in)
    x[-fade_out:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(fade_out) / fade_out)
    return x


def deconvolve(recording, played, fs: int = FS, band=(SWEEP_LO, SWEEP_HI)) -> np.ndarray:
    """The recording's spectrum over the sweep's, regularised outside the
    sweep's band, so its level is the room's own whatever the sweep's was:
    the whole circular impulse response, unwindowed."""
    recording = np.asarray(recording, dtype=float)
    played = np.asarray(played, dtype=float)
    n = 1 << int(math.ceil(math.log2(len(recording) + len(played))))
    R = np.fft.rfft(recording, n)
    X = np.fft.rfft(played, n)
    f = np.fft.rfftfreq(n, 1 / fs)
    power = np.abs(X) ** 2
    inside = (f >= band[0]) & (f <= band[1])
    eps = 1e-3 * (np.mean(power[inside]) if inside.any() else 1.0)
    H = R * np.conj(X) / (power + eps)
    H[~inside] *= 0.0
    return np.fft.irfft(H, n)


def _window(ir, start: int, fs: int = FS) -> np.ndarray:
    """`WINDOW_S` of `ir` from `start`, its end faded."""
    out = np.zeros(int(WINDOW_S * fs))
    part = ir[start:start + len(out)]
    out[:len(part)] = part
    tail = len(out) // 5
    if tail:
        out[-tail:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(tail) / tail)
    return out


def transfer(recording, played, fs: int = FS, band=(SWEEP_LO, SWEEP_HI)) -> np.ndarray:
    """**The room's impulse response** from a recording of `played`
    (`deconvolve`), starting at the arrival, `WINDOW_S` long, its end
    faded."""
    return from_arrival(deconvolve(recording, played, fs, band), fs)


def from_arrival(ir, fs: int = FS) -> np.ndarray:
    """A whole response (`deconvolve`) windowed from just before its
    arrival: the direct sound arrives in the first half (the recording
    started before the sweep); later than that is the circular wrap."""
    peak = int(np.argmax(np.abs(ir[: len(ir) // 2])))
    return _window(ir, max(0, peak - int(PRE_S * fs)), fs)


def response_db(ir, fs: int = FS, grid=GRID, fraction=6) -> np.ndarray:
    """**The level at each grid point**, smoothed to 1/`fraction` octave: the
    power within ±1/(2·fraction) octave around it, averaged (item 5).
    `fraction` may be one per point (`fine_fractions`)."""
    ir = np.asarray(ir, dtype=float)
    n = max(1 << 18, 1 << int(math.ceil(math.log2(len(ir)))))
    spectrum = np.abs(np.fft.rfft(ir, n)) ** 2
    f = np.fft.rfftfreq(n, 1 / fs)
    half = 2 ** (1 / (2 * np.asarray(fraction, dtype=float)))
    # Cumulative power, so each band is a difference of two lookups.
    cum = np.concatenate(([0.0], np.cumsum(spectrum)))
    lo = np.searchsorted(f, np.asarray(grid) / half)
    hi = np.searchsorted(f, np.asarray(grid) * half, side="right")
    hi = np.maximum(hi, lo + 1)
    mean = (cum[hi] - cum[lo]) / (hi - lo)
    return 10 * np.log10(np.maximum(mean, 1e-30))


def fine_fractions(grid=FINE_GRID) -> np.ndarray:
    """C5's smoothing per point: 1/48 octave to 100 Hz, from there to 1/24
    at the limit, 1/6 above it."""
    f = np.asarray(grid, dtype=float)
    frac = np.full(f.shape, 6.0)
    frac[f <= 100] = 48.0
    mid = (f > 100) & (f <= LIMIT)
    frac[mid] = 48.0 * 2 ** (-np.log2(f[mid] / 100) / np.log2(LIMIT / 100))
    return frac


def response_fine(ir, fs: int = FS) -> np.ndarray:
    """A windowed response on `FINE_GRID` at C5's smoothing."""
    return response_db(ir, fs, FINE_GRID, fine_fractions())


def head_counts_more(positions) -> np.ndarray:
    """**The head counts as much as the other positions together** (ADR-0187
    D5, kept on Finding 158): the first, the head, repeated so it is half
    the set - in the power average and in every vote of the positions."""
    p = np.asarray(positions, dtype=float)
    return p if len(p) < 3 else np.concatenate([p[:1]] * (len(p) - 2) + [p])


def power_average(curves) -> np.ndarray:
    """The positions together (item 5): their power averaged, in dB."""
    curves = np.asarray(curves, dtype=float)
    return 10 * np.log10(np.mean(10 ** (curves / 10), axis=0))


def agree_db(a, b, grid=GRID, lo: float = FIT_LO, hi: float = LIMIT, judged=None) -> float:
    """How far two sweeps of one position differ where it matters: the
    largest gap between their curves from 20 Hz to the limit - only where
    `judged` (ADR-0185 C3: both well over their noise); 0 where nothing is."""
    return gap_at(a, b, grid, lo, hi, judged)[0]


def gap_at(a, b, grid=GRID, lo: float = FIT_LO, hi: float = LIMIT, judged=None) -> tuple[float, float | None]:
    """`agree_db`, and the frequency of that largest gap (None: nothing
    judged)."""
    grid = np.asarray(grid)
    inside = (grid >= lo) & (grid <= hi)
    if judged is not None:
        inside = inside & np.asarray(judged, dtype=bool)
    if not inside.any():
        return 0.0, None
    gaps = np.where(inside, np.abs(np.asarray(a) - np.asarray(b)), -np.inf)
    i = int(np.argmax(gaps))
    return float(gaps[i]), float(grid[i])


def band_power(x, fs: int = FS, grid=GRID, fraction: int = 6) -> np.ndarray:
    """**Power per frequency bin, per sample**, at each grid point, over
    ±1/(2·fraction) octave: a recording's or the quiet room's, comparable
    whatever their lengths (ADR-0185 C3)."""
    x = np.asarray(x, dtype=float)
    n = 1 << int(math.ceil(math.log2(max(len(x), 2))))
    spectrum = np.abs(np.fft.rfft(x, n)) ** 2 / max(len(x), 1)
    f = np.fft.rfftfreq(n, 1 / fs)
    half = 2 ** (1 / (2 * fraction))
    cum = np.concatenate(([0.0], np.cumsum(spectrum)))
    lo = np.searchsorted(f, np.asarray(grid) / half)
    hi = np.maximum(np.searchsorted(f, np.asarray(grid) * half, side="right"), lo + 1)
    return (cum[hi] - cum[lo]) / (hi - lo)


def noise_curve(noise, played, length: int, fs: int = FS, grid=GRID, seed: int = 0) -> np.ndarray:
    """**The room's noise as a sweep's curve holds it** (ADR-0185 C3): noise
    with the quiet room's spectrum (`noise`, its `band_power`), as long as
    the recording, through the same deconvolution, window and smoothing as
    the sweep's answer - so the two compare point by point."""
    n = 1 << int(math.ceil(math.log2(max(length, 2))))
    f = np.fft.rfftfreq(n, 1 / fs)
    grid = np.asarray(grid, dtype=float)
    power = np.interp(np.log(np.maximum(f, grid[0])), np.log(grid), np.asarray(noise, dtype=float))
    white = np.random.default_rng(seed).standard_normal(length)
    x = np.fft.irfft(np.fft.rfft(white, n) * np.sqrt(power), n)[:length]
    ir = deconvolve(x, played, fs)
    return response_db(_window(ir, int(0.3 * fs), fs), fs, grid)


def snr_db(curve, noise) -> np.ndarray:
    """**How far a sweep's curve stands over the room's noise** at each
    point (ADR-0185 C3), both from `response_db` - the curve as measured
    (before the microphone's calibration) and `noise_curve`: what the curve
    holds over the noise's part of it."""
    excess = 10 ** ((np.asarray(curve, dtype=float) - np.asarray(noise, dtype=float)) / 10) - 1.0
    return 10 * np.log10(np.maximum(excess, 1e-3))


def averaged_snr(snrs) -> np.ndarray:
    """The signal over noise of the power average of sweeps each this far
    over their noise (ADR-0185 C3), as far as the noise moves the curve: its
    random part falls with their number; what it adds on average stays,
    under 0.5 dB from 10 dB over it (10·log10(1 + 10^(-10/10)) = 0.41 dB)."""
    snrs = np.asarray(snrs, dtype=float)
    noise = np.mean(10 ** (-snrs / 10), axis=0) / len(snrs)
    return -10 * np.log10(np.maximum(noise, 1e-30))


# ---- the level -----------------------------------------------------------------------


def pink_noise(seconds: float, fs: int = FS, lo: float = LEVEL_BAND[0], hi: float = LEVEL_BAND[1],
               seed: int = 0) -> np.ndarray:
    """Pink noise in the band measured, at an RMS of 1 (the level is set by
    the caller), faded in and out."""
    n = int(round(seconds * fs))
    rng = np.random.default_rng(seed)
    spectrum = rng.standard_normal(n // 2 + 1) + 1j * rng.standard_normal(n // 2 + 1)
    f = np.fft.rfftfreq(n, 1 / fs)
    shape = np.zeros_like(f)
    inside = (f >= lo) & (f <= hi)
    shape[inside] = 1 / np.sqrt(f[inside])
    x = np.fft.irfft(spectrum * shape, n)
    x /= np.sqrt(np.mean(x ** 2))
    fade = int(0.05 * fs)
    ramp = 0.5 - 0.5 * np.cos(np.pi * np.arange(fade) / fade)
    x[:fade] *= ramp
    x[-fade:] *= ramp[::-1]
    return x


def band_level_db(x, fs: int = FS, lo: float = LEVEL_BAND[0], hi: float = LEVEL_BAND[1]) -> float:
    """The RMS of `x` within the band, in dB of full scale (a full-scale
    sine reads -3)."""
    x = np.asarray(x, dtype=float)
    if not len(x):
        return -200.0
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / fs)
    inside = (f >= lo) & (f <= hi)
    # Parseval: the band's share of the mean square.
    power = 2 * np.sum(np.abs(X[inside]) ** 2) / len(x) ** 2
    return 10 * math.log10(max(power, 1e-30))


# ---- the cuts --------------------------------------------------------------------


@dataclass(frozen=True)
class Cut:
    freq: float
    gain: float     # dB, below zero
    q: float

    def as_dict(self) -> dict:
        return {"freq": round(self.freq, 1), "gain": round(self.gain, 1), "q": round(self.q, 2)}


def peaking_h(freq: float, gain: float, q: float, f, fs: int = FS) -> np.ndarray:
    """One Peaking filter's complex response at `f` (RBJ cookbook)."""
    f = np.asarray(f, dtype=float)
    if not gain:
        return np.ones_like(f, dtype=complex)
    a = 10 ** (gain / 40)
    w0 = 2 * math.pi * freq / fs
    alpha = math.sin(w0) / (2 * q)
    c = math.cos(w0)
    b0, b1, b2 = 1 + alpha * a, -2 * c, 1 - alpha * a
    a0, a1, a2 = 1 + alpha / a, -2 * c, 1 - alpha / a
    z = np.exp(-1j * 2 * np.pi * f / fs)
    return (b0 + b1 * z + b2 * z * z) / (a0 + a1 * z + a2 * z * z)


def peaking_db(freq: float, gain: float, q: float, f, fs: int = FS) -> np.ndarray:
    """One Peaking filter's response in dB at `f` (RBJ cookbook)."""
    if not gain:
        return np.zeros_like(np.asarray(f, dtype=float))
    return 20 * np.log10(np.abs(peaking_h(freq, gain, q, f, fs)))


def through(ir, filters, fs: int = FS) -> np.ndarray:
    """`ir` played through `filters` (each with `freq`, `gain`, `q`): what
    the correction would make of it, the expected after (ADR-0187 C6)."""
    ir = np.asarray(ir, dtype=float)
    n = 1 << int(math.ceil(math.log2(len(ir) * 2)))
    f = np.fft.rfftfreq(n, 1 / fs)
    h = np.ones(len(f), dtype=complex)
    for x in filters:
        h *= peaking_h(x.freq, x.gain, x.q, f, fs)
    return np.fft.irfft(np.fft.rfft(ir, n) * h, n)[:len(ir)]


def cuts_db(cuts, f, fs: int = FS) -> np.ndarray:
    total = np.zeros(np.shape(f), dtype=float)
    for c in cuts:
        total += peaking_db(c.freq, c.gain, c.q, f, fs)
    return total


@dataclass(frozen=True)
class Broad:
    """A broad correction above the bass (ADR-0177 item 4): up or down."""
    freq: float
    gain: float     # dB, within ±ABOVE_DB
    q: float

    def as_dict(self) -> dict:
        return {"freq": round(self.freq, 1), "gain": round(self.gain, 1), "q": round(self.q, 2)}


@dataclass(frozen=True)
class Design:
    """What one channel's measurement gives: the cuts in the bass, the broad
    corrections above it, and the curves the screens draw - all on `GRID`,
    relative to `offset` (the target's level at the limit)."""
    cuts: tuple[Cut, ...]
    offset: float
    before: np.ndarray          # the positions' average
    target: np.ndarray
    after: np.ndarray           # expected: the positions corrected, averaged
    positions: np.ndarray       # (3, len(GRID))
    broad: tuple[Broad, ...] = ()
    #: Expected with the bass's cuts alone (*Bass*).
    after_bass: np.ndarray | None = None
    #: *Within N dB of the speaker's own balance* (`within_db`): the room's
    #: own, and the after; None for *Both*.
    room_within: float | None = None
    within: float | None = None

    @property
    def nothing_to_cut(self) -> bool:
        return not self.cuts

    @property
    def nothing_to_correct(self) -> bool:
        return not self.cuts and not self.broad


def _fit_range(grid) -> np.ndarray:
    grid = np.asarray(grid)
    return (grid >= FIT_LO) & (grid <= LIMIT)


def _peak(residual, grid, inside) -> tuple[float, float, float] | None:
    """The highest point of `residual` inside the fit range above
    `PEAK_MIN_DB`: (frequency, height, Q from where it falls to half)."""
    masked = np.where(inside, residual, -np.inf)
    i = int(np.argmax(masked))
    height = float(masked[i])
    if height <= PEAK_MIN_DB:
        return None
    half = height / 2
    lo = i
    while lo > 0 and inside[lo - 1] and residual[lo - 1] > half:
        lo -= 1
    hi = i
    while hi < len(grid) - 1 and inside[hi + 1] and residual[hi + 1] > half:
        hi += 1
    # Between grid points where it crosses half, on a log axis.
    def cross(j, k):
        a, b = residual[j], residual[k]
        t = 0.5 if a == b else (half - a) / (b - a)
        t = min(max(t, 0.0), 1.0)
        return math.exp(math.log(grid[j]) + t * (math.log(grid[k]) - math.log(grid[j])))
    f_lo = cross(lo - 1, lo) if lo > 0 else grid[lo] / 2 ** (1 / 48)
    f_hi = cross(hi, hi + 1) if hi < len(grid) - 1 else grid[hi] * 2 ** (1 / 48)
    # The top between its neighbours, on a log axis.
    f0 = float(grid[i])
    if 0 < i < len(grid) - 1:
        y0, y1, y2 = residual[i - 1], residual[i], residual[i + 1]
        den = y0 - 2 * y1 + y2
        if den < 0:
            shift = 0.5 * (y0 - y2) / den
            # The grid's own step, so a finer grid (C5) places it as finely.
            f0 = float(math.exp(math.log(grid[i]) + shift * math.log(grid[i + 1] / grid[i])))
    q = f0 / max(f_hi - f_lo, 1e-6)
    return f0, min(height, MAX_CUT_DB), min(max(q, Q_MIN), Q_MAX)


def _refine(cuts: list[Cut], before, desired, grid, weight) -> list[Cut]:
    """**The cuts fitted together** (item 6): their gains and widths by
    damped least squares on the gap to `desired`, held inside the limits."""
    if not cuts:
        return cuts
    freqs = np.array([c.freq for c in cuts])
    params = np.concatenate([[c.gain for c in cuts], [math.log(c.q) for c in cuts]])
    k = len(cuts)
    lo = np.concatenate([np.full(k, -MAX_CUT_DB), np.full(k, math.log(Q_MIN))])
    hi = np.concatenate([np.zeros(k), np.full(k, math.log(Q_MAX))])

    def residual(p):
        total = np.zeros(len(grid))
        for j in range(k):
            total += peaking_db(freqs[j], p[j], math.exp(p[k + j]), grid)
        return (before + total - desired) * weight

    lam = 1e-2
    r = residual(params)
    cost = float(r @ r)
    for _ in range(40):
        jac = np.empty((len(grid), 2 * k))
        for j in range(2 * k):
            step = 1e-4 if j < k else 1e-4
            p = params.copy()
            p[j] += step
            jac[:, j] = (residual(p) - r) / step
        a = jac.T @ jac
        g = jac.T @ r
        improved = False
        for _ in range(8):
            delta = np.linalg.solve(a + lam * np.diag(np.diag(a) + 1e-9), -g)
            trial = np.clip(params + delta, lo, hi)
            rt = residual(trial)
            ct = float(rt @ rt)
            if ct < cost:
                params, r, cost = trial, rt, ct
                lam = max(lam / 3, 1e-6)
                improved = True
                break
            lam *= 4
        if not improved or float(np.max(np.abs(delta))) < 1e-4:
            break
    return [Cut(float(freqs[j]), float(params[j]), float(math.exp(params[k + j]))) for j in range(k)]


def _no_position_worse(cuts: list[Cut], positions, target, grid) -> list[Cut]:
    """**Most positions not made worse** (item 6, criterion 2): a cut that
    leaves more than half the positions more than `WORSE_DB` further from
    the target at its frequency is made smaller until it does not; one that
    comes to nothing is dropped. A single position in a dip the others do
    not share is outvoted."""
    cuts = list(cuts)
    for _ in range(60):
        changed = False
        for idx, cut in enumerate(cuts):
            at = np.array([cut.freq])
            t = float(np.interp(math.log(cut.freq), np.log(grid), target))
            total = float(cuts_db(cuts, at)[0])
            worse = 0
            for pos in positions:
                p = float(np.interp(math.log(cut.freq), np.log(grid), pos))
                if abs(p + total - t) - abs(p - t) > WORSE_DB:
                    worse += 1
            if worse * 2 > len(positions):
                cuts[idx] = Cut(cut.freq, cut.gain * 0.8, cut.q)
                changed = True
        cuts = [c for c in cuts if c.gain <= -CUT_MIN_DB]
        if not changed:
            break
    return cuts


# ---- above the bass (ADR-0177) -----------------------------------------------------


def smooth(curve, octave: float = SMOOTH_ABOVE) -> np.ndarray:
    """A grid curve's power averaged over ±`octave`/2 around each point."""
    p = 10 ** (np.asarray(curve, dtype=float) / 10)
    k = max(1, int(round(STEPS_PER_OCTAVE * octave / 2)))
    cum = np.concatenate(([0.0], np.cumsum(p)))
    i = np.arange(len(p))
    lo, hi = np.maximum(i - k, 0), np.minimum(i + k + 1, len(p))
    return 10 * np.log10((cum[hi] - cum[lo]) / (hi - lo))


def slope(before, grid=GRID) -> np.ndarray:
    """**The speaker's own slope** (item 2): the straight line, on a log
    axis, through the average at 1/3 octave from 300 Hz to 10 kHz."""
    grid = np.asarray(grid, dtype=float)
    fit = (grid >= SLOPE_FIT[0]) & (grid <= SLOPE_FIT[1])
    a, b = np.polyfit(np.log2(grid[fit]), smooth(before)[fit], 1)
    return a * np.log2(grid) + b


def full_target(line, grid=GRID) -> tuple[np.ndarray, float]:
    """**One target throughout** (item 3): the bass's rise on the line's
    level where they meet, at the limit, and the line above it. The level,
    with it."""
    grid = np.asarray(grid, dtype=float)
    level = float(np.interp(math.log(LIMIT), np.log(grid), line))
    return target_db(grid) + np.where(grid <= LIMIT, level, line), level


def within_db(curve, target, grid=GRID) -> float:
    """*Within N dB of the speaker's own balance* (the design): the largest
    gap from the target from 300 Hz to 14 kHz at 1/3 octave, rounded up to
    0.5 dB."""
    grid = np.asarray(grid)
    inside = (grid >= WITHIN[0]) & (grid <= WITHIN[1])
    gap = float(np.max(np.abs(smooth(curve) - np.asarray(target))[inside]))
    return math.ceil(gap * 2 - 1e-9) / 2


def spread_weight(positions) -> np.ndarray:
    """**Less where the positions disagree** (item 4): 1 up to a standard
    deviation of `SPREAD_DB[0]` among them at 1/3 octave, 0 from
    `SPREAD_DB[1]`."""
    std = np.std(np.array([smooth(p) for p in positions]), axis=0)
    lo, hi = SPREAD_DB
    return np.clip((hi - std) / (hi - lo), 0.0, 1.0)


def _apart(freq: float, others) -> bool:
    return all(abs(math.log2(freq / f)) >= ABOVE_APART for f in others)


def _broad_fit(gap, inside, grid) -> list[Broad]:
    """One at a time at the largest gap left, as wide as the gap is at half
    its height; then all together by damped least squares, the total held
    within ±3 dB. `gap` is already less where the positions disagree, so
    there the correction is held near none."""
    x = np.log2(grid)
    filters: list[Broad] = []
    passed: list[float] = []
    while len(filters) < MAX_ABOVE:
        residual = gap + cuts_db(filters, grid)
        masked = np.where(inside, residual, 0.0)
        for f in [b.freq for b in filters] + passed:
            masked[np.abs(x - math.log2(f)) < ABOVE_APART] = 0.0
        i = int(np.argmax(np.abs(masked)))
        height = float(masked[i])
        if abs(height) <= ABOVE_LEAVE_DB:
            break
        lo = hi = i
        while lo > 0 and inside[lo - 1] and abs(residual[lo - 1]) > abs(height) / 2 \
                and np.sign(residual[lo - 1]) == np.sign(height):
            lo -= 1
        while hi < len(grid) - 1 and inside[hi + 1] and abs(residual[hi + 1]) > abs(height) / 2 \
                and np.sign(residual[hi + 1]) == np.sign(height):
            hi += 1
        width = max(math.log2(grid[hi] / grid[lo]), 1 / 6)
        q = min(max(1 / (2 * math.sinh(math.log(2) / 2 * width)), ABOVE_Q_MIN), ABOVE_Q_MAX)
        gain = float(np.clip(-height, -ABOVE_DB, ABOVE_DB))
        if abs(gain) < CUT_MIN_DB:
            passed.append(float(grid[i]))
            continue
        filters.append(Broad(float(grid[i]), gain, q))
    if not filters:
        return filters
    k = len(filters)
    f0 = np.array([math.log2(b.freq) for b in filters])
    params = np.concatenate([[b.gain for b in filters], [math.log(b.q) for b in filters], f0])
    lo_b = np.concatenate([np.full(k, -ABOVE_DB), np.full(k, math.log(ABOVE_Q_MIN)),
                           np.maximum(f0 - ABOVE_APART / 2, math.log2(LIMIT))])
    hi_b = np.concatenate([np.full(k, ABOVE_DB), np.full(k, math.log(ABOVE_Q_MAX)),
                           np.minimum(f0 + ABOVE_APART / 2, math.log2(ABOVE_HI))])
    w = inside.astype(float)

    def residual(p):
        total = np.zeros(len(grid))
        for j in range(k):
            total += peaking_db(2 ** p[2 * k + j], p[j], math.exp(p[k + j]), grid)
        over = np.maximum(total - ABOVE_DB, 0) + np.maximum(-ABOVE_DB - total, 0)
        return np.concatenate([(gap + total) * w, 30 * over])

    lam = 1e-2
    r = residual(params)
    cost = float(r @ r)
    for _ in range(80):
        jac = np.empty((len(r), 3 * k))
        for j in range(3 * k):
            p = params.copy()
            p[j] += 1e-4
            jac[:, j] = (residual(p) - r) / 1e-4
        a = jac.T @ jac
        g = jac.T @ r
        improved = False
        for _ in range(8):
            delta = np.linalg.solve(a + lam * np.diag(np.diag(a) + 1e-9), -g)
            trial = np.clip(params + delta, lo_b, hi_b)
            rt = residual(trial)
            ct = float(rt @ rt)
            if ct < cost:
                params, r, cost = trial, rt, ct
                lam = max(lam / 3, 1e-6)
                improved = True
                break
            lam *= 4
        if not improved or float(np.max(np.abs(delta))) < 1e-4:
            break
    return [Broad(float(2 ** params[2 * k + j]), float(params[j]), float(math.exp(params[k + j])))
            for j in range(k)]


def _broad_majority(filters: list[Broad], positions, target, grid) -> list[Broad]:
    """**Most positions decide** (item 4), as for the bass's cuts: a filter
    that would leave more than half the positions more than `WORSE_DB`
    further from the target at its frequency is made smaller."""
    curves = [smooth(p) for p in positions]
    filters = list(filters)
    for _ in range(60):
        changed = False
        for idx, b in enumerate(filters):
            j = int(np.argmin(np.abs(np.log(grid) - math.log(b.freq))))
            total = float(cuts_db(filters, grid[j:j + 1])[0])
            worse = sum(1 for c in curves if abs(c[j] + total - target[j]) - abs(c[j] - target[j]) > WORSE_DB)
            if worse * 2 > len(curves):
                filters[idx] = Broad(b.freq, b.gain * 0.8, b.q)
                changed = True
        filters = [b for b in filters if abs(b.gain) >= CUT_MIN_DB]
        if not changed:
            break
    return filters


def _trusted(grid, trust) -> np.ndarray:
    """Where the curves are far enough over their noise to fit to (ADR-0185
    C3); everywhere when nothing says."""
    return np.ones(len(grid), dtype=bool) if trust is None else np.asarray(trust, dtype=bool)


def _broad(positions, bass, target, grid, trust=None) -> tuple[list[Broad], float]:
    """**The broad corrections above the bass** for one channel (item 4),
    with the bass's cuts in place, and the room's own figure: none when the
    room is within 1.5 dB of the target already. Nothing is fitted where
    the curves are not `trust`ed."""
    room_within = within_db(power_average(positions), target, grid)
    if room_within <= ABOVE_LEAVE_DB:
        return [], room_within
    inside = (grid >= LIMIT) & (grid <= ABOVE_HI) & _trusted(grid, trust)
    gap = (smooth(power_average(positions + bass)) - target) * spread_weight(positions)
    filters = _broad_fit(gap, inside, grid)
    filters = [b for b in filters if abs(b.gain) >= CUT_MIN_DB]
    filters = _broad_majority(filters, positions + bass, target, grid)
    return sorted(filters, key=lambda b: b.freq), room_within


# ---- one channel -----------------------------------------------------------------


def _target(before, grid, target) -> tuple[np.ndarray, float]:
    """The target and its level: from the curve's own slope (ADR-0177 items
    2-3), or one kept with a measurement - already on its level (0)."""
    if target is None:
        return full_target(slope(before, grid), grid)
    return np.asarray(target, dtype=float), 0.0


def _bass_cuts(positions, before, target, grid, trust=None) -> list[Cut]:
    """**The cuts in the bass** (ADR-0175 item 6): the highest peak above the
    target gets a Peaking cut fitted to its height and width, again while
    one stands more than 1 dB above, up to eight; then the cuts are fitted
    together, aiming the peaks at the target and leaving the dips and
    everything above the limit as they are; and a cut that would make most
    positions worse is made smaller. No peak is cut where the curves are not
    `trust`ed (ADR-0185 C3)."""
    inside = _fit_range(grid) & _trusted(grid, trust)
    # Peaks are brought to the target; dips and everything outside are
    # what they were, so a cut that digs into either costs.
    desired = np.where(inside, np.minimum(before, target), before)
    weight = np.where(grid <= 2 * LIMIT, 1.0, 0.0)

    cuts: list[Cut] = []
    for _ in range(MAX_CUTS):
        residual = before + cuts_db(cuts, grid) - target
        found = _peak(residual, grid, inside)
        if found is None:
            break
        f0, height, q = found
        cuts.append(Cut(f0, -height, q))
    cuts = _refine(cuts, before, desired, grid, weight)
    cuts = [c for c in cuts if c.gain <= -CUT_MIN_DB]
    cuts = _no_position_worse(cuts, positions, target, grid)
    cuts.sort(key=lambda c: c.freq)
    return cuts


def design(positions, grid=GRID, cuts=None, target=None, trust=None, head: bool = False) -> Design:
    """**The correction for one speaker** from its positions' curves:

    - the target: the speaker's own slope above the limit, the bass's rise
      below it on the slope's level there (ADR-0177 items 2-3), or `target`;
    - in the bass, cuts only: `cuts`, those designed from both speakers
      together (`together`, ADR-0175's amendment of 2026-11-17), or else
      the speaker's own (`_bass_cuts`);
    - above it, broad corrections up or down (`_broad`), with the bass's
      cuts in place.

    `trust`: where the curves are far enough over their noise to correct
    (ADR-0185 C3); nothing is fitted elsewhere. `head`: the first position
    counts as much as the others together (`head_counts_more`); the curves
    kept are the positions as measured."""
    grid = np.asarray(grid, dtype=float)
    measured = np.asarray(positions, dtype=float)
    positions = head_counts_more(measured) if head else measured
    before = power_average(positions)
    target, offset = _target(before, grid, target)
    cuts = _bass_cuts(positions, before, target, grid, trust) if cuts is None else list(cuts)
    bass = cuts_db(cuts, grid)
    broad, room_within = _broad(positions, bass, target, grid, trust)
    after = power_average(positions + bass + cuts_db(broad, grid))
    after_bass = power_average(positions + bass)
    return Design(tuple(cuts), offset, before - offset, target - offset, after - offset, measured - offset,
                  tuple(broad), after_bass - offset, room_within, within_db(after, target, grid))


def together(positions, grid=GRID, target=None, trust=None, head: bool = False, fine=None) -> Design:
    """**Both speakers together**, as the positions heard them, and the
    bass's cuts designed from them (ADR-0175's amendment, 2026-11-17: the
    bass is mostly the same in both channels, and each speaker cut alone
    left the two together under the target - Finding 151). The same cuts
    go on both speakers, so the after here is exact; nothing above the bass,
    which stays each speaker's.

    `head` as for `design`; `fine`: the same positions on `FINE_GRID`
    (`response_fine`), the cuts then fitted on them against the target
    carried over (ADR-0187 C5)."""
    grid = np.asarray(grid, dtype=float)
    measured = np.asarray(positions, dtype=float)
    positions = head_counts_more(measured) if head else measured
    before = power_average(positions)
    target, offset = _target(before, grid, target)
    if fine is None:
        cuts = _bass_cuts(positions, before, target, grid, trust)
    else:
        fine = np.asarray(fine, dtype=float)
        fine = head_counts_more(fine) if head else fine
        x = np.log(FINE_GRID)
        fine_target = np.interp(x, np.log(grid), target)
        fine_trust = None if trust is None else np.interp(x, np.log(grid), np.asarray(trust, dtype=float)) >= 0.5
        cuts = _bass_cuts(fine, power_average(fine), fine_target, FINE_GRID, fine_trust)
    after = power_average(positions + cuts_db(cuts, grid))
    return Design(tuple(cuts), offset, before - offset, target - offset, after - offset, measured - offset,
                  (), after - offset)


def peaks_down_db(before, after, grid=GRID) -> float:
    """*Peaks down by up to N dB*: the most the correction takes off, below
    the limit."""
    inside = np.asarray(grid) <= LIMIT
    return float(max(0.0, np.max((np.asarray(before) - np.asarray(after))[inside])))


#: **What the check takes out** (ADR-0187 D11, C13): a broad correction goes
#: when taking it out brings the five positions' weighted gap from the
#: target at its frequency down by at least this (the readings' tenth).
TAKE_OUT_DB = 0.1


def _weighted_gap(curves, target, freq: float, grid) -> float:
    """The positions' gap from the target at `freq`, at 1/3 octave, the head
    counting as much as the others together (`head_counts_more`)."""
    x = math.log(freq)
    t = float(np.interp(x, np.log(grid), target))
    return float(np.mean([abs(float(np.interp(x, np.log(grid), smooth(c))) - t)
                          for c in head_counts_more(curves)]))


def take_out(checked, target, broad, grid=GRID) -> tuple[list, list[tuple]]:
    """**The check takes out what makes it worse** (ADR-0187 D11, George
    2026-11-25; C13): on one speaker's checked curves (each position, with
    the correction on), each broad correction's response taken back out -
    exact for filters one after another - and the weighted gap at its
    frequency compared with and without it. The one whose removal helps
    most goes first, then the rest again, until none left makes it worse.
    `(kept, taken)`, taken as `(correction, gap with, gap without)`."""
    grid = np.asarray(grid)
    curves = np.asarray(checked, dtype=float)
    kept, taken = list(broad), []
    while kept:
        best = None
        for b in kept:
            without = curves - cuts_db([b], grid)
            with_db, without_db = _weighted_gap(curves, target, b.freq, grid), _weighted_gap(without, target, b.freq, grid)
            if round(with_db - without_db, 1) >= TAKE_OUT_DB and (best is None or with_db - without_db > best[1] - best[2]):
                best = (b, with_db, without_db)
        if best is None:
            break
        curves = curves - cuts_db([best[0]], grid)
        kept.remove(best[0])
        taken.append((best[0], round(best[1], 2), round(best[2], 2)))
    return kept, taken


def worse_positions(before_positions, after_positions, target, filters, grid=GRID) -> list[tuple[int, float]]:
    """Positions the measured check finds further from the target at a cut's
    or a broad correction's frequency than they were, by more than
    `WORSE_DB`: (position, by how much), position 1 first. Empty is *No
    position is worse than before*. Above the bass the curves are read at
    1/3 octave, as the corrections were made."""
    return [(n, db) for n, db, _ in worse_where(before_positions, after_positions, target, filters, grid)]


def worse_where(before_positions, after_positions, target, filters, grid=GRID) -> list[tuple[int, float, float]]:
    """`worse_positions` with the frequency of the filter that did it:
    (position, by how much, Hz) - for the log (ADR-0187, 2026-11-25)."""
    grid = np.asarray(grid)
    found = []
    for n, (b, a) in enumerate(zip(before_positions, after_positions), start=1):
        worst, where = 0.0, 0.0
        sb, sa = smooth(b), smooth(a)
        for f in filters:
            x = math.log(f.freq)
            t = float(np.interp(x, np.log(grid), target))
            bb, aa = (b, a) if f.freq <= LIMIT else (sb, sa)
            moved = (abs(float(np.interp(x, np.log(grid), aa)) - t)
                     - abs(float(np.interp(x, np.log(grid), bb)) - t))
            if moved > worst:
                worst, where = moved, f.freq
        if worst > WORSE_DB:
            found.append((n, round(worst, 1), where))
    return found


# ---- what the correction leaves: the ringing and the dips (ADR-0187 C6-C9) -------

#: **The ringing's bands** (C6): the third octaves from 20 to 250 Hz.
RING_BANDS = (20.0, 25.0, 31.5, 40.0, 50.0, 63.0, 80.0, 100.0, 125.0, 160.0, 200.0, 250.0)
#: When it is read, after the arrival: 0.2 s shown (D7, George 2026-11-23:
#: *what is left of a note 0.2 s later*), 0.1 and 0.3 s logged; each over
#: ±10 ms, against the first 50 ms before the correction in that band
#: (Finding 158's reading).
RING_AT_S = (0.1, 0.2, 0.3)
RING_SHOWN = 1
RING_SPAN_S = 0.01
RING_REF_S = 0.05
#: The response's own floor, read before its window's fade; a band whose
#: reading at 0.2 s before is not this far over it is not shown.
RING_TAIL_S = (0.55, 0.8)
RING_OVER_TAIL_DB = 6.0


def _band_n(length: int) -> int:
    return 1 << int(math.ceil(math.log2(length * 2)))


@functools.lru_cache(maxsize=64)
def _band_weights(n: int, fc: float, fs: int) -> np.ndarray:
    """`band_of`'s filter on an `n`-point FFT's bins (kept: the same twelve
    bands at the same length every run, ADR-0192 C6)."""
    f = np.fft.rfftfreq(n, 1 / fs)
    with np.errstate(divide="ignore"):
        x = np.log2(np.maximum(f, 1e-9) / fc) * 3
    w = np.exp(-0.5 * (x / 0.5) ** 2)
    w.flags.writeable = False
    return w


def band_of(ir, fc: float, fs: int = FS) -> np.ndarray:
    """`ir` in the third octave round `fc`: a Gaussian on the log axis, its
    width a sixth of an octave each side, zero phase."""
    ir = np.asarray(ir, dtype=float)
    n = _band_n(len(ir))
    return np.fft.irfft(np.fft.rfft(ir, n) * _band_weights(n, fc, fs), n)[:len(ir)]


def _bands_of(ir, fcs, fs: int = FS):
    """`band_of` for each of `fcs`, from one FFT of `ir` (ADR-0192 C6)."""
    ir = np.asarray(ir, dtype=float)
    n = _band_n(len(ir))
    spectrum = np.fft.rfft(ir, n)
    for fc in fcs:
        yield np.fft.irfft(spectrum * _band_weights(n, fc, fs), n)[:len(ir)]


def _moving_mean(x, win: int) -> np.ndarray:
    """`np.convolve(x, np.ones(win) / win, mode="same")` by a running sum:
    the same numbers in time linear in `x` (ADR-0192 C6: the convolution
    was most of the ringing's 6 s per speaker on a Pi 4)."""
    x = np.asarray(x, dtype=float)
    if win > len(x):
        return np.convolve(x, np.ones(win) / win, mode="same")
    c = np.concatenate(([0.0], np.cumsum(x)))
    i = np.arange(len(x))
    lo = np.clip(i - win // 2, 0, len(x))
    hi = np.clip(i + (win - 1) // 2 + 1, 0, len(x))
    return (c[hi] - c[lo]) / win


def _energy_db(e, at: float, span: float, ref: float, fs: int = FS) -> float:
    lo = int((PRE_S + at - span) * fs)
    hi = int((PRE_S + at + span) * fs)
    return 10 * math.log10(max(float(np.mean(e[max(0, lo):max(lo + 1, hi)])), 1e-30) / ref)


def decay_s(ir, fc: float, fs: int = FS) -> float:
    """**A band's decay time** (for the log, C6): from the slope of
    Schroeder's curve between -5 and -25 dB, the curve ending where the
    envelope first falls to 5 dB over the floor; NaN where the band stands
    less than 35 dB over it."""
    return _decay(band_of(ir, fc, fs) ** 2, fc, fs)


def _decay(e, fc: float, fs: int = FS) -> float:
    """`decay_s` from the band's energy `e`, already filtered."""
    lo, hi = (int(t * fs) for t in RING_TAIL_S)
    tail = float(np.mean(e[lo:hi]))
    win = max(1, int(fs / fc * 2))
    env = _moving_mean(e, win)
    pre = int(PRE_S * fs)
    k0 = pre + int(np.argmax(env[pre:pre + int(0.2 * fs)]))
    if 10 * math.log10(max(env[k0], 1e-30) / max(tail, 1e-30)) < 35:
        return float("nan")
    meets = np.nonzero(env[k0:] <= tail * 10 ** 0.5)[0]
    end = k0 + (int(meets[0]) if len(meets) else len(env) - k0)
    seg = np.maximum(e[k0:end] - tail, 0)
    if len(seg) < 2 or seg.sum() <= 0:
        return float("nan")
    edc = np.cumsum(seg[::-1])[::-1]
    edc_db = 10 * np.log10(np.maximum(edc / edc[0], 1e-30))
    t = np.arange(len(edc)) / fs
    a, b = int(np.argmax(edc_db <= -5)), int(np.argmax(edc_db <= -25))
    if b <= a + 1:
        return float("nan")
    slope_db = np.polyfit(t[a:b], edc_db[a:b], 1)[0]
    return float(-60 / slope_db) if slope_db < 0 else float("nan")


@dataclass(frozen=True)
class Ring:
    """One band's ringing (C6): the levels at `RING_AT_S` before and after
    (dB against the before's first 50 ms; after None when not read), the
    decay times, and whether the before stands clear of its floor (shown)."""
    hz: float
    before: tuple[float, ...]
    after: tuple[float, ...] | None
    decay: float
    decay_after: float | None
    clear: bool


def ringing(before, after=None, fs: int = FS) -> list[Ring]:
    """**The bass's ringing at the head** (ADR-0187 C6, D7): each band of
    `RING_BANDS`, `before` and `after` being one speaker's responses there
    (`from_arrival`), the after with the correction on - measured, or the
    before through it (`through`)."""
    out = []
    lo, hi = (int(t * fs) for t in RING_TAIL_S)
    # ADR-0192 C6: each signal's FFT taken once, each band filtered once
    # and its energy reused for the decay.
    befores = _bands_of(before, RING_BANDS, fs)
    afters = _bands_of(after, RING_BANDS, fs) if after is not None else None
    for fc in RING_BANDS:
        e = next(befores) ** 2
        pre = int(PRE_S * fs)
        ref = max(float(np.mean(e[pre:pre + int(RING_REF_S * fs)])), 1e-30)
        levels = tuple(_energy_db(e, t, RING_SPAN_S, ref, fs) for t in RING_AT_S)
        floor = 10 * math.log10(max(float(np.mean(e[lo:hi])), 1e-30) / ref)
        later = decay_after = None
        if afters is not None:
            ea = next(afters) ** 2
            later = tuple(_energy_db(ea, t, RING_SPAN_S, ref, fs) for t in RING_AT_S)
            decay_after = _decay(ea, fc, fs)
        out.append(Ring(fc, levels, later, _decay(e, fc, fs), decay_after,
                        levels[RING_SHOWN] >= floor + RING_OVER_TAIL_DB))
    return out


#: **The dips the correction leaves** (D8, C9): low points of the pair,
#: its positions averaged with the head's weight, at least this far under
#: the target from 20 Hz to the limit; up to three, a sixth of an octave
#: apart at least.
DIP_MIN_DB = 3.0
MAX_DIPS = 3
DIP_APART = 1 / 6
#: *The two speakers cancel*: their power sum this far over the pair, at
#: most positions.
CANCEL_DB = 6.0
#: *Only at some places*: the dip's depth spreads this far between
#: positions.
LOCAL_SPREAD_DB = 10.0
#: *A wall or the floor*: a speaker alone has the dip at most positions -
#: this far under its level a third of an octave either side - and a
#: quarter wavelength is no longer than this.
WALL_NOTCH_DB = 3.0
WALL_MAX_M = 1.5


def _notched(curve, i: int, grid) -> bool:
    """A notch in one position's curve at grid point `i`: within a step of
    it, `WALL_NOTCH_DB` under the curve a third of an octave either side."""
    steps = int(round(STEPS_PER_OCTAVE / 3))
    if i - steps < 0 or i + steps >= len(curve):
        return False
    low = float(np.min(curve[max(0, i - 1):i + 2]))
    return low <= (float(curve[i - steps]) + float(curve[i + steps])) / 2 - WALL_NOTCH_DB


def dips(pair: Design, left: Design, right: Design, grid=GRID, trust=None) -> list[tuple]:
    """**The dips left, with their causes** (ADR-0187 D8, C9), deepest
    first: `(freq, depth, cause, speaker, distance_m)` - `cause` one of
    "cancel" (the pair, not each speaker: the two cancel), "local" (the
    depth differs a lot between positions), "wall" (one speaker alone, or
    both: `speaker` "L", "R" or "both", `distance_m` a quarter wavelength),
    or None."""
    grid = np.asarray(grid, dtype=float)
    gap = np.asarray(pair.before) - np.asarray(pair.target)
    inside = _fit_range(grid) & _trusted(grid, trust)
    lows = [i for i in range(1, len(grid) - 1)
            if inside[i] and gap[i] <= -DIP_MIN_DB and gap[i] <= gap[i - 1] and gap[i] <= gap[i + 1]]
    lows.sort(key=lambda i: gap[i])
    chosen = []
    for i in lows:
        if all(abs(math.log2(grid[i] / grid[j])) > DIP_APART for j in chosen):
            chosen.append(i)
        if len(chosen) == MAX_DIPS:
            break
    p_abs = np.asarray(pair.positions) + pair.offset
    power_sum = 10 * np.log10(10 ** ((np.asarray(left.positions) + left.offset) / 10)
                              + 10 ** ((np.asarray(right.positions) + right.offset) / 10))
    out = []
    for i in chosen:
        f = float(grid[i])
        most = len(p_abs) / 2
        cause = speaker = distance = None
        if np.sum(power_sum[:, i] - p_abs[:, i] >= CANCEL_DB) > most:
            cause = "cancel"
        else:
            depth = np.asarray(pair.positions)[:, i] - np.asarray(pair.target)[i]
            if float(np.max(depth) - np.min(depth)) >= LOCAL_SPREAD_DB:
                cause = "local"
            elif SPEED_OF_SOUND / (4 * f) <= WALL_MAX_M:
                has = [k for k, d in (("L", left), ("R", right))
                       if sum(_notched(np.asarray(c), i, grid) for c in d.positions) > most]
                if has:
                    cause, distance = "wall", SPEED_OF_SOUND / (4 * f)
                    speaker = has[0] if len(has) == 1 else "both"
        out.append((f, float(-gap[i]), cause, speaker, distance))
    return out


def joint_under(pair: Design, left: Design, right: Design, grid=GRID) -> tuple[float, float]:
    """**A joint cut against the speakers alone** (ADR-0187 C7, logged):
    how much further under the target the pair's cuts take the speakers'
    power sum - what bass that differs between the channels meets - levelled
    to the pair, where it was within 6 dB of the target; `(dB, Hz)`."""
    grid = np.asarray(grid, dtype=float)
    inside = _fit_range(grid)
    power_sum = 10 * np.log10(10 ** ((np.asarray(left.before) + left.offset) / 10)
                              + 10 ** ((np.asarray(right.before) + right.offset) / 10))
    both = np.asarray(pair.before) + pair.offset
    delta = float(np.median((both - power_sum)[inside]))
    base = power_sum + delta - (np.asarray(pair.target) + pair.offset)
    extra = np.minimum(0, base + cuts_db(pair.cuts, grid)) - np.minimum(0, base)
    k = int(np.argmin(np.where(inside & (base > -6), extra, 0)))
    return float(extra[k]), float(grid[k])


# ---- the speakers' timing (ADR-0185 C1) ----------------------------------------------

#: **The timing sweeps**: short, from 500 Hz up, where a speaker's direct
#: sound arrives as a sharp peak.
TIMING_LO, TIMING_HI, TIMING_S = 500.0, 20000.0, 0.5
#: Each in a slot of its own - the left, the right, the left again - long
#: enough for the room's answer above 500 Hz to die away in it.
TIMING_SLOT_S = 1.0
#: How far either way the right's arrival is looked for, against the left's:
#: about 5 m of difference.
TIMING_REACH_S = 0.015
#: The part of each answer compared: from just before the direct sound to
#: before most first reflections.
TIMING_WINDOW_S = (-0.0005, 0.002)
#: Below this the two speakers' arrivals are too unlike to compare (one not
#: heard, or two different speakers): nothing is said.
TIMING_ALIKE = 0.3
#: **The left heard twice must match at least this well** - the same
#: speaker from the same place, in a quiet room near 1: under it the
#: arrivals are noise, and nothing is said (a noisy room's readings stopped
#: the run for a polarity that was noise).
TIMING_SAME = 0.8
#: **Each arrival must stand this far over the rest of its slot** (20 dB):
#: a direct sound does, noise does not - two short windows of noise can
#: match by chance.
TIMING_CLEAR = 10.0
SPEED_OF_SOUND = 343.0


#: **Silence before the first short sweep** (ADR-0187 C2, Finding 158): a
#: playback's first tens of milliseconds are partly lost while the chain
#: starts, which took up to 8.7 dB off the first left's lowest third octave.
TIMING_LEAD_S = 0.25


def timing_signal(amplitude: float = 1.0, fs: int = FS) -> np.ndarray:
    """**One recording for both speakers' timing** (ADR-0185 C1): a short
    sweep on the left, the right, then the left again, a slot apart, after
    `TIMING_LEAD_S` of silence, as (samples, 2) frames - one playback and
    one capture, so nothing starts apart between them."""
    sweep = log_sweep(fs, TIMING_LO, TIMING_HI, TIMING_S) * amplitude
    slot = int(TIMING_SLOT_S * fs)
    lead = int(TIMING_LEAD_S * fs)
    frames = np.zeros((lead + 3 * slot, 2))
    for k, channel in enumerate((0, 1, 0)):
        frames[lead + k * slot:lead + k * slot + len(sweep), channel] = sweep
    return frames


@dataclass(frozen=True)
class Timing:
    """How much later the right speaker's sound reaches the microphone than
    the left's (`late_s`: positive, the right is further), whether the two
    have the same polarity, how alike their arrivals are (0-1), and how much
    louder the right is (`right_db`, ADR-0187 C2; None: not read)."""
    late_s: float
    same_polarity: bool
    alike: float
    right_db: float | None = None

    @property
    def cm(self) -> float:
        return self.late_s * SPEED_OF_SOUND * 100


def _lag(ref, segment, reach: int) -> tuple[float, float]:
    """Where `ref` best matches inside `segment` (which reaches `reach`
    samples beyond it either way), in samples to a fraction, and the match's
    signed strength (-1 to 1)."""
    c = np.correlate(segment, ref, mode="valid")
    k = int(np.argmax(np.abs(c)))
    shift = 0.0
    if 0 < k < len(c) - 1:
        y0, y1, y2 = np.abs(c[k - 1]), np.abs(c[k]), np.abs(c[k + 1])
        den = y0 - 2 * y1 + y2
        if den < 0:
            shift = 0.5 * (y0 - y2) / den
    norm = np.sqrt(np.sum(ref ** 2) * np.sum(segment[k:k + len(ref)] ** 2))
    return k - reach + shift, float(c[k] / norm) if norm > 0 else 0.0


#: **The speakers' level** (ADR-0187 C2, Finding 158): each arrival's power
#: over 500 Hz-4 kHz, in 6 ms from just before it - three cycles at 500 Hz,
#: so the direct sound weighs more than the room's; the right's against the
#: mean of the two lefts.
TIMING_LEVEL_BAND = (500.0, 4000.0)
TIMING_LEVEL_WINDOW_S = (-0.0005, 0.006)


def _level_at(ir, at: float, fs: int = FS) -> float:
    """The power (dB) of `ir` in `TIMING_LEVEL_BAND` over
    `TIMING_LEVEL_WINDOW_S` about the arrival at `at` (samples)."""
    a, b = (int(round(at + w * fs)) for w in TIMING_LEVEL_WINDOW_S)
    n = 1 << 15
    power = np.abs(np.fft.rfft(np.asarray(ir[max(0, a):b], dtype=float), n)) ** 2
    f = np.fft.rfftfreq(n, 1 / fs)
    band = (f >= TIMING_LEVEL_BAND[0]) & (f <= TIMING_LEVEL_BAND[1])
    return 10 * math.log10(max(float(np.mean(power[band])), 1e-30))


#: **The timing mark** (ADR-0187 C4, REW's acoustic timing reference): the
#: timing step's short sweep on the left speaker, this long before every
#: measuring sweep starts, in the same playback - so every response at a
#: position is placed against the same speaker, whatever the playback's own
#: start. Long enough for the room's answer above 500 Hz to die away first.
MARK_GAP_S = 1.0


def marked(played, columns, amplitude: float, fs: int = FS) -> np.ndarray:
    """**A measuring sweep with its mark** (C4), as (samples, 2) frames: the
    mark on the left at the start, `played` on `columns` (0 the left, 1 the
    right) `MARK_GAP_S` later."""
    played = np.asarray(played, dtype=float)
    gap = int(MARK_GAP_S * fs)
    frames = np.zeros((gap + len(played), 2))
    mark = log_sweep(fs, TIMING_LO, TIMING_HI, TIMING_S) * amplitude
    frames[:len(mark), 0] = mark
    for c in columns:
        frames[gap:, c] = played
    return frames


def mark_reference(played, fs: int = FS) -> np.ndarray:
    """What a marked recording is deconvolved with for the room's response:
    the sweep where it plays, after the gap. The mark's own trace then lands
    seconds before the arrival, in the circular response's far end - never
    in the window kept."""
    return np.concatenate((np.zeros(int(MARK_GAP_S * fs)), np.asarray(played, dtype=float)))


def mark_at(recording, fs: int = FS) -> float | None:
    """**Where the mark arrives** in a marked recording, in samples from its
    start, to a fraction: deconvolved with the mark's sweep, the peak before
    the measuring sweep can show there (seconds later). None when it does
    not stand `TIMING_CLEAR` over the rest of that stretch."""
    ir = deconvolve(recording, log_sweep(fs, TIMING_LO, TIMING_HI, TIMING_S), fs, band=(TIMING_LO, TIMING_HI))
    part = np.abs(ir[:int((MARK_GAP_S + 0.5) * fs)])
    k = int(np.argmax(part))
    near = np.zeros(len(part), dtype=bool)
    near[max(0, k - int(0.005 * fs)):k + int(0.05 * fs)] = True
    rest = part[~near]
    if not len(rest) or part[k] < TIMING_CLEAR * np.sqrt(np.mean(rest ** 2)):
        return None
    shift = 0.0
    if 0 < k < len(part) - 1:
        y0, y1, y2 = part[k - 1], part[k], part[k + 1]
        den = y0 - 2 * y1 + y2
        if den < 0:
            shift = 0.5 * (y0 - y2) / den
    return k + shift


#: **Where an added pair's window starts** (ADR-0187 D4): this long before
#: the mark arrives, so either speaker's sound falls inside it - off to one
#: side the other speaker's comes up to a few milliseconds before the left's.
PAIR_PRE_S = 0.010


def placed(ir, mark: float, fs: int = FS) -> np.ndarray:
    """**A sweep's response on its mark's clock** (ADR-0187 D4): of the whole
    response (`deconvolve`, with `mark_reference`), `WINDOW_S` from
    `PAIR_PRE_S` before the mark's arrival (`mark_at`), moved by the mark's
    fraction of a sample - so the responses of one position's playbacks
    share one clock, and one speaker's adds to the other's as waves."""
    whole = int(math.floor(mark))
    start = whole - int(PAIR_PRE_S * fs)
    n = int(WINDOW_S * fs) + 64
    part = np.zeros(n)
    lo = max(0, start)
    got = ir[lo:start + n]
    part[lo - start:lo - start + len(got)] = got
    size = 1 << int(math.ceil(math.log2(2 * n)))
    f = np.fft.rfftfreq(size, 1 / fs)
    part = np.fft.irfft(np.fft.rfft(part, size) * np.exp(2j * np.pi * f * (mark - whole) / fs), size)[:n]
    return _window(part, 0, fs)


def pair_noise(left, right) -> np.ndarray:
    """**The noise in an added pair** (ADR-0185 C3 for D4): each speaker's
    `(noise_curve, sweeps averaged)` - its noise power over their number -
    the two added: two recordings' noise, where a pair played has one's."""
    (nl, kl), (nr, kr) = left, right
    return 10 * np.log10(10 ** (np.asarray(nl, dtype=float) / 10) / kl
                         + 10 ** (np.asarray(nr, dtype=float) / 10) / kr)


#: **What the check's head logs** (ADR-0187 D4): how far the added pair lies
#: from the pair played, where the bass is cut (1/6 octave) and above it
#: (1/3) - from 2 kHz they differed by 1-3 dB on sofapi (Finding 159).
PAIR_BANDS = ((30.0, LIMIT, False), (LIMIT, 1600.0, True), (2000.0, 5000.0, True))


def pair_gaps(added, played, grid=GRID) -> list[tuple[float, float, float, float]]:
    """`(lo, hi, largest, rms)` of the added pair less the played one, each
    band of `PAIR_BANDS`; both as `response_db` gives them."""
    grid = np.asarray(grid)
    out = []
    for lo, hi, third in PAIR_BANDS:
        a, p = (smooth(c) if third else np.asarray(c, dtype=float) for c in (added, played))
        d = (a - p)[(grid >= lo) & (grid <= hi)]
        out.append((lo, hi, float(np.max(np.abs(d))), float(np.sqrt(np.mean(d ** 2)))))
    return out


def timing(recording, fs: int = FS) -> Timing | None:
    """**The right's arrival against the left's** from a recording of
    `timing_signal` (ADR-0185 C1). The answer is deconvolved with the one
    sweep, which puts the three arrivals a slot apart; the right's is lined
    up with the first left's by cross-correlation, and the second left's
    lag over two slots is the drift between the DAC's and the microphone's
    clocks - half of it taken off, as the right sits between the two. None
    when the arrivals are too unlike to say."""
    sweep = log_sweep(fs, TIMING_LO, TIMING_HI, TIMING_S)
    ir = deconvolve(recording, sweep, fs, band=(TIMING_LO, TIMING_HI))
    slot = int(TIMING_SLOT_S * fs)
    reach = int(TIMING_REACH_S * fs)
    if len(ir) < 3 * slot + reach:
        return None
    first = int(np.argmax(np.abs(ir[:slot - reach])))
    a, b = (first + int(w * fs) for w in TIMING_WINDOW_S)
    if a < reach:
        return None
    for k in range(3):
        part = ir[k * slot:(k + 1) * slot]
        near = np.zeros(len(part), dtype=bool)
        near[max(0, a - 2 * reach):b + 2 * reach] = True
        rest = part[~near]
        peak = np.max(np.abs(part[near]))
        if not len(rest) or peak < TIMING_CLEAR * np.sqrt(np.mean(rest ** 2)):
            return None
    ref = ir[a:b]

    def at(k):
        return _lag(ref, ir[k * slot + a - reach:k * slot + b + reach], reach)

    right, alike = at(1)
    again, same = at(2)
    if abs(alike) < TIMING_ALIKE or same < TIMING_SAME:
        return None
    # The level (C2): each arrival where it landed - the first left's peak,
    # the right's and the second left's a slot on by their lags.
    lefts = (_level_at(ir, first, fs), _level_at(ir, first + 2 * slot + again, fs))
    right_db = _level_at(ir, first + slot + right, fs) - sum(lefts) / 2
    return Timing((right - again / 2) / fs, alike > 0, abs(alike), right_db)
