# ADR-0197 — Balance and a fuller equaliser

**Status:** **Proposed** 2026-12-13 (Claude, from Phase 42's investigation;
G1-G7 are George's, put to him one at a time with mock-ups of each change).
**Amends:** [ADR-0162](0162-a-simple-equaliser.md) (a second kind of setting;
the stage in the path for balance, loudness and crossfeed). Phase 42
(`ph-eq-balance`).

## Context

- **The stage** (ADR-0162 D1, as built): CamillaDSP 4.1.3 on the ALSA
  loopback, driven by the core over its websocket. It holds a `Volume` filter
  on fader Aux1 that lowers the music by the headroom; ten `Peaking` filters
  (31 Hz-16 kHz, Q √2, ±12 dB in 1 dB steps) on both channels; then, for
  each speaker, room correction's `Delay`, `Gain` (the louder speaker turned
  down, ADR-0187 D2) and fourteen `Peaking` slots (ADR-0175, ADR-0177). Only
  values change while music plays; the pipeline's shape stays (Finding 138:
  a rebuilt filter clicks).
- **In the path** while the equaliser or room correction is on for the
  output; off, bit-perfect (D5). Native DSD goes past it (C8).
- **Its measured costs:** ten bands 2.3 % of one core at 44.1 kHz and 4.9 %
  at 192 kHz (Finding 138); about 45 ms held (ADR-0166 D7); 12-24 ms off a
  stream's start at each change of rate or resume (C2); about 60 ms at a
  stop of the loopback, go-librespot's seeks among them, and Squeezelite's
  change of rate at once refused 2 in 10 (Finding 164).
- **Headroom:** the curve's highest point at the worst rate, rounded up to
  0.5 dB, and the 3 dB margin (`eq_margin`); the volume gives it back after
  the stage (D3 as amended). The volume control is the card's own, the
  software stage, or none (Fixed).
- **Outputs:** a DAC board, HDMI, a USB DAC, optical through the tested
  adapter, the Pi's 3.5 mm jack.
- **The Roadmap** (the review of Volumio's and moOde's requests, 2026-12-03):
  *Balance* Should; *A fuller equaliser* Could - free bands, shelves, each
  channel on its own, headphone profiles, crossfeed, loudness following the
  volume. George made both one phase on 2026-12-13.

**Read on 2026-12-13** (CamillaDSP at its v4.1.3 tag, docs and source; the
notes and their sources in `~/projects/scratch/ph42/research.md`, not
committed):

- A `Biquad`'s frequency, Q, gain or subtype changes at a chunk boundary
  and keeps the filter's state. A mixer change, a pipeline change and a
  change of filter type rebuild the whole pipeline. `Gain` steps; only
  `Volume` filters and faders ramp. Four Aux faders and Main.
- 5.0's changelog (beta 3, 2026-12-07): a biquad changed on the fly "no
  longer produces a loud transient", worst for a 25 Hz highpass - so 4.1.3
  can.
- `Loudness`: two fixed shelves (70 Hz and 3.5 kHz), boosts of up to 20 dB
  (10 by default), none at `reference_level`, all of it 20 dB below. It
  follows an Aux fader carrying no `Volume` filter only through
  `SetFaderExternalVolume`. With the volume after CamillaDSP its README
  advises `attenuate_mid`, which cuts the middle by the larger boost.
- Balance elsewhere: the far side turned down, the centre unity, no pan law
  (Android, PulseAudio, Sonos). Android and PulseAudio reach silence;
  receivers stop at 10-12 dB (Yamaha ±10 dB in 0.5 dB steps); FusionDSP
  0 to −20 dB in 0.5 dB steps.
- Crossfeed, bs2b: a first-order lowpass on the cross path and a shelf on
  the direct one, no delay line; presets 700 Hz/4.5 dB, 700/6.0 (Chu Moy)
  and 650/9.5 (Jan Meier, the lightest). In CamillaDSP: a mixer from two
  channels to four, filters, and a mixer back to two.
