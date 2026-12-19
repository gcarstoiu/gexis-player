# The Gexis plugin contract

**Version:** `1` — **frozen 2026-09-25.**
**Status:** derived from the three default renderers, per
[ADR-0013](decisions/0013-defaults-implement-public-contract.md) as amended.
**Carried by:** a Unix socket at `/run/gexis/plugins.sock`, one JSON object per
line ([ADR-0084](decisions/0084-plugins-speak-json-lines-over-a-unix-socket.md)).

> **Frozen 2026-09-25**, on George's word — *"Freeze now and do metadata. If we
> need to adapt it's v2."* — and on the evidence Phase 10 required before
> anyone was allowed to freeze it:
>
> - **A non-renderer was built against it** and forced two amendments first:
>   every plugin gets a switch ([ADR-0086](decisions/0086-a-plugin-declares-itself-in-a-manifest.md)),
>   and a plugin's settings reach its unit as environment
>   ([ADR-0088](decisions/0088-a-plugins-settings-reach-its-unit-as-environment.md)).
> - **A renderer was built against it, in another repository**, and took the
>   audio device from LMS and gave it back inside its own declared release
>   grace ([Finding 082](findings/082-a-renderer-from-another-repository.md)).
>   It forced two more: the socket authorised nobody but root
>   ([ADR-0084](decisions/0084-plugins-speak-json-lines-over-a-unix-socket.md)
>   amended), and arbitration carried a renderer the published state had no
>   slot for ([ADR-0089](decisions/0089-arbitration-carries-a-plugin-renderer.md)
>   amended).
>
> **What frozen means here**: within version 1, fields are added and never
> removed or repurposed, and a plugin ignores what it does not know. A change
> that cannot be made that way is version **2**, and the core says which
> versions it serves rather than guessing.
>
> **One half of this is still unexercised from outside**, and it is written
> down rather than glossed: **metadata**. The renderer that proved the
> arbitration half sends position, duration and transport state and nothing
> else, because title and artist live on a Plex server rather than on the
> player. If completing that forces a change, George's instruction covers it:
> *"If we need to adapt it's v2."*

## What this is, and what it is not

**It is derived, not designed.** Every field comes from something LMS, Spotify
or Bluetooth already does; nothing is here because it seemed useful.
`core/tests/test_contract_surface.py` pins that surface so this document and
`adapters/base.py` cannot drift apart in silence — which matters, because the
defaults **do not speak this protocol**. They are its source, not its
consumers (ADR-0013 as amended).

**It is not a renderer API.** A plugin may be a renderer, or it may be
something with no metadata, no transport and no claim on the audio device.
Both use the same handshake; a renderer simply declares more.

## Transport

- **Socket:** `/run/gexis/plugins.sock`, Unix domain, stream.
- **Framing:** one JSON object per line, `\n`-terminated, UTF-8. No length
  prefix, no envelope. *Noted 2026-10-12:* a line may be up to **1 MiB**; a
  longer one is dropped and logged, exactly that line, and the session goes
  on.
- **Permissions:** `root:gexis-plugins`, mode `0660`. Your user joins that
  group; running as root is not the answer.
