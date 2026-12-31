# The audio path

How sound gets from a renderer to the DAC, who decides which renderer may play,
how volume works, and how the meters and visualiser get their data.

The short version: **one renderer at a time writes to one logical ALSA device,
`output`; the core daemon decides who that is; volume is applied once, in the
output's own volume control on Hardware or in the software stage inside
`output` on Software; and a tap inside `output` feeds the visualiser.** There is no sound server and no mixing (ADR-0008).

## The audio graph

```mermaid
flowchart LR
    subgraph Renderers["Renderers (systemd units)"]
        SQ["squeezelite<br/>(Lyrion / LMS)"]
        GL["go-librespot<br/>(Spotify Connect)"]
        BA["bluealsa-aplay<br/>(Bluetooth A2DP sink)"]
        PX["Plexamp<br/>(plugin renderer)"]
        AP["Shairport Sync<br/>(AirPlay 2, plugin renderer)"]
        RN["Roon Bridge → hw:Roon,0<br/>(plugin renderer)"]
        SS["Spotify Soloist + its own PipeWire<br/>(plugin renderer, in place of go-librespot)"]
        RD["mpv<br/>(internet radio)"]
    end

    subgraph ALSA["ALSA (/etc/alsa/conf.d)"]
        OW["pcm.output_wait<br/>type evotap, blocking open"]
        OUT["pcm.output<br/>type evotap"]
        DEF["pcm.!default → output"]
        HW["hw:sndrpihifiberry<br/>DAC2 HD"]
    end

    SQ -- "-o output_wait" --> OW
    GL -- "audio_device: output" --> OUT
    BA -- "--pcm=output" --> OUT
    PX -- "ALSA default" --> DEF --> OUT
    AP -- "output_device output" --> OUT
    RN -- "gexis-roon copies hw:Roon,1" --> OUT
    SS -- "pcm.output" --> OUT
    RD -- "--audio-device=alsa/output" --> OUT
    OW --> HW
    OUT --> HW
    OW -.-> RING
    OUT -.-> RING

    RING[("evotap's ring<br/>/dev/shm/evometer.gexis.*")] -- "peak, RMS,<br/>spectrum bank" --> MS["gexis-meter<br/>(meter_service.py)"]
    MS -- "WS :8091 /meter" --> RC["remote clients<br/>(not the UI)"]
    RING --> PP["gexis-peppy<br/>(Glass, run by host.py)"]
    MS -. "optional HTTP PUT" .-> EXT["external PeppyMeter"]

    CORE["gexis-core"] -- "the output's volume control<br/>(its own, or Gexis on Software)" --> HW
    CORE -- "/run/gexis/attenuation" --> MS
```

