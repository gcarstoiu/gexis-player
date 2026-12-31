# The public API

Everything the player's own screen and phone page do goes through one HTTP
API, which apps, home automation and control surfaces can use too. Its full
description is an OpenAPI 3.1 file,
[`core/src/gexis_core/api/openapi.json`](../../core/src/gexis_core/api/openapi.json)
(ADR-0152); this page is the overview, and the two WebSockets in prose.

## Where, and who may call it

- **`http://<player>.local:8090`**, with the player's name in place of
  `<player>`, on the home network. The setup network's address while setting
  up is `10.42.0.1:8090`.
- **No login.** The API is open to the home network, as the player's
  settings are (ADR-0028, ADR-0022): anyone on it can call every route,
  restart and *Reset to factory settings* included.
- **From a browser, only the player's own pages** (ADR-0178 decision 1,
  `own_pages.py`). A request a browser makes (it sends `Origin`,
  `Sec-Fetch-*` or a `Mozilla/` user agent) must name the player by an
  address, a name without dots, `localhost` or a name under `.local`, or it
  is refused with a 403 and a sentence; and a request that changes
  something, or opens `/state` or `/touchpad`, is refused when its `Origin`
  is not the page's own or it says `Sec-Fetch-Site: cross-site`. A program
  that is not a browser - Home Assistant, curl, a plugin - is not affected.
- **Commands are plain HTTP** (`GET` to read, `POST`/`PUT`/`DELETE` to act);
  **what changes arrives on the `/state` WebSocket**. A command's `200` means
  *sent*; the effect is read from the next state.
- **Errors** answer with a status and `{"error": "<a sentence>"}`: `400`
  an invalid value, `404` an unknown thing, `405` not settable, `409` not
  possible now, `502` a service the player depends on (Lyrion) did not
  answer, `503` not wired up in this core.

## Seeing it, trying it

- **On the player:** switch on *Settings → System → API explorer* (off by
  default) and open `http://<player>.local:8090/api`. Swagger UI shows every
  route grouped by what it is for, and **every route can be tried** against
  that player - so *Execute* on a restart restarts it. Off, `/api` is not
  served; the API itself is the same either way.
- **The file itself** is `/api/openapi.json` on the player (with the release
  it runs as its version), or in the repository.
