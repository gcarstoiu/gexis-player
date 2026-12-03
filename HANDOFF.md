# Handoff

Last updated: 2026-12-02 (on R2D2).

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

**Testing: 1.19.0** (2026-12-02, serial 78, read back with a good
signature; notes approved by George): Phase 38, a plugin may stand in for a
built-in source (`replaces`), so Spotify Soloist can be added as a plugin.
Built on **1.18.3** (serial 77 the same day): a skip or a seek in a group no
longer stutters (`fix-group-seek`, ADR-0166, Finding 163), and the note on
Spotify's refusals. PRs #112 and #113 merged by George 2026-12-02; `main`
into `docs` and `next`; `release-*`, `fix-group-seek` and `ph-soloist`
deleted. **The routine clean-up is still owed** for these two releases.
Plugin catalogue **serial 10** (Spotify Soloist 0.1.2, gexis-plugins#19
merged by George).

**Stable: 1.18.2** (2026-11-21; Testing serial 76, Stable
serial 19, both read back with a good signature; released without a preview
at George's word): timed lyrics first (ADR-0184 items 7-10), the room's two
held fixes (`fix-room-grouped-after-undo`, `fix-room-screens`), first use's
AirPlay tag, the upstream watch of Shairport Sync and NQPTP. Squeezelite is
-4 (BUILD-TRAPS; `packaging/revisions.json` with it). PR #110 merged by
George 2026-11-21; `main` into `docs` and `next`. AirPlay stays *Limited
testing*. The
integration's **0.7.1** (the card's transport under the cover at 345 px and
under) released 2026-11-21 as Latest. Plugin catalogue serial 9.

**Phase 38, Spotify's own receiver** (`ph-soloist`; started 2026-12-01 at
the highest priority, George): Spotify refuses go-librespot's key request
for some accounts, which then pair and skip every track (go-librespot #279,
Spotify-side, not planned). The check of Spotify Soloist on a Pi 4 comes
first, as a finding: runs and pairs on our base, a private PipeWire
bit-perfect to the DAC, a refused account playing, how the core sees and
stops it. Research in `~/projects/scratch/room-research/` (reports
*Librespot upstream breaking changes*, notes *Spotify Soloist on a Pi 4*);
working files in `~/projects/scratch/spotify-keys/`. **Users told**
(George, 2026-12-01, approved with the cause made plain: Spotify's, out of
our hands): README, FAQ, manual and technical guide on `docs` (a7bc5b3f);
on `main` through docs-only PR #111 (merged by George 2026-12-01, branch
deleted, `main` into `docs` and `next`); the release-notes line released in 1.18.3. sofapi: 299 tracks
loaded 23 Nov - 1 Dec, none refused (counts only, George's word).
**Built 2026-12-02, validated by George the same day** (he asked for the build
in full without him, its choices brought to him at the end). Records:
Finding 161 (the check), Finding 162 (P1-P3 and the first run), ADR-0190
(D1-D5 George's, C1-C10 approved, B1-B13 decided while building, for his
validation), Lesson 99. Code: the core's `replaces` on branch `ph-soloist`
(pushed; `docs` merged in; user documents updated), the plugin in
`~/projects/gexis-soloist` (local git, 0.1.1, `dist/`; not published - no
GitHub repository, no catalogue entry yet). **sofapi:** core on the preview
`preview-soloist` (Phase 37 + C8 + `fix-group-seek`; the branch
is for that preview only, delete it once Phase 37 and 38 are released); the
plugin **0.1.2** installed and **on** with George's key in its row (the
built-in Spotify off while it is; 0.1.2 is B14: with the account playing
on guestpi, 0.1.1 took it for sofapi's own and showed it in silence); the check's test install removed (user,
folders, unit, hosts entry); the base's libpipewire at rpt5. **George tried
it 2026-12-02:** works; one thing heard, a very short stutter at every skip
and seek. **Not Soloist's: the group's** (Finding 163; sofapi leads a group
of two). A stop at a seek or a skip ended the multiroom feeder and
Snapcast's clients played the gap late, in the new music; go-librespot did
it too since the group began. Fixed on **`fix-group-seek`** (from `main`;
ADR-0166 fixed 2026-12-02: the feeder outlasts a stop that keeps its setup;
pushed, `docs` merged in), merged into `preview-soloist` and on sofapi
since 08:58 (gexis-core 1.18.2+git89.e83f571, dry run read first). A read-only
watch of the group loopback (08:40-09:10) saw nothing play; test files
removed from sofapi. **George confirmed both fixes on sofapi** (2026-12-02),
so in his use Soloist's gap at a skip stays under the sink's 1 s suspend.
The fix is released in 1.18.3 (Testing, PR #112).
**Validated by George 2026-12-02:** B1-B14, and the plugin's two settings
(appended to ADR-0022). **Release number:** the core's part is 1.19.0, ahead
of Phase 37, now 1.20.0 (Claude's recommendation, George's word; Phase 37's
drafts renamed). **Published 2026-12-02:** 1.19.0 on Testing (PR #113);
the plugin's public repository `gcarstoiu/gexis-soloist` with its v0.1.2
release (the archive rebuilt from a fresh clone and downloaded back, same
sha256); the catalogue PR gcarstoiu/gexis-plugins#19 (`player` 1.19.0; its
check passes) - after George's merge, `tools/publish.sh` (serial 10); the
wiki Roadmap (38 on Testing in 1.19.0, approved). **The stutter again**
(George, 2026-12-02, after his confirmation: still there at some skips;
gone with room correction off): the equaliser's stage stopped with the
plugin's sink at each skip (Finding 164; ADR-0162 amended). Holding the
stage in the core was tried in a replica and dropped (Squeezelite's change
of rate at once refused every time; never pushed). **B15, plugin 0.1.3**
(local commit f53e7be, `dist/` built, sha256 a5061cf5...): the sink runs on
through a gap (`node.pause-on-idle = false`); on sofapi since 14:25 at
George's word; **George confirmed it** (stutter gone with room correction
on). Published: the repository's v0.1.3 release; catalogue PR
gexis-plugins#20 merged, catalogue serial 11 published. **D6-D7 (George,
2026-12-02, ADR-0190):** the starting volume at any new phone connection
to Soloist - seen the same evening with a diagnostic build (0.1.3+trace1,
`scratch/spotify-keys/trace/`): a new connection is a take-over and gets
it already; a resume with sofapi still the account's device shows nothing
(as at 13:17); George closed it, nothing changed. The starting volume also
in Soloist's own settings (one value; it stays under Spotify): built on
`soloist-start-volume` (worktree `~/projects/gexis-player-d7`, 0ca84733;
3624 core tests pass), on sofapi in the preview `preview-soloist`
(2ac2001b, gexis-core 1.19.0+git40.2ac2001; Phase 37 included),
**confirmed by George 2026-12-03**; to go out as 1.19.1. **B16, plugin 0.1.4:** the
handed level's hold 5 s -> 1 s, since it undid George's raise right after
play; on sofapi, confirmed by George; v0.1.4 released, catalogue PR
gexis-plugins#21 merged, catalogue serial 12 published.
George's other players (guestpi, shelvespi, bedroompi) are on Testing but
still 1.18.2: the plugin is offered from 1.19.0. Recorded, not fixed: Squeezelite's change
of rate at once refused 2 in 10 with the stage on as shipped (a 5 s
silence), the stage's restart at go-librespot's seeks. Later: a second
account, the hand-over to the phone, P4 when a refused account is at hand.