- **Who is connecting:** *added 2026-12-16* (ADR-0199 C5). The core reads
  which systemd unit the connecting process runs in, from the socket itself,
  and a connection is the plugin its unit runs, whatever its `hello` says:
  an uploaded plugin connects only from its own
  `gexis-uploaded-<kind>@<id>.service`, and a unit a manifest names
  connects only as that plugin. A plugin the player ships may connect from
  any unit that runs no other plugin (AirPlay's adapter runs in a unit of its
  own beside the receiver's, which its manifest names). Anything else is
  refused, with the reason.
- **Direction:** the core listens, the plugin connects. A plugin may reconnect
  freely; the core treats a closed connection as the plugin being gone.
- **Ordering:** messages are processed in the order they arrive on a
  connection. Nothing is assumed about ordering *between* connections.

Every message has a `t` (type). Everything else depends on `t`.

## The handshake

**The plugin speaks first.** Its first line declares what it is:

```json
{"t": "hello", "contract": 1, "id": "plexamp", "kind": "renderer",
 "name": "Plexamp",
 "release_action": "disconnect",
 "capabilities": {
   "audio_connection": "output",
   "acquisition_events": ["playback-started"],
   "supports_artwork": true,
   "supports_sample_rate": true,
   "volume_managed": true,
   "volume_mechanism": "software_api",
   "dummy_mixer_card": null,
   "volume_over_bluealsa": false,
   "volume_handed": false,
   "sample_rate_is_source": false,
   "controls": ["play", "pause", "next", "previous", "repeat", "shuffle"]
 },
 "release_ladder": {"polite_grace": 1.0, "sigterm_grace": 2.0, "sigkill_grace": 2.0}}
```

The core answers, handing over the current value of every setting the plugin
declared:

```json
{"t": "welcome", "contract": 1, "app_level": true, "start_held": true, "settings": {"hub": "http://beszel.local:8090"}}
```

`app_level` (**added 2026-12-04, within version 1**, ADR-0193): this core
starts a renderer that declares `capabilities.app_level` at its app's level,
no louder than `start_max`. A plugin that does not see it is on an older core
and keeps its own holds (see `volume_handed`).

`start_held` (**added 2026-12-05, within version 1**, ADR-0194): this core
holds a renderer handed its level itself - for 3 s nothing it reports moves
the sound, and it is handed the level once more if it ended elsewhere - so a
plugin that declares `volume_handed` and sees `start_held` passes every
`volume` on and sets nothing back of its own. One that does not see it keeps
its own holds.

**Keys are the plugin's own**, without the `<id>.` prefix the registry stores
them under — a plugin declares `hub` and is told `hub`. It is handed them at
`welcome` because **its rows outlive its process**: somebody can change one
while it is stopped, and it has to come up on the answer rather than on its
own default.

or refuses and closes, saying why:

```json
{"t": "refused", "reason": "contract 2 is not served here"}
```

*Noted 2026-10-12:* a plugin need not wait for `welcome` before sending
events. Lines sent straight after `hello` are read, in order, once the
session is accepted; if it is refused, they are not.

### Versioning

`contract` is an integer and the plugin states the version **it** speaks. The
core accepts a version it can serve and refuses otherwise, with a reason. It
never guesses and never silently downgrades — ADR-0016's own consequence is
that *"plugins in other repositories will lag the core"*, and a plugin that
gets a quiet partial service is worse than one that gets a clear refusal.

**Within a version, fields are added and never removed or repurposed.** A
plugin ignores fields it does not know.

### `kind`

| `kind` | means | must declare |
|---|---|---|
| `renderer` | plays audio and takes part in arbitration (ADR-0010) | `capabilities`; `release_action` defaults to `disconnect`; `unit` is optional and, if given, must match the manifest's |
| `service` | anything else — a monitoring agent, a scheduled job | nothing beyond `id`, `kind` and `contract` |

**A `service` declares no capabilities and receives no arbitration.** This
split is the point of the whole exercise: if a Beszel agent cannot be
expressed as a `hello` with `kind: "service"` and nothing else, the contract
is wrong.

## Declaration fields

Taken from `Adapter` and `Capabilities` as they are. The prose for each is in
`core/src/gexis_core/adapters/base.py`, which is the authority.

| field | type | notes |
|---|---|---|
| `id` | string | The renderer id. Unique; the core refuses a duplicate |
| `unit` | string | The systemd unit whose process opens the device. The release ladder attributes a still-busy device to it (`alsa.device_held_by`) |
| `release_action` | `pause` \| `disconnect` | ADR-0010/0027 |
| `release_ladder` | object, optional | Per-renderer override. **Plexamp needs one** — its device is not free for 14 s after a polite stop ([Finding 077](findings/077-plexamp-on-gexis.md)). Keys `polite_grace`, `sigterm_grace`, `sigkill_grace`, each a number of seconds from 0 to **20**; anything else (another key, a value that is not a finite number, one above 20) refuses the `hello` (ADR-0199 C1) |
| `capabilities.audio_connection` | string | `output` for everything today (ADR-0009); in a group of players `output` reaches the group, with nothing asked of the plugin (ADR-0166) |
| `capabilities.acquisition_events` | array of strings | The *names* of what this renderer treats as taking the device, so an accountability UI has something to point at |
| `capabilities.supports_artwork` | bool | Whether it can ever supply one, not whether this track has one |
| `capabilities.supports_sample_rate` | bool | As above |
| `capabilities.volume_managed` | bool | Whether a remembered level is restored on acquisition |
| `capabilities.volume_mechanism` | `dummy_mixer` \| `software_api` | ADR-0053 |
| `capabilities.dummy_mixer_card` | string or null | Only for `dummy_mixer` |
| `capabilities.volume_over_bluealsa` | bool | ADR-0054 §1 |
| `capabilities.volume_handed` | bool, optional | **Added 2026-09-28, within version 1.** True when the level the plugin would report at a takeover is only its app's leftover. The core then *hands* it a level (the DAC's, capped by `start_max`) through `set_volume` instead of applying its report. For 3 s after it, nothing the plugin reports moves the sound or is answered; if its last report then lies more than a phone step (7 of 100) from the level playing, it is handed that level once more, and the first report within a step of a level handed in the next 6 s is taken as the app's rounding (ADR-0194). On a core whose `welcome` says `start_held` the plugin holds nothing back; on an older one it should hold back its `volume` reports from its acquisition until that `set_volume` arrives. ADR-0054 §5, as amended |
| `capabilities.app_level` | bool, optional | **Added 2026-12-04, within version 1**, only beside `volume_handed`. True when the level the plugin reports at a takeover is its app's own (the phone's), not a leftover. On a core whose `welcome` says `app_level`, the plugin sends that level with `acquire` (`app_volume`) when it has it, or as its first `volume` after, and holds nothing back: the core starts it there, no louder than `start_max`, and hands it `start_max` through `set_volume` only when the app was above it. A level above it in the next 3 s is answered the same way. ADR-0193 |
| `capabilities.sample_rate_is_source` | bool, optional | **Added 2026-10-02, within version 1.** True when the `sample_rate` (and `bit_depth`) the plugin reports is the playing file's own, not a decoder's rate for a lossy stream. Only then does the visualiser show it (ADR-0036 as amended). Absent is false |
| `capabilities.controls` | array | Subset of `play`, `pause`, `next`, `previous`, `repeat`, `shuffle`, `seek`, plus `activate`. **`seek` added 2026-10-26, within version 1** (ADR-0164): its `transport` message carries the position in seconds as `argument`; it is offered only while the plugin reports a `duration` |

