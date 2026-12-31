# ADR-0197 — Balance and a fuller equaliser

**Status:** **Accepted** 2026-12-13 (George took the recommendation on each
of G1-G7 the same day, G3 at ±20 dB; the choices after these are Claude's,
by his word, shown to him at the end of the build: C1-C17 below). Proposed
the same day from Phase 42's investigation. **Built** 2026-12-13 on
`ph-eq-balance`; on sofapi as a preview and measured the same evening.
**Amended** 2026-12-14 (George, G8): loudness's start and strength are
settings. **Amended** 2026-12-15 (George, G9): a Loudness switch beside
the equaliser's and room correction's quick controls; the same day (G10)
a slider from Off to 10 dB in its place, and (G11) Balance names room
correction's level match. **Amended** 2026-12-16 (George, G12): loudness's
strength up to 20 dB. **Amended** 2026-12-31 (George, G13-G15): loudness
follows the hearing curves.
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

The mock-ups showed the recommendations (made-up data only). Recommended
first. **Decided 2026-12-13 (George): A on each.** After the decision was
put, the industry's practice for each was laid beside it (the research
notes); it changed G3's range from ±12 to ±20 dB, since 796 of OPRA's
12,594 profiles have a band past ±12. George also handed the choices from
here on to Claude, to be shown to him at the end of the build.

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

## Claude's (technical), as proposed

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

## Built (2026-12-13)

On `ph-eq-balance` from `next`: `equaliser.py` (free bands, each side,
balance, loudness, crossfeed, the stage for an output, its headroom and
CamillaDSP's configuration), `eq_engine.py` (the live changes, the level for
loudness), `eq_control.py` (the routes' operations, the stage in the path),
`headphones.py` (OPRA's list), the routes `/equaliser/headphones`, the
Settings rows; `EqParametric.svelte`, the editor, the headphone sheet and
Balance's sheet on the panel, the bars and the phone. Core suite and the UI
build green; the screens checked with made-up data at 1280 × 800, 1280 ×
400, 1850 × 400 and the phone. Not yet on a player: nothing of it has made
a sound.

### Claude's choices (by George's word, shown to him at the end)

- **C1 - The stage's shape is fixed**: twelve `Biquad` slots a side
  (`band_l_1` … `band_r_12`); ten bands fill the first ten of both sides, a
  parametric setting each side's own; a spare slot is a Peaking filter at
  0 dB. A change of setting, kind or band changes values only.
- **C2 - The faders**: the headroom on Aux1 as before; balance a `Volume`
  filter on each side on Aux2 and Aux3, ramped over 200 ms; loudness on Aux4
  through `SetFaderExternalVolume`, sent only while loudness is on, so a
  volume moved without it sends CamillaDSP nothing.
- **C3 - The order in the stage**: headroom, bands, room correction,
  loudness, crossfeed, then balance last, so it sets what each speaker or
  ear finally gets.
- **C4 - The stage in the path** while any part is in use
  (`OutputEq.stage_wanted`); loudness does not count under Fixed volume.
  With the equaliser off and the stage kept, the editor says *Off* (not
  *bit-perfect*) and its note names what is in use.
- **C5 - Balance, Loudness and Crossfeed are Settings → Audio rows** whose
  values are the output in use's, kept in the equaliser's own state; the
  plain key Settings writes is moved there. Balance is edited in the
  Settings slider sheet every number row uses (L to R, with **Centre**, the
  fill from the centre), not on an inline slider as the mock-up drew it; the
  row reads *Centre* or *Left −2 dB*.
- **C6 - A room measurement** flattens the bands and hears none of balance,
  loudness or crossfeed.
- **C7 - Loudness's starting values**: none at −10 dB and above on the
  volume's dB scale, all of it at −30 dB and below (about two thirds and a
  third of the cubic slider); +7 dB bass, +4 dB treble. To be tuned by
  George's ear on a preview. Its headroom follows the level, each boost
  rounded up to 0.5 dB; a rising boost waits for its room.
- **C8 - Headphone profiles**: both sides the same; credited to their author
  and details (*AutoEQ · Measured by …*); a name taken gets *2*, *3*; they
  count among the ten of one's own; a profile's preamp line is not used (the
  headroom is worked out from the bands). OPRA's list is fetched over https
  when first searched, kept 30 days in `/var/cache/gexis-core/opra.json`, an
  older copy used when OPRA cannot be reached; searched by the start of each
  word of the maker and model, 30 shown. The nine the stage cannot play (a
  low-pass band, more than 12 bands, a band below 10 Hz) are left out.
- **C9 - A free band's values**: 10 Hz-20 kHz kept to 0.1 Hz, ±20 dB to
  0.1 dB, Q 0.1-20 to 0.01. Steppers move a semitone, 0.5 dB and a sixth
  of an octave's ratio; a drag sets frequency and gain at once, gain in
  0.5 dB steps within the graph's ±12 dB; past it the steppers go, and the
  point sits on the edge.
- **C10 - Make parametric** turns only the bands off 0 dB into free peaks
  (same centres and width, so the same sound), as Custom from the setting it
  came from; on every screen.
- **C11 - Channel**: *Both* edits the two sides together, making them the
  same; a setting whose sides differ opens on *Left*; the other side's curve
  is dashed.
- **C12 - The bars' compact form**: Add and Remove as small buttons and
  *Channel* in the row of bands; the type one button that steps through the
  three; the steppers without their labels (their values name them). Checked
  at the bars' logical sizes.
- **C13 - The free bands' graph** is 20 Hz-20 kHz on a log axis, ±12 dB as
  the ten bands', drawing the true response (the ten bands keep their line
  through the knobs).
