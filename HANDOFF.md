# Handoff

Last updated: 2026-12-26 (on R2D2).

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

**1.23.2** (Testing 2026-12-23: serial 87, read back from `gh release
download channels` with a good signature; notes approved by George
2026-12-23): `fix-eq-reconnect` (ADR-0162 amended 2026-12-22) - on sofapi,
Spotify through Soloist showed as playing with nothing heard (George,
2026-12-22) after a CamillaDSP restarted with the core running. The client
now sends a failed command once more on a new connection, and the check
every 2 s makes a failed start again. Release run 51266849201, the tag on
the notes commit; core suite 4042 passed on `next` after the merge.
**PR #131** merged by George 2026-12-23 (Vite 8.3.7 with it); `main`
merged into `docs` and `next`, `fix-eq-reconnect` and `fix-vite` and their
worktrees removed. No player is on 1.23.2 yet; of the system's packages only
Chromium changed since 1.23.1 (156.0.8078.159). **Not yet heard:** the preview is on sofapi,
CamillaDSP restarted alone there 2026-12-22 22:14, and nothing had played
by 2026-12-23 08:07; George's Spotify test is the check by ear.

**Next, proposed: voice control through Home Assistant** (George,
2026-12-23: the next step; its scope not yet approved, no phase number).
Draft plan and evidence: `~/projects/scratch/ph43-voice/PLAN.md`. Library
search and play in Home Assistant would reverse part of ADR-0160 D3.

**1.23.3** (Testing 2026-12-25, serial 88; notes approved by George): seeking
on Now Playing and the icons (ADR-0200). Tag on 78360f3f, release run
51846098929; PR #132 merged by George the same day, its branches and worktree
removed. No player is on 1.23.3 itself. After: the integration's idle switch uses a moon, Standby's symbol
on the phone. Picture kit: `~/projects/scratch/seek-ui/man.sh`.

**Testing: 1.24.0** (2026-12-26: serial 89, read back from `gh release
download channels` with a good signature; notes approved by George the same
day): Phase 43, the song's waveform as the progress bar (`ph-waveform` in
`~/projects/gexis-player-waveform`, ADR-0201), George happy with the preview,
its animation included. Tag on 18cd8227, release run 52014899923. **Its PR
waits for George's merge**; then the post-merge steps and the clean-up. No
player is on 1.24.0; sofapi has the preview 1.23.3+git6 (b3ef9efb).
**Open before Stable:** on sofapi while it plays, Lyrion's own position
against the bar (`scratch/waveform/lag.py`), hi-res, DSD, very long songs,
cue sheets; the first waveform within 5 s (four real songs: 2.8, 4.2, 4.4,
5.2 s). Later: the Home Assistant card, in the integration's own release.
Kits: `~/projects/scratch/seek-ui/wave.sh`, `fit2.sh`, `man43.sh` (pictures).

**Voice, 2026-12-23:** pause, resume and volume work typed in Assist (George);
he has installed Whisper. The phase's scope still waits for his word.

**1.23.2's Spotify check:** the first sound on sofapi after the equaliser's
restart was Spotify (2026-12-23 16:10); the equaliser took the stream at the
first attempt, by the log. Whether it was heard: George's.

