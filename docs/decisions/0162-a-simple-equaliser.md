# ADR-0162 — A simple equaliser

**Status:** **Built** — 2026-10-26, on `ph-equaliser`, in 1.7.0 (Stable, 2026-10-27; Phase 20 closed by George the same day), not yet measured
(Amended 2026-12-02, Claude, Finding 164: the stage stops at every stop of
the loopback, a skip's too; held in the engine it refused Squeezelite's
change of rate, so it was not kept; the Soloist plugin's sink runs on instead;
amended 2026-12-04, Claude: a stop the look misses caught within about 60 ms;
amended 2026-12-05, George: D3 lowers 3 dB more than the curve, practically never clipping;
the margin a hidden setting, George 2026-12-06;
amended 2026-12-13 by ADR-0197: free bands, balance, loudness and crossfeed in the same stage;
amended 2026-12-22, Claude: a CamillaDSP restarted without the core no longer silences the next stream)
through a card (below, *Built*). C1-C18 confirmed by George on 2026-10-26;
D3 amended the same day (the volume gives the headroom back), after his
question on it. The settings confirmed by
George on 2026-10-25 (ADR-0022); the design received the same day
(`design/source/20`, look 3a). The decisions George left to Claude are listed
under *Built* for his confirmation. Proposed 2026-10-25. Phase 20 (`ph-equaliser`). The
product decisions are George's, the same day (below); the technical ones are
proposed and are confirmed or changed by the phase's first measurement, then
recorded here: its silent part, the same day
([Finding 138](../findings/138-the-equaliser-on-a-loopback-first-measurement.md)),
changed D1, D3, D6 and D7 below. Nothing built. Builds on
[Finding 124](../findings/124-room-correction-what-open-source-offers.md)
(CamillaDSP as the engine), [ADR-0124](0124-software-volume.md) and
[ADR-0127](0127-one-volume-row.md) (the volume types),
[ADR-0144](0144-native-dsd-on-a-dac-that-takes-it.md) (native DSD).

## Context

- **Every source already shares one way out.** Squeezelite (`output_wait`),
  go-librespot, Plexamp (through `pcm.!default`) and bluealsa-aplay all play
  to `pcm.output`, a `meter` PCM (the visualiser's tap, peppyalsa) over the
  card (`image/stage-gexis/00-alsa/files/output.conf`). One renderer holds
  the card at a time. An equaliser placed on that path is heard from every
  source.
- **CamillaDSP** (Finding 124: aarch64 ALSA builds, used by moOde and
  Volumio on the Pi 4; v4.1.3, v5 in beta) has a `GraphicEqualizer` filter
  with any number of bands, evenly spaced on a log scale, one peaking biquad
  per band, a band at 0 dB skipped. A new configuration sent over its
  websocket (`SetConfigJson`, `PatchConfig`, `SetConfigValue`) is applied
  directly, and, where the change allows it, without interrupting the
  processing (its README, *Reloading the configuration*); a filter's gains
  are such a change. The core drives it with pycamilladsp.
- **What an equaliser cannot do**: keep the output bit-perfect while it
  changes the sound; process native DSD (CamillaDSP is PCM only); boost
  without headroom (a boost on a full-scale signal clips).

## Decided (George, 2026-10-25)

1. **Ten bands**, one an octave - 31, 63, 125, 250, 500 Hz, 1, 2, 4, 8,
   16 kHz - each from −12 to +12 dB. 31 bands would not fit the touch floor
   (44 logical px, ADR-0109) across the panel.
2. **The presets are genres, plus Vocal and Late night**, not single-purpose
   corrections (more or less bass, more or less treble): George prefers
   genres. With *Flat*, the list below.
3. **Up to ten of the owner's own**, named, beside the presets: saved from
   the bands as set, renamed, deleted. **The choice follows the output**: the
   DAC, HDMI and optical each keep whether the equaliser is on and which
   preset or setting it uses; the owner's settings are shared by all.
4. **Where it is**: *Settings → Audio → Equaliser* for the whole of it, and
   close to the music for a quick change - the phone's pull-up tray (with the
   touchpad), the panel's volume drawer on Now Playing, the bar's tray.
   **Drawn in Claude Design first** and seen by George before it is built
   (brief: `design/briefs/20-equaliser.md`).
