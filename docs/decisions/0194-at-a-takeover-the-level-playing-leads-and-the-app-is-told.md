# ADR-0194 — At a takeover the level playing leads, and the app is told

**Status:** **Accepted** 2026-12-05 (George decided D1 and D2 the same day,
after the research below; C1-C7 are Claude's).
**Supersedes:** [ADR-0193](0193-a-source-starts-at-its-apps-level-no-louder-than-the-starting-volume.md)
D1 for every source but AirPlay, its D2, and its C5 (Spotify Soloist).
**Amends:** [ADR-0054](0054-one-curve-and-the-renderers-own-number.md) §5 as
amended 2026-10-05 (the 3 s hold: a higher level answered, a lower one
followed); [ADR-0190](0190-spotify-soloist-as-a-plugin.md) C3 and B8/B16 (the
plugin's own holds).

## Context

George, 2026-12-05: neither the takeover volume of 1.19.1 nor the one tried
on sofapi under ADR-0193 works for him; he asked how other players do it.
What he saw (ADR-0054, 2026-10-05 and 2026-12-04; ADR-0193 *Tried*):

- **Under 1.19.1:** Spotify sent 69 five times in 2.2 s and was set back to 60
  each time (the plugin's holds and the core's); the phone's slider jumped
  until it settled.
- **Under ADR-0193:** with the phone at 6, the level before (13 %) played for
  1.7 s, then 6 %; with the phone at 81, 60 played and the 81 that came 1.6 s
  in was answered with 60; after each 60 handed back, the phone sent 56, its
  nearest step of 16.

The research of the same day (Spotify's and Google's guidance for device
makers, Volumio, moOde, librespot, spotifyd, commercial receivers; not
committed, its sources in `~/projects/scratch/room-research/`):

- **A Spotify Connect transfer carries no volume.** The phone's level reaches
  the device from Spotify's servers when they send it: 0.4 s before to 2 s
  after the takeover on sofapi. A rule that waits for it plays something
  else first and then moves.
- **Spotify's guidance for device makers, and Google's for Cast, keep the
  device's level** and move the phone's slider to it. Volumio does the same
  for Spotify; its plugin built on the same receiver as Spotify Soloist starts
  at a fixed 50 or, as an option, at the level playing, and ignores the
  receiver's reports for 2 s. moOde and librespot start at a fixed level.
- **Where others calm the first reports, they ignore them.** None found
  answers them back within a window, as both rules above do; an answer
  invites the phone to round it to its own steps and send it back.

## Decisions (George, 2026-12-05)

- **D1 — The level playing leads** (the research's option A). A source handed
  its level starts at the level playing before, no louder than *Starting
  volume*, and its app is told that level at once. What the app says in the
  first seconds does not move the sound. ADR-0193 D1 (the app's level) is
  reversed. Accepted cost: an app set lower than the level playing does not
  make the player quieter until its slider is touched.
- **D2 — AirPlay keeps the sender's level, capped** (ADR-0193 D1 and C1-C3,
  C6, for AirPlay alone). AirPlay cannot be told: Shairport Sync does not
  move the Apple device's slider (ADR-0167 decision 3), so under D1 the Apple
  device would show its own level while another plays, until its first
  touch moved the sound to it. Every player found follows the sender's level
  for AirPlay: Volumio and Cambridge Audio under a ceiling, moOde and Denon
  without one but Denon's *Volume Limit*; none starts it at the level
  playing before. The sender sends its level before the music starts, so
  the sound does not step. George asked how the others do it, then chose
  this; it reverses ADR-0193 D2 (one rule for every source handed its
  level).

## Claude's choices

- **C1 — The start, as ADR-0054 §5 (2026-09-28).** The DAC comes down to
  *Starting volume* first when it is above; the level is handed to the
  renderer at once. The guard is armed for every hand, lowered or not
  (ADR-0193's gap, closed as built there).
- **C2 — 3 s in which nothing moves the sound** (`HOLD_S`, unchanged). A
  level the renderer reports that differs from the one handed is neither
  followed nor answered, higher or lower. Replaces the 2026-10-05 hold (a
  higher one answered, a lower one followed) and ADR-0193 C3. Each is logged,
  numbers only. A renderer not yet told (its session not started) keeps
  `UNTOLD_MAX_S`, counted to the hand.
- **C3 — One tell when the 3 s are up.** If the renderer's last report in
  them is more than one phone step from the level playing, the level is
  handed once more, so the app ends showing what plays. Without it the app
  shows a level that does not play, and its first touch moves the sound by
  the difference (2026-10-05: 100 shown while 60 played). Spotify's servers
  decide whether they send a level; when they do, the phone's slider moves
  once, about 3 s in, and the sound does not.
- **C4 — The phone's rounding is agreement.** A phone step is taken as 7
  points of 100 (16 steps of 6.25 on sofapi's phone; 15 of 6.7 are common).
  The first report within 6 s of a hand that is within one step of it is the
  phone rounding what it was told (56 for 60, 1.3-5 s after each hand on
  sofapi): not followed. After it, every report is followed. Cost: one press
  of the phone's buttons in that time, landing within a step, is lost.
- **C5 — Plugins hold nothing.** `welcome` carries `start_held: true` from a
  core that holds the start itself; a plugin that sees it passes every level
  on. Spotify Soloist 0.1.6 (not released) no longer declares `app_level` nor
  sends the app's level with `acquire`, and keeps logging the app's levels
  for 10 s after a takeover, numbers only. On an older core it keeps 0.1.4's
  holds. Within contract version 1.
- **C6 — The player's own Spotify** follows D1 as it always started at the
  level playing; ADR-0193 C7's check with Soloist off is no longer needed.
  The private plugin follows D1. AirPlay 0.1.1 declares `app_level` and
  keeps ADR-0193's start (D2); `welcome` still says `app_level` for it.
  Bluetooth, Lyrion, Roon and Plexamp are unchanged.
- **C7 — Built on `fix-start-level`**, ADR-0193's branch, in place of its
  start at the app's level; it goes out with 1.20.0 after a preview on sofapi.

## Consequences

- The sound starts at one level and stays there until a person moves a
  slider. The phone's slider may move once in the first seconds (C3) and may
  show its nearest step (C4).
- A touch on the phone in the first 3 s after the music starts is undone when
  they are up (C2, C3). Unchanged from 1.19.1 for a higher level; new for a
  lower one.
- The manual, the FAQ, `audio-path.md` and `PLUGIN-CONTRACT.md` follow.
  ADR-0022: *Starting volume*'s row, range and note are unchanged; its
  history gains this record.

## As built (2026-12-05)

- **Core** (`fix-start-level`): `start_guard.py` has two kinds of hold. The
  *quiet* one (C2) for every hand-over in `hand_level_to`; the *answering*
  one (2026-10-05) stays for Bluetooth's phone and a restart. `_close_hold`
  makes C3's tell, through the renderer as the hand-over does (the DAC is
  not written). C4's rounding is `StartGuard.rounding`. A renderer's own
  echo of the level (within a point) is agreement too and does not use up
  the one rounding: the phone's comes after it.
- **`welcome`** says `start_held: true` beside `app_level: true` (AirPlay).
- **Spotify Soloist 0.1.6** (`app-level`, not released): reads `start_held`,
  holds nothing, no longer declares `app_level`. Numbered 0.1.6 because
  sofapi had ADR-0193's 0.1.5 (never released), and the core refuses the
  same version again; to this plugin ADR-0193's preview core, which said
  `app_level` only, is an older one, with 0.1.4's holds.
- **On sofapi** 2026-12-05 21:24, at George's word: the preview
  `preview-room-lyrion` ee115c2d (this and ADR-0162's margin) and Soloist
  0.1.6; the core up after its restarts, none counted.
- **Tried by George on sofapi 2026-12-06** (the log read for times and
  levels only): four takeovers, each starting at the level playing (60, or
  the level below it), nothing the phone sent in the first seconds followed,
  his presses after them followed; he found the volume fine. One fault: the
  closing tell (C3) came 15 s after the hand-over, not 3 s after the tell.
  Armed while the renderer was not yet told, `_close_hold` slept the whole
  untold time (`UNTOLD_MAX_S`) and was not woken by the tell. Harmless both
  times - the app already showed what played - but for 12 s the app could
  show another level. Fixed on `fix-start-level` (601d6b9d):
  `StartGuard.wait_over` wakes at least every `HOLD_S` and reads the end
  again; the tell's own window for rounding is recorded before it is sent,
  as its echo came back 75 ms later, first.
  On sofapi from 14:14 (preview 35984810): at 18:39:00 the closing tell
  came 3.1 s after the takeover, as meant.

