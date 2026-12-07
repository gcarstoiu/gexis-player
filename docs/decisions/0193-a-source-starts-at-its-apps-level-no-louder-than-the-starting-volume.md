# ADR-0193 — A source starts at its app's level, no louder than the starting volume

**Status:** **Accepted** 2026-12-04 (George decided D1-D2 the same day, after
a check of sofapi's log; C1-C7 are Claude's). **D1 superseded
2026-12-05 for every source but AirPlay, D2 and C5 superseded** by
[ADR-0194](0194-at-a-takeover-the-level-playing-leads-and-the-app-is-told.md)
(George: the level playing leads, and the app is told; AirPlay, which cannot
be told, keeps the sender's level, capped).
**Amends:** [ADR-0054](0054-one-curve-and-the-renderers-own-number.md) §5
(amended 2026-09-28: the level playing before, capped; and 2026-10-05: the
hold); [ADR-0190](0190-spotify-soloist-as-a-plugin.md) C3 and B8/B16 (the
plugin's own holds); `capabilities.volume_handed` in `PLUGIN-CONTRACT.md`.

## Context

George, on sofapi with Spotify Soloist: the starting volume should bring the
level down to 60 % only when the phone's is higher, leave a lower one as it
is, and do it as Spotify connects, not seconds later.

What the player does (ADR-0054 §5 as amended 2026-09-28): at a takeover it
hands Spotify the level already playing, capped at *Starting volume*, and
for a moment sets back whatever Spotify says instead. sofapi's core log (19
takeovers since 25 November, times and levels only) and the plugin's trace
of 2 December show:

- **The phone's level does not count.** It comes from Spotify's servers as
  the device's stored level, after the takeover: in the same second
  (2 December), 0.47 s and 1.96 s after (4 December); once a second
  *before* the device became active. The plugin sets back any other level
  for 1 s, a lower one too; the core's guard (3 s) follows a lower one.
- **Seconds of tug-of-war.** On 4 December at 10:25 Spotify sent 69 five
  times in 2.2 s and was set back to 60 each time (four by the plugin, one
  by the core); the phone's slider jumps until it settles.
- **The rule runs when the music starts**, not at the connection: 3 s apart
  in the trace (`device_changed` active, then `playing`).
- **A gap:** when the level before was already under the cap, the core arms
  no guard; only the plugin's 1 s holds. A level arriving after it (1.96 s
  on 4 December) would reach the DAC whatever it is, 100 % included.

The same setting covers every renderer *handed* its level: the player's own
Spotify, Spotify Soloist, AirPlay, and one private plugin. Roon is not
handed a level (`volume_handed` false).

## Decisions (George, 2026-12-04)

- **D1 — The app's level, capped.** A source starts at the level its app
  (the phone) has for the player, but no louder than *Starting volume*: at
  80 it comes down to 60, at 50 it stays at 50. The level that was playing
  before no longer counts (it did under the 2026-09-28 rule: the panel at
  30 and the phone at 50 started at 30). Over keeping the lowest of the
  three.
- **D2 — Every source handed its level**, not Spotify alone: one rule for
  the one setting.

## Claude's choices

- **C1 — At the takeover, in one step.** When the app's level is known as
  the source takes the device, the core sets the DAC to the lower of it and
  the cap at once (up or down) and hands the cap back only when the app's
  level was above it: the phone's slider moves once, or not at all.
- **C2 — Known later: never louder than the cap meanwhile.** When it is not
  yet known, the DAC comes down to the cap if it is above (as today) and the
  core waits up to 3 s for the source's first report, which is the app's
  level: the DAC goes to the lower of it and the cap, and the cap is handed
  back if it was above. Nothing in 3 s: the level playing, capped, is
  handed, as today. The guard is armed in every case, closing the gap.
