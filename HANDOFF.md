# Handoff

Last updated: 2026-12-18 (on R2D2).

## Start here

Branches: **`docs`** in the main checkout holds the documents and shared
work; **`next`** in `~/projects/gexis-player-next` is the release branch, and
`docs` is merged into it after each docs change. A phase's work has its own
branch (`ph-…`), merged into `next` once George's tests pass. A release is
built from a worktree made at its tag, then removed.

**GitHub checks every push**: *Core tests* (Python 3.13) and *UI build*;
`main`'s ruleset requires both and a pull request; merged branches are
deleted by GitHub; Dependabot sends security alerts only.

**The public roadmap is the GitHub wiki's *Roadmap* page** (2026-10-18; its own
repository, `gexis-player.wiki.git`): Now, Next (the next two phases), Later,
and the ideas as Must / Should / Could. It follows `docs/DEVELOPMENT.md`'s
phases; change it when a phase opens, closes or moves, and show George first. History: `docs/HANDOFF-ARCHIVE.md`
(search it; never read it whole).

**Testing: 1.23.0** (2026-12-18, at George's word: serial 85, read back
from `gh release download channels` with a good signature; notes approved
by George 2026-12-18): Phase 42 (ADR-0197: balance, free bands and shelves
for each channel, OPRA's headphone profiles, crossfeed, loudness),
ADR-0198's fixes (F1-F26), ADR-0199's low findings, a skin's own controls
reaching the core (ADR-0195 C4), and the visualiser's host restarted by an
update unless it is on the screen (seen on sofapi 2026-12-18). Release run
50268591833, the tag on the notes commit (d59045c2); core suite 4026
passed on the release branch. **PR #128** merged by George 2026-12-19,
with one commit after the tag: README's *Download and install* names
1.22.1; `main` merged into `docs` and `next`. Follow-ups:
vite 8.3.3 -> 8.3.7 (Dependabot #64/#65, the dev server only, not shipped)
on its own branch.

**Stable: 1.22.1** (2026-12-17, at George's word: `publish.sh --promote
r1.22.1`, Stable serial 23, read back from `gh release download channels`
with a good signature; `releases/latest` is r1.22.1, its image's checksum
file there matches and its signature is attached). It carries 1.21.0 and
1.22.0, so Phases 40 and 41 are closed. README's *Download and install* on
`main` names 1.22.1 since PR #128.

**Next: `fix-library-rescan`** (ADR-0191 amended 2026-12-18, C9-C11):
found by George on sofapi with 1.23.0's preview - albums Lyrion had lately
added did nothing when tapped on Home, after a scan of Lyrion's (09:10) had
given them new ids; 1.22.1 has the same gap. The core reads `lastscan` once
a minute by itself and raises `library_revision`; the panel then reads
Home again and forgets what it held by id; an album that answers 404 from
Home's row or an artist's page is found again by title and artist, and the
core looks at `lastscan` at once on that 404. 755c6dfd in
`~/projects/gexis-fix-rescan`, core suite 4037 passed; on sofapi as a
preview at George's word since 2026-12-18 11:20 (run 50270930724, with
1.23.0's `gexis-system`). Waiting for his look, then into `next` and 1.23.1
for Testing.

**The feature-request review** (2026-12-03) is done: every decision in
`~/projects/scratch/room-research/feature-review-decisions.md`, the ideas
on the wiki Roadmap (Should and Could), FAQ answers added. Left: Music
Assistant over AirPlay (blocked: R2D2 lets only SSH in), Lyrion add-on
trials (George's OK at the time), George's hardware checks (a WPA3-only
router, a USB SSD).

**Phase 39, the equaliser and multiroom through the amplifiers**
(`ph-amp-measure`, added 2026-12-06 by George): Phase 37's acceptance 5
made a phase of its own, the phase now that 38 is closed.
Two sessions with George present, each a finding - B, the equaliser through
sofapi's amplifier, CamillaDSP's capture peak included; C, multiroom with
shelvespi for an hour of radio - prepared in
`~/projects/scratch/ph37/acc5/PLAN.md` (to-dos `eq-measure`,
`ph22-measure`). Nothing run on a player yet; shelvespi only at George's word.

**Phase 40, Lyrion's own menus: the look** (ADR-0118 K-U): closed
2026-12-17, on Stable in 1.22.1. Not read on a real server: Popular
Artists' plays, an app's own context entries.

**Phase 41, the visualiser on Glass** (ADR-0195, Finding 167): closed
2026-12-17, on Stable in 1.22.1. George found that day that a skin's
play, pause, stop, progress bar, shuffle and repeat did nothing (the host
passed on only toggle, next, previous and the volume); fixed on
`fix-glass-controls` (5a003d15) for the next Testing release. Evidence kept in
`~/projects/scratch/ph41/fulltest` and `c23test`. For George later: 39
skin folders carry upstream's own brand format icons; placements left as
upstream drew them (on bezels, weak contrast, bars a few px past a panel,
needle tails in a letterbox band).

**Phase 42, balance and a fuller equaliser** (`ph-eq-balance`, added and
started 2026-12-13 by George, beside 39): the Roadmap's *Balance* and *A
fuller equaliser* as one phase. Investigated, decided (George: the
recommendation on each of G1-G7, G3 at ±20 dB; the rest Claude's, C1-C17 in
ADR-0197) and built the same day on `ph-eq-balance` in
`~/projects/gexis-player-ph42`: core suite and UI build green, screens
checked with made-up data (`~/projects/scratch/ph42/run.sh`, a mocked
core). Shown to George at the end of the build; at his word **on sofapi
since 2026-12-13 21:25** (release run 49158621697: core
`1.22.1+git17.9d7bc55`, ui `1.22.1+git12.6ef6c2c`, player
`1.22.1+git18.f5b6164`; each install gated, dry run first, nothing removed;
the core restarted, NRestarts 0; the kits removed). **Measured the same
evening, silently** ([Finding 169](docs/findings/169-balance-and-a-fuller-equaliser-measured.md):
a second CamillaDSP on stdin and a file, the core's own configuration): a
jump in the response clicks with the state kept, so far moves go in parts
and steps are ducked (C18, C19); the loudest settings clipped only in a
stream's first 60 ms, the faders' ramp, now off at the start (C20, seen on
the real stage: 0 ms at *Starting*, 200 ms after); OPRA's list cost the core
120 MB, now read by its own process (C21). Settings' three rows and OPRA's
fetch checked through sofapi's core, each value put back. The manual's panel
pictures retaken from made-up data (a24502fb). Settings rows appended to
ADR-0022 on George's confirmation (2026-12-13). **2026-12-14, G8** (George,
after comparing Yamaha's variable loudness knob): loudness's start (a volume
per cent, 65) and strength (1-10 dB, 7) are settings per output; built
(5bdee528), checked on panel, bars and phone with made-up data; on sofapi
as a preview since 17:17 (George's word; gated, dry run first, 3 upgraded,
nothing removed; core 1.22.1+git19.5bdee52, NRestarts 0; the strength
written through the core and put back; kit removed). The two rows are in
ADR-0022 on his confirmation (5862ffb2), replacing the fixed strength row.
**2026-12-15, G9** (George): a Loudness switch beside the equaliser's and
room correction's quick controls - a row under room correction's in the
panel's volume drawer (which now scrolls when taller than the screen), a
chip in the phone's volume row (kept there by George with the volume bar
133 px of a 390 px phone); the bars' in the equaliser band, as the tray had
no room (C23). Built (67207024 on `ph-eq-balance`), checked with made-up
data on panel, bars and phone and a tap through the mocked core; manual,
FAQ and technical guide updated, the drawer's picture retaken (demo
library). The manual's phone remote picture predates room correction's and
loudness's chips. Preview built (release run 49548171471, green; Tests
green): ui and player `1.22.1+git20.6720702`, the core unchanged at git19;
in `~/projects/scratch/ph42/preview4`. On sofapi since 14:21 (George's
word; gated, dry run first, 2 upgraded, nothing removed; core restarted,
NRestarts 0; the served bundle the new build; kit removed). **G10, the
same day** (George, seeing the switch): one slider, Off to 10 dB, in its
place; the phone's chip opens a sheet with it (C25), the bars' band holds
it (C26). Built (91273bd9), checked with made-up data on panel, bars and
phone, each move read back from the mocked core; the drawer 813 px at
130 % text with other players on a 711 px screen, scrolling. Preview
(release run 49552243414, Tests green): ui and player
`1.22.1+git21.91273bd`, the core unchanged; on sofapi since 14:41 at
George's word (gated, dry run first, 2 upgraded, nothing removed; core
restarted, NRestarts 0; the served bundle the new build; kit removed).
**G11, the same day** (George, asking whether Balance shows the room
check's level change): Balance's note names room correction's level match,
which it adds to (C27; `room_correction.level_note`). Built (47d6a970),
checked with made-up data on the phone, the panel at 711 px and 130 % text
and a 1200 px bar; manual, FAQ and technical guide updated. Preview (release
run 49625556793, Tests green): core and player `1.22.1+git22.47d6a97`, the
ui unchanged at git21; on sofapi since 20:39 at George's word (gated, dry
run first, 2 upgraded, nothing removed; core restarted, NRestarts 0, no
errors; the note's room sentence present; kit removed). **G12, 2026-12-16**
(George, after asking whether the slider worked - read on sofapi: the filter
as set, +2.9 dB of bass at his level): loudness's strength up to 20 dB,
CamillaDSP's own most (C28). Built (d626984b), checked on the mocked core
(drawer, 1200 px bar, read back 20 and 7); docs updated; the preview to
follow merged into `fix-preview`. **On sofapi since 12:27 on 2026-12-16** at
George's word (release run 49759660422, Tests green; dry run first: core,
ui, player `1.22.1+git56.e1257e6`, nothing removed; core restarted,
NRestarts 0, no errors; the served bundle the tested build; kit removed).
**A live stutter test on sofapi** (George's word, 2026-12-16, runtime only,
undone by a restart of those services): the kiosk's Chromium at nice 10,
the Soloist PipeWire's data-loop, Soloist's audio threads and CamillaDSP's
threads at SCHED_FIFO 20; the record of the threads' earlier settings went
with `stutter-trace/` on 2026-12-19, and a restart of those services
restores their defaults. The recorder compared with the
morning's waits (up to 43 ms) and dips (26 ms) at song changes. **Open:** the defaults by his ear, the visualiser beside the stage. Kit: `~/projects/scratch/ph42/meas/`;
research notes `~/projects/scratch/ph42/research.md`.

**ADR-0182 in `main`**: `.github/workflows/upstream.yml` runs
`packaging/upstream-daily.sh` daily (a bump branch for a part packaged here,
an issue otherwise). *Allow GitHub Actions to create and approve pull
requests* on since 2026-11-18 (George). The ADR's *Claude's choices*
confirmed by George 2026-11-21.

**The plugin catalogue**: `gcarstoiu/gexis-plugins` (local
`~/projects/gexis-plugins`; `tools/publish.sh` with
`GEXIS_CATALOGUE_GNUPGHOME=~/projects/gexis-catalogue-key`), serial 13; its
pull requests are George's to merge, or Claude's at his word. Its listing
check runs on `pull_request_target` only through a repository Actions
policy (ADR-0168, amended 2026-12-07: GitHub blocks that event in public
repositories by default from 2026-12-02). The key's
master and revocation certificate wait in
`~/projects/gexis-catalogue-key-for-george` until George has them. The
mocked-screen checks (`~/projects/scratch/dpad`, `ph24`, `ph26/sources`)
build from `~/projects/gexis-player-next` unless `WT` names a worktree;
`ph40` mocks Lyrion's own menus (made-up tree, its own `ui-dist` built
from `next`).

**Roon** (Phase 26, closed): `gcarstoiu/gexis-roon` (local
`~/projects/gexis-roon`) 0.2.1, pinned in `packaging/roon/pins.sh`. **Left
open** (ADR-0172, *Built*): Roon took the output back eight seconds after
Lyrion took it, the cause not established (0.2.1 logs the pause's answer
and the loopback's states); not measured: bit-perfect, rates above 44.1 kHz,
a group, the plugin off and on, Roon Bridge's own update.

**Open, small:** a preview's download still holds the skin packs (1.1 of
1.2 GB) though `release.yml` excludes them.

**sofapi runs hot** (2026-11-21): 78 °C with no page; a Home Assistant page with one camera was closed for the heat twice (Finding 157). ADR-0176 P8 kept as it is; George is bringing the temperature down.

**The players** (2026-12-12): all four on 1.22.1 through their updaters
(George: all players; 13:23-13:29, each gated and dry-run first: 2
upgrades on sofapi and guestpi, from the preview, 5 on shelvespi and
bedroompi, nothing removed, no Debian package, no reboot); dpkg clean, the
core and meter up, NRestarts 0, no warning but the old core's one lost
go-librespot connection during its upgrade (back in 5 s), no failed unit
but bedroompi's backlight (#119: its backlight refused a brightness write
at the core's start; cause not looked into). bedroompi is headless, its
visualiser off by design. sofapi: room correction on, Spotify Soloist
0.1.8 on with George's key, a USB isolator on its DAC's cable, the DAC's
PCM filter *Sharp roll-off*; once fell silent after an install while a
stream ran (Lesson 98, cause open); its DevTools port off again since
2026-12-12 09:21. AirPlay on at guestpi only. Each has its own Lyrion
server; Lyrion stops on a player that leaves its sync (Lyrion's own).

**The test venv imports the core from `~/projects/gexis-player-next`** (an
editable install): in another worktree run the suite with `PYTHONPATH=src`
from its `core/`, or it tests `next`'s code. **A preview is built on GitHub**
(`gh workflow run release.yml -f ref=<branch> -f kind=preview`, then `gh run
download <run> --name packages`): the whole set of one commit, which a preview
of core needs (the player meta-package pins it exactly).

**Deferred until a bug report** (George, 2026-10-21): a first start after a
screen change may miss full-screen (the HMTECH 10.1"; to-do
`first-start-fullscreen`).

**Open:**
- **#117 and #118** (Phase 38): the equaliser's stage's two stops left as
  they are - Squeezelite's change of rate at once, and go-librespot's
  seeks. P4 (a refused account playing) a watch item on the to-do list.
- **Full check of the player, 2026-12-15** (George asked for it; read-only,
  14 areas, each finding checked by one or two skeptics): the frozen copy
  `~/projects/gexis-player-audit` (ph-eq-balance at 47d6a970); report in
  `~/projects/scratch/audit-1215/findings.md` (kept off the repository
  until fixed). 8 high, 18 medium, 43 low; 2 refuted. George chose to fix
  every high and medium together (2026-12-15): **ADR-0198** F1-F26.
  - **Built 2026-12-16**, each with a test that failed before, on local
    branches from `main`: `fix-volume-safety` (F1-F8), `fix-reclaim-and-room`
    (F9-F12, with the report's L5 under F10), `fix-group` (F13-F16),
    `fix-hardening` (F17-F20), `fix-start-screens-plex` (F21-F23);
    worktrees `~/projects/gexis-fix-*`. F24 and F26 on `ph-eq-balance`
    (571f2fbe). **F25 waits** for F1/F2 to reach `ph-eq-balance` through
    `main` and `next` (it reads Fixed as they leave it).
  - **Preview branch** `fix-preview` (`~/projects/gexis-fix-preview`):
    `ph-eq-balance` with the five merged, no conflicts; sofapi keeps Phase 42.
    Full suite 3877 passed; Tests green on all six branches; release run
    49742793302. **On sofapi since 08:59 on 2026-12-16** at George's word
    (gated, dry run first: 6 upgraded - core, ui, player
    `1.22.1+git54.81ef64b`/ui git52, system git5, lyrion-server git3,
    go-librespot 0.10.8-5 - nothing removed; core restarted, NRestarts 0,
    no errors; no failed unit; the Lyrion server is off there, as before;
    the served bundle the tested build; kit removed).
  - **Owed on a device:** a finger on the phone's volume bars (F7), two
    Bluetooth phones (F6), pairing a phone and a device with no code (F17),
    the setup network closed to the shares (F20), groups leaving Lyrion
    (F13, F14), a core start with a refused plugin (F22), the Lyrion and
    go-librespot postinsts on upgrade (F18).
  - `LYRION_FIND_S` (60 s, F16) in ADR-0022 as [H], confirmed by George 2026-12-16.
  - **The 43 low findings** (ADR-0199): fixed in five groups on
    `fix-low-stage`, `-sources`, `-plugins`, `-device`, `-ui` (worktrees
    `~/projects/gexis-low-*`), each **reviewed 2026-12-17** by a reviewer
    of its own (every item does what it says; each fix's test fails on the
    code before it); what the reviews found fixed on the same branches, the
    rest listed in ADR-0199's *Reviewed*. Merged into `next` with the rest
    for 1.23.0 (below). B1's wording in a noisy room is a decision for
    George, not yet asked.
  - **F25** still waits (reads Fixed as F1/F2 leave it): after 1.23.0.
- **A stutter at Spotify song changes, 2026-12-15** (George, on sofapi,
  Soloist, room correction on): not #118 - the plugin's output stayed open
  17:42-18:04, the core caught no stop of CamillaDSP and CamillaDSP logged
  no underrun. Lead, not proven: Soloist's PipeWire and audio threads run
  at ordinary priority (TS, nice 0) beside the panel's browser. The
  recorder on sofapi ran 2026-12-15 to 12-19; stopped and its folder
  removed at George's word on 2026-12-19, its log kept in
  `~/projects/scratch/stutter1215/`. The 12-16 priority changes were still
  in effect on 2026-12-21 (the kiosk's Chromium at nice 10, CamillaDSP's
  and Soloist's PipeWire's threads at FIFO 20; Soloist itself restarted):
  undone by restarting those services, when George says.
- **Not checked:** iOS's handling of `interactive-widget` (the mini player
  on the phone's keyboard); Android's is.

**The Home Assistant integration**: `gcarstoiu/gexis-player-homeassistant`
0.7.0, seen by George 2026-11-21 (local `~/projects/gexis-player-homeassistant`, tests on
`~/projects/ha-venv`). **HACS's default list**: hacs/default#12691 waits for
HACS's maintainers - do not ask them for a review (their template).

**BedroomPi and GuestPi cannot reach each other** (2026-11-14): the mesh,
not the player - each is on a different access point and nothing sent
straight between them arrives. Each lists the other through ShelvesPi
(*Can't group from here*, ADR-0136 item 5). Probes in
`~/projects/scratch/ph31/dbg/`.

Phases and their IDs: `docs/DEVELOPMENT.md`. MPD parked (ADR-0151). **Raspberry
Pi Imager** (ADR-0159, a task): Imager's own list stays open as it is
(George, 2026-10-24).

The shared to-do list (an artifact with a `todos` collection; its address is
in Claude's memory, not here) holds the open items with their detail.

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-12-12, after 1.22.1's PR #127**: the worktrees and branches of
`fix-credits`, `fix-idle-cpu`, `fix-updater-dbus`,
`bump-shairport-sync-5.8.2` and `release-1.22.1` removed (here and on
GitHub); the preview's packages, Shairport Sync's source and the test
folders in scratch (about 200 MB); free space 226 → 227 GB; nothing in
`image/deploy/`, `packaging/out/` or the players' `/tmp`, no DevTools port
or tunnel open; HANDOFF trimmed (1.22.1's preparation, the updater and
dbus, idle CPU, the players and the clean-up blocks archived verbatim);
the ADR indexes complete (189); nothing to replace in tracked files.

## Phases

**Now: 39**, the equaliser and multiroom through the amplifiers (above),
George present; **42** on Testing (1.23.0), closing at Stable; MPD parked.
Closed: 0-32, 34, 35, 37, 38, 40 and 41 - 40 and 41 on 2026-12-17 with
1.22.1 on Stable (renumbered from 33 and 36 on 2026-12-07 so that the
numbers follow the order; 33 and 36 left unused), 38 on 2026-12-07 (George; its later steps not at hand
but the hand-over to the phone), 37 the same day with 1.20.0 on Stable, 32 on 2026-11-21 with
1.18.1, 34 the same day without being built (Finding 155). Each phase has a stable ID; what a closed
phase left is in its *Closed* paragraph in `docs/DEVELOPMENT.md` and on the
to-do list.

## Machines

| Name | What it is |
|---|---|
| R2D2 | Dev machine. CachyOS, **fish shell** (use `bash -c` for loops). Docker `data-root` `/home/docker`. Claude builds here; George flashes. |
| sofapi, the bar (ShelvesPi), guestpi, bedroompi | Test players, Pi 4 (bedroompi: the Waveshare 10.1" DSI-TOUCH-A, Phase 17). Reached by SSH key as `pi`; host keys in `~/projects/scratch/known_hosts`. |
| rig | Pi 4 reference for Findings 002-004. Not a test target. |
| LMS server | George's Lyrion server, for manual tests. CI must never depend on it. |

## Things that will bite

The full list, with how each was found, is in the archive (2026-10-12 block).

- **Building or releasing: read `docs/BUILD-TRAPS.md` first** (moved
  there from here, 2026-10-29).

**On the players**
- **DSD silence is the byte `0x69`**, not zero; never play `/dev/urandom` or
  zeros as DSD - at Fixed it reaches the amplifier at full scale.
- **Uploaded plugins run as systemd dynamic users, which the system bus
  refuses** on our image: what a plugin needs from the system goes through
  the core (`announce`, ADR-0142).
- **A flash wipes what the device learned: back up from Settings first** and
  keep the archive outside the repository (`core.toml` can carry a
  per-display `idle_url`).
- **The journal is in RAM unless *Debug logs* is on** (ADR-0103): a reboot,
  including a restore's, loses the logs - capture first.
- **Never reference an ALSA card by index**; use `hw:sndrpihifiberry`.
  `ctl.output` as well as `pcm.output` in `output.conf`; no `type plug` in the
  `output` chain.
- **Only Squeezelite may use `output_wait`** (ADR-0095): two waiters
  deadlocked the core.
- **Plexamp restores its queue on every start** - anything that starts it
  outside `plexamp.service` bypasses `plexamp-start-idle` (from ADR-0174:
  outside its plugin, which clears it first).
- **BlueZ's `discoverable on` lapses after 180 s** unless the timeout is set;
  read `bluetoothctl show` back.
- **amixer's value line differs by control** (`Playback` word or not; mono
  controls print `Mono:`); `get_raw()` parses all three.
- **The 13.3" panel's setup jams the Pi's Wi-Fi** (2026-10-05); use a cable
  with it.

**In the repository**
- Every file we author under `core/src/gexis_core/` starts with
  `# SPDX-License-Identifier: GPL-3.0-or-later` (ADR-0025).
- No LAN addresses, MAC addresses, network names, `claude.ai` links or
  session ids in any committed file or commit message.

## Working agreement

As in `CLAUDE.md`: George is product manager, Claude implements; ADR before
architecture; findings state their scope; George merges every PR into `main`.
