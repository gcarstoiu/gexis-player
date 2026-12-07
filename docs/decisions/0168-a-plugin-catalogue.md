# ADR-0168 — A plugin catalogue

**Status:** **Accepted** 2026-10-29 (George: the seven questions as
recommended, and no setting). Phase 24 (`ph-plugin-catalogue`), brought
forward that day before room correction (George). What a user and an author
see and may do is George's (*Decided*); the technical shape is Claude's
proposal, confirmed or changed by the phase's measurements. Builds on
[ADR-0106](0106-plugins-you-install-and-update.md) (uploaded plugins: the
checks, the folder, the sandbox, the notice),
[ADR-0108](0108-how-a-release-is-published-and-found.md) (a signed file a
device trusts, with a serial that only increases) and
[ADR-0086](0086-a-plugin-declares-itself-in-a-manifest.md) (the manifest).
It amends ADR-0106's *Not in this record*.

## Context

- **A plugin reaches a player in two ways today** (ADR-0106): ours as
  packages in each release; anyone else's as a `.tar.gz` that a user uploads
  from a phone or computer, checked by `uploads.check` and run under the
  sandbox's unit. An author can reach users only by handing them the file.
  ADR-0106 left a catalogue out: we do not list or vouch for other people's
  plugins.
- **What the player has for this already**: the checks an upload passes
  (manifest, id, paths, sizes, aarch64; `core/src/gexis_core/uploads.py`),
  the install with one step back, the sandbox units, the download row's
  progress and Retry, and gpgv with a signed file whose serial only
  increases (the channel files).
