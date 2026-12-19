# Finding 170 — Room correction: what established systems do, and where the player stands at 1.20.0

**Date:** 2026-12-14. **For:** the record of the desk research of 2026-11-19
that [ADR-0187](../decisions/0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md)'s
Context summarises, checked again against its sources and set against the
player as released in 1.20.0 (7 December 2026). Follows
[Finding 124](124-room-correction-what-open-source-offers.md),
[Finding 141](141-room-correction-above-the-bass-what-is-known.md) and
[Finding 155](155-room-correction-in-time-what-research-shows.md); the
correction in time is Finding 155's and is not repeated here.

## Question

What do established room correction systems, and the research behind them,
do below the transition frequency and above it: how they measure, what they
correct, within what limits, and how they show the result? Where does the
player's room correction stand against that at 1.20.0, and which of the four
gaps found on 2026-11-19 are closed?

## Scope

- **Method.** Desk research on 2026-11-19 in five searches (bass in
  products; bass in research; above the bass; phase and timing; measuring
  and display), set against that day's design: three positions at one
  height (ADR-0175, ADR-0177), with ADR-0185's timing and swap check
  decided but not released. On 2026-12-14 every claim kept here was checked
  again at its source. Nothing was run on a player.
- **Marks.** **V**: read at the source on 2026-12-14 (a maker's manual or
  support page, a paper, official documentation), or at an earlier
  finding's reading where said. **U**: a search excerpt, a press review, an
  abstract, or a page refused on 2026-12-14. The rest is under *Dropped*.
- **Read in full:** Toole 2015 (JAES); Dirac's *Bass Control in Dirac Live*
  (2020); Trinnov's Optimizer reference manual (2018); Vickers 2009; Fazenda
  et al. 2015. Dirac's, Trinnov's and Toole's PDFs, downloaded again on
  2026-12-14, were byte-identical to those read on 2026-11-19.
- **Pages read:** the makers' manuals, help and knowledge-base pages
  (Trinnov, Anthem, Denon for Audyssey, Dirac, Sonos, Genelec, Lyngdorf,
  Neumann); REW's help; MSO's measuring guide; Focus Fidelity; Olive's 2009
  summary of Harman's test with its comments; Toole in Acoustics Today
  (2013); Acoustics Today (2022); Sengpiel's localisation curves.
- **Refused on 2026-12-14:** Audioholics (its Anthem and Audyssey
  interviews seen as search excerpts); Genelec's support pages; Lyngdorf's
  RoomPerfect FAQ; KEF's blog (a search excerpt); the Salford repository;
  the Wayback Machine.
- **Not covered:** listening; prices; multichannel and subwoofer arrays
  beyond what bears on a stereo pair; how any product works beyond its own
  documents; the correction in time (Finding 155).

## Results

### 1. Below the transition: the room decides

