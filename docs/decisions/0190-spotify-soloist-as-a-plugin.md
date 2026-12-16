# ADR-0190 — Spotify's own receiver, Soloist, as a plugin that takes Spotify over

**Status:** **Accepted** 2026-12-01 (George approved C1-C10). D1-D5 decided
by George the same day; C1-C10 are Claude's; P1-P4 to be proven before
building. George asked for the build to be done in full without him, the
choices made on the way collected for his validation at the end (see
*Decided while building*). George tried it on 2026-12-02 (*Found when George
tried it*: B14, plugin 0.1.2) and confirmed both fixes the same day. He
validated B1-B14 and confirmed the two settings for ADR-0022 the same day.
The core's part goes out as 1.19.0, ahead of Phase 37, which moves to
1.20.0 (Claude's recommendation, George's word). B15 (plugin 0.1.3) the
same day, for a stutter left with room correction on; D6-D7 the same day
(*Decided after George's try*); D6 seen and closed, and B16 (plugin
0.1.4, a raise at the start undone), the same evening; D7 built the same
evening and confirmed by George on 2026-12-03 (1.19.1). Phase 38
(`ph-soloist`).
**Amended by:** [ADR-0193](0193-a-source-starts-at-its-apps-level-no-louder-than-the-starting-volume.md) (2026-12-04): C3's level at a takeover is the app's, capped; the plugin's own holds (B8, B16) give way to the core's. [ADR-0194](0194-at-a-takeover-the-level-playing-leads-and-the-app-is-told.md) (2026-12-05): the level playing leads, held by the core; the plugin holds nothing. *Amended 2026-12-06* below: D8 (George) a release lets go of the app, reversing C4's pause; B17 a takeover from a playing source no longer silent; B18 the sink's period pinned (the stutter; closed for now by George the same day); B19 after D8 a takeover from a playing source waited for the output, the plugin asking on the sink's error (0.1.8; confirmed by George the same day). *Amended 2026-12-16* below: D9 (George) Soloist takes the player when chosen in the app, as the player's own Spotify does.
**Builds on:** [Finding 161](../findings/161-spotify-soloist-on-sofapi.md)
(Soloist on sofapi). **Relates to:**
[ADR-0093](0093-we-do-not-build-or-patch-the-renderers.md) (the
renderers not built or patched here), [ADR-0054](0054-one-curve-and-the-renderers-own-number.md)
(one volume curve, the renderer's own number),
[ADR-0106](0106-plugins-you-install-and-update.md) (uploaded plugins and
their sandbox), [ADR-0142](0142-the-player-announces-for-its-plugins.md)
(the player announces for its plugins),
[ADR-0174](0174-plexamp-and-beszel-from-the-catalogue.md) (a plugin that
downloads its maker's software).

## Context

Spotify refuses, account by account, the key request that go-librespot and
every other independent Connect receiver use (go-librespot #279, closed as
Spotify-side). A refused account pairs with the player, then skips every
track; nothing on the player can change that (ADR-0093). Spotify Soloist is
Spotify's own Connect receiver for Linux: closed source, started with a key
each user generates on Spotify's developer site with a Premium account,
builds that expire 90 days after they are built, PipeWire or PulseAudio
only.

Finding 161 ran it on sofapi beside the player:
- it runs (about 5 % of a core, 110 MB);
- it pairs once avahi announces it, since its own mDNS is not heard beside
  avahi;
- it hands lossless 16- and 24-bit audio untouched to a private PipeWire,
  with normalisation off through each account's prefs;
- its control and events are enough for arbitration.

It did not show that an account refused on go-librespot plays through it:
none was at hand.

## Decisions (George, 2026-12-01)

- **D1, a plugin, added by the user.** Soloist comes as a plugin that users
  add when Spotify through go-librespot stops working for them. It is not
  part of the player as it ships.
- **D2, it takes Spotify over while on.** Switching the plugin on switches
  the player's own Spotify (go-librespot) off, and Soloist appears in the
  Spotify app under the player's name. Switching it off brings the player's
  own back. The app shows one device for the player, never two.
- **D3, Soloist kept current by the plugin.** The plugin downloads Spotify's
  newest build when it is added and checks for a newer one once a day. It
  switches over only while nothing plays, and keeps the build before for a
  step back. Spotify publishes builds several times a week at one address
  with no versions or checksums, so a reviewed pin (ADR-0174's way) would be
  gone within days.
- **D4, the key in a masked settings row.** A *Spotify key* row in the
  plugin's settings, with a link to Spotify's page and short steps (on a
  phone). The plugin checks the key when it is saved, and the row says when
  Spotify refuses it. With no key, the player does not appear in the
  Spotify app as Soloist, and the row says why.
- **D5, crash reports the user's choice.** Soloist's crash reporter uploads
  memory dumps to Spotify and has no switch. The plugin gets one, *Send
  crash reports to Spotify*, off as it comes; off, no dump leaves the
  player.

## Claude's choices (approved 2026-12-01)

- **C1, the package.** A catalogue plugin, id `soloist`, kind `renderer`,
  `software` "Spotify Soloist". The package holds the plugin's own code and
  no Spotify software:
  - the builds go into its data folder's `.cache`, so backups leave them
    out;
  - each build's version, build date and SHA-256 are recorded;
  - a build past its 90 days is never started; the row says so and
    *Retry* fetches again.
- **C2, the sound.** A PipeWire and WirePlumber private to the plugin,
  carried in its package (Debian trixie's aarch64 builds, run from the
  package folder with their paths set by environment):
  - one ALSA sink on the player's `output`, so room correction, the
    equaliser and groups apply as to every source
    ([ADR-0166](0166-multiroom-for-every-source.md));
  - 44.1 and 48 kHz, no dither, the device suspended 1 s after a pause;
  - the "Spotify" stream held at volume 1.0.

  The image stays as it is. Proven first (P1); if it cannot run in the
  sandbox, the alternative (PipeWire in the image, switched off) comes
  back to George.
- **C3, volume (ADR-0054).** The plugin reports Soloist's own number from
  its `volume_changed` events, with `volume_mechanism: software_api` and
  `volume_handed: true`. The core's `set_volume` becomes `soloist ctl
  volume`. The app's slider then moves the player's level, and the samples
  stay untouched.
- **C4, arbitration.** A `playback_changed` to playing acquires.
  `release_action: pause` (`ctl pause`; the device is free about 1.2 s
  later). Controls: play, pause, next, previous, seek, shuffle, repeat,
  activate. Pressing play on it in the app takes the device back, as with
  the other receivers.
- **C5, being found.** After each start the plugin reads Soloist's zeroconf
  port and sends `announce` (ADR-0142): `_spotify-connect._tcp`, TXT
  `VERSION=1.0` and `CPath=/zc`, under the device's own name. Port 5353 is
  closed to plugins, so Soloist's own responder stays silent.
- **C6, normalisation off, lossless on.** Written into Soloist's global
  prefs before its first start. They are also written into each account's
  prefs after that account's first login, with Soloist stopped and started
  once while nothing plays. Soloist drops the global setting at a login.
- **C7, metadata.** Title, artist, album, artwork and position from
  `playback_state` go to the core as any renderer's do; the plugin logs no
  names. The source rate and bit depth are not reported: `soloist ctl now`
  shows neither.
- **C8, D2 in the core.** A plugin cannot switch the player's own Spotify off
  from its sandbox. A manifest field **`replaces`** (here `"spotify"`) is
  added within contract version 1:
  - while such a plugin is on, the core keeps that built-in off and names
    it so on its row;
  - when the plugin is switched off or removed, the core restores the
    built-in's own switch as it was.

  Only a built-in the plugin's kind can stand in for may be named; the
  catalogue's review checks it.
- **C9, the key (D4).** The row is `soloist.key`, text, `secret: true`,
  reaching the unit as environment
  ([ADR-0088](0088-a-plugins-settings-reach-its-unit-as-environment.md)). At start the plugin passes it
  to `soloist setup-api-key` on standard input, so it is never on a command
  line. What the row can say depends on how Soloist reports a missing,
  wrong or revoked key (P3).
- **C10, the documents.** The plugin manual and the FAQ entry on Spotify's
  refusal name the plugin and keep the cause plain: it comes from Spotify,
  and no player update can change it.
  - Nothing public says Soloist plays an account that go-librespot is
    refused for until P4 shows it.
  - Settings for ADR-0022, proposed for George to confirm: *Spotify key*
    [N] and *Send crash reports to Spotify* [N]; normalisation off and
    lossless [H]. Confirmed by George on 2026-12-02 and appended there.

## To prove before building

- **P1, PipeWire in the sandbox.** PipeWire carried in the package runs
  inside the uploaded-plugin sandbox (a temporary user, the system
  read-only, the sound cards) and is bit-exact into `output` on sofapi.
- **P2, crash reports stopped.** A way that holds inside the sandbox to
  stop the dumps leaving the player, and to let them when the switch is on.
- **P3, the key's failures.** What Soloist does with no key, a wrong key and
  a revoked one, so the row can say which.
- **P4, a refused account.** An account Spotify refuses on go-librespot
  plays through Soloist, when one is at hand. Until then, what the plugin
  is known to give is lossless Spotify where go-librespot plays at 320
  kbit/s.

## Consequences

- Users need a Premium account and a key from Spotify's developer site, a
  step outside the player that the row has to make plain.
- The player runs Spotify's builds as Spotify publishes them, unreviewed
  here (D3). A build Spotify breaks reaches players within a day; the
  build kept for a step back is the remedy.
- The core gains `replaces` (C8), the plugin contract a field within
  version 1, and the catalogue a check for it.
- The first plugin to carry its own sound server; its cost (Finding 161:
  about 1 % of a core, 23 MB) comes on top of Soloist's.
- Untested so far: groups (through `output` they should follow ADR-0166),
  48 kHz podcasts, the hand-over to a phone, a second account, a build
  expiring while it plays.

## Proven (2026-12-02, Finding 162)

P1, P2 and P3 hold on sofapi under the uploaded-plugin sandbox. P4 is still
open: no refused account was at hand.

## Decided while building (Claude; validated by George 2026-12-02)

- **B1, the check's system PipeWire removed from sofapi** before P1 (the 14
  packages its install added, nothing else), so the bundle was proven on a
  player without one. The base's libpipewire, -common and
  libspa-0.2-modules stay at the rpt5 that install brought.
- **B2, the bundle's sources** (C2): Raspberry Pi OS trixie's PipeWire
  1.4.2-1+rpt5, what the base would install, and Debian's WirePlumber
  0.5.8-2 and Lua 5.4.7, pinned by the archives' own checksums. Only 5 SPA
  plugin folders and 10 modules; the plugin's own `pipewire.conf` (no
  udev, no D-Bus, no realtime module, one sink); 7.5 MB, no links.
- **B3, crash reports off** (D5) is `<data>/crashpad` as a plain read-only
  file, any dumps already written deleted; on, the file removed (P2).
- **B4, the key** (D4): its shape is checked when saved - one line, no
  spaces, at most 4,096 characters, Soloist's own rule, as the row's
  `pattern`. What Spotify thinks of it is only known at the first login
  (P3), and the row then says *Accepted by Spotify* or *Spotify refused
  this key*. "Checked when saved" in D4 can be the shape only.
- **B5, two test-only variables**, set by hand in the plugin's unit and
  never settings: `SOLOIST_OUTPUT` (the sink on a loopback, for silent
  tests) and `SOLOIST_TEST_HELD_KEY` (run on a key Soloist already holds),
  so George's key was never typed by anyone but him.
- **B6, `replaces`** takes any of the four built-in sources (lms, spotify,
  bluetooth, radio), for an added renderer only; tried with Spotify only.
  The built-in's switch is held by the registry's existing `restrict`
  (ADR-0155's mechanism), so its stored value is never written.
- **B7, the plugin's face:** id `soloist`, name *Spotify Soloist*, the
  Spotify icon the player's own Spotify source already uses
  (THIRD-PARTY.md), and the built-in's label, accent and waiting line.
- **B8, a handed level held for 5 s** against the level Spotify's servers
  restore for the device (found on sofapi: without it the DAC went to full
  at an acquisition; Finding 162). 1 s since B16.
- **B9, nothing of Soloist's own output is logged**; the plugin logs fixed
  phrases for the lines it acts on (zeroconf port, login, a refused key,
  expiry), since everything else can carry an account or a track.
- **B10, an account's prefs** are looked at 5 s and 60 s after its login,
  and Soloist is restarted for them only once nothing has played for 30 s.
  An account's first session may therefore be normalised until a pause,
  rather than interrupted.
- **B11, where things live:** Soloist's data (key, sign-in, prefs) in the
  plugin's folder, so in backups; its audio cache (at most 200 MB) and
  Spotify's builds in `.cache`, left out.
- **B12, the daily check** starts an hour after the plugin, and also fetches
  when the current build has 7 days or fewer left. A new build that ends
  within 60 s of its start is replaced by the one before.
- **B13, sofapi left for George:** the plugin installed and off (his
  Spotify as before), its key row empty and its folder fresh; the check's
  test install (user, folders, unit, hosts entry, its copy of the key)
  removed; the core on the C8 preview.

## Found when George tried it (2026-12-02)

George set his key on sofapi and played. It works. He reported two things:

- **A very short stutter at every skip and seek.** This was not the plugin.
  sofapi leads a group, and every stop at a skip or a seek broke the
  group's Snapcast stream; go-librespot did it too. Fixed in the core
  ([ADR-0166](0166-multiroom-for-every-source.md), fixed 2026-12-02;
  [Finding 163](../findings/163-a-skip-in-a-group-breaks-the-snapcast-stream.md)).
- **sofapi showing another player's music, in silence.** The account played
  on guestpi through its own go-librespot. Soloist on sofapi reported the
  account's playback as `playing` with `is_active` false: at the trace's
  start in `auth_state` and `playback_state`, and in `now --json`. The
  plugin took any `playing` for its own. It acquired (*soloist takes the
  device* at 09:10:32, three seconds before guestpi's own), the core
  lowered sofapi's DAC to its start level (326 to 313 of 360), and sofapi
  showed guestpi's track while its DAC stayed idle. With something else
  playing on sofapi, that acquisition would have stopped it. Finding 162's
  run had only one player on the account, so it never met this.
  **B14, plugin 0.1.2:** status, metadata and volume count only while
  Soloist says this device is the active one (`is_active` from
  `auth_state`, `playback_state` and `device_changed`). A `playing` that
  comes before that is checked once with `now --json`. Going inactive
  releases and clears what plays. A release from the core never pauses the
  account while it plays elsewhere. Installed on sofapi the same morning:
  with guestpi still playing, sofapi showed nothing and took nothing.

George confirmed both fixes on sofapi the same day.

- **Still a short stutter at some skips, with room correction on**
  (George, the same day, once the group's was fixed; gone with room
  correction off). The plugin's sink paused at each skip and the
  equaliser's stage stopped with the loopback
  ([Finding 164](../findings/164-a-skip-stutters-through-the-equalisers-stage.md);
  holding the stage in the core would have refused Squeezelite's change of
  rate). **B15, plugin 0.1.3:** the sink runs on through a gap
  (`node.pause-on-idle = false`), so the loopback never stops at a skip or
  a seek; it is still let go 1 s after the music. George confirmed it the
  same day.
- **A raise on the phone right after play was undone** (George, the same
  evening, raising it on purpose in D6's first try): B8's 5 s hold took
  every other level inside it for Spotify's stored one. sofapi's logs, 1-2
  December, times only: Spotify's level came 0.08-0.20 s after the
  hand-over (5 hand-overs, once twice); set-backs from 1.4 s on (09:55,
  14:26 and 19:33, three or four each) were the phone's slider.
  **B16, plugin 0.1.4:** the hold is 1 s. George confirmed it on sofapi the
  same evening (a raise 2 s after the hand-over followed); published, catalogue
  serial 12.

## Decided after George's try (George, 2026-12-02)

- **D6, the starting volume at any new phone connection.** Spotify Soloist
  kept sofapi's output from 10:41 to 13:52, through a pause of two and a
  half hours; play at 13:17 was no take-over, so the starting volume
  (ADR-0054 §5, 60 %) was not applied and Spotify's 100 % reached the DAC.
  The player's own Spotify loses its session when listening ends
  (`inactive`), so its next play starts at the starting volume. George
  chose: the starting volume applies whenever a phone connects to the
  player anew, however long the pause; otherwise as today. What Soloist
  reports at such a connection is to be seen first: today's logs show no
  release and no new take-over across that pause. **Seen the same
  evening** (0.1.3 with a log of Soloist's event kinds, flags and volumes
  only; George's tries): the app opened with sofapi not the account's
  device, and playback moved to the phone and back, each came as
  `device_changed` active, a take-over, and the starting volume was
  applied (44 % and 38 %, under 60, so left). A pause and play while sofapi
  stays the account's device brings only `paused` and `playing`: no
  connection to see, as at 13:17. George closed it there; the app closed
  for hours with sofapi still the account's device stays untried, and
  nothing was changed.
- **D7, where the starting volume shows.** It stays under Sources >
  Spotify, beside Spotify's switch, as George placed it on 2026-10-05, and
  the same setting (one value) shows in Spotify Soloist's own settings too:
  while the plugin is on, Spotify's switch reads off and the row under it
  is hidden. Claude had first recommended Settings > Audio, not seeing that
  George had moved it from there because it confused; George chose this
  once told.
  **How it is built (Claude, 2026-12-02, before building):** a plugin that
  stands in for a built-in source (C8) shows, under its own heading, the
  built-in's rows that still apply to it: for Spotify, *Starting volume*.
  The row there is a second view of the same setting, not a copy: it
  keeps the core's key (`start_max`), marked as a mirror, so the settings
  read and write the one stored value, with its limits, its wiring and its
  other conditions (hidden with Volume on *Fixed*); it shows only while the
  plugin is on and Spotify's switch off, so the two rows are never on
  screen together. (Planned first under a key of the plugin's own; one key
  needed no lookup.) Nothing new is stored, so a backup, a restore and switching the
  plugin off all leave the one value as it was. The core keeps the list of
  such rows per built-in; a plugin's manifest cannot add to it. A core
  change: its own branch, a preview on sofapi, then a patch release.
  **Built 2026-12-02** (`soloist-start-volume`, `settings_registry.STAND_IN_ROWS`),
  on sofapi the same evening; **George confirmed it there on 2026-12-03**;
  out as 1.19.1.

## Amended 2026-12-06: a release lets go of the app; a takeover from a playing source was silent; the stutter's cause; a takeover after D8 never started

George tried ADR-0194's preview on sofapi with Spotify Soloist 0.1.6
(not released) and Lyrion, and reported two things besides the volume.
sofapi's logs were read for times, levels and kinds of line only.

- **D8 (George): a release lets go of the app, as the player's own
  Spotify does.** Lyrion took the player and the Spotify app still showed
  sofapi as its device, paused: C4's release was a pause (`release_action:
  pause`), chosen by Claude so that play in the app would take the player
  back. The player's own Spotify pauses and then stops, and its app lets go
  (`release_action: disconnect`; ADR-0010/0027: pause for Lyrion, disconnect
  for every other source). Asked which he wanted, George chose to let go.
  The release is now `soloist ctl deactivate` (Finding 161: paused, then no
  longer the account's device; the account stays paused; the device free
  about 1.2 s later), and the plugin says `release_action: disconnect`. To
  play here again, the player is chosen in the app's list of devices.
  Reverses C4's pause, a choice of Claude's.
- **B17 (Claude): a takeover from a playing source was silent until the
  next track.** At 13:29:55, with Lyrion playing, George pressed play in the
  app. Soloist resumed and its PipeWire opened the output before the core
  had taken it from Lyrion: *Device or resource busy*, the sink and its links
  in error. WirePlumber suspended the sink 1 s later, after Lyrion had let
  go, and the start failed again on the old link, with no error text.
  Nothing played until George skipped 10 s later: a new stream, a new link.
  The same at 13:30:25 (4.5 s). The plugin's sound is unchanged since
  0.1.3 (B15), so the released 0.1.4 has it; on 5 December it had taken
  over only from a Lyrion that was not playing. **Reproduced silently on sofapi's spare Roon loopback** with the
  plugin's own PipeWire and configuration: a process holding the device,
  a stream started into the sink, the device freed 1 s later - the same two
  errors, nothing for 8 s, a new stream at once.
  **Built (0.1.7):** a WirePlumber hook in the plugin's own configuration
  (`relink-sink.lua`): after the sink's error its links are removed and the
  stream is linked anew, every 0.5 s for 5 s, then every 2 s, 45 s in all
  (Plexamp frees the device 14 s after it is asked), not again until the
  sink has run. On the replica the output ran 0.5 s after it was freed
  (freed after 0.3, 1 and 3 s); with nothing holding it, the hook did
  nothing; held for 50 s, it stopped after 30 tries and 45 s, and the next
  stream played.
- **B18 (Claude): the stutter left after B15 was the sink changing its
  period.** On sofapi the core caught the equaliser's stage stopped under
  Soloist's stream three times that day (11:28:00, 11:31:43, 13:36:07; each
  started again 41-262 ms after the loopback's event, ADR-0162's catch);
  George confirmed 11:31 and 13:36 as stutters he heard. Neither CamillaDSP
  nor PipeWire logged anything then. **On the replica** (the plugin's
  PipeWire on the spare loopback, silence, the loopback's controls watched):
  PipeWire stopped for 0.3 s did not stop the loopback (the sink plays on
  through an underrun); a stream asking for 10 ms joining and leaving did -
  the period went 2048 → 256 → 2048 frames, and on the way up the sink
  restarted its device: *PCM Slave Active* twice, 31 ms apart, the stream
  reading as before, as the core saw. A track change at the same latency
  did not. With the period pinned at 2048 (quantum, min and max), the same
  sequence left the loopback alone. **Built (0.1.7):** the period pinned at
  2048 frames (46 ms; what the sink took for the replica's stream,
  PipeWire's largest by default); and PipeWire's ALSA sink logs its opens, closes
  and period changes (information, a few lines a play), so a stutter that
  remains can be matched to what the sink did. That Soloist's own stream
  changes the period at those moments is inferred, not seen: nothing logged
  it before. **Closed for now (George, 2026-12-06):** he heard no stutter
  with 0.1.7 and 0.1.8 that afternoon and evening; the core caught no stop
  of the stage under Soloist from 14:15 (the sink's period logged at 2048
  each time, never changed).
- **0.1.7** carries 0.1.6's change for ADR-0194 (C5 there), D8, B17 and
  B18; 0.1.5 and 0.1.6 were never released. A preview on sofapi first; on
  sofapi the same day at George's word, where he found B19.
- **B19 (Claude): after D8, a takeover from a playing source never
  started.** Lyrion took the player at 15:47:15 and Soloist let go; George
  chose sofapi again and played at 15:47:27, and nothing played - Lyrion
  went on and the core was never asked for the device. He did it again
  with Soloist's events traced (kind, status and active flag only): sofapi
  the account's device at 18:01:36, *buffering* at 18:01:37 and never
  *playing*; its sound went into the sink while Lyrion held the output
  (*busy*, B17's hook linking it again every 0.5 s, then 2 s), and three
  track changes later it was still buffering. The plugin asks for the device when
  Soloist says *playing*, and Soloist says *playing* only once its sound
  runs: on the takeover just before, with the output free, the sink opened
  0.17 s after *buffering* and *playing* came 0.08 s later. Until 0.1.7 a
  release paused and play in the app resumed, *playing* at once (Finding
  161); after a deactivate the track loads anew. Choosing sofapi in the app
  while another source plays goes through the same load whatever the
  release, so the released 0.1.4 has it too - inferred, not seen.
  *Buffering* alone does not show a takeover: at 15:59:28 Soloist said it,
  as the account's device, with no sound for two hours.
  **Built (0.1.8):** B17's hook says when the sink could not start, at
  its first error, and the plugin reads WirePlumber's lines (until now
  written straight to the journal; each still passed on unchanged). While
  Soloist says this device is its own, or does within 3 s, the plugin asks
  for the device as it does on *playing*; the core takes it from the source
  playing, and the hook's next link plays. On sofapi's spare loopback with
  the plugin's own sound code: the word heard 0.10 s after the stream
  started, the output running 0.5 s after it was freed; nothing with the
  output free. **On sofapi at 18:25, George confirmed it works as
  expected:** two takeovers from a playing Lyrion (18:39:37, 18:39:54),
  each asked for 3-4 ms after the sink's failed start, Lyrion freed in 0.4 and
  0.1 s, the stream running 0.57 and 0.55 s after the start; each release to
  Lyrion 1.3-1.4 s; the equaliser's stage not caught stopping.
- **0.1.8** carries 0.1.7 and B19.


## Closed (George, 2026-12-07)

Phase 38 closed. The hand-over to a phone, untested until then (see
*Consequences*), was tried by George on sofapi and worked. A second account
and P4 stay unshown, neither at hand; P4 is a watch item, and nothing public
claims that a refused account plays until it is shown. The equaliser's
stage's two stops left as they are (ADR-0162, Finding 164) are GitHub
issues #117 and #118.

## Amended 2026-12-16: taken when chosen (D9)

On the fixes' preview George connected sofapi from the Spotify app with
nothing playing and saw no hand-over and the panel unchanged until he
pressed play: C4 acquires on *playing*, while the player's own Spotify
(`adapters/spotify.py`) acquires on go-librespot's `active`, the moment it
is chosen. Asked whether Soloist should do the same, he chose it
(2026-12-16).

- **D9 (George): Soloist takes the player when sofapi is chosen in the
  app**, as the player's own Spotify does: when Soloist says this device
  has become the account's active one, the plugin acquires, whatever the
  app's play state - the hand-over shows and the panel turns to Spotify,
  paused if the app was. Whatever plays is stopped, Lyrion included.
  **Only the moment of choosing counts:** the first word after Soloist
  starts (the account may still name sofapi, B19's two hours) takes
  nothing, nor does a device still active after a release; a later change
  to active does. Replaces C4's rule (acquire on *playing*, which stays
  for a device already active); B19's ask on the sink's failure stays.
