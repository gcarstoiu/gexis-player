# Finding 169 — Balance and a fuller equaliser, measured on a player

**Date:** 2026-12-13. **For:** Phase 42 (`ph-eq-balance`), ADR-0197's
*Measured before it is called done*: clicks, cost, clipping, each side's
level, before the phase is called done.

## Scope

- **Device:** sofapi (Pi 4, 4 GB) with the phase's preview (core
  `1.22.1+git13.30c00aa`), nothing playing, no room run, no update.
- **Silent:** a second CamillaDSP - the player's own 4.1.3 binary
  (`gexis-camilladsp 4.1.3-2`), on another port - read the test signal from
  its standard input, fed by a script at the stream's own pace, and wrote
  what it played to a file. Nothing reached a card or a loopback (the
  player's three loopbacks are the stage's, multiroom's and Roon's).
- **Its configuration** was the installed core's (`camilla_config`), only
  the devices swapped; the changes were the engine's own messages
  (`PatchConfig`, `SetFaderVolume`, `SetFaderExternalVolume`,
  `SetConfigJson`), sent by the script.
- **Signals:** a 1 kHz sine at −20 dBFS in both channels (100 Hz for one
  run), S32_LE at 44.1 kHz; a sweep 10 Hz-20 kHz at −1 dBFS over 8 s at
  44.1 and 192 kHz. A click is read as Finding 138 did: the output above
  3 kHz, where a clean tone has nothing, in 10 ms windows, its highest and
  how many windows pass −60 dBFS.
- **The stage under test:** twelve bands a side, every type (a low shelf,
  ten peaks, a high shelf), the moved band a peak at 1 kHz, +6 dB, Q 2; for
  the cost, room correction's every slot in use, loudness, crossfeed
  *Strong*, balance −3 dB and the sides different.
- **Not tested:** the real card, rate adjust and the DAC's clock; music
  (tones only); any judgement by ear (loudness's values are still to be
  tuned by ear); the visualiser running beside it; rates other than 44.1
  and 192 kHz; the engine itself driving the stage - the duck, the parts
  and the start below were measured as the script's sequences, then built
  into the engine to send the same, which its tests check.

## Results

1. **It costs little more.** CamillaDSP's CPU over 15 s, as a share of one
   core (`/proc/<pid>/stat`):

   | Rate | Ten bands (room correction idle) | Everything at once |
   |---|---|---|
   | 44.1 kHz | 2.6 % | 3.0 % |
   | 192 kHz | 9.6 % | 11.4 % |

   Its own processing load at most 3.7 % and 17.9 %; nothing clipped,
   nothing refused.
2. **Small moves do not click; a jump does, even with the filter's state
   kept.** Highest above 3 kHz, against the tone at about −24 dBFS:

   | Change | Highest | Windows > −60 |
   |---|---|---|
   | Nothing moved | −120.1 dBFS | 0 |
   | Frequency 500 Hz-2 kHz by semitones every 30 ms (and every 10 ms) | −79.2 (−79.4) | 0 |
   | Gain −20 to +20 dB by 0.5 dB | −70.8 | 0 |
   | Width Q 0.5-8 by a sixth of an octave | −78.5 | 0 |
   | Frequency and gain together (a finger on the graph) | −65.9 | 0 |
   | A 100 Hz band, Q 4, +10 dB, 50-200 Hz, under a 100 Hz tone | −104.7 | 0 |
   | Balance ±12 dB by 0.5 dB; loudness's level by 0.5 dB | −113.7; −65.7 | 0 |
   | One jump: a third of an octave / half / one / two octaves | −71.0 / −63.6 / −54.3 / −36.1 | 0 / 0 / 6 / 12 |
   | One jump: 2 / 3 / 6 / 12 dB | −67.0 / −63.9 / −59.1 / −55.2 | 0 / 0 / 2 / 6 |
   | One jump: Q ×1.4 / ×2 / ×4 | −79.4 / −76.4 / −71.0 | 0 |
   | A band's type (peak, low shelf, high shelf) | −36.3 | 32 |
   | Another preset (Flat-Rock; Rock-Classical) | −43.1; −40.5 | 12; 12 |
   | Make parametric (Rock's bands to other slots); a band taken out | −39.3; −41.6 | 12; 12 |
   | Loudness on and off | −38.5 | 24 |
   | Crossfeed's strength | −51.9 | 14 |
   | Crossfeed on and off (the pipeline built again) | −33.4 | 14 |

   CamillaDSP did not build its Loudness filter again on a `PatchConfig`
   (its log: 42 creations, the 15 starts and 6 rebuilds, two channels each),
   so loudness's click is its shelves' jump, not lost state. Choosing a
   preset clicked before this phase too.
3. **Under a duck, nothing.** The headroom fader 60 dB down over its 200 ms
   ramp, the change, the fader back: every step above at −88 to −97 dBFS,
   no window past −80; the sound below −20 dB of its level for 300-340 ms.
   Crossfeed's rebuild under it: its new `Volume` filters began where the
   faders were (down), and ramped up.
4. **The loudest settings clipped at a stream's start, and only there.** A
   sweep at −1 dBFS through seven settings (ten bands all +12; twelve free
   bands at +20 across the range; bands stacked to +60 dB at 60 Hz; one
   side only; loudness alone at full boost; with loudness and crossfeed
   *Strong*): CamillaDSP clipped 682-23,702 samples in each, all in the
   first 60 ms. A new `Volume` filter starts at 0 dB and ramps to its
   fader's level over 200 ms: the headroom was not there yet. On the
   player this is the first stream after CamillaDSP starts, and one after
   the headroom rose while nothing played. **Made with no ramp at the
   start**, and given its ramp back by a `PatchConfig` once CamillaDSP ran:
   no sample clipped in any of the 14 runs; peaks −4.0 to −5.1 dBFS (the
   3 dB margin and the rounding); the ramp read 200 ms after; a headroom
   change later still ramped (−121 dBFS).
5. **Balance is exact.** Each side's level at every 0.5 dB from −12 to +12,
   200 ms after its step's ramp: within 0.001 dB of the cut wanted, the
   other side untouched.
6. **Through the real core** (sofapi's own, nothing playing): Settings'
   *Balance*, *Crossfeed* and *Loudness* each reached the output's
   equaliser state and put the stage in the path (*kept by*), the row read
   the value back, and each was put back; the core did not restart.
7. **OPRA's list on the player:** 12,585 profiles, the first search 4.9 s
   (the download and its reading), the next 0.11 s; the kept copy 5.9 MB.
   Read in the core, the core grew from 242 to 363 MB and stayed there. The
   compact copy alone is 38 MB in a Python process and loads in 0.34 s;
   let go, its memory came back (47 to 11 MB).

## What changed

- `equaliser.stage_moves`: a band moves at once by up to a third of an
  octave, 2 dB and a doubling of its width; further, in up to four parts
  30 ms apart, under the most headroom any part needs; anything else is
  ducked (`eq_engine.DUCK_DB`).
- A stream starts with the three `Volume` filters unramped
  (`camilla_config(ramps=False)`); `eq_engine._ramps_on` gives the ramps
  back once CamillaDSP runs, and live changes wait for it.
- `headphones`: the download is read by `python -m gexis_core.headphones`,
  and the core lets the list go ten minutes after the last search.

The kit (`run.py`, `an.py`) is kept outside the repository.
