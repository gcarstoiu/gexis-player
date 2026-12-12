# Handoff

Last updated: 2026-12-11 (on R2D2).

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

**Testing: 1.21.0** (2026-12-09, at George's word: serial 82, read back
from `gh release download channels` with a good signature; notes approved
by George 2026-12-09): Phase 40. Release run 48269936613, nothing refused;
the tag on the notes commit (b2b83cd0), so `gexis-core` is `1.21.0`;
README's roadmap after it (98460cbc). **PR #123** (`release-1.21.0`) for
George to merge - push `next` again only once its checks have finished.
The signing worktree removed.

**Stable: 1.20.1** (2026-12-07, at George's word: Testing
serial 81, Stable serial 22, both read back from `gh release download
channels` with a good signature; `releases/latest` is r1.20.1, its image,
checksum and signature served; notes approved by George 2026-12-07): the
fix for #120 (ADR-0088 amended), `fix-plugin-env-boot` merged on `next`
after its preview on sofapi. Release run 47887957009, nothing refused; the
tag on the notes commit (77e2d7d8), so `gexis-core` is `1.20.1`. **PR #121**
(`release-1.20.1`, the tag plus README's version) merged by George
2026-12-07, closing #120; `main` merged into `docs` and `next`, the release
branch and `fix-plugin-env-boot` removed, the routine clean-up run the same
day. 1.20.0 earlier the same day: its block in the archive. **Spotify Soloist 0.1.8** released 2026-12-07
(`gexis-soloist` v0.1.8, `main` fast-forwarded to `app-level`), for players
on 1.20.0 and later, in the plugin catalogue since 2026-12-07 (gexis-plugins
#22, merged by George; **serial 13**, read back with a good signature).
AirPlay stays *Limited testing*. The
integration's **0.7.1** (the card's transport under the cover at 345 px and
under) released 2026-11-21 as Latest.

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

**Phase 40, Lyrion's own menus: the look** (`ph-lyrion-menus`), in progress
from 2026-12-08 beside 39 (George). Its menus walked on the mocked core
(`~/projects/scratch/ph40`, made-up tree; both families, Deep Teal and
Bauhaus, the D-pad, text at 130 %): built as 13f drew them, behind today's
design where Phase 31's Radio moved on. A list of 17 items and five
mock-ups (Lyrion's radio and its stations, lists, search, a row's actions
with More, portraits) went to George on a design page. **Decided the same
day** (ADR-0118 K-U, one question at a time): all five as drawn, the heart
on Lyrion's stations included; one set of row actions (Play · Play next ·
Add · More) for the library too; More with Add to playlist, Lyrion's
favourites, artist, album, an app's own entries and track details;
Simple stays the default (ADR-0022); nothing on the phone. **Built
2026-12-08** on `ph-lyrion-menus` (worktree `~/projects/gexis-player-ph40`;
Claude's choices C1-C10 in ADR-0118): core `/menus/more`, `/library/more`,
`/menus/do`, library `next`, stations and logos on Lyrion's rows; the
panel's `RowActs`, `MoreSheet`, Lyrion's levels and radio in Radio's look,
search, portraits, the bars; slate a theme family (`--c-slate-*`). Checked
against Lyrion 9.1.1 in a container (`~/projects/scratch/ph40/lms`, Finding
165's made-up library, TuneIn; `run_real.sh`) and the mocked tree
(`run.sh`): both families, Deep Teal and Bauhaus, the D-pad, text at 130 %.
Documents on the branch: the manual (three pictures from the demo
library), the FAQ, the technical guide, the API description, the design
notes. Branch pushed (f4397472, *Tests* green, run 48170818868); **the
preview built** (release run 48170827724, kit in
`~/projects/scratch/ph40/preview`). **On sofapi 2026-12-09 08:21**
(George's word; dry run 3 upgraded, none removed; core restarted,
NRestarts 0, no Traceback); **George: good**, straight to Testing. Found on
the preview, fixed as C11 (17bbd56e): More for an id Lyrion no longer holds
came back *unreachable* - its info menus close the connection on an
unknown id, as its load does (Finding 165 §2) - now looked up and *gone*.
Merged into `next` (898e563b) and **on Testing in 1.21.0** (above).
**Next:** George merges PR #123, the post-merge steps; the phase closes
when 1.21.0 reaches Stable. Not read on a real
server: Popular Artists' plays (a trailing *(n)* is drawn as *n plays*
whatever Lyrion sends); an app's own context entries (no app in the test
Lyrion).

