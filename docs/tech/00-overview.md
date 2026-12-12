# Gexis Player: technical overview

Gexis Player is a music player appliance for the Raspberry Pi 4. It ships as a
flashable image (ADR-0021) built on Raspberry Pi OS Lite 64-bit (ADR-0001),
and everything on the card is ours to configure. That is what lets the project
claim the audio path can be checked by reading its ALSA configuration, rather
than hoping the user left the OS alone.

This page is the map. Each area has its own page:

| Page | What it covers |
|---|---|
| [audio-path.md](audio-path.md) | Renderers, the `output` device, volume, arbitration, the meter path |
| [core-and-state.md](core-and-state.md) | `gexis-core`: state, the `/state` socket, HTTP routes, settings, enrichment, menus, plugins |
| [api.md](api.md) | The public API for integrators: where it is, stable and internal routes, the two WebSockets, its OpenAPI description (ADR-0152) |
| [ui.md](ui.md) | The Svelte page: panel and phone surfaces, screen families, the touchpad relay |
| [updates-and-releases.md](updates-and-releases.md) | Packages, release build, signing, the updater, the image build |
| [setup-and-network.md](setup-and-network.md) | First boot, the setup access point, the device name |

## Design rules that shape everything

These come up on every page, so they are stated once here.

- **One renderer holds the audio device at a time.** No mixing, no sound
  server: renderers write straight to ALSA (ADR-0008). Who holds the device is
  decided by the core's arbitration supervisor (ADR-0010, ADR-0027).
- **Nothing names a sound card by index.** Every renderer plays to the logical
  ALSA device `output` (ADR-0009), which is also the system default
  (ADR-0085). The card behind it is named, for example `hw:sndrpihifiberry`.
- **The core owns state; everything else renders it.** One Python daemon
  (ADR-0017) aggregates every renderer into one playback model and pushes it
  over a WebSocket. The UI and the phone are views of that state.
- **Everything stays resident.** Renderers stay loaded while idle, Chromium
  never restarts, and the visualiser's host stays running (ARCHITECTURE.md
  §10, ADR-0026). A source switched off in Settings is the exception: its
  unit is stopped and disabled (ADR-0077). So is internet radio's mpv,
  which the core starts when a station is played and stops with it
  (ADR-0180), and so is Glass, the visualiser's display, which its host
  starts at each show and lets go when the screen is hidden: it opens its
  window in about a third of a second (ADR-0195, Finding 133).
- **Plugins are separate processes** that speak JSON lines over a Unix socket
  (ADR-0016, ADR-0084). The built-in renderers describe themselves with the
  same manifest a plugin uses (ADR-0086), though their adapters still live
  inside the core process (ADR-0013 as amended).
- **We ship upstream renderers unmodified** (ADR-0093). Where something we may
  not redistribute is needed, the device fetches it itself when the user
  switches it on (ADR-0100).

## Layers

```mermaid
flowchart TB
    subgraph Presentation
        kiosk["Chromium kiosk under labwc<br/>(the panel)"]
        phone["Phone browser<br/>(the remote, Radio and Settings)"]
        peppy["Peppy screen<br/>native Glass window"]
    end
    subgraph Control["Control plane (Python)"]
        core["gexis-core<br/>state, arbitration, volume, library,<br/>settings, enrichment, plugins, updates"]
        meter["gexis-meter<br/>visualisation service"]
    end
    subgraph Renderers["Renderers (one systemd unit each)"]
        sq["squeezelite<br/>(Lyrion / LMS)"]
        lib["go-librespot<br/>(Spotify Connect)"]
        bt["bluealsa + bluealsa-aplay<br/>(Bluetooth A2DP sink)"]
        px["Plexamp<br/>(catalogue plugin)"]
        ap["Shairport Sync<br/>(AirPlay, plugin)"]
        rn["Roon Bridge<br/>(Roon, plugin)"]
        rd["mpv<br/>(internet radio)"]
    end
    subgraph Audio["ALSA (pcm.output)"]
        out["type evotap<br/>(the visualiser's tap)"]
        sv["softvol Gexis<br/>(Volume on Software)"]
        pl["plug<br/>(HDMI only)"]
        hw["hw:&lt;card name&gt;<br/>DAC HAT, USB DAC, jack or HDMI"]
    end
    Presentation --> Control
    Control --> Renderers
    Renderers --> out --> hw
    out -.-> sv -.-> hw
    sv -.-> pl -.-> hw
    Renderers -. "HDMI on Fixed:<br/>plug only, no tap" .-> pl
```

## Processes and how they talk