## Plugin → core

```json
{"t": "acquire"}
{"t": "acquire", "app_volume": {"value": 69, "steps": 100}}
{"t": "release"}
{"t": "available", "available": true}
{"t": "metadata", "metadata": { … }}
{"t": "queue", "queue": [ … ]}
{"t": "volume", "value": 62, "steps": 100}
{"t": "row", "key": "claim_token", "state": "done", "text": "Claimed"}
{"t": "announce", "services": [{"type": "_radio-foo._tcp", "port": 8200, "txt": {"id": "abc"}}]}
{"t": "artwork", "type": "image/jpeg", "data": "<base64>"}
{"t": "software", "state": "downloading", "label": "Plexamp 4.13.2", "from": "Plex", "received": 4194304, "total": 14600000}
{"t": "library", "kind": "plex", "server": "<the server's id>", "url": "http://<address>:32400", "token": "…"}
```

- **`acquire`** — a deliberate acquisition (ADR-0010's table as amended by
  ADR-0027), not a stream starting. The core may refuse it silently: a
  renderer whose row is off does not take the device (ADR-0077).
  `app_volume`, optional, from a plugin that declares `app_level`: its
  app's level for this connection, when it already has it (ADR-0193).
- **`release`** — this renderer gave the device up with nobody taking over.
  **Safe to send at any time**: the core ignores it unless this renderer is
  currently active, which is what makes the echo of a commanded release
  harmless.