**Where.** In domestic rooms the transition lies at about 200-300 Hz; below
it "the room is the dominant factor" (Toole 2013, V; Toole 2015, V). About
30 % of the factor weightings behind sound-quality ratings relate to the bass
(Toole 2013, a regression on Olive's 2004 data, V). Conventional
equalisation cannot "reduce seat-to-seat variations in bass" (Toole 2015,
V); Dirac's example shows one subwoofer at 21 positions 20-30 dB apart at
some frequencies (Dirac 2020, V).

**Positions.**

| System | How many | Spread | Height |
|---|---|---|---|
| Trinnov | 3-5 including the reference seat; "beyond five measurements, returns diminish" | "the listening area as a whole" | varied between rows |
| Anthem ARC Genesis | five in an X (up to ten, Finding 141) | corners 60 cm from the seat, 90 cm acceptable | two 6-12 in below the first, two above |
| Audyssey (Denon) | "six or more", up to eight | within 60 cm of the first | - |
| Dirac (2020) | "never do less than five" | at least 30 cm apart, a sphere at least 1 m across | "a volume rather than a surface" |
| Neumann MA 1 | seven | - | - |
| Lyngdorf RoomPerfect | a focus position, then random ones until *RoomKnowledge* reaches 90 % | at least 50 cm apart | random orientations |
| Sonos Trueplay | a phone moved for 45 s (a pair: one minute) | - | heights "just as important" |
| Harman's test (Olive 2009) | six seats | - | - |

All V. The counts are agreement among makers; no study giving an optimum for
one seat was found on 2026-11-19.

**The first position** is the main seat and sets the alignment: Dirac's
first measurement "is used to assign gains and delays" (V); Audyssey starts
at the main listening position (V).

**Combining positions.** A power (RMS) average, phase ignored: REW (V);
Sonos averages power spectral densities (V). REW keeps the vector average
for one position, or responses aligned in time and level (V). Trinnov "does
not rely on averaging": it analyses all points jointly, each weighted 0-100
(V). Audyssey clusters similar positions; Anthem removes the peaks common to
the positions (interviews, U).

**Weight on the main seat.** In Harman's test the curves averaged around the
main seat explained preference better than the six-seat averages (Olive
2009, V). Dirac warns that too small a measured space over-compensates and
sounds "very dry and dull" (V; no data). No study gives a weight.

**Speakers apart or together.**
- Each speaker measured on its own at every position: Dirac (V). MSO
  measures each subwoofer individually, computes their sum, and requires
  measurements "time-synchronized" - with a USB microphone through REW's
  acoustic timing reference (V).
- Audyssey's SubEQ HT aligns each subwoofer's delay and level, then measures
  them together "as one" for one filter (interview, U).
- A stereo pair corrected jointly: Dirac ART coordinates all speakers, a
  pair at least, from 20 to 150 Hz, claiming "reduced decay time" with no
  numbers (V); GLM can equalise symmetrical left-right pairs identically
  (Sound On Sound, U).
- With sources on separate channels "the acoustical coupling to the room
  modes is simply not predictable" (Toole 2013, V). No controlled study
  comparing joint and per-speaker bass correction for a stereo pair was
  found.

**A timing reference with a microphone on its own clock.** REW plays a
5-20 kHz sweep of about 700 ms before each measurement and can adjust for
the clock difference (V). Focus Fidelity measures channel 1, channel 2 and
channel 1 again in one recording, correcting from the two channel-1 captures
(V). Dirac plays "one final sweep in the first loudspeaker again" at each
position (V; why is not stated).

**Filters and phase.** Trinnov places 15 IIR filters at 20-300 Hz by
default; its default *Amplitude + Phase* reduces group delay "starting from
about 150Hz" (V). Sonos uses no phase information and a minimum-phase
parametric filter of sixteen bands (V). Anthem "avoids" mixed-phase
correction, citing pre-ringing (V). Genelec: minimum phase (U). Dirac
corrects in mixed phase (Finding 155).

**Cuts and boosts.**
- REW: sharp dips are "very sensitive to position" and beyond EQ; peaks lie
  "firmly in the region our minimum phase equaliser can handle"; "deal with
  the broad, shallow dips and work on the peaks" (V). Resonances (poles) are
  common to all positions, cancellations (zeros) local (Haneda et al., via
  Finding 155, U).
- Limits: Trinnov +6/−10 dB by default (V); Anthem boosts up to 6 dB, fixed,
  "nulls are also much less audible than peaks" (interview, U), and "+6 dB
  equates to four times the power" (V); Audyssey +9/−20 dB on receivers
  (interview, U); Genelec added boosts in AutoCal 2 for low-Q notches at
  100-300 Hz (Finding 141, a Wayback copy).
- REW keeps filters "less than 200 Hz or so" unless a speaker's general
  character is corrected: "equalisers are not volume controls!" (V).

**Resolution.** REW's variable smoothing - 1/48 octave below 100 Hz, 1/6 at
1 kHz, 1/3 above 10 kHz - "is recommended for responses that are to be
equalised" (V). Toole: low-frequency measurements in rooms need "e.g.,
1/20-octave" resolution "to permit correction by parametric equalization"
(V). Sonos smooths less at low frequencies (V). REW's example: a 6 dB dip at
100 Hz on a 1/3-octave reading was 17 dB at 98 Hz (V).

**Ringing.** With music, a mode's decay is heard from about 0.51 s at 63 Hz
to 0.12 s at 250 Hz (Fazenda et al. 2015, V). Changes in a mode's Q are
unlikely to be detected below about Q 16 (Avis et al. 2007, abstract, U).

**Delay and level between the speakers.** Dirac aligns gains and delays at
the first position (V) and advises levels within ±0.2 dB of the quietest
speaker when the image shifts (V; no data). Trinnov aligns distances, and
levels in a 16/f window within +10/−20 dB (V). Genelec's AutoCal aligns
relative levels and time of flight (said of subwoofers, V); MA 1 sets each
loudspeaker's level (V). In one listening test (25 students, a control room,
1992), 3 dB or 0.23 ms moved a centred image a quarter of the way to one
speaker, 6.5 dB or 0.48 ms halfway (Sengpiel, V; not otherwise published).
Listeners detected 0.06 ms between channels (McMullin 2016, abstract, via
Finding 155, U).