Every arrow into the DAC is a single, unconverted stream. The DAC advertises
S16_LE, S24_LE and S32_LE at 44.1–192 kHz; a format it does not take is
refused rather than converted, because nothing in the chain is a `plug`
(ADR-0009), with one deliberate exception for HDMI described under
[Choosing an output](#choosing-an-output).

## The logical device

`image/stage-gexis/00-alsa/files/output.conf` is installed as
`/etc/alsa/conf.d/output.conf` and defines everything a renderer touches:

| Name | What it is | Who uses it |
|---|---|---|
| `pcm.output` | `type evotap` over `hw:sndrpihifiberry`, `ring "gexis"`: the visualiser's tap in line (ADR-0195) | go-librespot, bluealsa-aplay, mpv (internet radio), and (through `default`) Plexamp |
| `pcm.output_wait` | The same chain, but the slave is opened with `nonblock 0` so a busy DAC makes the open *wait* instead of failing (ADR-0095) | squeezelite only |
| `gexis_softvol`, `gexis_softvol_wait` | **With Volume on Software (ADR-0124, ADR-0127):** `evotap → copy → softvol → card`; on HDMI `evotap → copy → softvol → plug → card` (a tap there since 2026-10-07, Finding 116; HDMI on Fixed is `plug → card` with no tap). One control for both, `Gexis Playback Volume` (`Gexis` to amixer), -90..0 dB in 0.25 dB steps; at 0 dB it passes every sample unchanged (Finding 115). Before any renderer starts, `gexis-softvol-restore.service` (ADR-0140) makes the control and writes the saved level, so a renderer resuming after a power cut never plays through it at the 0 dB ALSA makes it with; the core makes it again at start and sets the same level (`softvol_boot.start_level`), parks the card's own control at 0 dB only after that level reads back, and gives the card the level back when Hardware is chosen again. On every change of output the core closes its mixer handles and frees libasound's cached configuration (`volume.forget_mixers`): a running process otherwise keeps resolving `output` to the card it first saw | every renderer, through `output` / `output_wait` |
| `gexis_eq_out` | **With the equaliser, room correction, balance, loudness or crossfeed on (ADR-0162, ADR-0175, ADR-0197):** what CamillaDSP plays to - the rest of the output's chain: `hw:` the card, `plug → card` on HDMI, `gexis_softvol → card` on Software. `pcm.output` and `pcm.output_wait` then end on the loopback, `hw:Loopback,0,0` (see [The equaliser](#the-equaliser)) | CamillaDSP |
| `ctl.output` | The DAC's control interface, so `amixer -D output` and the core reach the hardware mixer by name | gexis-core |
| `pcm_type.evotap` | Glass's tap, `/opt/gexis-glass/lib/libevotap.so` (ADR-0195): passes the stream through byte for byte and publishes peak, RMS and a spectrum bank per channel into a shared-memory ring, `/dev/shm/evometer.gexis.<pid>.<n>` (see [Meters and the visualiser](#meters-and-the-visualiser)) | loaded inside whichever renderer has the device open |

`zz-gexis-default.conf` adds `pcm.!default "output"` (ADR-0085). It exists
for software that builds its own device list and cannot be pointed at a
custom PCM name; Plexamp is the case that forced it.

**The card is always named, never numbered.** The HiFiBerry's index differs
between machines because the onboard audio devices come first; everything
uses `hw:sndrpihifiberry` or the `output` indirection. `core/src/gexis_core/alsa.py`
resolves the id to a number only at the moment it needs a `/dev/snd` path.

Why `output_wait` is squeezelite's alone: alsa-lib opens `hw` devices
non-blocking by default, so a renderer that opens while the previous one is
still releasing gets `EBUSY` at once. squeezelite then sleeps a fixed 5 s;
a blocking open removes that gap. Only one renderer is allowed to wait, so
two waiters can never deadlock each other (ADR-0095 as amended).

## The renderers

Renderers are upstream binaries, run as shipped; we configure them but do
not build or patch them (ADR-0093). Each is a systemd unit. The core talks to
each through that renderer's own control API, via an **adapter**
(`core/src/gexis_core/adapters/`). **Each runs under an account of its own**
(ADR-0179), none as `pi`, the screen's: `gexis-squeezelite`,
`gexis-spotify` (go-librespot), `gexis-airplay` (Shairport Sync and its
plugin), `gexis-snap` (the Snapcast server and client), `gexis-radio` (mpv,
ADR-0180), `roonbridge`; each
package makes its account with `systemd-sysusers`, and a unit that opens a
sound device adds `audio`. go-librespot's unit gives its folder to its
account at every start, since a restore puts the Spotify sign-in back as
`pi`'s, as archives name it. A step run as root never follows a link in a
folder one of these accounts owns (ADR-0198 F18): `lyrion-prepare` refuses
one in Lyrion's folders and its first prefs, so Lyrion does not start; the
Lyrion and go-librespot postinsts leave one as it is; the core rewrites
go-librespot's `config.yml` only as a plain file
(`device_name.rewrite_plain()`), and a rename then names Spotify as failed.
`lyrion-prepare` also gives Lyrion's first prefs - `server.prefs` still
identical to the seed, whether the package's install or this start placed
it - `dbhighmem: 0` on a Pi under 3,500 MB (ADR-0115 decision 19, ADR-0199
D9); prefs Lyrion or its owner has written are never changed.

| Renderer | Unit | Control channel (adapter) | Acquisition event | Release |
|---|---|---|---|---|
| Lyrion (LMS) | `squeezelite.service` | LMS JSON-RPC + CometD push (`adapters/lms.py`) | the player's LMS **power** going on (`power_on`) | record transport + position, `pause 1`, `power 0` |
| Spotify Connect | `go-librespot.service` | go-librespot local HTTP API + `/events` WebSocket on port 3678 (`adapters/spotify.py`) | `will_play`, `active` or `playing` events | `POST /player/pause`, short settle, `POST /player/stop` |
| Bluetooth | `bluealsa-aplay.service` (with `bluealsa` and BlueZ) | BlueZ over D-Bus (`adapters/bluetooth.py`) | `MediaTransport1` or `MediaPlayer1` appearing | `Device1.Disconnect()` |
| AirPlay (plugin, ADR-0167) | `gexis-shairport-sync.service`, with `gexis-nqptp` and the `gexis-airplay` plugin | the plugin over the socket; it reads Shairport Sync's metadata pipe and calls its D-Bus | the active-state hook asks the plugin, which sends `acquire` and lets Shairport Sync open the device on `device_freed` | `release`: D-Bus `DropSession`, then the ladder |
| Roon (plugin, ADR-0172) | `gexis-roonbridge.service` (Roon Bridge, user `roonbridge`), with the `gexis-roon` plugin | the plugin over the socket; it reads the `Roon` loopback's state in `/proc/asound` and Roon's extension API (`python3-roonapi`) | the loopback's device 0 running: the plugin sends `acquire` and copies on `device_freed` | `release`: the copy stops, and Roon's zone is paused through the extension |
| Spotify Soloist (plugin, ADR-0190) | the sandbox's `gexis-uploaded-renderer@soloist.service` (a catalogue plugin), with its own PipeWire and WirePlumber and Spotify Soloist as the plugin's children; its manifest `replaces` Spotify, so go-librespot is off while it is on | the plugin over the socket; it runs `soloist ctl` and reads `soloist ctl trace` (Soloist's local WebSocket) | the plugin sends `acquire` when Soloist starts playing | `release`: `soloist ctl pause`; its PipeWire lets the device go 1 s after the music stops |
| Plugin renderer (Plexamp) | the sandbox's `gexis-uploaded-renderer@plexamp.service` (a catalogue plugin, ADR-0174), with Plexamp as the plugin's child | JSON lines over a Unix socket (`adapters/plugin.py`, ADR-0084/0089) | the plugin sends `acquire` | the plugin is sent `release`, then the core kills the unit (ADR-0091) |
| Internet radio (ADR-0180) | `gexis-radio.service` (mpv), started by the core for a station and never enabled | mpv's JSON socket, `/run/gexis-radio/mpv.sock` (`adapters/radio.py`, `mpv_ipc.py`) | a station played through `POST /stations/play` (`station_played`): the route acquires for `radio`, then the station is loaded | `disconnect`: the stream and the unit stopped |

Notes per renderer:

- **squeezelite** runs `-o output_wait -O hw:gexislmsvol -V Master -C 1`.
  `-C 1` closes the device after one idle second. `-O/-V` point its mixer at
  a private dummy control rather than the DAC (see [Volume](#volume)).
  `squeezelite-mixer-check.sh` runs as `ExecStartPre` and refuses to start if
  that control is missing, because squeezelite would otherwise fall back to
  software volume silently (ADR-0018). The player name comes from
  `/etc/gexis/device-name.env` (ADR-0048).
  **It is our own build**, `gexis-squeezelite` (ADR-0145,
  `packaging/squeezelite/`): the commit Debian trixie packages, Debian's
  build options, and `squeezelite-downmix.patch`, which **folds a file of
  more than two channels down to stereo** in the decoder, before anything
  else sees it - the Squeezebox protocol carries two channels, and upstream
  played a 5.1 FLAC's front pair alone, refused a 5.1 WAV and kept two of a
  DSD file's channels (Finding 121). The fold-down is ffmpeg's default
  (ITU-R BS.775): left = front left + 0.707 centre + 0.707 each left
  surround, right likewise, a back centre 0.5 to both, LFE left out, every
  coefficient divided by the larger side's sum so that nothing can clip
  (5.1 plays 7.7 dB below its front channels' level). It is computed in
  double precision from every channel left-aligned to 32 bits (`downmix.c`).
  Channel orders: FLAC's specification; WAV's channel mask when the player
  reads the header itself, otherwise (the format given in Lyrion's `strm`)
  the default (SMPTE) order; AIFF the same as WAV, logged as assumed; DSF its
  channel type; DSDIFF its channel IDs.
  **DSD with more than two channels is converted to PCM** (dsd2pcm, every
  channel) and folded, even with `-D` - one-bit audio cannot be mixed. AAC
  is folded by FAAD2 itself (`downMatrix`, set upstream), 2.2-2.3 dB below
  our fold. Each folded track logs `downmix: N channels folded to stereo
  (<layout>)` at warning level, so it is in the journal. Stereo and mono take
  upstream's code path untouched: byte for byte the same output
  (`packaging/squeezelite/tests/`). **Opus** with more than two channels goes
  through opusfile's own `op_read_stereo` (George, 2026-10-13): upstream read
  every channel into a buffer sized for stereo and unpacked it as stereo,
  garbled. Not folded, until Phase 15 (`ph-mpd`): Ogg Vorbis (refused
  upstream: "too many channels") and ALAC (ffmpeg: "unsupported number of
  channels").
- **go-librespot** is configured (`go-librespot-config.yml`) with
  `audio_device: output`, `external_volume: true` (it never attenuates the
  stream itself) and `normalisation_disabled: true`, so Spotify reaches the
  DAC at full scale like the other renderers (ADR-0052 §6). Its API listens
  on a fixed port so the adapter can find it. The device name in that file is
  rewritten by `core/src/gexis_core/device_name.py`. It gets each track's
  key from Spotify's access point with the same request as librespot.
  Since late 2025 Spotify refuses that request for some accounts, a
  decision on Spotify's side (`failed retrieving aes key with code 1` in
  go-librespot's log), and go-librespot then skips the track. Upstream
  closed it as Spotify-side, not planned (go-librespot #279), and ADR-0093
  rules out patching it here: nothing on the player can change it.
  Spotify's own receiver, Spotify Soloist, is a catalogue plugin instead
  (ADR-0190, Finding 161): it carries a private PipeWire (Soloist plays
  only into PipeWire or PulseAudio) with one sink on `output`, 32-bit, no
  dither, the "Spotify" stream held at full level so the app's volume
  reaches the player's own control. Its manifest's `replaces` keeps
  go-librespot off while it is on (ADR-0190 C8), and Spotify's *Starting
  volume* shows under its heading too: a mirror of the core's `start_max`
  row, the same key and value (`settings_registry.STAND_IN_ROWS`, D7).
- **Bluetooth** is A2DP sink only (`bluealsa -S -p a2dp-sink`).
  `bluealsa-aplay --pcm=output --volume=none` keeps bluealsa in pass-through
  mode: no software volume, and no mixer for it to write. The core reads and
  writes the phone's level directly over bluealsa's D-Bus API
  (`bluealsa_volume.py`, ADR-0054 §1). With two phones it follows one, the
  one playing (ADR-0198 F6): the adapter tells it each phone's player status
  (`on_playing`); a phone connecting while the followed one plays is not
  followed, one that starts playing while the followed one does not is, and
  when the followed phone leaves the other is. Pairing is confirmed on the
  panel by the core's own BlueZ agent (ADR-0045). The device is let go
  when the phone's `MediaPlayer1` goes, or, for a transmitter that has
  none, its `MediaTransport1` (ADR-0199 B2).
- **Plexamp** is not in the image: since ADR-0174 it is a plugin from the
  catalogue (`gcarstoiu/gexis-plexamp`), run by the sandbox's renderer unit,
  `gexis-uploaded-renderer@plexamp.service`. The plugin downloads Plexamp
  itself from the pin in its archive (URL and checksum), because it may not be
  redistributed (ADR-0100), into its folder's `.cache` with Plexamp's caches,
  which backups leave out; it clears Plexamp's saved queue, settles the claim and runs
  it as its child, all in that one unit. It reaches `output`
  through the ALSA default (ADR-0085). Because Plexamp holds the device for
  ~14 s after a stop and has no setting to shorten it, the core takes it off
  the device by killing its unit rather than waiting (ADR-0091); a new play
  queue counts as an acquisition (ADR-0092). It is claimed from Settings
  (ADR-0119).
- **AirPlay** (ADR-0167): Shairport Sync 5.8.2 and NQPTP 1.2.9, built by
  us for AirPlay 2 (`packaging/shairport-sync`, `packaging/nqptp`; Debian
  trixie's is classic AirPlay only), run as `gexis-airplay` with its plugin, with
  `output_device = "output"` and `ignore_volume_control`: the sender's
  slider (`pvol` on the metadata pipe) is reported by the plugin and applied
  by the core. Its `run_this_before_entering_active_state` hook is waited
  for, so the device is free before Shairport Sync opens it. It announces
  itself through avahi, which AirPlay 2 needs (its TXT records change while
  it runs). Covers arrive as pictures and reach the core in the contract's
  `artwork` event. No transport controls are declared yet.
- **Roon** (ADR-0172): Roon Bridge, downloaded from Roon Labs when the
  plugin is switched on (`gexis-fetch-component`, unpinned and over HTTPS
  from Roon Labs' host only, the checksum of what was installed recorded;
  ADR-0172 decision 5) and updating itself in `/opt/RoonBridge`, runs as its
  own user with the system read-only and sees one sound card: `Roon`, a third
  `snd-aloop` card (`enable=1,1,1 id=Loopback,Multiroom,Roon`), granted by a
  drop-in the core writes (`plugin_permissions.apply_card`). Roon plays into
  its device 0; the `gexis-roon` plugin copies device 1's capture side into
  `output` with `arecord | aplay`, raw, at the format and rate Roon plays, and
  holds the output for 10 s after Roon lets the loopback go. Roon's extension
  gives Now Playing and play, pause, next, previous and seek; the plugin finds
  its zone by the loopback (the zone that plays while it plays) and remembers
  it (ADR-0172 decision 6). A player whose loaded `snd-aloop` lacks the card
  is marked for a reboot by `gexis-system`'s install.
- **mpv** (ADR-0180, Finding 146) is internet radio's engine, Debian's
  package, run by the core as `gexis-radio.service` under the `gexis-radio`
  account, with the system read-only and the chain's control address denied
  (`IPAddressDeny=127.0.0.2`), as for go-librespot and the plugins. **The
  unit is started when a station is played and stopped with it, never
  enabled**, so it costs nothing until then; the core's start stops one left
  running. Nothing of mpv's own is loaded (`--no-config`, no scripts, no
  youtube-dl hook). The core drives it over its JSON socket
  (`--input-ipc-server`): `loadfile` for each station, `core-idle`,
  `metadata` and `audio-params` observed, and the rate, codec and bitrate
  asked for once it sounds (mpv reports a property only when it changes).
  - **What it plays**: to `output` at the stream's own rate, in stereo
    (`--audio-channels=stereo`: a mono station otherwise decodes as one
    channel), at its own 100 % - the volume is the output's
    (`VolumeMechanism.OUTPUT`: the slider is the output's level, nothing is
    kept per station). 8 MiB ahead and no back buffer: a live stream is
    never sought. Titles are ICY's `StreamTitle` (`icy-title`) or an Ogg
    stream's own tags, read as UTF-8, else Latin-1
    (`--metadata-codepage=latin1`).
  - **A stream at 32 kHz or below is converted to 48 kHz** inside mpv (`af
    add @gexisrate:format=srate=48000`, once `audio-params` names the
    rate), so the equaliser's and room correction's stage, which cannot run
    that low (`equaliser.runs_at`), still applies; such a stream is lossy
    already (ADR-0022 [H]).
  - **Reconnecting**: FFmpeg's reconnect is on (`reconnect`,
    `reconnect_streamed`, `reconnect_on_network_error`, at most 4 s between
    tries) with a 5 s network timeout (`--network-timeout=5`), so a cut or a
    freeze goes unheard on a station that buffers more than that (ADR-0022
    [H]). **The watchdog** does the rest: mpv reports a cut and a station gone
    as an ordinary end of file, and a freeze as nothing at all, so **any stop
    of the audio while a station should play counts as a drop**
    (`core-idle`). After 10 s without audio the station is loaded again, up
    to three times, 10 s apart (`reconnecting`, try 1 to 3); then the unit
    is stopped and the radio is `not_answering`. It counts from the audio
    stopping, not from the drop - the buffer plays first, 3 to 30 s in
    Finding 146 - and 30 s of audio starts the count again. A reload once
    begun always finishes.
  - **A live stream stops, never pauses** (`release_action` `disconnect`):
    Pause, a takeover and the source switched off stop the stream and the
    unit; Play loads the same station afresh. No position, no seek. Next
    and Previous step through the favourites while a favourite plays, from
    the last round to the first, and are unavailable for any other station.
  - **A rewritten chain** (an output, the volume type, a group):
    `gexis-radio.service` is among `RENDERER_UNITS`,
    stopped with the other renderers before `output.conf` is written. It is
    not restarted with them, as it would start with nothing to play: a
    station that was playing is loaded again after (`reopen`).
  - The directory, the favourites, the logos and `/state`'s `radio` are in
    [core-and-state.md](core-and-state.md#internet-radio).
- **Any renderer plugin** declares its capabilities in its `hello`
  (`docs/PLUGIN-CONTRACT.md`): acquisition events, release action, an
  optional release ladder, controls, and how its volume is handled.
  `capabilities_from()` in `adapters/plugin.py` refuses a declaration it
  cannot act on rather than defaulting it.

A source switched off in Settings has its unit **stopped and disabled**, not
just ignored, and the supervisor refuses an acquisition from it whatever
fires (ADR-0077; `renderer_enabled()` in `__main__.py`). LMS is also treated
as off when no server is configured. Internet radio's unit is never enabled
either way (`CORE_STARTED`): off, what plays is released and the unit
stopped; on, it waits for a station to be played.

The Lyrion *server* is a separate optional plugin that runs on the device
itself (ADR-0115); squeezelite does not care whether its server is local or
elsewhere on the network.

## Arbitration: who holds the device

`core/src/gexis_core/arbitration.py` is the `Supervisor`. It is pure policy:
it never touches ALSA or a renderer directly, only adapters and two injected
callables (`device_busy`, `restore_volume`). The model, from ADR-0010 as
changed by ADR-0027:

- **At most one renderer is active. "Nobody" is a normal state**, not an
  error, and it is where the device sits between sessions.
- **Acquisition is a deliberate act** (a phone selecting the device, a phone
  connecting, LMS being powered on), never "audio started". Notification
  sounds from a connected phone must not steal the device.
- **The newest acquisition wins.** Whoever held the device is released.
- **Not a stack, no history.** When a renderer lets go, nothing is restored
  and nothing resumes on its own.
- **A takeover acts through the outgoing renderer's control channel**, so the
  app on the phone shows the truth (disconnected, paused) rather than
  "playing" into silence.

```mermaid
stateDiagram-v2
    [*] --> Nobody
    Nobody --> Active: acquire(R)<br/>R enabled
    Active --> Handoff: acquire(S), S ≠ R
    Handoff --> Active: ladder done,<br/>S is active
    Active --> Nobody: relinquish(R)<br/>(R let go by itself)
    Active --> Nobody: stop_active()<br/>(e.g. before an update)
    Active --> Active: acquire(R) again<br/>(no-op)
    Nobody --> Nobody: acquire(R)<br/>R switched off (refused)

    state Handoff {
        [*] --> Release
        Release --> Volume: device freed<br/>(or ladder exhausted)
        Volume --> DeviceFreed
        DeviceFreed --> RestartOutgoing
        RestartOutgoing --> [*]
    }
```

### The release ladder

Releasing is escalated, and every rung **polls** whether the outgoing
renderer's own process still holds the PCM (every 0.1 s), rather than sleeping
the whole grace period:

1. **Polite**: `adapter.release()` through the renderer's API, then up to
   `polite_grace` (default 3 s).
2. **First signal**: `adapter.signal_stop(force=False)`, then `sigterm_grace`
   (3 s).
3. **Second signal**: `signal_stop(force=True)`, then `sigkill_grace` (2 s).

"Still holds the device" is `alsa.device_held_by(unit)`: is that unit's PID
among the holders of the card's playback node. Checking "is anyone holding
it" would be wrong, because by then the incoming renderer may legitimately
have opened it. The card checked is whichever output is configured, not
always the HiFiBerry (ADR-0055).

The LMS, Spotify and plugin adapters send **SIGKILL** on both signal rungs.
A SIGTERM'd squeezelite, go-librespot or Plexamp exits cleanly, and
`Restart=on-failure` does not count a clean exit as a failure, so it would
never come back. The Bluetooth adapter sends SIGTERM on the first signal rung
and SIGKILL on the second. A plugin may declare its own ladder (Plexamp declares
no polite grace, ADR-0091). Every call into a renderer's API while the
supervisor holds its lock is bounded at 2 s (`RENDERER_CALL_TIMEOUT_S`), so a
renderer that stops answering cannot stall later takeovers.

### A takeover, end to end

Spotify taking the device from a playing LMS:

```mermaid
sequenceDiagram
    autonumber
    participant Phone as Spotify app
    participant GL as go-librespot
    participant SA as SpotifyAdapter
    participant SV as Supervisor
    participant ST as StateStore → /state
    participant LA as LmsAdapter
    participant LMS as LMS server
    participant SQ as squeezelite
    participant VB as Volume path

    Phone->>GL: select device / play
    GL-->>SA: /events "will_play"
    SA->>SV: on_acquire() → acquire("spotify")
    SV->>SV: enabled("spotify")? take lock
    SV->>ST: handoff lms → spotify (UI shows transition screen)
    SV->>ST: active = spotify
    SV->>LA: release()
    LA->>LMS: status (remember mode, time, playlist_timestamp, playlist_cur_index)
    LA->>LMS: pause 1, power 0
    LMS->>SQ: stop
    SQ-->>SQ: closes output_wait
    loop every 0.1 s up to polite_grace
        SV->>SV: device_held_by("squeezelite.service")?
    end
    SV->>VB: restore_volume("spotify")
    VB->>GL: hand over current DAC level (capped by start_max)
    SV->>SA: device_freed()
    SV->>LA: restart_after_release()
    SV->>ST: handoff cleared
    GL->>GL: opens output, plays
```

Details worth knowing:

- **The handoff is published before the new active renderer**, so the panel
  covers the screen before the incoming artwork can flash. The transition
  screen shows on every takeover for at least `handoff_duration` (default
  1.5 s), longer if the takeover is still in flight (ADR-0094).
- **Release before volume.** The incoming renderer's level is applied only
  after the outgoing one has let go; otherwise the outgoing audio would
  briefly play at the new level. For the same reason a volume report from
  the incoming renderer while the outgoing one is still being released is
  not applied (`Supervisor.releasing_for`); its level is set once the
  release is done.
- **LMS pauses before powering off.** A playing player powered off comes back
  "playing" and squeezelite tries to open the device immediately; pausing
  first avoids that. When LMS later takes the device back, its
  `device_freed()` resumes playback and seeks back to the recorded position,
  but only if `playlist_timestamp` shows the queue was not changed meanwhile
  and `playlist_cur_index` shows it is still on the same track (ADR-0027).
  The `restore_transport` setting can override whether it resumes.
- **The pause and power-off complete even when LMS is slow.** The supervisor
  gives `release()` two seconds and moves on; the call itself is shielded, so
  the power-off still lands when LMS answers. If LMS could not be reached at
  all, the power-off is owed and sent when the connection is back, rather
  than a player still on being read as LMS taking the device again.
- **LMS takes the device back from an owed power-off** (George,
  2026-10-12). Any acquisition cancels the debt. While one is owed, a
  deliberate play counts as LMS acquiring: the connected player going to
  `play` from a pause or stop seen on it, since there is no power-on edge to
  say so (LMS carrying on to a squeezelite that reconnects after the ladder
  does not count). A shielded release that finds LMS has acquired since it
  began neither sends its power-off nor leaves one owed
  (`LmsAdapter._acquisitions`).
- **A deliberate play takes a free device too** (sofapi, 2026-11-15). Lyrion's
  sync keeps a group's players on, so after a group ends there is no
  power-on edge; Lyrion played and the screen showed every source waiting.
  The same deliberate play on a player already on is LMS acquiring while
  nothing holds the device (`on_device_idle`: the supervisor's `active` is
  None), never taken from another source.
- **Echoes of our own release are harmless.** Releasing LMS makes LMS report
  "powered off"; that arrives as `relinquish("lms")`, which the supervisor
  ignores because LMS is no longer the active renderer.
- With `reclaim_lms` on, another source's session ending powers LMS back
  on (`_reclaim_lms()` in `__main__.py`): only a holder letting go by itself
  or its plugin going (the supervisor's `on_session_end`), never LMS's own
  power-off nor the core's `stop_active` (a change of output or volume type,
  an update, a room run) (ADR-0198 F9).

## Volume

### Volume: Hardware, Software or Fixed

One setting, `output_mode` (ADR-0127; it merged ADR-0124's Software volume
toggle into ADR-0046's Output mode).

| Mode | What happens | Claim |
|---|---|---|
| **Hardware** (default; was *Variable*) | The output's own volume control sets the level, on the scale read for that card (ADR-0117): on the DAC2 HD, `DAC Playback Volume`, 240 steps of 0.5 dB. Samples reach the card unmodified. | Bit-perfect up to the DAC chip |
| **Software** | `evotap → copy → softvol → card` (HDMI: `evotap → copy → softvol → plug → card`; the `copy` so the tap reads the music before the cut, Finding 135); the card's own control parked at 0 dB. On an output with no control of its own, `Settings.restrict` greys Hardware and `Settings.value` answers Software, the next option (`volume_mode()` in `softvol_boot.py` for start-up, shared by the core and the boot step). | Bit-perfect at 100 % only (Finding 115) |
| **Fixed** | The output's control is set to its own 0 dB (240 on the DAC2 HD) and nothing may write it; the amplifier sets the level. Volume controls are hidden, with a padlock and a reason, not greyed (ADR-0046). | Nothing in the signal path is touched |

Switching to Fixed while playing waits until playback stops, because a jump to
full scale into an amplifier set for a quieter signal is the loudest mistake
the device can make (ADR-0018, ADR-0046; `_apply_output_mode()` in
`__main__.py`). An output with no volume control (HDMI) no longer forces Fixed: Software
takes Hardware's place there (ADR-0127). Between Hardware and Software the
chain changes, so the renderers restart with the level carried across. From
Fixed to Software the software stage starts at the level before Fixed, else
at the Starting volume, else at -30 dB (`level_after_fixed()`,
`SOFTWARE_LEVEL_FIRST_DB`); nothing is published in Fixed, and the card's own
control, which Fixed holds at full scale, is never read for it. In code, `volume.fixed_output()` gates `VolumeBridge.write_hardware()`,
the one function every write to the DAC goes through.

### One DAC, many sliders

Every renderer has its own volume slider in its own app, and all of them must
end up on one hardware control without fighting over it. The rules, from
ADR-0053 and ADR-0054:

1. **The renderer's own number is the truth.** The panel is a remote control
   for the active renderer: it shows that renderer's number and sends the
   panel's changes to that renderer. LMS at 25 shows 25 on the panel.
2. **One curve, ours.** The core maps a renderer's value onto the DAC with a
   single function, `renderer_value_to_hardware_raw(value, steps)` in
   `core/src/gexis_core/volume.py`. Default is cubic over a 60 dB span; zero is
   silence, which is the bottom of the control's own range
   (`hardware_silence()`), not raw 0: on the Pi's headphone jack, which runs
   -10239..400, raw 0 is 0 dB; the `travel_curve` setting can switch to linear-in-dB.
3. **Only the active renderer reaches the DAC.** Reports from inactive
   renderers are kept for display but never applied.
4. **A renderer's value is never sent back to it.** The panel's 101 positions
   cannot represent AVRCP's 128 values exactly, so echoing a renderer's own
   value back creates a ratchet. `RemoteVolume.report()` is inbound only.
5. **The level playing leads at a takeover** (`start_guard.py`, ADR-0194).
   A renderer handed its level (Spotify, Spotify Soloist, a plugin declaring
   `volume_handed`) gets the level playing, capped at `start_max`, at once;
   for 3 s after that nothing it reports moves the sound or is answered - a
   *quiet* hold, armed whether or not the DAC came down, and armed first:
   before the DAC comes down and before the renderer is asked its scale, so
   a report in between, or a step the supervisor cuts off at 2 s, is held
   too (ADR-0198 F3). When they are up,
   `_close_hold` hands the level once more if the renderer's last report lay
   more than a phone step (7 of 100) from the level playing, so the phone
   ends showing what plays. The first report within a step of a level handed,
   in the 6 s after it, is the phone rounding it to its own steps (60 came
   back as 56 on sofapi) and is not followed. Spotify's servers send the
   phone's level 0.4 s before to 2 s after a takeover; a restarted
   go-librespot says 100. The level handed is ours, never the renderer's own
   value, so rule 4 holds.
6. **A first report above the level playing is answered, not followed** -
   the *answering* hold, after a takeover by a phone over Bluetooth that has
   not yet said its level, and for 30 s after a change of output restarts
   the renderers: a report louder than the level playing is answered by
   sending that level back through the renderer's own channel (its API, or
   the phone's AVRCP level); a quieter one is followed.
7. **AirPlay starts at the sender's level** (`start_level.py`, ADR-0193,
   kept for AirPlay by ADR-0194 D2, as it declares `app_level`): AirPlay
   cannot move the Apple device's slider, so the sender's level, which comes
   with the plugin's `acquire` as the session opens, is where it starts. The
   DAC goes to the lower of it and `start_max` in one step, up or down, and
   `start_max` is handed back only when the sender was above it, answered
   once more if a higher one repeats within 3 s. Not yet known, the DAC is
   no louder than `start_max` while the core waits up to 3 s for the first
   report. The cap holds from the start of the step, before any write
   (ADR-0198 F3).

```mermaid
flowchart TB
    subgraph In["Where a renderer's level comes from"]
        L1["LMS: squeezelite writes dummy<br/>hw:gexislmsvol → core asks LMS<br/>for its real value (JSON-RPC)"]
        S1["Spotify: go-librespot<br/>'volume' WS event"]
        B1["Bluetooth: org.bluealsa.PCM1<br/>Volume property (D-Bus)"]
        P1["Plugin: 'volume' event<br/>on its socket"]
    end
    L1 & S1 & B1 & P1 --> R["report_renderer_volume(id, value, steps)<br/>__main__.py"]
    R --> RV["RemoteVolume.report<br/>(panel shows this number)"]
    R -->|"only if id is active"| C["renderer_value_to_hardware_raw<br/>+ max_ceiling shift"]
    C --> W["VolumeBridge.write_hardware<br/>(refused in Fixed mode; ramped)"]
    W --> DAC["the output's volume control<br/>(its own, or Gexis on Software)"]
    W --> ATT["/run/gexis/attenuation<br/>(for the meters)"]

    PANEL["Panel / phone slider"] --> RVS["RemoteVolume → active renderer's<br/>set_volume / bluealsa Volume"]
    PANEL -->|"at once, ADR-0054 §6"| W
```

Mechanics behind the picture:

- **Dummy controls.** squeezelite always writes *some* mixer when LMS changes
  its volume, whether or not it is the active renderer. So it is pointed at
  `hw:gexislmsvol`, a `snd-dummy` card with no audio path
  (`gexis-dummy-mixers-modprobe.conf`). A change there is only a signal: the
  `DummyMixerBridge` sees it, waits for the control to settle (LMS fades the
  volume on pause, and the fade must not be taken as a level), and the core
  asks LMS over JSON-RPC what its volume really is (ADR-0054 §2). A second
  dummy, `gexisbtvol`, is still created but no longer used.
- **No number of its own** (`VolumeMechanism.OUTPUT`, ADR-0180): internet
  radio's mpv plays at its own 100 % and keeps no level, so the slider is
  the output's level, written straight to its control. mpv has a volume of
  its own; a second number to keep in step would only be one more way for
  the two to disagree.
- **Ramping.** `write_hardware()` walks the control to a new target one raw
  step of the output's own scale at a time (0.5 dB on the DAC2 HD, 0.25 dB on
  the software stage), capped at about 120 ms, so a slider drag that arrives as a few
  samples sounds like a slide rather than a staircase. A newer target cancels
  the ramp in flight; the final target is always written (ADR-0052 §4).
- **Echo suppression** in `VolumeBridge` is value-matched: it drops exactly one
  incoming report that carries the value it just wrote, never a time window,
  so a fast genuine drag is never swallowed.
- **On acquisition** the renderer is *asked* where its level is
  (`acquire_volume()`), and that value is applied. Renderers whose answer is
  not meaningful (go-librespot under `external_volume`, plugins declaring
  `volume_handed`) are instead *handed* the level already playing, capped at
  `start_max` (`hand_level_to()`, ADR-0054 §5), and held quietly for 3 s
  (rule 5); AirPlay starts at the sender's level instead (rule 7).
- **Ceiling.** `max_ceiling` (a percentage) shifts the top of every scale down
  rather than clipping, so 100 in any app means the ceiling (ADR-0052 §3).
- **Mute** remembers the level and writes silence, the bottom of the
  control's range; any other change ends mute (ADR-0034). A new *Maximum
  volume* or curve is no change of level: it moves the level unmuting gives
  back, and the mute stays (`Mute.keep`, ADR-0198 F5). **With Fixed**
  (ADR-0165) it writes the control's silence straight to it
  (`VolumeBridge.write_fixed`, the echo window armed, so no renderer is told)
  and full scale back; an output with no control of its own has no mute. A
  change of volume type or of output, or a restart, ends it. **A mute from
  Lyrion** (a Lyrion app, Home Assistant's Squeezebox integration) arrives as
  a negative `mixer volume`: `LmsAdapter` tells `on_mute_change`, which mutes
  the output while Lyrion holds the device, and a player muted there takes
  the device muted; the level waits for the unmute, which reports it again
  (ADR-0198 F8).
- **Single-value controls are read.** A control with one value (the jack's
  `PCM`, many USB DACs) prints as `Mono:` rather than `Front Left:`, and both
  forms are parsed.

### Choosing an output

`core/src/gexis_core/outputs.py` (ADR-0055) discovers playback cards (skipping
the dummy cards), labels them, and notes which have a volume control and
whether an HDMI connector has anything plugged in. Each card brings its own
control name (`DAC` on the HiFiBerry, something else on the headphone jack,
none on HDMI) and its own scale, read per card (ADR-0117). A USB card, which
the driver calls "USB Audio" whatever it is, is named from its device's
`manufacturer` and `product` in sysfs (`usb_name`; "SMSL USB AUDIO" reads
"SMSL USB DAC"), the driver's name kept as `aka` so a choice stored under
it still resolves. `usb_details` adds the line shown under it - the USB
generation from sysfs `speed`, the highest rate and bits and any native DSD
format from the playback half of `/proc/asound/cardN/stream0` - passed to the
Output row as `optionNotes` (`Settings(option_notes=...)`). Under an HDMI
port, `hdmi_sound` reads the port's ELD (`/proc/asound/vc4hdmiN/eld#*`, sent
by the connected device): its `monitor_name` and the highest rate and bits of
its LPCM entries, or *takes no sound* when it lists none. Only PCM: the Pi
sends no DSD, Dolby or DTS over HDMI, and two channels until Phase 15 (`ph-mpd`). The
core names the screen's port by the screen's model (`_output_line`, as
`_port_line` does for the Screen port tile).

**A card that takes 32-bit and not 16-bit is widened** (ADR-0143, Finding
120): `widens()` reads the formats `needs_plug` asked for, and `render`
puts `type linear` with slave format `S32_LE` between the chain (meter, or
meter and software stage) and `hw:`. It pads 16 and 24 bits and never
changes the rate - not `plug`. **A card above 384 kHz** gets
`GEXIS_SQUEEZELITE_OPTIONS=-r <rates up to 384000>` in
`/etc/gexis/squeezelite.env`, written with `output.conf` (and Squeezelite
restarted at the core's start when it changed, unless the card is playing),
because above 384 kHz Lyrion's PCM opened the card at 44.1 kHz; with the list,
a 705.6/768 kHz stream is refused instead (Finding 120); Squeezelite's unit
reads it unbraced, so the empty value of every other card adds no argument.

**Squeezelite converts only the rates a card lacks** (ADR-0155, Finding
130). `squeezelite_options` adds `SQUEEZELITE_RESAMPLE` (`-R -u vEX`) for
every card: soxr at very high quality (`v`), only when the card lacks the
track's rate (`E` - everything the card takes is untouched, bit-perfect), to
the card's highest rate (`X`). Without it a USB-to-optical adapter with no
88.2 or 176.4 kHz left Lyrion silent: Squeezelite could not open the card at
those rates. With native DSD (`-D`, ADR-0144) the resampler is left out, as
it would turn DSD into PCM. Plexamp converts such rates itself (measured).

**A tested USB card is known by its USB id** (`usb_id`, `vendor:product`
from sysfs; ADR-0155). `TESTED_USB` marks it *Tested* in Output, as a board
on the list; `FIXED_BY_DEFAULT_USB` makes Fixed, not Software, stand in for
Hardware on it - at start-up (`softvol_boot.volume_mode`) and in Settings
(`restrict(..., instead=FIXED)`) - since it feeds a device with its own
volume. An owner's own choice of Software or Fixed stands.

**What a card takes is asked once per device** (Finding 125 #15,
2026-10-14). `needs_plug` plays a second of zeroes to ask, so its answers -
formats, lowest and highest rate, the rates it takes - are kept by card id,
with the device that gave them (`_asked_of`): for a USB card its sysfs path,
bus number and device number, which the bus gives anew at every plug-in. Before
`needs_plug`, `widens`, `squeezelite_options` or `native_dsd` read them,
`_current()` drops them when that device has changed, so a DAC unplugged and
another with the same card id plugged in is asked again rather than
inheriting the first one's widening, rates and DSD. An I2S board or HDMI
keeps its answers for the life of the core: only a reboot changes them.
aplay prints a card's rates as a range even when it takes only some of
them (the USB-to-optical adapter: 44.1, 48, 96 and 192 kHz), so a card
not behind a conversion is then asked each standard rate in the range
(`_probe_rates`: alsa-lib's `snd_pcm_hw_params_test_rate`, which sets and
plays nothing); `takes_rate` answers from that list, the range standing
only when the card cannot be asked.

**Native DSD** (ADR-0144): `native_dsd()` names the card's DSD format from
the same question (`DSD_U32_BE` first). With the volume Fixed (`write(...,
fixed=True)`, from the start-up, an output switch and every change of volume
type), the options gain `-D :<format>`, and `output_wait` - Squeezelite's
chain - goes to `hw:` without the widening step, which takes PCM only.
`output` keeps it. The tap stays: evotap, in line rather than an ALSA scope,
passes DSD through byte for byte and measures it by its density (ADR-0195;
until then `peppyalsa-skip-non-pcm.patch` kept ALSA's meter from aborting
the renderer on DSD). The Volume row's Fixed note names the DAC (`_volume_notes`).
A DSD file of more than two channels is converted to PCM and folded down to
stereo regardless (ADR-0145, above).

**The jack stands in for an HDMI output with nothing connected** (ADR-0141
D5): `outputs.in_force(stored)` returns the stored output, or the jack while
it is an HDMI port whose connector is not connected; every lookup in the core
goes through it, so the chain, the mixer and the volume follow. **A stored
output that is not there at all** (a USB DAC or optical adapter off, unplugged
or not found yet at boot) has `resolve`'s fallback standing in for it, and
`in_force` says so too (ADR-0198 F1). `_fixed_wanted` is never true while
another output stands in (Fixed would be full level into headphones or an
amplifier); a start on a stand-in for a stored Fixed puts it at the *Starting
volume*. `_watch_standin` polls every 3 s and calls `_switch_output` when
the card in force changes under the same stored choice (`standin_due`);
`_standin_note` is the Output row's note. It measures against what the last
switch put in force (`output_seen`, set by `_switch_output` before its first
await, and by the start, so an output found before the watcher's first look
is switched to), and switches only under the `volume_change` lock, looking
again once it holds it (Finding 125 #10): a user's own change of output is
not taken for a port going or coming back and switched a second time.

Choosing one does not restart the core. The core first stops whoever is
playing (`Supervisor.stop_active`, as a change of volume type does; George,
2026-10-12), so nothing resumes onto the new output by itself and the next
source is a new takeover under its *Starting volume*; the output row runs
`_change_output()`, which holds the `volume_change` lock a change of volume
type takes, so the two never interleave. It then stops the renderers,
rewrites `output.conf` (ALSA reads it only when a PCM is opened), frees its
own mixer handles and libasound's cached configuration
(`volume.forget_mixers`), puts the new output's volume type in force -
forced, whatever a group's mirrored state says, and only now, so Fixed's full
scale reaches the new card and no other (ADR-0198 F2) - makes the software
control at the remembered level when Software is in force, and starts the
renderers again. An output that is not Fixed after one that was starts at the
level before Fixed, no louder than the *Starting volume*
(`level_after_fixed(..., capped=True)`), never at an app's recorded level
(ADR-0198 F2, F4). Renderer plugins
(Plexamp) are stopped and restarted with the built-ins, since they play
through the same `output`; only sources that are switched on are restarted
(`_restart_renderers()`), so a switched-off source stays off. Every level kept
as a raw number - the one shown, Mute's, and the one before Fixed - is carried
to the new output's scale through dB (`carry_raw()`, `_carry_levels()`); the
one a measurement keeps is stored with its scale and carried when it is put
back, after a restart too (`keep_level()`, `level_kept()`); in
Hardware the new card is given the level shown, in Fixed it is set to full
scale. For 30 s afterwards
the start guard answers a renderer's report above the level playing
(`RESTART_HOLD_S`) - now only for a source that took the device while the
output was changing, since the one playing was stopped first.

The chains `outputs.render()` writes:

| Output and mode | Chain |
|---|---|
| Hardware | `evotap → card` |
| Software | `evotap → copy → softvol → card` (`Gexis`, -90..0 dB, 361 steps of 0.25 dB) |
| HDMI on Software | `evotap → copy → softvol → plug → card` |
| HDMI on Fixed | `plug → card`, no tap |

HDMI accepts only IEC958 subframes, so no renderer can open it raw and a
`plug` converts: conversion is allowed only where bit-perfect is already
impossible. HDMI has no control of its own, so Hardware is greyed there and
Software takes its place (ADR-0127); Fixed is only ever the user's choice.
The greying follows the output the moment it is chosen
(`_restrict_for_chosen_output`, in `output_device`'s callback), before the
switch itself runs: setup writes the volume type straight after the output.
With the softvol between them the tap works on HDMI (ADR-0055 §6 as
amended, Finding 116). ALSA's meter, the tap until ADR-0195, crashed the
renderers straight over a plug, so HDMI on Fixed has no tap and no
visualiser levels; evotap over `plug` is untried on a device, and the chain
is unchanged.

## The equaliser

ADR-0162, Finding 138; ADR-0197 for free bands, balance, loudness and
crossfeed. Off - and with balance centred, loudness and crossfeed off, and no
room correction - nothing below exists and `output.conf` is exactly what it
was: bit-perfect. Otherwise, for the output in use:

```text
renderer → pcm.output (evotap; integers only) → hw:Loopback,0,0
           hw:Loopback,1,0 → CamillaDSP → gexis_eq_out → card
CamillaDSP: headroom (Aux1) → each side's 12 band slots → each speaker's room correction
            → loudness → [crossfeed: 2→4 mixer, filters, 4→2] → each side's balance (Aux2, Aux3)
```

- **The loopback** is `snd-aloop` with one substream, by its id `Loopback`
  (`/etc/modprobe.d/gexis-loopback.conf`, loaded at boot; the engine loads it
  on a player updated since its last boot). It is never an output
  (`outputs.OURS`), and while it is in the path arbitration asks who holds
  *its* playback node (`alsa.set_renderers_card`), since CamillaDSP holds the
  card.
- **CamillaDSP** (`gexis-camilladsp`, upstream's aarch64 release) runs as
  `gexis-equaliser.service`, started and stopped by the core only, waiting
  on a websocket at `127.0.0.2:1234`. `eq_engine.py` drives it. Its unit
  can write nothing (`ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`)
  and opens only the sound devices (`DevicePolicy=closed`). The websocket
  takes any configuration from whoever reaches it, so it listens on
  `outputs.CONTROL_HOST`, a loopback address of the chain's own that
  plugins' units are denied (`IPAddressDeny=`; the review of 1.16.1), and
  so are the panel's browser, the Lyrion server, Roon Bridge, go-librespot,
  Squeezelite and Shairport Sync.
- **One stream at a time, at its own rate.** Whoever opens the loopback
  first sets its rate, format and channels, and it cannot be held across a
  change of rate (a 96 kHz stream opened while 44.1 kHz was held is given
  44.1). So CamillaDSP is configured only once a renderer has opened it: the
  engine watches the loopback's controls (`alsactl monitor hw:Loopback`),
  reads *PCM Slave Active/Rate/Format/Channels* from device 1 and sends the
  configuration at exactly those; CamillaDSP lets the loopback go when the
  stream ends (`stop_on_inactive`). Every 2 s while a stream plays, the
  engine also asks CamillaDSP whether it still runs, and starts it on the
  stream again if it stopped while the loopback still carries it: a stream
  that stops and starts within one look leaves the controls as they were
  (sofapi, 2026-11-15, leaving a group: Lyrion played into nothing until a
  pause). The same check makes again a start that did not reach CamillaDSP,
  and the engine's connection to it is made again once when a command fails
  on a connection made earlier: CamillaDSP restarted without the core (by
  systemd after a crash, or by hand) leaves that connection to the old
  process, and the next stream's start failed on it (sofapi, 2026-12-22:
  Spotify played into nothing until it was sent again). A stop that short (3 ms or less, Finding 164) is caught sooner:
  after a look that finds the stream as it was, CamillaDSP is asked again
  30, 100 and 300 ms later (`QUICK_S`), so it costs a fraction of a second
  rather than the 2 s until the next check. Each stop of the stream and its
  return is logged with the gap between them, and a restart under the
  stream with how it was found. Measured: 12-24 ms off a stream's start
  and up to a chunk off its end, nothing inside it - so at every change of
  rate and every resume after a pause (Squeezelite lets the device go 1 s
  into one). A rate the card lacks is converted to its highest
  (`AsyncSinc`), as Squeezelite's own resampler would, since Squeezelite
  now sees the loopback, which takes every rate. One of 32 kHz or below,
  where the 16 kHz band would sit at half the rate, which CamillaDSP refuses,
  is converted to 48 kHz where the card takes it, else to its highest
  (`eq_engine.playing_rate()`; a card's highest can be 768 kHz, where the
  stage's cost is not measured).
- **The bands** are twelve `Biquad` slots on each side (`band_l_1` …
  `band_r_12`), all in the pipeline at 0 dB too, so a change of setting -
  ten bands or free ones - changes values, never the pipeline's shape
  (ADR-0197 C1). Ten bands fill the first ten slots of both sides with
  Peaking filters (Q √2, 31.25 × 2ⁿ Hz); a parametric setting fills each
  side's own with its bands, Peaking, Lowshelf or Highshelf (10 Hz-20 kHz,
  ±20 dB, Q 0.1-20). A change is a `PatchConfig` of the slots that moved,
  type, frequency, gain and Q together: CamillaDSP 4.1.3 swaps a biquad's
  coefficients and keeps its state for any of them. Its GraphicEqualizer is
  not used, because it rebuilds its filters on each change and clicks
  (Finding 138). **How a change is heard** (`equaliser.stage_moves`, Finding
  169): a jump in the response clicks even with the state kept, so a band
  moves at once by up to a third of an octave, 2 dB and a doubling of its
  width; further, in up to four parts 30 ms apart, the fader lowered by the
  most any part needs; anything else - a band's type, another setting, a
  band taken out, loudness on or off or where it starts or its strength,
  crossfeed - is **ducked**: the
  headroom fader 60 dB down over its ramp, the change, and back, about
  0.3 s of near silence in place of a click.
- **Balance** (ADR-0197 G1, G2) is a `Volume` filter on each side, on faders
  Aux2 and Aux3, ramped over 200 ms: the side it leans away from is turned
  down by the balance, up to 12 dB, the other not at all. A cut: no
  headroom. In the pipeline always, at 0 dB centred. It comes after room
  correction's level match (ADR-0187 D2) and adds to it; the Balance row's
  note names that match as the stage plays it (G11,
  `room_correction.level_note`).
- **Loudness** (G5, G13) is a `Biquad`, a first-order low shelf at 150 Hz,
  whose gain the engine sets from the player's level in dB (the level
  control's scale, before the give-back): none at its reference and above,
  linear in dB below it, up to 20 dB. It follows ISO 226's curves within 1 dB
  from 31.5 Hz to 1 kHz, down to 40 dB lower (Finding 171). **Where it starts
  and how strong are each output's** (G8): the start a position of the volume
  in per cent (65 by default), turned into the reference in dB by the volume's
  curve and maximum (`volume.percent_db`; the stage follows when either
  changes); the strength its gain 20 dB below the reference (1-20 dB, 9.5 by
  default). A change of volume moves the gain by at most 1 dB every 30 ms, the
  level read again before each part, its headroom raised before the first and
  lowered after the last. Off is 0 dB. Not under Fixed volume, which has no
  level. CamillaDSP's own `Loudness` filter is not used: its shelves (70 Hz,
  3.5 kHz) are fixed and do not follow the curves.
- **Crossfeed** (G7) is bs2b's three presets as CamillaDSP filters, after
  Wang-Yue's camilladsp-crossfeed: a mixer from two channels to four, a low
  shelf (Q 0.5) on each direct path, a first-order lowpass at 650 or 700 Hz
  and its gain on each cross path, and a mixer back to two. Its mixers are in
  the pipeline only while it is on, so switching it rebuilds the stage, under
  the duck; a change of strength patches its filters, ducked too.
- **The headroom** (D3) is the combined curve's peak at the worst of every
  rate the stage runs at (`equaliser.RATES`, 44.1 to 768 kHz: near half the
  lower rates the top bands narrow, so a treble boost peaks higher at the
  higher ones), rounded up to 0.5 dB, and `MARGIN_DB` (3 dB) more whenever
  a filter does anything (D3 as amended 2026-12-05: the curve bounds steady
  tones only, and narrow cuts ring; 119 clipped samples in 50 minutes on
  sofapi with the curve alone), on the fader Aux1 of a `Volume` filter that
  ramps over 200 ms. **With free bands, loudness or crossfeed** it is the true
  curve of each side - shelves included, from 5 Hz, room correction's
  filters as measured, loudness's shelf at the player's level (each boost
  rounded up to 0.5 dB) - and crossfeed's bound (each ear's own side through
  the direct path plus the other side's through the cross path, in phase),
  at the worst rate (`equaliser.stage_headroom_db`), read on the curve's
  points and at each filter's own turning points - a peak's centre, a
  resonant shelf's two - which the points' 1/24 octave can miss (ADR-0199
  A3); ten bands with none of them are worked out as before. **Loudness's
  share moves with the volume**:
  the lower the level, the more boost and the more headroom, all of it
  given back where the volume has room to; at high volume there is none,
  so the top of the slider loses nothing. A rising boost waits for its
  headroom, as a band does. The margin is a hidden setting, `eq_margin` (0-6 dB in
  0.5 dB steps, not shown in Settings), read when the core starts; a new
  value restarts the core. With every band at 0 and no correction it is 0. The
  room run's check sweeps play the curve's peak lower, without the margin
  (`curve_headroom_db`). CamillaDSP's clipped samples are read with the
  check every 2 s while it runs (its count starts again with each stream's
  configuration), summed, and logged every 10 minutes when there were any
  (`eq_engine.CLIPS_S`). It is set before each stream starts; when
  it rises the fader moves first and the bands follow the ramp. **A stream
  starts with the `Volume` filters unramped** (`camilla_config(ramps=False)`):
  each begins where its fader is set, where with a ramp the headroom began at
  0 dB and took 200 ms to come down, and the loudest settings clipped there
  (Finding 169); once CamillaDSP runs, a `PatchConfig` gives them their ramps
  back (`eq_engine._ramps_on`), and live changes wait for it.
- **The volume gives the headroom back** (D3 as amended): the level control
  after CamillaDSP - the card's own or the software stage - cuts that much
  less, so a setting plays as loud as Flat at the same level. Within twice
  the headroom of the control's 0 dB the control travels half as far, so
  the slider keeps working to the top, where the setting plays the headroom
  quieter. It lives only between the level and the control
  (`volume.GiveBack`): `set_raw` writes the control's value for a level and
  `get_raw` reads it back as the level, for the level control alone, with
  what was written kept so an echo is the level written; every raw the core
  keeps and every renderer's number stay as they were. The engine gives it
  back on the quiet side of each change (after the lowering when it rises,
  before it when it falls) in 0.5 dB steps, and at once while nothing plays
  (a change made while a stream starts waits for the stage to have it,
  ADR-0199 A2); a step re-writes the level last queued to the control, so a
  volume ramp beside it still ends at its target (A1); the start, the boot
  step (`softvol_boot`) and a change of output put it in
  force before the level is read or written; a change of output or volume
  type restarts the stage, which tells the volume again even at the same
  headroom, and the volume moves it to the control now in use. Not under
  Fixed, where the control holds full scale under any give-back.
- **The tap** stays before it, over the loopback (D4): the visualiser
  shows the music as it arrives, on every output, HDMI included. `output`
  reaches the loopback through `copy` and `linear` to S32_LE, so float is
  refused: go-librespot asks for float first, and ALSA's meter, the tap
  until ADR-0195, had no float conversion in its 16-bit view - it switched
  itself off and the visualiser had nothing while Spotify played. The chain
  is unchanged under evotap. `output_wait` (Squeezelite, integers and
  native DSD) keeps the loopback itself.
- **Native DSD** (D7): a DSD format on the loopback starts `alsaloop` to the
  card instead of CamillaDSP, untouched; the equaliser's state says `dsd`.
- **The stage coming in or going out** - the first of the equaliser,
  balance, loudness, crossfeed or room correction coming into use, or the
  last leaving it (`eq_control._path_change`) - writes `output.conf` again
  and restarts the renderers, under the same lock as a change of output; every rewrite of the
  chain restarts CamillaDSP, which reads ALSA's configuration only when it
  starts.

The state is kept in the settings database (`_equaliser`): for each output,
by its card id, `on`, the setting (`sel`, `from`), the ten bands or the free
ones (`pbands`, left and right), `balance`, `loudness`, `loudness_start`,
`loudness_strength` and `crossfeed`; and the owner's list, each ten-band or
parametric, a headphone profile marked with its origin and credit. It is
read leniently: a malformed part is dropped and logged once, and the rest
kept, so a hand-edited or restored row cannot stop the core (ADR-0199 A4).
Settings → Audio's *Balance*, *Loudness*, *Loudness starts below*, *Loudness
strength* and *Crossfeed* rows read and write the output in use's (the plain key written
by Settings is moved into this state). The stage is in the path for an
output when any of these is in use (`OutputEq.stage_wanted`); a measurement
of the room flattens the bands and hears none of balance, loudness or
crossfeed. `/state` carries it as `equaliser`; the routes are in
[api.md](api.md).

**Headphone profiles** come from OPRA (ADR-0197 G6; data CC BY-SA 4.0):
`headphones.Catalogue` fetches `database_v1.jsonl` over https from OPRA's mirror for
open-source players when first searched, keeps a compact copy in
`/var/cache/gexis-core/opra.json` for 30 days (an older one when OPRA
cannot be reached), and searches it by the start of each word of the maker
and model. The download (about 13 MB) is read by a process of its own,
`python -m gexis_core.headphones`, which writes that copy: read in the core
it left the core about 120 MB larger for good (Finding 169). The core holds
the copy (about 40 MB) from a search until ten minutes after the last
(`IDLE_S`). A profile with a band type the stage lacks (five have a
low-pass) or past its limits is left out (nine of 12,594 on 2026-12-13).
Added, it becomes one of the owner's settings, both sides the same; its
preamp line is not used, the headroom being worked out from the bands. The
sheet shows OPRA's logo, licence and link, and each profile's maker, as
OPRA's README asks.

## Room correction

ADR-0175 (the bass) and ADR-0177 (the full range). **It shares the
equaliser's stage**: the loopback and CamillaDSP are in the path when either
is on for the output in use (`outputs.eq_in_path` asks both), and with both
off nothing below exists - bit-perfect, as before.

```text
hw:Loopback,1,0 → CamillaDSP (headroom fader, ten bands, then on each speaker its delay and fourteen filters) → gexis_eq_out → card
```

- **The filters** are Peaking filters, fourteen slots for each speaker
  (`room_l_1`…`room_r_14`, a `Filter` step on channel 0 and one on channel
  1, after the bands): the first eight the bass's cuts, never above 0 dB;
  the last six the broad corrections above the bass, within ±3 dB. All
  twenty-eight are in the pipeline whenever the stage runs, at 0 dB when
  unused, so switching room correction on or off while the equaliser is on,
  the reach (*Bass* sets the six to 0 dB), *Hear it without* (all of them at
  0 dB) and a new measurement are each a `PatchConfig`, heard at once; with
  the equaliser off, switching it on or off reopens the output as the
  equaliser's switch does. Native DSD goes past it with the equaliser.
- **The speakers' delay** (ADR-0185 D2): a `Delay` filter first in each
  speaker's step (`room_l_delay`, `room_r_delay`, in ms), at 0 ms unless
  the measurement timed the speakers apart - then the nearer one's, so both
  arrive at the seat together. Played at either reach, out with *Hear it
  without*; patched like the filters. A group's timing (ADR-0166 D7) is
  unchanged: it reckons with CamillaDSP's hold, not its filters, and the
  further speaker is not delayed.
- **The headroom** (ADR-0177 item 7): the broad corrections may raise, so
  every filter of the measurement joins the curve the signal is lowered by
  before the bands (`equaliser.headroom_db(gains, lift)`, the same rule as
  the bands' D3), whatever the reach or *Without* plays - so the three
  compare at one level - and never less than the bands' own. The volume
  gives it back as it gives the equaliser's, the equaliser on or off
  (`eq_control.give_back_for(..., lift=)`); under Fixed the music plays that
  much quieter. The equaliser's own note still says the bands' lowering
  alone.
- **The measurement** (`room_run.py`) holds the device as an update does
  (arbitration's `frozen`, then `stop_active`): nothing can play until it
  ends. It brings the stage into the path if it was not, with the bands flat
  and no filters - the room as it is - sets the output to its maximum
  level (100 % of *Maximum volume*; Fixed stays fixed), and puts both back
  at the end: the chain is written again whenever it is not the one wanted
  then, as when the equaliser was switched on or off during the run (which
  only syncs while a run needs the stage). Its signals are played into
  `output`, as a renderer's music is (`aplay`, S32_LE, 48 kHz, one speaker
  at a time, then both), and recorded from the
  UMIK-1 (`arecord` through `plughw`, mono 48 kHz), found by its USB
  identity `2752:0007` and its capture volume set to the full.
- **The level step**: the quiet room recorded first; then band-limited pink
  noise from −54 dBFS in 3 dB steps until the microphone reads about 60 dB
  SPL (George, 2026-11-05; its calibration's sensitivity line read as REW
  does: the RMS level at 94 dB SPL at full capture volume). The noise goes
  no higher than −12 dBFS, where its peaks come near full scale; short of
  the aim there, with the microphone following it, the sweeps are set the
  rest of the way from its last reading, until their peaks reach −1.5 dBFS
  (about −8 dBFS in the band for a sweep to 20 kHz, which has less of itself
  there than one to 1 kHz had). Short of the aim at that by more than
  1.5 dB, the run stops and asks (`short`, ADR-0187 D12): *Try again*, or
  *Carry on anyway*, which takes a level from 45 dB and 15 dB above the
  noise; below that, *too quiet*, *Try again* only - also when the aim is
  reached but not 15 dB above the noise (ADR-0199 B1). Once
  the noise is clearly heard, four steps that do not move the reading end
  it.
- **The speaker check** (ADR-0187 D1-D2, C1-C2), after the level and
  before any measuring sweep, its own step (`setup` in the run's state):
  at the head the speakers timed, their polarity and their level, then at
  position 2 left and right; what it finds wrong is said with what to do
  and the check runs again (*Check again*, from the head), and *ready*
  lists what was found and set. **The speakers timed** (ADR-0185 C1): one recording - so playback and capture start once, and nothing
  between them varies - of a 0.5 s sweep from 500 Hz to 20 kHz on the left,
  the right, then the left again, a second apart, after a quarter of a
  second of silence (`room_dsp.timing_signal`, two channels in one `aplay`;
  a playback's first tens of milliseconds are partly lost while the chain
  starts, Finding 158). Deconvolved with the one sweep, the three
  arrivals sit a slot apart; the right's is lined up with the first left's
  by cross-correlation over the first 2.5 ms, to a fraction of a sample,
  and half the second left's lag - the DAC's and the microphone's clocks
  drifting apart over the two slots - is taken off. The correlation's sign
  is the polarity. A reading counts only if each arrival stands 20 dB over
  the rest of its slot and the left heard twice matches (0.8); two readings
  must agree within 1 cm and on the polarity, up to six, or nothing is
  said and nothing delayed. **The level** (C2) comes from the same
  recording: each arrival's power over 500 Hz-4 kHz in 6 ms from half a
  millisecond before it (Finding 158), the right's against the mean of the
  two lefts (`Timing.right_db`); two readings must agree within 0.25 dB
  (`LEVEL_AGREE_DB`), or nothing is matched. At position 1 opposite
  polarity is said (`polarity`) and waits for *Check again*; otherwise the
  nearer speaker is delayed and the louder turned down by the whole
  difference (D2) on the stage from there on - a CamillaDSP `Gain` after
  each speaker's `Delay`, `room_l_level` and `room_r_level`, at 0 dB when
  unused, a cut so no headroom, at most 12 dB (`equaliser.MAX_LEVEL_DB`) -
  so the sweeps measure what will play, and the measurement keeps both
  (`level`). **The alignment on its own** (ADR-0188): kept per output
  beside the measurement (`speakers`: on, the date, each speaker's delay
  and level, the distance, left and right, the level as read), its own
  switch; the stage plays its delay and level whenever it is on, room
  correction on or off - the stage is in the path for it when it has
  something to delay or turn down - and *Hear it without* sets both to
  nothing. A kept measurement keeps its check as the alignment, switched
  on; one stored before keeps its delay and level as the alignment,
  switched as room correction was. The check also runs alone (a run with
  `mode` `speakers`: the level, then this check, ending on *Keep*). **When
  the correction no longer fits** (ADR-0188 C4, `room_correction.pair_moves_db`):
  the change in the delay between the speakers and in their levels against
  the measurement's, as the most a pair adding in phase would move from
  20 to 250 Hz; over 1 dB (`STALE_DB`) the check says so and the page
  keeps a note until the room is measured again. More than 1 ms (34 cm)
  apart *far* waits for *Check again* or *Measure anyway*. At position 2, 40 cm to the left, the left must be
  10 cm nearer than at 1 - it moves by about 2 × 40 cm × sin of half the
  speakers' angle, 21 cm at ±15° - or, 10 cm the other way, *swapped*
  waits for *Check again*; in between, *ready* says left and right were
  not told apart (`sides`). The measuring then starts at the head.
  While the three short sweeps play, the run's state names the speaker
  each comes from (`speaker`), a slot apart from when the signal starts
  (`room_mic.Audio.lead_s`).
- **The sweeps**: a logarithmic sweep from 10 Hz to 20 kHz (Phase 30), 8 s
  so the bass keeps the time in each octave the 5 s to 1 kHz of Phase 29
  gave it, at the level found; the room's response is the recording's
  spectrum over the sweep's, windowed to a second from the arrival, the
  calibration file subtracted, smoothed to 1/6 octave on a 1/24-octave grid
  from 15 Hz to 20 kHz (`room_dsp.py`, numpy). **Each sweep after a timing
  mark** (ADR-0187 C4): in the same playback, the timing step's short sweep
  on the left a second before it (`room_dsp.marked`); deconvolved with the
  sweep where it plays, the mark's trace lands seconds before the arrival,
  outside the window, and the mark's own arrival is read for each sweep
  (`room_dsp.mark_at`), so the left's and the right's responses at a
  position share one reference. **Repeats** (ADR-0185 C3):
  the quiet room, listened to for 3 s, is the noise every sweep is judged
  by - turned into the noise a sweep's curve holds (`room_dsp.noise_curve`:
  noise of its spectrum, as long as the recording, through the same
  deconvolution, window and smoothing), so each point's signal over noise
  is read as measured. Two sweeps per speaker and position are compared
  below 250 Hz only where both stand 20 dB over it (noise alone moves a
  curve under 1 dB there): more than 1.5 dB apart there, they were
  disturbed and are repeated, up to six. Elsewhere they are not repeated
  but averaged: the two closest and every other that agrees with both go
  into the power average, and where every position's average still stands
  under 10 dB over the noise, nothing is fitted (`trust`). The check, its
  sweeps lower by what the corrections raise beyond the sweeps' own room
  under their cap, takes that many more, up to five; the run's state says
  how many a set takes (`sweeps`). Every
  comparison is logged as numbers (C4); a run's logs settled the limits
  (Finding 158). **Both together**
  (George, 2026-11-05; `both` in the chart) are **added, not played**
  (ADR-0187 D4, George 2026-11-23, Finding 159): each speaker's kept sweeps
  placed by their marks (`room_dsp.placed`, a 1 s window from 10 ms before
  the mark's arrival, moved by its fraction of a sample), averaged as
  waves, the two summed; their noise is both recordings'
  (`room_dsp.pair_noise`). The check's head also plays both, 6 dB lower each
  so the two adding in the bass are no louder than one, and logs how far
  the added pair lies from it (`room_dsp.pair_gaps`: on sofapi within the
  repeats from 30 Hz to 1.6 kHz, 1-3 dB louder added from 2 kHz, unused
  above the bass). Where a kept sweep found no mark, both are played at
  that position as before; the run's state lists what a position sweeps
  (`sets`). **The bass is designed from them**
  (ADR-0175's amendment, George, 2026-11-17; Finding 151): the cuts go on
  both speakers alike; above the bass the corrections stay each speaker's.
- **Five positions** (ADR-0187 D3): the head; 40 cm to its left and 15 cm
  up; 40 cm to its right and 15 cm down; 30 cm in front; 30 cm above - a
  guide, placed by eye. **The head counts as much as the other four
  together** (D5, Finding 158; `room_dsp.head_counts_more`): it is repeated
  so it is half the set, in every power average and in every vote of the
  positions below; the curves kept and drawn are the five as measured. A
  measurement keeps its own number of positions.
- **The target** (ADR-0177 items 2-3): above 250 Hz the speaker's own
  slope, a straight line on a log axis fitted to the positions' power
  average at 1/3 octave from 300 Hz to 10 kHz; below it +3 dB below about
  80 Hz on the line's level at 250 Hz, so the two meet. A measurement made
  before Phase 30 keeps the level it took from its own average an octave
  above 250 Hz.
- **The bass's cuts** (`room_dsp.together`, given to each speaker's
  `room_dsp.design`): the power average of the positions with both
  speakers playing, **read in finer detail** (ADR-0187 C5, Finding 158):
  each such sweep is also kept on a 1/96-octave grid to 500 Hz
  (`FINE_GRID`), smoothed to 1/48 octave below 100 Hz, widening to 1/24 at
  250 Hz (`response_fine`), and the cuts are fitted there against the
  target carried over - so a narrow peak is cut to its height and width;
  a cut fitted to each peak above the target in turn (up to eight,
  12 dB at most, Q 1 to 15, 20-250 Hz), then all fitted together by damped
  least squares with dips and everything above 250 Hz left as they are; a
  cut that leaves more than half the positions more than 1 dB further from
  the target is made smaller (George, 2026-11-05: one position in a dip of
  its own held sofapi's main peak to a 1 dB cut). A measurement kept from
  before the amendment (no `bass_from` in the store) is designed again from
  its own *Both* curves and targets when the core starts, its after then
  expected (*Not checked*); one without *Both* curves is kept as it is.
- **The broad corrections above the bass** (`room_dsp._broad`, ADR-0177
  item 4): none when the average at 1/3 octave is within 1.5 dB of the line
  from 300 Hz to 14 kHz; else up to six, from 250 Hz to 14 kHz, each and all
  together within ±3 dB, Q 0.5 to 2, a third of an octave apart - one at a
  time at the largest gap left, then all together by damped least squares;
  where the positions' standard deviation is above 1.5 dB the gap
  counts for less, not at all from 3 dB, so the correction is held near
  none there; and, as for the cuts, one that leaves most positions more
  than 1 dB further from the target at its frequency is made smaller.
  Nothing above 14 kHz.
- **The check** measures the positions again through the stage with the
  full range on - the correction a new measurement starts with. No headroom
  is taken while a run measures (the response is the recording over what
  was played, so its level is the room's), so its sweeps play lower by the
  broad corrections' highest point less the room they already have under
  their cap (ADR-0187, 2026-11-25): at the run's level where they have
  room. What *Bass* gives is the measured after with the broad corrections'
  response taken out (`after_bass`). A position more than 1 dB further from
  the target at any cut's frequency with both speakers playing, or at a
  broad correction's with its own speaker (read at 1/3 octave), is named;
  the log says which speaker or pair, at which filter's frequency. Each
  position's checked curve is kept with the measurement (`checks`, per
  speaker and for the pair).
- **What the check takes out** (ADR-0187 D11, C11 and C13, `room_dsp.take_out`): on
  each speaker's checked curves, each broad correction's response taken
  back out (exact for filters in series), the five positions' gap from the
  target at its frequency (1/3 octave, the head as much as the other four)
  with and without it; the one whose removal helps most goes, then the rest
  again, while one helps by a tenth of a decibel or more. What is left plays
  and is kept, its after, *within* and positions further worked out from
  the same curves (`checks` without what was taken); what was taken is kept
  as `taken` and logged. The bass's cuts are not judged so.
- **The work after the sweeps** (ADR-0192 C4-C5): after the measuring
  sweeps (`Run._work_out`: the bass, each speaker above it, the ringing,
  the dips) and after the check's (`Run._compare`: D11's judging, the
  ringing, the places further), each part in a worker thread
  (`asyncio.to_thread`), the run's state `working` published between
  parts, so the core answers throughout (on 4 December it stood still for
  16 s and 12 s). The check's after is the places' power average with the
  head as half, as the design's before (ADR-0192 C7).
- **The ringing** (ADR-0187 C6-D7, `room_dsp.ringing`): each speaker's
  kept sweeps at the head averaged as waves, in third octaves from 20 to
  250 Hz (a Gaussian a sixth of an octave each side, zero phase); the
  level 0.1, 0.2 and 0.3 s after the arrival, over ±10 ms, against the
  first 50 ms before the correction in that band (Finding 158), and the
  decay time from Schroeder's curve - all logged. Shown at 0.2 s where the
  before stands 6 dB over the response's own floor (0.55-0.8 s); after is
  the check's head, or with the check skipped the before through the
  corrections (`room_dsp.through`). Each response is transformed once and
  each band filtered once, its energy reused for the decay, whose envelope
  is a running sum (ADR-0192 C6: the same numbers, about six times
  faster).
- **The dips** (ADR-0187 C9-D8, `room_dsp.dips`): low points of the pair,
  positions averaged with the head's weight, 3 dB or more under the
  target from 20 to 250 Hz, three at most, a sixth of an octave apart. The
  cause: `cancel` where the speakers' power sum stands 6 dB over the pair
  at most positions; `local` where the dip's depth spreads 10 dB or more
  between positions; `wall` where one speaker alone (or both) has a notch
  there at most positions - 3 dB under its level a third of an octave
  either side - and a quarter wavelength is under 1.5 m, its `distance_m`.
- **The joint cuts against each speaker** (ADR-0187 C7,
  `room_dsp.joint_under`), logged: how much further under the target the
  cuts take the speakers' power sum, levelled to the pair by the median
  difference, where it was within 6 dB.

The state is kept in the settings database (`_room_correction`): for each
output `on`, `without`, `reach` (`bass` or `full`), the last measurement
(its `range`, `bass_from` - `both` - its cuts and broad corrections, its curves to a hundredth of a
decibel, each speaker's `ringing` and the `dips`) and the speakers'
alignment (`speakers`, ADR-0188); and each microphone's calibration by its serial, the last given in
use - the whole file; one kept to 2 kHz before Phase 30 is asked for again
(`calibration.again`). A measurement from before Phase 30 has no `range`: it
is the bass's, curves to 500 Hz, and holds its output at `bass`. `/state`
carries a summary as `room`; the curves and a measurement in progress are
`GET /room-correction` ([api.md](api.md)). **The history** (ADR-0189,
`room_history`): every measurement kept (whole, its check's curves
included, with the alignment it was made with) and every speaker check
kept on its own, a JSON file each under `/var/lib/gexis/room-history/<card>/`,
named by time and kind; the settings keep which one plays (`entry`,
`speakers_entry`). A measurement kept before the history began is entered
once at start. Going back writes the settings only; a factory reset removes
the folder. A backup carries the history as a table, `room_history`, in its
copy of `settings.db`, not as a path of its own, which an older release's
restore would refuse; a restore writes it back as the files and leaves the
table out of the settings (ADR-0198 F11). A full measurement from the
tests' simulated room is about 57 KB of JSON, some 16 KB compressed.

## Multiroom: a group of players

ADR-0166, Finding 139. Alone, nothing below exists. In a group, on every
member, the leader included:

```text
renderer → pcm.output (linear to S32_LE) → hw:Multiroom,0,0
           hw:Multiroom,1,0 → arecord (while it plays) → /run/gexis-snap/<rate> → snapserver
leader's snapserver → network (FLAC, 32 bits) → each member's snapclient → gexis_group_in → evotap → [equaliser] → volume → card
```

- **The loopback** is a second card of `snd-aloop`, by its id `Multiroom`
  (`enable=1,1,1 id=Loopback,Multiroom,Roon`; the third is Roon's). A player updated since its last boot
  has the options and not the card: the core loads the module, or loads it
  again with the renderers and CamillaDSP stopped
  (`Snapcast.ensure_card`). It is never an output (`outputs.OURS`); in a
  group arbitration asks who holds *its* playback node, and with Lyrion's
  own sync also the chain Squeezelite plays to (`alsa.set_also_card`).
  Where it cannot be made (the module held), the player's own chain takes
  the group's music (`outputs.WITHOUT_LOOPBACK`), arbitration asks about
  that chain, and a source started there plays there alone.
- **`output.conf` in a group** (`outputs._grouped`): `output` pads every
  integer format to 32 bits into the group's loopback (float refused, as the
  equaliser's chain refuses it). The chain the player had alone becomes
  `gexis_group_in`, the meter first, so the visualiser shows this player's
  own output as alone (C5). `output_wait` keeps Squeezelite's own chain
  where every member uses one Lyrion server (`BUT_LYRION`, Lyrion's own sync
  plays Lyrion); elsewhere (`ALL`, C3) it goes into the loopback too, through
  `linear`, so native DSD is refused there rather than sent as PCM noise.
- **The server** (`gexis-snapserver.service`, Debian's `snapserver`
  0.31.0) runs on every member, so whichever a source starts on leads at
  once. Its configuration is the core's (`/run/gexis/snapserver.conf`): no
  HTTP, its JSON-RPC on `127.0.0.2:1705` only (`outputs.CONTROL_HOST`, out
  of plugins' reach as CamillaDSP's is), the stream port 1704 for the
  members, and one pipe stream per rate, 44.1 to 384 kHz at 32 bits. Its own
  ALSA source cannot be used: it holds the capture, which fixes the next
  stream's rate, and removing such a stream at runtime ends the server
  (Finding 139). It is kept off the system bus, so it announces nothing.
- **The feeder** (`snapcast.Snapcast`) watches the loopback's controls as
  the equaliser does (`alsactl monitor hw:Multiroom`, *PCM Slave* on
  device 1). When a stream starts it runs `arecord` from the capture at that
  rate into the rate's pipe (opened read-write: the server closes it between
  reads; only a pipe, never through a link, since the folder is the Snapcast
  account's, ADR-0198 F19) and moves the server's clients to that stream (`Group.SetStream`
  over one kept control connection); when the stream ends `arecord` stops
  and the capture is let go, so the next stream opens at its own rate.
  **A stop that keeps its setup is held through** (ADR-0166, fixed
  2026-12-02; Finding 163). A seek or a skip stops the playback side for a
  moment with its setup kept: go-librespot drops and prepares, and PipeWire
  stops an idle sink. Ending `arecord` there broke the server's stream, and
  every client played the gap a quarter of a second late, in the new music.
  So `arecord` runs on and carries the gap as silence while the loopback's
  `hw_params` still holds a setup. That is read every 20 ms, because the
  loopback signals neither a released setup nor a close. `arecord` ends
  once the setup is released or the device closed, or after 3 s stopped: a
  held capture refuses any other rate. A server started again (a crash,
  `Restart=`) makes its folder and pipes anew; seen when it next answers
  (a client's notice, or every 15 s), `arecord` is started again into the
  new pipe (ADR-0199 B6).
- **The client** (`gexis-snapclient.service`, Debian's `snapclient`) plays
  from the leader's address (the leader's own from `127.0.0.1`), as
  `--hostID` the player's lasting id, into `gexis_group_in`, with `--mixer
  none`: each player's level is its own control's, never Snapcast's. A card
  that cannot take 32 bits is asked for its widest (`--sampleformat *:24:*`
  or `*:16:*`; padding is undone exactly). The client lets its card go after
  5 s without audio. **Its `--latency` is what follows it** (ADR-0166 D7 as
  amended): Snapcast keeps clients in time at the device each opens, so a
  player whose equaliser is on gets CamillaDSP's hold, two chunks at the
  rate it plays to the card (about 46 ms at 44.1 kHz, 43 ms at 48 kHz,
  `equaliser.latency_ms`), and plays that much earlier; else 0. While
  nothing plays it keeps the last stream's rate, so a pause and a resume do
  not restart the client (ADR-0198 F15). A card's own delay is not counted.
- **Lyrion in a group** of one Lyrion server: the leader keeps Lyrion's sync
  as the group is (`<leader> sync <member>`, and `<member> sync -` out), and
  switches every member's player on while Lyrion plays there. At *Undo
  group* it takes the members' players out and stays in, as Lyrion stops a
  player taken out of a sync and plays on with the rest. Each member's
  own Squeezelite plays to its own chain, and its client is stopped while
  Lyrion is its active source, so Squeezelite has the card. Once a member
  without Lyrion, or on another server, is in the group (C3), the leader
  takes the members' players out of its sync; until then a member's Lyrion
  still in it is not stopped, as Lyrion's pause there pauses the leader
  too. Once the leader plays another source, its release has paused the
  sync and switched only its own player off: a member's Lyrion that plays
  nothing is stopped then, and the member hears the leader's stream
  (ADR-0198 F13).
- **The units are the player's own.** Debian's `snapserver.service` and
  `snapclient.service` enable and start themselves on install, and the
  client would play to ALSA's default, which is `output`: `gexis-system`
  ships their masks (`/etc/systemd/system/<unit> -> /dev/null`) and its
  postinst stops them too.
- **Measured so far** (Finding 139, guestpi, silent): through FLAC at 32
  bits the samples arrived unchanged over 4 s at 96 kHz; the delay, how far
  apart the rooms are, the CPU over an hour and the gaps are for the
  phase's measurement.

## Meters and the visualiser

```mermaid
flowchart LR
    R["renderer process<br/>(evotap in line in its chain)"] -->|"peak, RMS, spectrum bank<br/>per channel"| RING[("/dev/shm/<br/>evometer.gexis.&lt;pid&gt;.&lt;n&gt;")]
    VOL["gexis-core<br/>volume.py"] -->|"/run/gexis/attenuation (dB)"| MS
    RING --> MS["meter_service.py<br/>30 Hz, the newest live ring"]
    MS -->|"attenuate() then publish"| WS["WS :8091/meter<br/>{left,right,mono,bands}"]
    MS -.-> HTTP["PUT to an external<br/>PeppyMeter (off by default)"]
    RING --> GL["Glass<br/>/opt/gexis-glass/bin/glass"]
    HOST["host.py<br/>(gexis-peppy.service)"] -->|"/dev/shm/evotap.demand<br/>(bands, channels, scale)"| R
    HOST -->|"starts it, asks it to leave;<br/>meter.txt, spectrum.txt, gain-db"| GL
    HOST -->|"channel, protocol 1:<br/>state, queue, show"| GL
    GL -->|"a theme's controls,<br/>a dismissing touch"| HOST
    CORE["gexis-core"] -->|"nowplaying.json, visualisation.json,<br/>visualiser-shown, the engine's config.txt"| HOST
    HOST -->|"/transport, /volume, /touch"| CORE
    CORE -->|"wlrctl: full screen + focus / minimise"| LABWC["labwc compositor"]
    LABWC --- GL
```

- **The tap** (ADR-0195). Every chain that feeds the visualiser begins with
  `type evotap` over its slave, `ring "gexis"` (`outputs.render`, the
  shipped `output.conf`), where ALSA's `type meter` with the peppyalsa scope
  stood until then; `pcm_type.evotap` loads
  `/opt/gexis-glass/lib/libevotap.so` (evotap 0.1.2, from `gexis-glass`).
  evotap is an in-line extplug filter, run inside whichever renderer has the
  device open. The stream passes byte for byte - checked against a
  `type copy` chain on R2D2, 2026-12-09, in S16 at 44.1 kHz, S24_3LE at
  96 kHz, S32 at 192 and 176.4 kHz, DSD_U32_BE and DSD_U8, with plain and
  mmap writes - and it publishes peak, RMS and a spectrum bank per channel
  into a ring in shared memory, `/dev/shm/evometer.gexis.<pid>.<n>`. The
  ring's layout is a written contract (Glass's `crates/tap/src/ring.rs`,
  version 2; `meters.RING_*`); a ring written in the last 3 s is live.
  evotap's ALSA *scope* form is not used: it goes through alsa-lib's s16
  helper, which crashes on S24_3LE and native DSD - the crash ADR-0144
  patched peppyalsa for. Nothing makes a FIFO any more:
  `/run/gexis/meter.fifo`, `spectrum.fifo` and the two passthrough pipes
  went with peppyalsa, and so did its three patches (among them ADR-0130's
  bands and ADR-0144's skip of DSD).
- **What it measures follows the skin on show.** The host (below) writes
  `/dev/shm/evotap.demand`, which evotap reads once a second, for the skin
  Glass draws: the most bands its named spectrum sections ask for, their
  channels and the first scale (Glass's plugin's rule, over the sections
  this skin draws). A skin made for the previous engine names none and is
  measured at its bar count - what fits its own background, the right
  margin up to 6 px short of the left, at most 30 (`spectrum_bars`,
  ADR-0056 as amended 2026-10-08) - rounded up to 32, 64, 128 or 256
  (`bins_for_legacy`); a skin with no spectrum gets the smallest bank, 32.
  The spectrum covers 20 Hz to 20 kHz, Glass's analyser (peppyalsa's
  patched bands ran from 50 Hz to 16 kHz, ADR-0130).
- **The meter service, for everything but Glass** (ADR-0011). `gexis-meter`
  (`core/src/gexis_core/meter_service.py`, its own unit, kept out of the
  core's event loop) reads the newest live ring 30 times a second
  (`meters.RingSource`), holding the last levels while nothing new arrives
  and reading zero once no ring is live, and puts them in the units
  peppyalsa's pipes had (`ring_levels`): each needle 0-100, the linear
  peak; the bank, both channels' mean, grouped into 30 bands on the same
  logarithmic scale (`SPECTRUM_DB_FULL_SCALE`). It republishes on a
  WebSocket (`:8091/meter`) for remote clients (the UI does not read it),
  and optionally by HTTP PUT to an unmodified PeppyMeter elsewhere. Glass
  reads the ring itself.
- **Levels follow the volume** (ADR-0057). The tap is before the DAC's
  attenuator, so the service reads the attenuation the core publishes
  (`/run/gexis/attenuation`) and lowers the bars by all of it and the
  needles by half (`BAR_VOLUME_TRACKING`, `NEEDLE_VOLUME_TRACKING`,
  ADR-0146): the volume's 60 dB would put a needle on its stop by 40 %.
  *Needles follow the volume* set to *Like a real amplifier* makes the
  needles follow all of it (`/run/gexis/meter-follow`, 0.50 or 1.00). The
  core publishes it at start, with every level it gives the panel, and as 0
  in Fixed on every output. The *Gain* row is added to both after that
  (`meters.publish_gain` writes `/run/gexis/meter-gain`; −10 to +20 dB,
  clipped at the top of the scale); it needs no restart. **Glass takes the
  same files as one live gain, for the needles only** (ADR-0195): the host
  writes the Gain less the followed share of the cut (`needle_gain_db`) to
  `gain-db` beside Glass's configuration whenever it changes, and Glass
  reads it (`volume.gain.db.source`). Glass's spectrum shows the music at
  its own level, neither cut nor raised.
- **Movement.** ADR-0058's needle fall time and spectrum smoothing
  (`meter_fall`, `spectrum_smoothing`) were peppyalsa's `decay_ms` and
  `smoothing_factor` in `output.conf`. Since ADR-0195 neither reaches it -
  Glass has ballistics of its own - and a settings migration drops both
  rows (`outputs.Tuning` keeps the old defaults so its callers stay as they
  are). Needle smoothing (`meter_smoothing`) stays: the core writes it as
  `smooth.buffer.size` in the engine file, the host gives it to Glass, and
  a change restarts `gexis-peppy`. *Needles follow the volume* and *Gain*
  (ADR-0146) are under the same group.
- **The Peppy screen is a native process**, not a browser page (ADR-0026,
  ADR-0195). `gexis-peppy.service` runs `gexis-peppy-start`, which runs the
  visualiser's host, `/opt/gexis-peppy/host.py`
  (`image/stage-gexis/05-peppy/files/gexis-glass-host.py`, the standard
  library only). The host does for the display what Glass's own Volumio
  plugin does there:
  - **Start and stop.** It starts foonerd's Glass
    (`/opt/gexis-glass/bin/glass`) when `/run/gexis/visualiser-shown` says
    `1`, and asks it to leave when it says `0`: it removes
    `/tmp/glass_running`, and Glass fades and exits within about 0.5 s
    (terminated after 3 s, killed after 6). Nothing of the visualiser runs
    while the screen is down. A Glass that ends on its own while shown is
    started again, at most three times a minute.
  - **Its configuration.** Before each start the host writes Glass's
    `meter.txt` and `spectrum.txt` under `/run/user/1000/gexis-glass`, from
    the core's engine file, `/opt/gexis-peppy/peppymeter/config.txt`
    (`base.folder`, `meter.folder`, the screen's size,
    `smooth.buffer.size`; ADR-0111), from `/run/gexis/visualisation.json`
    (`skins.py`, ADR-0051: the corpus, the skin, rotation, motion,
    `record_rpm`, smooth turning, and `chosen`, the skins in rotation of
    ADR-0195 C18), and the tap's demand for that skin
    (above). The skins are those of the pack the engine file names, then
    the size's other packs (`Corpus`).
  - **The channel.** A Unix socket beside that configuration, Glass's
    protocol 1 (its wiki's *Contracts*): `hello`, the state in Volumio's
    `getState` shape from `/run/gexis/nowplaying.json`
    (`peppy_metadata.py`), the queue with the next track, and `show` to
    change the skin. The state's `trackType`, from which Glass draws a
    skin's format badge (its own icon, else a label), is Lyrion's file
    format (its tag `o`: FLAC, MP3, DSD...) or the source for the others
    (Spotify, Bluetooth, AirPlay, radio, Roon); anything else leaves the
    badge empty (ADR-0195 C16). For a source it is the name of the skin's
    own picture of the source's mark, `<source>_<id>.png` beside its format
    icons (the id from the skin's name), which the pack draws the size of
    the skin's badge box; the source itself where there is none (C23). The
    host asks Glass for pictures (`playinfo.type.mode = icon`), and a format
    with no picture of its own shows as its label, as before. The sample-rate line is fitted to the box
    the skin on the screen gives it, measured with Glass's fonts: without
    the bit depth when the whole line would be cut (C20). A theme's touch
    controls come back on it - play and pause (toggle, play, pause; stop
    pauses, the core having no stop), next, previous, mute, volume, the
    progress bar's seek in seconds, shuffle (`random`) and repeat (Glass's
    `single` the core's `one`) - and go to the core's `/transport` and
    `/volume` routes with the panel's token (ADR-0170); one the source does
    not declare the core refuses. A theme's meter arrows and exit button
    Glass handles itself.
  - **Fanart.** Glass asks "the player" for an artist's photos on
    `127.0.0.1:3000` (`glass_artistfanart`, as on Volumio); the host
    answers with the photos the core caches for the artist playing
    (ADR-0112), 20 s each.
  - **Rotation.** With rotation on, the skins come from a shuffled deck of
    the type's, each once before any comes again and never the one on the
    screen, the first one too (`Host.choose`, ADR-0195 C17); the type's
    skins are those ticked in *Skins in rotation*, or all of them when none
    is (`Host.pool`, C18); a settings
    change leaves the screen alone until the next track unless its skin
    has left the type. On a track change a skin in the same
    pack folder is shown over the channel (`show`); for one in another
    pack the next Glass starts while the last still shows, without a fade,
    and the last is ended (KILL) once the new window is up, the run flag
    stood up again behind it (ADR-0195 C14).
  - **A touch.** A touch that ends Glass (`exit.on.touch`) is reported to
    the core's `/touch`, which lowers the screen; nothing starts again
    until the flag has gone to `0`.

  The core raises and hides the window through labwc with `wlrctl`
  (`core/src/gexis_core/peppy.py`): after writing `1` it waits up to 3 s for
  the window titled `Glass` (`SHOW_SETTLE_S`; Glass opens it in about a
  third of a second, Finding 133), then makes it full screen and focuses
  it; hiding minimises it and writes `0` (see [ui.md](ui.md)). Entry is the
  button or five minutes of unattended playback; a renderer change lowers
  it (ADR-0036). A touch or a renderer change that arrives while the
  timer's own raise is still settling lowers the meter once that raise is
  done (Finding 125 #14), instead of
  being lost with the meter left over the panel; a raise the user asked for
  is not lowered that way, since the tap that asked for it also sends a touch.
  A show asked for while the window cannot be found starts `gexis-peppy`
  again and shows it once it is up (`_peppy_again`, within 25 s); a show the
  core refuses itself - the screen in standby, the dashboard up, an output
  with no levels - starts nothing (2026-10-21: on a player with one screen, a
  driver started while that screen was off could not open a display and
  stayed gone). The core asks for full screen before each raise because
  display standby turns the panel's output off and labwc moves windows to
  the output left (on sofapi a 640 x 480 TV); full screen puts a moved
  window back over the panel.
- **External displays.** `metadata_file.py` also writes moOde's
  `/var/local/www/currentsong.txt` key=value format, so displays built for
  moOde work unchanged.

## Where to look

| Topic | Code | Config |
|---|---|---|
| ALSA chain | `core/src/gexis_core/alsa.py`, `outputs.py` | `image/stage-gexis/00-alsa/files/` |
| Renderer units | `core/src/gexis_core/systemd.py` | `image/stage-gexis/02-renderers/files/` |
| Arbitration | `core/src/gexis_core/arbitration.py`, `adapters/` | — |
| Volume | `core/src/gexis_core/volume.py`, `remote_volume.py`, `bluealsa_volume.py`, `start_guard.py`; wiring in `__main__.py` | `settings_registry.json` (Audio rows) |
| Meters | `core/src/gexis_core/meters.py` (`RingSource`), `meter_service.py` | `output.conf` (`type evotap`, `pcm_type.evotap`) |
| Peppy screen | `core/src/gexis_core/peppy.py`, `peppy_metadata.py`, `skins.py`; the host, `image/stage-gexis/05-peppy/files/gexis-glass-host.py` | `image/stage-gexis/05-peppy/files/`, `packaging/glass/build.sh` |
| Plugin renderers | `core/src/gexis_core/adapters/plugin.py`, `plugin_server.py` | `docs/PLUGIN-CONTRACT.md` |
| Internet radio | `core/src/gexis_core/adapters/radio.py`, `mpv_ipc.py`, `radio_lines.py`, `radio_service.py` | `image/stage-gexis/02-renderers/files/gexis-radio.service` |