**Phase 37, room measurement reworked - paused 2026-12-01 for Phase 38**
(George). Pick up from **Next** below. (`ph-room-measurement`, worktree
`~/projects/gexis-player-room`;
[ADR-0187](docs/decisions/0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md)
accepted 2026-11-20, amended to D12 on 2026-11-25;
[ADR-0188](docs/decisions/0188-speakers-aligned-on-their-own.md),
[ADR-0189](docs/decisions/0189-room-page-three-steps-history.md), ADR-0186
D4-D5). **Built on the branch**: the speaker check as step 3 of 5 (wiring,
distance and level, a CamillaDSP `Gain`); five positions drawn one move at
a time (D10); a timing mark on every sweep, the together sweeps gone (D4);
the check after the correction playing lower only where it must and taking
out a correction that leaves the places further (D11); a run short of 60 dB
stopping to ask (D12); the ringing and dips cards (D7-D8); the speakers
aligned on their own (ADR-0188); the room page as three steps with a
history (ADR-0189); the panel's corrections list scrolling (59c95db2). The
manual, technical guide and API follow it; 3686 core tests and 127 UI tests
pass; screens checked in mocked renders only.
**Measured on sofapi** (George's runs):
[Finding 158](docs/findings/158-room-measurement-five-positions-on-sofapi.md) and
[Finding 159](docs/findings/159-room-measurement-timing-marks-on-sofapi.md)
(2026-11-23, research builds: D4 proven in the bass),
[Finding 160](docs/findings/160-room-measurement-as-shipped-at-60-db-on-sofapi.md)
(2026-11-25, the preview at 60 dB: the bass as on 23 Nov, the check 12 min
50 s of 22, positions 2-4 about 2 dB further above the bass, which filter
not logged). Text results and scripts in `~/projects/scratch/ph37/run/`,
`check/`, `d4/`; mock-ups in `variants/sheet/`; the manual's picture from
`variants/gen_manual_fixture.py`.
**sofapi** on the preview from 2026-11-29 21:12 (UI 1.18.2+git37.59c95db,
player git38.8308f58, run 46302733848, at George's word; the core
unchanged at git36.24f4d1c, byte for byte, restarted; idle first, dry run,
no warnings); the 25 Nov measurement is its history's first entry.
**Acceptance** (`docs/DEVELOPMENT.md`): 3 met (Finding 159); 1 in part - a
swapped pair and a reversed speaker not tried on sofapi (rewiring; George's
call); 2 noted (Finding 160); **4 open** - George's next run is the first
with D11; **5 required, George present** - the equaliser and multiroom
through the amplifiers (shelvespi the second player, the radio for the
hour: George, 2026-12-01); the meter postponed (George, 2026-12-01: no
meter at hand), a Should among the wiki Roadmap's ideas. Its sessions
prepared in `~/projects/scratch/ph37/acc5/` (`PLAN.md`; `lag.py`,
`rates.py`, `clip_check.py`, `meter_check.py` kept for later; checked on
synthetic signals only). Release drafts, not committed:
`~/projects/scratch/ph37/release/`.
**Next, when Phase 38 allows:** George's fourth run (acceptance 4), acceptance 5's two sessions,
then the release, now 1.20.0 (drafts in `~/projects/scratch/ph37/release/`). The story to 2026-11-26 is in the archive (2026-11-29 block).

**Merged into `ph-room-measurement`**: `room-checks` and `room-chart`. The
research builds' branches `ph37-research` and `ph37-research-2` (one commit
each, never released) stay until the phase closes.

