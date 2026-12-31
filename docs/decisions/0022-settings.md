# ADR-0022 — Settings

**Status:** Accepted
**Raises:** a first-boot blocker for ADR-0021 — see below
**Date:** 2026-09-04
**Raised by:** ADR-0019
**Amended:** 2026-09-13 — **the inventory below is refreshed**, George's
request. The original list was assembled on 2026-09-04 and predates Phases
2, 3 and 4, ADRs 0024-0028, and every volume finding; it had 16 items in
four groups and now has roughly fifty in seven. **Nothing was dropped** —
all 16 survive, several with what has since been measured about them
attached. Everything this record *decided* (settings are a separate screen,
text entry is remote-browser only, no authentication, one device name,
mixed application) is unchanged.
**Amended again:** 2026-09-13 — **"text entry is remote-browser only" is
superseded** by [ADR-0029](0029-text-entry-on-every-surface.md). The
inventory is untouched: that record adds no setting and removes none, it
changes only where an existing setting may be typed into.

## Context

Settings were not in the original requirement list. They accumulated: ADR-0018
produced output mode and boot volume, ADR-0019 produced skin corpus, two
timeouts and the idle URL, and the Should tier adds themes and plugin
management.

This record exists because the list is now long enough that where it lives and
how it is reached are design questions, not implementation details.

## Inventory

Assembled from the records rather than invented — which is why it grew: most
of what follows is a consequence of something already decided or measured,
not a wish list. Refreshed 2026-09-13.

Each row is marked:

- **[R]** recorded in a decision or finding
- **[H]** exists in the running system today, but hardcoded
- **[N]** new suggestion, not in any record — the only invented rows here
- **[?]** a decision already owed, where a settings screen would otherwise
  silently ship whatever the placeholder happens to be

### Audio — level and output

