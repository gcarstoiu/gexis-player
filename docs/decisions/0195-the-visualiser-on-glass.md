# ADR-0195 — The visualiser on Glass

**Status:** **Accepted** 2026-12-09 (George decided G1-G4 the same day, from
the choices and their costs below; C1 onward are Claude's, by G4).
**Amends:** [ADR-0026](0026-peppymeter-native-process-integration.md) (the
engines it vendored give way to Glass),
[ADR-0096](0096-turntable-and-cassette-skins.md) (motion drawn by Glass),
[ADR-0111](0111-skin-sets-follow-the-screen.md) (what a pack holds).
Phase 41 (`ph-glass`).

## Context

The visualiser's two drawing engines come from foonerd's forks of
PeppyMeter and PeppySpectrum, archived on 2026-10-04: they download at their
pinned commits and get no more fixes. Glass is foonerd's Rust engine for the
same PeppyMeter themes (MIT; its analyser Apache-2.0). Finding 133: cheaper
than ours on every skin measured, at a third of the memory; after Finding
134's work on ours it still costs about half (needles 6.6 % against 13.1 %,
Thorens 8.9 % against 18.0 %, ShelvesPi, its tap counted).

**Glass on 2026-12-09** (read from GitHub, not measured): 0.11.80, one
contributor, 889 commits, 358 releases, 70 commits since 2026-11-13 (about
600 in its first seven weeks). Each release is signed (Ed25519, the key in
its repository) and carries an `armv8` archive: the display `glass`, the tap
`libevotap.so` (released alone as `foonerd/evotap`, 0.1.2), `glass-serve`
for remote screens, and `evovpeg`/`evovprobe`, a static FFmpeg (GPL-3.0+)
for themes with a film. The player's state reaches the display over a
documented line protocol (`protocol 1`, the wiki's *Contracts*); the levels
only through the tap's measurement ring under `/dev/shm` (version 2, a
written contract).

**The choices put to George** (counted on 2026-12-09):

- **A. Glass as foonerd releases it**: one signed archive, pinned; we follow
  releases when we choose; a fork later if it stops (MIT).
- **B. A fork of our own**: about 30,000 lines of Rust and 29,000 of tests,
  the Rust toolchain in the build, 159 crates in `packaging/inputs.tsv`
  (154 lines in all today).
- **C. An engine of our own**: the same ground, all ours.
- **D. Ours kept**, the archived engines (4,650 lines of Python) taken into
  the repository: no saving.

Shared by A to C: the player's state from the core, start, stop and standby
under the core, the tap, every pack at every size, the settings.

## Decision (George, 2026-12-09)

- **G1. Glass as foonerd releases it (A).**
- **G2. Our present tap, if Glass can take its levels from it and every
  gain stays; otherwise Glass's own tap.**
- **G3. The skin packs take every new skin of the collection in our sizes,
  Glass's own among them**, since the visualiser moves to Glass whole.
- **G4. The decisions after these are Claude's**, to the end of the build,
  shown to George at the end.

## Claude's choices

- **C1. Glass's tap, evotap, in-line where the meter was.** Glass reads
  levels from its tap's ring alone: its input has no FIFO source
  (`crates/intake`: the ring and an idle source), and peppyalsa gives neither
  the bank of up to 256 bands per channel with its peak hold and onsets nor
  the RMS Glass's own skins draw from - so G2's condition fails and Glass's
  tap is taken. **Its PCM form, not its scope**: every chain's `type meter`
  with `scopes.0 peppyalsa` becomes `type evotap` with `ring "gexis"` over the
  same slave. The scope form crashed the playing program on S24_3LE and
  native DSD in alsa-lib's 16-bit helper (R2D2, 2026-12-09) - the crash
  ADR-0144 patched peppyalsa against, which evotap's scope does not guard.
  The PCM form passed six formats byte for byte against a `type copy` chain
  (S16 44.1 kHz, S24_3LE 96 kHz, S32 192 and 176.4 kHz, DSD_U32_BE, DSD_U8;
  plain and mmap writes) and measured a −6 dB tone as 0.50. HDMI on Fixed
  keeps no tap, as before: over `plug` it is untried on a device.
- **C2. Pinned, verified, mirrored.** `gexis-glass`: the `armv8` archive of
  Glass 0.11.80 (with evotap 0.1.2), its plugin zip's fonts and format
  icons, and the licence texts at the release's commit, each held to its
  sha256 (`packaging/inputs.tsv`); the release's `SHA256SUMS` signature
  verified with foonerd's key when the pin was taken. A new release is taken
  on purpose, never followed.
- **C3. No film decoder, no remote screens.** `evovpeg`/`evovprobe` (a static
  FFmpeg) show a video file the player plays; no source here plays one, and
  a film box shows the cover or fanart its theme names. `glass-serve` is for
  remote screens, which the player has not offered.
