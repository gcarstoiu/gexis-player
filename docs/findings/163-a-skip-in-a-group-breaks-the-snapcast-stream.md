# Finding 163 — A skip or a seek in a group stutters: the feeder is restarted at every stop, and Snapcast's client fills the gap late; kept running, the gap plays as silence

**Date:** 2026-12-02. **For:** ADR-0166 (multiroom), found in Phase 38 when
George, trying the Spotify Soloist plugin on sofapi, heard a very short
stutter at every skip and every jump within a track, as if the singing went
back and forth. sofapi led a group of two players.

## Scope

- **Device:** sofapi (Raspberry Pi 4, Debian 13), gexis-core 1.18.2+git42
  (the Phase 37 and 38 preview), leading a group of two; Debian's
  `snapserver` and `snapclient` 0.31.0.
- **The logs:** the core's, snapserver's and snapclient's journals on
  sofapi, 29 November to 2 December, read for times and kinds of line only.
- **A replica of the group's chain, silent, on the spare `Roon` loopback:**
  - a test program plays a frame counter (each frame's number in its
    samples) into `hw:Roon,0,0`;
  - a feeder runs `arecord` from `hw:Roon,1,0` into a pipe, exactly as
    `snapcast.Snapcast._feed` does;
  - a second snapserver reads it, with gexis-core's stream settings (FLAC,
    32 bits, 26 ms chunks, a second's buffer), on its own ports and kept off
    the system bus;
  - a second snapclient (`--mixer none`, latency 0) plays it into
    `hw:Roon,1,0`, which is recorded from `hw:Roon,0,0`.

  The counter shows, for every frame the client played, which frame of the
  source it was. In each run the source plays 4 s, then stops, either by a
  drop (kept open, as go-librespot and PipeWire do) or by a close. It
  resumes 0.3 s or 0.1 s later, 10 s further on, as a seek does.
- **The plugin's sink:** the plugin's own PipeWire bundle and configuration,
  with its sink on the Roon loopback, fed by `pw-cat` (from the same pinned
  `pipewire-bin`) twice with a 0.3 s gap, then left idle.
- **go-librespot:** the source of the build the player ships
  (`775ba5883`, ADR-0181), `output/driver-alsa.go` and `player/player.go`.
- **Not covered:**
  - The other member player, and what was heard. George heard it on sofapi
    in the group; the replica shows a mechanism that sounds as he described.
  - Whether a skip outside a group stutters too: no group, no Snapcast.
  - Rates other than 44.1 kHz, and renderers other than the two Spotify
    receivers: AirPlay, radio, Plexamp, Bluetooth, Lyrion in `ALL`.
  - How long Soloist's own gap at a skip lasts, which the sink's one-second
    suspend makes matter (see *What it means*).

## Results

**Every skip and seek restarts the feeder.**
- On 2 December, each of George's skips through the player, and moments
  with no command at the player (his phone's own skips and seeks), was
  followed within a second by *multiroom: the group plays 44100 Hz*. That
  line is the feeder starting again. snapserver logged *Error reading
  message: End of file* at the same moments, 12 times in eleven minutes.
- With go-librespot on 29 November (16 restarts in 3 sessions), quick skips
  restarted the feeder: three skips and three restarts at 09:23, four skips
  and three restarts around 10:12. Restarts with no new track (seeks or
  pauses) did too. Tracks loaded a whole track apart (about 20 that
  morning), which play on gapless, never did.

**Why: a seek or a skip stops the loopback's playback side, and the feeder
ends with it.**
- go-librespot seeks and changes track through `Drop()`, which is
  `snd_pcm_drop` then `snd_pcm_prepare`, the device kept open. Only a pause
  closes it (`Pause()`).
- The plugin's sink, when its only stream went away: RUNNING, then SETUP
  (stopped, its setup kept). A stream back within 0.3 s ran again on the
  same setup. Left alone, the device closed about 1.0 s later
  (`session.suspend-timeout-seconds`).
- `snd-aloop` signals only start and stop (*PCM Slave Active*). Releasing
  the setup or closing the device signals nothing. Its state shows them:
  `hw_params` reads the setup while stopped, `no setup` once it is released,
  `closed` once the device is closed.
- The core ends `arecord` whenever *PCM Slave Active* goes off.

**The replica, as the core does it today (the feeder ended at the stop and
started again when the stream runs):**

| Stop | What the client played after it |
|---|---|
| drop, 0.3 s | 0.288 s of the new place, **336 ms of silence**, then the new place again from where it broke off |
| close, 0.3 s | 0.308 s, **310 ms** of silence, then on |
| drop, 0.1 s | 0.257 s, **112 ms**, then on |
| close, 0.1 s | 0.285 s, **117 ms**, then on |

- The silence is the gap itself, played a quarter of a second too late.
  snapserver logged *End of file* and restarted the stream. The client
  logged a hard resync (`pMiniBuffer ... mean() > 50`, -334 to -112 ms) and
  inserted it.
- After two of the four, the client also nudged its timing by single frames
  every 40-60 ms for about a second.

**The pipe held open (no end of file), the feeder still ended and
restarted:** the same pattern, 0.25-0.29 s of the new place and then
85-307 ms of silence. The server noticed the gap (*onResync* 76-272 ms); the
client still resynced late. A pause in the data, however the server learns
of it, is filled late.

**The feeder kept running through each stop:**

| Stop | What the client played |
|---|---|
| drop, 0.3 s | the old place, **300.0 ms of silence**, the new place, unbroken |
| close, 0.3 s | the same, **300.0 ms** |
| drop, 0.1 s | **99.8 ms** |
| close, 0.1 s | **99.8 ms** |

- While the playback side is stopped or closed, the capture carries silence
  in real time. snapserver's stream stays continuous: no resync, no frame
  nudged.

**A held capture fixes the playback's rate.** With `arecord` holding the
capture at 44.1 kHz, a playback asking for 48 kHz was refused (*Rate
doesn't match*, EINVAL), as Finding 139 found. Setting *PCM Notify* on did
not change that.

## What it means

- The stutter is the group's, not Soloist's. Any source that stops the
  loopback at a skip or a seek breaks Snapcast's stream, and its client
  plays the gap a quarter of a second late, in the middle of the new music.
  go-librespot has done it since the group began.
- Keeping the feeder running through the stop removes it, but a held
  capture refuses another rate. The capture can safely be held while the
  playback side keeps its setup: no other stream can open the loopback
  then (it has one substream), and that stream cannot change its rate
  without releasing its setup first. Once the setup is released or the
  device closed, the capture has to be let go at once, as today, so the
  next stream opens at its own rate.
- That cures go-librespot's seeks and skips, and Soloist's while its gap
  stays under the sink's one-second suspend. A longer gap closes the device
  and ends the feeder as today.
- ADR-0166 is amended accordingly (2026-12-02).
