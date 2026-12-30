# gexis-core: the daemon, its state and its API

`gexis-core` is one Python process (ADR-0017) run by `gexis-core.service`
(`python -m gexis_core`, from `/opt/gexis-core/venv`). It owns the playback
model, arbitrates who holds the audio device, serves the UI bundle and its
API, stores settings, enriches what is playing and hosts the plugin socket.
Everything below lives in `core/src/gexis_core/`.

Two things it is **not**: the meter feed for remote clients is a separate
process (`gexis-meter.service`, `meter_service.py`, ADR-0011) so a 30 Hz
loop - which waits while nobody listens, ADR-0196 - never shares the daemon's event loop - the visualiser itself, Glass,
reads its tap's ring directly and runs under its own host
(`gexis-peppy.service`, ADR-0195); and the updater is a separate program
(`core/updater/gexis-update`, see `updates-and-releases.md`).

## Process structure

`__main__.py:main()` is a single long wiring function. It builds objects in
dependency order, connects them with callbacks, then hands the long-running
coroutines to one `asyncio.gather`. There are no threads of note; blocking work
(SQLite, file I/O, `tar`) goes through `asyncio.to_thread`.

Start-up order, in brief:

1. `Config.load()` reads `/etc/gexis/core.toml` (deployment config, TOML,
   unknown keys are an error) - see [Configuration](#configuration-two-layers).
2. `SettingsStore()` opens `/var/lib/gexis-core/settings.db`, then
   `settings_migrations.migrate()` runs before anything reads a setting.
3. The output is resolved (`outputs.resolve`, ADR-0055): this decides the
   mixer control name and whether the chain carries a meter. When Volume is
   on Software it also swaps in the software stage (`Gexis`) as the control
   and makes it (ADR-0124, ADR-0127). Meters are available when the software
   stage is in the chain or the card needs no conversion.
4. The built-in adapters are built: `LmsAdapter`, `SpotifyAdapter`,
   `BluetoothAdapter` and `RadioAdapter` (internet radio, with its
   directory, logos and favourites; ADR-0180).
5. Plugin manifests are read (`plugins.installed()` plus `uploads.installed()`),
   so the built-ins and any plugin are described the same way (ADR-0086). A
   switched-on plugin whose manifest `replaces` a built-in source has that
   source's switch held off (`settings.restrict`, its stored value kept)
   before any renderer runs, so the start-up reconcile stops the built-in's
   unit (ADR-0190 C8).
6. `StateStore` is built from the adapters' capabilities and the manifests.
   Subscribers are attached: the moOde-style metadata file, the Peppy metadata
   writer, the enrichment pre-fetcher, the fanart follower and the WebSocket
   server.
7. Volume bridges, mute, the remote-volume model (ADR-0053/0054), the
   arbitration `Supervisor`, the `Settings` registry with its wired callbacks,
   the library, enrichment, menus and radio walkers, and the `StateServer`.
8. `PluginServer` is built last, with callbacks into the supervisor and the
   state store.

```mermaid
flowchart TB
  subgraph inputs[Renderer adapters]
    LMS[adapters/lms.py<br/>CometD + JSON-RPC]
    SP[adapters/spotify.py<br/>go-librespot HTTP + WS]
    BT[adapters/bluetooth.py<br/>BlueZ D-Bus]
    PA[adapters/plugin.py<br/>per connected plugin]
    RA[adapters/radio.py<br/>mpv JSON socket]
  end
  PS[plugin_server.py<br/>/run/gexis/plugins.sock] --> PA
  LMS & SP & BT & PA & RA -- acquire / release --> SUP[arbitration.py<br/>Supervisor]
  LMS & SP & BT & PA & RA -- metadata, availability, queue --> ST[state.py<br/>StateStore]
  SUP -- active, handoff --> ST
  VOL[volume.py, remote_volume.py<br/>bluealsa_volume.py] -- level --> ST
  SET[settings_registry.py<br/>Settings] -- settings_revision --> ST
  SET --- DB[(settings.db)]
  ST -- subscribe --> WS[wsserver.py<br/>StateServer :8090]
  ST -- subscribe --> MF[metadata_file.py<br/>currentsong.txt]
  ST -- subscribe --> PM["peppy_metadata.py<br/>nowplaying.json, for Glass's host"]
  ST -- subscribe --> EN[enrichment.py<br/>pre-fetch, found covers]
  EN --- PR[providers.py] --- CACHE[(enrichment.db)]
  WS --> LIB[library.py<br/>typed LMS queries]
  WS --> RAD[radio.py / menus.py<br/>handle walkers]
  WS --> RS[radio_service.py<br/>directory, favourites, logos] --> RA
  WS --> EN
  WS --> SET
  WS --> SUP
```

The `gather` at the end of `main()` runs, for the life of the process:

| Task | What it does |
|---|---|
| `_run_renderer(id, adapter, …)` per built-in | Runs `adapter.run()` while that source's row is on and cancels it when off (ADR-0077) |
| `volume_bridge.run()` | Spotify's two-way volume sync with the output's volume control |
| `bluetooth_volume.run()` | Bluetooth's level over bluealsa's D-Bus API (ADR-0054 §1) |
| `DummyMixerBridge.run()` per dummy-mixer renderer | Mirrors LMS's private snd-dummy control onto the output's volume control while LMS is active |
| `peppy.run()` | The visualiser screen's lifecycle (ADR-0019/0026/0036) |
| `wifi.watch_connected()` | Keeps the Wi-Fi row's value current off the request path |
| `setup_network.run()` | First-boot setup network (ADR-0104) |
| `plugin_server.run()` | The plugin socket (ADR-0084) |
| `state_server.run()` | The HTTP/WebSocket server |

Many smaller background jobs are started with `asyncio.ensure_future` during
wiring (source reconciliation, debug-log state, component downloads, update
follower, skin-pack and preview jobs, the Lyrion-folders loop).

## The playback model and the state store

`model.py` defines frozen dataclasses: `TrackMetadata`, `Handoff`,
`VolumeState`, `Queue` and `PlaybackState`. `PlaybackState` **is** the payload
of the `/state` WebSocket; `to_json()` is its wire form.

`state.py:StateStore` is pure aggregation with no I/O. It keeps per-renderer
metadata, queues and availability, plus who is active, and computes one
`PlaybackState` snapshot on demand. Rules worth knowing:

- **Metadata is stored for every renderer but broadcast only for the active
  one**, and only when it differs from what was stored. A renderer that
  becomes active has something to show at once.
- **"Nobody holds the device" is normal** (`active: null`, ADR-0027), not an
  error.
- **A cover the daemon found** for a renderer that sent none is applied only
  while the renderer's own artwork is absent and only for the track it was
  found for (ADR-0081).
- `settings_revision`, `pictures_revision` and `library_revision` are
  counters: a client refetches `GET /settings`, drops its artist photos, or
  reads the library again and drops what it holds by id, when one moves.

Top-level fields of the `/state` payload:

| Field | Meaning |
|---|---|
| `active`, `available` | Who holds the device; which renderers are reachable |
| `metadata` | The active renderer's track (title, artist, album, artwork, rate, position, transport, …) |
| `capabilities`, `controls` | Each renderer's declared contract; the active renderer's transport commands that work now, with its shuffle and repeat state where it declares them (ADR-0037) |
| `sources` | One entry per installed source from its manifest: name, kind, accent, mark URL (ADR-0086) |
| `handoff` | A takeover in progress, for the transition screen (ADR-0094) |
| `volume`, `fixed_output`, `fixed_mute`, `meters` | Level; whether there is no attenuation at all (ADR-0046); muted with Fixed volume, null where nothing can mute (ADR-0165); whether the output can feed the visualiser (ADR-0055 §6) |
| `queue` | The active renderer's queue, where it has one |
| `pairing` | A Bluetooth pairing request awaiting an answer on the panel (ADR-0045) |
| `components` | Progress of on-device downloads (ADR-0100) |
| `panel` | What the panel shows, and the phone's requests to it (ADR-0101, ADR-0122) |
| `setup` | First-boot setup status, never the password (ADR-0104) |
| `update` | The updater's status, read from its status file (ADR-0110) |
| `screen_confirm`, `screen_new` | The "keep this screen?" and "new screen attached" questions (ADR-0109) |
| `screen_check` | The hardware feedback's test pattern and the measured corner taps (ADR-0126) |
| `settling` | The first start after setup, until its downloads have finished: `phase`, each item's state, and `hidden` when put away (ADR-0128); the Lyrion Server's item also its `steps` and Lyrion's own `label`, `line` and `share` until it has read the music, and `modal`, false while only Lyrion is followed (ADR-0149 decision 43) |
| `resetting` | `true` once a factory reset is confirmed, for the 3 s before the restart; every screen shows the reset screen (ADR-0132) |
| `radio` | Internet radio's own state: the station, null until one is played (its logo at the player's address, and whether it is a favourite), `state`, the watchdog's `attempt` of `tries`, `lines`, and `favourites`, a revision raised on every change of the list ([Internet radio](#internet-radio), ADR-0180) |
| `settings_revision`, `pictures_revision`, `library_revision` | Refetch triggers |

### How a change reaches the screen

```mermaid
sequenceDiagram
  participant R as Renderer (e.g. LMS)
  participant A as Adapter
  participant S as StateStore
  participant W as StateServer (/state)
  participant O as Other subscribers
  participant UI as Panel / phone
  R->>A: push (CometD event)
  A->>S: set_metadata("lms", TrackMetadata)
  alt unchanged, or renderer not active
    S-->>S: store only, no broadcast
  else changed and active
    S->>W: callback(PlaybackState)
    W->>UI: JSON text frame to every client
    S->>O: metadata file, Peppy metadata, enrichment pre-fetch, fanart
  end
  UI->>W: POST /transport/pause
  W->>A: pause()
  W-->>UI: 200 (sent)
  R->>A: push (paused)
  A->>S: set_metadata(...)
  S->>W: broadcast, the result arrives on /state
```

The socket is **publish-only** (ADR-0028). A client gets one full snapshot on
connect and a full snapshot on every change; there are no deltas and no
polling. Commands are HTTP requests: a `200` means "sent", and what actually
happened arrives on `/state`. The UI client is `ui/src/lib/state.js`, which
reconnects on its own.

## The HTTP and WebSocket API

