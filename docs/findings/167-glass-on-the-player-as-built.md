# Finding 167 — Glass on the player as built: about a quarter of the visualiser's cost at 44.1 kHz, half at 192, a quarter of the memory

**Date:** 2026-12-09. **For:** ADR-0195 (Phase 41), acceptance 3 and 4.

## Scope

- **Device:** sofapi (Pi 4, 1280 × 800 panel), the shipped `ondemand`
  governor, nothing playing. Before: the release's engine (gexis-system
  1.17.0+git22, the driver with PeppyMeter and PeppySpectrum, peppyalsa).
  After: the preview of `ph-glass` (gexis-core 1.21.0+git6, gexis-system
  1.21.0+git5, gexis-glass 0.11.80-2, the new 1280 × 800 pack).
- **The same skin both times:** `107G5_Pioneer S+M` (meters and spectrum),
  the one the device's own settings name (*VU meters + spectrum*, rotation
  per track, *Smooth*); nothing was set for the measurement.
- **The same signal:** pink noise with a slow tremolo, 44.1 kHz S16 and
  192 kHz S32, paced at real time by a script and played with `aplay`
  through a private ALSA configuration into the `null` sink - through
  peppyalsa (`type meter`, the player's own FIFOs) before, evotap in-line
  after. Nothing reached the speakers.
- **Shown as the core shows it:** the screen's flag, then `wlrctl`
  full screen and focus. The core's own route lowers the screen at once
  when nothing has played for `viz_stop`, which is why it was not used.
- **Measured:** each process's user and system time over 60 s after 10 s
  to settle, as % of one core; resident memory. One run each.
- **Not measured:** ShelvesPi and the other sizes; other skins; a turning
  skin; real music through Lyrion; the GPU; power; the `performance`
  governor (Finding 133's method pinned it).

## Results

### 1. The visualiser's processes, % of one core

| | 44.1 kHz before | 44.1 kHz Glass | 192 kHz before | 192 kHz Glass |
|---|---|---|---|---|
| Drawing (driver / Glass) | 22.0 | 3.0 | 22.9 | 2.6 |
| Glass's host | - | 0.8 | - | 0.8 |
| The tap (in the playing process) | 0.7 | 2.1 | 2.0 | 8.5 |
| labwc | 3.2 | 1.6 | 3.5 | 1.3 |
| **Sum** | **25.9** | **7.5** | **28.4** | **13.2** |
| The meter service | 2.0 | 1.9 | 2.1 | 2.0 |

The tap's figure is the `aplay` process with the tap in it, its own copy
included. evotap measured at the bank this skin asks for: 32 bands, two
channels, log scale (`/dev/shm/evotap.demand`).

### 2. Memory

The driver 408 MB both times; Glass 96 MB at 44.1 kHz, 94 MB at 192 kHz.

### 3. Glass with no signal

The same skin with nothing feeding a ring: Glass 0.7 %, labwc 0.0 %. With
the signal Glass and labwc rose to 3.0 % and 1.6 %, so the needles and bars
moved in the runs above. The host polls at 10 Hz: 0.8-0.9 % in every run.

### 4. Byte for byte, the player's own evotap

The arm64 `libevotap.so` installed, in-line (`type evotap`) into a `file`
sink, against the same chain with `type copy`, random bytes paced at real
time with mmap writes: identical, and the input intact at the start of the
output, in S16_LE 44.1 kHz, S24_3LE 96 kHz, S32_LE 192 and 176.4 kHz,
DSD_U32_BE 88.2 kHz and DSD_U8 352.8 kHz. The same on R2D2 with the x64
build, plain writes too. Not tested: the end of a stream against a real
card (Findings 003 and 004); the real card's own path beyond opening it -
two seconds of zeros played to `pcm.output` opened the DAC through evotap
and its ring appeared.

### 5. Glass's start and stop under the host

On the flag Glass started on the skin the settings name, its window was
raised, and it left within two seconds of the flag going down. The core,
the meter service and `gexis-peppy` stayed up through the install and the
runs (NRestarts 0, no Traceback).

## What this says

- **Cheaper at matched work, its tap included**, at both rates (acceptance
  3): a quarter of the sum at 44.1 kHz, under half at 192 kHz, a quarter of
  the memory - on this skin and this device.
- **The tap is the one part that costs more**: 2.1 against 0.7 % at
  44.1 kHz, 8.5 against 2.0 % at 192 kHz, in the playing process. Glass's
  drawing saves far more than that.
- **Acceptance 4 holds for the tap itself**, six formats byte for byte on
  the player's own build; the end of a stream on a real card is not shown.