- **`available`** — whether the panel offers this renderer. **A renderer is
  available from the moment it connects**, so a plugin whose player may not
  be there (not installed yet, not started, not answering) sends
  `available: false` as soon as it knows, and `true` when the player
  answers. A plugin that reports only *changes* from a state of its own
  has to start that state at unknown, or its first `false` is never sent
  (gexis-plexamp before 2026-10-08).
- **`metadata`** — fields from `TrackMetadata`; every one optional, absent is
  absent and draws nothing. `track_id`, `title`, `artist`, `album`, `year`,
  `artwork`, `artwork_small`, `sample_rate` (Hz), `bit_depth` (bits; added 2026-10-02), `codec`, `position`, `duration`,
  `transport`, `source_type`, `shuffle`, `repeat`, `unavailable`.
  *Noted 2026-11-10:* a number that is not one, or not finite (`NaN`,
  `Infinity`), is dropped, and so is a character UTF-8 cannot encode (half
  of a surrogate pair) in the text.
- **`queue`** — only a renderer that has one (ADR-0038 §5). Others send a
  stream and no queue. *Noted 2026-10-12:* each entry of the list has the
  same fields as `metadata`, read the same way; anything but a list is no
  queue.
- **`row`** — *added 2026-10-05* ([ADR-0119](decisions/0119-plexamp-is-claimed-from-settings.md)).
  What one of the plugin's **own** settings rows is, as opposed to its value:
  `state` is `done` (with `text`, a few words - *Claimed*) or `failed` (with
  `error`, one sentence a person reads, and `text` if something still
  holds), or `null` to say nothing. `key` is the row's key without the
  plugin's prefix. Any kind of plugin may send it. The core keeps the last
  one per row in memory and publishes it on the row as `status`; it is
  never stored, and a plugin that disconnects takes its reports with it, so
  a plugin says it again after reconnecting. A core older than this logs the
  event and ignores it.
- **`software`** — *added 2026-11-03* ([ADR-0174](decisions/0174-plexamp-and-beszel-from-the-catalogue.md)).
  A plugin that downloads its maker's software itself - one whose manifest
  says what with `software` - says how that download goes, and its switch
  and setup show it as the player's own downloads are shown. `state` is
  `preparing`, `downloading`, `retrying`, `verifying`, `installing`,
  `installed` or `failed`; `label` names what (with its version), `from`
  whose it is, `received` and `total` are bytes, `attempt` and `attempts`
  count retries, `error` is one sentence a person reads. Send the last one
  again after reconnecting. A plugin whose manifest declares no `software`
  is not listened to.
