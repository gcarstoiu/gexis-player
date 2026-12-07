# Handoff

Last updated: 2026-12-07 (on R2D2).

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

**Testing and Stable: 1.20.0** (2026-12-07, at George's word: Testing
serial 80, Stable serial 21, both read back from `gh release download
channels` with a good signature; `releases/latest` is r1.20.0, its image,
checksum and signature served; notes approved by George 2026-12-06):
Phase 37, ADR-0194's takeover volume, the equaliser's 3 dB margin (a hidden
setting), the three Lyrion fixes, the stage's missed stop, AirPlay 0.1.1.
Release run 47764477246; the first, 47761130214, refused Squeezelite -4
and Shairport Sync 5.6.3-1 (the same files, `Depends` raised by Debian's
ffmpeg 7.1.6): raised to -5 and 5.6.3-2 (c117b03a), the tag moved there
(BUILD-TRAPS), so `gexis-core` is `1.19.1+git91.0f8b34e`. **PR #116**
(`release-1.20.0`: the tag and README's *1.20.0 is the current release*)
for George to merge; then `main` into `docs` and `next`, the branch and
its worktree `~/projects/scratch/release-1.20.0` removed, the routine
clean-up. **Push `next` only once #116's checks have finished**
(BUILD-TRAPS). **Spotify Soloist 0.1.8** released 2026-12-07
(`gexis-soloist` v0.1.8, `main` fast-forwarded to `app-level`), for players
on 1.20.0 and later; **catalogue PR gexis-plugins #22** for George, then
`tools/publish.sh` (serial 13). Plugin catalogue **serial 12** until then
(Spotify Soloist 0.1.4). AirPlay stays *Limited testing*. The
integration's **0.7.1** (the card's transport under the cover at 345 px and
under) released 2026-11-21 as Latest.

**Phase 38, Spotify's own receiver** (`ph-soloist`, ADR-0190; started
2026-12-01 at the highest priority, George): Spotify refuses go-librespot's
key request for some accounts (go-librespot #279, Spotify-side). Out on
Testing in 1.19.0 and 1.19.1; the plugin `gcarstoiu/gexis-soloist` 0.1.4
(local `~/projects/gexis-soloist`) in the catalogue. Records: Findings
161-164, ADR-0190 (D1-D8 George's, C1-C10, B1-B19), ADR-0162 amended,
Lesson 99; research in `~/projects/scratch/room-research/`, working files
in `~/projects/scratch/spotify-keys/`. **sofapi:** a preview of
`next` since 2026-12-06 21:43 at George's word (gexis-core and gexis-ui
1.19.1+git87.d2488e2, gexis-player git90.061f056; dry run 3 upgraded,
nothing removed; the core up, NRestarts 0) - 1.20.0's code but for the two
revisions; the plugin 0.1.8 (released 2026-12-07; ADR-0190 B19) on with
George's key since 2026-12-06 18:25. It can take 1.20.0 itself from its
channel, at George's word. `preview-soloist` can go now that Phase 37 and
38 are released. Recorded,
not fixed: Squeezelite's change of rate at once refused 2 in 10 with the
equaliser's stage on (a 5 s silence); the stage's restart at go-librespot's
seeks. Later: a second account, the hand-over to the phone, P4 (a refused
account playing; nothing public claims it until then). **On Stable since
2026-12-05** (1.19.1, serial 20). The story to 2026-12-03 is in the archive
(2026-12-04 block).

**Lyrion's library, three bugs** (found 2026-12-02, diagnosed 2026-12-03
in a Lyrion 9.1.1 container with a made-up library,
`~/projects/scratch/lyrion-bugs/`;
[Finding 165](docs/findings/165-lyrion-9-1-1-artists-list-unknown-ids-and-compilations.md),
[ADR-0191](docs/decisions/0191-lyrion-artists-list-gone-ids-and-compilations.md),
George decided D1-D2). **An id gone after a rescan** (Lyrion empties the
queue, then closes the connection): looked up first, a 404 marked `gone`,
the panel's own words - on `fix-lyrion-gone-ids` (worktree
`~/projects/gexis-player-gone-ids`, 6a2aaf80, pushed). **The one artists
list and an artist's appears-on compilations** (D1 album artists kept; D2 a
Compilations group last): on `fix-lyrion-artists` (worktree
`~/projects/gexis-player-artists`, 8a76d6f2, pushed; checked against the
container). Both are in `preview-room-lyrion` with Phase 37; George sees
the panel's words there.

