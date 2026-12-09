# SPDX-License-Identifier: GPL-3.0-or-later
"""Who shows and hides the Peppy screen (Phase 5 criteria 6 and 8).

The daemon owns the policy because it is the only part that knows when a
renderer changes; labwc does the work, through `wlrctl` over
`wlr-foreign-toplevel-management` (ADR-0026, measured in Finding 025). The
meter process itself is never started or stopped for this — it keeps
rendering while hidden, which is what makes entry instant.

Rules, from [ADR-0036](../../../docs/decisions/0036-peppy-entry-and-no-rate-or-codec.md):

- **Attention** is a touch on the panel, a forced track change, or a renderer
  change. A volume change is not, from anywhere.
- **Five minutes of unattended playback** raises the screen.
- A renderer change lowers it (criterion 6), and the same timer brings it
  back afterwards.
"""
from __future__ import annotations

import asyncio
import logging
import os
import shutil
import subprocess
import time
from pathlib import Path

logger = logging.getLogger("gexis_core.peppy")

#: Glass's window title (ADR-0195; it was SDL's "pygame window" for the
#: PeppyMeter driver). Matched rather than an app_id because that is what
#: the toplevel advertises.
WINDOW_TITLE = "Glass"
#: A track change is "forced" when the previous track ended this far short of
#: its duration - our own commands are detectable, a phone's skip is not
#: (ADR-0036's open question, resolved this way by George).
FORCED_TRACK_MARGIN_S = 5.0
#: A stop shorter than this keeps the unattended-playback count (see
#: `UnattendedPlayback.set_playing`).
STOP_GRACE_S = 10.0
#: The panel session's compositor socket. The kiosk runs as uid 1000.
DEFAULT_RUNTIME_DIR = "/run/user/1000"
DEFAULT_WAYLAND_DISPLAY = "wayland-0"


#: ADR-0019 as amended 2026-10-07: whether the screen is up, for the driver,
#: which draws nothing of its own while it reads `0`.
SHOWN_PATH = Path("/run/gexis/visualiser-shown")
#: Before a raise, after `1` is written: how long to wait for Glass's
#: window. The host sees the flag within a tenth of a second and Glass opens
#: its window in a third (Finding 133); a slow start is given ten times that.
SHOW_SETTLE_S = 3.0
#: How often the window is looked for meanwhile.
WINDOW_POLL_S = 0.1


