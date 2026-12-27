# The UI

The panel's screens and the phone's page are one Svelte 5 application under
`ui/`. `gexis-core` serves it and keeps its state current, and it sends
commands back to the core. This document covers how the app is built and
served, how it chooses what to draw, and how the phone drives the panel.

Related records: ADR-0023 (Svelte), ADR-0028 (the core serves the UI;
commands over REST), ADR-0032 (one page, two surfaces), ADR-0164 (the
phone's remote, after ADR-0101's mini player), ADR-0109 (screen families),
ADR-0121 (the touchpad relay and the panel's pointer).

---

## 1. Build and delivery

| Piece | Where | Notes |
|---|---|---|
| Source | `ui/src/` | Svelte 5 (runes), Vite 8, target `es2022` |
| Entry | `ui/src/main.js` | Imports the bundled fonts and `styles/tokens.css`, then mounts `App.svelte` on `#app` |
| Build | `npm run build` (`make ui`) | `vite build`, then `scripts/licenses.mjs` writes the licences of bundled code |
| Output | `ui/dist/` | `index.html` plus hashed files under `assets/` |
| Package | `packaging/ui/build.sh` | Packs `ui/dist` into `gexis-ui` at `/opt/gexis-ui` (ADR-0107) |
| Served by | `core/src/gexis_core/wsserver.py` | `/`, `/assets/*`, and the few named app files a phone reads to install Settings as an app (ADR-0102) |

Node never runs on the device. The image ships only the static output
(ADR-0023). The fonts are bundled because the panel may have no internet.

Vite writes everything into `assets/` so the daemon needs only two static
routes. The UI routes are registered **after** the API routes. aiohttp
matches routes in the order they were registered, so a static path can never
shadow `/state` or a command.

`npm run dev` serves the UI from Vite and proxies to a running core
(`GEXIS_CORE`, default `http://gexis.local:8090`). See the disagreements at
the end: the proxy list is incomplete.

---

## 2. Talking to the core

```mermaid
flowchart LR
  subgraph Browser["Browser (panel kiosk or phone)"]
    S["lib/state.js<br/>stores: playback, active, metadata,<br/>volume, handoff, setup, update, panel…"]
    V[Screens and components]
    T["lib/touchpad.js"]
    L["lib/library.js · lib/menus.js<br/>lib/settings.js · lib/enrichment.js"]
  end
  subgraph Core["gexis-core (aiohttp, :8090)"]
    WS["/state WebSocket<br/>publish only"]
    REST["REST routes<br/>/transport, /volume, /renderer,<br/>/panel/*, /peppy/*, /settings…"]
    TP["/touchpad WebSocket<br/>relay"]
    READ["GET /library/*, /menus/*,<br/>/radio, /enrichment, /idle/*"]
  end
  WS -- "full state as JSON, on every change" --> S
  S --> V
  V -- "POST commands" --> REST
  L -- "GET reads" --> READ
  T <--> TP
```

- **State comes in one way.** `lib/state.js` is the only module that opens
  `/state`. Every frame is the whole `PlaybackState` as JSON
  (`state.to_json()` in the core). The module exposes derived stores
  (`active`, `metadata`, `volume`, `capabilities`, `available`, `queue`,
  `handoff`, `pairing`, `panel`, `setup`, `update`, `screenConfirm`,
  `screenNew`, `screenCheck`, `sources`, …). Components subscribe to these stores and
  never read the socket. Reconnects back off from 0.5 s to 5 s, because the
  kiosk has to outlive any number of core restarts. A page brought back to
  the front reconnects at once, and after more than 5 s away it opens a fresh
  socket even if the old one says open: a phone asleep misses the close.
- **Commands go over REST, never the socket** (ADR-0028). `post()` in
  `state.js` raises the server's own `error` text, which lets messages such
  as "LMS unreachable" reach the user. A command's result is not taken from
  its response: it comes back on `/state`. For example, a play/pause button
  shows what the renderer reports, not what was pressed (ADR-0037).
- **Reads go over GET.** Library data comes from `/library/...` (typed LMS
  queries the core runs, ADR-0038), from `/menus/...` (Lyrion's own menus,
  addressed by handles the core issued, ADR-0118) and from `/radio`. Cover
  URLs point straight at LMS (ADR-0020). Internet radio reads `/stations/...`
  through `lib/radio.js` on every surface (ADR-0180); a station's logo is
  the player's own address for it (`/stations/logo/<key>`), never the
  station's site.
- **Settings** are loaded from `/settings` (ADR-0035) and loaded again
  whenever `settings_revision` changes in the state. A change made on the
  phone therefore reaches the panel. The page that saved reloads **once**:
  the save's answer names the revision it made, and the broadcast of that
  revision is then not a second reload (2026-10-16).
- **A multi-choice sheet** (Wallpaper topics) draws a copy at the tap and
  writes it 300 ms after the last tap, or as the sheet closes, another
  opens or Settings is left; a set the core refuses puts the copy back
  (2026-10-16, as the standby times do). Each tap used to wait for its
  write and a full reload, 0.4-0.65 s on sofapi.
- **Add plugins** (ADR-0168, ADR-0169, ADR-0170): Settings reads
  `GET /plugins/store` (ours, each `added` or not) and `GET /plugins/catalogue`
  with every settings read - for the row on the Plugins page and its count of
  updates, and each plugin's *Update to …* - with `?refresh=1` when the page
  opens, and every second while one of its `jobs` runs or an install started
  here has not ended. That covers the restart an install makes: the reads
  fail until the core is back, and the install has ended once the core
  answers without the job and with the version installed. Its page is a
  `.picker` over Settings: chips by `area`, a tile per plugin that can be
  added - ours not added (`POST /plugins/{id}/add`, after its `notice` if it
  has one) and the catalogue's not installed (`POST /plugins/catalogue/install`
  with `grant`) - in two columns on the panel and three on a bar, and on a
  phone or computer *Upload a plugin* at its end. The notice (ADR-0168
  decision 6, with what the plugin `permissions` asks for listed) comes
  before a first install; an update and a Retry start at once, unless the
  version asks for more than was agreed (`asks`). An upload answered `409`
  lists what it asks for and is sent again with `?grant=`. On the Plugins
  page every plugin row carries its tag (`sourceOf`: ours, catalogue,
  uploaded) and, switched off, one *Remove* (`POST /plugins/{id}/remove`
  with `keep`, the dialog's *Keep its settings and sign-in*); an upload's
  only on a phone or computer. What an install ended with stays on the
  plugin's row until another group is opened, and a first install's
  "switched off" goes once its switch is on.
- **Settings' requests end** (George, 2026-10-12). One the player took but
  never answered used to leave a sheet spinning; Settings' requests now go
  through `ask()` in `lib/settings.js`, which aborts one
  (`AbortController`, the body's read included) after `REQUEST_TIMEOUT_MS`
  (20 s); `LONG_REQUEST_TIMEOUT_MS` (120 s) for what is slow on purpose - a
  Wi-Fi join, anything on the network shares (search, browse, add, forget),
  a Wi-Fi scan, making a backup, an address change (`CableSheet.svelte`), a
  plugin's removal, *Add plugins*' read of the catalogue (`?refresh=1`), a
  problem report's start, and a plugin upload (an
  `XMLHttpRequest`, for its progress), where the limit counts silence (no bytes going out, or no answer once all are sent) rather
  than the whole request; `RESTORE_TIMEOUT_MS` (15 min) for a restore, which
  answers only once every file is back. A timeout ends as the failure its
  caller already handles, with `UNREACHED`: *"The player did not answer.
  Check the connection and try again."*, which Settings' plain-words filter
  lets through.

---

## 3. One bundle, two surfaces

The same `index.html` is served to everyone. On mount, `App.svelte` asks
`GET /surface`. The core answers `panel` when the request comes from loopback
with this boot's token (the kiosk loads `http://127.0.0.1:8090/#panel=…`,
through a page of its own so that the token is not on Chromium's command line, and
`lib/panel-token.js`, loaded first, adds it to every request as
`X-Gexis-Panel`; ADR-0170) and `remote` for anything else.
If the request fails it is asked again, backing off to every 5 s, and nothing
is drawn meanwhile: a phone taken for a panel would draw at panel size and
report its taps as the panel's (code review, 2026-10-12). **The panel then
waits for the core's first state** on the socket before drawing (ADR-0149
decision 44): until then it does not know whether part 2 or setup is owed,
and drew its own screens for a moment before *Make it yours*.

