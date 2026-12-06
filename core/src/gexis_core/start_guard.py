# SPDX-License-Identifier: GPL-3.0-or-later
"""The starting volume, held for a moment after it is handed over.

ADR-0054 §5 (amended 2026-09-28): Spotify starts no louder than `start_max`.
The core lowers the DAC and hands Spotify the level - and on 2026-10-05,
0.9 s later, Spotify reported 100 and the core followed it to full scale
(George: *"it actually didn't respect the 60%"*). A phone taking a Spotify
Connect device sends its own slider's position as it connects; that is the
100, not a hand on the slider.

Two kinds of hold:

- **Quiet** (ADR-0194, George 2026-12-05: the level playing leads, and the
  app is told): for `HOLD_S` after a renderer is handed its level, nothing
  it reports moves the sound, higher or lower, and nothing is answered. When
  the hold is over, the caller tells it the level once more if its last
  report was more than a phone step away (`finish`), and the phone's
  rounding of what it was told is not followed (`rounding`). Every renderer
  handed its level.
- **Answering** (the 2026-10-05 hold, kept for Bluetooth's phone and a
  restarted renderer): a report **above** the level is answered by handing
  the level again; a lower one is followed.

After the hold every report is followed - a person turning it up is heard.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

#: Long enough for the phone's own level to arrive (0.9 s measured on
#: 2026-10-05; up to 2 s after the takeover on sofapi, 2026-12-04), short
#: enough that a person reaching for the slider is not overruled for long.
HOLD_S = 3.0
#: **A renderer not yet told its level** (2026-10-07, George on guestpi:
#: *"Volume did start at 100% which shouldn't have happened"*): Spotify's
#: session became active 3.7 s after it took the device, so the handoff ran
#: out of time before Spotify was told anything. Until it is told - at most
#: this long - it is held; the hold of `HOLD_S` starts once it has been told.
UNTOLD_MAX_S = 15.0
#: **One step of a phone's volume, in points of 100** (ADR-0194 C4): sofapi's
#: phone sent 16 steps of 6.25; 15 of 6.7 are common. A report within it of
#: the level told is the phone rounding that level, not a person.
STEP_POINTS = 7.0
#: How long after a tell its rounding may come back: 1.3-5 s on sofapi
#: (ADR-0193, *Tried*).
ECHO_S = 6.0


@dataclass
class _Held:
    until: float
    percent: float
    told: bool
    since: float
    untold_max_s: float
    quiet: bool
    #: The last report a quiet hold did not follow, in percent.
    last: float | None = None


class StartGuard:
    """Levels in **percent** of the renderer's own scale, so the guard can
    start the moment the DAC comes down - before the renderer has said what
    its scale is."""

    def __init__(self, hold_s: float = HOLD_S, untold_max_s: float = UNTOLD_MAX_S) -> None:
        self._hold_s = hold_s
        self._untold_max_s = untold_max_s
        self._handed: dict[str, _Held] = {}
        #: renderer -> [percent told, when, its rounding already seen]
        self._told: dict[str, list] = {}

    def handed(self, renderer_id: str, percent: float, now: float, told: bool = True,
               untold_max_s: float | None = None, quiet: bool = False) -> None:
        """`renderer_id` starts at `percent`; `told` once it has been sent it.
        `untold_max_s` replaces `UNTOLD_MAX_S` for this one hand-over;
        `quiet` for ADR-0194's hold."""
        self._handed[renderer_id] = _Held(
            now + self._hold_s, percent, told, now,
            self._untold_max_s if untold_max_s is None else untold_max_s, quiet)
        if told and quiet:
            self._told[renderer_id] = [percent, now, False]

    def told(self, renderer_id: str, now: float) -> None:
        """The renderer has just been sent its starting level: hold from now."""
        held = self._handed.get(renderer_id)
        if held is not None:
            held.until, held.told = now + self._hold_s, True
            if held.quiet:
                self._told[renderer_id] = [held.percent, now, False]

    def retold(self, renderer_id: str, percent: float, now: float) -> None:
        """ADR-0194 C3: told `percent` once more when a quiet hold ended
        apart; its rounding may come back (`rounding`)."""
        self._told[renderer_id] = [percent, now, False]

    def untold(self, renderer_id: str) -> bool:
        """Handed a level and not yet told or heard from (ADR-0193 C2): the
        takeover is still waiting for the app's level."""
        held = self._handed.get(renderer_id)
        return held is not None and not held.told

    def held(self, renderer_id: str, now: float) -> float | None:
        """The starting level, in percent, while the hold lasts; None to
        follow every report."""
        held = self._handed.get(renderer_id)
        if held is None:
            return None
        if not held.told and now - held.since < held.untold_max_s:
            return held.percent
        if now >= held.until:
            if not held.quiet:
                # A quiet hold is closed by `finish`, which needs its last.
                del self._handed[renderer_id]
            return None
        return held.percent

    def quiet(self, renderer_id: str, now: float) -> bool:
        """ADR-0194: a hold during which nothing is followed or answered."""
        held = self._handed.get(renderer_id)
        return held is not None and held.quiet and self.held(renderer_id, now) is not None

    def ignore(self, renderer_id: str, percent: float, now: float) -> None:
        """A report a quiet hold did not follow. One within a step of the
        level told is the phone's rounding, seen inside the hold."""
        held = self._handed.get(renderer_id)
        if held is not None:
            held.last = percent
        self.rounding(renderer_id, percent, now)

    def remaining(self, renderer_id: str, now: float) -> float | None:
        """How long a quiet hold has to run (0 or less: over); None when
        there is none."""
        held = self._handed.get(renderer_id)
        if held is None or not held.quiet:
            return None
        if not held.told:
            return held.since + held.untold_max_s - now
        return held.until - now

    async def wait_over(self, renderer_id: str, clock=time.monotonic, sleep=asyncio.sleep) -> bool:
        """Wait until the quiet hold on `renderer_id` is over: True then;
        False when there is none.

        **Never asleep longer than a hold** (sofapi, 2026-12-06): armed while
        the renderer was not yet told, the wait was `UNTOLD_MAX_S`; told 0.2 s
        later, the hold ended `HOLD_S` after that, but one long sleep closed
        it 15 s after the hand-over. Woken at least every `HOLD_S`, it reads
        the end again, and a tell never moves the end before the next waking."""
        while True:
            wait = self.remaining(renderer_id, clock())
            if wait is None:
                return False
            if wait <= 0:
                return True
            await sleep(min(wait, self._hold_s) + 0.01)

    def finish(self, renderer_id: str, now: float) -> tuple[float, float | None, bool] | None:
        """Close a quiet hold that is over: (the level handed, the last
        report not followed, whether it was ever told), or None."""
        held = self._handed.get(renderer_id)
        if held is None or not held.quiet or (self.remaining(renderer_id, now) or 0) > 0:
            return None
        del self._handed[renderer_id]
        return held.percent, held.last, held.told

    def rounding(self, renderer_id: str, percent: float, now: float) -> bool:
        """ADR-0194 C4: the first report within `ECHO_S` of a tell that lies
        within `STEP_POINTS` of it is the phone rounding what it was told;
        True once for it, and it is not followed. The renderer's own echo of
        the level (within a point) is agreement too, and does not use that
        once up: the phone's rounding comes after it."""
        told = self._told.get(renderer_id)
        if told is None or now - told[1] > ECHO_S:
            return False
        apart = abs(percent - told[0])
        if apart < 1.0:
            return True
        if told[2] or apart > STEP_POINTS:
            return False
        told[2] = True
        return True