- AutoEQ: its code is MIT; its author says the licence was meant for the
  code, calls use of the data a grey area and cannot grant rights to the
  measurements (issues #790, #1101). OPRA (Roon Labs): the data CC BY-SA
  4.0, one-way compatible with GPL-3.0, 12,594 profiles, all but three of
  ten bands or fewer; attribution rules (its logo, description and link;
  each profile's maker credited above OPRA); open-source players fetch
  `database_v1.jsonl` from its server.
- Editors elsewhere: WiiM 10 bands, a graph and fields, Stereo or L/R;
  FusionDSP up to 50, each band L, R or both, AutoEQ list and text import;
  moOde 12 peaking bands in rows.

## The choices (George's)

The mock-ups show the recommendations (made-up data only). Recommended
first.

- **G1 — Where balance acts.** A: in the stage, a ramped level on each
  speaker - every output and volume type, Fixed included; it keeps the stage
  in the path while off centre (not bit-perfect; the stage's start and seek
  gaps). B: at the volume control, each side's volume apart - bit-perfect
  with a card's own volume, none under Fixed, new risk in the volume code
  every source shares.
- **G2 — How far, and where.** A: up to 12 dB quieter on one side, 0.5 dB
  steps, snapping to the centre; *Settings → Audio*, kept for each output.
  B: to silence at the end.
- **G3 — Free bands beside the ten.** A: a second kind of setting - the
  presets and today's editor unchanged; one of the owner's can be
  parametric, up to 12 bands, peak, low shelf or high shelf, 10 Hz-20 kHz,
  ±20 dB (796 of OPRA's 12,594 profiles have a band past ±12 dB, none past
  ±21; FusionDSP ±20, moOde ±24); *Make parametric* keeps the sound;
  headphone profiles land there.
  B: the ten bands made movable.
- **G4 — Each channel on its own.** A: parametric settings only, *Both ·
  Left · Right*. B: every setting.
- **G5 — Loudness's room.** A: the boost's room taken where the volume has
  room to give back - nothing changes at high volume, low volumes keep their
  level. B: `attenuate_mid` - simpler, never clips, low volumes up to 10 dB
  quieter at full effect. Either: a switch in *Settings → Audio*, kept for
  each output, not offered under Fixed; its strength and reference Claude's,
  tuned by George's ear.
- **G6 — Headphone profiles.** A: OPRA, fetched from its server while the
  owner searches, credited as its rules ask. B: AutoEQ fetched directly
  (data licence a grey area by its author's word). C: no catalogue, an
  Equalizer APO text file from the phone (possible beside A).
- **G7 — Crossfeed.** A: Off, Light, Medium, Strong (bs2b's three), on
  every output, off by default. B: on or off, one strength, the 3.5 mm jack
  only.

## Claude's (technical), shown to George after the build

- The pipeline's shape fixed: twelve slots on each side hold the ten bands
  or a parametric setting, so a change of setting changes values only.
- Balance on Aux2 and Aux3 (a `Volume` filter on each speaker, ramped);
  loudness on Aux4 through `SetFaderExternalVolume`, from the player's level
  in dB; crossfeed's mixers in the pipeline only while it is on (turning it
  on or off rebuilds the stage: a moment of silence, timed).
- Headroom from the true curve of every filter, shelves included, on each
  side; a profile's preamp line not used.
- The stage in the path while any part is in use; with the equaliser off and
  balance set, the editor says *Off*, not *bit-perfect*.
- The routes *internal* until the phase closes (ADR-0162 C16).

## Settings (ADR-0022)

Proposed once G1-G7 are decided, appended only after George confirms:
balance, loudness and crossfeed, each kept for each output; the owner's
settings gaining a kind and, when parametric, each side's bands.

## Measured before it is called done

- No click when a band's frequency, width or type moves under music (if
  4.1.3 clicks: small steps, or CamillaDSP 5.0); none when balance, loudness
  or crossfeed's strength changes; crossfeed on and off timed.
- The cost with twelve bands a side, crossfeed and loudness, at 44.1 and
  192 kHz, with the visualiser.
- Nothing clipped through the loudest setting with test tones at −1 dBFS;
  each side's level through the card at each step of balance.
