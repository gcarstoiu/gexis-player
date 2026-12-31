# Development

## Working contract

**George** sets requirements, acceptance criteria, trade-offs and UX. Reviews
PRs. Decides anything that would become an ADR.

**Claude** implements, tests, and opens PRs. Does not commit to `main`.

### When Claude must stop and ask

- The work requires a decision not covered by an ADR or by acceptance criteria.
- An ADR turns out to be wrong, unimplementable, or in conflict with another.
- A measurement contradicts a finding.
- The acceptance criteria for a phase cannot be met as written.

In all four cases: stop, describe the problem, propose options. Do not decide
and continue.

### How changes land — George's rules, 2026-09-12

**One change at a time, each gated on George's own hardware regression
pass.** Stated for Phase 2c's criteria 7-10 and applying from there on:

- **Nothing ships without George running the regression test himself.**
  Claude's own automated verification is evidence to hand him, never a
  substitute for it. "Verified on `gexis`" by Claude is not the gate.
- **Land one change at a time, never a batch.** A batch "results in many
  possible breaking changes" — it makes a regression impossible to
  attribute, which is precisely how this project lost two days.

Not a new caution, a scar: Finding 014's `/player/resume` and Finding 013
§1's `stop_unit`/`restart_after_release` were both shipped and reverted
within a day, both passed scripted testing first, and both travelled
alongside other changes. ADR-0010 carries the reverts; `docs/LESSONS.md`
carries the pattern.

If a measurement turns up a defect part-way through a criterion, surface it
and let George choose whether to fix it now or after — do not fold the fix
into the change in flight.

### The settings inventory is kept current as work happens

**George's rule, 2026-09-13.** Implementing anything that comes — or might
come — with a setting means proposing it for
[ADR-0022](decisions/0022-settings.md)'s inventory, and appending it **only
after George confirms**. He is PM; the inventory is his list, so a row is
proposed, never silently added.

*Why the rule exists:* that inventory went stale once already. Assembled
2026-09-04, by 2026-09-13 it had missed Phases 2-4, ADRs 0024-0028 and
every volume finding — 16 items where there should have been about fifty,
with two whole groups (arbitration, and system/maintenance) absent
entirely. Nobody decided to leave them out; nothing prompted anyone to
write them down while the work was happening, so they had to be
reconstructed from the records afterwards, which loses the reasoning that
was live at the time.

It also protects a real hazard. Several rows are placeholders nobody ever
confirmed — `restore_volume_floor_db` at −40 dB is the clearest — and a
settings screen built on a list nobody kept current would ship those
placeholders as though they were choices.

*What counts as a trigger:* a hardcoded constant, a new value in `Config`
or `core.toml`, a behaviour with a plausible second choice, or anything
that would differ per installation. Mark the proposed row the way that
record does: **[R]** recorded / **[H]** hardcoded today / **[N]** genuinely
new suggestion / **[?]** a decision George still owes — and add any **[?]**
to the waiting-on list at the end of the inventory.

### UI work: imported whole, wired progressively, checked against a picture

**George's decisions, 2026-09-13.** From Phase 4 the UI is built from
complete designs rather than per-phase mockups: **import the whole design,
render it, and wire the backend to whatever phase we are actually at.** The
alternative — hiding unwired parts — would have made Claude decide what each
screen looks like with elements removed, which is design work landing in the
wrong hands.

Three things keep that honest:

1. **Unwired UI is marked in code**, with one convention, so "what is still a
   shell" is a generated list rather than something remembered. **The
   convention (2026-09-15): a `data-unwired="<step or phase>"` attribute** on
   the element — `4e`, `phase-6`, `home` — listed with
   `grep -rn data-unwired ui/src`. It doubles as
   the wiring backlog for Phases 6 and 8.
2. **Removal is continuous.** The phase that wires a control clears its marker
   as part of that work — it is editing those components regardless. Phase 9
   criterion 2 is only the backstop for whatever slipped through; a one-off
   audit there would be the largest-possible-batch change at the point of
   least appetite for churn.
3. **Accuracy is checked against a picture, not a description.** For each
   screen, screenshot the running UI **from the device's own Chromium at
   1280x800** and compare it to the design's exported PNG. The device's
   browser is the only authoritative render (ADR-0023 pins it) and it catches
   what a dev-machine render hides: self-hosted fonts, DPI, real panel
   colour. The comparison is what stops "is this accurate?" becoming an
   exchange of opinions.

Design deliverables are therefore: the artboard HTML/CSS, **static PNG
exports per state**, tokens as CSS custom properties, component boundaries,
and phase labels on elements. The exports are committed to the repo as
reference-only, never built, so a later redesign is a diff rather than a
re-derivation.

**How an export lands (2026-09-15).** Claude Design cannot write to the repo;
George copies each export into `design/`. So history is kept by commit:

1. The previous export is already committed, so nothing is lost by
   overwriting it. **Replace the folder's contents wholesale** (delete, then
   paste) so a file the new export dropped shows up as a deletion.
2. Claude commits the export **on its own, before any port work**
   (`Design export: <what changed>`), then reads `git diff HEAD~1 -- design/`
   to see what actually changed rather than what the export says changed.
3. `design/source/` is locked — built from, never edited. Run
   `design/verify.html` over HTTP after any change to the package.

**Deviations the port keeps across exports.** Claude Design does not know
about these, so a new export will not contain them. Re-apply them when
porting, until the design takes them in.
**[design/IMPLEMENTED-DIFFERENTLY.md](../design/IMPLEMENTED-DIFFERENTLY.md)
collects all of them for Claude Design** - the list below plus everything
decided since, sorted by whether it was hardware, a UX call or scope
(written for the Phase 9 sweep, 2026-09-18):

- **Volume glyph (2026-09-15, George).** The now playing volume button draws
  the drawer's 30px glyph (`ui/src/lib/VolumeIcon.svelte`), not the design's
  26px one, whose three arcs merge at full volume.
- **Drawer opens on a change from elsewhere (2026-09-15, George).** A
  phone's volume change opens the drawer, which closes 3 s after the last
  change. The panel's own changes and a takeover's restored level do not
  open it.
- **Press feedback shrinks, it does not fill (2026-09-16/17, George).** The
  design's grey press fill read as a flash on the play button, then on
  prev/next/shuffle/repeat, then on now playing's Home, Settings' Back and
  the mini strip. Those keep their resting fill and shrink instead.
- **The library and Settings are mounted only while open (2026-09-17).** The
  design leaves both in the page at opacity 0; on the panel the closed
  library then covered now playing in black.
- **Mini strip volume glyph (2026-09-17).** The strip draws the drawer's
  30px glyph, for the same reason as now playing's button above, not the
  design's 24px one.
- **New Music artist names at 0.60 alpha (2026-09-17).** The design uses
  0.55, under its own 4.5:1 floor for 15px text (`design/tokens.css`).
- **Card counts are singular where they should be (2026-09-17):**
  "1 playlist", not the design's "1 playlists".
- **Settings inventory (2026-09-15).** `idle_grace` is not a row — ADR-0033
  merged it into `idle_timeout` (5 min); `travel_curve` is decided (ADR-0034,
  marks `RH`); `drawer_on_external` and `drawer_autohide` are added under
  Display › Panel. The daemon's `settings_registry.json` is authoritative.

### Branching

- One branch per phase: `phase-0-image`, `phase-2-arbitration`.
- Sub-PRs into the phase branch where a phase is large. Phase branch merges to
  `main` when its acceptance criteria pass.
- Commits are small and describe *why*, not *what*.

### The build's downloads are cached locally

`make image` vendors five third-party artefacts — Gelo5's skins (143 MB),
the two Peppy engines and the screensaver templates, the DSEG font, and
go-librespot. Each is pinned by sha256 and, since
[ADR-0042](decisions/0042-a-local-cache-for-vendored-downloads.md), read from
a content-addressed cache before the network.

- The cache lives at `$HOME/.cache/gexis-player/downloads`, or wherever
  `GEXIS_BUILD_CACHE` points, and is bind-mounted into pi-gen's container.
- Entries are named by their checksum, so a hit verifies itself and a changed
  pin is a different file rather than a stale one.
- **It is optional.** Delete it and the next build refetches. A build with no
  cache mounted behaves exactly as it did before.

**It is not a backup.** It protects the machine holding it, not a fresh
clone. A mirror we control is the thing that would, and is deferred.

### Model split

Sonnet in Claude Code for implementation. Escalate to Opus after two failed
attempts, or immediately for anything that would become an ADR.

### Licence

gexis-player is GPL v3 (ADR-0025). Every source file we author carries
`# SPDX-License-Identifier: GPL-3.0-or-later` (or the equivalent comment
syntax) as its first line. Vendored third-party files keep whatever header
their upstream carries; do not add our SPDX line to a file we didn't write.

---

## Phases

Ordered by risk retirement. Audio arbitration cannot be retrofitted; screens
can. A phase is done when every criterion is demonstrable, not when the code
looks finished.

### Phase 0 — Reproducible image that makes a sound

**Closed 2026-09-05**: all seven criteria met, merged as PR #1.

**Acceptance**

1. `make image` on a clean checkout produces a bootable `.img` with no manual
   steps.
2. The build records every package version it pinned, in a file committed with
   the artefact.
3. Flashing the image, adding Wi-Fi credentials to the boot partition, and
   booting yields a machine reachable over SSH by key, **with root
   available to that session** (passwordless sudo for `pi`) — a shell
   that cannot become root cannot be administered. Amended 2026-09-05:
   the original wording asked only for a reachable shell and got exactly
   that — `pi` locked, password-less, no sudoers grant, unreachable to
   itself as root. Found on hardware, not by re-reading this criterion.
   The provisioning-credentials gitignore defect had the same shape: a
   rule that was correct exactly where it was checked and absent
   everywhere it wasn't stated to matter. Both times the criterion (or
   the check) was satisfied precisely and literally, and that was the
   problem.
4. `aplay -D output <testfile>` plays audibly. Card referenced by name.
5. `/etc/alsa/conf.d/output.conf` contains no `type plug` and no card index.
6. `libasound2t64` is `1.2.14-1+rpt1` and held.
7. Every build records the exact package set it produced, as a manifest
   alongside the `.img`. Rebuilds are not guaranteed to produce an
   identical set.

### Phase 1 — Takeover gap

**Closed by absorption into Phase 2**: its three criteria became Phase 2's criteria 8-10, closed with Phase 2.

**Absorbed into Phase 2.** The takeover gap has to be measured on the image,
not a hand-built machine — measuring it on `rig` would characterise `rig`,
not the product. The renderers it needs (squeezelite, go-librespot) are
Phase 2 deliverables, so a standalone Phase 1 cannot run before Phase 2
exists to run it on. Its three criteria are now Phase 2 criteria 8-10. This
heading is kept, unnumbered content, so the later phase numbers do not
shift.

### Phase 2 — Audio layer and arbitration

No UI. Verified from logs and CLI.

All deliverables ship in the image, via `stage-gexis`. Hand-installing on
`gexis` is acceptable for exploration mid-phase, but nothing in this phase
is done until it is in the build.

**Iteration loop, demonstrated for systemd units and config files only:**
edit on `gexis` over SSH, confirm the fix works there, then port the
change into `stage-gexis` and rebuild once. The rebuild makes the fix
real — part of the reproducible image — it is not how you find out
whether the fix works; that happens on `gexis` first. This loop is *not*
yet demonstrated for the Python core, which has never been iterated on
in the image. Do not assume it holds there until it has been.

The Python core first appears here, not in Phase 3: the arbitration
supervisor has to exist, in the image, for criteria 3-7 to be real and for
the takeover gap measurement (criteria 8-10, absorbed from Phase 1) to
characterise the product rather than a hand-built stand-in. This exercises
ADR-0021's venv packaging decision earlier than the phase order implied.

**Sub-phases**, one branch each off `phase-2-arbitration`, merged back to it
when their criteria pass:

- **2a — criteria 1-2.** Renderer packaging. **Done, verified on
  hardware.**
- **2b — criteria 3-6.** Arbitration core, timeout ladder, volume bridge,
  boot volume. The Python core lands here, plus ADR-0021's venv addendum.
  **Done, verified on hardware, 2026-09-10.** Criteria 3 and 6 hold
  cleanly. Criterion 4 (timeout ladder) and criterion 5's fixed-output
  half each carry one explicitly deferred item, George's decision,
  2026-09-10 — not oversights: Bluetooth's release ladder was found
  once (2026-09-08) to still hold the device after a full SIGKILL
  escalation, not specifically re-reproduced since (every Bluetooth
  release measured this phase succeeded via polite stop alone); and
  fixed output mode (mixer locked at 240, phone sliders inert) was
  never implemented in `gexis_core` — only variable mode is built and
  hardware-verified. See ADR-0010's "Open" section and ADR-0018's "To be
  recorded once resolved" for the full record of both.
- **2c — criteria 7-10.** Criterion 7 is an attack test across all
  renderers, not a feature, so it belongs with the takeover gap
  measurement rather than with 3-6. **Criteria 7-10 need re-running after
  2d** — every number in Finding 015 was measured against the release
  mechanism ADR-0027 replaces.
- **2d — criteria 3-4, reworked for [ADR-0027](decisions/0027-lms-power-as-arbitration-mechanism.md).
  DONE, verified on the flashed image, 2026-09-12.** Closed on: 84 unit
  tests; the installed core diffed file-by-file against the branch HEAD so
  the image genuinely contains it (the previous image silently predated
  Finding 016 entirely, which is why this is checked rather than assumed);
  13/13 end-to-end checks run against the flashed build — Spotify's first
  ALSA open succeeds with `active` firing (0.89s), LMS returns on
  activation with playback and position restored (0.89s), deactivation
  leaves nobody holding the device; and George's own listening pass —
  takeovers correct, seek resumes at the right position, power-off silent,
  power-on a barely-audible click he judged not worth chasing. Session logs
  show no ladder escalation of any kind and zero go-librespot
  "resource busy" failures, the signature blocker 2 used to leave on every
  handoff.
  **Not covered by this closure:** criterion 4's Bluetooth exception is
  unchanged and still open (ADR-0010); criteria 7-10 still need re-running
  (2c); ADR-0027's own deferred items stand.
  New, 2026-09-12. LMS's player power becomes the arbitration mechanism:
  record the transport state, `pause`, then `power 0` on release;
  powering on is the acquisition; restore the recorded state on return;
  no permanent base slot. This is a **rework of already-accepted
  criteria, not new scope** — 2b's work was correct against the wording
  it was verified under, and that wording has since changed. Touches
  `adapters/lms.py`, `arbitration.py`'s base-slot assumption
  (`_active is None` currently means "LMS is current" and has to become a
  real nobody/lms/other tri-state), and the base-slot assumptions baked
  into `core/tests/test_arbitration.py`. Evidence: Finding 018.

  **Branch: `phase-2d-lms-power`, cut off `phase-2c-takeover` rather than
  off `phase-2-arbitration`** (George's call, 2026-09-12, to keep 2d's work
  separate). A deliberate deviation from the one-branch-off-the-phase-branch
  rule above, not drift: 2d's code modifies the same `arbitration.py` and
  `volume.py` that 2c's Finding 016 polling fix and blocker 4 volume fix had
  already changed, so branching off `phase-2-arbitration` would have produced
  a tree that was never built or tested in that configuration - this repo's
  recurring "verification ran against the wrong reality" failure. 2c's own
  branch was moved back to the last pre-ADR-0027 commit so the two do not
  overlap; it was local-only and unpushed, so nothing published was rewritten.

**Known interim regression, accepted deliberately (2026-09-12).** ADR-0027
makes takeovers clean but leaves LMS deactivated afterwards, and nothing
re-activates it silently. Until Phase 4's activation control ships
(criterion 7 there), **the only way back to LMS after a Spotify or
Bluetooth session is the LMS phone app.** For the phases in between, the
box is better at handing over and worse at coming back. George accepted
this knowingly — he uses the LMS app anyway — but it is the reason
activation was pulled into Phase 4 rather than left to Phase 6's
capability-driven transport controls.

**Extended 2026-09-15:** Phase 4 criteria 6 and 7 were withdrawn (George —
starting playback from the phone re-activates LMS, so nothing is stranded).
This regression is now accepted **until Phase 7's library browse**, not
Phase 4.

**PHASE 2 CLOSED, 2026-09-12.** All ten criteria met, with five items
carried out explicitly deferred rather than silently unmet. Sub-phases
2a/2b/2c/2d all closed; the whole phase was verified on the flashed image
`v0.2.1-51-g89dca15-dirty`, not on hand-installed builds.

**What is deferred, and therefore what this closure does NOT claim:**

| deferred | criterion | why |
|---|---|---|
| Bluetooth's release ladder still does not free the device | 4 | Found 2026-09-08, never re-reproduced since the busy-check fix; George's decision 2026-09-10 to defer. ADR-0010 "Open". |
| Fixed output mode is unimplemented | 5 | Only variable mode is built and verified. ADR-0018. Most naturally built once mode selection has a UI (Phase 4+). |
| Criterion 7 unproven for Bluetooth pairs | 7 | Not scriptable — contested rounds need a human tapping a phone each time. |
| Cross-rate takeover gap unmeasured | 8, 9 | A large library scan found zero non-44.1kHz files. Needs test content sourced first. **This half of criterion 8 is unmet, not met-with-caveats.** |
| Bluetooth takeover gap unmeasured | 8, 9, 10 | Same scriptability limit. Bluetooth pairs therefore show the transition screen by default. |

Also carried forward, decided rather than open: Bluetooth discoverability
stays at BlueZ's 3-minute default (ADR-0024), so re-pairing after a reflash
must happen within three minutes of boot.

**Acceptance**

1. squeezelite, go-librespot and bluealsa-aplay installed, each writing to
   `output`, each as a systemd unit.
2. `squeezelite -V DAC` asserted at startup; the unit refuses to start if the
   mixer control is absent or misnamed.
3. Arbitration: one renderer holds the device, or none. Acquisition on
   connection per ADR-0010's table **as amended by
   [ADR-0027](decisions/0027-lms-power-as-arbitration-mechanism.md)** —
   for LMS that is powering the player *on*, not pressing play. Takeover
   disconnects Connect-type renderers; for LMS it records the transport
   state, pauses, then powers the player off, and the player stays
   deactivated until the user activates it again.
   **Ships without ADR-0010's sync-group behaviour** — explicitly
   deferred, not unresolved; see ADR-0010's "Open" section.
   **Reworded 2026-09-12 (ADR-0027).** The previous wording said "base
   slot LMS, one active slot" and deferred empty-base-slot behaviour as
   undefined. There is no base slot now, and "no renderer holds the
   device" is a routine state rather than a deferred edge case — so that
   deferral is answered, not carried. Criterion 3 was verified against
   the old wording in 2b (2026-09-10); re-verification against this
   wording is 2d.
4. Timeout ladder on release: polite stop → SIGTERM → SIGKILL, each step
   logged, applying uniformly to every renderer as written.

   **LMS no longer reaches this ladder in normal operation, as of
   2026-09-12 ([ADR-0027](decisions/0027-lms-power-as-arbitration-mechanism.md)).**
   Powering the player off frees the ALSA device in 0.06-0.11s (measured,
   n=4, Finding 018) against 1.44s for a commanded pause, so the polite
   rung succeeds every time and escalation is unreachable short of a
   genuine fault. The ladder stays in place as the escalation safety net
   and still applies in full to Spotify and Bluetooth. Everything in the
   next paragraph is now **history** — kept because it is the reasoning a
   later reader would otherwise re-derive, and because the SIGKILL-not-
   SIGTERM point remains true of squeezelite if the ladder is ever
   genuinely reached.

   **History, not current behaviour:** LMS went through two reverted attempts
   (2026-09-06, 2026-09-07) at routing around squeezelite's `-C` idle
   timer — skip the polite rung and SIGTERM immediately, then SIGKILL
   unconditionally — before landing on the actual fix, 2026-09-08:
   `squeezelite.service` runs `-C 1`, which measured ~700ms to release
   against a commanded pause (no audible artefacts), comfortably inside
   the default 3s polite grace. LMS's ladder *timing* needs no exception
   anymore. Its escalation *signal* still does, permanently: squeezelite
   exits cleanly on SIGTERM (systemd never counts that as a failure), so
   `LmsAdapter.signal_stop` always sends SIGKILL regardless of which
   rung called it — confirmed necessary twice, including a live
   reproduction from the ladder's own genuine escalation after `-C 1`
   shipped (a real takeover still needed the full ladder once). See
   ADR-0010's amended implementation note for the full history.

   **Bluetooth is a live, unresolved exception as of 2026-09-08:** the
   full ladder ran against `bluealsa-aplay.service` — polite stop
   (disconnect), SIGTERM, SIGKILL — and the device was still held after
   SIGKILL. Not fixed; see ADR-0010's "Open" section for the two
   candidate causes (a too-fast unit restart racing the check; the
   process holding the PCM open even after its IO worker exits on
   disconnect) and why the fix likely isn't "kill it more reliably."
5. Volume bridge: phone-app volume moves the hardware mixer in variable mode and
   does nothing in fixed mode.
6. Boot volume is the configured safe level, not restored.
7. No renderer can be made to play while another holds the device.
   **MET for LMS↔Spotify, 2026-09-12** — 24/24 genuinely contended rounds,
   zero violations, with no ladder escalation and `NRestarts=0` throughout
   (Finding 019). **Unproven for any Bluetooth-involving pair**, deferred
   with criterion 8's Bluetooth leg for the same reason. Note the previous
   attack test had silently stopped contending at all under ADR-0027's
   acquisition model and would have reported a false pass — see the finding.
8. Takeover gap: time from stop of renderer A to first sample of renderer B,
   measured same-rate and cross-rate, reported as a distribution over at
   least 20 runs.
   **MET for the same-rate LMS↔Spotify pair, 2026-09-12** — n=33
   (LMS→Spotify, median 224.6 ms) and n=27 (Spotify→LMS, median 335.2 ms),
   both clearing the ≥20 requirement, against Finding 015's 1827.8 ms and
   4170.9 ms on the old mechanism. Zero product-side failures across 72
   attempted rounds. See Finding 020.

   **Narrowed by George's decision, 2026-09-12, to the same-rate
   LMS↔Spotify pair only.** Two legs are deferred, both for reasons of
   what can actually be measured rather than of effort:
   - **Cross-rate: no content exists to test with.** A full library scan
     (tens of thousands of tracks, LMS's own `songs` JSON-RPC query, paginated) found
     **zero non-44.1kHz tracks**. Testing this leg would mean sourcing and
     adding dedicated test content first. Deferred, not skipped — the
     criterion's cross-rate half is unmet and stays unmet.
   - **Bluetooth-involving pairs: not scriptable.** `bluetoothctl connect`
     reconnects the A2DP profile but not reliably the audio stream, so
     contested Bluetooth rounds need a human tapping a phone for every
     run — which a ≥20-run distribution makes impractical. A harness
     limitation, not a product defect. Bluetooth's own release is also
     still 2.5-2.9s and untouched by ADR-0027, so its numbers would
     characterise a path with a known open defect (ADR-0010's Bluetooth
     release item).

   **What this means for criterion 9/10:** they can be satisfied for the
   same-rate LMS↔Spotify pair and for nothing else. Criterion 10's
   transition-screen answer is therefore a per-pair answer with two pairs
   unmeasured — say so rather than generalising from the one that was.
9. Result recorded as a finding with scope stated.
   **MET, 2026-09-12 — [Finding 020](findings/020-criterion8-takeover-gap-adr0027.md)**,
   which supersedes Finding 015's numbers entirely (those were measured
   against the mechanism ADR-0027 replaced). Scope stated there: same-rate
   LMS↔Spotify only, activation route only, cross-rate and Bluetooth
   deferred and explicitly unmet.
10. ADR-0010 **and ADR-0027** amended to say whether handoff needs a
    transition screen. **MET, 2026-09-12 — George's decision: the screen
    exists and is shown by DEFAULT, skipped only for a pair measured below
    1 second.** Evidence-gated rather than a fixed list: a pair earns its
    exemption by being measured and loses it if a later measurement moves
    it back above. Today that exempts same-rate LMS↔Spotify (224.6 /
    335.2 ms) and exempts nothing else — Bluetooth pairs and cross-rate are
    unmeasured and therefore show it. Recorded in ADR-0010's "Handoff
    transition screen" section; ADR-0027 cross-references it.
    **Consequence:** the transition state is a real Phase 4 requirement,
    and the renderer pair must be known at render time to decide whether to
    show it. **Note the answer is now likely per-pair, not
    global:** LMS↔Spotify handoffs measured 0.07-0.7s under ADR-0027,
    while Bluetooth→LMS is still gated by Bluetooth's own 2.5-2.9s
    release, which ADR-0027 does not touch.

### Phase 3 — Core state daemon

**Closed 2026-09-12**: all six criteria met (`docs/HANDOFF-ARCHIVE.md`).

Still no UI. Tested with a WebSocket client.

**Acceptance**

1. Normalised playback model published over WebSocket: the seven skin fields
   plus position and duration. **The model must also express "no renderer
   holds the device" and each renderer's availability**
   ([ADR-0027](decisions/0027-lms-power-as-arbitration-mechanism.md),
   2026-09-12) — the old model could always name a current renderer,
   because LMS was permanently the base. It no longer can, and the UI
   cannot offer to activate LMS unless the model says LMS is
   deactivated.

   **MET, 2026-09-12** — `model.py`/`state.py`/`wsserver.py` built and
   hardware-verified on `gexis` (hand-installed into the running
   `gexis-core.service` over SSH, George's explicit call for this
   testing round — see HANDOFF.md for why that's noted as a one-off
   rather than a standing workflow decision). "Availability" means
   "backend reachable", George's decision: only LMS ever gets an
   activate control from our own UI (Phase 4), so that's the only thing
   the field needs to gate or explain; Spotify/Bluetooth availability is
   a status line, not a button. All three renderers confirmed by George
   against a live WebSocket client: LMS metadata verified end-to-end
   against real library tracks and a live radio stream (title, artist,
   album, artwork, sample rate, position, duration, and the
   `current_title` remote-stream fallback all correct); Spotify's
   metadata and its "went inactive" release both confirmed; Bluetooth's
   metadata confirmed after a same-session fix (see below). "No renderer
   holds the device" confirmed reachable from all three renderers, not
   just LMS's own deactivation.

   Two real defects found and fixed live during this verification, both
   recorded in full in HANDOFF.md: Bluetooth reported no metadata at all
   (BlueZ's `MediaPlayer1` proxy has no `on_properties_changed` of its
   own — the signal belongs to `org.freedesktop.DBus.Properties`
   instead) and Spotify/Bluetooth disconnects never told the supervisor
   "nobody holds it now" (`on_release` was wired for LMS's deactivation
   only — an oversight in the original ADR-0027 work, George's call, not
   a deliberate deferral). Both fixed and re-confirmed on hardware.
2. Adapters for LMS (CometD), Spotify (go-librespot API) and Bluetooth (BlueZ
   D-Bus), each declaring capabilities and acquisition/release behaviour.

   **MET, 2026-09-12** — `Capabilities` (`adapters/base.py`), ADR-0013's
   contract fields derived from the three built-ins' actual behaviour:
   audio connection (ADR-0009, "output" for all three today), the named
   acquisition events each adapter treats as a takeover, and which of
   ADR-0014's seven skin fields each renderer can ever supply (artwork/
   sample rate — Bluetooth has neither, confirmed live against a real
   phone this session). `release_action` is not duplicated here; it
   already exists on `Adapter` and is used directly by `arbitration.py`.
   `controls` (transport commands accepted from outside) is declared but
   left honestly empty on all three — no adapter exposes a way to send a
   user's command yet, Phase 4 has no transport controls beyond LMS
   activation, and Phase 6 is where that becomes real. Published as a new
   `capabilities` field in the state WebSocket payload alongside
   criterion 1's fields; confirmed correct on `gexis`.
3. Adapters implement the public plugin contract — no special casing.

   **MET, 2026-09-12, scoped by George's explicit decision.** Two
   readings were possible: removing renderer-name branching from the
   core's own wiring code (in-process, extending criterion 2's
   Capabilities), or actually restructuring the three built-ins into
   separate OS processes per
   [ADR-0016](decisions/0016-plugins-as-separate-processes.md)'s IPC
   model. George chose the former — the built-ins stay in-process Python
   classes; ADR-0016's separate-process architecture is not attempted
   here and remains open for whenever a real second plugin needs it.

   Found by grep, not hypothetical: `renderer_volume.py` hardcoded
   `MANAGED_RENDERERS = ("lms", "spotify")`, `volume.py` branched on
   `if renderer == "spotify"`, and `__main__.py` constructed two
   `DummyMixerBridge` instances and one `VolumeBridge` by naming
   "lms"/"bluetooth"/"spotify" directly. Fixed by extending
   `Capabilities` with the volume side of the contract —
   `volume_managed`, `volume_mechanism` (`DUMMY_MIXER` or
   `SOFTWARE_API` — two genuinely different mechanisms, not an arbitrary
   split), `dummy_mixer_card` — so `__main__.py`'s wiring derives both
   the managed-renderer set and which bridge each renderer needs from
   its own adapter, rather than naming any renderer by hand.
   `DummyMixerBridge` itself needed no changes — it was already generic;
   all the special-casing was in what constructed it. Verified on
   `gexis`: a clean restart, and both `restore_volume`'s write-on-acquire
   and the `DummyMixerBridge` mirror path (a live LMS volume nudge)
   produced the same values as before the refactor — no behavioural
   change, only where the renderer-specific facts live.