- **C14 - OPRA's logo** is bundled, its own drawn light on the dark screens
  at 192 px, beside its name, licence and link on the sheet; credited in
  *Settings → Credits* with OPRA as a service and with bs2b and Wang-Yue's
  crossfeed values.
- **C15 - Crossfeed's filters** are Wang-Yue's for bs2b's three presets (a
  Q 0.5 low shelf on the direct path, a first-order lowpass and its gain on
  the cross); *Light* 650 Hz at 9.5 dB, *Medium* 700 at 6, *Strong* 700 at
  4.5. Linkwitz's setting (700 Hz at 2 or 3 dB), which moOde and
  FusionDSP add, is left out, as G7 had it; it feeds more across than
  *Strong* (corrected 2026-12-14: this line called it lighter).
- **C16 - The routes stay *internal*** until the phase closes (ADR-0162
  C16).
- **C17 - The ten bands' headroom is worked out as before**, to the same
  numbers; the new stage's curve runs from 5 Hz on the same spacing, for
  free bands down to 10 Hz.

After the measurement on sofapi ([Finding 169](../findings/169-balance-and-a-fuller-equaliser-measured.md)):

- **C18 - A band moves at once by up to a third of an octave, 2 dB and a
  doubling of its width**; further, in up to four parts 30 ms apart, the
  fader lowered by the most any part needs (`equaliser.stage_moves`), so a
  quick drag stays clean. CamillaDSP 5.0 is not needed for it.
- **C19 - A change heard as a step is ducked**: a band's type, another
  setting (choosing a preset included, which clicked before this phase), a
  band taken out, *Make parametric*, a move past four parts, loudness on or
  off, crossfeed's strength or crossfeed on or off. The headroom fader goes
  60 dB down over its ramp, the change is made, and it comes back: about
  0.3 s of near silence in place of a click. Room correction's changes stay
  as they were.
- **C20 - A stream starts with the `Volume` filters unramped**, given their
  ramps back once CamillaDSP runs: the headroom began at 0 dB and took
  200 ms to come down, and the loudest settings clipped there.
- **C21 - OPRA's download is read by a process of its own**, and the core
  lets the list go ten minutes after the last search: read in the core it
  left the core about 120 MB larger for good; the compact copy is about
  40 MB while it is held.

## Settings (ADR-0022)

Proposed to George at the end of the build, appended only after he
confirms: **[N] Balance** (Audio, for each output; Centre by default, up to
12 dB a side in 0.5 dB steps); **[N] Loudness** (Audio, for each output; off
by default; hidden under Fixed volume); **[N] Crossfeed** (Audio, for each
output; Off, Light, Medium, Strong; Off by default); **[H]** loudness's
reference (−10 dB) and boosts (+7, +4 dB); **[N]** the owner's settings
gaining a kind (ten bands or parametric) and headphone profiles among them.
Confirmed by George on 2026-12-13 and appended there.

## Amended 2026-12-14 — loudness's start and strength (G8)

George compared loudness with the variable loudness knob of Yamaha's
amplifiers: set flat at the loudest one listens, then turned down to the
level wanted. How loud a position of the volume is depends on the
speakers, the amplifier and the room, which the player cannot know; RME
gives the same reason for its *Low Vol Ref*, and Volumio's FusionDSP has a
threshold and a strength. The research had recorded both, but G5 left the
start and strength as Claude's values to be tuned by ear, and the ADR-0022
rows proposed them as fixed. George chose both as settings, the strength
as one control (2026-12-14).