- **C3 — One answer to a repeat.** For 3 s after the cap is handed back, a
  level above it is answered with the cap again; a lower one is followed;
  after that everything is followed (ADR-0054's hold, unchanged).
- **C4 — The contract, within version 1.** A plugin that can tell the app's
  level at a takeover declares `capabilities.app_level` and sends it with
  `acquire` (`app_volume: {value, steps}`) when it already has it, or as its
  first `volume` after. `welcome` carries `app_level: true` from a core that
  applies it; a plugin that does not see it keeps its old holds, so a new
  plugin on an older core is never louder than today. A plugin with
  `volume_handed` and no `app_level` (its level at a takeover is only a
  leftover, as the private plugin's) keeps today's rule.
- **C5 — Spotify Soloist** keeps the last level Soloist reported with its
  time, active or not, and sends it with `acquire` when it came at most 3 s
  before the device became active (the 2 December trace) or since; an older
  one may be another device's (B14), so the core waits for the next. Its
  own holds go while the core applies the app's level. Each level from the
  app is logged with its time from the takeover, numbers only.
- **C6 — AirPlay** sends the sender's level of the session (AirPlay sends it
  as the session opens, before play) and forgets it when the session ends.
- **C7 — The player's own Spotify receiver keeps today's rule** until its
  first level after a takeover is shown to be the phone's: go-librespot
  under `external_volume` reported a constant 100 at each session start
  (ADR-0054 §5, 2026-09-26). Shown on a player with Soloist off (George's
  call when), it joins D1 with `app_level`.

## Consequences

- When the app's level comes after the music starts, the level moves then,
  at most about 2 s in on sofapi's record; Spotify's servers decide when.
- A source whose app was quieter than the level playing before now starts
  louder than that level, up to the cap: D1.
- Spotify may still repeat its stored level after the cap is handed back;
  each repeat is answered once, by the core alone.
- The manual, the FAQ, `audio-path.md` and `PLUGIN-CONTRACT.md` follow.
  ADR-0022: the row is the same setting with the same range; its note
  (never louder than this, a lower level stays) holds for both rules and
  stays.
- Built in the core, Spotify Soloist and the AirPlay plugin; a preview on
  sofapi before any release.

## As built (2026-12-04)

- **Core** (`fix-start-level` 52c340ce): `start_level.py` decides the start
  (`start_value`) and keeps the app's level from `acquire` or from a report
  that comes before the takeover's volume step (`AppLevels`);
  `_start_at_app_level` and `_hand_if_app_silent` in the takeover. 3637
  core tests pass. **Beyond C2:** the hold is armed for every level handed,
  lowered or not, so the gap is closed for the player's own Spotify and the
  private plugin too (ADR-0054's hold as amended on 2026-10-05 said so; the
  code armed it only when lowering).
- **Spotify Soloist 0.1.5** (`app-level` 6f62e96) and **AirPlay 0.1.1**
  (`app-level` 9f10cfb), each as before on an older core. AirPlay is not yet
  tried with an Apple device (its *Limited testing* stands).
- **Core fix** (`fix-start-level` fb56a990): the first preview crash-looped
  on a name imported twice into `__main__` (Lesson 101); imported by name.
- **AirPlay 0.1.1 ships in 1.20.0 untried** (George, 2026-12-04, over
  trying it on guestpi first or keeping 0.1.0): released as
  `gcarstoiu/gexis-airplay` v0.1.1 and pinned on `airplay-0.1.1` (its
  asset in the inputs mirror); *Limited testing* stays. The core never
  lets it start above *Starting volume* whatever it sends.

## Tried on sofapi (2026-12-04)

George connected three times from his phone at 17:01, on the preview
`preview-room-lyrion` 1e25bdad with Soloist 0.1.5 (the core's and the
plugin's logs, levels and times only):

- **Phone at 100:** Spotify sent it 0.44 s before the takeover; the DAC went
  to 60 % in the same millisecond and 60 was handed back once (C1).
- **Phone at 6:** not known at the takeover; the level before (13 %) played
  until the phone's 6 came, 1.72 s in, and was followed (C2).
- **Phone at 81:** not known at the takeover; the DAC came down from 87 % to
  60 % at once; the phone's 81 came 1.59 s in and was answered with 60 once,
  not repeated (C2, C3). Before, Spotify and the player traded 69 and 60
  five times in 2.2 s.

**The level before stays until the app's level is known** (George, after the
try): no louder than *Starting volume*, over starting low or silent; the
first one or two seconds may be off by the difference, as Spotify's servers
decide when the phone's level comes.

**60 is not one of the phone's steps.** Every level the phone sent in that
day's log from 10:25 on was one of 16 steps of 6.25 % (69 in the morning's
repeats too), and each time 60 was handed back a 56 (step
9) followed 1.3-5 s later, at 10:25 and 14:25 too; none came when nothing
was handed back. The phone settles on the step below the cap and the core
follows it, lower being followed (C3): the phone and the player agree. Not
changed.
