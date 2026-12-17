# SPDX-License-Identifier: GPL-3.0-or-later
"""Volume bridge (criterion 5).

The active renderer's own number is the truth (ADR-0053); the output's
control follows it. Every renderer's value reaches that control by one
curve, `renderer_value_to_hardware_raw` (ADR-0054 §3). Writes go through
libasound (`_Mixer`) on the `output` ctl, with `amixer -D output` as the
fallback and for reads - the same "output" indirection, not a direct
`hw:sndrpihifiberry` reference (ADR-0009).

**Subscribed, not polled** (ADR-0018): `alsactl monitor` is spawned once
and read as a line stream, rather than periodically re-reading `amixer`.

**Scope, matching ADR-0018's own "Unverified" section:** the
hardware -> Spotify direction is implemented with confidence (amixer plus
go-librespot's documented POST /player/volume). The reverse direction
(Spotify -> hardware) depends on the "volume" WS event's undocumented
payload shape (adapters/spotify.py) and is best-effort. Bluetooth's
volume does not come through here: it goes over bluealsa's D-Bus `Volume`
property (`bluealsa_volume.py`, ADR-0054 §1).

**Echo suppression, amended 2026-09-06 after a real ratchet-to-zero was
measured on hardware.** Two scales (240 hardware steps, go-librespot's
own `volume_steps`, 100 on the tested build) cannot round-trip exactly,
and there are two feedback paths, not one: our own `set_raw` write shows
up on `alsactl monitor` as a change to sync outward again, *and*
go-librespot can echo our `POST /player/volume` back as its own
`"volume"` WS event, which this bridge would otherwise treat as a fresh
external change. A single boolean "skip exactly one incoming line" flag
(the previous approach) does not cover either case reliably: a single
mixer write can produce more than one `alsactl monitor` line (only the
first got skipped, the rest leaked through as "new" changes), and it did
nothing at all for the WS-echo path. Measured consequence, one real
sequence: 179, 172, 162, 140, 119, 97, 0/240, each hop ~50ms apart, one
direction, never stopping until it hit zero.

Replaced with a single shared timestamp, `_last_own_write`: anything
*we* write - either direction - armed a short window, and any incoming
signal (an `alsactl monitor` line, or a `"volume"` WS event) arriving
inside that window was treated as our own echo and dropped, however many
lines or events it produced.

**That blanket time window was itself found wrong on hardware,
2026-09-11 (blocker 4).** Its own docstring already named the risk -
"two independent *genuine* changes landing inside the same window would
have the second one dropped too" - and that is exactly what a real
Spotify slider drag is: a rapid burst of genuine, *different* values.
The first one through armed the window and every later one, including
the value the user actually let go on, was discarded. Measured
directly: a fast ramp to 100/100 left the real DAC at 226/240, 7.0dB
below the selected level, reproducibly, while the identical ramp spaced
1.5s apart reached 240/240. Since Bluetooth and LMS lost their own echo
windows when `DummyMixerBridge` was fixed (see its docstring - same bug,
found there first), Spotify was left as the only renderer that could not
reach full scale from its own slider, which is what George reported as
"the highest volume for Bluetooth is higher than the highest volume with
Spotify."

Replaced with **value-matched echo suppression**: we record the exact
value we ourselves wrote in each direction (`_expected_hw_raw`,
`_expected_spotify_value`) and drop exactly one incoming signal carrying
*that same value*. An echo, by definition, carries back what we just
wrote; a genuine change carries something different and is never
dropped, however fast it arrives. The recorded expectation still expires
after `ECHO_WINDOW_S` so an echo that never arrives (dropped WS frame,
a value that rounded differently on the way back) cannot suppress a
later genuine change that happens to carry the same number.

This converges rather than ratchets, which the old flag could not
promise: the two scales are stable inverses to within a step (raw 226 ->
84/100 -> raw 226, checked against the live control), so a round trip
either matches the expectation and stops, or lands one step away and
stops on the next hop - it cannot walk downward indefinitely the way the
original measured ratchet (179, 172, 162, 140, 119, 97, 0) did.

**No per-renderer memory is kept here.** A renderer is asked where its
volume is when it takes the device (ADR-0054 §5), and its own memory is
the one that counts. A hardware change is pushed to go-librespot only
while Spotify holds the device (`get_active_renderer`); a Spotify report
while it does not is passed on as Spotify's number and not applied to
the live mixer, which some other renderer currently owns.

**A dummy mixer control for LMS (B2, George's decision 2026-09-08).**
Spotify's volume is naturally isolated already - go-librespot keeps its
own software volume state and only *we* ever write it to hardware.
squeezelite has no equivalent: pointed at the real control it writes it
whenever LMS's app tells it to, regardless of which renderer is allowed
to be heard. So it is given a private control that isn't wired to any
audio path at all (`squeezelite -O hw:gexislmsvol -V Master`, a
`snd-dummy` card - see the modprobe config installed by
image/stage-gexis/00-alsa). Writing to it changes nothing anyone can
hear, by construction. `DummyMixerBridge` (below) watches it and treats a
change as a signal to ask LMS its level (ADR-0054 §2); the level reaches
the output by the same curve as every other renderer's.

Bluetooth needs no dummy: bluealsa-aplay runs `--volume=none`, with no
mixer at all. The `gexisbtvol` dummy card still exists, but nothing uses
it.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import logging
import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gexis_core import alsa, mixer_scale

logger = logging.getLogger("gexis_core.volume")

# Covers the measured ~325ms round-trip (a single amixer change, through
# go-librespot and back) plus margin for a multi-line alsactl monitor
# burst from one write. Not a formal bound - see module docstring.
ECHO_WINDOW_S = 0.75

MIXER_DEVICE = "output"
#: **The output's own volume scale** (ADR-0117 decision 1): read from the
#: card when the output is chosen (`use_scale`). It used to be the DAC2 HD's
#: as constants (ADR-0018: 240 steps, 0=mute, 240=0dB), which drove every
#: other control with wrong raw values - the Pi's own headphone jack runs
#: -10239..400 in 0.01 dB steps. The DAC2 HD's stays the default.
_scale = mixer_scale.DAC2_HD


def use_scale(scale: mixer_scale.Scale | None) -> None:
    """The scale every raw value below means from now on: the chosen
    output's, or the DAC2 HD's when it has none (fixed output writes no
    level but its top)."""
    global _scale
    _scale = scale or mixer_scale.DAC2_HD


def current_scale() -> mixer_scale.Scale:
    """The scale raw values mean now - kept by whoever holds one across a
    `use_scale`, to `carry_raw` it."""
    return _scale


def carry_raw(raw: int | None, old: mixer_scale.Scale, new: mixer_scale.Scale) -> int | None:
    """**A raw level kept from before a change of scale, as the same level
    after it** (code review, 2026-10-12).

    A raw number only means something on its own scale: -20 dB is 200 on the
    DAC2 HD, -2000 on the headphone jack and 280 on the software stage. A
    change of output or of volume type moved the scale under the levels kept
    as raws - the published one, Mute's, the one before Fixed - and they were
    replayed on the new scale: the software stage's -20 dB unmuted onto the
    DAC2 HD as its top, full scale. Carried through dB instead, never above
    0 dB (`Scale.raw`), and silence stays silence."""
    if raw is None:
        return None
    if raw <= old.raw_min:
        return new.raw_min
    return new.raw(old.db(raw))


def keep_level(raw: int | None) -> dict:
    """**A raw level to keep in a store, with the scale it was taken on**
    (the review of 1.16.1): a store outlives the scale - an output or volume
    type changed meanwhile, or a restart came up on another output - and a
    bare raw was replayed on the new one, the software stage's -30 dB as the
    jack's 0 dB. `level_kept` reads it back."""
    s = _scale
    return {"raw": raw, "scale": [s.raw_min, s.raw_max, s.db_min, s.db_step]}


def level_kept(kept: dict) -> int | None:
    """What `keep_level` kept, carried onto the scale in force now; None
    when it holds no raw. A raw kept without its scale is taken as on it."""
    raw = kept.get("raw")
    if isinstance(raw, bool) or not isinstance(raw, int):
        return None
    scale = kept.get("scale")
    if not (isinstance(scale, list) and len(scale) == 4
            and all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in scale)
            and scale[3] > 0):
        return raw
    return carry_raw(raw, mixer_scale.Scale(*scale), _scale)


def hardware_max() -> int:
    """The loudest raw value written: the control's 0 dB, never above it."""
    return _scale.top


def hardware_silence() -> int:
    """**Silence: the bottom of the control, which is not always raw 0.**
    It was 0 here until the scale came from the card (ADR-0117) - true of the
    DAC2 HD's 0..240, but the Pi's own headphone jack runs -10239..400, where
    raw 0 is 0 dB. Mute, a renderer's 0 and the slider's 0% all wrote 0 there:
    full scale into headphones (code review, 2026-10-12)."""
    return _scale.raw_min