Every box below is a systemd unit. Unit files live in
`image/stage-gexis/*/files/` and `core/updater/units/`; they reach the device
inside our Debian packages (ADR-0107).

```mermaid
flowchart LR
    subgraph device["The device"]
        core["gexis-core.service<br/>HTTP + WebSocket :8090"]
        meter["gexis-meter.service<br/>WebSocket /meter :8091"]
        kiosk["gexis-kiosk.service<br/>labwc + Chromium"]
        peppyu["gexis-peppy.service<br/>host.py, runs Glass"]
        sq["squeezelite.service"]
        gl["go-librespot.service<br/>API :3678"]
        bluez["bluetoothd + bluealsa"]
        px["gexis-uploaded-renderer@plexamp<br/>(Plexamp, catalogue plugin)"]
        lyr["gexis-lyrion.service<br/>(optional on-device LMS :9000)"]
        upd["gexis-update-*<br/>check timer + install"]
        sock[("/run/gexis/plugins.sock")]
        run[("/run/gexis/<br/>nowplaying.json<br/>visualisation.json<br/>visualiser-shown")]
        shm[("/dev/shm/evometer.gexis.*<br/>(evotap's ring, written<br/>inside the renderer)")]
    end
    lms["Lyrion server<br/>(on the LAN, or on-device)"]
    ph["Phone browser"]

    kiosk -- "GET / , /state WS, REST<br/>via 127.0.0.1:8090" --> core
    ph -- "same page via gexis.local:8090<br/>+ /touchpad WS" --> core
    core -- "CometD push + JSON-RPC" --> lms
    lms -. "slimproto audio" .-> sq
    lyr -.- lms
    core -- "HTTP + /events WS" --> gl
    core -- "D-Bus (BlueZ MediaPlayer1, Device1)" --> bluez
    px -- "JSON lines" --> sock
    sock --- core
    core -- "writes" --> run
    meter -- "reads the ring, republishes" --> shm
    peppyu -- "Glass reads the ring" --> shm
    peppyu -- "reads nowplaying.json,<br/>visualisation.json" --> run
    core -- "wlrctl raise / hide" --> peppyu
    core -- "systemctl start" --> upd
    upd -- "status.json" --> core
```

Notes on the diagram:

- **The core is the only server the UI talks to** (ADR-0028). It serves the
  built Svelte bundle from `/opt/gexis-ui`, the `/state` WebSocket and the
  REST command routes, all on port 8090 (`core/src/gexis_core/config.py`).
- **Panel and phone load the same page.** The core tells them apart by where
  the request comes from: loopback with this boot's token is the panel,
  anything else is a remote surface (`/surface` in
  `core/src/gexis_core/wsserver.py`; ADR-0032, ADR-0101, ADR-0170).
- **The Peppy screen is not in the browser.** It is foonerd's Glass, a
  native window under labwc. Its host (`gexis-peppy.service`) starts it
  when the core shows the screen and lets it go when the screen is hidden;
  the core raises and hides the window with `wlrctl`
  (`core/src/gexis_core/peppy.py`, ADR-0026, ADR-0195).
- **The meter service runs as its own process**, so its 30 Hz loop never
  shares the core's event loop; the loop waits while no client or
  PeppyMeter target is there (ADR-0196). It reads evotap's ring and republishes on a
  WebSocket and optionally PeppyMeter's HTTP format (ADR-0011,
  `core/src/gexis_core/meter_service.py`); Glass reads the ring itself
  (ADR-0195).
- **Lyrion (LMS) is normally on another machine.** The image ships no server
  address; it comes from setup or Settings, and with none, LMS is off
  (`config.py`). The on-device server is an optional plugin, off by default
  (ADR-0115).
- **Uploaded plugins**, and those installed from the plugin catalogue
  (ADR-0168), run under sandboxed template units,
  `gexis-uploaded-renderer@` and `gexis-uploaded-service@` (ADR-0106).
  They may not bind port 5353 (`SocketBindDeny=`). systemd 257 drops that
  block from running units at every `daemon-reload`, so the core sets it again
  on each running uploaded plugin after each reload systemd reports, and once
  at start (`mdns_block.py`, Finding 148). A plugin that wants to be found sends
  `announce`, and the core writes `/etc/avahi/services/gexis-plugin-<id>.service`
  (`announce.py`), removed when the plugin disconnects or announces
  `services: []`, and cleared at every core start (ADR-0142). A name is at
  most 63 bytes in UTF-8 (avahi's limit); the device name, used when a plugin
  gives none, is cut to fit.
- **A plugin's switch says its version** (`Plugin.version_line()`): an
  upload's manifest `version`, else the upstream part of the package that
  installed the manifest (`plugins.with_package_versions`, two `dpkg-query`
  calls at start). The program it downloads is named by its download line,
  so it is not repeated; a plugin whose version is that program's (the pin's
  `LABEL` ends in it) has no version line.