**Phase 41, the visualiser on Glass** (`ph-glass`, worktree
`~/projects/gexis-player-glass`), in progress from 2026-12-09: George chose
Glass as foonerd releases it, our tap only if Glass could read it with every
gain (it cannot: Glass reads its own ring only, so evotap), and every new
collection skin, Glass's own included; the rest Claude's (ADR-0195, C1-C13).
Built and pushed (f44896c2; Tests green), preview packages from release run
48290776840 in `~/projects/scratch/ph41/preview2`, the 1280x800 pack built
locally (`packaging/out` of the worktree). **On sofapi since
2026-12-09 13:22** (George's word; dry run 5 upgraded, gexis-glass new, none
removed; core, meter and peppy restarted, NRestarts 0; output.conf evotap).
Finding 167 (scripts in `~/projects/scratch/ph41/device`; the screen shown
by its flag and wlrctl as the core does, since the core's route lowers it
when nothing has played): 7.5 % against 25.9 % at 44.1 kHz, 13.2 against
28.4 at 192, 96 MB against 408; evotap byte for byte on the player. Test
files removed from sofapi. George saw a stop at each track change (C14):
the gapless swap, then the old Glass ended with KILL and the flag stood up
again, on sofapi since 14:23, waiting for his look. **Every skin drawn**
at George's request (`~/projects/scratch/ph41/fulltest`: Glass x64
headless as the host sets it up, an invented track, a music-like signal
through evotap, Glass's own record of each scene): 1,111 of 1,116 pass
every check (5,448 fields, 996 covers, 125 fanart frames, needles, bars,
motion, badges, progress). Fixed: the sample rate on 46 skins (C15) and
the format badge, empty on all 1,040 skins that have one (C16), commit
5eb4294f, pushed; not yet in a preview (needs George's word). The 5
left are upstream's and were the same before: two 1280x800 turntables
with times at 1920x1080 positions and no room for them, MION24's rate
hidden below the screen with its icon, Touch Video 3 and 5 with their
cover box commented out. For George later: 39 skin folders carry
upstream's own brand format icons, as the released packs already did.
George saw the same first skin every time: the host opened on the hidden
*Skin* setting while rotating; fixed as C17 (76cee809, pushed: random
from the first, a shuffled deck as the old engine had). C15-C17 **on
sofapi since 21:29** (George's word; release run 48395826707, dry run 3
upgraded, none removed; core and peppy restarted, NRestarts 0), and the
1280x800 pack with C15 built locally (`packaging/out`, git12.5eb4294) at
21:33. **Skins in rotation** (C18; George's request and mock-ups on a
design canvas, the link in the session, not here; he asked for it built
and installed; an empty section under *All* left out, the recommendation
he was shown, Claude's call under G4): `skin_rotation`, a `multi` picker
with `optionsOpen`/`allowEmpty`, `optionGroups` from `skins.kinds`, the
ticks in `visualisation.json` as `chosen`, `Host.pool` narrowed; checked
on a mocked core (`~/projects/scratch/ph41/rotation-ui`, panel and
phone); **on sofapi since 21:58** (release run 48401246103, a98d6b7a;
dry run 4 upgraded with gexis-ui, none removed; core and peppy restarted,
NRestarts 0; the row served with five sections; the kits removed from
the player). ADR-0022's inventory updated on George's confirmation
(C9's two rows ended, needle smoothing and animation as Glass's, C17,
`skin_rotation`). **George's photos, 2026-12-10** (sample rate over the
clock, under the cover; an artist's name under ALBUM): the first whole-skin check had
only confirmed each field was drawn at its position. Redone: every skin
drawn (`~/projects/scratch/ph41/fulltest`: `render3.py` keeps Glass's scene
record, `geom.py` measures each text with Glass's fonts and rules against
the others, the cover, the photo, the badge, the foreground and the
edges), then every frame looked at by eye (field-named texts; nine
reviewers, notes in `fulltest/review-notes`). Fixed: C15 widened to Gelo5's
own sets (353 more), C19 texts under the foreground (21 skins,
`lifted.tsv`), C20 the sample rate fitted to its box by the host (140
cut), C21 overrides (RUNNING TIME shows elapsed in 12, a swapped
TOTAL/ELAPSED, four unreadable colours, three badge boxes, two boxes too
narrow, Titanium's rate). Final pass: no field hidden, cut or in a box
printed for another; left as upstream drew them and listed for George:
placements on bezels, weak contrast, bars a few px past a panel, needle
tails in a letterbox band. The name under ALBUM: the skin is right (the
field-named texts prove it), and Lyrion holds the track with exactly
those artist and album fields, as do all the tracks of its album (read
with George's consent, 2026-12-10): the library's tags, not the player. 1280x800 pack built locally with all of
it (`packaging/out`, dirty build of git12); **on sofapi since 2026-12-10
10:32** with the preview of 0b781dd (release run 48508954037; George's
word; dry run 4 upgraded, none removed; core and peppy restarted,
NRestarts 0; the kit removed from the player). **George's look,
2026-12-10**: no source shown with Spotify (C16 amended, 453e4908: a
stand-in plugin is the source it stands for), and bars over the word in
the waveform format pictures. After two rounds of mock-ups George chose
the equaliser for formats and the renderer's mark for sources, in every
skin with a badge, centred in its space (C22, C23; 5a9ed6ed, pushed): the
pack draws each skin its own marks, the host sends that picture's name and
asks Glass for pictures. The 1280x800 pack built locally (`packaging/out`,
dirty build of git15) and every skin drawn with it
(`~/projects/scratch/ph41/c23test`, `check_c23.py`): 313 badge skins show
their mark centred within half a pixel, the 290 others' format badges as
before, the 17 waveform skins redrawn; one badge under its foreground
lifted. Preview run 48662962781 for the host and core. **On sofapi since
2026-12-11 08:41** with the 1280x800 pack (George's word; dry run 4
upgraded, none removed; core and peppy restarted, NRestarts 0; the kit
removed from the player). **1.22.0 prepared for Testing** (George,
2026-12-11): `ph-glass` and `fix-undo-lyrion` merged into `next`
(fa564ba1). Undo group with Lyrion stopped the leader and kept the music
on the members (sofapi leading the bar, 08:22; the leader took itself out
of Lyrion's sync first): the leader now takes the members out (ADR-0166,
fixed 2026-12-11; 30f8afb2). The release dry runs found three faults of
the build on GitHub, fixed on `ph-glass`: the marks' tests need
rsvg-convert, the skin check used bsdtar, and ran Glass's x64 build on
the arm64 runner (now the armv8 archive gexis-glass packs; 120 of 120
skins of a pack the same under emulation). Every skin of the other four
packs drawn with the marks (`~/projects/scratch/ph41/c23test`,
`render-size.sh`, `check_c23.py SIZE`): four more badges under their
foreground lifted (OldPipe, AdvanceX220, the Marantz pair; 518b79b3).
Dry run 48768438427 at fa564ba1 passed (all five packs drawn whole, the
image checked). Its core and player **on sofapi since 10:56** (George's
word; dry run 2 upgraded, none removed; core and peppy restarted,
NRestarts 0; the kit removed). **Next:** George's try of Undo group and
his approval of the notes (shown in the session); then the notes commit
on `next`, tag `v1.22.0`, sign for Testing, PR into `main` (after #123),
the wiki line (prepared in `~/projects/scratch/wiki/gexis-player.wiki`,
not pushed).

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

**The players** (2026-12-07): **sofapi**, **guestpi** and **shelvespi** on
1.20.1 through their updaters (George's word, 20:32-20:35; each dry run 2
upgrades, gexis-core and gexis-player, nothing removed, no kernel change;
dpkg clean, the core up, NRestarts 0, no warnings, no plugin restarted, no
failed unit; sofapi's Soloist announced again). **bedroompi** on 1.20.0,
unreachable since about 18:00 (no route to host); its updater takes
1.20.1 when it is back. sofapi: kernel 6.18.65 since 10:25, the #120
preview 18:59-20:32, rebooted 19:00 for the fix's test. Room correction on,
Spotify Soloist 0.1.8 on with George's key, a USB isolator on its DAC's
cable, its DAC's PCM filter *Sharp roll-off* since 24 Nov. On 23 Nov its
DAC fell silent after an install while the stream ran; a USB replug brought
it back (Lesson 98, cause open). Its old package kits removed (1.7 GB; 18 %
of its card used); the updater's cache keeps 821 MB to go back with, and the
kernels 6.18.50 and 6.18.60 stay installed (nothing removes old kernels).
All on Testing. **Open, small:** bedroompi's backlight (`10-0045`) refused
a brightness write with an I/O error at the core's start, the core's and
`systemd-backlight`'s at the same second - also at its boot on 3 Dec and at
03:02 on 4 Dec, nothing in between; it reads 255/255, power on; cause not
looked into (issue #119). shelvespi's uploaded renderer, waiting for its package since
its boot on 2 Dec (exit 78), has it again since 2026-12-07. AirPlay on at guestpi only; sofapi's Plexamp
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
- **#117 and #118** (Phase 38): the equaliser's stage's two stops left as
  they are - Squeezelite's change of rate at once, and go-librespot's
  seeks. P4 (a refused account playing) a watch item on the to-do list.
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
2026-12-07, after 1.20.1's PR #121**: `fix-plugin-env-boot` and its worktree
and the signing worktree removed (`release-1.20.1` by GitHub); two dangling
images (209 MB); the old preview kits of 1.16.2-1.17.0 on guestpi and
shelvespi (about 300 MB each); nothing in `image/deploy/`, `packaging/out/`
or the players' `/tmp` (bedroompi unreachable); HANDOFF trimmed (Phase 37's
and 38's closing blocks and the 1.20.0 summary archived verbatim); the ADR
indexes complete (187); nothing to replace in tracked files (the examples
192.168.1.20 and 10.42.0.1 are the user-facing and setup ones); README's
roadmap brought to the wiki's.

## Phases

**Now: 39**, the equaliser and multiroom through the amplifiers (above),
George present, and **40** (Lyrion's own menus: the look) from 2026-12-08.
Then 41 (Glass, a finding first); 40 and 41 renumbered from 33 and 36 on
2026-12-07 so that the numbers follow the order (George; 33 and 36 left
unused); MPD parked. Closed: 0-32, 34,
35, 37 and 38 - 38 on 2026-12-07 (George; its later steps not at hand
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
