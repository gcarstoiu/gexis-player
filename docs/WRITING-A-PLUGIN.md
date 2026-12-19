# Writing a plugin for Gexis Player

A plugin adds something to the player that the player does not ship: a
**renderer** (a source of music, like a streaming receiver) or a **service**
(anything else that runs on the device, like a monitoring agent). This guide
takes you from an empty folder to a plugin installed from a phone, and to
listing it in the plugin catalogue.

- **The protocol** a plugin speaks is [PLUGIN-CONTRACT.md](PLUGIN-CONTRACT.md).
  This guide shows how to use it; the contract is the reference.
- **Why it works the way it does:** [ADR-0106](decisions/0106-plugins-you-install-and-update.md)
  (uploads and the sandbox), [ADR-0086](decisions/0086-a-plugin-declares-itself-in-a-manifest.md)
  (the manifest), [ADR-0088](decisions/0088-a-plugins-settings-reach-its-unit-as-environment.md)
  (settings as environment).
- **Two working examples** are in
  [gexis-sample-plugins](https://github.com/gcarstoiu/gexis-sample-plugins):
  `hello/` (a service) and `tone/` (a renderer that plays a tone), each
  published as the plugin catalogue lists a plugin.

**A plugin you upload, or install from the plugin catalogue, is not part of
Gexis Player.** The person who installs it
is told so, and that it runs at their own risk and responsibility. What the
player guarantees is the sandbox it runs in, described below.

---

## 1. What a plugin is

A `.tar.gz` package with, at its **top level**:

```
plugin.json      what the plugin is (required)
mark.png         its mark, shown on the panel (optional, square, 256 px or more)
<your files>     the program and whatever it needs
```

The player unpacks it into `/var/lib/gexis/plugins/<id>/<version>/`, and
starts the command `plugin.json` names **from inside that folder**, under a
systemd unit the player writes for it. You never write a unit: a package that
brings one is refused.

## 2. The manifest: `plugin.json`

```json
{
  "id": "hello",
  "name": "Hello (sample)",
  "kind": "service",
  "version": "0.1.0",
  "run": "hello.py"
}
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Lowercase letters, digits and `-`, starting with a letter, 2-31 characters. It is the folder, the prefix of your settings, and a URL part. It may not be one of the player's own (`lms`, `spotify`, `bluetooth`, `airplay`, `roon`, …) |
| `name` | yes | What people see |
| `kind` | yes | `renderer` or `service` |
| `version` | yes | Letters, digits and `. + ~ -`, up to 40 characters, starting with a letter or digit, and not `current` (the player's name for the version in use). Uploading a different version updates the plugin; the same version again is refused. Shown on your plugin's switch in Settings → Plugins |
| `run` | yes | The command to start, **relative to the package**. An **aarch64** program (the Pi 4 on a 64-bit system) or a script with a `#!` line |
| `area` | no | The Settings page your plugin belongs on: `audio`, `sources`, `library` (a music library, as the Lyrion server), `handoff`, `display`, `enrichment`, `device` or `system`. Absent: `sources` for a renderer, `system` for a service. It places your plugin; it does not change what it may do |
| `label` | no | A renderer's status line for the moOde-compatible metadata file (`"Radio Foo Active"` style) |
| `accent` | no | A CSS colour for the panel's accent when your renderer plays |
| `status` | no | The waiting screen's second line under your mark (`"Ready"`, `"Pairable"`) |
| `summary` | no | One line on what it is. The player's own plugins show it in setup's Plugins step; an uploaded plugin arrives after setup, so it is not shown there |
| `tag` | no | A few words beside its name on its switch in Settings, 24 characters at most - the player's AirPlay says *Limited testing* |
| `connection` | no | For a `service` that connects somewhere off this device: the heading above its rows then says *Connected*, *Connecting* or *Not connected*, read from the connections its running process holds |
| `software` | no | What it downloads itself, from its maker, when it starts - `"Plexamp"`, 40 characters at most. Its switch then shows that download as the player's own are shown, from the `software` messages it sends (PLUGIN-CONTRACT.md); Retry under a failed one restarts the plugin |
| `port` | no | A web page of its own on this device, by port number: its switch then says *Open http://<name>.local:<port>* (the Beszel hub's is 8095; 8090 and 8091 are the player's) |
| `settings` | no | Rows for **Settings**, below. A row the settings registry would refuse (a number with no `min` and `max`, a choice with no options, a key twice, a `download` row beside `software` (its Retry row's key), an `onlyWhen` naming a key you do not have) refuses the package, with the reason. One installed before a stricter player still runs, without its rows, and shows *Needs attention* on the Plugins page |
| `permissions` | no | What it needs beyond the sandbox (section 3): a list of `cec`, `gpio`, `usb`. The person adding it is told, and the player grants exactly those. Absent: none |
| `replaces` | no | A **renderer** that stands in for one of the player's own sources: `spotify`, `lms`, `bluetooth` or `radio` (ADR-0190). While your plugin is switched on, that source is off and its switch reads *Off while <your name> is on*; switched off or removed, the source comes back as its own switch says. The source's settings that still apply show under your plugin's heading too, as the same setting (for `spotify`, *Starting volume*). Spotify Soloist's plugin names `spotify`. Anything else refuses the package |

**Not allowed:** `unit` (the player writes it), `enabled_row` (your switch is
your own, `<id>.enabled`, which the player makes), paths that point outside the
package (`..`, absolute paths, links out), devices or pipes in the archive.

## 3. Where it runs: the sandbox

Every uploaded plugin runs under `gexis-uploaded-<kind>@<id>.service`:

| | |
|---|---|
| **User** | A temporary user made for each run - never root, never `pi` |
| **Can write** | Only its own data folder, `$STATE_DIRECTORY` (also `$GEXIS_PLUGIN_DATA`, and `$HOME`), kept across restarts and versions and deleted with the plugin; software it downloads there can run from there; `$HOME/.cache` is left out of backups. Plus its own `/tmp` |
| **Can read** | The system, read-only. **Not** `/home` |
| **Devices** | A **renderer** gets the sound cards (and the basics every program has, like `/dev/null`); a **service** gets no devices beyond those basics. More only as its `permissions` ask, below |
| **Network** | Open, but for `127.0.0.2`, where the player's audio chain takes its orders. `127.0.0.1` is open, the player's own API included. While the player's setup network is up, nothing from it reaches your plugin (ADR-0198) |
| **Processes** | Its own only: other users' processes are out of sight (`ProtectProc=invisible`) |
| **The player** | The plugin socket, `$GEXIS_PLUGIN_SOCKET` (`/run/gexis/plugins.sock`) |
| **Limits** | 1 GB of memory (past it, the kernel ends your plugin and it restarts), 1.5 CPU cores, 128 tasks |
| **Restart** | After it exits with an error: a **renderer** 1 s later, at most 20 starts in 60 s (it is killed whenever it does not let go, and must come back quickly); a **service** 3 s later. A plugin switched on but missing its package (restored from a backup without it) is not retried; it starts when the package is uploaded. When the player starts, any plugin switched on and not running is started |
| **mDNS** | **Port 5353 is closed to your plugin**: an mDNS responder of its own cannot answer. To be found on the network, send `announce` and the player publishes your service under the device's own name (see the contract, ADR-0142). A responder that published the device's host name made avahi rename the device (`name-2.local`), and every link to the player broke |

Your process starts **in its package folder** (`current/`), so relative paths
to your own files work.

**Asking for more** (ADR-0170). A plugin that needs a device names it in its
manifest's `permissions`; the notice before it is added lists each, and the
player grants exactly those with a drop-in for its unit, written at every
start of the player (an update that asks for more asks again):

| Permission | What it opens | Groups it joins |
|---|---|---|
| `cec` | The TV's HDMI-CEC connection, `/dev/cec*` | `video` |
| `gpio` | `/dev/gpiochip*`, `/dev/gpiomem`; I²C, SPI and IR receivers (`/dev/i2c-*`, `/dev/spidev*`, `/dev/lirc*`) once their buses are on, which the player does not do | `gpio`, `i2c`, `spi`, `video` |
| `usb` | USB devices (`/dev/bus/usb`, for libusb), HID (`/dev/hidraw*`), USB serial ports | `gexis-usb` (the player's own, which nothing else is in), `dialout` |

Nothing else of the sandbox changes. Driving the player itself needs no
permission: its HTTP API (D-pad keys, transport, volume) is open to anything
on the network, a plugin included.

Things that follow from this:

- **Keep state in `$STATE_DIRECTORY`**, never beside your program: the package
  folder is replaced on an update.
- **A program that expects `$HOME`** should be given one there:
  `export HOME=$STATE_DIRECTORY`.
- **A program that wants a config file** writes it into `$STATE_DIRECTORY`
  at start. The sample renderer's
  [`tone.py`](https://github.com/gcarstoiu/gexis-sample-plugins/blob/main/tone/tone.py)
  shows the shape.

## 4. Talking to the player

Connect to the socket, send one JSON object per line, read one per line. The
plugin speaks first:

```python
import json, os, socket

conn = socket.socket(socket.AF_UNIX)
conn.connect(os.environ["GEXIS_PLUGIN_SOCKET"])
stream = conn.makefile("rw")

def send(message):
    stream.write(json.dumps(message) + "\n")
    stream.flush()

send({"t": "hello", "contract": 1, "id": "hello", "kind": "service",
      "name": "Hello (sample)", "unit": "gexis-uploaded-service@hello.service"})
welcome = json.loads(stream.readline())   # {"t": "welcome", "contract": 1, "settings": {...}}
```

- **`unit`** is optional in `hello`; if you give it, it must be
  `gexis-uploaded-<kind>@<id>.service`, the one the player gave you.
- **`welcome.settings`** holds the current value of each of your settings, by
  your own key (without the `<id>.` prefix). A `refused` instead of `welcome`
  closes the connection and says why.

**A service needs nothing else.** It can stay connected, or not connect at all
- the switch in Settings starts and stops its unit either way.

## 5. A renderer

A renderer plays music through the player's DAC and takes part in
**arbitration**: only one source plays at a time, and the newest deliberate
choice wins. Its `hello` says what it can do:

```json
{"t": "hello", "contract": 1, "id": "tone", "kind": "renderer", "name": "Tone (sample)",
 "release_action": "disconnect",
 "capabilities": {
   "audio_connection": "output",
   "acquisition_events": ["activate"],
   "supports_artwork": false,
   "supports_sample_rate": false,
   "volume_managed": false,
   "volume_mechanism": "software_api",
   "dummy_mixer_card": null,
   "volume_over_bluealsa": false,
   "controls": ["activate", "pause"]
 }}
```

**Play to the ALSA device `output`**, always - never to a card by number. The
player defines `output` and routes it to whichever DAC the user chose, with the
level meter tapped from it - and, with the equaliser on, through the
equaliser first (ADR-0162), so a plugin is equalised like every other source
without doing anything. Open it at your stream's own rate, in an integer
format (S16, S24 or S32): the equaliser follows them. Float is refused with
the equaliser on, as under software volume, so a plugin that prefers it
falls back to an integer format. In a group of players (ADR-0166) `output` goes
to the group's loopback instead, and your renderer plays in every room of
the group with nothing more to do; the same integer formats apply, and
releasing must still close `output`. A renderer that hands its volume over
moves the whole group when its own app's slider moves.

**The four messages that matter:**

| When | You send / receive | Do |
|---|---|---|
| Your user starts playing | send `{"t": "acquire"}` | Before you open `output`. The core stops whoever had the device first |
| You stop with nobody taking over | send `{"t": "release"}` | Safe to send any time |
| Another source takes over | receive `{"t": "release", "id": n}` | Pause - keep your place - **close `output`**, answer `{"t": "ok", "id": n, "result": true}` |
| The panel's source button | receive `{"t": "activate", "id": n}` | Start playing if you can (then `acquire`), answer `ok` |

Every message from the player carries an `id` and wants **exactly one** answer,
`ok` or `error`. Answer `true` to the ones you have nothing to do for
(`device_freed`, `restart_after_release`, `signal_stop`).

**If you do not let go**, the player kills your unit - **every process in it**,
with SIGKILL - and systemd starts it again 1 s later. The player checks whether
any of your unit's processes still has the card open, not only the first one,
so a helper process holding it counts. Let go promptly and it never needs to.

**What the panel shows** comes from `{"t": "metadata", "metadata": {...}}`:
`title`, `artist`, `album`, `artwork` (a URL), `position` and `duration`
(seconds), `transport` (`playing`, `paused`, `stopped`), and more in the
contract. Send what you know; absent fields draw nothing. A cover you hold as
a picture rather than an address goes in an `artwork` event first; the
player serves it, and your `artwork` names the path it is served at
(`/plugins/<id>/artwork/<key>`, the contract says how the key is made).

**A library to lend.** The Plexamp plugin sends a `library` event: the Plex
server Plexamp plays from, its address on the local network and that
server's token. The player then asks that library about whatever plays,
ahead of the internet's sources, and keeps the token in memory only
(ADR-0184). Only the plugin with the id `plexamp` is listened to for now.

**Volume.** With `volume_mechanism: "software_api"`, report your level with
`{"t": "volume", "value": 62, "steps": 100}` and apply `set_volume` when told.
The player keeps the DAC's own level separately; read ADR-0053 and ADR-0054
before you decide how yours behaves.

**Fixed output.** The core tells you whether the output is *Fixed* with
`{"t": "output", "fixed": true}` (answer `true`). If your renderer has a
volume of its own that the core does not manage, hold it at full level while
`fixed` is true - otherwise its slider would still lower the sound on a
player whose owner set the level on the amplifier (ADR-0137).

The sample renderer,
[`tone/`](https://github.com/gcarstoiu/gexis-sample-plugins/tree/main/tone),
is a complete renderer in about a hundred lines of Python: it plays a
generated tone through `output` when the panel's button is pressed, and stops
when another source takes over.

### What a real renderer taught us

The first streaming receiver packaged as an uploaded plugin (2026-09-30) took
six test rounds to hand over cleanly. Each of these cost one:

- **Send `acquire` however playback starts.** A receiver usually has more than
  one way to start sound - streaming, playing from its own cache, resuming a
  pause. Ours noticed the first and not the second, so a cached track retried
  a busy card for six seconds and never asked the player for it.
- **On `release`, pause; do not stop.** A stop can throw away the position,
  and the next play starts the track from the beginning. Pause, close the
  card, and keep your place.
- **Do not start playing because you were handed the card.** `device_freed`
  tells you the card is free, not that anyone wants sound. If your controller
  (a phone app, say) sent you its session paused, starting it anyway leaves the
  two disagreeing, and the controller's next command - a seek - can put it
  back to paused. Play when your controller or `activate` says play.
- **A kill takes all of you.** Receiver and adapter are one unit, so a kill
  restarts both; the source is gone for about four seconds and comes back
  without its state. Keep what must survive in `$STATE_DIRECTORY`, and let
  your controller's session carry the position - if the session survives
  (next point).
- **Leave a cast session yourself before you let go** (2026-10-28). A
  receiver that a phone app controls through the app's own servers - a cast
  session - must end that session when another source takes over. Left to the
  player's kill, it never ends: the app stays attached to a receiver that is
  gone, so its next play pauses the phone's own player and goes nowhere, and
  nothing sounds anywhere. Worse, the session left open can break the app
  itself: in our test it stayed silent everywhere - over Bluetooth, even
  on the phone's own speaker - until its user signed out and in again. The
  player always kills with SIGKILL, so no
  shutdown code of yours runs then. On `release`, have your receiver leave
  its session - many do so on SIGTERM - and close the card, and declare a
  `polite_grace` long enough for both, so the player waits instead of
  killing.
- **A clean exit is not restarted.** Your unit is `Restart=on-failure`. If
  you end your receiver yourself, start it again from your own run script;
  exiting with 0 leaves the source down until the player restarts.
- **Read `device-name.env` as systemd's format, and write JSON with a JSON
  library** (2026-10-28). The name is double-quoted there, with `\` and `"`
  escaped (the contract, *A row may name an environment variable*). A plugin that took the value as it
  stands pasted the quotes into its `announce` message, which no longer
  parsed: the player announced nothing, and the receiver ran with no phone
  able to find it.
- **Your caches count against your memory.** 1 GB is everything your unit
  holds, including in-memory caches. A receiver measured at 380-410 MB before
  its track cache filled reached 507 MB; a cache allowed 512 MB of its own
  would take it close to the limit. Size caches for the cap.
- **Test the handover both ways, from paused and from playing.** Most of the
  above only showed when the other source took over from a paused session, or
  when the phone took the music away.

## 6. Settings

A plugin can add rows to **Settings**. They appear on the page your `area`
names (Sources for a renderer, System for a service, if you give none), under
your name. Your switch sits under the same heading on the Plugins page:

```json
"settings": [
  {"key": "server", "type": "text", "label": "Server", "note": "Where to connect.",
   "placeholder": "http://example:8000", "default": null, "env": "SERVER"},
  {"key": "token", "type": "text", "label": "Token", "secret": true,
   "default": null, "env": "TOKEN"}
]
```

- **You read them two ways.** At `welcome`, by your own key, and on
  `{"t": "setting", "key": ..., "value": ...}` when one changes while you run.
  **Or** as environment variables: a row with `env` is exported to your unit's
  environment, and your unit is restarted when it changes. The second is the
  way to configure a program that does not speak the protocol.
- **Types** are the player's own row types (`text`, `toggle`, `choice` with
  `options`, and others); see ADR-0044 and `core/src/gexis_core/settings_registry.json`
  for their vocabulary.
- **`secret: true`** masks a value on the screen. It is **not** encryption: the
  settings are readable on the local network.
- **`pattern` and `invalid`** check a `text` row before it is saved. `pattern`
  is a regular expression the whole value must match; a value that does not
  is refused and `invalid` is shown, so say there what the value should look
  like. Beszel's *Hub public key* uses it, because a pasted value that is not a
  key stops the agent at every start.
- **Every plugin gets an on/off switch** it did not declare. An uploaded plugin
  arrives **off**.

## 7. Package, install, update, remove

**Package** from inside your folder, so `plugin.json` is at the top:

```sh
tar -czf hello-0.1.0.tar.gz plugin.json hello.py mark.png
```

**Install** from a phone or computer: **Settings → Plugins → Upload a plugin**,
choose the file, confirm the notice. The player checks the package before
writing anything, and says why if it refuses. It restarts itself once to show
the new plugin, which arrives **switched off**.

The checks, so you can pass them first time:

- `plugin.json` at the top, readable JSON of at most 64 KB, with `id`,
  `name`, `kind`, `version`, `run`, and no `unit` or `enabled_row`;
- `run` is in the package and is an aarch64 program or a `#!` script;
- no path or link escapes the package;
- no path in it twice with different contents, and none inside a link;
- under 200 MB, and under 600 MB unpacked;
- the whole archive reads to its end: one damaged or cut short on the way
  (its gzip check fails) is refused as such.

One package is added at a time: another sent while one is being added is
refused until that one is done.

**Update** by uploading a package with a different `version`. The version
before it is kept on the device for one step back; your data folder is kept.

**Remove** from the plugin's row (switch it off first). Its package goes;
with *Keep its settings and sign-in* on (as it comes), its data folder and
its settings stay for when it is added again, and with it off they are
deleted too.

**Backups** keep your plugin's settings and data, not its package, and not
`.cache` in its data folder (`$HOME/.cache`): put there what it downloads or
can build again, so a backup stays small. Only
files and folders in the data folder go in: a link, a pipe or a device there
(a venv's `lib64 -> lib`, a FIFO) is left out of the backup, so make it
again at start if the plugin needs it. A restore refuses the whole backup
if a link in the data folder lies on the path of anything it would write.
Your plugin is stopped while a restore puts its data back, so its own
SQLite or other open files cannot write over what was restored; the
restart after the restore starts it again. After a restore, an uploaded
plugin is listed as needing to be uploaded again; one from the catalogue is
installed from it again (section 8).

## 8. Listing it in the plugin catalogue

Listed, a plugin can be added from **Settings → Plugins → Add plugins**
on every player it suits, on the screen as well as a phone, with no file to
hand around. The catalogue is
[gcarstoiu/gexis-plugins](https://github.com/gcarstoiu/gexis-plugins); its
README is the full guide. In short:

- **Publish** the plugin's source in a public GitHub repository, and each
  version's `.tar.gz` on a release of it. Build the archive the same way
  every time (the samples' `package.sh` does), so its SHA-256 can be checked
  against the tag.
- **Open a pull request** on the catalogue adding `plugins/<id>.json`: what
  the plugin is, and per version its URL, SHA-256, size, the contract it
  speaks, the lowest player release it needs and the `permissions` its
  manifest asks for. One plugin per pull request; say what each permission
  is used for.
- **Its check** downloads the archive, compares its size and SHA-256, and
  runs the player's own upload check on it (section 7). **A person then
  reads** the source at that tag before it is merged and published.
- **A new version** is a new pull request, added after the listed ones;
  a listed version never changes. Players offer it as *Update to …* on the
  plugin's row; nothing updates by itself.

A player installs a listed plugin as an upload: the same checks, the same
folder and sandbox, and it arrives switched off; its row says *From the
plugin catalogue*. A plugin can be **withdrawn** (no longer offered; players
that have it keep it) or, if it is found to do harm, **blocked** (switched
off on every player that has it). Either way the reason is shown.

## 9. When something does not work

On the device (`ssh pi@<name>.local`):

```sh
journalctl -u gexis-uploaded-service@hello -f     # your plugin's own output
journalctl -u gexis-core | grep -i hello          # what the player made of it
systemctl status gexis-uploaded-service@hello
sudo ls -la /var/lib/gexis/plugins/hello/         # versions and `current`
```

- **`status=127`** or a shell error on start: your `run` script failed before
  your program - read its first lines of output.
- **`Permission denied` on the socket**: the unit is not one of the player's
  (you started it by hand as another user). Use the switch in Settings.
- **`refused`, *<id> connects from gexis-uploaded-…, not …***: the player
  takes your plugin's connection only from its own unit, so a copy started
  by hand from a shell is refused, even as `pi` (from 2026-12-16). Use the
  switch in Settings.
- **`Read-only file system`**: you wrote outside `$STATE_DIRECTORY`.
- **No sound from a renderer**: you opened a card by number or `default`
  instead of `output`, or you did not send `acquire` first.

The sample service,
[`hello/hello.py`](https://github.com/gcarstoiu/gexis-sample-plugins/blob/main/hello/hello.py),
prints what the sandbox allows and refuses when it starts, which is a quick
way to see the environment for yourself.
