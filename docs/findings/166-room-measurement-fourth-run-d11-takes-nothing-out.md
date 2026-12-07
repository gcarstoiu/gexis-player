# Finding 166 — The fourth run on sofapi: the bass as on 25 November; the check takes nothing out, and two places still come out further above the bass

**Date:** 2026-12-04. **For:** Phase 37's acceptance 4, on George's fourth
full run: the first with ADR-0187 D11 (the check takes out a correction
that makes it worse) and with the check playing lower only where it must
(ADR-0187, 2026-11-25).

## Scope

- **Device:** sofapi, Raspberry Pi 4, on the preview `preview-soloist`
  (gexis-core 1.19.0+git40.2ac2001; its room code is the same as
  `ph-room-measurement` today). The UMIK-1 with its 90° file, the SMSL USB
  DAC with its PCM filter *Sharp roll-off*.
- **The run:** *Check the speakers* on its own, kept; minutes later
  *Measure the room* (the level and the speaker check again, five
  positions placed by eye, the check at five places placed again), kept.
  Two sweeps per speaker at each, after their timing marks; at the
  check's head two of both together (D4).
- **The level:** 60 dB at the seat, the aim, at −13 dBFS, both times.
- **Sources:** the core's log lines (times and numbers) and the
  measurement as kept in the history (`20261204-102444-room`), each
  position's curve before and as checked among it. The judging was redone
  off the player with the branch's own `room_dsp`; it reproduces the log.
- **Not covered:**
  - one room and one run;
  - nothing heard;
  - why this design has fewer corrections above the bass than 25
    November's (three on the left against five);
  - why the room's noise read 27 dB at the run's start, against 19 dB in
    the speaker check three minutes earlier.

## Results