# ---- ADR-0162 D3 as amended: the equaliser's lowering, given back -------------
#
# **The equaliser lowers the music before its bands, so it does not clip;
# the volume control after it cuts that much less** (George, 2026-10-26;
# 3 dB more than the curve since 2026-12-05, the hidden setting `eq_margin`).
# Lowered and given back, a setting plays as loud as Flat at the same level:
# nobody turns the volume up for a preset and finds Flat louder afterwards.
#
# **Near the top there is not that much left to give.** Within twice the
# lowering of the control's 0 dB, the control travels half as far as the
# level: the slider keeps doing something all the way up (a stop short of
# it is what the ceiling's clip looked like, ADR-0052 amended), and the top
# plays the lowering quieter than Flat.
#
# **Only between the level and the control.** Every raw level the core keeps
# - the published one, Mute's, a renderer's, the one before Fixed - means what
# it meant before; `set_raw` turns one into the control's value and `get_raw`
# turns it back, for the level control alone. Nothing above them sees the
# give-back, and no renderer's slider moves with it.


@dataclass(frozen=True)
class GiveBack:
    """`db` given back at `control` (the level control: the card's own, or
    the software stage), on that control's `scale`."""
    control: str
    db: float
    scale: mixer_scale.Scale

    @property
    def steps(self) -> int:
        return round(self.db / self.scale.db_step)


#: A change of give-back is walked, not jumped: 5 dB is ten writes, ~0.1 s
#: (`VolumeBridge.give_back`).
GIVE_BACK_STEP_DB = 0.5
GIVE_BACK_PAUSE_S = 0.01

_give_back: GiveBack | None = None
#: **What was written under it**, the control's raw to the level's: a read of
#: our own write must give back the very level written. Over the top's halved
#: travel two levels share a value, and the inverse alone handed the echo
#: back a step away - which the bridge takes for somebody turning the knob,
#: and pushes to the renderer. Kept for the echo window, and the last one for
#: as long as it is the last.
_written_as: dict[int, tuple[int, float]] = {}
_last_as: tuple[int, int] | None = None


#: **What the control holds given back, kept across a restart of the core**
#: (ADR-0198 F24): loudness's share follows the level, which the store cannot
#: say, so a core started again reads the control through what the last one
#: really gave back. In /run: at a boot the boot step writes the control from
#: the store, and this goes with it.
HELD_PATH = Path("/run/gexis/give-back.json")