5. **Native DSD skips the equaliser**: it stays native and bit-perfect, as
   ADR-0144 has it; the equaliser applies to PCM only.

### The presets (starting values)

Gains in dB per band, low to high. They are a starting point, gentle on
purpose (a boost costs headroom, D3 below), and are tuned by ear on George's
players before the phase closes.

| Preset | 31 | 63 | 125 | 250 | 500 | 1k | 2k | 4k | 8k | 16k |
|---|---|---|---|---|---|---|---|---|---|---|
| Flat | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Rock | 4 | 3 | 2 | 0 | −1 | −1 | 0 | 2 | 3 | 4 |
| Pop | −1 | 0 | 2 | 3 | 2 | 0 | −1 | −1 | 0 | 1 |
| Jazz | 3 | 2 | 1 | 2 | −1 | −1 | 0 | 1 | 2 | 3 |
| Classical | 3 | 2 | 1 | 0 | 0 | 0 | 0 | −1 | −1 | −2 |
| Electronic | 4 | 4 | 1 | 0 | −2 | 1 | 0 | 1 | 3 | 4 |
| Hip-hop | 5 | 4 | 1 | 2 | −1 | −1 | 1 | −1 | 2 | 3 |
| Acoustic | 3 | 3 | 2 | 1 | 1 | 1 | 2 | 3 | 2 | 1 |
| Vocal | −2 | −1 | −1 | 0 | 2 | 3 | 3 | 2 | 0 | −1 |
| Late night | 5 | 4 | 2 | 0 | 0 | 0 | 0 | 1 | 2 | 3 |

*Late night* lifts bass and treble for listening quietly, a fixed loudness
curve. A loudness that follows the volume is not in this record: CamillaDSP's
`Loudness` filter follows its own volume control, which is not the player's.

## Proposed (technical)