```mermaid
flowchart TD
  A[App.svelte mounts] --> B{"GET /surface"}
  B -- remote --> C{setup page needed?}
  C -- yes --> D[FirstUsePage<br/>first-time setup on the phone]
  C -- no --> E[PhoneRemote: Remote and Settings<br/>+ NewScreen question if asked]
  B -- panel --> F[The panel: every screen,<br/>fixed logical layout]
```

- **Panel**: renders everything. The panel reports touches (`/touch`,
  throttled to one a second), its first painted frame (`/panel/painted`, which
  ends the boot animation, ADR-0043), and what it shows (`/panel/shown`),
  said again each time the `/state` socket opens after losing the core,
  which forgets it at a restart (`reopened`); a phone's ask is known by its
  number and time, as a restarted core numbers from 1 again (ADR-0199 E1).
  Only the panel reports touches, so that a tap on a phone does not count as
  attention and take the visualiser down (ADR-0036).
- **Remote (phone)**: the phone's remote, with internet radio's page
  (`screens/remote/radio/`, ADR-0180) and Settings - the only responsive
  screen (ADR-0032) - as its second and third pages (ADR-0164). During
  setup it shows
  `FirstUsePage` instead (ADR-0104, ADR-0149). The first-boot flow is covered in
  `setup-and-network.md`.

---

## 4. Screen families and sizes

The layout is designed at a fixed logical size and scaled to the screen.
Chromium's device scale factor does the scaling (ADR-0109).

| Family | Aspect (width/height) | Logical size | Scale factor |
|---|---|---|---|
| **Standard** | about 1.5–1.8 | 1280 wide; height is what the screen leaves (800 on the 1280x800 panel) | screen width ÷ 1280 |
| **Bar** | about 3–5 | 400 tall; width is what the screen leaves (1280 on 1280x400, 1850 on 1480x320) | screen height ÷ 400 |

How a screen gets its scale:

1. When a screen is chosen, the core writes `/etc/gexis/screen.env`
   (`core/src/gexis_core/screen_apply.py: env_for`): `GEXIS_SCREEN_FAMILY`,
   `GEXIS_SCREEN_SCALE`, `GEXIS_SCREEN_TRANSFORM` and the connector - the
   HDMI port the screen was seen on, kept in `/var/lib/gexis/screen.json`
   (HDMI-A-1 for a state older than that, or with nothing ever seen). The
   known screens come from `screens_data/display_presets.json` and
   `screens.py`.
2. `gexis-kiosk-start` rotates the output with `wlr-randr` (bar panels are
   portrait panels used sideways) and starts Chromium with
   `--force-device-scale-factor`.
3. In the page, `ui/src/lib/family.svelte.js` derives the family from the
   viewport alone: `width / height >= 2.4` is `bar`, anything else is
   `standard`. It recomputes on resize.

`App.svelte` then mounts the matching component for each role:

| Role | Standard | Bar |
|---|---|---|
| Now Playing | `screens/NowPlaying.svelte` | `screens/bar/BarNowPlaying.svelte` |
| Library | `screens/Library.svelte` | `screens/bar/BarLibrary.svelte` |
| Mini player inside the library | `screens/MiniStrip.svelte` (bottom strip) | `screens/bar/BarRail.svelte` (124 px rail on the right) |
| Volume / Home / visualiser controls | `screens/VolumeDrawer.svelte` plus Now Playing's buttons | `screens/bar/BarTray.svelte` (pull-down tray over every screen) |

Each bar component takes the same props as its Standard counterpart and keeps
the same data and actions. Only the drawing differs. A bar drops some content
by design: the biography, Popular, similar artists, tags, and the Artist and
Release tabs (ADR-0109 decision 7). Lists run sideways on a bar
(`bar/sideways.svelte.js`). `bar/JumpStrip.svelte` is the letter-pair jump
strip; Artists and Lyrion's lettered lists share it.

A volume drawer or bar tray that opened by itself, for a change made
elsewhere, takes no touch on its level or mute for 400 ms
(`VOLUME_ARM_MS` in `App.svelte`), nor, grouped, on the group's sliders and
buttons, nor on the equaliser's, room correction's and loudness's quick
changes (`armsAt`), so a tap meant for what was under it changes nothing; one opened
from the panel is unaffected.

The group's sliders (`group/panelSlider.js`: the panel's drawer and the
bar's member cards) wait for 8 px of movement, as the tray's own slider does:
mostly sideways is the slider, from where the finger landed; mostly up or
down is not, and on the panel the list or the drawer scrolls; a tap sets the
level as it lifts. The phone's volume bars take the same rule (ADR-0198 F7):
the remote's bar (`VolumeRow.svelte`) and the group volume sheet's
(`GroupSheet.svelte`). The remote's bar and a member's are `touch-action:
pan-y`, so a swipe that starts on one scrolls the Remote page or the members'
list; on the sheet's *All* bar a swipe down pulls the sheet, whose pull now
sees the pointerdown the bars used to stop.

### The equaliser (ADR-0162)