`wsserver.py:StateServer` is an aiohttp app bound to `0.0.0.0:8090` (from
`Config.state_host`/`state_port`). It holds no policy: every handler calls
something injected by `__main__.py`. The API is open to the LAN and
unauthenticated by decision (ADR-0028); the walkers' handle model below exists
partly because of that.

**The full description is `core/src/gexis_core/api/openapi.json`** (ADR-0152):
every route's parameters, bodies, answers and errors, and whether an
integration may rely on it (`x-gexis-stability`). `tests/test_openapi.py`
fails when it and the registered routes differ. The table below is the map;
[api.md](api.md) is the overview for integrators.

**Panel or phone?** The panel's kiosk always connects over loopback and a phone
from the LAN (ADR-0035 §6). A plugin calls from loopback too, so the panel
also proves itself (ADR-0170): the core makes a token per boot in
`/run/gexis/panel-token` (`panel_token.py`; `root:pi`, 0640, kept across core
restarts), the kiosk opens its page with it (`#panel=…`), and the page sends it
as `X-Gexis-Panel` with every request and as `?panel=` on `/touchpad`;
`gexis-park.service`, the visualiser's touch report and the updater's stop
before an install send it too. It is on no command line, which any process
can read (the review of 1.16.1): Chromium opens a page in the kiosk user's
runtime folder (`gexis-panel.html`, 0600) that goes on to the panel's
address, and the park hands it to curl on its input. Plugins' units also have
`ProtectProc=invisible`. `_from_panel` checks both;
a server built without a token (the tests) goes by loopback alone. A few
routes are the panel's only or behave differently by origin: `/surface`,
`/touchpad`, `/setup/status` (the setup password goes to the panel only),
`/panel/painted`, `/screen/{action}` and `/renderers/park`. `POST /touch` and
`POST /panel/shown` are the panel's only: a phone gets `403` (a phone's touch
would wake a screen in standby, and its "shown" would set the toggles to
something the panel is not showing).