- **G8 - Loudness's start and strength are settings**, under *Settings →
  Audio*, kept for each output like Loudness itself, shown while it is on
  and the volume is not Fixed:
  - **Where it starts** (`loudness_start`): a position of the volume in
    per cent, 10-100 in steps of 1, **65 by default** (−9.9 dB with the
    shipped curve and no maximum: C7's −10 dB). Nothing is added at it and
    above; below it the boost grows to its full 20 dB lower on the
    volume's dB scale (CamillaDSP's span). Turned into dB through the
    volume's own curve and maximum (`volume.percent_db`), so it stays at
    the same place on the slider when either changes. Its sheet has
    *Use the volume now* (Yamaha's step: play at the loudest one
    listens, then tap).
  - **How strong** (`loudness_strength`): the bass added at its fullest,
    1-10 dB in 0.5 dB steps, **7 by default**; the treble follows at
    today's proportion (4/7: 4 dB at 7).
- **C22 - A change of either while loudness plays is ducked** (C19), as
  any other setting is; each is written once, when the slider is let go.
- C7's values become these settings' defaults; George's ear on a preview
  tunes the defaults, not the only values. ADR-0022's fixed row for
  loudness's strength is replaced by the two new rows (confirmed by George
  2026-12-14).

## Amended 2026-12-15 — a Loudness switch close to the music (G9)

George wanted loudness on the panel as well as in *Settings → Audio*. Of
the places offered - the volume drawer beside the equaliser's and room
correction's quick controls, the Equaliser page, or a row missing from
Settings (a bug) - he chose the volume drawer, the phone's volume row to
get the same switch (2026-12-15).

- **G9 - Loudness has a switch where the equaliser's and room
  correction's quick controls are**: in the panel's volume drawer, a row
  under room correction's (*Loudness*, its state, a switch; the drawer now
  scrolls when it is taller than the screen, as it did grouped: at 130 %
  text with other players it is 751 px on a 711 px screen); in the phone's
  volume row, a chip after room correction's, *On* or *Off*. One tap turns it on
  or off for the output in use: the same setting as the row in *Settings →
  Audio*, where its start and strength stay. Hidden with Fixed volume, as
  that row is. Built, the phone's chip narrowed the volume bar from 210 to
  133 px on a 390 px phone (209 to 156 at 360, its name hidden there);
  offered the EQ sheet instead, George kept the volume row (2026-12-15).
- **C23 - The bars get it in the equaliser's band** (Claude's), after its
  Edit: its name and a switch. A pill in the tray's own row, after room
  correction's, left the volume slider 0 px wide on a 1280 px bar with the
  Group button showing.
- **C24 - Its state, and its switch** (Claude's): on, *Starts below 65% ·
  7 dB* (its two settings); off, *Off*. The switch moves from the press
  and the core's word wins in the end, as the equaliser's does. Turned on
  with the equaliser and room correction off, it brings the stage in and
  the output reopens, as the row in Settings does (C4).

### The same day - a slider, Off to 10 dB (G10)

Seeing the switch on sofapi, George asked whether it was a switch rather
than a slider. Offered one slider from Off to 10 dB, a switch with a
strength slider, a switch with a start slider, or the switch as it was,
he chose the first (2026-12-15).

- **G10 - In the volume drawer, Loudness is one slider**: all the way
  left is *Off*, then the strength, 1 to 10 dB in 0.5 dB steps (the
  bass added at its fullest, as `loudness_strength`). Moving it off *Off*
  turns loudness on at that strength; back to *Off* turns it off, the
  strength kept for next time. Where it starts stays in *Settings →
  Audio*. On the phone, the chip opens a sheet with the same slider.
  This replaces G9's switch; its places stay.
- **C25 - The slider is written when let go** (C22), the number beside
  it moving with the finger; one request carries both `loudness` and
  `loudness_strength` when both change. The phone's chip keeps *On* or
  *Off*, so the volume bar is no narrower than G9 left it; its sheet
  also opens *Loudness starts below* in Settings while loudness is on.
- **C26 - The bars' band holds the same slider** in place of C23's
  switch, its name and value beside it.

## Amended 2026-12-15 — Balance names room correction's level match (G11)

George asked whether Balance shows what room correction's speaker check
changes. It does not: the check turns the louder speaker down inside room
correction (ADR-0187 D2), Balance starts at *Centre* and acts after it
(C3), and the two add up. Offered a note under Balance, nothing changed,
or Balance starting from the match (as receivers' channel levels do after
their calibration), he chose the note (2026-12-15).

- **G11 - Balance's note names room correction's level match** while one
  plays on the output in use: which speaker is turned down, and by how
  much, and that Balance adds to it. Balance itself is unchanged: *Centre*
  by default, its own setting, after room correction.
- **C27 - From what the stage plays**, room correction's kept state for
  the output in use (`Room.stage`): the speaker check on and its level
  matched by 0.05 dB or more, not while *Hear it without* is set. The note
  is the Balance row's note in Settings (the row's slider sheet on the
  panel, the bars and the phone); a check or a measurement changes the
  settings' revision, so the sheet reads it afresh.