**Polarity and swaps.** KEF writes that software reporting speakers "out of
phase" checks polarity only, and can be ignored when the wiring is right
(search excerpt, U). No maker was found that checks for left and right
swapped.

**Bass targets are not flat.** Harman's preferred corrections had "a smooth
downward slope" and "extended bass"; the least preferred had "too little
bass" and sounded "thin and bright"; "a flat in-room target response is
clearly not the optimal target curve" (Olive 2009, V). Anthem offers Deep
Bass 0 to +6 dB (centre 20-80 Hz) and Room Gain 0 to +6 dB (centre
150-300 Hz), kept "because if flattened, bass sounds thin" (V). Trinnov
defaults to flat, with five preset curves (V).

### 2. Above the transition: the speaker decides

- **Toole 2015 (V).** Above about 400 Hz, curves averaged at six seats for
  three speaker locations were "essentially identical". The peaks and dips
  there are "non-minimum-phase phenomena that are not correctable by
  minimum-phase equalization"; reflections are "mostly benign, even
  beneficial" from a speaker of fairly constant directivity. "Equalization
  cannot repair faulty loudspeaker directivity", and equalising the room
  curve of a speaker poor off axis "will destroy the only good performance
  in the loudspeaker". A good speaker's 1/12-octave room curve above 200 Hz
  stays within ±3 dB, and "no 'room equalization' is required" beyond the
  low frequencies; a broad, low-Q bump in sound power can be attenuated.
  Time windows "ignore the directions from which sounds arrive".
- **Harman's test (Olive 2009, V).** Five corrections (Anthem, Audyssey,
  Lyngdorf, two Harman prototypes) and none; eight trained listeners,
  double-blind, level-matched, mono; B&W 802N with a subwoofer. Three were
  strongly preferred to none, one rated equal, one much worse; the largest
  differences lay below 100 Hz and around 2 kHz, where the speaker's sound
  power dips. Olive puts the danger above 500-600 Hz for speakers without
  constant directivity, and knew of no study supporting frequency-dependent
  windows. Harman built two of the five. No test switching the upper range
  alone, in stereo, was found.
- **Targets.** The in-room response of loudspeakers in a typical room
  "gently falls about 1 dB per octave" (Acoustics Today 2022, V). "A single
  target curve is not likely to satisfy all listeners", hence "easily
  accessible bass and treble tone controls" (Toole 2015, V). Sonos sets a
  target per product: it "isn't Trueplay's job to make up for deficiencies
  in our speakers" (V). Lyngdorf keeps the speaker's character (Finding 141,
  its manual). Anthem offers a tilt of −12 to +6 dB (V).
- **How far up.** Anthem stops at 5 kHz by default - higher, "the
  microphone becomes directional" - and does "not endorse" its 20 kHz
  maximum (V). Dirac designs filters to 500 Hz unless a full-bandwidth
  licence is held (V). Genelec corrects in "the low and low-mid
  frequencies" (V). Sonos limits corrections per model and names variability
  at 5-10 kHz as a problem (V). REW: for one listener held still EQ may hold
  "up to a few kHz"; with movement "a few hundred Hz is more likely" (V).
- **Per speaker, not the pair.** Two speakers playing one signal give at each
  ear a comb-filter notch "centered around 2 kHz" for speakers at ±30°, the
  deepest (Vickers 2009, V); it comes from each ear hearing both speakers,
  not from either. MA 1 shows one composite curve (V); the other interfaces
  documented show each speaker.

### 3. Measuring and showing