def held_give_back(control: str | None) -> float | None:
    """The dB the last core gave back at `control` since this boot; None:
    nothing kept for it."""
    try:
        kept = json.loads(HELD_PATH.read_text())
        db = float(kept["db"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return db if control is not None and kept.get("control") == control and db >= 0 else None


def start_give_back(from_store: GiveBack | None, control: str | None,
                    scale: mixer_scale.Scale) -> GiveBack | None:
    """**The give-back in force when the core starts** (ADR-0198 F24): what
    the last core since this boot gave back at `control`, else the store's."""
    db = held_give_back(control)
    if db is None:
        return from_store
    return GiveBack(control, db, scale) if db > 0 else None


def _keep_held(control: str, db: float) -> None:
    try:
        HELD_PATH.write_text(json.dumps({"control": control, "db": round(db, 2)}))
    except OSError as exc:
        logger.warning("volume: the give-back could not be kept: %s", exc)


def give_back() -> GiveBack | None:
    return _give_back


def set_give_back(target: GiveBack | None) -> None:
    """The give-back in force from now on - nothing is written here (the
    bridge's `give_back` rewrites the control). A target that gives back
    less than a step of its control is none."""
    global _give_back, _last_as
    if target is not None and target.steps <= 0:
        target = None
    _give_back = target
    _last_as = None


def to_control(raw: int, target: GiveBack) -> int:
    """A level as the control's value: `steps` higher, and over the top
    `2 * steps` half as far. Silence and the top are themselves."""
    scale, k = target.scale, target.steps
    top = scale.top
    if k <= 0 or raw <= scale.raw_min or raw >= top:
        return raw
    if raw <= top - 2 * k:
        return raw + k
    return (raw + top + 1) // 2


def from_control(raw: int, target: GiveBack) -> int:
    """The inverse, to within a step over the top - an audible control is
    never read as silence."""
    scale, k = target.scale, target.steps
    top = scale.top
    if k <= 0 or raw <= scale.raw_min or raw >= top:
        return raw
    if raw <= top - k:
        return max(scale.raw_min + 1, raw - k)
    return 2 * raw - top


def _gives_back(mixer_name: str, device: str) -> GiveBack | None:
    target = _give_back
    if target is None or device != MIXER_DEVICE or mixer_name != target.control:
        return None
    return target


def _as_control(mixer_name: str, device: str, raw: int) -> int:
    global _last_as
    target = _gives_back(mixer_name, device)
    if target is None:
        return raw
    value = to_control(raw, target)
    now = time.monotonic()
    for old in [v for v, (_, at) in _written_as.items() if now - at >= ECHO_WINDOW_S]:
        del _written_as[old]
    _written_as[value] = (raw, now)
    _last_as = (value, raw)
    return value


def _as_level(mixer_name: str, device: str, raw: int) -> int:
    target = _gives_back(mixer_name, device)
    if target is None:
        return raw
    if _last_as is not None and _last_as[0] == raw:
        return _last_as[1]
    kept = _written_as.get(raw)
    if kept is not None and time.monotonic() - kept[1] < ECHO_WINDOW_S:
        return kept[0]
    return from_control(raw, target)


def given_back_up_to(target: GiveBack | None) -> int | None:
    """The slider's position up to which all of it is given back, as a
    percentage (100: everywhere, under a ceiling low enough); None when
    nothing is given back."""
    if target is None or target.steps <= 0:
        return None
    knee_db = target.scale.db(max(target.scale.raw_min, target.scale.top - 2 * target.steps))
    if knee_db >= ceiling_db():
        return 100
    return raw_to_slider_percent(db_to_raw(knee_db))

#: **Where the current attenuation is left for the meter service to read**
#: ([ADR-0057](../../../docs/decisions/0057-the-meters-follow-the-volume.md)).
#: The meter tap is `pcm.output`, which sits *before* the DAC attenuates, so
#: nothing the volume does reaches the needles unless this number does. One
#: line, the dB the device is currently cutting, 0 for none - a separate
#: process reads it and the daemon is the only writer.
ATTENUATION_PATH = Path("/run/gexis/attenuation")
# The real DAC's control ("Front Left: Playback 216 [90%]...") and a
# snd-dummy control's ("Front Left: 30 [53%]... Capture [off]") format
# this differently - amixer only prints "Playback" when a control has
# distinct playback/capture volumes; the dummy's Master reports as a
# single shared value with no such prefix. Found on hardware, 2026-09-08,
# when DummyMixerBridge's get_raw() against a dummy control silently
# returned None (the old Playback-only pattern never matched). Both
# forms share "Front Left: <n> [", with or without "Playback" in between.
#
# `-?` on the value group: a control's range can run below zero - the Pi's
# own headphone jack reads -10239..400 (ADR-0117), and the dummy's did
# before it became 0..127 - and `\d+` alone silently drops the sign
# ("-50" parsed as 50). Silent, not a parse failure - `re.search` still
# matches, just the wrong number - so nothing short of comparing against
# a live reading would catch it.
#
# **`Mono:` as well** (code review, 2026-10-12): a control with one value -
# the Pi's own headphone jack's `PCM`, many USB DACs' - prints as
# "Mono: Playback -2000 [..]", never "Front Left". Unmatched, the jack's
# level was never read: nothing published at start, every monitor event
# skipped, and a Spotify takeover not held to its starting volume.
_VALUE_RE = re.compile(rb"(?:Front Left|Mono): (?:Playback )?(-?\d+) \[")

# snd-dummy's own scale (mixer_volume_level_min/max module params, left
# at their defaults) - measured on hardware, 2026-09-08, from a fresh
# `amixer -D hw:<dummy> sget Master`: raw -50..100, dBscale-min -45.00dB,
# step 0.30dB. Confirmed against the formula below (raw=0 -> -30.00dB,
# raw=59 -> -12.30dB, both matched a live reading exactly).
# **0..127 since 2026-09-22**, so AVRCP's 128 steps round-trip through this
# control exactly (see the modprobe config for the ratchet this ends).
# snd-dummy's dB scale is fixed - -45 dB at the control's minimum, 0.30 dB
# a step - so the declared range is now -45.00..-6.90 dB, measured on the
# device. **The 6.9 dB is taken back here**, as a constant shift rather than
# a rescale: every step stays 0.30 dB and the curve keeps its shape, which
# is what the 2026-09-08 rejection of fractional rescaling was about. The
# window a renderer's own slider spans becomes -38.1..0 dB.
DUMMY_MIN_RAW = 0
DUMMY_MAX_RAW = 127
DUMMY_DB_MIN = -38.1
DUMMY_DB_STEP = 0.30
DUMMY_CARD_LMS = "gexislmsvol"
DUMMY_CARD_BLUETOOTH = "gexisbtvol"
DUMMY_CONTROL = "Master"


#: **ADR-0052 §3, amended 2026-09-22.** `max_ceiling` is not a clip laid on
#: top of a fixed scale - it *is* where the top of every scale sits. George,
#: on the clipping version: *"We are taking away the decision from the user
#: and creating what looks like an error because the sound jumps up or down
#: with the first move of the volume."* He is right about the mechanism: a
#: clip holds the hardware down while every number in sight - the panel's,
#: LMS's, the phone's - still reads 100, and the first move of any slider
#: releases the whole difference at once.
#:
#: **It is applied as a shift, not a compression.** The one position-to-dB
#: curve every renderer and the panel go through (`renderer_value_to_
#: hardware_raw`, ADR-0054 §3) adds `ceiling_db()`, which is <= 0. So 100%
#: means the ceiling, 0% is still silence, and the curve between keeps its
#: shape rather than being squeezed into a narrower window by the setting.
_ceiling_reader: Callable[[], float | None] = lambda: None


def set_ceiling_reader(reader) -> None:
    """The daemon installs the settings row here. A reader rather than a
    value, so a change from the phone applies to the next map rather than
    the next restart - the same shape the rest of ADR-0052's rows use."""
    global _ceiling_reader
    _ceiling_reader = reader


def ceiling_db() -> float:
    """How far below the DAC's own maximum the top of every scale sits.

    **The row is a percentage, not decibels** (George, 2026-09-23: *"While
    expressing everything in dB makes sense, everything must be in
    percentage. For example the maximum ceiling - if we say 80% then the
    max output can only be 80% of the max volume."*). So 80 means "as loud
    as the slider at 80 makes it", and the answer comes from the same curve
    everything else uses - which also means the ceiling follows the curve
    when the curve changes, since 80% of the travel is what it says.

    `0.0` - no ceiling - is the default and what an unset, unreadable or
    nonsensical row gives, because a ceiling that fails open is a quiet
    device and a ceiling that fails closed is a silent one.
    """
    try:
        value = _ceiling_reader()
    except Exception:  # noqa: BLE001 - a missing row is no ceiling
        return 0.0
    if value is None:
        return 0.0
    try:
        percent = float(value)
    except (TypeError, ValueError):
        return 0.0
    if percent < 0:
        # A value left behind from when this row was in dB. Treated as
        # unset rather than as 0%, which would be silence - a migration
        # must not be able to mute the device.
        logger.warning("volume: max_ceiling is %r, which is not a percentage; ignoring", value)
        return 0.0
    if percent >= 100:
        return 0.0
    return _curve_db(percent / 100.0)


def dummy_raw_to_db(raw: int) -> float:
    """A dummy control's raw value as its declared dB. Unused since ADR-0054
    §3: no renderer's level is read from a dummy control's dB any more."""
    return DUMMY_DB_MIN + ceiling_db() + (raw - DUMMY_MIN_RAW) * DUMMY_DB_STEP


def dummy_raw_to_hardware_raw(raw: int) -> int:
    """Map a dummy control's raw value onto the real DAC's raw scale.

    **Unused since ADR-0054 §3**: every renderer's number now reaches the
    output by `renderer_value_to_hardware_raw`. Kept for the reasoning
    below, which that curve's own docstring answers.

    A direct dB copy (dummy's dB value applied unchanged to the DAC,
    clamped to its range) - **not** fractional-position rescaling, which
    is what this function did until found wrong on hardware, 2026-09-08:
    George reported LMS silent below ~75%. Measured directly (set LMS to
    0/25/50/75/100% via LMS's own RPC, read the resulting dummy raw):
    squeezelite computes its percent-to-dB curve *from the target
    control's own declared TLV range* - 0% lands exactly on the dummy's
    floor (-45dB) and 100% on its ceiling (0dB) - not from some fixed
    internal assumption. Against the real DAC directly (pre-B2, -120dB
    span) the identical logic would have made squeezelite's own curve
    spread across the full 120dB, putting 75% at -30dB and 50% at -60dB -
    quiet enough to read as "silent" in a normal room. That was never a
    B2 regression to reproduce faithfully; it's squeezelite's own
    curve-generation being naive about wide-range controls, and the
    dummy's narrower declared span happens to produce a *gentler, more
    usable* curve as a side effect. Rescaling by fractional position
    (the original approach here) undid that by re-stretching the gentle
    curve back across the DAC's full range - reintroducing the exact
    compression this is meant to avoid. A straight dB copy keeps the
    gentler curve: 75% lands at -12.3dB, 50% at -24.6dB, both clearly
    audible. Costs reachability of the DAC's own quietest ~140 raw steps
    from LMS/Bluetooth specifically (the dummy's floor, -45dB, is well
    short of the DAC's -120dB) - accepted, since dead silence is what
    pause/mute are for, not the bottom of a renderer's own volume slider.
    """
    return db_to_raw(dummy_raw_to_db(raw))


#: **ADR-0053's arithmetic, and the invariant that keeps it safe.**
#:
#: In the remote-control model the panel's number *is* the active
#: renderer's, shown on the panel's own 0-100. Two maps do the whole of it:
#: a panel position onto the renderer's scale, and a renderer's value back
#: onto the panel's.
#:
#: **The panel's own round trip is exact at every scale in play** - checked
#: for all 101 positions against LMS's and Spotify's 0-100, Bluetooth's
#: 0-127 and go-librespot's fallback 0-65535. Drag the panel to 37 and 37 is
#: what comes back.
#:
#: **The other direction is not, and must never be taken.** A value arriving
#: *from* Bluetooth, rendered as a percentage and sent back out, lands
#: somewhere else for **27 of AVRCP's 128 values**: 101 positions cannot
#: name 128 without collisions. Raw 101 shows as 80% and 80% sends 102. That
#: is the shape of the ratchet Finding 045 §12 measured, where 107 went out
#: and 108 came back until bluealsa died of it.
#:
#: So the invariant is not "make the round trip exact", which is impossible
#: here. It is **a renderer's own value is never sent back to it**: the
#: panel's percentage is a *view* of what the renderer reported, and only a
#: change whose origin is the panel is ever pushed outward.
#: **ADR-0054's curve, and the only one on the device.**
#:
#: Until 2026-09-23 nobody's volume curve was ours. squeezelite derived its
#: own from the dummy control's declared TLV range, bluealsa applied its
#: AVRCP curve (~10 dB per doubling), and we copied whatever dB came out.
#: Measured, that gave a renderer's zero at **-38.1 dB instead of silence**
#: and put LMS's 0%, 5% and 10% on one value with 0-20% spanning one
#: decibel (Finding 047 §3). Since ADR-0053 the daemon knows each
#: renderer's *own* number, so it does not need anyone to derive anything.
#:
#: **60 dB**, because that is what librespot's `softvol` uses and what
#: George found works on the same DAC in the device he compared against
#: (Finding 047 §5). A constant, so changing it is a one-line experiment.
RENDERER_DB_SPAN = 60.0

#: **The taper, changed 2026-09-23 from linear-in-dB to cubic.**
#:
#: George, on the first build: *"60db might not be enough. The bottom half
#: of the volume range is quite quiet."* The symptom is right and the
#: remedy he reached for goes the wrong way - a *wider* span makes the
#: bottom quieter, not louder (at 80 dB, half travel is -40 dB against
#: -30). What was actually wrong is the shape.
#:
#: Linear in dB spends half its decibels on the bottom half of the slider,
#: so half travel was -30 dB - about a twentieth of the loudness at the
#: top. **Cubic is how a volume control is normally tapered** and is what
#: librespot offers beside its `log`; both it and the dr-lex article
#: librespot's own source cites describe the same curve. Half travel
#: becomes **-15.6 dB**, a quarter -29.3, and the bottom still reaches
#: -60 dB before the cliff to silence.
#:
#: **What it costs, stated because it is the same shape of complaint moved
#: elsewhere:** the curve is finer than the DAC's 0.5 dB steps above about
#: 44%, so 101 slider positions land on 81 distinct levels and some pairs
#: of percentages sound identical. Those pairs are 0.23 dB apart, which is
#: inaudible; the bottom-end collapse it replaces was ten positions on one
#: value across a usable range.
#:
#: **Note that librespot's `log` is *not* an alternative here**: read from
#: its own source, `ratio = exp(ln(db_ratio)*x) / db_ratio`, which for
#: 60 dB is 1000^(x-1) - exactly linear in dB, the curve being replaced.
def _taper_floor() -> float:
    return 10.0 ** (-RENDERER_DB_SPAN / 60.0)


#: **ADR-0046: fixed output.** When the device is not attenuating at all,
#: nothing here may write the DAC - not the panel, not a renderer's mirror,
#: not a restore. Read through a callable like the ceiling and the curve,
#: so the mode is one fact with one reader rather than a flag copied into
#: three classes.
_fixed_output_reader: Callable[[], bool] = lambda: False


def set_fixed_output_reader(reader) -> None:
    global _fixed_output_reader
    _fixed_output_reader = reader


def fixed_output() -> bool:
    """False - the device attenuates - unless the row says otherwise,
    **including when it cannot be read**. Failing into fixed output would
    mean failing into full scale, which is the loudest mistake this device
    can make (ADR-0046: "a wrong choice here is loud")."""
    try:
        return bool(_fixed_output_reader())
    except Exception:  # noqa: BLE001 - an unreadable row is not fixed output
        return False


#: **The curve is a setting** (ADR-0022's inventory, on George's
#: instruction 2026-09-23). Two names, and they are the two that exist:
#: `Cubic` is what ships and `Linear (dB)` is the even-decibels curve it
#: replaced, kept because it is a legitimate taste and because somebody
#: driving this from a phone at arm's length may want the bottom of the
#: slider to be genuinely quiet.
CURVE_CUBIC = "Cubic"
CURVE_LINEAR = "Linear (dB)"
_curve_reader: Callable[[], str | None] = lambda: None


def set_curve_reader(reader) -> None:
    """A reader, not a value, so a change from the phone applies to the
    next map rather than the next restart - as `set_ceiling_reader`."""
    global _curve_reader
    _curve_reader = reader


def curve() -> str:
    """`Cubic` unless the row says otherwise, including when the row cannot
    be read: a device that cannot reach its settings should sound the way
    it shipped."""
    try:
        value = _curve_reader()
    except Exception:  # noqa: BLE001 - a missing row is the default curve
        return CURVE_CUBIC
    return CURVE_LINEAR if value == CURVE_LINEAR else CURVE_CUBIC


def _curve_db(fraction: float) -> float:
    """How far below the top a position sits, **before any ceiling**.

    Split out so `ceiling_db` can ask the same question of the same curve:
    a ceiling expressed as a percentage is exactly "the level this position
    produces", and computing it any other way would let the two drift.
    """
    if fraction <= 0.0:
        return -math.inf
    fraction = min(1.0, fraction)
    if curve() == CURVE_LINEAR:
        return -(1.0 - fraction) * RENDERER_DB_SPAN
    floor = _taper_floor()
    return 20.0 * math.log10((fraction * (1.0 - floor) + floor) ** 3)


def percent_db(percent: float) -> float:
    """**A position of the volume, in per cent, as dB on the output's
    scale**: where the slider at that position sets the level, under the
    curve and the maximum in force (loudness's start, ADR-0197 G8)."""
    return ceiling_db() + _curve_db(max(0.0, min(100.0, percent)) / 100.0)


def renderer_value_to_hardware_raw(value: int, steps: int) -> int:
    """A renderer's own value, on its own scale, as a DAC level.

    **Zero is silence.** Not the bottom of a window - silence. The
    2026-09-08 note on `dummy_raw_to_hardware_raw` accepted the opposite
    ("dead silence is what pause/mute are for, not the bottom of a
    renderer's own volume slider"), and George found it wrong in use:
    *"Even with volume at 0 on any renderer there is still sound coming.
    Faint but still there."*

    Above zero the travel follows `curve()` - cubic by default, linear in
    dB as the `travel_curve` alternative - over `RENDERER_DB_SPAN`, ending
    at `ceiling_db()`, which is the user's own maximum and 0 dB when unset
    (ADR-0052 amended).
    """
    if steps <= 0 or value <= 0:
        return hardware_silence()
    return db_to_raw(ceiling_db() + _curve_db(value / steps))


def hardware_raw_to_renderer_value(raw: int, steps: int) -> int:
    """The inverse, for the one case that needs it: reporting a level the
    *hardware* has to a renderer that did not set it."""
    if steps <= 0 or raw <= hardware_silence():
        return 0
    short = ceiling_db() - raw_to_db(raw)
    if curve() == CURVE_LINEAR:
        fraction = 1.0 - short / RENDERER_DB_SPAN
    else:
        floor = _taper_floor()
        ratio = 10.0 ** (-short / 20.0)
        fraction = (ratio ** (1.0 / 3.0) - floor) / (1.0 - floor)
    return max(0, min(steps, round(fraction * steps)))


def renderer_percent_to_value(percent: float, steps: int) -> int:
    """A panel position on a renderer's own scale."""
    return round(max(0.0, min(100.0, percent)) / 100 * steps)


def renderer_value_to_percent(value: int, steps: int) -> int:
    """A renderer's own value as the panel's number. `steps` is the
    renderer's maximum, so the scale has `steps + 1` positions."""
    if steps <= 0:
        return 0
    return max(0, min(100, round(value / steps * 100)))


def raw_to_db(raw: int) -> float:
    """Raw ALSA step to dB, on the output's own scale (ADR-0117).

    Found necessary on hardware, 2026-09-08: reasoning about this
    control in raw-step percentages is actively misleading - it's
    dB-linear per step, not perceptually linear, so e.g. 230/240 (96%)
    is -5dB but 60/240 (25%) is -90dB, nowhere near "a quarter as
    loud." Convert to dB before doing anything that should track
    perceived loudness - clamping a restore floor, comparing renderers'
    levels, anything like that.
    """
    return _scale.db(raw)


def db_to_raw(db: float) -> int:
    return _scale.raw(db)


def publish_attenuation(raw: int, path: Path = ATTENUATION_PATH) -> None:
    """Leave the dB this device is currently cutting where the meter service
    can find it.

    **A positive number of dB, 0 for none.** In fixed output the DAC is at
    full scale, so this is 0 and the meters show the source level - which is
    what ADR-0057 wants there, with no special case to get wrong.

    Best effort: a meter that cannot read this falls back to showing the
    source, which is what it did before it existed.
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # max(), not just the negation: at full scale that is -0.0, which
        # formats as "-0.00" and reads like an attenuation of the wrong sign.
        path.write_text(f"{max(0.0, -raw_to_db(raw)):.2f}\n")
    except OSError as exc:
        logger.debug("volume: cannot publish the attenuation: %s", exc)


# ADR-0034's panel slider window, -45..0 dB. Unused since ADR-0054 §4: the
# panel goes through the same curve as every renderer
# (`slider_percent_to_raw`).
SLIDER_DB_MIN = -45.0

#: ADR-0052 §4. A new target is walked to rather than jumped to, because a
#: drag only ever delivers a *sample* of itself to us - measured, 6 of 12
#: finger positions on a fast one, in 4 dB steps (Finding 045 §2). The
#: hardware fills in the rest at its own pace: one raw step is one step of
#: the output's own scale (0.5 dB on the DAC2 HD, ADR-0117) and costs
#: ~5.7 ms there, so the cap is what bounds a big move rather than the step
#: count. A 4 dB gap becomes eight steps and ~46 ms - a slide.
RAMP_MAX_S = 0.12
#: Below this a move is a single write: one or two steps ramped would cost
#: more in bookkeeping than the smoothness is worth.
RAMP_MIN_STEPS = 3


def level_after_fixed(before_raw: int | None, start_max: float | None, capped: bool = False) -> int | None:
    """**The DAC's level on leaving Fixed** (George, 2026-10-11: Spotify
    started at 100 coming from Fixed to Hardware). In Fixed the DAC sits at
    full scale and no level is published; nothing playing afterwards meant
    nothing to put it back from, so it stayed at full scale and a source
    taking the device had no level to start under. It goes back to the level
    it had before Fixed, or - when there was none, as on a player started in
    Fixed - to the *Starting volume*. None: neither is known.

    `capped`: no louder than the *Starting volume* either - Fixed left
    because the output changed (ADR-0198 F1, F2, F4)."""
    start = (None if start_max is None
             else renderer_value_to_hardware_raw(renderer_percent_to_value(start_max, 100), 100))
    if before_raw is None:
        return start
    return min(before_raw, start) if capped and start is not None else before_raw


def slider_percent_to_raw(percent: float) -> int:
    """The panel's own slider, for when there is no renderer to be a remote
    for. **The same curve as everything else since ADR-0054 §4**: it used
    to be its own -45..0 dB window, which is why the published number moved
    when a renderer let go (Finding 046 §9's seam). One curve, no seam."""
    return renderer_value_to_hardware_raw(round(max(0.0, percent)), 100)


def raw_to_slider_percent(raw: int) -> int:
    """Quieter than the slider's floor but not silent reads as 0%."""
    return hardware_raw_to_renderer_value(raw, 100)


class Mute:
    """ADR-0034: mute remembers the level and writes silence; unmute writes it
    back. Any other change to the level ends mute, so "muted" is never shown
    over audible music."""

    def __init__(self, write_hardware, current_raw) -> None:
        self._write_hardware = write_hardware
        self._current_raw = current_raw
        self.muted = False
        self._restore: int | None = None

    async def set(self, muted: bool) -> bool:
        if muted == self.muted:
            return True
        if muted:
            raw = self._current_raw()
            if raw is None:
                return False
            self._restore = raw
            self.muted = True
            await self._write_hardware(hardware_silence())
        else:
            restore, self._restore = self._restore, None
            self.muted = False
            await self._write_hardware(restore)
        return True

    def carry(self, old: mixer_scale.Scale, new: mixer_scale.Scale) -> None:
        """The level unmute restores, onto a new scale (`carry_raw`)."""
        self._restore = carry_raw(self._restore, old, new)

    def audible_raw(self, current: int | None) -> int | None:
        """The level this device is at, as a listener means it: the one
        unmuting would restore while muted, `current` otherwise."""
        return self._restore if self.muted else current

    def keep(self, raw: int) -> None:
        """While muted, the level unmuting brings back (ADR-0198 F5)."""
        if self.muted:
            self._restore = raw

    def observe(self, raw: int) -> None:
        if self.muted and raw != hardware_silence():
            self.muted = False
            self._restore = None


# Spotify's old -45..0 dB window. Unused since ADR-0054 §3: Spotify's
# fraction goes through the same curve as every other renderer's
# (`spotify_fraction_to_hardware_raw`).
SPOTIFY_DB_MIN = -45.0


def spotify_fraction_to_hardware_raw(fraction: float) -> int:
    """**ADR-0054 §3: the same curve as everything else.** Spotify used to
    have its own -45..0 dB window, chosen in 2026-09-08 "for consistency
    across renderers' sliders" - which is now literal rather than
    approximate."""
    return renderer_value_to_hardware_raw(round(max(0.0, fraction) * 1000), 1000)


def hardware_raw_to_spotify_fraction(raw: int) -> float:
    """Inverse of `spotify_fraction_to_hardware_raw` - used when a hardware
    change (a manual amixer change, a restored remembered level) needs
    reporting back to Spotify as its own value/steps. Clamped to 0..1:
    a raw value quieter than the curve's bottom (a manual amixer write,
    say) has no fraction below 0% to express - report 0%, not a negative
    one.
    """
    return hardware_raw_to_renderer_value(raw, 1000) / 1000


async def get_raw(mixer_name: str, device: str = MIXER_DEVICE) -> int | None:
    """`device` defaults to the real hardware mixer ("output"); pass
    "hw:<dummy card id>" to read one of the per-renderer dummy controls
    instead (DummyMixerBridge, below) - same amixer call either way, a
    dummy control is a perfectly ordinary ALSA simple-mixer element.

    The level control's value is read back as the level it plays (ADR-0162
    D3 as amended, above)."""
    proc = await asyncio.create_subprocess_exec(
        "amixer",
        "-D",
        device,
        "sget",
        mixer_name,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    out, _ = await proc.communicate()
    m = _VALUE_RE.search(out)
    return _as_level(mixer_name, device, int(m.group(1))) if m else None


class _Mixer:
    """The DAC's volume control through libasound, opened once.

    **Measured, which is why this exists** (ADR-0052 §4, Finding 045 §1):
    one write costs **16.4 ms** as an `amixer` subprocess and **5.7 ms**
    through this, of which 5.7 is the DAC's own I²C - so two thirds of the
    cost was the process spawn, and removing it is what makes a ramp
    affordable at all.

    `amixer` stays as the fallback. A device whose mixer cannot be opened
    this way still has its volume, a little slower.
    """

    def __init__(self, device: str, control: str) -> None:
        self._device, self._control = device, control
        self._lib = None
        self._elem = None
        self._broken = False

    def _open(self) -> bool:
        if self._elem is not None:
            return True
        if self._broken:
            return False
        try:
            import ctypes

            lib = ctypes.CDLL("libasound.so.2")
            # **Every signature is declared.** ctypes assumes `int` for a
            # return value it has not been told about, which truncates a
            # 64-bit pointer to 32 bits - `snd_mixer_find_selem` then hands
            # back a plausible-looking address that is not the element, and
            # the first write through it takes the process down with SIGSEGV.
            # Found the hard way on the device, 2026-09-22: five restarts in
            # fifteen seconds.
            lib.snd_mixer_open.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int]
            lib.snd_mixer_attach.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            lib.snd_mixer_selem_register.argtypes = [
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
            ]
            lib.snd_mixer_load.argtypes = [ctypes.c_void_p]
            lib.snd_mixer_selem_id_malloc.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
            lib.snd_mixer_selem_id_set_index.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            lib.snd_mixer_selem_id_set_name.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            lib.snd_mixer_find_selem.restype = ctypes.c_void_p
            lib.snd_mixer_find_selem.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            lib.snd_mixer_selem_set_playback_volume_all.argtypes = [
                ctypes.c_void_p, ctypes.c_long
            ]
            handle = ctypes.c_void_p()
            if lib.snd_mixer_open(ctypes.byref(handle), 0) != 0:
                raise OSError("snd_mixer_open")
            for call in (
                lambda: lib.snd_mixer_attach(handle, self._device.encode()),
                lambda: lib.snd_mixer_selem_register(handle, None, None),
                lambda: lib.snd_mixer_load(handle),
            ):
                if call() != 0:
                    raise OSError("mixer setup")
            sid = ctypes.c_void_p()
            lib.snd_mixer_selem_id_malloc(ctypes.byref(sid))
            lib.snd_mixer_selem_id_set_index(sid, 0)
            lib.snd_mixer_selem_id_set_name(sid, self._control.encode())
            found = lib.snd_mixer_find_selem(handle, sid)
            if not found:
                raise OSError(f"no control {self._control!r} on {self._device!r}")
            self._lib, self._handle, self._ctypes = lib, handle, ctypes
            self._elem = ctypes.c_void_p(found)
            logger.info("volume: %s/%s opened directly", self._device, self._control)
            return True
        except Exception as exc:  # noqa: BLE001 - any failure means "use amixer"
            logger.warning("volume: %s/%s not openable (%s); using amixer",
                           self._device, self._control, exc)
            self._broken = True
            return False

    def set(self, value: int) -> bool:
        if not self._open():
            return False
        try:
            self._lib.snd_mixer_selem_set_playback_volume_all(
                self._elem, self._ctypes.c_long(value)
            )
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("volume: direct write failed (%s); using amixer", exc)
            self._broken = True
            self._elem = None
            return False

    def close(self) -> None:
        if self._elem is not None:
            try:
                self._lib.snd_mixer_close.argtypes = [self._ctypes.c_void_p]
                self._lib.snd_mixer_close(self._handle)
            except Exception:  # noqa: BLE001 - it is being let go of anyway
                pass
        self._elem = None


#: One per control, built on first use: the output's control, and with
#: Software volume the `Gexis` stage beside it (ADR-0124). The dummy
#: controls are read, never written (§9 of the finding: nothing of ours
#: writes them).
_MIXERS: dict[tuple[str, str], _Mixer] = {}

#: One worker, so every libasound call on a mixer handle comes from the
#: thread that opened it.
_MIXER_THREAD = concurrent.futures.ThreadPoolExecutor(
    max_workers=1, thread_name_prefix="gexis-mixer"
)


async def forget_mixers() -> None:
    """**After a change of output** (ADR-0124, George 2026-10-07: *"Switching
    to hdmi and it stops working"*). A handle is opened through `output` and
    stays on the card `output` meant *then*: the software control has the
    same name on every card, so after a switch to HDMI the slider went on
    writing the old card's. Closed on the thread that opened them."""
    def close_all():
        for mixer in _MIXERS.values():
            mixer.close()
        _MIXERS.clear()
        # **And libasound's own copy of the configuration.** A process keeps
        # the one it loaded first: after `output.conf` was rewritten, `output`
        # still meant the old card in here while a fresh `amixer` saw the new
        # one - so on the DAC, LMS's volume went to HDMI's software control
        # (George, guestpi, 2026-10-07; measured with a rewritten ctl on
        # guestpi: the old card until this call, the new one after it). The
        # next open reads the files again.
        try:
            import ctypes
            ctypes.CDLL("libasound.so.2").snd_config_update_free_global()
        except OSError:
            pass
    await asyncio.get_running_loop().run_in_executor(_MIXER_THREAD, close_all)


async def set_raw(
    mixer_name: str,
    value: int,
    device: str = MIXER_DEVICE,
    scale: mixer_scale.Scale | None = None,
) -> None:
    """Write a raw value to a mixer control.

    `device` and `scale` default to the output's control and its scale
    (ADR-0117). `scale` is passed for a control on another one: the
    software stage `Gexis` (0-360, ADR-0124), or the card's own control
    while it is parked at 0 dB or given its level back (ADR-0127).

    **Clamped to that scale's own bottom, not to 0** (code review,
    2026-10-12): this took a bare `maximum` and clamped below at 0, so the
    headphone jack's -20 dB (raw -2000) handed back to the card was written
    as raw 0, which is 0 dB there.

    `value` is a level; on the level control with the equaliser's lowering
    given back, what is written is the control's value for it (ADR-0162 D3
    as amended, above).
    """
    if scale is None:
        value = max(_scale.raw_min, min(hardware_max(), value))
    else:
        value = max(scale.raw_min, min(scale.raw_max, value))
    value = _as_control(mixer_name, device, value)
    key = (device, mixer_name)
    mixer = _MIXERS.get(key)
    if mixer is None:
        mixer = _MIXERS[key] = _Mixer(*key)
    # **Off the event loop, and always the same thread.** 5.7 ms of the
    # write is the DAC's own I²C and a ramp makes that call twenty times
    # over, so it cannot sit on the loop - and an `snd_mixer` handle is not
    # thread-safe, so it cannot go to a pool either.
    if await asyncio.get_running_loop().run_in_executor(_MIXER_THREAD, mixer.set, value):
        return
    proc = await asyncio.create_subprocess_exec(
        "amixer",
        "-D",
        device,
        "sset",
        mixer_name,
        f"{value}",
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()


class VolumeBridge:
    """Bridges the hardware mixer with go-librespot's own volume.

    **It used to feed every hardware change to a per-renderer memory**
    (George's decision 2026-09-07, `renderer_volume.py`). That memory was
    deleted on 2026-09-23: since ADR-0054 §5 a renderer is *asked* where it
    is when it takes the device, and the renderer's own memory is the real
    one - ours was a second, worse copy of it.

    `get_active_renderer` is a zero-arg callable (typically
    `lambda: supervisor.active`) - who a hardware change gets attributed
    to, and whether an incoming Spotify volume report should actually
    touch the live mixer, both depend on who currently owns the device.

    **The deletion left one call to the deleted object behind**, and it
    crashed the daemon the first time a write reached the mixer without
    going through `write_hardware` - which is what entering fixed output
    does. Removed 2026-09-23 (Finding 053).
    """

    def __init__(
        self,
        mixer_name: str,
        adapter,
        *,
        get_active_renderer,
        on_hardware_level=None,
        on_renderer_value=None,
    ) -> None:
        """`adapter` is any `VolumeMechanism.SOFTWARE_API` renderer
        (`adapters/base.py`'s `SoftwareVolumeAdapter` protocol) - only
        `SpotifyAdapter` today (criterion 3, fixed 2026-09-12: this class
        used to be hardcoded to a `spotify_adapter` param and compared
        `self._get_active_renderer() == "spotify"` by literal string
        throughout; both now go through `adapter.renderer_id`, so a
        second SOFTWARE_API renderer would need no change here).

        `on_hardware_level(raw)`, if given, is called whenever the real
        DAC's level is known to have changed - Phase 4 criterion 8's
        display. Reported from **both** the monitor loop (somebody else
        changed it) and `write_hardware` (we changed it), because the echo
        suppression that makes this class work means our own writes are
        deliberately skipped by the monitor path: a display fed only from
        there would silently miss every level we set ourselves, including
        restore-on-acquire and the UI's own slider.
        """
        self._mixer_name = mixer_name
        self._adapter = adapter
        self._get_active_renderer = get_active_renderer
        self._on_hardware_level = on_hardware_level
        #: ADR-0053. What Spotify says its own volume is, passed on so the
        #: panel can show Spotify's number rather than a second one derived
        #: from the DAC. Reported before attribution and before the echo
        #: check below, because the number is true whoever caused it.
        self._on_renderer_value = on_renderer_value
        # Each is (value, armed_at) or None - the exact value we wrote in
        # that direction, awaiting its own echo back. See the module
        # docstring on why this is value-matched rather than a time window.
        self._expected_hw_raw: tuple[int, float] | None = None
        self._expected_adapter_value: tuple[int, float] | None = None
        #: The ramp in flight, cancelled when a newer target arrives.
        self._ramp: asyncio.Task | None = None
        self._last_written: int | None = None
        #: The `alsactl monitor` subprocess, so it can be moved to another
        #: card when the output changes (ADR-0055).
        self._monitor = None
        #: **Every value we write, not only the target** (ADR-0052 §4). A
        #: ramp writes a dozen intermediate values and `alsactl monitor`
        #: reports each one; matching only the target made every step look
        #: like somebody turning the knob - which republished the level a
        #: dozen times (the volume drawer then never auto-hid, George,
        #: 2026-09-22) and echoed each step out to Spotify.
        self._written: dict[int, float] = {}
        #: One give-back at a time (`give_back`): a stream starting under a
        #: change waits for it.
        self._giving = asyncio.Lock()
        adapter.on_volume_change(self._on_adapter_volume)

    def restart_monitor(self) -> None:
        """End the `alsactl monitor` so `run()` starts a new one.

        It is spawned for one card and the output can move under it. The
        loop already restarts the monitor when it exits - that path was
        written for the monitor dying on its own - so ending it here is the
        whole of the move.
        """
        proc = getattr(self, "_monitor", None)
        if proc is None or proc.returncode is not None:
            return
        logger.info("volume: moving the mixer monitor to %s", alsa.card())
        proc.terminate()

    @property
    def mixer_name(self) -> str:
        """The control written now - the chosen output's, not the one the
        daemon started with."""
        return self._mixer_name

    def forget_position(self) -> None:
        """**After a change of scale** (code review, 2026-10-12): the last value
        written is a raw on the old scale, and a ramp from it on the new one
        walks through levels that mean something else - from the DAC2 HD's
        200 down to the jack's -2000 passes 0, which is 0 dB there. The next
        write goes straight to its target instead."""
        self._last_written = None

    async def write_fixed(self, raw: int) -> None:
        """**ADR-0165: mute with Fixed volume** - silence, or full scale back,
        straight to the control; `write_hardware` refuses every other write
        in Fixed. The echo window is armed as for any write of ours, so the
        monitor does not take it for a hand on the knob and hand it to the
        renderer (Spotify's own slider at 0 for a mute). No ramp: a mute is
        meant to be immediate, and the next ramp starts at its target."""
        self._note_written(raw)
        self._expected_hw_raw = (raw, time.monotonic())
        self._last_written = None
        await set_raw(self._mixer_name, raw)
        publish_attenuation(raw)

    def set_mixer_name(self, mixer_name: str) -> None:
        """**The control's name follows the chosen output** (ADR-0055 §3):
        `DAC` on this HAT, `PCM` on the Pi's own jack. Settable rather than
        fixed at construction so switching output does not need the daemon
        restarted, which George measured as the slow part: *"Changing the
        output is slow at changing the volume output type. It should be
        nearly instant."*

        The *device* needs no such treatment - it is `ctl.output`, the
        alias ADR-0009 put there, and rewriting `output.conf` moves it.
        """
        if mixer_name == self._mixer_name:
            return
        logger.info("volume: the control is now %r", mixer_name)
        self._mixer_name = mixer_name
        self._last_written = None

    async def give_back(self, target: GiveBack | None) -> None:
        """**The equaliser's lowering given back, or taken back, at the
        control** (ADR-0162 D3 as amended; the module's note above). The
        level stays what it is: the control is written its value for the
        same level under the new give-back.

        **Walked in half-decibel steps**, about 10 ms apart, so the control
        glides rather than jumps; the equaliser's engine calls this on the
        quiet side of its own change - after the lowering on the way up,
        before it on the way down - so the walk is a short dip, never a
        moment louder than the level.

        The level is the one last written, else the control's read through
        the give-back it was written under. Under Fixed the control holds
        full scale, which is the same under any give-back: nothing is
        written."""
        async with self._giving:
            old = give_back()
            if target is not None and target.steps <= 0:
                target = None
            if target == old:
                return
            control = (target or old).control
            level = self._last_written if control == self._mixer_name else None
            if level is None:
                level = await get_raw(control)
            scale = (target or old).scale
            if old is None or target is None or (old.control, old.scale) == (target.control, target.scale):
                start = old.db if old is not None else 0.0
            else:
                # Another control (a change of volume type): written once,
                # while the renderers are stopped for it.
                start = None
            end = target.db if target is not None else 0.0
            if start is None or level is None or fixed_output():
                steps = [end]
            else:
                count = max(1, round(abs(end - start) / GIVE_BACK_STEP_DB))
                steps = [start + (end - start) * (i + 1) / count for i in range(count)]
            for i, db in enumerate(steps):
                set_give_back(GiveBack(control, db, scale) if db > 0 else None)
                if level is None or fixed_output():
                    continue
                if i:
                    await asyncio.sleep(GIVE_BACK_PAUSE_S)
                now = self._last_written if (control == self._mixer_name
                                             and self._last_written is not None) else level
                self._note_written(now)
                self._expected_hw_raw = (now, time.monotonic())
                await set_raw(control, now, scale=scale)
            _keep_held(control, end)
            logger.info("volume: %.1f dB given back at %s", end, control)

    def _capped(self, raw: int) -> int:
        """Every level reaches the DAC through here, so the ceiling is
        enforced in one place (ADR-0052 §3) - panel, mirror and restore
        alike.

        **Since the amendment this is a backstop, not the mechanism.** The
        ceiling is a shift on every position-to-dB map (`ceiling_db`), so
        nothing a slider or a renderer asks for lands above it in the first
        place. What still can is an *absolute* raw: a level remembered
        before the ceiling was set, or somebody's `amixer`. Those are
        clamped, and a clamp is the right answer for them - there is no
        position to reinterpret.

        **The module's own `ceiling_db()`, not a reader of its own** (code
        review, 2026-10-12): the daemon handed this the `max_ceiling` row,
        which has been a percentage since 2026-09-23, and it was read as dB -
        `db_to_raw(50.0)` is the top of the scale, so the backstop never
        lowered anything, and unmuting a level remembered before the ceiling
        came down went back above it."""
        return min(raw, db_to_raw(ceiling_db()))

    def _note_written(self, raw: int) -> None:
        now = time.monotonic()
        self._written = {
            value: at for value, at in self._written.items() if now - at < ECHO_WINDOW_S
        }
        self._written[raw] = now

    def _was_ours(self, raw: int) -> bool:
        """True if we wrote this value ourselves within the echo window -
        the ramp's own steps coming back through the monitor."""
        at = self._written.get(raw)
        return at is not None and time.monotonic() - at < ECHO_WINDOW_S

    @staticmethod
    def _consume(expected: tuple[int, float] | None, value: int) -> bool:
        """True if `value` is the echo we were waiting for, and not stale."""
        if expected is None:
            return False
        wanted, armed_at = expected
        if time.monotonic() - armed_at >= ECHO_WINDOW_S:
            return False
        return value == wanted

    async def write_hardware(self, raw: int) -> None:
        """Write `raw` to the real DAC and arm the echo window first.

        **Refused outright in fixed output** (ADR-0046): the device is not
        attenuating, so the only level it may hold is full scale. Refused
        *here* rather than at each caller because every path to the
        hardware already goes through this one - the panel, the mirrors,
        the restores - which is what makes one check enough.

        Found on hardware, 2026-09-08: `restore_volume` (`__main__.py`)
        was calling `set_raw()` directly on acquire, bypassing this
        class's echo window entirely. That write still shows up on
        `alsactl monitor` like any other, so `run()`'s loop treated it as
        a genuine external change and echoed it straight back out to
        go-librespot via `_spotify.set_volume()` - a spurious round trip
        on every Spotify acquisition, racing whatever go-librespot's own
        fresh-connect volume report happened to be at the same moment.
        Matches George's report exactly: volume "behind" the phone's own
        display, occasionally absent, and once actually inverted (phone
        showed the level dropping while the speaker got louder) - two
        writes to the same control, arriving in whichever order the two
        async tasks happened to schedule in.

        Anything that writes the output's level must go through this, not
        `set_raw` directly - a renderer's reported number
        (`report_renderer_volume`), the panel's own change (`on_level`,
        ADR-0054 §6), the panel's slider with no renderer to be a remote for,
        and the starting volume on acquisition all do.
        """
        if fixed_output():
            logger.debug("volume: fixed output, %s/%s not written", raw, hardware_max())
            return
        raw = self._capped(raw)
        self._expected_hw_raw = (raw, time.monotonic())
        # **The panel is told the target, not the journey** (ADR-0052 §4):
        # a readout that crawled through the ramp would be worse than the
        # staircase it replaces.
        self._report_hardware_level(raw)
        if self._ramp is not None and not self._ramp.done():
            self._ramp.cancel()
        self._ramp = asyncio.ensure_future(self._ramp_to(raw))
        # Never raises: a ramp the next target supersedes ends quietly, and
        # its caller is not the one who cancelled it. `_ramp_to` swallows
        # that only once it is running; one superseded before its first step
        # is cancelled without running, and the CancelledError came out here
        # instead - out of a Spotify takeover, skipping the steps after its
        # starting volume (code review, 2026-10-12). Re-raised only when it
        # is *this* caller that is being cancelled.
        try:
            await self._ramp
        except asyncio.CancelledError:
            task = asyncio.current_task()
            if task is not None and task.cancelling():
                raise

    async def _ramp_to(self, target: int) -> None:
        """Walk the DAC to `target` in single raw steps of the output's own
        scale (0.5 dB each on the DAC2 HD, ADR-0117).

        A drag reaches us as a handful of positions a second, so the
        hardware fills in the rest - it will take ~175 changes a second and
        the ear hears a slide rather than a staircase (Finding 045 §1, §2).
        Cancelled the moment a newer target arrives, which is what makes a
        fast drag land on the last value rather than on a queue of old ones.
        """
        start = self._last_written
        try:
            if start is not None and abs(target - start) >= RAMP_MIN_STEPS:
                # One write per step unless that would outrun the cap, in
                # which case the steps get bigger rather than the move
                # slower.
                budget = max(1, int(RAMP_MAX_S / 0.006))
                stride = max(1, -(-abs(target - start) // budget))
                step = stride if target > start else -stride
                value = start
                while (step > 0 and value + step < target) or (step < 0 and value + step > target):
                    value += step
                    self._note_written(value)
                    # Noted when queued (writes run in call order on one
                    # thread): a give-back's step re-writes the newest level,
                    # never one the ramp has passed (ADR-0199 A1).
                    self._last_written = value
                    await set_raw(self._mixer_name, value)
            # **The target is always written, and written last.** A ramp
            # that stopped short of it is the defect this replaced
            # ("blocker 4": a fast drag to maximum landing below full
            # scale), so it is unconditional and outside the cancellable
            # walk above.
            self._note_written(target)
            self._last_written = target
            await set_raw(self._mixer_name, target)
        except asyncio.CancelledError:
            # Superseded: whatever step we reached is where the hardware
            # is, and the newer target ramps from there. Swallowed rather
            # than re-raised so it never surfaces in the caller that asked
            # for the *earlier* level.
            return

    def _report_hardware_level(self, raw: int) -> None:
        # The one funnel for "the DAC is now here" - our own writes and the
        # changes the monitor sees - so it is where the meters are told too
        # (ADR-0057).
        publish_attenuation(raw)
        if self._on_hardware_level is not None:
            self._on_hardware_level(raw)

    def _on_adapter_volume(self, value: int, max_: int) -> None:
        renderer_id = self._adapter.renderer_id
        if max_ <= 0:
            logger.warning("volume: %s reported max=%r, ignoring", renderer_id, max_)
            return
        if self._on_renderer_value is not None:
            self._on_renderer_value(renderer_id, value, max_)
        if self._consume(self._expected_adapter_value, value):
            self._expected_adapter_value = None
            logger.debug("volume: ignoring %s's echo of our own %s", renderer_id, value)
            return
        # **The hardware write is no longer here** (ADR-0054 §3). Every
        # renderer's number now reaches the DAC by one path - the callback
        # above - so there is one curve and one place that applies it,
        # rather than this class owning Spotify's and DummyMixerBridge
        # owning the other two's.
        logger.debug("volume: %s reported %s/%s", renderer_id, value, max_)

    async def run(self) -> None:
        """Watch `alsactl monitor` and push hardware changes to the
        SOFTWARE_API adapter this bridge was built for.

        Scoped to the card the device plays to (`alsa.card()`, ADR-0055),
        not every card: LMS's dummy card is watched by its own
        `DummyMixerBridge`, and an unscoped monitor would process its
        changes here as well.

        **A loop, not a recursion** (code review, 2026-10-12): the restart
        used to be `return await self.run()`, one more frame each time, and
        on a card that cannot be monitored - a USB DAC unplugged - alsactl
        exits at once, so after ~80 minutes of restarts every 5 s the
        RecursionError ended the daemon.
        """
        while True:
            await self._monitor_once()
            logger.warning("volume: alsactl monitor exited, restarting in 5s")
            await asyncio.sleep(5)

    async def _monitor_once(self) -> None:
        """One `alsactl monitor`, read until it exits."""
        proc = await asyncio.create_subprocess_exec(
            "alsactl",
            "monitor",
            # **The card the device is playing to** (ADR-0055), not the one
            # it shipped with: an `amixer` from elsewhere is only worth
            # noticing on the control we are actually writing.
            f"hw:{alsa.card()}",
            stdout=asyncio.subprocess.PIPE,
        )
        self._monitor = proc
        assert proc.stdout is not None
        last_raw: int | None = None
        while True:
            line = await proc.stdout.readline()
            if not line:
                return
            raw = await get_raw(self._mixer_name)
            if raw is None or raw == last_raw:
                # `raw == last_raw` also absorbs the extra monitor lines a
                # single write can produce - they all read back the same
                # value, so only the first reaches anything below.
                continue
            if self._consume(self._expected_hw_raw, raw) or self._was_ours(raw):
                # Our own write coming back at us, not somebody turning
                # the knob. Record it as the new baseline so the next
                # genuine change still registers as a change.
                self._expected_hw_raw = None
                last_raw = raw
                continue
            last_raw = raw
            # Reported before attribution, deliberately: the level is a
            # fact about the hardware whether or not anyone currently holds
            # the device, and criterion 8's display should be right even in
            # the nobody-active state the block below declines to attribute.
            self._report_hardware_level(raw)
            active = self._get_active_renderer()
            if active is None:
                # Nobody holds the device (ADR-0027 makes this routine, not
                # an error). A hardware change with no active renderer has
                # nobody to attribute it to - remembering it against None
                # would poison whichever renderer's level was looked up by
                # that key next. Track it as the new baseline and move on.
                logger.debug(
                    "volume: hardware changed to %s with no active renderer, not attributed",
                    raw,
                )
                continue
            if active != self._adapter.renderer_id:
                continue
            steps = await self._adapter.get_volume_steps()
            value = round(hardware_raw_to_spotify_fraction(raw) * steps)
            logger.info("volume: hardware -> %s (%s/%s)", self._adapter.renderer_id, raw, hardware_max())
            self._expected_adapter_value = (value, time.monotonic())
            await self._adapter.set_volume(value)


#: How long the control must stop moving before a gated renderer's change
#: is mirrored, and therefore how long before the transport is read.
#: Measured on hardware 2026-09-17: LMS's pause fade takes ~150 ms end to
#: end, a slider drag sends steps ~35-50 ms apart, and the core learns of
#: a pause or a new volume 0.51 s after the fact (CometD push). 0.8 s
#: clears that report; it is also how long an LMS app's volume change
#: takes to reach the DAC, which is the price of telling the two apart.
SETTLE_S = 0.8

#: ADR-0052 §5. Below a finger's rate, far below a fault's.
MIRROR_MIN_INTERVAL_S = 0.04


async def _noop() -> None:
    """The default `on_moved`: a bridge with nobody listening."""


class DummyMixerBridge:
    """Watches one renderer's private dummy mixer control and, while that
    renderer is active, reports that it moved (B2, George's decision
    2026-09-08; ADR-0054 §2 - see this module's docstring). The daemon then
    asks the renderer its level.

    One instance per dummy-backed renderer - LMS only today (Bluetooth goes
    over bluealsa's D-Bus property, and Spotify needs none, go-librespot
    keeping its own software volume). `dummy_card`/`dummy_control`
    identify the renderer's own snd-dummy control ("gexislmsvol"/"Master").
    `hardware_control` is accepted but unused: the bridge reports a
    movement, not a level, so it writes no control.

    **Deliberately has no echo window**, unlike `VolumeBridge` - found
    wrong on hardware, 2026-09-08. This class watches the *dummy* card
    but writes to the *real DAC*; those are different ALSA cards, so a
    write here can never show up on the dummy's own `alsactl monitor`
    stream the way `VolumeBridge`'s writes echo back on the one card it
    both watches and writes. An earlier version armed a window here
    anyway (copied from `VolumeBridge` without re-deriving whether it
    applied) - since it could never see a genuine echo of its own write,
    all it did was silently swallow real, rapid updates from
    squeezelite/bluealsa-aplay arriving within the window of a previous
    mirror. Bluetooth's AVRCP volume updates during a phone slider drag
    land well under the old 0.75s window apart (as little as ~35ms) -
    every mirror re-armed the window before the next genuine update
    could get through, so once started, an update chain could silence
    itself for as long as updates kept arriving that fast, explaining
    both a Bluetooth session with *zero* mirrored volume changes despite
    a full slider drag, and Bluetooth's usable maximum reading quieter
    than Spotify/LMS's (a drag toward maximum getting silenced partway).
    `raw == last_raw` below already dedupes multiple monitor lines from
    one underlying change - the only case an echo window would have
    covered.

    **`is_playing` gates the mirror, after `SETTLE_S`** (George,
    2026-09-17: ignore the fade; amends ADR-0034/ADR-0018). LMS fades the player out when it
    pauses by sending volume steps, which squeezelite applies to this dummy
    control: measured 22 -> 7 -> -6 -> -20 -> -50 in ~150 ms. Mirrored,
    that put the DAC at its -45 dB floor, published the user's volume as 0%
    for as long as the pause lasted, and remembered the faded level as the
    renderer's - so a takeover during a pause brought LMS back nearly
    silent.

    So a gated renderer's change is decided **once the control has stopped
    moving for `SETTLE_S`**, and then only mirrored if `is_playing()`. The
    waiting is what makes the gate work: measured 2026-09-17, LMS fades
    *before* it reports the pause, and the core learns of that pause 0.51 s
    later, so deciding as each step arrives read the transport as "playing"
    and let every fade step through. One fade, or one slider drag, produces
    one decision.

    A change made from an LMS app while the player is paused is therefore
    not applied while it is paused; the next resume settles and applies
    whatever the control holds then.

    A renderer whose volume never fades would pass no `is_playing` and
    have every change reported as it arrives. No built-in does so today:
    Bluetooth, which once did, goes over bluealsa's D-Bus `Volume`
    property instead (ADR-0054 §1).
    """

    def __init__(
        self,
        renderer_id: str,
        dummy_card: str,
        dummy_control: str,
        hardware_control: str,
        *,
        get_active_renderer,
        is_playing=None,
        on_moved=None,
    ) -> None:
        self._renderer_id = renderer_id
        self._dummy_card = dummy_card
        #: ADR-0052 §5's rate limit.
        self._last_mirror_at = 0.0
        self._pending: tuple[int, str] | None = None
        self._mirror_soon: asyncio.Task | None = None
        self._dummy_control = dummy_control
        self._hardware_control = hardware_control
        self._get_active_renderer = get_active_renderer
        self._is_playing = is_playing
        #: ADR-0054 §2: what to do when this renderer's control moves. The
        #: daemon asks the renderer where it is and puts *that* on the DAC.
        self._on_moved = on_moved or (lambda _renderer_id: _noop())
        #: The last reading, to absorb the repeated monitor lines one
        #: change produces.
        self._last_seen: int | None = None
        self._settling: asyncio.Task | None = None

    async def _mirror(self, raw: int, *, why: str = "") -> None:
        """**Since ADR-0054 §2 this reports an event, not a level.**

        The control's *value* is no longer anybody's volume: for LMS it is
        squeezelite's curve of LMS's number (LMS 25 lands on 27, and both
        LMS 10 and LMS 0 land on 0 - Finding 046 §1), so it could never say
        what LMS says. What it is good for is saying *when*, in 0.1 ms. The
        number is then read from the renderer itself.
        """
        if self._get_active_renderer() != self._renderer_id:
            logger.debug(
                "volume: %s's dummy control changed to %s while inactive",
                self._renderer_id,
                raw,
            )
            return
        # **One write per 40 ms, latest value wins** (ADR-0052 §5). A finger
        # on a phone's slider produces nothing like that rate; a bluealsa
        # meltdown produced 750 dummy changes a second (Finding 045 §10) and
        # this turned every one of them into a 16 ms hardware write.
        now = time.monotonic()
        since = now - self._last_mirror_at
        if since < MIRROR_MIN_INTERVAL_S:
            self._pending = (raw, why)
            if self._mirror_soon is None or self._mirror_soon.done():
                self._mirror_soon = asyncio.ensure_future(
                    self._mirror_after(MIRROR_MIN_INTERVAL_S - since)
                )
            return
        self._last_mirror_at = now
        logger.info("volume: %s's control moved (dummy %s)%s", self._renderer_id, raw, why)
        await self._on_moved(self._renderer_id)

    async def _mirror_after(self, delay: float) -> None:
        """The value that arrived during the quiet period, once it is over.
        Only the newest is kept: the ones in between are already stale."""
        await asyncio.sleep(delay)
        pending, self._pending = self._pending, None
        if pending is None:
            return
        raw, why = pending
        self._last_mirror_at = time.monotonic()
        logger.info(
            "volume: %s's control moved (dummy %s)%s [coalesced]", self._renderer_id, raw, why
        )
        await self._on_moved(self._renderer_id)

    async def _on_dummy_change(self, raw: int | None) -> None:
        """One reading of the dummy control: dedupe, then the pause-fade
        gate, then mirror. Split out of `run()` so it is testable without
        an `alsactl monitor` subprocess."""
        if raw is None or raw == self._last_seen:
            return
        self._last_seen = raw
        if self._is_playing is None:
            await self._mirror(raw)
            return
        # Gated renderers settle first (see the class docstring). Each new
        # step restarts the wait, so one fade or one drag produces one
        # decision.
        if self._settling is not None and not self._settling.done():
            self._settling.cancel()
        self._settling = asyncio.create_task(self._settle_then_mirror())

    async def _settle_then_mirror(self) -> None:
        """Wait for the control to stop moving, then mirror what it settled
        on - unless the renderer is not playing, which makes it a fade (see
        the class docstring)."""
        await asyncio.sleep(SETTLE_S)
        raw = await get_raw(self._dummy_control, device=f"hw:{self._dummy_card}")
        if raw is None:
            return
        self._last_seen = raw
        if not self._is_playing():
            logger.info(
                "volume: %s's control settled at %s while it is not playing"
                " - a pause fade, not a volume change; ignored",
                self._renderer_id,
                raw,
            )
            return
        await self._mirror(raw)

    async def run(self) -> None:
        """A loop rather than a recursion, as `VolumeBridge.run`: a dummy card
        that failed to load would otherwise end the daemon in ~80 minutes."""
        while True:
            await self._monitor_once()
            logger.warning(
                "volume: alsactl monitor(%s) exited, restarting in 5s", self._dummy_card
            )
            await asyncio.sleep(5)

    async def _monitor_once(self) -> None:
        proc = await asyncio.create_subprocess_exec(
            "alsactl",
            "monitor",
            f"hw:{self._dummy_card}",
            stdout=asyncio.subprocess.PIPE,
        )
        assert proc.stdout is not None
        while True:
            line = await proc.stdout.readline()
            if not line:
                return
            await self._on_dummy_change(
                await get_raw(self._dummy_control, device=f"hw:{self._dummy_card}")
            )
