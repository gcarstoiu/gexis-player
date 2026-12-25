# ADR-0200 — Moving through a track on the player, and one set of icons

**Status:** Accepted — George, 2026-12-25. Built on `seek-and-icons`.

Builds on [ADR-0164](0164-the-phone-remote.md) (C2: `POST /transport/seek`
and the `seek` control), [ADR-0037](0037-transport-commands.md) (what a
renderer declares) and [ADR-0156](0156-home-assistant-dashboard-on-the-screen.md)
(the dashboard's button).

## Context

The core could seek since ADR-0164, but only the phone's page for a player
without a screen used it: Now Playing's progress bar showed the position and
took no touch. And the same symbol meant two things: a house was Home on the
phone and the Home Assistant page on the player, where Home was four squares.

## Decided (George)

1. A tap on Now Playing's progress bar moves the track there, for every
   source that can.
2. Home is the house everywhere. The Home Assistant page is the light bulb
   the phone already uses.
3. Settings is the phone's gear everywhere on the player, in place of the
   sliders, which read as the equaliser.

## Claude's decisions

- **C1 — A drag too**, shown under the finger and sent once, on release. A
  cancelled touch, or a track that changes under the finger, sends nothing.
- **C2 — The touch area is 48 px on a panel, 46 px on a bar**; the line keeps
  its look. No knob.
- **C3 — After release the bar stays where it was let go** until the player
  reports a position within 3 s of it, for at most 3 s.
- **C4 — The D-pad and a scroll step it 5 s**, sent once they stop, as on the
  phone.
- **C5 — A source that does not offer `seek`** (Bluetooth, AirPlay, Plexamp,
  radio) keeps a plain bar that takes no touch and no D-pad focus.
- **C6 — One implementation** (`lib/seekBar.svelte.js`) for Now Playing, its
  bar layout and the phone's page; one drawing of the house, the bulb and the gear
  (`lib/NavIcon.svelte`, from the phone's `icons.js`).

## Not in this record

- Seeking in Plexamp, whose plugin does not declare it.