4. Metadata file written in moOde-compatible format.

   **MET, 2026-09-12.** `metadata_file.py` writes `/var/local/www/
   currentsong.txt` in moOde's own key=value format - sourced directly
   from `moode-player/moode`'s `worker.php` (`updExtMetaFile()`), not
   assumed: plain `key=value` lines (not JSON, despite some forum/UI
   docs describing that shape elsewhere in moOde's stack), atomic write
   via a `.tmp` file, rename, then `chmod 0666`. **Scoped by George's
   decision to only the fields the model already has** — `file`,
   `artist`, `album`, `title`, `coverurl` — leaving out `encoded`/
   `bitrate`/`outrate` (moOde's closest analog, its "external renderer
   active" branch, needs codec/bit-depth data and live ALSA hw_params
   this codebase doesn't track) rather than faking them. Renderer labels
   ("Squeezelite Active", "Spotify Active", "Bluetooth Active") are
   moOde's own vocabulary verbatim. Verified on `gexis`: real file,
   correct permissions, correct content against a live LMS track.
5. SQLite config store; settings survive a service restart.

   **MET, 2026-09-12.** `settings.py`'s `SettingsStore` - generic
   key-value persistence, JSON-encoded values in one table so a future
   setting never needs a schema migration, only a new key. Holds no real
   setting yet: none of ADR-0022's inventory (output mode, boot volume,
   device name, Bluetooth trusted devices, ...) has a UI to change it
   before Phase 4 exists - building the storage mechanism ahead of what
   will use it, same pattern as criteria 1-4. Distinct from `config.py`'s
   `Config` (deployment-time TOML, edited by hand over SSH) - this is
   runtime state. Wired into `__main__.py` so the DB and schema are
   exercised for real on the image. Verified on `gexis`: a value set
   before a service restart reads back correctly after one.
6. Track change on LMS appears on the WebSocket within a bounded time, measured
   and recorded.

   **MET, 2026-09-12 — [Finding 021](findings/021-criterion6-lms-track-change-latency.md).**
   20/20 rounds, n=20, median **699.5 ms** (min 644.0, max 787.3) —
   tight, unimodal, no outliers. Measured on `gexis` itself (T0 issuing
   `playlist play` to the real LMS server, T1 the first WebSocket frame
   carrying the new track's metadata), alternating between two distinct
   local library tracks so every round is an unambiguous change. **No
   numeric bound was specified anywhere in this project's records for
   what "bounded" means** — the finding reports the measured
   distribution as the record rather than asserting a pass/fail line
   against a number that was never written down. Scope: one pass, one
   session, both tracks 44.1 kHz (the library has no other content to
   test with), LMS already active throughout (this is a mid-session
   track change, not an acquisition — Findings 018/020 cover that
   separately).

**PHASE 3 CLOSED, 2026-09-12.** All six criteria met. See HANDOFF.md for
the full session record, including two live defects found and fixed
during verification (Bluetooth's D-Bus interface bug; the Spotify/
Bluetooth `relinquish()` oversight) and the scope decisions George made
along the way (availability semantics, criterion 3's in-process fix
over ADR-0016's separate-process model, criterion 4/5's minimal scope).

### Phase 4 — UI shell, idle screen, now playing (display-only, plus LMS activation)

**Closed 2026-09-16** (`docs/HANDOFF-ARCHIVE.md`, sessions 12-14).

**Acceptance**

1. Chromium kiosk under labwc at 1280x800, starting on boot, never restarting.
2. Idle screen loads the configured URL, with a built-in fallback for
   unreachable and unconfigured.
3. Now playing shows metadata for all three renderers. No transport controls
   yet. **Volume is not a transport control and is in scope — see criterion 8**
   (George's decision, 2026-09-12); transport proper (play/pause/next/previous/
   seek) stays Phase 6.

   **Now playing shows no sample rate and no codec — dropped in the design
   (George, 2026-09-15).** The paragraph below is withdrawn for now playing.
   ADR-0019's codec rule for the *Peppy screen* is untouched, and the `codec`
   field built in 4a stays in the payload for it. *Withdrawn text follows.*

   **Bluetooth's sample-rate field carries the codec, not a rate**
   (George's decision, 2026-09-12, extending [ADR-0019](decisions/0019-peppy-screen-lifecycle.md)'s
   rule for the Peppy screen to now playing as well — "the decode rate is the
   codec's, not the source's"). This needs new adapter work: no codec is
   captured anywhere today. BlueZ's `MediaTransport1` carries it and that
   object is already watched (it is one of the two Bluetooth acquisition
   signals), so it is an extension of existing code rather than new plumbing.

   **Missing metadata may be filled in later and the layout must not move**
   (George, 2026-09-12). Bluetooth supplies no artwork, but artist/album/title
   are enough for the Phase 8 enrichment service to find cover art and lyrics,
   so "absent" is transient, not permanent. ARCHITECTURE.md already states the
   requirement this creates: "Text appears immediately; art and bio arrive
   later. Reserve artwork space so late arrival does not reflow."
   [ADR-0012](decisions/0012-enrichment-additive-only.md) means no
   "possibly wrong" treatment is needed — enrichment never overwrites
   renderer-supplied text and shows nothing below its confidence threshold.
4. Handoff state visible during takeover. **Sharpened 2026-09-12 by
   criterion 10's answer: the transition state is shown by DEFAULT and
   skipped only for a renderer pair measured under 1 second** (ADR-0010,
   "Handoff transition screen"). Two consequences this phase has to build
   for, neither of which the original one-line criterion implied:
   - **The renderer pair must be known at render time**, not just "a
     handoff is happening" — the decision to show or skip depends on which
     pair it is.
   - **The exempt list is data, not a constant.** A pair earns exemption by
     being measured and loses it if a later measurement moves it back above
     the threshold. Today only same-rate LMS↔Spotify is exempt; every
     Bluetooth pair and anything cross-rate shows the screen.
5. Same page served to a remote browser and renders correctly. **Clarified
   2026-09-15 by [ADR-0032](decisions/0032-one-page-two-surfaces.md):** still
   the same page, and still required to render correctly — but on a remote
   browser "correctly" means the **settings surface** laid out for phone
   width, not the panel interface shrunk. The panel renders everything;
   a remote browser renders only settings. Only the settings screen is
   responsive; every other screen stays at the fixed 1280x800 artboard.
   **Increment 1 built 2026-09-15** per
   [ADR-0035](decisions/0035-settings-api.md): the daemon's settings registry
   (every inventory row, none wired), `GET /settings`, `PUT`/`POST
   /settings/{key}`, `GET /surface`, `settings_revision` in `/state`, and
   `Settings.dc.html` ported as the responsive component. A remote browser gets
   only settings. Two design deviations: `idle_grace` merged into
   `idle_timeout` (ADR-0033), and the two volume-drawer rows added. **Passed George's phone
   check 2026-09-15.**
   **Increment 2 built 2026-09-15:** idle timeout, idle URL (editable from the
   phone; clearing returns to `core.toml`), and both volume-drawer settings
   wired, reaching the panel live. **Passed George's phone check 2026-09-15.
   Criterion 5 met.**
6. **WITHDRAWN 2026-09-15, together with criterion 7** (George: *"there is no
   need for this. As soon as I start playing from my phone, LMS activates so
   there is no risk of getting stuck"*). ADR-0027 measured that auto-power-on,
   so nothing is stranded. **Consequence, accepted knowingly:** until Phase 7's
   library browse, the panel alone cannot start LMS after a takeover — the
   phone is the only route. The regression this pair existed to close (the
   note under Phase 2) is now accepted until Phase 7 rather than Phase 4. What
   the panel shows when nothing holds the device is a design question, not
   an acceptance criterion. The backend half built in 4a — `POST
   /renderer/lms/activate` and LMS's `activate` control — stays; it is
   unused by the UI, not wrong. Numbering is kept so older references still
   resolve. *Original text follows.*

   **When no renderer holds the device, the screen offers the action that
   gets back to music.** Reframed 2026-09-12 by George, replacing the
   original wording ("...and the user can tell why").

   *What changed and why.* The original criterion, added the same day from
   [ADR-0027](decisions/0027-lms-power-as-arbitration-mechanism.md), leaned
   on ADR-0010's accountability rule: a user finding LMS deactivated after
   a Spotify session must be able to account for it. George's objection:
   the user does not actually need that explained, because the obvious
   next action already works — Phase 7's library browse, tap an album, and
   LMS's own auto-power-on starts it (documented and measured in ADR-0027's
   Open section: deactivated at 24.4s, a plain `play` came back at 2.3s;
   the lost position does not matter when starting something new).

   *Why the screen survives anyway, with a different job.* Library browse
   is Phase 7, three phases out. Until it lands, this state needs something
   on screen and criterion 7's activate control needs a home — and the idle
   screen is a poor host for it, being a user-configured external page we
   do not own (criterion 2). So this is a deliberately minimal screen whose
   purpose is to offer the one action, not to explain the state, **and it
   is expected to be retired when Phase 7's browse screen can take over
   that job.**
7. **WITHDRAWN 2026-09-15 — see criterion 6.** *Original text follows.*

   **The user can activate LMS from this UI.** New, 2026-09-12, George's
   decision that it belongs in Phase 4 rather than waiting for Phase 6's
   capability-driven transport controls. This is the one control this
   phase is not display-only about, and deliberately so:
   ADR-0027 leaves LMS deactivated after every takeover and never
   re-activates it silently, so **without this control the only route back
   to LMS is the LMS phone app** — unacceptable on an appliance with its
   own screen. Until it ships, that phone-app dependency is a known,
   accepted interim regression; see the note under Phase 2.
8. **Volume is displayed and adjustable from this UI.** New, 2026-09-12,
   George's decision. Not a transport control (criterion 3), and the only
   other thing this phase is not display-only about.

   **Amended 2026-09-15 by [ADR-0034](decisions/0034-panel-volume-travel-and-mute.md):**
   the slider travels −45…0 dB, the number shown is slider position (not
   the hardware percentage), and mute is added, restoring the prior level.
   *Original text follows.*

   **Displayed as a percentage of the hardware control** (George's
   decision) — the shared ALSA DAC, ADR-0018's 240 steps of 0.5 dB. That
   is the one level every renderer genuinely shares; LMS and Spotify each
   apply their own curve above it (Findings 009/010) and Bluetooth is
   deliberately unmanaged below ~96% (Finding 006), so **our percentage
   will not always match what a phone shows, Bluetooth especially.** Said
   here rather than discovered.

   Why it belongs in this phase and not Phase 6: the mechanism is already
   built and hardware-verified (`VolumeBridge`/`DummyMixerBridge`,
   per-renderer memory, hardened across Findings 006/008/009/010/011), the
   write path rides criterion 7's command channel
   ([ADR-0028](decisions/0028-ui-serving-and-command-channel.md)) with no
   new transport, and leaving it out would repeat exactly what criterion 7
   exists to fix — a panel that shows the track but leaves the phone as the
   only way to change anything.

   **Open, to settle when the control itself is built:** the *slider's*
   mapping. The hardware scale is dB-linear, so a raw-linear slider puts
   every usable level in the top quarter of its travel (raw 60 of 240 is
   −90 dB — Finding 011 measured that as inaudible). Displaying the raw
   percentage is George's decision and settled; how the control's travel
   maps onto it is not, and is the same class of problem Findings 009/010
   solved for LMS and Spotify.

**How Phase 4 is being built** (2026-09-12, agreed with George — one
increment at a time, each gated on his own hardware pass as usual):

| step | covers | note |
|---|---|---|
| **4a** | model extensions | no UI; transport state, handoff pair, command channel + LMS `power 1`, volume level, Bluetooth codec. Unit-testable and verifiable over the existing WebSocket. |
| **4b** | criteria 1, 5 | static serving (ADR-0028), `stage-gexis/04-ui`, labwc + Chromium kiosk, the Node build step ADR-0023 named as its cost |
| **4c** | criterion 3 | now playing. **Built 2026-09-15** from `design/now-playing.html`; all six design states rendered against a mock `/state` in headless Chromium (Brave) on the dev machine, installed on `gexis`. Checked on the panel by George. **Passed George's panel pass 2026-09-15.** |
| **4d** | criterion 2 | idle screen and its fallback. **Built 2026-09-15:** `GET /idle` probes `idle_url` (from `/etc/gexis/core.toml`) for reachability and framing headers; the UI embeds the page in a sandboxed iframe or shows the design's drifting clock. Timer per ADR-0033, hardcoded 5 minutes. Deployed on `gexis`; **passed George's panel pass 2026-09-15**. George's URL was given 2026-09-15 and is deliberately **not in this public repository** — it carries a per-display identifier. It sends no `X-Frame-Options`/CSP header and its HTML has no frame-busting (checked 2026-09-15); its scripts were not checked, so embedding is unproven until it renders on the panel. |
| **4e** | criterion 8 | volume. *Was criteria 6, 7, 8 until 2026-09-15; the back-to-music screen and activate control were withdrawn.* **Built 2026-09-15** per [ADR-0034](decisions/0034-panel-volume-travel-and-mute.md): the design's Controls drawer, slider over −45…0 dB shown as slider position, mute (`POST /volume/mute`) restoring the prior level. Exercised end to end against the real `StateServer` with a fake mixer in headless Chromium. **Passed George's panel pass 2026-09-15.** |
| **4f** | criterion 4 | transition state, with the exempt-pair list as published data rather than a constant in the UI. **Built 2026-09-15:** the design's "Handing off" overlay, shown from the published handoff's start until it ends (not the design canvas's fixed 2.7 s), held at least 1.4 s — one note cycle — so it never flashes; exempt pairs from `handoff_exempt_pairs` skip it. **Passed George's panel pass 2026-09-15.** |

**PHASE 4 CLOSED, 2026-09-16.** Criteria 1, 2, 3, 4, 5 and 8 met; 6 and 7
withdrawn (George, 2026-09-15). Every step was checked by George on the panel
or his phone as it landed, and the whole phase was then flashed from an image
built from `main` (`2026-09-15-gexis-player-v0.2.1-146-ge89d8bb-dirty.img`)
and checked again — not left on hand-installed builds.

**What is deferred, and therefore what this closure does NOT claim:**

| deferred | criterion | why |
|---|---|---|
| Settings cannot be reached from the panel | 5 | The design reaches settings from the library root, which is Phase 7. George declined a temporary entry (2026-09-15). The phone is the settings surface until then. |
| Almost every settings row is unwired | 5 | ADR-0035 wires a setting with the feature that reads it. Four are wired: idle timeout, idle URL, and the two volume-drawer rows. The rest render and refuse writes. |
| Text rows cannot be typed into on the panel | 5 | ADR-0029: no on-screen keyboard; the panel's route is a USB keyboard, and the design draws no field. On a phone they are a native input. |
| Number and text editors are not designed | 5 | `design/settings.md` describes them, `Settings.dc.html` does not draw them. The port improvises both in the design's language, pending Claude Design. |
| Fixed output mode is still unimplemented | 8 | ADR-0018, carried from Phase 2. The design hides the volume control entirely in that mode; nothing implements the mode itself. |
| Mute does not reach a renderer's own app | 8 | ADR-0034 records it: panel writes go through the bridge's echo suppression, deliberately. |
| Home is a placeholder | — | ADR-0033's no-renderer screen is the library root, Phase 7. Today it is a "Nothing playing" line marked unwired. |
| Sample rate and codec are displayed nowhere | 3 | George, 2026-09-15. The fields are still published; ADR-0019's Peppy-screen codec rule is to be amended in Phase 5. |

### Phase 5 — Visualisation service and Peppy screen

**Closed 2026-10-15** (George: *"Shouldn't all pre 14 phases be closed?"*): built 2026-09-16 and shipped in every release since; no close had been written down.

**Acceptance**

**Installed by `stage-gexis/05-peppy` since 2026-09-16:** both engines pinned
by commit and checksum, both skin corpora (`stock`, 15 skins; `gelo5`, 84),
pygame, `wlrctl`, a launcher and a unit wanted by `multi-user.target`. The
stage compares the fetched pack's config files against the ones `make skins`
validates, so the gate covers what ships. Verified inside
`2026-09-16-...-162-g64ee703`; **not yet flashed**.

1. Service reads both peppyalsa FIFOs and publishes on WebSocket, PeppyMeter
   HTTP, and FIFO passthrough. **Built 2026-09-16** — `meters.py`,
   `meter_service.py`, its own process (ADR-0011, frame formats from
   [Finding 024](findings/024-peppyalsa-fifo-frame-formats.md)). Verified on
   `gexis` with music playing: levels reached our WebSocket, and stock
   PeppyMeter rendered from our passthrough pipe rather than peppyalsa's.
   Unit `gexis-meter.service` (stage `03-core`) added 2026-09-16; until then
   the service had only been started by hand. **Not yet:** the HTTP push
   transport is untested (needs a PeppyMeter web server).
2. Skin renderer parses all 84 skins; unknown keys or `meter.type` values fail
   the build. **Built 2026-09-16** — `skins.py`, run by `make skins` before
   every image build and by the unit tests against the real corpus in
   `skins/`. Per Finding 007 §4 and ADR-0015 this is an additive build-time
   gate: the vendored PeppyMeter cannot fail on a bad key at parse time.
   Key sets are the corpus's own, per meter type.
3. `spectrum.name` resolves by name; `meter.visible = False` honoured.
   **Built 2026-09-16**, with the corpus: 13 links all resolve, reversing the
   spectrum list changes nothing, renaming the sections fails the build.
4. Entry from now playing shows no construction — measured, not asserted.
   **Measured 2026-09-16, [Finding 025](findings/025-peppy-entry-has-no-visible-construction.md):**
   10 rounds, the first observation after the raise always showed the finished
   screen, and its background region was byte-identical to the settled frame.
   Mechanism: `wlrctl toplevel minimize/focus` over labwc's
   `wlr-foreign-toplevel-management`. The unit, the Gelo5 images and the button
   followed (stage `05-peppy`, criterion 8).
5. Skin rotates per track, with the next track's skin composited ahead of
   time. **Built 2026-09-16**, in the driver: random without repeats until the
   corpus is exhausted, driven by track changes read from the metadata file
   the core already writes. The next skin's meter is built right after a
   switch, so a track change loads no images. Three simulated changes gave
   three skins and the spectrum kept animating across them
   ([Finding 027](findings/027-one-process-for-meters-and-spectrum.md)).
6. Renderer change exits to now playing; the unattended-playback timeout
   returns (ADR-0036 renamed it — it is not ADR-0033's idle timer).
   **Built 2026-09-16:** the daemon owns show/hide (`peppy.py`), driving labwc
   through `wlrctl`; the UI reports touches (`POST /touch`) because a touch
   lands in whichever window owns the screen. Show, hide and touch verified on
   the panel. **George checked the renderer-change path on the panel**
   (2026-09-16): a takeover takes the screen back to now playing.
7. Absent fields do not render their layer. **Built 2026-09-16:** neither
   vendored engine draws metadata, so the driver has its own layer
   (`gexis_peppy_render.py`) over the skins' geometry — title, artist, album,
   remaining time, artwork, and the renderer's badge from the UI's own icons.
   A field with nothing behind it is not drawn and its area stays the skin's
   background; sample rate never renders (ADR-0036). Artwork is drawn before
   text, because some skins place text over it (`dash-spectrum`). 17 tests on
   the device. **George checked metadata on the panel across all three
   renderers**, and found text behind the artwork on `dash-spectrum`, text
   running over artwork, and remaining time out of line. Fixed by following
   the layout rules the skins were designed for (Volumio's wrapper): text
   centred in its box beside the artwork, remaining time `MM:SS` in DSEG7,
   badges with the renderer's name. **George checked the fixes** (2026-09-16).
   Not reproduced: the spectrum once overlapping remaining time on
   `dash-spectrum`.
8. **Peppy screen entry button** on now playing, as the phase's last step.
   Moved here from Phase 6 criterion 4 (George, 2026-09-15): criterion 4
   above already measures entry from now playing, and the button is already
   rendered, marked `data-unwired="phase-5"`.
   **Built 2026-09-16:** the button raises the screen, and a touch on it
   hides it — the driver reports touches, since they land in the meter window
   and PeppyMeter's loop discards them. **Both checked on the panel by
   George.** The five-minute implicit entry **failed its first observation**
   (2026-09-16: eight minutes of Spotify playback, no touch, never raised).
   Cause: Spotify reports position only on events, so every natural track end
   read as a skip and restarted the five minutes. Fixed by advancing the last
   reported position while playing, as the UI's progress bar does; paused time
   no longer counts either. **Unit-tested; not yet observed on hardware.**
   **Entry is also implicit after five minutes of unattended playback**
   ([ADR-0036](decisions/0036-peppy-entry-and-no-rate-or-codec.md), George
   2026-09-16): touch, a forced track change and a renderer change restart the
   five minutes; a volume change does not.
9. **No sample rate and no codec render anywhere, this screen included**
   (George). A skin carrying that field simply does not draw it, which is
   criterion 7's existing rule rather than an exception. ADR-0019's
   "Bluetooth shows the codec" is withdrawn.

### Phase 6 — Now playing, full

**Status 2026-09-17: built, imaged and closed.** Everything is on branch
`phase-6-plan`. The image (`v0.2.1-202-gf3674f3`) was built on R2D2 on the
second attempt (the first failed at `export-image`, see HANDOFF), verified with
`image/verify-image.sh`, flashed, and George called his checks of it done and
asked for the PR. Individual results of those checks, including shuffle and
repeat on Spotify and Bluetooth and the speakers-on items below, were not
reported item by item, so they are not recorded as observed.

**Acceptance**

1. Transport controls rendered from adapter capability declarations.
   **Built** ([ADR-0037](decisions/0037-transport-commands.md)):
   `POST /transport/{command}` to the active renderer; the panel renders each
   button from the renderer's `controls`. **George checked on the panel:**
   play/pause, next and previous on all three renderers, and LMS shuffle and
   repeat both ways. **Not yet checked:** shuffle and repeat on Spotify and
   Bluetooth, added 2026-09-17 at George's request over the design's LMS-only
   rule.
2. Controls that would not work are hidden or non-editable per the cross-cutting
   rule, never dead. **Sharpened by George, 2026-09-16:** a control the
   renderer has is **visible at all times**; when it cannot work *right now*
   (next at the end of a queue or playlist) it is **disabled, not hidden**.
   Measured case: Next and Previous on an LMS radio station; an LMS playlist
   wraps, so it has no end (Finding 028).
   Hiding is only for a control the renderer does not have at all.
   **Built:** `/state` publishes `controls.available`. On LMS, a one-item
   playlist disables Next, Previous and Shuffle, and a live stream disables
   Repeat. On Bluetooth, Shuffle and Repeat are disabled while the phone's
   app exposes no such property. **George checked the LMS radio case.**
3. ~~Artist and track info panels.~~ **Moved to Phase 8 criterion 6** (George,
   2026-09-16): their content (biography, tags, similar artists, label,
   release notes) comes from enrichment, which no renderer supplies. The
   design already places the Artist, Release and Lyrics tabs in Phase 8.
4. ~~Peppy screen entry button.~~ **Moved to Phase 5 criterion 8** (George,
   2026-09-15).

**Plan, agreed with George 2026-09-16** — one increment at a time, each
checked on the panel before the next:

0. **ADR-0037:** one command route, to the active renderer only; capability
   in two layers, what a renderer can ever do (static, as today) and what it
   can do now (live); controls show the renderer's reported state, never an
   optimistic one.
1. **Hardware finding, no product code:** every command on every renderer.
   **Done 2026-09-16, [Finding 028](findings/028-transport-commands-on-three-renderers.md):**
   everything works on all three; LMS previous is `button jump_rew`; Next and
   Previous are disabled only for an LMS one-item playlist (radio). Speakers
   were off — audible checks at PR validation.
   LMS play/pause/next/previous/shuffle/repeat and whether each change is
   reported back, previous mid-track, radio streams. Spotify through
   go-librespot, including **Finding 014's risk** that its resume bypasses
   the Connect handshake. Bluetooth AVRCP on George's phone.
2. **Play/pause** end to end, all three renderers. **Done; George checked.**
   The position defect below is fixed (go-librespot's `/status` is read on
   every transport event; measured correct across pauses). **George's
   amendment:** the icon flips on press and reverts after 8 s without
   confirmation, because Bluetooth reported pauses 4.5 s late — later traced
   to the Plexamp app (Finding 028 addenda). **Includes a defect found
   in step 1** (2026-09-16, recorded at George's request): for Spotify the
   core's `metadata.position` stays at the value from the start of the track
   through pause and resume — go-librespot's `/status` had 35 s, 41 s and
   49 s while the core published 0.0 — because the adapter takes a position
   only from `metadata` and `seek` events. The UI's progress bar re-anchors
   when play/pause changes, so a pause very likely sends it back to 0:00.
   Unconfirmed on the panel; play/pause is not done until the bar is right
   after a pause.
3. **Previous and next.** **Done; George checked all three** (Bluetooth
   re-measured with the Spotify and Plexamp apps).
4. **Disabled when inoperable** — each "cannot work now" case from step 1
   becomes a rule and a test. **Done; George checked on LMS radio.**
5. **LMS shuffle and repeat** (three states), read back from the server.
   **Done; George checked both ways.** Extended 2026-09-17 to Spotify and
   Bluetooth (not yet checked). The repeat lag George saw in the Lyrion app is
   the app's; Squeezer is prompt (Finding 028, addendum 3).
6. Clear the `phase-6` unwired markers; DEVELOPMENT, HANDOFF, PR, image.
   **Markers cleared; docs updated; image built and verified 2026-09-17 on the
   second attempt (the first failed at the loop device, see HANDOFF); flashed;
   George called the image checks done; PR opened.**

**Deferred to George's check of the image, with the speakers on:** radio
resuming after a pause (resume or jump to live?), the dropout when LMS
restarts a stream, the one-off LMS resume-position jump, and whether the
Plexamp app's audio stops at the tap.

### Phase 7 — Library browse

**Closed 2026-09-18** (`docs/HANDOFF-ARCHIVE.md`, *Phase 7, step by step*).

**Status 2026-09-18: every step done; ADR-0038 accepted. What is left of the
phase is the image build and the PR.**
Branch `phase-7-plan`. Criteria 1 and 6 amended, 10 and 11 added, by
[ADR-0038](decisions/0038-library-and-radio-on-the-panel.md) (George's
decisions, 2026-09-17).

**Rewritten 2026-09-14 by [ADR-0030](decisions/0030-library-typed-radio-slimbrowse.md).**
The previous criteria were sized for "Full SlimBrowse: My Music, Radio, plugin
menus" and are recorded below. Phase 7 is now materially smaller: the library
is our own screens over typed queries, and the generic browser handles one
subtree of nine items.

**Acceptance**

1. **Library screens over typed queries**, not SlimBrowse. **Amended
   2026-09-17 (George): only what is designed** — the library root with the
   New Music strip, three-pane Browse, the artist grid, the artist page
   (discography only until Phase 8; initials, not photos), the album page, and
   Playlists (LMS library playlists only, not a plugin's). "Artists" is Album
   Artists; filing and discography grouping are LMS's own. Row actions: play
   now, add to queue, add to any library playlist; **creating playlists is
   not supported** (George, 2026-09-17). ADR-0030's other lists (All Artists,
   Composers, Genres, Years, Compilations, Songs, Music Folder) are out of
   scope. Counts and commands are in ADR-0030; screens in ADR-0038.
2. **Playback from a typed id works** — `playlistcontrol cmd:load
   album_id:<id>` and its track/artist equivalents. **Verify first:** ADR-0030
   records this as the load-bearing assumption of the typed half and it has
   *not* been executed against a real player.
3. **Pagination on lists of thousands.** Evidence updated 2026-09-17
   (Finding 029): Songs is out of scope and all 916 album artists arrive in
   one 98 KB request in 23 ms; the long lists that remain are albums (thousands),
   Radio Now Playing (950) and Local Radio stations (194).
4. **Artwork** via `artwork_track_id` → `/music/<id>/cover`.
5. **Radio browses via SlimBrowse rooted at `["radios","menu:radio"]`**, never
   at `home`. `base.actions` / `itemsParams` dispatch, `nextWindow` precedence
   and in-place refresh are still required — but only for this subtree.
6. **Podcasts excluded by its command `["podcast","items"]`** (amended
   2026-09-17: the reply carries no `opmlpodcast` id, ADR-0038 §8); Radio
   Now Playing stays (George); Radio Paradise and the rest of
   `My Apps` are unreachable by construction, not filtered.
7. **Text-input items dropped wherever they appear** — mechanically, from an
   `input` block or `__TAGGEDINPUT__` / `__INPUT__` in the action params. One
   case today (Search TuneIn); the rule stays general because the subtree is
   plugin-driven.
8. **Library and Radio are separate areas sharing one visual language** —
   server-supplied radio items render into our own components, per the
   provided designs.
9. **A radio stream's title comes from the stream's own metadata.** Found
   2026-09-16 during Phase 6's hardware round, on a TuneIn station: LMS sends
   `current_title` as a single space and the real names in `remoteMeta`
   (`title` "#1 Hit Radio", `artist` "KissFM  Live!"). The core publishes the
   blank, so the panel shows no title. George: fix in Phase 7.
   **Second shape, 2026-09-17 (Finding 029):** a station can put its own name
   in `current_title` while `remoteMeta` carries the song; and the published
   artwork is LMS's grey placeholder, while `remoteMeta.artwork_url` has the
   song's art (George saw the placeholder on the panel).
   **Decided 2026-09-17 (George), ADR-0038 §8a:** the song is the title, its
   artist the artist, the station the album line; artwork is the song's
   `artwork_url`, otherwise "artwork pending", not LMS's placeholder.
10. **Queue rail on now playing** (LMS only), with the design's empty state
    offering a playlist chooser. Added 2026-09-17 (George).
11. **Home and the mini strip:** Home is the library root, reached from
    `active: null` (ADR-0033) and from now playing's Home button; the mini
    strip on every other screen, with play/pause through ADR-0037's route.
    Added 2026-09-17 with the plan.

**Plan, agreed with George 2026-09-17** — one increment at a time, each
checked on the panel before the next:

0. **ADR-0038:** designed screens only; row actions; initials and a
   discography-only artist page; queue rail; routes, paging, RAM cache,
   radio handles; artwork direct as `cover_WxH_o.jpg`; Podcasts by command.
   ADR-0022 inventory rows appended. **Written; awaiting George's read.**
1. **Hardware finding (029), no product code.** **Done 2026-09-17,
   [Finding 029](findings/029-library-and-radio-against-lms.md).** Read-only: page costs,
   `textkey` folding, release types, track durations, the radio tree four
   levels down, `remoteMeta`, which artist list the design's "Artists" is,
   rescan over CometD. **With George present** (plays music): `load` by
   album, artist, track and playlist; add to queue; add to playlist; the
   queue read back; `load` on a powered-off LMS while Spotify plays.
1a. **Resume only unchanged content** (added 2026-09-17, George agreed):
    a takeover restores the recorded position and play state only if LMS
    still holds the same content. Finding 029 defect A: a fresh load after a
    Spotify session was seeked to the radio's old 192.6 s. Live on the
    current image for any LMS app, so fixed before any Phase 7 code. First
    measure whether `playlist_timestamp` changes only on a load (not on
    pause, track change or add); otherwise compare track and queue length.
    Checked by repeating Finding 029's test 5, and the same-content resume
    from Finding 018.
    **Done 2026-09-17; George checked both on `gexis` (hand-installed).**
    Rule A (George): restore only if `playlist_timestamp` is unchanged; an
    edit while away loses the position. ADR-0027 amended; Finding 029
    addendum.
2. **Radio title and artwork from `remoteMeta`** (criterion 9). **Done 2026-09-17;
   George checked on `gexis` (hand-installed):** TuneIn "Paradiso Berlin" showed
   title "CRAZY", artist "SEAL", album line "Paradiso Berlin", and the song's
   cover (a 427 KB PNG proxied from Last.fm). A station with no song was not
   tried on hardware; tests only.
3. **Library reads in the core**, tested against replies recorded in step 1.
   **Done 2026-09-17.** Tested against **made-up** LMS replies in Finding
   029's shapes (George: no library data in the public repo).
   `core/src/gexis_core/library.py`; `GET /library/counts`, `/new`,
   `/artists`, `/artists/{id}/albums`, `/albums/{id}`, `/playlists`,
   `/playlists/{id}`. Checked by Claude on `gexis` (hand-installed): every
   route 35–90 ms against George's LMS; no panel to check until step 4.
4. **Home as the library root**, the New Music strip, the mini strip, Back
   and Home navigation, now playing's Home button. **Done 2026-09-17;
   George checked on the panel.** `Library.svelte`, `MiniStrip.svelte`,
   `WaitingServices.svelte`, `SourceMark.svelte`, and the shared
   `playhead`/`playToggle` modules now playing uses too. The header's Back
   and Home are built but only reachable from step 5 on. **Defect found and
   fixed during the check:** closed as an opacity-0 layer, the library kept
   covering now playing in black on the panel (not reproducible in headless
   Chromium on the device, with or without GPU flags); the library and
   Settings are now mounted only while open, as the idle screen already was.
   George's three findings from the check are steps 4a-4c.
4a. **LMS's pause fade must not move the DAC** (George's finding from the
    step 4 check). **Done 2026-09-17**, awaiting George's listen: a dummy
    control's change is decided once it has settled for 0.8 s and applied
    only while its renderer is playing. ADR-0018 amended;
    [Finding 031](findings/031-lms-pause-fade-and-push-latency.md) has the
    measurements and the two attempts that failed first.
4b. **Press feedback shrinks instead of flashing** on the mini strip,
    Settings' Back and now playing's Home (George, 2026-09-17), as the
    transport buttons already do. **Done 2026-09-17**, awaiting George's
    check: those controls keep their resting fill and scale to 0.95; the
    strip scales to 0.995 from its bottom edge.
4c. **Panel smoothness**, in George's order. **First two done 2026-09-17**,
    awaiting George's check: New Music covers are requested at 200 px for
    their 176 px cards (and now playing's at 500 px, where the unsized
    original could be 358 KB), and the strip's fade mask now changes only
    when an edge gains or loses its fade, not on every scroll frame. **The
    third is not done:** one shared blurred background behind every screen
    would mean only one screen is mounted at a time, which changes how they
    cross-fade, so it waits until George says the first two are not enough.
    **Neither helped visibly (George, 2026-09-17).** What did: **one backdrop
    for the whole panel** (`PanelBackground.svelte`), with each screen drawing
    only its own veil - *"clear improvement"*. **Deviation:** exactly one
    screen is mounted at a time and the incoming one fades in over 120 ms,
    where the design layers the library over now playing; transparent screens
    cannot overlap without showing both. **A screen change is no longer animated at all**
    (George, 2026-09-17): over a shared backdrop the screens are transparent,
    so every version of a fade - two-way, then incoming-only - showed the
    bare backdrop between them as a blink. The design's 260 ms slide-and-fade
    is not used; the backdrop stays put, so the swap is the whole effect.
    **Nothing runs per scroll frame:** the edge fades come from two
    sentinels watched by an `IntersectionObserver`, not a scroll handler
    reading `scrollLeft`/`scrollWidth` (which lays the strip out again every
    frame); the mask sits on a wrapper that does not scroll; the scroller
    carries `contain: content`. **The same three apply to every long list in
    steps 6 and 7.** George: *"95% there"*.
    [Finding 032](findings/032-panel-frame-times-during-a-scroll.md) measured
    the rest on the panel and could **not** attribute it: 5-9 % of scrolling
    frames drop, but the run-to-run spread is wider than any difference
    between the mask, the covers, the backdrop or containment, and the
    harness's synthetic touches may cause the stutter themselves. Revisit
    with the long lists. **The root's data and its covers load when the panel
    starts, not when Home opens** (George, 2026-09-17: the tiles arrived visibly after the
    cards): `lib/library.js` reads the counts and New Music, waits for the
    covers to decode, and publishes both together; opening Home reads what
    is already there and refreshes quietly behind it. The CPU governor was set to `performance` in the same
    round and **reverted** once the backdrop fixed it
    ([ADR-0039](decisions/0039-cpu-governor-performance.md)).
5. **Album page and Play all. Done 2026-09-18; George checked on the
   panel.** `POST /library/action` (ADR-0038 §5) and the album page ported
   from the design: 264 px cover, title, artist and year, the track list
   with durations, and Play album. Track row actions stay for step 7.
   **A defect found during the check:** the core served `index.html` with no
   cache directive, so the kiosk restarted onto the *previous* bundle and
   404'd its assets - a deployed change simply was not there, and the tiles
   looked dead because in that build they were. It is now `no-store`.
   **Open, deferred by George: one investigation into lists**, once steps 6
   and 7 have put real ones on the panel. What it has to cover, from his
   checks: scrolling the New Music strip (Finding 032 says what is and is
   not established), and the artist grid being slow to load, slow to open
   and slow to scroll - 917 artists arrive as one 98 KB read and become 917
   cards in one pass. Candidates to measure then: rendering only the rows on
   screen, lighter cards, and letting the core hand over letter buckets
   rather than one list. **Widened by George after step 10 (2026-09-18):**
   with the queue rail built, everything on the panel is "quite slow", so
   this is not only about long lists. One candidate is already named rather
   than guessed: the rail asks LMS for 500 px covers and draws them at 42 px
   (`ARTWORK_SIZE` serves both now playing's well and every queue row),
   where the library reads already request artwork at the size drawn.
6. **Artist grid with the jump rail, then the artist page. Done 2026-09-18;
   George checked the navigation on the panel.** Rail letters folded, the
   discography newest first (both his calls, ADR-0038 §1a); initials instead
   of photos and no Phase 8 blocks (§2). **`content-visibility: auto` on the
   letter groups was tried and removed:** with off-screen groups only
   estimated, the rail landed inside the previous letter and correcting over
   later frames did not converge. **George, 2026-09-18: loading the artists,
   opening the grid and scrolling it are all slow** - added to the deferred
   lists investigation below rather than fixed piecemeal.
7. **Three-pane Browse** with row actions. **Done 2026-09-18; George
   checked the navigation on the panel.** Artist, that artist's albums
   (newest first, year beside the title at his request) and the album's
   tracks, with play now / add to queue / add to any library playlist
   revealed on the active row, and the design's sheet at its pick step for
   the playlist. **Three things came out of his check:** Play now turns
   LMS's shuffle off first (§3 - with shuffle on, a load starts at a random
   track), each pane returns to the top when its contents change, and the
   core keeps one HTTP connection rather than opening one per track when
   adding to a playlist (87 tracks, 8 s; LMS has no bulk form).
8. **Playlists. Done 2026-09-18.** The library's playlists with their track
   counts, each with the row actions; a playlist opens to Play all, its
   total, and its tracks. **Shuffle all is not drawn** - the design has it
   beside Play all, it is not built, and ADR-0020's rule is not to render a
   control that does nothing. **George asked for it (2026-09-18) and it
   landed with step 10:** the same load with LMS's shuffle turned on instead
   of off, beside Play all here and on the artist page.
9. **Radio. Done 2026-09-18.** `radio.py` walks the subtree and issues a
   handle per item; the panel browses and plays by handle only (ADR-0038
   §5, §8). Checked against the live tree: the root is the nine items
   ADR-0030 predicted, with Podcasts and Search TuneIn dropped; a folder
   opens and a station plays, and **browsing the tree played nothing** -
   the defect Finding 029 caused. 13 tests, against replies shaped like the
   ones that finding recorded.
10. **Queue rail. Done 2026-09-18; George checked it on the panel.** LMS
    only. The core publishes the queue on `/state`, re-reading it from LMS
    only when `playlist_timestamp` or the current index moves (Finding 029,
    step 1a); the rail draws the design's header with **Clear**, the source
    row that both names the playlist a queue came from and is the way to
    pick another, rows that jump and remove by position, and the count badge
    on the queue button. **Two defects came out of the check, both of a kind
    worth naming:** the queue was read only by the *seed* status query, so it
    could never grow - two albums added, LMS holding 27 tracks, the panel
    still showing 1 - and all three tests over it passed because each called
    the reader itself and none drove the push loop
    (`docs/LESSONS.md`); and the Peppy screen **could not be dismissed by
    touch** after a daemon restart, because whether it is up is held in
    memory and `on_touch` only hides what it believes is visible, which
    strands the panel behind the meter. Each fix has a test that fails
    without it. **George, 2026-09-18: with the rail built, everything on the
    panel is "quite slow"** - added to the lists investigation below, which
    is therefore no longer only about long lists.
11. Clear the `phase-7` markers; DEVELOPMENT, HANDOFF, image (also R2D2's
    loop-device test, HANDOFF), PR.

*Superseded criteria, kept for history:* (1) Full SlimBrowse: My Music, Radio,
plugin menus. (2) `base.actions` / `itemsParams` dispatch implemented.
(3) `nextWindow` precedence and in-place refresh correct. (4) Pagination on
lists of thousands. (5) Actions map to controls through the lookup table;
unknown actions in a context menu. (6) Text-input items shown but not editable
on the panel; editable remotely — itself already amended 2026-09-13 by
[ADR-0029](decisions/0029-text-entry-on-every-surface.md), and now moot: no
text input is rendered at all.

### Phase 7a — Panel responsiveness

**Added 2026-09-18 (George), and closed the same day.** Inserted between 7
and 8 rather than folded into Phase 9's polish slot, because Phase 8 puts
more on the panel and attribution is already the hard part: Finding 032
could not separate the causes it had. Nothing renumbers.

**Closed with criterion 4 unmet, deliberately.** Steps 1-3 are done: the
artwork ladder landed and George checked it, and the panel now has an
instrument and a baseline ([Finding 034](findings/034-what-the-panel-presents.md)).
Making the panel *reach* the target is Phase 9 criterion 0 - this phase
existed to make that work judgeable, not to do it.

**What prompted it.** George, after the queue rail landed: *"Everything quite
slow though."* Before that, from his own checks: the New Music strip scrolls
unevenly, and the artist grid is slow to load, slow to open and slow to
scroll.

**What this phase is not.** It is not the structural work - virtualising long
lists, lighter cards, letter buckets from the core. That stays in Phase 9,
where a realistic load and this phase's baseline both exist. A real possible
outcome here is that the panel is fast enough after criterion 1 and the
structural work is never needed.

**Acceptance**

1. **Nothing asks for more than it draws.** The queue rail requests 500 px
   covers for 42 px rows: `ARTWORK_SIZE` in `adapters/lms.py` serves both now
   playing's 500 px well and every queue row. Split it, and sweep every other
   artwork request and card for the same mismatch. This applies a standard
   already recorded (ADR-0022's artwork row, ADR-0038 §7, Finding 029 §5); it
   is not a new decision. **Done 2026-09-18; George checked on the panel:**
   the ladder is 500 / 300 / 200 / 100, and three of the five places drew
   smaller than they asked. Measured on one album on his server: 33.2 KB at
   500 px, 23.8 at 300, 12.2 at 200, 3.8 at 100 - so a full queue rail
   fetched about 3.3 MB of covers to draw them at 42 px, and now fetches
   about 380 KB. He confirmed nothing looks soft and *"for sure the rail got
   faster"*.
2. **One instrument that survives its own scrutiny.** Finding 032 names the
   three faults it must not repeat: `requestAnimationFrame` measured the main
   thread while the strip scrolled off it; the trace reports no frames at all
   without the `cc` category, and the verdict is in
   `args.frame_reporter.state`; and touches synthesised over the DevTools
   protocol bypass the browser's gesture pipeline, so the harness may produce
   the stutter it measures. **Real input** - events written to `/dev/uinput`
   on the device, through the kernel, libinput and the compositor - is what
   answers the third.
3. **Done 2026-09-18** - steps 2 and 3, in
   [Finding 034](findings/034-what-the-panel-presents.md). The instrument is
   `tools/panel-touch.py` (a finger through `/dev/uinput`) and
   `tools/panel-frames.py`; the kiosk gained an off-by-default
   `GEXIS_KIOSK_DEBUG_PORT` instead of a hand-edited launcher. **Baseline,
   20 runs, LMS playing:** New Music 47.1 fps / 2.5 % dropped, artist grid
   23.1 / 50.7, queue rail 13.9 / 75.2 - the same order George put them in
   by feel. **The unexpected result: with music playing and nobody touching
   the panel, 71 % of wanted frames are dropped**, where a paused panel is
   barely asked for a frame at all. PeppyMeter, the obvious suspect at 13 %
   CPU while minimised, was eliminated by stopping it (68.45 % against
   71.25 %). Everything fails criterion 4, which is the point of having it.

   **A baseline as a distribution, not a number.** 20 runs per configuration
   over a fixed interaction set: open Home, scroll New Music, open the artist
   grid, scroll it, open the queue rail **and scroll it** (George,
   2026-09-18: after step 1 the rail opens visibly faster and *"scrolling it
   is still choppy"*). Single-run comparisons have misled
   this project twice (Findings 003/004, then 032's first pass). Recorded as a
   finding.
4. **Target: two numbers and a person** (George, 2026-09-18; he set 2 % and
   then declined a single number once the measurement showed why one is not
   enough).

   - **Under 2 % of frames dropped** on every interaction in the set, and
   - **no interaction below 55 fps** while the gesture is happening, and
   - **George's own go-ahead from seeing it work.**

   All three. **Why not the percentage alone:** its denominator is the
   frames the compositor wanted, which moves with whatever else is
   animating - now playing's progress bar alone changes it - so the same
   panel scores differently depending on the screen it is on. Frames put on
   the screen per second of gesture is the number that means what it says,
   with 60 the ceiling this panel can reach. **Why not the rate alone:** a
   rate can be met while frames are still being thrown away around the
   interaction. **Why a person as well:** neither number knows what the
   panel feels like in the hand.

### Phase 8 — Enrichment and lyrics

**Closed 2026-09-18**: enrichment and lyrics done (`docs/HANDOFF-ARCHIVE.md`).

Purely additive. Cannot break playback.

**Status 2026-09-18: every step done and checked by George on the panel.
[ADR-0040](decisions/0040-enrichment-providers.md) accepted and twice
amended by what the work measured. Branch `phase-8-plan`.**

**What the phase settled that its plan did not predict:**

- **"Could not ask" is not "there is nothing there."** MusicBrainz's search
  answered 503 for 4 of 9 tries, LRCLIB has a busy-503 of its own, and LMS's
  plugin holds a socket for 75 s before dropping it. Every one of those
  looked like an empty answer, and caching one would have denied a track its
  enrichment permanently. The distinction is now made in five places and is
  the single most load-bearing idea in the phase.
- **Providers are asked at once, and the answer says when it is partial.**
  Asked in order, the lyrics waited behind three providers that each begin
  with the same MusicBrainz search; a busy MusicBrainz meant no words at
  all. `for_track` now answers after `WAIT_S` with what has arrived and
  reports what is still running, and the panel asks again on that rather
  than guessing which fields to wait for.
- **Two keys after all**, both per-user settings George chose: a ListenBrainz
  token (its popularity endpoint began demanding one mid-phase) and a
  fanart.tv key for artist pictures. Nothing else needs one.
- **Fanart adds quality, not coverage.** Measured on 14 random artists: 9
  had a picture from both, 5 from LMS only, **0 from fanart only**. So
  fanart goes first where it has one and LMS stays behind it; replacing LMS
  would lose about a third of the pictures. The providers
are settled: **LMS's Music & Artist Information plugin first where it
answers** - it has artist photos *and* biographies on George's server
([Finding 035](findings/035-lms-artist-information-plugin.md)) - with a
key-free set behind it (MusicBrainz, Cover Art Archive, Wikipedia via
Wikidata, ListenBrainz, LRCLIB) for everything else and for Spotify and
Bluetooth, which have no LMS ids. The plugin is a bonus when present, never
a requirement. Synced lyrics ship, with LRCLIB's missing licence stated
rather than buried. Attribution is a quiet line beside the text it credits.
fanart.tv is not used; a missing photo keeps Phase 7's initials.

**Criterion 1 is amended by ADR-0040 §5:** one token bucket *per provider*,
not one shared - it was written when the phase assumed a single provider.

**Read first: [Finding 030](findings/030-free-enrichment-providers.md)**
(2026-09-17) — free providers, field by field, with their terms. MusicBrainz
is not enough on its own: biographies, similar artists, artist photos and
lyrics each need another source. A key-free combination (MusicBrainz + Cover
Art Archive, Wikipedia, ListenBrainz, LRCLIB) covers everything but artist
photos; recommended as a starting point, **not decided**. The provider choice
needs an ADR before implementation. API keys, where needed, are a per-user
setting (George, 2026-09-17; ADR-0022). Criterion 1 assumes one provider;
with several it becomes one limiter per provider.

**Acceptance**

1. Single shared token bucket; MusicBrainz never exceeds one request per second.
2. Real User-Agent. Persistent cache including negative results.
3. Never overwrites renderer-supplied text.
4. Confidence threshold; below it, nothing shown.
5. Now playing renders before enrichment returns, every time.
6. **Artist and track info panels** — the Artist, Release and Lyrics tabs on
   now playing. Moved from Phase 6 criterion 3 (George, 2026-09-16).
7. **Radio artwork from enrichment** (George, 2026-09-17): an LMS station that
   sends no artwork gets it looked up from artist and song title. No album or
   duration is available, so the confidence rule is tested for this case
   specifically; stream text is not always a song ("KissFM Live!" as artist,
   Phase 6). ADR-0038 §8a.

**Plan, 2026-09-18** — one increment at a time, each checked on the panel
before the next, as Phase 7 ran.

1. **Measure the key-free providers against real tracks, no product code.**
   Read-only, from `gexis`, using albums and artists from George's own
   library and one radio station. **Done 2026-09-18,
   [Finding 036](findings/036-key-free-providers-against-real-tracks.md):**
   all four answer. MusicBrainz scores the right release group and recording
   at 100 - but its *search* answered 503 "currently busy" for 4 of 9 tries,
   retries included, where lookups by MBID answered 4 of 4, **so a 503 must
   never be cached as "nothing found"**. Cover Art Archive works and is slow
   (0.9-1.9 s). Wikidata → Wikipedia reaches the right article (297 ms +
   116 ms). ListenBrainz's metadata lookup needs a token (401), while its
   Labs similar-artists works without one - with an `algorithm` enum that has
   already changed under it. LRCLIB matched 3 of 4 real tracks with synced
   lyrics in 55-350 ms, and its no-duration fallback returned 16-20 hits of
   which 0-19 were synced, so the confidence rule is needed, not a
   formality.
2. **The enrichment service, tested against recorded replies.** One limiter
   per provider (ADR-0040 §5), a persistent cache including negative
   results, the confidence threshold, and the rule that renderer-supplied
   text is never overwritten. No screen yet. Cache keyed on
   (artist, album, title, duration), never on LMS ids.
3. **LMS's plugin path, and artist photos on the panel.** `musicartistinfo`
   detected at runtime; photos replace Phase 7's initials on the artist grid
   and artist page where they exist, initials where they do not. This is the
   step that proves ADR-0040 §1's "LMS first" without any external provider
   being involved.
4. **The Artist tab** on now playing: biography, with the attribution line
   (§4) designed here since the designs carry none, and similar artists.
5. **The Release tab**: label, release type, track count, album notes where
   there are any.
6. **Lyrics**: the Lyrics tab, plain and synced, with LRCLIB matched on
   duration and the search fallback for Bluetooth, which often has none.
7. **Radio artwork from enrichment** (criterion 7): a station that sends no
   artwork gets it looked up from artist and title, with the confidence rule
   tested for the case that has no album and no duration.
8. Clear the `phase-8` markers; DEVELOPMENT, HANDOFF, image, PR.
   **Done 2026-09-18.** No markers remained: every tab the design draws is
   wired.

**Parked by George (2026-09-18), for Phase 9 or later: a background sweep
for missing album art.** 155 of the library's thousands of albums have no
`artwork_track_id` - live bootlegs, Japan mini-LPs, deluxe editions - and
Cover Art Archive could fill them. It wants a Settings action, a job that
survives a restart, and pacing so it does not starve foreground lookups of
the one MusicBrainz request a second. **The same sweep for artist pictures
was considered and rejected on measurement:** it would spend 30-45 minutes
of that allowance to improve pictures that already exist and find no new
ones.

### Phase 9 — Settings wiring and UI polish — **COMPLETE, 2026-09-25**

**All five acceptance criteria are closed** (0–4 below), each on George's own
word and each recorded where it was written. Criterion 0 carries a revisit:
**before Phase 13 is implemented**, because a floor waived on the judgement of
the person who knows what the device is doing should not survive the phase
where the panel stops being his.

**Added 2026-09-16 (George):** dedicated time after Phase 8 for wiring settings
and for general UI checks and small improvements. **Phases renumbered the same
day:** the plugin contract moved from 9 to 10, first boot from 10 to 13, and
Plexamp (11) and a twelfth phase were added between them. References in the
ADRs were updated.

**Acceptance**

0. ~~**The panel meets Phase 7a's target**~~ — **closed 2026-09-25 with the
   screen opens below the floor**, on George's judgement from using the
   panel ([ADR-0076](decisions/0076-criterion-0-closes-with-the-opens-below-the-floor.md),
   [Finding 067](findings/067-what-the-panel-presents-at-the-end-of-criterion-0.md)).
   The scrolls reach **56.9-59.5 frames a second at 0.00 % dropped**; the
   opens are **30-53 and 2.5-5.6 %**, against a floor of 55 and 2 %.
   **Revisited 2026-09-29: the waiver stands** ([Finding 101](findings/101-the-panel-before-phase-13-closes.md);
   George: *"Everything seems really snappy"*, then *"We go with A"*). Settings
   open is the one to watch. The original note: **Revisit before Phase 13 is implemented** *(missed when Phase 13 was
   started; George, 2026-09-28: done before Phase 13's PR, #37, merges)* - the setup phase is where
   the panel stops being George's and starts being a stranger's, and a floor
   waived on the judgement of the person who knows what the device is doing
   should not survive that unexamined. The measured lever is the home
   screen's teardown: ~190 ms of a ~280 ms transition.

   The original criterion, for the record:

0. **The panel meets Phase 7a's target**, which is where the panel-speed work
   lives now that 7a has measured rather than guessed. Added 2026-09-18 when
   Phase 7a closed.

   - **Under 2 % of frames dropped, no interaction below 55 fps, and
     George's own go-ahead** (Phase 7a criterion 4).
   - **The baseline to beat**, from
     [Finding 034](findings/034-what-the-panel-presents.md), 20 runs each
     with music playing: New Music strip 47.1 fps / 2.5 % dropped, artist
     grid 23.1 / 50.7, queue rail 13.9 / 75.2. **Its idle control is void
     and the screens have since been rebuilt - see the last bullet.**
   - ~~**Start with the question 7a could not answer: why is a playing panel
     never idle?**~~ **Answered 2026-09-18, and the question had a false
     premise.** Finding 034's idle control was measuring a **queue rail
     left open by the run before it**, and that rail's blurred scrim costs
     71 % of the frames on its own. **An idle panel is idle.** There is no
     continuous cost underneath every screen, and the candidates listed
     here — now playing's per-frame work, the artwork backdrop, the
     compositor — were never the explanation.

     **What the chase produced is worth more than the question was:**
     [ADR-0041](decisions/0041-scrims-dim-but-do-not-blur.md), scrims dim
     but do not blur, on
     [Finding 037](findings/037-why-a-blurred-scrim-costs-the-panel.md).
     `backdrop-filter` costs **24.5 ms a frame** in draw-and-submit against
     a 16.7 ms budget with the CPU idle: the compositor draws the backdrop
     into its own texture and reads it back every frame, which is a
     tile-based GPU's worst case. Not the radius, not the area, and Vulkan
     is worse. **The rule for the design: depth is affordable, live
     readback is not** — a static blurred image costs almost nothing, so
     the artwork bleed behind every screen stays as it is.

     George checked it on the panel and kept it the same day. **Carried
     through everywhere since:** no `backdrop-filter` remains in the UI —
     the queue rail, the volume drawer, the source-switcher sheet and
     Settings each carry the rule by name (verified 2026-09-23).

     **This does not reach the target on its own.** The rail goes from
     ~15 fps to ~36 against a 55 fps floor; its own list is the rest, and
     that is the same work the artist grid needs.

   - **The baseline has to be retaken before anything is judged against
     it.** Finding 034's table is suspect twice over: its idle control was
     contaminated as above, and the design sweep (9a–9j) has since
     rebuilt most of the screens it measured.
   - **Then the lists**: rendering only what is on screen, lighter cards,
     letter buckets from the core rather than one list of 917.
     `content-visibility: auto` was tried in Phase 7 and removed - with
     off-screen groups only estimated, the jump rail landed inside the
     previous letter.
   - **Measure with the same instrument** (`tools/panel-frames.py`,
     `tools/panel-touch.py`) so the numbers are comparable, and read
     Finding 034's five instrument faults before trusting a new one.

   **Plan approved by George, 2026-09-24**, with three rulings that settle
   what was open:

   1. **The UI sweep is done; measuring can start.** 9a-9k have landed and
      he has passed them on the device.
   2. **9k is final and closed.** The artist grid will not change again
      under the baseline: 67% of album artists carry a fanart portrait and
      the rest keep LMS's picture ([ADR-0059](decisions/0059-artist-portraits-in-the-list.md)).
   3. **Everything on the panel, not only the three screens Finding 034
      measured.** Settings, the sheets, the idle screen and the visualiser
      are in scope, not just New Music, the artist grid and the queue rail.

   **The five steps, in order:**

   1. ~~**Retake the baseline before touching anything.**~~ **Done
      2026-09-24: [Finding 055](findings/055-what-the-panel-presents-now.md).**
      Fifteen scenes, twenty runs each, music playing. **Nothing on the
      panel meets the target**; the one scene that passes does so by not
      drawing. The four worst are all list scrolls - the artist grid at
      **49.6% dropped**, the artist page 30.1%, the album pane 27.1%, New
      Music 24.6% - which is the evidence for step 4. ADR-0041 is confirmed
      on the one screen that had a scrim: the queue rail went from Finding
      034's 13.9 fps / 75.2% to **50.0 fps / 11.4%**. The artist grid is
      unchanged at 49.6% against 034's 50.7%, because it never had a scrim.
      Extending the harness to the whole panel found **four more instrument
      faults** before any number was taken, and a fifth that cost a full
      run.

      *Original text:* **Retake the baseline before touching anything.** Finding 034's table
      is void twice over - its idle control was measuring a queue rail left
      open by the run before it, and the design sweep has since rebuilt the
      screens. Add a sixth instrument guard: **assert which screen the
      control is on**, which is exactly what let the void control through
      four rounds of scrutiny.
   2. **Say what the target costs on today's screens.** Which fail, which
      already pass, and by how much. Some may already pass - allowed for
      when 7a closed.
   3. **Attribute before optimising.** Finding 032 failed because it could
      not separate its causes. One number per candidate per slow screen -
      list length, card weight, artwork decode, layout - and **no change
      lands without a measurement naming it**.
   4. **The list work, in the order the evidence supports**: rendering only
      what is on screen, lighter cards, letter buckets from the core rather
      than one list of 917. `content-visibility: auto` was tried in Phase 7
      and removed - with off-screen groups only estimated, the jump rail
      landed inside the previous letter, and whatever replaces it must keep
      the rail exact.
   5. **George's pass**, and the floor either met or explicitly not met with
      the reason.

   **The biggest single item is structural**, and it is core work rather
   than UI polish: the artist grid is a 917-item list and letter buckets
   have to come from the core.

1. ~~**Every row in ADR-0022's settings inventory is wired end to end**~~ —
   **closed 2026-09-25.** George: *"I think this concludes criterion 1."*

   **Checked against the running daemon, not against a reading of the code.**
   `/settings` reports `wired` and `visible` per row and
   `SettingsRegistry.set` raises `NotWired` for a row nothing listens to, so
   the answer is in the device ([Finding 068](findings/068-what-is-left-unwired-in-settings.md)).
   Of **74 rows**, the 18 reporting `wired: false` are 14 that are
   `surfaced: false` — inventoried and deliberately not offered — plus `wifi`
   and `bt_trusted`, which work through their own `/settings/{key}/items`
   route and were never unwired. **No surfaced row is unwired, and none
   carries a `?` any more.**

   The last eight rows, each landed on its own and checked on the panel:
   `version` and `image_build` ([ADR-0022](decisions/0022-settings.md)'s build
   rows, with `/etc/rpi-issue` as the build-date fallback), `restore_transport`,
   `show_transition`, `handoff_duration`, `reclaim_lms`, `bt_pairing`,
   `bt_autotrust`, the three source toggles and `headless`
   ([ADR-0077](decisions/0077-a-source-that-is-off-is-not-running.md)), and
   `handoff_threshold` ([ADR-0078](decisions/0078-the-transition-screen-waits-for-the-threshold.md),
   [Finding 069](findings/069-the-transition-screen-against-the-threshold.md)).

   **`lms_enabled` grew a screen** rather than only a switch:
   [ADR-0079](decisions/0079-with-lms-off-the-panel-is-two-screens.md) is
   George's answer to what the panel is without a library
   ([Finding 070](findings/070-the-panel-with-lms-off.md)).

   *Original text:* **Every row in ADR-0022's settings inventory is wired end
   to end** (panel and phone, ADR-0035), or marked out of scope with the
   reason.
2. ~~**No unwired UI remains, or each survivor is explicitly justified.**~~ —
   **closed 2026-09-25.** George: *"Close criterion 2 and move to 3."*

   **Four generated lists, not an audit**
   ([Finding 071](findings/071-what-the-panel-shows-that-does-nothing.md)).
   It should ideally find nothing and it found one thing — **the check
   itself**. Settings marks a row `data-unwired` when the daemon reports
   `wired: false`, and `wifi` and `bt_trusted` reported that while working:
   they act through `POST /settings/{key}/items`, not through `set`, and the
   flag only knew about `set`. `Settings` now takes a `lists={...}`
   declaration. **No visible row is marked unwired.**

   The survivors, justified: **17 controls that can be disabled**, every one
   conditional and with a real handler — "cannot work right now", which
   ADR-0037 §3 requires rather than forbids — each tabulated with its reason
   in the finding. And nothing else: **0** optional callbacks no parent
   supplies, **0** empty handlers, **0** clickable non-buttons, and all **20**
   paths the UI fetches matched against the daemon's **33** routes.

   **Not covered, and left to criterion 3 where it belongs:** a control that
   works and arrives somewhere empty, gestures, the visualiser's own surface,
   and whether an enabled control does what its label says.

   *Original text:* **No unwired UI remains, or each survivor is explicitly
   justified.** Added 2026-09-13; moved here from the plugin-contract phase 2026-09-16, where
   the polish happens. From Phase 4 the UI is imported from complete designs while the
   backend is wired a phase at a time, so screens legitimately carry controls
   that do nothing yet (`decisions/README.md`'s scope note on unusable
   controls). This is the **backstop, not the mechanism** — removal is
   continuous, each phase clearing the markers for whatever it wires, since
   that phase is editing those components anyway. George, 2026-09-13: a
   one-off audit here "can introduce a lot of issues and generate more work",
   which is also the largest-possible-batch failure the working contract
   exists to prevent. This criterion exists to catch the shell nobody
   revisited — a control designed for a feature that was quietly dropped —
   and should ideally find nothing. Unwired UI is marked in code, so checking
   is a generated list rather than an audit.
3. ~~**A review pass on the panel with George:** every issue found is fixed
   or explicitly deferred.~~ — **closed 2026-09-25.** George: *"Then we are
   done with this criterion as well."*

   Three issues found, all three fixed and checked on the panel:

   - **The Bluetooth cover never reached PeppyMeter.** The fallback lived in
     the browser, so the published state said `null` and the meter — another
     process with no client for `/state` — drew nothing, as did the moOde
     file ([ADR-0081](decisions/0081-the-daemon-owns-the-cover-it-found.md),
     [Finding 073](findings/073-the-cover-that-never-reached-the-meter.md)).
   - **Few album covers were found.** George's diagnosis — modifiers in the
     album name — was right and was the smaller half: the query was also
     being *folded*, and `releasegroup:"<a title with &>"` scores 100 where
     `"<the same title, folded>"` returns nothing. **31.2 % of his thousands of albums** carry a
     character folding removes, against 11.1 % carrying a modifier. Measured
     old against new on 40 albums: **27 found → 32, none lost**
     ([ADR-0080](decisions/0080-a-cover-is-matched-on-a-title-both-catalogues-agree-on.md),
     [Finding 072](findings/072-the-album-titles-the-matcher-could-not-use.md)).
   - **The fanart rows were in the wrong place.** They are LMS's, so they are
     in the LMS group and hide with it.

   **And one defect the review surfaced indirectly**: building
   [ADR-0079](decisions/0079-with-lms-off-the-panel-is-two-screens.md)'s
   screens showed that switching off the *active* renderer left it active
   for ever — the published state carried `available: false` and
   `active: "spotify"` at once and nothing objected
   ([LESSONS](LESSONS.md) 39).

   *Original text:* **A review pass on the panel with George:** every issue
   found is fixed or explicitly deferred.
4. ~~**The handoff's "issues to look at later" are triaged:**~~ — **closed
   2026-09-25**, George ruling on the three that were open: the fixed-volume
   warning stays in the journal (*"No."*), items 5 and e are dropped as
   *"non reproducible"*, and Plexamp goes to Phase 11 (*"Ok"*).

   Ten items ([Finding 074](findings/074-the-handoffs-issues-triaged.md)).
   Four were already fixed and said so, four were statements of fact rather
   than issues, one is scheduled, and one needed work: **the LMS player on
   fixed volume**. `digitalVolumeControl` at 0 means LMS moves its own number
   and always sends full level, so no volume change reaches the device and
   mute becomes a trap. What was missing was not a fix but a name — the
   daemon now reads the pref and says what it found. Both branches exercised
   on the device. **It says so and does not act**: writing a pref on
   somebody's music server is not ours to do, and 0 is a real choice for
   anybody driving the DAC from elsewhere.

   *Original text:* **The handoff's "issues to look at later" are triaged:**
   fixed, scheduled, or dropped.

**Plan, agreed with George 2026-09-18** — in this order, and the order is
the point:

1. ~~**Why is a playing panel never idle?**~~ **Done 2026-09-18, and the
   premise was false.** The control was measuring a queue rail left open by
   the run before it; an idle panel is idle, and there is no floor under the
   other screens (Finding 034's amendment). The reason for putting it first
   - that a judgement made on a frame-starved panel is contaminated - was
   sound and is now moot. **It produced
   [ADR-0041](decisions/0041-scrims-dim-but-do-not-blur.md) instead**, which
   is carried through every sheet in the UI.
2. **The UI sweep with George.** Criterion 3's review pass, expected to be a
   large one with new topics of its own. Done before the performance work
   so the work is done on something closer to final, rather than tuning
   screens that are about to change (George's argument).
3. **Reach the target** (criterion 0), against a baseline taken *after* the
   sweep, since the old one describes screens that no longer exist. The
   list work belongs here: rendering only what is on screen, lighter cards,
   letter buckets from the core.
4. **The rest:** every ADR-0022 row wired or scoped out (criterion 1), no
   unwired UI without a justification (2), and the "issues to look at
   later" triaged (4) - including the parked album-art sweep.

**Plan revised 2026-09-20 (George), after the second design drop was diffed
against the device** ([Finding 042](findings/042-the-device-against-the-new-design.md)).
The 2026-09-18 order above stands for the performance work; what follows is
the design sweep, which is most of criterion 3 and much of criterion 1.

**Ten subphases, in this order. Each one lands on its own and is checked on
the panel before the next** - George runs the regression pass, and a batch he
cannot attribute is a batch he cannot judge.

**Nine until 2026-09-22**, when the volume work was split in two on George's
agreement: the audio card is not the only output this device has, and
choosing between them is a decision about the same thing volume is. 9i is the
level, 9j is where it goes.

**The volume work is last, by George's instruction (2026-09-20).** It is the
only subphase with a physical consequence, it carries the one number still
undecided, and nothing else depends on it.

1. **9a - Decisions, no code.** Settle [ADR-0044](decisions/0044-settings-row-vocabulary.md),
   [ADR-0045](decisions/0045-bluetooth-pairing-confirmation.md) and
   [ADR-0046](decisions/0046-fixed-output-hides-the-slider.md), all Proposed
   since 2026-09-20. Amend [ADR-0022](decisions/0022-settings.md) for the
   catalogue/surfaced split and the design as point of truth. A new ADR for
   the idle screen. Land the design drop into `design/`, **preserving
   `design/fonts/` and `IMPLEMENTED-DIFFERENTLY.md`** - the drop carries
   neither, and unpacking it over the tree deletes four woff2 files and two
   licences.
   *Gate: reading. Nothing reaches the panel.*

2. **9b - Now Playing restyle.** One Track header whether or not lyrics are
   present; artist 25 and album 19; the album year; the source mark (mono
   17px, no ground, 2.4s pulse); lyrics 25 in Track and 31 in the Lyrics tab;
   meta tabs 17px with per-tab underline colours; `--track-wide` and
   `--ink-tab-off`. Finding 042 §3.
   *One component. Gate: the panel, with and without synced lyrics.*

3. **9c - Library mechanical fixes.** The album page's missing **Add to
   queue**; **Back to the artist** from the New Music strip (a one-route
   defect, not a design change); the artist page's genre/tag pills, album
   wrapping and Retry treatment; `WaitingServices` icon sizes; the radio
   restyle - a grid at the top level and ten tinted glyphs, styling only;
   `readonly` rows taking no tap and drawing no chevron; press feedback at
   0.95; the build stamp out of the Settings header.
   *Gate: the panel, screen by screen. **This is where the items Finding 042
   §8 admits it missed will surface**, and George judges them there.*

4. **9d - The settings vocabulary, and the Settings screen's appearance**
   (ADR-0044). `list`, `warn`, `onlyWhen`, `optionsFrom`, `picker`, and
   `surfaced` - the flag that keeps a row inventoried but not shown. Registry
   and panel together.

   **The restyle belongs here, added 2026-09-20 at George's question** - the
   plan had no home for it, and "on the go" is how a screen ends up 80%
   ported with nobody able to say which 20% is missing. Most of it is
   inseparable from the mechanics anyway: a `list` row cannot be styled
   before `list` exists, `onlyWhen` rows cannot be laid out before they can
   hide, and there is no picker to draw until there is a picker.

   **Run the Settings visual diff before starting.** Finding 042 compared the
   *inventory* key by key and only three of the screen's visual items;
   layout, spacing, the two-pane geometry, the sheet and the category cards
   are unmeasured. One component (908 lines) against one `.dc.html` at two
   widths - far more bounded than the Library sweep declined on cost. What is
   known: the type scales already overlap at 12/13/14/15/16/17/18/19/22/25px,
   the device carries a 20px and a 23px the design does not, and the design a
   38px the device does not. The gap is probably small, and "probably" is the
   reason to measure it rather than the reason not to.

   *Gates 9e, 9f, 9g and the skin picker. Acceptance: the existing rows still
   render, **and the screen matches `Settings.dc.html` at both widths**.*

   **Appended 2026-09-20, on George's instruction** — *"or we append 9d and
   do both now"* — after he checked the screen and found four things that no
   subphase owned. Three were mine to have caught:

   - **Wi-Fi and LMS discovery were scheduled nowhere.** ADR-0044 recorded
     "where a list's items come from... none exists" as open, and no subphase
     was ever given it; the only mention of either in this document was
     Phase 13's setup *page*. Both are built here, daemon and panel.
   - **`handoff_duration` and `reboot` were owed to nobody.** Thirteen of the
     fifteen design keys the registry lacked are covered by 9g's and 9h's
     prose; these two were named nowhere. Neither has a feature behind it, so
     both belonged in 9d. The registry test now lists the remaining thirteen
     *by their owing subphase*, so the next omission fails a test.
   - **`grouped` is a seventh mechanic, counted as six.** The drop's time
     zone picker takes its choice in two steps and that was read as a fixture
     of its demo. The row shipped with three hardcoded options and no effect.

   **Done 2026-09-20, on the device, awaiting George's check.** All six
   mechanics, the registry's `visible` per row (34 of 54 surfaced, System
   gone entirely), `secret`/`placeholder` on the two API keys, and the
   restyle: the number sheet's 38 px readout, 14 px track and 34 px knob, and
   the 62 px field - the two things the new drop draws that the one before it
   only described. The visual diff the entry asks for was run first and found
   the rest already matching: head, back, rail, cards, rows, sheet and the
   type scale, which now agree at every size. **Four elements are
   deliberately unbuilt** because nothing can make them true yet - the
   discovery spinner, the Wi-Fi join flow, per-item `Forget`, "password
   needed" - and `optionsFrom`/`picker` wait on 9h for their one row. All in
   [ADR-0044](decisions/0044-settings-row-vocabulary.md), which also closes
   its `warn` question: the confirm is gated.

   **And the appended half**: `wifi.py` (NetworkManager through `nmcli`,
   running as root so there is no polkit agent), `discovery.py` (the UDP
   broadcast on 3483, protocol verified against the real server), one generic
   pair of routes - `GET`/`POST /settings/{key}/items` - so a `list` gets a
   source without the panel learning where it lives, and the panel's
   searching state, join flow with its failure, `Forget`, grouped picker and
   the `action` POST that nothing had ever needed. `timezone` and `reboot`
   are wired; `lms_server` is stored and applied at the next start.
   *Gate: scan, join a network, forget it, pick a server, set a zone.*

5. **9e - The device name is the only name.** Wire `device_name` - refused
   today with `HTTP 409 "not wired yet"` - and push it to squeezelite's `-n`,
   go-librespot's `config.yml`, the BlueZ alias and the hostname, with the
   sanitiser. Header reads `name - hostname - IP`. **Restart-gated**, so no
   renderer restarts mid-session.
   *Gate: rename, restart, confirm all four advertise it.*

   **Done 2026-09-21. The gate passed on the second run and found two
   defects on the first**, neither visible from the code:

   - **BlueZ never read `main.conf`'s `Name =`.** Its `hostname` plugin
     overrides it, and the vendor file says so two lines above the setting.
     The image had set it since Phase 2 and the build asserted its own sed
     had matched - a check that passed every time and meant nothing, because
     the hostname was the same string. `/etc/machine-info`'s
     `PRETTY_HOSTNAME` is the real mechanism. [LESSONS](LESSONS.md) case 9.
   - **A rename locked the panel out of its own browser.** Chromium's
     profile lock is `<hostname>-<pid>` and it refuses to start when that
     hostname is not the machine's, with a two-button dialog on an appliance
     that has no keyboard. `gexis-kiosk-start` clears the three Singleton
     entries before launching.

   Then a third, in the deploy rather than the work: `rsync -a` put the
   repository's 644 over the 755 the image installs, so Chromium never
   started while `systemctl is-active` still said `active`.
   [LESSONS](LESSONS.md) case 10; the eight affected scripts are executable
   in git now.

   **Gate, run end to end:** renamed to `SofaPi`, rebooted, all four
   advertised it; renamed back to `gexis`, rebooted, all four advertised
   that, and the kiosk started clean through both.
   [ADR-0048](decisions/0048-how-the-device-name-reaches-four-services.md)
   holds the mechanism and the one decision inside it: **nothing is applied
   while the device is running**, not even the hostname, which can be. ADR-0022
   worried that renaming from a remote browser might disconnect the browser;
   setting the hostname live does exactly that, and applying two of four
   immediately would leave the device advertising one name over Bluetooth and
   another over LMS until the restart.

   `squeezelite.service` now reads `-n ${GEXIS_DEVICE_NAME}` from
   `/etc/gexis/device-name.env` rather than carrying the name inside
   `ExecStart`, where only a drop-in restating the whole command line could
   reach it; `01-run.sh` ships the file and asserts the unit still reads it.

   Exercised end to end on the device with an accented name: `Gexis Café
   Münster` gave the hostname `gexis-cafe-munster` while all three display
   names kept the accents, and the device stayed reachable throughout.
   **`/etc/hosts` carries the new name and the running one while they
   differ** - a rename takes effect at the restart, so naming only the new
   one would leave the *current* hostname unresolvable for that whole window.

6. **9f - Bluetooth pairing** (ADR-0045). Our own `Agent1` replacing
   `bt-agent --capability=NoInputNoOutput`; the request surfaced to the
   panel; accept and reject; a countdown that is the agent's, not the
   panel's; first pair only; the confirmation screen. **And
   `bt_discoverable` actually implemented** - all three options, with
   `DiscoverableTimeout=0` for Always, which is the "3 minutes" defect.
   *Mostly daemon. Gate: pair a phone that has never paired.*

   **Done 2026-09-21.** All three parts landed, plus `bt_trusted`'s item
   list and `Forget`, which 9d left here. Two panel defects came out of the
   gate rather than out of any test: the frame froze on a reactive cycle
   while every server-side check passed (`docs/LESSONS.md` case 11), and the
   Trusted devices row read "None" with a phone paired, because a `list`'s
   items reached the sheet and never the row. ADR-0044 §1 is amended for
   what that turned out to be about - **when a list's items arrive** - and a
   list that does not have to go looking now ships with the row and opens
   drawn. George on the panel: *"Works fine."*

7. **9g - The idle screen.** Four background sources, the weather stack, two
   third-party services and their keys. Needs its own ADR and the provider
   choice, the same shape as Finding 030's enrichment question.
   *Self-contained. Gate: leave it idle.*

   **Done 2026-09-21.** The providers were chosen the way Finding 030 chose
   the enrichment ones - terms read, calls made from the device,
   recommendation, George deciding: **Pixabay** and **Open-Meteo**
   ([Finding 043](findings/043-the-idle-screens-two-providers.md),
   [ADR-0047](decisions/0047-the-idle-screen-gains-backgrounds-and-weather.md)).
   `weather_key` left the registry because a key-free provider leaves it
   gating nothing - the first deliberate deviation from the design drop
   since it became the point of truth.

   **Three things the subphase found that no test would have.** The design
   draws this screen and the first build did not look for it, because it is
   in `Now Playing.dc.html` rather than a file of its own (`docs/LESSONS.md`
   case 13, which is case 12's shape one day later). A flat 4px contour is a
   rim on a 132px numeral and most of a 21px letter, so the small type read
   grey - measured, then tapered. And `object-fit: cover` keeps 35% of a
   portrait photograph's height, which is now where the blurred-halo fit
   comes from.

   **Four rows the design does not have**, each confirmed by George:
   `wallpaper_topics`, `background_interval`, `background_brightness`, and
   an SMB share to put a picture on the device at all
   ([ADR-0049](decisions/0049-the-pictures-folder-is-a-share.md)). **That
   share's image stage has never been through a build** - it is installed
   and verified on the device, and the next rebuild is what proves the
   stage.

8. **9h - Home strip, skin picker, `viz_stop`.** Two LMS queries and the
   three strip variants; the skin picker; and `viz_stop` wired, without
   which the visualiser sits under the idle screen until the renderer
   closes or somebody taps.
   *Gate: the panel.*

   **No image build after all** ([ADR-0050](decisions/0050-skin-previews-are-the-skins-own-picture.md),
   George: *"Let's keep it simple and use what we have instead of generating
   thumbnails and cache and more logic"*). The thumbnails were to be
   rendered at build time; every skin already ships a 1280x800 picture of
   itself as its `screen.bgr`, so a preview is that file. No render, no
   cache, and nothing to notice when a pack changes.

   **Three kinds of skin, not two**, counted over the corpus on the device:
   77 meters, 9 spectrum, 13 both. The old two options were *directories*,
   and `templates/` is not the meter corpus (ADR-0019 as amended).

   **The home strip is built**, all three shapes, and George's correction is
   why: *"have a proper look at lms as I am seeing both popular artists and
   recently played built in the interface, so you should also be able to see
   them."* [Finding 044](findings/044-what-lms-knows-about-what-was-played.md)
   had concluded the server held neither, from measurements that were
   accurate and a question that was wrong - play counts and last-played
   times are **sorts** through `browselibrary`, not fields or tags
   (`docs/LESSONS.md` case 14). Neither needs a plugin. The one thing that
   really is missing is the *when* caption, so the recently-played card
   carries the album count like its neighbour.

   **`viz_stop` is wired**, and `viz_timeout` was in seconds where the
   design draws minutes. Both are minutes now and both are read per tick.

   **The picker is built** — his redrawing arrived on 2026-09-22 and is what
   9h ends on: a 380px list with a preview pane beside it, where tapping a
   row previews and only the button writes. *"The picker as is now designed
   will put some strain on the rendering"* is answered by fetching one
   1280x800 picture per tap instead of 84 at once.

   **And the hole 9h did not know it had:** `skin_corpus` and `skin_rotate`
   had been in the registry since 9d with **nothing reading them**, so a
   write was refused and a picker would have had nothing to write to.
   [ADR-0051](decisions/0051-the-visualiser-reads-its-selection-from-a-file.md)
   gives the renderer a file to poll beside the one it already reads, and
   the corpus becomes the pack rather than one directory — measured, the
   directory the engine loads holds 71 meters and not one spectrum, so two
   of the four corpus words would have offered nothing at all. The fourth
   word is **All**; it was `Random` until George renamed it (*"since it
   makes more sense"* — `skin_rotate` is the one that is random).

9. **9i - The volume path, measured, then the rows.** **Eight rows in the
   Audio group and not one of them is wired**: `output_mode`, `boot_volume`,
   `max_ceiling`, `restore_floor`, `boot_default_scope`,
   `per_renderer_volume`, `volume_managed`, `travel_curve`. Fixed output
   (ADR-0046) - the per-option warning, the absent slider, the padlock, the
   drawer's replacement row, and `/state` publishing the mode - was **never
   built, and found by Finding 040 rather than by anything the code said**.
   Percent is the only user-facing unit (George, 2026-09-20).

   **It opens with a finding, not with code** (George, 2026-09-22, on the
   built panel): *"the volume is not increased or decreased smoothly, there
   is this delay we introduce a while back"*; *"there are the occasional hops
   in volume (especially after a first boot)"*; and *"sometimes it feels like
   the max volume is different between renderers (song quality
   independent)"*. Three symptoms, three first hypotheses, all measurable:

   - **The delay.** `VolumeDrawer.svelte` sends one request at a time and
     queues only the latest; each is a round trip, and what the slider
     settles to is what the *renderer* reports, not what the finger did.
     Two suppression windows sit in the same file - `OWN_WINDOW_MS = 1500`
     and 3 s after a renderer change. Measure finger-to-echo per renderer.
   - **The hops.** Three levels race at startup: `gexis-boot-volume` sets the
     DAC to 60/240, each renderer's dummy control starts where it starts, and
     `per_renderer_volume` restores a remembered level on first activation.
     Log all three through a cold boot and see which moves last.
   - **The maximum.** Each renderer has **its own dummy mixer** that the
     daemon observes - `hw:gexislmsvol`, `hw:gexisbtvol`, Spotify's event
     stream - each mapped into the DAC's -120...0 dB by a separate constant,
     all -45 today (`SLIDER_DB_MIN`, `DUMMY_DB_MIN`, `SPOTIFY_DB_MIN`). If a
     renderer applies its own curve first - Spotify sends 0-1, AVRCP is
     0-127 - then 100% is a different attenuation on each. Play one track at
     100% on all three and read the raw DAC value.

   **Then the decisions the numbers inform**, all George's: the boot level
   (raw 60/240 = **-90 dB = 0%** today against the design's 60% = -18 dB, **a
   72 dB difference at every cold boot** into an amplifier at whatever gain
   it was left at; 20% is -36 dB, 40% is -27 dB); whether ADR-0034's -45...0
   window *is* "Perceptual", since `travel_curve` names a curve the code does
   not implement (Finding 042 §2); where `max_ceiling` is enforced, being
   `None` today; what a self-managing renderer does in fixed mode; and
   whether the mode is per-device or per-renderer.
   *Gate: hardware, with the amplifier turned down first.*

10. **9j - Which output.** The device has **four cards** - the HiFiBerry
   DAC+ HD, HDMI 0, HDMI 1 and the 3.5 mm jack - and the user has never been
   offered the choice (George, 2026-09-22: *"The card holds now 3 outputs but
   only one we've dealt with"*).

   **One file decides it.** All three renderers already play to one PCM:
   squeezelite `-o output`, go-librespot `audio_device: output`,
   bluealsa-aplay `--pcm=output`, defined in `/etc/alsa/conf.d/output.conf`
   as a `meter` PCM whose slave is `hw:sndrpihifiberry` and whose scope is
   peppyalsa. Switching output is `slave.pcm` and `ctl.output` - and because
   the meter sits above the slave, **the VU meter and spectrum follow the
   audio wherever it goes**.

   **The alternatives are not equivalent, which is the design question.**
   The HiFiBerry has `DAC` (0-240 = -120...0 dB) and the jack has `PCM`;
   **HDMI has no mixer control at all** - measured on the device, `amixer -c
   vc4hdmi0 scontrols` is empty. So choosing HDMI *is* fixed output, and the
   proposal is that it sets `output_mode` to Fixed and says so, rather than
   leaving a slider that cannot work. ADR-0046 already describes that panel.

   Wants its own ADR before implementation: the switch is a file the image
   ships, the three renderers restart to follow it (ADR-0048's shape), and
   the two mixer-check scripts and three dummy controls have to move with it.
   *Gate: hardware - play on each output, and check the meter still moves.*

**Where the settings stand as of 2026-09-18:** 54 rows, **6 wired**
(`idle_url`, `idle_timeout`, `drawer_on_external`, `drawer_autohide`,
`listenbrainz_token`, `fanart_key`). **Eight still owe a decision** -
`max_ceiling`, `restore_floor`, `boot_default_scope`, `bt_pairing`,
`seek_reanchor`, `handoff_threshold`, `version`, `image_build`. **Four are
implemented but not settable**, which is the awkward category:
`viz_timeout` is read by the daemon with no way to change it, and
`lms_server`, `lms_player` and `bt_autotrust` are hardcoded values the
registry advertises.

### Phase 10 — Plugin contract

> **CLOSED 2026-09-25** (George: *"Let's close 10, commit and push everything
> including all relevant documents."*). **Criterion 3 is done and criterion 1 is
> done as far as this phase can take it. Criterion 2 goes to Phase 11 with the
> freeze**, because it *is* the freeze's evidence — see "What closing this means"
> at the end.
>
> The phase produced: ADR-0084 (the transport), ADR-0085, ADR-0086 (the manifest,
> amended twice), ADR-0087 (the first service plugin), ADR-0088 (settings reach a
> unit), `docs/PLUGIN-CONTRACT.md` at version 1, and Findings 075-080.

**Themes left this phase on 2026-09-25** (George): *"Themes to be cut out and
have its own phase at the end of the current list."* They are **Phase 25** (`ph-themes`), and
he restated it on the day the phase closed: *"I stated before that themes are
out and have their own phase at the end of the list."*

**The defaults are not ported** (George, 2026-09-25): *"Spotify will stay where
it is. No moving. So is lms and Bluetooth."* They stay in the core process, so
they are the contract's **source** and not its consumers —
[ADR-0013](decisions/0013-defaults-implement-public-contract.md) is amended to
say so, and `core/tests/test_contract_surface.py` is the guard that replaces
the exercise.

**Acceptance**

1. ~~Contract documented and versioned.~~ — **Done, and FROZEN 2026-09-25**
   (George: *"Freeze now and do metadata. If we need to adapt it's v2."*).
   [`docs/PLUGIN-CONTRACT.md`](PLUGIN-CONTRACT.md) is version 1, derived from
   `Adapter` and `Capabilities` rather than designed, with
   `core/tests/test_contract_surface.py` pinning the document against the
   objects so the two cannot drift in silence.

   **The freeze waited for criterion 2, and criterion 2 was worth waiting
   for**: between them, the two plugins built against this contract forced
   **four** amendments, every one of them found by building rather than reading.
   Freezing before either would have frozen a contract its first real consumer
   broke.
2. ~~A fourth renderer built against it, in a separate repository, with no
   changes to the core.~~ — **CLOSED 2026-09-25**, on hardware, with audio
   ([Finding 082](findings/082-a-renderer-from-another-repository.md)).
   **`gcarstoiu/gexis-plexamp`** took the device from LMS and gave it back:

   ```
   acquire: plexamp takes the device (was lms)
   release[lms]: polite stop freed the device (0.1s)
   acquire: lms takes the device (was plexamp)
   release[plexamp]: freed within polite grace (14.1s)
   ```

   The 14.1 s is Plexamp's measured hold, absorbed by the 16 s polite grace
   **the plugin declared for itself** — no SIGTERM, no SIGKILL. And *"no changes
   to the core"* holds in the sense that matters: every occurrence of the
   renderer's name in `core/src/` is a comment explaining why something is the
   way it is. No branch, no map, no special case.

   **It failed three times first, and that is the criterion working** — the
   socket authorised nobody but root, the published state had no slot for a
   plugin renderer, and the supervisor had been given a *copy* of the adapter
   map so the release ladder could not ask whether a plugin still held the
   device. None of the three could have been found by a test in this
   repository. **Plexamp (Phase 11) is that renderer** (George, 2026-09-25):
   it is public, already planned, and one phase out.

   **This criterion therefore closes in Phase 11, not here**, and it couples
   two risks that were separate: *is the contract right* and *does this
   renderer behave*. [Finding 075](findings/075-what-moode-learned-about-plexamp.md)
   is why that matters — on moOde, Plexamp headless was **built and then
   parked** because pause and app-dismissed are byte-identical at every
   observable endpoint, which is the `on_release` edge `Adapter.run` requires.
   Phase 11's criterion 1 is pulled forward into this phase for the same
   reason: **find out before the contract is frozen around it.**
3. ~~**A second plugin that is not a renderer: a Beszel agent.**~~ — **DONE
   2026-09-25.** It runs on the device, enrolled against George's own hub,
   configured entirely from the settings screen, and **the core contains nothing
   that names it** ([ADR-0087](decisions/0087-the-beszel-agent-is-the-first-service-plugin.md)).

   **It did the job this criterion was written for, twice.** It broke the
   contract before the contract could be frozen around it:

   - **A plugin could declare rows and nothing could switch it off** — the three
     renderers got that from a hardcoded `RENDERER_ROWS` a plugin cannot reach.
     [ADR-0086](decisions/0086-a-plugin-declares-itself-in-a-manifest.md)'s
     amendment: every plugin gets a switch, and its default is whatever
     `systemctl is-enabled` says rather than something a manifest declares.
   - **A plugin's settings could not reach a third-party binary at all.**
     ADR-0084's socket needs the plugin to be ours, and the Beszel agent will
     never speak it — nor will Plexamp, nor anything else worth plugging in that
     already exists.
     [ADR-0088](decisions/0088-a-plugins-settings-reach-its-unit-as-environment.md):
     a manifest row may name an environment variable.

   **And George settled where a plugin lives on the screen**, 2026-09-25:
   *"we need to separate a plugin from default functionality for a user…
   create the plugin category in settings and add in there only Beszel toggle.
   When enabled then the config fields show up in system like now in the Beszel
   subgroup. When the toggle is off the entire subgroup is off."* A **Plugins**
   category holds one switch per installed plugin; its own rows sit in Sources or
   System under its name and vanish with the switch. ADR-0022's inventory gained
   a Plugins group on his word.

   **Three things it measured** (Findings 078 and 080): the agent opens an
   inbound SSH port on 45876 **even in outbound mode**, and `--listen -1` removes
   it entirely, so ADR-0028's LAN stance needs no extending; it costs **0.02 % of
   one core** connected, the unconnected retry loop having been the expensive
   case; and **it cannot see throttling at all**, which this record claimed it
   could — George gets temperature and CPU over time, not the throttle bits.

   The original text, which is what was asked:

   A renderer alone tests the contract with the thing it was drawn
   for; a monitoring agent tests whether the contract can carry anything
   else - something with no metadata, no transport and no claim on the audio
   device, that only wants to be installed, started, kept running and
   switched off again. If the contract cannot express that, it is a renderer
   API wearing a plugin's name.

   **It also earns its place on the device.** George asked on 2026-09-18
   whether there was a log of when the Pi throttled, for how long, and what
   the CPU and GPU were doing at the time. There is not: `vcgencmd
   get_throttled` keeps sticky bits with no timestamps, the kernel logs only
   voltage transitions, and nothing samples load at all. An agent recording
   temperature, clocks, throttle state and load would make every future
   performance measurement interpretable - and Phase 9's work is measured
   against a 55 fps target on a machine whose clock history is currently
   invisible.

   **To decide when it is built, not now:** where the hub lives (Beszel is
   hub plus agent, and the hub is not this device's job), what the agent
   listens on and whether ADR-0028's "unauthenticated on the LAN" stance
   extends to it, whether it ships in the image or installs on demand, and
   what it costs in memory and CPU on a Pi 4 that is already frame-limited.
   None of that is settled by adding it to this list.
4. ~~Theme engine.~~ **Moved to Phase 25** (`ph-themes`; numbered 14 until 2026-10-13, 16 until 2026-10-14, 17 until 2026-10-15, 18 until 2026-10-19, 20 until 2026-10-20, 21 until 2026-10-21, 22 and 23 until 2026-10-25, 27 until 2026-10-26, 28 until 2026-10-29), 2026-09-25.

### What closing this means, and what it deliberately does not

**The renderer half of this contract has never been spoken by a renderer.**
Services are complete — a service that wants a unit managed and some values
exported never opens the socket at all, and Beszel proved it end to end. A
`renderer` that connects today is welcomed, logged, and left **idle**, because
the adapter built around a session and registered with the supervisor does not
exist. Arbitration does not carry plugins.

**So the freeze goes to Phase 11, with criterion 2, because criterion 2 is its
evidence.** Freezing v1 here would freeze a renderer protocol no renderer has
ever used — and this phase's own plugin amended the contract **twice**, both
times from building the thing rather than reading the document. Doing it in the
other order is the mistake the ordering was chosen to avoid.

**It was worth it: criterion 2 forced two more amendments**, and the contract
was frozen on 2026-09-25 once it had closed
([Finding 082](findings/082-a-renderer-from-another-repository.md)).

Criterion 1 as written asks for *documented and versioned*, and that is done.
The freeze was a discipline added on top of it, and it belongs with the proof.

**What that leaves for Phase 11**, beyond its own acceptance: the plugin adapter,
and then the freeze. Both are named in
[`docs/PLUGIN-CONTRACT.md`](PLUGIN-CONTRACT.md)'s own "Deliberately not here
yet".

**Also still open, and not this phase's:** nothing installs a plugin on a running
device. Every plugin arrives in the image, which was George's call
([ADR-0087](decisions/0087-the-beszel-agent-is-the-first-service-plugin.md)); an
installer needs a writable plugin directory, a checksummed download and a rule
about who may ask, and that is a phase of its own if it is ever wanted.

### Phase 11 — Plexamp as a renderer, and the contract's proof

> **COMPLETE 2026-09-25.** All six criteria closed, **and Phase 10's criterion 2
> with them** — a renderer in its own repository, `gcarstoiu/gexis-plexamp`,
> taking the audio device from LMS and giving it back inside its own declared
> grace. **Contract v1 is frozen** on that evidence.
>
> **Six amendments came out of this phase and the one before it**, every single
> one found by building rather than reading: a switch for every plugin;
> settings reaching a unit as environment; a socket that authorised nobody but
> root; a published state with no slot for a plugin renderer; an adapter map the
> supervisor was given a *copy* of, so the release ladder could not ask its own
> question; and a manifest glyph that three screens never looked up.
>
> **What is not done, and is named rather than implied:** cross-rate takeover
> gaps (blocked on content that does not exist in George's library), the gaps
> against Spotify and Bluetooth (which need a phone), claiming from the settings
> row, and a boot of the image that carries all of it.

**Added 2026-09-16 (George).** ~~Same shape as Spotify and LMS.~~ — **not the
same shape**, and that is the point of it now.

**George, 2026-09-25, opening the phase:** *"start 11, with the aim as having
plexamp as the new renderer as a plugin."* So this phase carries **Phase 10's
criterion 2** as well as its own: *a fourth renderer built against the contract,
in a separate repository, with no changes to the core.*

**Three things therefore have to be true at the end of this phase**, and the
first two are not about Plexamp at all:

- **Arbitration carries plugins.** A `renderer` that connects today is welcomed,
  logged and left idle: the adapter built around a session and registered with
  the supervisor does not exist. Nothing has ever played audio through the
  contract. **This is the first work of the phase**, before any Plexamp code,
  because everything else here is written against it.
- **Phase 10's criterion 2 closes** — the renderer lives in its own repository
  and the core gains nothing that names it.
- **Contract v1 freezes**, last, on the evidence of the two above. It was not
  frozen in Phase 10 deliberately: Phase 10's own plugin amended it twice, both
  times from building rather than reading, and freezing a renderer protocol no
  renderer had spoken would be that mistake made on purpose.

**The phase that moves Plexamp into Must**, which is
[ADR-0008](decisions/0008-direct-alsa-over-pipewire.md)'s reversal condition:
Plexamp headless is its named non-cooperative renderer. ~~Hence criterion 1
comes before anything is built.~~ — **criterion 1 was pulled into Phase 10 and
is done** ([Finding 077](findings/077-plexamp-on-gexis.md)): it releases the
device and keeps running, so **ADR-0008's reversal is not triggered**. Two
things it measured that this phase has to build around — a **14 s** hold after a
commanded stop, so the release ladder needs a longer polite grace; and an audio
path that opens `hw:5,0` in **S32_LE**, which is why
[ADR-0085](decisions/0085-the-alsa-default-is-our-output.md) made `pcm.output`
the ALSA default.

**Acceptance**

1. **Hardware check first:** Plexamp headless on `gexis`, and whether it
   releases the audio device on a takeover. If it does not, an ADR on
   ADR-0008's reversal before anything else in this phase.

   **Pulled forward into Phase 10** (2026-09-25), because Plexamp is now that
   phase's renderer proof and a contract should not be frozen around a
   renderer that cannot be one. **Two more questions join it**, from
   [Finding 075](findings/075-what-moode-learned-about-plexamp.md), and one
   ranks above the original:

   - **Does the API stop free a device that was open?** moOde's record says
     the stop at `:32500` frees the DAC *without restarting the service* —
     which is `Adapter.release()`, ADR-0010's polite step, and the one a
     takeover needs. **Its own caveat is that the "before" read was empty**,
     so it shows *stopped and closed* rather than *open, then stop, then
     closed*. The rerun is written out in the export; run it first.
   - **Does the TCP count to `:32500` behave as `on_release`?** It drops to 0
     when the app is dismissed and recovers on reopen, seconds later — so a
     positive disconnect signal **does** exist, and "no observable disconnect
     signal" was about the HTTP endpoints. Two things to settle: the latency,
     and **what the count does after our own API stop**, which nobody has
     measured and which would otherwise read as a user disconnect.

   **And a fourth, cheaper one:** `peppyalsa` produced an all-zero meter FIFO
   for S32_LE on moOde, which is why its `.asoundrc` pins S24_LE *because of
   Plexamp*. `image/stage-gexis/00-alsa/files/output.conf` pins **no format at
   all**, so the visualiser would go flat with nothing on screen to say why.
   **Answered: it does not happen here** — see the fourth bullet below.

   **All four were answered by the same install, 2026-09-25**
   ([Finding 077](findings/077-plexamp-on-gexis.md)), and three of the four
   came out well:

   - **A commanded stop works** — 200, `state="stopped"` at once — but the
     device stays held for a deterministic **14 s**. So this renderer's
     `release_ladder` needs a polite grace longer than that, exactly as LMS
     overrides it for squeezelite's idle tick.
   - **It frees the device and keeps running**, so **ADR-0008's reversal
     condition is not triggered.**
   - ~~**The audio path is the problem.**~~ — **solved the same day by
     [ADR-0085](decisions/0085-the-alsa-default-is-our-output.md)**, on
     George's question: *"why aren't we setting the default for the device to
     our hat and let plexamp use it?"* It opened `hw:5,0` directly, so
     `pcm.output` and peppyalsa were not in the path, and the format is
     **S32_LE** — the one moOde measured as giving an all-zero meter FIFO.
     `output` is an ALSA PCM and `aplay -L` lists it, but Plexamp's own
     enumeration does not, and setting it is silently ignored — hence
     `pcm.!default`.

     **With that in place the meters work**, measured with a control: the FIFO
     reads `25 23 25 24 26 25 …` while playing and has no writer at all when
     stopped, and the spectrum FIFO carries bands. **moOde's all-zero symptom
     does not reproduce here.**
   - **The TCP signal is still unanswered**: the count was 0 throughout,
     including while playing, because no phone was attached. It reflects a
     *controller* being connected, not audio.
2. ~~Acquisition and release fit the arbitration model (ADR-0010); takeover gaps
   measured against the other renderers.~~ — **Done for LMS, and the other two
   need a phone** ([Finding 085](findings/085-the-takeover-gaps-and-the-controls.md)).
   Six takeovers: **LMS lets go in 0.2 s**, five times with no variance;
   **Plexamp takes 12.6–14.2 s**, every one inside the 16 s grace it declares
   for itself, so the ladder never escalated. Spotify and Bluetooth answer
   **409** to `activate` and correctly so — neither can be made to take the
   device on request. **Cross-rate remains blocked** on content that does not
   exist in George's library.

   **The ladder is already designed, from Finding 077's numbers.** The API
   stop frees the device in **14 s**; stopping the unit frees it in **169 ms**
   and Plexamp answers again **3 s** later. So: issue the API stop (it ends
   the Plex session cleanly and the phone sees `stopped`), give it about a
   second rather than fourteen, then stop the unit, then
   `restart_after_release()` — which the base class defines and LMS already
   uses for squeezelite. **A takeover then costs a little over a second**,
   against LMS's measured 3.1 s. George raised this as a user-experience
   concern and it is answered by sizing the grace, not by waiting.
3. ~~Metadata from Plexamp's local API: title, artist, album, artwork, position,
   duration, transport.~~ — **Done**
   ([Finding 083](findings/083-metadata-from-a-plugin.md)). Not from the local
   API alone: the player's timeline says *what is happening* and the Plex server
   says *what is playing*, fetched once per track. **The core was dropping a
   plugin's metadata entirely** until this criterion made someone send some.
4. ~~Volume mechanism derived and measured.~~ — **Done**, both directions
   ([Finding 084](findings/084-a-plugins-volume.md)). It needed `remote.forget`,
   which did not exist, and the echo guard this project has now written three
   times.
5. ~~Transport commands measured and declared (ADR-0037).~~ — **Done**, and it
   found the defect it exists to find: every control was **declared and not
   implemented**, answering 502 (Finding 085). All act now.
6. ~~Source pill, handoff screen, Peppy badge; design assets from Claude
   Design.~~ — **Done**, and it cost
   [ADR-0086 an amendment](decisions/0086-a-plugin-declares-itself-in-a-manifest.md):
   the manifest's glyph reached the payload and **three separate places drew a
   plugin renderer as an empty space** — `SourceMark`, the handoff screen and
   the Peppy renderer — each with a map of the three built-ins and no fallback.
   The design asset is Plexamp's own mark, George's call: *"You can use their
   logo for plexamp."*

### Phase 11a — The library answers for itself (moved)

Now **Phase 32** (`ph-library`), with the open phases after the release.

### Phase 12 — Plugins that fetch their software on the device

**Closed 2026-10-15** (George, as Phase 5): shipped with PR #34 on 2026-09-28 and in every release since; no close had been written down.

**Defined 2026-09-28 from what the phase delivered**
([ADR-0100](decisions/0100-software-we-may-not-redistribute-is-fetched-on-the-device.md)).
Software the player may not redistribute is not in the image. It is fetched on
the device when its plugin is switched on.

1. **Plexamp is not shipped.** Its pin names the maker's URL and a checksum;
   `gexis-fetch@plexamp` downloads and verifies it before `plexamp.service`
   starts. `verify-image.sh` fails if it is in the image.
2. **The user is told, all the way** (George: *"feedback is a must. Also retry
   in case of failure and a general status"*): status, progress and Retry sit
   inside the plugin's own switch row. The Plugins page is grouped into Sources
   and System.
3. **Off stops it; Remove deletes it.** Remove is offered in the row while the
   plugin is off and installed, asks first, and keeps the plugin's settings and
   sign-in.
4. **A plugin's notice is confirmed before its switch turns on**, when its
   manifest carries one.

**State, 2026-09-28: met.** All four were seen on the panel on gexis: the
download states in Plexamp's row, a failure with Retry, and Remove followed by
a fresh download.

### Phase 12b — Legal and credits

**Closed 2026-10-15** (George, as Phase 5): its criteria met on 2026-09-28 (below), shipped with PR #34.

**Added 2026-09-27 (George)** - [ADR-0099](decisions/0099-legal-and-credits-in-settings.md).

1. *Legal* and *Credits* rows in Settings → System, each opening a page to read.
2. Both are generated from one inventory file in the repository. The build fails
   when something the image installs is missing from it.
3. Legal covers the player's licence and warranty, every third-party licence,
   downloaded proprietary software, trademarks and the services contacted.
   **George approves the wording.**

**State, 2026-09-28: met.** The rows and pages are on gexis, `notices.py` fails
the build on a missing component, and George approved the wording (*"Agree with
the legal text"*).

### Phase 13 — First boot without a network

**PHASE 13 CLOSED, 2026-10-10** (George agreed to the recommendation). All
nine criteria were met by 2026-09-29; the one thing left then - a flash of
the image on a blank card - has been done with every 0.9.x image since,
setup and restore included.

Added 2026-09-14, George: give credentials a phase, *"with an initial hotspot
creation upon the first boot for setting up the device — so basically not only
the credentials but also things like hostname"*. Decided in
[ADR-0031](decisions/0031-first-boot-setup-access-point.md); it closes the
blocker [ADR-0022](decisions/0022-settings.md) raised and
[ADR-0021](decisions/0021-deployment-flashable-image.md) could not answer.

**Why last, and when to pull it forward.** Nothing in Phases 0-12 needs it —
development flashes cards and pre-seeds `firstrun.sh`. But no non-developer can
set the device up without it, so it is a hard gate on anyone else owning one.
**Pull it forward the moment a device goes to someone who did not build it.**

**Status, 2026-09-29: built and tested through step 4 on branch `phase-13`**
([ADR-0104](decisions/0104-how-the-device-knows-it-needs-setup.md) for how,
[Finding 099](findings/099-the-setup-access-point-on-one-radio.md) for the radio).
Steps 1-3 ran on `gexis` in timed trials (it has no Ethernet); **step 4 ran on a
blank card** and found three faults, all fixed and retested on it: the Wi-Fi
radio blocked until a country is set, then a race bringing it up (LESSONS 46),
and every rename since Phase 9e leaving LMS unavailable (ADR-0048 amended).
George's review reshaped the panel into one step at a time readable from 2 m
and made Lyrion an explicit choice. **Left: one flash of image
`775-gaa05758` on a blank card**, to see the first-try setup network and the
Music step with nothing chosen on a new device - both built after the blank
card's radio had been unblocked.

| Criterion | State |
|---|---|
| 1. AP, and the panel shows name, password, address | Met on the blank card, as steps readable from 2 m |
| 2. NM AP mode, no new packages | Met (Finding 099; `dnsmasq-base` and `iw` were already in the image) |
| 3. Served by `gexis-core` | Met |
| 4. SSID, password, name; the name reaches all consumers | Met: three renames on the blank card, all four places each time, and LMS found under the new name |
| 5. Applying tears the AP down and joins | Met: joined in about 10 s; a wrong password is back in setup in about 15 s |
| 6. A working network means no AP | Met on gexis at every restart; Ethernet by unit test only |
| 7. Pre-seeded configuration wins | Met: a provisioned card has a saved Wi-Fi and never sees setup |
| 8. Back to setup without a network | 90 s at boot and the 5-minute retry: unit tests, and the retry on gexis. George: at boot only |
| 9. George's decisions | Built as decided; the panel says to stay on a network with no internet |

**Acceptance**

1. **With no configuration, the device raises an access point** and the panel
   displays the network name, the password, and the address to open. Panel is
   display-only — no text entry, per
   [ADR-0029](decisions/0029-text-entry-on-every-surface.md).
2. **NetworkManager AP mode, no new packages.** `ipv4.method=shared` provides
   DHCP. Verified available on `gexis` 2026-09-14 (NM 1.52.1,
   `WIFI-PROPERTIES.AP: yes`) but **never exercised** — criterion 2 is not met
   by reading the capability bit.
3. **The setup page is served by `gexis-core`**, the same process and origin as
   the UI ([ADR-0028](decisions/0028-ui-serving-and-command-channel.md)). No
   second web server.
4. **Setup collects Wi-Fi SSID and password, and the device name** — ADR-0022's
   single name, propagated to the mDNS hostname, Spotify Connect and Bluetooth.
   LMS address optional, discovery first. **Verify the name reaches all three
   consumers**; ADR-0031 records this as unknown.
5. **Applying credentials tears the AP down and joins the network.** One radio:
   AP and station do not coexist.
6. **A working network on boot means no AP appears at all** — Ethernet, or
   already-configured Wi-Fi.
7. **Pre-seeded configuration wins.** `firstrun.sh` and `make provision` behave
   exactly as they do today; the AP is what happens when there is none. A
   developer's workflow must not change.
8. **The device returns to setup mode when it cannot reach any configured
   network**, so a replaced router does not lock the owner out. **Threshold
   (George, 2026-09-28):** 90 s at boot with no Ethernet and no configured Wi-Fi;
   while the setup network is open and nobody is on it, the configured networks
   are tried every 5 minutes.
9. **Decided 2026-09-28** ([ADR-0031](decisions/0031-first-boot-setup-access-point.md),
   amended). WPA2: a password made up per device and shown on the panel, or
   `gexis-setup` when no panel is attached. QR codes to join and to open the
   page, and no captive portal. The phone drives setup; the panel only helps.
   No server discovery during setup, an optional Lyrion address instead. A wrong
   password brings setup back, keeping the other answers. The Wi-Fi country
   comes from the time zone. First boot on Ethernet runs the same setup, with
   Wi-Fi offered.

---

### Phase 13a — Plugins you install and update

**Added 2026-09-28 (George):** plugin updates and uploads are *"a phase set
before themes"*. The upload question arose when a plugin's author stopped
publishing binaries: what a user builds and uploads is their choice, not
ours. Updates were decided the same day (option B: *"we need to check them
before allowing an update"*). **[ADR-0106](decisions/0106-plugins-you-install-and-update.md)
accepted 2026-09-29**: ours update with the release; uploads are a checked
`.tar.gz`, run under a unit the player writes with a temporary user per run and
the network open. The upload notice is George's own wording (2026-09-29).

**Status 2026-09-30: criteria 1-4 built on `phase-13ac` and run on the device
with George. Criterion 5 is met by 13c's releases** (ADR-0107, ADR-0108): the
Beszel agent, go-librespot and the Plexamp adapter are packages in every
release, at the versions it was tested with, so a release updates them.
Plexamp itself stays fetched on the device (ADR-0100) and is re-fetched when a
release changes its pin: the fetcher compares the pin's checksum with the one
it recorded, and the updater restarts the changed package's units, Plexamp's
among them. **Read from the code, not yet shown with a changed pin.** No
per-plugin update row: the release is the update. Tested with the
sample service and renderer (`tools/`) and with a real streaming receiver
packaged as an uploaded plugin, which found five bugs in 13a (all fixed;
LESSONS 47) and gave the guide its *What a real renderer taught us*. Memory is
capped at 1 GB and enforced (Finding 102). Added on the way: upload progress
and result, a manifest `area` (ADR-0086 amended), `tools/handover-check.py`.

**Acceptance**

1. **A plugin can be uploaded** from a phone or computer, in Settings →
   Plugins: a package holding a `plugin.json` (id, name, kind - renderer or
   service - and what to run) and its files, built for the Pi (aarch64, Debian
   13). The core checks it before installing it under its own folder in
   `/var/lib/gexis/plugins/`, never in the image. The panel has no file picker
   and does not offer it.
2. **It runs sandboxed** (George: *"based on your recommendation"*). The player
   writes the unit from the manifest and never takes one supplied: an
   unprivileged user, the system read-only, only its own folder writable, the
   sound card only for a renderer, memory limits. Never root. Arbitration can
   still take the device from it, as from any renderer.
3. **A notice before installing** - it is not part of Gexis Player, installed
   and run at the user's own risk - and **Remove** deletes it. Uploading a newer
   version updates it.
4. **Backups keep an uploaded plugin's settings and data, not its package**
   (George: *"Agree with your suggestion"*). After a restore the package is
   uploaded again.
5. **Updates for the plugins we ship come from versions we have tested**
   (option B): a catalogue published by us, which the device checks. The
   plugin's row says an update is available, and it installs with the
   download row's progress and Retry. The previous version is kept for
   rollback. Beszel and the adapters move to the download mechanism. The
   `updates` (Manual/Automatic) row is confirmed with George before it is
   surfaced.

**PHASE 13a CLOSED, 2026-10-03** (George: *"Let's close 13 a and c"*).
Merged as PR #41. Criteria 1-4 met on the device with George (2026-09-30).
Criterion 5 met by the releases since 0.3 (ADR-0107, ADR-0108): the plugins we
ship are packages at tested versions. The gap recorded above - *"not yet shown
with a changed pin"* - was closed on 2026-10-03, and it was not as the record
said: `gexis-fetch@` stays active once run, so a new pin waited for a reboot.
Fixed (ADR-0100, amended 2026-10-03): the package carrying a pin re-fetches
when it changes, and a faked older Lyrion pin on `gexis` was fetched again
within the update (11 s, the update not held). `packaging/check-upstream.sh`
says before each release which pins are behind their makers.

### Phase 13b — Other screens: sizes, bars, and knowing which one is attached

**PHASE 13b CLOSED, 2026-10-04** (George: *"Close 13b"*). All five criteria
met on the hardware: the 10.1" and 13.3" standard screens, both bars (7.9"
and 11.9"), a new screen switched to before the panel starts, and the way
back. Released through 0.8.9. Not seen: 800 x 480 (listed, untested, by
decision) and a bar at 0°.

**Before the first public release** (George, 2026-09-29: *"13a, b and c all
needed before release"*).

**Added 2026-09-28 (George):** support touch screens from 800×480 to
1920×1080 (13.3" at most), and the bars 1280×400 and 1480×320, both used
**landscape**, and sizes in between; detect the screen during setup. What is
already known is in
[Finding 100](findings/100-screens-what-the-pi-can-learn-and-what-exists.md).
**Its ADR comes first**, and the designs for the two families come from
Claude Design: the brief George hands over is
[design/briefs/13b-screen-families.md](../design/briefs/13b-screen-families.md).

**The shape of it, as discussed:**
- **Two layout families, chosen by aspect, not per resolution.** *Standard*
  (1.5–1.8: 800×480, 1280×800, 1920×1080 and between): today's screens,
  scaled to a logical width of 1280, with one region per screen absorbing the
  height (711–853 logical). *Bar* (3–5: 1280×400, 1480×320): a reduced panel
  of strips.
- **Touch targets in millimetres**, checked at the smallest screen (800×480
  at 7" makes a 64 px target about 9 mm).
- **Skins per resolution**: bitmaps do not scale, so each screen gets the set
  drawn for it (or the nearest, letterboxed, as the 1280×720 packs are
  today); the picker offers only the current screen's. Every catalog pack's
  licence checked before it ships.
- **Recognition:** EDID (maker, name, modes) and the USB touch ID suggest a
  model; EDID's physical size is not trusted (gexis's disagrees with itself).
  The user confirms or picks on the phone, which works when the panel shows
  nothing yet. A **table of screens we support** is seeded from
  `foonerd/pi_screen_setup` (MIT, credited), **translated to KMS and tried on
  the hardware** — its `hdmi_timings` are not copied as they are.

**Acceptance, as decided** (rewritten 2026-10-03 to George's decisions since
the draft below - George: *"Yes"*; ADR-0109 and its amendments, ADR-0111):

1. **Choosing a screen, and a way back.** Setup's Screen step and Settings'
   Attached screen and Screen rotation rows: the recognised model suggested,
   the list to choose from, the choice applied with a restart, and *Keep this
   screen?* answered on the panel or going back by itself - the phone still
   reaching the player throughout. **A different screen attached since the
   last start is noticed and asked about.**
   *Met on the 10.1" and the 13.3", 2026-10-03. The new screen noticed at
   start: 10.1" to 13.3" switched to it and kept, 2026-10-04 (George: "It
   works"), after the 13.3" back to the 10.1" with the question asked, the
   same day; switched to straight away since ADR-0109's 2026-10-04
   amendment.*
2. **The standard family on hardware: 1280 x 800 and 1920 x 1080,** every
   screen, with no touch target under the 44-pixel floor (ADR-0109 decision 4).
   **800 x 480 stays listed and untested** until such a screen is at hand; it
   does not hold this phase.
   *Met: the 10.1" (1280 x 800) and the 13.3" (1920 x 1080), 2026-10-03.*
3. **The bar family on hardware** - the Waveshare 7.9" (1280 x 400) and 11.9"
   (1480 x 320): Now Playing, the transition screen, idle, setup's network,
   password and QR, Browse, the visualiser with the bar skins; **Settings on
   the phone only**; what a bar drops dropped by design (decision 7).
   *Met on both bars, 2026-10-04 (George, after the 11.9" and the 7.9":
   "all good with it"). Found and fixed on the way, released in 0.8.8 and
   0.8.9: a new screen switched to before the panel starts; Keep waits two
   minutes; Now Playing, tray, rail, radio, idle and handoff on a bar; the
   boot logo in the panel's own mode, turned. Both bars were tried at 180°;
   a bar at 0° is not yet seen.*
4. **Skins by screen size:** one pack per size, downloaded with consent, never
   in the image; their licences in Legal and Credits (ADR-0111).
   *Met since 0.5.0.*
5. **The screen list:** every HDMI model of the presets (106), a case listed
   as its panel, and **a model marked tested only once it has been tried on
   the hardware.**
   *Met, 2026-10-04: the 7.9" and 11.9" were tried in criterion 3 and stay
   marked tested.*

**Acceptance (draft, as first written - replaced by the list above)**

1. **A Screen step in setup** and a **Screen** row in Settings → Display: the
   detected model suggested, a list to pick from, the choice applied with a
   restart, and a way back if the screen shows nothing afterwards (the phone
   still reaches the device).
2. **The standard family** on 800×480, 1280×800 and 1920×1080: every screen
   at each, photographed, with no target under the agreed millimetre floor.
3. **The bar family** on 1280×400 and 1480×320: Now Playing, the transition
   screen, idle, and setup's network/password/QR, as designed; the
   visualiser with the bar skins.
4. **Skins by resolution** in the image or fetched, their licences in Legal
   and Credits.
5. **Each supported screen tried on hardware** before it is in the table.

**Decisions owed:** *(settled 2026-10-03, ADR-0109: a bar keeps Browse and
Settings is on the phone only - changed 2026-10-25, Settings stays on the
bar; 800 x 480 stays untested until one is at hand.)*
- **Browse and Settings on a bar** (George asked what was meant; not yet
  answered): phone-only on bars, or a one-row Browse on the bar itself.
- **Settings inventory** (not appended until George confirms): **[N] Screen**
  (model; sets the family and the skin set) and **[N] Rotation**.
- **Which hardware** is bought or borrowed to test the bars and the 800×480.

### Phase 13c — Updates over the network

**Added 2026-09-28 (George):** *"Agreed to do before"* - **the first public
release image waits on this phase**, so a device in a user's hands can be
reached with a fix without reflashing. **George, 2026-09-29: *"13a, b and c all
needed before release"*** - the release waits on all three.

**Already decided, not built:** [ADR-0021](decisions/0021-deployment-flashable-image.md)
*"Updates are in-place package updates"* (2026-09-05): no reflash, no A/B
partitions, a signed repository we host, settings kept on the writable root,
`alsa-lib` pinned and held, the `output` definition a packaged file with a
known checksum, each build recording what it pinned. ADR-0021 left the
repository *"not specified"* and deferred archive snapshot pinning (its Q3).
Today the only trace is the `updates` row (Manual / Automatic), unsurfaced and
unwired. **[ADR-0105](decisions/0105-updates-over-the-network.md) accepted
2026-09-29** with George's answers: the signing key on R2D2, a tested set of OS
packages (measured in a prototype first), the safety set without A/B, Manual by
default. The criteria below are read through it.

**Acceptance (draft)**

1. **Our parts are Debian packages**: the core with its Python environment,
   the UI, our units and ALSA files, the skins and marks, the image's own
   configuration. The image is built from them, so an image and an update are
   the same bytes. (Today the image-build stages install these directly; this
   is the largest piece.)
2. **A signed repository we host** (GitHub Releases or Pages are candidates),
   its key trusted by the image and by nothing else for our packages. How the
   key is kept and rotated is written down.
3. **The operating system's packages - *decide*:** the device takes
   Raspberry Pi OS and Debian updates as they come with `alsa-lib` held, or it
   moves only to a **tested set** frozen in a dated snapshot (ADR-0021 Q3),
   which is George's rule for plugins in 13a applied to the whole device: *"we
   need to check them before allowing an update"*.
4. **Settings migrate with the code**: a release that adds, renames or
   removes a setting carries what moves the stored value, and the registry
   tests prove it (LESSONS 19-20).
5. **Safety without A/B - *decide* the set:** an automatic backup before every
   update (ADR-0083's archive); updating only when nothing is playing; one
   version back available; after a failed update the device still boots, the
   phone still reaches it, and it says what happened. The last resort, which
   works today: reflash, then Restore.
6. **Settings → System → Updates**: what version is installed, check now,
   update now, what changed, and **Manual / Automatic** - the existing row,
   confirmed with George before it is surfaced (as 13a says).
7. **What still needs a reflash** is named: a new Debian release, a new boot
   layout. Rare, and announced in the update screen.
8. **Measured on gexis**: an update from the release image to a newer package
   set, with the device playing before and after, settings and pairings kept,
   `alsa-lib` still the pinned version, and the audio chain's checksums as
   the build recorded them.

**Release-blocking, not part of 13c** (ADR-0107, George 2026-09-30): the
`pi` user's passwordless `sudo` (`/etc/sudoers.d/010_pi-nopasswd`) is kept in
development images and decided before the first public release.

**Shares with 13a:** a catalogue of versions we have tested, signed, which the
device checks; 13a's plugin updates and this phase's system updates can be one
mechanism, and the ADR should say whether they are.

**PHASE 13c CLOSED, 2026-10-03** (George: *"Let's close 13 a and c"*).
Merged as PR #42; ten releases since (0.3.0-0.8.6) have gone through it.
1. **Met** - our parts are packages and the image is built from them
   (ADR-0107). 2. **Met** - a signed repository on GitHub Releases, parts named
   by content (ADR-0108); the key, its subkey and what losing it means are in
   ADR-0105. 3. **Decided: a tested set** - the image's OS packages, frozen per
   release (Finding 104). 4. **Met** - settings migrations, tested against the
   shipped keys. 5. **Met** - a backup before every update, never while
   playing without consent, going back to the release before on a failure
   (Finding 105; used for real when 0.8.1 failed to install on George's
   player). 6. **Met** - Settings → System → Software update, Change logs,
   Manual / Automatic (ADR-0110, ADR-0116). 7. **Met** - ADR-0105 §7.
   8. **Met** - Finding 105, measured on `gexis`.
**Still before the first public release, not part of 13c:** the `pi` user's
passwordless `sudo` (above). *Decided 2026-10-12 (ADR-0139):* the public
image has none; `DEV_SUDO="yes"` at provisioning gives it to a test card.

### Phase 13d — DACs we have not tested

**Closed 2026-10-12**: both tests passed on guestpi (Finding 114, addendum).

**Closes after two tests** (George, 2026-10-10, agreeing to the
recommendation): Plexamp through the IQaudio Pi-DAC PRO, and a chosen board
that is not fitted, taken back - both on guestpi. The DAC+ the phase planned
stays untested: the IQaudio board to hand is the Pi-DAC PRO (Finding 114).
The board in setup's Audio step was settled as a pointer to *Settings →
Audio → Sound card board* (George, 2026-10-04).

**Decided 2026-10-01** (George): its own phase, after 13b, seeded from
Volumio's list (GPL-3.0-only, so the combined work stays at GPL-3.0), with
the DAC2 HD and the IQaudio DAC+ as the two tested boards. What is known, and
what the device can learn by itself:
[Finding 106](findings/106-what-is-known-about-dacs-without-owning-them.md).

**Progress (2026-10-04):** ADR-0117 accepted. Built, not yet on hardware:
the volume scale read from the card (70d9461); Volumio's list, read and
corrected (58ba397); outputs named by their board with Tested / Known /
Detected (b67f7a5); the *Sound card board* row in Settings, with the
take-back when no card appears (3f5e552). **Open:** the board in setup's
Audio step (a design question for George); the preview on `gexis` (the
DAC2 HD unchanged); the IQaudio DAC+ on the bench (criteria 2 and 4).

**An ADR before anything is built.** It must settle three things:
- how detection and the list divide the work;
- the three states a DAC can be in;
- the board picker, as a setting for ADR-0022's inventory, proposed to George
  first.

**Acceptance (draft, for the ADR):**

1. **The volume scale is read from the card,** not the DAC2 HD's constants
   in `volume.py`. Both boards are driven correctly, as measured, not
   assumed.
2. **A board that names itself is recognised**
   (`/proc/device-tree/hat/product`). A board that does not can be chosen
   from the list; its overlay is written, the device restarts, and the card
   appears.
3. **Every DAC shows one of three states:**
   - *Tested*: George's two, each with a finding;
   - *Known*: in the list;
   - *Detected*: not in the list, working by discovery.
4. **The IQaudio DAC+ plays bit-perfect through every renderer,** with its
   own mixer, as the DAC2 HD does today.
5. **A USB DAC is tried once,** if one is to hand. Otherwise its state is
   *Detected*, untried.

### Phase 13e — Server plugins: the other half of what the player uses

**Decided 2026-10-02** (George): its own phase, after 13d and before the
first public release. Plugins that are the server side of something a player
owner already runs, so one box can be both:

1. **Lyrion Music Server** - the player is already its client; with the
   server too, a household needs no second machine.
2. **Beszel hub** - the Beszel agent is already a plugin (ADR-0087); the hub
   is what it reports to.

**Pi-hole and AdGuard Home are deferred** (George: *"Let's skip the pihole
and adguard for now as they take away focus from the music aspect"*). When
they come back: both answer DNS on port 53, so one at a time, and a DNS
server on the player makes the network depend on it.

**Settled with George the same day:**
- **Music comes first** (*"music takes priority"*). The impact of an LMS scan
  on playback is measured, not assumed, and the ADR sets what a scan may do
  while music plays.
- **LMS may need more than 13a's 1 GB cap** (*"Lyrion might need more than
  1gb of ram"*): its limit is set from a measurement.
- **LMS's music: a USB disk, the device's own storage, or a network share**
  (*"Usb, local and network share"*).
- **Both ship in our releases** where their licences allow (*"Normally we
  should ship these ones"*), as ADR-0111 does the skins. To confirm: LMS
  GPL-2.0, Beszel MIT.

**An ADR before anything is built**, covering the scan's priority, the memory
limit, the music locations, and each plugin's settings (proposed for
ADR-0022's inventory first).

**Acceptance (draft, George: *"Acceptance criteria sound right"*):**

1. **Each installs, runs and is removed** from the Plugins screen like any
   other (13a), sandboxed, with its own status line.
2. **Playback is unaffected:** no gap or click in a stream from any renderer
   while each server runs under load (an LMS scan), measured on the Pi 4.
3. **The player offers its own LMS** where a server is chosen, when that
   plugin is on, with no address typed - and never switches to it by itself
   (ADR-0115, George: *"User decides which server to use"*).
4. **Removing a plugin leaves the player as it was,** its data kept or
   deleted as the user chooses.

**PHASE 13e CLOSED, 2026-10-03** (George: *"You can close 13e"*). Released
in 0.8.0-0.8.6 on branch `phase-13b`; the records are ADR-0114 (the Beszel
hub), ADR-0115 decisions 1-19 (the Lyrion server) and Finding 109.

1. **Met.** The Lyrion server installs (downloaded on first switch-on), runs
   and is removed from the Plugins screen - Remove run and switched on again
   on `gexis` (2026-10-03). The Beszel hub ships in the image and runs on
   `gexis`; off is its removal (ADR-0114).
2. **Met, measured** (Finding 109): 46 minutes of playback through the
   player's Lyrion client while its own server scanned tens of thousands of files from
   scratch - 0 underruns and 0 XRUNs in the client's own log, load up to
   7.05, 79.8 °C without throttling - and George heard nothing. Not
   measured: other renderers under the same load.
3. **Met.** The player's own server is offered in the server list ("This
   player's own server") beside George's other server, which stays in use.
4. **Met.** Off keeps everything; Remove deletes the server's software,
   library, settings, add-ons and shares (ADR-0115 decision 14).

**Changed from the plan, by decision:** Lyrion is downloaded on the device,
not shipped (decision 11, its licence); its memory limit follows the
player's (decision 18) and a 1 GB Pi is not offered it; its database memory
is Normal under 4 GB (decision 19). **Left for later:** the scanner's memory
per file on Pis other than 4 GB, and temperatures with a case (HARDWARE.md).

### Phase 13f — Lyrion's own menus, plugins included

**Closed 2026-10-12 for the release; George's look moved to a phase of its own, now 40** (`ph-lyrion-menus`)
(George: *"create a separate phase for this at the end of the current phase
list"*). It ships as built, behind *Extended navigation* (ADR-0118); the hidden
library's hour was measured (Finding 118).

**Closes after the hidden library's hour** on the Pi (ADR-0122,
Consequences; measured 2026-10-10, nothing - Finding 118) **and George's look** (George, 2026-10-10, agreeing to the
recommendation). It was built and released behind *Extended navigation*
(ADR-0118); it had no written acceptance criteria, so closing is his call.

**Added 2026-10-04** (George: *"can we make a plugin which extends the
lyrion server navigation. Basically have everything that lyrion has as
navigation items, including plugins"*, then *"Do it and add it as phase
13f"*). What a server's own menu tree holds:
[Finding 110](findings/110-what-lyrion-s-own-menus-hold.md).

**Feasible on what exists:** the Radio screen already walks Lyrion's
SlimBrowse tree from the core, handing the panel opaque handles rather than
commands (ADR-0030). 13f widens that walker from the radio branch to the
home menu, so My Apps - where plugins publish - appears without work per
plugin.

**An ADR before anything is built** - drafted ahead as
[ADR-0118](decisions/0118-lyrion-s-own-menus.md) (George: *"there will be
more decisions and questions to be asked around it when the time comes"*).
It must settle:
- **Where it lives:** a *Lyrion* (or *More*) tile beside our own screens,
  or in place of some of them.
- **"As a plugin":** our plugins run software (renderers, services); none
  adds navigation. A new plugin kind, or built in behind a setting - a
  setting is proposed for ADR-0022's inventory first.
- **What stays out:** the player's settings, Turn Off, alarms and sync live
  in the same tree (Finding 110); the API is open to the LAN by decision
  (ADR-0028). Which branches are reachable.
- **The item kinds drawn:** folders, playables (play / add / next), text,
  redirects; search (typed text - the keyboard is the user's); context
  menus; and what a streaming plugin adds - **measured on a server with one
  installed** first.

### Phases after the first public release

**Numbered consecutively, without letters, from 2026-10-13** (George:
*"Renumber then in a sequential consecutive way without letters in phases
moving forward from now on. You can add unique IDs to each to refer into other
docs rather than relying in the index which is prone to change during
development."*). Each has an **ID** (`ph-…`) that never changes; other
documents refer to a phase by its ID, and its number is only its place in the
order. A new phase takes the next number and an ID of its own. Closed phases
keep the numbers they had.

**The numbers follow the order** (George, 2026-12-07, restating the rule):
an open phase that comes after another carries a higher number, so that
whoever reads the roadmap never skips back. When the order changes, the open
phases are renumbered; a number a closed phase holds is never reused, and a
number left behind stays unused. Renumbered that day: Lyrion's own menus 33
→ 40 and Glass 36 → 41, after Phase 39; 33 and 36 are unused.

### Phase 14 — First use in two parts

**ID:** `ph-first-use` · added 2026-10-15, before MPD.

**Added 2026-10-15** (George: *"have 2 parts. One like now on first boot,
but only with the device specific things to make it work like WiFi,
display, audio, device name and clock, and then another part shown once the
player boots that covers customisations that will make the player
personalised to the user and be driven by questions"*; before MPD *"because
mpd will add another option of playing and indexing music ... for a person
who is just starting it might get too much"*). **ADR-0149**, proposed: part
1 on the phone asks only what the player needs to run; part 2, on the phone
once the player is on the home network (the panel shows a QR code to it),
asks how it will be used and ends in the downloads (ADR-0128's settling
screen).

**Closed 2026-10-19** (George: *"You can make the change"*, moving it to
Done): released in 1.1.0 (Testing) and 1.1.1 (Stable, with the fixes from
his four tests on sofapi; ADR-0149 decisions 42-45). Built from Claude
Design's hand-off on `ph-first-use`; ADR-0149 holds every decision. Against
the acceptance below: 1-4 were run by George on sofapi, part 1 after *Reset to
factory settings*, not on a freshly flashed card; 5 is checked in code and on
the stand-in, not on a headless player; 6 was compared with the design on a
phone, the 10.1" panel and, on renders only, the 1280x400 and 1480x320 bars.
Not built: the wide (tablet) layout of the phone page. Not run on a device:
a USB drive's folders in *Where is your music?*.

**Acceptance (draft):**

1. A new card's setup on the phone asks only Network, New or backup, Name,
   Time, Output, Screen and Review, over the setup network and over the
   cable.
2. Once on the home network, part 2 follows part 1 on the phone, and the
   panel shows a QR code to it; *Later* leaves with the defaults, and
   *Settings → Display → Personalise* runs it again.
3. *Only what is playing* keeps the Lyrion client running with no library
   navigation on the screen (its apps still play to the player);
   *I don't use Lyrion* turns the client off; a Lyrion server is found on
   the network or installed on the player; the services, the visualiser and
   the plugins chosen are on, and their downloads end part 2, on the panel
   and the phone.
4. A restored player and a player updated from 1.0.x are not shown part 2;
   a factory reset shows both parts.
5. A player without a screen is not asked the screen's questions.
6. Every new screen matches Claude Design's picture: part 2 on a phone; the
   QR and download screens on the 10.1" panel and the 11.9" and 7.9" bars.

### Phase 15 — A documented public API

**ID:** `ph-api` · added 2026-10-19. Was the Roadmap's Must
idea *Documented public API*; George put it before room correction
(2026-10-19), in the place MPD left (parked, below).

The core's API - 92 HTTP routes and the live state over WebSockets - written
up as one OpenAPI 3.1 file, kept honest by a test, and shown on GitHub and on
the player, where every route can be tried. **ADR-0152**, accepted; one point
open with George: which routes are promised to stay (*stable*) and which may
change (*internal*).

**Closed 2026-10-19** (George: *"the phase work we are about to close"*):
released in 1.2.0, Testing and Stable the same day, PR #77. Against the
acceptance below: 1 is `core/tests/test_openapi.py` (90 operations); 2 is the
`State` schema and `docs/tech/api.md`; 3 was tried in a browser on sofapi,
*Execute* included; 4 is live at gcarstoiu.github.io/gexis-player, built
from the `v1.2.0` tag (version 1.2.0, the player's own server left out); 5
is in Credits. The stability marks (32 stable, 58 internal) were confirmed
by George. The phase also carried his fixes from testing it on sofapi
(ADR-0149 decision 46, the Library's Lyrion switch, Navigation as one
choice, the Calm fallback, Settings' new order). Not done: a client written
against the file by someone else - Home Assistant (`ph-home-assistant`) will
be the first.

**Acceptance (draft):**

1. Every route the core registers is in the OpenAPI file with what it takes,
   what it answers and its errors, and a test fails when the two differ.
2. The live state's messages are described as JSON Schema, and the WebSocket
   channels in the technical guide.
3. With *API explorer* on (System, after Debug logs, off by default), the
   player shows its API at `/api` and every route can be tried against it;
   off, `/api` is not served.
4. A static page on GitHub shows the same file for each release.
5. Swagger UI's files ship with the player and are named in Credits with
   their licence.

### Phase 16 — A sound bar on optical, through a USB adapter

**ID:** `ph-optical` · numbered 16 on 2026-10-19 (19 from 2026-10-15, 18 from 2026-10-14, 17 from 2026-10-13; was 14a).

**Added 2026-10-11** (George: *"Add it as a phase after themes"*); **moved
up to follow the API on 2026-10-19** (George: *"Next topic will be to support
usb to optical as I just got my hands on an adapter"*). A
class-compliant USB-to-TOSLINK adapter is a USB sound card: the player already
lists it under *Output* as *Detected* (ADR-0117). What it lacks is a way to
keep within what the sound bar takes: the player sends each track at its own
rate, a 96 or 192 kHz file goes out at that rate, and many sound bars take only
44.1 and 48 kHz over optical - silence, with the player believing all is well.

**An ADR before anything is built.** It must settle:
- **A maximum sample rate per output** (48 or 96 kHz, say): above it the
  player converts down, so those tracks are no longer bit-perfect; 44.1 kHz
  stays untouched. A setting, proposed for ADR-0022's inventory first.
- **Volume**: Fixed (the sound bar's remote) or Software (the phone's
  slider); an adapter without a volume control offers only those.

**Closed 2026-10-20** (George: *"Merge and let's move forward"*), released in
1.3.0. **ADR-0155** (accepted) and **Finding 130**: a Realtek USB-to-optical
adapter into the SMSL's optical input, George listening. The adapter lacks
88.2 and 176.4 kHz; Squeezelite now converts only the rates a card lacks, up
to its highest (`-R -u vEX`); Plexamp converts by itself. Against the
acceptance below: 1 was met into a DAC, **not a sound bar** (none at hand);
2's maximum rate was not built (George: *"Not yet. We can check later"*) -
the adapter takes up to 192 kHz; 3 holds: 44.1 and 96 kHz went out untouched
(`hw_params`), heard. Not run on a device: the Fixed default (sofapi keeps a
stored Software), DSD through the adapter.

**Acceptance (draft):**

1. A USB-to-optical adapter plays to a sound bar over TOSLINK, chosen under
   *Output*, on hardware George has to hand.
2. A 24/96 and a 24/192 file play on a sound bar that takes only 48 kHz,
   converted, with the maximum set.
3. Tracks at or under the maximum stay bit-perfect, measured as Findings
   002 and 003 measured the DAC.

### Phase 17 — DSI screens

**ID:** `ph-dsi` · added 2026-10-19.

**Closed 2026-10-24** (George), merged into `next` for 1.5.0. Two screens
tested: the Hosyond 7" (found by the firmware as a Touch Display) and the
Waveshare 10.1" DSI-TOUCH-A on its 2-lane entry; four-lane models offered
only on a Pi 5 or a Compute Module (ADR-0158 D6). Criteria 1 and 2 dropped
by George (2026-10-23). The Waveshare's touch stopped reaching the page once
until the panel restarted; the day's watch on it was lost to a reboot of
bedroompi, so that stays as ADR-0158 records it: seen once, cause not
established.

**Started 2026-10-23** (George: *"Start phase 17"*), on the screen he has: a
Hosyond 7" DSI touch panel, 800 x 480, in bedroompi. ADR-0158 accepted the
same day (George's five decisions) and built on `ph-dsi`; on bedroompi the
panel, its 180° rotation, standby by the backlight and the brightness row
work (George at the panel), and so does touch at the four corners. George
decided on 2026-10-23 that criteria 1 (a freshly flashed card) and 2 (a
receiver or TV on HDMI beside the panel) will not be tested. Left: a second
DSI screen he has; if that leaves nothing open, the phase closes.

**Added 2026-10-19** (George: *"And then after this it will be dsi display
support, fit similar reasons"* - as with the optical adapter, a screen to
hand to test on). The player supports HDMI screens only today
(`docs/HARDWARE.md`: *DSI and DPI screens: not supported*). A DSI screen
plugs into the Pi's ribbon connector and leaves both HDMI ports free, for a
receiver, a sound bar or a TV.

**An ADR before anything is built.** It must settle:
- **Which screens**: the one George has first; the Raspberry Pi Touch
  Display (800 x 480) and Touch Display 2 (720 x 1280, portrait) as
  candidates. A DSI screen has no EDID: how the player knows which one is
  attached (the firmware's own detection or a device-tree overlay) without
  anyone editing the card. 67 of the 181 models in the player's screen list
  are DSI (the Roadmap's idea, 2026-10-18), each with its own overlay; this
  phase brings in the ones tested.
- **Orientation and size**: a panel that is portrait natively, turned to
  landscape; which of the UI's layouts (standard, bars) each size takes.
- **Touch**: the screen's own touch controller, following the rotation.
- **Brightness and standby**: a DSI panel's backlight can be set by the
  player, unlike most HDMI screens - whether display standby and a
  brightness setting use it (settings proposed for ADR-0022's inventory
  first).
- **Setup and Settings**: how *Screen* in setup and *Settings → Display*
  list a DSI screen beside the HDMI ports (ADR-0109, ADR-0141, ADR-0147),
  and which wins with an HDMI screen attached too.

**Acceptance (draft):**

1. The DSI screen George has shows the player and takes touch on a card
   flashed from the image, with nothing edited by hand.
2. With it attached, HDMI carries the sound to a receiver or sound bar, and
   *Settings → Display* names both.
3. Display standby turns its backlight off, and a touch or playback turns it
   back on.
4. `docs/HARDWARE.md` lists it as tested, saying what was and was not checked.

### Phase 18 — A Home Assistant dashboard on the screen

**ID:** `ph-ha-dashboard` · added 2026-10-21.

**Added 2026-10-21** (George: *"I need to be able to control devices from the
screen for a specific room. The dashboards are created in home assistant and
should be displayed on the screen on command or replacing the idle screen on a
schedule. During this time, playback is not affected and the dashboard stays
up until it's dismissed. Everything in the dashboard is actionable."*), a
small phase before room correction. Settled in
[ADR-0156](decisions/0156-home-assistant-dashboard-on-the-screen.md): one
dashboard per player, shown in the panel's own page; up from a button on the
panel and the phone, from Home Assistant through the API, or in place of the
idle screen at set times; dismissed by an edge tab. Not to be confused with
Phase 19 (`ph-home-assistant`), the player inside Home Assistant.

**Closed 2026-10-22** (George: *"Close phase 18 - ha works fine"*), released
in 1.4.0. ADR-0156 (accepted, decision 3 amended) and ADR-0157 (the phone as
input over the dashboard, amended), Finding 132. George checked it with his
own Home Assistant. Against the acceptance below, one change: by George's
decision of 2026-10-22 the visualiser **takes over** from the dashboard when
it is asked for or starts by its timeout, rather than leaving it in place
(criterion 4); the rest of criterion 4 stands.

**Acceptance (draft):**

1. With an address set, the dashboard button on the panel (the bar's tray;
   beside the visualiser elsewhere) and on the phone page puts the dashboard
   up full screen, and every control in it works by touch.
2. `POST /panel/dashboard/show` and `/hide` put it up and take it down, are in
   the OpenAPI file, and its state is on `/state`.
3. During its scheduled times it stands where the idle screen would; outside
   them the idle screen (or the idle page) is as before.
4. While it is up, music plays on, and track changes, the idle timeout, the
   visualiser's automatic start and the takeover animation leave it in place;
   the volume drawer still shows over it; display standby still darkens the
   screen and comes back to it.
5. The edge tab, the phone's button and the API dismiss it.
6. An address that does not answer, a refused frame or a login page each say
   what is wrong and how to get back - never a blank screen.
7. The manual says what Home Assistant needs (`use_x_frame_options`,
   signing in, a dashboard shaped for the screen), from a check against a
   real Home Assistant.

### Phase 19 — The player in Home Assistant

**ID:** `ph-home-assistant` · numbered 19 on 2026-10-24, moved before room correction (George); 21 from 2026-10-21 (20 from 2026-10-20, 19 from 2026-10-19, 17 from 2026-10-15, 16 from 2026-10-14, 15 from 2026-10-13; was 13g).

**Closed 2026-10-25** (George, after checking the D-pad on sofapi and the
card on his own Home Assistant), merged into `next` for 1.6.0. All seven
criteria met: 1 and 5 on George's Home Assistant, 2-4 in Docker (Finding
137), 6 (the D-pad, ADR-0161) on sofapi, 7 (the card, ADR-0163) in the
integration's 0.3.0 and 0.4.0. Not seen: the D-pad through Lyrion's own
menus with a server (Extended navigation), and artwork from Spotify through
Home Assistant. The TV remote over HDMI-CEC stays an idea for later.

**Added 2026-10-11** (George: *"Let's add the home assistant with the player
as a plugin as a separate phase before themes"*, after choosing the player
inside an existing Home Assistant over hosting Home Assistant on the player).
The player appears in the owner's own Home Assistant as a media player: what
plays, its artwork, volume, play and pause, next and previous, the source,
and the screen's standby (ADR-0135).

**Started 2026-10-24**, settled in
[ADR-0160](decisions/0160-the-player-in-home-assistant.md): an integration of
our own (`gexis`) in its own repository, `gcarstoiu/gexis-player-homeassistant`,
installed through HACS; found by `_gexis._tcp` or added by address; a media
player, plus *Screen*, *Dashboard* and *Visualiser* switches on a player with
a screen; `/player/status` gains `id` and `screen`. Tested against a Home
Assistant in Docker that hears nothing on the network.

**Acceptance (draft):**

1. A player on the network appears in Home Assistant without an address
   typed (seen on George's own Home Assistant, when he chooses).
2. Home Assistant shows what plays, with artwork, within two seconds of a
   change, and controls play, pause, next, previous and volume.
3. Nothing it does disturbs playback, measured as Phase 13e measured the
   Lyrion Server.
4. On a player with a screen, the *Screen*, *Dashboard* and *Visualiser*
   switches follow the player and work from Home Assistant.

**Criterion 1 seen 2026-10-25** on George's own Home Assistant: every player
found with no address typed, the controls working. His findings that day
(ADR-0160): the source shown, not chosen; *Home*, *Now playing* and
*Lyrics* as buttons; a D-pad for the panel; moving between players from a
dashboard. **Both stay in this phase** (George, 2026-10-25): the D-pad, in
both Simple and Extended navigation and later the TV remote's (HDMI-CEC)
too, and a dashboard card of our own - the switcher between players, the
D-pad and the quick actions - designed first in Claude Design and installed
through HACS. Each gets an ADR before it is built.

5. The source playing is shown and not offered as a choice; *Home*, *Now
   playing* and *Lyrics* open those screens from Home Assistant.
6. A D-pad moves through the panel - Home, the library in Simple and
   Extended navigation, Now Playing, Settings - and selects, with the
   focused item always visible; sent from Home Assistant.
7. A Gexis Player card on a dashboard moves between the players, shows
   what plays with its transport, and carries the D-pad and the quick
   actions; built from George's design.

**Criteria 6 and 7 built 2026-10-25** from George's design (ADR-0161,
ADR-0163): the D-pad on `ph-home-assistant`, the remote and the card in the
integration's 0.3.0 (released the same day); checked with mocked data, on
sofapi as a preview, waiting for George's check.

### Phase 20 — A simple equaliser

**ID:** `ph-equaliser` · added 2026-10-25 as 20, before room correction (George).

**Closed 2026-10-27** (George, promoting 1.7.0 to Stable), in 1.7.0.
Criteria 1 (a preset or the bands from the phone, heard without stopping)
and 4 (no clipping, the headroom by the curve, ADR-0162 D3) seen by George on
a test player and in Finding 138's silent measurement; 3 (off is
bit-perfect) by design (D5); 2 and 5 in part - every source through it and
the visualiser working (the float fix), its cost recorded (Finding 138). Not
measured: the delay through a card, players in sync, a rate change heard
through the amplifier (to-do `eq-measure`, left for a time George picks).

**Added 2026-10-25** (George, proposed the day before): an equaliser with a
few presets and a manual setup, running in CamillaDSP, before any room
correction. Room correction's hard part is the filter stage in the audio
path, not the measurement (Finding 124's pitfalls), and an equaliser needs
the same stage without a microphone, judged by ear. Phases 24 and 25 then
add measuring the room and designing filters, fed to this stage. It turns
the Roadmap's idea *A simple equaliser* (bass, treble and loudness, ahead of
room correction) into a phase.

**[ADR-0162](decisions/0162-a-simple-equaliser.md), proposed 2026-10-25**,
with George's product decisions the same day: ten bands at ±12 dB; genre
presets plus Vocal and Late night; up to ten of the owner's; the choice per
output; Settings and quick controls close to the music, drawn in Claude
Design first (`design/briefs/20-equaliser.md`); native DSD skips it. Its
technical decisions are confirmed by the phase's first measurement.

**Started 2026-10-25**, after 1.6.0's merge (George), on `ph-equaliser`; the
go-librespot 0.10.5 and Beszel 0.21.1 pins go with its preview (George).
**The first measurement's silent part, the same day**
([Finding 138](findings/138-the-equaliser-on-a-loopback-first-measurement.md)):
ten Peaking filters cost 2-5 % of a core and do not click when dragged
(CamillaDSP's GraphicEqualizer does); a change of rate is handled by letting
the loopback go at each stream's end and starting CamillaDSP at the next
stream's rate, which costs 12-24 ms of a stream's start. Left for the real
card: the delay, players in sync, the visualiser beside it, native DSD, and
George's ear on the edges and a dragged band.

**Built 2026-10-26** on `ph-equaliser` (George, 2026-10-25: the settings
confirmed, the design `design/source/20` handed over, implement with the
decisions left to Claude recorded for his confirmation, ADR-0162 *Built*;
the measurement through a card after the implementation): the core's
equaliser, its engine on the loopback and its routes; `gexis-camilladsp`
and `snd-aloop`; the editor on the panel, the bars and the phone and the
quick change in the drawer and both trays; the manual, FAQ, technical guide
and README. Next: a preview on a player, the measurement through its card,
and George's try. **2026-10-27** (George): the volume drawer's switch
without the box round it, as the phone's EQ sheet; on sofapi from 16:37
with Phase 21's preview. **In 1.7.0, on Testing** (2026-10-27, George: both
phases for testing, not yet Stable); the phase stays open for the
measurement.

**An ADR before anything is built.** It had to settle:
- **How simple**: bass and treble with loudness, a fixed 5- or 10-band
  equaliser, or bands set by hand (frequency, gain, width); the presets on
  top (for example Flat, Bass, Vocal, Late night).
- **Where it applies**: one per output (DAC, HDMI, optical) or one for the
  player; every source, or a choice of which.
- **The filter stage**, which Phases 24 and 25 reuse: CamillaDSP controlled
  from the core (pycamilladsp, Finding 124); how every source reaches it;
  what a change of sample rate between tracks does (a restart per rate, or a
  loopback with rate adjust); off as bit-perfect output; native DSD past it
  (CamillaDSP is PCM only); the three volume types (ADR-0144).
- **Headroom**: a boost needs the signal lowered first; how, and what that
  does with Fixed volume (optical to an external DAC).
- **The meters and the visualiser**: before or after the equaliser.

**Measured, not assumed:** what it costs a Pi 4 with the visualiser running;
the delay it adds, and whether players in sync through Lyrion stay in sync; a
gap or click at a change of sample rate.

**Acceptance (draft):**

1. From the phone, a preset is chosen or the bands are set by hand, and the
   change is heard without playback stopping.
2. Every source plays through it with no audible gap or dropout, a change of
   sample rate between tracks included, and the visualiser keeps working.
3. Off is bit-perfect as before.
4. No preset or setting within its limits clips the output.
5. Its cost on a Pi 4, its delay and its effect on players in sync are
   recorded as a finding.

### Phase 21 — The phone's quick actions and touchpad, redesigned

**ID:** `ph-phone-controls` · added 2026-10-26 as 21, after the equaliser (George).

**Closed 2026-10-27** (George, promoting 1.7.0 to Stable), in 1.7.0, the
remote's laptop background merged into `next` after it. Criteria 1-4, 6
and 7 checked from mocked data and on a test player through George's five
rounds of findings; 8, the Home Assistant card, in the integration's 0.5.0.
Not seen: mute with Fixed volume heard through an amplifier (5; ADR-0165
*Not verified*, native DSD).

**Added 2026-10-26** (George, before Phase 20 closes): a redesign of the
phone page's quick actions and its touch area, the touchpad. Room correction
and the phases after it move one place down.

**Started 2026-10-26** (George, the same day: build it while he tries Phase
20; two phases open), on `ph-phone-controls`, branched from `ph-equaliser`,
whose quick change it moves. The design: Claude Design's *phone remote*,
`design/source/21`. **[ADR-0164](decisions/0164-the-phone-remote.md),
accepted the same day**: one remote with a player picker and Remote /
Settings pages; for a player with a screen a touch area with a Touchpad /
D-pad switch, quick actions and the volume row; for one without, a large
cover and a seek bar. George's answers: the design followed, both pads as
drawn (the touchpad sends steps, so the pointer leaves the phone), the touch
sizes as drawn, repeat cycles as on the panel, the Home Assistant card
follows. Claude's decisions C1-C12 are for his confirmation.

**Built 2026-10-26** on `ph-phone-controls` (ADR-0164, *Built*): seeking in
the core, the panel's ring and scroll steps, the remote's two layouts and
its sheets, the mini player gone; checked from mocked data against the
design; the manual, FAQ, README and technical guide. C13 and C14 added for
George's confirmation. **Previewed on sofapi the same evening; George: Claude
Design got it wrong, fresh designs are coming.**

**Second design 2026-10-27** (George): `Phone Remote v3` replaces the
first. ADR-0164 revised from it: the Trackpad drives the panel's pointer
again, with ADR-0121's gestures and no feedback on the phone; the D-pad
drives the ring; no typing sheet, the phone's own keyboard; no shuffle or
repeat on the phone; the cover beside the title and the transport; Fixed
volume as the panel's locked row with mute. George's answers the same day:
mute with Fixed volume where the output has a control of its own
([ADR-0165](decisions/0165-mute-with-fixed-output.md), the panel too); on a
phone shorter than the drawing's 780 px the touch area gives way before the
page scrolls; the scroll strips follow the finger. Claude's C1-C13: all
confirmed by George the same day.
**Rebuilt the same day** on `ph-phone-controls`
(ADR-0164, *Built (2026-10-27)*), checked from mocked data against the
board, and **previewed on sofapi** from 12:44. **George's two findings the
same day**: the EQ sheet closes with a swipe down too, and Settings shows the
remote's background; both fixed and on sofapi from 14:22. **Two more**:
the remote fills a phone up to 480 px wide (C10 amended: a 427 px phone
showed strips at its edges that no dimming reached), and the touch area's
buttons and both switches look as the quick actions do; on sofapi from
14:57. **Then** (George, the same day): Settings' grey text over a bright
cover kept as it is; the EQ sheet's switch without the box round it, on
sofapi from 15:55. **And** Settings, all of it, on the modals' solid grey,
the whole screen while it shows (George; asked, the top bar included); on
sofapi from 16:15. The panel's volume drawer's switch follows the sheet's
(Phase 20's, merged in); on sofapi from 16:37. A chooser's dimming stays
below the top bar (George, asked). **In 1.7.0, on Testing** (2026-10-27,
George); the phase stays open for the Home Assistant card. **Then** (George,
the same day): on a laptop the background stays inside the centred column;
on sofapi from 18:21. The Home Assistant card started (George: now; the
D-pad alone in the touch area, the equaliser's switch and setting added to
the integration). **Built** the same day on the integration's
`card-remote` (0.5.0, ADR-0163 15-17, C1-C7 for George): checked from mocked
entities and in the throwaway Home Assistant; released after George's look.

**Before it** the mini player at the bottom of the phone page
([ADR-0101](decisions/0101-a-mini-player-on-the-phone.md)) holds the track
with play/pause; the panel's row, *Screen off* in its heading and a round
button each for Home, Playing, Lyrics, Meters, Room and Idle; the volume
slider; and from Phase 20 the *EQ* button beside it. Swiped up, it opens the
touchpad between the track and the row
([ADR-0121](decisions/0121-the-phone-as-the-panel-s-touchpad-and-keyboard.md)):
half the phone's height, a tap outside it only closing it, its gestures, and
the phone's keyboard for a text field on the panel.

**The ADR had to settle**, amending ADR-0101 and ADR-0121 where it changes
them:
- **The quick actions**: which the phone offers, Phase 20's equaliser
  included, how they are laid out and what each shows of the panel.
- **The touchpad**: how it opens and closes, its size, and its place beside
  the quick actions and the volume.
- **The Home Assistant card**
  ([ADR-0163](decisions/0163-a-gexis-player-card-for-dashboards.md)), whose
  quick actions follow the phone's: whether it follows the redesign.

**Drawn in Claude Design first**, as the UI is here (*UI work*, above):
received 2026-10-26, `design/source/21`.

**Acceptance (draft):**

1. On a phone the remote opens on Remote for its player; the picker lists
   the players on the network and opens another's remote.
2. With a screen, the Trackpad moves the panel's pointer and taps, two
   fingers scroll and pinch, the strips scroll what is under the pointer,
   the D-pad moves the ring and presses, a text field brings up the phone's
   keyboard, and the corner buttons and quick actions show and change what
   the screen shows, standby included.
3. Without a screen, the cover, the transport and the seek bar work with
   Lyrion and Spotify; a renderer that cannot seek shows no knob.
4. The volume row sets the level, mutes and names the EQ setting; the EQ
   sheet switches the equaliser and changes its setting, and Edit opens it
   in Settings.
5. With Fixed volume, mute silences the output and unmute brings it back at
   full scale, from the phone and from the panel; on an output with no
   control of its own there is no mute.
6. On a phone shorter than 780 px nothing is cut off: the touch area gives
   way, then the page scrolls.
7. Settings works as before, without the mini player.
8. The Home Assistant card follows, in the integration's next release.

### Phase 22 — Multiroom for every source

**ID:** `ph-multiroom` · numbered 22 on 2026-10-27, moved before room correction with AirPlay 2 (George: room correction cannot be tried yet); added 2026-10-25 as 24, 25 from 2026-10-26.

**Closed 2026-11-16** (George, with 1.17.0 on Stable: every phase then in progress closed), in 1.10.0. Left, on the to-do list: the measurement session (at
192 kHz the bar lost sync over Wi-Fi), the Home Assistant integration's
join and unjoin (its `multiroom` branch), Lyrion-app grouping back and
forth with the player's.

**Added 2026-10-25** (George, with AirPlay 2). Spotify, AirPlay and Bluetooth
playing in sync on several players, as Lyrion's own playback already does.

**Started 2026-10-27** (George): its ADR first, the experience settled with
him by questions. **It must work for Plexamp and other source plugins as
well**, and leave Lyrion's own synchronisation working.

**An ADR before anything is built.** It must settle: how the players find
each other and which one leads; how they keep in sync; how a group is made
and undone from the phone and the panel.

**[ADR-0166](decisions/0166-multiroom-for-every-source.md), accepted
2026-10-27**, with George's answers the same day: one group made in Gexis,
Lyrion's own sync while it plays Lyrion and Snapcast for the rest; players
joined from the remote and the panel until undone; a source started on any
member plays on the whole group; each player its own volume and a group
slider; every member shows the group's Now Playing; as short a delay as
possible; the source's own rate; Home Assistant's join and unjoin. Claude's
C1-C6, confirmed by him the same day. The grouping is drawn in Claude
Design first: the brief is `design/briefs/22-multiroom.md`.

**Designed and built 2026-10-28.** Claude Design's export is
`design/source/22/` (George's picks 1a, 2a, 3a); George's answers that day:
Lyrion's syncs are Gexis groups (decision 10), the preview on all four test
players, Lyrion's test on a Lyrion server of Claude's. Finding 139 (the first
probe, guestpi) changed D1: a second loopback, a pipe per rate fed by
`arecord`, FLAC at 32 bits, the units the player's own and Debian's masked.
Built on `ph-multiroom` (core, UI on the phone, the panel and the bars, the
documents); preview 12 on sofapi, the bar, guestpi and bedroompi, with
George's findings fixed (a group that did not play; the group slider
jumping back, ADR-0166 B13; Spotify on the leader after Lyrion; a scroll
along a slider, ADR-0121 amended; a phone's stale socket after sleep; a
member's client left stopped by the round's chain rewrite; a source
restarted when the leader went alone after an undo; idle renderers left on
the old chain after a group's rewrite). The
integration's join and unjoin on its `multiroom` branch, for its release
after the player's. **Open:** the measurement (ADR-0166 *Measured before it
is called done*, with George by ear), and Lyrion's half on a test server,
which waits for George (the test players cannot reach one on the
development machine through its firewall, and a reverse tunnel was refused
by the session's safety check).

**Acceptance (draft):**

1. From the phone and the panel, players are joined into a group and the
   group undone; it survives a restart.
2. Spotify, Bluetooth, Plexamp and a plugin renderer play in sync on every
   player of a group; Lyrion through Lyrion's own sync, as before.
3. A source started on any member plays on the whole group.
4. Each player keeps its own volume; the group slider moves them together,
   keeping their balance; a Fixed player stays fixed.
5. Every member shows the group's Now Playing, its controls acting on the
   group.
6. A command is heard within the measured delay, with no dropout over an
   hour on the test players' Wi-Fi.
7. The source plays at its own rate; a change of rate costs a short gap
   only.
8. Home Assistant joins and unjoins players, in the integration's release
   after the player's.

### Phase 23 — AirPlay 2

**ID:** `ph-airplay` · numbered 23 on 2026-10-27, after multiroom and before room correction (George); added 2026-10-25 as 23; numbered 24 on 2026-10-26.

**Closed 2026-11-16** (George, with 1.17.0 on Stable: every phase then in progress closed), in every release since 1.9.0, on Stable from 1.10.0, still marked
*Limited testing*. Left: the test with an Apple device (to-do `ph23-test`),
then T1-T9 and the mark removed.

**Added 2026-10-25** (George moved the Must ideas, and internet radio
without Lyrion, into phases of their own after room correction). Play from
any iPhone, iPad or Mac, as a plugin like Plexamp (ADR-0016).

**An ADR before anything is built.** It must settle: which AirPlay 2
receiver; how it takes the output over and hands it back, as the other
sources do; what Now Playing and the phone show from it.

**Started 2026-10-28** (George: as a plugin, offered in first use).
[ADR-0167](decisions/0167-airplay-2-as-a-plugin.md): Shairport Sync and
NQPTP built by us, the adapter in `gcarstoiu/gexis-airplay`.

**Acceptance**

1. An iPhone, iPad or Mac plays to the player, which it lists under the
   player's name.
2. AirPlay takes the device from every other source, and each of them from
   AirPlay, as the sources do with one another.
3. Now Playing on the panel, the bars and the phone shows title, artist,
   album, cover and progress.
4. The Apple device's volume moves the player's; Fixed holds full level.
5. In a Gexis group AirPlay plays on the whole group; two players not
   grouped play together from AirPlay's own multiroom.
6. *Make it yours* offers AirPlay, on in every preset; Settings switches it.
7. *Legal and credits* carries both licences and Apple's trademark line; the
   public documents are current.
8. Measured: what it costs a Pi 4, playing and idle; an hour without a
   dropout on Wi-Fi.

### Phase 24 — Plugin catalogue

**ID:** `ph-plugin-catalogue` · numbered 24 on 2026-10-29, brought forward before room correction with themes (George: room correction still cannot be auditioned); added 2026-10-25 as 25; numbered 26 on 2026-10-26.

**Closed 2026-10-31** (George, promoting 1.10.0 to Stable), in 1.10.0, with
the fixes from his two tests that day. Criteria 1-6 checked from mocked data
and on a test player with the samples (ADR-0168, *The first listing on a
test player*), 7 in step 5 and with the store and the permissions; the CEC
plugin tried with a TV by George, then public and listed in catalogue serial
5 (ADR-0170, *Published and listed*). Not seen on a device: the store on a
bar (mocked only); a new player's setup writing its record, and Remove with
*Keep* off for one of ours (ADR-0169, *Built*).

**Added 2026-10-25** (George, with AirPlay 2). An index on GitHub that the
player lists, so a developer's plugin reaches users without waiting for a
release (ADR-0106: plugins installed and updated today come with the release
or as an uploaded file).

**An ADR before anything is built.** It must settle: the index's format and
how it is signed; what a plugin needs to be listed, and who checks it; how
the player lists, installs and updates from it.

**Started 2026-10-29** with its plan,
[ADR-0168](decisions/0168-a-plugin-catalogue.md), **accepted the same day**
(George: the seven questions as recommended - other authors' plugins listed,
George merges each listing, every version read, updates by a tap, withdrawn
and blocked, the notice, everywhere from the existing rows - and no setting).
In short: a public repository, `gcarstoiu/gexis-plugins`,
one file per plugin; listed by a pull request, checked (the upload's own
checks among them) and then read by a person; published as a signed index
with a key of its own; on the player, *More plugins* in Settings → Plugins
installs through the upload's checks and sandbox and offers listed updates.

**The plan, in order:**

1. **The catalogue repository**: the entry's schema, the checks on a pull
   request, the guide for authors, `publish.sh` and the catalogue key.
   **Done 2026-10-29**: `gcarstoiu/gexis-plugins`, public, GPL-3.0-or-later
   (ADR-0168, *Built*); the key the same evening (ADR-0168, *The catalogue
   key*).
2. **The core**: read and verify the index; install, update, withdraw and
   restore through `uploads`. **Built 2026-10-29** on `ph-plugin-catalogue`
   (ADR-0168, *Built: the player's side*); run on sofapi in step 4.
3. **The screens**: *More plugins* on the phone, the panel and the bars; the
   plugin's row (from the catalogue, an update, withdrawn). **Built
   2026-10-29** on `ph-plugin-catalogue`, checked from mocked data on all
   three (ADR-0168, *Built: the screens*); on sofapi's panel and a
   phone-sized remote in step 4.
4. **The first listing**: the sample plugins from a repository of their own,
   end to end. **Done 2026-10-30**: `gcarstoiu/gexis-sample-plugins`
   public; installed, updated, restored, withdrawn and blocked on sofapi,
   then both withdrawn (serial 4); the ADR's measurements done; three things
   found and fixed, and the signature named by the serial (George) (ADR-0168,
   *The first listing on a test player*). Steps 2 and 3's choices confirmed
   or changed by George on 2026-10-29 (ADR-0168, *Confirmed and changed*).
5. **The public documents**: the manual, the FAQ, the technical guide, the
   plugin manual (how to get listed), the README. **Done 2026-10-30** on
   `ph-plugin-catalogue`: the manual's Plugins section, a Plugins section in
   the FAQ, section 8 of *Writing a plugin*, the README's plugins, features
   and roadmap, and the technical guide; no screenshot changed (the
   Settings ones show other groups).
6. **One store for every plugin** (George, 2026-10-30): *Add plugins* lists
   ours and the catalogue's alike; the Plugins page what is added. Mock-ups
   approved and [ADR-0169](decisions/0169-one-store-for-every-plugin.md)
   accepted the same day; **built** the same day and tried on sofapi, the
   documents with it (ADR-0169, *Built*).
7. **Plugins that ask for more** (George, 2026-10-30):
   [ADR-0170](decisions/0170-plugins-that-ask-for-more.md) accepted the same
   day - `cec`, `gpio` and `usb`, granted as declared and asked for; **the
   CEC plugin** as the first, tried by hand once George has a test player on
   a TV. With it, apart: a plugin on `127.0.0.1` no longer passes for the
   panel (a fix branch, before 1.10.0). Permissions and the fix **built** the
   same day and tried on sofapi (ADR-0170, *Built*); the CEC plugin waits for
   the TV.
8. **A preview** on the test players, George's tests, then a release.

**Acceptance (draft, with the ADR)**

1. An author's plugin is listed by a pull request; the checks refuse an
   archive that differs from its checksum or that an upload would refuse.
2. The player lists the plugins that suit it, on the phone, the panel and
   the bars, and installs one with progress and Retry; it runs under the
   upload's sandbox.
3. A newer listed version is offered and installed; the previous one is kept
   for one step back.
4. A withdrawn plugin is marked; a blocked one is switched off, with the
   reason.
5. A bad signature, a lower serial or a changed archive installs nothing.
6. After a restore, a plugin from the catalogue is installed from it again.
7. The public documents are current, the plugin manual with how to get
   listed.

### Phase 25 — Themes

**ID:** `ph-themes` · numbered 25 on 2026-10-29, brought forward before room correction with the plugin catalogue (George); 28 from 2026-10-26 (27 from 2026-10-25, 23 earlier that day, 22 from 2026-10-21, 21 from 2026-10-20, 20 from 2026-10-19, 18 from 2026-10-15, 17 from 2026-10-14, 16 from 2026-10-13; was 14).

**Closed 2026-11-02** (George, with Phase 26), in 1.11.0, with the idle
screen kept as it was in every theme (his look on sofapi); criteria 1-4 met
(ADR-0171, *Built*).

**Started 2026-11-01** (George), on `ph-themes` from `next`, with Claude
Design's handover of 2026-10-29 unpacked over `design/`;
[ADR-0171](decisions/0171-themes.md) accepted the same day (George: six
themes built in, one per player, the row in Display with Deep Teal the
default; criterion 2's *Faded 80s* and *Graphite* went with it).

**Cut out of Phase 10 on 2026-09-25** (George): *"Themes to be cut out and have
its own phase at the end of the current list."* It was that phase's criterion
4, beside the plugin contract, and it has nothing to do with one: the contract
is about processes and a theme is a set of values.

**A decision is owed before anything is built.**
[ADR-0016](decisions/0016-plugins-as-separate-processes.md) says plugins are
**separate processes** and lists themes among the things plugins provide.
**A theme has no process.** It is `ui/src/styles/tokens.css` — roughly forty
CSS custom properties on `:root`, every value of which "appears in the design
rather than being invented". So either ADR-0016 is amended, or "plugin" gains
a class that ships data and never runs. Nothing here should be built until
that is settled.

**Acceptance**

1. **The decision above**, as an ADR.
2. **Theme engine.** The `theme` row already exists in ADR-0022's inventory,
   `surfaced: false`, offering **Deep Teal / Faded 80s / Graphite** — Deep Teal
   being what ships. Surfacing it is the visible half.
3. **A theme is a set of token overrides, not a second stylesheet.** The
   tokens file is the design's, copied rather than invented, and a theme that
   forked it would drift from the design on the next export
   (`docs/DEVELOPMENT.md`'s own rule: accuracy is checked against a picture).
4. **The visualiser is not themed by this.** PeppyMeter skins are ADR-0051's
   separate corpus with their own picker, and share no tokens with the panel.

### Phase 26 — Roon

**ID:** `ph-roon` · added 2026-11-01 as 26, right after themes (George).

**Closed 2026-11-02** (George: satisfied with Roon, released and closed
with nothing more measured), in 1.12.0. Criteria 1-3 and 5 met, 4 on sofapi
with a Roon Core; what was not measured, and one takeover left open, are in
ADR-0172, *Built*.

**Started 2026-11-01** (George), on `ph-roon` from `next`, while Phase 25's
preview waits for his look; [ADR-0172](decisions/0172-roon.md) accepted the
same day (Roon Bridge as a plugin, fetched from Roon Labs and kept current by
its own updates; through the player's output by a loopback; Now Playing by
Roon's extension).

**Added 2026-11-01** (George: a plugin for Roon, after themes). Roon plays to
devices of its own kinds; the player is none of them today. George tried
Roon to sofapi over AirPlay on 2026-10-30 and it did not play (his try,
he confirmed on 2026-11-01). The log shows five sessions in eight minutes:
Shairport Sync refused three whose sender asked for NTP timing (*can not
handle NTP streams*; its author has no plans for it, upstream issue 1407),
and all five were stopped by the group rule ADR-0166 fixed on 2026-10-31,
sofapi being in a group. **It plays since 1.10.0** (George, 2026-11-01):
refused AirPlay 2, Roon falls back to classic AirPlay at 44.1 kHz, 16 bits,
and with Roon's *Compatibility mode* goes there at once (ADR-0167, *Roon*).
This phase is Roon's own way in, bit-perfect and beyond 44.1 kHz.

**A decision is owed before anything is built**: which way into Roon - its
own endpoint software from Roon Labs, a certified device, or AirPlay - what
each allows us to ship or download and under which licence, and what the
player can show of what Roon plays.

**Acceptance**

1. **The decision above**, as an ADR, the licence of what is installed
   read and quoted.
2. **It plays through the player's output**, as every renderer does (the
   output chain, the equaliser, a group), and takes the device in turn.
3. **Now Playing** shows what Roon plays, as far as the way chosen tells
   the player.
4. **Tried with a Roon Core** on a test player before it is released.
5. The public documents are current.

### Phase 27 — Releases built on GitHub

**ID:** `ph-github-builds` · added 2026-11-02 as 27, before room correction
(George: building on the local machine has become troublesome); a *Should*
idea since 2026-10-18.

**Closed 2026-11-16** (George, with 1.17.0 on Stable: every phase then in progress closed), in 1.12.1, on Stable from 1.13.0. The card from
1.12.1's image (criterion 4) dropped by George 2026-11-21; R2D2's pi-gen
container, its work volume and the build images removed the same day
(decision 3).

**Added 2026-11-02.** The packages, the UI, the image and the release's
parts are built on GitHub's arm64 machines from the release tag, not on
R2D2. Signing stays on R2D2 (ADR-0105 decision 1). The proposal is
[ADR-0173](decisions/0173-releases-built-on-github.md): a trial build of
v1.12.0 first, then the release workflow; `publish.sh` downloads only what
it signs; what only R2D2 had (the downloads, earlier releases, the skin
packs) is read from GitHub.

**Acceptance**

1. **ADR-0173 accepted**, decisions 1-3 answered by George. *Met 2026-11-02:*
   previews too, the downloads mirrored in public, R2D2's build machinery
   removed after the first release built on GitHub.
2. **The trial**: v1.12.0 built on GitHub by hand, its OS packages and
   versions matching r1.12.0's or each difference explained,
   `verify-image.sh` passing, time and disk recorded in a Finding. *Met
   2026-11-02* ([Finding 140](findings/140-a-release-built-on-github-the-trial.md)):
   27 minutes, 33 GB at the peak, the OS packages identical.
3. **A release built on GitHub from its tag**, signed and published to
   Testing from R2D2 with nothing built there; the key never leaves R2D2.
   *Met 2026-11-03*: 1.12.1, Testing serial 64 (ADR-0173, *Built*).
4. **A test player updates to it** from Testing, and a card flashed from its
   image sets up. *Half met 2026-11-03*: sofapi updated itself to 1.12.1
   (with a reboot), dpkg clean, every unit running; the card is George's.
5. **With decision 1**, a preview built by the workflow installed on a test
   player. *Met 2026-11-03*: the four rebuilt packages, built by the
   workflow on the branch, on sofapi (George approved); a preview run by hand
   from `main` the same day.
6. **The documents**: `docs/tech/updates-and-releases.md` §4 and
   `docs/BUILD-TRAPS.md` describe the new way, the traps that no longer
   apply marked so. *Met 2026-11-03.*

### Phase 28 — Plexamp and Beszel as catalogue plugins

**ID:** `ph-catalogue-plugins` · added 2026-11-03 as 28, before room
correction (George). **On Stable with 1.13.0** (2026-11-06, George; Testing
from 2026-11-03); criterion 5 and first use on a fresh card still to be seen.

**Closed 2026-11-16** (George, with 1.17.0 on Stable: every phase then in progress closed), on Stable from 1.13.0. Left: ADR-0174's setup fix (part 2's
list) not built. Criterion 5 and first use on a fresh card dropped with the
card (George, 2026-11-21); Plexamp on 0.5.1 overtaken by 0.6.0.

**Added 2026-11-03** (George: Plexamp, and Beszel's agent and hub, out of the
player, as standalone plugins). Today they are plugins shipped with the
player: in the image, pinned by `gexis-player`, updated only by a player
release (ADR-0168: ours stay with the release). Plexamp's adapter alone has
had 13 releases, each reaching players only with a player release. Here they
become catalogue plugins, like TV remote: each in its own repository, listed
in the signed catalogue, installed when added and updated on their own.
[ADR-0174](decisions/0174-plexamp-and-beszel-from-the-catalogue.md) settles
how.

**Acceptance**

1. **ADR-0174 accepted.** *Met 2026-11-03*: decisions 1-3 (the plugin
   downloads Plexamp; carried over; setup offers it as today).
2. **Each in its own repository, released and listed** in the catalogue,
   checked and signed as TV remote was. *Met 2026-11-03*: `gexis-beszel`
   0.21.1-1 and `gexis-plexamp` 0.5.1 (gexis-plugins #13-#17), serial 8.
3. **Out of the image and the release**: the image holds none of them and
   `gexis-player` no longer pins them; what they need from Debian stays.
   *Met 2026-11-03*: 1.13.0, `verify-image.sh` all checks passed.
4. **A player using one keeps it** through the update that removes it from
   the release: the catalogue's version installed for it, its settings and
   sign-in kept, playing or reporting as before. *Met 2026-11-03* on sofapi:
   Beszel reporting to its hub, Plexamp signed in, played and taken over by
   George.
5. **A player not using them sees no change** except where they are offered:
   *Add plugins* lists them from the catalogue, first use as it does today.
   *To be seen on Testing*: a card from 1.12.1 set up without them, updated,
   then reset for first use offering Plexamp.
6. **Tried on a test player before the release**; the public documents
   current. *Met 2026-11-03*: previewed on sofapi; README, manual, FAQ,
   technical guide and plugin manual updated.

### Phase 29 — Room correction for the bass, with a USB microphone

**Closed 2026-11-16** (George, with 1.17.0 on Stable: every phase then in progress closed), on Stable from 1.16.1. Not measured: the level against a meter, two
sweeps' agreement at 60 dB. Measured 2026-11-21
([Finding 156](findings/156-room-correction-stage-cost-bit-exact-and-read-back.md)):
the stage's cost, the cuts read back from the live CamillaDSP (all matching),
and the A/B - bit-exact with the filters at 0 dB, level-matched (not
bit-exact) where a *Full range* correction boosts.
Two sweeps' agreement measured 2026-11-23 at 48 dB, the noisier case:
0.1-0.5 dB where judged ([Finding 158](findings/158-room-measurement-five-positions-on-sofapi.md)).

**Started 2026-11-03** (George), on `ph-room-correction`;
[ADR-0175](decisions/0175-room-correction-for-the-bass.md) accepted the same
day: cuts only below 250 Hz towards a gentle bass rise, in the equaliser's
stage; five positions (three from 2026-11-05, George), measured again
after; the UMIK-1, its calibration downloaded by the serial (given from the
phone since 2026-11-05). The phone's flow settled with George from a
mock-up on 2026-11-04; design first: the brief is
`design/briefs/29-room-correction.md`. **On Testing with 1.14.0**
(2026-11-06, George), **on Stable with 1.16.1** (2026-11-10, George); the
acceptance below still to be seen on a player.

**ID:** `ph-room-correction` · numbered 29 on 2026-11-03, after Plexamp and Beszel to the catalogue (George); numbered 28 on 2026-11-02, after releases built on GitHub (George); numbered 27 on 2026-11-01, after the Roon plugin (George); numbered 26 on 2026-10-29, after the plugin catalogue and themes (George: it still cannot be auditioned); numbered 24 on 2026-10-27, after multiroom and AirPlay 2 (George: no room correction can be tried yet); numbered 22 on 2026-10-26; 21 from 2026-10-25, 20 from 2026-10-24, 19 from 2026-10-21 (18 from 2026-10-19, 16 from 2026-10-15, 15 from 2026-10-14).
**Since 2026-10-25** it builds on Phase 20's filter stage (`ph-equaliser`):
where the filter runs and what it changes are settled there, and this ADR
starts from them.
**Split 2026-10-20** (George: room correction in two - the bass first, the
full range after; *"yes - let's do it like that"*): this phase is **the bass**,
below the room's Schroeder frequency (about 200-300 Hz in a living room),
where its modes do most harm and correction gains most. **Several positions
around the listening seat, averaged** (3-5 within about half a metre of the
head): below that frequency the response changes most from place to place,
so one position would fit the microphone's spot and miss the listener's head.
Mostly cuts, no deep boosts into nulls. The full range, with more positions
and a target curve, is Phase 30 (`ph-room-correction-full`). Finding 124's
first tier.

**Added 2026-10-14** (George: *"let's add another phase about room
correction using usb microphone after phase 14"*). The player measures the
room it plays in, through a USB measurement microphone placed where the
listener sits, and corrects what the room does to the sound: the player
plays test signals through its own output, records them, works out a
correction filter and applies it to everything it plays.

**An ADR before anything is built.** It must settle:
- **The microphone**: which USB measurement microphones are supported, and
  their per-unit calibration files (for example the miniDSP UMIK-1's) - how
  one is supplied and checked.
- **The measurement**: the test signal (log sweeps), how many listening
  positions, where it is started and followed (the phone, the panel, or
  both), and what the owner sees while it runs.
- **The correction**: what is corrected (the bass only, where rooms do most
  harm, or the whole range), towards which target curve, and with what
  limits (no deep boosts into a room's nulls).
- **Where the filter runs**: a convolution or EQ stage in the audio chain
  (for example CamillaDSP), at which sample rates, and what it costs a Pi 4
  measured against the meter and the rest of the chain.
- **What it changes**: a corrected output is no longer bit-perfect, and the
  volume types (Hardware, Software, Fixed; ADR-0144) and native DSD have to
  be reconciled with it; every source passes through it, or a choice of
  which.
- **One correction per output**, on and off from Settings, and an A/B to
  hear the difference; with Phase 15's multichannel, one per channel.

**Research done 2026-10-14**:
[Finding 124](findings/124-room-correction-what-open-source-offers.md) -
what Dirac Live does, the open-source pieces (CamillaDSP to run the filters,
our own measurement on pyfar, DRC-FIR for a Dirac-like design; no project
does Dirac's multi-position mixed-phase design end to end), the pitfalls on a
Pi, and the microphones (miniDSP UMIK-1 first).

**Acceptance (draft):**

1. With a supported microphone plugged in, a measurement started from the
   phone completes and shows the room's response before and after.
2. Below the bass limit, the response averaged over the positions measured
   is measurably closer to the target than uncorrected, and no position is
   measurably worse, recorded as a finding.
3. Correction on and off can be switched without a restart, and off is
   bit-perfect as before.
4. Every source plays through the correction with no audible gap or
   dropout, and the visualiser keeps working.

### Phase 30 — Room correction for the full range

**ID:** `ph-room-correction-full` · numbered 30 on 2026-11-03, after Plexamp and Beszel to the catalogue (George); numbered 29 on 2026-11-02, after releases built on GitHub (George); numbered 28 on 2026-11-01, after the Roon plugin (George); numbered 27 on 2026-10-29, with Phase 26; numbered 25 on 2026-10-27, after multiroom and AirPlay 2 (George: no room correction can be tried yet); added 2026-10-20 as 19, split from `ph-room-correction`; numbered 20 on 2026-10-21, 21 on 2026-10-24, 22 on 2026-10-25, 23 on 2026-10-26.

**Closed 2026-11-16** (George, with 1.17.0 on Stable: every phase then in progress closed), on Stable from 1.16.1, Full range still marked *Limited
testing*. Left: George's run at the full range; acceptance 2 as a finding
from a run checked at Full range. The stage's cost at 44.1/96/192 kHz:
[Finding 156](findings/156-room-correction-stage-cost-bit-exact-and-read-back.md)
(2026-11-21). Phase 34 next for room correction.
Acceptance 2 measured 2026-11-23 on a five-position run checked at Full
range ([Finding 158](findings/158-room-measurement-five-positions-on-sofapi.md)):
each speaker's average closer (rms 1.57 to 0.77 and 1.47 to 0.84 dB), every
place closer in rms; not every place point by point, at 906 Hz for the head
and at 7.8-7.9 kHz where a placement by eye moves the reading by about
1 dB - carried into Phase 37.

**Added 2026-10-20** (George, splitting room correction in two). After the
bass (Phase 29, `ph-room-correction`): correction above the Schroeder
frequency, from **more positions across the listening area**, towards a
target curve, and gentle - above the bass what is heard is mostly the
speakers and their reflections, which the ear blends, and a correction of
one point's response makes every other point worse. Later, the time-domain
part Dirac adds (mixed-phase, multi-position design; Finding 124's second
tier: DRC-FIR first, then our own design after the Dirac paper and Carini).

**Grouped players** (George, 2026-11-07): the full-range correction does not
support synced playing in a group - too many variables for what is likely a
minority use. **Changed the same day** (George), once the time-domain part
was split off: correcting the level adds no delay, like the bass's cuts, so
it works in a group as the bass correction does.

**Research started 2026-11-07** (George), before the ADR: what correcting
above the bass is worth and how, the positions, and the time-domain part
with its cost. Desk research done the same day:
[Finding 141](findings/141-room-correction-above-the-bass-what-is-known.md).

**The level and the timing kept apart** (George, 2026-11-07, after Finding
141): this phase corrects the level only. The time-domain part is Phase 34
(`ph-room-correction-time`), which may end without being built.

**Decided before the ADR** (George, 2026-11-07, on Finding 141; Claude's
recommendations unless marked):
- **The seat**: the main seat, from Phase 29's three positions with the sweeps
  extended to 20 kHz - over the whole sofa from more fixed positions, and over
  a microphone moved along it. This replaces the plan's *more positions across
  the listening area* (2026-10-20).
- **How far up**: the whole range, to 20 kHz (George, over about 5 kHz, which
  Claude recommended, and over about 1 kHz).
- **The target above the bass**: the speaker's own slope in the room - broad
  bumps and dips taken out, the slope kept - over a fixed fall of about 1 dB
  per octave and over a tilt the owner sets.
- **How strong**: at most 3 dB up or down, broad filters only - over cuts only
  and over 6 dB.
- **Bass or full range**: the owner can keep the bass correction alone; one
  switch as now, and a choice of how far it reaches.
- **It starts at the full range** after a new measurement; a measurement
  from before this phase stays at the bass until the room is measured again.
- **A measurement of George's room over the full range before the ADR**: the
  three positions and three more around the head, to see whether three are
  enough; at 60 dB.
- **Settings** for ADR-0022's inventory, appended with the ADR (George
  confirmed): [N] Bass or Full range for each output; [H] up to 20 kHz;
  [H] at most 3 dB up or down above the bass; [H] the speaker's own slope as
  the target above the bass; [H] the same three positions.

The brief for Claude Design: `design/briefs/30-room-correction-full.md`
(2026-11-07).

**The design** (Claude Design, 2026-11-08, `design/source/30/`; George's
picks 1a, 1d, 1g and 1l), and George's answers on it the same day:
- **The measurement first**, as decided on 2026-11-07: a preview with the
  sweeps to 20 kHz, the curves and the calibration kept that far, the
  correction still the bass's; George measures at the three positions and at
  three more around the head; then the finding, the ADR and the rest of the
  build as drawn.
- **The sweeps' recordings kept for the analysis**, outside the repository,
  deleted once the ADR is accepted (George).
- **A calibration kept before this phase**, to 2 kHz only, is given again:
  *Choose its file again* · *Needed now for the full range.* (George, over a
  longer line saying why).
- **The design's new words as drawn.**

**The measurement** (George, 2026-11-10, one run on sofapi with its check):
[Finding 144](findings/144-room-correction-above-the-bass-one-room-measured.md).
**Three positions kept** (George, the same day), without the three planned
around the head; whether more positions help is checked separately later,
probably with Phase 34.

**An ADR before anything is built.** It must settle what is not decided
above: the filters and their smoothing, how the two ranges join, and what it
costs a Pi 4 beside Phase 29's filter.
[ADR-0177](decisions/0177-room-correction-for-the-full-range.md), proposed
2026-11-10; George asked for the build to go ahead on its recommendations the
same day, and accepted it the same day (decisions 1-4 as recommended: the
bass's level from the line, nothing corrected above 14 kHz, one level for
Bass, Full range and Without, the times). Built the same day, and **on Testing with 1.16.0** (2026-11-10, serial
68) at George's word, before his own run at the full range; **on Stable with
1.16.1** the same evening (George), Full range marked *Limited testing*.

**Acceptance (draft):**

1. A measurement at the listening seat completes from the phone and shows
   the response before and after, per position and averaged.
2. The averaged response is measurably closer to the target than without,
   and no position is measurably worse - recorded as a finding.
3. It builds on Phase 29's correction: on and off, A/B, one per output.

### Phase 31 — Internet radio without Lyrion

**ID:** `ph-radio` · numbered 31 on 2026-11-03, after Plexamp and Beszel to the catalogue (George); numbered 30 on 2026-11-02, after releases built on GitHub (George); numbered 29 on 2026-11-01, after the Roon plugin (George); numbered 28 on 2026-10-29 (the plugin catalogue and themes brought forward); added 2026-10-25 as 26; numbered 27 on 2026-10-26.

**Closed 2026-11-16** (George, with 1.17.0 on Stable: every phase then in progress closed), in 1.17.0, on Stable the same day. Left: the Home Assistant
integration's release from its `radio` branch (acceptance 8).

**Added 2026-10-25** (George, with AirPlay 2; it was a Should idea). A radio
directory for players that only stream, with no Lyrion server: today the
library's Radio is Lyrion's own directory.

**An ADR before anything is built.** It must settle: which directory; how a
station plays and shows on Now Playing; favourites; how it sits beside
Lyrion's Radio on a player that has both.

**Started 2026-11-13**:
[ADR-0180](decisions/0180-internet-radio-without-lyrion.md) accepted
(George: decisions 1-7 as recommended, 8 as (b)). radio-browser.info, read
by the core; mpv as the engine, measured on sofapi before it is built on;
one Radio screen with Lyrion's radio inside it; with Lyrion off the waiting
screen gains Radio; the player's own favourites; the phone and Home
Assistant in this phase. Settings in ADR-0022. The brief for Claude Design:
[`design/briefs/31-radio.md`](../design/briefs/31-radio.md).

**The engine measured 2026-11-13**
([Finding 146](findings/146-mpv-as-the-radio-engine-on-a-pi-4.md)): mpv
confirmed, at 3-6 % of a core; its reconnect on and a 5 s network timeout,
the watchdog for the rest.

**The core built 2026-11-14** on `ph-radio` (ADR-0180 step 4, its choices
in the ADR's *The core, built* section): the directory client, the
favourites, mpv as `gexis-radio.service`, the `/stations` routes, the two
settings rows, the unit and mpv in the packages; tests against a fake
directory and a fake mpv that fail as the real ones did, and a check
against a real mpv with a silent output. **The screens built 2026-11-14**
(panel, bars, phone, Settings, first use) from Claude Design's handover
(`design/source/31/`), and the public documents. **On a player 2026-11-14**
([Finding 147](findings/147-internet-radio-through-the-real-chain.md), sofapi
taken out of its group and put back): the stream's rate to the DAC, 22 kHz
raised to 48 with room correction running (acceptance 4 met), a cut recovered
and a station down stopped with the message (5 met), 4.8-7.0 % of a core
through the real chain (7 for George to read against Finding 146's silent
3-6 %), memory flat over an hour. **In 1.17.0, on Testing 2026-11-16**,
after George's regression pass (its two findings fixed). **Next:** the
Home Assistant integration's release (acceptance 8).

**Acceptance:**

1. With Lyrion off, a station found by country, genre or name plays from the
   panel and from the phone; Now Playing shows the station, and the title
   and artist when the stream sends them.
2. Favourites survive a restart and a backup restored, and play with the
   directory unreachable.
3. Another source takes the output and gives it back, and Radio plays in a
   group, as the other sources do.
4. The equaliser and room correction apply to every stream, one at 32 kHz
   included.
5. A stream cut mid-play recovers; one that stays down stops with a
   message.
6. With Lyrion on, Lyrion's radio opens from Radio and works as before.
7. The CPU it takes on a Pi 4: **7 % of a core or less, through the real
   chain** (restated by George 2026-11-14 after Finding 147, no more digging;
   it read *Finding 146's figures (3-6 % of a core) or better*, which were
   measured with a silent output). **Met** (Finding 147: 4.8-7.0 %).
8. In Home Assistant, a favourite plays from the player's sources and from
   the card, and the directory is browsed and searched from the media
   browser.

### Phase 32 — The library answers for itself

**ID:** `ph-library` · numbered 32 on 2026-11-03, after Plexamp and Beszel to the catalogue (George); numbered 31 on 2026-11-02, after releases built on GitHub (George); numbered 30 on 2026-11-01, after the Roon plugin (George); numbered 29 on 2026-10-26 (28 from 2026-10-25, 24 earlier that day, 23 from 2026-10-21, 22 from 2026-10-20, 21 from 2026-10-19, 20 from 2026-10-15, 19 from 2026-10-14, 18 from 2026-10-13; was 11a).

**Closed 2026-11-21** (George, with 1.18.1 promoted to Stable): its four
steps in 1.18.0, Plex's lyrics seen on screen on sofapi. Left: ADR-0184's
amendment (timed lyrics first, items 7-10) on `fix-lyrics-timed-first`, to
be previewed on sofapi after the room run and released after that.

**Started 2026-11-16** (George, after 1.17.0 on Stable):
[ADR-0184](decisions/0184-plex-information-through-plexamps-claim.md) proposed
for acceptance 1; George answered its decisions the same day: no second
sign-in - the Plexamp plugin lends Plexamp's claim (its token and the local
server it plays from) to the core, which keeps it in memory only; the row in
Sources beside Plexamp. **Accepted** the same day, when he confirmed that
Plex then answers only where Plexamp is installed and claimed, and the row
(*Information from Plex*, on, in ADR-0022).

**In 1.18.0** (George, 2026-11-18: to Testing with everything, the notes
approved): its four steps (covers; the artist; the artist's MusicBrainz id;
lyrics behind LRCLIB's) with gexis-plexamp 0.6.0 in the catalogue (serial
9, lowest release 1.18.0); Findings 149, 150, 152 and 153. **Plex's lyrics
seen on screen** (George, 2026-11-21, on sofapi): Plex's timed lyrics came a
few seconds after LRCLIB's plain ones; George decided timed lyrics come
first (ADR-0184 amended, items 7-10: plain words held back up to 10 s while
Plex may bring timed ones). Left: that change built and previewed; the phase
closes at his word.

**Added 2026-09-25 (George):** *"Let's introduce another phase … which should tackle the question of how we can we leverage the plexamp/Plex
server metadata that is available. Anything that can reduce the dependency on
internet providers is a good thing. They can be kept as fallbacks, not
removed."*

**Numbered `11a`, not 12.** Phase 7a set the precedent for a phase inserted
beside one that is finished, and renumbering 12, 13 and 14 for this would churn
every record that names them.

**The case is measured, not assumed**
([Finding 086](findings/086-what-the-plex-server-could-answer.md)). For the
**51.7 %** of looked-up artists that George's Plex server knows, it is more
complete than every internet provider we ask:

| what | the internet, today | Plex |
|---|---|---|
| Album cover | **50 %** | **100 %** — 3,908 of 3,908 |
| Artist picture | **61 %**, needs a key | **100 %** |
| Biography | **73 %** | **97 %** |
| Similar artists | **80 %** | 59 of the first 60 artists |

**One thing that is *not* the case for it**, written down so nobody argues it
later: **it is not faster.** The internet providers answered in ~110 ms, the
same as Plex on the LAN.

**And one correction already**, made the day after this phase was drafted
([Finding 086](findings/086-what-the-plex-server-could-answer.md)): this text
first said Plex had no timed lyrics and that LRCLIB therefore stayed regardless.
**George said otherwise and he was right** — 25 of 120 tracks carry `lrc`
streams with `[mm:ss.xx]` timestamps, the shape ADR-0040's synced strip already
consumes. **Popular tracks do remain ListenBrainz's**, 404 on that server.

**Acceptance**

1. **An ADR on where the Plex credential lives.** The core would be asking a
   Plex server for metadata about whatever is playing, **including tracks
   playing on LMS, Spotify or Bluetooth** — so this belongs in the core's
   provider chain, not in the Plexamp plugin, which only knows what Plexamp
   plays. But the only Plex token on this device belongs to that plugin, and
   the core reading a plugin's private files is the coupling
   [ADR-0016](decisions/0016-plugins-as-separate-processes.md) exists to
   prevent. **Decide before building**: a second credential in ADR-0022's
   inventory, a claim-token exchange the core performs itself, or something
   else.
2. **A Plex provider in the existing chain, ahead of the internet ones.**
   [ADR-0040](decisions/0040-enrichment-providers.md)'s merge is already
   field-by-field and first-wins — which is exactly *"kept as fallbacks, not
   removed"*, with no new architecture. Nothing is deleted and no provider is
   reordered relative to the others.
3. **Matching stated and measured.** 51.7 % is one folding rule over names. A
   real strategy — MusicBrainz ids where both sides carry them, names where they
   do not — must report its own hit rate on this library, and the number goes in
   a finding rather than in a hope.
4. **It degrades when the server is not there.** The Plex server is another
   machine; if it sleeps, every lookup must fall through to the internet
   providers at the cost of one timeout, not hang the enrichment path. **What
   that timeout is, measured.**
5. **Album covers first.** The single largest win and the cheapest to verify:
   the sweep that reports *"X of Y processed, Z found"* should improve, and by
   how much is the measurement that closes this criterion.
6. **Lyrics, and the question the survey could not answer.** Timed lyrics are
   in the library — **and `/library/streams/<id>` served one fetch and has
   returned 404 on every attempt since**, for `lrc` and `txt` alike and for the
   waveform endpoint too, while files, covers and metadata serve normally.
   Plexamp displays them, so there is a way. **Find it before building a
   provider**; a lyrics source that works once an evening is worse than none,
   because it would win the merge and then fail.
   - **Found, and rationed** ([Finding 153](findings/153-plex-lyrics-are-rationed.md)):
     Plexamp's request, about five lyrics per ten minutes for the whole
     server. **Plex behind LRCLIB** (George, 2026-11-18): asked only where
     LRCLIB has no lyrics or none timed, and only while lyrics are on screen
     (ADR-0184, fourth step).
7. **Decided in this phase, not before:** whether the three things Plex has and
   this project does not — **sonic similarity with distances**, **moods and
   styles**, and **ReplayGain** — are worth model changes, or are noted and left.
   They are not enrichment as ADR-0040 defines it, and one of them (ReplayGain)
   is an audio decision rather than a metadata one.
   - **Sonic similarity: noted and left** (George, 2026-11-17). It replaces
     no internet source, nothing here uses it, and Plexamp offers it for
     what it plays; a *Sounds like* row or a queue kept going by it were the
     choices not taken, either still possible later.
   - **Moods and styles: noted and left** (George, 2026-11-17). They replace
     no internet source, and the Artist tab already carries the library's
     own genres; Plex's styles beside them, or browsing by mood or style,
     were the choices not taken.
   - **ReplayGain: noted and left** (George, 2026-11-17). Levelling mostly
     turns loud albums down, so LMS would play quieter at the same setting -
     what ADR-0052 took out of Spotify at his word; the music stays as
     recorded. Album levelling as an option, off by default, and track
     levelling with it were the choices not taken. **Acceptance 7 decided.**

**Out of scope, and named:** Plex's `UltraBlurColors`, its album reviews, and
its own catalogue groupings (*Singles & EPs*, *Live Albums*, *Compilations*).
All are there; none is asked for by anything today.

### Phase 34 — Room correction in time

**ID:** `ph-room-correction-time` · added 2026-11-07 as 34, split from `ph-room-correction-full` (George).

**Closed 2026-11-21 without being built** (George, on
[Finding 155](findings/155-room-correction-in-time-what-research-shows.md),
the research done again in full). No published test shows an audible
benefit from correction in time over level-only correction from several
positions: every test in its favour was run by its developers against no
correction, and the controlled ones point the other way. The parts with
support - the speakers' delay and level, the bass's ringing shortened by
matched cuts - are done or in Phase 37 (ADR-0187 C6). Reopened only if a
published blind test of the time part shows a benefit.

**Added 2026-11-07** (George, after
[Finding 141](findings/141-room-correction-above-the-bass-what-is-known.md)).
The time-domain part of room correction is what Dirac adds beyond the level:
a mixed-phase design from several positions that corrects the timing of the
sound at the seat (Finding 124's second tier). It is kept apart from Phase
30, which corrects the level.

**It may end without being built** (George). Finding 141 found no listening
test that prefers it over level-only correction from several positions, and
found that corrections inverting a response in detail were rated below none.
Research comes first, and what it shows decides whether anything is built.

**More positions** (George, 2026-11-10): whether more than Phase 30's three
help, in sofapi's room and others, is checked separately, probably with this
phase. *Moved to Phase 37 (George, 2026-11-20): five positions, and a timing
mark on every sweep that also answers the clocks' drift below.*

**An ADR before anything is built**, if the research supports building. It
must settle:
- whether it is heard: a listening test of our own against Phase 30's
  correction;
- the design (DRC-FIR, OptiMIMO or our own) and its limit on pre-ringing;
- the drift between the microphone's clock and the DAC's;
- a filter for every sample rate, and its cost on a Pi 4;
- the delay it adds, and grouped players.

**Acceptance:** drafted with its ADR, if one is written.

### Phase 35 — A page from Home Assistant on the screen

**ID:** `ph-ha-page` · added 2026-11-07 as 35 (George).

**Closed 2026-11-16** (George, with 1.17.0 on Stable: every phase then in progress closed), on Stable from 1.16.1 with the integration's 0.6.0. Not yet on
a player: the heat take-down, a USB keyboard's key, one page replacing
another, the switch turned off while a page is up; acceptance 4 (192 kHz
with room correction).

**Added 2026-11-07** (George, asked from the Home Assistant side). Home
Assistant puts a page of its own on a player's screen for a while - live
cameras when the doorbell rings, for example - and takes it down again. Today
the only way is the dashboard (Phase 18, ADR-0156), which has one address in
Settings, so such a page would replace the owner's dashboard.

**What the repository shows** (2026-11-07):
- A plugin cannot do it: plugins add no API routes and no `/state` fields,
  and draw nothing on the panel (`docs/PLUGIN-CONTRACT.md`).
- The dashboard has most of the parts: the page framed in the panel, the
  check that Home Assistant allows framing, the login kept in the kiosk's
  profile, Back on a remote taking it down, the standby API.
- Missing: the address given in the call; a layer above the dashboard and
  the idle screen; the visualiser put back afterwards (the dashboard takes it
  down and nothing restores it); waking the screen, and standby again after.
- Live video on the panel is not measured: the kiosk's Chromium has no
  hardware video flags, and no finding covers video or WebRTC.

**Decided before the ADR** (George, 2026-11-07; Claude's recommendations):
- **In the player**, not as a plugin: a plugin would only pass the calls on
  to what the player has to build anyway.
- **Over everything**, as asked: the music, the idle screen, the dashboard
  and the visualiser, the music playing on. Hiding it returns to exactly what
  was there; a screen in standby wakes for it and goes back to standby.
- **Any touch closes it**, through a layer over the page as on the idle
  screen, and so does Back on any remote; Home Assistant sees it in `/state`.
- **A time limit**: given in the call, else 10 minutes.
- **A switch for each player, off by default** (Settings → Display); Home
  Assistant reads it and offers the screen only where it is on.
- **The Home Assistant integration** gets show and hide actions on the
  player's media_player and the page shown as state; this changes ADR-0160
  D3.
- **A measurement before the ADR**: a live camera page from Home Assistant on sofapi while
  music plays at 192 kHz with room correction; CPU, temperature and dropouts
  only, no screenshots (George allowed it).
- **Settings** for ADR-0022's inventory, appended with the ADR (George
  confirmed): [N] pages from Home Assistant, for each player, off by
  default; [H] 10 minutes when the call gives no limit.

**Measured 2026-11-07**
([Finding 142](findings/142-a-live-camera-page-on-the-panel-while-music-plays.md)):
one run, seven cameras for 5 minutes over music at 44.1 kHz on the plain
path - no 192 kHz music was to hand, and with room correction not measured
on sofapi George chose the plain path over the equaliser. No underrun at
the DAC, but half its margin; about 1.6 cores more; 74 °C and still rising;
H.264 decoded in software; 3-15 % of frames dropped and two streams nearly
stopped. No more runs (George).

**[ADR-0176](decisions/0176-a-page-from-home-assistant-on-the-screen.md)
accepted 2026-11-07** (George): `POST /panel/page/show` and `/hide`, the
page checked before it shows; `panel.page` in `/state` without the address;
a layer above the idle screen and the dashboard with no chrome; any touch or
D-pad key closes it; a person's request wins and the clock's waits; taken
down at 80 °C or throttling; at most 60 minutes a call; two actions and a
binary sensor in the integration (ADR-0160 D3 amended). The settings are in
ADR-0022.

**Amended 2026-11-07** (George, from the Home Assistant side: a doorbell
cannot wait for Home Assistant to load): one page kept loaded and hidden, so
a show of it only reveals it - in 1.15.0, its address from Home Assistant
(`gexis.preload_page`). Measured first
([Finding 143](findings/143-a-home-assistant-page-kept-loaded-and-hidden.md)):
about 60-90 MB, no processor that could be measured, nothing drawn while
hidden, and the page still reads itself as visible. K1-K8 accepted as
proposed; *Page kept loaded* [N] in ADR-0022.

**Tested 2026-11-08** (George, on sofapi): over the idle screen, now playing,
the visualiser and the dashboard; closed by a touch, a D-pad key and its
limit; standby woken and put back; a phone's request winning; the kept page
shown at once. Two fixes came of it (what was under the page goes up before
the page goes). **On Testing with 1.15.0** (2026-11-08, George; release PR
#97), with the integration's 0.6.0; **on Stable with 1.16.1** (2026-11-10,
George). Not yet seen on a player: the heat
take-down, a USB keyboard's key, one page replacing another, the switch
turned off while a page is up; acceptance 4 (192 kHz with room correction)
not measured.

**Acceptance (draft):**

1. Home Assistant shows a page on a player with the switch on, over whatever
   is there, the music playing on; a screen in standby wakes for it.
2. A touch, Back, the time limit or Home Assistant takes it down; the panel
   returns to what it showed, standby included, and Home Assistant sees it.
3. With the switch off the player refuses, and Home Assistant offers nothing.
4. Live cameras while music plays at 192 kHz with room correction: no
   dropouts - recorded as a finding.

### Phase 37 — Room measurement reworked

**ID:** `ph-room-measurement` · added 2026-11-20 as 37 (George).

**Closed 2026-12-07** (George, with 1.20.0 on Stable, serial 21; Testing
serial 80, PR #116): acceptance 5's two sessions moved to a phase of their
own, Phase 39, next after this one, and acceptance 2 met (George,
2026-12-06); every criterion met or moved.

**Paused 2026-12-01** (George: Phase 38 first, at the highest priority).
Where it stopped: everything below built on `ph-room-measurement` and on
sofapi as a preview; acceptance 3 met, 1 in part, 2 noted, 4 and 5 open.
To pick it up: George's fourth run (acceptance 4, the first with D11), then
acceptance 5's two sessions (prepared in `~/projects/scratch/ph37/acc5/`),
then the release (drafts in `~/projects/scratch/ph37/release/`). The branch
and its worktree stay as they are.

**Started 2026-11-20** (George, after desk research on how room correction
is done, and a strategy marked point by point as decided, measured or new):
[ADR-0187](decisions/0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md)
accepted the same day (George approved Claude's choices C1-C10), with his
decisions:
- a setup check of its own before the measurement - left and right,
  polarity, the distance's difference and now the level, matched in full;
- five positions around the head, varied in height and depth;
- a timing mark on every sweep, so the player adds the two speakers up
  itself; the together sweeps go once that is proven on sofapi;
- the head counting more, by a weight tried on sofapi first;
- cuts only in the bass, confirmed; the bass's ringing checked; the dips it
  leaves explained.

What stands from Phases 29-30 is listed in the ADR. The correction in time
stays Phase 34 (closed 2026-11-21 without being built, Finding 155).

**Order:** on sofapi first, measured before anything ships - finer detail
in the bass, the head's weight, the ringing - then the setup check, then the
timing mark proven, then five positions with it. Each with a preview on
sofapi before release.

**Measured 2026-11-23** ([Finding 158](findings/158-room-measurement-five-positions-on-sofapi.md),
George's run on the research build, 48 dB at the seat, positions 2 and 3
at ear height rather than 15 cm up and down): the head's weight
kept at half, the finer bass detail kept with it; the ringing quieter with
every design, the level at fixed times to be shown rather than the decay
time alone; the level read in 6 ms; ADR-0185's limits kept, C8 not needed.
Above the bass, every place closer on average, but at 7.8-7.9 kHz a
microphone placed again by eye reads about 1 dB differently: open for the
next run, at 60 dB.

**George's notes from the run** (2026-11-23), for the build:
- the distance step's short sweeps light the speaker they come from, as the
  measuring sweeps do;
- the check said *sweep 3 of 2* and *4 of 2*: it takes four (ADR-0185 C3,
  3 dB lower), so the count says four;
- the drawing of where the microphone goes is redone for five positions
  with height - three mock-ups first; George chose C (2026-11-23): the
  view from above, each position's height on it, a height scale beside;
- each position's curve on the charts behind a switch, off by default: with
  all of them the charts are too busy.

**Built on `ph-room-measurement`** (2026-11-23): five positions, the head's
weight and the finer bass detail, George's four notes (the drawing as C), the timing mark
before every sweep (C4) and the distance step's lead of silence (C2). **D4's
proof** runs on a second research build (`ph37-research-2`: that branch with
the keeper, each sweep's mark kept); in the made-up room the pair added by
its marks matches the pair played to 0.00 dB, and by the playbacks' own
starts misses by up to 18 dB.

**Measured again 2026-11-23** ([Finding 159](findings/159-room-measurement-timing-marks-on-sofapi.md),
George's run on research build 2, D3's heights, 52 dB at the seat): the
pair added by its marks matches the pair played from 30 Hz to 1.6 kHz as
closely as its repeats, and cuts the bass the same within 0.2 dB; from
2 kHz the pair played reads 1-3 dB under the added at every position, not
explained. **George decided** (2026-11-23) that D4's test counts in the
bass, where the pair is used: **the together sweeps go**, the check's head
keeping a played pair that logs the gap. Built on `ph-room-measurement`
the same day. The head's weight and the finer detail confirmed in the bass.
Above the bass, the check named places 3-5 worse: corrections at
0.7-1.9 kHz that follow the microphone's place, with or without the head's
weight. The level reading moved 0.9 dB with the head placed again.

**The chart and the speaker check, decided from mock-ups and built**
(2026-11-23, `ph-room-measurement`):
- **The chart:** each speaker's tab shows that speaker alone, in the bass
  too, with a line saying the bass is cut for both (ADR-0186 D5, George
  chose A); the *Both* tab is gone (D4).
- **The speaker check:** its own step, 3 of 5.
  - At the head, one set of whistles reads the distance, the wiring and the
    level.
  - At position 2, left and right.
  - *Your speakers are ready* lists what was found and set (George chose
    A), with *Check again* or *Measure*.
  - A swap or a crossed wire waits for *Check again*.
- **The level match:** the louder speaker is turned down in full by a
  CamillaDSP `Gain` beside the delay (ADR-0187 D2, C2). In the made-up room
  only; not yet run on sofapi.

**The check on its own, the ringing and the dips, decided from mock-ups**
(George, 2026-11-23, a canvas of three ways each):
- **The speakers aligned on their own**
  ([ADR-0188](decisions/0188-speakers-aligned-on-their-own.md), A): a
  *Speakers* card with its own switch and *Check the speakers*, the delay
  and the level heard with room correction on or off; a check that moves
  them after a measurement says the correction no longer fits exactly.
- **The ringing as a small card** after the check (ADR-0187 D7, B).
- **A card per dip** on the correction, its cause and what may help
  (ADR-0187 D8, B).

Built the same day (`ph-room-measurement` d71d7110; tested in the made-up
room); the panel's and the bars' screens for the switch drawn for George
(ADR-0188 C6).

**Measured a third time 2026-11-25** ([Finding 160](findings/160-room-measurement-as-shipped-at-60-db-on-sofapi.md),
George's run on the preview, 60 dB at the seat, kept): the bass's cuts as
before; 80-85 of 88 points judged; the check 12 min 50 s of 22 minutes;
the check found positions 2-4 about 2 dB further from the target.
**George decided the same day:** the check's results always kept, and the
check lower only where it must (ADR-0187, amended; built 01b0c582); the
check takes out a correction that makes the listening area worse (D11);
the positions drawn one move at a time (D10, F over C); a run short of
60 dB stops and asks (D12); the room page as three steps with a history to
go back to ([ADR-0189](decisions/0189-room-page-three-steps-history.md), B
and H2).

**Acceptance (draft):**

1. The setup check finds a swapped pair, a reversed speaker, the distance's
   and the level's difference, and the measurement starts with the delay
   and the level set. *Built and tested in the made-up room. On sofapi
   (Finding 160) the distance's and the level's difference found and set,
   left and right found the right way round. **Met** (George, 2026-12-04):
   a swapped pair and a reversed speaker are left untried on sofapi, the
   made-up room's tests counting for them.*
2. Five positions take about as long to sweep as three do today.
   *Finding 160: five positions 7 min 37 s, 20 sweeps; three not timed
   alongside. **Met** (George, 2026-12-06): five positions take 20 sweeps
   (7 min 37 s, and 8 min 45 s in Finding 166), three took 23 on
   2026-11-19 (ADR-0185), each sweep now about 2.5 s longer for its
   timing mark.*
3. The pair added up by the player matches the pair played together at
   every position on sofapi, as closely as two repeated sweeps agree - in
   the bass, where it is used (George, 2026-11-23). *Met, Finding 159.*
4. Every change to the design is kept only where sofapi's check - its
   positions placed again by eye, as a user would - shows them closer to
   the target and none worse; recorded as a finding. *Open: in Finding 160
   positions 2-4 came out about 2 dB further above the bass; the check now
   takes out a correction that does that (ADR-0187 D11), first shown by
   George's next run. Not met as written on that run (2026-12-04,
   [Finding 166](findings/166-room-measurement-fourth-run-d11-takes-nothing-out.md)):
   every correction brought the five places closer on average, so D11
   took nothing out, but two places came out 1.7 and 2.1 dB further.
   **George decided the same day (ADR-0192 D3) that the places' average
   counts, the head as half, over no place worse: met, Finding 166.***
5. **Required before the phase closes** (George, 2026-11-21: kept open, not
   dropped), each recorded as a finding:
   - *postponed (George, 2026-12-01: no meter at hand), now a Should among
     the Roadmap's ideas:* the level at the seat checked against a sound
     level meter, or a calibrator on the microphone (ADR-0175's open
     sensitivity reading);
   - the equaliser's measurement through sofapi's amplifier, left from
     Phase 20 (to-do `eq-measure`);
   - the multiroom measurement through the amplifiers, left from Phase 22
     (to-do `ph22-measure`).

   ***Moved to Phase 39** (George, 2026-12-06): the two measurements
   through the amplifiers become a phase of their own, next after this
   one; the meter stays a Should among the Roadmap's ideas.*

### Phase 38 — Spotify's own receiver

**ID:** `ph-soloist` · added 2026-12-01 as 38 (George).

**Closed 2026-12-07** (George): the core's part on Stable since 1.19.1, the
plugin's 0.1.8 in the catalogue (serial 13) for 1.20.0 and later. Of the
later steps, the hand-over to the phone was tried by George and worked; a
second account and P4 (an account Spotify refuses on go-librespot, playing
through Soloist) were not at hand and are not shown - P4 a watch item on
the to-do list, and nothing public claims it. The equaliser's stage's two
stops left as they are (Finding 164, ADR-0162) are GitHub issues #117
(Squeezelite's change of rate at once) and #118 (the restart at a seek of
any other source).

**Started 2026-12-01** (George, at the highest priority, Phase 37 paused),
after desk research on why moOde removed librespot: Spotify refuses, per
account, the old key request that librespot and go-librespot both use
("failed retrieving aes key with code 1"; go-librespot #279 closed as
Spotify-side, not planned, 2026-11-18). A refused account pairs, then skips
every track. New, long-unused and new family-plan accounts are refused now;
Spotify has named no date for the rest. Spotify Soloist (2026-08-13) is
Spotify's own Connect receiver for Linux: closed source, a per-user
developer key, builds that expire after 90 days, PipeWire or PulseAudio
only. George decided the same day to tell users now (README, FAQ, manual,
technical guide, the next release notes).

**Order:** a check on a Pi 4 first, recorded as a finding, before any ADR
or build: does the AArch64 build run and pair on Gexis's base; does a
private PipeWire pass 16- and 24-bit 44.1 kHz unchanged to the DAC; does an
account refused on go-librespot play through it; how the core would know it
plays and stop it. Then the ADR, with George's decisions on offering it
(beside go-librespot or instead), its 90-day update, a sound server in the
chain for this one source, and downloading it at install.

**sofapi, 2026-12-01:** 299 tracks loaded through go-librespot from 23
November to 1 December, none refused (counts only, at George's word).

**The check, 2026-12-01 (Finding 161):** Soloist 1.4.0.30 runs on sofapi
(about 5 % of a core, 110 MB), pairs once avahi announces it (its own mDNS
is not heard beside avahi), and hands lossless 16- and 24-bit audio
untouched to a private PipeWire. Normalisation is off only through each
account's prefs, and the app's volume has to reach the player's own
control. Its control and events are enough for the core. Not shown: an
account refused on go-librespot playing (none at hand). Still to do: a
second account and moving playback to the phone (George, later).

**Decided by George, 2026-12-01:** Soloist comes as a plugin that users
install themselves when Spotify through librespot stops working for them,
beside go-librespot rather than instead of it. Then, the same day
(**ADR-0190**, proposed): while on, it switches the player's own Spotify off
and takes the player's name; it keeps Soloist current itself; the key goes
in a masked settings row; crash reports to Spotify are a switch, off as it
comes. Claude's C1-C10 wait for George's approval; P1-P4 (PipeWire in the
sandbox, crash dumps stopped there, the key's failures, a refused account)
are proven before building.

**Built 2026-12-02** (George approved C1-C10 and asked for the build in full
without him, the choices brought to him at the end). P1-P3 proven on sofapi
(Finding 162; P4 open, no refused account at hand). The core's `replaces`
(C8) on branch `ph-soloist` with tests and the user documents; the plugin in
`~/projects/gexis-soloist` (local, not yet published), 0.1.1, run end to end
on sofapi through a preview of Phase 37 with C8. Found on the way: a handed
level has to be held against the level Spotify's servers restore (B8,
Lesson 99). **Waiting on George:** the choices made while building
(ADR-0190 B1-B13); trying it from his phone with his own key; then the
plugin's public repository and catalogue listing, and the core's release
(its number against Phase 37's 1.19.0).

**Tried by George 2026-12-02:** it works, but he heard a very short stutter
at every skip and seek. It was the group's (sofapi leads one), not the
plugin's, and go-librespot did it too: the feeder ended at every stop and
Snapcast's clients played the gap late (Finding 163, Lesson 100). Fixed on
`fix-group-seek` (ADR-0166 fixed 2026-12-02), a fix of its own for the next
release, and on sofapi in the preview for him to hear. He also saw sofapi
show the account's playback on another player, in silence: the plugin took
it for its own (ADR-0190 B14, fixed in plugin 0.1.2). George confirmed both
fixes on sofapi the same day; the group's is released in 1.18.3 (Testing,
2026-12-02).

**Validated by George 2026-12-02:** B1-B14 as built, and the plugin's two
settings (*Spotify key*, *Send crash reports to Spotify*, appended to
ADR-0022). The core's part (C8) goes out as **1.19.0**, ahead of Phase 37,
which moves to 1.20.0 (Claude's recommendation, George's word). Then the
plugin's public repository, its release and the catalogue listing.

### Phase 39 — The equaliser and multiroom through the amplifiers

**ID:** `ph-amp-measure` · added 2026-12-06 as 39 (George).

**Added 2026-12-06** (George): Phase 37's acceptance 5 taken out of it, so
that Phase 37 can be released and promoted, and made a phase of its own,
next after it. Two sessions with George present, each recorded as a
finding: the equaliser's measurement through sofapi's amplifier, left from
Phase 20 (to-do `eq-measure`), and multiroom's through the amplifiers, left
from Phase 22 (to-do `ph22-measure`). Nothing is built for it unless a
session finds something to fix.

Prepared in `~/projects/scratch/ph37/acc5/PLAN.md` (2026-11-29; the DSD
test file 2026-12-03): the scripts run on sofapi as root from the core's
venv, refuse while anything plays and go no higher than -12 dBFS; checked
on synthetic signals only. The players are sofapi and shelvespi, and the
radio may play for the hour (George, 2026-12-01).

**Acceptance (draft):**

1. **The equaliser through sofapi's amplifier**, a finding:
   - two players in a group stay together with the leader's equaliser on,
     and the delay its stage adds is measured, on and off;
   - a stream's start and end and a change of rate (44.1, 96 and 192 kHz)
     with the equaliser on, timed and heard;
   - no click when a band is dragged under music, nor when the equaliser
     is switched on or off while a source plays;
   - nothing clipped with test tones at -1 dBFS through the highest preset
     and bands at +12 dB, the amplifier turned down first; CamillaDSP's
     capture peak read beside its count, to tell music that arrives over
     full scale from overs the filters make (ADR-0162's margin);
   - DSD past the stage unchanged and heard right;
   - the source plays again on its own after a room run or an equaliser
     change;
   - its cost on a Pi 4 with the visualiser.
2. **Multiroom through the amplifiers** (ADR-0166), a finding:
   - how far apart the two rooms play, the distances measured by tape;
   - an hour of radio on Wi-Fi without a dropout, with the scans, the
     card's state and ping stalls logged;
   - the cost on both Pi 4s with the equaliser and the visualiser;
   - the gap at a change of rate - one try at 192 kHz, where the sound bar
     player lost sync over Wi-Fi in Phase 22 - and at a change of leader;
   - Lyrion's own sync groups unchanged.
3. Whatever the sessions find is fixed, or kept as it is by George's
   decision, before the phase closes.

### Phase 40 — Lyrion's own menus: the look

**ID:** `ph-lyrion-menus` · numbered 40 on 2026-12-07, after the equaliser and multiroom through the amplifiers, so that the numbers follow the order (George); numbered 33 on 2026-11-03, after Plexamp and Beszel to the catalogue (George); numbered 32 on 2026-11-02, after releases built on GitHub (George); numbered 31 on 2026-11-01, after the Roon plugin (George); numbered 30 on 2026-10-26 (29 from 2026-10-25, 25 earlier that day, 24 from 2026-10-21, 23 from 2026-10-20, 22 from 2026-10-19, 21 from 2026-10-15, 20 from 2026-10-14, 19 from 2026-10-13; was 16).

**Closed 2026-12-17** (George: Testing to Stable): on Stable in 1.22.1
(Stable serial 23). Not read on a real server, as before: Popular Artists'
plays, an app's own context entries.

**In progress from 2026-12-08** (George), beside Phase 39, whose sessions
wait for him. First step: the menus as built set against the player's
design as it is now (Phase 31's Radio, the themes, the library), with
made-up data, and a list of what they lack, with mock-ups where a topic
needs design - for George's own pass (acceptance 1).

**Decided 2026-12-08** (George, from the mock-ups, one question at a
time; ADR-0118 K-U): Lyrion's radio and every station on Radio's station
row, with the heart where Lyrion gives the address; Radio's list
conventions and search; one set of row actions for the library and
Lyrion's menus, Play · Play next · Add · More, More holding Add to
playlist, Lyrion's favourites, the artist, the album, an app's own
entries and the track's details; portraits in the artist lists; the four
items D left out stay out; Home's tile *Favourites*, *Lyrion's*; nothing
on the phone. Acceptance 3: Simple stays the default (ADR-0022). Built
from the mock-ups, the bars from Radio's bar layouts, and seen by George
on a preview before any release (acceptance 2).

**Built 2026-12-08** on `ph-lyrion-menus` (ADR-0118, *Built*: Claude's
choices C1-C10), checked against Lyrion 9.1.1 with a made-up library and
on a mocked core. **Seen by George** on a preview on sofapi, 2026-12-09:
good, to Testing next (acceptance 2). Found on the preview: a More for an
id Lyrion no longer holds came back as *unreachable* - Lyrion's info menus
close the connection on it, as its load does (Finding 165 §2); it is now
looked up and said to be gone. **On Testing in 1.21.0** (2026-12-09, at
George's word; serial 82; PR #123).

**Added 2026-10-12** (George, taking it out of the first public release:
*"create a separate phase for this at the end of the current phase list"*).
Phase 13f built Lyrion's own menu tree, plugins included, and it ships behind
*Extended navigation* (ADR-0118; Finding 110 for what the tree holds, Finding
118 for the hidden library's hour). What it never had is George's look: it
had no written acceptance criteria, so how it should look and behave is
decided here.

**Acceptance (draft):**

1. George goes through Lyrion's own menus on the panel and the phone, *My
   Apps* and at least one plugin's menu included, and says what changes.
2. What he asks for is built, each change that alters the navigation's design
   recorded in ADR-0118 first.
3. Whether *Extended navigation* stays an option or becomes the default is
   his decision, recorded in ADR-0022's inventory.

### Phase 41 — Glass in place of the visualiser's engines

**ID:** `ph-glass` · numbered 41 on 2026-12-07, after Lyrion's own menus, so that the numbers follow the order (George); added 2026-11-13 as 36 (George).

**Closed 2026-12-17** (George: Testing to Stable): on Stable in 1.22.1
(Stable serial 23). Found by George on the device the same day: a skin's
play, pause, stop, progress bar, shuffle and repeat did nothing - the host
passed on only play/pause, next, previous and the volume (all 101
interactive meters have at least one of the others); fixed on
`fix-glass-controls` for the next Testing release.

**In progress from 2026-12-09** (George, after the choices and their costs
were put to him: [ADR-0195](decisions/0195-the-visualiser-on-glass.md)).
Glass as foonerd releases it (A); our tap kept only if Glass can take its
levels from it with every gain, otherwise Glass's own (Glass reads only its
own ring, so its tap); every new skin of the collection in our sizes added
to the packs, Glass's own among them; the decisions after these Claude's,
shown to George at the end of the build.

**Built 2026-12-09** on `ph-glass` (ADR-0195, Claude's choices C1-C13):
`gexis-glass` (Glass 0.11.80, evotap 0.1.2, signed release, pinned);
evotap in-line where the meter and peppyalsa were (its scope crashes on
S24_3LE and DSD; the in-line form byte for byte in six formats on R2D2); a
host in the driver's place; the meter service on the tap's ring; the packs
from glass_templates (362, 347, 149, 138 and 120 skins), every one drawn
whole by Glass headless (`make check-skins`); the old driver, engines,
peppyalsa and the legacy skins package out; two settings ended. Core suite
and GitHub's checks green; preview packages built (release run
48290776840). **On sofapi since 2026-12-09 13:22** (George's word; dry run
5 upgraded, gexis-glass new, none removed; core, meter and peppy restarted,
NRestarts 0). [Finding 167](findings/167-glass-on-the-player-as-built.md):
on the same skin and signal the visualiser's processes sum 7.5 % of a core
against 25.9 % at 44.1 kHz and 13.2 % against 28.4 % at 192 kHz (evotap
2.1 and 8.5 % against peppyalsa's 0.7 and 2.0 %), 96 MB against 408 MB;
the player's own evotap byte for byte in six formats (acceptance 3, 4).
George's looks on sofapi brought C14-C23 (ADR-0195): no gap between two
skins, Skins in rotation, texts and the rate where the old engine drew them,
every frame looked at, the format and source badges.
**On Testing in 1.22.0** (2026-12-11, at George's word; serial 83; PR #126).

**Added 2026-11-13** (George, after Glass was checked again that day). The
visualiser moves to Glass, foonerd's Rust engine for PeppyMeter themes (MIT;
[Finding 133](findings/133-glass-against-our-visualiser.md): cheaper than
ours on every skin measured, at a third of the memory). The engines it runs
today come from foonerd's forks of PeppyMeter, PeppySpectrum and
peppy_screensaver, archived on 2026-10-04: they still download at their
pinned commits, with no fixes to come. George also asked what an engine of
our own would mean, so that the player does not rest on one maintainer.

**Glass on 2026-11-13** (read from GitHub, not measured): 0.11.47, one
contributor, 819 commits since 2026-09-24, 325 releases, one issue filed. It
is built around Volumio (its plugin, manager page and state channel), and its
audio tap is a project of its own since 2026-11-01 (`foonerd/evotap`, with a
written contract).

**An investigation first, as a finding**: what each way of holding the
engine costs, its code counted rather than estimated:
- **Glass as foonerd releases it**, pinned like any other input, and what we
  would follow or carry ourselves as it changes;
- **a fork of our own**: which parts we keep (the theme reader, the drawing,
  the analyser, the tap) and which we leave (the Volumio plugin, the manager,
  the remotes); Rust in our build; what keeping it has cost upstream so far;
- **an engine written by us**, with Glass's design and
  [Finding 134](findings/134-where-the-visualisers-time-goes.md) as the guide.

For each, the licences (Glass MIT, its analyser Apache-2.0, the themes
GPL-3.0) and how a fix made upstream would reach us.

**An ADR before anything is built**, after the finding. It must settle:
- which of the three (George);
- the tap: Glass's in the output chain for every output (ADR-0055, ADR-0124,
  Finding 116), or peppyalsa feeding Glass; bit-perfect in front of a real
  card and at a stream's end (Findings 003 and 004); its cost at 192 kHz
  (Finding 133: 10.4 % against peppyalsa's 1.5 %);
- the player's state to the engine from the core, not from Volumio;
- start, stop, standby, the dashboard and Home Assistant's page under the
  core (ADR-0026's screen ownership);
- what ours draws that Glass does not, or not the same way: the skins'
  fonts, badges, fanart (ADR-0112), the ticker and smooth rotation
  (ADR-0097), the meters following the volume (ADR-0146), the ballistics
  (ADR-0058);
- every skin pack we ship (ADR-0111), at every size, and the previews
  (ADR-0050);
- a player that updates keeps its skin and settings;
- the settings, for ADR-0022's inventory.

**Acceptance (draft):**

1. The finding and the ADR, decided by George.
2. Every skin we ship draws whole at each size, as ours did - checked with
   made-up data.
3. Cheaper than ours on a Pi 4 at matched work, its tap included, by Finding
   133's method, at 44.1 and 192 kHz.
4. Bit-perfect with the tap in front of the card on every output, a stream's
   end included.
5. Standby, the dashboard, Home Assistant's page, touch and the phone's
   visualiser button behave as before.
6. Nothing in the build fetched from an archived repository.

### Phase 42 — Balance and a fuller equaliser

**ID:** `ph-eq-balance` · added 2026-12-13 as 42 (George).

**Closed 2026-12-31** (George: Testing to Stable, the open checks his): on
Stable in 1.24.1, first in 1.23.0. Not measured: the visualiser beside the
stage with everything on.

**Added and started 2026-12-13** (George), beside Phase 39, whose sessions
wait for him: the Roadmap's ideas *Balance* (Should) and *A fuller
equaliser* (Could, 2026-12-03's review of Volumio's and moOde's requests)
made one phase. Balance between the speakers; bands with free frequency,
width and gain, shelves among them; each channel set on its own; headphone
profiles (AutoEQ); crossfeed for headphones; loudness that follows the
volume. All in the equaliser's stage (ADR-0162), beside room correction
(ADR-0175, ADR-0177, ADR-0187).

First step (2026-12-13): what the stage holds and what each part costs,
the decisions for George, and mock-ups of the change, made-up data only;
recorded as [ADR-0197](decisions/0197-balance-and-a-fuller-equaliser.md).

**Decided 2026-12-13** (George): the recommendation on each of G1-G7 -
balance in the stage, up to 12 dB a side, kept for each output; free bands
as a second kind of setting (up to 12 a side, ±20 dB after the industry's
ranges were laid beside it); each side apart for parametric settings;
loudness's room taken from the volume; headphone profiles from OPRA;
crossfeed Off, Light, Medium, Strong on every output. The choices after
these are Claude's, shown to George at the end of the build (ADR-0197
C1-C17).

**Built 2026-12-13** on `ph-eq-balance`: core suite and UI build green, the
screens checked with made-up data on the panel, the bars and the phone; the
manual, FAQ, technical guide and API document updated. **On sofapi as a
preview and measured 2026-12-13** (George's word; Finding 169, silently):
small moves clean, steps ducked and far moves in parts (C18, C19), the cost
3.0 % of a core at 44.1 kHz and 11.4 % at 192 kHz, nothing clipped once a
stream starts without the faders' ramps (C20), balance exact; OPRA's list
read apart (C21). Its settings appended to ADR-0022 on George's
confirmation (2026-12-13). **G8, 2026-12-14** (George): where loudness
starts and its strength are settings, kept per output; built the same day,
on sofapi as a preview at his word, the two rows in ADR-0022 on his
confirmation. **G9, 2026-12-15** (George): a Loudness switch in the
panel's volume drawer and the phone's volume row, kept there with the phone's
volume bar narrower; the bars' in the equaliser band (C23); built and
checked with made-up data. **G10, the same day**: one slider, Off to
10 dB, in the switch's place; the phone's chip opens a sheet with it.
**G11, the same day**: Balance's note names room correction's level
match, which balance adds to. **G12, 2026-12-16**: loudness's strength up
to 20 dB. Left: the defaults by George's ear and the
visualiser beside it. **On Testing in 1.23.0** (2026-12-18, serial 85,
notes approved by George).

**Acceptance (draft):**

1. ADR-0197 decided by George; its settings appended to ADR-0022's
   inventory once he confirms them.
2. Built as decided and drawn on the panel, the bars and the phone, and seen
   by George on a preview before any release.
3. Measured on a Pi 4 before it is called done: no click when a band's
   frequency, width or type changes under music, nor when balance, loudness
   or crossfeed changes; the stage's cost with the most bands on both
   channels, crossfeed and loudness, at 44.1 and 192 kHz with the
   visualiser; nothing clipped through the loudest setting with test tones
   at -1 dBFS; balance's level on each side read through the card.
4. The manual, FAQ, technical guide and the API's documents updated.


### Phase 43 — The song's waveform as the progress bar

**ID:** `ph-waveform` · added 2026-12-25 as 43 (George).

**Closed 2026-12-31** (George: Testing to Stable, the open checks his): on
Stable in 1.24.1, first in 1.24.0. No measurement recorded here for hi-res
while playing, DSD, very long songs or cue sheets; the first waveform took
2.8 to 5.2 s on four songs against the 5 s target. Left: the Home Assistant
card, in the integration's own release.

**Added and started 2026-12-25** (George), after seeing Plexamp's: Now
Playing's progress bar drawn as the song's loudness from start to end, for
music from Lyrion's library, over the seeking of ADR-0200.

First step (2026-12-25): what exists and what it costs, then the outcomes
with George, then an ADR. Found so far:
- **The player can work it out itself.** On sofapi (Pi 4, nothing playing),
  one core at nice 19, made-up audio of 240 s: a 44.1 kHz FLAC took 0.8 s, a
  320 kb/s MP3 1.0 s, a 96 kHz 24-bit FLAC 1.7 s, 25 MB of memory, through
  libsndfile, which the image carries. AAC through Lyrion's `faad` 1.6 s for
  the decoding alone. Not measured: while playing, DSD, the file read from a
  Lyrion on another machine.
- **A Lyrion plugin does it already**: `nas963/lyrion-waveform` (GPL-2.0,
  first published 2026-11-27, read at 0.6.12): 400 peak and RMS values a
  track, the playing and the next track first, the library in the
  background, answered over Lyrion's JSON-RPC (`waveform get`). It needs
  installing on the server, and does not run on Windows. Not tried.
- **Curator** decodes each track for its sound analysis and keeps no loudness
  over time.
- **Plex** answers `/library/streams/<id>/levels` (Finding 153: 10 of 10).
- **Lyrion serves the file itself** at `/music/<id>/download`, and converts it
  when the address names a format (`download.<ext>`): read in 9.1.1's source
  (`Slim/Web/HTTP.pm`), not tried. Range requests are supported there too.
- **`mpv`, on the image for radio, decodes it straight from the network** to
  11 kHz mono with nothing written to the card (sofapi, nice 19, made-up
  240 s songs from a server on the player itself): FLAC 1.8 s, MP3 2.0 s,
  AAC 1.8 s, Apple Lossless 2.3 s, 96 kHz 24-bit FLAC 2.9 s; 2.5 to 4.7 s of
  one core, 70 MB while it runs. An M4A with its index at the end needs Range
  requests: it failed from a server without them and played from the disk.
  Preferred to libsndfile: every format, and a damaged file cannot take the
  core down.

**Outcomes, from George's answers (2026-12-25):**
1. For music from Lyrion's library, the progress bar is the song's waveform:
   on Now Playing (normal screens and bars), the phone's remote and its page
   without a screen, and later the Home Assistant card, in the integration's
   own release. Other sources keep the plain bar.
2. A tap or a drag on it moves through the song everywhere it shows; the
   phone's remote, whose line takes no touch today, gains that.
3. A song without a waveform yet starts with the plain bar, which works at
   once and grows into the waveform when it is ready.
4. Each song fills the height: its loudest moment reaches the top.
5. One setting for the player's screen and the phone together: a solid shape
   (the default), separate bars, or the plain bar.
6. **The phone's remote fits one screen without scrolling**, on a Pixel 10
   above all. Measured in the mocked page at 412 px wide: today it fits from
   about 735 px of height, with the waveform's 44 px from about 770 (the touch
   area's floor is 312 px), without the grouped mark. To be made to fit from
   640 px, grouped and with the D-pad too.

**Confirmed by George the same day:** on a home network a 4-minute CD-quality song
shows its waveform within 5 s of its first start, the next song in the queue
at once, a song played before at once also after a restart; preparing it
never interrupts the music.

**Plan:** mock-ups; ADR-0201; the core (the file from Lyrion, the values
worked out at the lowest priority, the next song ahead, kept on the player,
handed to every screen); the screens; measured on sofapi while playing,
hi-res included; George's test and the release; the Home Assistant card.
The Lyrion plugin is not needed; its values could be used later where it is
installed.

**On Testing in 1.24.0** (2026-12-26).

### Parked

Phases taken out of the order. Each keeps its ID and its record; picked up
again, it takes the next free number.

**MPD: real multichannel** (`ph-mpd`, was Phase 15) - **parked 2026-10-19**
(George: *"Park it. Really too much risk for a small benefit."*). Findings
121 and 128 measured it; ADR-0151 says why it was parked. As it stood:

#### MPD: real multichannel (as planned before parking)

**ID:** `ph-mpd` · numbered 14 on 2026-10-13 (was 17), 15 from 2026-10-15.
**In progress from 2026-10-19**: its ADR first.

**Added 2026-10-13** (George: *"have another phase for mpd right after"* the
first public release, after Finding 121 showed Lyrion delivers two channels
and ADR-0145 folded multichannel down to stereo meanwhile). MPD decodes and
plays up to 8 channels, in ALSA's channel order, and DSD natively, as DoP or
converted per channel (read in its source, 2026-10-12). It plays on the
machine it runs on - clients only control it - so it would run on the player:
on its own library, or as a *satellite* of a central MPD that holds the
database (`database { plugin "proxy" }`, the music on a share).

**An ADR before anything is built**, to understand the ramifications first
(George: *"we would need to understand the ramifications"*). It must settle:
- MPD on the player alone, or a satellite of a central library - and what
  that means beside Lyrion's own library;
- how it is controlled (upmpdcli as a UPnP/OpenHome renderer and its apps,
  MPD clients, the panel) and whether it is a source in the arbitration like
  the others;
- the chain at 6-8 channels: the meter, the software volume stage and HDMI's
  conversion layer have only carried two;
- DSD: native to a DAC that takes it, PCM over HDMI (the Pi sends no one-bit
  audio);
- **where MPD is chosen at first use.** Setup's reordering and split
  (George, 2026-10-13: *"Phase 14 also comes with a reordering and splitting
  of the setup process to accommodate this new source"*) became its own phase
  first, Phase 14 (`ph-first-use`, George 2026-10-15); MPD adds *Music on this
  player or a share* to its question *Where is your music?* (ADR-0149).

**Acceptance (draft):**

1. A 5.1 and a 7.1 file reach an AV receiver over HDMI as 6 and 8 channels,
   each channel where its name says, measured as Finding 121 measured two.
2. A multichannel DSD file reaches the receiver as multichannel PCM, and a
   stereo DSD file a DSD DAC natively.
3. Volume, arbitration and now playing behave as for the other sources.
4. First-time setup takes in MPD in its new order, and a player set up without
   it is unchanged.

## Test tiers

| Tier | Runs | Scope |
|---|---|---|
| 0 — static | pre-commit | lint, format, type checks |
| 1 — unit | every commit | state daemon, adapters, skin parser |
| 2 — container ALSA | every commit | arbitration via `snd-aloop`, no hardware |
| 3 — hardware in the loop | self-hosted runner on `gexis` | real DAC, real mixer |
| 4 — skin corpus | every commit | parse all 84 skins, fail on unknown constructs |

Boundary and architecture tests are non-deferrable. Coverage floors and lint
ceilings can be added later.

### Two rules for tier 3

**The runner asserts its environment before every job.** `alsa-lib` version,
checksum of `output.conf`, no process holding the ALSA device, expected
packages at expected versions, matching what the image build's own manifest
recorded. On failure the job stops with "environment dirty" rather than
running tests. `gexis` is the runner — image-built, not hand-built — but
Phase 2's own preamble permits hand-installing on it for exploration, so a
not-yet-rolled-back experiment or a process left holding the device must
still produce a clear message rather than a confusing test failure. `rig` is
no longer the runner; it stays a reference machine (Findings 002-004) and a
scratch machine for exactly this kind of hand-installed exploration.

**Any test using `snd-aloop` runs its condition at least 20 times and reports
the distribution.** A single run has roughly a 30% chance of a spurious
failure (Finding 004, measured on `rig`). Single-verdict tests are not
trustworthy regardless of which machine runs them.