**ADR-0182 in `main`**: `.github/workflows/upstream.yml` runs
`packaging/upstream-daily.sh` daily (a bump branch for a part packaged here,
an issue otherwise). *Allow GitHub Actions to create and approve pull
requests* on since 2026-11-18 (George). The ADR's *Claude's choices*
confirmed by George 2026-11-21.

**The plugin catalogue**: `gcarstoiu/gexis-plugins` (local
`~/projects/gexis-plugins`; `tools/publish.sh` with
`GEXIS_CATALOGUE_GNUPGHOME=~/projects/gexis-catalogue-key`), serial 9; its
pull requests are George's to merge, or Claude's at his word. The key's
master and revocation certificate wait in
`~/projects/gexis-catalogue-key-for-george` until George has them. The
mocked-screen checks (`~/projects/scratch/dpad`, `ph24`, `ph26/sources`)
build from `~/projects/gexis-player-next` unless `WT` names a worktree.

**Roon** (Phase 26, closed): `gcarstoiu/gexis-roon` (local
`~/projects/gexis-roon`) 0.2.1, pinned in `packaging/roon/pins.sh`. **Left
open** (ADR-0172, *Built*): Roon took the output back eight seconds after
Lyrion took it, the cause not established (0.2.1 logs the pause's answer
and the loopback's states); not measured: bit-perfect, rates above 44.1 kHz,
a group, the plugin off and on, Roon Bridge's own update.

**Open, small:** a preview's download still holds the skin packs (1.1 of
1.2 GB) though `release.yml` excludes them.

**sofapi runs hot** (2026-11-21): 78 °C with no page; a Home Assistant page with one camera was closed for the heat twice (Finding 157). ADR-0176 P8 kept as it is; George is bringing the temperature down.

**The players** (2026-11-29): **sofapi** on Phase 37's preview (above;
go-librespot 0.10.7-4, Shairport Sync 5.6.3-1), room correction on, a USB
isolator on its DAC's cable, in no group since the group test of 21 Nov; its
DAC's PCM filter *Sharp roll-off* since 24 Nov (*Filter off* through the
23 Nov measurements). On 23 Nov its DAC fell silent after an install while
the stream ran; a USB replug brought it back (Lesson 98, cause open).
**shelvespi** on 1.18.0. **guestpi** and **bedroompi** not read since
18 Nov. All on Testing, which offers 1.18.2. AirPlay on at guestpi only;
sofapi's Plexamp library lent, its Beszel agent 0.21.2-1. Each has its own
Lyrion server. Lyrion stops on a player that leaves its sync (Lyrion's own).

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
2026-11-29, weekly**: no merged branch or worktree to remove (the room's and
the research builds' branches wait for Phase 37); nothing in `image/deploy/`
or `packaging/out/`; the one dangling image is held by a container; HANDOFF
cut to current state (Phase 37's story to 26 Nov archived verbatim); four
long rows of the ADR index shortened (0175, 0184, 0186, 0187; the detail is
in `INDEX-FULL.md`); the repository scan clean since the last run.

## Phases

**In progress: 37**, room measurement reworked (above). Then 33 (Lyrion's
own menus: the look) and 36 (Glass, a finding first); MPD parked. Closed:
0-32, 34 and 35 - 32 on 2026-11-21 with 1.18.1 on Stable, 34 the same day
without being built (Finding 155). Each phase has a stable ID; what a closed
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