`screens/eq/`, from `design/source/20` (look 3a, Ridge): `Equaliser.svelte`
is the editor on all three surfaces (`surface`: `panel`, `bar`, `phone`);
`EqGraph` the upright bands of the panel and bars, `EqCurve` and `EqRows`
the phone's picture and sideways sliders, `EqQuick` the quick change in the
volume drawer, the bar's tray (its second band, under an EQ button); the phone's is the
remote's EQ sheet (`screens/remote/EqSheet.svelte`). `EqParametric` is a
parametric setting's graph and steppers; a point held moves once the finger
has travelled 8 px, then by its travel, not to it (`screens/eq/pointDrag.js`,
ADR-0199 A6). `LoudnessQuick` is
loudness's slider (ADR-0197 G9, G10, G12): position 0 is Off, then 1 to 20 dB
in 0.5 dB steps. Under room correction's in the volume drawer, after the Edit
of the bar's equaliser band (the tray's own row has no room left for the
volume); on the phone a chip after room correction's in the volume row,
which opens `screens/remote/LoudnessSheet.svelte` (the EQ sheet's frame;
a drag on the slider is never the sheet's). Written when let go, with
`loudness` and `loudness_strength` in one `PUT /equaliser`, built on the
value being applied - what was sent and not yet heard back, else the
core's (`screens/eq/loudness.js`, ADR-0199 A5); hidden while
the state's `fixed` is set. All draw from `/state`'s `equaliser`
(`lib/equaliser.svelte.js`): the line through the knobs is a monotone cubic
(`ridge`), a dragged band sends the whole bands with one request in flight
and the latest after it (`BandSender`), and choosing a setting glides the
drawn levels to it (`Glide`, 380 ms each, 32 ms apart) while the setting is
chosen at once. Settings' *Equaliser* row (`kind: equaliser`) opens the
editor inside Settings; the quick change's Edit opens it as a screen of its
own (`App.svelte`'s `openEqualiser`).

---

## 5. The panel's layer stack

Exactly one screen is drawn at a time, over one shared backdrop
(`PanelBackground.svelte`: the design's weave plus the blurred artwork; with
no artwork, one of the player's own Calm wallpapers, blurred the same way, so
the library with nothing playing is not plain grey).
Screens are transparent, and changing screen has no animation. The overlays
sit above the screen in a fixed z-order:

```mermaid
flowchart BT
  BG["PanelBackground<br/>(one backdrop, never rebuilt per screen)"]
  SL["screen-layer (one of):<br/>Settings · the equaliser · WaitingHome · NowPlaying/BarNowPlaying<br/>· Library/BarLibrary (kept mounted, ADR-0122)"]
  VD["VolumeDrawer or BarTray"]
  ID["IdleScreen"]
  HO["HandoffScreen"]
  SU["SetupScreen"]
  PA["PairingFrame (ADR-0045)"]
  NS["NewScreen (ADR-0109)"]
  TP["TestPattern (ADR-0126)"]
  KS["KeepScreen (ADR-0109)"]
  UP["UpdateScreen (ADR-0110: locks the panel)"]
  PP["PanelPointer (ADR-0121)"]
  BG --> SL --> VD --> ID --> HO --> SU --> PA --> NS --> TP --> KS --> UP --> PP
```

Component tree, as `App.svelte` mounts it:

```mermaid
flowchart TD
  App[App.svelte]
  App -->|remote| Rem["PhoneRemote<br/>(or FirstUsePage)"]
  App -->|panel| Pan[".panel"]
  Pan --> PB[PanelBackground]
  Pan --> St[Settings embedded]
  Pan --> EQ["screens/eq/Equaliser<br/>(from the quick change's Edit, ADR-0162)"]
  Pan --> WH["WaitingHome<br/>(LMS off, nothing playing)"]
  Pan --> NP["NowPlaying / BarNowPlaying"]
  NP --> QR["QueueRail (LMS only)"]
  Pan --> Lib["Library / BarLibrary"]
  Lib --> LL["LyrionLevel<br/>(one level of Lyrion's menus)"]
  Lib --> LS[LyrionSearch]
  Lib --> MS["MiniStrip / BarRail<br/>(while a renderer is active)"]
  Lib --> WS["WaitingServices<br/>(at Home, nothing active)"]
  Pan --> VD["VolumeDrawer / BarTray"]
  Pan --> IS[IdleScreen]
  Pan --> HS[HandoffScreen]
  Pan --> Ov["SetupScreen · PairingFrame ·<br/>NewScreen · TestPattern · KeepScreen · UpdateScreen"]
  Pan --> PP[PanelPointer]
```

### Room correction (ADR-0175)

`screens/room/`, from `design/source/29`: `RoomCorrection.svelte` is
Settings → Audio → Room correction on the panel, the bars and the phone (on
the panel and bars *Measure again* opens a sheet with a QR code to the phone
page at `#room`, which opens it there); `RoomFlow.svelte` is the phone's
measurement, from *Before* to *Keep it*, showing the run the core holds
(`room.run` on `/state`), so a page opened mid-run picks it up (*Before*
asks whether the speakers changed when an alignment read them, and the
work after the sweeps lists its parts, ADR-0192); `RoomRun.svelte`
covers the panel and the bars while it runs, display only;
`RoomChart.svelte` and `RoomSeat.svelte` are the chart (its two panes side by
side on the panel and the bars, one under the other at full width on the
phone, ADR-0185 D4; the shading between before and the core's `corrected`,
the after a line of its own; *Left* and *Right* tabs only, each speaker
alone in the bass too, with a line in the legend saying the bass is cut for
both, ADR-0186 D4-D5) and the seat drawing (ADR-0187 D10: from above and
from the side, the move across the floor then the height played in turn by
SVG animation on the *move* screens, still elsewhere and with reduced
motion);
`RoomQuick.svelte` is the *Room* control in the volume drawer, the bar's tray
and the phone's volume row. The phone's page is three steps on one rail
(ADR-0189 D1, George's B): *Playing now* (pills for what is heard, *Hear it
without*), then 1 *Speakers* (ADR-0188: its own switch, the alignment's rows,
*Check the speakers*, which opens the flow's *Before* for the check alone,
`want`), 2 *Room* (the switch, the reach, the corrections, amber with
*Measure again* when `stale`) and 3 *Checked* (the chart, and `RoomLeft`'s
ringing and dips cards, shared with the flow's screens); it shows never
measured too (C1), the flow's back returning to it. Under the steps,
*Earlier* (D2, H2): `history` less the entry playing, a measurement opening
in place with its chart (`roomEntry`) and a dialog before going back
(`restoreRoom`, asking which alignment when `differs`). The flow takes the check alone
through three steps to *Keep*, the dips card on the correction (ADR-0187 D8)
and the ringing card on the result (D7, the four bands that rang most,
`ringBands`). The panel's header and the bar's side column carry the two
switches, named, the alignment's delay and cut under its name on the panel
(`speakersShort`); the stale note goes in the last measurement's card, and
the button to the phone says *Measure or check* (ADR-0188 C6, P1-P3). That
card's corrections scroll when they outgrow it, faded at its foot while
more lies below (George, 2026-11-26). The summary comes from `/state`'s `room`
(`lib/room.svelte.js`), the curves from `GET /room-correction`, read again
whenever the summary moves. The design's colours are `--rc-*` in
`styles/tokens.css`, recoloured for each theme by `scripts/themes.mjs`.

### The D-pad (ADR-0161)

`lib/dpad.js`, started by `App.svelte` on the panel only, answers a
keyboard's arrows, Enter and Escape - from the core's virtual keyboard (Home
Assistant's remote, `POST /panel/key`) or a USB keyboard; made-up events are
ignored. It moves a ring (`.dpad-ring`, styled in `styles/tokens.css` from
the design's tokens) to the nearest control in the pressed direction within
the topmost layer, scrolling lists to keep it in view; Left and Right go
first to a control level with the focused one. A control 1 px or less across
is never a stop. The ring goes inside a control on rows and wherever a
neighbour is under 12 px or the ring would leave the screen, outside
otherwise - and outside after all when inside it would lie over the control's
own text and outside over none. A control taller than the list it scrolls in (an opened
biography): Up and Down scroll through it before they leave it, and the ring
goes round the part in view. Screens take part by attributes and two events,
so a new screen needs nothing in the module:

| | |
|---|---|
| `role="dialog"`, `data-dpad-layer` | an overlay the focus is kept inside while it is open |
| `data-dpad-main` | the control a screen or layer starts on |
| `data-dpad-start` | the area whose first item a screen starts on |
| `data-dpad-back` | what Back presses (a screen's Back, Minimise, Cancel) |
| `dpadback` event | a layer closing itself on Back (`preventDefault()` when done) |
| `dpadstep` event | Left or Right on a custom slider (`detail.step`: +1 or -1); Up or Down on one with `aria-orientation="vertical"` (the equaliser's bands), whose Left and Right go to its neighbours |
| `data-step` | a custom slider's step in its own units (`aria-valuemin` to `aria-valuemax`): a scroll along it sends one `dpadstep` per step's length (`lib/scrollSlide.js`) |
| `data-dpad-box` | inside a control: the parts the ring goes round |
| `data-dpad-knob` | a horizontal slider's knob: the ring takes in its whole travel, the same width at every value |
| `data-dpad-ring="inset"` / `"outside"` | the ring's form, where the rule would choose the other |
| `data-dpad-ring="none"`, `data-dpad-focus` | no ring on this control (the A-Z rail's letters); the control the ring is on carries `data-dpad-focus` while it shows, for a look of its own |
| `data-dpad-aside` | reached only with Left or Right; Up and Down pass it by (the queue row's Remove, behind the row's end) |
| `data-dpad-skip`, `data-dpad-off` | not a stop; a screen the D-pad leaves alone (setup, updates) |
| `data-dpad-cover` | a screen over everything (the idle screen, a takeover's): no ring while it is up, and a press only takes it down |

A touch hides the ring, and so does the panel's pointer (ADR-0121): its moves
and taps are made up in the page, so `PanelPointer.svelte` says so with a
`panelpointer` event. The phone remote's D-pad drives the ring itself
(section 7): its presses are keys, and `dpadring` tells the phone when OK
would land in a text field. The ring leaves a layer the moment it closes (a
`MutationObserver` on the page, besides a check four times a second) and
lands on the control beneath 150 ms later.

---

## 6. Which screen shows: navigation

`App.svelte` is the router. There is no URL routing; the screen follows from a
few values:

- `$active`: the renderer holding the device, or `null` (ADR-0027 makes "no
  renderer" a routine state).
- `lms_enabled`: the *setting*, not LMS's reachability. With LMS off the panel
  has no library and is two screens (ADR-0079); three with internet radio on
  (ADR-0180).
- `radioOpen`: with LMS off or its navigation off (`lmsOff`) and internet
  radio on, the Radio screen as a screen of its own, opened by the waiting
  screen's Radio button and by Now Playing's Minimise, closed by its Back or
  a renderer arriving.
- `libraryRequested`: set by Home or Minimise, cleared by the mini strip.
- `settingsOpen`, `idle`.

Home *is* the library's root (ADR-0033): it is the screen shown when nothing
is connected. When a renderer arrives, Now Playing shows.

```mermaid
stateDiagram-v2
  [*] --> Home
  state "Home = Library root" as Home
  state "Library (any depth)" as Lib
  state "Now Playing" as NP
  state "Settings" as Set
  state "Idle screen" as Idle
  state "Waiting home (LMS off)" as Wait
  state "Radio (LMS off)" as Rad

  Home --> Lib: open a card / tile
  Lib --> Home: back to root
  Home --> NP: renderer becomes active
  NP --> Home: Home button (library remounted at root)
  NP --> Lib: Minimise (library as it was left, ADR-0122)
  Lib --> NP: tap the mini strip
  Home --> Set: Settings card
  Set --> Home: Back
  Wait --> NP: renderer becomes active (LMS off)
  NP --> Set: Home button acts as Settings (LMS off)
  Wait --> Rad: Radio button
  Rad --> Wait: Back
  Rad --> NP: renderer becomes active, or the mini strip
  NP --> Rad: Minimise (LMS off, ADR-0180)

  Home --> Idle: not playing and not touched for idle_timeout
  Lib --> Idle: same
  Idle --> Home: touch
  NP --> Idle: asked for from a phone (ADR-0101)
  Idle --> NP: takeover, pairing, visualiser, or touch
```

Details worth knowing:

- **Minimise vs Home (ADR-0122).** The library stays *mounted* while Now
  Playing is up (`.is-kept` uses `content-visibility: hidden`, which keeps
  scroll positions). Minimise reveals it as it was left. Home remounts it at
  the root (`{#key libraryHome}`).
- **Idle (ADR-0033)** means "not playing and not touched" for
  `idle_timeout` minutes (default 5). `?idle_seconds=` overrides it for
  testing. The panel wakes from idle on a takeover, a pairing request, the
  visualiser being raised, or the end of setup. All of these also count as a
  touch, so the panel does not drop straight back to idle. The idle screen is
  suppressed while setup, the update lock, a factory reset or the settling
  screen is shown (its rule pauses every animation but its own).
- **Handoff (ADR-0094).** When `$handoff` appears, `HandoffScreen` shows for
  at least `handoff_duration` seconds (default 1.5), or for as long as the
  takeover lasts if that is longer. The `show_transition` setting turns it
  off.
- **The phone can steer the panel.** It asks for `home`, `now`, `lyrics`,
  `track` or `minimise` (`POST /panel/go/{to}`), and for the idle screen to
  be shown or hidden (`POST /panel/idle/{show|hide}`). The asks come back to
  the panel in `panel.view_request` / `panel.idle_request`. Each ask is
  numbered, applied once, and ignored if it is older than 60 s, so a panel
  that reloads does not replay it. A view ask closes what covers Now Playing
  (Settings, the equaliser's editor, room correction's page; a measurement's
  own screen stays), and the panel reports Now Playing as shown only with
  none of them up.

### Library structure

`Library.svelte` holds the navigation path (`path`, with `here.kind` in
`artists`, `artist`, `album`, `browse`, `playlists`, `playlist`, `stations`,
`radio`, `menu`, `menusearch`), the header and the footer. The region between them is
drawn per kind:

- **Typed screens** (Artists grid, artist page, album, Browse, playlists)
  read `/library/...` (ADR-0038). Long lists build only what is on screen
  (ADR-0065, ADR-0067). The artist grid builds by letter group, with spacers
  standing in for the groups not on screen. On an album's tracks (the album
  page and Browse's track pane, on the panel and the bar) a track's own
  `artist` shows under its title when it is not the album's
  (`trackArtist` in `lib/library.js`, compared through `foldedName`): a
  guest on one track, every track of a compilation (George, 2026-10-21).
- **Radio** is internet radio (`stations`, ADR-0180) while that source is
  on: `screens/radio/RadioScreen.svelte` draws its own header (Back, the
  title, the search field) and its own steps - the favourites as presets,
  Browse's cards, the lists and Search - with the library's mini strip
  under it. Its *Lyrion's radio* card opens Lyrion's tree (`radio`) over
  it, through the core's SlimBrowse walker (ADR-0030, ADR-0038 §5); with
  internet radio off, the home's Radio card opens that tree directly. A bar
  draws the same steps as tiles and sideways rows of cards
  (`screens/bar/BarRadio.svelte`, `bar/radio/`).
- **Lyrion's own menus** (My Music, Favourites, Apps) are added by the
  *Extended navigation* setting (`lms_extended_nav`, default off; ADR-0118),
  chosen as *Navigation → Extended* (`library_navigation`, below).
  `LyrionLevel.svelte` draws one level. "What an entry opens decides its
  shape": branches become tinted-disc tiles, albums and playlists a cover
  grid, and tracks and stations leaf rows. A leaf row reveals Play / Play
  next / Add / More on the first tap. **Phase 40 (ADR-0118 K-S)** brought the
  levels up to Radio's: a count over a list (`kickerOf`), a chevron on every
  row that opens, `ListEnd` under a list wholly read, a folder's folders and
  files apart; a stream is Radio's `StationRow` with its heart
  (`lib/hearts.svelte.js`, the favourites store shared with Radio); an
  artist row's portrait is asked for only once it is in view
  (`lib/portraits.js`); search has Radio's clear button, lit matches and
  counted groups. **One set of row actions** (`lib/RowActs.svelte`: words,
  short words or 44 px glyphs by the room a row has) serves the library's
  own rows too, and **More** (`MoreSheet.svelte`) is Lyrion's context menu
  sorted by the core, opened from a row, an album page or a search result;
  Library and BarLibrary host it, links going to the library's own pages
  for its own rows and to Lyrion's levels for its menus. On a bar, a
  sideways list fades where there is more (`sideways.fadeEdges`), and
  Lyrion's stations are Radio's `StationCard`s. An album or playlist with a cover opens as
  the album page (`layout === 'album'`); when its tracks' artists differ, each
  row shows the artist under the title, taken from the second line before
  the album (Spotty's `Artist • Album`; other apps use `Artist - Album`).
  The page says *Play playlist* for a playlist: the core's `hint:
  "playlist"` (`menus._hint`: a `:playlist:` favourites link, Spotty's; a
  cover under `/images/playlists/`, another app's), else the list it was opened
  from (`ctx.under` matching "playlist"), else tracks by different artists
  on a page the service did not mark an album.
  Every search entry (`searchy`: a `search` row, or an app's first-level
  "Search" folder) opens on its field (`onsearchentry`) and carries
  `data-text-entry`, so OK from the phone's remote on it raises the phone's
  keyboard.
  A row whose actions are revealed is the selection, teal
  (`is-revealed` in `Library.svelte`, `is-on` on the bar, `is-sel` in
  Lyrion's lists); the artist page's Popular reveals like any track list.
  `LyrionSearch.svelte` runs a search entry's
  searches as typing pauses. The panel only ever holds *handles* the core
  issued (`lib/menus.js`), never Lyrion commands. Each list's list/tiles
  choice is kept in `localStorage`.
- **Footer**: `MiniStrip` while something is active. At Home with nothing
  active, `WaitingServices` shows the waiting renderers' marks instead; from
  four on, in every form, their columns narrow until they fit the width.

### Text size (ADR-0148)

`text_size` (90-130 %, default 100) sets `--text-scale` on `<html>`, on the
panel only (`App.svelte`). A PostCSS step in `vite.config.js` rewrites every
`font-size` in pixels and every `--t-*` type token to
`calc(Npx * var(--text-scale, 1))` at build time, so no screen spells it. Home's
tiles take `--tile-grow: max(1, var(--text-scale))`: both sides on a Standard
screen (`.cards`, `.card` in `Library.svelte`), width only on a bar
(`.cards--more` in `BarLibrary.svelte`). A zoom of the whole page (the device
scale factor) was tried first and set aside: the layouts are drawn for a
1280 x 800 page (400 high on a bar) and clipped or left a third empty.

### Themes (ADR-0171)

A theme is a set of token values over today's, chosen by `theme` (Deep Teal,
Bauhaus, Sage, Velvet, Ink, Gauge) and worn as `data-theme` on `<html>`
(`App.svelte`, from `lib/theme.js`); Deep Teal is no attribute at all. On the
panel, the bar and every phone of the player alike.

- **The design's rule is the theme.** `lib/themeRule.js` is Claude Design's
  `design/source/28/build.js`: a colour is recoloured by its family (the ink,
  each accent, the grounds, the weave), on a light theme the ink's alphas are
  raised and black shadows lightened, and a corner of 4 px up to 899 is
  scaled by the theme's factor. `scripts/themes.mjs` writes
  `styles/themes.css` (one `:root[data-theme]` block each, only what
  changes) from `styles/tokens.css` and `styles/palette.css` by it, and
  checks every name the design's token sets share with ours against
  `design/themes/tokens-<id>.css`. `npm run build` runs it with `--check`,
  so a token changed without `npm run themes` fails the build.
- **Every colour and corner a theme changes is a token.** `palette.css`
  names the ones the design does not, by value: `--c-<family>-<alpha>`
  (`--c-ink-62`), `--c-dark-<hex>-<alpha>` for one-off dark grounds,
  `--c-<family>-rgb` for an `r, g, b` used as `rgba(var(--x), a)`, and
  `--r-<px>` for corners; the three cover veils and `--weave-angle` too.
  `core/tests/test_ui_themes.py` reads the components and fails on a colour
  literal the rule would change, or a corner it would scale, in a style.
- **A colour a script hands to a style** is a `var()` string when it is
  fixed, or goes through `tone(colour, $theme)` when it comes from data
  (`Glyph`, `Disc`, the bar's jump strip).
- **Left as they are**: the colours the rule does not change (the
  equaliser's ramps, Plexamp's and AirPlay's colours, white and black at
  full strength), the setup screen's QR code, masks, and the pictures of
  other screens (the weather icons, the test pattern, Personalise's
  miniatures). The visualiser and the boot animation are not themed, and
  nor is the idle screen: it is marked `theme-keep`, for which `themes.css`
  restores today's value of every token a theme changes (its white type and
  slate contour are what read on a photograph).
- **The monos**: one per theme, from fontsource (`styles/monos.css`), each
  with the design's size scale as `size-adjust`, loaded only when its theme
  is on. Our Bluetooth mark is drawn (`lib/BluetoothMark.svelte`) in
  `--accent-bluetooth`.

### Waiting screen (LMS off)

`WaitingHome.svelte` (ADR-0079, drawn as ADR-0133) is the panel's root while
`lms_enabled` is off and nothing is active: `Backdrop` behind a veil, the
clock, date and device name top left (`waiting_clock`), and a tile per
renderer in `$sources` that `availability` marks waiting - drawn by
`WaitingServices`, the library's waiting footer, in its `bare` form: the
pulsing marks with their names and states straight on the picture, no plate
(George, 2026-10-18: tiles cut the names with five sources). From four
sources the columns narrow to fit, on the panel and on a bar. The picture's credit sits at the foot. With
every source off it says so, and the Settings button stays in the corner.
Tiles are a translucent plate: ADR-0041 bans live backdrop blur. While
internet radio is on, `RadioCornerButton` sits beside Settings and opens the
Radio screen as a screen of its own (`standalone`: its veil over the
picture, no *Lyrion's radio*, and the mini strip while something plays;
ADR-0180). The same waiting screen, and the same button, show with LMS on
and its navigation *Off* (`lms_library` off).

`Backdrop.svelte` is the background picture for both this and the idle
screen, each from its own rows since 2026-10-11 (ADR-0133 amended): with
`screen="home"` it reads `waiting_background`, `waiting_background_brightness`
and `waiting_background_interval` and asks `/idle/wallpaper?for=home`;
otherwise the idle screen's `idle_background`, `background_brightness`,
`background_interval`. It preloads the picture, places it by the core's
`place` (ADR-0120) or the crop rule, dims it and changes it every interval.
The core reads a picture's size from its header before decoding it
(`placement.picture_size`) and passes over one above `MAX_PIXELS`, 300
million (ADR-0199 D5); one whose header it cannot read it never decodes.
Above `DECODE_PIXELS`, 50 million, a sequential JPEG (every camera's) is
decoded at a half, a quarter or an eighth of each side by libjpeg's own
scaling (`decode_scale`; placing is proportional), and a progressive JPEG,
a PNG or a WebP, which would be decoded whole first, is passed over. After
four passed over the next goes to the panel as it is, but never one too
large to decode: the answer is then *That picture is too large to show.*
The core reads each screen's rows through `StateServer.IDLE_KEYS` and
`HOME_KEYS` and keeps each screen's last picture apart. The screen binds
`picture` and `shown` for its credit line.

The root's data is loaded once at start-up, and its covers are decoded
before it is shown, so that Home appears complete (`lib/library.js`).

### The song's waveform (ADR-0201)

`lib/waveform.js` follows `/state`'s `waveform.key`, reads `/waveform` once
for each and gives the values (null while there are none) and the look the
*Progress bar* setting asks for. `lib/WaveBar.svelte` draws it on Now Playing,
its bar layout, the phone's remote and its page without a screen: one SVG path
(`lib/wave.js`, plain functions), drawn again only while it changes; the
played part is the same path uncovered by two transforms that cancel out. It
grows from the plain bar in 900 ms, turns into the next song's in 500 ms, and
with reduced motion changes at once.

The remote fits one screen from 640 px of height, grouped and with the D-pad:
the touch area shrinks to 226 px with the D-pad stepping down in size, then,
at 740 and 700 px, the cover, the title's second line and the buttons.

### Now Playing structure

`NowPlaying.svelte` has the cover, the transport, and four tabs: **Track,
Lyrics, Artist, Release**. A bar shows Track and Lyrics only. Which controls
appear comes from `capabilities[active].controls`; whether each works right
now comes from `controls.available` (ADR-0037). The `QueueRail` slides in for
LMS only, the one renderer with a queue (ADR-0038 §1). Removing a row is a
swipe (ADR-0062), and rows are keyed by track identity (ADR-0064). A
removal or a jump sends the row's `track_id` with its position, and the core
acts only while that track is still there, so a second press sent before the
first one's update cannot take the next track (ADR-0199 E2). Artwork
and artist text that is not on the track's own record comes from enrichment
(`lib/enrichment.js`), held at module level so the mini strip sees the same
answer. Enrichment only adds; it never overwrites what the renderer supplied
(ADR-0012).

**A station** (`active === 'radio'`, ADR-0180, from `/state`'s `radio`):
the heart beside the title; the quality line (`qualityLine`: codec, bitrate,
country) and, under the rule, *Reconnecting · try n of 3* or *The station is
not answering*; Stop drawn in Pause's place, with a spinner while it
reconnects; the progress an inert rule. Release is dimmed and inert, and
Lyrics and Artist too while the station sends nothing (`lines` `none`). The
art is a found cover, else the station's logo on a plate, else the radio
mark on the radio's tint. With LMS off, Minimise opens Radio. The bar
(`BarNowPlaying.svelte`) and the phone (`RemoteTransport.svelte`,
`RemoteNoScreen.svelte`) draw the same.

### Idle screen

**`idle_enabled`** switches the idle screen off (off on a new player, kept on
for one in use by a migration): `App.svelte` then never starts the idle
timer, ignores the phone's idle request, and the phone hides its idle button.

`IdleScreen.svelte` (ADR-0033, ADR-0047) shows a drifting clock and date and
a weather band (3 days or today only). The background is one of *Gexis
wallpapers*, *Artist pictures*, *Wallpapers online*, *Wallpapers on device*
or *Black* (`idle_background`). The first is the player's own pictures
(ADR-0133): `gexis-wallpapers` installs them at
`/usr/share/gexis/wallpapers/<set>/` with `credits.json`, served at
`/idle/wallpaper/own/<set>/<file>` for names in that list only.
`own_wallpapers.active_sets` chooses the sets a picture may come from - a
holiday's alone on its days (`holiday()`: New Year; Christmas and Easter,
Western or Orthodox, by country), otherwise the chosen styles plus the
hour's and the season's - and `_where()` in `wsserver.py` takes the country
and latitude from the weather location's geocoding, or from `zone.tab` for
the time zone. *Artist pictures* fall back to them while `lms_enabled` is
off. *Space pictures* (NASA and ESA) were removed on 2026-10-11; space is a
Pixabay topic (`PIXABAY_SEARCHES`: an OR of single astronomy words, since
*space* alone matched rooms - ADR-0133), and the core deletes what they had
downloaded once at start. A migration keeps *Artist pictures* on a player already in use, the
old default. It can also show an external page if the
`idle_screen` setting chooses one and the page is embeddable. It reads
`/idle`, `/idle/weather` and `/idle/wallpaper?w=&h=`. The source credits are
drawn on screen because the data licences ask for them. Legibility comes
from a contour on the glyphs, not from a plate behind them (ADR-0041 bans
live backdrop blur).

**The moon at night** (ADR-0153). Between today's sunrise and sunset, by the
screen's own clock against `sun.rise_at` and `sun.sets_at` (moments the core
sends), the current conditions' `WeatherIcon` draws the moon wherever it would
draw a sun; the forecast days keep their sun. `lib/moon.js` gives the phase
from the date (a mean synodic month from the new moon of 6 January 2000) and
the lit part as an SVG path; the icon mirrors it for a waning moon and again
when the core sends `south`. One design per icon set: Solid with maria and two
stars, Duotone with a shadow disc behind, Neon as a cyan line on a faint ring.

**Seven icon sets** (ADR-0047, ADR-0154). Solid, Duotone and Neon are the
design's DOM shapes in `WeatherIcon.svelte`. Modern, Futuristic, Photographic
and Atmospheric are SVG strings from `lib/weatherSets.js`, given to
`WeatherIcon` through `{@html}`, each id made unique to its icon; their motion
is global CSS under the icon's root, and *Weather icon motion* Static stills
it as it stills the others. Photographic and Atmospheric light their clouds
with an SVG lighting filter over fractal noise; Photographic's Sun and Moon
are NASA photographs (`assets/weather/`, credited in Credits).

---

## 7. The phone page

On a phone, `screens/remote/PhoneRemote.svelte` fills the page (ADR-0164,
built from `design/source/21`): a player picker over `/players` (ADR-0136;
another player opens its own page, C1; its menu in alphabetical order, this
player in its place, a group where its first player falls - George,
2026-11-14 - and `/players?fresh=1` asked on opening; a player reached only
through another, `via`, has no Join, ADR-0136 item 5) and a Remote / Radio /
Settings switch (ADR-0180), the three pages side by side. Settings is `Settings.svelte` with
`switcher={false}` and `flat` (its pages, choosers and the equaliser editor
on the modals' solid `--bg-panel`, no weave or veil), mounted on its first
visit; while it shows, the remote's own `--bg-panel` layer fades in over its
background, behind the top bar too. The pages are one track slid by a third
of its width for each, so nothing inside Settings may be `position: fixed`: its
confirm, its progress card and the update dialog are `absolute` there
(`.settings.is-flat`), over Settings' own area, as its sheets are (found
2026-10-29: fixed, they sat half off the screen). During setup, first use
and *Personalise*, `FirstUsePage` takes the page instead, as before.

The Radio page (`radio/RadioPage.svelte`, design/source/31), mounted on its
first visit: the search field, the chips, then the favourites with *Add by
address* and *Edit* (`FavouritesEdit.svelte`: a drag by the grip, the minus
to remove, with the page's Undo); its sub-pages each have Back, and its
segment tapped again returns to its top. `AddStationSheet.svelte` is held by
the remote, over the whole screen as its other sheets, and waits for `POST
/stations/favourites/address` to answer. No *Lyrion's radio* chip: the phone
has no Lyrion browsing of its own (George, 2026-11-14).

The Remote page, **with a screen** (`RemoteScreen.svelte`): the cover
(`RemoteCover.svelte`: the renderer's or the core's found one, else the
panel's *artwork pending*), beside it the title, the artist and
`RemoteTransport.svelte` (previous, play/pause, next, as the renderer
declares them, ADR-0037; no shuffle or repeat on the phone), the progress,
the touch area (`TouchArea.svelte`), the quick actions (`QuickActions.svelte`)
and the volume row (`VolumeRow.svelte`: `POST /volume` one request at a time,
`/volume/mute`; under Fixed output the panel's locked row, with mute while
`fixed_mute` is not null, ADR-0165; the EQ button). **Without one**
(`headless`): `RemoteNoScreen.svelte`, whose seek bar (`lib/seekBar.svelte.js`,
shared with Now Playing on the panel and the bar and with the remote,
ADR-0200) sends `POST
/transport/seek` on release while `controls.available` has `seek`. Behind
both, the panel's background, with the blurred cover. The column fills a
phone up to 480 px wide and is 412 px, centred, on a wider screen; the
background and Settings' grey layer are the column's (`overflow: clip`), so
a laptop shows plain `#101a21` beside it; the touch
area's buttons and the two switches take the quick actions' ground
(`--remote-button-ground`). Shorter than the drawing's 780 px, the touch
area gives way to 312 px (the cover without a screen to 140 px), then the
Remote page scrolls.

- **The trackpad**: ADR-0121's gestures over `/touchpad` (`move`, `tap`,
  two-finger `scroll`, `zoom`; whole pixels each frame, the fraction kept).
  The scroll strips send a 24 px `scroll` on their axis for each 24 px of
  drag. Nothing is drawn on the phone.
- **The D-pad**: `POST /panel/key` (ADR-0161), sent one at a time and in
  order (`commands.js`, `key`). A press not answered in 3 s is given up, and
  the presses made while it hung are dropped rather than sent in a burst
  (ADR-0199 E4).
- **Corners and quick actions**: `/panel/go`, `/peppy/show|hide`,
  `/panel/dashboard`, `/panel/idle`, `/panel/standby`; a view asked for in
  standby wakes the screen first. Lit from `/state`'s `panel`
  (`commands.js`, `showing`).
- **The pad** last used is kept in the phone's `localStorage`
  (`gexis.remote.pad`); with `phone_touchpad` off, the D-pad alone.
- **The sheets**: the player menu and the EQ sheet (`EqSheet.svelte`, with
  Phase 20's `note` and `stateLine`; a tap on its handle or the scrim, or a
  swipe down past 80 px or flicked, closes it).
- **Typing**: the phone's own keyboard, opened by focusing a hidden field
  inside the touch that taps (the panel said `over`) or sends OK (`ring`).

### Touchpad relay

One WebSocket, `/touchpad`, between the phones and the panel (ADR-0121). The
core relays messages and never interprets them:

- It tells the two ends apart by loopback with the panel's token (`?panel=`,
  ADR-0170) or anything else (a phone).
- It accepts only `move`, `tap`, `text`, `key`, `scroll`, `zoom` from phones
  and `over`, `focus`, `ring`, `untyped` from the panel.
- It drops messages over 2 KB, and drops everything while the
  `phone_touchpad` setting is off.
- When a phone disconnects, it tells the panels `gone`, and the panels zoom
  back out. When one connects, it tells them `joined`, and the panel says
  `over` and `ring` again - as it does when its own socket opens - so a phone
  on another page, reloaded or newly come knows a field is under the pointer
  or the ring (ADR-0199 E3).

The remote opens it while its Remote page shows a player with a screen; the
panel, while `phone_touchpad` is on. `/state` stays publish-only (ADR-0028).
With the D-pad, the keys go as `POST /panel/key` and the panel says `ring`
where its ring is; with the trackpad, the phone sends the gestures and the
panel says `over` where its pointer is.

```mermaid
sequenceDiagram
  participant Ph as Phone (PhoneRemote)
  participant C as gexis-core
  participant P as Panel (dpad.js, PanelPointer)

  Ph->>C: open /touchpad (Remote shown)
  P->>C: open /touchpad (phone_touchpad on)
  Ph->>C: POST /panel/key {"key":"down"}
  C->>P: a key press on the virtual keyboard
  Note over P: the ring moves to a search field
  P->>C: {"t":"ring","field":true}
  C->>Ph: relayed - OK would land in a text field
  Ph->>C: POST /panel/key {"key":"ok"}
  Note over Ph: the same touch focuses the hidden field:<br/>the phone's keyboard opens (the only moment a browser allows it)
  C->>P: Enter - the field takes focus
  P->>C: {"t":"focus","field":true}
  Ph->>C: {"t":"text","text":"abc"} / {"t":"key","key":"Backspace"}
  C->>P: relayed - inserted into the focused field
```

- **Typing** is inserted as `InputEvent`s into the focused field, so any
  character works. There is no on-screen keyboard (ADR-0029).
- **Reconnect**: `lib/touchpad.js` opens a fresh socket on
  `visibilitychange`, `pageshow` and `online`. A phone browser that was in
  the background can lose its socket without the page ever being told.
  **A socket that died quietly is found too** (George, 2026-10-14): every 2 s
  the page sends `{"t":"ping"}`, which the core answers to the sender alone
  with `{"t":"pong"}` (even while the touchpad is off); nothing heard for 5 s,
  or a gesture into a closed socket, opens a fresh one. **And at the first
  touch after a quiet spell** (`probe`, called from the pad's
  `pointerdown`): nothing heard for 1.5 s, a ping at once, and a fresh socket
  if no answer comes within 0.8 s.
- **Wi-Fi power saving is off on a player**
  (`/etc/NetworkManager/conf.d/gexis-wifi-powersave.conf`, `wifi.powersave =
  2`, and `iw ... set power_save off` at install): on sofapi, round trips
  from idle spiked to 85-98 ms with it on, 10-11 ms at most with it off.

### The panel's pointer (ADR-0121)

The panel draws a pointer for the remote's trackpad - `move`, `tap`,
`scroll` and `zoom` (`lib/PanelPointer.svelte`; the compositor's cursor is a
blank theme). As built:

- **Moves are relative**, like a laptop touchpad, and scaled by the
  *Pointer speed* setting, so a bar and a 16:9 panel feel the same. The
  pointer hides after 5 s without input.
- **Taps** dispatch real pointer and mouse events at
  `document.elementFromPoint`, then focus the field if one is there.
- **Two fingers** either scroll (the scroll is applied smoothly over several
  frames) or pinch-zoom the panel up to 3x. Along a slider - sideways, or
  up and down on an upright one - they move it instead (`lib/scrollSlide.js`),
  as a computer's touchpad or wheel does on every surface: the slider's
  `dpadstep` once per `data-step` of travel, so the knob keeps up with the
  fingers. A wheel's deltas are taken as a natural-scrolling touchpad's.
- **The panel's work per move**: what lies under the pointer (`look`:
  `elementFromPoint`, hover events, the outline) is asked at most every
  80 ms while the pointer moves, and on the frame it stops, not every frame.
- **The outline** follows whatever pressable is under the pointer, in its
  own box and corner radius, 6 px out; a light fill only on a small icon
  button. It skips anything covering half the screen, and a row whose
  actions are revealed (an `.act` inside it or beside it); the actions
  themselves are always outlined. **Only the part
  that shows is outlined** (`visiblePart`): cut at the edge of a clipping
  container that hides part of the element, and at whatever covers it (the
  mini strip), found with `elementFromPoint` halving between the pointer and
  the element's edge; drawn as a `clip-path: inset(...)` on the outline. The
  Dot shrinks to its small dot inside any outline. What lies *behind* the
  element (an ancestor, such as the bar a round button sits on) never counts
  as covering it: only something drawn over it does.
- **An underline instead of the outline**: an element marked
  `data-pointer="underline"` (Now Playing's tabs) gets `data-pointer-over`
  while the pointer is on it and draws its own underline; its CSS selects
  the attribute with `:global(...)`, since Svelte drops a selector for an
  attribute its markup never sets.
- **A tap over the visualiser** (`$panel.visualiser`) only reports a touch
  (`reportTouch`): the meters are a window over the page, and a tap replayed
  in the page pressed whatever the pointer rested on - the visualiser's
  button, or Next.

---

## 8. The kiosk, and the Peppy screen beside it

```mermaid
flowchart LR
  SD["systemd: gexis-kiosk.service<br/>(Conflicts=getty@tty1, Restart=no)"] --> LW["gexis-kiosk-start compositor<br/>then labwc -C … -s gexis-kiosk-start"]
  LW --> CR["Chromium --kiosk<br/>--ozone-platform=wayland<br/>--force-device-scale-factor<br/>http://127.0.0.1:8090/"]
  SP["systemd: gexis-peppy.service<br/>(PartOf=gexis-kiosk.service)<br/>host.py"] -- "starts at each show" --> PY["Glass window"]
  LW -. "hosts its window" .- PY
  CORE[gexis-core peppy.py] -- "wlrctl toplevel fullscreen + focus / minimize" --> LW
  CR -- "POST /peppy/show" --> CORE
```

- `image/stage-gexis/04-ui/files/gexis-kiosk.service` starts labwc on tty1
  with a logind seat. The service runs `gexis-splash-fb handover` first, so
  the boot picture carries over to labwc without a black frame (ADR-0043).
  It runs `gexis-kiosk-start compositor`, which copies `/etc/xdg/labwc` to
  `$XDG_RUNTIME_DIR/gexis-labwc` with touch mapped to the screen's port (and,
  off HDMI-A-1, a window rule moving every window there), then becomes
  `labwc -C` on that copy - or on the installed file if the copy fails.
  labwc's session script is `gexis-kiosk-start` again. When the script exits,
  labwc exits, so Chromium is never left running as an orphan.
- `gexis-kiosk-start` reads `/etc/gexis/kiosk.env` (the URL and profile
  directory) and `/etc/gexis/screen.env` (§4). It sets a `swaybg` wallpaper
  to cover the gap before the first paint. It removes Chromium's profile
  lock, which goes stale after a hostname change, then runs Chromium with
  kiosk flags. Each flag is justified in the script, for example
  `--disable-lcd-text` (ADR-0061), `--disable-pinch` and
  `--overscroll-history-navigation=0`.
- `labwc-rc.xml` is deliberately almost empty: no decorations, no
  keybindings, and touch mapped to HDMI-A-1; the copy written at each start
  names the screen's actual port (ADR-0109, amended 2026-10-12). One window
  rule maximises every window. Without it, labwc places a window that opens
  after Chromium (the visualiser: Glass opens its window at each show)
  offset from the corner, and the meter is drawn partly off the screen. The copy
  written at each start adds `MoveToOutput` to the same rule, so the window
  lands on the panel's port before it is maximised (2026-10-18).
- **A first read of the library keeps the waiting screen** (ADR-0115
  decision 29): `App.svelte` opens `WaitingHome` while Lyrion is
  downloading or `components.lyrion.after.first` holds, and nothing plays,
  and hands it the stage as `reading` - a large block between the clock and
  the sources, Lyrion's mark left out of them.
- **A source with nothing to show is no source** (`idleSource`; the core
  side is ADR-0027 as amended 2026-10-18): a current
  source that is not playing and has no title opens the home - the library,
  or the waiting screen with the client off - never an empty Now Playing.
- **The Peppy screen is not part of this app** (ADR-0014, ADR-0026).
  It is foonerd's Glass (ADR-0195), a separate native window under the same
  compositor. The UI only asks for it (`POST /peppy/show`, `/peppy/hide`).
  The core writes `/run/gexis/visualiser-shown` (`0` hidden, `1` before a
  show); the visualiser's host (`gexis-peppy.service`, `host.py`) starts
  Glass on `1` and asks it to leave on `0`, so **nothing of the visualiser
  runs while it is hidden** (ADR-0019 as amended 2026-10-07, now by
  stopping rather than by not drawing). `core/.../peppy.py` then waits up
  to 3 s for the window (matching `title:Glass`; Glass opens it in about a
  third of a second, Finding 133), makes it full screen and focuses it
  through `wlrctl`, and minimises it to hide it. The core also raises it
  after five minutes of unattended playback (ADR-0036). Its visibility is published as
  `panel.visualiser`, and the UI clears the idle screen when it goes up.
  While an update runs, the panel hides it.

---

## 9. Other full-screen states

| Screen | When | Notes |
|---|---|---|
| `HandoffScreen` | `$handoff` set | From → to, minimum length a setting (ADR-0094) |
| `PairingFrame` | `$pairing` set | Bluetooth first-pair confirmation. The agent dismisses it, not the frame's own countdown (ADR-0045) |
| `SetupScreen` (panel) | setup network up, or the device needs setup | Shows QR codes and the way in. Takes no input. Readable from 2 m (ADR-0104 §5). The password comes from loopback-only `/setup/status`, never from `/state` |
| `FirstUsePage` (phone) | the device needs setup (`mode="p1"`), or part 2 is owed (`mode="p2"`) | First use, first generated from the design files and kept by hand since (ADR-0149 item 20, amended): setup, its answers saved step by step to the core; then Make it yours |
| `NewScreen` / `KeepScreen` | a different screen is attached / a new screen awaits confirmation | Keep is answered on the panel for a fingerprinted touch panel; another listed panel shows its buttons (`panel_buttons`) and the phone's `PhoneKeepScreen` answers too, and a TV or an unlisted screen is answered on the phone alone (`phone`; ADR-0147 D3 as amended by Finding 125). A countdown reverts (ADR-0109 decision 5). The countdown starts when the question is drawn: two frames after it appears the panel posts `/screen/shown` (repeated every 3 s until the core's `deadline` arrives); before that, `NEVER_DRAWN_S` (120 s from the core's start) still reverts |
| `TestPattern` (panel) | `screen_check` showing | The hardware feedback's test pattern; the panel's four corner taps go back to the core. Mounted over everything but *Keep this screen?* and the update lock (ADR-0126) |
| `UpdateModal` (Settings) | the user checks for an update | One modal, from the check to the outcome (ADR-0110 §3). It notes the status when it asks and takes any change from it as the answer, not a comparison of the player's clock with the phone's |
| `UpdateScreen` (panel) | `update.active`, or *Update* tapped on the panel (`updateAsked`) | Locks the panel from the tap - not a few seconds later, when the updater first reports (George, 2026-10-15) - and stays up through the core restart and reconnect. At the end it waits for Done, or 10 min. An update that goes inactive with no *done* or *failed* (an updater killed mid-install) lets the panel go after 30 s with the socket open (`STRANDED_MS` in `App.svelte`), as does a tap whose install never starts. It reloads the page if the installed release changed (ADR-0110 §6). Separately, the panel reads its own `index.html` once a minute and reloads when the UI build it names differs from the one running, unless the update lock, setup, *Keep this screen?* or the test pattern is up (ADR-0110 as amended 2026-10-09) |

---

## Where code and docs disagree (code wins)

None are known as of 2026-10-07.