class PeppyScreen:
    """Show and hide, with `wlrctl`. Absent tooling is not fatal: a device
    without the meter process running is a device that shows now playing."""

    def __init__(
        self,
        *,
        title: str = WINDOW_TITLE,
        wlrctl: str | None = None,
        runtime_dir: str = DEFAULT_RUNTIME_DIR,
        wayland_display: str = DEFAULT_WAYLAND_DISPLAY,
        shown_path: Path | None = SHOWN_PATH,
        settle_s: float = SHOW_SETTLE_S,
    ) -> None:
        self._title = title
        self._shown_path = shown_path
        self._settle_s = settle_s
        self._wlrctl = wlrctl or shutil.which("wlrctl")
        # The daemon runs as root with no session of its own, so it must be
        # told where the compositor's socket is. Found on hardware: without
        # these, wlrctl exits with "XDG_RUNTIME_DIR is invalid or not set".
        # Root can open the panel user's socket; the ownership is not a
        # barrier, the missing environment was.
        self._env = {
            **os.environ,
            "XDG_RUNTIME_DIR": runtime_dir,
            "WAYLAND_DISPLAY": wayland_display,
        }
        self.visible = False
        self.no_window = False
        #: One raise or lower at a time from the loop: with the settle and
        #: wlrctl off it, a touch could otherwise lower the window before a
        #: raise already under way puts it up.
        self._turn = asyncio.Lock()
        # Hidden from the start: the driver begins minimised (gexis-peppy-start).
        self._tell(False)
        #: ADR-0101: told whenever the screen goes up or down, so the phone's
        #: toggle can say what the panel shows.
        self.on_change = None
        if self._wlrctl is None:
            logger.warning("peppy: wlrctl not found; the Peppy screen cannot be raised")

    def _run(self, action: str) -> bool:
        #: Whether the last call found no window to act on - the driver has
        #: gone (it is restarted on the next show), not a failure of wlrctl.
        self.no_window = False
        if self._wlrctl is None:
            return False
        try:
            result = subprocess.run(
                [self._wlrctl, "toplevel", action, f"title:{self._title}"],
                capture_output=True,
                timeout=5,
                check=False,
                env=self._env,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.warning("peppy: %s failed: %s", action, exc)
            return False
        if result.returncode != 0:
            logger.info("peppy: %s found no window (%s)", action, result.stderr.decode().strip())
            self.no_window = True
            return False
        return True

    def _tell(self, shown: bool) -> None:
        if self._shown_path is None:
            return
        try:
            self._shown_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._shown_path.with_suffix(".tmp")
            tmp.write_text("1" if shown else "0")
            os.replace(tmp, self._shown_path)
        except OSError as exc:
            logger.info("peppy: could not write %s (%s)", self._shown_path, exc)

    def _wait_for_window(self) -> None:
        """Until Glass's window is there, or the settle is over: the host
        starts Glass when it sees the flag, so the window comes a moment
        after it (ADR-0195)."""
        if self._wlrctl is None or not self._settle_s:
            return
        deadline = time.monotonic() + self._settle_s
        while time.monotonic() < deadline:
            try:
                found = subprocess.run(
                    [self._wlrctl, "toplevel", "find", f"title:{self._title}"],
                    capture_output=True, timeout=2, check=False, env=self._env,
                ).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                return
            if found:
                return
            time.sleep(WINDOW_POLL_S)

    def _raise(self) -> bool:
        """**Full screen on the panel, then raised** (George's photo, sofapi,
        2026-10-21: the visualiser in a 640 x 480 box in the panel's corner).
        Display standby turns the panel's output off (ADR-0135), and labwc
        moves every window to the output left - on a player with a TV on its
        other port, the TV's size - and does not move them back; a window
        already maximised stays as it is. Full screen puts it back over the
        output it is on and changes nothing for one that already fills it; a
        minimised window stays minimised until the focus raises it (both
        checked on sofapi). The resize this can cause no longer crashes the
        driver: it draws on a canvas of its own (gexis-peppy-driver,
        `draw_on_a_canvas`)."""
        self._run("fullscreen")
        return self._run("focus")

    def show(self) -> bool:
        """Blocks for the settle and a wlrctl call: on the event loop, use
        `show_async`."""
        self._tell(True)
        self._wait_for_window()
        return self._shown(self._raise())

    def hide(self) -> bool:
        """Blocks for a wlrctl call: on the event loop, use `hide_async`."""
        return self._hidden(self._run("minimize"))

    async def show_async(self) -> bool:
        """`show` without holding the event loop: the settle is slept and
        wlrctl - up to 5 s when the compositor is busy - runs in a worker
        (review, 2026-10-12: every raise held volume and arbitration for at
        least 0.25 s). What follows - `on_change` publishing to the phones -
        stays on the loop, where it must be (a worker thread there answered
        a 500, sofapi 2026-10-11)."""
        async with self._turn:
            self._tell(True)
            await asyncio.to_thread(self._wait_for_window)
            return self._shown(await asyncio.to_thread(self._raise))

    async def hide_async(self) -> bool:
        async with self._turn:
            return self._hidden(await asyncio.to_thread(self._run, "minimize"))

    def _shown(self, focused: bool) -> bool:
        if focused:
            self.visible = True
            logger.info("peppy: shown")
            if self.on_change:
                self.on_change(True)
            return True
        # Not raised: back to not drawing.
        self._tell(False)
        return False

    def _hidden(self, minimised: bool) -> bool:
        # **No window is not shown** (sofapi, 2026-10-21): a driver that died
        # left `visible` set, the phone's Meters lit and every later hide
        # failing on a window that was not there.
        if minimised or self.no_window:
            self._tell(False)
            self.visible = False
            logger.info("peppy: hidden")
            if self.on_change:
                self.on_change(False)
            return True
        return False


class UnattendedPlayback:
    """The timer ADR-0036 defines. Counts while music plays and nobody has
    touched anything; any attention restarts it.

    Not ADR-0033's idle timer, which counts while *nothing* plays. A device
    playing music reaches the Peppy screen, never the idle screen.
    """

    def __init__(
        self,
        timeout_s: float = 300.0,
        *,
        stop_after_s=None,
        now=time.monotonic,
    ) -> None:
        #: Both read through a callable where `__main__` passes one, so a
        #: number typed into Settings applies to the next tick rather than
        #: to the next restart.
        self._timeout_s = timeout_s
        #: `viz_stop`: how long silence lasts before the meter comes down.
        #: **The counterpart to the timer above, not a variant of it.** That
        #: one asks "has this been playing untouched long enough to show";
        #: this asks "has it been quiet long enough to stop showing". Without
        #: it the meter sits over the idle screen until a renderer closes or
        #: somebody taps the glass.
        self._stop_after_s = stop_after_s
        self._now = now
        self._playing = False
        self._last_attention = now()
        #: When playback last stopped or paused; None before it ever played.
        self._stopped_at: float | None = None

    def attention(self) -> None:
        self._last_attention = self._now()

    def set_playing(self, playing: bool) -> None:
        """Starting or stopping playback is not attention, and silence earns
        no credit towards entry. A gap of up to STOP_GRACE_S is not counted
        but does not reset either: Spotify reports "stopped" for a few
        milliseconds between two tracks (measured 2026-09-16), and resetting
        there meant the screen never came up. A longer stop starts over."""
        if playing == self._playing:
            return
        self._playing = playing
        now = self._now()
        if not playing:
            self._stopped_at = now
            return
        gap = None if self._stopped_at is None else now - self._stopped_at
        if gap is None or gap > STOP_GRACE_S:
            self.attention()
        else:
            self._last_attention += gap

    @property
    def timeout_s(self) -> float:
        return float(self._timeout_s() if callable(self._timeout_s) else self._timeout_s)

    @property
    def stop_after_s(self) -> float | None:
        value = self._stop_after_s() if callable(self._stop_after_s) else self._stop_after_s
        return None if value is None else float(value)

    def due(self) -> bool:
        return self._playing and (self._now() - self._last_attention) >= self.timeout_s

    def stop_due(self) -> bool:
        """Has nothing been playing for long enough to take the screen back?

        **Silence, not idleness.** A paused track and a stopped one count the
        same, and a touch does not: touching already hides the meter, and a
        device nobody is touching is exactly the one this is for.
        """
        after = self.stop_after_s
        if after is None or self._playing or self._stopped_at is None:
            return False
        return (self._now() - self._stopped_at) >= after


def is_forced_track_change(previous_position: float | None, previous_duration: float | None) -> bool:
    """Did somebody skip, or did the track simply end?

    The daemon sees *that* the track changed, never who caused it: a skip from
    a phone app looks identical to a natural end. ADR-0036 settles it by where
    the previous track stopped. A renderer that publishes no position has
    every track change read as natural. (Bluetooth was assumed to be one;
    Finding 028 found George's phone does publish it.)
    """
    if previous_position is None or previous_duration is None:
        return False
    return previous_position < previous_duration - FORCED_TRACK_MARGIN_S


class PeppyController:
    """Wires the rules to the screen. Held by `__main__`, fed by the state
    store's own callbacks so nothing here polls playback."""

    def __init__(
        self,
        screen: PeppyScreen,
        timer: UnattendedPlayback,
        *,
        tick_s: float = 5.0,
        has_levels=None,
        blocked=None,
        before_show=None,
    ) -> None:
        self._screen = screen
        #: **What a show takes down first** (ADR-0156 as amended 2026-10-22,
        #: George: "If the user deliberately opens the visualizer then it
        #: should take over. Also if the timeout triggers it"): the Home
        #: Assistant dashboard. Called on every show that is allowed - a
        #: person's or the timer's - before the window is raised.
        self._before_show = before_show or (lambda: None)
        #: **ADR-0135: not while the screen is in standby.** Drawn on an
        #: output that is off, it would only cost the CPU.
        self._blocked = blocked or (lambda: False)
        self._timer = timer
        self._tick_s = tick_s
        #: **ADR-0055 §6.** On an output whose chain carries no meter the
        #: visualiser has nothing to draw, so it is never raised - by the
        #: timer or by a request. The panel hides its button for the same
        #: reason, and this is the half a hidden button cannot do: unattended
        #: playback would otherwise put a dead screen up on its own after
        #: five minutes, which is the black-screen-that-owns-every-touch
        #: shape of LESSONS case 15.
        self._has_levels = has_levels or (lambda: True)
        #: Whether the last show was refused here - standby, the dashboard,
        #: no levels - rather than tried. A refused show is no sign the
        #: window is gone, so it is no reason to start the driver again.
        self.refused = False
        self._track: tuple | None = None
        self._now = timer._now
        # (position, duration, playing, when): the last position a renderer
        # *reported*, advanced by time while playing. Spotify reports position
        # only on events, so the last broadcast before a natural end still
        # says 0.0; read raw, every track end looked like a skip and the
        # screen never came up (found on hardware, 2026-09-16). The UI's
        # progress bar interpolates the same way.
        self._anchor: tuple[float | None, float | None, bool, float] = (None, None, False, 0.0)
        #: Lowers started from a callback, held until done.
        self._lowering: set[asyncio.Task] = set()
        #: The timer's own raise is under way. `visible` turns True only
        #: after the settle and wlrctl's focus, so a touch or a change of
        #: source in between saw a hidden screen, lowered nothing, and the
        #: meter came up over the panel just touched (Finding 125 #14,
        #: 2026-10-14). Only the timer's raise: a raise the user asked for
        #: comes from a tap that sends /touch and /peppy/show back to back,
        #: so a touch during it is that same tap and must not take it down.
        #: The lower waits on the screen's `_turn`, so it runs after the raise.
        self._auto_raising = False

    def _lower(self) -> None:
        """Hide, from a callback that cannot wait: on the loop, in the
        background (`PeppyScreen.show_async` says why)."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            self._screen.hide()
            return
        task = asyncio.ensure_future(self._screen.hide_async())
        self._lowering.add(task)
        task.add_done_callback(self._lowering.discard)

    def on_active_change(self, renderer_id: str | None) -> None:
        """Criterion 6: a renderer change exits to now playing. The timer then
        runs normally and brings the screen back."""
        self._timer.attention()
        if self._up():
            logger.info("peppy: renderer changed to %s, exiting to now playing", renderer_id or "nobody")
            self._lower()

    @property
    def up(self) -> bool:
        """The visualiser is on the screen, or on its way up."""
        return self._up()

    def on_touch(self) -> None:
        self._timer.attention()
        if self._up():
            self._lower()

    def _up(self) -> bool:
        """Up, or on the timer's way up: that raise still settling is lowered
        too, after it (Finding 125 #14; `_auto_raising` says why only that one)."""
        return self._screen.visible or self._auto_raising

    def _position_now(self) -> float | None:
        position, _, playing, at = self._anchor
        if position is None:
            return None
        return position + (self._now() - at if playing else 0.0)

    def on_metadata(self, metadata) -> None:
        track = (metadata.title, metadata.artist, metadata.album)
        playing = metadata.transport == "playing"
        changed = self._track is not None and track != self._track
        if changed and is_forced_track_change(self._position_now(), self._anchor[1]):
            logger.info("peppy: forced track change counts as attention")
            self._timer.attention()
        self._track = track
        self._timer.set_playing(playing)
        # Re-anchor only on news: every broadcast repeats the last position,
        # volume-only ones included, and re-anchoring on those would stop the
        # clock. A transport change without a new position keeps what had
        # elapsed.
        # A "stopped" report's position is not a place in the track: Spotify
        # sends 0.0 between two tracks, which made every natural end look
        # like a skip (measured 2026-09-16). Only the clock stops there.
        position, duration, was_playing, _ = self._anchor
        stopped = metadata.transport == "stopped"
        if changed or (not stopped and (metadata.position != position or metadata.duration != duration)):
            self._anchor = (metadata.position, metadata.duration, playing, self._now())
        elif playing != was_playing:
            self._anchor = (self._position_now(), duration, playing, self._now())

    def request(self, action: str) -> bool:
        """The UI's own button (criterion 8) and anything else that asks.
        Blocks: on the event loop, use `request_async`."""
        if not self._may(action):
            return False
        if action == "show":
            self._before_show()
        return self._screen.show() if action == "show" else self._screen.hide()

    async def request_async(self, action: str) -> bool:
        """`request` without holding the event loop."""
        if not self._may(action):
            return False
        if action == "show":
            self._before_show()
        return await (self._screen.show_async() if action == "show" else self._screen.hide_async())

    def _may(self, action: str) -> bool:
        self._timer.attention()
        self.refused = True
        if action == "show" and self._blocked():
            logger.info("peppy: not showing - the screen is in standby or showing a page")
            return False
        if action == "show" and not self._has_levels():
            logger.info("peppy: not showing - this output feeds it no levels")
            return False
        self.refused = False
        return True

    async def run(self) -> None:
        # Whether the meter is up is held in memory, so a daemon that starts
        # while it is on screen believes it is not - and then ignores every
        # touch, because `on_touch` only hides what it thinks is visible.
        # That strands the panel behind the meter with no way back
        # (George, 2026-09-18, after a restart mid-session; systemd would do
        # the same on its own after a crash). Minimising once at startup
        # makes the two agree: the device comes up on now playing, and the
        # timer raises the meter again in its own time.
        await self._screen.hide_async()
        while True:
            await asyncio.sleep(self._tick_s)
            if self._timer.due() and not self._screen.visible and self._has_levels() and not self._blocked():
                # Set before the first await, the wait for the screen's turn
                # included (Finding 125 #14, 2026-10-14).
                self._auto_raising = True
                try:
                    self._before_show()
                    await self._screen.show_async()
                finally:
                    self._auto_raising = False
            # `viz_stop`. Checked after the raise and only while the meter is
            # up, so the two rules cannot argue: one of them needs playback
            # and the other needs silence.
            elif self._screen.visible and self._timer.stop_due():
                logger.info("peppy: nothing playing for %.0fs, exiting to the panel",
                            self._timer.stop_after_s or 0)
                await self._screen.hide_async()


#: PeppyMeter polls its pipe at this rate (`polling.interval` in the config
#: the image ships). The needle's smoothing is a count of samples, so this is
#: what turns it into a time the user can be shown.
METER_POLL_MS = 40

#: What the shipped config says, and the fallback if the file cannot be read.
METER_SMOOTH_SAMPLES = 6


def meter_smoothing_samples(window_ms: int) -> int:
    """The `smooth.buffer.size` that averages the needle over `window_ms`.

    PeppyMeter averages the last N samples of a pipe it reads every 40 ms, so
    the window is N x 40 and nothing between those steps exists. At least
    one: a buffer of zero turns the averaging off rather than shortening it,
    which is a different thing and not what a minimum should mean.
    """
    # int(x + 0.5), not round(): round() sends an exact half to the even
    # neighbour, so 100 ms would become 80 rather than 120 and the row
    # would not do what "nearest" says.
    return max(1, int(window_ms / METER_POLL_MS + 0.5))


def _replace(path: Path, text: str) -> bool:
    """The config written whole or not at all, with the image's owner and
    mode. Both setters only rewrite keys already there, so a file a power
    cut left cut short was never mended, and PeppyMeter, which reads it at
    start, stayed dead (review, 2026-10-12)."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w") as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        was = path.stat()
        os.chmod(tmp, was.st_mode & 0o7777)
        try:
            os.chown(tmp, was.st_uid, was.st_gid)
        except PermissionError:
            pass    # not root (tests): the file is ours already
        os.replace(tmp, path)
        return True
    except OSError as exc:
        logger.warning("peppy: cannot write %s: %s", path, exc)
        tmp.unlink(missing_ok=True)
        return False


def set_meter_smoothing(window_ms: int, path: Path) -> bool:
    """Put `smooth.buffer.size` in PeppyMeter's config. True if it changed.

    **Rewritten in place, one key.** The engine's own parser is not used to
    write it back: it drops the comments the file is mostly made of, and the
    file is the image's, not ours to reformat.

    **PeppyMeter reads this once, at start** ([ADR-0058](../../../docs/decisions/0058-the-visualisations-ballistics-are-settings.md)),
    so the caller restarts `gexis-peppy` when this returns True.
    """
    samples = meter_smoothing_samples(window_ms)
    try:
        lines = path.read_text().splitlines(keepends=True)
    except OSError as exc:
        logger.warning("peppy: cannot read %s: %s", path, exc)
        return False
    wanted = f"smooth.buffer.size = {samples}\n"
    out, seen = [], False
    for line in lines:
        if line.split("=")[0].strip() == "smooth.buffer.size":
            out.append(wanted)
            seen = True
        else:
            out.append(line)
    if not seen:
        logger.warning("peppy: %s has no smooth.buffer.size to set", path)
        return False
    if "".join(out) == "".join(lines):
        return False
    if not _replace(path, "".join(out)):
        return False
    logger.info("peppy: the needle is averaged over %s samples (%s ms)", samples, samples * METER_POLL_MS)
    return True


def set_meter_skins(path: Path, base_folder: Path, meter_folder: str, width: int, height: int) -> bool:
    """**Point PeppyMeter at the pack this screen uses** (ADR-0111): its
    `base.folder`, its `meter.folder` and the screen it draws. True if the
    file changed, and then the caller restarts `gexis-peppy`, which reads it
    only at start. Rewritten in place, key by key, for the reason
    `set_meter_smoothing` gives; a key the file lacks is not added."""
    wanted = {"base.folder": str(base_folder), "meter.folder": meter_folder,
              "screen.width": str(width), "screen.height": str(height)}
    try:
        lines = path.read_text().splitlines(keepends=True)
    except OSError as exc:
        logger.warning("peppy: cannot read %s: %s", path, exc)
        return False
    out, section = [], None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1]
        key = line.split("=")[0].strip() if "=" in line else None
        # Only [current]: [sdl.env] and the interfaces have keys of their own.
        out.append(f"{key} = {wanted[key]}\n" if section == "current" and key in wanted else line)
    if out == lines:
        return False
    if not _replace(path, "".join(out)):
        return False
    logger.info("peppy: drawing %s at %s x %s from %s", meter_folder, width, height, base_folder)
    return True
