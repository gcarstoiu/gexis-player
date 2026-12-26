# ADR-0201 — The song's waveform as the progress bar

**Status:** Accepted — George, 2026-12-25 (the outcomes, the targets, both
looks and the setting). The core's part built on `ph-waveform`; the screens
are not. Phase 43.

Builds on [ADR-0200](0200-moving-through-a-track-and-one-set-of-icons.md)
(moving through a track on its bar),
[ADR-0164](0164-the-phone-remote.md) (the phone's remote),
[ADR-0166](0166-multiroom-for-every-source.md) (a member shows the leader's
playback) and [ADR-0180](0180-internet-radio-without-lyrion.md) (`mpv` on the
player).

## Context

George asked for a progress bar that draws the song's loudness from start to
end, as Plexamp's does, for the music in Lyrion's library. Lyrion keeps no
such data. What was measured and read before this record is in
[DEVELOPMENT.md](../DEVELOPMENT.md), Phase 43.

## Decided (George, 2026-12-25)

1. **For music from Lyrion's library**, the progress bar is the song's
   waveform: on Now Playing (normal screens and bars), on the phone's remote
   and its page without a screen; on the Home Assistant card later, with the
   integration's own release. Other sources keep the plain bar.
2. **A tap or a drag on it moves through the song** wherever it shows, the
   phone's remote included.
3. **A song without a waveform yet has the plain bar**, usable at once, which
   grows into the waveform when it is ready.
4. **Each song fills the height**: its loudest part reaches the top.
5. **Both looks are built**, a solid shape and separate bars, and one setting
   chooses between them and the plain bar, for the screen and the phone
   together. A waveform is the default.
6. **The targets:** on a home network a 4-minute CD-quality song shows its
   waveform within 5 s of its first start; the next song in the queue at
   once; a song played before at once, after a restart too; the music is
   never interrupted by it.

**Not approved yet:** how the plain bar turns into the waveform. A mock-up of
it is with George.

## Claude's decisions

- **C1 — The player works it out itself**, with nothing to install on the
  Lyrion server. The Lyrion plugin `nas963/lyrion-waveform` would need
  installing there, and does not run on Windows.
- **C2 — `mpv` decodes it, straight from Lyrion's
  `/music/<id>/download`**, to 11,025 Hz mono on a pipe: every format, and
  nothing written to the card. It runs at nice 19, under internet radio's
  account rather than the core's (ADR-0179), and as a process of its own, so
  a damaged file cannot take the core down.
- **C3 — 400 values a song**, each the RMS of its share of the song, 0 to
  100, 100 the loudest.
- **C4 — The playing song first, then the next in the queue**, one at a time.
  A song that is neither any more is stopped. Decoding starts 0.5 s after a
  song does, so skipping through an album reads nothing; the next song's 5 s
  after its turn comes, so it does not compete with the start.
- **C5 — Kept on the player**, in `/var/lib/gexis-core/waveforms.db`, under a
  hash of the file's address, change time and size - no path or title. A
  changed file is worked out again. At most 50,000 songs, about 25 MB; the
  longest unused go first.
- **C6 — A song that cannot be read keeps the plain bar**: tried twice in a
  session, then left until the core restarts. One that decodes short of its
  length (a cut connection) counts as not read.
- **C7 — The state says when, a route says what**: `/state` has `waveform`
  with a key, or null; `GET /waveform` answers with the values. The state is
  sent whole on every change, so the values are not in it.
- **C8 — A group's member shows the leader's**: the leader's key comes with
  its state, and the member's `/waveform` asks the leader. With the leader
  set to the plain bar, or on a release before this one, members have the
  plain bar.
- **C9 — A cue sheet's track** is read from its place in the file, which
  Lyrion's address for the track names.
- **C10 — *Plain bar* works nothing out.** What is kept stays.

## Built: the screens (2026-12-25)

- Every screen draws one component; where a look, a height or the growth is
  Claude's, it is the mock-up's: 52 px on a panel, 54 on a bar (32 grouped),
  40 on the phone's remote (30 on a short screen), 52 on its page without a
  screen.
- The remote's line takes a tap and a drag for every source that seeks, not
  Lyrion's alone.
- **The remote fits one screen without scrolling** (George, for a Pixel 10
  above all) from 412 x 640 and 360 x 640.
- Checked on a mocked player with made-up values, real touches: the growth,
  a drag, the next song, no waveform, each setting, in all four places; the
  fit at 640 to 923 px, alone, grouped, trackpad and D-pad. Not on a player
  yet; the animation waits for George.

## Amended 2026-12-26: the bar with the sound

George found the waveform behind the sound. Measured in a browser on a mocked
player: 0.65-0.80 s. The bars took a new place every 500 ms and glided to it
for 400 ms, and a page counted from when it drew, not from when the position
was told; one opened later in a song began at the last position told.

- The bars glide for the whole 500 ms to where the song will be then.
- `/state` has `position_age`, how old `metadata.position` is; the pages
  count from there, and a group's member keeps its leader's.

After: within 0.15 s on the panel, the bar and the phone's page, also when
opened later. Not measured yet: Lyrion's own position against what is heard.

## Open

- **Not tried against a Lyrion server.** The download, its Range requests and
  that a cue sheet's track downloads the whole file were read in 9.1.1's
  source only.
- **Not measured:** the times over a network and while music plays, DSD, and
  songs of an hour or more. The targets are unproven until then.
- **A Lyrion server with a password.** The player has no field for one and
  sends none, in any of its requests to Lyrion, so the waveform fails there
  as the rest of the Lyrion client does. Not changed here.
- **A song Lyrion streams from a service** (Qobuz, TIDAL, Spotty) keeps the
  plain bar: there is no file.
