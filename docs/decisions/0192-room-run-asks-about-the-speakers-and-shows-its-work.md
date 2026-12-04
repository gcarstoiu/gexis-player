# ADR-0192 — The room measurement asks whether the speakers changed, and shows its work after the sweeps

**Status:** **Accepted** 2026-12-04 (George decided D1-D3 from mock-ups and
[Finding 166](../findings/166-room-measurement-fourth-run-d11-takes-nothing-out.md);
C1-C7 are Claude's). Phase 37 (`ph-room-measurement`).
**Amends:** [ADR-0187](0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md)
D1 (the speaker check a step of every measurement) and D11's acceptance
(Phase 37's acceptance 4); [ADR-0188](0188-speakers-aligned-on-their-own.md)
C3 (the check alone, then the measurement).

## Context

George's fourth run (2026-12-04, Finding 166) raised two things:

1. He checked the speakers on their own, kept the result, and started
   *Measure the room* minutes later; the measurement checked them again
   (the level, the whistles at the head and at position 2: about two
   minutes), as ADR-0187 D1 built it. The second check moved the pair in
   the bass by 0.56 dB, under ADR-0188 C4's 1 dB.
2. After the last measuring sweep the screen stood still for about 16 s,
   and after the last check sweep for about 12 s. The core works out the
   correction, the ringing and the dips on its event loop, so nothing -
   the phone, the panel, the volume - is answered until it ends; the
   ringing alone takes about 6 s per speaker.

From a canvas of mock-ups (made-up numbers): for 1, A (asking) or B (a
20-second look at the head that stops only when something moved); for 2,
A (the parts ticked off), B (a bar on the last screen) or C (the result
filled in as it comes).

## Decisions (George, 2026-12-04)

- **D1 — The measurement asks (A).** When the speakers have been checked
  before, *Measure the room*'s first screen shows when, and what was set,
  and asks whether anything has changed since: *Nothing has changed*
  measures with the speakers as they are, without checking them; *Something
  has changed* checks them first, as today. Over B, the player looking for
  itself.
- **D2 — The work shown, its parts ticked off (A).** Right after the last
  sweep of the measurement and of the check, a screen named for the work -
  *Working out the correction*, *Comparing before and after* - lists its
  parts and ticks each as it is done. Over a bar on the last screen (B) and
  the result filled in as it comes (C).
- **D3 — Acceptance 4 counts the places on average** (from Finding 166):
  a correction is kept when the check shows the five places closer on
  average, the head as half (D11 as built), over no place being worse than
  the guard. Acceptance 4 is met on the fourth run.

## Claude's choices

- **C1 — When it asks:** when the output keeps a speaker alignment that
  read the speakers (a check on its own, or a measurement's), switched on or
  off. It shows the day and time of that check, the delay, the level and
  the wiring, as drawn; *Nothing has changed* is chosen when the screen
  opens. Never checked, or nothing read: no question, the check as today.
- **C2 — *Nothing has changed*:** the run puts the kept alignment's delay
  and level on the stage, as if its check had just found them, and goes
  from the level to the five positions; four steps (the microphone, the
  level, the positions, the result). Keeping the measurement keeps that
  alignment with it and switches it on (ADR-0188 C1). `POST
  /room-correction/run` takes `speakers: "kept"`; without it, as before.
- **C3 — The times said:** about 18 minutes without the check, about 20
  with it (Finding 166: the check and its moves about two of the run's 21).
- **C4 — The parts:** after the measurement, the bass for both speakers,
  each speaker above the bass, how long the bass rings, the dips a cut
  cannot fill; after the check, each correction judged (D11), the ringing
  now, where a place is further from the target. A part done carries a
  short note (how many cuts, how many taken out). The run's state gains a
  step `working` with its parts, each `done`, `now` or `next`; the panel's
  running screen shows the same heading. *Cancel* stays. The time in all,
  under the list, from sofapi once built.
- **C5 — Off the event loop:** each part runs in a worker thread, one after
  another, the state published between them. A cancel ends the run at once;
  a part already running finishes in its thread and is thrown away.
- **C6 — The ringing faster:** each band filtered once and reused for its
  decay, and the bass bands worked on a signal decimated for the bass. The
  results stay those of today's code within 0.1 dB, tested against it.
- **C7 — The result's after weighs the places as the before does** (the
  head as half). Finding 166 found it a plain average, so the result's
  *within* compared two different averages (the right's 4.0 → 2.5 dB, 4.0
  → 3.0 dB weighed alike).

## Consequences

- A speaker that moved without anyone saying so is measured with the old
  alignment: the correction still fits what plays (its sweeps were made
  with that alignment), but the alignment is no longer the best. *Check the
  speakers* on the room page is the remedy.
- The manual's room correction section, the technical guide (`audio-path.md`,
  `api.md`, `ui.md`) and the API follow.
- ADR-0022's inventory: nothing new to switch; the question is asked at each
  measurement.
- Not covered: the bars' screens, which have no measurement flow.

## As built (2026-12-04, `ph-room-measurement` f353fca7)

- **The question** on *Before* (`RoomFlow.svelte`): the card as drawn (1A),
  its pills from the alignment kept (`keptFacts`), the time from the
  alignment's history entry (`GET /room-correction`'s `speakers.time`, null
  when none). *A quiet room* says about 18 or 20 minutes as chosen. The room
  page's *Measure the room* line says about 18, or 20 if the speakers
  changed.
- **The run** (`Run(kept=...)`, `_use_kept`): no `timing`, `ready` or
  `setup` step; the first move is position 1 with the microphone already
  there (*Position 1, where your head is*); the state carries `kept`, and
  the crumb counts four steps.
- **The work** (`Run._work_out`, `_compare`): the parts in the order
  drawn, each `asyncio.to_thread`; the ringing marks which speaker it is
  on. **Departure:** no time in all under the list until it is measured on
  sofapi.
- **C6:** the convolution behind the decay's envelope was most of the cost;
  a running sum and one transform per response gave the same numbers
  (compared on made-up responses: no difference) about six times faster
  (0.34 → 0.055 s on R2D2), so no decimation was needed.