- **`announce`** — *added 2026-10-12* ([ADR-0142](decisions/0142-the-player-announces-for-its-plugins.md)).
  What the plugin wants found on the local network, announced **by the
  player** through avahi under the device's own host name. **An uploaded
  plugin cannot answer mDNS itself**: its unit denies it port 5353, because a
  plugin's own responder that publishes the device's host name makes avahi
  rename the device. `services` is the plugin's whole set, at most 4; each
  replaces what was sent before, and `[]` withdraws every one of them (until
  2026-10-14 it left the second and later announced). Each service:
  `type` (`_name._tcp` or `_name._udp`, the name of lowercase letters,
  digits and `-`, starting with a letter or digit, at most 15 characters -
  `^_[a-z0-9][a-z0-9-]{0,14}\._(tcp|udp)$` - and never one of the player's
  own: `_gexis._tcp`, `_smb._tcp`, `_device-info._tcp`, `_workstation._tcp`,
  `_ssh._tcp`, `_sftp-ssh._tcp`), `port` (a whole number, 1-65535), `name`
  (text of up to 63 bytes in UTF-8, avahi's limit, so fewer characters
  outside ASCII; one of spaces only is refused; when left out or empty, the
  device's name, cut to 63 bytes if it is longer) and `txt` (an object of at
  most 20 entries, keys of 1-64 letters, digits, `.`, `_`, `-`, values
  text, each `key=value` at most 255 bytes). A message that breaks any of
  this is refused whole and logged on the device only. The announcement lasts while the plugin is connected: it goes when
  the plugin disconnects, so a plugin sends it again after reconnecting. A
  core older than this logs the event and ignores it.
