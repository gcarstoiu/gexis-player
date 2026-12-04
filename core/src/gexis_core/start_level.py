# SPDX-License-Identifier: GPL-3.0-or-later
"""A source starts at its app's level, no louder than the starting volume.

ADR-0193 (George, 2026-12-04): the phone at 80 comes down to 60, at 50 it
stays at 50; the level playing before no longer counts. For a renderer that
declares `app_level` (with `volume_handed`). The core's takeover uses this to
decide, and `start_guard` to hold the cap afterwards.

The app's level reaches the core with the plugin's `acquire`, or as the
renderer's first report - sometimes before the takeover's volume step has
run, when it is kept here rather than applied at whatever it is.
"""
from __future__ import annotations

#: How long a takeover waits for the app's level before handing the level
#: playing, capped (C2: on sofapi it came at most 1.96 s after the takeover).
WAIT_S = 3.0
#: An app's level older than this at the volume step is not this connection's.
FRESH_S = 5.0


def start_value(app_value: int, app_steps: int, cap_percent: float, steps: int) -> tuple[int, bool]:
    """Where a renderer starts, on its own scale of `steps`, and whether that
    is the cap (the app was above it, so the renderer is handed it back)."""
    app_value = max(0, min(app_value, app_steps))
    if app_steps <= 0 or 100.0 * app_value / app_steps <= cap_percent:
        return round(app_value * steps / app_steps) if app_steps > 0 else 0, False
    return round(cap_percent * steps / 100.0), True


class AppLevels:
    """The app's level per renderer, between its arrival and the volume step."""

    def __init__(self, fresh_s: float = FRESH_S) -> None:
        self._fresh_s = fresh_s
        #: renderer -> (value, steps, when)
        self._levels: dict[str, tuple[int, int, float]] = {}
        #: renderer -> when it took the device, until its volume step ran
        self._pending: dict[str, float] = {}

    def took(self, renderer_id: str | None, now: float) -> None:
        """The device changed hands: only `renderer_id` (an `app_level` one,
        or None) waits for its volume step now."""
        self._pending.clear()
        if renderer_id is not None:
            self._pending[renderer_id] = now

    def pending(self, renderer_id: str, now: float) -> bool:
        """Its reports are its app's level, kept for the volume step."""
        since = self._pending.get(renderer_id)
        return since is not None and now - since < self._fresh_s

    def done(self, renderer_id: str) -> None:
        """The volume step ran (or will not): reports are applied again."""
        self._pending.pop(renderer_id, None)

    def note(self, renderer_id: str, value: int, steps: int, now: float) -> None:
        if steps > 0:
            self._levels[renderer_id] = (max(0, min(int(value), steps)), int(steps), now)

    def take(self, renderer_id: str, now: float) -> tuple[int, int] | None:
        """This connection's app level, once; None when there is none yet."""
        level = self._levels.pop(renderer_id, None)
        if level is None or now - level[2] > self._fresh_s:
            return None
        return level[0], level[1]