**The stage's stutter at a skip** (George, 2026-12-04: on sofapi with
Spotify Soloist, both a short hiccup and a 1-2 s gap; one *CamillaDSP had
stopped under the stream* that morning): ADR-0162 amended the same day -
a stop the look misses is caught 30-300 ms after the loopback's event
(on sofapi's spare loopback 124-156 ms of silence against 2120-2139 ms),
each stop and return logged with its gap, to match the next hiccup to its
cause. On `fix-stage-missed-stop` (worktree
`~/projects/gexis-player-stage-stop`, 050eca40, pushed; the replica's kit in
`~/projects/scratch/stage-stop/`), in `preview-room-lyrion`. **Also found
2026-12-04:** CamillaDSP clipped 119 times in 50 minutes of Spotify through
the previous correction (lowered 2.5 dB; at most 1.3 dB over full scale),
against ADR-0162 D3. **Decided 2026-12-05** (George, after a research of
other players, `~/projects/scratch/room-research/reports/Takeover volume and
EQ headroom.md`): ADR-0162 amended - 3 dB more than the curve whenever a
filter does anything, cuts-only included; clipped samples logged every 10
minutes when any. On `fix-eq-margin` (worktree
`~/projects/gexis-player-eq-margin`, d43a7e67, pushed, 3626 tests); session
B still measures CamillaDSP's capture peak (music arriving over full scale).
**The margin a hidden setting** (George, 2026-12-06): `eq_margin`, 0-6 dB in
0.5 dB steps, 3 by default, not shown in Settings; read at the core's start,
a new value restarts it (ADR-0162 C3; ADR-0022's row appended). On
`fix-eq-margin` 8024aec8 (pushed, 3630 tests), merged into
`preview-room-lyrion` (ed52004e, pushed, 3771 tests; conflict in
`core/tests/test_main_wiring.py`: both sides' new tests kept - repeat at the
release's merge). Not yet built: sofapi's core is 35984810, without it.

**The takeover volume: the level playing leads** (George, 2026-12-05, after
the research above): neither 1.19.1's rule nor ADR-0193's worked for him.
[ADR-0194](docs/decisions/0194-at-a-takeover-the-level-playing-leads-and-the-app-is-told.md)
D1 - a source handed its level starts at the level playing, no louder than
*Starting volume*, and the app is told at once; for 3 s nothing it reports
moves the sound or is answered; then it is told once more if it ended a
phone step away; the phone's rounding is not followed. D2 - AirPlay, which
cannot be told, keeps ADR-0193's sender's level, capped (George asked how
the others do it: all follow the sender's level). Core on `fix-start-level`
(1d420e98, pushed, 3647 tests); Spotify Soloist 0.1.5 reworked on its
`app-level` branch as **0.1.6** (reads `start_held`, holds nothing; sofapi
had ADR-0193's 0.1.5 and the core refuses a version twice; `dist/` sha256
5304a0d3...); AirPlay 0.1.1 unchanged. ADR-0193's own story (tried on sofapi
2026-12-04) is in ADR-0193. **Preview** `preview-room-lyrion` ee115c2d (both
branches merged; 3764 tests): packages built by run 47564403631. **On sofapi
since 2026-12-05 21:24** at George's word (gexis-core 1.19.1+git65.ee115c2,
UI git63, AirPlay 0.1.1; Soloist 0.1.6 uploaded; dry run 4 upgraded, nothing
removed; the core up, NRestarts 0). **George tried it 2026-12-06** (logs
read for times and levels only): the volume fine; the closing tell came
15 s after the hand-over (fixed, `fix-start-level` 601d6b9d, ADR-0194 As
built); the clip lines were a counting fault - CamillaDSP counts for as
long as it runs, nothing clipped with the margin (fixed, `fix-eq-margin`
cbae3205, ADR-0162 C2 corrected); **Soloist's app kept showing sofapi after
Lyrion took it** - George chose to let go, as the player's own Spotify does
(ADR-0190 D8, `ctl deactivate`); **play from the app while Lyrion played
was silent until a skip** - the sink opened while Lyrion held the output,
its link left in error (ADR-0190 B17; reproduced on sofapi's spare Roon
loopback, kit in `~/projects/scratch/soloist-busy/`; a WirePlumber hook
links the stream again). **The stutter:** George confirmed the stage's
restarts caught at 11:31 and 13:36 as ones he heard; on the same replica
a growing period (256 to 2048 frames) restarted the sink's device and
stopped the loopback 31 ms, a pinned one did not (ADR-0190 B18; inferred
for Soloist, not seen). All three in **Soloist 0.1.7** (`app-level`
51786e9, pushed; `dist/` sha256 37ec1ed4...; the period pinned at 2048 and
the sink's changes logged; 0.1.5 and 0.1.6 never released). **On sofapi since 2026-12-06 14:14** at George's word: the preview
rebuilt with both fixes (`preview-room-lyrion`, merge 35984810, the
eq_engine conflict resolved as before; 3768 tests; packages by run
47652495419; gexis-core and gexis-player 1.19.1+git69.3598481, dry run 2
upgraded, nothing removed) and Soloist 0.1.7 uploaded (previous 0.1.6);
the core up at 14:14:58, NRestarts 0, Soloist logged in, the relink hook
loaded. **George tried it the same afternoon:** after the release's
deactivate (D8), sofapi chosen again in the app while Lyrion played never
started - Soloist said *buffering*, never *playing*, its sound waiting for
the output, and the plugin asked for the device only on *playing*
(ADR-0190 B19; his second try traced at 18:01 for event kinds and flags
only, kit `~/projects/scratch/soloist-trace/`, closed). **Soloist 0.1.8**
(`app-level` 375db0c, pushed; `dist/` sha256 0701e198...; 38 tests): the
hook says the sink's first failed start, the plugin reads WirePlumber's
lines and asks on it while Soloist says the device is its own. Replica on
the spare loopback with the plugin's `Sound` (kit
`~/projects/scratch/soloist-b19/`, cleared from sofapi): the word heard
0.10 s after the stream started, the output ran 0.5 s after it was freed;
nothing heard with the output free. **On sofapi since 18:25** at George's
word (uploaded over 0.1.7; the core restarted 18:25:52, NRestarts 0;
Soloist logged in; WirePlumber's lines in the plugin's journal with their
`N hh:mm:ss` prefix - the pipe works under systemd). **George confirmed
it works as expected** (18:39): two takeovers from a playing Lyrion through
B19's path, sound 0.55-0.57 s after the start, releases 1.3-1.4 s, the app
let go, no stage stop caught; ADR-0194's closing tell 3.1 s after a
takeover, as meant. **The stutter closed for now** (George, the same
evening: none heard with 0.1.7 and 0.1.8; no stage stop caught under
Soloist since 14:15, the sink's period 2048 at all nine starts). **Next:**
the release work below (Soloist 0.1.8 with it). **Wiki:** the 1.20.0 Roadmap draft (`~/projects/scratch/ph37/release/`)
approved by George 2026-12-05, to push with the release, the date filled in;
Phase 38 *On Stable (1.19.1)* pushed at his OK
(wiki 40b68d1); the release draft carries the same line.

**The feature-request review** (2026-12-03) is done: every decision in
`~/projects/scratch/room-research/feature-review-decisions.md`, the ideas
on the wiki Roadmap (Should and Could), FAQ answers added. Left: Music
Assistant over AirPlay (blocked: R2D2 lets only SSH in), Lyrion add-on
trials (George's OK at the time), George's hardware checks (a WPA3-only
router, a USB SSD).

**Phase 37, room measurement reworked** (`ph-room-measurement`, worktree
`~/projects/gexis-player-room`;
[ADR-0187](docs/decisions/0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md)
amended to D12,
[ADR-0188](docs/decisions/0188-speakers-aligned-on-their-own.md),
[ADR-0189](docs/decisions/0189-room-page-three-steps-history.md), ADR-0186
D4-D5): paused 2026-12-01 for Phase 38, taken up again 2026-12-03 (George).
**Built on the branch**, and on sofapi in `preview-soloist`: the speaker
check (wiring, distance and level); five positions drawn one move at a
time; a timing mark on every sweep; the check after the correction taking
out what leaves the places further (D11); a run short of 60 dB stopping to
ask (D12); the ringing and dips cards; the speakers aligned on their own;
the room page as three steps with a history. 3686 core and 127 UI tests;
screens checked in mocked renders only. **Measured on sofapi:** Findings
158-160 (results and scripts in `~/projects/scratch/ph37/`).
**George's fourth run** (2026-12-04,
[Finding 166](docs/findings/166-room-measurement-fourth-run-d11-takes-nothing-out.md))
led to [ADR-0192](docs/decisions/0192-room-run-asks-about-the-speakers-and-shows-its-work.md)
(George, from the canvas of mock-ups): *Measure the room* asks whether the
speakers changed since their last check instead of checking them again
(D1); the work after the sweeps (16 s and 12 s of a frozen core) a screen
whose parts tick off, run off the event loop, the ringing six times faster
(D2, C4-C6); the check's after weighed as the before (C7); acceptance 4
counted on the places' average (D3). Built on the branch 2026-12-04,
checked in mocked renders.
**Acceptance** (`docs/DEVELOPMENT.md`): 3 met; 4 met (D3, Finding 166); 1
met (George, 2026-12-04: the swapped pair and the reversed speaker left
untried on sofapi, the made-up room's tests count); 2 met (George,
2026-12-06: five positions 20 sweeps, three took 23); **5 moved to Phase 39**
(George, 2026-12-06), below; the meter postponed (a Should on the wiki
Roadmap). **Closed 2026-12-07 with 1.20.0 on Stable** (George, 2026-12-06:
release it and promote it). **On sofapi** since 2026-12-04 16:57: the preview
`preview-room-lyrion` (1e25bdad, worktree
`~/projects/scratch/gexis-preview-room-lyrion`: Phase 37 with ADR-0192, the
two Lyrion fixes, the stage fix, ADR-0193's core); shelvespi only at George's word.
**The release, 1.20.0** (2026-12-06): the seven branches merged on `next`
in the trial's order, the four conflicts (`test_library.py`, `eq_engine.py`,
`room_run.py`, `test_main_wiring.py`) taken from `preview-room-lyrion`; core,
UI and packaging then identical to it (ed52004e); 3771 passed, 48 skipped
locally, pyflakes only the two known imports. Drafts in
`~/projects/scratch/ph37/release/` brought up to date 2026-12-06 (the notes
with ADR-0194, the margin and Soloist 0.1.8; the PR; the Roadmap rebuilt
from the live page with 37 under *Recently closed*, 39 under *Next* ahead of
33). Notes and Roadmap approved by George 2026-12-06; the preview on sofapi
the same evening; tagged, built, signed and promoted 2026-12-07 (top). The
wiki Roadmap pushed (b5a5c4f). **`fix-eq-margin` is a seventh branch** for 1.20.0:
merged into `preview-room-lyrion` (e48f7b8d) with two conflicts resolved by
hand - `eq_engine.py` against `fix-stage-missed-stop` (both constants and
fields kept; the clip count on the 2 s check only, not the quick one; the
count reset after `SetConfigJson`) and `room_run.py` against
`ph-room-measurement` (`curve_headroom_db` for the check sweeps); do the same
at the release's merge. **Trial merge onto `next`**
(2026-12-04): `ph-room-measurement`, `fix-start-level`, `fix-lyrion-gone-ids`,
`fix-lyrion-artists`, `fix-stage-missed-stop` - one conflict, `core/tests/test_library.py`
between the two Lyrion fixes, resolved by the preview's file (6103ed28); core, UI and
packaging then identical to `preview-room-lyrion`. Soloist 0.1.8 (was 0.1.5; 0.1.5-0.1.7 never released): main, tag, catalogue PR
(serial 13) with the release. **AirPlay 0.1.1 goes in 1.20.0 untried** (George,
2026-12-04): `gcarstoiu/gexis-airplay` v0.1.1 released (asset sha256 8ca95e97..., in the
inputs mirror), pinned on `airplay-0.1.1` (worktree `~/projects/gexis-player-airplay`,
c41b9f87) - a sixth branch for the release, merged into `preview-room-lyrion` (f3c78048) for
a preview build that checks the package. The story to 2026-11-26 is in the
archive (2026-11-29 block), the block it replaced in the 2026-12-04 one.

**Phase 39, the equaliser and multiroom through the amplifiers**
(`ph-amp-measure`, added 2026-12-06 by George): Phase 37's acceptance 5
made a phase of its own, next after it (wiki Roadmap: *Next*, ahead of 33).
Two sessions with George present, each a finding - B, the equaliser through
sofapi's amplifier, CamillaDSP's capture peak included; C, multiroom with
shelvespi for an hour of radio - prepared in
`~/projects/scratch/ph37/acc5/PLAN.md` (to-dos `eq-measure`,
`ph22-measure`). Nothing run on a player yet; shelvespi only at George's word.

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
`GEXIS_CATALOGUE_GNUPGHOME=~/projects/gexis-catalogue-key`), serial 12; its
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

**The players** (2026-12-04): **sofapi** on the preview `preview-room-lyrion`
(gexis-core and player 1.19.1+git51.1e25bda, UI git42.fd3d0ee, installed
16:57 at George's word, the core restarted 16:57 and stayed up: Phase 37
with ADR-0192, the two Lyrion fixes, the stage fix, ADR-0193's core;
go-librespot 0.10.7-4, Shairport Sync 5.6.3-1), room correction on, Spotify
Soloist 0.1.5 on (uploaded 16:58, `app-level`), a USB
isolator on its DAC's cable, its DAC's PCM filter *Sharp roll-off* since
24 Nov; it led a group of two on 2 Dec (Finding 163). On 23 Nov its DAC fell
silent after an install while the stream ran; a USB replug brought it back
(Lesson 98, cause open). **shelvespi** on 1.19.1 from Testing (read
2026-12-04). **guestpi** and **bedroompi** on 1.18.2 when last read
(2 Dec). All on Testing. AirPlay on at guestpi only; sofapi's Plexamp
library lent, its Beszel agent 0.21.2-1. Each has its own Lyrion server.
Lyrion stops on a player that leaves its sync (Lyrion's own).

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
2026-12-04, after 1.19.1's PR** (owed since 1.18.3 and 1.19.0): the D7
worktree and branch removed here and on GitHub; 760 MB of dangling images
pruned (the one left is held by two stopped containers); nothing in
`image/deploy/`, `packaging/out/` or the players' `/tmp/pv`; HANDOFF trimmed
(Phase 38's story, the 1.18.3 and 1.19.0 blocks and the routine's last line
archived verbatim); README's Roadmap brought to the wiki's; the ADR indexes
complete; nothing new under §3 since the last run.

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
