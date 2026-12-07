# Traps when building and releasing

Moved from `HANDOFF.md` verbatim on 2026-10-29 (George), so that HANDOFF
stays current state. **Read before any package build, image build or
release.** How each was found is in `docs/HANDOFF-ARCHIVE.md` (2026-10-12
block) and `docs/LESSONS.md`. The steps themselves are in
`docs/tech/updates-and-releases.md` §4.

**Since 1.12.1 releases are built on GitHub** (ADR-0173): `release.yml` on the
tag, then `publish.sh --sign rX --channel testing` on R2D2. The *Building*
traps below are a local build's, kept for when GitHub is unavailable.

**On GitHub**
- **No `| grep -q` in a script with `pipefail`** (2026-11-03): `grep -q`
  stops at its match, the writer's next write fails (`cut: write error:
  Broken pipe`), and the pipeline counts as failed - a listed download was
  reported unlisted on a runner, never on R2D2 (the 64 KB pipe buffer took
  it all). Read the output whole first: `grep -q x <<<"$(...)"`.
- **Parse a workflow before pushing it** (2026-11-02): a `: ` inside a
  one-line `run:` is YAML's key separator, and GitHub rejected the whole
  file with no job started. `~/projects/ha-venv/bin/python` has PyYAML:
  `yaml.safe_load(open(".github/workflows/release.yml"))`.
- **Signing on R2D2** needs `GEXIS_RELEASE_GNUPGHOME=~/projects/gexis-release-key`,
  `TMPDIR` in `~/projects/scratch/` (promotion downloads the 1.1 GB image), and
  `packaging/release/out` linked to `~/projects/gexis-release-out` in the
  checkout it runs from (git-ignored; remove the link after); its
  `serials/` holds each channel's last serial, which a channel never goes
  below. It refuses a
  file without an attestation from `release.yml` at the tag.
- **A download the build needs is listed in `packaging/inputs.tsv`** with its
  licence, or the release run fails; `packaging/inputs.sh publish` (with
  `GEXIS_BUILD_CACHE` set) puts it in the mirror.
- **`workflow_dispatch` needs the workflow on `main`**: previews by hand work
  only once a release PR has brought `release.yml` there.
- **`pull_request_target` is blocked in public repositories** from
  2026-12-02 unless an Actions policy allows it: the run ends in
  `startup_failure` with no job, and *Re-run* is refused. gexis-plugins'
  listing check has its policy (ADR-0168, amended 2026-12-07); any new
  workflow on that event needs one too.

- **Tag annotated, like every release before**: `git tag -a vX -m "Gexis
  Player X"` (1.16.0's was lightweight; `build.sh` reads tags with `--tags`,
  so its versions came out right, but a plain `git describe` skips it).
- **The release tag goes on the release-notes commit, nothing after it**
  (1.4.0, 2026-10-22): a package's version is the last commit that touched it,
  and the notes are core's last change - a documents fix committed after them
  and tagged built core as `1.3.1+git67`. A fix found after the notes goes in
  *before* them (reorder the unpushed commits), then the tag.