**D1 — CamillaDSP on the shared path, driven by the core.** The renderers
keep playing to `pcm.output`; with the equaliser on, its slave is an ALSA
loopback that CamillaDSP captures, and CamillaDSP plays to the card. The
core starts and configures it (pycamilladsp) and sends every change over the
websocket. CamillaDSP ships as a package of ours from upstream's aarch64
release, with its licence (ADR-0107's parts). **Measured 2026-10-25
(Finding 138):** the bands are **ten Peaking filters**, one an octave at the
ISO centres, not CamillaDSP's GraphicEqualizer, which rebuilds its filters on
every change (a click at −18 dBFS under a −20 dBFS tone) and cannot place a
16 kHz band at 44.1 kHz. Ten bands cost 2.3 % of one core at 44.1 kHz and
4.9 % at 192 kHz. The loopback is kept out of the outputs the player lists.

**D2 — A change is heard at once.** Moving a band, choosing a preset or
another of the owner's settings changes the filter's gains in the running
CamillaDSP: no restart, no gap. Measured: a band dragged in 0.5 dB steps
every 30 ms left nothing above −63 dBFS under a −20 dBFS tone; whether that
is heard is for the ear. Turning the equaliser on or off changes the
path (D5), so it may cost a moment of silence; measured and stated in the
manual.

**D3 — Headroom by the curve, never clipping.** Before the bands, the signal
is lowered by the highest point of the combined curve (adjacent boosts add
up, so it is computed from the filters, not read off the largest band), and
rounded up to 0.5 dB. A setting with no boost lowers nothing. A plain gain
stepped by 0.5 dB left −53 dBFS (Finding 138), so the lowering moves through
a ramped volume stage; to be measured. Under *Fixed*
volume the music plays that much quieter and the amplifier is turned up; the
equaliser's row says by how much.

**Amended 2026-10-26 (George): the volume gives it back.** Lowered and left
lowered, a setting played quieter than Flat at the same volume: whoever
turned the volume up for a preset and went back to Flat had it louder than
before, by up to the lowering. George chose to keep the lowering and give it
back at the volume control after the equaliser - the card's own or the
software stage - which then cuts that much less, so a setting plays as loud
as Flat at the same volume; no source's slider moves with it. Near the top
there is not that much left to give: George chose Claude's recommendation,
a gentler top - within twice the lowering of the control's 0 dB the control
travels half as far, so the slider keeps working all the way up, and at the
top the setting plays the lowering quieter. The alternative, all of it given
back until it runs out and a slider that does nothing above that, is what
the ceiling's clip looked like (ADR-0052 amended). Under *Fixed* nothing is
given back, as before.

**D4 — The meters before the equaliser.** The visualiser shows the music as
it is: the equaliser's lowering (D3) would otherwise make the meters read
low under every preset, as software volume did before Finding 135.

**D5 — Off is bit-perfect.** Off, `pcm.output`'s slave is the card, as
today. *Flat* is a preset, in the path; *Off* is the switch.

**D6 — A change of sample rate.** CamillaDSP runs at one rate. ~~On the
loopback it stops when the rate changes (`stop_on_rate_change`), and the core
starts it again at the new rate.~~ **Changed 2026-10-25 (Finding 138):** the
loopback cannot be held across a change (a 96 kHz stream was given the
44.1 kHz already open), and `stop_on_rate_change` needs three readings a
second apart. Instead CamillaDSP lets the loopback go at each stream's end
(`stop_on_inactive`); the core watches the loopback's controls (*PCM Slave
Active*, *PCM Slave Rate*, announced 5-10 ms after a stream begins) and
starts it at that stream's rate. Measured cost: 12-24 ms off a stream's
start and up to a chunk (8-15 ms) off its end, nothing inside it - at every
change of rate and every resume after a pause (Squeezelite lets the device go
1 s into one). If that is heard, a per-stream start (alsa_cdsp, dormant since
2022) is the alternative tried.

**D7 — DSD past it.** Native DSD (Fixed volume and a card that takes it,
ADR-0144) does not go through CamillaDSP. The loopback takes DSD formats
(Finding 138), so Squeezelite can open it as it is; the core tells a DSD
stream by the loopback's format and sends it on to the card untouched
instead of starting CamillaDSP. To be tried with Squeezelite and a DSD file.

**D8 — The volume types.** Hardware: the DAC's control, after the
equaliser. Software: after the equaliser, as the last stage. Fixed: no
volume, D3's note.

**D9 — The API.** The equaliser's state and presets in the documented API
(Phase 15), so the phone, the panel and Home Assistant use one route; marked
stable once the phase closes.

## Settings (ADR-0022)

Confirmed by George, 2026-10-25, and appended to ADR-0022:

- **[N] Equaliser** - on / off, per output; off by default.
- **[N] Equaliser preset** - one of the presets or the owner's settings, per
  output; *Flat* by default.
- **[N] Your equaliser settings** - up to ten, named, shared by all outputs.

## Measured before it is called done

- Its cost on a Pi 4 with the visualiser running.
- The delay it adds, and whether players in sync through Lyrion stay in
  sync.
- A gap at a change of sample rate (D6), and at turning it on or off (D2).
- A click while a band is dragged.
- No preset or setting within its limits clips (D3), with test tones.

## Not in this record

- A loudness that follows the volume.
- Bands set by hand (frequency, gain, width): room correction's (Phases 24
  and 25).
- The equaliser from Home Assistant (a preset to choose): possible once D9's
  route exists.

## Built (2026-10-26)

George, 2026-10-25: implement, with the decisions left to Claude stored and
shown to him at the end for confirmation; the measurement through a card
after the implementation. What was built: `equaliser.py` (the bands,
presets, state, headroom, CamillaDSP's configuration), `eq_engine.py` (the
loopback and CamillaDSP), `eq_control.py` (the store, `/state`, the routes),
`outputs.render(eq=True)`, `gexis-camilladsp` 4.1.3 and
`gexis-equaliser.service`, `snd-aloop` at boot; the editor and the quick
change in `ui/src/screens/eq/`, the volume drawer, the bar's tray and the
phone's mini player.