| Setting | Mark | Notes |
|---|---|---|
| Output | [R] | **New row, built 2026-09-23** ([ADR-0055](0055-which-output-the-device-plays-to.md)). Discovered from ALSA, not written down: the HAT's EEPROM is read at boot, so the card and its volume control's name are properties of whatever board is fitted. All four are offered and an unplugged one says *nothing connected*; an output with no volume control forces fixed output |
| Volume: Hardware / Software / Fixed (was Output mode) | [R] | **Merged with Software volume 2026-10-07, George confirmed** ([ADR-0127](0127-one-volume-row.md)): one row, `output_mode`, options Hardware (the card's control; what Variable was), Software (ADR-0124's stage), Fixed. Hardware greyed on an output with no control, and Software takes its place; default Hardware. A migration moves Variable to Hardware or Software and drops `software_volume`.<br> **Wired and built 2026-09-23** — the last row in Audio, and the oldest unbuilt decision in the project. [ADR-0046](0046-fixed-output-hides-the-slider.md): the slider is *absent*, not disabled, both triggers carry a padlock, and the drawer still opens onto the sentence. Confirmation required (ADR-0044's `warn`), and it applies after stop rather than mid-track |
| Boot volume level | **[deleted]** | **George, 2026-09-23: "Go ahead and remove it then."** Wired that morning, gone the same afternoon with the unit that read it. Measured over two boots ([Finding 047](../findings/047-where-the-volume-actually-goes.md) §10): the converter comes up at −20 dB of its own accord, nothing carries a level across a boot, and nothing plays before a renderer acquires — at which point [ADR-0054](0054-one-curve-and-the-renderers-own-number.md) §5 sets the level from the renderer itself. [ADR-0018](0018-volume-and-output-modes.md) amended; the `alsa-restore` mask is the half that survives and stays |
| Maximum volume | [R] | **Decided 2026-09-22 by [ADR-0052](0052-the-volume-path.md) §3 as amended, and expressed as a percentage from 2026-09-23** (George: *"everything must be in percentage — if we say 80% then the max output can only be 80% of the max volume"*). `max_ceiling`, unset by default (**100 % from 2026-10-07**, George: *"max volume was not set to 100% on new flash"* - the same, no limit, now shown). It is the *top of every scale*, not a limit above one: 100% on the panel, 100 in LMS and 100 on a connected phone all mean the level the slider at 80 would make. Applied as a shift on every position-to-dB map, so every step keeps its size **Hidden while Output mode is Fixed, 2026-10-05** (George, on the Settings copy review: *"If fixed output is chosen, this entire setting must be hidden"*): `onlyWhen` output_mode Variable (from 2026-10-07, ADR-0127: any option but Fixed). |
| Starting volume | [R] | **George, 2026-09-28** ([ADR-0054](0054-one-curve-and-the-renderers-own-number.md), amended twice on 2026-09-28). `start_max`, under Audio, 10-100 %, **default 60**. The level a renderer is *handed* when it takes over (Spotify, and any plugin that declares `volume_handed`) is the DAC's level or this, whichever is lower: less stays, more comes down. It started as Spotify's own row, `spotify_start_max`, and moved here the same day when George extended the cap beyond Spotify **Hidden while Output mode is Fixed, 2026-10-05** (George, on the Settings copy review: *"If fixed output is chosen, this entire setting must be hidden"*): `onlyWhen` output_mode Variable (from 2026-10-07, ADR-0127: any option but Fixed). **Moved to Sources, beside Spotify's Enabled, 2026-10-05** (George: under Audio *"it is confusing"*): shown while Spotify is on and the output variable. **Also in Spotify Soloist's own settings, 2026-12-02** (George, ADR-0190 D7): the same value, since Spotify's row is hidden while the plugin stands in for it; and applied at any new phone connection to Soloist (D6, as it already was). Built as a second view of the one value (same key), confirmed by George on sofapi 2026-12-03; 1.19.1. **The app's level, 2026-12-04** (George, [ADR-0193](0193-a-source-starts-at-its-apps-level-no-louder-than-the-starting-volume.md)): a renderer that says its app's level at a takeover (Spotify Soloist, AirPlay) starts there, capped by this; the level playing before no longer counts for it. The row, its range and its note are unchanged. **The level playing again, 2026-12-05** (George, [ADR-0194](0194-at-a-takeover-the-level-playing-leads-and-the-app-is-told.md)): ADR-0193's rule reversed but for AirPlay, which keeps the sender's level capped by this; the row, its range and its note unchanged. |
| Restore floor for a *remembered* level | **[out of scope]** | **George, 2026-09-23: "not needed".** Both were `[?]` — decisions owed rather than behaviour missing — and both are answered instead by [ADR-0054](0054-one-curve-and-the-renderers-own-number.md) §5: a renderer is asked where it is when it takes the device, so neither a floor under a remembered level nor a rule about when the boot default applies decides anything a renderer has not already said. The row is gone from the registry; `restore_volume_floor_db` stays hardcoded in `config.py` |
| Boot default mid-session, or only at true cold boot? | **[out of scope]** | **George, 2026-09-23: "not needed".** Both were `[?]` — decisions owed rather than behaviour missing — and both are answered instead by [ADR-0054](0054-one-curve-and-the-renderers-own-number.md) §5: a renderer is asked where it is when it takes the device, so neither a floor under a remembered level nor a rule about when the boot default applies decides anything a renderer has not already said. The row is gone from the registry; `restore_volume_floor_db` stays hardcoded in `config.py` |
| Per-renderer volume memory on/off | **[deleted]** | **George, 2026-09-23: "delete them".** Wired that morning and gone by the afternoon, with the machinery behind it. Since [ADR-0054](0054-one-curve-and-the-renderers-own-number.md) §5 a renderer is *asked* where it is when it takes the device, and the renderer's own memory is the real one — LMS keeps it per player, Spotify per device, a phone per device — so ours was a second, worse copy. **Measured before deleting: 12 acquisitions after §5 landed, 12 answers, 0 fallbacks.** `renderer_volume.py`, `volume.json` and `restore_volume_floor_db` went with it; George's decision of 2026-09-07 is retired, having been right for as long as renderers were silent about their volume |
| Which renderers are volume-managed | [R] | **Wired 2026-09-23**, readonly: it now reports what the adapters declare (`capabilities.volume_managed`) rather than a literal that could drift from them.<br> `capabilities.volume_managed`; Bluetooth excluded pending Finding 006 |
| Volume curve | [R] | **Wired 2026-09-23.**<br> **Recorded as a setting 2026-09-23 on George's instruction** (*"record the linear and cubic curves as settings for the next step"*), **still hardcoded**. [ADR-0054](0054-one-curve-and-the-renderers-own-number.md) §3: one curve for every renderer and for the panel, over 60 dB, with zero as silence. **Cubic** ships — half travel −15.5 dB, the shape a volume control usually has — and **Linear (dB)** is the even-decibels alternative it replaced, where half travel was −30 dB and George found the bottom half unusable. Was "Slider travel curve" offering `Perceptual`/`dB-linear`, which described a window rather than a curve **Hidden while Output mode is Fixed, 2026-10-05** (George, on the Settings copy review: *"If fixed output is chosen, this entire setting must be hidden"*): `onlyWhen` output_mode Variable (from 2026-10-07, ADR-0127: any option but Fixed). |
| Software volume | [R] | **Merged into Volume 2026-10-07** ([ADR-0127](0127-one-volume-row.md)): now the Software option of `output_mode`; the `software_volume` key is dropped by a migration.<br> **Appended 2026-10-07, George confirmed** ([ADR-0124](0124-software-volume.md)): *Audio*, after *Output mode*; a toggle, off by default, for every output. On, the player scales the samples itself - after the meter tap, so the meters still show the music as it arrives - and every source (Lyrion, Spotify, Bluetooth) drives it. The row says plainly that playback is then not bit-perfect below 100 %, and asks for confirmation each time it is switched on. Built 2026-10-07 (step 1). |
| Volume drawer auto-hide delay | [N] | Confirmed as a setting by George, 2026-09-15. 3 s today, `AUTO_HIDE_MS` in `ui/src/App.svelte`, applied when a change from elsewhere opened the drawer. Claude Design is to specify auto-hide for the drawer generally. **Amended 2026-10-24 (George):** only a drawer or bar tray opened by a change from elsewhere hides itself; one the user opened stays until closed, the visualiser takes over or Home opens |
| Phone touchpad | [N] | **Appended 2026-10-05 on George's confirmation** ([ADR-0121](0121-the-phone-as-the-panel-s-touchpad-and-keyboard.md) §7). On/off: whether the phone's volume sheet offers a touchpad that points and types on the panel |
| Extended navigation | [N] | **Appended 2026-10-05 on George's confirmation** ([ADR-0118](0118-lyrion-s-own-menus.md) B). In the Lyrion client's settings, **off by default**: on, the home screen gains My Music, Favourites, Apps and any top category an app adds - Lyrion's own menus, walked by the core. **Stays off by default** (George, 2026-12-08, Phase 40; [ADR-0118](0118-lyrion-s-own-menus.md) R): Navigation's default stays Simple |
| Library on the screen | [R] | **Appended 2026-10-18 on George's confirmation** ([ADR-0149](0149-first-use-in-two-parts.md), Phase 14; *"Yes, under Lyrion Client"*). Sources → Lyrion Client, above Extended navigation; on by default. Off, the panel's home is the waiting screen with the sources, as with the client off, while the Lyrion client keeps running: Lyrion's apps and controllers still play to the player. Set by part 2's *Browse on the screen: Off*. Built 2026-10-18 (`lms_library`). |
| Navigation | [N] | **Appended 2026-10-19 at George's request** (*"Navigation, simple extended or off is a single choice in a modal. Not two separate toggles."*): `library_navigation`, a choice in Sources → Lyrion Client - Simple, Extended, Off - over *Library on the screen* and *Extended navigation*, which stay stored and read as they were but are no longer drawn. It writes them and keeps no value of its own. |
| Pointer speed | [N] | **Appended 2026-10-05 on George's confirmation** ([ADR-0121](0121-the-phone-as-the-panel-s-touchpad-and-keyboard.md) §7). How far the panel's pointer moves for a finger's movement on the phone. 150-400 %, 150 first (George, 2026-10-05) |
| Pointer style | [N] | **Appended 2026-10-05 on George's confirmation** ([ADR-0121](0121-the-phone-as-the-panel-s-touchpad-and-keyboard.md) §3, §7). Dot or Arrow, the two sets of Claude Design's *Cursors* handoff; Dot first |
| Show the volume drawer when volume changes elsewhere | [N] | Confirmed as a setting by George, 2026-09-15. On today: a phone's change opens the drawer; the panel's own changes and a takeover's restored level do not |

### Arbitration — who gets the device

None of this group existed in the 2026-09-04 list. It is all consequence of
Phase 2 and ADR-0027.

| Setting | Mark | Notes |
|---|---|---|
| Enable / disable each renderer | [R] | implied by ADR-0013 |
| Re-activate LMS automatically when another session ends | [R] | **Wired 2026-09-25, off by default and opt-in by row.** ADR-0027 declines to do it and the measured reclaims were spurious - a Spotify session ending because a phone locked would drag LMS back on. Somebody who wants it can have it; nobody gets it by accident |
| Restore transport state on return | [R] | **Wired 2026-09-25.** Three answers - *Play only if playing* (ADR-0027's rule and the default), *Always play*, *Always pause*. Read at the moment of the takeover rather than held, so a change needs no restart, and a reading that fails is ADR-0027's rule |
| Seek re-anchor on return | [R][?] | Deferred twice in ADR-0027's Open, which then found a second argument for it: pressing play on a deactivated player loses the position entirely |
| Timeout ladder: polite / SIGTERM / SIGKILL grace | [H] | `TimeoutLadder` defaults |
| squeezelite `-C` idle close | [R][H] | Currently 1. Drove the whole release-timing result (Finding 018) |
| Transition screen threshold, and the exempt pairs | [R] | **Wired 2026-09-25, and the `?` this carried is answered** ([ADR-0078](0078-the-transition-screen-waits-for-the-threshold.md)). George found it by its orange dot: *"the transition screen threshold set at 1 (also inside this should be a selection bar with 0.5 increments up to 3s)."* The number now means **how long a takeover has to be in flight before the panel explains it** — a slider from 0 to 3 s in 0.5 s steps, where 0 is the behaviour before this. Nothing had ever read it: ADR-0010 set 1 s and the exempt list was compared against it once, by hand.<br> **The "evidence-gated rather than preference" worry is answered rather than overruled**: measurement decides how long a takeover took, the person decides how long a wait deserves an explanation. A delay needs no declaration at all, so it is more evidence-driven than a list, and it can tell that *this* takeover is slow, which a per-pair median cannot. The exempt pairs stay — measured fact, published as Phase 4 criterion 4 requires. Five runs on the panel, one per value ([Finding 069](../findings/069-the-transition-screen-against-the-threshold.md)) |

### Display and screens

| Setting | Mark | Notes |
|---|---|---|
| Idle screen URL | [R] | **Settable from the phone since 2026-09-15** (ADR-0035 increment 2); `core.toml`'s value is the default, clearing the field returns to it. ADR-0019; external, lazy loaded, needs a fallback for unreachable and unconfigured — and for *reachable but refuses framing*, see the panel home URL below |
| Panel home URL | [H] | `GEXIS_KIOSK_URL` in `/etc/gexis/kiosk.env`, hardcoded to `http://127.0.0.1:8090/`. Proven changeable with no rebuild and no code change (2026-09-14: the panel rendered an arbitrary third-party page correctly at 1280x800). George, 2026-09-14: **keep it hardcoded, we will need it later** — recorded because it is a setting in fact, not because it should be exposed. A panel that can be pointed away from our own UI has no route back except SSH |
| Unattended-playback timeout, to the Peppy screen | [R] | [ADR-0036](0036-peppy-entry-and-no-rate-or-codec.md): five minutes of playback with no touch, forced track change or renderer change; volume does not count. Was "idle timeout before the Peppy screen" |
| Idle timeout — to the idle screen | [R] | ADR-0019's "grace period after playback stops", generalised by [ADR-0033](0033-idle-and-home.md): one timeout on every screen, counted while not playing and not touched. Hardcoded to 5 minutes in `ui/src/App.svelte` since Phase 4d (confirmed as a setting by George, 2026-09-15) |
| Skins: VU meters / spectrum / both / turntables / tapes / fanart / all | [R] | **Fanart added 2026-10-02** ([ADR-0112](0112-the-visualisers-fanart-frame-shows-the-artists-photos.md)) - George, unable to find the skins that show the artist's photos: *"Either a prefix or a separate Corpus"*, then *"A"*. A feature rather than a kind: any skin with a fanart frame, most of them turntables and tapes. **Turntables and Tapes added 2026-09-27** ([ADR-0096](0096-turntable-and-cassette-skins.md) as amended) - George, finding the 90 animated skins nowhere in the list: *"One for turntables and another for tapes."* Decided by what a skin declares - a record or a tonearm, or reels - so VU meters holds only needles again. ADR-0019, **amended 2026-09-21 on George's ask**: three kinds rather than two, plus one that takes any. The old two were directories, and `templates/` is not the meter corpus — measured, it holds spectrum skins too. The fourth word was `Random` until 2026-09-22, when George renamed it **All**: this row says which pool a skin comes from and the row below says whether it changes with the track, so two rows were reading "random" for one behaviour **Labelled *Skin type* from 2026-10-05** (George: *"We have also Skin which can be confusing"*); the key stays `skin_corpus`. **A type this screen has no skins of is greyed, 2026-10-05** (George: on the 1280x400 bar, *"there are no turntables or fanart, but the user can still pick them"*): *No skins of this type for this screen.*, from the installed pack at the screen's size, and a stored one falls back to the first type that has skins. |
| Skin rotation per track on/off | [N] | Rotation is unconditional in ADR-0019. **From 2026-12-09** ([ADR-0195](0195-the-visualiser-on-glass.md) C17, confirmed by George): rotating, the first skin is random too, and each skin of the type comes once before any comes again |
| Which skin | [N] | **Appended 2026-09-22 on George's confirmation.** The picker's own row, and the reason the 2026-09-22 drop needed one: with rotation off, something has to say *which* of the 99 the visualiser draws. `skin`, a `choice` with `picker: true` whose options are the corpus the row above selects, and `onlyWhen: ['skin_rotate', false]` - a chooser is meaningless while the skin changes with the track ([ADR-0051](0051-the-visualiser-reads-its-selection-from-a-file.md) §4) |
| Skins in rotation | [N] | **Appended 2026-12-09 on George's confirmation** ([ADR-0195](0195-the-visualiser-on-glass.md) C18, from his request and the mock-ups he approved the same day). `skin_rotation`, a `multi` picker shown while *Rotate skin per track* is on: the skin type's skins in sections by type, a tick each (applied at once), *All* and *None* per section, a name opening its preview. The rotation is the ticked skins of the *Skin type*; none ticked, every skin of it; under *All*, a type with none ticked is left out. Ticks in other types are kept; empty by default. Rides the selection file (`chosen`), so nothing restarts |
| ~~Skin size~~ | removed | **Removed 2026-10-01** ([ADR-0111](0111-skin-sets-follow-the-screen.md), George: *"Yes"*): the screen chooses the one pack a device has, so there is nothing to choose. It had been appended on 2026-09-30 and never built. |
| Visualiser skins | [N] | **Appended 2026-10-01 on George's confirmation** (*"Yes."*), [ADR-0111](0111-skin-sets-follow-the-screen.md). A switch on the Plugins screen with the download line Plexamp's has. On: the skin pack for this screen is installed (from the release's own repositories) and the visualiser runs. Off: the pack is removed and the visualiser button disappears. Setup's consent step sets it, and the download starts once the device is online. Changing screen swaps the pack while it is on. Devices that already have `gexis-skins` start with it on, unasked |
| Network shares (Lyrion server) | [N] | **Appended 2026-10-02, on George's confirmation** (*"Network shares settings are fine"*; [ADR-0115](0115-the-lyrion-server-as-a-plugin.md)). A list, under Sources in the Lyrion server's subcategory, shown only while the server is on. Each share: its address (`//nas/music` for SMB, `nas:/music` for NFS), and for SMB a user and a password (secret). Each mounted read-only and offered to Lyrion as a music folder, beside any USB disk and the device's Music folder (*"Can we support multiple paths"*) |
| Music folder (Lyrion server) | [N] | **Appended 2026-10-18, on George's confirmation** ([ADR-0115](0115-the-lyrion-server-as-a-plugin.md) decisions 20-22; *"Nothing should be preselected"*). `lyrion-server.music_folder`, a switch before *Network shares*; **off on a new player**, on for a player already running Lyrion (a migration). On, the player's Music folder is one of Lyrion's music folders. Its note says that switching it off later makes Lyrion rescan the whole library. Set by first use's *Where is your music?* |
| USB drives (Lyrion server) | [N] | **Appended 2026-10-18, on George's confirmation** (ADR-0115 decisions 20-21). `lyrion-server.usb`, a switch after *Music folder*; **off on a new player**, on for a player already running Lyrion. On, the folders chosen in *USB folders* are offered to Lyrion. Set by first use |
| Music share floor (Lyrion server) | [H] | **Appended 2026-10-18 on George's decision** ([ADR-0115](0115-the-lyrion-server-as-a-plugin.md) decision 27; *"4 GB fixed in code"*). Below 4 GB free on the card the Music share takes no new files; above 4.5 GB it does again. Hardcoded (`music_floor.py`); not a row |
| USB folders (Lyrion server) | [N] | **Appended 2026-10-18, on George's confirmation** (ADR-0115 decisions 23-24; *"folder selection from USB"*, *"1b"*). `lyrion-server.usb_folders`, a list shown while *USB drives* is on: per drive (known by its filesystem UUID, labelled by its name), the whole drive or folders chosen at any depth by browsing it. A drive plugged in for the first time is listed as *Not added yet* and added only when chosen. Removing one, or narrowing a whole drive, makes Lyrion rescan everything; its note says so |
| Animate turntables and tapes | [N] | **Appended 2026-09-27 on George's confirmation** ([ADR-0096](0096-turntable-and-cassette-skins.md) decision 6, as amended). `skin_motion`, a toggle, on by default. Off, the record, the reels and the tonearm stand as on a pause; the skin is still drawn whole. Rides the selection file with the rest of the visualiser's choice (ADR-0051), so nothing restarts. **Off is Glass's slowest from 2026-12-09** ([ADR-0195](0195-the-visualiser-on-glass.md) C9, confirmed by George): Glass cannot hold a record still, so off turns at four redraws a second and a tenth of the speed, close to still |
| Record speed | [N] | **Appended 2026-09-27 on George's confirmation**, beside the toggle and shown only while it is on. `record_speed`: 33 or 45 rpm, the record only - 48 of the turntables are drawn for 33 and one for 30, and a tape's reels (8 to 30 rpm, each drawn for its own direction) keep the skin's own. **Declined in the same proposal:** a global reel speed or direction, which would run some skins' reels against their artwork |
| Rotation: stepped / smooth | [N] | **Appended 2026-09-27 on George's confirmation** ([ADR-0097](0097-what-the-visualiser-shows-beyond-the-title.md) decision 2), after the numbers: smooth redraws a turning part every frame it moves instead of eight times a second, and roughly doubles the visualiser's cost (Vertere 44 → 84-87 % of one core). `rotation_mode`, **Stepped** by default, shown only while animation is on. In *Visualisation tweaks*, with every tweak that follows (George, 2026-09-27) The heading reads *Visualiser tweaks*, and *Visualization* reads *Visualiser*, from 2026-10-05: one spelling with the Plugins group and Setup. |
| ~~Spectrum smoothing~~ | removed | **Ended 2026-12-09** ([ADR-0195](0195-the-visualiser-on-glass.md) C9, confirmed by George): Glass keeps its bars' ballistics its own, and a migration drops the stored value. Before: **Appended 2026-09-23, asked for by George** (*"Add these as settings for me to tweak as I please"*). [ADR-0058](0058-the-visualisations-ballistics-are-settings.md). peppyalsa's `smoothing_factor`: how much of each bar's previous height is kept on every block. Stays a **percentage**, because the block rate is the ALSA period's and milliseconds would change with the sample rate; the note carries the measured times at 44.1 kHz. Applying it reopens the sound card, so it stops playback |
| ~~Needle fall time~~ | removed | **Ended 2026-12-09** ([ADR-0195](0195-the-visualiser-on-glass.md) C9, confirmed by George): Glass keeps its needles' fall its own, and a migration drops the stored value. Before: **Appended 2026-09-23**, as above. peppyalsa's `decay_ms`, in ms: how long a needle takes to fall full scale. Its rise is instant and there is no knob for it. Stops playback to apply |
| Needle smoothing | [R] | **Appended 2026-09-23**, as above. PeppyMeter's `smooth.buffer.size`, shown as the **window in ms** rather than the sample count: it averages a pipe it reads every 40 ms, so the count is derived and rounded to the nearest step, floored at one sample (zero turns the averaging off rather than shortening it). Restarts the visualiser, and only when the file changed. **Glass's from 2026-12-09** ([ADR-0195](0195-the-visualiser-on-glass.md) C9, confirmed by George): the same row and window, now Glass's own `smooth.buffer.size` |
| Update artist portraits | ~~[R]~~ | **Merged into Find portraits and covers, 2026-10-06.** **Appended and built 2026-09-24, asked for by George** ([ADR-0059](0059-artist-portraits-in-the-list.md)). An action: every album artist looked up on fanart.tv, LMS's picture kept where fanart has none. Checks all of them on every press, his call. Measured on his library: **917 of 917 in seven minutes, 525 portraits found**. **Moved into the LMS group, 2026-09-25** — George: *"Let's move the pictures from fanart group in enrichment to sources LMS. Without Lms there is no point in running enrichment of that type"*, then *"Not a subgroup, just take the 3 settings and put them together with enabling lms and server."* So they are plain rows beside Enabled and Server, not a section of their own, and the `Pictures from fanart.tv` heading is gone. The sweep walks the LMS library, so all three hide with `lms_enabled` ([ADR-0079](0079-with-lms-off-the-panel-is-two-screens.md)'s pattern). **Moved back to Enrichment, 2026-10-05**, reversing the move above at George's request on the Settings copy review: *"Update artist portraits, update album covers and progress need to move to Enrichment, Lyrion client subcategory. If Lyrion client is disabled in sources, then the subcategory is hidden."* Now a *Lyrion Client* subgroup at the end of Enrichment, hidden with `lms_enabled`. |
| Update album covers | ~~[R]~~ | **Merged into Find portraits and covers, 2026-10-06.** **Appended and built 2026-09-24.** The same walk, for every album rather than only the ones with no cover - fanart returns an artist's albums in the artist call, so it needs no per-album request (Finding 054 §9). One of the two runs at a time. **Moved into the LMS group, 2026-09-25** — George: *"Let's move the pictures from fanart group in enrichment to sources LMS. Without Lms there is no point in running enrichment of that type"*, then *"Not a subgroup, just take the 3 settings and put them together with enabling lms and server."* So they are plain rows beside Enabled and Server, not a section of their own, and the `Pictures from fanart.tv` heading is gone. The sweep walks the LMS library, so all three hide with `lms_enabled` ([ADR-0079](0079-with-lms-off-the-panel-is-two-screens.md)'s pattern). Moved with it, 2026-10-05. |
| Progress | ~~[R]~~ | **Merged into Find portraits and covers, 2026-10-06.** **Appended and built 2026-09-24**, readonly, in George's own words: *"X out of Y processed (searched for), Z artist portraits found."* The third number matters - fanart has nothing for 43% of his album artists, so a run that ends at Y of Y with 57% found has worked. **Moved into the LMS group, 2026-09-25** — George: *"Let's move the pictures from fanart group in enrichment to sources LMS. Without Lms there is no point in running enrichment of that type"*, then *"Not a subgroup, just take the 3 settings and put them together with enabling lms and server."* So they are plain rows beside Enabled and Server, not a section of their own, and the `Pictures from fanart.tv` heading is gone. The sweep walks the LMS library, so all three hide with `lms_enabled` ([ADR-0079](0079-with-lms-off-the-panel-is-two-screens.md)'s pattern). Moved with it, 2026-10-05. |
| Find portraits and covers | [R] | **Replaced the three rows above, 2026-10-06**, asked for by George: *"In the enrichment settings, the lyrion client 3 tiles should be collapsed into one. Triggering it enriches both artists and albums, with the status being displayed inside the tile itself, which will work also as history. When coming back there after enrichment the user can see how many artists and albums were found. A new enrichment can be triggered at any time starting from scratch."* One action, `sweep_all`, drawn as a tile like Software update: one walk per album artist does the portrait and the covers from the same lookups (Finding 054 §9), and the tile reads *"Last run <day> <time> - <n> of <n> artists, <n> portraits · <n> albums, <n> covers"* (the format; no run of it measured yet) - kept across restarts in `enrichment.db`. Every press starts from scratch; while one runs the button reads *Running…*. The three old keys are dropped by a settings migration. Still the *Lyrion Client* subgroup, hidden with `lms_enabled`. |
| `steps.per.degree` override | [R] | ADR-0015, deferred to a spike; may not survive as a user setting |
| Theme | [R] | Should tier. **Confirmed 2026-11-01 by George** ([ADR-0171](0171-themes.md) decision 3): Deep Teal, Bauhaus, Sage, Velvet, Ink, Gauge; default Deep Teal; one per player, its screen and phone remotes showing it; applied at once; shown on every player, a headless one too. Faded 80s and Graphite go |
| Headless — disable the local screen | [R] | **Wired 2026-09-25** ([ADR-0077](0077-a-source-that-is-off-is-not-running.md)). Must. Three units, not one: the kiosk, the visualiser, and the panel warm-up that is pure boot cost without a kiosk to warm for. The core, the phone UI and audio are untouched. **Turning it on from the panel closes the panel**; it is reversible from a phone, and only from a phone. Measured on the device: 12 s to the panel gone, 20 s to it back **Hides every setting that needs a screen, 2026-10-05** (George, on the Settings copy review): Home screen, Idle screen, Visualiser and its tweaks, the two volume-drawer rows, the transition screen and all of Enrichment - by the headings' and the group's conditions ([ADR-0044](0044-settings-row-vocabulary.md), amended the same day). Attached screen and rotation stay, with the switch. Plugins' *Visualiser skins* hides with them, by its heading (George, the same day); Attached screen and rotation stay. |
| Screen brightness | [R] | The panel never sleeps by decision (ADR-0019); brightness is a separate question that record does not answer. **Recorded 2026-10-23, confirmed by George** ([ADR-0158](0158-dsi-screens.md) D5: *"Agreed"*): under Display, shown only on a screen whose backlight the player can set (a DSI panel today), hidden on HDMI; 10-100 %, default 100 %, applied at once |
| Display standby: Scheduled standby, Standby times, Back to standby after | [N] | **Appended 2026-10-11, confirmed by George** ([ADR-0135](0135-display-standby.md), amending ADR-0019's "the panel does not sleep"): a section of its own. *Turn the screen off* was a row too until the same day (George: the phone's button "is enough"); the schedule (off by default) at up to six owner-set times with days (default 23:00-07:00 every day); a woken screen back off after 2 min unused (1-30) |
| Elapsed vs remaining time | [N] | Both are published |
| Show the transition screen at all | [R] | **Wired 2026-09-25**, with the screen's length beside it. Off means a takeover changes screen with no announcement |
| Idle screen (on or off) | [N] | **Appended 2026-10-11, confirmed by George** ([ADR-0133](0133-the-waiting-screen-and-the-players-own-wallpapers.md) amended, second): `idle_enabled`, heading its section; **off on a new player**, kept on for a player already in use by a migration; off, every idle row is hidden and the phone's idle button goes |
| Idle screen: built-in or external URL | [R] | [ADR-0047](0047-the-idle-screen-gains-backgrounds-and-weather.md). ADR-0033's external page, demoted from *the* answer to one of two |
| Idle background: artist pictures / wallpapers online / wallpapers on device / black | [N] | ADR-0047 §1 |
| Wallpaper API key | [N] | **Pixabay**, chosen by George on 2026-09-21 ([Finding 043](../findings/043-the-idle-screens-two-providers.md)). A key per owner: its guidelines allow this use but not a shipped credential **Labelled *Pixabay API key* from 2026-10-05** ([ADR-0120](0120-backgrounds-cropped-by-what-they-show.md)), with Pexels beside it; the key stays `wallpaper_key`. |
| ~~Pexels API key~~ | [N] | **Removed 2026-10-07** (George: *"remove pexels completely as they are not providing API keys anymore"*; a migration drops `pexels_key`).<br>**Appended 2026-10-05 on George's confirmation** ([ADR-0120](0120-backgrounds-cropped-by-what-they-show.md) §6). The owner's own key, as Pixabay's; Idle screen, shown only with online wallpapers. Pexels is searched with the chosen topic words, and its credit is drawn on screen as Pixabay's is |
| Wallpaper topics | [N] | **Appended 2026-09-21 on George's confirmation.** Pixabay's own twenty categories, more than one at a time — the `multi` mechanic [ADR-0044](0044-settings-row-vocabulary.md) §7 exists for this row. Not in the design drop. **Space and Calm added 2026-10-11** (George; [ADR-0133](0133-the-waiting-screen-and-the-players-own-wallpapers.md) amended), both searches. A Season topic came and went the same day; seasons are the Gexis wallpapers' alone |
| Background interval | [N] | **Appended 2026-09-21 on George's confirmation.** How often the picture changes. Not in the design drop, and without it the rotation is a hardcoded number nobody chose. Named `wallpaper_interval` until he pointed out it was hidden for artist pictures: it belongs to a picture, not to a wallpaper service |
| Background brightness | [N] | **Appended 2026-09-21, asked for by George.** The design dims a background to 62% and that is this row's default; 20–100% |

Both carry `onlyWhen: ["idle_background", {"not": "Black"}]` — every
background that is a picture — which is the negated form
[ADR-0044](0044-settings-row-vocabulary.md) §3 gained for them.
| Idle clock and date | [N] | **Appended 2026-09-22, asked for by George**: with it off, and the weather off, the panel is a picture frame. Not in the design drop, which draws the clock as the screen's reason for existing |
| Weather on the idle screen | [N] | ADR-0047 §2. **Open-Meteo**, key-free, so this toggle alone gates the four rows below — the drop's `weather_key` is removed rather than kept as a row that stores nothing |
| Weather location | [N] | Typed as a place, geocoded once through Open-Meteo's key-free geocoder, stored as coordinates |
| Weather icon motion | [N] | **Appended 2026-10-11, confirmed by George**: *Animated* (the design's, the default) or *Static*. Any one running animation keeps the Pi 4's browser drawing every frame, about half a core, and Static stops them all ([Finding 118](../findings/118-the-hidden-library-over-an-hour.md)); a short note in the sheet says so. `onlyWhen: ['idle_weather', true]` |
| Forecast days, show min and max, weather icons | [N] | ADR-0047 §2, all three `onlyWhen: ['idle_weather', true]` **`idle_forecast`'s second option is *Today only*, 2026-10-05** (George: today's weather shows in both layouts), was *None*; the first settings migration moves a stored *None* (ADR-0105 §5). **Weather icons gains four options, appended 2026-10-19, confirmed by George** (*"Yes. Agreed"*; [ADR-0154](0154-four-more-weather-icon-sets.md)): Solid, Duotone, Neon, Modern, Futuristic, Photographic, Atmospheric, in that order; the default stays Solid. |

### Renderers and sources

| Setting | Mark | Notes |
|---|---|---|
| LMS on/off, Spotify Connect on/off, Bluetooth on/off | [R] | **Wired 2026-09-25** ([ADR-0077](0077-a-source-that-is-off-is-not-running.md)). Three rows the design has always carried and this inventory never listed - noticed when they were the last `R` rows left unwired ([Finding 068](../findings/068-what-is-left-unwired-in-settings.md)). Off means the renderer's unit is **stopped and disabled**, its adapter is not watching, the state reports it unavailable and arbitration refuses it; Bluetooth off also powers the radio down. A row only the panel honoured would not be a switch - all three sources are reachable without the panel. Proved on the hardware, all three ways and back. **LMS off also removes the library**, browse and radio ([ADR-0079](0079-with-lms-off-the-panel-is-two-screens.md), George's answer) |
| LMS server address, or discovery | [R][H] | Must. Hardcoded to `<LMS server address>:9000` in `core.toml` today |
| LMS player name | [H] | `gexis` |
| Bluetooth pairing: PIN-free vs confirmation | [R] | **Decided and wired 2026-09-25.** George: *"confirmation is default, pin free as viable option."* The capability is fixed when the agent registers - `NoInputNoOutput` means BlueZ never asks at all - so changing this unregisters and registers again rather than waiting for a reboot. Proved on the hardware, both ways |
| Bluetooth discoverability | [R] | `bt_discoverable`: Always / 3 min after boot / Off. **Default *Always* since 2026-10-07** (George: *"Bluetooth - set the Discoverable to Always as default from now on"*), after a phone found nothing once the three minutes after a start had passed. A device that stored another choice keeps it |
| Trusted device list — view and forget | [R] | ADR-0010 requires a recently-connected list for reconnection. Clearing it is one of this record's two named accepted risks |
| Auto-trust on pair | [R] | **Wired 2026-09-25.** The agent has read this per request for some time - what was missing was the row being settable. **The note here was stale**: there is no `gexis-bluetooth-trust.service` in the image; the agent does the trusting |
| Spotify Connect device name | [R] | Follows the single device name below |
| Plugin management | [R] | Should tier, ADR-0016. **Answered 2026-09-25 by the Plugins category below**, which is what this row would have opened. The registry keeps the row unsurfaced with a note rather than deleting it |

### Identity and network

| Setting | Mark | Notes |
|---|---|---|
| Device name | [R] | One name → mDNS hostname, Spotify, Bluetooth. The sanitised hostname must be shown alongside what was typed, not silently substituted (see Q4) |
| Wi-Fi configuration | [R] | Overlaps ADR-0021; the first-boot blocker this record raises (see Q2) — **answered 2026-09-14 by [ADR-0031](0031-first-boot-setup-access-point.md)**, entered on the user's phone over a setup access point, Phase 13 |
| Cable | [R] | **Appended 2026-10-07, George confirmed** ([ADR-0123](0123-the-network-in-settings-cable-and-wi-fi.md)): *Device*, beside *Wi-Fi*, shown while a cable is plugged in or a fixed address is set for it. Reads *Connected · 1000 Mb/s · address* or *No link*; its sheet sets **Address** *Automatic* (DHCP, default) or *Manual* (address/prefix, gateway, one or two DNS). A manual address is kept only once confirmed from the new address within 60 s, else the old one comes back. The connected Wi-Fi network's sheet gains the same choice and shows signal, speed, band, channel and address (no row of its own). **Built 2026-10-08**, the cable and the Wi-Fi address, both tried on guestpi. |
| Time zone / NTP | [N] | Confirmed as a setting by George, 2026-09-15. The idle clock shows device time, and the image ships no time zone: `gexis` came up as Europe/London and was set to Europe/Berlin by hand on 2026-09-15 — **a reflash loses it** |
| Restrict the API to loopback | [N] | ADR-0028 binds `0.0.0.0` and is unauthenticated by decision; a lock-down toggle is cheap and consistent with the accepted-risk framing below |

### Library and radio — Phase 7

Confirmed as settings by George, 2026-09-17, from
[ADR-0038](0038-library-and-radio-on-the-panel.md) §9. The [H] rows are
hardcoded as Phase 7 builds them.

| Setting | Mark | Notes |
|---|---|---|
| Albums in the New Music strip | [H] | 10, per `design/screens.md`; `NEW_MUSIC_COUNT` in `core/src/gexis_core/library.py` |
| Podcasts excluded from Radio | [H] | ADR-0030; excluded by its `["podcast","items"]` command (ADR-0038 §8) |
| Radio Now Playing shown | [H] | Shown — George, 2026-09-17, closing ADR-0030's open item |
| How long cached library lists are kept | [N] | ADR-0038 §6. Built 2026-09-17 as: until LMS's `lastscan` changes, checked at most every 60 s (`LASTSCAN_CHECK_S`); playlists never cached |
| How many queued tracks the rail reads | [H] | 100, `QUEUE_LIMIT` in `core/src/gexis_core/adapters/lms.py`. The rail lists them from the track playing now; LMS is asked for no more, so a longer queue is truncated rather than paged (George confirmed the row, 2026-09-18) |
| Artwork size requested from LMS | [H] | `cover_<W>x<H>_o.jpg` (ADR-0038 §7). A ladder of four, each the smallest step at or above what the panel draws: 500 now playing (`ARTWORK_SIZE`, `adapters/lms.py`), 300 the album page and 200 the cards (`ARTWORK_COVER`/`ARTWORK_THUMB`, `library.py`), 100 the rows (`ARTWORK_ROW`, both). Corrected 2026-09-18 — the first three had drifted from the rule they were written for |

### Enrichment and lyrics — Phase 8

| Setting | Mark | Notes |
|---|---|---|
| Enrichment on/off | [R] | ADR-0012. **Wired 2026-09-24** (ADR-0059): off means no provider is *asked*, rather than their answers being ignored |
| Confidence threshold | [R] | ADR-0012: below it, show nothing. A confidently wrong artist biography is worse than a blank panel. **Wired and surfaced 2026-09-24** (ADR-0059), read on every ask rather than captured at startup, and it now gates the artwork sweep too: `Head` resolved at 100 and nothing can say it is the right Head. **It had carried `surfaced: false`** — inventoried and not offered — which George found the moment it started mattering: *"I am not seeing the confidence setting in the enrichment menu."* **And it was on the wrong scale**: 0-1 with a 0.05 step, against the 0-100 MusicBrainz scores and `CONFIDENCE_MIN` use, so any value would have collapsed to 0 or 1. Now 0-100%, default 90 - ~~beside the two buttons it governs~~, which it no longer is. **Stayed in Enrichment when the fanart rows left, 2026-09-25.** It sat in that sub-group because it also gates the sweep, but `EnrichmentService` applies it to **every provider's answer for every renderer** - it is what stops a Bluetooth track getting a confidently wrong biography. Under LMS it would have hidden with `lms_enabled` and taken that with it |
| Lyrics on/off | [R] | **Wired 2026-09-24** (ADR-0059): off means LRCLIB is not asked |
| Look up missing artwork | [R] | **Wired 2026-09-24** as the *automatic* half of ADR-0059's album-cover button (George: *"automatic way for sure"*): with it on, a new album gets a cover as it arrives, and the button does the whole library on demand. Off means the Cover Art Archive and the recording-art provider are not asked |
| Artwork lookup for renderers that supply none | [R] | George, 2026-09-12: Bluetooth's absent art is transient — artist/album/title are enough to find it later |
| Enrichment provider API keys, one per provider that needs one | [N] | Confirmed as a setting by George, 2026-09-17: entered by each user, never shipped in the image or the repo, so a provider requiring a key is not ruled out by it. Which providers need one depends on the Phase 8 provider decision |
| fanart.tv key | [N] | Artist pictures (George, 2026-09-18). Without it they come from LMS's own plugin where the server has one, and initials otherwise. A personal key sees a new image about two days after it is added where a project key waits seven (Finding 030) |
| TheAudioDB key | [N] | **Appended 2026-10-05 on George's confirmation** ([ADR-0120](0120-backgrounds-cropped-by-what-they-show.md) §5, *"1.a"*). Optional: empty uses TheAudioDB's free shared test key (`123`, 30 requests a minute). For artist backgrounds, and for the artwork updates after fanart.tv |
| ListenBrainz token | [N] | For the artist page's Popular list only. That endpoint began answering `401 "you need to provide an Auth token"` on 2026-09-18, having answered 200 the same morning; George chose a per-user token over dropping the section. Everything else in ADR-0040 §2 still needs no key |

### System and maintenance

Almost entirely new. That this group barely existed is itself worth noticing.

| Setting | Mark | Notes |
|---|---|---|
| Updates: automatic / manual | [R][N] | ADR-0021's update mechanism. Not hypothetical: on 2026-09-12 a held pin plus a moving archive failed a build outright. **Surfaced 2026-09-30** with the mechanism (ADR-0105 section 6), Manual by default: Automatic installs a waiting release at night (03:00, spread over 90 min), never while playing, and does not retry a release that failed on the device (Finding 105) |
| Release | [N] | **Amended 2026-10-01 (George): read-only, only what this device runs and the channel it follows - `0.3.1 · Testing`; the update moved to *Software update*, below.** **Amended 2026-10-01 by [ADR-0110](0110-the-update-experience.md):** *Check now* and *Update now* are no longer rows; the Release row is a tile with one button (*Check for updates*, or *Update…* when one is waiting) that opens the update modal. **Built 2026-09-30**, the rest of ADR-0105 section 6's Updates screen as George accepted it: a readonly row with what the updater last said (up to date, waiting, installing, or why it did not update), and two actions that start the updater's own units - an install restarts the core, so the core never runs it. Update now asks first. The Device page's `version` row now reads the installed release (ADR-0107) |
| Software update | [N] | **Appended 2026-10-01 on George's confirmation** (*"i confirm the 4 entries from above"*), replacing *Release · Check now · Update now*. A tile under Release: what the updater last found and when (*Up to date · checked today 03:12*, *0.3.2 available*), the waiting release's notes, and one button - *Check for updates*, or *Update…* - opening the update modal ([ADR-0110](0110-the-update-experience.md)) |
| Update channel: stable / testing | [N] | **Appended 2026-09-30 on George's confirmation** (*"I agree"*): *"can it be a setting? This way the user can decide if he wants to try the testing image"*. [ADR-0105](0105-updates-over-the-network.md): a release goes to testing first, then is promoted to stable; both are signed with the one key, so the row only says which the device follows. **Stable** by default. Choosing Testing says that testing releases are tried before everyone else has them. **Back to Stable does not downgrade**: a device ahead of stable stays where it is until stable passes it, then follows stable (settings only migrate forward). In System → Updates beside the row above; built with 13c's Updates screen. George's devices follow Testing |
| Factory reset | [R] | **Appended 2026-10-09, George confirmed** ([ADR-0132](0132-reset-to-factory-settings.md)): *Reset to factory settings*, System, after Restore; an action, no stored value. Wipes everything back to a freshly flashed card - settings, names, networks, identities, downloads, the Lyrion Server's data, and the backups and music kept on the player - at the start of the next boot, which ends in setup. Panel and phone. |
| Personalise | [R] | **Appended 2026-10-18 on George's confirmation** ([ADR-0149](0149-first-use-in-two-parts.md), Phase 14; *"Yes it goes in the list"*): *Personalise*, System, before Back up now; **moved to the top of Display 2026-10-18** (George: *"most of the settings from Personalisation are display related"*); an action, no stored value (confirm *Start*). Opens first use's part 2, *Make it yours*, again: the phone opens on it and the panel shows its code. It starts from what the player has now and changes nothing until *Finish*; *Do it later* leaves everything as it was. Whether part 2 was finished or put off is state (`/var/lib/gexis/personalise.json`), not a setting. Built 2026-10-18 (`personalise`). |
| Settings backup / restore | [R] | **Wired and surfaced 2026-09-25** ([ADR-0083](0083-a-backup-leaves-the-device.md)), George: *"Wire it for both actions - backup and restore."* It had been inventoried, unsurfaced and unwired since this record, and that cost a hand copy over SSH the day the card was reflashed - `settings.db` holds 41 rows including three API keys, and `enrichment.db` held 3,664 enrichment rows and 7,061 notes.<br> Two rows: `backup` writes an archive, `restore` is a `list` whose items are the archives found. **Into a share of its own**, because a backup that stays on the device does not survive the event it exists for; a browser download would reach a phone and not the panel. A restore replaces everything and **reboots**, and says so first |
| Log level / diagnostics | [N] | |
| Debug logs | [R] | **George, 2026-09-28** ([ADR-0103](0103-debug-logs-keep-the-journal.md)): *"Persistent logs based on debug setting in Settings -> System. Off by default."* `debug_logs`, a switch in System. On, the journal is kept on the card across restarts, capped at 100 MB; off, it is in memory, as the image ships it, and the kept logs are deleted. It is not the log level: that row stays [N] |
| API explorer | [N] | **Appended 2026-10-19 on George's confirmation** ([ADR-0152](0152-a-documented-public-api.md), Phase 15): *"Yes, a setting shown next to the debug logs one. You can give it a name."* `api_explorer`, a switch in System after Debug logs, off by default. On, the player serves its API's documentation at `/api`, where every route can be tried against this player (George: *"Allowed for all"*); off, `/api` is not there. Not built yet. |
| Problem report | [R] | **Appended 2026-10-07, George confirmed** ([ADR-0125](0125-a-problem-report-users-can-download.md)): *System*, after *Debug logs*; an action, no stored value. Downloads one zip on the phone page or a computer - logs, versions, hardware, settings without secrets - with addresses, names, networks, shares, accounts, the location, keys and the music's names replaced on the device. Sent through a GitHub issue form or by e-mail. Not built yet. |
| Hardware feedback (was Report this hardware) | [R] | **Renamed 2026-10-07** (George: *"Report hardware trends to lean towards the negative"*; key unchanged, `hardware_report`).<br>**Appended 2026-10-07, George confirmed** ([ADR-0126](0126-hardware-reports-from-users.md)): *System*, beside *Problem report*; an action. A guided check of the DAC and the screen, then a pre-filled GitHub issue. Offered once, unprompted, after a week on hardware that is not *Tested*. Not built yet. |
| Show image version and build info | [R] | **Wired 2026-09-25**, and the gap it describes is closed: the image stage writes `/etc/gexis/image.info` with the git-describe version and the build time, because the `.info` the Makefile writes sits beside the image in `deploy/` where a device cannot read it. **Version** is the surfaced row; **Image build** carries the timestamp and stays unsurfaced. A device flashed before the stage existed reports `unknown` rather than an empty row - except for the build date, which falls back to `/etc/rpi-issue` (pi-gen writes it on every image, ours included), so **Image build** reads `2026-09-19` on the device today while **Version** honestly does not know. **The `?` came off both on 2026-09-25**: the decision they carried was *"readonly and reporting nothing"*, and they now report something |
| Reboot / shut down | [N] | LMS's own menu already offers "Turn Off gexis", so the panel carrying it is consistent rather than novel |
| CPU governor | [H] | The OS default `ondemand`. `performance` was tried and reverted on 2026-09-17 ([ADR-0039](0039-cpu-governor-performance.md)): ~10 °C hotter, no visible improvement. Exposing it means exposing heat and idle power with it |

### Plugins — appended 2026-09-25

**George, 2026-09-25:** *"Add the settings to the inventory, but under
plugins."* A category of its own, given on the same day he said why:
*"we need to separate a plugin from default functionality for a user."*

**This group is not a fixed list.** Every other table here is written down in
advance; this one is whatever is installed. A plugin declares its rows in
`plugin.json`, the core merges them, and **one row per plugin appears here
automatically** — the switch, named after the plugin
([ADR-0086](0086-a-plugin-declares-itself-in-a-manifest.md) as amended). The
three built-in renderers are deliberately **not** in it: they name an existing
row with `enabled_row`, which is how a default says it is part of the furniture
rather than something the user added.

| Setting | Mark | Notes |
|---|---|---|
| A plugin's switch, one per installed plugin | [N] | **Synthesised, not declared** — `<id>.enabled`, labelled with the plugin's name, wired to `systemctl enable/disable --now` on the unit its manifest names. A plugin that could not be switched off is what `docs/DEVELOPMENT.md` calls *"a renderer API wearing a plugin's name"*. Its default is **not** written down: it is whatever `systemctl is-enabled` says about the unit at startup, because a declared default is a copy of something the system already knows and nothing would notice it going stale ([Finding 079](../findings/079-what-the-plugin-contract-carries-to-a-unit.md)) |
| Beszel — `beszel.enabled` | [N] | The agent that monitors this device ([ADR-0087](0087-the-beszel-agent-is-the-first-service-plugin.md)). **Off on a fresh image**, because the stage installs the unit disabled and an unenrolled device should run nothing |
| Beszel — `beszel.hub` | [N] | The hub's address. Not on this device; George runs one already. Exported to the unit as `HUB_URL` ([ADR-0088](0088-a-plugins-settings-reach-its-unit-as-environment.md)) |
| Beszel — `beszel.token` | [N] | From the hub's Add System dialog. `secret`, exported as `TOKEN` |
| Beszel — `beszel.key` | [N] | The hub's own public key, same dialog. `secret`, exported as `KEY` |
| Plexamp — `plexamp.enabled` | [N] | The renderer ([ADR-0090](0090-plexamp-ships-the-way-beszel-does.md)). Off on a fresh image; the switch starts the player and our plugin together |
| Plexamp — `plexamp.claim_token` | [N] | Confirmed by George, 2026-09-25. A Plex claim token, pasted once: the plugin claims the player with it and **the token is consumed**, so the row's value is dead afterwards and its note says so. `secret`. **The player's name is deliberately not a row** — [ADR-0048](0048-how-the-device-name-reaches-four-services.md) already writes one device name to four services and this makes a fifth; a second place to type it is a second place for it to disagree |
| Plexamp — Information from Plex, `plex_info` | [N] | **Appended 2026-11-16 on George's confirmation** ([ADR-0184](0184-plex-information-through-plexamps-claim.md)). A switch beside Plexamp in Sources, **on** by default: artist and album information from the Plex server Plexamp is claimed to, ahead of the internet's (*Artist and album information from your Plex server, ahead of the internet's.*). Greyed with *Claim Plexamp first* while Plexamp is not claimed. The core's own row: the token it uses is lent by the plugin and never stored |
| AirPlay — `airplay.enabled` | [N] | **Appended 2026-10-28 on George's confirmation** ([ADR-0167](0167-airplay-2-as-a-plugin.md)). The plugin's switch, on the Plugins page, tagged *Limited testing*. **On for a player not yet set up** (a new image; first use's presets keep it on), **off for one that updates** (George, 2026-10-28). Nothing else: the name is the device's, no password |

**The three Beszel rows are not in this category.** They live in **System**,
under a sub-heading carrying the plugin's name, and **they disappear with the
switch** — George's shape: *"when enabled then the config fields show up in
system like now in the Beszel subgroup. When the toggle is off the entire
subgroup is off."* A renderer plugin's rows land in **Sources** the same way.

**`secret` is a mask, not a protection.** `GET /settings` serves these values in
full to anyone on the LAN, exactly as it already does for the three API keys
above — stated outright in
[ADR-0083](0083-a-backup-leaves-the-device.md) and unchanged by this.

**Superseded by this category:** *Plugin management* in *Renderers and sources*
above — inventoried [R] from ADR-0016, carried in the registry as an unsurfaced
`plugins` action row, and never built. What it would have opened is this. The
row is kept unsurfaced rather than deleted, with a note in the registry saying
so, because removing an inventoried row is George's call and he has not been
asked for one.

### Four decisions this inventory is waiting on

Marked **[?]** above, gathered here because a settings screen built before
they are answered will encode the placeholders as if they were choices:
`restore_volume_floor_db`, the boot-default-mid-session question, the
maximum volume ceiling, and build self-identification.

### Appended 2026-09-21 — the idle screen's rows

Two rows in the Display table above are **not in the design drop** and are
here because George confirmed them, which is the rule this inventory now
runs under (the 2026-09-20 amendment): `wallpaper_topics`,
`background_interval` and `background_brightness`. One row **in** the drop is
deliberately not built:
`weather_key`, which a key-free provider leaves gating nothing.

Both directions are deviations from the point of truth, so both are written
down here rather than discovered later in the registry.

### Appended 2026-09-28 — Phase 13's rows

Proposed with [ADR-0104](0104-how-the-device-knows-it-needs-setup.md) and
confirmed by George, 2026-09-28 (*"agree. WiFi country not shown."*). The
design's Display step is not a new row: it sets **Headless**, which is [R] and
wired above (ADR-0077).

| Setting | Mark | Notes |
|---|---|---|
| Run setup again | [N] | An action in System. Takes the device back to first-boot setup (ADR-0031) with its current answers filled in |
| Setup network: 90 s at boot, 5 min retry, the name `gexis-setup` | [H] | George's thresholds (ADR-0031 amendment 7). Fixed values, not rows |
| Wi-Fi country | [H] | Taken from the time zone when setup is applied (ADR-0104 §4). **Not shown**, George |
| Clock format — `clock_format` | [N] | 24 h / 12 h, for the idle screen's clock. **George, 2026-09-28:** *"Add the clock setting and also put it into the panel settings, not only setup."* The design's Time step drew it with nothing behind it. In Display, under Clock |
| Playback when the device starts | [H] | **Paused.** George, 2026-09-29, after LMS carried on playing across a restart (*"I was expecting it paused"*; then *"Yes. Agree with your assessment"*). As the device goes down LMS is paused (`gexis-park.service`, George: *"disconnect all renderers upon reboot. It's a fresh start"*); after a power cut, the first start after the boot pauses what the server resumed, once squeezelite has connected. Queue and position kept; a core restart alone does not touch what is playing. Plexamp does not resume by itself (ADR-0091), and Spotify and Bluetooth need a phone to start. Fixed, not a row |

### Appended 2026-09-30 — Phase 13b's rows

Drawn by Claude Design in the 2026-09-30 handoff (`design/source/Settings.dc.html`,
Display → Panel, the first two rows; `design/BUNDLE-README.md`, Phase 13b) and
confirmed by George, 2026-09-30: *"add them to the settings inventory. We will
need them"*. Named apart from the idle screen's *Screen* row and the
turntables' *Rotation* row. Not built yet: they come with Phase 13b's screen
recognition.

| Setting | Mark | Notes |
|---|---|---|
| Attached screen | [N] | A choice from the list of supported screens (grouped by maker, from `foonerd/pi_screen_setup`'s presets, Finding 100). Sets the layout family (Standard or Bar) and the visualiser's skin set. The same list as setup's Screen step, where a recognised screen is confirmed or another chosen. Applies at the next restart |
| Screen rotation | [N] | 0° / 180° (ADR-0109 decision 6, George 2026-09-30: portrait is not designed). 0° is the model's landscape: the two bar screens are portrait panels used sideways (Finding 100), and their list entry carries that turn. Applies at the next restart |
| Screen port | [R] | HDMI 1 / HDMI 2 - which port the screen is on; the picker says what is on each port, and a port with nothing connected is greyed (ADR-0141 D2/D4; George, 2026-10-12: *"I agree to both"*, then *"collapse the 3 hdmi tiles into 1"*). With one port connected the cable decides. Applies at once with a restart and *Keep this screen?*. On a board with one HDMI port: information only (`screen_port_info`). **DSI added 2026-10-23, confirmed by George** ([ADR-0158](0158-dsi-screens.md) D3: *"Agreed. User can still switch if he wants though."*): with a DSI panel connected, *DSI* is listed beside the HDMI ports and is the default; an HDMI port chosen wins |

### Appended 2026-10-04 — Phase 13d's row

Proposed in ADR-0117 decision 3 and confirmed by George, 2026-10-04:
*"Understood the decision now. Let's keep the setting."*

| Setting | Mark | Notes |
|---|---|---|
| Sound card board | [N] | Settings → Audio, and the same choice in setup's Audio step. *Found by itself* (the default: nothing written) or a board from the list (Volumio's, read and corrected). For a board that does not name itself: choosing writes its `dtoverlay=` to `config.txt` and restarts; **if no card appears, the overlay is taken out again by itself** and the row says the board was not found (ADR-0117) |
### Changed 2026-10-04 — Debug logs on by default on Testing

`debug_logs` ([R], ADR-0103) defaults **on** when the update channel is
Testing (George, 2026-10-04: *"all test releases come with the debug on, so
that logs are kept between reboots"*). Stable keeps it off; a choice made
either way stands.

### Appended 2026-10-04 — the bars' wallpapers

Confirmed by George, 2026-10-04 (*"Yes you can"*):

| Setting | Mark | Notes |
|---|---|---|
| Bar wallpaper shape and crop | [H] | On a bar, Pixabay pictures at least 2.4 times as wide as tall, from a 200-result page at 400 px minimum height, are mixed in with the usual ones (ADR-0120 amended 2026-10-23); the idle screen fills a bar with any picture it can crop by up to 70 %, framed at 35 % from the top (George, "C"). Fixed values, not rows |

### Appended 2026-10-10 — the waiting screen and the player's own wallpapers

Confirmed by George, 2026-10-10 (*"Go ahead. Settings lines are fine"*), from
[ADR-0133](0133-the-waiting-screen-and-the-players-own-wallpapers.md) §5. All
in Display:

| Setting | Mark | Notes |
|---|---|---|
| Background: **Gexis wallpapers** and **Space pictures** (the second removed 2026-10-11, George: *"It should be a topic not a background type"*) | [N] | Two new options on `idle_background`, which now also sets the waiting screen's background (ADR-0133 §2). Gexis wallpapers built into the image; Space pictures downloaded from NASA's library and ESA's Webb and Hubble feeds and kept on the player, with a small built-in set until the first download. Neither needs a key. Gexis wallpapers is the default on a new player; an existing choice is kept. Artist pictures show the player's own wallpapers while the LMS client is off |
| Wallpaper styles | [N] | Calm, Colourful, Psychedelic, several at a time (`multi`); default Calm. Shown with Gexis wallpapers |
| Follow the time of day | [N] | Dawn, day, dusk and night pictures by the clock; default on |
| Seasons | [N] | The season's pictures, by hemisphere from the time zone; default on |
| Holidays | [N] | New Year, Christmas and Easter (Western or Orthodox) for the player's country, from the time zone and then the weather location; default on. On a holiday's days its pictures replace the styles (George: *"They replace them. For the time being if option is selected."*). **From 2026-10-11 it governs *Wallpapers online* too**, replacing the topics (George: *"holidays are a toggle that supersede the choice of wallpaper"*); `onlyWhen` names both backgrounds |
| Clock on the waiting screen | [N] | Time, date and the player's name, top left; follows *Clock format*; default on |
| Hint on the waiting screen | [N] | *Start music from your phone* above the source tiles; default on. **Removed 2026-10-18** with the line itself (George: *"Let's remove it together also with its setting"*); settings migration 11 drops the stored value |
| The home screen's background: Background, Wallpaper topics, Wallpaper styles, Follow the time of day, Seasons, Holidays, Background brightness, Change the picture every | [N] | **Appended 2026-10-11, confirmed by George** (ADR-0133 amended, second): the waiting screen's own, `waiting_*`, under *Home screen*, with the Lyrion client off; the idle screen's rows unchanged. **Fresh defaults** (George), not a copy; no *Artist pictures* |
| Section headings: Touchpad, Volume, Photo service and location | — | Not settings: Display's sections from 2026-10-11 (George). *Photo service and location* holds the Pixabay key and the location, shared by both screens |

### Appended 2026-10-12 — the final code review

Confirmed by George, 2026-10-12 (*"Ok"*), from the fixes recorded in
[Finding 119](../findings/119-the-final-code-review.md):

| Setting | Mark | Notes |
|---|---|---|
| A stranded update screen lets go after | [H] | 30 s: when the updater stops without writing an outcome, the panel's *Updating…* lock is released after half a minute and Settings shows what the updater last reported. Fixed, not a row |
| A volume drawer that opened by itself ignores touches for | [H] | 400 ms: a drawer or tray opened by a change elsewhere (a phone, a renderer) takes no touch for that long, so a tap meant for the screen under it does not set the level. One the panel opened itself takes touches at once. Fixed, not a row |

Confirmed by George, 2026-10-12 (*"Confirmed"*), from his answers to the
review's questions the same day:

| Setting | Mark | Notes |
|---|---|---|
| A phone on the setup network holds a configured player off its Wi-Fi for | [H] | 10 min after the setup page was last used, or after the phone was first found on it (`SETUP_ACTIVE_S`); the open page checks in once a minute. A new player is held by any phone. Fixed, not a row |
| Update backups kept | [H] | The newest 3 made before an update (`KEEP_AUTOMATIC`); backups made by hand are never deleted. Fixed, not a row |
| The lyrics-and-info cache's limits | [H] | At least 2 GiB left free and at most 10 % of the card, checked at start and hourly; least recently used answers go first, never the playing track's. Fixed, not a row |
| "No photos" for an artist is asked again after | [H] | 30 days. Fixed, not a row |
| A Settings request with no answer ends after | [H] | 20 s; 120 s for the slow ones (a Wi-Fi join, an address change, backup, a plugin upload or removal, network shares, a problem report's start); 15 min for a restore. Fixed, not a row |

### Appended 2026-10-13 — the meters' gain

Confirmed by George, 2026-10-13 (*"Yes, add it"*), [ADR-0146](0146-the-meters-follow-the-volume-again-with-a-gain.md):

| Setting | Mark | Notes |
|---|---|---|
| Gain (*Visualiser tweaks*) | [N] | −10 to +20 dB in 1 dB steps, default 0 (`meter_gain`). Added to what the needles and the bars show after the volume, in every volume type, Fixed included. Applies at once |
| Needles follow the volume (*Visualiser tweaks*) | [N] | *Half the drop* (default) or *Like a real amplifier* (`meter_follow`; George, 2026-10-13: *"Can you add a setting also [in] visualisation tweaks for switching to a real amp behaviour"*). The bars follow the whole cut either way (Software and Hardware); Fixed shows the recording. Applies at once |

### Appended 2026-10-14 — text size

Confirmed by George, 2026-10-14 (*"Let's do 90 to 130 and the home tiles
stretch to fit the text"*), [ADR-0148](0148-text-size.md):

| Setting | Mark | Notes |
|---|---|---|
| Text size (*Display → Panel*) | [N] | 90 to 130 % in 5 % steps, default 100 (`text_size`). Every font size on the player's own screen, not a phone's; Home's tiles grow with it above 100 %. Applies at once. A zoom of the whole screen was tried first and set aside: the layouts are drawn for one page size |

### Appended 2026-10-21 — a Home Assistant dashboard

Confirmed by George, 2026-10-21 (*"2. Yes"*), [ADR-0156](0156-home-assistant-dashboard-on-the-screen.md):

| Setting | Mark | Notes |
|---|---|---|
| Dashboard address | [N] | The Home Assistant dashboard's URL for this player's room; empty by default, and with it empty nothing of the dashboard shows |
| Dashboard instead of the idle screen | [N] | Off by default; on, during its times (the standby times' grid of hours, quarters and days) the dashboard stands where the idle screen would |
| Dashboard button on the panel | [N] | On by default once an address is set: in the bar's tray, beside the visualiser elsewhere, and on the phone page |

### Appended 2026-12-25 — the progress bar's look

Confirmed by George, 2026-12-25, [ADR-0201](0201-the-songs-waveform-as-the-progress-bar.md):

| Setting | Mark | Notes |
|---|---|---|
| Progress bar (*Display → Panel*) | [N] | *Solid shape* (default), *Separate bars* or *Plain bar* (`progress_bar`): the waveform's two looks, for music from Lyrion's library, on the player's screen and the phone together. *Plain bar* works no waveform out |

## Settled by prior records

- **Output mode switching is not instantaneous.** Confirmation dialogue, and the
  change applies on the next track or after a stop (ADR-0018). Settings that
  change audible behaviour mid-playback need this treatment generally.
- **Controls disappear rather than grey out** when inapplicable (ADR-0018,
  ADR-0014). In fixed output mode there is no volume slider and no mute control
  anywhere, including in settings.

---

## Resolved

### Settings are a separate screen

A peer of library navigation, now playing and the Peppy screen, reached from the
same navigation.

*Rationale:* the inventory above is fifteen settings and will grow — plugins,
themes and every future record add to it. A drawer or overlay does not survive
that growth, and it makes sub-pages awkward. A screen has room for structure.

The cost is a top-level destination on a device whose main job is playing music.
Accepted.

### Text entry is remote-browser only

> **Superseded 2026-09-13 by [ADR-0029](0029-text-entry-on-every-surface.md).**
> A text field, where one exists, is now editable on both the panel and a
> remote browser. There is still no on-screen keyboard — the panel's route is
> an external USB keyboard — and a focused field with no keyboard attached
> does nothing, with no hint, which ADR-0029 records as a knowingly accepted
> exception to ADR-0014. The rationale below is not disputed; only the
> conclusion drawn from it changed. What survives unchanged: **the
> touchscreen displays every setting, including text values.**

**No on-screen keyboard.** Settings requiring free text — idle screen URL, LMS
server address, device name — are editable only from a remote browser.

**The touchscreen still displays every setting**, including text values. Where a
value cannot be edited locally, the screen shows it and states where to change
it. A setting that is invisible on the panel would leave a user unable to see
how their device is configured.

*Rationale:* an on-screen keyboard at 1280x800 is substantial work, and typing a
URL on a panel in a hi-fi rack is unpleasant regardless of how good the keyboard
is. Toggles, choices and sliders — which is most of the inventory — remain fully
editable locally.

#### This creates a first-boot blocker

> **Softened, not closed, by [ADR-0029](0029-text-entry-on-every-surface.md)
> (2026-09-13).** A keyboard on the panel is in principle a route in, but
> nothing designed today provides a pre-network settings surface to type into,
> and the designs carry no text-entry widget.
>
> **Answered 2026-09-14 by
> [ADR-0031](0031-first-boot-setup-access-point.md)** — the third candidate
> below ("a one-off exception permitting local entry for network setup only"),
> in the form of a temporary access point. The device raises its own Wi-Fi,
> serves the setup page from `gexis-core`, and the typing happens **on the
> user's phone**, which has a keyboard. The panel stays display-only, so this
> closes the blocker without reopening the on-screen-keyboard question.
> Scheduled as Phase 13. `firstrun.sh` pre-seeding remains the route for
> development and wins when present.

**Wi-Fi credentials cannot be entered remotely, because without Wi-Fi there is
no remote browser.**

This record does not solve it. It belongs to ADR-0021 (deployment as a flashable
image), and that record cannot be accepted without an answer. Candidate
approaches — pre-seeding credentials at flash time, a temporary access point, or
a one-off exception permitting local entry for network setup only — are noted
here so the problem is not rediscovered.

### Settings are not protected

Consistent with the no-authentication decision for the web UI. Trusted LAN is
the assumption, as it is for moOde and Volumio.

#### Accepted risk

Two settings are reachable by anyone on the network and have consequences:

- **Output mode.** Switching variable to fixed sets the DAC to 0 dB. Into an
  amplifier whose volume was set for an attenuated source, that is very loud.
- **Bluetooth trusted devices.** Clearing them is disruptive and not obviously
  reversible to a non-technical user.

The mitigation is the one ADR-0018 already requires: confirmation, and the
change applying on the next track or after a stop rather than immediately. That
protects against accident. It does not protect against a guest experimenting,
and no protection is offered against that.

An alternative was considered and rejected: making dangerous settings
touchscreen-only, on the reasoning that someone in the room will hear the
consequence. It would have paired neatly with text entry being remote-only —
the settings hardest to type are the safe ones. Rejected because it splits the
settings surface across two devices by risk category, which is harder to explain
than either rule alone.

### One device name

A single name, propagated to the mDNS hostname, the Spotify Connect device name,
the Bluetooth device name, and any future Connect renderer.

#### Sanitising is required and the user will see it

mDNS hostnames permit a narrower character set than Spotify and Bluetooth
display names, which accept spaces and punctuation. So a single stored name must
be sanitised for the hostname while the display names use it verbatim.

**The user will therefore see a different string in one place than they typed.**
The settings screen must show both — the name as entered and the resulting
hostname — rather than silently transforming it.

### Application is mixed

| Setting type | Behaviour |
|---|---|
| Toggles, choices, sliders | applied immediately |
| Text fields | explicit commit |
| Anything changing audible behaviour mid-playback | deferred, with confirmation |

*Rationale:* immediate application lets the user see the result, which is right
for a toggle and wrong for a half-typed URL. The third row is ADR-0018's
existing requirement for output mode, generalised.

## Out of scope for this record

- Which specific settings are exposed to plugins, and whether plugins can add
  their own settings pages. That is part of the plugin contract (ADR-0016) and
  should be decided there.
- First-boot and out-of-box configuration, which belongs with the deployment
  decision (ADR-0021) even though it overlaps Q2.

## Unverified

These bear on the single-name decision and could force a rename to be treated as
a disruptive operation rather than an ordinary setting.

- Whether the mDNS hostname can be changed without a restart, and what that does
  to an open browser session — the user renaming the device from a remote
  browser may disconnect themselves.
- Whether go-librespot and bluez-alsa accept a device-name change at runtime or
  require a restart of the renderer. If a restart is needed, renaming while
  playing would interrupt playback.

---

## Amendment, 2026-09-20 — the inventory is a catalogue, and the design says what is shown

**Status: Accepted — George, 2026-09-20**, reviewing the second design drop
against the device ([Finding 042](../findings/042-the-device-against-the-new-design.md)).

### 1. This record's list is possibilities, not commitments

> *"The current list of possible settings from the ADR is just that, a list of
> possible settings that can be linked, not a written in stone must for all.
> You should consider the list coming from the updated design as the point of
> truth as of now. What is not there is a future possibility, not a must at
> this point."* — George

So the design's **49 settable rows under 7 separators across 6 categories**
are what the panel offers, and this inventory stays the wider catalogue it has
always been. **The 20 rows the design does not carry are not deleted** — asked
directly whether their absence was a decision or an omission, George:
*"decisions. They should still be kept on a list, but not used at this point
in the settings screen."*

[ADR-0044](0044-settings-row-vocabulary.md) §6 adds the `surfaced` flag that
makes the distinction expressible; the registry has no way to say it today.

**What this changes in practice:** a row's presence here stops implying it
will be built, and a row's absence from the design stops implying it was
rejected. Both were being read as stronger than they were — the 2026-09-20
review initially reported the design as *removing* factory reset, backups and
update control, which was never true of a catalogue.

### 2. One name, for every renderer

`device_name` feeds mDNS, the LMS player name, Spotify's advertised name,
Bluetooth's adapter alias **and future renderers**. George, 2026-09-20: *"the
device name will also be the name used for Spotify, LMS and Bluetooth and
probably future renderers."*

**There are no per-service name rows.** `lms_player` and `spotify_name` leave
the screen, and no Bluetooth equivalent is added. This settles a contradiction
the drop carries with itself: `settings.md` says the three become `readonly`
"Advertised name" rows, while its own `INV` has no name rows at all. The
literal is right.

### 3. Renaming requires a restart — the Unverified section above is closed

Both questions it raises are answered, one by ruling and one by measurement.

**By ruling** (George, 2026-09-20): *"Changing device name will require a
restart. We need to make it clear in the design. Maybe under the form of a
text warning."* So a rename is explicitly a disruptive operation, and the
design owes the warning text.

**By measurement**, and it is worse than the section feared — nothing
propagates at all:

| what | where its name actually lives |
|---|---|
| LMS player | `squeezelite.service` — `-n gexis` **inside `ExecStart`** |
| Spotify | `/var/lib/go-librespot/config.yml` — `device_name: gexis` |
| Bluetooth | the BlueZ adapter alias, inherited from the hostname |
| mDNS | the system hostname |

All four read `gexis` because each was set to the same literal at build time.
The daemon's only reference is `__main__.py`'s `"device_name":
socket.gethostname` under `defaults` — **a reader**. And the row is refused:
`PUT /settings/device_name` returns `HTTP 409 {"error": "device_name is not
wired yet"}`.

So the concern that renaming might interrupt playback does not arise in the
form it was written — renaming is restart-gated, so no renderer is restarted
mid-session. It arises instead as **four writes that must all land before the
restart**, which is Phase 9 subphase 9e.

The sanitiser the design specifies (fold accents, lowercase, illegal
characters to hyphens, trim, cap at 63) applies to the hostname only; the
header shows the name **as typed**, then the sanitised hostname, then the
device's address.

### Appended 2026-10-25 — the equaliser

Confirmed by George, 2026-10-25, [ADR-0162](0162-a-simple-equaliser.md):

| Setting | Mark | Notes |
|---|---|---|
| Equaliser | [N] | On or off, kept for each output (the DAC, HDMI, optical); off by default. Off, the output is bit-perfect as before |
| Equaliser preset | [N] | The preset or one of the owner's settings in use, kept for each output; *Flat* by default |
| Your equaliser settings | [N] | Up to ten, named, saved from the bands as set; one list shared by every output |

### Appended 2026-11-03 — room correction for the bass

Confirmed by George, 2026-11-03 (the A/B and countdown rows 2026-11-04, the timeout 2026-11-05), [ADR-0175](0175-room-correction-for-the-bass.md):

| Setting | Mark | Notes |
|---|---|---|
| Room correction | [N] | On or off, kept for each output; off by default. With the equaliser also off, the output is bit-perfect as before |
| Room measurement | [N] | The last measurement and the correction made from it, kept for each output (internal) |
| Microphone calibration | [N] | The 90° file from miniDSP, given by the owner (George, 2026-11-05; downloaded by the player until then), kept for each microphone by its serial |
| Correction target | [H] | A gentle rise below about 80 Hz (+3 dB) |
| Bass limit | [H] | 250 Hz |
| Measurement | [H] | Three positions (George, 2026-11-05; five until then); up to eight cuts per channel of at most 12 dB, stacked where a peak needs more (George, 2026-11-05); sweeps at 60 dB SPL (George, 2026-11-05; 75 dB SPL, then 50 to 60 from the room's noise, until then) |
| Room correction A/B | [N] | With or without, kept for each output and in backups (George, 2026-11-04); *without* keeps the stage in the path with the cuts at 0 dB, *off* takes it out |
| Measurement countdown | [H] | 3 s after the tap at each position, before its sweeps |
| Measurement timeout | [H] | A run waiting for a tap is cancelled after 10 minutes, the output left as it was (George, 2026-11-05) |

### Appended 2026-11-07 — a page from Home Assistant on the screen

Confirmed by George, 2026-11-07, [ADR-0176](0176-a-page-from-home-assistant-on-the-screen.md):

| Setting | Mark | Notes |
|---|---|---|
| Pages from Home Assistant | [N] | On or off for each player, off by default; off refuses every page and closes one shown |
| Page time limit | [H] | 10 minutes when the call gives none |
| Longest time limit | [H] | 60 minutes a call may ask |
| Page heat limit | [H] | 80 °C, or the firmware throttling: the page is taken down |
| Page kept loaded | [N] | The address Home Assistant gives (`gexis.preload_page`), loaded and hidden so a show only reveals it; none until set; kept on the player, not shown in Settings (amendment, the same day) |

### Appended 2026-11-10 — room correction for the full range

Confirmed by George, 2026-11-07 (Phase 30's decisions) and 2026-11-10 (ADR-0177's decisions 1-2), [ADR-0177](0177-room-correction-for-the-full-range.md):

| Setting | Mark | Notes |
|---|---|---|
| Room correction reach | [N] | *Bass* or *Full range*, kept for each output and in backups; a new measurement starts at *Full range*, one from before Phase 30 holds *Bass* until the room is measured again |
| Measured range | [H] | Up to 20 kHz: the sweeps and the chart; the broad corrections stop at 14 kHz (ADR-0177 decision 2, George 2026-11-10) |
| Correction above the bass | [H] | At most 3 dB up or down, broad filters only |
| Target above the bass | [H] | The speaker's own slope in the room, fitted from 300 Hz to 10 kHz |
| Positions | [H] | The same three as the bass's (George, 2026-11-10: whether more help is checked later) |
| Bass target level | [H] | From the speaker's slope line where it meets 250 Hz, for Bass and Full range alike (ADR-0177 decision 1, George 2026-11-10); a measurement from before Phase 30 keeps its own |
| Broad corrections | [H] | Up to six for each speaker above the bass, Q 0.5 to 2 (0.7 to 2.5 octaves wide); a gap under 1.5 dB left alone (George, 2026-11-10) |

### Appended 2026-11-13 — internet radio without Lyrion

Confirmed by George, 2026-11-13, [ADR-0180](0180-internet-radio-without-lyrion.md):

| Setting | Mark | Notes |
|---|---|---|
| Internet radio | [N] | On or off, as each source; on by default and offered in first use (decision 7); the service runs only while a station plays |
| Popular here country | [N] | The country *Popular here* lists; by default the time zone's country, as setup finds the Wi-Fi country (`setup_network.country_for`), changeable |
| Radio favourites | [N] | The player's own list, in the owner's order, kept in its settings and backups; a station added by its address from the phone (decision 4) |
| Stream watchdog | [H] | No audio for 10 s: reconnect, three times, then stop with a message |
| Directory cache | [H] | Each answer kept on the player for a day |
| Low-rate streams | [H] | 32 kHz and below resampled to 48 kHz, so the equaliser and room correction apply |
| Stream reconnect | [H] | FFmpeg's reconnect on, at most 4 s between tries, and a 5 s network timeout: a cut or a freeze goes unheard on a station that buffers more than 5 s; the watchdog handles the rest (confirmed by George 2026-11-14, after [Finding 146](../findings/146-mpv-as-the-radio-engine-on-a-pi-4.md)) |
| Added by address: the check | [H] | A station added by its address is kept only if it plays within 20 s (confirmed by George 2026-11-14) |
| Favourites: how many | [H] | At most 200 (confirmed by George 2026-11-14) |
| Station search: the pause | [H] | Results asked for 300 ms after typing pauses, panel and phone (confirmed by George 2026-11-14) |
| Favourite tiles | [H] | The panel's Radio screen shows at most 7 favourites as tiles; *All N* lists the rest (confirmed by George 2026-11-14) |
| Phone toasts | [H] | *Removed* stays 6 s (with Undo), *… played, and is in your favourites* 5 s (confirmed by George 2026-11-14) |
| Phone's heart: the wait | [H] | The heart on the phone's remote waits 8 s for the player to confirm (confirmed by George 2026-11-14) |
| Station logos: kept | [H] | Each logo the player fetches is kept on it for 30 days; one that could not be had is not asked for again for a day (confirmed by George 2026-11-14) |
| Watchdog: the count again | [H] | 30 s of steady sound and the reconnect tries count from 0 again (confirmed by George 2026-11-14) |
| Genres and languages listed | [H] | *By genre* lists the 200 best-filled genres, *By language* the 120 best-filled languages; search finds the rest (confirmed by George 2026-11-14) |
| A play: the directory's wait | [H] | A play waits up to 3 s for the directory's count and address, then plays the kept address (confirmed by George 2026-11-14) |

Counting a play with the directory has no setting (decision 5).

### Appended 2026-11-14 — the player's own name after a clash

Confirmed by George, 2026-11-14, [Finding 148](../findings/148-plugins-port-block-lost-at-reload.md):

| Setting | Mark | Notes |
|---|---|---|
| Name repair after a clash | [H] | When avahi announces the player as `<name>-2`, the player asks for its own name every 2 min, five times, then once every 30 min (`mdns-name.sh`) |

### Appended 2026-11-23 — room measurement reworked

Confirmed by George, 2026-11-23, [ADR-0187](0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md) and [Finding 158](../findings/158-room-measurement-five-positions-on-sofapi.md):

| Setting | Mark | Notes |
|---|---|---|
| Positions | [H] | Five, around the head: the head; 40 cm left and 15 cm up; 40 cm right and 15 cm down; 30 cm in front; 30 cm above (replacing three; a measurement keeps its own number) |
| The head's weight | [H] | The head counts as much as the other four together, in the bass and above it |

The chart's *Each position* switch is not kept (ADR-0186, amended 2026-11-23), so it is no setting.

### Appended 2026-11-23 — the speaker check

Confirmed by George, 2026-11-23, [ADR-0187](0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md) D1-D2, C2:

| Setting | Mark | Notes |
|---|---|---|
| Level match between the speakers | [H] | Always, in full: the louder turned down by the whole measured difference, no warning; nothing matched unless two readings agree within 0.25 dB; at most 12 dB |
| The speaker check | [H] | Always before measuring, no skip: distance, wiring and level at the head, left and right at position 2 |

### Appended 2026-11-24 — the speakers aligned on their own, the ringing and the dips

Confirmed by George, 2026-11-24, [ADR-0188](0188-speakers-aligned-on-their-own.md) and [ADR-0187](0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md) D7-D8:

| Setting | Mark | Notes |
|---|---|---|
| Speakers (the alignment) | [R] | On or off, kept per output; its delay and level play with room correction on or off; *Hear it without* takes it out too |
| When room correction no longer fits | [H] | A check after a measurement that would move the speakers' sum by more than 1 dB from 20 to 250 Hz says so; switching the alignment off is not warned about |
| The ringing shown | [H] | At 0.2 s, in the four third octaves that rang most before, per speaker |
| The dips explained | [H] | 3 dB or more under the target, three at most, a sixth of an octave apart |

### Appended 2026-11-25 — the check's take-out, the level asked, the room's history

Confirmed by George, 2026-11-25, [ADR-0187](0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md) (amended 2026-11-25; D10-D12) and [ADR-0189](0189-room-page-three-steps-history.md):

| Setting | Mark | Notes |
|---|---|---|
| Room history | [H] | Every measurement and speaker check kept per output, each its own file; no limit, none deleted (a factory reset clears it) |
| Going back to a measurement | [R] | *Go back to this one* in *Earlier*: its correction plays again, with its alignment when close to today's, otherwise the choice of its alignment or today's |
| What the check takes out | [H] | A broad correction above the bass that leaves the five positions further from the target at its frequency, the head counting half, compared to 0.1 dB; the bass's cuts not judged |
| The check's level | [H] | Lower than the run's only by what the sweeps lack in room for the corrections' raise |
| The positions' drawing | [H] | The moves in turn on a loop; still, side by side, with the phone set to reduce motion |
| A level short of the aim | [H] | More than 1.5 dB under 60 dB: the run stops before any sweep, *Try again* or *Carry on anyway* (from 45 dB and 15 dB over the noise; under that *Try again* only); the speaker check on its own too |

### Appended 2026-12-02 — Spotify Soloist as a plugin

Confirmed by George, 2026-12-02, [ADR-0190](0190-spotify-soloist-as-a-plugin.md) D4-D5 and C10 (the plugin's own settings):

| Setting | Mark | Notes |
|---|---|---|
| Spotify key | [R] | A masked row in the plugin's settings, with a link to Spotify's page and short steps; checked when saved, and the row says when Spotify refuses it; with none, the player does not appear as Soloist |
| Send crash reports to Spotify | [R] | Off as it comes; off, no crash dump leaves the player |
| Normalisation | [H] | Off, written into Soloist's prefs and each account's after its first login (an account's first session may be normalised until a pause) |
| Lossless | [H] | On, written the same way |

### Appended 2026-12-06 — the equaliser's margin

Confirmed by George, 2026-12-06, [ADR-0162](0162-a-simple-equaliser.md) (amended 2026-12-05 and 2026-12-06):

| Setting | Mark | Notes |
|---|---|---|
| Equaliser margin | [N] | `eq_margin`, under Audio: how much more than the curve's highest point the stage lowers whenever a filter is in it; 0-6 dB in 0.5 dB steps, 3 by default. A hidden setting: not shown in Settings, changed through the API, kept in backups; the core restarts to use a new value |

### Appended 2026-12-13 — balance and a fuller equaliser

Confirmed by George, 2026-12-13, [ADR-0197](0197-balance-and-a-fuller-equaliser.md) C5, C7 and C8:

| Setting | Mark | Notes |
|---|---|---|
| Balance | [N] | `balance`, under Audio, kept for each output and in backups; *Centre* by default, up to 12 dB off on either side in 0.5 dB steps (the far side turned down) |
| Loudness | [N] | `loudness`, under Audio, on or off, kept for each output and in backups; off by default; hidden, and not heard, under Fixed volume |
| Crossfeed | [N] | `crossfeed`, under Audio, *Off*, *Light*, *Medium* or *Strong*, kept for each output and in backups; *Off* by default |
| ~~Loudness's strength~~ | replaced | **Replaced 2026-12-14** by *Loudness starts below* and *Loudness strength* (below; ADR-0197 G8, George). Before: none at −10 dB and above on the volume's dB scale, all of it at −30 dB and below: +7 dB at 70 Hz, +4 dB at 3.5 kHz (to be tuned by ear) |
| Your equaliser settings: their kind | [N] | Each of the ten is *ten bands* or *parametric* (up to twelve free bands a side); a headphone profile taken from OPRA is saved as one of them |

### Appended 2026-12-14 — loudness's start and strength

Confirmed by George, 2026-12-14, [ADR-0197](0197-balance-and-a-fuller-equaliser.md) G8 (they replace the fixed row above):

| Setting | Mark | Notes |
|---|---|---|
| Loudness starts below | [N] | `loudness_start`, under Audio, kept for each output and in backups: the volume, in per cent of the slider, at and above which loudness adds nothing; all of it 20 dB lower. 10-100 in steps of 1, 65 by default (about −10 dB on the shipped curve). Its sheet's *Use the volume now* takes the volume playing. Shown while Loudness is on and the volume is not Fixed |
| Loudness strength | [N] | `loudness_strength`, under Audio, kept for each output and in backups: the bass added at its fullest, 1-10 dB in 0.5 dB steps, 7 by default; the treble rises with it at 4/7. Shown while Loudness is on and the volume is not Fixed |

### Appended 2026-12-16 — a member's Lyrion player not found yet

Confirmed by George, 2026-12-16, [ADR-0198](0198-fixes-from-the-full-check.md) F16:

| Setting | Mark | Notes |
|---|---|---|
| A Lyrion player not found yet | [H] | 60 s (`LYRION_FIND_S`): after a start, a player whose Lyrion is on but whose own player Lyrion has not found yet counts as unknown, not absent, and leaves the group's chain as it is; past that, it counts as having no Lyrion |

### Appended 2026-12-16 — loudness's strength to 20 dB

Confirmed by George, 2026-12-16, [ADR-0197](0197-balance-and-a-fuller-equaliser.md) G12 (it widens the row above):

| Setting | Mark | Notes |
|---|---|---|
| Loudness strength | [N] | `loudness_strength`: 1-20 dB in 0.5 dB steps, 7 by default; 20 dB is CamillaDSP 4.1.3's own most for its Loudness filter. The drawer's, the bars' and the phone's slider go *Off* to 20 dB |

### Appended 2026-12-31 — loudness's default strength

Confirmed by George, 2026-12-31, [ADR-0197](0197-balance-and-a-fuller-equaliser.md) G13-G15 (it replaces the row above):

| Setting | Mark | Notes |
|---|---|---|
| Loudness strength | [N] | `loudness_strength`: 1-20 dB in 0.5 dB steps, **9.5 by default** (7 before): the bass added 20 dB below where loudness starts; more below that, up to 20 dB. No treble |