- **C4. A host in the driver's place plays the Volumio plugin's part.**
  `gexis-peppy.service` keeps its name and runs `/opt/gexis-peppy/host.py`:
  Glass's configuration from the core's engine file and selection, the tap's
  demand for the skin on show, the channel with the player's state (protocol
  1, Volumio's state shape), a theme's controls passed to the core's
  transport, and the fanart question Glass asks the player
  (`glass_artistfanart` on 127.0.0.1:3000) answered with the core's photos
  (ADR-0112). The core's side is unchanged but for the window's title.
- **C5. Glass runs only while shown.** It opens its window in a third of a
  second (Finding 133), so the host starts it at the flag and lets it go
  (its run flag removed; it fades and leaves) when the screen comes down;
  the core waits up to 3 s for the window, then raises it as before. Nothing
  draws hidden, where the driver ran at 5 frames a second.
- **C6. The choice of skin stays ours.** Skin type, the skin and rotation
  per track as `visualisation.json` says (ADR-0051): on a track change a
  skin in the same pack is shown over the channel, one in another pack
  restarts Glass with that theme.
- **C7. The meter service reads the ring.** Its WebSocket and PeppyMeter
  push stay, in their old units; no FIFO is made any more.
- **C8. The needles follow the volume through Glass's live gain** (Gain less
  the followed share of the cut, ADR-0146). Glass applies a gain to the
  needles only, so the bars now show the music at its own level: ADR-0146's
  bars-follow-the-whole-cut ends.
- **C9. Settings.** *Needle fall time* and *Spectrum smoothing* end (Glass's
  ballistics are its own; a migration drops the stored values); *Needle
  smoothing* is Glass's `smooth.buffer.size`; *Stepped* and *Smooth* are
  Glass's Medium and Custom at 25 redraws a second; the record speed is
  Glass's vinyl multiplier (45 rpm = 1.36); *Animate turntables and tapes*
  off is the slowest Glass turns (4 redraws a second at a tenth of the
  speed) - Glass has no still. In ADR-0022's inventory on George's
  confirmation, 2026-12-09.
- **C10. What only our driver drew ends**: the source badges and their
  slots, our gauges, fanart and text layers - Glass draws the skins' own
  indicators, gauges, fanart and texts, in its built-in fonts (PeppyFont,
  DSEG7).
