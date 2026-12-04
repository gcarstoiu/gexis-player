# Finding 164 — A skip or a seek stutters through the equaliser's stage: CamillaDSP stops with every stop of the loopback; holding it would refuse Squeezelite's change of rate, so the Soloist plugin's sink runs on through a gap instead

**Date:** 2026-12-02. **For:** ADR-0162 (the equaliser, and room
correction's stage, ADR-0175), found in Phase 38. Once the group's stutter
was fixed (Finding 163), George still heard a short stutter at some skips
and seeks on sofapi, playing on its own with Spotify Soloist. With room
correction off it was gone (George, the same day).

## Scope

- **Device:** sofapi (Raspberry Pi 4, Debian 13), gexis-core
  1.18.2+git89 (the Phase 37 and 38 preview with Finding 163's fix),
  room correction on (the equaliser's stage in the path, lowered 2.5 dB),
  the Spotify Soloist plugin 0.1.2; CamillaDSP 4.1.3.
- **The logs:** the core's, the group's units' and the equaliser unit's
  journals on sofapi, 2 December 09:44-13:20, read for times and kinds of
  line only.
- **A replica of the stage, silent, on the spare `Roon` loopback:**
  - a test program plays a frame counter into `hw:Roon,0,0` (S32_LE,
    44.1 kHz, 2 channels, a 100 ms buffer), stopping 4 s in by a drop
    (`snd_pcm_drop`, then `prepare`) or a close, resuming after the gap
    10 s further on, as a seek does;
  - a second CamillaDSP (the same binary, its own port) with the
    configuration's shape from `equaliser.camilla_config` (chunksize 1024,
    rate adjust on, `stop_on_inactive`), without filters so the counter
    passes exactly, captures `hw:Roon,1,0` and plays into `hw:Roon,1,0`,
    recorded from `hw:Roon,0,0`;
  - a watcher with the core's own `parse_contents` and CamillaDSP client,
    on the Roon card's own *PCM Slave Active*, restarting CamillaDSP as
    the core does; and the core's own look-and-check logic run with gaps of
    20, 10, 5, 3, 2, 1 and 0 ms;
  - then a hold written into the core's engine (CamillaDSP running on while
    the playback side keeps its setup, stopped by the engine when it lets
    it go; never pushed), run unchanged with its own watch;
  - a close followed at once by an open at 48 kHz, as Squeezelite changes
    rate (`alsa_open`: close, then open, sub-millisecond apart; on a
    failure it waits 5 s), imitated through ctypes;
  - the Soloist plugin 0.1.2's own PipeWire and configuration, its sink on
    the Roon loopback, fed by `pw-cat` three times 2 s with gaps of 0.1 s and
    0.3 s, as shipped and with `node.pause-on-idle = false`.
- **Not covered:**
  - How long Soloist's or go-librespot's stop at a real skip lasts; the
    replica shows only that one of 3 ms or less goes unseen.
  - The real filters, the headroom's ramp and the output chain to the DAC.
  - Rates other than 44.1 kHz. Two runs per condition, one each for the
    short gaps; nothing was listened to.
  - Squeezelite itself, and the group's feeder behind the plugin's sink.

## Results

**In the group, the stream ran unbroken.** From 10:41:05, when the group
played again, to 13:18:07, when it was undone, the core started the feeder
twice, at the start of each play, and snapserver's input ended once, when
play stopped: no restart at a skip or a seek (Finding 163's fix).

**Alone, CamillaDSP stopped under the music.** sofapi played Soloist on
its own from 09:55 to 10:40. The core logged *CamillaDSP had stopped under
the 44100 Hz stream; started on it again* 7 times, every 4-7 minutes, and
restarted it twice more on a look (10:24). The core logs no skip or seek
from the phone, so they could not be matched one by one.

**Why: CamillaDSP's capture stops whenever the loopback's playback side
stops.** With `stop_on_inactive`, CamillaDSP went from Running to Inactive
(stop reason *Done*) 5-20 ms after the playback side stopped, by a drop as
much as by a close. The core starts it again when it sees the stream back:

| Condition | Gap | Silence recorded | Old place lost | New place |
|---|---|---|---|---|
| Restarted at once (the core's look) | 0.3 s | 356-364 ms | ~141-149 ms | first 8 ms lost |
| Restarted at once | 0.1 s | 160-164 ms | ~141-149 ms | first 8 ms lost |
| The core's logic | 5-20 ms | 64-88 ms | ~140 ms | first 8-16 ms lost |
| The core's logic | **0-3 ms** | **2071-2092 ms** | ~140 ms | resumes ~2.04 s in |
| Held (`stop_on_inactive` off) | 0.3 s | **300.0 ms** | 89-93 ms | intact from its first frame |
| Held | 0.1 s | **99.8-100.0 ms** | 89-93 ms | intact |

- Some 90 ms of the old place is the source's own buffer, which a drop or a
  close throws away, in every condition.
- **Restarted:** each stop adds 56-64 ms of silence, and loses another
  ~50 ms of the old place (CamillaDSP's chunk in flight and its buffer) and
  8 ms of the new.
- **Missed:** a stop of 3 ms or less is over before the core's first look,
  which finds the stream as it was; CamillaDSP stays stopped until the
  check every 2 s - a dropout of about 2.1 s. That is the warning sofapi
  logged.
- **Held:** CamillaDSP ran on through drops and closes, capturing silence
  for the gap; it does not notice the playback side closing.
- No stop replayed earlier music. Once, in the held runs only, after the
  source's final drain and close: 7.1 ms of silence, then 0.9-4.9 ms of
  audio from about 80 ms earlier (both runs).

**A held capture fixes the playback's rate.** While CamillaDSP held the
capture at 44.1 kHz, a 48 kHz stream was refused (*Rate doesn't match*,
EINVAL), as for the group's feeder (Finding 163).

**Held by the engine, a skip passes as its gap; a change of rate at once
is refused.** With the hold in the engine, a drop of 0-5 ms left 0-4 ms of
silence and one of 0.1 or 0.3 s exactly its gap, the new place intact. But
the engine lets the capture go only after the event, its look and `Stop`
over the websocket (accepted by CamillaDSP 4.1.3, state Inactive 3-40 ms
later): 16-61 ms after a close, against 0.2-3.3 ms by CamillaDSP itself
with `stop_on_inactive`. A close followed at once by an open at 48 kHz:

| Engine | Delay before the open | Opened | Refused (EINVAL) |
|---|---|---|---|
| As shipped (`stop_on_inactive`) | none | 8 | **2** |
| With the hold | none | 0 | **10** |
| As shipped | 1 ms / 3 ms | 10 / 10 | 0 / 0 |

With the hold, reopening after 3 or 20 ms was refused too, and from 30 ms
it opened. A refused Squeezelite waits 5 s before it tries again.

**The plugin's sink kept running removes the stop.**

| Sink | Through the gaps | After the last stream |
|---|---|---|
| As shipped | RUNNING, then SETUP at each stream's end (*PCM Slave Active* off), RUNNING again 66-88 ms after the next began | closed 1.01 s later |
| `node.pause-on-idle = false` | RUNNING throughout | closed 1.01 s later |

Behind it, CamillaDSP as shipped stopped at each stream's end and cut its
last 89-101 ms with the sink as shipped; with the sink kept running it ran
throughout, each stream arrived whole, and it stopped only when the sink
closed. PipeWire and WirePlumber logged no warning.

## What it means

- The stutter George still heard is the equaliser's stage's, the same shape
  as the group's: a source that stops the loopback at a skip or a seek
  stops CamillaDSP, and the music comes back some 60 ms late, or 2 s late.
  go-librespot does the same; every player with the equaliser or room
  correction on has had it.
- Holding CamillaDSP in the engine removes it, but lets the capture go too
  late for a renderer that changes rate by closing and opening at once:
  Squeezelite, refused every time and then silent 5 s. It was not kept.
- The plugin's sink kept running through a gap removes the stop at its
  source, for the equaliser's stage and the group's feeder alike, and
  changes nothing for the next stream: the device is still let go 1 s after
  the music. The Soloist plugin does so from 0.1.3 (ADR-0190 B15).
- Left as they are, and recorded in ADR-0162: the stage's restart at a
  stop of any other source (go-librespot's seeks, some 60 ms; 2 s when the
  stop is under about 3 ms); and, as shipped, Squeezelite's change of rate
  at once refused 2 times in 10 with the stage on, a 5 s silence each
  time, not yet seen in a player's log.