- **`artwork`** — *added 2026-10-28* ([ADR-0167](decisions/0167-airplay-2-as-a-plugin.md)).
  A cover that reaches the plugin as a picture rather than an address
  (AirPlay's, from the Apple device). `type` is `image/jpeg` or `image/png`,
  `data` the picture in base64, at most 1 MiB decoded and within the line's
  1 MiB with it. The core keeps the last two per plugin, in memory, and
  serves each at `/plugins/<id>/artwork/<key>`, the key being the first 16
  hexadecimal digits of the picture's sha256: the plugin names that path as
  its `metadata`'s `artwork`, after the `artwork` event, on the same
  connection. They go when the plugin disconnects, so it sends the cover
  again after reconnecting. A cover that is not a JPEG or PNG within the
  size is refused and logged. A core older than this logs the event and
  ignores it.
- **`library`** — *added 2026-11-16, within version 1* ([ADR-0184](decisions/0184-plex-information-through-plexamps-claim.md)).
  A library the core may ask about whatever plays, lent by the plugin that
  already signs in to it. `kind` is `plex`: `server` is the Plex server's
  `clientIdentifier`, `url` its address on the **local network** (`http` or
  `https`, a scheme, a host and a port, nothing after them) and `token` a
  token for that server. `server`, `url` and `token` are all `null` when
  there is nothing to lend. Send it when the plugin starts and whenever any
  of the three changes, and again after reconnecting. The core takes it only
  from the plugin `plexamp`, refuses an address that is not on the local
  network, keeps it **in memory only** - never stored, backed up or put in
  a problem report, and never logged - and lets it go when the plugin
  disconnects. A core older than this logs the event and ignores it.

**An event a core does not know is logged on the device and ignored**, by
every core so far: nothing is sent back, so a plugin cannot learn from an
answer that a core is older (ADR-0199 C9). What a core does serve, it says
in `welcome` where that matters (`app_level`, `start_held`).

## Core → plugin

```json
{"t": "release", "id": 7}
{"t": "signal_stop", "id": 8, "force": false}
{"t": "device_freed", "id": 9}
{"t": "restart_after_release", "id": 10}
{"t": "activate", "id": 11}
{"t": "transport", "id": 12, "command": "pause", "argument": null}
{"t": "set_volume", "id": 13, "value": 62, "steps": 100}
{"t": "setting", "id": 14, "key": "hub", "value": "http://beszel.local:8090"}
{"t": "output", "id": 15, "fixed": true}
```

Each carries an `id`; the plugin answers exactly once:

```json
{"t": "ok", "id": 7, "result": true}
{"t": "error", "id": 7, "message": "…"}
```

- **`release`** is the *polite* stop through the renderer's own control
  channel. `result: true` means its API confirmed the action — **not** that
  the device is free. The core checks that separately, and for Plexamp the
  two are fourteen seconds apart.
- **`signal_stop`** is process-level escalation. `force` tells the rungs
  apart, but the core's own signal to the unit is always SIGKILL (ADR-0091),
  so no shutdown handler runs then. A plugin that must do something before it
  goes - leave a cast session its controller holds, say - does it on
  `release`, within its `polite_grace`. A plugin that has nothing to do here
  may answer `true`; the core also has the unit name and can act itself.
- **`device_freed`** and **`restart_after_release`** are the two hooks that
  exist because of measured races, not design (Findings 013 §1 and 014).
  Default: do nothing, answer `true`.
- **`output`** (**added 2026-10-11, within version 1**, ADR-0137) says
  whether the output is *Fixed* - every source at full level, the amplifier
  setting the volume. Sent once the plugin is connected and whenever Fixed is
  put in force or taken out. A renderer with a volume of its own that the
  core does not manage should hold it at full level while `fixed` is true;
  Plexamp's plugin does, and puts its level back whenever its app moves it.
  A plugin with nothing to do answers `true`; one that does not know the
  message answers `error`, and the core takes no notice.
- **`setting`** is one of the plugin's own rows being changed, under the key
  the plugin declared. **The core stores the value whether or not the plugin
  is connected**, so one that is down misses nothing: it is handed every
  current value at `welcome`.

### What a plugin may ask for

A manifest may carry **`permissions`** (ADR-0170): devices beyond the
sandbox, from a fixed list - `cec` (the TV's HDMI-CEC connection), `gpio`,
`usb`. A name the player does not know refuses the package. The person
adding the plugin is shown the list first, and the player grants exactly
those with a drop-in for the plugin's unit; an update that asks for more
asks again. *Writing a plugin*, section 3, has what each opens.

### A plugin's own settings

A manifest may carry `settings`, and those rows are merged into the registry
(ADR-0086), on the Settings page its optional **`area`** names - `audio`,
`sources`, `library` (a music library, ADR-0150), `handoff`, `display`,
`enrichment`, `device` or `system`; absent,
`renderer` → Sources and `service` → System (ADR-0086 as amended 2026-09-30).
Its switch sits under the same heading on the Plugins page. `area` places a
plugin; it grants nothing. A row may carry **`links`**, a list of
`{"label", "url"}` shown under its note on a phone (never on the panel) and
opened in a new tab (ADR-0150). **Their keys are prefixed with the plugin's id** — a plugin
declaring `enabled` is stored as `plexamp.enabled` — because two plugins
shipping the same obvious key would otherwise collide and the second would be
refused. On the wire the prefix is not used: a plugin says and hears its own
key.

**Every plugin also gets an `Enabled` toggle it did not declare**, wired to
its `unit` — because a plugin nobody can switch off is what
`docs/DEVELOPMENT.md` calls a renderer API wearing a plugin's name. `enabled`
is therefore the core's key: a plugin shipping its own is ignored and keeps
its other rows. A manifest may name an existing row instead with
`enabled_row`, which is how the three built-ins keep the keys they have always
had. **Only a plugin the player ships may** (ADR-0199 C7): a plugin's switch
is its own row, so an uploaded package that names one is refused, and one
installed before that was checked is given its own `<id>.enabled` all the
same.

A renderer's rows land in **Sources**, under a sub-heading carrying its name,
which is the shape the three built-ins already have. A service's land in
**System**, same shape. A package whose rows fail the registry's own
validation is refused at upload, with the registry's reason (ADR-0178),
checked with the *Retry* row a plugin that declares `software` gets
(`<id>.download`). One already installed that fails it (installed before a
stricter core) never stops the core: its switch and rows are left out of
Settings, the reason is logged, it runs without them (its environment file
holds none of them, and its `welcome` no settings), and the Plugins page
shows it as *Needs attention* with *Remove* for an upload (ADR-0198 F22).

**A row may hide behind another with `onlyWhen`** (ADR-0044's vocabulary), and
**it names your rows, not the core's**: the key is prefixed exactly as `key` is,
so `["enabled", true]` becomes `["<id>.enabled", true]` and means *"only when
this plugin is switched on"*. A manifest cannot make a row depend on a core
setting — that would couple it to a registry it does not ship with — and one
that tries has all its rows dropped, because the row it named does not exist.

### A row may name an environment variable

**ADR-0088.** For the case that matters most in practice: the program being
configured is not yours, will never connect to this socket, and reads its
configuration from the environment like most daemons do.

```json
{ "key": "token", "type": "text", "secret": true, "env": "TOKEN",
  "onlyWhen": ["enabled", true] }
```

- Every row with an `env` is exported to **`/run/gexis/plugins/<id>.env`**, mode
  `0600`, in systemd's `EnvironmentFile` syntax. Your unit reads it with
  `EnvironmentFile=-/run/gexis/plugins/<id>.env` — the `-` so a plugin with
  nothing set still starts.
- **The file is written before the player starts your unit**, and again whenever
  one of those values changes; the unit is then restarted **if it is enabled** —
  whatever state its process is in. Enabled means somebody asked for it to run,
  and a plugin switched on before it was configured is sitting in `failed`
  *because* the value just typed was missing. A value changed while the plugin is
  switched **off** writes the file and starts nothing.
- **At boot your unit can start before the file is there**: systemd starts it
  with the player's own process, about ten seconds before the file is written.
  From 1.20.1 the player then restarts it once, as soon as the file is written
  (ADR-0088 as amended). Up to 1.20.0 it did not, so a plugin that waits for a
  value instead of exiting kept waiting until it was switched off and on.
- **A value nobody has given writes no line at all**, so the variable is unset
  rather than empty. `false` *is* written, because a toggle that is off is a
  decision.
- Values are quoted, so spaces, `"` and `\` are safe — the case that forced it
  is an SSH public key. A value containing a newline is refused and logged, since
  no `EnvironmentFile` line can carry one.
- The variable name must match `[A-Za-z_][A-Za-z0-9_]*`. A manifest naming
  anything else is refused outright, because a credential that silently never
  reaches your process is the hardest kind of broken to find.

**The device's name** is in `/etc/gexis/device-name.env` as
`GEXIS_DEVICE_NAME`, and since 2026-10-12 its value is double-quoted, in the
same systemd form. A plugin that reads it through its unit's
`EnvironmentFile=` sees no change; one that parses the file itself has to
take the quotes and the `\` escapes off.

**This is not encryption.** The values are in the settings store and `GET
/settings` serves them to the same LAN, which
[ADR-0083](decisions/0083-a-backup-leaves-the-device.md) states outright.
`secret: true` masks a row on the panel and nothing more.

### A text row may check its value

*Added 2026-10-08.* A `text` row may carry **`pattern`**, a regular expression
the whole value must match, and **`invalid`**, the sentence shown when it does
not. A value that does not match is refused with HTTP 400 and is not stored,
so a plugin never starts on it. An empty value is still allowed: clearing a
row is not a malformed value.

### A renderer may stand in for a built-in source

*Added 2026-12-02, within version 1* ([ADR-0190](decisions/0190-spotify-soloist-as-a-plugin.md)).
A renderer's manifest may carry **`replaces`**, naming one of the player's
own sources: `spotify`, `lms`, `bluetooth` or `radio`. While the plugin is
switched on, the core keeps that source off - its unit stopped and disabled,
its adapter idle, arbitration refusing it - and its switch reads off,
greyed, with *Off while <plugin name> is on* under it. The source's own
setting is not touched: when the plugin is switched off, or is blocked from
the catalogue, the source is in force again as that setting says (a plugin
is switched off before it is removed). The built-in goes first and comes
back last, so its name on the network and the audio device are free when
the plugin starts. A service, a built-in, or any other name refuses the
package. Nothing goes over the socket for it. The source's settings that
still apply to what stands in for it show under the plugin's own heading
too, as the same setting with its one value: for `spotify`, *Starting
volume* (ADR-0190 D7). The core keeps that list; a manifest cannot add to it.

### A service may say whether it is connected

*Added 2026-10-08* ([ADR-0129](decisions/0129-a-service-says-whether-it-is-connected.md)).
A `service` manifest with **`"connection": true`** has the heading above its
rows say *Connected* (green), *Connecting* (orange) or *Not connected* (red)
while it is on. The core reads this itself, from the established TCP
connections off the device held by the user its unit runs as; the plugin
sends nothing. The heading carries it as `indicator` (`tone` `ok` / `wait` /
`bad`, and `text`), with `indicatorOf` naming the switch; it is apart from the
`status` a plugin reports (`row`, above). Honoured only for the player's own
plugins: an uploaded plugin's user is made for each run.

## Deliberately not here yet

- ~~**Who starts a plugin.**~~ **Answered for a plugin that is a unit**, which
  every plugin is today: it declares one in its manifest, the core gives it a
  switch, and the switch is `systemctl enable/disable --now`
  ([ADR-0086](decisions/0086-a-plugin-declares-itself-in-a-manifest.md) as
  amended). Its settings reach it before it starts
  ([ADR-0088](decisions/0088-a-plugins-settings-reach-its-unit-as-environment.md)).
  **Discovery is settled too**: a plugin ships `plugin.json` under
  `/usr/share/gexis/plugins/<id>/` (shipped with the player) or
  `/var/lib/gexis/plugins/<id>/current/` (uploaded), and its id must match one
  before it may connect. Connecting says a plugin is *running*, not that it exists.

  **Who puts it there is answered for uploads** by
  [ADR-0106](decisions/0106-plugins-you-install-and-update.md): a user uploads a
  package from a phone, and it runs under a unit the player writes, in a
  sandbox. [WRITING-A-PLUGIN.md](WRITING-A-PLUGIN.md) is the guide. What follows
  is the record as it stood before: **what is still open is who puts it there.** Every plugin so far arrives in
  the image ([ADR-0087](decisions/0087-the-beszel-agent-is-the-first-service-plugin.md),
  George's call), and nothing installs one on a running device: that needs a
  writable plugin directory, a checksummed download and a rule about who may
  ask. ADR-0016's lifecycle consequence survives as *installation*, not as
  *starting*.
- ~~**Arbitration for a plugin renderer.**~~ **Built**
  ([ADR-0089](decisions/0089-arbitration-carries-a-plugin-renderer.md)): a
  `renderer` that connects gets an adapter built around its session and
  registered with the supervisor, and its `acquire` and `release` reach
  arbitration the way the three built-ins' events do. Exercised by Plexamp (Finding 082) and by an uploaded
  receiver (2026-09-30).

  Three things worth knowing before writing one:

  - **Your `hello` is validated and a bad one costs you the connection**, with
    the reason on the wire. A renderer registered with wrong capabilities would
    be offered on the panel, chosen, and then fail to do what it said.
  - **The manifest owns your unit name.** You may repeat it in `hello`; you may
    not disagree with it.
  - **`signal_stop` is a command and a core-side action**, not either/or. You
    are told first, and the core then acts on your unit regardless — so
    disconnecting cannot strand the audio device, and answering `true` without
    doing anything does not fool the ladder.
- **Authentication.** The socket's permissions are the model (ADR-0084 as
  amended). Concretely: `/run/gexis/plugins.sock` is `root:gexis-plugins 0660`,
  so **your unit's user must be in the `gexis-plugins` group** or the kernel
  refuses you before you can say `hello`. Do not run as root to get around
  this — a plugin with its own unprivileged account joining that group is the
  shape this expects, and the first plugin written outside the core is what
  established it. Since 2026-12-16 the core also checks that a connection
  comes from the plugin's own unit (*Who is connecting*, under Transport).
- **Anything about themes.** ADR-0016 lists them as plugins and a theme has no
  process; Phase 25 (`ph-themes`) settles that before anything is built.