| Group | Routes | Used by |
|---|---|---|
| State | `GET /state` (WebSocket) | Panel, phone |
| Surface | `GET /surface` → `panel` or `remote` | Both, at start (ADR-0032) |
| Touchpad relay | `GET /touchpad` (WebSocket) | Phone ↔ panel: the trackpad, typing, the pointer or ring on a field (ADR-0121, ADR-0164) |
| Playback | `POST /renderer/{id}/activate`, `POST /transport/{command}`, `POST /volume`, `POST /volume/mute` | Both |
| Panel view | `POST /touch`, `POST /panel/painted`, `POST /panel/shown`, `POST /panel/idle/{show,hide}`, `POST /panel/standby/{on,off}` (ADR-0135), `GET /player/status` and `GET /players` (ADR-0136), `POST /panel/go/{to}`, `POST /peppy/{action}` | Panel reports; phone asks |
| Idle screen | `GET /idle`, `/idle/weather`, `/idle/wallpaper`, `/idle/wallpaper/{name}`, `/idle/wallpaper/local/{path}` | Panel (ADR-0047) |
| Library | `GET /library/{counts,strip,new,artists,playlists}`, `/library/artists/{id}/{albums,genres}`, `/library/albums/{id}`, `/library/playlists/{id}`, `/library/artist-photos`, `/library/artist-info`, `/library/more` (a library row's More, with Simple navigation too); `POST /library/action` (`play`, `add`, `next`, `shuffle`, `playlist`) | Panel (ADR-0038, ADR-0118 N, O) |
| Lyrion's radio | `GET /radio?handle=…`, `POST /radio/play` | Panel (ADR-0030) |
| Internet radio | `GET /stations` (the overview), `/stations/{popular,list,search}` (pages of stations), `/stations/{genres,countries,languages}`, `/stations/favourites`, `/stations/logo/{key}`; `POST /stations/play`, `/stations/favourites`, `/stations/favourites/address`; `PUT /stations/favourites` (the order); `DELETE /stations/favourites/{id}` | Panel, phone (ADR-0180; [Internet radio](#internet-radio)) |
| Lyrion menus | `GET /menus`, `/menus/browse`, `/menus/letters`, `/menus/more`; `POST /menus/act`, `/menus/search` - when Extended navigation is on; `POST /menus/do` (a More sheet's favourite or entry) whenever the library is on | Panel (ADR-0118) |
| Enrichment | `GET /enrichment` | Panel, phone |
| Equaliser | `GET`/`PUT /equaliser`, `POST /equaliser/settings`, `PUT`/`DELETE /equaliser/settings/{key}`, `GET`/`POST /equaliser/headphones` - for the output in use, balance, loudness and crossfeed included; `equaliser` on `/state` (ADR-0162, ADR-0197; `eq_control.py`, `eq_engine.py`, `headphones.py`) | Both |
| Settings | `GET /settings`; `PUT /settings/{key}` (write a value); `POST /settings/{key}` (run an action); `GET`/`POST /settings/{key}/items` (list rows: Wi-Fi, trusted devices, backups, `lyrion-server.shares`, `lyrion-server.usb_folders`, `lms_server`); `GET /network/wifi` (the connected network's signal, speed, band, channel and address, no rescan - ADR-0123); `GET /notices/{name}` (Legal, Credits) | Both (ADR-0035) |
| Skins and plugins | `GET /skins`, `/skins/{name}/preview`, `/plugins/{id}/mark`, `/plugins/{id}/artwork/{key}`, `/plugins/catalogue`; `POST /plugins/upload`, `/plugins/{id}/uninstall`, `/plugins/catalogue/install` | Settings (ADR-0050, ADR-0106, ADR-0168) |
| Bluetooth | `POST /bluetooth/pairing/{answer}` | Panel (ADR-0045) |
| Hardware report | `GET /hardware-report` (the board by EEPROM, driver, overlays, controls, formats and rates; the screen's EDID and touch controller - no serials), `POST /hardware-report/tones` (a 1 kHz tone at -20 dBFS at 44.1, 96 and 192 kHz through `output`, and the rate and format the card ran at; `409` while any card plays), `GET /hardware-report/prompt` and `POST /hardware-report/prompt/dismiss` (the System page's one line, a week after a board or screen that is not Tested was first seen, per piece of hardware; kept in the internal `_hardware_prompt` key; a prepared report dismisses it too), `POST /hardware-report/screen` (`{"show"}`: the test pattern on the panel, through `screen_check` in `/state`; taken down after 120 s) and `POST /hardware-report/screen/result` (the panel's four corner taps in screen pixels, measured against 6 % of the diagonal), `POST /hardware-report/issue` (`{"answers", "notes", "tones"}` -> the pre-filled GitHub *Hardware feedback* form's address; its answers are text fields, which GitHub fills from a link and dropdowns are not; the result is kept in `_hardware_feedback` with the sound card and screen it was made on), `GET /hardware-report/kept` (that one, or `null` - dropped once the board or screen in use is another) and `POST /hardware-report/kept/clear` (*Start over*), `GET /hardware-report/file` (that feedback as a text file, for e-mail - ADR-0138) - `hardware_report.py`; the *Reported* state from `hardware_reports.json` (`hardware_reports.py`), which only `tools/hardware-reports.py` writes, from the issues labelled `accepted`, along with HARDWARE.md's table | Settings on a phone or computer (ADR-0126) |
| Network | `GET`/`POST /network/cable` and `/network/wifi/address` (an address, Automatic or Manual), `POST /network/keep` (ADR-0123); `GET /network/wifi` (the connected network's details) | Phone, computer, panel |
| Backups | `GET /backups/{name}` - one backup from the Backups share, as a file to save (ADR-0083 as amended 2026-10-08); a name that is not one of ours is refused, and a link under a backup's name is not sent (`backups.open_archive`, `O_NOFOLLOW`; Finding 125 #2) | Phone, computer |
| Problem report | `POST /report/prepare` (`{"what", "often"}`) starts it in the background; `GET /report/status` gives the seven steps of `problem_report.STEPS`, each `done` with what it found, then the file's name, size and contents; `GET /report/file` (the zip) and `GET /report/issue` (the GitHub form's address: what happened, how often, the version, what was taken out and the log's last errors, cleaned, under 7,500 characters) for an hour after; one at a time (`409`). The zip holds the journal, the updater's log, versions, hardware and settings, scrubbed on the device: known values are matched in any case (except the log's own level words, so a track called "Warning" does not take every `WARNING`); line-shape rules take out the geocoded town on weather lines and the artist names on the artwork sweep's lines, and a USB device's serial number (the kernel's `SerialNumber:` line, a disk's by-id name - `usb-`, `wwn-`, `ata-`, `nvme-`, `mmc-`, `scsi-`); a query string's coordinates count as a place; the log is scrubbed in pieces of whole lines (`PIECE`), looked up word by word, so the core's event loop is not held up. `POST /report` still answers the zip in one request | Settings on a phone or computer (ADR-0125, ADR-0138) |
| Screens | `POST /screen/{action}`, `/screen-new/{action}` | Panel (ADR-0109) |
| Setup | `GET /setup/status`, `/setup/answers`, `/setup/networks`, `/setup/screen`, `/setup/plugins`; `POST /setup/answers`, `/setup/finish`, `/renderers/park`, `/settling/hide` (*Use the player now*), `/settling/done` (the OK on a settling screen that names a failed download, ADR-0128) | Setup page (ADR-0104) |
| API page | `GET /api` (→ `/api/`), `/api/` (Swagger UI), `/api/openapi.json` (the description, with this player's release as its version), `/api/swagger-ui/{file}` (the page's own files, by name) - all `404` while *API explorer* is off | Browser (ADR-0152) |
| UI files | `GET /`, `/assets/*`, a fixed list of web-app files | Browser |

The UI routes are registered **after** the API so nothing in the bundle can
shadow an API path, and `index.html` is served `no-store` while hashed assets
are cacheable.

Errors follow one convention: `400` invalid value, `404` unknown thing, `405`
not settable, `409` not possible now (nothing active, row locked, Extended
navigation off), `502` LMS unreachable, `503` not wired up.

## Adapters: the renderer contract

**Names.** The renderer whose id is `lms` (squeezelite, the LMS CLI, the
`lms_enabled` row) is shown to people as **Lyrion** - its manifest's name -
since 2026-10-10 (George: *"rename to lyrion everywhere"*). This guide keeps
"LMS" where it names the protocol, the server's CLI or an identifier.

`adapters/base.py` is the authority for what a renderer is. ADR-0013 requires
the built-ins to implement the same contract a plugin does.

- **`Capabilities`** (frozen dataclass) - declared once per adapter class and
  published in `/state`: `audio_connection` (always `output`, ADR-0009),
  `acquisition_events`, `supports_artwork`, `supports_sample_rate`,
  `sample_rate_is_source`, `volume_managed`, `volume_mechanism`
  (`dummy_mixer`, `software_api`, or `output` for a renderer with no level
  of its own, ADR-0180), `dummy_mixer_card`,
  `volume_over_bluealsa`, `volume_handed`, `controls`.
- **`Adapter`** (abstract) - `renderer_id`, `release_action` (`pause` or
  `disconnect`), `unit_name` (the systemd unit that opens the device, used to
  attribute a busy device), an optional `release_ladder`, and:
  - `run(on_acquire, on_release)` - watch the renderer forever and call the
    callbacks on a deliberate acquisition or a release with nobody taking over;
  - `release()` - polite stop through the renderer's own API;
  - `signal_stop(force)` - SIGTERM / SIGKILL escalation;
  - `device_freed()` and `restart_after_release()` - hooks for two measured
    races.
- Transport commands are coroutine methods named after the command (`play`,
  `pause`, `next`, `previous`, `shuffle`, `repeat`, plus `activate` for LMS),
  offered only if listed in `controls` (ADR-0037).

| Adapter | Watches | Volume mechanism |
|---|---|---|
| `lms.py` | CometD push from Lyrion; JSON-RPC on port 9000 for calls | `dummy_mixer` |
| `spotify.py` | go-librespot's HTTP API and `/events` WebSocket | `software_api` |
| `bluetooth.py` | BlueZ `MediaPlayer1` over D-Bus `PropertiesChanged` | declares `dummy_mixer` with `volume_over_bluealsa`; the level travels over bluealsa's D-Bus API (ADR-0054 §1) |
| `plugin.py` | Nothing; events arrive on the plugin socket | Declared by the plugin |
| `radio.py` | mpv's JSON socket (`mpv_ipc.py`), while a station plays; a station starts from a route, never from an event outside the core | `output`: mpv at its own 100 %, the slider the output's level |

Arbitration (who wins the device, the release ladder, the transition screen)
is described in `audio-path.md`.

## Settings

### Configuration: two layers

| | `config.py` → `/etc/gexis/core.toml` | `settings.py` → `/var/lib/gexis-core/settings.db` |
|---|---|---|
| What | Deployment-time paths and ports (LMS host/port, state port 8090, meter port 8091, UI dir) | Runtime choices a user makes in Settings |
| Format | TOML, read once at start; unknown keys refuse to load | SQLite, one `key → JSON value` table |
| Changed by | The image, or by hand | `PUT /settings/{key}` |

### The registry

`settings_registry.json` is the executable form of ADR-0022's inventory:
eight groups (Library, Sources, Handoff, Audio, Display, Enrichment, Plugins, System;
that order since 2026-10-19),
each a list of rows. System took in Device on 2026-10-10 (George: *"it is
confusing to have both"*), under the sub-headings This player, Network,
Updates, Backup and reset, Help, About and Power; no key changed. A row has a `key`, a `type` and presentation
fields. Types: `toggle`, `choice`, `number`, `text`, `multi`, `intervals` (settable; the last, ADR-0135, a list of `{from, until, days}`),
`readonly`, `action`, `group` (a sub-heading), `list` (items from discovery,
such as Wi-Fi networks) and `document` (Legal, Credits). ADR-0044 added the
row mechanics `list`, `warn`, `onlyWhen`, `optionsFrom`, `picker` and
`surfaced`. A `multi` with `optionsOpen` keeps values beyond the options
offered now and, with `allowEmpty`, may be empty; with `picker` and
`optionGroups` (each option's section) it opens the full-screen list in
sections with a tick each - *Skins in rotation*, ADR-0195 C18. A row that opens its own sheet shows its `note` there, not on the
tile; `summary` is the one line it shows on the tile instead (2026-10-18,
*Personalise*). A choice's options can carry `optionTags` (a word beside an
option: only *Tested* since 2026-10-18, for a model tested here or reported
working by owners, `hardware_reports.shown_tested`) and `optionProblems` (a
line under an option owners reported a problem with). The screens and boards
lists get both from the registry (`OPTION_TAGS`, `OPTION_PROBLEMS`); the
outputs, a daemon's own list, from `option_tags` and `option_problems`
injected by `__main__.py`. A choice's `defaultTag` is published as the tag of
the option the row falls back to now (its `defaults` callable, else the
registry default): *From your time zone* beside *Popular here*'s time-zone
country, chosen or not (ADR-0180).

`settings_registry.py:Settings` wraps the store and the registry (ADR-0035):

- **A row is "wired" only when code reads it.** `__main__.py` passes a
  `wired` map of key → callback; a write to an unwired row is refused with
  `409`, and the payload marks it `wired: false`.
- **Value precedence**, highest first: the stored value, the flash-time seed
  (`/etc/gexis/settings-seed.json`, validated row by row; seeds for
  `output_device` and `skin` are checked for form only, since only the
  daemon lists their options, and at run time), a `defaults`
  callable (deployment config or the running system), the registry default.
- **The API publishes every row and the panel filters**: each row carries a
  computed `visible` (from `onlyWhen` - a value, `"*any*"`, `{"not": v}` or,
  since 2026-10-11, `{"in": [v, ...]}` - including a heading's or a group's
  condition), its current `value`, `options` for `optionsFrom` sources
  (`skin_corpus`, `timezones`, `output_device`, `screens`, `boards`), `unavailable`
  options greyed with a reason (ADR-0044 §8), a plugin's `status`
  report (ADR-0119), and the core's `indicator` on the heading above a
  service's rows (ADR-0129, below).
- **A text row may carry `pattern`** (matched whole) and **`invalid`** (the
  sentence for a refusal): a value that does not match is refused with `400`
  before it is stored. An empty value is not checked.
- **A service says whether it is connected** (ADR-0129), on the heading
  above its rows, which names its switch in `indicatorOf`.
  `_follow_service_plugins` in `__main__.py` looks every 10 s at each
  switched-on service:
  - a unit that has `failed` gets the `status` *could not start*;
  - a manifest with `"connection": true` (the player's own plugins only)
    gets `Settings.indicate(row, tone, text)`.

  `connections.py` reads `/proc/net/tcp` and `tcp6` for an established
  connection off the device by the unit's `User=`. With one, the heading says
  *Connected* (`ok`). Without one it says *Connecting* (`wait`) for
  `GRACE_S` = 60 s, then *Not connected* (`bad`). A failed unit is `bad`
  at once.

  Internet radio's heading names `radio_enabled` too, but the core says
  nothing there: Settings says *Ready* itself while the radio is on and
  `GET /stations/countries` answers - the directory's list, asked now or
  kept from the last day - with `reachable` not false (ADR-0180). With
  `reachable` false (the last day's list, or a 503 with nothing kept) it
  says *Directory unreachable* (`wait`). The same answer is *Popular
  here*'s country sheet: only the codes it returns, with their counts,
  and the chosen and the time zone's country; every country without it.
- Every successful `set` calls the row's callback and then bumps
  `settings_revision`, so every open client refetches. `PUT
  /settings/{key}` answers `{key, value, revision}`, the revision being the
  one the save made.
- **`GET /settings` reads each source once** (`memo.py`, 2026-10-16): built
  inside `memo.scope()`, the functions marked `@memo.once` (screen ports, USB
  devices, installed skins, a row's blocked choices) answer each set of
  arguments once for that answer and are read fresh for the next, never
  kept between answers. 0.14 s became 0.06 s on sofapi; while it ran,
  every other request to the player waited.

### Migrations

`settings_migrations.py` holds an ordered, append-only tuple of `Migration`
steps (`rename`, `drop`, or custom). The store records how many have run under
`_settings_schema`; `migrate()` runs the remainder at start (ADR-0105 §5).
`settings_shipped_keys.json` lists every key any release has shipped; the
registry tests fail if a key leaves the registry without a migration, or
appears without being added to that file. Plugin keys (`<id>.<key>`) are not
tracked.

## Library, radio and Lyrion's menus

**Library** (`library.py:LmsLibrary`, ADR-0030/0038) runs **typed** LMS
queries (albums, artists, genres, playlists) and returns only the fields the
screens draw. The panel never sends an LMS command. Lists are cached in memory
until LMS's `lastscan` changes, because a rescan renumbers ids: a full one
every id (Finding 029), others some. The core looks at most once a minute,
on a read and from its own loop while Lyrion is on. **A scan that settles
on a new `lastscan`**, or a change of the one-list setting, moves
`library_revision` on `/state` (ADR-0191 C9): the panel reads Home again and
forgets the artist and playlist lists and the artist photos it held. An
album opened from Home's row or an artist's page that answers 404 is looked
for by its title and artist, in Home's row read anew and then among the
artist's albums, and opened under its new id; found nowhere, the panel says
it is no longer in the library (C11). An album not found makes the core look
at `lastscan` at once, so that search reads from after the scan. **An id is looked up before it is played or
added** (`exists`, ADR-0191): Lyrion 9.1.1's load stops the music and empties
the queue before it looks the id up, then closes the connection on an album
or artist that has gone (Finding 165), so a page opened before a rescan gets
a 404 marked `gone` instead, and the queue stays as it was. A closed
connection is `LibraryRefused`; a load is never sent twice. Extended
navigation's actions take the same lookup. Artwork URLs are LMS's own resizer, requested at a
ladder of sizes matched to what is drawn (ADR-0070). A queue the daemon itself
changed is re-read at once rather than waiting for LMS's push (ADR-0071). A
queue row's picture (`adapters/lms.py:_row_artwork`) is a stream's own
`artwork_url` when it has one, through LMS's image proxy at the row's size:
a track from Spotty or another streaming app, not yet played, has a `coverid` whose cover is LMS's
generic placeholder (`coverart: 0`). A library track keeps its `coverid`
cover.

**Album artists follow Lyrion's *one list of artists*** (ADR-0191, Finding
165). `useUnifiedArtistsList` is read with `lastscan`, and a change drops the
cache. Off, the six album-artist queries send `role_id:ALBUMARTIST` (LMS adds
ARTIST itself); on, `role_id:ALBUMARTIST,ARTIST`, and Various Artists, which
LMS then leaves out of any role query, is added first from its own list
(`artists 0 1`, keyed `" "`), later pages shifted by one. An artist's albums
are asked for with the compilation flag and the artist's roles
(`tags:…wR`): a compilation they are not album artist of becomes
`release_type` `COMPILATION`, sorted after their own albums. Their genre
tags come from their own albums, one `genres album_id:` each.

**Lyrion's radio** (`radio.py:RadioBrowser`) and **Lyrion's menus**
(`menus.py:LyrionMenus`, ADR-0118) are SlimBrowse walkers built on one idea:

- The core walks LMS's menu tree and gives the panel an **opaque handle**
  (`secrets.token_urlsafe`) per item, mapped to the command spec it stands
  for. The panel can only browse or act on handles the core issued, so the
  unauthenticated LAN API cannot be used to run arbitrary LMS commands.
- Handle tables are bounded (oldest dropped); a dropped handle is re-issued by
  browsing to it again.
- **An item is what its resolved command says**: one ending in `play` is
  playable, one ending in `items`/`browselibrary` is a folder. Following a
  list's inherited `go` action blindly would start playback.
- Radio is rooted at `["radios", "menu:radio"]`; Podcasts and anything asking
  for typed input are excluded.
- Menus is rooted at the home menu and offers My Music, Favourites, Apps and
  any top category an app adds. It leaves out the player's settings and power
  nodes, entries that write, preset buttons and one-off actions. It adds
  letter indexes (cached 30 minutes) and search with text typed on the phone.
  It is only served while the `lms_extended_nav` row is on.
- **A row's More** (ADR-0118 N, O; Phase 40): `more`/`context` read Lyrion's
  own context menu - an item's `more` action, or `trackinfo`/`albuminfo`/
  `artistinfo items` by a library id - and sort it: what the row's own
  buttons do (`playlistcontrol`) is left out, as are presets, the cover
  alone and a rescan; `jivefavorites` is Lyrion's favourites; a
  `browselibrary` to an artist or an album is a link (for the library's own
  rows, not a credit with a `role_id`, which has no page of the player's);
  *More Info*'s plain lines are the details (20 at most); anything else is an
  app's own entry, a level to open or something done - entries that write
  are offered here and only here. `do` runs one and answers Lyrion's
  confirmation menu (*Cancel* / *Add …*) itself. Rows say whether they have
  More, what library item they are (`library`), and a playable `http(s)`
  stream is a `station` in the shape Radio's favourites keep
  (`radio.lyrion_station`, an address-added id), so the panel's heart can
  save it. Lyrion's radio rows carry the same, with their logo through
  Lyrion's image proxy.

## Internet radio

ADR-0180, Finding 146. The player's own radio, with or without Lyrion: a
directory client, the logos, the favourites and a renderer (mpv, in
[audio-path.md](audio-path.md#the-renderers)), behind
`radio_service.py:RadioService`, which the `/stations` routes call for the
panel, the phone and Home Assistant alike. Lyrion's radio (`radio.py`,
above) is untouched; the Radio screen opens it as *Lyrion's radio*.

- **The directory** (`radio_directory.py`) is radio-browser.info, read by
  the core with `User-Agent: GexisPlayer/<version>`. **Its servers are
  found, never written in**: every address `all.api.radio-browser.info`
  gives is named back to its host (`de1.api.radio-browser.info`), a name
  outside `.api.radio-browser.info` passed over, and they are tried in turn
  in a random order, looked up again after an hour or once all have failed.
  A 5xx, a timeout (6 s) or a refused connection passes to the next; when
  none answers the directory is *unreachable* (`Unreachable`; with nothing
  kept, a 503 with `reachable: false`), an answer of its own, never an
  empty list.
- **Every list is kept on the device for a day** (`/var/cache/gexis-core/radio/`,
  ADR-0022 [H]): browsing again costs nothing, and a directory that is down
  still shows that day's lists, with `reachable: false` once an ask has
  failed. Older than
  a day, a list is asked for again; with the directory down it is not shown
  stale. Only stations whose last check passed (`hidebroken`); pages of 50,
  the most played first (`clickcount`); the 200 best-filled genres and 120
  languages. **A station on a home-network address is left out** - a
  private, loopback or link-local number, `localhost` or a `.local` name,
  for its stream or its logo (`on_the_internet`): the directory is public
  and anyone may edit it. A logo that is missing, not a web address or an
  `.ico` counts as none.
- **A play is counted** (decision 5): playing a listed station asks
  `url/{uuid}`, which counts the play and answers the station's address
  now; a favourite whose address moved keeps the new one (stations move
  hosts). With no answer in 3 s the kept address plays. A station added by
  its address is neither asked for nor counted.
- **The logos come through the player** (`radio_logos.py`, George
  2026-11-14), so only the player's address reaches a station's site.
  Every station a screen is given names its logo as `/stations/logo/<key>`,
  the key the first 16 hexadecimal digits of the address's sha256, and only
  an address the core handed out is fetched: a key is no way to make the
  player fetch something. A host that resolves to a home-network address is
  refused, and so is a redirect to one (three at most). A picture is told by
  its first bytes, not by what the site says - PNG, JPEG, GIF or WebP, at
  most 512 KiB; SVG is refused, as it can carry script and would be served
  from the player's own address. Logos are kept in
  `/var/cache/gexis-core/radio-logos/` for 30 days (600 at most); one that
  could not be fetched is not asked for again for a day. None is a 404, and
  the screens draw the radio mark.
- **The favourites** (`radio_favourites.py`) are the player's own list,
  apart from Lyrion's, kept in the settings store as `_radio_favourites` - a
  value no Settings row shows - so a backup carries it, a restore brings it
  back and a factory reset clears it. Each keeps the directory's id (or
  `address-` and a hash of the address, for one added by its address), its
  name, logo, address, country, codec and bitrate, so it plays with the
  directory down; an entry that is not a station is passed over. At most 200
  (ADR-0022 [H]). A new order must name every favourite once, or it is
  refused (409), so a phone and the panel reordering at once cannot lose
  one. Next and Previous step through them, from the last round to the
  first.
- **A station added by its address** (`POST /stations/favourites/address`,
  the phone's *Add by address*): an http or https address and a name. It is
  played as any station is, and kept only if it sounds within 20 s
  (`CHECK_S`, ADR-0022 [H]), then goes on playing; otherwise the radio stops
  and the answer is a 422. Its codec and bitrate are mpv's, once it sounds.
- **Playing** (`RadioService.play`): refused with a 409 while the source is
  off; the device is acquired for `radio` through the supervisor first, so
  whoever held it is released as in any takeover, and only then does the
  renderer look the address up and load it. A takeover while a station is
  still being looked up stops that play.
- **`/state`'s `radio`**: the station (its logo by the player's address,
  `favourite`); `state` - `connecting`, `playing`, `reconnecting`, `stopped`
  or `not_answering`; the watchdog's `attempt` of `tries`; `lines` -
  `split` (artist and title, ICY's `StreamTitle` split at its first `" -
  "`), `whole` (the line as the title) or `none` (nothing sent, or only the
  station's name: the name is the title, and there is no album line); and
  `favourites`, a revision raised on every change of the list, on which
  every surface reads `GET /stations/favourites` again (`ui/src/lib/radio.js`).
  In the metadata, the station's name is the album when something was sent,
  the title when nothing was. The track's cover is looked up as for any
  renderer that sends none, by the recording (the album being the station's
  name); the station's logo stands in until one is found, and when none is
  (`fallback_artwork`).
- ***Popular here*'s country** is `radio_country`, chosen from tzdata's
  `iso3166.tab`; until it is set, the time zone's country. Settings' *Ready*
  and *Directory unreachable* on its heading come from `GET
  /stations/countries` (see [The registry](#the-registry)).

## Enrichment

`enrichment.py` decides who to ask, how often, what to believe and what to
keep; `providers.py` does the network calls. Principles from ADR-0012 and
ADR-0040:

- **Additive only.** Renderer-supplied text is never replaced.
- **Keyed on `(artist, album, title, duration)`**, never on LMS ids. Each
  provider's answer is cached under the scope it depends on (artist, album or
  track; `SCOPES`), so an artist's biography is fetched once for all their
  tracks.
- **Three outcomes.** `FOUND` is cached; `MISSING` is cached for 7 days;
  `UNAVAILABLE` (timeout, 5xx) is **never cached**, and that provider is
  backed off for 15 minutes.
- **Confidence threshold.** A scored match below the `confidence` setting
  (default 90) is discarded.
- **Never on a screen's path.** `for_track` starts every eligible provider at
  once, waits at most 4 s, merges what has arrived in provider order and
  reports the rest as `pending`; late answers still land in the cache. Two
  asks for the same track and provider share one fetch.

**Rate limiting** is per host, not global: `providers.Http` holds one session
and one minimum-interval `Limiter` per host (MusicBrainz and ListenBrainz
1.1 s, Wikipedia/Wikidata 0.3 s, LRCLIB 0.4 s, TheAudioDB 2.1 s), retries
500/502/503/504 twice and sends a descriptive User-Agent. `ArtistIdentity`
resolves an artist's MusicBrainz id once and shares it between providers.

Provider order as wired in `__main__.py` (merged field by field, earlier
wins):

0. the lent Plex library (`plex.py`, ADR-0184): `plex-release`, an album's
   cover, and `plex-artist`, an artist's biography (credited *Plex*),
   picture, similar artists (Plex's *Similar*, up to 30) and popular tracks
   (the artist's tracks in the library, `sort=ratingCount:desc`,
   `group=guid`, ten). Asked only while the Plexamp plugin lends a library
   (the contract's `library` event: the server, its local address and its
   token, held in memory only) and `plexamp.plex_info` is on. One index of the
   library's albums and artists, read a page at a time and kept six hours;
   albums match on the artist or lead artist and the whole folded title
   first, then on `match_title`, preferring the album of the year a title
   gives in brackets (`Live (1975)`), so volumes and editions keep their own
   covers (ADR-0198 F23; the covers found before are asked again once,
   `albums-whole-title`); artists on the
   folded name or the lead artist's; after a miss, on the artist's
   MusicBrainz id (`ArtistIdentity`'s, its score as the answer's confidence)
   among Plex's `mbid://` guids - an artist by that id, an album by that
   artist's album of the title (Finding 152). Pictures are paths on the player,
   `/plex/cover/<key>/<stamp>`, which asks Plex's scaler for them with the
   token. A sleeping server costs one connection wait (2 s), then the usual
   backoff. Another server than the one the cache's answers came from drops
   them, and the sweep's Plex pictures. The artist page (`/library/artist-info`)
   asks `plex-artist` first for every field, then LMS's plugin and the rest in
   their order; its *Popular* rows are Plex's titles matched to the library's
   tracks, ListenBrainz's where none matches;
1. fanart.tv artist image (page size), then fanart.tv background (idle screen
   only), then TheAudioDB artist image - pictures first;
2. LMS artist info (the Music & Artist Information plugin, `artistinfo.py`),
   LMS release info;
3. Wikipedia biography, ListenBrainz similar artists, ListenBrainz popular
   tracks (needs a token);
4. MusicBrainz release, LRCLIB lyrics, then `plex-lyrics` (ADR-0184, fourth
   step), Cover Art Archive, recording art (for radio, where there is no
   album). `plex-lyrics` stands **behind** `lrclib` (the provider's `behind`
   and `wanted`): started once LRCLIB has answered, and only when it has no
   timed words; the service merges the lyrics as one set, so the credit is
   the source of the words shown. The route asks it only while the panel
   shows lyrics (`panel.lyrics`), and answers `pending` for a track asked
   about in its first 5 s, so skipping does not spend the server's few
   lyrics an hour (Finding 153); a 404 on a listed lyric stream is
   UNAVAILABLE and backs off `plex-lyrics` alone. The panel asks again when
   its lyrics come on screen. **Timed lyrics first** (ADR-0184, 7-9): while
   `plex-lyrics` is in `pending` and LRCLIB's answer is plain words only,
   the route leaves the words out and answers `lyrics_pending`, for at most
   `LYRICS_WAIT_S` (10 s) from the first ask with lyrics on screen; the
   panel and the bar show their looking state meanwhile. A backed-off
   `plex-lyrics` is not "asked" (`EnrichmentService.asks`), so it never
   holds the words back.

Providers with a key (fanart, TheAudioDB, ListenBrainz) are skipped until
configured. Settings rows gate them: `enrichment` (all), `lyrics` (LRCLIB
and Plex's),
`artwork_lookup` (cover providers, Plex's included), `plexamp.plex_info`
(Plex; greyed until the plugin reports Plexamp claimed).

**When it runs.** A state subscriber pre-fetches 8 s into a playing track,
local providers only (`plex-release`, `plex-artist`, `lms`, `lms-release`,
`lrclib`), so skipping costs
nothing. If the renderer sent no artwork (Bluetooth, a radio stream) it also
looks for a cover and publishes it into the state (ADR-0081). Everything else
is fetched when the panel or phone asks `GET /enrichment`.

**The cache** is `/var/lib/gexis-core/enrichment.db`: an `enrichment` table
(key, provider, outcome, value, confidence, `used_at`) and a `notes`
key-value table for non-track facts (artist photo URLs, MusicBrainz ids,
sweep results), keyed on folded names.

**How large it may grow** (George, 2026-10-12: as large as the card can
afford without the player running short of space). `Cache.tidy` keeps at
least `FREE_FLOOR_BYTES` (2 GiB) free on the filesystem that holds the file
and never lets the cache take more than `CACHE_SHARE` (10 %) of it. Past
either, it deletes `enrichment` rows used longest ago (`used_at`, which rows
from before take from their stored time) - never those for the track
playing - in small transactions until the cache is under `TIDY_TO` (80 %) of
what the two limits allow, so the next answer does not trip it again. Freed
pages from `RECLAIM_MIN_BYTES` (1 MiB) on are handed back to the filesystem:
new files use incremental auto-vacuum, and an existing file is `VACUUM`ed
once, the first time, while the event loop's reads miss and its writes are
skipped rather than wait - the answers' and the notes' (ADR-0199 B8). A read notes `used_at` in memory and it is written
with the next write, so a cache hit costs no commit. `Cache.keep_tidy` runs
it at start and every `TIDY_EVERY_S` (an hour), in a worker thread on a
connection of its own. The `notes` table is not trimmed. A backup carries
this file (ADR-0083), so a large cache makes a large backup.

**Artist photos from LMS** (`LmsArtistInfo`) are kept together with the LMS
server they came from and its last scan: LMS artist ids are renumbered by a
full rescan and differ on another server. At most once a minute, when photos
are asked for, the server's status is read; if the address or the last scan
differs, the stored photos are dropped and asked for again - **except after
a rescan of the same server** (George, 2026-10-14: the Album Artists grid
took more than 30 s; four rescans in twelve hours on sofapi had each dropped
all ~950 photos): a snapshot of every artist's id and name
(`artist-photo-names`) is kept with the photos, and only the photos and slow
markers of ids both snapshots name alike are kept
(`LmsArtistInfo._revalidate`): every id held, in memory or in the store, that
now names someone else, no one, or that the old snapshot never listed (a
composer, whom the snapshot's `artists` query leaves out) is dropped
(Finding 125 #21). Another server, no snapshot yet, or names that cannot
be read now drop everything, the snapshot with it, so a later rescan is
never judged against a snapshot that could not be refreshed. A scan under way
drops nothing, and a server that gives no status is judged by its address
alone; photos stored before this record existed are asked for again once.
**The `lms` and `lms-release` providers' stored answers go with the photos**
(George, 2026-10-12): their pictures carry the same LMS ids, so
`LmsArtistInfo.forget` tells its `on_forget` listeners, wired in `__main__.py`
to `Cache.forget_providers("lms", "lms-release")`. The two providers'
`before_cached` hook runs the same check (`check_scope`, at most once a
minute) before a stored answer of theirs is read, so a rescan is noticed even
when only cached answers are being read. **One check runs at a time and every
caller waits for it** (Finding 125 #23): a caller arriving while it fetches
the names is not served a renumbered id's old photo or answer. A player that never recorded whose
photos it held drops them once, after the upgrade. Stored enrichment answers whose
picture links go through LMS's image proxy are moved to the LMS address in
use as they are read (`EnrichmentService(lms_base=...)`).

Related modules:

- `artwork_sweep.py` - Settings buttons that walk all album artists and fill
  portraits and album covers: from the lent Plex library first, stored apart
  (`plex-artist`, `plex-album` notes, `<key>/<stamp>`) and read first while
  Plex is ready (ADR-0184); then from fanart.tv in one call per artist
  (ADR-0059, ADR-0068, ADR-0075), still kept so the lists fall back to it.
  Bumps `pictures_revision` once at the end.
- `fanart.py` - the visualiser's fanart frame: up to 10 photos per artist
  from LMS's `artistphotos`, kept on disk in `/var/cache/gexis-core/fanart`
  (60 artists) and fetched ahead for the next track (ADR-0112). An artist
  answered with no photos is asked again once that answer is older than
  `EMPTY_RECHECK_S` (30 days, by the `.done` marker's own time); an artist
  whose photos were found is not asked again. The folders are named by LMS
  artist id, so they follow the artist photos' check (Finding 125 #22): the
  fanart frame calls `check_scope` before it looks photos up (its tracks may
  come from a source that reaches neither the grid nor LMS enrichment), and
  `LmsArtistInfo.on_renumber` calls `Fanart.drop` with the ids still naming
  the same artist - every other folder goes, all of them for another server.
  A fetch under way when the ids change hands keeps nothing.

## The waveform (ADR-0201)

`waveform.py` works out how loud a song of Lyrion's library is from start to
end, for the progress bar. `Waveforms.follow` subscribes to the store with
this player's own state and keeps two tracks: the one playing
(`LmsAdapter.current_track_id`) and the next in the queue. One worker
(`run`) takes the first of them without an answer:

1. `songinfo` for the file's address, change time, size and length. Only a
   `file://` address goes on; `#start-end` is a cue sheet's track.
2. `Store` (`waveforms.db`) by a hash of the first three: a song played
   before is ready at once.
3. Else `mpv` reads `<Lyrion>/music/<id>/download` and writes 11,025 Hz mono
   samples to a pipe, at nice 19 and as `gexis-radio` - mpv opens the pipe by
   name, so the pipe is made that account's. `Loudness` keeps one number for
   each 23 ms and makes 400 values of them, 0 to 100.

The next song waits 5 s, the playing one 0.5 s; a song that is neither any
more has its mpv stopped. A song that fails twice, or decodes short of its
length, has no waveform until the core restarts. Nothing here reaches
playback.

`StateStore.set_waveform` publishes the key with the track it belongs to, as
a found cover is: `/state`'s `waveform` is null the moment the track changes.
On a group's member the key comes with the leader's state (`mirror_of`) and
`/waveform` fetches the values from the leader
(`Multiroom.leader_waveform`). *Progress bar* on *Plain bar* stops the work.

## Plugins

A plugin is a separate process speaking a line protocol to the core
(ADR-0016, ADR-0084). `docs/PLUGIN-CONTRACT.md` is the full contract; the
pieces in code:

- **Manifest** (`plugins.py`, ADR-0086): `plugin.json` plus an optional
  `mark.png` under `/usr/share/gexis/plugins/<id>/`. It holds `id`, `name`,
  `kind` (`renderer` or `service`), `unit`, and optionally `area`, `accent`,
  `label`, `status`, `port`, `enabled_row` and `settings` rows. It is read
  whether or not the process runs, so a switched-off plugin still has its
  Enabled switch. The three built-ins ship manifests too
  (`image/stage-gexis/03-core/files/plugins/`).
- **Settings rows** from a manifest are merged into the registry with keys
  prefixed `<id>.`; every plugin gets an `Enabled` row wired to its unit. A row
  may name an environment variable, and `plugin_env.py` writes those values to
  `/run/gexis/plugins/<id>.env` for the unit's `EnvironmentFile=`, so programs
  that cannot speak the protocol can still be configured (ADR-0088). A plugin
  whose rows the registry refuses at start (`with_plugins`, `_settled`) is not
  wired: the core starts, its file holds none of those rows (`_env_values`),
  its unit is left as it is, and the Plugins page has a read-only
  `<id>.missing` row, *Needs attention* (ADR-0198 F22).
- **Socket** (`plugin_server.py`): `/run/gexis/plugins.sock`, mode `0660`,
  group `gexis-plugins`, one JSON object per line, contract version `1`.
  **A connection is the plugin its unit runs** (ADR-0199 C5): the core reads
  the connecting process (`SO_PEERCRED`), its unit from `/proc/<pid>/cgroup`
  (the first part of the path below the slices; `unit_of_peer`), and refuses
  an uploaded plugin's id from any unit but its own
  `gexis-uploaded-<kind>@<id>.service`, and any other id from a unit that
  runs a plugin (an uploaded one's, or one a manifest names). A shipped
  plugin may connect from any unit that runs no plugin (AirPlay's adapter,
  `gexis-airplay.service`, beside `gexis-shairport-sync.service`, which its
  manifest names). The daemon passes `peer_unit=unit_of_peer`; without it
  (tests of the rest) nothing is checked.
- **Renderer adapter** (`adapters/plugin.py`, ADR-0089): turns a renderer's
  `hello` into `Capabilities` (refusing unknown controls or ladder keys, and
  a ladder wait that is not a finite number of seconds from 0 to 20,
  ADR-0199 C1) and implements every `Adapter` method as "send this command
  and await `ok`".
- **Covers as bytes** (`plugin_artwork.py`, ADR-0167 T9): a plugin's
  `artwork` event (a JPEG or PNG in base64, at most 1 MiB); the last two per
  plugin are kept in memory and served at `/plugins/<id>/artwork/<key>`, the
  first 16 hexadecimal digits of the picture's sha256, which the plugin names
  as its metadata's `artwork`. Forgotten when the plugin disconnects.
- **Uploaded plugins** (`uploads.py`, ADR-0106): a checked `.tar.gz`
  installed under `/var/lib/gexis/plugins/<id>/<version>/` and run by the
  sandboxed template units `gexis-uploaded-{renderer,service}@<id>.service`.
  An uploaded id may never shadow a shipped one. An upload is streamed to
  a file in `/var/lib/gexis/plugin-upload/` (root's only), one at a time - a
  second while one is under way is a 409 - and the file goes once it is
  checked and installed (ADR-0199 C3). `check` reads the archive to its end
  first, so a damaged or cut-short one (gzip's CRC) is refused with that
  reason (C4); it refuses a `plugin.json` over 64 KB (C3), the version
  `current` (the link install keeps, C6) and any `enabled_row` (C7: an
  uploaded plugin's switch is always its own `<id>.enabled`; one installed
  before is read without it).
- **The plugin catalogue** (`plugin_catalogue.py`, ADR-0168): other
  authors' plugins, listed in `gcarstoiu/gexis-plugins`. The core reads
  `catalogue.json` and the signature of its serial (`catalogue-<serial>.json.sig`,
  so a cached catalogue is never paired with another's) from that
  repository's release `index` a minute after it starts, then daily, and
  when *Add plugins* asks
  (`?refresh=1`, at most every 15 minutes); verifies it with `gpgv` against
  `/usr/share/gexis/keys/gexis-catalogue.gpg` - nothing but its serial is
  read before that, to find the signature (ADR-0199 C8) - refuses a serial
  lower than one accepted, and keeps the last good read in
  `/var/lib/gexis/catalogue/`. The background reads log any error and go on
  at the next planned read (C8).
  Installing downloads the version offered to this player (its contract,
  its lowest release), refuses an archive that is not the listed one (size,
  sha256), and installs it as an upload (`uploads.install`), recording
  `origin: catalogue` in `plugins-known.json` - so a restore installs it
  from the catalogue again: every such plugin downloaded and installed in
  turn, then the core restarted once. What it could not install yet (no
  network at the start, a download that stopped) is tried at each read,
  the reads then coming a minute after a miss and twice as long after each
  further one, up to the daily read. A read that brings a different
  serial moves the settings revision, so open screens read again. A
  *withdrawn* plugin is marked on its row (its note is worked out with every
  settings read, so a withdrawal read during a run shows at once); a
  *blocked* one is switched off at once (the core restarts once, so its row
  says why - after any catalogue install under way, which a restart would
  cut off) and its switch refuses to turn it on (the registry's
  `restrictions`, so the row says why and a write of on is a 409). A
  release built without the key reads nothing and says `keyed: false`;
  *Add plugins* offers only ours there. Catalogue installs that overlap
  restart the core once, when the last under way ends; so does the restart
  an upload from a file or a Remove owes (`Service.restart_once_idle`), and
  its answer names the downloads it waits for (`waits_for`), which the page
  says.
- **One store for every plugin** (`plugin_store.py`, ADR-0169): ours that may
  be added (not the Lyrion client, Spotify, Bluetooth), the visualiser skins
  among them as `visualiser-skins`, are added or not, recorded in the
  settings store as `_plugins_added`: setup writes what it chose; the first
  start without one (an update) writes what is in use (on, or its software
  downloaded). A switch row of ours not added is hidden (`shown`), and its own
  rows hide with it as they do when it is off. `GET /plugins/store` lists ours
  with `added`; `POST /plugins/{id}/add` adds one and switches it on;
  `POST /plugins/{id}/remove` takes any plugin off the player (ours: off, its
  download removed, not added; an upload or catalogue plugin: as Remove did),
  keeping its settings - and an upload's data - unless `{"keep": false}`.
  Every plugin's row says what it does (`plugin_line`): its summary, else its
  kind and where it came from.
- **What a plugin asks for** (`plugin_permissions.py`, ADR-0170): a
  manifest's `permissions` (`cec`, `gpio`, `usb`; any other name refuses the
  package) are granted only with its person's consent, kept as `granted` in
  `plugins-known.json`: an upload that asks for something not yet agreed is
  answered `409` with the list and sent again with `?grant=`; a catalogue
  install takes `grant` in its body, and the archive must ask for exactly
  what its listing says; a restore grants nothing new. At every start, before
  it starts any plugin, the core writes a drop-in per plugin under
  `/run/systemd/system/<unit>.d/gexis-permissions.conf` (`PrivateDevices=no`,
  `DevicePolicy=closed`, `DeviceAllow=` the devices' groups, the devices'
  `SupplementaryGroups`), removes the rest, reloads systemd and restarts a
  unit whose grant changed (systemd started it at boot without one). Our udev
  rule `60-gexis-plugins.rules` gives raw USB and HID to `gexis-usb`, a group
  gexis-core's postinst makes and adds nobody to - not `plugdev`, which the
  screen's user `pi` is in (ADR-0199 D7).
- **The Lyrion Server's network shares** (`lyrion_shares.py`, the
  `lyrion-server.shares` list row): each SMB or NFS share is mounted
  read-only under `/mnt/gexis-shares/`, with a 30 s limit per mount. One
  that does not answer reads *Not mounted: the server did not answer* and no
  longer stops the shares after it. An NFS address may not begin with `-`
  (`mount` runs as root and would read it as an option). Mounting and the
  "is it mounted" checks run in a worker thread, never on the event loop: on
  a NAS that is off, a check waits out the NFS timeout. The scan for
  servers (`lyrion_scan.servers`) browses SMB and NFS at once, about a
  second, and is reused for a minute; `?saved=1` reads only the shares
  added, `?fresh=1` scans again. The row's `folders` action lists an SMB
  share's folders, or a folder's, with `smbclient -c 'cd "<path>"; ls'`
  (a path with `;`, `"` or `..` is refused); an NFS export is not listed.
  A share added at a folder (`//nas.local/Music/Jazz`) is mounted there.
- **The Lyrion Server's music folders** (`lyrion_folders.py`, ADR-0115
  decisions 16-24): every 20 s while the server is on, and at once when a
  location changes, the core reads Lyrion's `mediadirs` and writes it back
  only if it differs. It adds the Music folder while
  `lyrion-server.music_folder` is on, the chosen USB folders while
  `lyrion-server.usb` is on, and the mounted shares; it takes out only the
  folders it manages, leaving any the user added on Lyrion's own page.
  Lyrion answers a folder taken out by clearing its library and scanning
  everything, so a saved share stays in the list while unmounted, and a USB
  folder for 7 days after its drive was last seen
  (`/var/lib/gexis/lyrion-usb-seen.json`).
- **Lyrion's stage after its download** (`lyrion_stage.py`, ADR-0115
  decision 28): the Lyrion loop reads `serverstatus` (every 5 s while not
  ready, every 20 s after) and works out Starting, Adding its add-ons
  (until `lyrion-addons.done`), About to read your music, Reading your music
  (`rescan`, with Lyrion's own `progressname` and its count) or Ready (`info
  total songs`), or Ready, no music yet with nowhere chosen to read from.
  **Ready, no music found** where folders are chosen and hold nothing
  Lyrion reads, since its read of an empty folder leaves no mark: at once
  for the Music folder alone and empty (it counts as somewhere to read only
  while it holds a file, its `Playlists` folder and hidden files aside);
  for a share or USB folder, once a read is seen to start and end with no
  song, or none has started for 3 minutes (`lyrion_stage.Reads`, per core).
  It goes out as `components.lyrion.after` while the package is installed;
  in Settings as the Lyrion Server heading's indicator and the read-only
  `lyrion-server.library` row (`progress`, or `busy` with no count).
- **The Music share's floor** (`music_floor.py`, ADR-0115 decision 27):
  every minute the core reads the Music folder's free space; below 4 GB
  it writes `read only = yes` to `/run/gexis/music-share.conf`, which
  `gexis-music.conf` includes last in the share, and runs `smbcontrol smbd
  reload-config`; above 4.5 GB it empties the file. A missing or empty
  file is an open share. The share writes as `squeezeboxserver`, which
  cannot use the filesystem's root-only reserve; this keeps the room the
  player's own non-root services need.
- **The USB folders** (`lyrion_usb.py`, the `lyrion-server.usb_folders`
  list row): one entry per folder, `{drive, folder, label}`, the drive being
  its filesystem UUID - where the udev rule mounts it, read-only, at
  `/media/gexis-usb/<UUID>` - and the label read from `/dev/disk/by-label`.
  The row's `browse` action lists a plugged-in drive's folders (never
  leaving the drive, skipping hidden and system folders); `add` refuses a
  folder an existing choice already holds and replaces the choices inside a
  wider one. A drive plugged in for the first time is not added. Settings
  migration 12 gives a player already running the server both switches on
  and every drive seen in the last 7 days whole, so an update changes
  nothing in Lyrion's list.

```mermaid
sequenceDiagram
  participant P as Plugin process
  participant S as PluginServer
  participant M as __main__ callbacks
  participant A as Supervisor
  participant ST as StateStore
  P->>S: connect /run/gexis/plugins.sock
  P->>S: {"t":"hello","contract":1,"id":…,"kind":"renderer","capabilities":…}
  S->>S: check contract, manifest exists, the connecting unit runs it,<br/>not already connected, kind and unit match the manifest
  alt any check fails
    S-->>P: {"t":"refused","reason":…} and close
  else renderer
    S->>M: on_connect(session)
    M->>M: PluginAdapter(session) (may raise and refuse)
    M->>A: register(adapter)
    M->>ST: add_renderer, set_available(true)
    S-->>P: {"t":"welcome","contract":1,"app_level":true,"start_held":true,"settings":{…}}
    S->>P: {"t":"output","id":1,"fixed":…}
  end
  P->>S: {"t":"metadata",…} / {"t":"acquire"}
  S->>M: on_event
  M->>ST: set_metadata
  M->>A: acquire(id)
  A->>S: {"t":"release","id":7} (when another source takes over)
  P-->>S: {"t":"ok","id":7,"result":true}
  Note over P,ST: on disconnect: supervisor.forget, state_store.drop_renderer,<br/>the plugin's row reports are cleared
```

A `service` plugin gets the same handshake and `welcome` with its settings but
no adapter and no arbitration; it may still send `row` reports. `welcome`
also carries `app_level` (ADR-0193) and `start_held` (ADR-0194). Events a
plugin may send (`EVENTS`): `acquire`, `release`, `available`, `metadata`,
`queue`, `volume`, `row`, `announce` (ADR-0142, `announce.py`), `artwork`
(ADR-0167), `software` (ADR-0174) and `library` (ADR-0184); any other is
logged and ignored, with nothing sent back. Commands the core sends, each
answered once with `ok` or `error` within 10 s: `release`, `signal_stop`,
`device_freed`, `restart_after_release`, `activate`, `transport`,
`set_volume`, `setting`, and `output` (whether the output is Fixed, at
connection and at each change; ADR-0137).

## Where state lives on disk

| Path | Contents |
|---|---|
| `/etc/gexis/core.toml` | Deployment config |
| `/etc/gexis/settings-seed.json` | Flash-time settings seed |
| `/var/lib/gexis-core/settings.db` | User settings (SQLite) |
| `/var/lib/gexis-core/enrichment.db` | Enrichment cache and notes (SQLite) |
| `/var/lib/gexis-core/waveforms.db` | The songs' waveforms (SQLite, at most 50,000; ADR-0201) |
| `/var/cache/gexis-core/fanart/` | The visualiser's artist photos |
| `/var/cache/gexis-core/radio/`, `/var/cache/gexis-core/radio-logos/` | Internet radio's directory lists (a day) and station logos (30 days) |
| `/var/local/www/currentsong.txt` | moOde-compatible metadata file |
| `/run/gexis/` | Runtime files: plugin socket, plugin env files, the meters' attenuation, gain and follow, visualiser selection and shown flag |
| `/dev/shm/evometer.gexis.*`, `/dev/shm/evotap.demand` | The visualiser's tap: evotap's rings, written inside the renderer, and what the skin on show asks it to measure (ADR-0195) |
| `/usr/share/gexis/plugins/` | Shipped plugin manifests |
| `/var/lib/gexis/plugins/` | Uploaded plugins, those from the catalogue included |
| `/var/lib/gexis/plugin-upload/` | The upload under way, while it is checked and installed (ADR-0199 C3) |
| `/var/lib/gexis/catalogue/` | The plugin catalogue's last good read, its signature and serial |

## Display standby (ADR-0135)

`standby.py`. `Standby` holds whether the screen is off and why (`asked`,
`schedule`); `sleep()` publishes `panel.standby` first - the panel draws a
black cover, which also takes the waking tap, and pauses every animation
under it (`html.standby-up`, ADR-0196) - then turns the output off with
`wlr-randr` in the kiosk's labwc session (`runuser -u pi`, the connector and
turn from `/etc/gexis/screen.env`; with no connector there, the port a screen
is connected to); `wake()` turns it back on with the turn
re-applied, then publishes. A touch (`POST /touch`, the panel's only), music
starting (`follow_playback` in `__main__.py`), a Bluetooth pairing request
that asks for confirmation, and `POST /panel/standby/off` wake it. They wake
on `may_be_dark`: in standby, or the output not switched on since the core
started - the output's state lives in the kiosk's session, which outlives a
core restart, so after a restart during standby the first touch brings the
picture back;
the visualiser does not come up while it is off (`PeppyController(blocked=)`).
`Schedule.tick()`, every 15 s: inside a standby time (`in_standby_time`; an
interval belongs to the days it starts on) the screen goes off once nothing
plays and `last_use` is older than `standby_wake` minutes; outside them, a
screen the schedule put off wakes. *Keep this screen?* on the screen counts
as use, as music does (`Schedule(blocked=)`, Finding 125 #17), and drawing
it wakes a dark screen, so the countdown never runs under the black cover. Measured on the 10.1": touch still reaches
the page with the output off; the screen shows its own "No signal" for about
10 s some 30 s in.

## A Home Assistant dashboard (ADR-0156)

`dashboard.py`. `Dashboard` holds whether it is up and who asked (`asked`
or `schedule`), published as `panel.dashboard = {shown, by}`; a person's
`show` over the schedule's makes it theirs. `DashboardSchedule.tick()`, every
15 s, publishes `panel.dashboard_time` - inside one of `dashboard_times`, with
`dashboard_schedule` on, an address set and the player not headless (the
standby times' `in_standby_time`) - and takes down a dashboard the schedule
put up when its time ends. `POST /panel/dashboard/{show,hide}` (`?by=schedule`
from the panel) and `GET /panel/dashboard`, which runs the idle page's probe
(`idle_page.probe`) on `dashboard_url` and adds `message`, the sentence for
`reason` (`dashboard.explain`). A visualiser show - a person's or the
timer's - takes it down first (`PeppyController(before_show=...)`, ADR-0156
as amended 2026-10-22), and the dashboard's own `show` takes the visualiser
down. Another source taking the device takes it down too
(`Dashboard.source_changed`, from `on_active_change`; amended 2026-12-29); it
remembers the last source, so the same one coming back after a stop does not.
The panel draws it
(`DashboardScreen.svelte`, an `<iframe>` at z-index 11, under the volume
drawer, sandboxed without `allow-popups`: a link that would open a new window
does nothing, ADR-0178 decision 3); at the idle timeout inside a dashboard time it asks for the
dashboard instead of the idle screen, and when the schedule takes it down the
idle screen follows at once. Home Assistant's side - framing and trusted
networks - is the user's (decision 8, Finding 132).

**The phone's trackpad and keyboard over the dashboard are real input**
(ADR-0157). A page from another site is closed to the panel's page, so the
trackpad's made-up events and inserted text cannot reach it; the remote's
D-pad (ADR-0164) sends keys, which reach Home Assistant's page as a
keyboard's do. Over an
`<iframe>` marked `data-real-input` the panel (`lib/PanelPointer.svelte`,
`isRealInputFrame` in `lib/touchpad.js`) sends the phone's tap, text and keys
to `POST /panel/input` instead - `{kind: "tap", x, y}` as fractions of the
screen, `{kind: "text", text}` (1-500 characters), `{kind: "key", key}`
(Backspace, Enter, Tab); 400 for anything else, 503 when the core has no
panel input.
`panel_input.py` (`PanelInput`) makes them through `/dev/uinput` in the
panel's session, as a finger and a USB keyboard would: a tap as a touch on a
virtual touchscreen (`gexis-phone-touch`, held 50 ms), text as key presses
on a virtual keyboard (`gexis-phone-keys`, 12 ms apart), each character found
as a key with its Shift or AltGr on the compositor's own layout (libxkbcommon
through ctypes, with labwc's `XKB_DEFAULT_*`; none set on the image, so US). A
character the layout lacks is left out and the answer says so (`done: false`); the phone then
shows a note (`untyped`). The devices are made at the first use and given a
second to settle.

## A page from Home Assistant (ADR-0176)

`ha_page.py`. `Page` holds whether a page is up, its `id`, its address,
`until` and why the last one went, published as `panel.page = {shown, id,
until, seq, closed: {id, by, at}}` - never the address, since `/state` is
open to the network; `seq` goes up when the panel has a page to load. `POST
/panel/page/show` (`{url, id = "page", seconds = 600}`, 10 to 3600) is
refused while `ha_pages` is off (403), on a headless player or during a room
measurement (409), checked again after the probe; the address goes through
the idle page's probe first, and a page that cannot be framed is refused
with `ha_page.explain`'s sentence (422). A show while one is up replaces it (`closed.by: replaced`);
the same id again restarts its limit. `POST /panel/page/hide` (`{id}`
optional; `?by=touch` or `?by=key` from the panel only) and `GET
/panel/page`, which adds `url` for the panel only and `pages`, the switch.
`/player/status` carries `pages`; `panel.pages` follows the switch, whose
write takes a page down (`off`).

Before the first page `__main__` wakes a screen in standby and minimises
the visualiser (`peppy_screen.hide_async`), and as the last one goes it puts
both back as they were - standby with its old reason - before the panel is
told, so the visualiser is raised over the page rather than after it. A
person's request is done the same way, in the page's place, and puts
nothing back (`hide(back=False, then=...)`, P5): the visualiser's show, the
dashboard's (asked), `/panel/idle`, `/panel/go`, `/panel/standby/on` and a
room measurement's start. A touch, a key, the
limit, the heat, the API's hide and the switch put back. While
one is up the visualiser's timer and the standby schedule wait
(`blocked`). Any `/panel/key` press takes it down and is not pressed. A
watch every 5 s reads `/sys/class/thermal/thermal_zone0/temp` and `vcgencmd
get_throttled` (bits 0x2, 0x4, 0x8) and takes it down at 80 °C or
throttling (`heat`); the limit's own task ends it (`limit`).

The panel draws it (`PageScreen.svelte`, z-index 30, over the idle screen
and the dashboard, under setup, pairing and *Keep this screen?*): an
`<iframe>` sandboxed as the idle page's, its address from `GET /panel/page`,
under a layer that takes any touch and calls `hide?by=touch`; a keyboard's
key calls `hide?by=key`, and `data-dpad-cover` keeps the D-pad's ring off.
The idle countdown and the takeover wait while it is up, and what it covers
stops animating (`html.page-up`) - except while a screen that moves is drawn
over it (the update, a factory reset, settling, setup, a pairing request),
since the rule pauses everything but the page.

**A page kept loaded** (the amendment, K1-K8). `POST /panel/page/preload`
(`{url}`; `{url: null}` or `""` clears it, allowed with the switch off) is
checked as a show is and saved in `/var/lib/gexis-core/page-preload.json`
(0600, root's alone; a factory reset removes it), outside the settings,
`/state` and backups; `Page` reads it at start.
`panel.page.preloaded` is true while an address is set, `ha_pages` is on
and the player is not headless; the switch's write calls `Page.refresh`.
`GET /panel/page` adds `preload: {url, n}` for the panel only, `n` one more
each time the address is given (the same one again reloads it), and a show
of that address skips the probe. The panel mounts `PageScreen` while
`preloaded`, with the kept page in a frame of its own under `visibility:
hidden` and the layer itself hidden and untouchable; a show of the kept
address reveals that frame, any other loads a second frame over it, and
every close hides it again (Finding 143: hidden it draws nothing and is not
reloaded when shown, but still reads itself as visible).

## Other players on the network (ADR-0136)

Each player announces `_gexis._tcp` on port 8090
(`/etc/avahi/services/gexis-player.service`, from `gexis-system`, beside the
share's). `players.py`: `Players.watch()` (started with the core) runs
`avahi-browse -rpt _gexis._tcp` every 30 s, keeps one resolved IPv4 entry per
host (`parse_browse`, this player left out by hostname) and asks each `GET
/player/status` (2 s); an answer that is not an object, or not in the shape
the group reads (`group.well_formed`), is left out (ADR-0199 B7), as is a
member's `/state` that is not an object; `/players` answers from that, in about 10 ms where a
search on request took 1.1 s (measured on sofapi, 2026-10-11). The phone
remembers the last list (`localStorage`), so the button shows at once.
`/players?fresh=1`, sent when a list opens (the phone's menu, the panel's
drawer, the bar's tray, the switcher): if what was found is older than
`ASK_AGAIN_S` (5 s), the players already found are asked their status again,
without a search (`Players.ask_again`), so a group made or undone elsewhere
shows (George, 2026-11-14). And when this player's group changes (what `/player/status`
says of it), multiroom tells every player found (`POST /players/changed`,
`Players.tell_others`): a player told asks the others again 0.3 s later
(`Players.heard`; several told together are one look) and moves the
state's `players_revision`, on which an open list reads `/players` again
(`onPlayersChanged`). A player older than this answers 404 and waits for
its next look. **A player found that does not answer** is asked for through the others (ADR-0136 item 5; George, 2026-11-14, after bedroompi
and guestpi could not reach each other on the home network): when a look
leaves one found unanswered, each player that answered is asked for its
own `/players` (`Players._through`), and a player one of them reached
itself is listed with `via`, that player's name - one hop, never one it
had through a third, never this player (`_is_me`: its token, or its
board's id or name, as another's list can be older than this core's start), and only with an http(s) `url`, since the phone draws it as a link (ADR-0199 E5). It gets no address, so the group neither follows,
joins nor tells it (`status_of` and `on_refresh` leave it out), and the
screens give it no Join (`joinable`, `canEnter`) and end its status
*Can't group from here* (`CANT_GROUP`). The lists are in alphabetical order, the group
volume's members too, a group's players together where its first player falls (`inOrder` and its helpers in
`lib/group.svelte.js`). `/player/status` is `{name, host, instance, id, screen, transport, renderer}` - the
renderer named as the source list names it; `instance` a token made at each
core start, by which a player found under a name avahi changed after a
conflict (`guestpi-2.local`, 2026-10-12) still leaves itself out; `id` the
player's lasting id for Home Assistant (ADR-0160 D5: `players.stable_id`, the
first 16 hex digits of SHA-256 over `gexis:` and
`/proc/device-tree/serial-number`, null off a Pi); `screen` false when
headless; `/players` is `{self, others}`, each other
with the `url` of its page by name. `PlayerSwitcher.svelte` draws it on the
phone only.

## A group of players (ADR-0166)

`group.py` keeps the group; `multiroom.py` puts it in force here;
`snapcast.py` runs Snapcast (the audio is in
[audio-path.md](audio-path.md#multiroom-a-group-of-players)).

- **One record, kept by every member** (`group.Record`): the group's id, a
  revision, the leader's id, the members (lasting id, name, mDNS name,
  port), and when and by whom it last changed. It is kept in
  `/var/lib/gexis/group.json` (and the chain it was put in, in
  `group-chain.json`), so a restart comes up grouped. A change - join,
  remove, leave, undo, a source starting on a member (`lead`) - is kept under
  the lock, sent at once to every member old and new (`POST /group/record`),
  and put in force here after, one change at a time in order (`_worker`): a
  member is never kept waiting on this player's own chain rewrite. Of two
  records for one group the later change wins (`accepts`: revision, then
  time, then author). A player joined from another group leaves it first. A
  member that was off is sent the record when the next search for players
  finds it (`reconcile`, every 30 s), and so is a player taken out that
  missed it, whatever group the player that tells it is in by then. The
  groups a player left or ended are remembered (`group-left.json`, the
  change that took it out): an older revision of one, from a member that
  missed the change, is refused, and that member is sent the change; a
  reflashed player remembers none and is given its group again (B10).
- **What a change does here** (`Multiroom._apply`): into a group, the
  group's loopback is made, `output.conf` rewritten for the group (the
  renderers restarted - waited for only if one plays or holds the device,
  since a renderer keeps the ALSA configuration it read first), the server started and
  the client pointed at the leader; a joined player's own source stops first
  (C1). The leader moving: the old one's source stops, every client moves;
  a leader joined to another group hands the lead to the first player left
  (a group of two ends).
  Out of a group: the client and server stop and the chain is the player's
  own again - except on a leader whose source still plays or holds the
  device, paused included, which plays on through its own server until
  nothing holds it (*the music stays on the leader*): going alone rewrites
  the chain and would restart whoever holds it - a paused source, or one
  taking over meanwhile. Lyrion on the leader's own chain (one Lyrion
  server) is not restarted by it, so that leader goes alone at once.
  **Spotify on the leader** (ADR-0183, `rechain.keep_spotify_playing`) is
  paused through its API, which closes its device; the others stop, the
  chain is written, they restart, and Spotify resumes, reading the new
  chain as it reopens - go-librespot's unit never stops, so the phone keeps
  the player. Where that cannot be (its state unread, the pause refused,
  the device not let go in 2 s) the rewrite is as before.
  That chain is not a group: a room measurement is refused only in one
  (`Multiroom.grouped`), and once it has stopped the source it takes the
  player's own chain at once (`alone_now`).
- **A source playing on a member leads** (D4, amended 2026-10-28): the
  supervisor's `on_active_change` reaches `Multiroom.on_local_active`, which
  notes the source; `_lead_if_playing`, run on every state change, claims
  the lead once that source's transport is *playing* (a source that only
  came up active, as Lyrion does at a core's start, never leads). A
  member's own source still active after another leads is stopped
  (`_settle`), unless it is Lyrion in the group's own sync - and that too
  once the leader plays another source and Lyrion here plays nothing: the
  leader's release paused the sync and switched only its own player off
  (ADR-0198 F13).
- **The members' states, live** (`group.Peers`): one WebSocket to each other
  member's `/state`. From them: each member's level, mute and Fixed for the
  group volume, who is reachable (C2: the leader gone, the group is
  *silent*), who is still catching up (the leader's server knows whose
  client has connected), and on a member the leader's playback, mirrored
  into this player's state while nothing of its own plays
  (`StateStore.set_mirror`): `active`, `metadata` (the leader's pictures by
  its address), `capabilities`, `controls` and `queue` are the leader's, and
  a transport command goes to the leader.
- **The group volume** (D6): the *All* slider sends a target and the
  members' levels as the drag began; every reachable Variable member moves
  the same share of its own way - up, of its way to 100; down, of its way
  to 0 - so their mean is the target (`group.step_levels`), and a muted one
  is unmuted. A level reported by the leader's source from its own app
  (Spotify's slider), not by our own send, moves the others the same share
  of theirs (`group.follow_level`, `on_source_volume`); Lyrion's apps set each player's own.
- **Lyrion's syncs are groups** (decision 10): the LMS adapter reports its
  player's `sync_master` and `sync_slaves` from the status push; a sync seen
  that was not ours (6 s after our own commands are ours) groups the Gexis
  players synced (Lyrion's master acts), and a player unsynced there leaves,
  unless the leader's view says its chain is `all` (C3): then the unsync
  was the leader's, made before this player's own round moved it, and the
  player takes that chain (ADR-0198 F14; the leader publishes its view
  before it unsyncs). The other way, a sync with the leader's player while
  this player is on `all` and the leader's view says `but-lyrion` takes
  that chain too (ADR-0199 B10; the leader publishes before it syncs).
- **The chain** (`_chain_for`): `but-lyrion` where every member reports
  one Lyrion server, else `all`. A member not heard this round, or whose
  Lyrion player is not found yet (Squeezelite not yet connected after a
  start, for up to a minute), keeps the chain as it is: unknown, not absent
  (ADR-0198 F16) - on a member, the leader's chain where its view says one
  (ADR-0199 B10).
- `/state` carries the group as `group` (`group.view`); `/player/status` adds
  `multiroom` (the group API's version: a player without it cannot be
  joined), `port`, `group` (id, revision, leader, members' names), `lyrion`
  (its server's id and its player's, both null while its player is not
  found yet; null with Lyrion off) and its `volume` and `fixed`. The
  leader's `group` view also carries the stream's `rate` and its `chain`.