- **Two catalogues others run**, read 2026-10-29:
  - *Lyrion's plugin repository*: each entry has its version, download URL,
    checksum (`sha`) and the server versions it suits (`minTarget`,
    `maxTarget`). The central `extensions.xml` is rebuilt every few hours
    from each author's own repository file, listed once in `include.json`:
    a new version reaches users when its author publishes it, without
    anyone reading that version
    ([LMS-Community/lms-plugin-repository](https://github.com/LMS-Community/lms-plugin-repository)).
  - *HACS* (Home Assistant): a repository enters the default list by a pull
    request to `hacs/default`, merged only once automated checks pass (a
    full GitHub release, a licence GitHub recognises, HACS's own validation)
    ([hacs.xyz](https://hacs.xyz/docs/publish/include/)).
- **A release asset on GitHub can be deleted and uploaded again under the
  same name**, so a URL alone does not say which bytes were read; a checksum
  does.

## Proposed (Claude)

### The catalogue is a repository on GitHub

1. **`gcarstoiu/gexis-plugins`, public**, apart from the player's
   repository so that authors' pull requests never touch the player's. One
   file per plugin, `plugins/<id>.json`, written by its author: id, name,
   summary, kind, author, source (a public repository), licence (SPDX), and
   its versions - each with an https download URL (a release asset of the
   source repository), the archive's sha256 and size, the contract version
   and the lowest player release it needs.
2. **Listed by a pull request, checked before anyone reads it** (GitHub
   Actions): the file's schema; the archive at the URL matches its sha256
   and size; the player's own `uploads.check` accepts it - run from the
   player's code at a pinned commit, so that a listed plugin is one an
   upload would accept; the id is free and not one of ours; a listed
   version is only ever added, never changed.
3. **Then read by a person** (decision 2): the source at the version's tag
   against its summary, what it asks of the sandbox, and a name that does
   not pass for ours or for someone else's product.
4. **Published signed.** After a merge, `publish.sh`, run locally as a
   release is, writes `catalogue.json` from the plugin files with a serial
   that only increases, signs it with **the catalogue key**, and uploads it
   with its signature to the repository's permanent release `index`. The
   catalogue key is its own, not the release key: it signs a list of other
   people's plugins, and a leak of it could not sign an update of the
   player.

### On the player

5. **The core reads the catalogue** from that fixed URL with the nightly
   update check and when *More plugins* opens; verifies it with gpgv against
   the catalogue key the core package carries; refuses a lower serial; and
   keeps the last good one. Offline, it shows the last one it had, with its
   date. GitHub sees the player's address, as for the update check; nothing
   else is sent.
6. **Settings → Plugins → More plugins** lists what suits this player - its
   contract, its release, aarch64 - each with its mark, name, summary,
   author, licence, source and the manifest's tag if it has one.
7. **Install** shows a notice (decision 6), downloads with the download row's
   progress and Retry, checks the size and sha256, and hands the archive to
   `uploads.install`: the same checks, folder and sandbox as an upload. The
   plugin's row says *from the catalogue* instead of *uploaded*; it arrives
   off, and installing restarts the core, as an upload does (ADR-0106,
   decided).
8. **Updates**: a newer listed version shows on the plugin's row (decision 4);
   the previous version stays for one step back. Only listed versions are
   offered, so a player never installs bytes nobody read (decision 3).
9. **Withdrawn and blocked** (decision 5): the catalogue can withdraw a version
   or a plugin, with a reason. *Withdrawn*: not offered, and marked on the
   row of a player that has it. *Blocked*: also switched off on every player
   that has it, with the reason - for a plugin found to do harm.
10. **Backups** as ADR-0106 decided for an upload (settings and data, not
    the package); after a restore, a plugin from the catalogue is installed
    from it again - its version if still listed, else the newest - instead
    of *needs uploading again*.
11. **Ours stay with the release** (ADR-0106 decision 4, unchanged):
    Plexamp's adapter, AirPlay, Beszel and the Lyrion server are not in the
    catalogue.

### The first listing

12. **The sample plugins** (`tools/sample-plugin`, `tools/sample-renderer`)
    in a repository of their own, listed first and taken through the whole
    path: pull request, checks, reading, signing, install from the panel and
    from the phone, an update to a second version, withdrawn, blocked, and a
    restore.

## Decided (George, 2026-10-29)

Asked one at a time; each answered as Claude recommended.

1. **Other authors' plugins are listed** once they pass the checks and a
   person's reading. Listed means checked, not made or vouched for by Gexis
   Player. This lifts ADR-0106's "we do not list other people's plugins".
2. **George merges a listing**, on a review note Claude writes on each pull
   request, as with release PRs.
3. **Every version is read**: each is its own pull request, pinned by its
   checksum, and a player installs only listed versions. Not Lyrion's way
   (read once, later versions unread).
4. **An update is a tap on the plugin's row**; nothing updates by itself in
   this phase.
5. **Two levels when a plugin is pulled**: *withdrawn* is no longer offered
   and is marked on the row of a player that has it, which keeps running it;
   *blocked*, for a plugin found to do harm, is also switched off on every
   player that has it, with the reason.
6. **The notice before installing**: "This plugin is not part of Gexis
   Player. It was checked before it was listed, and is installed and run at
   your own risk and responsibility."
7. **On the phone, the panel and the bars, built from the Plugins page's own
   rows** (a row per plugin, the download row, the switch), without a design
   round.

## Built: the repository (plan step 1, 2026-10-29)

`gcarstoiu/gexis-plugins` is public (George, the same day), under
GPL-3.0-or-later as the player (George). It holds `tools/catalogue.py` (an
entry's form, the index), `tools/check.py` (the pull request's check: each
new version downloaded, its size and sha256 compared, the player's own
`uploads.check` run on it from the commit in `tools/player-ref`),
`tools/publish.sh` (signed, read back; `--dry-run` signs into `out/` only)
and the authors' guide as its README. The check runs on
`pull_request_target`, so the tools are main's and the pull request's files
are read as data only. Shown: the tools' 19 tests against the player's
upload check, on R2D2 and on GitHub; a dry run signed and verified with a
throwaway key, and a changed file failed its signature. **The catalogue key
waits for George** (asked the same day: not yet); until it exists nothing
is published. Not yet run: the check on a real pull request (plan step 4).

## Built: the player's side (plan step 2, 2026-10-29)

On `ph-plugin-catalogue`: `core/src/gexis_core/plugin_catalogue.py` and
`GET /plugins/catalogue` (`?refresh=1`), `POST /plugins/catalogue/install`.
Proposals 5-10 as written, with these settled in building:
- **A version's age is its place in the list**, newest last; the
  catalogue's check refuses a new version put before a listed one.
- **A plugin uploaded here under a listed id** shows as *uploaded* and is
  not replaced from the catalogue; an upload over a catalogue plugin makes
  it an upload.
- **Blocked during a run**: switched off at once, and the core restarted
  once so the row says why; its switch refuses to turn it on.
- **After a restore**, one plugin a start is installed again, since each
  install restarts the core - *changed by George the same day: all in one
  go (below)*.
- **The key**: the core package carries `gexis-catalogue.gpg` only once
  `packaging/keys/gexis-catalogue.asc` exists; without it there is no
  catalogue on the player.
Shown: 19 tests (a real key, gpgv as on the device; the network faked),
two of them seen to fail with the serial check or the checksum check
removed; the suite, 2,837 passed. **Not yet run on a player**, nor the
start-up wiring in `__main__.py` (the blocked switch-off before uploaded
plugins start, the refused switch), which no unit test reaches.

## Built: the screens (plan step 3, 2026-10-29)

On `ph-plugin-catalogue`, in `Settings.svelte` (the phone, the panel and the
bars alike), from the Plugins page's own parts (decision 7). Settled in
building, for George to confirm:
- **More plugins is the Plugins page's first row**, above *Upload a
  plugin*, on every screen, with the number of updates waiting; only on a
  release that carries the catalogue key (the core says `keyed`).
- **Its page: a tile per listed plugin** - name, summary, kind, author,
  licence, source (a link on a phone, its address on the panel), where it
  stands on this player, and *Install* or *Update to …*; on the panel and
  the bars the button at the right, as a row's switch is. Its download is in
  the tile, with Retry; the page says when the catalogue could not be read,
  or read again, and when nothing is listed.
- **Decision 6's notice before every install and update**; Retry after a
  failed download goes straight on - *changed by George the same day: before
  a first install only (below)*.
- **On the plugin's own row**: *Update to …* (decision 4) and that download;
  a blocked plugin's switch greyed with its reason, refused by the core too
  (the registry's `restrictions`, a 409); *Remove* also on the panel and the
  bars, since it can be installed again there (an upload's stays on a phone
  or computer), and not while a download for it runs.
Shown, from mocked data only (a stand-in core with made-up plugins): phone
at 360 and 412 px, the remote on a 1280 px laptop, the panel at 1280×720,
the bar at 1850×400; every state of a tile, a download and a failed one, an
update from the plugin's row, the blocked switch left off when tapped; two
core tests more (a release without the key reads nothing; the blocked
switch refuses on). **Not yet seen**: the end of an install - the core's
restart and the row's *Installed just now* - which needs a player.
**Found on the way**: on a phone the confirm, its progress card and the
update dialog sat half off the screen inside the remote, since 1.7.0 -
fixed apart, on `fix-remote-dialogs`, and merged in here.

## Built: the first listing (plan step 4, 2026-10-29)

`gcarstoiu/gexis-sample-plugins` is public (George, the same day): the two
samples as in `tools/`, `package.sh` building the same bytes from the same
tag, a release per version (`hello-0.1.0`, `tone-0.1.0`). Listed by
`gexis-plugins` pull requests #1 and #2 (George's OK), one plugin each, with
`player` 1.0.0: both ran as uploads before 1.0, and no release older than the
catalogue's reads it. Shown: the check's first real run passed on both, its
log read (each archive downloaded and matched, the player's upload check
passed); each archive rebuilt from a fresh clone of its tag to the listed
sha256; a copy with one bit changed refused by the same check run here. A
review note on each; merged the same day (below). Not yet: the install,
update, withdrawal, block and restore on a test player.

## Confirmed and changed (George, 2026-10-29)

Asked one at a time, the evening steps 2-4 were built:
- **Confirmed**: *More plugins* first, above *Upload a plugin*; *Remove* of
  a catalogue plugin on the panel and the bars too; on wide screens the
  tile's button at the right; a plugin uploaded under a listed id stays an
  upload, never replaced or updated from the catalogue; a plugin blocked
  during a run switched off at once and the core restarted once.
- **Changed: the notice before a first install only.** An update and a
  Retry start at once. Built the same day.
- **Changed: after a restore, all in one go.** Every catalogue plugin the
  restore needs is downloaded and installed in turn, each without its own
  restart, then the core restarts once; one that cannot be downloaded does
  not stop the others. Built the same day (a test seen to fail with a
  restart per plugin).
- **The samples are withdrawn after the test**, so a release with the
  catalogue offers users none of them; authors find them on GitHub.
- **The samples live only in `gcarstoiu/gexis-sample-plugins`**: the
  copies in `tools/` removed, and the plugin manual and
  `tools/handover-check.py` point there.
- **`gexis-plugins`' main has a ruleset**: changes only by pull request,
  the listing check required; the repository's admin may merge past it, as
  for a change to the tools, which that check refuses.
- **Claude merged the first two listings** at George's word (decision 2
  otherwise stands: George merges).

## The catalogue key (2026-10-29)

Made at George's word as the release key was (ADR-0105): *Gexis Player
plugin catalogue*, master `6847 9EEB 5C99 88C2 B1AB  C07F 461D 30A8 4D8F
5C5E` (Ed25519, certify only), signing subkey `7CD9 86A7 C6ED 8793 6DD2
D9F4 DF79 672A BDE8 906F`; no passphrase, no expiry. R2D2's keyring
(`~/projects/gexis-catalogue-key`) holds only the subkey (`sec#`). The
master, its revocation certificate and a note went to George, to keep off
R2D2. Shown: a signature from R2D2's keyring good against the public key, a
changed file refused; the backup restored into an empty keyring with both
secret keys, and signing. The public half is `packaging/keys/` on
`ph-plugin-catalogue` (the core package carries it from there) and `keys/`
in `gexis-plugins`.

**The first catalogue, serial 1** (Hello and Tone), published the same day
(George's OK): a dry run first, read by the player's own `accept` (offered
on 1.9.1; a changed copy refused); then published, read back through `gh`
and from the address players read, with a good signature.

## The first listing on a test player (plan step 4, 2026-10-30)

On sofapi, a preview of `ph-plugin-catalogue` (core, UI, player; the dialog
fix with it) reading the published catalogue; each outward step asked first
(George). Shown:
- **Installed**: Tone from the panel, Hello from a phone-sized remote, each
  after the notice; *Installed just now*, one core restart, both arrived off
  and ran once switched on.
- **Updated**: Tone 0.2.0 (the same tone; its tag and release, `gexis-plugins`
  #4, serial 2) from its row, without the notice; 0.1.0 kept for one step
  back, its switch kept on, one core restart.
- **Restored**: a backup made, both removed from the panel, the backup
  restored; after the reboot both installed again at the versions they had
  (Hello 0.1.0, Tone 0.2.0), then one restart, both on as before.
- **Withdrawn and blocked** (#5, #6, serial 3): Hello marked on its row and
  kept running; Tone switched off at once, one core restart, its row saying
  why, its switch refusing (a tap does nothing, a write of on is a 409).
  Neither offered on *More plugins*.
- **The end state** (#8, serial 4): Tone withdrawn instead of blocked, as
  Hello: no player is offered either (George, 2026-10-29). Read with the
  Plugins page open on the panel: its row changed with no restart and its
  switch was free again. Both removed from sofapi afterwards (George).
- **Measured on the Pi 4**: twenty synthetic entries (24 KB, a throwaway
  key) verified, parsed and listed in about 12 ms, about 56 kB more memory;
  a lower serial, a changed byte, and an archive against a changed sha256
  each refused, nothing installed.

Found and fixed:
- A withdrawal read during a run reached the plugin's row only at the core's
  next start, and an open page was not told of a new catalogue: the row's
  note is now worked out with every settings read, and a different serial
  moves the settings revision (a test seen to fail without it).
- On a panel left on Plugins, an install's line said *just now* and
  *switched off* hours later, with the plugin on: it now goes when another
  group opens, and *switched off* once the switch is on.
- `publish.sh --dry-run` always signed serial 1: it reads the published
  serial now (`gexis-plugins` #7).
- **Decided (George, 2026-10-30): the signature is named by the serial.**
  About 15 minutes after serial 3 was published, GitHub served sofapi the
  new `catalogue.json` with the previous signature; the read was refused and
  serial 2 kept, as designed. The signature is now
  `catalogue-<serial>.json.sig`, kept on the release, and a player fetches
  the one its catalogue's serial names (`gexis-plugins` #9; serial 4's
  signature moved to the new name, the old file deleted). A test reproduces
  the cached pair; sofapi reads serial 4 so.

## Changed: one store, and plugins that ask for more (George, 2026-10-30)

George found several tiers of plugin confusing (ours that download their
software, ours with a page of their own, uploaded, from the catalogue) and
asked that a plugin be a plugin. Shown Volumio's way (everything a plugin,
one store, community code with the same rights as Volumio's own), moOde's
(no plugins) and Lyrion's (one list, third-party code with full rights), and
two mock-ups, he chose:
- **One store** (option B): the Plugins page lists what is installed, every
  plugin in the same row with a tag for where it came from; one *Add
  plugins* page lists everything available, ours beside the catalogue's.
  Its own decision record before it is built; the mock-ups finished first
  (the bar, Remove), for George's OK.
- **Plugins may ask for more**: rather than a sandbox that stops a whole
  kind of plugin (a TV remote over HDMI-CEC, GPIO controls), a stricter
  first check and declared permissions, each granted only as declared,
  listed in the notice, and asked again when a version wants more. Its own
  decision record; **a CEC plugin is the first** to use it.
- **Both in this phase**, before 1.10.0 (George, the same day).
Ours keep coming with the release, signed with the release key (ADR-0106).

## Amended: GitHub's default policy on `pull_request_target` (George, 2026-12-07)

From 2026-12-02 GitHub enforces a default Actions policy that blocks
workflows triggered by `pull_request_target` in a public repository with no
event policy of its own. The listing check then ended in `startup_failure`
with no job, twice (Spotify Soloist 0.1.8, gexis-plugins #22), and `main`'s
required check `check` could not pass. George chose to allow it for the
check alone: a repository Actions policy, *Listing check on
pull_request_target (ADR-0168)*, active, its condition `workflow_path`
`.github/workflows/check.yml`, its one rule `restrict_action_events`
allowing only `pull_request_target`. The check itself is unchanged: main's
workflow and tools, `contents: read`, no secrets, no credentials kept, the
pull request's head fetched and read as data, never run. Not chosen:
`pull_request`, which would run the pull request's own copy of the check.
Seen: #22's check ran and passed with the policy in place (2026-12-07). The
policy is read with `gh api repos/gcarstoiu/gexis-plugins/actions/policies`.

## Settings (ADR-0022)

None. A switch to hide *More plugins* was offered and declined (George,
2026-10-29): it is always there. With decision 4, no update setting either.

## Measured before it is called done

- Reading and verifying the catalogue on a Pi 4 - time and memory - with
  twenty synthetic entries. *Done 2026-10-30 (above).*
- The sample listed end to end, as in 12, on a test player. *Done
  2026-10-30 (above).*
- An archive that differs from its sha256, a catalogue with a lower serial,
  one with a bad signature: each refused, nothing installed. *Done
  2026-10-30 (above).*

## Unverified

- Nothing from building. `uploads.check` runs in GitHub Actions from the
  player's code alone: seen on every listing's check (#1, #2, #4).

## Not decided here

- Paid plugins, ratings, download counts, comments: none planned.
- Our own plugins updated through the catalogue, apart from releases.
- Authors' own signatures (ADR-0106: a signature says who built it; the
  checksum pins what was read).
- Architectures other than aarch64.