- **Microphone.** Pointed at the ceiling: Dirac, with the 90° calibration
  (V); Anthem, "ALWAYS" (V). Audyssey at least 50 cm from a wall (V).
- **Sweeps and noise.** REW: "almost 3 dB" of signal over noise per
  doubling of sweep length or of sweeps averaged; "single, longer sweeps
  rather than multiple, shorter sweeps"; no multiple sweeps with input and
  output on different devices, such as a USB microphone (V). Lyngdorf:
  typically 25 s of low-frequency signal and 5 s of high, longer with
  background noise (V). No maker's document found on 2026-11-19 gives a
  measuring level at the seat (U).
- **Showing.** Genelec: the measured response, the filter and the resulting
  response for each monitor (V). Anthem: target and calculated curves (V).
  Lyngdorf: a *RoomKnowledge* percentage (V). MA 1: one composite curve (V).
- **Checking.** No maker's document read describes measuring again with the
  correction on. Absence from the documents is not absence from the
  products.

### 4. The player at 1.20.0

From the CHANGELOG (1.20.0), ADR-0185, ADR-0186, ADR-0187, ADR-0189,
ADR-0192 and `docs/tech/audio-path.md`; the measured lines are one room on
one test player (Findings 158-160, 166).

| Topic | Practice (sections 1-3) | Gexis Player 1.20.0 |
|---|---|---|
| Positions | 3-8 from the main seat; height varied (Anthem, Dirac, Trinnov, Sonos) | five: the head; 40 cm left and 15 cm up; 40 cm right and 15 cm down; 30 cm in front; 30 cm above; by eye |
| Combining; main seat | power average or a weighted joint fit; the main seat first | power average; the head counts as much as the other four together |
| Speakers apart or together | each alone, summed with a timing reference (MSO); aligned, then together (Audyssey's subwoofers) | each alone, every sweep after a timing mark, the pair added as waves; played together only at the check's head |
| Joint bass | each speaker its own in most; joint in Dirac ART | cuts from the pair, the same on both speakers |
| Timing reference | REW's acoustic reference; 1-2-1 (Focus Fidelity); Dirac's closing sweep | left-right-left in one recording; a short sweep on the left a second before every measuring sweep |
| Delay and level | at the main seat (Dirac, Trinnov, Genelec, MA 1) | the nearer delayed (up to 15 ms), the louder turned down by the whole difference (up to 12 dB), read at 500 Hz-4 kHz in 6 ms; a warning past 1 ms (34 cm) |
| Polarity, swaps | polarity alarms; no swap check found | relative polarity; left and right checked at position 2 |
| Filters | minimum phase, except Dirac and Trinnov | minimum-phase Peaking filters, no added delay |
| Bass cuts | research: cuts; makers: boosts of 6-9 dB | cuts only: up to 8, 12 dB at most, Q 1-15, 20-250 Hz; one leaving more than half the positions over 1 dB further is made smaller |
| Bass resolution | REW 1/48 octave below 100 Hz; Toole 1/20 | 1/48 octave below 100 Hz to 1/24 at 250 Hz, on a 1/96-octave grid |
| Bass target | sloped with a rise; adjustable (Anthem, Trinnov) | +3 dB below about 80 Hz on the speaker's own line; no control |
| Ringing; dips | thresholds known; no two-channel product found explaining dips (2026-11-19) | decay per third octave 20-250 Hz, before and after; up to three dips named: the speakers cancel, only at some places, a wall or the floor |
| How far up | bass only to full range; 5 kHz by default (Anthem) | *Bass* (250 Hz) or *Full range*; a new measurement starts at full range, marked *Limited testing* |
| Above the bass | per speaker; ±3 dB envelope (Toole); targets the speaker's own (Sonos, Lyngdorf) or fixed; tilt (Anthem) | per speaker; up to six, ±3 dB, Q 0.5-2, 250 Hz-14 kHz, none within 1.5 dB, less where positions disagree; the speaker's own slope; no tilt |
| Noise and level | REW's level check; Lyngdorf's longer signals | noise measured; points under 10 dB above it left; about 60 dB at the seat, the run stops and asks when short |
| Checking | none documented | all five positions measured again; a broad correction leaving them further on average is taken out |
| Showing | each speaker; MA 1 a composite | each speaker: before, target, after, the corrections shaded; every measurement kept, any can be gone back to |

**Measured, one room** (Finding 166, 60 dB at the seat): in the bass the
pair's highest point over the target at the five places (the head as half)
fell from 12.7 to 1.1 dB, its rms from 4.03 to 0.23 dB; the 50 Hz band's
level 0.2 s after the arrival fell 20-26 dB at the head; the pair added from
each speaker's sweeps lay within 0.24 dB of the pair played, 30-250 Hz.
Above the bass every correction brought the five places closer on average,
while two places came out 1.7 and 2.1 dB further at one correction each.

### 5. The four gaps of 2026-11-19

| Gap | 1.20.0 | Status |
|---|---|---|
| The speakers' levels not matched | matched in full at the head (ADR-0187 D2, C2) | closed; the reading moved 0.9-1.15 dB with the microphone placed again (Findings 159, 166), wider than Dirac's ±0.2 dB |
| The bass analysed at 1/6 octave, cuts up to Q 15 | 1/48 octave below 100 Hz, widening to 1/24 at 250 Hz (C5) | closed; alone it changed almost nothing; with the head's weight it lowered the head's highest point and brought the 50 Hz ringing under Fazenda's threshold at all five places (Finding 158) |
| The main seat counting no more than the others (three, equal) | the head as half (D5) | closed; at the check's head 0.50 → 0.40 dB rms over the target (Finding 158), 0.62 → 0.34 dB (Finding 159) |
| Positions side to side only (±40 cm, one height) | five, with height and depth (D3) | closed |

Also done since: a timing mark on every sweep, the pair added and the
together sweeps dropped (D4); the ringing measured (C6, D7); the dips
explained (C9, D8); joint cuts logged against the speakers alone (C7, no
cap); a check that takes out corrections (D11). Repeats added as waves were
not needed (C8).

### 6. What still differs

Choices, each in its record:
- **Cuts only in the bass** (ADR-0175 D2, ADR-0187 D6), where makers allow
  6-9 dB of boost; the research on dips supports cuts.
- **No correction in time** (Finding 155), which Dirac and Trinnov offer.
- **The bass designed jointly**, as Dirac ART and Audyssey's subwoofers are;
  no controlled study either way.
- **A ceiling of 14 kHz**, against Anthem's 5 kHz default; ±3 dB is
  narrower than any limit a maker publishes.
- **No bass-level or tilt control** within room correction, which Anthem
  and Trinnov offer and Toole recommends; the ten-band equaliser is
  separate.
- **Full range by default**, in limited testing: one room so far.
- **About 60 dB at the seat**, where no maker publishes a level.

Open: above 2 kHz the pair played together read 1-3 dB under the pair added
in one run (Finding 159) and within 0.5 dB in another (Finding 166),
unexplained and unused; whether a noisy room may lengthen the run (ADR-0187,
owed); the level reading's spread with the microphone placed again.

## Dropped or not supported (2026-12-14)

- **Trinnov's ±1 cm** for distances: not in its 2018 manual. Nor is a mode
  matching left and right to their average: its mode matches the centre and
  surrounds to left and right.
- **MSO on loopback timing errors** spoiling its predictions: not on its
  measuring page.
- **A reviewer finding Dirac's unset subwoofer delay by measuring:** he
  found it in the receiver's settings; his "about 80dB SPL" is a volume
  setting, not stated as the measuring level.
- **Dirac's 9, 13 or 17 positions:** not on today's help page.
- **Lyngdorf aligning speakers "in frequency and level":** its FAQ refused.
- **Forum reports** (per-speaker correction overshooting the summed bass by
  3-6 dB; Dirac's "after" curves calculated; Dirac's delay of about 16 ms):
  not used.

## Limits

- **Makers' documents describe; they do not show results**, and most
  sources here are the makers'.
- **One controlled listening test of products** (Harman 2009: mono, one
  speaker, eight listeners, run by a party with two of the five).
- **No study** compares joint and per-speaker bass for a stereo pair, gives
  an optimum number or spread of positions for one seat, or switches the
  upper range alone in stereo.
- **The player's figures** come from one room on one test player; the
  absences above are absences from the documents read.