### Claude's decisions, confirmed by George (2026-10-26)

The sound:

- **C1 — Ten Peaking filters** at the design's centres (31.25 × 2ⁿ Hz),
  Q √2, all ten always in the pipeline (Finding 138; D1).
- **C2 — A rate change restarts CamillaDSP at the stream's rate** (D6 as
  changed): 12-24 ms off the start of a stream, up to a chunk off its end, at
  every change of rate and every resume after a pause.
- **C3 — A rate the card lacks is converted in CamillaDSP to the card's
  highest** (AsyncSinc), as Squeezelite's own resampler did before: with
  the equaliser on, Squeezelite sees the loopback, which takes every rate.
- **C4 — The headroom is the worse of 44.1 and 48 kHz, rounded strictly up
  to 0.5 dB** (the higher rates come within 0.01 dB): the design's drawing
  rounds 0.05 dB the other way, so one of the design's sample settings reads
  3 dB here against its 2.5. It moves on a fader that ramps over 200 ms; a
  rising headroom moves before the boost. **Amended 2026-11-10 (the review
  of 1.16.1, whose findings George asked to be fixed):** the higher rates
  come that close for the presets only; a treble boost of one's own rose up
  to 1.6 dB above the headroom at 96 kHz and up, so it is the worst of every
  rate the stage runs at, 44.1 to 768 kHz.
- **C5 — The design's open point on the line and the note**: the note stays
  as D3 has it (from the filters, where neighbouring boosts add up), so
  Rock's line tops out at +4 while its note says 5 dB.
- **C6 — The loopback is always loaded** (`snd-aloop`, one substream, by its
  id), and never offered as an output.
- **C7 — Switching it on or off restarts the renderers**, as a change of
  the visualiser's tuning does: what is playing stops. Whether each source
  then carries on by itself is for the device to show.
- **C8 — Native DSD goes past it** through `alsaloop`, untouched; to be
  tried with a DSD file (D7).
- **C9 — With the equaliser on, the meter sits over the loopback**, so the
  visualiser moves on HDMI at any volume type, not only on Software.
  **Mended 2026-10-26** (George: no visualiser with the equaliser on): the
  loopback took float, which go-librespot asks for first, and the meter's
  16-bit view has no float conversion. `output` now reaches the loopback
  through `copy` and `linear` to S32_LE, as under software volume; float is
  refused and go-librespot plays S32 (Finding 138, *The meter and float*).
- **C10 — CamillaDSP runs as `pi`/`audio`, at nice −10**, its websocket on
  127.0.0.1:1234; the state is one internal key in the settings database
  (backed up and wiped with the settings), each output by its card's id.

What the owner sees:

- **C11 — Delete sends an output that uses it back to Flat** (the design's
  open point); Custom moved from it keeps its bands.
- **C12 — Bands moved back to the setting's own levels are that setting
  again**, not Custom.