### Smaller units worth knowing

| Unit | Job |
|---|---|
| `gexis-screen-check.service` | Before the kiosk starts, notices a different screen and switches to it; during setup, lays setup's screens out for it, provisionally (ADR-0109) |
| `gexis-softvol-restore.service` | Before the renderers and the core start, sets the saved software level when Volume is Software, so nothing resumes at the software stage's 0 dB; does nothing otherwise and never fails the boot (ADR-0140) |
| `gexis-park.service` | On shutdown, asks the core to pause LMS so nothing resumes by itself at the next boot |
| `gexis-fetch@<name>.service` | Downloads pinned third-party software on the device (ADR-0100) |
| `gexis-panel-warmup.service` | Reads the kiosk's binaries into page cache before the kiosk needs them |
| `gexis-splash-backstop.*` | Quits the boot splash if the panel never reports a first frame (ADR-0043) |
| `gexis-bluetooth-setup.service` | Unblocks and powers the Bluetooth adapter before bluealsa |
| `gexis-equaliser.service` | CamillaDSP behind the equaliser's loopback; started and stopped by the core while the equaliser is on for the output in use, never enabled (ADR-0162) |
| `gexis-radio.service` | mpv, internet radio's renderer, driven over its JSON socket; started by the core when a station is played and stopped with it, never enabled (ADR-0180) |
| `gexis-snapserver.service` / `gexis-snapclient.service` | Snapcast for a group of players: the server on every member, the client playing from the leader; started and stopped by the core while the player is in a group, never enabled; Debian's own `snapserver` and `snapclient` units are masked (ADR-0166) |

## Hardware path

```mermaid
flowchart LR
    pi["Raspberry Pi 4"]
    dac["DAC HAT (I2S), detected<br/>from its EEPROM or chosen once<br/>or USB DAC / jack / HDMI"]
    amp["Amplifier"]
    scr["HDMI touch screen<br/>Standard or Bar family"]
    ph["Phone on the same network"]
    pi -- "pcm.output" --> dac --> amp
    pi -- "HDMI + USB touch" --> scr
    ph -- "Wi-Fi / LAN, HTTP :8090" --> pi
    ph -- "Bluetooth A2DP<br/>(as a source)" --> pi
```

- **DAC.** The bench board is the HiFiBerry DAC2 HD (`hw:sndrpihifiberry`).
  The HAT's EEPROM is read at boot, so the card name and its mixer control
  are discovered, not configured (`core/src/gexis_core/outputs.py`). A board
  with no EEPROM is chosen once in Settings → Audio → Sound card board, which
  writes its `dtoverlay` (ADR-0117). The user picks which output plays
  (ADR-0055); an output without a hardware mixer gets the software volume
  stage by default, and Fixed is only ever the user's choice (ADR-0127).
  Volume semantics are on [audio-path.md](audio-path.md).
- **Screen.** HDMI, or DSI on the Pi's own display connector (ADR-0158).
  Screens fall into two families, Standard (around
  1280 x 800) and Bar (wide strips such as 1280 x 400), applied through
  Chromium's device scale factor and a known list of displays
  (ADR-0109, `core/src/gexis_core/screens_data/display_presets.json`).
  The visualiser's skin pack follows the screen size (ADR-0111). The player
  also runs with no screen at all.
- **Phone.** No app. A browser on the same network opens the device's page
  and gets a remote - what plays, the volume, and a touchpad or D-pad and the
  phone's keyboard for the panel - with Settings as its second page
  (ADR-0164). During first boot it is also how Wi-Fi is
  entered (ADR-0031).

`docs/HARDWARE.md` lists what has been tested, on which hardware.

## Where things live in the repository

| Path | Contents |
|---|---|
| `core/src/gexis_core/` | The core daemon (`__main__.py` wires it), the meter service, screen check |
| `core/updater/` | `gexis-update` and its units |
| `ui/` | The Svelte page for panel and phone |
| `packaging/` | One build script per Debian package, the release build and signing |
| `image/` | pi-gen wrapper, the `stage-gexis` stages, image verification |
| `skins/`, `design/` | Visualiser skins and design sources |
| `docs/decisions/` | ADRs; `docs/decisions/README.md` is the index |
| `docs/findings/` | Measured results, each with its scope |
