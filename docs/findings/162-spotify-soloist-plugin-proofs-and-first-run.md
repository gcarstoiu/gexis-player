# Finding 162 — The Spotify Soloist plugin on sofapi: PipeWire in the sandbox, crash dumps stopped, the key's failures, and its first run

**Date:** 2026-12-02 (the night of 1-2 December). **For:** ADR-0190's P1-P3,
proven before building, and the plugin's first run on a player (Phase 38,
`ph-soloist`). Done without George, at his word (2026-12-01: the build in
full, its choices brought to him at the end). Nothing was heard: every play
went to a loopback, or was digital silence.

## Scope

- **Device:** sofapi as in Finding 161: Raspberry Pi 4, Debian 13, an SMSL
  USB DAC. Its core was first the Phase 37 preview (1.18.2+git36), then a
  preview of Phase 37 with ADR-0190 C8 (gexis-core 1.18.2+git42.7cb672d),
  installed after a dry run that upgraded only gexis-core and
  gexis-player. Each step began with no ALSA playback running and no
  room measurement under way.
- **The check's system PipeWire was removed first:** the 14 packages its
  install had added, the dry run read (nothing else); the user-unit masks
  removed. The base's own libpipewire, -common and libspa-0.2-modules stay,
  at the rpt5 the check's install had upgraded them to.
- **The sandbox:** P1-P3 ran under `systemd-run` with every property of
  `gexis-uploaded-renderer@` (DynamicUser, ProtectSystem=strict, PrivateTmp,
  ALSA devices only, no capabilities, UDP 5353 denied ...). The first run
  ran under that unit itself, uploaded through `POST /plugins/upload`.
- **The bundle:** PipeWire 1.4.2-1+rpt5 (Raspberry Pi OS) and WirePlumber
  0.5.8-2 with Lua 5.4.7 (Debian), from nine `.deb`s pinned by the
  archives' checksums: 5 SPA plugin folders, 10 modules, the plugin's own
  `pipewire.conf` (one sink, S32LE, no dither, 1 s suspend), 7.5 MB.
- **The account:** George's, through a copy of the check's data folder
  (key and sign-in) made on the player and never read; a test-only
  variable let the plugin run on the key Soloist held. Logs were filtered;
  no account, track or name was printed. Every copy was deleted after.
- **Not covered:** a phone pairing (George's hands), an account refused on
  go-librespot (P4), a second account, a new build arriving (the daily
  check), a build expiring, sound heard through the player's chain.

## Results

**P1, PipeWire in the sandbox.** Seeded noise from `pw-cat` on the bundle's
libraries into the bundle's sink on the spare loopback, compared sample by
sample:
- f32 and s16 at 44.1 kHz, f32 at 48 kHz, as "Spotify" at volume 1.0: no
  sample changed except each stream's last 5,334-5,504 samples, cut to zeros
  as in Finding 161's C4.
- "Spotify" at volume 0.5: unchanged, so the rule holding Soloist's stream
  at full works inside the bundle. Another name at 0.5: all 882,000 samples
  changed (the control).
- Into the player's own `output`, 10 s of digital silence: the chain ran
  behind it (the Multiroom loopback, the player's Loopback, the DAC), and
  PipeWire logged nothing.

**P2, crash dumps.** Soloist starts its handler as `soloist
--type=crashpad-handler --database=<data>/crashpad
--url=https://soloist-crashdump.spotify.com:443/`. A SIGSEGV with that folder
as Soloist makes it wrote `completed/<uuid>.dmp` and `.meta` (the upload was
refused by a hosts entry set for the test). With `<data>/crashpad` a plain
read-only file, Soloist ran as usual, no handler started, and a SIGSEGV left
nothing. Through the plugin's switch on sofapi: on, the folder and one
handler process; off, the file and none.

**P3, the key.**
- With no key, Soloist exits 1 at once ("API key setup is incomplete").
- `setup-api-key` takes any one line ("API key saved."), so a wrong key is
  only found at a login. There Spotify answers "Access denied", Soloist logs
  "login failed: make sure the API key is valid", is logged out, and keeps
  running without retrying.
- Through the plugin: a value with a space is refused by the row (HTTP 400,
  "A Spotify key is one line with no spaces."). A wrong key is handed to
  Soloist, and the row then says *Spotify refused this key*. The held key
  logged in, and the row said *Accepted by Spotify*.

**The first run.**
- Switched on, the plugin downloaded Spotify's build in about 2 s. PipeWire
  and WirePlumber came up, Soloist logged "expires in 89 days" and its
  zeroconf port, and it was logged in about 4 s after a start.
- `POST /renderer/soloist/activate`: the core's arbitration logged "soloist
  takes the device". 15 s captured from the loopback were 16-bit,
  unchanged.
- The player's state: `active` soloist, title, artist, album, cover,
  duration and position present, the controls play, pause, next, previous,
  seek, shuffle and repeat. Play, pause, next and seek (60 s exactly) worked
  through the player's API; the device was free about 1.5 s after a pause.
  Soloist giving up the device (as a phone moving away) gave "relinquish:
  soloist gave up the device".
- **The DAC went to full once.** At the first acquisition the core handed
  Soloist 29/100. Spotify's servers then set the device to the level they
  had stored for it (100, left by Finding 161's controls), the plugin
  reported it, and the core put the DAC at 360/360. Nothing was heard,
  because the sound went to the loopback, and the level was put back
  (-24.00 dB). The plugin now holds a handed level for 5 s and sets back a
  different one inside that window without reporting it. Retried with
  Spotify's stored level at 40 and the player's at 29: set back twice, the
  DAC unmoved.
- **With the Phase 37 core (no `replaces`)** the player's announcement for
  the plugin failed: avahi logged "Local name collision", because
  go-librespot already held the device's name for `_spotify-connect._tcp`.
- **With the C8 preview:**
  - at start the core logged "soloist stands in for spotify" and "go-librespot
    ... its switch says off, enforcing";
  - Spotify's switch read off with *Off while Spotify Soloist is on*, and
    writing it on was refused (409);
  - avahi resolved the device's name on Soloist's port with `CPath=/zc`.
  - Switched off, go-librespot was enabled and running again and Spotify's
    switch read its own value; switched on again, go-librespot was off again.
- The plugin's journal over the hour held its own fixed lines and
  PipeWire's, none naming an account or a track.

## What it means

- The plugin's design holds on a player as it ships. A sound server inside
  the sandbox is bit-exact. Crash dumps can be stopped there. A key's
  failure can be told, though only at a login.
- C8 is what makes it findable: with the player's own Spotify on, the
  device's name is taken and the plugin cannot be announced.
- A level handed at an acquisition has to be held against Spotify's servers,
  which restore a device's stored level after the receiver takes it. The
  built-in Spotify receiver may meet the same; not examined here.
- Still unshown: a phone pairing with it, the daily move to a new build, and
  an account refused on go-librespot.