- **On GitHub:** a static page shows the file for each release, for reading
  without a player; it cannot try routes (a public HTTPS page may not call a
  player's plain HTTP on a home network).

## Stable and internal

Every operation carries `x-gexis-stability`:

- **stable** - what an integration may rely on: the state, playback,
  volume, sources, the library, Lyrion's radio and internet radio,
  settings, backups;
- **internal** - the player's own pages and plumbing: setup and first use,
  the panel's signals, the problem and hardware reports. Free to change
  between releases.

A *stable* route changes only with notice in the release notes, and keeps
working for a release after (ADR-0152, decision 8).

## The live state: `GET /state`

A WebSocket. On connecting, the core sends the whole state at once, then the
whole state again **whenever anything in it changes** - never a diff, so a
client keeps nothing between messages. The client sends nothing on it;
commands go over HTTP. Its JSON is the schema `State` in the file:
`active` (the source playing, or null), `available`, `metadata` (title,
artist, album, artwork, position), `volume`, `controls` (which transport
commands work now; `seek` only with a known duration, ADR-0164), `sources`, `queue`, `pairing` (a Bluetooth request
waiting for an answer), `panel` (standby, what the screen shows), `radio`
(internet radio's station and how it is doing, below), `waveform` (a key once
the playing song has one, its 400 values at `GET /waveform`; ADR-0201), `position_age` (how many seconds ago `metadata.position` was so:
it is told only when something changes, so the song is now at their sum), and the
first-use and update fields the player's own pages use.

## The touchpad: `GET /touchpad`

A WebSocket between a phone and the panel (ADR-0121). A connection from the
player itself is the panel; any other is a phone. A phone sends `move`,
`tap`, `text`, `key`, `scroll` and `zoom` messages, relayed unchanged to the
panel - the phone remote's trackpad (ADR-0164), whose D-pad goes as keys
instead (`POST /panel/key`). The panel sends `over`, `focus`, `ring` (its
D-pad ring is on a text field) and
`untyped`, relayed to the phones. Every
message is a JSON object with its kind in `t`; anything else, or a frame over
2048 bytes, is dropped, and with *Phone touchpad* off every relayed message
is dropped. `{"t":"ping"}` is answered `{"t":"pong"}`. The schemas
`PanelTouchpadFromPhone` and `PanelTouchpadFromPanel` give the fields. It is
*internal*: the phone page's own.

## The equaliser

ADR-0162, *internal* until Phase 20 closes (then *stable*). For the output in
use: `GET /equaliser` (the same object as `/state`'s `equaliser`: whether it
is on, the setting and its bands, the headroom, whether the volume gives it
back and up to which volume (`gives_back`, `given_up_to`), `fixed`, `dsd`, the
presets and the owner's settings); `PUT /equaliser` with `on`, `sel` (a
preset's or an own setting's key), `gains` (ten whole decibels, −12 to +12,
low to high) or `band` with `gain`; `POST /equaliser/settings {name}` saves
the bands as one of the owner's (up to ten); `PUT` and `DELETE
/equaliser/settings/{key}` rename and delete one. A refusal is a 400 with the
sentence to show (*There is a setting called Rock already.*). A band or a
setting is heard at once; `on` reopens the output.

ADR-0197 (Phase 42, *internal* until it closes) adds to the same object
`kind` (`ten` or `parametric`), `pbands` (each side's free bands: `type`
peak, low_shelf or high_shelf, `freq`, `gain`, `q`), `limits`, `balance`
(dB, above 0 leaning right), `loudness`, `loudness_start` (where it
starts, a per cent of the volume, 10-100), `loudness_strength` (dB of bass
20 dB below where it starts, 1-20), `crossfeed` (`off`, `light`, `medium`, `strong`) and
`stage_kept_by` (what keeps the stage in the path with the equaliser off);
and to `PUT /equaliser` `make_parametric`, `pbands` (`{"left": [...],
"right": [...]}` or `{"both": [...]}`), `balance`, `loudness`,
`loudness_start`, `loudness_strength` and `crossfeed`. `GET /equaliser/headphones?q=`
searches OPRA's headphone profiles (fetched the first time) and `POST
/equaliser/headphones {id}` adds one as one of the owner's settings, in use
on the output.

## Room correction

ADR-0175 and ADR-0177, internal until Phase 30 closes. `GET
/room-correction`: for the output in use, `on`, `reach` (`bass` or `full`),
`without` (*Hear it without*), the last measurement (`measured`, with its
`range` - `bass` for one from before Phase 30 - and figures: `peaks_down`,
`within` and `room_within`, `distance_cm` - how much further the right
speaker is than the left, null when not timed - `delay_ms`, each
speaker's (ADR-0185), and `level_db`, each speaker's cut to match the other
(ADR-0187 D2) - what it was measured with - `taken`, per speaker the
corrections above the bass its check took out (ADR-0187 D11) - and `dips`, each dip the bass
keeps with its cause (ADR-0187 D8: `cancel`, `local`, `wall` with its
`speaker` and `distance_m`, or null)); `speakers`, the speakers' alignment
(ADR-0188: `on`, `day`, `plays`, `distance_cm`, `delay_ms`, `level_db`,
`sides` and `right_db`; null until checked) - its delay and level play with
room correction on or off - and `stale`, true when a check since the
measurement moved them enough that the bass's cuts can miss; its `chart` - each speaker's `before`, `target`,
`after`, `after_bass` and its `positions` in dB about the target's level at
250 Hz, `corrected` and `corrected_bass` - before with the corrections kept,
and with the cuts alone, what the chart shades (ADR-0186; `both`, the pair
the bass is cut from, is kept and given but not drawn: the screens show
*Left* and *Right* only, D4-D5) - `cuts` and
`above`, `freqs` on the measurement's grid (to 20 kHz, or
500 Hz), `after_kind` measured or expected, each speaker's `ringing`
(ADR-0187 D7: per third octave at the head, dB 0.2 s after the arrival
against the first 50 ms, `before` and `after`) and `dips` - and each
speaker's `cuts` and
`above`), the `microphone` and its `calibration` (`again` while the one kept
stops at 2 kHz, from before Phase 30), `can_measure` with `why_not`, and a
measurement in progress (`run`, and its `pending` correction before *Keep
it*). The `level` step, short of `aim_db`, sets `short` and waits for
`again` or `next` (*Carry on anyway*, ADR-0187 D12); under 45 dB, or not
15 dB over the room's noise, it sets `too_quiet` and waits for `again`. **The speaker check** (ADR-0187 D1-D2) comes first, each of its
states with `setup` true: `timing` (at position 1 the distance, the wiring
and the level; at 2 left and right), `move` to position 2 (`next`, *Check
here*), `far` (more than `far_cm` apart: `again` or `next`, *Measure
anyway*), `polarity` (a speaker's + and − swapped) and `swapped` (left and
right, or the microphone on the wrong side), each waiting for `again`, and
`ready` (`again` or `next`, *Measure*), with `distance_cm`, `right_db` -
how much louder the right speaker was, null when its two readings did not
agree - and `sides` (`right`, or `unsure` when not told apart). `again`
from position 2 first moves the microphone back to the head (`move` 1 with
`setup`). **The check alone** (ADR-0188) is a run with `mode` `speakers`:
the same steps to `ready`, which then waits for `keep` (the alignment
kept, switched on), `again` or `discard` - or, when `stale`, `keep`,
`keep_and_measure` (kept, then on into a measurement, `mode` `measure`) or
`discard`; nothing read, `again` or `discard`. `ended` carries the `mode`.
**Measured with the speakers as kept** (ADR-0192 D1): `POST
/room-correction/run {action: "measure", speakers: "kept"}` - refused
when the alignment never read the speakers - skips the check: `kept` is
true, the alignment's delay and level are on the stage from the level on,
and the first `move` is position 1 with the microphone already at the head.
The alignment's `time` (`HH:MM`, from its history entry; null when there is
none) is what the phone shows with the question. **The work after the
sweeps** (ADR-0192 D2): `working`, after the measuring sweeps and after the
check's (`checking`), with `parts` in order - `bass`, `above`, `ringing`,
`dips`, or `judged`, `ringing`, `worse` - each `{key, state}` (`next`,
`now`, `done`) and what is said of it: `cuts`; `left` and `right`; `speaker`
while the ringing is worked out; `count`; `taken`. Only `cancel` is taken.
While sweeps play, `speaker` names the one playing - in `timing` too - and
`sweeps` how many the set takes (two; the check more, ADR-0185 C3); `sets` what the position sweeps, in order (`L`, `R`; `both` too at the check's head, or where a mark was missed - ADR-0187 D4);
`positions` is five (ADR-0187).
`/state` carries the summary as `room`. `PUT /room-correction` with
`on`, `reach`, `speakers` (the alignment's switch) or `without` (room
correction's filters at 0 dB and the alignment at nothing; while either is
on);
`POST /room-correction/calibration {text, name}` gives the 90° file from
miniDSP (checked, kept by its serial); `POST /room-correction/run {action}`
begins a measurement (`measure`) or the check alone (`speakers`) and answers
its steps (`start`, `next`, `check`, `skip`, `keep`, `keep_and_measure`,
`discard`, `again`, `cancel`, `done`). A refusal is
a 400 with the sentence to show (*Plug in the UMIK-1.*). `history` (ADR-0189): every measurement and speaker check kept for the
output, newest first - `id`, `kind` (`room` or `speakers`), `date`, `day`,
`time` (null when kept before the history began), the alignment it was made
with (`delay_ms`, `level_db`, `distance_cm`), and for a measurement
`checked`, `within`, `worse` (positions), `positions`, `range`,
`peaks_down`, `playing` (the one in use) and `differs` (its alignment far
enough from today's to leave the bass behind); for a speaker check
`aligned` (its alignment plays). `GET /room-correction/history/{id}` gives
one measurement's `chart`, figures and corrections; `POST
/room-correction/restore {id, alignment}` goes back to it, `alignment`
`its` (the one it was measured with) or `today`.

## Groups

ADR-0166, *stable*. `GET /group` is this player's record and the view
`/state` carries as `group` (both null alone). `POST /group/join
{player}` joins a player, by its lasting `id` from `/players`, to this
player's group (a new one, led by this player, if it is in none); `POST
/group/remove {player}` takes a member out (never the leader); `POST
/group/leave`; `POST /group/undo`. `POST /group/enter {leader}` joins this
player, in no group, to another group whole: its leader is asked to add it
(decision 11). `POST /group/volume {percent, from}` is
the *All* slider (`from`, optional: the members' levels when the drag
began); `POST /group/mute {muted}`; `POST /group/members/{id}/volume` and
`/mute` set one member's own. A refusal is a 409 with the sentence to show.
`POST /group/record` is how members keep one record: for players, not for
clients. A record whose member's `host` is not a name or an address
(`group.HOST`) is refused with a 400; the client's environment takes only
plain words (`snapcast.client_env`).

## Internet radio

ADR-0180, *stable*: the player's own radio, `/stations…`, apart from
Lyrion's (`/radio`). `GET /stations` is the Radio screen's top: whether the
source is on, *Popular here*'s country, whether the directory answered last
time (`reachable`) and the favourites; it needs no directory. Lists come in
pages of 50 (`?offset=`, `end` on the last): `GET /stations/popular`, `GET
/stations/list` with `genre`, `country` (two letters) or `language`, and
`GET /stations/search?q=` (names, from two letters); `GET /stations/genres`,
`/countries` and `/languages` give the branches with their counts. A list
from the last day's copy while the directory is down says `reachable:
false`; with nothing kept the answer is a 503, `reachable: false`. `POST
/stations/play` with `{"station": {...}}` as a list gave it, or
`{"favourite": id}`, takes the output as any takeover; what follows arrives
in `/state`'s `radio` (`state`: `connecting`, `playing`, `reconnecting`,
`stopped`, `not_answering`). The favourites: `GET`, `POST` (`{"station"}`)
and `PUT` (`{"ids"}`, every favourite once, in the new order)
`/stations/favourites`, `DELETE /stations/favourites/{id}`, and `POST
/stations/favourites/address` (`{"url", "name"}`), which answers once the
station has played - or a 422 when it did not within 20 s. `GET
/stations/logo/{key}` is a station's logo through the player, only for a key
the player handed out. A refusal is a 409 with the sentence to show
(*Internet radio is switched off.*, *The favourites are full.*).

## Home Assistant

The first client written against the file by someone other than the player's
own pages is the Home Assistant integration (ADR-0160), in its own
repository, [gexis-player-homeassistant](https://github.com/gcarstoiu/gexis-player-homeassistant).
It uses only *stable* routes: `GET /player/status` for the player's lasting
`id` (its unique ID in Home Assistant), `screen` and `idle_screen` (whether
the idle screen is switched on), `GET /state` (one WebSocket per player;
each source's `capabilities` give the controls it shows, `controls.available`
those that work now), `GET /panel/dashboard`, and the POST routes for the
transport, volume, mute, standby, the dashboard, the visualiser, the idle
screen (`/panel/idle/{action}`),
`/panel/go/{to}` (Home, Now Playing, Lyrics) and `/panel/key` (the D-pad's
up, down, left, right, ok and back, pressed on the panel's virtual keyboard;
ADR-0161). A player without `/panel/key` answers 404, and the integration
asks for it to be updated.
A player found by `_gexis._tcp` or added by address without an `id` is
refused as too old.

## Keeping the file true

The file is written by hand - aiohttp, which the core is built on, generates
none. `core/tests/test_openapi.py` fails when a route the core registers is
missing from the file, when the file describes a route the core no longer
has, when an operation lacks its summary, tags, stability mark or answers,
when a reference does not resolve, or when the file names a device or a home
address. **A change to a route changes the file in the same commit.**