- **C13 — Names are unique** (ignoring case, the presets' included), up to
  40 characters; *My setting n* is offered.
- **C14 — Edit in the quick change opens the editor as a screen of its
  own**; Back returns to where it was opened. *Settings → Audio → Equaliser*
  opens the same editor inside Settings, and the row says what is in use
  (*Off*, *Rock*, *Custom*).
- **C15 — On the D-pad a band is an upright slider**: Up and Down move it,
  Left and Right go to its neighbours.
- **C16 — The routes are *internal*** until the phase closes, then
  *stable* (D9).

### After George's try (2026-10-26)

D3 as amended is built: `volume.GiveBack`, between the level and the
control only - `set_raw` writes the control's value for a level and
`get_raw` reads it back as the level, for the level control alone - so every
raw the core keeps and every renderer's number are unchanged. Claude's
decisions in it, confirmed by George the same day:

- **C17 — The note keeps its badge, the lowering** (*−5 dB*), as the design
  drew it; the editor's text says it is given back and up to which volume
  (*Lowered by 5 dB so the boost cannot clip; the volume gives it back up to
  65%*), short enough for one line on the bars. The quick change says *As
  loud as Flat up to 65% of the volume; above it, up to 5 dB quieter so the
  boost cannot clip*, and nothing when it is given back at every volume (a
  ceiling low enough). Under Fixed, the design's words.
- **C18 — A change is a short dip, never louder.** The engine gives the
  headroom back on the quiet side of each change - after the lowering when
  it rises, before it when it falls - walking the control in 0.5 dB steps
  about 10 ms apart; at once while nothing plays.

**The volume drawer's switch stands alone** (George, 2026-10-27, after the
phone remote's EQ sheet lost the box round its switch): no box, the touch
still 58 px tall. The bar's tray and the editor keep theirs, which hold
*On* / *Off* beside the switch.

### Not yet done

- The measurement through a card (*Measured before it is called done*),
  and George's ear on the presets, a dragged band and a stream's edges.
- The give-back on the device: each source's slider (Lyrion, Spotify,
  Bluetooth, the panel's) unchanged across a change of setting and on and
  off; a change of source with a boost on; the dip at a change.
- The manual's picture of the volume drawer still shows it before the
  equaliser's row; retaken with the demo library on the preview player.

## Amended 2026-11-10 (the review of 1.16.1)

CamillaDSP's unit is sandboxed: it writes nothing (`ProtectSystem=strict`, a
private `/tmp`), opens only the sound devices (`DevicePolicy=closed`,
`DeviceAllow=char-alsa rw`), and keeps no capabilities. Its websocket accepts
any configuration, and one naming a file as its playback device wrote
wherever `pi` could. The websocket listens on `127.0.0.2`, denied to plugins
(ADR-0170 as amended the same day).

## Amended 2026-12-02: a skip or a seek stutters through the stage

George still heard a short stutter at some skips and seeks on sofapi,
playing on its own with room correction on, once the group's was fixed
(ADR-0166); with room correction off it was gone
([Finding 164](../findings/164-a-skip-stutters-through-the-equalisers-stage.md)).
D6's `stop_on_inactive` stops CamillaDSP at every stop of the loopback's
playback side, a seek's or a skip's too, and the core starts it again when
it sees the stream back: some 60 ms of music lost each time, and about 2 s
when the stop is too short (3 ms or less) for the core to see, until its
check.

- **Holding CamillaDSP in the engine was tried and not kept** (Claude's
  technical call): a skip then passed as its own gap, but the engine let
  the capture go 16-61 ms after a close, where CamillaDSP itself lets go
  within 3 ms, and Squeezelite, which changes rate by closing and opening
  at once, was refused every time - then silent 5 s.
- **The stop is removed at its source for Spotify Soloist**: the plugin's
  sink runs on through a gap instead of pausing (ADR-0190 B15, plugin
  0.1.3), so the loopback never stops at a skip; it is still let go 1 s
  after the music.