## Amended 2026-12-16 — loudness up to 20 dB (G12)

Listening on sofapi, George asked whether the slider worked. Read on the
player: the filter as set (10 dB, starting below 80 %) was in the stage,
adding +2.9 dB of bass at the level he played, about 6 dB under where it
starts - by design a share of the strength, all of it 20 dB lower. Offered
a slider to 20 dB, full strength 10 dB sooner, or a lower start, he chose
the slider to 20 dB (2026-12-16).

- **G12 - Loudness's strength is 1 to 20 dB** in 0.5 dB steps: the
  slider in the volume drawer, the bars' band and the phone's sheet goes
  *Off* to 20 dB, and so does *Loudness strength* in Settings. The default
  stays 7 dB, the treble at 4/7 of the bass (up to about 11.4 dB), where it
  starts and over how far it builds (20 dB) as before.
- **C28 - 20 dB is CamillaDSP 4.1.3's own most** for a Loudness filter's
  boost (`validate_config`). The headroom follows the boost at the level
  as before (C7), so at its fullest it is the boost and the margin, which
  the volume gives back where it has room (G5).

## Amended 2026-12-17 — the headroom read at each filter's turning points (C17)

Technical, from the full check's low findings (ADR-0199 A3): on the
curve's spacing alone (about 1/24 of an octave) a narrow band lying between
two points read short - at Q 20 and +20 dB by 6 dB - so a boost could clip
unseen. The new stage's peak (`equaliser.stage_peak_db`) is now read on that
spacing **and** at each filter's own turning points: a band's centre, and
the two frequencies where a shelf with a Q above 1/√2 overshoots, as the
biquad warps them. The ten bands' numbers (`headroom_db`) are unchanged.

## Amended 2026-12-31 — loudness follows the hearing curves (G13)

Finding 171 compared the filter with ISO 226 for the first time: too little at
100-500 Hz, and a treble boost the curves do not ask for. George had reported
hearing no difference on 2026-12-16 and was not told of the gap (LESSONS 103).
Told on 2026-12-31, he chose to have the filter replaced.

- **G13 - Loudness is one gentle bass shelf, no treble**: first-order, 150 Hz,
  its gain following the volume. In place of CamillaDSP's own `Loudness`
  filter (G5, C7), and of the treble at 4/7 (G8, G12).
- **G14 - The default strength is 9.5 dB**, where the filter meets the curves,
  in place of 7 (George, 2026-12-31). It reaches everyone who uses loudness
  and never set the strength.
- **G15 - The boost goes on growing past 20 dB below the start**, to at most
  20 dB, where it used to stop (George, 2026-12-31, told that it means more
  bass at very low volume).
- **C29 - The engine sets the shelf's gain** at each change of level, by at
  most 1 dB every 30 ms, the level read again before each part (Finding 171's
  measurement). Aux4 and `SetFaderExternalVolume` are no longer used.

## Measured before it is called done

Measured 2026-12-13 on sofapi, silently ([Finding 169](../findings/169-balance-and-a-fuller-equaliser-measured.md)):
small moves clean, steps ducked or moved in parts (C18, C19); the cost
3.0 % of a core at 44.1 kHz and 11.4 % at 192 kHz with everything at once;
nothing clipped once the start was fixed (C20); balance exact to 0.001 dB.
Still open: loudness's values by ear, and the visualiser beside it.

- No click when a band's frequency, width or type moves under music (if
  4.1.3 clicks: small steps, or CamillaDSP 5.0); none when balance, loudness
  or crossfeed's strength changes; crossfeed on and off timed.
- The cost with twelve bands a side, crossfeed and loudness, at 44.1 and
  192 kHz, with the visualiser.
- Nothing clipped through the loudest setting with test tones at −1 dBFS;
  each side's level through the card at each step of balance.