**Time** (from the core's log):

| Part | From - to | Time | Sweeps |
|---|---|---|---|
| *Check the speakers* on its own | 10:01:03 - 10:03:27 | 2 min 24 s | timing sweeps at 2 places |
| *Measure the room*: the level and the speaker check again | 10:03:34 - 10:05:35 | 2 min 0 s | timing sweeps at 2 places |
| Five positions, from the check's last reading (its list and the move back included) | 10:05:35 - 10:14:20 | 8 min 45 s | 20 |
| Working out the correction | 10:14:20 - 10:14:36 | 16 s | - |
| The check, from the correction's screen | 10:14:36 - 10:23:59 | 9 min 23 s | 22 |
| Working out the check | 10:23:59 - 10:24:11 | 12 s | - |

*Measure the room* took 21 min 10 s from taking the device to *Keep it*
(Finding 160: 22 min 4 s). A set of two sweeps took about 26.5 s.
- **The two pauses:** after the last sweep, the dips took 3.5 s and the
  ringing about 6 s per speaker; after the check's last sweep, the ringing
  about 5.8 s per speaker. The core does this work on its event loop (read
  from the code), so nothing on the phone or the panel can change
  meanwhile; George saw the screen stand still both times.
- **The check played two sweeps a set:** 22 sweeps in 9 min 23 s, against
  44 in 12 min 50 s on 25 November.

**The speaker check, twice within three minutes** (the microphone moved
back to the head by eye in between):

| | Right against left | Level, right | Readings |
|---|---|---|---|
| On its own, 10:01 | +10.5 cm (0.31 ms) | −2.93 dB | −2.92, −2.95 |
| In the room run, 10:04 | +13.4 cm (0.39 ms) | −1.78 dB | −1.76, −1.80 |

- Each check's readings agreed within 0.05 dB; the two checks differ by
  2.9 cm and 1.15 dB (Finding 159: 0.9 dB, the head placed again).
- **ADR-0188 C4's guard:** from the first to the second, a pair adding in
  phase moves at most 0.56 dB in the bass (the delay 0.02, the level
  0.55), under the 1 dB that marks a measurement stale.
- The same polarity both times; left and right the right way round.
- **The noise and the points judged:** the room's noise 27 dB at the
  run's level step (19 dB in the check on its own); 71-72 of 88 points
  judged in every set, against 80-85 on 25 November; the left's 20-22 Hz
  left uncorrected. No set repeated; the closest two sweeps 0.0-1.2 dB
  apart.

**The bass:**
- **Cuts, the same on both speakers:** 42.5 Hz −3.5 dB, 46.4 Hz −12.0 dB,
  57.1 Hz −3.8 dB. Finding 160's: 42.7 −3.4, 46.4 −12.0, 56.9 −4.1.
- **Both speakers, from 30 to 250 Hz** (the five places, the head counted
  as half, before and as checked): the highest point over the target fell
  from 12.7 to 1.1 dB, and the rms over it from 4.03 to 0.23 dB (Finding
  160: 12.7 to 0.9, and 4.05 to 0.18).
  - Place 4, 30 cm in front of the head, keeps a peak 5.1 dB over the
    target at 233 Hz, above the cuts; the others stay within 1.3-1.8 dB.
- **Each speaker alone**, 30-250 Hz: the left's highest point over the
  target from 11.0 to 1.5 dB, the right's from 11.9 to 5.9 dB (at 67 Hz).
  Finding 160: 10.9 to 1.4, and 11.5 to 4.9.

**The ringing at the head** (the level 0.2 s after the arrival against
the first 50 ms, before → after as checked):

| Band | Left | Right |
|---|---|---|
| 31.5 Hz | −28.3 → −32.0 dB | **−9.4 → −11.4 dB** |
| 40 Hz | −25.3 → −44.0 dB | −22.4 → −25.9 dB |
| 50 Hz | −21.8 → −47.8 dB | −18.6 → −39.4 dB |
| 63 Hz | −32.0 → −34.6 dB | −29.5 → −31.4 dB |

- The 40 Hz decay lengthens again (0.81 → 1.10 s left, 0.91 → 1.14 s
  right) while its level at 0.2 s falls. The right's 31.5 Hz, with no cut,
  still holds −11 dB at 0.2 s.

**Above the bass** (300 Hz to 14 kHz, each speaker against its own
target, at 1/3 octave):

| Speaker | Corrections (Hz, dB) | Within, as the result shows | rms, the head as half |
|---|---|---|---|
| Left | 250 +2.6, 359 −3.0, 503 +2.3 | 3.0 → 1.5 dB | 0.83 → 0.56 dB |
| Right | 250 +2.3, 327 −3.0, 540 +3.0, 891 −3.0, 1573 +1.9 | 4.0 → 2.5 dB | 1.75 → 0.90 dB |

- **Each place**, rms: the left 0.98-1.74 → 0.94-1.48 dB, places 3 and 5
  a little higher; the right 1.49-2.29 → 1.17-1.68 dB, place 3 level.
- **The result's *within* compares two averages:** the before counts the
  head as half, the after (as checked) weighs the five places alike. With
  the head as half both times, the right's is 4.0 → 3.0 dB; the left's is
  unchanged.

**D11: nothing taken out.** For each correction, the five places' gap
from the target at its frequency, the head counting as much as the other
four (C13), before, as checked, and as checked without it:

| Correction | Before | With it | Without it |
|---|---|---|---|
| Left 250 Hz +2.6 | 2.78 | 1.57 | 3.35 dB |
| Left 359 Hz −3.0 | 2.53 | 0.95 | 3.72 dB |
| Left 503 Hz +2.3 | 2.35 | 1.53 | 2.92 dB |
| Right 250 Hz +2.3 | 3.47 | 2.21 | 3.74 dB |
| Right 327 Hz −3.0 | 2.59 | 2.34 | 4.68 dB |
| Right 540 Hz +3.0 | 4.29 | 1.66 | 4.20 dB |
| Right 891 Hz −3.0 | 2.87 | 1.23 | 3.45 dB |
| Right 1573 Hz +1.9 | 2.66 | 1.96 | 3.02 dB |

Taking any one out would have left the weighted gap 1.1-2.8 dB further
from the target; D11 takes one out only when that brings it 0.1 dB
closer.

**Yet two places came out further than the guard** (1 dB), kept as the
measurement's *worse* (places 3 and 4):
- **Place 4, the left at 250 Hz, by 2.1 dB:** it stood on the target
  there (0.2 dB at 1/3 octave), and the raise lifted it about 2 dB over,
  while it brought the head from 3.1 to 1.7 dB and place 2 from 3.3 to
  0.4 dB.
- **Place 3, the right at 1573 Hz, by 1.7 dB:** 0.1 → 1.8 dB, while the
  head went from 4.2 to 3.1 dB and place 5 from 3.0 to 0.4 dB.
- **Place 4, the right at 250 Hz, by 1.3 dB** (3.7 → 5.1 dB): logged,
  not shown, as the result shows each place's largest.
- **Read two ways at 250 Hz:** both raises sit on the bass's limit, so the
  guard reads them on the finer curve, as in the bass, while D11 reads
  every correction above the bass at 1/3 octave.

**The dips left** (D8): 190 Hz, 8.1 dB under, a wall (the left speaker,
0.45 m); 151 Hz, 5.6 dB, no cause named.

**D4 at the check's head**, the two speakers added against the two played
together, at most (rms): 0.24 dB (0.11) from 30 to 250 Hz, 0.21 dB (0.10)
to 1.6 kHz, 0.50 dB (0.27) from 2 to 5 kHz; Finding 160: 0.20, 0.21 and
0.79 dB.

## What it means

- **Acceptance 4 is not met as written.** It asks that every change be
  kept only where the check shows the places closer and none worse. Every
  correction brought the five places closer on average, in the bass and
  above it, but two places came out 1.7 and 2.1 dB further than before,
  past the 1 dB guard. On D11's own terms the run is as intended: no
  correction made the weighted gap worse, so nothing was taken out.
- **The question for George:** which counts for acceptance 4 - the
  places' average, the head as half (D11, as built), or no place worse
  than the guard (the acceptance's words). Here, raises lifted one place
  30-40 cm from the head past the target while bringing the head and
  another place closer.
- **The bass came out as on 23 and 25 November:** the cuts within 0.3 dB,
  the pair's highest point within about 1 dB of the target, the 50 Hz
  ringing 20-26 dB lower at 0.2 s.
- **The speaker check repeats within its own guard:** run again three
  minutes later, the microphone placed again by eye, it moved the pair in
  the bass by 0.56 dB, under the 1 dB that marks a correction stale. The
  second check added two minutes and changed nothing that matters to the
  bass.
- **The check's two sweeps a set held:** half the sweeps of 25 November,
  3 min 27 s shorter, the closest sweeps still within 1.2 dB. The points
  judged fell to 71-72 of 88 in the run and the check alike, with the
  noise 7-8 dB higher at the run's start than in the check on its own and
  on 25 November; why it was higher is not known.