**1.23.0** (Testing 2026-12-18, at George's word: serial 85, read back
from `gh release download channels` with a good signature; notes approved
by George 2026-12-18): Phase 42 (ADR-0197: balance, free bands and shelves
for each channel, OPRA's headphone profiles, crossfeed, loudness),
ADR-0198's fixes (F1-F26), ADR-0199's low findings, a skin's own controls
reaching the core (ADR-0195 C4), and the visualiser's host restarted by an
update unless it is on the screen (seen on sofapi 2026-12-18). Release run
50268591833, the tag on the notes commit (d59045c2); core suite 4026
passed on the release branch. **PR #128** merged by George 2026-12-19,
with one commit after the tag: README's *Download and install* names
1.22.1; `main` merged into `docs` and `next`.

**Stable: 1.22.1** (2026-12-17, at George's word: `publish.sh --promote
r1.22.1`, Stable serial 23, read back from `gh release download channels`
with a good signature; `releases/latest` is r1.22.1, its image's checksum
file there matches and its signature is attached). It carries 1.21.0 and
1.22.0, so Phases 40 and 41 are closed. README's *Download and install* on
`main` names 1.22.1 since PR #128.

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

**Phases 40 and 41** closed 2026-12-17 (on Stable in 1.22.1); what each
left is in its *Closed* paragraph in `docs/DEVELOPMENT.md`. Phase 41's,
for George later: 39 skin folders carry upstream's own brand format icons;
placements left as upstream drew them.

**Phase 42, balance and a fuller equaliser** (`ph-eq-balance` in
`~/projects/gexis-player-ph42`; ADR-0197, Finding 169): in 1.23.0 on
Testing (1.23.2 on top), closing at Stable; the branch and its worktree
kept until then.
**Open:** the defaults by George's ear, the visualiser beside the stage.
Kit `~/projects/scratch/ph42/meas/`; research notes
`~/projects/scratch/ph42/research.md`.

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
- **Full check of the player, 2026-12-15** (ADR-0198 F1-F26, ADR-0199's
  43 low findings): fixed in 1.23.0. Report
  `~/projects/scratch/audit-1215/findings.md`, kept off the repository until
  its fixes are on Stable; the frozen copy (`ph-eq-balance` at 47d6a970)
  removed 2026-12-21. **Owed on a device:** a finger on the phone's volume
  bars (F7), two Bluetooth phones (F6), pairing a phone and a device with
  no code (F17), the setup network closed to the shares (F20), groups
  leaving Lyrion (F13, F14), a core start with a refused plugin (F22), the
  Lyrion and go-librespot postinsts on upgrade (F18). **F25** is due now
  that F1/F2 are in `main`. B1's wording in a noisy room is a decision for
  George, not yet asked.
- **A stutter at Spotify song changes, 2026-12-15** (George, on sofapi,
  Soloist, room correction on): not #118 - the plugin's output stayed open
  17:42-18:04, the core caught no stop of CamillaDSP and CamillaDSP logged
  no underrun. Lead, not proven: Soloist's PipeWire and audio threads run
  at ordinary priority (TS, nice 0) beside the panel's browser. The
  recorder on sofapi ran 2026-12-15 to 12-19; stopped and its folder
  removed at George's word on 2026-12-19, its log kept in
  `~/projects/scratch/stutter1215/`. The 12-16 priority changes (the
  kiosk's Chromium at nice 10, CamillaDSP's and Soloist's PipeWire's
  threads at FIFO 20) were undone on 2026-12-21 at George's word by
  restarting those three services: their defaults back, NRestarts 0.
- **A pause refused on the panel, 2026-12-19 18:43** (George, Lyrion
  playing on sofapi): sofapi lost the network for 80 s at the same second
  as bedroompi - the access point left (reason 8) while the mesh changed
  channels, radar channels among them, four times that evening. Network
  side; George's router log for those times asked for. The panel's play
  button turns back without a word when a command does not take. On
  2026-12-21 morning sofapi's own background scan moved it between two
  access points every five minutes, without a drop - worth a look.
  bedroompi and guestpi announce themselves but answer nothing sent
  straight to them from R2D2, sofapi or shelvespi (2026-12-21), as in
  2026-11-14's finding below; George's router app or a look at them.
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
2026-12-23, after 1.23.2's PR #131**: `fix-eq-reconnect`, `fix-vite` and
their worktrees removed, on GitHub too; 1.23.1's and Vite's blocks here moved
to the archive; the preview downloads of 2026-12-22 removed. Nothing in
`image/deploy/` or `packaging/out/`; two dangling Docker images left (used by
stopped containers, or another project's); the ADR indexes complete (192);
nothing to replace in tracked files. Kept: `ph-eq-balance` and its worktree
until Phase 42 closes.

## Phases

**Now: 39**, the equaliser and multiroom through the amplifiers (above),
George present; **42** (1.23.0) and **43**
(1.24.0) on Testing, closing at Stable; MPD parked.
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