- **C11. A spectrum skin of the previous engine keeps its bar count**
  (George's rule of 2026-09-23 and 2026-10-08: what fits its panel, at most
  30); the tap's bank for it is that count rounded up to 32, 64, 128 or 256.
  A skin of Glass's measures as its sections ask - over the sections the
  skin shows, not the whole file Glass's plugin reads, since our packs' files
  hold hundreds. The bars span 20 Hz to 20 kHz (ADR-0130's 50 Hz - 16 kHz
  was peppyalsa's).
- **C12. The packs** come from `foonerd/glass_templates` (once
  `peppy_templates`) at `fedd4732`, every pack of our sizes; the reviewed
  duplicates (`removed.tsv`) and corrections (`overrides.tsv`) stay, and the
  1280x720 packs are letterboxed into 1280x800 as before. peppy_screensaver's
  stock skins go (their only source is archived), and the legacy
  `gexis-skins` is no longer built (the release never carried it).
- **C13. The whole-pack check draws with Glass**: every meter of every pack,
  headless, by Glass's x64 release of the same version (`make check-skins`).
  Beyond it, every skin drawn as the host sets it up, with an invented
  track and a test signal through evotap, its fields, art, needles, bars
  and motion checked from Glass's own record of the scene (C15, C16).
- **C14. No gap between two skins** (George, 2026-12-09, on the preview:
  the visualiser stopped for a second at each track). Glass changes meters
  live only within one theme, and our packs hold dozens of themes, so a
  rotation mostly lands in another: the next Glass now starts while the
  last still shows, without a fade, and the last goes once the new window
  is there (two of Glass's windows, at most 3 s). The run flag is the two
  Glasses' one file and a Glass that leaves takes it down - asked to stop,
  SDL makes even a TERM a leaving, and the first fix had the new Glass
  follow the old one out and the host start the named skin again (George,
  the same afternoon) - so the last is ended outright (KILL) and the flag
  stood up again behind it.
- **C15. A sample-rate line centred in a box that starts left of the
  screen comes onto it** (46 of Gelo5's skins across the five sizes, found
  by drawing every skin with an invented track, George's request of the
  same day). PeppyMeter and our driver centred the line in that box; Glass
  reads a position as unsigned and draws no line. The pack build moves the
  box onto the screen about the same centre, with a width of its own,
  never narrower than the line; `fixed.txt` lists each. A negative
  position not centred in a box fails the build. **Amended 2026-12-10**
  (George's photos from sofapi: the sample rate over the clock in
  `113G5_Old Spectrum S+M`, and under the cover in `101G5_Free S+M`): the
  same difference holds for every centred skin whose line has no box of
  its own - PeppyMeter centred it in the skin's text box
  (`playinfo.maxwidth`) from its position, Glass in a box as wide as the
  line - 353 more skins, all Gelo5's but two. Each gets the skin's box as
  its own, narrowed about the same centre where it would leave the screen.
  The check that missed it confirmed only that a field was drawn at its
  position; the check after it measures where each text lands (C13).
- **C16. The skins' format badge is filled** (1,040 of the 1,116 skins
  have its place on the screen; under C10 every one was empty, since
  Glass draws it only from the track's type and the host sent none).
  Lyrion's file type (its status tag `o`) reaches the visualiser's file,
  and the host gives Glass the format for Lyrion (FLAC, MP3, DSD...) and
  the source for the others (Spotify, Bluetooth, AirPlay, radio, Roon);
  Glass draws the skin's own icon for it, else its label. A type or
  source outside those lists leaves the badge empty. *Amended 2026-12-10*
  (George, on sofapi: no source shown with Spotify): a plugin that stands
  in for a built-in source (ADR-0190 C8, Spotify Soloist for Spotify) is
  that source to the badge. It plays under its own name, which the list
  did not hold, so the badge had stayed empty. *Amended 2026-12-10* (C23):
  for a source the badge is now its renderer's mark.
- **C17. Rotation as the previous engine had it** (George, 2026-12-09, on
  the preview: the same first skin every time). With *Rotate skin per
  track* on, the first skin is random too: the host had shown the skin
  the *Skin* setting still names, a setting hidden while rotation is on.
  The skins come from a shuffled deck - each skin of the type once before
  any comes again, never the one on the screen - where the host had drawn
  each anew. A settings change while rotating leaves the screen alone
  until the next track, unless its skin has left the type; with rotation
  off the named skin is shown at once, as before.
- **C18. Skins in rotation** (George, 2026-12-09: a selection of skins
  for each skin type when rotating; the mock-ups approved the same day).
  A setting, `skin_rotation`, shown while *Rotate skin per track* is on:
  the skins ticked, in a full-screen list in sections by type (VU meters,
  Spectrum, VU meters + spectrum, Turntables, Tapes) with *All* and *None*
  per section, a tick applying at once, a name opening its preview with
  *Add to rotation* or *Take out of rotation*; the panel and the phone
  alike. The rotation is the ticked skins of the *Skin type*, at random as
  C17 deals them; none of the type ticked, every skin of the type. Under
  *All* the ticks are the rotation, a section with none ticked left out
  (Claude's call under G4, the recommendation George was shown). Ticks
  are kept across a change of type, and an empty selection is allowed.
  The core passes the ticks in the selection file (`chosen`) and each
  skin's type to the list (`optionGroups`). In ADR-0022's inventory on
  George's confirmation, 2026-12-09.
- **C19. Texts PeppyMeter drew over the foreground stay over it**
  (2026-12-10, found measuring every skin after George's photos).
  PeppyMeter, and our driver after it, drew the title, its fields, the
  time and the sample rate after the meter, foreground picture included;
  Glass draws the foreground last, above everything, so in 15 of Gelo5's
  skins a text sat under a bezel or a panel and did not show. For each,
  the pack build lifts the foreground's pixels inside that text's box into
  the background picture, and clears them from the foreground: the text
  is then drawn over the same pixels, as before, and nothing else
  changes. The boxes are listed per skin (`lifted.tsv`), measured with
  Glass's fonts, each as wide as its field's box; a picture that is not
  as listed fails the build. `fixed.txt` lists each.
- **C20. The sample rate fits its box as the old engine fitted it**
  (2026-12-10, the same measuring: 140 skins cut "44.1 kHz 16 bit" at the
  edge of the box the skin gives the line, Glass cutting a line that does
  not scroll). Our driver fitted the line first by leaving out the bit
  depth (ADR-0036 as amended 2026-10-02). The host now measures the line
  in the box and the type the skin on the screen gives it, with Glass's
  own fonts, and sends it without the bit depth when the whole does not
  fit; a skin with no box of its own for the line keeps it whole.
- **C21. Every frame looked at, and the skins' own slips corrected**
  (2026-12-10, after George's photos: the measuring above, then each of
  the 1,116 frames by eye, field-named texts making a wrong box plain).
  Reviewed per-skin corrections in `overrides.tsv` (ADR-0111's table), now
  of three kinds: a field in a box printed for another - twelve skins
  print RUNNING TIME over the time remaining and now show the time elapsed
  there, and one swaps TOTAL and ELAPSED; a text that cannot be read -
  four skins' colours on their own panels (contrast 1.1-1.4:1); and a
  badge whose box cut its label. Left as they are, the same as with the
  previous engine and listed for George: the designers' own placements
  (a cover over a tape's reels, a sample rate on a bezel, a title over
  the spectrum), weak but readable contrast, a spectrum's bars a few
  pixels past a panel narrower than its own picture, and the needles of
  a few letterboxed meters reaching into the band.
- **C22. The format pictures' waveform stands clear of the word**
  (George, 2026-12-10, after seeing bars over the word on sofapi; chosen
  from four ways shown on a mock-up). Seven picture designs, used by 23
  skins, draw a waveform mirrored about a row, its lower half running down
  into the word. The pack build redraws those sets: the waveform's upper
  half only, each bar at its full height standing on a line above the word
  (shorter where the picture has no room), the word set again in the face
  it was drawn in (DejaVu Sans Bold) and fitted to the drawn letters, the
  line under it kept as drawn, in the picture's own colour. An SVG set
  (each holds one skin) becomes PNGs in that skin's badge colour, which
  Glass takes before the SVG. The sets are listed (`equaliser.tsv`); a
  picture whose word is not found as drawn fails the build. `fixed.txt`
  lists each.
- **C23. A source's badge is its renderer's mark** (George, 2026-12-10, on
  the same mock-up: the panel's mark alone, centred in the space the skin
  gives the badge, in every skin with a badge). When Spotify, AirPlay,
  Bluetooth, the radio or Roon plays, the badge shows the mark the panel
  shows for it: Spotify's, Gexis's AirPlay, Bluetooth and radio marks,
  Roon's initial in a ring. The colours are the panel's, or its light
  theme's on a light face (judged from the skin's own pictures under the
  badge, else from a dark badge colour). The pack build draws, for
  each skin with a badge, one picture per source at the size of the
  skin's badge box with the mark centred in it: 70 % as high as the
  skin's own format pictures stand in the box where it has them, else 1.3
  times the badge's text size, at most 90 % of the box. Skins sharing a
  folder share its pictures, so each skin's carry its own name
  (`<source>_<id>.png`, the id from the skin's name), and the host sends
  that name as the badge's type when the file is there, else the source
  as before. So that every skin draws a picture, the host asks Glass for
  pictures (`playinfo.type.mode = icon`, where it set `text`); a format
  with no picture of its own still shows as its text, in the same place.
  So that formats stay as they were, the pack leaves out the format
  pictures of the Gelo5 1920x1080 folders none of whose skins asked for
  pictures, which were never shown; `dropped.txt` names them. Five
  skins' badges lay under their foreground, which Glass draws last (one at
  1280x800, two at 1480x320, two at 1920x1080, found drawing every skin of
  every pack); their foreground there is lifted as C19 lifts a text
  (`lifted.tsv`).

## As built (2026-12-09)

On `ph-glass`; the preview on sofapi from 13:22 the same day (George's
word). [Finding 167](../findings/167-glass-on-the-player-as-built.md): the
visualiser's processes at a quarter of their cost at 44.1 kHz and under
half at 192 kHz, a quarter of the memory, on the skin the device's settings
name; evotap byte for byte in six formats on the player's own build. Every
skin of the five packs drawn whole by Glass (`make check-skins`). Every
skin drawn again as the host sets it up, with an invented track and a
music-like signal through evotap: after C15 and C16, 1,111 of 1,116 show
every declared field, cover, fanart frame, badge and progress bar, and
move their needles, bars, records and reels. The five left are upstream's
and drew the same with the previous engine: two 1280x800 turntables keep
their 1920x1080 times off the screen with no room for them, one tape
deck hides its sample rate below the screen with its icon, and two video
skins have their cover box commented out.

## Amended 2026-12-17: every control of a theme (C4)

Found by George on the device after 1.22.1 reached Stable: a skin's play,
pause, stop, progress bar, shuffle and repeat did nothing. Glass's
controls send `toggle`, `play`, `pause`, `stop`, `next`, `previous`,
`volume` (a level or `toggle`), `seek` (seconds), `random` and `repeat`
(`off`, `all`, `single`); the host passed on only the first, `next`,
`previous` and the volume. In the packs, all 101 interactive meters have
at least one of the others. C4 now covers each: to the core's transport as
the panel's buttons, `stop` as a pause (the core has no stop), `single` as
the core's `one`; a command the source does not declare the core refuses.
A theme's meter arrows and exit button Glass handles itself. Fixed on
`fix-glass-controls` (5a003d15), with a test that fails before it.