- **A cancelled run blocks the release PR** (1.5.0, 2026-10-24; again 1.12.0,
  2026-11-02, from the HANDOFF commit merged into `next`): pushing `next`
  again cancels the run on the release commit, and `main`'s ruleset counts a
  cancelled *Core tests* as failed, though the PR's own run passed. **Push
  `next` again only once the release PR's checks have finished**; if a run
  was cancelled, re-run it (`gh run rerun <id>`). **Start no *Tests* run by
  hand after a push of ours** (#108, 2026-11-20): it shares the push's
  concurrency group and cancels its run; only the daily job's bump branches,
  pushed with GitHub's own token, start nothing by themselves.
- **A package rebuilt with new bytes under a published version stops the
  release** (1.18.2, 2026-11-21): `packaging/release/reuse.py` refuses it
  (*already published with different content*). Squeezelite's sources and
  build were unchanged since 1.18.1, yet the runner built its -3 with other
  bytes. Raise the package's revision in its `build.sh` **and in
  `packaging/revisions.json`** (its test fails otherwise, as #110's did), run
  the suite, then move the tag: the failed run uploaded nothing (*Upload,
  unsigned* skipped), so delete the tag here and on GitHub, tag the new
  commit and push. **Again in 1.20.0** (2026-12-07), Squeezelite and
  Shairport Sync: their files byte for byte the same, only `Depends` raised
  (`libavcodec61 (>= 7:7.1.6)`, was 7.1.5) - Debian's ffmpeg update since
  the last release moved `dpkg-shlibdeps`' floor. Any package of ours
  linked against a Debian library can do this at any release. The tag then
  sits after the notes, so `gexis-core` is versioned `+gitN` from the
  previous tag (1.18.2's too); the release players read is `gexis-player`'s,
  HEAD's, and comes out right.

**Building**
- **R2D2's `/` fills up** (moved from HANDOFF, 2026-11-10): Docker's
  containerd store keeps images on `/`, not in `/home/docker`, and pi-gen
  rebuilds its 1.16 GB build image on every image build, about 1.7 GB at a
  build's peak; check `df -h /` before one.
- **Clear space with `make prune`, never `make clean`**: `clean` destroys the
  warm pi-gen stages (~9 GB; a cold build is ~40 min against ~15).
- **Never `docker start pigen_work`** - it starts a build. Read its volumes
  with a throwaway `docker run --rm --volumes-from pigen_work ...`.
- **Do not edit `core/`, `ui/dist`, `skins` or `stage-gexis` while an image
  builds**: they are bind-mounted live, and the `.info` would name a commit
  the image does not hold.
- **If the copy-out dies after a finished build, `make fetch-deploy`**
  recovers the image; an interrupted copy can truncate an older file in
  `deploy/` - check sizes.
- **Deleting a stage does not delete what it installed** until
  `stage-gexis`'s work directory is cleared (LESSONS 45).
- **A pinned package can vanish from the archive** (`alsa-lib`, ADR-0021):
  `make image` then stops at `00-alsa`; read the archive's own `Packages`
  index before changing anything.
- **Package versions take 7 hex characters** (`build.sh --abbrev=7`); a
  history rewrite after previews makes dpkg see a downgrade - put a preview
  device back with `apt-get install --allow-downgrades`, dry run first.

**Releasing**
- **Run `verify-image.sh` from the release worktree** (local): from the main
  checkout it compares against code the release does not carry (0.11.0: five
  false fails). With `GEXIS_BUILD_CACHE` unset it skips the Plexamp check
  (1.12.0's 160 checks against 161); GitHub always has the cache.
- **A skin pack whose version did not change ships the published file**
  (1.4.0): a rebuilt archive with the same files differs in bytes, and the
  repository refuses one version with two contents. Automatic since
  ADR-0173: the workflow takes the last release's packs into the build cache
  (`published.py last`), and `build.sh` replaces a rebuilt one by the
  published file (`published.py prefer`).
- **GitHub caches `channels/<name>` for minutes after a publish**: verify the
  new file with `gh release download channels`, not the public URL. A new
  part's `InRelease` too (1.14.0): `--sign` asks for it first, and the 404
  was served for a minute or two after the upload.
- **GitHub can slow or refuse downloads made without signing in** (1.15.0,
  its incident *timeouts for some unauthenticated users*): the mirror and
  the published indexes took 26 and 20 minutes instead of 1-2, and
  `--sign` stopped at once on a 503 for `parts.plain`, which `gh` (signed in)
  fetched at once. Nothing was signed; the script fetches as a player does,
  so wait until a plain `curl` gets a 200, then sign. Players cannot update
  meanwhile either.
- **The API page's deploy can time out in GitHub Pages' queue** (1.14.0,
  `deployment_queued` for ten minutes): the page built; `gh run rerun <id>
  --failed` deployed it. It is not one of `main`'s required checks.
- **A package versioned by its upstream (CamillaDSP, go-librespot,
  Squeezelite, PeppyALSA and the rest) is not reinstalled at the same
  version**, whatever files of ours it carries (LESSONS 53). The review of
  1.16.1 changed CamillaDSP's unit under an unchanged `4.1.3-1`; found by
  listing the preview's packages before installing. `packaging/revisions.json`
  records each one's revision and a hash of its own files, and
  `test_package_revisions.py` fails until a changed one's revision is raised.