- **Left as they are:** the restart at a stop of any other source
  (go-librespot's seeks); and, as shipped since D6, Squeezelite's change
  of rate at once refused 2 times in 10 while the stage is on (Finding
  164), not yet seen in a player's log.

## Amended 2026-12-04: a missed stop caught at once

George still heard, now and then, on sofapi alone with Spotify Soloist
(0.1.4, its sink kept running) and room correction on, both a short hiccup
and a gap of a second or two at a skip or the next song (2026-12-04). The
log had one *CamillaDSP had stopped under the 44100 Hz stream* that
morning (10:29), the about 2 s case of the amendment above: a stop of the
loopback's playback side of 3 ms or less, over before the look its event
brings, so the stream reads as it was while CamillaDSP has stopped, until
the check every 2 s.

- **Caught at once** (Claude's technical call): after a look that finds
  the stream as it was, CamillaDSP is asked again 30, 100 and 300 ms later
  (`eq_engine.QUICK_S`) and started on the stream if it has stopped; the
  check every 2 s stays behind it. One such check at a time, run again for
  an event that comes while it runs; looks and restarts take turns (a
  lock), since the check now runs beside the watch. A look that started the
  stream is not checked so: a fresh start may read *Inactive* for a moment.
- **Measured** on sofapi's spare `Roon` loopback, Finding 164's replica
  (a frame counter, a test CamillaDSP, the engine itself run against it),
  stops by drop and close of 0-3 ms, ten with each engine (two runs of
  five, 2026-12-04, nothing heard):
  - **as installed** (the preview `preview-soloist`): seven of ten stops
    left CamillaDSP stopped until the check, 2120-2139 ms of silence each
    (Finding 164: 2071-2092 ms); a 3 ms drop once seen at its look (88 ms);
    the two drops of 0 ms passed without a stop;
  - **with the quick check** (`fix-stage-missed-stop` 050eca40): each of
    the eight stops CamillaDSP made was caught 33-63 ms after the
    loopback's event, 124-156 ms of silence, about 90 ms of it the new
    place's start; a drop and a close of 0 ms passed without a stop.
- **Logged, to match a hiccup to its cause:** each stop of the stream and
  its return with the gap between them (*the 44100 Hz stream stopped*, *a
  44100 Hz stream again, N ms after the last one stopped*), and a restart
  under the stream with how it was found (*caught N ms after the
  loopback's event*, or the check every 2 s, still a warning).
- **Left as they are:** the restart at a stop the look does see (some
  60 ms of music, Finding 164), and Squeezelite's change of rate at once.
  The hiccup George heard is not yet matched to a cause; the new lines are
  there to match the next one.
- **Matched 2026-12-06:** two of the three restarts *caught N ms after the
  loopback's event* that day were stutters George heard. Their cause was
  Spotify Soloist's sink restarting its device when its period grew (seen
  on a replica); the plugin now keeps one period
  ([ADR-0190](0190-spotify-soloist-as-a-plugin.md) B18). The stage is
  unchanged.

## Amended 2026-12-05: 3 dB more than the curve (George)

D3 promised that nothing clips. On sofapi, CamillaDSP clipped 119 samples in
50 minutes of Spotify through the room correction (2026-12-04), lowered by
2.5 dB: events of 1-3 samples, up to 1.3 dB over full scale. The curve's
highest point bounds steady tones only. Narrow cuts ring, and every filter
shifts phase, so the parts of loud music, often mastered at full scale
already, add up to taller peaks. A simulation of four narrow cuts in the bass
and no boost, lowered by nothing under D3, reached +1.34 dBFS on such music
(research of 2026-12-05, not committed; its sources in
`~/projects/scratch/room-research/`). No lowering read off the curve can
promise *never*.

- **Decided (George, 2026-12-05): 3 dB more than the curve's highest point**,
  the margin CamillaDSP's author and Roon advise, whenever a filter is in
  the stage. Bands that only cut get the 3 dB too, though D3 lowered them by
  nothing. Chosen over 1 dB (Volumio's, short of the 1.3 dB seen), the worst
  case (about 6 dB more), the volume before the filters (ADR-0052's hardware
  volume reversed), Spotify's normalisation (his decision of 2026-10-05
  reversed), gentler cuts (a less exact correction) and a limiter (a soft
  clip colours every loud passage; a look-ahead one is not in CamillaDSP).
  D3's *never clipping* becomes *practically never*: music already over full
  scale as it arrives can still clip.
- **What it costs.** The volume gives the 3 dB back as it gives the rest
  (D3 as amended 2026-10-26), so a setting plays as loud as before up to
  the gentler top. That top is twice the lowering wide, so it widens by
  6 dB of the control: with a correction lowered 2.5 dB, from about the top
  19 % of the slider to about 38 %, where it plays up to 5.5 dB quieter than
  with the stage off (2.5 dB before). Under *Fixed* the music plays 3 dB
  quieter, and the equaliser's row says so.
- **C1 (Claude): added after the rounding to 0.5 dB**, to the worst of every
  rate, for the bands and room correction alike (ADR-0177 item 7). Nothing
  when no filter is in the stage (every band at 0 and no correction): the
  margin is for the filters, and none means no ringing. The room run's
  check sweeps keep their own lowering (sine waves, which the curve does
  bound).
- **C2 (Claude): the stage's clipped samples counted in the log.**
  CamillaDSP's count is read with the check every 2 s while it runs, and
  what it rose by is logged every 10 minutes when it rose (a count, no
  music): a clip that remains is seen. **Corrected 2026-12-06:** built on the
  belief that CamillaDSP 4.1.3 counts from each configuration it loads, the
  first build added its whole count again at every stream. On sofapi it
  logged 648, 324 and 1296 while CamillaDSP's count stood at 324, from
  before the margin (its process up since 2 December): **nothing clipped
  with the margin** in that day's listening. CamillaDSP counts for as long
  as it runs; the core's first read is where the count stands, and a lower
  one means CamillaDSP restarted (`fix-eq-margin`, cbae3205).
  In acceptance 5's session B, CamillaDSP's capture peak tells music that
  arrives over full scale from overs the filters make.
- **The margin a hidden setting (George, 2026-12-06)**, asked whether it
  should stay a fixed value or become a setting: `eq_margin`, under Audio,
  0-6 dB in 0.5 dB steps, 3 by default, not shown in Settings (`surfaced:
  false`, as `idle_close`), so it is changed through the API and kept in
  backups. 0 is D3 before this amendment. **C3 (Claude):** the core reads it
  when it starts and restarts to use a new value (`restart: "core"`, as
  `lms_server`): every headroom - the stage's lowering, the volume's give-back
  and the number in the equaliser's row - comes from the one value, read
  where they are made, and a rare change does not earn a live path.
  ADR-0022's row appended the same day.

## Amended 2026-12-13: free bands, balance, loudness and crossfeed (ADR-0197)

Phase 42 shares this stage: a setting of the owner's can be parametric (up
to twelve free bands a side, peak or shelf), and each output keeps balance,
loudness and crossfeed beside the equaliser. The stage holds twelve band
slots a side in place of the ten shared bands; it is in the path while any
of them is in use, so *Off* is bit-perfect only with all of them off. The
ten bands, the presets, their headroom and this record's decisions are
otherwise unchanged. See [ADR-0197](0197-balance-and-a-fuller-equaliser.md).

## Amended 2026-12-22: CamillaDSP restarted without the core

**Seen** (George, sofapi): Spotify through Soloist showed as playing and
nothing was heard, until the phone was connected again. The core's log: the
stream's start failed (*CamillaDSP: Cannot write to closing transport*), 15 s
after Soloist took the device; sent again, it started at once. CamillaDSP
had been restarted by hand the evening before, with the core running, and
nothing had played through the stage since. Its unit restarts it after a
crash too (`Restart=on-failure`), so the same follows any restart the core
did not make.

**Cause, two gaps:**
- The engine's websocket to the old process ended with it, and nothing read
  it until the next command, so it still looked open (`closed` is set only
  by a read or a close). The core's own restarts close it first (`_start`);
  one made elsewhere did not.
- A start that failed was never made again: the check every `CHECK_S` asked
  only after a start that had worked, and the stream played into nothing
  until it changed.

**Changed (Claude, technical):**
- `Camilla.cmd`: a command that fails on a connection made earlier is sent
  once more on a new one. Every command the engine sends sets or reads a
  value, so a second one is safe; a fresh connection that fails, or a wait
  that ran out, is not tried again.
- The check every `CHECK_S` makes again a start that did not reach
  CamillaDSP. Its first failure is logged, with the retries, and the start
  that gets through says after how many tries; a new stream counts afresh.

Tests: a real websocket cut as a process ends it, and a new one on the same
port (failed before, with the same message as on sofapi); a start that
failed, made again by the check (failed before); one warning while
CamillaDSP keeps failing. Technical guide: `docs/tech/audio-path.md`.
