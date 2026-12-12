# Finding 168 — Idle CPU on the panel: the browser's frame loop, and standby with the output on

**Date:** 2026-12-11 and 2026-12-12. **For:** George's ask (2026-12-11) to
find what uses the processor while a player is idle, at 15 % or more, and
to lower it without losing function, speed or looks. Follows
[Finding 118](118-the-hidden-library-over-an-hour.md), which found the
idle screen's weather icons at half a core.

## Scope

- **Device:** `sofapi` (Pi 4, 10.1" HDMI panel at 1280 × 800), 1.22.0,
  nothing playing, no room run, no update. Chromium 156 on labwc (Wayland).
- **Method:** a sampler on the Pi read every cgroup's `cpu.stat` and every
  process's `/proc/<pid>/stat` at the start and end of a 45-120 s window,
  as a share of one core; the machine's share from `/proc/stat`. For the
  frame-rate series the kiosk's DevTools port was on (switched off again,
  2026-12-12) and the page's animations were paused, or stepped from a
  script at a set rate.
- **Standby:** asked through `/panel/standby/on`; the output then off
  (`wlr-randr`), as on any HDMI screen without its sound; then the output
  turned on again under the cover by hand, which is how a DSI panel
  (backlight off) and a TV carrying the sound sleep (ADR-0135, ADR-0158 D4).
- **Not measured:** another player, a phone connected, a DSI panel itself,
  playback.
- Per-process figures for kernel workers are unreliable (a worker's id is
  reused within the window); the machine and cgroup figures are not
  affected.

## Results

| State | Machine, % of one core | Browser |
|---|---|---|
| Idle, animations running (home's waiting rings or the idle screen's weather icons) | **67-73** | 52-59 |
| The same, every animation paused | **16-20** | 6-11 |
| Animations stepped from a script at 30 / 15 / 10 / 5 updates a second | 62 / 44 / 34 / 24 | 50 / 35 / 25 / 15 |
| **Standby, output off** | **13** | under 1 |
| **Standby, output on under the black cover** | **67** | 56 |

The rest, idle, in % of one core: the core 3-7, the meter service 2.0, the
three uploaded renderers 0.8-1.2 each, the Glass host 0.8, dbus 0.3,
NetworkManager 0.3.

1. **Any running animation keeps the whole frame pipeline busy** at the
   panel's 60 Hz: renderer, GPU process, compositor, labwc and the v3d
   kernel workers, about 8 ms of processor per frame. What is drawn does
   not matter: removing the wallpaper's filter, the clouds' lighting filter
   or the hidden layers changed nothing measurable (Finding 118 found the
   same for the blur).
2. **Fewer updates cost proportionally less**, but stepping from a script
   costs more per frame than the browser's own animation, so 30 updates a
   second saves little.
3. **Standby is cheap only where the output goes off.** With the output on
   under the cover, the page went on animating all night at the awake
   figure.
4. **The meter service polls 30 times a second with nobody to send to**:
   the panel does not read it, and no phone or PeppyMeter was connected.
5. The Glass host's 0.8 is a 10 Hz loop whose reads are already gated on
   the files' change times; a slower loop would delay the visualiser.

## Checked on the 1.22.1 preview (sofapi, 2026-12-12)

The same sampler, nothing playing, after ADR-0196's two changes:

| State | Machine, % of one core | Browser |
|---|---|---|
| Idle, animations running | 65-71 | 48-54 |
| **Standby, output on under the black cover** | **22** (was 67) | **8** (was 56) |

The meter service no longer shows among the busiest (it was 2.0). In the
standby window the core read 9.8 against its usual 3: its only weather
refresh of the day fell inside it (11:02:30); awake again it read 2.9.
