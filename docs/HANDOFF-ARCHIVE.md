# Handoff archive

Dated history moved out of `HANDOFF.md` on 2026-09-14, when that file had
reached 2,800 lines and ~24,000 words — most of it narrative that had already
done its job. `HANDOFF.md` is what the next session reads; this is what it
reads only when it needs to know *why* something ended up the way it did.

**Nothing here was edited.** The blocks below are verbatim, in their original
order, so a `git log -p` trail still matches. *One exception, 2026-09-28: at
George's request, mentions of a plugin the project withdrew were taken out of
a few lines. No link was touched.* *2026-10-12: home-network addresses were replaced by named placeholders
throughout, as the repository's rules require.* What was removed from
`HANDOFF.md` is exactly what appears here — the split was line-counted, not
eyeballed.

**So the links in them do not work, and that is deliberate**
([ADR-0082](decisions/0082-the-archive-keeps-its-dead-links.md), George,
2026-09-25: *"Keep it."*). They were written at the repository root, where
`docs/decisions/0027-…` is the right path; from inside `docs/` it is not. All
74 of them name the record's number in the link text, so the way to follow one
is to look it up by number. `core/tests/test_docs_links.py` skips this file for
that reason and checks every other.

**Where the durable conclusions went instead.** History was moved, not lost,
but the *rules* it produced live elsewhere and are the things to act on:

- `docs/LESSONS.md` — how verification itself has failed here, four instances
- `docs/decisions/` — every decision, with its rejected alternatives
- `docs/findings/` — the measured numbers, each with its scope
- `HANDOFF.md`'s "Things that will bite if forgotten" — the traps
- `image/README.md` — the build environment and its failure modes

If you are reading this to answer "has this been tried before", search here
first and then `docs/findings/`.


## Moved 2026-12-27, after 1.24.0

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

**1.23.3** (Testing 2026-12-25, serial 88; notes approved by George): seeking
on Now Playing and the icons (ADR-0200). Tag on 78360f3f, release run
51846098929; PR #132 merged by George the same day, its branches and worktree
removed. No player is on 1.23.3 itself. After: the integration's idle switch uses a moon, Standby's symbol
on the phone. Picture kit: `~/projects/scratch/seek-ui/man.sh`.

**1.23.2's Spotify check:** the first sound on sofapi after the equaliser's
restart was Spotify (2026-12-23 16:10); the equaliser took the stream at the
first attempt, by the log. Whether it was heard: George's.

**The feature-request review** (2026-12-03) is done: every decision in
`~/projects/scratch/room-research/feature-review-decisions.md`, the ideas
on the wiki Roadmap (Should and Could), FAQ answers added. Left: Music
Assistant over AirPlay (blocked: R2D2 lets only SSH in), Lyrion add-on
trials (George's OK at the time), George's hardware checks (a WPA3-only
router, a USB SSD).

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-12-23, after 1.23.2's PR #131**: `fix-eq-reconnect`, `fix-vite` and
their worktrees removed, on GitHub too; 1.23.1's and Vite's blocks here moved
to the archive; the preview downloads of 2026-12-22 removed. Nothing in
`image/deploy/` or `packaging/out/`; two dangling Docker images left (used by
stopped containers, or another project's); the ADR indexes complete (192);
nothing to replace in tracked files. Kept: `ph-eq-balance` and its worktree
until Phase 42 closes.

## Dated session logs, Phases 2a-2d (2026-09-06 to 2026-09-12)

### Hardware session, 2026-09-06: reflashed with the Phase 2b build

**Baseline carried forward cleanly:** mixer-check success line in the
journal on a real boot, all four units active, `sudo -n true` OK.

**DAC card index also varies across rebuilds of the same image on the
same hardware** — card 2 this time, card 1 on the Phase 0 build.
Finding 005 said index varies *across machines*; this is a stronger
version (same machine, same source, different build) and has been added
to that finding. Doesn't change anything already built — `output` was
already never referencing an index — recorded because it sharpens the
finding, not because it's actionable.

**Defect found at boot: squeezelite couldn't open the device while
go-librespot held it.** `alsa_open:360 playback open error: Device or
resource busy` logged every 5s; `fuser` showed go-librespot (PID 872)
on `/dev/snd/pcmC2D0p`. All four systemd units reported "active"
throughout — `is-active` looked healthy while squeezelite could not
play at all, a real gap in what "active" tells you about this system.
Only happened while LMS had something to play; squeezelite acquires on
demand, not at boot, so this was contention between two renderers both
trying to hold the device, not eager acquisition by squeezelite. **This
is exactly the failure mode Phase 2b's arbitration supervisor exists to
prevent — expected in the absence of a running, correctly-wired
supervisor, not a new defect in the renderers themselves.**

**UNEXPLAINED — George observed pressing play in LMS started playback in
Spotify, not LMS.** Attempted reproduction the same session, on `gexis`:
with go-librespot idle/stopped (`/status`: `stopped: true, track: null`)
and a WebSocket watcher attached to its `/events`, sent a plain LMS
`play` for the `gexis` player. LMS's mode went to `play` as expected;
go-librespot's status did not change and **no event fired at all** on
`/events`. Single clean attempt, did not reproduce.

While investigating, found `gexis-core.service` is running on this
build and its Spotify adapter is **completely broken right now**:
it's built against `Config.go_librespot_port`'s default (3678), but
this build predates the port-pinning fix (see below) so go-librespot is
actually listening on an ephemeral port (39773 at the time of testing)
— every Spotify-adapter call has been failing with connection-refused
since boot (`journalctl -u gexis-core` confirms this on a loop). This
**rules out the arbitration core itself** as the mechanism behind
George's original observation, on this build at least — it structurally
cannot reach go-librespot's API to do anything to it. The LMS side is
confirmed working correctly on the live daemon, separately: the
acquisition test above logged `lms: player mode -> play (acquisition)`
right on cue.

Also found while reading the journal: go-librespot logs repeated
`loading previously persisted zeroconf credentials` / `authenticated
AP` / `authenticated Login5` cycles with no service restart between
them and no matching `accepted zeroconf from <device>` line (which
*did* appear once, at initial pairing) — i.e. something is making it
periodically re-authenticate with Spotify's backend using its stored
credentials, without a fresh local pairing handshake. Not tied to a
fixed timer (gaps of 5m and 1m seen). Left unexplained; noted as the
most plausible lead for George's observation (a phone-side or
session-refresh event, not a pairing event) without being confirmed as
the cause of it. **Not blocking further work** — see below for why: the
arbitration core couldn't have acted on it either way, given the port
bug above, and George has since given the criterion 4 decision (below)
that this session acted on.

**go-librespot's API port is ephemeral by default — breaks a hardcoded-
port assumption.** `ss -tlnp` across a single `systemctl restart` showed
both of go-librespot's listeners reassigned: the loopback API
46227→39773, and a second, all-interfaces listener 42769→36043. Fixed
now: `server.port: 3678` added explicitly to
`image/stage-gexis/02-renderers/files/go-librespot-config.yml` (the
arbitration core's `Config.go_librespot_port` already defaulted to
3678, so this makes that default true rather than lucky). The
all-interfaces listener is Zeroconf pairing, not the API — it's
*supposed* to be network-reachable (that's how the phone app finds and
pairs with the device at all), left as upstream's own random-per-start
default since nothing on this device needs to address it by a fixed
port. The same config file's comment previously claimed the whole
server was "loopback-only, so nothing outside this machine can reach
it" — false, conflated the two listeners; corrected in the same commit
that fixed the port, credited to direct measurement (`ss -tlnp`), not a
doc.

**Release-timing data, input to criterion 4 — decided and implemented
this session:**

| Renderer | Release path | Measured |
|---|---|---|
| go-librespot | `POST /player/stop` | device free before first 100ms poll (single run, so "<100ms", not "100ms") |
| squeezelite | LMS CLI pause | ~8500ms after the pause command (single run; an earlier ~7000ms UI-pause run had unmeasured lead time, so this is the cleaner figure). Consistent with `-C 10`. |

Both single runs, neither the ≥20-run distribution criterion 8 requires.
**George's decision:** drive squeezelite's release actively rather than
wait out `-C` — the LMS pause is still sent, as a courtesy so LMS's own
state reflects "paused" not "disconnected," but the supervisor no
longer waits on it during a takeover and escalates straight to
`SIGTERM`. Implemented via a new per-adapter `release_ladder` override
(`Adapter.release_ladder`, `core/src/gexis_core/adapters/base.py`) so
this didn't need a bespoke code path — `LmsAdapter` sets
`polite_grace=0.0`. `-C 10` still governs the non-arbitration idle case
(LMS stops on its own, nothing else wants the device); only the
takeover path bypasses it now. ADR-0010's implementation note amended —
it previously said `-C` was "what actually frees the device," which
this measurement showed isn't fast enough on its own. New test
(`test_adapter_specific_ladder_skips_the_polite_wait`) verifies the skip
via recorded `asyncio.sleep` calls, not wall-clock timing — 10 tests
total, still no hardware needed. **Not yet reflashed or hardware-
verified** — this build predates the change.

**LMS details for testing:** CLI on port 9090 (works from `gexis` via
`bash`'s `/dev/tcp`; telnet and `nc` aren't on the image). `gexis`
registers with playerid `aa:bb:cc:00:00:01` — the **wlan0** MAC, not
eth0 (the machine has both). moOde is also registered
(`aa:bb:cc:00:00:02`), useful as a second player for takeover testing.

**Volume is confirmed global across renderers, as criterion 5 expects:**
moving it via LMS moves the hardware mixer, which then also affects
go-librespot, since the mixer is one physical control shared by the
card. Expected, not a defect.

**Image tooling gaps, added to "things that will bite" below:** `bc` is
not on the image (also not `xxd`, `telnet`, `nc`). `od`, `curl`, `ss`,
`fuser` are.

### Hardware session, 2026-09-06 (later): reflashed again, three real bugs found and fixed

Card index moved again — 3 this time (1, then 2, then 3 across three
consecutive builds of the same image on the same hardware). Amended
into Finding 005 alongside the earlier update.

**Bug 1 — `alsa.py`'s card-id regex never matched our own card.**
`/proc/asound/cards` pads the bracketed id to a fixed 15 characters.
`sndrpihifiberry` is exactly 15 characters, so there's no padding left
for `\S+` to stop at — it ran past the closing bracket and the colon
after it. Shorter ids (`vc4hdmi0`) have trailing spaces inside the
brackets and happened to work, which is presumably why this went
unnoticed until hardware testing hit our exact id. Fixed
(`re.match(r"\s*(\d+)\s+\[([^\]]+)\]", line)`); new test fixture covers
both the padded and exact-fit cases in one file so this can't regress
to only-the-padded-case again.

**Bug 2 — the hardware mixer was stuck at 0%, restored on every boot.**
Root cause: the stock image ships `alsa-restore.service` enabled
(`alsactl restore` on boot, `alsactl store` on shutdown), which is
exactly the restoring ADR-0018 forbids. Some earlier session's level
got stored on a clean shutdown; `gexis-boot-volume.service`'s own
explicit set raced it with no guaranteed order (both only declared
`After=sound.target`) and evidently lost. **This is what George heard
at the speakers**: LMS showing "playing" with no sound, fixed by
nudging the volume — the stream was fine, the mixer was at zero.
Likely also explains "finicky" Spotify takeovers (connected, silent,
fixed by disconnect/reconnect — probably the same zero-volume state,
not a takeover defect). Fixed by masking `alsa-restore.service`
entirely, which is more correct than winning the race: it makes "never
restored" actually true rather than "restored, then immediately
overwritten."

**Bug 3 — the volume bridge could ratchet the mixer to zero.** Two
independent feedback paths, not one: our own `set_raw` write shows up
on `alsactl monitor` (sometimes as more than one line per write), *and*
go-librespot can echo our `POST /player/volume` back as its own
`"volume"` WS event. The old "skip exactly one incoming line" boolean
covered neither reliably. One real logged sequence: 179, 172, 162, 140,
119, 97, 0/240, ~50ms apart, one direction, never stopping until it hit
zero — a candidate mechanism for Bug 2's zero, though not proven (could
also have been a held phone volume-down gesture). A single deliberate
change (`amixer sset DAC 50%`) converged after exactly one echo,
~325ms round trip — the good case, when it works. Fixed with a single
shared "last own write" timestamp: anything we write, either direction,
arms a short window (750ms), and anything arriving inside it — however
many lines or events — is dropped as our own echo, rather than trying
to count exactly one. Documented as a mitigation, not a proof of
convergence, in the code itself.

**Not fixed, recorded as a finding:** LMS's "mixer volume" (0-100) and
the hardware's 240 steps don't map linearly or by a dB-linear curve
either — `mixer volume 30` produced hardware `170/240` (71%). Something
in squeezelite's own volume mapping, not this bridge (the bridge only
observes the hardware value afterwards; squeezelite writes it directly
via `-V DAC`, outside the bridge entirely). Worth pinning down — it's
the visible "jump" George noticed switching between LMS- and
Spotify-set volume — but no owner or fix decided yet.

**Bluetooth: two separate blockers, one fix each.** Naming: BlueZ's
adapter name relies on the hostname-derived default rather than an
explicit `main.conf` `Name=`, and George saw an unrecognisable name
while attempting to pair — fixed with a targeted `sed` setting
`Name = gexis` explicitly (ADR-0022's "one name everywhere" intent).
Pairing: failed with a PIN error. Investigating traced this past the
PIN itself to something more fundamental — **the adapter was rfkill
soft-blocked** (`hciconfig hci0 up` → `Can't init device hci0:
Operation not possible due to RF-kill (132)`; confirmed at the sysfs
level, `/sys/class/rfkill/rfkill0/soft = 1`). Nothing in Raspberry Pi OS
Lite's unattended boot ever clears this — it's normally done by
`raspi-config`'s interactive country-code step, which `firstrun.sh`'s
headless flow never runs, so **Bluetooth has likely never actually been
pairable on any build of this image before now**, criterion 1's
"installed and writing to output" check having no way to catch it.
Fixed: `gexis-bluetooth-setup.service` runs `rfkill unblock bluetooth`,
powers the adapter on, and sets it pairable/discoverable.

Once unblocked, PIN-free pairing needed its own fix regardless:
**George's decision (ADR-0024, new)** — pair without a PIN at this
installation, now and after a display exists (a screen changes what
*could* be shown during pairing, not whether confirmation is *needed*
here). Implemented with `bt-agent --capability=NoInputNoOutput`
("Just Works"), registered as the default agent. The ADR states the
consequence plainly — anyone within range can pair and play audio with
no on-device confirmation — and that this is a per-installation choice,
not a shipping default: a flat with neighbours in range is a different
threat model, and this shouldn't be read as the answer for that case.
Recorded in `decisions/README.md`'s deferred-items table as needing
ADR-0022's settings infrastructure before it can be anything but
hardcoded.

**None of the Bluetooth fixes above have been hardware-verified with an
actual phone pairing yet** — verified individually (rfkill unblocks,
adapter powers on, `bt-agent` registers as default agent with the
right capability) but not as one real end-to-end pairing attempt. First
thing to check on the next reflash.

**Port fix and criterion 4 decision both validated on hardware this
session:** go-librespot now listens on the fixed `127.0.0.1:3678`;
`gexis-core` connects to it (`spotify: connected to
http://127.0.0.1:3678/events`) — the config comment describing the two
listeners (fixed API port, ephemeral-by-design Zeroconf port on all
interfaces) was re-checked against the file and is already accurate,
no further edit needed. Squeezelite's SIGTERM release measured ~100ms
against the idle timeout's ~8500ms — roughly 85x faster, confirming
last session's decision. **Cost worth carrying forward:** SIGTERM kills
squeezelite outright rather than pausing it — it restarts
(`Restart=on-failure`) but drops out of its LMS sync group on the way.
ADR-0010's sync-group-interaction item was already deferred as
*theoretical*; this makes it concrete. Flagged as possibly needing
un-deferring — not decided, George's call. Criterion 4's wording
amended to say LMS is a two-rung exception, so it doesn't read as
"met literally, intent unchecked" the way earlier defects on this
project have.

The earlier LMS-play-starts-Spotify behaviour did **not** recur this
session.

### Hardware session, 2026-09-07: Bluetooth confirmed working; criterion 3 blocked

**Bluetooth pairs and plays, no PIN.** rfkill was the real blocker, as
suspected — first successful pairing on any build of this image.

**DEFECT — criterion 3 not met: squeezelite does not come back after a
takeover.** After a takeover kills it: `is-active: inactive`,
`Result=success`, `ExecMainStatus=0`, `NRestarts=0`. squeezelite exits
*cleanly* on SIGTERM, so systemd sees success, not failure, and
`Restart=on-failure` never fires. LMS is gone from the system — not
paused, not paused-and-resumable, gone — until a manual restart or a
reboot. **Takeover from LMS works exactly once, in one direction.** The
unit tests couldn't have caught this: they verify the adapter *sends*
SIGTERM, not what systemd does with the resulting exit code. Recorded
in ADR-0010, which also notes this supersedes the sync-group deferral —
a player with no players has no sync group to lose.

**Not fixed — this is a policy decision, not a config tweak, and George
asked for options rather than a unilateral pick.** `Restart=always`
brings squeezelite back, but then the supervisor can't deliberately
stop it at all — systemd would relaunch it (and it could reopen the
device) immediately, defeating the ladder's SIGTERM/SIGKILL escalation
as a way to actually force a release. Three options, not one obviously
right:

1. **Send `SIGKILL` instead of `SIGTERM` for LMS's escalation.**
   squeezelite handling `SIGTERM` as a graceful, "successful" shutdown
   is well-behaved software on its own terms — it's just the wrong
   behaviour for what we need from it. An uncaught fatal signal (which
   `SIGKILL` always is) is *not* clean by systemd's own accounting, so
   `Restart=on-failure` should fire normally, no config change needed
   beyond what signal `LmsAdapter` sends. Smallest change; keeps every
   renderer on the same `Restart=on-failure` semantics. Release timing
   should stay fast (SIGKILL has no cleanup handler to run at all,
   likely faster than the ~100ms measured for SIGTERM, not slower).
   Risk: still depends on systemd's exit-status classification being
   what we think it is — exactly the kind of assumption that produced
   this defect in the first place with SIGTERM.
2. **Have the adapter explicitly relaunch squeezelite** (`systemctl
   start squeezelite.service`) once release is confirmed, rather than
   relying on `Restart=` semantics at all. Fully decoupled from how
   systemd happens to classify a given exit — deterministic, doesn't
   depend on getting an exit-code assumption right a second time. Costs
   a small amount of new bookkeeping in the adapter (when exactly to
   relaunch, and confirming it actually came back) that options 1 and 3
   don't need.
3. **Lower `-C` enough that pausing alone frees the device fast enough
   that killing squeezelite is never necessary**, sidestepping the
   restart question by not causing it. Already logged as ADR-0010's
   option 3 for the sync-group question too, and still untested there
   for the same reason: nobody has measured whether a short `-C`
   actually behaves fast enough in practice, only that the default
   (`-C 10`) does not.

**Leaning towards option 1** for being the smallest change that keeps
the existing signal-based design intact, but it carries the same class
of risk (an assumption about systemd's own behaviour) that caused this
defect — worth being clear-eyed about that before picking it over
option 2's more self-contained determinism.

**Volume: George's decision, implemented this session.** Each renderer
keeps its own volume, restored when it becomes active — not reset to
the safe level on every takeover, only at boot (criterion 6 as
written). A renderer with no remembered level gets the safe one.
Implemented as `renderer_volume.RendererVolumeMemory` (small JSON state
file, survives the daemon restarting) plus a `restore_volume` hook the
supervisor calls right after a takeover completes. **Scoped to LMS and
Spotify only** — see Finding 006 below for why Bluetooth is left out
for now. Unit-tested (arbitration's hook, the bridge's attribution and
active-renderer gating, and the memory class itself — 26 tests total,
still no hardware needed) but **not yet exercised on hardware.**

**Finding 006 (new): Bluetooth volume is hardware above ~96%, something
else below it.** Mixer stayed at 230/240 (96%, -5dB) across two
readings while the sound kept getting audibly quieter as the phone's
slider was dragged down — something other than the shared hardware
mixer is attenuating it below that point, which is exactly the kind of
undisclosed attenuation `ctl.output`/ADR-0009 exists to prevent. Which
component, and whether it's upstream of encode or on our own side, is
not established — full detail and what's not yet known in the finding
itself. Also: Bluetooth's own slider mapping is at least as bad as
LMS's (half the slider spans 5dB); Bluetooth and Spotify sound the same
at 100%, ruling out a simple fixed offset.

**Fixed: the LMS-app-volume-buttons-took-over-Spotify bug.** Root
cause, not just a workaround: the CometD subscription pushes on *any*
status field changing (volume included, not just play/pause), and
`last_mode` was reset to `None` on every reconnect — so the first
status push after any reconnect (a network blip, an LMS restart, or
just this process starting) read as a fresh "→ play" edge if the
player already happened to be playing, firing a real acquisition
against whatever renderer actually held the device. A volume-button
press is exactly the kind of unrelated field change that would trigger
this. Fixed by seeding `last_mode` with an actual status query before
entering the subscription loop. **Not independently reconfirmed on
hardware** — LMS's `/jsonrpc.js` `POST` endpoint was returning empty
replies (connection accepted, request received, no HTTP response at
all) while investigating this, unrelated to the fix itself; plain `GET`
requests to the same server still worked fine. Needs a live recheck
once that clears — worth checking LMS's own logs/state before assuming
it's transient.

**Takeover gap, Bluetooth → LMS: worse than expected, not yet
explained.** LMS shows itself trying to play for *several seconds*
before sound actually appears. Both directions' release timings were
measured at ~100ms last session, so whatever's adding the delay is on
the acquisition/start side, not release — device open, buffer fill, or
LMS/squeezelite startup behaviour are the candidates, none checked.
Worth investigating before criterion 8's formal takeover-gap
measurement, since a multi-second real-world gap would badly skew what
that measurement is supposed to characterise.

**Also observed, not yet acted on:**
- Spotify ↔ Bluetooth switching works cleanly both ways — no volume or
  timing complaints on this pair specifically.
- Bluetooth → Spotify Connect while playing pauses the Spotify track
  *and* resets its progress; only way to resume is skipping to the next
  track. Plausibly an inherent consequence of ADR-0010's own release
  table (Spotify: disconnect, not pause) rather than a defect to fix —
  reconnecting to a fully-disconnected Spotify Connect session not
  preserving exact scrub position is ordinary behaviour on other
  Connect-capable devices too, not something unique to this
  implementation. Not confirmed either way; noted, not chased.

### Hardware session, 2026-09-08: three bugs diagnosed, one design result

**Design result: `-C 1` replaces killing squeezelite entirely.**
Measured: `-C 10` (original) ~8500ms to release; `-C 1` ~700ms; SIGTERM
~100ms. 700ms is a plausible handoff gap — tested with no clicks, pops
or dropouts across track boundaries, or on a deliberate 2-3s
pause-then-resume (the case that actually forces a close and reopen).
This removes the reason to kill squeezelite on takeover at all, and
with it every side effect the kill approach cost across the last two
sessions: the `Restart=on-failure` defect, the sync-group loss, and
(expected, not yet reverified) the session-state reset George's third
reported issue described. **Reverted**: `squeezelite.service` is back
to a plain pause release, `-C 1` instead of `-C 10`; `LmsAdapter` has no
ladder override anymore. `-C` is squeezelite-only — it does nothing for
Bluetooth's release problem, below. Scope: single timing run, 100ms
poll granularity with `sudo fuser` latency in the loop; sub-second `-C`
values are undocumented in squeezelite's own help text; the listening
test was subjective, not instrumented.

**BUG, still open: the kill ladder does not release Bluetooth at all.**
Disconnect, then SIGTERM, then SIGKILL on `bluealsa-aplay.service` — all
ran, and the device was **still held after SIGKILL** (10.7s). Two
candidate causes, neither confirmed: the stock unit's `Restart=
on-failure` has no explicit `RestartSec`, so systemd's 100ms default
could restart-and-reopen well before the ladder's 2s check runs; and,
observed separately with `fuser`, `bluealsa-aplay` holds the PCM open
even after its own IO worker exits on phone disconnect — meaning
`Device1.Disconnect()` succeeding doesn't reliably free the device
either, which undercuts "kill it more reliably" as the fix (same shape
as squeezelite's own resolution: fix the renderer's own release path,
don't fight process death). Recorded in ADR-0010's "Open" section.
**Not fixed — needs its own investigation.**

**BUG, fixed: per-renderer volume memory was muting Bluetooth on every
acquisition.** `restore_volume: bluetooth to 60/240` (−90dB, inaudible)
logged on every Bluetooth acquisition, regardless of the phone's own
volume — **this alone was the entire cause of "Bluetooth outputs no
sound,"** not `bluealsa-aplay`, not routing. Root cause: `restore_
volume` fell through to the boot-safe default for *any* renderer with
no remembered level, including Bluetooth, which was never supposed to
be volume-managed at all (Finding 006). Fixed: `resolve_restore()` now
returns `None` for anything outside `MANAGED_RENDERERS`, meaning
"leave the mixer alone," not "apply a fallback." Also fixes the design
error underneath it: this control is dB-linear per raw step, not
perceptually linear (230/240 is −5dB, 60/240 is −90dB — a quarter of
the range reads as "inaudible," not "a quarter as loud"), which is also
the root cause of the LMS/Spotify scale mismatches reported earlier.
Added `raw_to_db`/`db_to_raw` and a restore-only dB floor
(`restore_volume_floor_db`, placeholder −40dB, **not confirmed by
George**) so a remembered-but-degenerate level can never be restored as
effective silence — applied only to a *remembered* value, never to the
boot default, which stays exactly the confirmed −90dB regardless.

**BUG, fixed: `bluealsa-aplay`'s mixer args were missing from the
override.** `Couldn't open ALSA mixer: Mixer element not found` — it
was looking for ALSA's own defaults (`name=default elem=Master`), which
don't exist on this image, not the `output`/`DAC` control LMS and
Spotify already use. Fixed by hand and verified:
`--mixer-device=output --mixer-name=DAC` added to the override; mixer
then opened cleanly. Flag names checked against this build's own
`bluealsa-aplay --help` before committing, not assumed. **Possible
connection to Finding 006** (Bluetooth volume partly software below
~96%): `--volume` defaults to `auto`, and a failed mixer lookup is a
plausible reason it fell back to software for the *entire* range, not
just the bottom of it — flagged in the finding as an unconfirmed
candidate, needs re-testing against the finding's original observation.

**BUG, fixed: PIN-free pairing doesn't set trust.** `bluetoothctl info`
showed `Trusted: no` for the paired phone even after a successful
PIN-free pairing; with trust unset, `bluealsa-aplay` opened the PCM and
then immediately logged `BT device marked as inactive` on a loop,
pulling no audio. `bluetoothctl trust <mac>` fixed it by hand — George:
"manual trust is not acceptable as a step for a user." Fixed with a new
`gexis-bluetooth-trust.service`: polls BlueZ every 2s for paired-but-
untrusted devices and sets `Trusted` itself via D-Bus. Polling, not a
`PropertiesChanged` subscription — deliberate given pairing is a rare,
human-paced event where a couple of seconds is imperceptible, not the
ADR-0018 "subscribed, not polled" principle being set aside (that
principle is about not adding lag to a *live-updating* value). **Not
yet verified on real hardware** — written and import-checked, no
`bluetoothd` available to test the actual D-Bus calls against here.

**Method note, from George's own report:** two earlier misdiagnoses
this session (a claimed missing device-tree overlay, then a claimed
hardware fault) both traced back to `speaker-test` on `output` and
`hw:sndrpihifiberry` appearing silent while Spotify was actually
playing normally the whole time — nothing in the audio hardware path
was broken. Worth remembering: the HiFiBerry overlay loads from the
HAT's own EEPROM, not `config.txt`, which is why `config.txt` has no
hifiberry line on any build — its absence is normal, not a defect.

**Status of George's three originally reported issues**, per this
session:
1. **Bluetooth silent** → the volume-memory bug above, plus the trust
   and mixer-args bugs. All three fixed, none reverified on a rebuilt
   image yet.
2. **squeezelite not restarting** → moot: `-C 1` means it's never
   killed in normal operation, so `Restart=on-failure` never needs to
   fire.
3. **Position reset on renderer switch** → expected to resolve now that
   LMS is paused rather than killed on takeover. **Not yet reverified**
   — check specifically on the next hardware pass.

**State the box was left in:** `squeezelite.service` and
`bluealsa-aplay.service` stopped; a hand-run `squeezelite` (`-C 1`,
name `gexis-test`) and possibly a hand-run `bluealsa-aplay` were left in
foreground shells for the testing above. Nothing hand-edited on disk
except `bluetoothctl trust` (persists). Superseded by the next reflash
— not cleaned up separately since the whole rootfs gets replaced.

### Hardware session, 2026-09-07 (v0.2.0 build): two regressions found live, both diagnosed and fixed

George reported two symptoms after reflashing v0.2.0: Bluetooth
connecting unreliably and playing silent even at max volume, and
squeezelite crashing and not recovering. Investigated live over SSH
(box was on, George wasn't near speakers) rather than guessed at —
`journalctl` across `gexis-core`, `bluealsa`, `bluealsa-aplay` and
`bluetooth.service` for the actual session gave a full, consistent
picture for both.

**squeezelite: the SIGTERM regression came back, self-inflicted.**
`systemctl status squeezelite.service` showed `code=exited,
status=0/SUCCESS`, `Deactivated successfully`, no restart.
`gexis-core`'s own log gave the exact sequence: `21:20:41` Spotify
acquired, `21:20:45` "still holds the device after polite stop, sending
SIGTERM" (so `-C 1`'s ~700ms measurement didn't hold this time — single-
run variance, exactly the caveat that measurement already carried),
`21:20:48` SIGKILL. squeezelite exited on the SIGTERM specifically
(clean, `Restart=on-failure` never fires on a clean exit) — the
*identical* defect from two sessions ago, reproduced live from the
ladder's own genuine escalation. Root cause of the regression: reverting
`signal_stop` back to respecting the ladder's `force` parameter was
bundled into the same change as the (correct) `-C 1` timing fix, but
they're independent decisions — `-C 1` makes escalation *rare*, it
doesn't make SIGTERM the right signal on the rare occasions escalation
still happens. **Fixed:** `signal_stop` ignores `force` again, always
sends SIGKILL, `-C 1` and the plain ladder timing stay as they were.

**Bluetooth: mechanically working, just never given an audible starting
volume.** The mixer-args and trust fixes from last session are both
confirmed correct in this session's own logs — `bluealsa-aplay` opened
`name=output elem=DAC` cleanly on every connection (no "Mixer element
not found" this time), and `bluealsa`'s log showed AVRCP volume updates
from the phone landing on the hardware mixer correctly once the phone's
slider was actually moved ("Updating A2DP volume: 91 [-4.80 dB]"). What
was actually missing: Bluetooth is deliberately unmanaged by the
per-renderer volume system (Finding 006 — its own volume path isn't
understood well enough to restore a remembered level for it), which
meant *nothing* set a starting level when it acquired the device — the
mixer just carried over whatever LMS or Spotify had last left it at.
That explains the exact sequence George described: silent at first
because the inherited level was quiet, then "the volume increased" and
a fraction-of-a-second of audible Bluetooth right as LMS's takeover
restored its own (louder) remembered level and Bluetooth's audio was
still draining out. **Fixed, one-directional:** on any unmanaged
renderer's acquire, bump the mixer up to the same audible floor used
for remembered LMS/Spotify levels if it's below that — never push down,
never fight an already-reasonable level, still not "managing"
Bluetooth's own curve.

**George's suggestion to revert everything Bluetooth-related back to
two builds ago was not taken** — the evidence pointed to a specific,
fixable gap (no starting volume) rather than the mixer-args or trust
fixes themselves being wrong, and both of those fixes are independently
confirmed correct by this session's own logs. Reverting them would
restore the two problems they were written to solve (mixer element not
found; PIN-free pairing needing a manual trust step) without a clear
reason to expect it would touch the actual cause. Flagging this
explicitly rather than silently overriding the suggestion — worth a
second look if the floor fix above doesn't hold up.

**Also fixed, likely explanation for "doesn't connect the first time,
works every time after":** `bluealsa-aplay` logged `Couldn't get
BlueALSA PCM list: The name org.bluealsa was not provided by any
.service files` right at boot — the stock unit has no `After=` on
`bluealsa.service`, so it can start before `bluealsa` registers on
D-Bus. Survivable (it picks up connections later via D-Bus signals
regardless, and every connection attempted after boot this session did
work), so this is a hygiene fix for a confirmed race, not a proven fix
for the specific symptom — but the shape matches closely. Added
`After=`/`Wants=bluealsa.service`.

**Not yet re-verified on a rebuilt image** — all four fixes above are
committed, none are on hardware yet.

### 2026-09-08: PeppyMeter adoption research and licence decision

George decided to adopt foonerd's PeppyMeter/PeppySpectrum fork (the
engine and skin rendering, not a browser reimplementation) rather than
write a renderer from scratch. Ordered research done before any
vendoring, all in **Finding 007**: licence facts for all three upstream
repos (read from source headers, not repo badges — `PeppyMeter` and
`PeppySpectrum` are GPL v3, `peppy_screensaver`'s handler files carry no
licence header of their own and only function combined with the GPL
engine), the NEON/pygame blocker (Debian Trixie's stock `python3-pygame`
tested clean under the same Docker+QEMU pipeline this project already
uses — likely dissolves the blocker, pending a hardware frame-rate
measurement), and the remaining ADR-0015 open items (`distance`,
font faces, the format-icon set — all confirmed from source).

**George's licence ruling: gexis-player is GPL v3** (personal project,
costs nothing we'd otherwise want, vendoring the engine is the whole
point). Recorded as **ADR-0025**, with the `LICENSE` file (already
present, unmodified GPLv3 text) and `# SPDX-License-Identifier:
GPL-3.0-or-later` headers added to every file in `core/src/gexis_core/`.
The convention is documented in `docs/DEVELOPMENT.md`.

**Integration approach proposed and accepted as ADR-0026**, after
surfacing (not silently overriding) a real conflict: running the actual
PeppyMeter engine reverses ADR-0015/0019's "renderer lives in the
browser" premise those records were built on. Both amended to point at
ADR-0026 rather than left contradicted. George confirmed the mechanism:
an always-on native PeppyMeter process, pre-rendering continuously,
with labwc-mediated raise/hide against the Chromium kiosk (mirrors
ADR-0019's original "no process to start, only a state change"
principle, just via compositor stacking instead of DOM visibility). The
exact labwc-side mechanism is flagged **unverified, needs a spike** —
not guessed at from memory. Scope: meters and spectrum only; turntable
and cassette handlers not vendored, pending George's ruling on whether
they're needed.

**Not yet done, by design:** no vendoring. Step 5 was "propose an
approach," not "implement it" — the actual vendoring and handler-adapter
work is future Phase 5 work.

**Process note:** this work landed on `phase-2b-arbitration` (the
current branch) because that's what was checked out — it's Phase 5
content, not Phase 2b. Flagging rather than silently rewriting history;
worth moving to its own branch before a PR, if that matters before the
next one.

### 2026-09-08 (continued): four live-fixed defects, dummy-control volume isolation

George ran a hardware test round and reported four symptoms: Bluetooth's
volume audibly changing when LMS's volume was adjusted from its own app
(even with Bluetooth actively playing), Spotify Connect dying and never
restarting, LMS's track appearing to start three times, and — after the
first fixes landed — Spotify showing "connected" but not sustaining a
takeover from LMS. All four diagnosed live over SSH against `gexis`
before any fix, per George's request this round ("make the fixes on the
device first"), then folded back into the repo. Full detail, evidence
and what's confirmed vs not in **Finding 008** — summary:

1. **Spotify Connect dying:** the release ladder's busy check asked "is
   anyone holding the device," which reports busy forever once the
   *incoming* renderer (not driven by our own code — LMS tells
   squeezelite to play independently of `acquire()`) has already grabbed
   it, regardless of whether the outgoing one ever let go. Confirmed
   from logs: go-librespot exited cleanly on its own `/player/stop`, but
   the ladder logged false "still holds"/"STILL holds" lines seconds
   later and escalated to SIGKILL against a process already gone.
   Compounded by go-librespot exiting cleanly (status 0) on SIGTERM,
   which `Restart=on-failure` never treats as failure — same defect
   shape ADR-0010 already documents for squeezelite, just never ported
   to `SpotifyAdapter`. **Fixed:** `alsa.device_held_by(unit)` checks
   the specific unit's own PID against the PCM's holders, not "anyone";
   `SpotifyAdapter.signal_stop` always sends SIGKILL now. ADR-0010
   amended.
2. **LMS starting a track three times:** same family as (1), still open
   after it — squeezelite's own retried `alsa_open` (while another
   renderer legitimately holds the device) correlates 1-for-1 with LMS's
   CometD stream reporting a fresh `mode: play`, kicking whichever
   renderer just took over back off. Confirmed not a reconnect/stale-
   frame artefact. Root mechanism inside squeezelite/LMS not traced —
   the fix (a ~0.4s debounce with a re-confirming status query before
   `LmsAdapter` fires an acquisition) targets the observed pattern, not
   a proven cause. Live-verified LMS play advancing normally
   (`time: 2.8s` after issuing play) after the fix; the specific
   "starts three times" repro wasn't independently re-run.
3. **Bluetooth volume changing when LMS's volume changes:** confirmed
   mechanism — `squeezelite -V DAC` and `bluealsa-aplay
   --mixer-name=DAC` both write straight to the one shared hardware
   mixer whenever their own upstream says to, with no awareness of
   arbitration state; only Spotify's path was ever isolated (via
   go-librespot's own software volume). **Fixed (B2, George's decision):
   dummy mixer controls.** Each of squeezelite and bluealsa-aplay now
   points its volume control at its own private `snd-dummy` card
   (`hw:gexislmsvol`, `hw:gexisbtvol` — no audio path behind either), and
   a new `DummyMixerBridge` (`core/src/gexis_core/volume.py`) mirrors
   whichever one belongs to the active renderer onto the real DAC. No
   software attenuation introduced anywhere. ADR-0018 amended. Two
   non-obvious implementation bugs found and fixed along the way:
   `alsactl monitor <card>` needs the `hw:` prefix (undocumented in its
   own SYNOPSIS), and `amixer`'s value-line format differs between the
   real DAC's control and a dummy control (parsing regex widened).
   Verified live, both directions (mirrors when active; does not touch
   hardware when inactive, confirmed with the real daemon stopped and an
   isolated instance run in its place) — **but a full multi-switch
   end-to-end retest has not yet been done**, and should happen on the
   rebuilt image.

**Everything above is committed to `phase-2b-arbitration` and about to
be rebuilt** — George will reflash and retest on the new image rather
than trusting the live-patched state further.

### 2026-09-08 (third session): hardware round on the rebuilt image — three volume bugs fixed, two issues still open

George tested the rebuilt image (with the fixes above) and reported five
symptoms. Full detail and evidence in **Finding 009**; summary:

**Fixed and verified live, all three volume-related:**
- **Spotify volume "finicky" (behind, delayed, sometimes absent, once
  inverted).** `restore_volume()` wrote straight to the real DAC on every
  acquisition, bypassing `VolumeBridge`'s echo window - its own write got
  misread as an external change and echoed straight back to Spotify,
  racing go-librespot's own volume report. Added
  `VolumeBridge.write_hardware()`; `restore_volume` and the unmanaged-
  renderer floor bump now go through it.
- **LMS volume silent below ~75%.** Measured directly: squeezelite
  derives its percent-to-dB curve from *whatever control's own declared
  range it's pointed at* - against the dummy control (-45dB span) this
  is a much gentler curve than it'd ever compute against the real DAC
  (-120dB span). `dummy_raw_to_hardware_raw()`'s fractional-position
  rescaling was undoing that gentleness, re-stretching the curve back
  across the DAC's full range. Fixed: direct dB copy, no rescaling.
  Verified live, before/after table in Finding 009 - 75% went from
  -32.8dB to -12.5dB.
- **Found while verifying the above, not one of George's five:** the
  mixer-value parsing regex silently dropped minus signs (`\d+` doesn't
  match `-`), wrong for the dummy controls' -50..100 range - a *wrong*
  parsed value, not a failure, affecting roughly the bottom third of
  LMS/Bluetooth's own volume range. Fixed: `-?\d+`.

**Narrowed but still open, both the same underlying family already
flagged in Finding 008/ADR-0010:**
- **LMS repeatedly reclaims the device from whoever just took it over**
  ("Spotify cannot takeover LMS unless LMS is paused"; Spotify failing to
  open the device for over a minute after a single LMS reclaim). New this
  round: squeezelite itself is now ruled out empirically (paused it,
  held the ALSA device open with an unrelated process for 12s, watched
  its log - zero retry attempts). The repeated `mode: play` must
  genuinely originate from LMS *server*, sustained well past the
  existing 0.4s debounce each time - mechanism not established, needs
  either LMS server's own logs (a different machine, out of reach from
  `gexis`) or context only George has.
- **LMS→Bluetooth takeover failed once, then worked.** Single
  occurrence, no logs captured pointing at a cause - noted against
  ADR-0010's already-open Bluetooth release-ladder item as a plausible
  match, not treated as a new defect.

All three volume fixes are committed and included in the next rebuild.
The two open items are **not** blocking that rebuild - they're
pre-existing, already-tracked gaps, not regressions from this round's
work.

### 2026-09-08 (fourth session): DummyMixerBridge's echo window and Spotify's curve fixed; Bluetooth race and LMS reclaim narrowed further

George tested the rebuilt image again and reported four more symptoms.
Full detail in **Finding 010**; summary:

**Fixed and verified live:**
- **Spotify's volume compressed into the last part of the slider ("60%
  = no sound").** The exact same raw-linear-not-dB-linear bug LMS had
  (Finding 009 §2), just on the renderer that fix never touched -
  plausibly always broken, only assessable once Finding 009 §1's echo
  bug stopped making Spotify's volume racy. Fixed the same way:
  `spotify_fraction_to_hardware_raw()`, dB-linear across -45..0dB
  (matching LMS's own effective span). Unit-tested and hand-verified;
  not yet re-confirmed against a live phone-driven change (go-librespot
  doesn't echo API-driven changes back over its own event stream, so
  there's no way to trigger this from SSH alone).
- **Bluetooth's usable maximum quieter than Spotify/LMS, and a session
  with zero mirrored Bluetooth volume changes despite a full slider
  drag.** Real bug in `DummyMixerBridge`: it carried an echo window
  copied from `VolumeBridge` without checking whether it applied - it
  didn't. `VolumeBridge` watches and writes the *same* card, so its own
  writes genuinely echo back; `DummyMixerBridge` watches the *dummy*
  card but writes to the *real DAC* - different cards, so a write here
  can never echo on what it's watching. The window could only ever
  swallow genuine rapid updates, and Bluetooth's AVRCP updates during a
  slider drag land as little as ~35ms apart - a fast enough chain could
  silence itself indefinitely. Fixed: removed the echo window entirely
  (`raw == last_raw` already covers the one legitimate case). Verified
  live: seven writes 150-200ms apart all mirrored correctly afterward -
  previously that cadence would have gone silent after the first one or
  two.

**Narrowed but still open, both refined with new evidence rather than
just reconfirmed:**
- **Bluetooth's unreliable first connect** now has a precisely-timed
  cause in the logs: `bluealsa-aplay` tries to open its ALSA PCM as soon
  as the A2DP *transport* starts, which fired ~1 second *before*
  `MediaPlayer1 appeared` (the signal we use for acquisition, chosen
  deliberately per ADR-0010 to not be stream-start). That second is
  enough for `bluealsa-aplay` to race ahead of our own release-the-
  previous-renderer logic. Confirmed one such race recovering via
  `bluealsa-aplay`'s own retry within the same second; a full-failure
  case is consistent with the same race landing worse, not confirmed.
  Not fixed - swapping the acquisition signal is a real ADR-0010
  trade-off, needs George's call.
- **LMS reclaiming the device from Spotify** reproduced again, but this
  session's log shows it happening *once* per Spotify session, not as a
  sustained fight - narrows the likely mechanism from "LMS server keeps
  re-asserting play" to "a single delayed play notification arrives
  shortly after LMS was paused." Still not fixed - a debounce can't tell
  a slow, single delayed echo from a genuine new user action.

Both volume fixes are committed and included in the next rebuild.

### 2026-09-10 (fifth session): two acquisition-signal fixes for the takeover deadlocks, two floor/fallback values flagged for George

George tested the rebuilt image again and reported four more symptoms
after a 2026-09-08 session; investigation was interrupted mid-way by a
context limit and picked back up 2026-09-10 against the same captured
log (`journalctl -b`, still present on `gexis`). Full detail in
**Finding 011**; summary:

**Implemented and deployed live on `gexis`, but NOT yet verified
against a real connect/takeover cycle** (George unavailable to test
this round) **- do not rebuild the image around these until that
verification happens:**
- **Bluetooth's ~1s acquisition race (Finding 010)** - George approved
  moving the trigger earlier. `BluetoothAdapter` now also acquires on
  `org.bluez.MediaTransport1` appearing (the A2DP transport object, at
  `.../dev_XX/fdN`), confirmed against BlueZ's own `doc/media-api.txt`
  and against `gexis`'s own log (the transport object appears several
  seconds before `bluealsa-aplay`'s own PCM-open attempt, not just ~1s
  before it) - alongside the existing `MediaPlayer1` trigger, not
  instead of it.
- **"Spotify cannot take over from LMS while LMS is playing" traced to
  a real deadlock, not a race.** Read go-librespot's own source
  (`daemon/controls.go`): its `"active"` WS event - the only signal
  `SpotifyAdapter` acquired on - is emitted only *after* the ALSA device
  opens successfully, so it can never fire while another renderer holds
  the device. Confirmed directly in `gexis`'s log: after LMS reclaimed
  the device, go-librespot logged four straight `Device or resource
  busy` failures over ~13s, and `"active"` didn't fire until 37s later,
  once the phone gave up and re-initiated the transfer from scratch (an
  opportunistic recovery, not a fix). `SpotifyAdapter` now also acquires
  on `"will_play"`, emitted earlier in the same call chain, before any
  ALSA access - confirmed from the same source read.

**Flagged, deliberately not changed - both need George's call on a
number, not a mechanism fix:**
- **Spotify's first-ever acquisition of a session falls back to the
  same -90dB boot-safety default used at true cold boot**, even when
  it's 20+ minutes into a session where LMS has already been playing
  loud - confirmed in the log (`restoring spotify to 60/240`, Spotify's
  first acquisition of that session). `RendererVolumeMemory.
  resolve_restore()`'s own docstring already documents this as
  deliberate, so it's ADR-0018's boot-safety rationale not covering the
  case it's actually firing on, not an oversight.
- **Bluetooth's unmanaged-floor bump fired correctly and reached
  hardware** (confirmed: `bumping to the -40.0dB floor` in the log) **but
  George still reported "no sound"** until LMS separately raised the
  real DAC to a loud level. The mechanism (`unmanaged_floor_raw`) is
  doing exactly what it was built to do; `-40.0dB` just isn't loud
  enough on his hardware/room.
- Confirmed, no action needed: **"the volume curves are good"** -
  Finding 009/010's dB-linear curve fixes are holding up in real use.

Both signal fixes are committed. **Neither is included in a rebuild
yet** - next step is a live verification pass (real Bluetooth
connect/disconnect, real Spotify takeover while LMS is actively
playing), then rebuild.

### 2026-09-10 (sixth session): Finding 011's two signal fixes confirmed; Bluetooth's frozen volume ceiling and a blip on takeover fixed

George tested and confirmed: "Testing on the device after the last
fixes show clear improvement on all fronts." One Bluetooth volume issue
remained - full detail in **Finding 012**:

**Root cause 1, confirmed directly on `gexis`, closes Finding 006:**
BlueALSA's own persisted per-device state (`/var/lib/bluealsa/<MAC>`)
had `SoftVolume=true` for the paired phone - `bluealsa-aplay`'s own
source skips writing to our ALSA mixer entirely whenever that's set, so
the real DAC's gain during a Bluetooth session was frozen at whatever
it inherited at acquire time, never tracking the phone's own slider.
Confirmed: zero `"bluetooth -> hardware"` mirror lines across two full
boot sessions despite dozens of real AVRCP volume changes in bluealsa's
own log. Fixed: `--volume=mixer` added to `bluealsa-aplay`'s
`ExecStart`, confirmed against this build's own `--help` first. This
was Finding 006's "Bluetooth volume partly software" open item, now
closed - it was the whole range, not "below ~96%".

**Root cause 2, a general ordering bug, not Bluetooth-specific:**
`Supervisor.acquire()` wrote the incoming renderer's volume to the
shared real DAC *before* releasing the outgoing one. Confirmed in the
log: a Bluetooth→LMS handoff wrote the DAC to LMS's 240/240 target 2.3s
before Bluetooth's own release ladder finished - a loud, audible blip
on Bluetooth's still-playing audio, exactly George's "fraction of a
second louder" report. Fixed by reordering `acquire()` to release
first, restore volume after; all 56 tests pass unchanged.

Both deployed live on `gexis` and **confirmed by George**: "just
tested, both fixes look good." Image rebuilt (`v0.2.1-13-g6f7f3e4`,
14m13s, `--volume=mixer` in the version tag comes from a commit not yet
tagged - the `-dirty` suffix `git describe` reports is only the known
`pi-gen` submodule `EXPORT_IMAGE` artefact, not an uncommitted change of
ours).

### Phase 2b closed, 2026-09-10

Checked criteria 3-6 against this week's evidence (not assumed from the
list alone):

- **Criterion 3** (arbitration model) - passes, exercised extensively
  all week across all three renderers.
- **Criterion 4** (timeout ladder) - mechanism passes; one item
  deferred, George's decision: Bluetooth's release ladder was once
  found (2026-09-08) to still hold the device after a full SIGKILL
  escalation, and that specific failure mode hasn't been re-reproduced
  since (every Bluetooth release measured this phase succeeded via
  polite stop alone, 2.0-3.2s). Recorded in ADR-0010's "Open" section.
- **Criterion 5** (volume bridge, variable/fixed) - variable mode
  passes, hardware-verified end to end (Finding 012). Fixed output mode
  isn't implemented anywhere in `gexis_core` - no config toggle, no
  mixer-lock code path - deferred, George's decision, same session.
  Recorded in ADR-0018's "To be recorded once resolved".
- **Criterion 6** (boot volume) - passes, confirmed at every boot in
  the logs.

`docs/DEVELOPMENT.md`'s Phase 2b entry marked done, matching 2a's own
convention. PR from `phase-2b-arbitration` into `phase-2-arbitration`
(its home branch, same pattern as 2a) is next.

### Phase 2c started, 2026-09-10/11: criterion 7 passing, criterion 8 in progress, four reliability defects found (Finding 013)

**PR #6 (`phase-2b-arbitration` → `phase-2-arbitration`) merged** before
this session started - found already done, not redone. Branched
`phase-2c-takeover` off the now-updated `phase-2-arbitration`.

**Prerequisites, all done before touching criteria 7-10 themselves:**
Finding 011's two live signal fixes (Bluetooth `MediaTransport1`, Spotify
`will_play`) verified clean on a real hardware round (Bluetooth
connect/disconnect, Spotify takeover while LMS played) - George confirmed
"all went fine." Image rebuilt (`v0.2.1-15-g2396ea2-dirty`, 12m50s) and
reflashed; found and fixed a real bug in the process - the `Makefile`'s
version-annotation step silently failed once more than one build's
`.info` manifest existed in `image/deploy/` (every build after the
first), so neither the 2026-09-08 nor the 2026-09-10 manifest ever got
its version line despite the build printing a false "Annotated..."
success message. Fixed with `ls -t | head -1` instead of a bare glob.
Spotify Web API app registered by George; one-time PKCE authorization
done together to get a refresh token, verified end-to-end against the
live API. `gexis`'s Spotify device_id is **not** cached anywhere it
matters - `spotify_api.py` resolves it by name on every call, since a
reflash resets go-librespot's zeroconf identity (confirmed: it changed
after this session's own reflash) the same way Finding 005's card index
and the pre-pinning ephemeral API port did; a fresh reflash still needs
one manual phone-side pairing (Spotify app, select "gexis" once) before
the name lookup finds anything, since the Web API alone can't bootstrap
that handshake.

**New test tooling, `tools/phase-2c/`** (gitignored credentials file
`spotify.local.env`, added to `test-gitignored-credentials.sh`'s standing
list): `lms_cli.py` (LMS CLI port 9090), `spotify_api.py` (Spotify Web
API, PKCE), `pcm_holder.py` (independent "who holds the PCM" ground
truth via `sudo fuser` + `/proc/<pid>/comm` - plain `fuser` can't see
another process's fds here, Yama `ptrace_scope`, even same-user),
`spectrum_fifo.py` (onset/silence detection via peppyalsa's spectrum
FIFO, chosen over an `snd-aloop` tap - ALSA's `type multi` turned out to
be for channel-remapping, not a clean broadcast-duplicate, and reusing
the FIFO avoids touching the live `output.conf` slave chain during
testing), `attack_test.py` / `bt_attack_test.py` (criterion 7),
`takeover_gap.py` (criterion 8). `spectrum_fifo.py`'s frame format (30 x
4-byte native-endian uint = 120 bytes, read directly from peppyalsa's
`spectrum.c`) corrects an earlier unconfirmed "64 bytes" guess this file
used to carry. The onset detector's own lag was measured at 19.5-40ms
against real hardware (`onset_smoketest.py`, using `/proc`'s PCM
`trigger_time` against a known silence-then-tone WAV, no mic/ADC path
exists on this hardware to calibrate any other way) - small next to the
gaps being measured.

**Criterion 7 (attack test): passing.** 0 violations of "no two renderers
hold the device at once" across every scripted race - LMS↔Spotify both
directions plus a scripted reclaim-spam pattern (15 rounds, clean once
run against an isolated LMS session rather than George's own real
background listening, which had confounded an earlier attempt and
produced what first looked like a live reproduction of Finding 009/010's
still-open LMS-reclaim item - retracted once isolated), and
Bluetooth-involving pairs (George live as the audio source; scripted
`bluetoothctl connect` reliably reconnects the Bluetooth profile but does
**not** reliably resume real audio streaming, so several rounds ended up
uncontested rather than genuine races - noted, not fixed, a harness
limitation not a product defect).

**Four reliability defects found along the way, all in Finding 013:**

1. **squeezelite's restart-rate limit (`StartLimitBurst=5`/60s) can be
   exhausted by legitimate adversarial arbitration activity**, not just a
   misconfigured unit (what it was sized for) - SIGKILL firing while the
   device is still busy raced squeezelite's own restart into 5 failures
   within 15s, permanently failing the unit with no further auto-restart.
   `gexis` silently dropped off the LMS server's player list until a
   manual `systemctl reset-failed`. **Fixed:** burst raised to 20
   (`image/stage-gexis/02-renderers/files/squeezelite.service`, commit
   `2eec5f9`), applied live and ported into the image source.
2. **go-librespot can enter a rapid (50-300ms) internal acquisition-retry
   storm** under repeated Spotify Connect transfer calls - confirmed real
   and self-resolving, confirmed **not** reproducible from a single
   isolated transfer call under the same busy-device precondition.
   **Deferred, George's decision** - hasn't shown up in normal hands-on
   testing across recent builds, only under this session's own
   repeated-API-call testing. Revisit immediately on any real recurrence.
3. **go-librespot's own retry-then-reauth backoff after a failed device
   open is ~56s, not immediate** - the takeover-gap harness's own retry
   cadence (every ~12s) was landing right on top of this, producing a
   sustained 14-round (~13 minute) cycle where arbitration behaved
   perfectly (LMS released cleanly every time) but go-librespot never
   once got real audio playing, confirmed to stop completely the instant
   the harness itself stopped (not spontaneous). Read as the likely
   mechanism behind a much older, previously-unexplained item - go-
   librespot's periodic "loading previously persisted zeroconf
   credentials" cycles with no known trigger. **Harness fixed** (single
   attempt per round, 65s cooldown on failure instead of rapid retry);
   go-librespot itself not touched.
4. **go-librespot can report itself actively playing a real track while
   never having opened the ALSA device at all** - found immediately after
   fixing #3, from a single clean, unhurried arbitration cycle (no
   repeated calls, no storm). Confirmed independently three ways
   (`/proc/asound/.../status` showing `closed`, `sudo fuser` showing no
   holder, the process's own `/proc/<pid>/fd` showing no handle to
   `/dev/snd/`) - not just this project's own `pcm_holder.py`. Sharpens
   Finding 011's own caveat that adapter-level signals aren't proof audio
   is flowing: this shows even a later, steady-state status read can't be
   trusted either, not just the initial acquisition event. Plausibly a
   **better-fitting explanation than #3** for the old "Spotify showing
   'connected' but not sustaining a takeover from LMS" report, since it
   needs only one ordinary takeover, not repeated contention - neither is
   confirmed as the actual historical cause. **Not fixed, not
   root-caused** - needs reading go-librespot's own source to explain,
   not chased further this session.

**Criterion 8 (takeover-gap measurement): in progress, not complete.**
The FIFO-based measurement mechanism itself is validated (source-read
frame format, measured detection lag, and - after two real bugs found and
fixed in the reader design itself: a multi-reader FIFO corruption issue
from reopening per attempt rather than using one persistent reader, and a
wrong assumption that "silence" shows up as zero-valued frames rather
than an absence of frames during a real cross-renderer gap, since no
renderer has the PCM open at all during a genuine handoff) - confirmed
correct via direct instrumented testing. But defects #2-#4 above kept
interrupting actual measurement runs before a clean ≥20-run distribution
could be collected for even the LMS↔Spotify same-rate pair. This is
where testing paused for the session - see "Next actions" below.

### Eighth session, 2026-09-11: LMS→Spotify criterion 8 collection attempted, blocked on a sharper version of Finding 013 §3

The FIFO-reader fixes and `takeover_gap.py`/`bt_attack_test.py` described
above were still uncommitted at the start of this session (git showed
them as working-tree changes, not landed) despite the narrative already
describing them as done - committed now (`ec44674`), no code changes,
just catching git up to what was already true.

**A 5-round trial of `takeover_gap.py`'s `lms-to-spotify` direction
(single attempt per round, 65s cooldown - Finding 013 §3's own fix)
produced 0 successes in 4 rounds** before being stopped deliberately
rather than run blind to n=20. Instrumented, isolated follow-up
(`tools/phase-2c/diag_one_transfer.py`, four clean single-call runs, no
harness retry logic involved) found the failure is **not** the harness
colliding with go-librespot's own retry cadence, as Finding 013 §3
framed it - it reproduces on a single, unhurried, non-repeated transfer
call, deterministically. Full detail, exact timestamps and two distinct
failure modes in **Finding 014**:

- **Mode A:** go-librespot attempts its ALSA open within about a second
  of `will_play` firing; LMS's polite release takes ~3.1s. Every clean
  attempt loses this race. This directly contradicts
  `adapters/spotify.py`'s own comment justifying the `will_play` trigger
  (that the device would already be free by the time go-librespot's own
  retry, or re-entered call, tried again) - confirmed false when
  go-librespot's attempt is faster than the release, which this session's
  evidence says is the normal case. **A second, distinct transfer call
  ~2-3s after the first reliably succeeds** (by then the *original*
  release has finished) - consistent with why field reports have called
  this "finicky" rather than "broken": an impatient second tap plausibly
  rescues most real attempts.
- **Mode B:** some calls instead produce **no `will_play` at all** - only
  go-librespot's own credential-reload/reauth cycle, then nothing, for at
  least 100 seconds watched. Trigger condition not established.

**Criterion 8's LMS→Spotify leg is not currently collectible as "the gap
of one ordinary takeover action"** - a lone attempt's outcome is
dominated by which race outcome it hits, not by the thing criterion 8 is
meant to characterise. Recommend against further blind `takeover_gap.py`
collection for this leg until George picks one of Finding 014's three
options: shrink LMS's ~3.1s release (reopens the kill-vs-pause trade-off
already settled once, 2026-09-08, for a different reason), have
`SpotifyAdapter` itself retry once LMS's release is confirmed complete
(no known local go-librespot endpoint for this yet - unchecked whether
one exists), or redefine what criterion 8 measures for this leg
(first-successful-attempt only, documented as such).

**Not attempted this session, still open:** cross-rate LMS↔Spotify,
Bluetooth-involving pairs (both already blocked on their own prerequisites
per the "Next actions" list below) - stopped once the LMS-Spotify same-
rate leg turned out to be blocked, rather than moving on to legs that
would hit the same underlying defect from a different angle.

`gexis`'s state at the end of this session: LMS paused, no PCM holder,
`tools/phase-2c/` synced to `~/phase-2c` on `gexis` via `rsync` (not
committed there - it's a deploy target, not a repo). No hand-edits to
any shipped config.

### Same day, second session: Finding 014 fixed (George: option 2), then a new blocker found collecting the real distribution

**George picked option 2.** `SpotifyAdapter` now retries itself once the
outgoing renderer's release is confirmed, via `POST /player/resume` -
go-librespot's own local HTTP API, no Spotify account credentials needed
(unlike the test harness's Web API calls, which only work because this
project's own PKCE-authorized `spotify.local.env` exists). Implemented as
a new optional `Adapter.device_freed()` hook (`adapters/base.py`,
default no-op), called by `Supervisor.acquire()` after the outgoing
renderer's release and the incoming renderer's volume restore.
`SpotifyAdapter` is the only override. Unit-tested at the supervisor
call-site level (59 tests total, still no hardware needed for the policy
layer); the actual HTTP call is hardware-verified only, matching this
project's established convention for adapter network code. Full detail
in Finding 014's "Fixed and verified" addendum and ADR-0010's matching
amendment.

**Deployed live on `gexis`** (hot-patched three files into the running
venv, `systemctl restart gexis-core` - no rebuild) after explicit
confirmation, since editing a live systemd service's installed files with
`sudo` on real hardware is exactly the kind of action this project's
auto-mode classifier pauses for. Verified immediately: 5 of 5 real
LMS-to-Spotify handoffs succeeded (previously 0 of 4), gaps
895.5-1900.2ms.

**Moved to collecting the real ≥20-run distribution** criterion 8 needs.
LMS-to-Spotify: **done, 16 of 20 succeeded** -

| | |
|---|---|
| min | 899.7 ms |
| max | 2593.0 ms |
| mean | 1619.9 ms |
| median | 1827.8 ms |
| stdev | 484.5 ms |

(4 rounds skipped near the end, "lms never acquired PCM within 15s" -
turned out to be the same root cause as the blocker below, not a separate
issue.)

**Spotify-to-LMS: 0 of 11 attempted before the run was stopped** - but
this is **not** evidence of a genuine reverse-direction defect.
Diagnosed: `squeezelite.service` had gone into `failed` state
(`Start request repeated too quickly`, restart counter **24** - past the
raised-to-20 limit from Finding 013 §1) partway through the
LMS-to-Spotify leg, so every Spotify-to-LMS round failed simply because
there was no LMS renderer left to acquire anything, not because of
anything specific to that direction. Recovered
(`systemctl reset-failed && systemctl start squeezelite`, plus freeing
Spotify's own hold first via `/player/stop` so the restart wouldn't
immediately fail busy again) - all five units confirmed active,
`NRestarts=0`, before stopping for the session.

**This is Finding 013 §1 recurring, but with a materially sharper
trigger, recorded as an addendum to that finding.** The original
characterization was "legitimate adversarial arbitration activity" -
attack-test-style rapid racing. This session's rounds were evenly paced
(~6-8s apart, each settled before the next began), much closer to
ordinary repeated use than an attack, and it still tripped the limit.
`gexis-core`'s own log shows round 16 specifically: LMS still held the
device after the full 3s polite grace (every one of the 15 rounds before
it had freed within 3.1-3.2s) - escalated through `LmsAdapter`'s
always-SIGKILL `signal_stop` twice, finally freeing at 8.3s, by which
point squeezelite had already restarted and failed busy several times on
its own. Why round 16 specifically failed to free within the normal
window after 15 consecutive successes is **not established** - recovery
took priority over root-causing it this session.

**Blocks resuming criterion 8's Spotify-to-LMS leg** (and any repeat of
the LMS-to-Spotify leg past ~16 consecutive rounds) **until George
decides how to handle this** - raising the burst limit further is
possible but is explicitly a mitigation, not a cure, per Finding 013 §1's
own original text; the underlying race (SIGKILL firing while the device
may still be mid-release) is the more correct fix but wasn't chased
today. Not attempted again this session, deliberately, rather than risk
tripping the same failure repeatedly and needing another manual
recovery each time.

### Same day, third session: George picked "fix the race" - implemented, verified, criterion 8's same-rate LMS↔Spotify leg completed

**Root cause, found by tracing what happens *between* the arbitration
ladder's own checkpoints, not just at them:** SIGKILL (the 2026-09-07/08
fix for squeezelite exiting cleanly on SIGTERM and never returning) makes
`Restart=on-failure` fire correctly, but that automatic restart then runs
on systemd's own fixed `RestartSec=2` cadence, completely decoupled from
the arbitration ladder's own timing - squeezelite tests whether it can
open the ALSA device at every startup, and for as long as the device
stays legitimately busy it keeps failing and systemd keeps restarting it,
burning through the burst limit on a clock nothing in `gexis-core` was
watching or controlling.

**Fixed:** `LmsAdapter.signal_stop` now calls a new `stop_unit`
(`systemd.py`) - `systemctl stop`, not a raw kill signal - so nothing
restarts automatically at all once it's called. A new `device_freed`-
symmetric adapter hook, `restart_after_release` (`adapters/base.py`,
default no-op), brings squeezelite back explicitly instead, called by
`Supervisor.acquire()` as the very last step, after the incoming
renderer's own retry chance and volume restore - `LmsAdapter` is the only
override. **Residual risk named, not assumed away:** if that one explicit
restart also finds the device still busy, `Restart=on-failure` (still
configured, for genuine unrelated crashes) does still govern recovery
from that fresh failure - a much rarer combination than before, not
proven impossible. Full detail in ADR-0010's matching amendment and
Finding 013 §1's own addendum. 63 tests pass.

**Verified on hardware, deployed live (confirmed, then done) after the
same kind of explicit go-ahead as Finding 014's deploy:**
- The core guarantee directly confirmed: stopped squeezelite by hand
  while it held the device, watched it stay `inactive` for 9 seconds (far
  past `RestartSec=2`), no auto-restart - then a plain `systemctl start`
  brought it back cleanly.
- The named residual risk reproduced on purpose, not just theorized: a
  manual `systemctl start` issued while Spotify still held the device
  *did* trigger `Restart=on-failure` and climb `NRestarts` - freed
  immediately by stopping Spotify's own hold rather than let it climb
  toward the limit again.
- Through the real `Supervisor.acquire()` path (not manual testing): 15
  consecutive LMS-to-Spotify rounds, then 20 consecutive Spotify-to-LMS
  rounds - **zero restart-storm recurrences, all five units healthy
  throughout, `NRestarts` unchanged across both batches** (the
  kill-escalation path wasn't needed in either batch, consistent with
  escalation being rare rather than the fix being unexercised).

**Criterion 8's same-rate LMS↔Spotify distribution collected cleanly on
both legs as a direct result - written up in Finding 015:**

| Direction | n | min | max | mean | median | stdev |
|---|---|---|---|---|---|---|
| LMS→Spotify (combined, 3 batches across the session) | 36 | 895.5ms | 2593.0ms | 1631.5ms | 1827.8ms | 400.3ms |
| Spotify→LMS (one clean batch) | 20 | 4107.5ms | 4235.5ms | 4173.3ms | 4170.9ms | 33.2ms |

Both directions confirmed same-rate (44.1kHz both sides, read directly
from `/proc/asound/.../hw_params` and go-librespot's own `/status`, not
assumed). **A real, notable, unexplained asymmetry:** Spotify→LMS is both
~2.5x slower and ~12x more consistent (stdev) than LMS→Spotify - plausibly
LMS/squeezelite's own acquisition-side startup work dominating a
deterministic total, versus LMS→Spotify's spread being a visible
fingerprint of Finding 014's retry mechanism interacting with variable
release timing - neither root-caused, see Finding 015 for exactly what is
and isn't established.

**Criterion 9** (write the actual finding once real numbers exist) is
satisfied for this one pair/rate combination - cross-rate and
Bluetooth-involving pairs still need their own measurement. **Criterion
10** (UI transition screen - George's call) now has real numbers to
decide against for this pair, not yet decided.

**None of this session's three fixes (Finding 014, Finding 013 §1's
resolution, plus the harness/tooling from earlier) are in a rebuilt image
yet** - all deployed live via hot-patch only. Next rebuild should fold
all of it in before further hardware sessions rely on it surviving a
reflash.

### Same day: image rebuilt and reflashed, then both fixes above reverted after live regressions

**Rebuilt and reflashed** (`v0.2.1-28-ge916f86-dirty`, 846s/14m6s warm
build) - all today's fixes baked in for real, not hot-patched. Confirmed
on the fresh boot: all five units active, `pip show gexis-core` and a
grep of the installed `gexis_core` package both confirmed the new code
was actually there. A fresh reflash reset go-librespot's zeroconf
identity (expected, per Finding 005's own pattern) and BlueZ's pairing
state (expected) - Spotify re-paired with one phone-side tap; Bluetooth
needed three connection attempts before settling into reliably connecting
(George's own report) - not investigated further, noted as a data point
since it's stable afterward.

**Build filenames now carry the version too** (George asked, separately
from the fixes above) - `Makefile`'s `image:` target passes pi-gen's own
`IMG_SUFFIX` via `PIGEN_DOCKER_OPTS`'s `-e` flag, no `image/config` or
submodule edit needed. This build predates that change (built right
before it), so its own filename is still date-only - the *next* rebuild
is the first real test of it.

**A full library scan (tens of thousands of tracks, LMS's own `songs` JSON-RPC query,
paginated) found zero non-44.1kHz content anywhere** - criterion 8's
cross-rate LMS↔Spotify leg has no existing content to test with. Not
resolved - George's call on whether to add dedicated test content or
defer this leg.

**Two serious live regressions found during continued use, both traced
to root cause and reverted the same day - full detail in Finding 014's
and Finding 013 §1's own follow-up sections, ADR-0010's matching
amendments, and a new standalone summary (`docs/findings/phase2c-issues-
overview.md`) written specifically to hand to a fresh session:**

1. **Finding 014's fix** (`SpotifyAdapter.device_freed()` calling
   go-librespot's local `/player/resume`) could get real audio playing
   without completing the Spotify Connect handshake that tells Spotify's
   own backend gexis is genuinely active - confirmed directly in
   `gexis-core`'s log (`will_play` with no following `device became
   active`). Symptom exactly as George reported: audio plays, the
   Spotify app shows "gexis disconnected," and "next" moves playback to
   the phone. Reverted to the inherited no-op - Mode A's original race
   (a lone LMS-to-Spotify attempt loses to LMS's release almost every
   time) is unresolved again.
2. **Finding 013 §1's fix** (`stop_unit`/`restart_after_release`)
   passed 35 clean scripted rounds, then recurred for real under
   continued live use with Bluetooth reconnecting several times -
   squeezelite hit the identical restart-storm failure again, tripping
   the burst limit. The residual risk that fix's own docs named
   ("not proven impossible, only made meaningfully rarer") turned out to
   matter. Reverted to plain `kill_unit(force=True)` +
   `Restart=on-failure` - the original, longer-tested (if imperfect)
   behaviour.

Both reverts: code changed, 63 tests still pass, deployed live on
`gexis` (hot-patch) to unblock George immediately, then **rebuilt again**
per George's explicit request so the reverted (safe) state is what's
actually flashed, not the regressed one. See "Next actions" below for
what a real fix for either would need to account for that this attempt
didn't.

### Ninth session, 2026-09-11: Finding 016 — the polite rung's grace period was a blind sleep, not a poll

**Diagnosed on the device with George**, debugging the restart storm
further, and found something upstream of it: `Supervisor.
_release_with_ladder`'s polite rung (`arbitration.py`) checked `_busy()`
once before `asyncio.sleep(ladder.polite_grace)` and once after, with
nothing in between. The `"freed within polite grace (%.1fs)"` log line
read as a per-renderer release measurement; it was actually measuring the
3.0s sleep itself. Evidence: seven consecutive hand-driven LMS releases on
the current build logged 3.1-3.2s six times running (the sleep plus
overhead) and 0.1s once (the pre-sleep check catching a device that was
already free before the ladder started) — against squeezelite's own
~700ms passive-release figure from an earlier session (ADR-0010's
2026-09-08 amendment), which that 3.1-3.2s cluster should never have been
that far from. Full detail, scope, and what this implies for Finding 015's
numbers in **Finding 016**.

**Why it mattered beyond the misleading log line:** every LMS takeover
was landing at 3.1-3.2s against the ladder's 3.0s `polite_grace`
ceiling — effectively no margin, and a plausible contributor to the
restart-storm fuel (`LmsAdapter.signal_stop` always sends `SIGKILL`
regardless of ladder rung, which fires `Restart=on-failure` on escalation)
under the Bluetooth-churn load pattern that broke Finding 013 §1's fix.

**Fixed:** the polite rung now polls `_busy()` every
`POLITE_POLL_INTERVAL` (0.1s) up to the same `polite_grace` ceiling,
returning as soon as the device reports free, instead of sleeping the
full grace blind. Ceiling, escalation semantics and the SIGTERM/SIGKILL
rungs are unchanged — same ladder, checked more than twice, not a
redesign. Shared code, so all three renderers get it. ADR-0010 amended
(sixth amendment). New unit test
(`test_polite_grace_polls_instead_of_sleeping_blind`,
`core/tests/test_arbitration.py`) verifies the poll-and-return-early
behaviour via recorded `asyncio.sleep` calls, not wall-clock timing — 64
tests total, all passing, still no hardware needed.

**Explicitly not touched, per George's order of work:** Finding 014's
LMS-to-Spotify first-attempt race and Finding 013 §1's explicit-restart
approach — both stay reverted; this change is evaluated on its own before
either of those is revisited.

**Not yet hardware-verified.** Per George's order of work: deploy to
`gexis`, re-run the Bluetooth-churn pattern that broke Finding 013 §1's
fix (LMS playing → Spotify → rapid Bluetooth connect/disconnect ×5-10 →
back to LMS, ×3, watching for escalation or restart-rate-limit errors —
a failure rate is part of the finding, not a reason to change behaviour
until it's clean), then re-collect the LMS release-timing distribution
before this goes into a `stage-gexis` rebuild. Expected: normal LMS
handoff drops from ~3.2s to ~0.7s.

### Tenth session, 2026-09-11: George's four blockers — two root-caused and closed, one fixed, one blocked on evidence

George reflashed (new build, new SSH host key) and reported four blockers
that cannot be deferred. Full detail, measurements and scope in **Finding
018**; summary:

**Important context for anything measured this session:** the reflashed
image **predates Finding 016's polling fix** (`POLITE_POLL_INTERVAL`
absent from the installed `arbitration.py`), so the blockers were all
observed with the old blind 3.0s polite-grace sleep still live.

1. **LMS elapsed time jumps ahead then back — LMS's own behaviour, not
   ours.** Reproduced with a plain LMS pause/resume and *no arbitration
   involved at all*: paused at 157.69, waited 30s, and the first reading
   on resume was 186.93 (= position + away time), correcting to 158.33
   within 0.3s. The server's stored position never drifts while paused.
   All we control is how long the wrong value stays visible — it lasts
   until squeezelite can actually start, i.e. until the outgoing renderer
   releases. Shortening the release shortens the symptom; nothing in
   gexis-player can remove it.
2. **Spotify position resets — Finding 014's Mode A race, now measured
   end-to-end, and all three levers are closed.** LMS releases in 1.44s
   (n=4, tight); go-librespot attempts its ALSA open ~1s after
   `will_play`; it loses by ~0.4s and the retry reloads at position 0.
   Tested and ruled out this session: `-C 0` (squeezelite then *never*
   releases — 4/4, reverted, `-C 1` confirmed restored); an earlier
   acquisition signal (traced `/events` — `will_play` is the only event
   before the failed open); and nudging LMS to retry (no effect —
   squeezelite already recovers in ~0.96s on its own). **Needs George's
   decision, not another unilateral attempt.**
3. **Bluetooth first connect after reboot — not root-caused, evidence
   doesn't exist yet.** Every static cause ruled out (ordering
   `After=bluealsa` present, rfkill clear, phone paired *and* trusted,
   both gexis BT units enabled), and on the one available boot the first
   connect actually *succeeded* at the profile level. `journalctl
   --list-boots` shows a single boot because the card was just flashed —
   but `/var/log/journal` exists and `Storage=auto`, so logs persist from
   here on and the next reboot's attempt is capturable.
4. **Spotify's volume range smaller than Bluetooth's — root-caused,
   fixed, verified.** `VolumeBridge`'s blanket 750ms echo window
   discarded *every* incoming volume event after one of our own writes,
   so a fast slider drag lost everything after the first value,
   including the one the user released on. Measured: fast ramp to
   100/100 left the DAC at 226/240 (7.0dB low), reproducibly; the same
   ramp 1.5s apart reached 240/240. Both dummy controls lost their echo
   windows in the 2026-09-08 `DummyMixerBridge` fix — whose docstring
   describes this identical bug — leaving Spotify the only renderer that
   couldn't reach full scale. Replaced with value-matched suppression
   (drop exactly one echo carrying the value we wrote; anything
   different is genuine). **Verified on hardware:** fast ramp now
   reaches 240/240 (3/3), and the ratchet-to-zero regression was checked
   explicitly — a deliberate `amixer sset DAC 200` held at 200 across 16
   readings over 8s.

**Deployed live on `gexis` (hot-patch, not an image):** the blocker 4
volume fix and Finding 016's polling fix. Backups at `/tmp/volume.py.bak`
and `/tmp/arbitration.py.bak` on the device. Box left with all units
active, `NRestarts=0` everywhere, volume at a sane -13.5dB.

### Design input from George, 2026-09-11/12 — LMS power as the arbitration mechanism

> **DECIDED, 2026-09-12. Now written up as
> [ADR-0027](docs/decisions/0027-lms-power-as-arbitration-mechanism.md)** —
> George chose "`pause` + `power 0`, restore the remembered state". Read the ADR
> for the decision and Finding 018 for the evidence. The input below is kept as
> the record of how the decision was reached, including his own reasoning and
> the two proposals of his that measurement refuted. **Still no implementation
> code** — the ADR is written, the code is not.

Recorded verbatim in substance so it isn't lost. Evidence behind it is
Finding 018's third pass.

George's rules:

1. **A deactivated device in LMS stays deactivated until the user
   activates it again.** No automatic activation that isn't visible to
   the user. (His own 3-4s auto-reactivation proposal is withdrawn —
   measured to evict Spotify, see Finding 018.)
2. **This kills LMS as the default/base renderer.** There must be a state
   where *no* renderer holds the device because all of them are off. UX
   implications to be handled when the interface is designed.
3. While another renderer holds the device, the squeezelite client is
   powered off.
4. **Powering on IS the acquisition, not pressing play.** For consistency
   with Bluetooth (A2DP connect) and Spotify (device selected), the
   activation is what takes the device; play is a separate user intention
   afterwards. Playback on takeover continues from wherever LMS was.
5. **Do not track who deactivated the device.** What matters is the
   device's state at any moment, not whether the user or the system
   caused it — the system's power-off is itself user-triggered (a
   takeover). We must not silently re-activate what the user turned off,
   which rule 1 already guarantees.
6. Crash handling: George unsure whether his other answers change this.
   (They do — see the feedback note below.)
7. Bare power-on counts as an acquisition; docs need amending to say so.
8. Asked for a fuller explanation of the Bluetooth side.

**Claude's feedback, given the same day:** rules 1 and 5 are mutually
consistent — provenance tracking is unnecessary *precisely because* rule 1
means we never auto-activate, so there is no user action to accidentally
undo. Rule 4 is better than the version Claude proposed: it removes the
restart-from-0 problem at its source (the user activates rather than
pressing play against a powered-off player), makes LMS's row in
ADR-0010's acquisition table uniform with the other two renderers, and
should retire both the 0.4s acquisition debounce and the spurious-reclaim
class of bug, since a stray server-side `mode: play` would no longer be an
acquisition signal at all. Rule 6 largely dissolves: once "off" is a
legitimate, user-restorable state rather than a broken one, a crash while
the player is off leaves a valid state. Rule 2 is the largest change —
it retires the base-slot premise ADR-0010 is built on, so this likely
wants its own numbered ADR rather than an amendment to that one.

**Refinement from George, same conversation:** on activation the player
should be in whatever transport state the user left it in — playing if
they left it playing, paused if they left it paused — and since "in most
cases the player is paused," we should not trigger a play.

**Measured consequence (Finding 018):** a *paused* LMS holds no ALSA
device at all (`-C 1` closes it), so a takeover from a paused player is
already clean — first open succeeds, `active` fires, 0.93s. Blocker 2 only
ever manifests when LMS is **playing** at the moment of takeover. So "most
cases are paused" describes the cases that were never broken; the broken
case is always the playing one, which George's own rule says must come
back playing. LMS preserves transport state across a power cycle natively,
so the rule needs no bookkeeping — the open decision is only whether the
resume comes from LMS's own restore (leaves the broken case broken, 0-5s)
or from us replaying one remembered bit (0.07-0.17s).

**Verified since (Finding 018):** the CometD `playerstatus` push *does*
carry `power`, and a change triggers a push in ~0.52s — but squeezelite
attempts its ALSA open 58ms after power-on, so we cannot act first, and a
lost attempt costs up to 5s on an untunable retry tick.

**George's decision, 2026-09-12:** `pause` + `power 0` on release, restore
the remembered transport state on return — i.e. we issue the `play`
ourselves in the case where the player was left playing, so that
squeezelite's first ALSA attempt lands on a device that is already free
(0.07-0.17s) instead of 460ms before it is (0-5s). Written up as ADR-0027.

**What implementing it touches, for whoever picks this up:**

- `adapters/lms.py` — acquisition moves from `mode -> play` to `power -> 1`
  (the 0.4s debounce and its confirming RPC go away with it); `release()`
  becomes record-state → `pause` → `power 0`; a new step restores the
  recorded state once the supervisor confirms the release.
- `arbitration.py` — `Supervisor._active` currently treats `None` as "LMS is
  current" (`active` property returns `BASE_RENDERER`). That has to become a
  real tri-state: nobody / lms / other. `_release_with_ladder` on an empty
  slot is a no-op.
- `core/tests/` — the base-slot assumptions are baked into
  `test_arbitration.py` (`test_base_slot_is_lms_by_default`,
  `test_takeover_returns_to_lms_not_a_stack`, and `build()`'s fixture).
- ADR-0010's kill ladder for LMS stops being reachable in normal operation;
  leave it in place as the escalation safety net, but it should effectively
  never fire.

**Both remaining open items DEFERRED by George, 2026-09-12** — not
blocking implementation: whether powering off mid-playback is audible at
the cut, and whether blocker 1's residual 0.3-1.6s elapsed flicker needs
the seek re-anchor (the seek removes it entirely but makes LMS re-request
the stream, with its own possible artefact). Revisit only if either proves
audible or annoying in real use.

**Also noticed, not acted on:** squeezelite's `ExecStart` now carries
`-O hw:gexislmsvol -V Master -C 1 -n gexis` — the `-O hw:gexislmsvol -V
Master` part reflects the per-renderer dummy-mixer volume work (Finding
008 §3 / ADR-0018's amendment) already landing in `ExecStart` as shipped.
Looks consistent with that fix, but George hasn't specifically tested the
volume-coupling item as closed on this exact build — worth confirming
separately, not assumed done here.


## Closed next-actions: ADR-0027 and Phase 2c criteria 7-10

0. **~~Implement ADR-0027~~ — DONE, Phase 2d CLOSED 2026-09-12.** Built,
   flashed (`v0.2.1-51-g89dca15-dirty`), and verified on the image: 84 unit
   tests, the installed core diffed file-by-file against the branch HEAD,
   13/13 end-to-end, plus George's listening pass. Branch
   `phase-2d-lms-power`, **not yet merged** — see the branch note below.
   Blocker 3 (Bluetooth first connect) root-caused the same day and
   **closed by decision: no change** (ADR-0024). What remains is criteria
   7-10, item 1 below.

   *Historical note on what this item used to say:*
   and it is what unblocks everything below it. See the design-input section
   above for exactly which files it touches, and Finding 018 for the
   measurements. Sequence George asked for throughout: change it on `gexis`
   first, he confirms by ear, then it goes into a `stage-gexis` rebuild.
   Two things need his ear specifically: whether powering off mid-playback
   clicks, and whether blocker 1's residual 0.3-1.6s elapsed flicker is
   acceptable without the seek re-anchor.

   **Phase plan already updated for it (2026-09-12, George's decisions):**
   `docs/DEVELOPMENT.md` gains sub-phase **2d** (criteria 3-4 reworked —
   2b was verified against wording ADR-0027 invalidates, so it is reopened
   under a new number rather than having its history rewritten); criteria
   7-10 are flagged for re-running since Finding 015's numbers predate the
   new mechanism; criterion 3 is rewritten and its empty-base-slot deferral
   **answered**; criterion 4's LMS half is demoted to history while
   Bluetooth's exception stays live; criterion 10 now expects a per-pair
   answer. **Phase 3** must publish "no renderer" and per-renderer
   availability. **Phase 4 gains criteria 6 and 7** — a first-class
   nobody-holds-the-device screen, and **LMS activation from our own UI**,
   which George placed in Phase 4 rather than Phase 6 because without it
   the only route back to LMS is the phone app. That gap between ADR-0027
   shipping and Phase 4 shipping is a knowingly accepted interim
   regression, recorded under Phase 2.

   **Do not re-derive the closed routes.** Finding 018 records, with numbers,
   why each of these is dead: `-C 0` (squeezelite never releases), `stop`
   instead of `pause` (slower and inconsistent), an earlier acquisition signal
   (`will_play` is the only event before the failed open), `/player/resume`
   and `/player/play` (both leave `active` unfired), killing squeezelite
   (restart storms, reverted twice), holding LMS paused until the device frees
   (freezes the wrong elapsed value on screen), and powering the player back on
   mid-session (evicts the renderer that just took over).

1. **~~Phase 2c, criteria 7-10~~ — DONE. PHASE 2 IS CLOSED, 2026-09-12.**
   All ten criteria met on the flashed image `v0.2.1-51-g89dca15-dirty`:
   - **Criterion 7** (Finding 019): 24/24 genuinely contended rounds, zero
     violations. The old attack test had silently stopped contending under
     ADR-0027 and would have reported a false pass.
   - **Criteria 8/9** (Finding 020): n=33 LMS→Spotify (median **224.6 ms**)
     and n=27 Spotify→LMS (median **335.2 ms**), against Finding 015's
     1827.8 ms and 4170.9 ms — 8.1x and 12.4x. Zero product-side failures
     across 72 attempted rounds. Finding 020 supersedes Finding 015.
   - **Criterion 10**: transition screen shown by default, skipped only for
     a pair measured under 1s. Today that exempts same-rate LMS↔Spotify and
     nothing else.

   **Five deferrals are listed in `docs/DEVELOPMENT.md` under the Phase 2
   closure block** — read them before treating Phase 2 as complete in every
   sense. The cross-rate half of criterion 8 is **unmet**, not
   met-with-caveats.

   **Next phase is 3** (core state daemon), whose criterion 1 now has to
   publish "no renderer holds the device" and per-renderer availability —
   see ADR-0027.

   *Superseded wording follows:* Every number in Finding 015 predates the mechanism 2d
   replaced, so they are all stale: the LMS→Spotify handoff is now 0.7-0.9s
   against that finding's 1827.8ms median, and criterion 10's
   transition-screen answer is likely per-pair rather than global
   (LMS↔Spotify is fast now; Bluetooth→LMS is still gated by Bluetooth's
   own 2.5-2.9s release, which 2d does not touch).

   **Branch, to decide before starting:** 7-10 have to be measured against
   2d's behaviour, so the work sits on top of `phase-2d-lms-power`. Cleanest
   is a 2c branch cut from *that*, with the whole line merged back to
   `phase-2-arbitration` once 2c closes — one merge rather than two
   overlapping ones. Note `phase-2c-takeover` still exists, moved back to
   the last pre-ADR-0027 commit, and contains the Findings 013-018 work.

   *Superseded wording:* **Re-measure after ADR-0027 lands** — Finding 015's numbers were taken
   against the old mechanism, and the 0.7s LMS→Spotify handoff seen while
   testing ADR-0027 is far better than that finding's 1827.8ms median.
   PR #6 already merged and `phase-2c-takeover` already branched (see this
   file's own Phase 2c section above) - criterion 7 is passing.
   **Blocked again, both same-day fixes reverted after live regressions -
   see the standalone `docs/findings/phase2c-issues-overview.md` for a
   self-contained brief.** Finding 015's same-rate LMS↔Spotify numbers
   were collected while both fixes were live and are informative about
   real timing, but don't reflect what's actually shipping now that both
   are reverted - don't treat them as a final answer for criterion 9/10
   until a real fix exists and is re-measured. What's left, in order:
   - **Finding 014's Mode A race (LMS-to-Spotify, first attempt almost
     always loses)** - unresolved again. Needs a fix that completes
     Spotify's own Connect handshake, not just gets audio flowing -
     `/player/resume` is confirmed unsafe. Unchecked: whether go-librespot
     exposes any other local endpoint that does this properly.
   - **Finding 013 §1's restart-storm** - unresolved again. A same-day fix
     survived 35 scripted rounds but not real, sustained use with
     Bluetooth churn - a next attempt needs to be tested against *that*,
     not just a clean batch. **Finding 016's polling fix (2026-09-11) is
     the next thing to hardware-verify against exactly that load
     pattern** before deciding whether the restart-storm fix itself needs
     revisiting - it targets one plausible source of the storm's fuel (no
     margin on the polite rung), not the storm mechanism directly, and
     George asked to see what the storm does with real margin restored
     before touching Finding 013 §1 or Finding 014 again.
   - **Cross-rate LMS↔Spotify** - blocked on content, not mechanism: a
     full library scan (tens of thousands of tracks) found zero non-44.1kHz content.
     George's call - add dedicated test content, or defer this leg.
   - **Blocker 3 (Bluetooth first connect) is ROOT-CAUSED, 2026-09-12** -
     the adapter is discoverable for only 180s after boot (BlueZ's
     `DiscoverableTimeout` default, never overridden in `main.conf`, while
     `bluetooth-setup.sh`'s own comment claims persistent discoverability).
     A reflash wipes the bond, so re-pairing is needed, and re-pairing needs
     discoverability that lapsed hours earlier. **Fix is one line and the
     mechanism is confirmed, but the decision is George's** - it widens
     ADR-0024's accepted exposure from 3 minutes per boot to continuous.
     See ADR-0024's amendment and Finding 018's blocker 3 section.
     **Untested prediction worth one cheap check:** a plain *reboot* should
     NOT show this, because the bond survives in `/var/lib/bluetooth`. If a
     reboot does fail, the root cause above is wrong.
   - **Bluetooth-involving pairs** - not attempted this round; paused when
     the two blockers above surfaced. `bluetoothctl connect` reconnects
     the profile but not reliably the actual audio stream (a harness
     limitation, not a product defect) - manual taps needed for real
     contested rounds, and needed three attempts to first connect after
     this reflash (stable afterward, not investigated further).
   - **Criterion 9/10**: on hold until the two blockers above are
     resolved for real and re-measured - Finding 015's numbers exist but
     are provisional, see above.
   - **Image rebuilt twice this session** - once with both fixes
     (superseded), then again with both reverted (current). The version
     tag on whatever's flashed tells you which - check before trusting
     which behaviour is live.



---

# Sessions 12-14 (2026-09-14 to 2026-09-16) — Phase 4 built and closed

Moved verbatim from `HANDOFF.md` when Phase 4 closed. The narrative here is
history: 4c-4f and settings are in `main`, flashed and checked on hardware.

## Start here

**A new image is built and needs flashing before anything else:**
`image/deploy/2026-09-14-gexis-player-v0.2.1-110-gc49c0a0-dirty.img`

It carries the Finding 022 fix. On first boot the panel should come up on its
own showing `http://127.0.0.1:8090/` — no console getty. **`gexis` currently
has its panel hand-pointed at a third-party test URL** (`/etc/gexis/kiosk.env`,
original kept at `.orig`); the reflash reverts that, so a loopback page is the
expected result, not a regression.

**Then: a PR closing this work**, which George wants before the UI designs
arrive. Two things worth doing first:

- **A cold build.** Every build this session used `CONTINUE=1`, which reuses
  the previous rootfs. That is exactly how the stale `default.target` survived
  and got caught by an assertion. `make clean && make image` (~40 min) is the
  only way to prove the stage is correct from nothing, and the PR's whole claim
  is that it is.
- **`playlistcontrol cmd:load album_id:<id>`** — still unverified, still the
  load-bearing assumption of ADR-0030's typed-library half. Needs George
  present; running it starts music.

**Build wart to fix, not blocking:** the copy-out took **3h45m** for 4.5GB on
the last build (12m02s of actual build, 14212s total). `make fetch-deploy` does
the same copy per-file in 44s. `pi-gen` accepts a `DEPLOY_DIR` override
(`build.sh:191`), so bind-mounting the host's `image/deploy` into the container
and pointing `DEPLOY_DIR` at it would remove the 4.5GB stream entirely and
halve disk use. Designed, not implemented.


**Image built (2026-09-15, cold):**
`image/deploy/2026-09-15-gexis-player-v0.2.1-133-gb94c31c-dirty.img` — 4c–4f plus
provisioning of `TIMEZONE` and `IDLE_URL`, **no settings** (built from the main
tree while settings work stayed in a worktree). First cold attempt was killed by
Claude Code's memory guard; the resume failed in stage1 (`raspi-config` deps)
on a rootfs the kill had left mid-apt — removing the container again fixed it.
Flash, then `make provision DEVICE=/dev/sdX` before first boot. **A reflash
drops the hand-installed settings increments** until they are redeployed or
built in.

**Settings (ADR-0035) on branch `phase-4-settings`:** increment 1 (registry,
API, responsive screen) passed George's phone check; increment 2 (idle
timeout, idle URL, both drawer settings wired) **passed his check too —
Phase 4 criterion 5 met**, so every Phase 4 criterion is met or withdrawn. Number/text editors are minimal and undesigned — Claude Design to
draw them.

**Phase 4 steps 4c–4f all passed George's panel pass (2026-09-15)**,
hand-installed on `gexis` and **not yet in an image**: a reflash loses them,
plus the device-only `idle_url` and the Europe/Berlin time zone. PRs #10–#13
are stacked (4c → 4d → 4e → 4f); merge in order. **Phase 4 criterion 5 is the
one left** — the settings surface on a phone, which needs the settings HTTP
API (none exists) and a port of `Settings.dc.html`.

**4e (volume) is deployed on `gexis`** (2026-09-15, branch `phase-4e-volume`,
stacked on 4d): Controls drawer from the now playing volume button, slider over
−45…0 dB shown as slider position, mute restoring the prior level
(ADR-0034). Previous core at `/opt/gexis-core.4d-backup`. **Passed George's
panel pass**, plus two port deviations he asked for — see DEVELOPMENT.md,
"Deviations the port keeps across exports". Only reachable from now playing — Home has no volume button yet.

**4d (idle screen) is deployed on `gexis`** (2026-09-15, branch
`phase-4d-idle`, stacked on `phase-4c-now-playing` / PR #10): `GET /idle`
reports George's page embeddable; `idle_url` added to `/etc/gexis/core.toml`
(backup `core.toml.4c-backup`); core copied into the venv's site-packages
(pip cannot build on the device — no hatchling), previous core at
`/opt/gexis-core.4c-backup`. Device time zone set to Europe/Berlin by hand —
lost on reflash. **4d passed George's panel pass (2026-09-15)**, tested with a 10 s timeout via `?idle_seconds=10` in `kiosk.env`, since restored to 5 minutes.

**4c (now playing) is built and hand-installed on `gexis`** (2026-09-15):
`ui/src/screens/NowPlaying.svelte`, ported from `design/now-playing.html`,
fonts bundled via fontsource. Previous UI kept at `/opt/gexis-ui.4b-backup`.
Rendered in all six design states against a mock feed on the dev machine;
**not yet looked at on the panel** — George's hardware pass is next. With no
renderer the panel shows a "Nothing playing" placeholder (`data-unwired="home"`)
until Home is built. `design/` is **not committed**: it holds two
third-party photos (sample album art, artist photo) and this repo is public —
George to decide. Design package corrections from George: **no format badge
(sample rate/codec) anywhere** — open whether that includes the Peppy screen
(ADR-0019's codec rule); the design's drifting clock is the **fallback** for
the idle URL not loading (ADR-0033). Source pill now pulses while playing.
**Second design export (2026-09-15):** Paused is shown
only by the play control — label and artwork dimming removed from the locked
source, and from the port. `design/source/` is locked: build from it, never
edit it; run `design/verify.html` over HTTP after any package change (35 pass,
3 fail — the export references `./assets/`, which this package lacks). The
export's CSS also omits the pill pulse that the source has; the port follows
the source. **No sample rate or codec anywhere, Peppy screen included**
(George) — ADR-0019's codec rule to be amended in Phase 5.

**2026-09-15, thirteenth session:** image flashed and boots cleanly (George).
PR #9 opened for this branch. **Phase 4 criteria 6 and 7 withdrawn** — no
back-to-music screen, no activate control; 4e is now volume only. The
phone is the only way to start LMS until Phase 7. Awaiting designs: both
`.dc.html` files resent in full each iteration into `design/`, plus PNGs and
change notes for the area that changed. **When no renderer is connected the
panel shows the Home screen** (George, 2026-09-15), a design screen made for
that state and **distinct from the idle screen**. The idle screen (external
URL) takes over after 5 minutes without activity; when it is dismissed, Home
returns. This changes ADR-0019, where "nothing playing" belonged to the idle
screen directly — **needs ADR-0033 before implementation**; open points were
put to George.

No code changed in the twelfth session. It was build-environment repair and four
decisions. Nothing is half-finished, and the working tree is clean apart from
`image/pi-gen` (the Makefile deleting `stage2/EXPORT_IMAGE`, which is normal).

**Do these, in this order:**

0. **ADR-0032 (2026-09-15): the panel renders everything, a remote browser
   renders only settings.** Same page both ways; the phone shows a subset.
   George's inversion of a Claude Design "split by capability" proposal, and
   better than it — under the split some functions would have been phone-only,
   and the phone exists only while the LAN does. With the panel holding
   everything, nothing is phone-only and the device stays self-sufficient by
   construction. **Only the settings screen is responsive**; every other screen
   stays a fixed 1280x800 artboard. Settings becomes one imported component
   measuring its own mount width (720px breakpoint), so a setting added once
   appears on both. All inventory rows render for now, `[N]`/`[?]` included —
   mock stage, will iterate. Row types deliberately not defined yet; the
   settings HTTP API will be built to whatever vocabulary the design settles
   on. **No settings endpoints exist yet** — `settings.py` has the SQLite store
   from Phase 3 but nothing exposes it over HTTP. That is the next backend
   task once the design lands.

1. ~~**Flash and verify `04-ui` on hardware.**~~ **DONE 2026-09-14 — two
   defects found and fixed, see [Finding 022](docs/findings/022-kiosk-never-started-target-and-tty.md).**
   The panel showed a console getty: `firstrun.sh` reaches `raspi-config
   do_boot_behaviour B1`, which reset `default.target` away from
   `graphical.target`; and `getty@tty1` held the VT, so `labwc` exited 0 with
   an empty journal. Fixed by binding the unit to `multi-user.target` and
   adding `Conflicts=getty@tty1.service`. **Verified on `gexis` by an
   unattended reboot** — kiosk active, getty stopped, seat0/tty1, UI served,
   1280x800. Everything downstream of the trigger worked first time, so
   `04-ui` itself is sound. **Still to do: rebuild the image carrying the fix
   and reflash**; the fix is proven on a running device, not in an image.
   *Original text:* The image is built and waiting:
   `image/deploy/2026-09-13-gexis-player-v0.2.1-98-gfec5067-dirty.img` (raw,
   straight into Imager). labwc, the `PAMName=login` seat, 1280x800 and the
   Chromium kiosk flags have **never run** — all written from documentation.
   This is the outstanding half of Phase 4b and needs no designs.
   `journalctl -u gexis-kiosk` first if the panel is black; the unit is
   `Restart=no` on purpose so a failure stays visible.
2. **Verify `playlistcontrol cmd:load album_id:<id>`** against LMS with George
   present. It is the load-bearing assumption of ADR-0030's typed-library half
   and was deliberately not executed — running it starts music unannounced.
3. **Then wait on George's `.dc.html` artboards plus static PNGs** for 4c
   onward.

**Awaiting George's confirmation** (the settings-inventory rule in `CLAUDE.md`
requires his sign-off before anything is appended to ADR-0022's inventory):
ADR-0031 adds no new setting — *Device name* and *Wi-Fi configuration* are both
already `[R]` — but it raises two candidates that are **not** in the inventory
and have **not** been added:

- **Return to setup mode deliberately** `[N]` — a way to reopen the access
  point without waiting for the automatic re-entry condition. Adjacent to the
  deferred *Factory reset* item.
- **Access point security** `[?]` — whether the WPA2-vs-open choice is fixed in
  the build or exposed. ADR-0031 recommends fixed WPA2, i.e. not a setting.

**Unverified claims made this session, do not treat as tested:** AP mode has
never been raised on this hardware (only `WIFI-PROPERTIES.AP: yes` was read);
`libraries` returned `{}`, indistinguishable from an unknown command; only the
top of the `radios` subtree was walked; and whether a hostname change reaches
Spotify Connect and Bluetooth without a reboot is unknown.



## Phase 7 was re-decided (2026-09-14) — ADR-0030

George challenged ADR-0020: *"why did we select slimbrowse and not build
everything based on LMS capabilities so that we are in control of what we
display?"* The challenge was right, and ADR-0020 turned out never to have
written the typed-query alternative up as a considered option.

**The local library is now our own screens over typed queries** (`albums`,
`artists`, `genres`, `titles`, …) — measured against his LMS 9.1.1: thousands of albums, thousands of artists, tens of thousands of titles, all with structured fields rather than a
server-formatted label.

**SlimBrowse survives only for radio, entered at `["radios","menu:radio"]`
rather than `home`.** That is an entry-point choice, not a filter: LMS's own
settings node, `My Apps`, global search and Radio Paradise are not filtered out
— they are never reachable. Podcasts is the one id excluded by name. Nine items
remain. Both areas share one visual language from the provided designs.

**Verify before building on it:** `playlistcontrol cmd:load album_id:<id>` is
the load-bearing assumption of the typed half and has **not** been executed —
doing so would have started music on George's system unannounced. ADR-0030's
"Unverified" section lists it and three others.

Knock-on: ADR-0020's cross-cutting rule now has **no live case for its second
branch** ("exists but cannot be operated here, show it and say where") — both
motivating examples are retired. The rule is kept as a principle; judge future
cases on the reasoning, not the retired rows.

Also settled this session: **ADR-0029**, text fields editable on every surface,
no on-screen keyboard, and a focused field with no keyboard attached does
nothing — a knowingly accepted exception to ADR-0014.

**Credentials now have a phase — ADR-0031, Phase 10.** First boot with no
network raises a setup access point (NetworkManager AP mode; verified available
on `gexis` 2026-09-14, NM 1.52.1, `WIFI-PROPERTIES.AP: yes`, but **never
exercised**). The setup page is served by `gexis-core`, and the typing happens
**on the user's phone** — which is why the panel still needs no keyboard and
why this closes ADR-0022's blocker without reopening ADR-0029. It collects
Wi-Fi credentials *and* the device name (ADR-0022's single name: mDNS, Spotify,
Bluetooth). `firstrun.sh` pre-seeding is unchanged and wins when present, so
the development workflow is untouched. **Pull Phase 10 forward the moment a
device goes to someone who did not build it.**



## Where things stand

**Phase 4 is starting, and five decisions were taken before any code**
(George, 2026-09-12), recorded in
[ADR-0028](docs/decisions/0028-ui-serving-and-command-channel.md) and
`docs/DEVELOPMENT.md`'s amended Phase 4 criteria:

1. **`gexis-core`'s own aiohttp app serves the UI**, same process and origin
   as `/state`. Not a separate nginx/lighttpd.
2. **Commands are REST POSTs**, not WebSocket messages. The socket stays
   publish-only. Decided chiefly because errors ("LMS unreachable") need
   somewhere to go, `/state`'s already-verified shape stays untouched, and
   `curl` is how this project actually debugs — a socket isn't curl-able.
3. **Volume is in Phase 4** (new criterion 8), displayed as a percentage of
   the hardware control. Not a transport control; transport proper stays
   Phase 6. Caveat recorded in the criterion: our percentage won't always
   match a phone's, Bluetooth especially (Findings 006/009/010). **Still
   open:** how the slider's *travel* maps onto a dB-linear scale, where
   raw-linear would cram every usable level into the top quarter.
4. **Criterion 6 reframed, not dropped.** George's objection was that a user
   doesn't need "why nobody holds the device" explained, because browse +
   tap-an-album already works via LMS's own auto-power-on. Correct — so the
   screen's job changed from explaining the state to offering the one action
   that gets back to music, and it is **expected to retire when Phase 7's
   browse lands**. It survives only because browse is three phases away and
   the activate control needs a host that isn't the user's own idle URL.
5. **Bluetooth's sample-rate field carries the codec** on now playing too
   (extending ADR-0019's Peppy-screen rule), so the codec must now be
   captured — new adapter work, but `MediaTransport1` already being watched
   makes it an extension rather than new plumbing.

Also George's correction, folded into criterion 3: **missing metadata is
often transient.** Bluetooth has no artwork, but artist/album/title are
enough for Phase 8's enrichment to find cover art and lyrics — so the
layout must reserve artwork space and not reflow when it arrives later
(ARCHITECTURE.md already required exactly this).

Build order agreed: **4a** model extensions (no UI) → **4b** serving and
kiosk → **4c** now playing → **4d** idle → **4e** back-to-music screen,
activate, volume → **4f** transition state. Table in `DEVELOPMENT.md`.

**4a is done** (194 unit tests, hand-installed and verified on `gexis`).
The payload now also carries `transport`, `codec`, `handoff`, `volume`
and `handoff_exempt_pairs`, and the command surface exists:

- `POST /volume {"percent": 55}` moved the real mixer to `132 [55%]
  [-54.00dB]`, with ALSA's own percent readout agreeing with ours.
- LMS deactivated from the server side published `active: null` with
  metadata blanked; `POST /renderer/lms/activate` then returned 200 and
  LMS came back — **the first `power 1` this project has ever sent**, and
  it deliberately fires no acquisition of its own, letting the existing
  CometD watch see the change so there is one acquisition path rather
  than two that can disagree.
- `409` for activating Spotify (declares no such control), `404` for an
  unknown renderer, `400` for a malformed volume body — all confirmed
  with `curl`, which is exactly why ADR-0028 chose REST.

**Not yet seen on real hardware: the handoff pair.** It is unit-tested,
including the case where the release ladder raises (cleared in a
`finally`, because a transition screen stuck on forever is the
unaccountable state ADR-0010 forbids) — but observing it live needs a
real takeover, which needs a phone. Note LMS↔Spotify is on the exempt
list anyway, so the visibly interesting case is a Bluetooth pair.

**Image rebuilt and verified, 2026-09-12** —
`2026-09-12-gexis-player-v0.2.1-88-g4cf667d-dirty` (34m54s, cold build
after a `make clean`). First image containing Phase 3, and the first
with the moved alsa pin: the manifest shows `libasound2t64` at
`1.2.14-1+rpt1+deb13u1` with the **`hi`** flag (held *and* installed),
and `libasound2-data` at the same version, so the dev/runtime mismatch
that existed in the failing run is gone. **It predates 4a** — the
version string names commit `4cf667d`, the pin fix; everything from
ADR-0028 onward has only been hand-installed.

**Phase 3 (core state daemon) is closed — all six criteria met.** Built and
hardware-verified on `gexis`, `phase-3-core-daemon`. Two real defects
found live during criterion 1's verification (Bluetooth's D-Bus interface
bug, the Spotify/Bluetooth relinquish() oversight) were fixed and
re-confirmed the same session — full detail further down this file.
Criterion 2 (adapters declaring capabilities, ADR-0013) followed
immediately after: `Capabilities` derived from the three built-ins'
actual, already-verified behaviour (audio connection, named acquisition
events, which skin fields each can supply), deliberately leaving
`controls` empty since no adapter can act on a user's command yet and
Phase 6 is where that becomes real. Published as a new field in the same
WebSocket payload; confirmed correct on `gexis`.

**Criterion 3 ("no special casing") raised a real scope fork, resolved by
George before any code:** ADR-0016 describes plugins as separate
processes with an IPC contract, which the three built-ins are not — a
full restructure into that model is a much bigger undertaking than
criterion 2 was. Found by grep first, not guessed: real, existing
renderer-name branching already in the codebase (`renderer_volume.py`'s
`MANAGED_RENDERERS` tuple, `volume.py`'s `if renderer == "spotify"`,
`__main__.py`'s by-name construction of two `DummyMixerBridge` instances
and one `VolumeBridge`). **George's call: remove that hardcoded
branching, keep the built-ins in-process** — the separate-process
question stays open for whenever a real plugin needs it. Fixed by extending `Capabilities` with `volume_managed`,
`volume_mechanism` (`DUMMY_MIXER`/`SOFTWARE_API`), and
`dummy_mixer_card`, so `__main__.py`'s wiring derives everything from
each adapter's own declaration. Verified on `gexis`: clean restart,
restore-on-acquire and the `DummyMixerBridge` mirror path both produced
the same values as before the refactor.

**Criterion 4 (moOde-compatible metadata file) researched from moOde's
own source before writing anything**, not assumed: `moode-player/moode`'s
`worker.php` (`updExtMetaFile()`) confirms `/var/local/www/
currentsong.txt` is plain `key=value` lines, atomically written (`.tmp` +
rename + `chmod 0666`) — not JSON, despite a forum thread and some UI
docs describing a JSON shape elsewhere in moOde's own stack. Its closest
analog to our architecture (the "external renderer active" branch — none
of our three sources is moOde's own local MPD library playback) writes
`file`/`artist`/`album`/`title`/`coverurl` plus `encoded`/`bitrate`/
`outrate`. **George's decision, presented with the exact gap named: only
the fields the model already has.** `encoded`/`bitrate` need codec/bit-
depth info nothing in this codebase tracks (only `sample_rate` in Hz);
`outrate` needs live ALSA hw_params, which nothing queries yet either.
Built `metadata_file.py`, wired as a plain `StateStore` subscriber
alongside `StateServer`, with its own change-dedup (moOde's own writer
compares before writing too — SD card wear). Renderer labels
("Squeezelite Active", "Spotify Active", "Bluetooth Active") are moOde's
own vocabulary verbatim. **Verified on `gexis`**: real file at the
expected path, `0666` permissions, correct live content against a
playing LMS track.

**Criterion 5 (SQLite config store) built as generic, currently-empty
infrastructure** - a key-value store (`settings.py`, JSON-encoded values,
one table so a future setting never needs a schema migration) for
ADR-0022's settings inventory, none of which has a UI to change it before
Phase 4 exists. Deliberately not migrating any existing `Config`/TOML
value (e.g. `boot_volume_steps`) into it - that would change where an
already-verified, hardware-tested value lives for no criterion-5 reason,
and stays a live option for whenever a real settings UI needs it.
Wired into `__main__.py` so the DB and schema are exercised for real on
the image. **Verified on `gexis`**: a value set before a service restart
read back correctly after one (`sqlite3` isn't on the image to inspect
the file directly - verified through `SettingsStore` itself instead).

**Criterion 6 (LMS track-change latency) measured and closed the same
session.** One script, run on `gexis` itself (not from a separate
machine, to avoid adding a network hop the real system doesn't have —
this project's own "wrong-host" lesson), alternating `playlist play`
between two distinct local library tracks so every round is an
unambiguous change, T0 at the JSON-RPC call and T1 at the first WebSocket
frame carrying the new track. **20/20 rounds, median 699.5 ms** (min
644.0, max 787.3 — tight, unimodal, no outliers). Recorded as
[Finding 021](docs/findings/021-criterion6-lms-track-change-latency.md).
No numeric bound for "bounded" exists anywhere in this project's own
records, so the finding reports the distribution as the record rather
than asserting a pass/fail line against a number nobody wrote down.

**PHASE 3 CLOSED, 2026-09-12.** All six criteria met on
`phase-3-core-daemon`, hand-installed and verified on `gexis` throughout
(not yet baked into a rebuilt image — see the hand-install note further
up this file). Two live defects found and fixed during verification
(Bluetooth's D-Bus interface bug; the Spotify/Bluetooth `relinquish()`
oversight), both re-confirmed. **Not yet done:** an actual image rebuild
containing this phase's code (everything so far has been the hand-install
loop over SSH), and merging `phase-3-core-daemon` toward `main` once
George decides it's ready. **Next: Phase 4** (UI shell, idle screen, now
playing — display-only, plus LMS activation).

Before writing any code for criterion 1, George was asked what "availability"
(criterion 1's per-renderer field, alongside "no renderer holds the
device") should actually mean for the UI, since Phase 3 itself ships no UI
and the answer only matters through what Phase 4 needs. **George's
decision: "backend reachable"** - not whether a renderer has a live
session - since only LMS ever gets an "activate" control from our own UI
(Phase 4); Spotify/Bluetooth availability only ever feeds a status line,
and richer session-awareness for them was deliberately not built ahead of
a criterion that would use it. Recorded in `model.py`'s module docstring.

Built this session, all unit-tested (no hardware) and passing (124 tests):

- **`core/src/gexis_core/model.py`** - `TrackMetadata` (ADR-0014's seven
  skin fields plus position/duration, `remaining_time` derived and clamped
  to never go negative) and `PlaybackState` (active renderer or nobody,
  per-renderer `available`, the active renderer's metadata or a blank
  placeholder when nobody holds the device).
- **`core/src/gexis_core/state.py`** - `StateStore`, the aggregator: the
  supervisor's `active` changes and each adapter's own metadata/
  availability reports come in here, and subscribers (the WebSocket
  server) are notified only when the combined, published state actually
  changes - a metadata push from a renderer that isn't active is recorded
  (so becoming active has something to show immediately) but does not
  broadcast.
- **`core/src/gexis_core/wsserver.py`** - `StateServer`, an `aiohttp.web`
  WebSocket endpoint at `/state` (no new dependency - aiohttp is already
  pinned). Push, not poll: a client gets the current snapshot on connect,
  then a fresh payload only when the state changes. Tested with a real
  `aiohttp` WebSocket client via `aiohttp.test_utils`, per Phase 3's own
  stated testing approach.
- **`arbitration.py`** gained `Supervisor(..., on_active_change=...)`,
  fired from `acquire`/`relinquish` after `_active` is already updated -
  this is what lets `state.py` reflect a takeover the instant it happens
  rather than on a poll.
- **Each adapter** (`lms.py`, `spotify.py`, `bluetooth.py`) gained
  `on_metadata_change`/`on_availability_change` hooks, matching the
  existing `on_volume_change` idiom rather than changing the abstract
  `Adapter` contract - that formalisation is criterion 2's job, not this
  one's. Field mappings sourced from each renderer's own docs, not
  assumed:
  - **LMS**: JSON-RPC `status` query, requesting `tags:aldcT` so pushed
    frames carry metadata, not just power. Per-song fields
    (title/artist/album/coverid/samplerate) live inside `playlist_loop[0]`
    in the JSON-RPC response, not at the top level - confirmed against
    community JSON-RPC examples (LMS-CLI.md itself only documents the raw
    telnet tagged-parameter format, which flattens differently). **Two
    things flagged as not yet hardware-verified**: the `playlist_loop`
    nesting itself, and tag `T`'s unit - LMS-CLI.md's own table says
    "samplerate, in KHz" but its own worked example returns a raw Hz value
    (44100) for 44.1kHz content: implemented as Hz, matching the doc's own
    example over its own prose, but not checked against `gexis`'s real LMS
    server.
  - **Spotify**: go-librespot's `/events` "metadata" and "seek" events, per
    API.md (fetched from the upstream repo, not assumed) - "seek" carries
    only position/duration, so it merges onto the last "metadata" event
    rather than reporting a mostly-blank update.
  - **Bluetooth**: BlueZ `MediaPlayer1`'s `Track` dict and `Position`
    property (org.bluez.MediaPlayer.rst), read once from the
    `ObjectManager` snapshot when the player appears and kept current via
    `PropertiesChanged`. No artwork or sample rate - matches ADR-0014's
    "Bluetooth supplies no artwork" expectation; the interface genuinely
    has no such fields, not an omission here. **Not yet hardware-verified**
    against a real phone connection - the `PropertiesChanged` handler's
    double-unwrap (a dict-valued D-Bus property nests one Variant level
    deeper than a scalar one) is inferred from dbus_next's documented
    behaviour, consistent with `bluetooth_trust.py`'s existing
    `.value`-unwrapping idiom, but not observed on a live signal yet.
- **`__main__.py`/`config.py`**: `StateStore`/`StateServer` wired in,
  `state_host`/`state_port` (default `0.0.0.0:8090`) added to `Config`.

**Update, same session: hand-installed on `gexis` and LMS metadata verified
live, on George's explicit instruction.** This resolves - for this
instance, not as a standing policy - the "develop-on-hardware workflow
inversion" question flagged above as discussed-but-undecided: George asked
directly for the code to be installed on `gexis` and checked against
`ws://gexis:8090/state`, rather than waiting for a full image rebuild.
Installed via `pip install --no-deps` from a rsynced copy of `core/` into
the existing `/opt/gexis-core/venv` (not yet baked into `stage-gexis` or a
rebuilt image - this is a hand-install for testing, same shape as the
config/systemd-file loop already documented, now extended to the Python
core for the first time). `gexis-core.service` restarted cleanly; journal
shows a clean startup, all three adapters reporting `available: true`,
`wsserver: listening on ws://0.0.0.0:8090/state`.

**Both flagged-unverified LMS mappings are now confirmed correct against
the real server:**
- `playlist_loop[0]` nesting - confirmed. A live query showed title/
  artist/album/coverid exactly where expected, and end-to-end through the
  WebSocket for a real local library track (Snow Patrol, "Eyes Open") -
  title, artist, album, artwork URL, position, duration, remaining_time
  all correct.
- Sample rate is Hz, not kHz - confirmed. `tracks` query on three library
  files all returned `"samplerate": "44100"` (a string, `int()` handles
  it fine) for 44.1kHz content - LMS-CLI.md's "in KHz" claim is simply
  wrong, as suspected from its own contradicting example.
- **New, incidental finding while testing:** the track playing at the
  time was a remote radio stream (`remote: 1`) - confirmed the `remote`
  branch's `current_title` fallback works correctly on live data
  ("Backstreet Boys - Anywhere for You"), and that remote items report no
  `samplerate` at all (not a bug - LMS has nothing to report for a stream
  it hasn't decoded). `remoteMeta` (a field not previously known about)
  duplicates title/artist/album/coverid for remote items - not used, since
  `playlist_loop`/`current_title` already covered it, but worth knowing it
  exists.

**Caused a live playback interruption while testing:** a `playlist play`
JSON-RPC call was issued directly against the real "gexis" LMS player to
get a local-file track queued for the sample-rate check, interrupting
whatever radio stream was playing at the time. Flagging plainly rather
than burying it - George's own player state was changed mid-test.

**Still not verified:** Spotify and Bluetooth metadata (both need a real
phone) and a genuinely external WebSocket client connection (all checks
above ran a client on `gexis` itself against `127.0.0.1:8090` or were
piped through SSH) - George's own next step, watching
`ws://gexis:8090/state` from his own machine while using the phone app.

**Bug found and fixed live, same session: the state WebSocket was
emitting a fresh payload roughly once a second regardless of real
activity.** George spotted it immediately watching the raw browser
console output. Cause: `_watch`'s CometD subscribe request used
`subscribe:1`, and LMS-CLI.md's own wording for that parameter is a
heartbeat interval in seconds ("the interval between automatic
generations in case nothing happened"), not an on/off flag - it was
already in the code before this session, harmless while the only thing
read from each push was `power`, but once metadata (including a ticking
`time` field) started flowing to the WebSocket, the heartbeat alone
produced a new payload every second independent of any genuine change.
Fixed: `subscribe:0`, which keeps push-on-real-change (power, volume,
track load) and drops only the unconditional resend - confirmed on
`gexis`, one message in an 8-second window with LMS playing, against one
every ~1s before. Also added metadata equality dedup to
`StateStore.set_metadata` on its own merits, though the `subscribe:0` fix
is what actually stopped this specific spam (a playing track's `time`
field genuinely differs on every real push, so dedup alone wouldn't have
silenced it).

**George then ran a real round of Bluetooth/Spotify/LMS testing against
the WebSocket and reported three findings - two real defects, one already-
known behaviour:**

1. **Bluetooth reported no metadata at all**, tried from Spotify and
   Plexamp on his phone. Root cause, confirmed by introspecting BlueZ
   directly on `gexis`: `MediaPlayer1`'s own proxy interface defines no
   signals of its own (empty `signals` list), so dbus_next generates no
   `on_properties_changed` for it - the journal showed
   `AttributeError("'ProxyInterface' object has no attribute
   'on_properties_changed'")` every single time a `MediaPlayer1` appeared.
   `PropertiesChanged` belongs to the generic
   `org.freedesktop.DBus.Properties` interface instead - matches
   `bluetooth_trust.py`'s own existing idiom, just for a signal instead of
   a method call. Fixed. Also extracted `on_interfaces_added`/
   `on_interfaces_removed` from closures into bound methods
   (`_handle_interfaces_added`/`_handle_interfaces_removed`) purely for
   testability - the closure shape is exactly how this bug shipped
   unnoticed, since nothing exercised it without real D-Bus. New fake-bus
   regression tests cover the actual `get_interface`/
   `on_properties_changed` call chain now.
2. **Stale data after disconnecting from a renderer, with nothing else
   taking over.** George: "I clearly disconnected from Spotify and was
   still seeing the old metadata... I think this was an oversight in the
   previous work." Confirmed by inspection, not just by his report:
   `on_release` was wired for LMS's own deactivation only -
   `SpotifyAdapter`/`BluetoothAdapter`'s own `run()` docstrings literally
   said "not wired up... out of ADR-0027's scope" verbatim in both files.
   Neither adapter ever told the supervisor "nobody holds it now" on a
   real disconnect, so `active` stayed pointed at whichever one was last
   used indefinitely. **George's call: this was an oversight, not a
   deliberate deferral - fix it.** Fixed both: `SpotifyAdapter` calls
   `on_release()` on go-librespot's own `"inactive"` event; `BluetoothAdapter`
   calls it when its `MediaPlayer1` disappears. Both call it
   unconditionally and safely - `Supervisor.relinquish()` already ignores
   a release from a renderer that isn't currently active, which is what
   makes the echo of our own takeover-driven release a no-op (the same
   mechanism LMS already relied on).
3. **Two consecutive metadata writes for the same song on an LMS
   takeover** - not a bug. The logs show exactly why:
   `lms: position was 0.0s, seeked back to the 35.5s it was released at`.
   LMS's own auto-power-on restarts the track from zero, and ADR-0027's
   resume logic then corrects it with a seek - two genuinely different
   real position values, both correctly published in quick succession.
   This is the same "residual elapsed flicker" ADR-0027's own Open section
   already names and defers ("issuing the `play` re-introduces LMS's
   stale-anchor jump for 0.3-1.6s before it corrects... decide after
   hearing the fix without it") - just newly visible through the WebSocket
   instead of only as an on-screen glitch. No change made; revisit only if
   that deferral itself gets revisited.

All three fixes deployed to `gexis` (same hand-install-over-SSH loop) and
confirmed starting cleanly. **George re-tested and confirmed both fixes
work**: Bluetooth now reports real metadata, and disconnecting from
Spotify/Bluetooth with nothing else taking over correctly returns `active`
to `null` with metadata blanked.

**Phase 3 criterion 1 is CLOSED, 2026-09-12** — see `docs/DEVELOPMENT.md`
for the full acceptance note. All three renderers' metadata, availability,
and "no renderer holds the device" verified on `gexis` against a real
WebSocket client, by George.

---

**Phase 0 is merged** (PR #1, into `main`). All seven acceptance criteria
passed, hardware-verified on `gexis`. Build cost is known: a full
`make image` is ~37-40 minutes on this dev machine under Docker + QEMU
emulation — rebuild-per-iteration is viable for Phase 2 onward, not just
in principle but measured.

**Phase 1 is absorbed into Phase 2** — decided and acted on, but the
`docs/DEVELOPMENT.md` change recording it is **PR #2, still open**, not
on `main` yet. The takeover gap has to be measured on the image, not a
hand-built machine; its three criteria are Phase 2 criteria 8-10.

**Phase 2a (renderer packaging, criteria 1-2) is done and closed** —
merged from `phase-2a-renderers` into `phase-2-arbitration`, its home
phase branch (neither has a PR open yet against `main`). squeezelite,
go-librespot and bluealsa-aplay are packaged
into `stage-gexis` as systemd units. Two hardware-found defects are fixed,
committed, and **reverified on hardware** on `gexis`: `pi` had no
sudo at all (shipped `/etc/sudoers.d/010_pi-nopasswd` directly — verified
empirically that stock Raspberry Pi OS Lite never ships it either, since
this image's `firstrun.sh` replaces the flow that would normally create
it; `sudo -n true` now succeeds on the flashed card), and go-librespot's
`ExecStart` had `-config_dir` (one dash; its CLI parses `-c` as a
distinct short flag, so this got parsed as `-c onfig_dir`) instead of
`--config_dir` (`go-librespot.service` now starts). Both blockers from
that hardware pass are closed. Also verified: all four units
(squeezelite, go-librespot, bluealsa, bluealsa-aplay) enabled and
active, squeezelite `NRestarts=0`; `speaker-test -D output` plays
audibly (criterion 4); `output.conf` has no `type plug`, no card index,
and has `ctl.output` (criterion 5); `libasound2t64` is
`1.2.14-1+rpt1` and held per `apt-mark showhold` (criterion 6);
squeezelite's `ExecStartPre` mixer check is present and passes.

**Phase 2's sub-phase mapping is confirmed as three-way** (2a criteria
1-2, 2b criteria 3-6, 2c criteria 7-10 — recorded in
`docs/DEVELOPMENT.md`). A four-way split was discussed and approved in
an earlier chat, but never written down anywhere, and by the time that
was noticed nobody had the record — it is **unrecoverable, not
withheld**. The three-way split is the version of record; if a fourth
sub-PR resurfaces from memory later, it does not override this — this
note exists so that isn't mistaken for a new discrepancy.

**Criterion 1 is now fully confirmed** (was partial). All three
renderers verified writing to `"output"`, each checked at its own
location, on a fresh boot (14:31:54) of a rebuilt-and-reflashed image:
squeezelite passes `-o output` in `ExecStart`; bluealsa-aplay has a
drop-in override at
`/etc/systemd/system/bluealsa-aplay.service.d/override.conf` that
clears the shipped `ExecStart` and sets `--pcm=output` — the packaged
default was `--pcm=default`, which would have played through whatever
`"default"` resolved to while the unit still looked healthy; go-librespot
has `audio_device: output` with `audio_backend: alsa` in
`/var/lib/go-librespot/config.yml` — not in the unit, which only passes
`--config_dir`, so this one is a two-place check (unit + config). Both
criteria 1 and 2 are met on the current build.

**The mixer-check journal-logging fix (`6ee6d6f`) is now verified on a
real boot**, not just an interactive shell: the success line appears in
`journalctl -u squeezelite -b`, attributed to
`squeezelite-mixer-check.sh[848]`, between systemd's `Starting` and
`Started`. This was the one outstanding piece of that commit — closed.

The sudoers fix's `visudo -cf` validation (`stage-gexis/01-firstboot/01-run.sh`)
was reviewed on a concern that it might skip validation if `visudo` is
absent on the pi-gen build host. Checked, not assumed: `on_chroot` (
`pi-gen/scripts/common:82-108`) runs the check via `capsh --chroot=...`
*inside the target rootfs*, not on the host, so host-side `visudo`
availability is irrelevant. That rootfs already has `sudo`/`visudo`
installed by `stage2/01-sys-tweaks/00-packages` (an earlier stage), and if
it somehow didn't, `capsh`'s non-zero exit would propagate through
`on_chroot`'s return code and the script's `exit 1` — fails closed, no
unvalidated sudoers file can ship. No host-side `sudo` package install
needed; none was made.

**Docker access on `C3PO` is resolved** — the `docker` group membership
picked up after George's terminal restart, and `make image` has since
built successfully (one retry needed: the first attempt failed at
`export-image`'s `losetup` step with `mknod: invalid minor device
number '/dev/loop0 (lost)'`, a transient loop-device race, not a code
issue — `make clean` to drop the leftover `pigen_work` container and
rerunning `make image` succeeded, 40m59s).

**`squeezelite-mixer-check.sh` no longer execs `amixer`** (`6ee6d6f`,
pushed to `phase-2a-renderers`). A successful check now logs a positive
line; the failure path dumps `amixer -D output scontrols` so a misnamed
control and an absent card are distinguishable. Previously a pass
produced no journal output at all, so a boot where the assertion ran and
a boot where it was never wired up looked identical in
`journalctl -u squeezelite -b`. Verified on the rebuilt image (see
criterion 1 note above).

**`go-librespot-config.yml`'s comment was fixed** (`210f7e7`): it said
the unit "passes `-config_dir`" (single dash) — the exact broken form
that cost a hardware round-trip earlier. No functional effect; it would
have misled whoever next debugged that file. The two occurrences in
`go-librespot.service` are correct and untouched (one of them quotes
the broken form deliberately, as part of explaining the fix).

**Branch divergence found and closed.** `make provision DEVICE=/dev/sdb`
failed with "No rule to make target 'provision'" — `HANDOFF.md`
documented the target, but the Makefile on `phase-2a-renderers` only
had `image:` and `clean:`. Cause: `e715344` ("Add make provision") is
on `main` via PR #3 (2026-09-05 20:36); the phase-branch line
(`phase1-absorbed-into-phase2` → `phase-2-arbitration` →
`phase-2a-renderers`) was cut before that and never took it back —
exactly two commits diverged (`e715344` and its merge `5e4be7d`), and
PRs #4/#5 are still open so haven't reached `main` either. Same shape as
the credential-exposure defect above, with a twist: PR #3's gitignore
rule *was* back-ported to the phase branches, but the rest of PR #3 (the
`provision` target, `provision.env.example`, the `image/README.md`
content) was not — the credential half got backported, the functional
half didn't. Resolved by merging `main` into `phase-2a-renderers`
(`514a6ff`) rather than cherry-picking, so the branches converge instead
of drifting further — auto-merged cleanly (`Makefile`,
`image/README.md`), no conflicts. `./test-gitignored-credentials.sh`
passes on the branch. Provisioning then ran and the flash booted with
SSH access.

**New concern, Phase 5, not tested — only inferred from the unit file:**
the shipped `bluealsa-aplay.service` runs `User=root` with
`PrivateTmp=true`, `ProtectSystem=strict`,
`DevicePolicy=closed` + `DeviceAllow=char-alsa rw`. `PrivateTmp` gives
the unit its own `/tmp` namespace; the peppyalsa FIFOs live at
`/tmp/peppymeter` and `/tmp/peppyspectrum`, so when Bluetooth is the
active renderer, its scope writes would land somewhere the
visualisation service can't see. This does *not* explain the meter-FIFO
finding below (that was `speaker-test` as `pi`, unaffected by this
unit's sandboxing) — it's a second, independent Phase 5 problem.

**`docs/DEVELOPMENT.md` on `main` is behind.** It doesn't yet show Phase
1's absorption, Phase 2's criteria 8-10, the tier-3-moves-to-`gexis`
change, or criterion 3's root-access amendment (a reachable SSH shell
with no sudo access is a Phase 0 gap found on hardware, same shape as the
provisioning-credentials gitignore defect below — criterion met literally,
intent unchecked). All of that exists on `phase1-absorbed-into-phase2`
(PR #2) and/or `phase-2a-renderers`. Read the branch, not just `main`, for
the current criteria.

**A live credential-exposure defect was found and fixed across every
affected branch.** `image/provision.local.env` (real SSH key, real Wi-Fi
password) was untracked and *not* gitignored on `phase-2a-renderers` and
three other branches — the ignore rule merged into `main` via PR #3, but
those branches were cut before that merge and never got it back. Fixed on
all affected branches directly. **PR #4** (open) adds a standing
regression test to `main`. **PR #5** (open) adds `docs/LESSONS.md`, naming
the general "verification ran against the wrong reality" pattern this and
two earlier incidents share.

**New defect found on `gexis`, not blocking Phase 2: the peppyalsa meter
FIFO doesn't write.** `/tmp/peppyspectrum` carries data during playback;
`/tmp/peppymeter` does not. Scope: single reader, single stream
(`speaker-test` sine 440 Hz, 48 kHz S16_LE), two runs, read as `pi`, ~8s
window opened before playback — not decisive on its own. Established:
the scope loads and attaches (`libpeppyalsa.so` symlink resolves,
spectrum FIFO writes, no scope-related errors in alsa-lib output);
`meter_show` controls console display only, not FIFO writing (set to 1,
ASCII level bars appear on the terminal and the FIFO stays silent, so
the meter path computes levels — only the FIFO write is missing); both
FIFOs exist as named pipes, `pi:audio`, created at boot (11:11), which
suggests something other than peppyalsa creates them. Unchecked
candidates, none eliminated: peppyalsa's open mode for the meter FIFO
vs. the spectrum FIFO; pre-existing FIFOs with unexpected ownership/mode
affecting behaviour; a meter-side option missing from `output.conf`
(the spectrum block has `spectrum_size`, `logarithmic_amplitude`,
`smoothing_factor`, `window`; the meter side has only `meter`,
`meter_max`, `meter_show`); `decay_ms 400` interacting with the write
path; a build variant with the meter FIFO write compiled out. Every
remaining candidate needs peppyalsa's source — stopped here because
further permutation on the box costs more than reading the code. This
is Phase 5 input, already on `docs/ARCHITECTURE.md`'s open-questions
list as "the peppyalsa FIFO byte format (blocks the visualisation
service)." Not written up as a finding yet — exists only here.

**First data on the FIFO format** (from the spectrum FIFO, which does
write): 64 bytes of one frame, fixed-width 4-byte groups, low byte
first (32-bit LE inferred from the pattern, not confirmed against
source). Values decoded 5, 16, 50, 62, 64, 56, 34, 0, 2, then zeros —
consistent with `spectrum_size 30` and `spectrum_max 100` in
`output.conf`; consistent is not confirmed.

`gexis`'s state as of this pass: the `meter_show 1` exploration was
reverted, config matches the shipped image again, no other hand-edits.

**Develop-on-hardware workflow inversion: discussed with George, no
decision yet.** Would change `docs/DEVELOPMENT.md`'s working contract,
so by its own stop-and-ask rules it wants an ADR before implementation.

**Build self-identification gap.** Nothing on the running system
identifies which build it is — checked `/boot/firmware/` and
`/etc/gexis*` only, no manifest, no version file, no marker (doesn't
establish absence everywhere, just that those are the two obvious
places). Criterion 7 says the manifest ships alongside the `.img`, i.e.
on `C3PO`. But `docs/DEVELOPMENT.md`'s tier-3 rule has the runner assert
its environment against "what the image build's own manifest recorded"
— and the runner is `gexis`, where the manifest isn't reachable. Needs
either the manifest shipped onto the image or a fetch path. **George's
call** whether that's a criterion 7 amendment.

**Method note, candidate `docs/LESSONS.md` instance:** a command run on
`C3PO` instead of `gexis` produced a false finding (`pcm.output` not
resolving), later retracted — the tell was `speaker-test` 1.2.16 on
`C3PO` vs. 1.2.14 on `gexis`. The wrong-host risk is structural to
pasting command blocks between machines, not a one-off slip — same
"verification ran against the wrong reality" shape PR #5 tracks.

**Phase 2b (arbitration core, criteria 3-6) is in progress on
`phase-2b-arbitration`**, branched from `phase-2-arbitration` after 2a
closed. ADR-0021 amended with a venv-packaging addendum: the Python core
builds into `/opt/gexis-core/venv` inside the pi-gen chroot, `dbus-next`
over `dbus-python` (pure Python, no build toolchain needed on the
image), exact-version pins (hash-pinning flagged as a follow-up, not
done). `core/` holds the supervisor (`Supervisor` + `TimeoutLadder`, base
slot always LMS, ADR-0010's policy, criterion 4's polite-stop → SIGTERM →
SIGKILL ladder via `systemctl kill`), fully unit-tested — 9 tests, no
hardware, all passing — plus adapters for LMS, Spotify and Bluetooth, a
volume bridge (criterion 5) and boot volume (criterion 6). Packaged into
`image/stage-gexis/03-core`; the Makefile now bind-mounts `core/` into
the pi-gen container as well as `stage-gexis`, so build-time `pip
install` runs against the same source tree the unit tests run against,
not a copy.

**A second "verification ran against the wrong reality" instance, caught
and corrected in the same session it was made:** the LMS-unreachable
claim two sections above was wrong. The original reachability check was
a bare GET to `/jsonrpc.js` with no body and a 5s timeout — LMS
apparently only handles POST there, so the GET just hung until the
timeout, which read as "unreachable." A real JSON-RPC POST succeeded
immediately, confirmed the "gexis" LMS player exists
(`aa:bb:cc:00:00:01`, `<LMS server address>:9000`), and running the LMS
adapter's `run()` against it end-to-end — handshake, `/slim/subscribe`,
then a real `playlist play` triggered from the test itself — produced a
genuine CometD `mode -> play` push and fired `on_acquire()` within 4
seconds. First time the CometD subscription (previously the file's own
"unverified" flag) has been watched work at all. **Not independently
reconfirmed:** whether `release()`'s `pause` call takes effect within
any particular time bound — the JSON-RPC call returned success, but the
test moved on to clearing the playlist before checking mode again.
`adapters/lms.py`'s own comments now record this precisely rather than
carry a blanket "verified" claim forward. Add this as a second
`docs/LESSONS.md` instance alongside the `C3PO`/`gexis` one above — same
shape, different mechanism (wrong HTTP method instead of wrong host).

**Two decisions closed this session:** the boot volume placeholder
(`boot_volume_steps = 60`, i.e. −90dB on ADR-0018's scale — 0.5dB/step,
0=mute/−120dB, 240=0dB) is confirmed by George as the real safe level,
not a placeholder — code comments updated accordingly. LMS's
address needed its port spelled out (`<LMS server address>:9000`); the core's
config defaults to that address now (there is no sane localhost default
for a renderer that lives on a different machine, unlike go-librespot),
and `image/stage-gexis/03-core/files/core.toml` sets it explicitly too.

**The rebuild including the new `03-core` stage succeeded** (39m33s,
after two false starts: one from a bug in this session's own build-time
assertion — checked `venv/bin/python`, a relative symlink to
`venv/bin/python3`, itself an *absolute* symlink to `/usr/bin/python3`,
which only resolves once `${ROOTFS_DIR}` is the real root — fixed by
checking `venv/bin/pip` instead, a plain file; the other two attempts
were killed by `C3PO`'s own low-memory condition, unrelated to the build
itself, and succeeded once more memory was free). All commits pushed to
`origin/phase-2b-arbitration`.

**Reflashed and hardware-tested.** None of it is clean yet; do not treat
criteria 3-6 as met.

> **The dated session logs for Phases 2a-2d — every hardware round from
> 2026-09-06 to 2026-09-12, with what broke and how it was diagnosed — moved
> to [`docs/HANDOFF-ARCHIVE.md`](docs/HANDOFF-ARCHIVE.md) on 2026-09-14.**
> Verbatim, nothing edited. Look there for *why* something is the way it is;
> the rules those sessions produced are in `docs/LESSONS.md`,
> `docs/findings/`, and "Things that will bite if forgotten" below.



## Next actions, in order

**Immediate (2026-09-13, still open):** flash
`image/deploy/2026-09-13-gexis-player-v0.2.1-98-gfec5067-dirty.img` and verify
`04-ui` on hardware — labwc starting, the `PAMName=login` seat, 1280x800, the
Chromium kiosk flags, and the UI actually served by `gexis-core` under the
pinned Chromium rather than a remote Firefox. None of that has ever run. This
is the outstanding half of Phase 4b. Everything after it (4c onward) waits on
George's `.dc.html` artboards plus static PNG exports.

**Second (2026-09-14):** verify `playlistcontrol cmd:load album_id:<id>` with
George present — ADR-0030's typed-library half rests on it and it was
deliberately not executed, because running it starts music unannounced. See
"Start here" at the top of this file for the full list, including what is
awaiting George's sign-off.

> **Items 0 and 1 are done and archived** — ADR-0027 / Phase 2d, and Phase 2c
> criteria 7-10 (Phase 2 closed 2026-09-12). Both are in
> [`docs/HANDOFF-ARCHIVE.md`](docs/HANDOFF-ARCHIVE.md) with their full
> verification records. **Numbering is kept, not compacted**, so references to
> "item 3" elsewhere still resolve.

2. **Finding 013's four defects** - one fixed (squeezelite restart
   burst), one deferred by George's decision (the go-librespot retry
   storm - revisit on any real recurrence), two documented but not
   root-caused (the ~56s go-librespot backoff; go-librespot reporting
   itself playing while never opening the device) - the latter two would
   need reading go-librespot's own source, the way Finding 011 did for
   its acquisition signals, and weren't chased further this session.
3. **Fill the Finding 003 grid** on `rig`, not `gexis` — characterises the
   metering path, not the product image. 16 of 18 cells remain.
4. **Phase 5 (not blocking Phase 2c):** Finding 007's research is done
   and ADR-0025/0026 record the licence and integration-approach
   decisions. Still needed before vendoring: George's ruling on
   turntable/cassette handlers (ADR-0026 assumes meters+spectrum only
   until then), the labwc screen-ownership mechanism spike (ADR-0026
   flags this unverified), and a Pi-4 frame-rate measurement for
   Blocker 2 (Finding 007) — this last one is also the cleanest way to
   close the residual NEON doubt from the same finding.
5. **Two items deferred out of Phase 2b, not gone — pick up whenever
   they matter again, not urgent:**
   - Fixed output mode has no implementation at all in `gexis_core` —
     real, design-complete work (ADR-0018's table and "Settled
     consequences"), most naturally built once mode *selection* has a
     UI to live in (Phase 4+).
   - Bluetooth's SIGKILL-escalation path (device still held after a
     full ladder run, reproduced once 2026-09-08, not since) — worth a
     deliberate forced-escalation test if it's ever a live problem
     again; not chased further while polite stop keeps working.
   - LMS device-reclaim mystery (Finding 009/010 §4/5) — possibly
     related to the second squeezelite player "Moode"
     (<sofa-pi address>) seen on George's LMS server; still not confirmed
     or investigated further.
   - The LMS/Spotify boot-default-vs-mid-session fallback question and
     Bluetooth's `restore_volume_floor_db` number (Finding 011 §3/§4) —
     both need George to pick an actual value, not a mechanism fix.

**ADR-0010's sync-group-interaction item is moot in the good sense
now** — `-C 1` means squeezelite is never killed in normal operation,
so there's no sync-group loss to accept anymore. See the ADR's own
final amendment.

Decisions pending from George: confirming (or picking a different)
`restore_volume_floor_db` — currently a −40dB placeholder, and now
measured on hardware as genuinely too quiet for Bluetooth's
unmanaged-floor bump (Finding 011 §4), not just unreviewed; whether
`boot_volume_steps`'s -90dB fallback should keep applying to any
never-remembered LMS/Spotify acquisition mid-session, or only to true
cold boot (Finding 011 §3 — a mid-session first-use currently lands as
quiet as a fresh power-on, confirmed on hardware); which component
applies Bluetooth's software volume attenuation below ~96% (Finding
006, no owner yet); pinning down squeezelite's LMS-volume-to-hardware
mapping (Finding 008's B2 fix addresses the *cross-renderer bleed*
symptom this was originally raised under, but the underlying
mapping/curve question is separate and still open); the criterion 7
build-self-identification amendment; whether to act on the
develop-on-hardware workflow inversion (needs an ADR first if so);
turntable/cassette handlers for Phase 5 (ADR-0026); whether the LMS
device-reclaim mystery (Finding 009/010 §4/5) is related to the second
squeezelite player "Moode" (<sofa-pi address>) seen registered on
George's LMS server early in the 2026-09-08 session — flagged to
George, not yet confirmed or investigated further.

Not blocking, needed before their phases: the peppyalsa FIFO byte format
(blocks the visualisation service) and George supplying format icons for
LMS/Spotify/Bluetooth (Finding 007's follow-up notes — the bundled set
covers none of our three sources).

**Build speed — options 1 and 2 implemented and verified, 2026-09-08.**
`make image` ran ~40 minutes; George asked for ways to cut that (stability
still comes first — this doesn't reopen ADR-0001's pi-gen-over-rpi-image-gen
call, see its 2026-09-08 amendment). Five options were researched and
ranked; George asked to implement 1 and 2 and rebuild to see the effect.
Both are now live in the `Makefile` (see its own comment on the `image`
target for the full reasoning) and verified with two real, back-to-back
builds — not estimated:

| Build | What changed | Measured time |
|---|---|---|
| Baseline (2026-09-08, earlier session) | neither option | 39m11s |
| Cold build, option 2 only (`stage2/EXPORT_IMAGE` removed) | drops the unused "-lite" export | **32m01s** (predicted ~32m30s) |
| Warm build, both options (`CONTINUE=1` against the preserved container from the run above) | also skips stage0-2 | **11m33s** (predicted ceiling ~12m39s) |

Both measurements beat the prediction slightly. Confirmed correct, not
just fast: `stage0/prerun.sh` (the ~3.5-minute debootstrap) went from
Begin to End in the same second on the warm build — the rootfs is
reused wholesale — while `stage-gexis/03-core/00-run-chroot.sh` (the
`pip install` of `gexis-core`) still ran in full (30s) against the live
bind-mounted source, and only one `export-image` pass ran. The cache
skips the base OS layers, not our own code.

One wrinkle noticed, not a problem: `work/*/build.log` (mirrored to
`deploy/build.log`) *appends* across `CONTINUE=1` runs rather than
starting fresh, so grepping it for one run's stage timings after several
warm rebuilds will show more than one run's entries mixed together — use
the live `docker logs`/Makefile-reported wall time for a single run's
number, not this file, once several incremental builds have piled up.

**Consequence for the day-to-day workflow:** `make image` now leaves the
`pigen_work` container behind on success (`PRESERVE_CONTAINER=1`) instead
of self-cleaning — `make clean` is the only way left to force a truly
from-scratch build (a pi-gen submodule bump, a suspected caching bug, or
just wanting a clean-room result before a release). Its own comment in
the `Makefile` explains this.

**Not implemented, still open if the remaining ~11-12 minutes (mostly the
QEMU-emulated final export/compress and whatever base-OS work wasn't
cached) is ever worth chasing further:**

3. **Native arm64 build host** — removes the QEMU emulation tax entirely
   (the dominant remaining cost: QEMU user-mode emulation runs every
   `dpkg`/`apt` post-install script instruction-by-instruction). The
   single biggest possible further win, but changes the build environment
   away from the one ADR-0001/Findings 002-003 were measured on — not
   free of its own verification cost.
4. **Local apt caching** (`apt-cacher-ng` or similar) — smaller win here
   than usual: build logs show package *fetching* is already fast; the
   slow part is unpack/configure under emulation, not download. Cheap to
   add, helps most on a slow/flaky network day.
5. **Audit whether stage0/1/2 install anything this product doesn't
   need** — least certain, nothing checked yet, and cuts against
   ADR-0001's "less of the base is ours to maintain" reasoning. Last
   resort, not a first move.



---

# Session 14 close (2026-09-16) — superseded 'Start here' block, moved verbatim

Last updated: 2026-09-16 (fourteenth session — **Phase 4 closed: 4c-4f and
settings built, checked on hardware, merged, and flashed from an image built
from `main`**)

## Start here

**The device is running the current image.**
`image/deploy/2026-09-15-gexis-player-v0.2.1-146-ge89d8bb-dirty.img`, built
cold from `main` (`e89d8bb`), flashed and checked by George on 2026-09-16:
now playing, idle screen, volume and mute, handoff, and settings from a phone.
Provisioning carries the hostname, Wi-Fi, SSH key, time zone (Europe/Berlin)
and the idle URL, which is deliberately not in the repo.

**Phase 4 is closed** (2026-09-16). Criteria 1, 2, 3, 4, 5 and 8 met and
checked by George; 6 and 7 withdrawn. `docs/DEVELOPMENT.md` carries the
closure and what it does *not* claim — read that before assuming anything
about fixed output mode, text entry on the panel, or how much of the settings
inventory is actually wired.

**Open right now:**

- **PR #16** (`settings-seed`) — provisioning can seed settings so a reflash
  restores them. Hardware-checked briefly by George; **not merged**.
- **`playlistcontrol cmd:load album_id:<id>` is still unverified** and is the
  load-bearing assumption of ADR-0030's typed-library half. Needs George
  present: running it starts music.
- **For Claude Design:** number and text editing in settings is described but
  never drawn, so the port improvises both; the export's CSS drops the source
  pill's pulse; `design/README.md` still describes a format badge and the
  paused treatments that were removed.

**Next phase: 5 — visualisation service and the Peppy screen.** Seven
criteria plus the Peppy entry button, moved there from Phase 6 by George on
2026-09-15 as the phase's last step. Nothing in it is started. Two carried
decisions change what it must build: **no sample rate or codec anywhere,
Peppy screen included** (George, 2026-09-15 — ADR-0019's codec rule needs
amending in this phase), and ADR-0033's idle model, which renames that
record's "idle timeout while playing".


Last updated: 2026-09-15 (twelfth session — **04-ui fixed and verified on
hardware; ADR-0029 to 0032 decided; a new image is built and waiting to be
flashed**)



---

# Session 15 close (2026-09-17) — superseded 'Start here' block, moved verbatim

Last updated: 2026-09-16 (fifteenth session — **Phase 5 built: visualisation
service, skin corpus and validator, both engines in one process, rotation,
entry and exit, metadata layer; checked on the panel by George**)

## Start here

**The device runs the 2026-09-15 image plus hand-installed Phase 5 work.**
`image/deploy/2026-09-15-gexis-player-v0.2.1-146-ge89d8bb-dirty.img` is what
was flashed. On top of it, by hand and **not in that image**:

- the Phase 5 daemon code in `/opt/gexis-core/venv` (Peppy control, metadata
  file, settings seed);
- the driver, engines and stock skins in `/tmp/spike/gx`, started by hand —
  **gone on reboot**;
- the meter service, started by hand — also gone on reboot;
- packages `python3-pygame`, `python3-pil`, `wlrctl`, `grim` and
  `python3-pytest` (the last two test-only).

A new image carries all of it except the test-only packages
(`stage-gexis/05-peppy`, `03-core/files/gexis-meter.service`), and the
implicit-entry fix, which the device does **not** have. **Build it and reflash
before trusting anything above as a product.**

**Phase 5 status** — `docs/DEVELOPMENT.md` has each criterion's evidence:

- 1 visualisation service: built; levels verified live; **HTTP push
  untested**. Unit added 2026-09-16 — it had only ever run by hand.
- 2, 3 skins: Gelo5's 84 in `skins/` (config only; images fetched at build),
  validator gates `make image`.
- 4 no visible construction: measured, Finding 025.
- 5 rotation per track: built, Finding 027.
- 6 renderer change exits: **George checked**.
- 7 absent fields: our own metadata layer; **George checked** across all
  three renderers, including the layout fixes (text in its box, MM:SS in
  DSEG7, badges with names).
- 8 button and touch-to-hide: **George checked**. Implicit five-minute entry
  **failed on hardware** (every Spotify track end read as a skip), fixed and
  unit-tested, **not yet observed** — the first thing to check on the new
  image: play for six minutes without touching the panel.
- 9 no sample rate or codec: nothing renders it, ADR-0036.

**Follow-ups, not blocking:**

- `viz_timeout` is read by the daemon but not wired in the settings registry,
  so the phone cannot change it (ADR-0035 says wire it with its feature).
- The stock skins are Volumio-branded; Gelo5's are the image default.
- Titles too long for their box are cut with "…"; the wrapper scrolls them.
- Fonts: DejaVu for text; DSEG7 (OFL) for time. PeppyFont not vendored.
- George once saw the spectrum overlap remaining time on `dash-spectrum`;
  not reproduced in 24 rotations or a direct start.
- **Lesson candidate:** hand-started test processes multiplied because pid
  files captured the wrong pid; George saw overlapping skins. Stop by looking
  processes up, not by trusting a pid file.

**Issues to look at later (Phase 6 hardware rounds, 2026-09-16):**

- **Over Bluetooth, the Plexamp app reports pauses late or not at all** — about
  6 s from its own button, 4.5 s or never for a panel command. The Spotify app
  on the same phone reports in 0.2 s (Finding 028, addendum 2). A2DP's
  stream-idle signal comes 3 s after the report, so it cannot help. With
  Plexamp the panel's icon falls back after 8 s. Next step, with the speakers
  on: does Plexamp's audio stop at the tap?
- **LMS had player `gexis` on fixed volume (`digitalVolumeControl` 0), cause
  unknown.** George found it as "phone volume does nothing while the panel is
  muted, and LMS's volume bar is frozen". Measured 2026-09-16: with 0, LMS
  moves its own number but always sends full level, so no LMS volume change
  reaches the device, muted or not. Mute then became a trap, because the one
  change that ends it never arrived. Set back to 1 with George's OK; re-tested
  while playing: LMS volume reaches the DAC again, and a change while muted
  ends mute (ADR-0034). **George never touched it,** and nothing in this repo
  sets it; it worked on 2026-09-08 (Finding 008). **Check it after the next
  reflash and LMS restart.** Nothing warns when it is 0; a candidate for
  Phase 9.
- **Pausing LMS moved the DAC slightly** (dummy −47 → −50 dB, DAC 152 → 150)
  during the same test. Small, unexplained, not investigated.
- **After a `gexis-core` restart, a phone already connected is not active.**
  The Bluetooth adapter seeds metadata from a `MediaPlayer1` that is already
  present but never calls `on_acquire`. Spotify has the same effect. It only
  matters when the daemon restarts, not at boot.
- **LMS once reported a position about 5 s ahead on resume**, then corrected
  it at the next pause. Not reproduced on a second try; recheck with sound.

**Still open from earlier:** `playlistcontrol cmd:load album_id:<id>` is
unverified (ADR-0030); Claude Design owes drawn number/text editors and a
corrected `design/README.md`.

**Next phase: 6 — now playing, full**: transport controls only. The info
panels moved to Phase 8, and a control that cannot work right now is
disabled, never hidden (both George, 2026-09-16). The agreed plan is under
Phase 6 in `docs/DEVELOPMENT.md`. **Before any of it:** flash
`image/deploy/2026-09-16-gexis-player-v0.2.1-179-g67193d5-dirty.img` (built
from `main` after PR #17; contents verified as a file) and check the
five-minute Peppy entry on it.


# Session 16 close (2026-09-17) — superseded 'Start here' block, moved verbatim

Last updated: 2026-09-17 (sixteenth session, on R2D2 — **Phase 6 built on
`phase-6-plan`; its first image build on R2D2 failed at the loop device and
must be rerun before George's checks and the PR**)

## Start here

**The device runs the 2026-09-16 image (`v0.2.1-179-g67193d5`, Phase 5) plus
Phase 6 core and UI installed by hand.** There is **no Phase 6 image yet.**
**Next action: rerun `make image` on R2D2, verify the image with
`image/verify-image.sh`, hand it to George to flash and check, then the PR
from `phase-6-plan` to `main`.**

**Development moved to R2D2 on 2026-09-17** (see Machines).

**The first Phase 6 build on R2D2 failed (2026-09-17, 11:35-11:55, 1224 s).**
Every stage, including all of `stage-gexis`, finished; `export-image/prerun.sh`
then failed six times with `mknod: invalid minor device number '/dev/loop0
(lost)'`. No image came out (`image/deploy/` does not exist). Log:
`~/gexis-build.log`.

That is the failure `image/README.md` records under "Known issue (resolved)"
from C3PO's first build (2026-09-05), which blames the `loop` module not being
loaded before the build, fixed by `sudo modprobe -r loop && sudo modprobe loop`.
What was measured on R2D2 fits that record, but also a second explanation, and
**the rerun is what tells them apart:**

- R2D2 booted at 11:12; `/etc/modules-load.d/loop.conf` was written at 11:29,
  so it has not taken effect yet. The kernel logged `loop: module loaded` at
  11:54:42 — loaded by the build itself, at the loop step. (Fits the README.)
- This kernel has `CONFIG_BLK_DEV_LOOP_MIN_COUNT=0`: loading the module creates
  no `/dev/loopN` nodes. A `--privileged` container's `/dev` is (assumed, not
  checked) populated when the container starts, so a `/dev/loop0`
  created mid-build would never appear inside it — "(lost)". If that is the
  cause, autoloading at boot does **not** prevent it.
- `/dev/loop0` now exists on the host (created 11:54:42, nothing attached).

**So: do not reboot R2D2 and do not reload `loop` before the rerun** — both
remove `/dev/loop0`. If a plain rerun gets past `export-image`, the README's
root cause is incomplete: propose correcting it (and a durable fix, e.g.
pre-creating a loop node before the build) to George. If it fails the same
way, apply the README's fix — it needs `sudo`, so George runs it.

**Docker access:** the session that found this had no `docker` group in its
process (George is in the group; the process predated it) and `sudo` needs a
password. Check `id` shows `docker` before starting. Run the build detached,
as before, so the session's memory guard cannot kill it:
`nohup setsid bash -c "make image > ~/gexis-build.log 2>&1; echo BUILD-EXIT=\$? >> ~/gexis-build.log" >/dev/null 2>&1 </dev/null &`.
The submodule shows `m image/pi-gen` afterwards (`stage2/EXPORT_IMAGE` deleted
by the Makefile): expected, leave it.

**Verifying the image: `image/verify-image.sh image/deploy/<name>.img`** (new,
2026-09-17). Reads the root partition with `debugfs` at its offset (no root,
no loop device) and compares against the checkout: every unit, config and
Peppy file byte for byte; the six units enabled and `alsa-restore` masked;
`default.target` not written; venv `gexis_core` identical to `core/src`;
`/opt/gexis-ui` identical to `ui/dist`; Peppy engines, font, icons and both
skin corpora. Tested only against a synthetic ext4 image (every FAIL path and
the symlink/dump mechanics) — **its first real run is this image**; read its
output, don't just trust `RESULT`. Also check the version in the `.info`
manifest matches the commit built. The Phase 5 image's own check was never
written down step by step; this replaces it.


# Session 17 close (2026-09-17) — superseded 'Start here' block, moved verbatim

Last updated: 2026-09-17 (seventeenth session, on R2D2 — **the Phase 6 image
is built and verified as a file; George is flashing it**)

## Start here

**The Phase 6 image exists:**
`image/deploy/2026-09-17-gexis-player-v0.2.1-202-gf3674f3-dirty.img` (4.5 GB,
built from `phase-6-plan` at `f3674f3`; `-dirty` is only the pi-gen submodule's
deleted `stage2/EXPORT_IMAGE`). **Built in 467 s, `BUILD-EXIT=0`.**
`image/verify-image.sh` passed every check on its first real run, output read
line by line: 18 files byte-identical, six units enabled with the right link
targets, `alsa-restore` masked, `default.target` not written, venv
`gexis_core` = `core/src` (27 .py), `/opt/gexis-ui` = `ui/dist` (51 files),
Peppy engines, font, icon, 267 Gelo5 and 42 stock skin images; `viz_timeout`
not in the registry, daemon fallback 300 s. The script does not read the boot
partition; checked separately with `mtype`: `cmdline.txt` still has
`systemd.run=/boot/firstrun.sh`, `firstrun.sh` placeholders blank.

**When this session closed, George was about to flash it** (R2D2 rebooted
first). The device may still be on the 2026-09-16 image plus hand-installed
Phase 6 — ask, or check `/etc/gexis` timestamps.

**Next actions, in order:**

1. George flashes and runs `make provision DEVICE=/dev/sdX`, boots.
2. **Add C3PO's key to the device** (George, 2026-09-17: after first boot,
   not in `provision.sh`). `image/provision.local.env` now carries **R2D2's**
   key only (it had C3PO's, copied over with the file; both keys have the
   comment `desktop-to-dietpi` — tell them apart by fingerprint: R2D2
   `SHA256:UVfv…`, C3PO `SHA256:d/pT…`). C3PO's public key is saved at
   `~/.ssh/c3po_id_ed25519.pub`. Append it with
   `ssh pi@gexis.local 'cat >> ~/.ssh/authorized_keys' < ~/.ssh/c3po_id_ed25519.pub`
   and confirm both fingerprints with `ssh-keygen -lf ~/.ssh/authorized_keys`
   on the device. Repeat after every reflash. (A two-line `SSH_PUBKEY` would
   work in `firstrun.sh` — `imager_custom add_ssh_keys` echoes the value, one
   line per key — but `provision.sh`'s round-trip check greps one line and
   would refuse it; George chose not to change it.)
   `~/provision.local.env.bak-c3po-key` (holds the Wi-Fi password) can be
   deleted once George is happy.
3. Check LMS player `gexis` is on "adjust volume" (`digitalVolumeControl` 1).
4. George's checks below, then the PR from `phase-6-plan` to `main`.

**The loop-device question is still open — and this rerun did not settle
it.** The first R2D2 build (2026-09-17 11:35, log
`~/gexis-build-1-failed-loop.log`) failed at `export-image/prerun.sh` with
`mknod: invalid minor device number '/dev/loop0 (lost)'`. The rerun
(12:40, log `~/gexis-build.log`) attached `/dev/loop0` first time. The
previous handoff said a passing rerun would show `image/README.md`'s root
cause (module not loaded before the build) is incomplete — **that was wrong**:
the rerun started with the module loaded *and* `/dev/loop0` present, so both
explanations predicted a pass. What discriminates is **the first build after
R2D2's reboot**: `loop` autoloads from `/etc/modules-load.d/loop.conf`, but
with `CONFIG_BLK_DEV_LOOP_MIN_COUNT=0` no `/dev/loopN` exists. Before building,
record `lsmod | grep -w loop` and `ls /dev/loop*`. A pass means the README is
right; a `(lost)` failure means the missing node is the cause, and autoloading
does not prevent it — then propose to George correcting the README and a
durable fix (e.g. pre-creating a node before the build; needs `sudo`).

**Docker group:** the closing session's process predated George's `docker`
membership; the build ran via `newgrp docker` (no sudo), piping the detached
command into it. After the reboot `id` should show `docker` directly — check.
Run builds detached as before so the session's memory guard cannot kill them:
`nohup setsid bash -c "make image > ~/gexis-build.log 2>&1; echo BUILD-EXIT=\$? >> ~/gexis-build.log" >/dev/null 2>&1 </dev/null &`.
Move the previous log aside first. The submodule shows `m image/pi-gen`
afterwards: expected, leave it.

**Development moved to R2D2 on 2026-09-17** (see Machines).

**Checks for the flashed Phase 6 image:**

1. **Peppy screen:** it comes up after 5 minutes of playback with no touch.
   This was seen on the old image with a 1-minute test timeout; the timeout
   is back to the default.
2. **Transport on all three renderers:** play/pause (the icon flips on
   press), next and previous. On LMS radio, Next, Previous, Shuffle and
   Repeat are dimmed.
3. **Not yet checked anywhere: shuffle and repeat on Spotify and Bluetooth**
   (added 2026-09-17). Use the phone's Spotify app, then Bluetooth with the
   Spotify app, then Bluetooth with Plexamp. On Bluetooth, the buttons may be
   dimmed if the app exposes no shuffle or repeat.
4. **With the speakers on:** radio resuming after a pause; the dropout when
   LMS restarts a stream; the one-off LMS resume-position jump; whether
   Plexamp's audio stops at the tap.
5. **LMS volume:** check that player `gexis` is still on "adjust volume" after
   the reflash (see issues below).

**Phase 6** (DEVELOPMENT.md has the evidence): criteria 1 and 2 are built and
checked on the panel, except item 3 above. Criterion 3 (info panels) moved to
Phase 8; criterion 4 (the Peppy button) was done in Phase 5.
[ADR-0037](docs/decisions/0037-transport-commands.md) covers transport, with
two amendments by George: the play icon flips on press, and Spotify and
Bluetooth get shuffle and repeat.
[Finding 028](docs/findings/028-transport-commands-on-three-renderers.md) has
the measurements.

**Phases renumbered 2026-09-16:** 9 is settings wiring and UI polish (new);
10 is the plugin contract; 11 Plexamp and 12 (new); 13 is first
boot.

**Issues to look at later (Phase 6 hardware rounds, 2026-09-16):**

- **Over Bluetooth, the Plexamp app reports pauses late or not at all** — about
  6 s from its own button, 4.5 s or never for a panel command. The Spotify app
  on the same phone reports in 0.2 s (Finding 028, addendum 2). A2DP's
  stream-idle signal comes 3 s after the report, so it cannot help. With
  Plexamp the panel's icon falls back after 8 s. Next step, with the speakers
  on: does Plexamp's audio stop at the tap?
- **LMS had player `gexis` on fixed volume (`digitalVolumeControl` 0), cause
  unknown.** George found it as "phone volume does nothing while the panel is
  muted, and LMS's volume bar is frozen". Measured 2026-09-16: with 0, LMS
  moves its own number but always sends full level, so no LMS volume change
  reaches the device, muted or not. Mute then became a trap, because the one
  change that ends it never arrived. Set back to 1 with George's OK; re-tested
  while playing: LMS volume reaches the DAC again, and a change while muted
  ends mute (ADR-0034). **George never touched it,** and nothing in this repo
  sets it; it worked on 2026-09-08 (Finding 008). **Check it after the next
  reflash and LMS restart.** Nothing warns when it is 0; a candidate for
  Phase 9.
- **Pausing LMS moved the DAC slightly** (dummy −47 → −50 dB, DAC 152 → 150)
  during the same test. Small, unexplained, not investigated.
- **After a `gexis-core` restart, a phone already connected is not active.**
  The Bluetooth adapter seeds metadata from a `MediaPlayer1` that is already
  present but never calls `on_acquire`. Spotify has the same effect. It only
  matters when the daemon restarts, not at boot.
- **LMS once reported a position about 5 s ahead on resume**, then corrected
  it at the next pause. Not reproduced on a second try; recheck with sound.

**Follow-ups, not blocking:**

- `viz_timeout` is read by the daemon but not wired in the settings registry,
  so the phone cannot change it (ADR-0035 says wire it with its feature).
- The stock skins are Volumio-branded; Gelo5's are the image default.
- Titles too long for their box are cut with "…"; the wrapper scrolls them.
- Fonts: DejaVu for text; DSEG7 (OFL) for time. PeppyFont not vendored.
- George once saw the spectrum overlap remaining time on `dash-spectrum`;
  not reproduced in 24 rotations or a direct start.
- **Lesson candidate:** hand-started test processes multiplied because pid
  files captured the wrong pid; George saw overlapping skins. Stop by looking
  processes up, not by trusting a pid file.

**Still open from earlier:** `playlistcontrol cmd:load album_id:<id>` is
unverified (ADR-0030); Claude Design owes drawn number/text editors and a
corrected `design/README.md`.

**Next phase after the Phase 6 PR: 7 — library browse.**


# Session 18, Phase 6 close (2026-09-17) — superseded 'Start here' block, moved verbatim

Last updated: 2026-09-17 (eighteenth session, on R2D2 — **Phase 6 image
flashed and signed off by George; PR from `phase-6-plan` to `main` open**)

## Start here

**Phase 6 is closed pending the PR merge.** The device runs
`2026-09-17-gexis-player-v0.2.1-202-gf3674f3-dirty.img` (built from
`f3674f3`; `/etc/gexis` files dated 12:43–12:48, matching the build).
Provisioned with `make provision`; `firstrun.sh` consumed itself; no failed
units; all renderer, core, kiosk, meter and Peppy units running.

**Done on the device this session (checked by Claude):**

- C3PO's key appended; `ssh-keygen -lf ~/.ssh/authorized_keys` shows both,
  R2D2 `SHA256:UVfvJQXw…ci4` and C3PO `SHA256:d/pT3AST…tok`. **Repeat after
  every reflash** (`provision.local.env` carries R2D2's key only; George chose
  not to change `provision.sh`):
  `ssh pi@gexis.local 'cat >> ~/.ssh/authorized_keys' < ~/.ssh/c3po_id_ed25519.pub`.
- LMS player `gexis` (`aa:bb:cc:00:00:02`): `digitalVolumeControl` **1**
  after the reflash, read over JSON-RPC. LMS itself was not restarted, so the
  "after an LMS restart" half of that check was not made.
- Core tests on R2D2: 444 passed, 1 skipped (scratch venv, `core[test]`).

**George's hardware checks of the image: George called them done
(2026-09-17) and asked for the PR.** Results for the individual checks
(Peppy entry at 5 min, transport on three renderers, shuffle/repeat on
Spotify and Bluetooth, the speakers-on items) were not reported item by item
in the session, so none of them is recorded here as observed. If one matters
later, ask George rather than reading this as a pass.

**Next action:** George reviews and merges the Phase 6 PR. Then Phase 7 —
library browse, starting with the unverified
`playlistcontrol cmd:load album_id:<id>` (ADR-0030).

**The loop-device question is still open, and the discriminating state is
recorded.** Background: the first R2D2 build (2026-09-17 11:35, log
`~/gexis-build-1-failed-loop.log`) failed at `export-image/prerun.sh` with
`mknod: invalid minor device number '/dev/loop0 (lost)'`; the rerun (12:40,
`~/gexis-build.log`) passed but started with `/dev/loop0` already present, so
it discriminated nothing. **After R2D2's reboot, before any build (13:37,
up 8 min):** `lsmod | grep -w loop` → `loop 45056 0` (autoloaded from
`/etc/modules-load.d/loop.conf`); `ls -l /dev/loop*` → only
`/dev/loop-control`, **no `/dev/loopN`**. No build has run since. **The next
`make image` on R2D2 is the test**, provided R2D2 has not rebooted and nothing
has created a loop node in between — re-record both before building. A pass
means `image/README.md`'s root cause (module not loaded) is right; a `(lost)`
failure means the missing node is the cause and autoloading does not prevent
it — then propose to George correcting the README and a durable fix (e.g.
pre-creating a node before the build; needs `sudo`).

**Docker group:** after the reboot `id` shows `docker` (950) directly;
`newgrp` is no longer needed. Run builds detached so the session's memory
guard cannot kill them:
`nohup setsid bash -c "make image > ~/gexis-build.log 2>&1; echo BUILD-EXIT=\$? >> ~/gexis-build.log" >/dev/null 2>&1 </dev/null &`.
Move the previous log aside first. The submodule shows `m image/pi-gen`
afterwards: expected, leave it.

**Development moved to R2D2 on 2026-09-17** (see Machines).
`~/provision.local.env.bak-c3po-key` (holds the Wi-Fi password) can be
deleted once George is happy.

**Phase 6** (DEVELOPMENT.md has the evidence): criteria 1 and 2 built and
checked on the panel; criterion 3 (info panels) moved to Phase 8; criterion 4
(the Peppy button) was done in Phase 5.
[ADR-0037](docs/decisions/0037-transport-commands.md) covers transport, with
two amendments by George: the play icon flips on press, and Spotify and
Bluetooth get shuffle and repeat.
[Finding 028](docs/findings/028-transport-commands-on-three-renderers.md) has
the measurements.

**Phases renumbered 2026-09-16:** 9 is settings wiring and UI polish (new);
10 is the plugin contract; 11 Plexamp and 12 (new); 13 is first
boot.

**Issues to look at later (Phase 6 hardware rounds, 2026-09-16):**

- **Over Bluetooth, the Plexamp app reports pauses late or not at all** — about
  6 s from its own button, 4.5 s or never for a panel command. The Spotify app
  on the same phone reports in 0.2 s (Finding 028, addendum 2). A2DP's
  stream-idle signal comes 3 s after the report, so it cannot help. With
  Plexamp the panel's icon falls back after 8 s. Next step, with the speakers
  on: does Plexamp's audio stop at the tap?
- **LMS had player `gexis` on fixed volume (`digitalVolumeControl` 0), cause
  unknown.** George found it as "phone volume does nothing while the panel is
  muted, and LMS's volume bar is frozen". Measured 2026-09-16: with 0, LMS
  moves its own number but always sends full level, so no LMS volume change
  reaches the device, muted or not. Mute then became a trap, because the one
  change that ends it never arrived. Set back to 1 with George's OK; re-tested
  while playing: LMS volume reaches the DAC again, and a change while muted
  ends mute (ADR-0034). **George never touched it,** and nothing in this repo
  sets it; it worked on 2026-09-08 (Finding 008). **Checked after the 2026-09-17 reflash: 1.**
  Still unchecked after an LMS restart. Nothing warns when it is 0; a candidate for
  Phase 9.
- **Pausing LMS moved the DAC slightly** (dummy −47 → −50 dB, DAC 152 → 150)
  during the same test. Small, unexplained, not investigated.
- **After a `gexis-core` restart, a phone already connected is not active.**
  The Bluetooth adapter seeds metadata from a `MediaPlayer1` that is already
  present but never calls `on_acquire`. Spotify has the same effect. It only
  matters when the daemon restarts, not at boot.
- **LMS once reported a position about 5 s ahead on resume**, then corrected
  it at the next pause. Not reproduced on a second try; recheck with sound.

**Follow-ups, not blocking:**

- `viz_timeout` is read by the daemon but not wired in the settings registry,
  so the phone cannot change it (ADR-0035 says wire it with its feature).
- The stock skins are Volumio-branded; Gelo5's are the image default.
- Titles too long for their box are cut with "…"; the wrapper scrolls them.
- Fonts: DejaVu for text; DSEG7 (OFL) for time. PeppyFont not vendored.
- George once saw the spectrum overlap remaining time on `dash-spectrum`;
  not reproduced in 24 rotations or a direct start.
- **Lesson candidate:** hand-started test processes multiplied because pid
  files captured the wrong pid; George saw overlapping skins. Stop by looking
  processes up, not by trusting a pid file.

**Still open from earlier:** `playlistcontrol cmd:load album_id:<id>` is
unverified (ADR-0030); Claude Design owes drawn number/text editors and a
corrected `design/README.md`.

## Phase 7, step by step (moved 2026-09-18, nineteenth session)

Verbatim from `HANDOFF.md`'s "Start here" when Phase 7 closed. The
durable half is elsewhere: [ADR-0038](decisions/0038-library-and-radio-on-the-panel.md)
for the decisions, `docs/DEVELOPMENT.md` Phase 7 for the plan and what each
step settled, Findings 029-032 for the measurements.


**Phase 7 — library browse — is planned on branch `phase-7-plan`.** George
agreed the plan and six decisions on 2026-09-17; they are in
[ADR-0038](docs/decisions/0038-library-and-radio-on-the-panel.md) (status
**Proposed**) and in `docs/DEVELOPMENT.md` Phase 7 (criteria 1 and 6 amended,
10 and 11 added, the plan). In short: only the designed screens; row actions
play now, add to queue, add to playlist (**no create playlist** in Phase 7);
initials instead of artist photos and a discography-only artist page until
Phase 8; the queue rail is in; Radio Now Playing stays; five settings
appended to ADR-0022's inventory (George confirmed).

**Step 1 is done: [Finding 029](docs/findings/029-library-and-radio-against-lms.md).**
George's calls on it are in ADR-0038 (§1, §1a, §3): Album Artists; library
playlists only; LMS's filing and release types; add to any library playlist;
no playlist creation (George is asking Claude Design to remove it). ADR-0038
is still marked Proposed.

**Step 1a is done** (2026-09-17): a takeover restores LMS's old position
and play state only if `playlist_timestamp` is unchanged (George's rule A;
ADR-0027 amended, Finding 029 addendum). George checked both directions on
`gexis`. **Hand-installed on the device, not in an image:** `lms.py` copied
into `/opt/gexis-core/venv/lib/python3.13/site-packages/gexis_core/adapters/`,
previous core at `/opt/gexis-core.7-1a-backup`. A reflash loses it until the
Phase 7 image.

**Step 2 is done** (2026-09-17): a playing station shows the song as title,
its artist, the station as the album line, and the song's `artwork_url` or
"artwork pending" (ADR-0038 §8a). George checked on `gexis`; also
hand-installed (previous core, with step 1a, at `/opt/gexis-core.7-2-backup`).
George asked for radio artwork via enrichment: Phase 8 criterion 7.

**Step 3 is done** (2026-09-17): `core/src/gexis_core/library.py` and
`GET /library/…` reads, tested against made-up LMS replies (George's call).
Hand-installed on `gexis` too; previous core at `/opt/gexis-core.7-3-backup`.

**Step 4 is done** (2026-09-17, checked by George on the panel): Home is the
library root — five cards with live counts, the New Music strip, the mini
strip, the waiting services when no renderer is connected, and Settings from
its card. UI deployed by hand to `/opt/gexis-ui` (previous build at
`/opt/gexis-ui.7-4-backup`).

**Next actions: George's three findings from that check**, in his order:

- **4a: volume drops to 0 when LMS pauses. Done 2026-09-17, awaiting
  George's listen.** LMS fades the player out by moving the renderer's mixer
  control; the core mirrored that onto the DAC and published it
  ([Finding 031](docs/findings/031-lms-pause-fade-and-push-latency.md);
  ADR-0018 and ADR-0034 amended). Fixed by deciding only once the control has
  settled for 0.8 s, and only while the renderer is playing - two earlier
  attempts failed on hardware because the pause reaches the core 0.51 s after
  the fade. Measured after the fix: the DAC holds its level across a pause,
  the panel stays at 48%, and an LMS-app change still lands, 0.8 s later.
- **4b: press feedback. Done 2026-09-17, awaiting George's check.** Now
  playing's buttons, Settings' Back and the library's round buttons keep
  their resting fill and shrink to 0.95 on press; the mini strip shrinks to
  0.995 from its bottom edge. The design's grey press fill read as a flash,
  as it already had on play and the transport buttons.
- **4c: choppiness. Fixed by one backdrop for the whole panel** (George,
  2026-09-17: *"clear improvement"*). `ui/src/screens/PanelBackground.svelte`
  draws the weave and the artwork's bleed once; each screen keeps only its
  own veil, so exactly one screen is mounted at a time and the incoming one
  fades in (120 ms). Also in this step: artwork requested at the size it is
  drawn (200 px thumbs, 500 px covers), the strip's fade mask changed only
  when an edge gains or loses it, and the library's animation halved to
  140 ms. **The CPU governor was set to `performance` and reverted the same
  day** ([ADR-0039](docs/decisions/0039-cpu-governor-performance.md)): ~10 °C
  hotter (76.3 °C mean against 66.2) for no visible improvement. **Screen changes are not animated at all**
  (George, 2026-09-17): a fade of any kind showed the bare backdrop between
  two transparent screens and read as a blink - worse with the incoming-only
  fade than with the two-way one. The design's 260 ms slide-and-fade, the
  mini strip's 104 px slide and Settings' fade are all gone; the drawer, idle
  screen and handoff keep theirs. **The root's covers are loaded and decoded
  when the panel starts** (`ui/src/lib/library.js`), because without an
  animation the New Music tiles were visibly a beat behind the cards.
  **Horizontal scrolling:** no scroll handler at all - the edge fades come
  from two sentinels and an `IntersectionObserver`, the mask sits on a
  wrapper that does not scroll, and the scroller is `contain: content`.
  Reading `scrollLeft`/`scrollWidth` per frame forces a layout each time;
  **apply the same three to the artist grid and Browse in steps 6-7**, and
  virtualise there if that is not enough (917 artists, thousands of albums).
  George calls the strip *"95% there"*;
  [Finding 032](docs/findings/032-panel-frame-times-during-a-scroll.md)
  measured frame times on the panel and could not attribute the rest - two
  instruments answered a different question first, single-run comparisons
  misled, and the harness's own synthetic touches may cause the drops.
  **Revisit with the long lists, not before.**

**Lesson candidate (2026-09-17), for George:** headless Chromium on the
device was used to check the panel UI and answered a different question
twice — it did not reproduce the black-screen defect the panel showed, and
its screenshots silently stopped updating after any animated transition, so
a real defect first looked like a capture artefact. The panel is the only
renderer that answers "does the panel draw this".

**Step 5 is done** (2026-09-18, checked by George on the panel): the album
page and Play album, over `POST /library/action` (ADR-0038 §5). Track row
actions are step 7.

**A deployment defect found during that check, worth knowing about:** the
core served `index.html` with no cache directive, so restarting the kiosk
could bring back a *cached* page - the panel ran the previous bundle and
404'd the assets it named, and a deployed change was simply not there. Now
`Cache-Control: no-store` (assets are content-hashed and stay cacheable).
**If the panel ever seems not to have a change, check which bundle it has**
before believing the change did nothing.

**Step 6 is done** (2026-09-18): the artist grid with the `#`/A-Z jump rail
and the artist page with its discography. George's calls, now in ADR-0038
§1a: rail letters folded (`Ç` into C, `Í` into I, digits into `#`), and the
discography by year, newest first. He checked the navigation and found it
**slow** - see below.

**Step 7 is done** (2026-09-18): three-pane Browse with the row actions.
George's calls from that check, now in ADR-0038 §3: **Play means in order**
- the core turns LMS's shuffle off before a load, because with shuffle on a
freshly loaded album starts at a random track and an artist mid-album - and
album rows carry the year beside the title. Each pane also returns to the
top when its contents change. **Adding to a playlist is one LMS call per
track** (no bulk form): 87 tracks took 8 s after the core was changed to
keep one HTTP connection instead of opening one per track; the panel says
"Adding …" while it works.

**Steps 8 and 9 are done** (2026-09-18). Playlists: the library's playlists
with their counts, and a playlist's Play all, total and tracks. Radio:
`core/src/gexis_core/radio.py` walks the `radios` subtree and issues an
opaque handle per item, and the panel browses and plays by handle only
(ADR-0038 §5, §8) - checked against the live tree, where the root is the
nine items ADR-0030 predicted and **browsing plays nothing**, which is the
defect Finding 029 caused by following an inherited action.

**Step 10 is done** (2026-09-18, checked by George on the panel): the queue
rail on now playing, LMS only - the design's header with **Clear**, the
source row as the way to pick a playlist, rows that jump and remove, and the
count badge on the queue button. Shuffle all landed with it, beside Play all
on a playlist and on an artist page.

**Two defects found during that check, both fixed and both worth knowing:**

- **The queue could not grow.** It was read only by the seed status query at
  subscribe time, so every later change - which arrives as a CometD push -
  was never read. Two albums added, LMS holding 27 tracks, the panel still
  showing 1. The three tests over it all passed because they called
  `_report_queue_if_changed` themselves; nothing asserted the push loop does
  (`docs/LESSONS.md`). There is now a test that drives `_watch`.
- **The Peppy screen could not be dismissed by touch.** Whether it is up is
  held in memory, so a daemon started *while it is on screen* believes it is
  hidden - and `on_touch` only hides what it thinks is visible. The panel is
  then stranded behind the meter with no way back. A restart mid-session did
  it here; systemd would do the same after a crash on a device in a living
  room. `PeppyController.run()` now minimises once at startup so the two
  agree.

**Also worth not repeating:** the rail was first built from notes rather
than from `design/source/Now Playing.dc.html`, and lost the Clear button,
the source switcher and the count badge; and its own `button` reset was
missing, so every row drew the browser's default button chrome. **The styles
are scoped per component: each screen carries its own reset.**

**Next action: step 11 - the closing step.** Clear the `phase-7` markers,
update the docs, build the image (R2D2's loop-device test comes with it),
open the PR.

**Open, deferred by George: one investigation into lists,** once steps 6 and
7 have put real ones on the panel - not piecemeal fixes before that. What it
must cover, from his checks (2026-09-18): the New Music strip still scrolls
unevenly ([Finding 032](docs/findings/032-panel-frame-times-during-a-scroll.md)
says what is and is not established), and the artist grid is **slow to load,
slow to open and slow to scroll** - 917 artists come as one 98 KB read and
become 917 cards in a single pass, with `content-visibility` already tried
and removed because it broke the jump rail. Candidates to measure: rendering
only the rows on screen, lighter cards, and letter buckets from the core
rather than one list.

**George added the queue rail to it (2026-09-18):** with the rail built,
*everything* on the panel is "quite slow" in his words - so the
investigation is not only about long lists. One candidate is already
named rather than guessed: **the queue rail asks LMS for 500px covers and
draws them at 42px** (`ARTWORK_SIZE` in `adapters/lms.py` serves both now
playing's 500px well and every queue row). Artwork at the size drawn is what
the library reads already do - `ARTWORK_THUMB` exists for exactly this - and
oversized covers were part of what made the New Music strip scroll unevenly
(Finding 029 §5). Not changed yet: George deferred it to the one
investigation rather than fixing piecemeal.

---

## From HANDOFF.md, 2026-09-19 (was the nineteenth session's "Start here")

Moved verbatim when the twentieth session replaced it. Phase 8 and Phase 9
step 1 are finished; what follows is how they read while they were current.


## Start here

**Phase 8 — enrichment and lyrics — is done** (2026-09-18, branch
`phase-8-plan`). Now playing's Artist, Release and Lyrics tabs are filled,
synced lyrics follow the playhead on the Track tab, the artist page has its
About, Popular and Similar, Bluetooth and Spotify get cover art they were
never sent, and a radio stream gets artwork from the song rather than the
station. [ADR-0040](docs/decisions/0040-enrichment-providers.md) records the
providers and was twice amended by what the work measured.

**The idea to carry forward: "could not ask" is not "there is nothing
there."** MusicBrainz's search answered 503 for 4 of 9 tries, LRCLIB has a
busy-503 of its own, and LMS's plugin holds a socket for 75 s before
dropping it - which is also what an *absent* plugin does, in milliseconds.
Every one of those looks like an empty answer. Caching one would deny a
track its enrichment permanently; reading one as "no plugin here" turned
every artist photo off for ten minutes. The distinction is made in five
places now and is the phase's single most load-bearing idea.

**Two keys, both per-user settings George chose:** `listenbrainz_token` (its
popularity endpoint began demanding one mid-phase, having answered 200 the
same morning) and `fanart_key` for artist pictures. Nothing else needs one,
and with neither set the panel simply shows less.

**Fanart adds quality, not coverage** (measured on 14 random artists: 9 had
a picture from both sources, 5 from LMS only, **0 from fanart only**). It
goes first where it has one; LMS stays behind it. Its pictures go through
LMS's image proxy - 705 KB became 32.8 KB at 300 px.

**Parked by George: a background sweep for missing album art.** 155 of thousands of albums have none. The same sweep for artist pictures was rejected on the
measurement above: 30-45 minutes of MusicBrainz's one-a-second allowance to
improve pictures that already exist.

**Phase 9 step 1 is done, and its question had a wrong premise.** "Why is a
playing panel never idle?" came from Finding 034's idle control, which was
measuring a queue rail left open by the run before it - the rail's blurred
scrim costs 71 % of the frames on its own. An idle panel is idle.

**What the chase found instead is worth more:
[ADR-0041](docs/decisions/0041-scrims-dim-but-do-not-blur.md) - scrims dim
but do not blur.** `backdrop-filter` costs 24.5 ms a frame in draw-and-submit
against a 16.7 ms budget, with the CPU idle: the compositor draws the
backdrop into its own texture and reads it back every frame, which is a
tile-based GPU's worst case
([Finding 037](docs/findings/037-why-a-blurred-scrim-costs-the-panel.md)).
Not the radius, not the area, and Vulkan is worse. **It is off the queue
rail and the volume drawer**, which George checked and kept; Settings and
the rail's source sheet are left for the sweep. **The rule for the design:
depth is affordable, live readback is not** - a static blurred image costs
almost nothing and the artwork backdrop stays exactly as it is.

**It does not reach the target on its own:** the rail goes from ~15 fps to
~36 against a 55 fps floor, and its own list is the rest - the same work the
artist grid needs.

**Next: Phase 9, in the order George agreed on 2026-09-18** - the idle
question first, then the UI sweep, then the performance work, then the
settings and the triage. The reason for that order is in
`docs/DEVELOPMENT.md`: the sweep is a judgement call, and a judgement made
on a panel that drops 71 % of its frames before anyone touches it cannot be
told from the floor it is standing on.

## From HANDOFF, 2026-09-19 (twentieth session) — the image that had never been booted

Superseded 2026-09-20: it was booted, four times on the 19th and once on the
20th. Finding 039 and Finding 041 record what that found. Moved here verbatim.

**The one thing waiting on hardware: an image with a boot animation that has
never been booted.** `2026-09-19-gexis-player-v0.2.1-287-ge59654c-dirty.img`.
George is flashing it to a *different* SD card, keeping the Phase 8 card as
the fallback — the right call, because the change touches the initramfs and
a wrong one does not reach a state where SSH can help.

**What to check on that first boot**, in order, because each answers a
different unknown in [ADR-0043](docs/decisions/0043-boot-animation-and-a-silent-boot.md):

1. **Does it boot at all?** The initramfs is rebuilt by
   `06-splash/02-run-chroot.sh`. If it does not, the fallback is the other
   card, not a fix on this one.
2. **Does the animation appear, and how early?** It should start a second or
   two after power, from the initramfs. Late (~4 s) means plymouth is
   starting after the root mount instead.
3. **Is there any text at all?** Six sources were quieted; any survivor is a
   defect and worth naming precisely.
4. **Is the handover clean?** The splash is held until the panel reports its
   first painted frame. A flash of black between animation and UI means the
   signal is not arriving.
5. **What did it cost?** `free -m` early on. Plymouth may hold all 100 frames
   in memory, ~400 MB if so. 36 of the 100 are exact duplicates, so there is
   cheap headroom if it matters.

**The failure that is worth remembering from this session.** The first build
of the splash stage failed on its *own assertion*: plymouth was not in the
initramfs. The rebuild had reported no error — Raspberry Pi OS ships
`update_initramfs=no`, so `update-initramfs` prints "Not updating initramfs."
and does nothing. Without that assertion the build would have succeeded and
produced a card whose animation starts late, which looks like a design choice
rather than a defect. Same shape as everything in `docs/LESSONS.md`.

**Also in this image, and not on the card George is looking at today:** the
Peppy source badge is now the mark alone (the renderer's name was the only
thing drawn outside the square each skin reserves, and on 7 of the 71 skins
"Bluetooth" left the screen), the album page's track rows are actionable, and
no `backdrop-filter` remains anywhere in the panel.

## Phase 9's design sweep — the state before 9a, archived 2026-09-20

Carried in HANDOFF.md until 9a through 9d were done. Kept verbatim: it is
what the sweep was planned against.

**The design drop is reviewed and nothing is built.**
[Finding 040](docs/findings/040-the-design-drop-and-what-it-changes.md) is the
survey, with George's corrections inline and authoritative; ADR-0044
(settings vocabulary), ADR-0045 (pairing confirmation) and ADR-0046 (fixed
output) are Proposed. `design/` in this repository is **still the previous
package** - the new one has not been landed, and landing it must preserve
`design/fonts/` and `IMPLEMENTED-DIFFERENTLY.md`, both of which the drop
reverts or does not know about.

**The next session's first job is a second comparison**: Claude Design is
adjusting the designs against the feedback in Finding 040's last two
sections, so the package on disk, the package they send back, and the
shipped UI all need diffing again. Finding 040 records how to do it - the
two `.dc.html` files carry 2,461 lines of diff and hold every screen except
Settings, and a skim of the prose misses nearly all of it.

**Three things in Finding 040 want a panel, not a repository:** whether Back
from a New Music album reaches the artist (the code says root, George says
artist), and the two reboot-dependent boot items below.

**Next, in the order George agreed:** the UI sweep (his, with
`design/IMPLEMENTED-DIFFERENTLY.md` in Claude Design's hands), then the
performance work against a baseline retaken *after* the sweep, then settings
and triage.

---

## From HANDOFF, 2026-09-22 (twenty-second session) — 9h before the picker arrived

Moved verbatim when the same day's second half finished 9h. The design
drop George was waiting on arrived, so the two things "waiting on his
designs" and the one 9h "still owed" are all answered below it.

## Start here

**Phase 9's design sweep is seven subphases in and the eighth is mostly
built.** Nine were planned (`docs/DEVELOPMENT.md`), volume last; **9a
through 9g are done, checked by George on the panel and committed**, and
**9h is built except the picker**.

**Two things wait on George's designs** (2026-09-22: *"Will provide soon the
designs"*):

- **The skin picker.** He is redrawing it — a list of skins, with the
  preview shown only when a row is tapped, because the drop's grid *"will
  put some strain on the rendering"*. **The daemon side is built and
  waiting**: `GET /skins` (name, kind, whether the corpus takes it) and
  `GET /skins/{name}/preview`.
- **The weather bar's other fields.** Open-Meteo returns them in the request
  the screen already makes — feels-like, humidity, wind with gusts and
  direction, cloud cover, pressure, sunrise and sunset, UV, chance of rain,
  daily wind maxima; 3.4 KB against the 748 B now fetched, no extra call.
  **The design's bar is full**, so anything added is a layout change.

**What 9h has landed:**

- **Three kinds of skin, not two** — 77 meters, 9 spectrum, 13 both, counted
  on the device. The old two options were *directories*, and `templates/` is
  not the meter corpus. The row is **Skins**: VU meters / Spectrum / VU
  meters + spectrum / Random.
- **[ADR-0050](docs/decisions/0050-skin-previews-are-the-skins-own-picture.md):
  a preview is the skin's own `screen.bgr`** — no render, no cache, no
  change detection, and **9h no longer needs an image build**.
- **The home strip, all three shapes**, after George corrected a finding
  that said two of them were impossible (`docs/LESSONS.md` case 14). They
  are `browselibrary` **sorts**, not fields or tags, and need no plugin.
- **`viz_stop` wired**, and `viz_timeout` moved from seconds to the minutes
  the design draws. Both read per tick.
- **`idle_clock`**, so the panel can be a picture frame (2026-09-22).

**What 9h still owes besides the picker: the visualiser does not honour the
Skins choice.** Our own `driver.py` loads one corpus directory and the kinds
cut across directories, so "Random" needs a composed directory of symlinks.
It is a change to the screen George watches, so it wants his eyes with music
playing.

## 2026-09-23 — Phase 9's 9i and 9j, as HANDOFF carried them

Moved here verbatim on 2026-09-24 when 9i and 9j were finished with,
per the rule in `CLAUDE.md`: HANDOFF is *current state*.

**Phase 9's design sweep is done bar the volume work.** **9a through 9h are
built, checked on the panel and committed.** What is left is now **two**
subphases, split on George's agreement (2026-09-22):

- **9i — the volume path. Built and on the device; the rows are not.**
  [ADR-0052](docs/decisions/0052-the-volume-path.md) on
  [Finding 045](docs/findings/045-the-volume-path-measured.md) decided it
  and all of it has landed: direct libasound writes (5.7 ms against 16.4), a
  **ramp** to each new target, the mirror rate-limited to one hardware write
  per 40 ms, `travel_curve` renamed to `Perceptual`, and
  `external_volume: true` so Spotify stops attenuating the stream on top of
  the DAC. Since then, three more things:
  - **The dummy controls now speak AVRCP's own 128 steps.** Bluetooth
    ratcheted: bluealsa's log shows 107 pushed to the phone and 108 coming
    back, 102 out and 101 back. AVRCP is 0–127 and the dummy was −50…100, so
    the two-way sync `--volume=mixer` makes was lossy by construction — a
    tap settles, a drag never does, and every drift is another AVRCP write
    on a channel that has to stumble once to start Finding 045 §10's retry
    storm. `mixer_volume_level_min=0 mixer_volume_level_max=127` on
    snd-dummy makes it exact; the 6.90 dB of top end that costs is taken
    back in `volume.py` as a constant shift (`DUMMY_DB_MIN = -38.1`).
    **Whether the storm is gone needs his phone and a drag.**
  - **`restore_ceiling` was built, objected to and withdrawn the same day.**
    It clamped the hardware on a restore and told nobody, so the first nudge
    of any slider released the whole 20 dB. George: *"We are taking away the
    decision from the user and creating what looks like an error because the
    sound jumps up or down with the first move of the volume."* **In its
    place `max_ceiling` is redefined as the top of every scale** — set it to
    −10 dB and the panel's 100%, LMS's 100 and a phone's 100 all mean −10 dB
    — applied as a *shift* on every position-to-dB map so every step keeps
    its size. ADR-0052 has an Amendment section; §1 and §3 are marked where
    they are contradicted rather than rewritten.
  - **[ADR-0053](docs/decisions/0053-the-panel-is-a-remote-control.md) is
    accepted and built** — *"Go"*, on
    [Finding 046](docs/findings/046-the-remote-control-path-measured.md)'s
    numbers. While a renderer holds the device the panel has no volume of
    its own: a position goes to that renderer's own control and the number
    shown is the renderer's own. LMS through the server's RPC (squeezelite
    carries nothing back from its control, and puts LMS's 0-100 through its
    own curve on the way in), Spotify through go-librespot's API, Bluetooth
    through its own control. Costs **+6 ms on Bluetooth, +10 on Spotify,
    +22–33 on LMS**.
    - **The idempotence test came first and found the fault rather than
      clearing it.** The direction the model uses is exact at every
      position on every scale; the opposite direction cannot be, because
      101 panel positions cannot name AVRCP's 128 values — 27 of them land
      somewhere else. So the invariant is **a renderer's own value is never
      sent back to it**, and `TestTheRemoteRoundTripDoesNotRatchet` pins the
      27 so nobody later closes the loop.
    - **Verified with the room silent**, using LMS's power-on acquisition
      rather than playback: LMS 25/70/45 published as 25/70/45, panel
      30/85/55 set LMS to 30/85/55, and with nothing active the panel still
      writes the DAC.
    - **The seam is measured and left to George** (Finding 046 §9): the
      panel's fallback window is −45…0 and the renderers span −38.1…0, so
      at release Bluetooth's 50% reads 58%. Moving the panel's window to
      −38.1 makes Bluetooth's two numbers identical everywhere and shrinks
      LMS's seam from 10 points to 1–6 — and changes what every percentage
      on the device means, so it is a question, not a change.

  - **[ADR-0054](docs/decisions/0054-one-curve-and-the-renderers-own-number.md)
    — one curve, ours, on each renderer's own number.** George's four
    findings on 2026-09-23, measured in
    [Finding 047](docs/findings/047-where-the-volume-actually-goes.md),
    had one cause: **nobody's volume curve was ours.** squeezelite derived
    its own from the dummy control's declared range, bluealsa applied its
    AVRCP curve, and we copied whatever dB came out. So a renderer's zero
    was −38 dB rather than silence and LMS's 0/5/10% were one value.
    - **The dummy control is a trigger now, not a scale.** Its write still
      says *when* in 0.1 ms; the number is read from the renderer (~13 ms).
    - **One curve: linear in dB over 60 dB, zero is silence.** 60 dB
      because that is librespot's `softvol` default and what George found
      works on the same DAC. Verified with the room silent: panel
      100/50/25/10/5/0% → 0.00/−30.00/−45.00/−54.00/−57.00 dB and silence,
      LMS reading the same number as the panel throughout.
    - **Finding 046 §9's seam is closed** — the panel uses the same curve,
      so the number no longer moves when a renderer lets go.
    - **Bluetooth's level left the ALSA mixer** (`--volume=none` plus
      `bluealsa_volume.py` on `org.bluealsa.PCM1`'s `Volume`). The mixer
      round trip was wrong one in three and pushed a stale value at the
      phone on every stream start, which is why a phone at maximum
      connected quiet.
    - **Acquisition asks a renderer where it is** rather than writing a
      remembered level under it.
    - **A regression caught during the work:** routing a panel change
      through the renderer took **560 ms** to reach the DAC. §6 writes the
      hardware at once — **72–96 ms**, no slower than before ADR-0053.

  - **George's pass on 2026-09-23: *"Works. Everything as expected all
    throughout."*** Three findings came out of it, all closed:
    - **Bluetooth did nothing at all** — the PCM filter said `Mode ==
      "sink"` where a client-read PCM's Mode is `"source"`, and the module
      logged nothing when it matched nothing, so a total failure looked
      like a phone not being connected ([LESSONS](docs/LESSONS.md) case 17).
    - **The 5%/4% steps are not ours.** The panel's own slider moves in 1%
      steps, measured; the coarseness is LMS's and Spotify's own apps.
    - **The taper is cubic**, not linear in dB. His remedy — a wider span —
      goes the wrong way, and the record carries the table that shows it.
    - **The volume drawer never closed.** A touch pinned it open and
      nothing un-pinned it, so a drag on the panel's own slider left it up
      until somebody tapped it away — and while pinned, no change from
      elsewhere could arm the timer either. It is now held open only while
      a finger is on it. Verified on the panel through CDP: held 5 s stays,
      4 s after lifting it is gone, and an external change opens and closes
      it at 3 s.

  **Recorded for the next step, on his instruction:** the registry's
  `travel_curve` row becomes **Volume curve**, offering **Cubic** and
  **Linear (dB)** — the two that now exist. **Recorded, not wired.**

  - **Four of the eight Audio rows are wired** (2026-09-23), each
    exercised through the API the panel and the phone use:
    **Volume curve** (Cubic / Linear (dB) — changing it moves the level
    under an untouched slider, −15.50 ↔ −30.00 dB at half travel);
    **Boot volume** (read by the boot unit, so it applies at the next boot,
    with `core.toml` as the fallback for any failure to read it);
    **Remember level per renderer** (read per acquisition; off means
    everyone starts from the boot level, and what is stored is kept);
    **Volume-managed renderers** (readonly, now reporting what the adapters
    declare). All four drop `[H]` in ADR-0022's inventory.

  - **Audio is fully wired** (2026-09-23), and half of it by deletion.
    George's four questions on the rows produced three removals and one
    change of unit:
    - **The per-renderer memory is gone** — `renderer_volume.py`,
      `volume.json`, `restore_volume_floor_db`, the `per_renderer_volume`
      row. *"Don't we ask each renderer the volume when they take over?"*
      We do: **12 acquisitions since ADR-0054 §5, 12 answers, 0
      fallbacks**, and the renderer's own memory is the real one. A
      renderer that does not answer is now left alone.
    - **The boot volume is gone** — the unit, the row and
      `config.boot_volume_steps`. Measured over two boots (Finding 047
      §10): the converter comes up at **−20 dB of its own accord**,
      nothing carries a level across a boot, and nothing plays before a
      renderer acquires. ADR-0018's "fixed safe level" is amended out;
      **the `alsa-restore` mask is the half that survives and is now
      load-bearing.**
    - **`restore_floor` and `boot_default_scope` are out of scope**, his
      call — `[?]` rows, decisions owed rather than behaviour missing.
    - **Maximum volume is a percentage.** *"if we say 80% then the max
      output can only be 80% of the max volume"* — measured: with no
      ceiling the panel at 80% gives −5.00 dB, and with the ceiling at 80%
      the panel at 100% gives −5.00 dB.
    - **Volume curve** is the one addition: Cubic (shipping) and Linear
      (dB), the two that exist.
  - **[ADR-0046](docs/decisions/0046-fixed-output-hides-the-slider.md) is
    built** — the oldest unbuilt decision in the project. The slider is
    *absent*, not disabled; both triggers carry a padlock; the drawer
    still opens onto its sentence; `state.fixed_output` is published
    rather than inferred; and the change waits for playback to stop.
    Verified on the device and on the panel over CDP. **Four of its Opens
    close on the same day's work**, and the one that stays is named: a
    phone's own slider still moves and now changes nothing.

  **9i and 9j are built**, and George has passed both on the device.

  **Three things closed on 2026-09-23 after his pass:**
  - ~~**Two skins render wrong and are no longer offered**~~ **Both are
    fixed and offered again, and the corpus is 99**
    ([Finding 050](docs/findings/050-two-skins-name-the-wrong-background.md),
    on George's *"Check all and don't just exclude, but try to fix
    them."*). `111G5_Teletronix S+M` named the **spectrum's blank panel**
    as its dial face — the same file `spectrum.txt` uses — so PeppyMeter
    drew a blank frame over the left dial and repainted under the needle
    out of the wrong picture: George's overlay and his trails, one cause.
    `107G5_Marantz S+M` had the identical defect and nobody had reported
    it. **Checked mechanically over both packs: those two are the only
    ones**, and the image now points each at its own `screen.bgr`, with a
    build check that refuses any skin that repeats it.
    `108G5_Kenwood Rev S+M` was never broken — −227° is a reverse dial,
    and the capture that condemned it was taken with nothing playing, so
    it was a held last frame. `skins.BROKEN` is empty.
    [Finding 048](docs/findings/048-two-skins-that-render-wrong.md) is
    marked superseded where it is wrong; LESSONS case 22 is why.
  - **The spectrum bars fit their frame**
    ([Finding 049](docs/findings/049-the-spectrum-draws-more-bars-than-it-has-room-for.md)),
    on George's *"the spectrum bars are actually falling slightly outside
    their designated area in the right"*. The engine draws one global
    `size` for every skin and **ignores each skin's own `steps`**, which
    ADR-0015 records. That number was 30 and **all 22 spectrum sections
    overflow at 30**; twelve overflow at their own declared count as well
    (`Kenwood Big` wants 30 bars in an 850px frame that holds 20). The
    driver now writes the skin's `steps`, clamped to what its own
    background PNG holds. **The pipe stays at 30 bands** — narrowing it
    would cost the ten skins drawn for thirty their resolution — the bar
    sprite is not resized, and no skin file is edited. Re-measured across
    all 22: none overflows.
  - **The visualisation's settings are written down** —
    [every key both programs read](docs/reference/peppy-visualisation-settings.md),
    in plain words, marked already-a-setting / fixed-by-the-build /
    candidate / not-applicable. **Nothing in it is proposed for ADR-0022's
    inventory**; that stays George's to ask for. The five worth having, in
    order, are at the end of it.
  - **Arbitration watches one card whatever the output is** — measured
    (Finding 048 §5): with the output on the headphone jack and something
    holding it, `device_busy()` answers `False`, so the release ladder
    would hand the device over while the outgoing renderer still had it.
    `alsa.CARD_ID` has been a constant since Phase 2; ADR-0055 is what
    made a second output reachable. **Not fixed** — it wants a decision on
    whether the card follows the output or arbitration is scoped to the
    DAC by definition.

  **Needs George, and nothing else will do:**
  - **Bluetooth, on the new path, with the amplifier turned down first.**
    Nothing has been through `bluealsa_volume.py` but unit tests. And the
    failure mode is *loud*: `--volume=none` means bluealsa no longer
    attenuates anything, so if the daemon does not apply the phone's level,
    the stream arrives at full scale.
  - Whether a phone's slider follows the panel's — the one leg of ADR-0053
    that is still inference.
  - Spotify's number path with a real session.
  - **How 60 dB sounds.** It is a measured starting point, not a measured
    answer; `RENDERER_DB_SPAN` in `volume.py` is one line.
  - Whether the 0.8 s `SETTLE_S` gate is still needed for LMS. It exists
    because LMS fades the control on pause — but the number now comes from
    the server, and LMS's *reported* volume may not move during a fade at
    all. If it does not, a change made in an LMS app would reach the DAC in
    ~15 ms instead of ~400. **Needs playback to test.**
- **9j — which output. Built 2026-09-23**
  ([ADR-0055](docs/decisions/0055-which-output-the-device-plays-to.md)).
  Four playback outputs, measured, and **two of them have no volume control
  at all** — so choosing one *is* ADR-0046's fixed output, which is why 9i
  and 9j were one conversation.

  | chosen | `output.conf` | control | `fixed_output` |
  | --- | --- | --- | --- |
  | HiFiBerry DAC+ HD | `hw:sndrpihifiberry` | `DAC` | false |
  | Headphones (3.5 mm) | `hw:Headphones` | `PCM` | false |
  | **HDMI 1** | `hw:vc4hdmi0` | **none** | **true** |

  - **Discovered, not written down.** There is no `dtoverlay=hifiberry-…`
    in `config.txt` — the HAT's EEPROM is read at boot — so the card name
    *and* its control's name belong to whatever board is fitted.
  - **All four are offered** and the empty socket says **`HDMI 2 — nothing
    connected`** (George: an absent option explains nothing). The suffix is
    display only, so plugging a cable in does not orphan a stored choice.
  - A switch rewrites `output.conf` and restarts the renderers **and the
    daemon** — which is how the new card's control name is picked up.
  - **A bug it found in itself, seconds after deploying:** "nothing stored"
    fell through to *the first output with a volume control*, which here is
    the Pi's own headphone jack (`aplay -l` lists card 4 before card 5), so
    a restart silently moved the device off the HAT. Nothing stored now
    means change nothing.

**The 2026-09-22 design drop is applied, all four parts of it.** George:
*"Please be thorough and check the designs I import — do not guess or
inferr."* The drop is vendored whole at `design/` and is the point of truth
for what it draws; **the panel stays the point of truth where the two
differ**, which the vendoring commit lists.

- **Now Playing's meta column grew** — tabs 19, title 54 at 1.06 clamped to
  two lines, artist 35, album 30, year 25 mono. **The Track tab's synced
  strip is three lines, not five**: 32px, the neighbours at 0.42, and a
  30%/70% mask on the window so they are ghosted rather than merely dimmer.
- **The idle screen has two forecast layouts**, `3 days` and `None`, and
  carries feels-like, wind, sunrise and sunset.
- **The visualisation picker is built** — a list of 380px with a preview
  pane beside it. Tapping a row previews; the 60px button writes.
- **`device_name` carries a warning**, and `warn` now has a second form: a
  string is about the row and is up the whole time the sheet is open. The
  drop's sentence says saving restarts the services and stops playback;
  [ADR-0048](docs/decisions/0048-how-the-device-name-reaches-four-services.md)
  applies the name at the next restart and stops nothing, so the row reads
  George's own line instead (ADR-0044 §2 records the deviation).

**George's five findings on the drop are in** (2026-09-22, after the first
pass): the renderer's mark stands alone at 32px with no word beside it; a
phone's taps no longer end the visualisation; the picker follows the corpus
and the fourth word is **All**, not Random; the `device_name` warning is his
sentence; and `idle_minmax` is gone, so the registry is 71 rows.

**The one that was not a design change:** *"Changing skin during playback
while being in visualization mode, stops showing the visualisation."* The
cause was the touch report. ADR-0036 counts a touch as attention and
attention takes the meter down — and the panel tells the daemon about
touches, because the daemon cannot see them. That report was wired to the
window rather than to the surface, so **a tap on a phone ended the
visualisation on a device in another room**. `/surface` already knew the
difference (ADR-0035 §6); the report is the panel's alone now.

**Both of those rulings came back the same day:** `skin` went into
ADR-0022's inventory as [N] (*"Record as N"*), and the Artist tab's name and
the Release tab's title follow the grown tokens (*"Grow both"*).

**9h is finished, and the last of it closed a hole that had been open since
9d.** `skin_corpus` and `skin_rotate` were in the registry with nothing
behind them — unwired, so a write was refused.
[ADR-0051](docs/decisions/0051-the-visualiser-reads-its-selection-from-a-file.md)
gives the renderer a file to read: `/run/gexis/visualisation.json`, written
by the daemon and polled in the driver's frame hook beside
`nowplaying.json`. No restart, no new channel.

**The corpus is every pack — 99 skins, 77 meters, 9 spectrum, 13 both.** The
engine reads one `meters.txt` (`gelo5/templates`, 71 skins and not one
spectrum), so two of the four corpus words would have offered nothing; the
driver loads all four template directories and swaps `base.path` around the
factory, as it already swaps `meter`. **It said 84 for a few hours** — the
stock pack was excluded on the grounds that the spectrum engine was pointed
at Gelo5's sections, which described one hardcoded line rather than the
device. George: *"there were 99 skins in total — why are you telling me now
that there are only 84?"* The engine follows the skin's pack now.

**And the visualiser was black when he tapped the button** — three faults in
a row, all introduced the same day, all fixed and this time **verified as
pixels**: the spectrum config ships root-owned while the unit runs as `pi`,
so the write that chooses a section killed `main()` after the display
existed and left a window with no loop behind it, owning every touch; a
spectrum-only skin with no engine draws nothing at all; and the engine's own
`meter = random` overwrote the chosen skin on the first frame.
`docs/LESSONS.md` case 15 is the reason it got that far: **a log line is the
process's account of itself, and on a screen only pixels are evidence.**
`grim` on the device takes the capture, and Claude can read the PNG.

**Two more he found after that, and only one of them was new.**

- **The needles shook, and had been shaking since Phase 5.** The engine's
  pipe drain reports *zero level* when a poll finds no new frame, and 47 of
  117 reads in five seconds found none while music played — each zero going
  into a four-deep smoothing buffer. The drain now holds the last frame,
  which is what our own `FifoSource` has always done with the same pipes.
  Measured before and after, frame by frame; the pre-9h driver paces the
  same, so nothing this week caused it.
- **The picker's preview was cropped on a laptop.** A 16:10 box at the full
  width of the pane, with the picture `cover`ed into it: on a wide, short
  window `max-height` beat `aspect-ratio` and the skin lost its edges. The
  picture keeps its own shape now, at four viewports checked.

**What 9h landed before that:**

- **Three kinds of skin, not two** — 77 meters, 9 spectrum, 13 both, counted
  on the device. The old two options were *directories*, and `templates/` is
  not the meter corpus. The row is **Skins**: VU meters / Spectrum / VU
  meters + spectrum / Random.
- **[ADR-0050](docs/decisions/0050-skin-previews-are-the-skins-own-picture.md):
  a preview is the skin's own `screen.bgr`** — no render, no cache, no
  change detection, and **9h needs no image build**.
- **The home strip, all three shapes**, after George corrected a finding
  that said two of them were impossible (`docs/LESSONS.md` case 14). They
  are `browselibrary` **sorts**, not fields or tags, and need no plugin.
- **`viz_stop` wired**, and `viz_timeout` moved from seconds to the minutes
  the design draws. Both read per tick.
- **`idle_clock`**, so the panel can be a picture frame (2026-09-22).

**The device is carrying deployed files, not a built image.** The daemon,
the panel and **`driver.py`** were rsynced to it for this work. The driver
is the new one: `image/stage-gexis/05-peppy/files/gexis-peppy-driver.py` is
what a build would install, and until that build the device and the image
differ.

**9g — the idle screen — is done.** Both providers chosen the way Finding
030 chose the enrichment ones ([Finding 043](docs/findings/043-the-idle-screens-two-providers.md)):
**Pixabay** on the pictures, **Open-Meteo** on George's answer to the
question that decided it — *a Gexis is not sold*, so a non-commercial free
tier is one this appliance may use.
[ADR-0047](docs/decisions/0047-the-idle-screen-gains-backgrounds-and-weather.md)
is **Accepted** and has one open question left, which is George's: whether
artist pictures should avoid the artist currently playing.

**What the panel shows now:** a drifting clock and date over one of four
backgrounds, a forecast bar across the bottom in three icon sets, and the
credits both providers require on one line along the bottom. Artist
pictures come from **fanart** with LMS behind them (six for six on George's
library); wallpapers come from Pixabay, random across the chosen categories;
on-device pictures come from an SMB share; and a picture that `cover` would
cost more than a quarter of is shown whole over a blurred copy of itself.

**One of the two things a build still owes: [ADR-0049](docs/decisions/0049-the-pictures-folder-is-a-share.md)'s
image stage has never been through one** (the other is the new `driver.py`,
above). samba is installed and the
share verified on the device — a picture written to it over SMB was drawn
on the panel — and the stage that bakes it is written with `testparm`
assertions that pass against that device. **The next rebuild is what proves
the stage**, and it is the first thing on this image that is neither ours
nor a renderer.

**Nine things the panel found that no test would have**, which is the
argument for the gate:

- **The design draws this screen and the first build did not look for it** —
  it is in `source/Now Playing.dc.html`, not a file of its own, and
  `screens.md` says so in its first paragraph.
  **[LESSONS](docs/LESSONS.md) case 13**, one day after case 12 and the same
  shape: a summary read in place of the source. The screen was rebuilt to the
  drawing.
- **A flat 4px contour reads grey at 21px** — 62% of the ink against the
  clock's 35%, measured over a controlled field. It tapers with the type now.
- **`object-fit: cover` keeps 35% of a portrait's height**, which is where
  the blurred-halo fit came from. The halo costs nothing: 16.8 ms a frame
  with it and without.
- A fixed scrim cannot keep a moving clock legible, and a radial gradient
  still opaque at its box's edge draws a rectangle over the picture.
- **Artist pictures were asked for at 300 px and drawn at 1280** — Finding
  035's defect upside down.
- **The geocoder does not take what the row asks for**: `Berlin, DE` — the
  design's own example — returns nothing from Open-Meteo, where `Berlin`
  returns five. The daemon splits the string now and ranks the answers.
- **An unreachable geocoder was reported as a place that does not exist**,
  which sends the user to fix a row that was already right.
- **Rotation was hidden for every background but Pixabay**, though the
  behaviour was common — the worst kind of gap: the feature works and
  nothing offers it.
- **Pictures in folders were invisible**, and the path guard that assumed one
  segment had to become one that resolves and checks containment.

**Known and deliberate:** an empty on-device folder shows the clock on black
with no explanation *on the idle screen* — the region blanks, never the
screen — and the settings row is where it says why.

**Two measured traps recorded there:** the Art Institute's IIIF image server
403s without an `AIC-User-Agent` header (with a browser User-Agent too — the
JSON API answers fine without it, so it fails only when an image is
fetched), and NASA's APOD carries a `copyright` field naming a photographer
on most days, so it is not the public-domain source it is assumed to be.

- **9a** — the decisions: ADR-0044, 0045, 0046 Accepted, ADR-0022 amended
  for the catalogue/surfaced split, ADR-0047 opened for the idle screen.
- **9b** — Now Playing: one header instead of two, the album year from LMS
  first, the source mark de-pilled, and the synced lyrics fixed after the
  panel check.
- **9c** — the Library sweep: Add to queue, the artist route out of a New
  Music album, radio as a tinted grid, genre pills, the About error branch.
- **9d** — the settings vocabulary and the Settings screen, **appended on
  George's instruction** to cover Wi-Fi and LMS discovery: see below.

**The diff it is all built on is
[Finding 042](docs/findings/042-the-device-against-the-new-design.md)**, and
its §9 records the five panel-check findings and what each turned out to be.
Ground truth is the device: `npm run build` on `ui/` reproduced
`/opt/gexis-ui`'s bundle byte-identically, settings came from live
`/settings`, state from a real `/state` frame, and the design's inventory
from evaluating its own `INV` literal rather than its prose — which matters,
because the two disagree.

**9d is the one to read about before touching Settings.** ADR-0044 now
carries **seven** mechanics, not six: `grouped` was counted as a fixture of
the drop's demo and is a mechanic. `visible` is computed in the registry and
published per row — the panel filters and does nothing else. A `list` with
`kind: "server"` stores a value and every other list does not. 54 rows became
56; 36 are surfaced.

**Where a list's items come from is answered for two of three.**
`core/src/gexis_core/wifi.py` (NetworkManager through `nmcli`, daemon is
root so there is no polkit agent) and `discovery.py` (UDP broadcast on 3483,
protocol verified against the real server — `IPAD` comes back absent, so the
address is the datagram's source). Generic routes `GET`/`POST
/settings/{key}/items`. **Bluetooth's trusted devices are still 9f's** and
that row opens on its own empty state.

**Two traps in `nmcli` that fail quietly**, both now tested: `-t` output
escapes colons inside values, so `split(":")` cuts a network called `2:1` in
half; and a saved connection is not named after its network — this image's is
`preconfigured` — so SSIDs are matched through `802-11-wireless.ssid`.

**What 9d taught about the plan itself.** George found four things on the
panel that no subphase owned. Two were scheduled nowhere at all (Wi-Fi, LMS
discovery); `handoff_duration` and `reboot` were design keys owed to nobody;
and `grouped` was a mechanic nobody had counted. **The list of design keys
the registry lacks is now written out in the test by its owing subphase** —
nine to 9g, four to 9h — so the next omission fails a test rather than
waiting to be found on hardware.

- **9e** — one `device_name`, written to all four and applied at the next
  restart ([ADR-0048](docs/decisions/0048-how-the-device-name-reaches-four-services.md)).
  Gate run end to end: renamed to `SofaPi`, rebooted, all four advertised
  it; renamed back, rebooted, all four followed.

**9e's gate found two defects no amount of reading would have**, and that is
the argument for having it:

- **BlueZ never read `main.conf`'s `Name =`.** Its `hostname` plugin
  overrides it — the vendor file says so two lines above the setting — and
  this image had been setting it since Phase 2. The build asserted its own
  `sed` had matched, which passed every time and meant nothing, because the
  hostname was the same string. `/etc/machine-info`'s `PRETTY_HOSTNAME` is
  the real mechanism. **[LESSONS](docs/LESSONS.md) case 9.**
- **A rename locked the panel out of its own browser.** Chromium's profile
  lock is `<hostname>-<pid>` and it refuses to start when that hostname is
  not the machine's — a two-button dialog on an appliance with no keyboard.
  `gexis-kiosk-start` clears the three Singleton entries before launching.

**And one in the deploy, worth knowing before the next one.** `rsync -a` put
the repository's `644` over the `755` the image installs, so Chromium never
started while `systemctl is-active gexis-kiosk` still said `active` — the
unit is labwc, and labwc was fine. **After any kiosk restart, check
`journalctl -u gexis-core | grep 'GET /assets/index-'`**, which cannot be
true unless Chromium started, loaded and reached the daemon, and names the
build on screen. The eight scripts installed `755` are executable in git
now. **[LESSONS](docs/LESSONS.md) case 10.**

**9f — Bluetooth pairing ([ADR-0045](docs/decisions/0045-bluetooth-pairing-confirmation.md))
— is built and on the device.** Our own `Agent1` replaced `bt-agent
--capability=NoInputNoOutput`, the request reaches the panel, accept and
reject work, and the countdown is the agent's rather than the panel's.
`bt_discoverable` is implemented for real, all three options, with
`DiscoverableTimeout=0` for Always — the "3 minutes" defect. `bt_trusted`
has its item list and `Forget`, which 9d left to it: it was the one `list`
with no source. Devices come from BlueZ's object tree, **paired only** (the
tree also carries everything the adapter has merely seen while
discoverable), and Forget is `Adapter1.RemoveDevice`, not `Trusted = false`
— clearing the flag leaves the bond and the phone reconnects.

**Checked on the panel, 2026-09-21** (George: *"Works fine"*): his Pixel is
paired and trusted, Settings › Sources › Trusted devices lists it with a
Forget, and the sheet opens instantly. **The reject and expiry paths have
not been driven since the freeze was fixed** — accept has, by the pair that
is on the device. Forgetting the phone from both ends is what sets up
driving them.

**Two panel defects found after that code was written, both fixed.** The
pairing frame froze — countdown still, Reject doing nothing — while every
server-side check passed, because an `$effect` read what it wrote and Svelte
stopped updating the whole tree ([LESSONS](docs/LESSONS.md) case 11); and a
failed answer left both buttons disabled, a `try/catch` with no `finally`.

**And the `bt_trusted` row read "None" with a phone paired** (George, on the
panel, 2026-09-21): the row's value is a count, the panel counted `row.items`
as the design does, and the design carries its items inline where ours were
fetched when the sheet opens — so the row could only ever read the empty
answer. **The row and the sheet are two surfaces, and the sheet working says
nothing about the row.**

**[ADR-0044](docs/decisions/0044-settings-row-vocabulary.md) §1 is amended
for what that turned out to be about: when a `list`'s items arrive.** George,
seeing the sheet still flash as it opened: *"Isn't the list static? It should
be instant."* It was not static — the sheet refetched on every open and began
in its searching state whatever the answer cost. Measured on the panel frame
by frame: **spinner from 27 ms to 36 ms, devices at 56 ms**, over a BlueZ read
of 22–29 ms. So:

- **`discover: true`** — LMS discovery (2.5 s) and a Wi-Fi scan (seconds) go
  looking when the sheet opens and say so while they look. `wifi` carries the
  flag now; it always searched and only the server row said so.
- **no `discover`** — `bt_trusted`'s items are one `GetManagedObjects`, so
  they arrive **with the row** in `/settings` and the sheet opens drawn, the
  refresh running behind it. The same read gives the row its count.

Re-measured after the change: **the searching block never enters the DOM at
all** (a MutationObserver over the whole body for 600 ms), and the Wi-Fi sheet
still shows its own, with its own words. The three kinds are `server`,
`network` and `device` now — the two-way branch had `device` falling through
to Wi-Fi's side of it, so the Bluetooth sheet said it was *"looking for
networks"* and *"sweeping every channel"*.

**Design Claude is owed the `device_name` restart warning text.** The note
shipped in 9e says the true thing plainly as a placeholder.

**Two settings rows still report behaviour the code does not have**, each
found by measuring rather than reading: `travel_curve` names a curve 34 dB
quieter at mid-travel than ADR-0034's slider, and `max_ceiling` is `None`,
so no ceiling is enforced. The third was `bt_discoverable`, which reported
"3 min after boot" that nothing chose (BlueZ's 180 s default reverting an
untimed `discoverable on`) — **9f implemented it**, and Always now sets
`DiscoverableTimeout=0`.

**`device_name` is refused** — `HTTP 409 "not wired yet"`. The four service
names agree only because each was set to the same literal at build time.
Nothing propagates. That is 9e.

**Finding 042 §8 says what it did not cover, and George closed the gap-hunt
on cost.** Now Playing and Settings were compared element by element; Library,
WaitingServices, Handoff and Idle were sampled, and sampling missed real
items — George named six in one breath. Two are confirmed in the finding;
three are unchecked and are expected to surface during 9c, where he judges
them on the panel. **The unused instrument:** the drop ships `verify.html`
(38 checks) and `geometry.json` (landmarks at 1280×800, 3 px tolerance) —
Now Playing only, cheap to run, not yet run.

**The boot-screen work from earlier in this session is done and paused.** The
still is on the device, the handover is 10 ms, two of three flashes are
accounted for and one is unexplained; a red-`swaybg` diagnostic is prepared
and not run. [Finding 041](docs/findings/041-the-ten-seconds-with-no-animation.md) §§8–10.

**Three build-side hazards found by the survey, none fixed:**
`49b79c6` changed `systemctl enable gexis-splash-backstop.service` → `.timer`
without a `disable` or an `rm`, and `01-run.sh` still installs the service
unit, so a warm build can keep the old symlink and quit the splash at
`multi-user.target`; `01-firstboot/files/firstrun.sh:67`'s
`sed -i 's| systemd.run.*||g'` is greedy and would strip **every** quieting
option and `splash` itself — inert today only because it targets a placeholder
path, so the obvious-looking fix is the one change that silently kills the
animation; and `02-run-chroot.sh` asserts nothing about the systemd wiring it
creates.

**ADR-0041 — scrims dim but do not blur** is the substantial result of step 1.
`backdrop-filter` costs 24.5 ms a frame in draw-and-submit against a 16.7 ms
budget with the CPU idle; the compositor reads the live screen back every
frame, which is a tile-based GPU's worst case
([Finding 037](docs/findings/037-why-a-blurred-scrim-costs-the-panel.md)). Not
the radius, not the area, and Vulkan is worse. **It does not reach the target
on its own:** the rail goes from ~15 fps to ~36 against a 55 fps floor.

**The build now caches its downloads** ([ADR-0042](docs/decisions/0042-a-local-cache-for-vendored-downloads.md)):
six artefacts, ~308 MB, content-addressed in `~/.cache/gexis-player/downloads`,
proven on the second build — zero bytes fetched. **It is explicitly not a
backup**: it protects this machine, not a fresh clone. A mirror we control is
deferred and is the only thing that answers George's actual question.

**Two pieces of Phase 9 groundwork are done and unused**, both off-device and
both waiting for the sweep:

- **The unwired-UI audit** (criterion 2). All 66 interactive elements traced.
  One real dead control, fixed then; **the latent trap it named was real and
  is now closed** — `confirmSheet()` had no path for a wired `action` row and
  `lib/settings.js` never sent `POST`, so the first action ever wired would
  have had a silently dead button. `reboot` was that first action, in 9d,
  and `runSetting` is the missing call. The audit predicted this exactly.
- **The settings wiring map** (criterion 1). Of 48 unwired rows: 14 are a read
  away, 19 need a branch, 4 need the feature built, 11 need a route or a
  sub-screen. `viz_timeout` is read by the daemon but missing from `wired`, so
  the phone cannot change a setting something actually consults.









**Phase 7a — panel responsiveness — is closed** (2026-09-18). Artwork at the
size drawn, an instrument that survives its own scrutiny, and a baseline:
[Finding 034](docs/findings/034-what-the-panel-presents.md). **The target is
three things** (George): under 2 % of frames dropped, no interaction below
55 fps, and his own go-ahead. Everything failed it when measured, which is
the point of having it. **The open question, now Phase 9 criterion 0: why is
a playing panel never idle?** 71 % of wanted frames dropped with nobody
touching it; PeppyMeter is already eliminated.

**Read Finding 034's six instrument faults before measuring anything here.**
Each produced a confident, plausible number: partial frames counted as
dropped (17.9 % on an untouched panel), fixed coordinates that scrolled
nothing (25-31 %), playback uncontrolled (57.7 % where the same control had
said 0.00 %), every frame counted twice (102 fps on a 60 Hz panel), a rail
measured with nothing below the current track to scroll, and thin runs
averaged in.

**Next: Phase 8 - enrichment and lyrics.** It needs an ADR choosing the
providers before any code;
[Finding 030](docs/findings/030-free-enrichment-providers.md) compares the
free ones and recommends a key-free combination without deciding it.

**Phase 7 — library browse — is merged (PR #19, 2026-09-18).** Every step
was built and checked by George on the panel; the last, the queue rail, on
2026-09-18. [ADR-0038](docs/decisions/0038-library-and-radio-on-the-panel.md)
is **Accepted**, `docs/DEVELOPMENT.md` Phase 7 records what each step
settled, and the step-by-step narrative is in
[the archive](docs/HANDOFF-ARCHIVE.md). What the panel has now: Home as the
library root with New Music, the album page, the artist grid and artist
page, three-pane Browse with row actions, playlists, radio, and the queue
rail with Clear and a playlist chooser. Play means in order; Shuffle all is
its own button.

**Open, deferred by George: one investigation into what makes the panel
slow.** It started as the lists (the New Music strip scrolls unevenly, the
artist grid is slow to load, open and scroll - 917 artists in one pass) and
George widened it after step 10: *with the rail built, everything is "quite
slow"*. [Finding 032](docs/findings/032-panel-frame-times-during-a-scroll.md)
says what is and is not established, and warns that the instruments lie
before they help. **One candidate is already named rather than guessed:**
the queue rail asks LMS for 500 px covers and draws them at 42 px
(`ARTWORK_SIZE` in `adapters/lms.py` serves both now playing's well and
every queue row), where the library reads already ask for the size drawn.
Candidates for the lists: rendering only what is on screen, lighter cards,
letter buckets from the core. `content-visibility: auto` was tried on the
artist grid and removed - off-screen groups are only estimated, so the jump
rail landed inside the previous letter.

**Two defects from the step 10 check are worth carrying forward as
patterns**, both fixed with a test that fails without the fix:

- **A queue that could never grow.** It was read only by the *seed* status
  query at subscribe time, and every later change arrives as a CometD push.
  All three tests over it passed, because each called the reader itself and
  none drove the push loop. *A test that exercises a function is not a test
  that anything calls it* (`docs/LESSONS.md`).
- **A Peppy screen that could not be dismissed by touch.** Whether it is up
  was known only in memory, so a daemon started *while it is on screen*
  believed it was hidden and ignored every touch, stranding the panel behind
  the meter. Any state held about something outside the process has to be
  reconciled at startup, not assumed.

**Test data on George's LMS:** playlist folder `/playlist` (George set it;
it triggered a full rescan that renumbered the library). Playlists
`gexis-test-album` (122541), `gexis-test-mixed` (122543),
`gexis-test-empty` (122544) — George removes them. Finding 029's raw replies
are at `~/gexis-findings/029-raw/` on R2D2, deliberately not in the repo
(library listing, playlist names, a TuneIn serial).

**Probing SlimBrowse can start playback.** A radio walk that followed
`base.actions.go` played a station for 45 s (Finding 029). Resolve the
command and refuse anything ending in `play` or `add` before sending.

**Corrected in this session, worth not repeating:** Claude raised "playing
from the library must power LMS on" as an open decision. It was not: LMS's
auto-power-on on play is recorded in ADR-0027 (hardware, 2026-09-12) and
Finding 019. The repo was not searched first — `docs/LESSONS.md` case 4's
corollary.

**Measured 2026-09-17 against George's LMS (read-only), now in ADR-0038:**
the `radios menu:radio` reply has no `id` on any item, so Podcasts is
excluded by its `["podcast","items"]` command; `cover_300x300` is a 173 KB
PNG where `cover_300x300_o.jpg` is a 25 KB JPEG (one album);
`ignoredarticles` is "The El La Los Las Le Les".

**Phase 8 research is recorded, ahead of time:**
[Finding 030](docs/findings/030-free-enrichment-providers.md) compares free
enrichment providers (George asked 2026-09-17). Nothing decided; the provider
choice needs an ADR when Phase 8 starts. George: API keys are a per-user
setting, so a key is not a blocker (ADR-0022 inventory row added).

**The Phase 8 image is built and verified as a file, not flashed:**
`image/deploy/2026-09-18-gexis-player-v0.2.1-272-g10fbb44-dirty.img`
(478 s, first attempt; `image/verify-image.sh` - all checks passed). **It
did not test the loop-device fix:** R2D2 had not rebooted, so the nodes
were still the ones `modprobe` made by hand (Finding 033). That test is
still a reboot followed by a build.

**The Phase 7 image:**
`image/deploy/2026-09-18-gexis-player-v0.2.1-232-g65d62e3-dirty.img`
(464 s; `image/verify-image.sh` - all checks passed, including the venv and
`/opt/gexis-ui` byte-identical to this checkout). **The device still runs the
Phase 6 image** (`2026-09-17-gexis-player-v0.2.1-202-gf3674f3-dirty.img`)
with Phase 7 hand-installed, so a reflash is what proves the image.

**The device** was flashed and provisioned 2026-09-17. Both SSH keys authorized. **After every reflash**
append C3PO's key (`provision.local.env` carries R2D2's only; George chose
not to change `provision.sh`):
`ssh pi@gexis.local 'cat >> ~/.ssh/authorized_keys' < ~/.ssh/c3po_id_ed25519.pub`,
then `ssh-keygen -lf ~/.ssh/authorized_keys` on the device shows R2D2
`SHA256:UVfvJQXw…ci4` and C3PO `SHA256:d/pT3AST…tok`.

**Phase 6 is merged** (PR #18, 2026-09-17). George called the image checks
done without item-by-item results, so none is recorded as observed
(`docs/DEVELOPMENT.md` Phase 6 status).

**The loop-device question is answered
([Finding 033](docs/findings/033-loop-device-before-a-build.md)).** The test
HANDOFF set up was run on 2026-09-18: the state before the build was the
module autoloaded (`loop 45056 0`) and **no `/dev/loopN`**, and the build
failed at `export-image/prerun.sh` with the same
`mknod: invalid minor device number '/dev/loop0 (lost)'` as ever, in 210 s.
So **the module being loaded is not what decides it - the missing device
node is**, and `image/README.md`'s recorded root cause was wrong (now
corrected there). The failed build leaves a `/dev/loop0` behind, which is
why every rerun passes. **No durable fix is chosen: it needs George, and
`sudo`.** Candidates, none tried: create a node before the build; load the
module with `max_loop=8` so udev makes `/dev/loop0-7` at boot; or put the
reload in the build script rather than in someone's memory. Until then the
first build after a reboot fails and the second passes.

**Docker group:** after the reboot `id` shows `docker` (950) directly;
`newgrp` is no longer needed. Run builds detached so the session's memory
guard cannot kill them:
`nohup setsid bash -c "make image > ~/gexis-build.log 2>&1; echo BUILD-EXIT=\$? >> ~/gexis-build.log" >/dev/null 2>&1 </dev/null &`.
Move the previous log aside first. The submodule shows `m image/pi-gen`
afterwards: expected, leave it.

**Development moved to R2D2 on 2026-09-17** (see Machines).
`~/provision.local.env.bak-c3po-key` (holds the Wi-Fi password) can be
deleted once George is happy.

**Phases renumbered 2026-09-16:** 9 is settings wiring and UI polish (new);
10 is the plugin contract; 11 Plexamp and 12 (new); 13 is first
boot.

**Issues to look at later (Phase 6 hardware rounds, 2026-09-16):**

- **Over Bluetooth, the Plexamp app reports pauses late or not at all** — about
  6 s from its own button, 4.5 s or never for a panel command. The Spotify app
  on the same phone reports in 0.2 s (Finding 028, addendum 2). A2DP's
  stream-idle signal comes 3 s after the report, so it cannot help. With
  Plexamp the panel's icon falls back after 8 s. Next step, with the speakers
  on: does Plexamp's audio stop at the tap?
- **LMS had player `gexis` on fixed volume (`digitalVolumeControl` 0), cause
  unknown.** George found it as "phone volume does nothing while the panel is
  muted, and LMS's volume bar is frozen". Measured 2026-09-16: with 0, LMS
  moves its own number but always sends full level, so no LMS volume change
  reaches the device, muted or not. Mute then became a trap, because the one
  change that ends it never arrived. Set back to 1 with George's OK; re-tested
  while playing: LMS volume reaches the DAC again, and a change while muted
  ends mute (ADR-0034). **George never touched it,** and nothing in this repo
  sets it; it worked on 2026-09-08 (Finding 008). **Checked after the 2026-09-17 reflash: 1.**
  Still unchecked after an LMS restart. Nothing warns when it is 0; a candidate for
  Phase 9.
- **Pausing LMS moved the DAC slightly** (dummy −47 → −50 dB, DAC 152 → 150)
  during the same test. Small, unexplained, not investigated.
- **After a `gexis-core` restart, a phone already connected is not active.**
  The Bluetooth adapter seeds metadata from a `MediaPlayer1` that is already
  present but never calls `on_acquire`. It only matters when the daemon
  restarts, not at boot. **Both halves are fixed** (2026-09-18):
  George saw the library's "waiting for a service" block over a playing
  Spotify track, because go-librespot announces acquisition with events and
  events are edges - nothing is emitted for a stream that was already
  running. The adapter now reads `/status` when it connects and acquires if
  something is playing, the same shape as the LMS adapter's "player already
  powered on at startup". Measured before the fix: 66 s from connect to the
  next `will_play`. **Bluetooth is the same shape and fixed the same way:**
  acquisition there is driven by `InterfacesAdded`, and a `MediaPlayer1`
  that was already present produces no such signal, so the startup scan now
  acquires when its `Status` is playing. Neither adapter acquires for a
  *paused* session: one left paused before the daemon started cannot be told
  from one somebody abandoned, and claiming it would take the device from
  whoever has it.
- **LMS once reported a position about 5 s ahead on resume**, then corrected
  it at the next pause. Not reproduced on a second try; recheck with sound.

**Follow-ups, not blocking:**

- `viz_timeout` is read by the daemon but not wired in the settings registry,
  so the phone cannot change it (ADR-0035 says wire it with its feature).
- The stock skins are Volumio-branded; Gelo5's are the image default.
- Titles too long for their box are cut with "…"; the wrapper scrolls them.
- Fonts: DejaVu for text; DSEG7 (OFL) for time. PeppyFont not vendored.
- George once saw the spectrum overlap remaining time on `dash-spectrum`;
  not reproduced in 24 rotations or a direct start.
- **Lesson candidate:** hand-started test processes multiplied because pid
  files captured the wrong pid; George saw overlapping skins. Stop by looking
  processes up, not by trusting a pid file.

**Still open from earlier:** Claude Design owes drawn number/text editors and a
corrected `design/README.md`.


## From HANDOFF, 2026-09-24 (twenty-third session) — the visualiser's four faults, 9k, and criterion 0 before it closed

# Handoff

Last updated: 2026-09-24 (twenty-third session, on R2D2 — **Phase 9: 9a
through 9j are done and passed on the device. The visualiser's four faults
are fixed and measured, its ballistics are three settings, and 9k — the
library's pictures from fanart — is built, with the portrait sweep run on
George's own library. Criterion 0 has the panel measured: the still screens
are at 0.00 %, and every scroll's cost is the background's two blurs. The
image predates all of it**)

## Start here

**Phase 9's volume work is done and passed.** 9i (the level) and 9j (which
output) were built, checked on the device by George and merged into the
branch; the narrative is in
[`docs/HANDOFF-ARCHIVE.md`](docs/HANDOFF-ARCHIVE.md) under 2026-09-23.
**Everything since is the visualiser and 9k.**

### What happened after his pass, and what it cost to find

**The visualisation had four faults, three of them one symptom.** George
kept reporting "the spectrum is flashing" and each fix was correct,
measured, and not the whole answer — [LESSONS](docs/LESSONS.md) cases 22–26
are the record of that, and case 25 is the one to read.

1. **The bars overflowed their frame**
   ([Finding 049](docs/findings/049-the-spectrum-draws-more-bars-than-it-has-room-for.md)).
   The engine draws one global bar count for every skin. **`steps` is not
   the bar count** — ADR-0015 said it was and it is the *vertical*
   quantisation — so the count is now what the artwork holds, `origin.x`
   mirrored on the right because the picture has a frame, **one number for
   the whole corpus** because the engine reads it once and the relay
   re-reads it.
2. **Two skins drew the spectrum's blank panel as their dial**
   ([Finding 050](docs/findings/050-two-skins-name-the-wrong-background.md)).
   `111G5_Teletronix S+M` and `107G5_Marantz S+M` named the wrong file. The
   image corrects both and a build check refuses any skin that repeats it.
   **`skins.BROKEN` is empty**; `108G5_Kenwood Rev S+M` was never broken.
3. **The pipe had no frames in it**
   ([Finding 052](docs/findings/052-the-spectrum-pipe-had-no-frames-in-it.md)).
   peppyalsa wrote the thirty bands as thirty separate writes, so a poll
   landing mid-frame spliced two frames together. **The image now patches
   peppyalsa to write each frame in one call.** Measured: 1 read in 239
   ended mid-frame before, 0 of 891 after.
4. **The meters follow the volume**
   ([ADR-0057](docs/decisions/0057-the-meters-follow-the-volume.md)), at a
   third of the dB — the volume's 60 dB onto a dial drawn for 20. The tap is
   upstream of the DAC, so the daemon publishes what it is cutting and the
   relay applies it.

**And [ADR-0058](docs/decisions/0058-the-visualisations-ballistics-are-settings.md):
three rows** under *Meters and spectrum tweaks* — spectrum smoothing 90%,
needle fall 400 ms, needle smoothing 240 ms — each note opening with the
value to come back to. **Those three defaults are where the tuning ended,
not where George has settled.**

**[Finding 053](docs/findings/053-fixed-output-crashed-the-daemon.md): fixed
output crashed the daemon.** Found by a check George asked for on a detail.
Deleting the per-renderer volume memory left one call behind, on the one
path only fixed output takes. Fixed and verified; the mode works.

### 9k — the library's pictures, built 2026-09-24

[ADR-0059](docs/decisions/0059-artist-portraits-in-the-list.md), on
[Finding 054](docs/findings/054-what-lms-knows-about-artist-identity.md).
**Two buttons in Settings → Enrichment**, fanart first with LMS as the
fallback, everything re-asked on every press, progress in George's own
words.

- **The portrait sweep is measured and done on his library: 917 of 917 in
  seven minutes, 525 found.** 759 distinct answers stored, 492 with a
  picture — so **about 43% keep LMS's photo**, which is fanart's coverage
  and not a fault. The grid will look mixed.
- **One walk serves both buttons.** fanart returns an artist's albums in the
  artist call, so a cover sweep makes no per-album request, and the
  release-group ids come from a 145 ms *lookup* rather than the search
  endpoint that 503s.
- **LMS cannot hold the MusicBrainz ids for us** (Finding 054 §10): no write
  path in its API, and the plugins in that space import tags rather than
  write them. A household that wants this shared tags its files with Picard.
- **Enrichment's four dead rows are wired** — the master toggle, lyrics and
  artwork each became a reason not to *ask* a provider; the confidence
  threshold is read on every ask and now gates the sweep too.

### Where it stands right now

- **The album-cover sweep was still running** when this was written — ~917
  artists at about 3 s each, so **45–50 minutes**, more than the 25–30 first
  estimated. Its number is in the settings row.
- **The image is a long way behind.** It predates all of the above.
- **Waiting on George:** whether the mixed look of the artist grid is
  acceptable. **The ballistics are closed** (George, 2026-09-25: the three
  settings are there for him to fine-tune, so the defaults need no verdict).
- **Criterion 0 is closed** with the screen opens below Phase 7a's floor
  ([ADR-0076](docs/decisions/0076-criterion-0-closes-with-the-opens-below-the-floor.md)),
  **to be revisited before Phase 13**.

### Criterion 0 — the panel measured, 2026-09-24

**Steps 1 and 2 are done: the still screens are at 0.00 %.** A pulsing badge
and a progress bar animated with `width` were what an untouched panel was
paying for (Findings 056 and 057); both are gone.

**Step 3, the scrolls, is answered — and it cost two retractions.**

- **[Finding 058](docs/findings/058-what-the-scrolls-are-not.md) withdraws
  two of Finding 055's numbers.** The instrument counted dropped frames the
  compositor had marked as not affecting smoothness, so **every figure it
  had ever printed was high by roughly a factor of two**; and
  `queue-rail-scroll` was measured on a sixteen-track queue that **moved
  0 px**, which makes the claim that ADR-0041 took the rail from 13.9 fps to
  50.0 unsupported. `albums-scroll` moved 191 px against the grid's 574.
  **Finding 055's table needs re-taking** — a corrected one is in 059.
- **The harness now refuses both mistakes**, swipes the same 170 px in every
  scene, and prints how far each run actually travelled.
- **[Finding 059](docs/findings/059-what-the-panel-pays-for-its-blur.md)
  names the cause: `filter: blur()` on `PanelBackground`.** A blur is
  re-evaluated over whatever area a frame damages, so the cost is the
  scroller's *area* and nothing about its contents — which is why Finding
  058's eight candidates were all negative. Suppress both blurs and the
  artist grid goes **25.6 fps / 33.81 % → 54.4 fps / 1.61 %**. The queue
  rail, which sits on an opaque plate that occludes the blur, does not move.
- **Layer promotion does not help and a smaller radius does not help**: a
  9 px blur costs nearly what 70 px costs. Only `filter: none` does.

**The fix that works, measured: hand the browser a small picture instead of
a filter.** The artwork URL carries its own size, so a 16 px cover stretched
over the panel *is* a blur, with no filter at all — **44.7 fps / 6.50 %** on
the artist grid, within 1 fps of removing the background altogether.

**This is a product decision, not a build task.** It changes the look twice:
`saturate(1.7)` is a filter too (keeping it costs ~2 fps), and the weave
loses its blur unless it is baked into an image — it is static, so baking
keeps it exactly. Nothing is implemented; **an ADR comes first, and George
has not yet ruled**.

**[Finding 060](docs/findings/060-the-queue-rails-own-cost.md): the rail's
own 17.9 % is two decorations.** Its plate's `box-shadow: -30px 0 80px` —
an 80 px blur, the same family again — and `.qrow__remove`, a 44 × 44 box
with a border and two rotated bars on every row. About eight frames each:
38.2 → 46.1 → **53.5 fps and 0.00 % dropped**, with artwork and text still
drawn. Measured in eight interleaved rounds after a block-by-block pass
drifted.

**[Finding 061](docs/findings/061-the-background-wants-a-layer-of-its-own.md):
the fix is one line and it is invisible.** `.bg { will-change: transform }`
takes the artist grid from **27.8 fps to 52.9**, as good as deleting the
background, and is pixel-identical — max difference 2 of 255, photographed
paused. **It also corrects Finding 059 and a report to George**: three of
059's rows used `[aria-hidden='true'] .bg`, which matches nothing, so
"layer promotion does nothing" was three more control runs.

**And `kNotOpaqueForTextAndLCDText` is confirmed.** With
`--disable-lcd-text` every scroll reads `SCROLL_COMPOSITOR_THREAD` and the
display draws **~58 frames a second** on both the grid and the rail. The
first reading of that flag was wrong: `PipelineReporter` under-counts a
scroll the compositor drives, said 11.7 fps, and George was told the cure
was worse than the disease. The harness now reports `drawn/s` beside it.
**The flag was tested and reverted; the device is back as it was.**

### Next

**Four decisions are with George**, with numbers and pictures: the one-line
background layer, the flag, the rail's shadow and the rail's remove button.
Nothing is implemented and each needs an ADR first.

**And the device has a hardware flag worth George's eye.** `vcgencmd
get_throttled` reads `0xd0000`: under-voltage, frequency capping and the
soft temperature limit have all *occurred* during this uptime — historical
bits, none current, at 74.5 °C and a full 1.8 GHz. Not a UI measurement,
but it is the kind of thing that makes measurements wander.

## From HANDOFF, 2026-09-25 (twenty-fourth session) — Phase 9 closing, all five criteria, as it carried them

# Handoff

Last updated: 2026-09-25 (twenty-fourth session, on R2D2 — **Phase 9 is
COMPLETE. All five criteria closed on George's own word, in one session:
criterion 0 on lived judgement with the opens below the floor, 1 with every
surfaced settings row acting, 2 with the check that was lying about two rows
fixed, 3 with his review's three findings, 4 with the handoff's own list
triaged. Next is Phase 10, the plugin contract.**)

## Start here

**Criterion 0 is closed** and
[ADR-0076](docs/decisions/0076-criterion-0-closes-with-the-opens-below-the-floor.md)
says so honestly: the scrolls reach 56.9–59.5 drawn/s at 0.00 % dropped, and
**the screen opens are 30–53 fps at 2.5–5.6 %, below Phase 7a's floor of 55
and 2 %** ([Finding 067](docs/findings/067-what-the-panel-presents-at-the-end-of-criterion-0.md)).
George closed it on lived use — *"the panel feels fast based on current
interaction"* — not on the numbers. **Revisit before Phase 13**, the setup
phase, when the panel stops being his.

**Phase 9 is complete**, and the five closures are recorded where they were
written — `docs/DEVELOPMENT.md`, each struck through with the closure above it
and the original text kept below.

- **0 — the panel meets Phase 7a's target.** Closed on lived judgement, not on
  the numbers: scrolls reach 56.9–59.5 drawn/s at 0.00 % dropped, **the opens
  are 30–53 and 2.5–5.6 % against a floor of 55 and 2 %**
  ([ADR-0076](docs/decisions/0076-criterion-0-closes-with-the-opens-below-the-floor.md)).
  **Revisit before Phase 13.**
- **1 — every ADR-0022 row wired or scoped out.** Checked against the running
  daemon: of 74 rows, no surfaced row is unwired and none carries a `?`.
- **2 — no unwired UI remains.** Four generated lists. It found one thing, and
  the thing was the check
  ([Finding 071](docs/findings/071-what-the-panel-shows-that-does-nothing.md)).
- **3 — the review pass with George.** Three issues, all fixed.
- **4 — the handoff's issues triaged.** Ten items
  ([Finding 074](docs/findings/074-the-handoffs-issues-triaged.md)).

### What was wired this session

Three commits, in this order, each verified on the hardware before the next:

1. **The device says which build it is.** `version` and `image_build` read
   `/etc/gexis/image.info`, which the image now writes — nothing on a running
   device could report it, because the `.info` beside the image is on the
   build host. A device flashed before that stage existed says `unknown`
   rather than showing an empty row.
2. **Three handoff rows** — `restore_transport`, `show_transition`,
   `handoff_duration` — read where they are used, so none needs a callback.
3. **Reclaim, and the two Bluetooth rows.** `reclaim_lms` takes the device
   back for LMS when a session ends, **off by default and opt-in by row**:
   ADR-0027 declines to do it, and the reclaims that were measured were
   spurious — a Spotify session ending because a phone locked would drag LMS
   back on. `bt_pairing` needed more than storing, because the capability is
   fixed when the BlueZ agent registers and `NoInputNoOutput` means BlueZ
   never asks at all — so a change unregisters and registers again.
   `bt_autotrust` was read per request already and simply was not settable.
   **ADR-0022's note for it was stale**: there is no
   `gexis-bluetooth-trust.service` in the image; the agent does the trusting.
4. **[ADR-0077](docs/decisions/0077-a-source-that-is-off-is-not-running.md):
   a source that is off is not running.** The last four rows — the three
   `Enabled` toggles and `headless`.
5. **The two orange dots**, both found by George reading the screen. The dot
   means a row's marks carry `?`, a decision still owed. `version` and
   `image_build` were still asking one that had been answered when they were
   wired; `version` says `unknown` correctly on this image, and `built` now
   falls back to `/etc/rpi-issue`, which pi-gen writes on every image, so it
   reads **2026-09-19**.
6. **[ADR-0078](docs/decisions/0078-the-transition-screen-waits-for-the-threshold.md):
   the transition screen waits for the threshold.** `handoff_threshold` showed
   `1` with no slider because a `number` row only draws one once it is wired —
   and it had stayed unwired because **nothing had ever read it**. It now means
   how long a takeover has to be in flight before the panel explains it; 0–3 s
   in 0.5 s steps, 0 being the old behaviour. Five runs on the panel
   ([Finding 069](docs/findings/069-the-transition-screen-against-the-threshold.md)).

### ADR-0077, because it is the one with teeth

Off means the renderer's unit is stopped **and disabled**, its adapter is not
watching, the state reports it unavailable, and arbitration refuses it. Three
things worth carrying forward:

- **Disabled, not just stopped.** A row whose effect ends at the next boot is
  a row that lies the second time you look at it.
- **A row only the panel honoured would not be a switch.** Spotify Connect is
  advertised on the network, squeezelite is a player in the LMS app, and a
  Bluetooth device is in a phone's settings screen. So Bluetooth off **powers
  the radio down** as well as stopping `bluealsa-aplay`, and disables the unit
  that unblocks rfkill at boot.
- **The gate is in the core, not the adapters.** ADR-0013 says the three
  defaults implement the public plugin contract; a plugin that read a settings
  row named after itself would put that row in the contract. The adapter's
  `run()` is wrapped instead. That also ends what would have been permanent
  noise — with go-librespot stopped, the Spotify watch retried every five
  seconds forever.

**`systemctl disable --now go-librespot.service` measured 7.0 s**, all of it
stopping the unit, so the call goes through `asyncio.to_thread`. Inline it was
seven seconds in which the daemon answered nothing. After: the row's own `PUT`
returns in 18 ms and the next request in 5 ms while the unit is still stopping.

**`headless` stops three units** — kiosk, visualiser, and the panel warm-up
that is pure boot cost with no kiosk to warm for. Turning it on from the panel
closes the panel; it is reversible from a phone, and only from a phone. 12 s
to the panel gone, 20 s to it back.

7. **[ADR-0079](docs/decisions/0079-with-lms-off-the-panel-is-two-screens.md):
   with LMS off, the panel is two screens.** George's answer to the question
   ADR-0077 left open — *"Library, browse and radio go with it."* Nothing
   playing is the waiting marks at 1.8× with a settings icon in the corner;
   something playing is Now Playing as the root, Home button become Settings,
   artist line inert, no mini strip. **The row decides it, not
   `availability.lms`**, which also goes false when the server is merely
   unreachable. Six states on the panel
   ([Finding 070](docs/findings/070-the-panel-with-lms-off.md)).

**Both dots are gone**, and no surfaced row carries a `?` any more.

**And building screen 7 found a bug in ADR-0077**: switching off the *active*
renderer left it active forever, because cancelling its watch is also how the
release event stops arriving. The panel showed a stopped Spotify's track,
artwork and progress bar indefinitely, while the same payload said the renderer
was unavailable. Fixed with one `relinquish`; [LESSONS](docs/LESSONS.md) 39 is
the part worth keeping.

## From HANDOFF, 2026-09-25 — how Phase 10 was planned, as it carried the plan

### How Phase 10 was planned, and what the plan got wrong

**Planned 2026-09-25 and reshaped by three of George's decisions**: themes
leave for Phase 14, the three default renderers **stay in the core process**,
and **Plexamp is** the contract's fourth-renderer proof.

Keeping the defaults in place makes ADR-0013's claim — *"implemented against
the public plugin contract, not special-cased"* — untrue as written, so
[the record is amended](docs/decisions/0013-defaults-implement-public-contract.md):
they are the contract's **source**, not its consumers, and
`core/tests/test_contract_surface.py` pins the surface so the wire schema and
`Capabilities` cannot drift apart in silence.

**The order, and the reason for it:**

1. ~~**The Plexamp hardware check**~~ — **done 2026-09-25**
   ([Finding 077](docs/findings/077-plexamp-on-gexis.md)). Plexamp headless
   4.13.2 is installed and claimed on the device. **It can be a renderer**: a
   commanded stop works, it frees the ALSA device and keeps running, so
   ADR-0008's reversal is not triggered. Two things to carry into Phase 11 —
   the device is held for a deterministic **14 s** after the stop, so its
   `release_ladder` needs a longer polite grace than the default; and **the
   audio path does not work for the meters**, because it opens `hw:5,0`
   directly rather than `pcm.output`, in **S32_LE**, which is the format moOde
   measured as giving an all-zero peppyalsa FIFO.
2. ~~ADRs: the transport~~ — **done**, George took the recommendation:
   [ADR-0084](docs/decisions/0084-plugins-speak-json-lines-over-a-unix-socket.md),
   a Unix socket carrying JSON lines. The plugin channel can claim the audio
   device and lie about what is playing, which is not the class of thing
   ADR-0028 left open on the LAN.
3. ~~Draw the contract from `Adapter` and `Capabilities` as they are.~~ —
   **drafted**: [`docs/PLUGIN-CONTRACT.md`](docs/PLUGIN-CONTRACT.md), version
   1, **and deliberately not frozen**. It freezes after a non-renderer has
   been built against it, not before. `test_contract_surface.py` now checks
   the document against the objects as well as the objects against
   themselves, which is the drift guard ADR-0013's amendment promised.

   **The `kind` split is the part to attack**: `renderer` declares a unit, a
   release action and capabilities; `service` declares a unit and nothing
   else. If a Beszel agent cannot be said as a `hello` with
   `kind: "service"`, the contract is wrong.
4. **Discovery — the mass of the phase.** `"lms"` appears in **six core
   modules outside `adapters/`** and **ten UI files**, so "no core changes"
   means a manifest, a scanned directory, and settings rows and source artwork
   arriving from the plugin. The unsurfaced `plugins` row is where it lands.
5. ~~The **Beszel agent** against the draft, *before* freezing it.~~ —
   **built 2026-09-25**, and it did its job twice over: it found that a plugin
   could declare rows but nothing could switch it off (ADR-0086's amendment),
   and then that a plugin's settings could not reach a third-party binary at all
   (ADR-0088). Both were holes in the contract, found by the plugin written to
   look for them, which is what this criterion is for.

   **All four of the questions the record said were owed are answered.** The
   hub is George's. The agent listens on nothing. It costs 14 MB and under 1 %
   of a core. It ships in the image, defaulting off — George's call.

   ~~**What is left is the enrolment.**~~ **Done 2026-09-25** — George entered
   the token and the hub key through the settings screen: *"Added the keys into
   the plugin and can confirm it works."* The cost is measured
   ([Finding 080](docs/findings/080-the-agent-enrolled.md)) and **throttle state
   turned out not to be there at all**, which ADR-0087 now says instead of
   claiming otherwise.
6. **Freeze v1** — the last step, and it must stay last. This criterion's plugin
   has now amended the contract **twice**; freezing before it was built would
   have frozen a contract that its first real consumer broke.

**Settings rows are done** (2026-09-25), and a plugin's now reach a process
that cannot speak to us: see ADR-0088 above. A manifest's `settings` are merged
into the registry — a renderer's under a sub-heading in Sources, the shape the
three built-ins already have — with keys prefixed by the plugin's id so two
plugins shipping `enabled` cannot collide. Rows go through the registry's own
validation and a bad one is dropped with the reason logged rather than taking
the device down. A write reaches the plugin as `setting` under **its own** key;
the value is stored either way, and a plugin that was down is handed every
current value in its `welcome`. Proved on the device with a service plugin
written in `socket` and `json`.

**Still open inside discovery: arbitration does not carry plugins.** A
`renderer` that connects is welcomed and **idle**, and the log says so rather
than pretending otherwise. That is the last piece — an `Adapter` built around
a session and registered with the supervisor — and it is what Phase 11 needs
before Plexamp can be an external plugin.

**Read [Finding 075](docs/findings/075-what-moode-learned-about-plexamp.md)
before starting.** George's moOde project built a Plexamp route and **parked
it**: pause and app-dismissed are byte-identical at every observable endpoint.

**That phrase is narrower than it sounds, and the second export settles it.**
It was about the *HTTP endpoints*. Plexamp on `:32500` turns out to fit
ADR-0010's ladder without bending:

| our contract | Plexamp, per moOde |
|---|---|
| `release()` — the polite stop | the API stop at `:32500`. Frees the DAC, leaves Plexamp running |
| `signal_stop(force)` | kill the unit — which needs a restart, so it is rightly the second step |
| `on_release` | **TCP count to `:32500` reaching 0**, seconds after the app goes away |

So **Plexamp looks viable**, on someone else's machine, with two gaps neither
project has measured: the stop test's "before" read was empty, and nobody knows
what the TCP count does after an API stop — if our own `release()` drops it,
the adapter reads its own polite stop as a user disconnect.

The finding also carries two smaller things — our `output.conf` pins no sample
format, and peppyalsa gave moOde an all-zero meter FIFO for S32_LE.

---

## From HANDOFF.md, 2026-09-26 (was the twenty-fifth session's narrative) — Phase 10 and Phase 11 complete, the contract frozen at v1

## Start here

**Phase 11 is complete**, all six criteria, and **Phase 10's criterion 2 with
it**. The contract is frozen at v1.

**The one number that describes this renderer**: taking the device from LMS
costs **0.2 s**; giving it back costs **12.6–14.2 s**, because a commanded stop
confirms at once and Plexamp's native layer holds the device until its own timer
expires. The plugin declares a **16 s** polite grace for itself and the ladder
honoured it in all six takeovers — no SIGTERM, no SIGKILL, for a renderer the
core knows nothing about
([Finding 085](docs/findings/085-the-takeover-gaps-and-the-controls.md)).

### Six amendments, every one found by building

This is the argument for the ordering, and the reason v1 was not frozen a week
earlier. Two plugins written against the contract broke it six times:

| | what could not be expressed |
|---|---|
| ADR-0086 | a plugin could declare rows and **nothing could switch it off** |
| ADR-0088 | a plugin's settings **could not reach a third-party binary** |
| ADR-0084 | the socket **authorised nobody but root** |
| ADR-0089 | arbitration carried a renderer **the published state had no slot for** |
| ADR-0089 | the supervisor had a **copy** of the adapter map, so the release ladder could not ask whether a plugin still held the device |
| ADR-0086 | the manifest's glyph reached the payload and **three screens never looked it up** |

**The fifth was mine**, written down deliberately with a reason that turned out
to be wrong, and it crashed the first real takeover with `KeyError: 'plexamp'`
from inside `_release_with_ladder`.

### What is not done, and is named rather than implied

- **Cross-rate takeover gaps.** Blocked since Phase 9 for a reason that has not
  changed: a large scan found **zero** non-44.1 kHz files.
- **Gaps against Spotify and Bluetooth.** Neither can be made to take the device
  on request — they answer 409 to `activate`, correctly — so measuring them
  needs a phone.
- **Claiming** from the `claim_token` row. The row exists and the plugin accepts
  it; Plexamp's own setup still does the claiming. **Not one of Phase 11's
  criteria** — something added to the list here.
- **`next`/`previous` moving between tracks.** Both reached Plexamp and were
  accepted, but the test queue held one track.
- **A boot.** The image carries everything; nothing built from it has been run.

### The two defects the device found, because they are the reason to read this

Both looked fine in a unit test and both would have shipped.

1. **The switch was lying.** ADR-0086's amendment synthesised a plugin's
   `Enabled` row with `default: True`, while ADR-0087 has the image install
   Beszel's unit **disabled**. Two statements of one fact, and they disagreed:
   the screen would have read **Enabled** for something neither running nor
   going to start. It now asks systemd — `systemd.is_enabled`, once at startup —
   because a declared default is a copy that nothing would notice going stale.
2. **A credential arrived and nothing used it.** The restart on a changed value
   was `systemctl try-restart`, which touches a unit that is *active*. Switched
   on before anything was typed in — which is what anyone does, since the fields
   only appear once it is on — the agent refuses to start and sits in `failed`.
   `try-restart` does nothing to a failed unit. **In the first test the agent had
   been started by hand and the mechanism looked correct.** The gate is now
   `is-enabled`, with `reset-failed` first, because a unit that spent its
   `StartLimitBurst` while unconfigured is the expected path here.

The second one is **[LESSONS 41](docs/LESSONS.md)**: a test double built to work
does not visit the states the real subject starts in. The throwaway plugin's unit
was a shell script that always started, so the mechanism was measured against a
*running* unit six times out of six.

### What was built this session

Four commits, in this order:

1. **[ADR-0086's amendment, verified](docs/decisions/0086-a-plugin-declares-itself-in-a-manifest.md)** —
   every plugin gets an `Enabled` toggle. The three built-ins name their
   existing row with `enabled_row` and keep one switch each; a plugin that names
   none gets `<id>.enabled` wired to `systemctl enable/disable --now`.
2. **[Finding 078](docs/findings/078-what-the-beszel-agent-costs-and-listens-on.md)** —
   three of criterion 3's four open questions, measured before anything was
   built. **The agent opens an inbound SSH port on 45876 even when given a hub
   URL and a token**; `--listen -1` leaves it owning no listening socket at all,
   so **ADR-0028's "unauthenticated on the LAN" stance needs no extending**.
   14.3 MB RSS and 0.84 % of one core, as an unconnected floor.
3. **[ADR-0088](docs/decisions/0088-a-plugins-settings-reach-its-unit-as-environment.md)** —
   a manifest row may name an `env` variable, exported to
   `/run/gexis/plugins/<id>.env` at 0600, which the unit reads with
   `EnvironmentFile=-`. The case it exists for is a third-party binary that will
   **never** speak ADR-0084's protocol. Also: a manifest's `onlyWhen` names the
   plugin's own rows and is prefixed like `key`, which is what makes the fields
   appear. **The quoting was checked against real systemd**, not against its
   manual — seven values through a live unit, byte for byte.
4. **`image/stage-gexis/07-beszel/`** — the binary pinned at **v0.20.0** with
   the checksum agreed three ways, the unit, the `beszel` system user, the
   manifest, and `beszel-agent-listen-check.sh`, which asserts after every start
   that nothing is listening on 45876 and refuses to run a build where `-1` has
   stopped working. `var/lib/beszel-agent` joined ADR-0083's backup members: the
   fingerprint there is the identity the hub binds this system to, which is the
   Spotify pairing's lesson applied before it could be learned twice.

5. **The Plugins category**, after George corrected the placement, and
   **Finding 080** once he had entered his keys: the connected cost, the
   throttle gap, and a backup read back out of its own archive to show it
   carries the enrolment. The three keys needed nothing added — they are
   settings — and the fingerprint, added earlier, is there.

**1160 tests pass.** The device is left with the agent **installed, enrolled and
running**, and one current backup from 18:57 that contains the enrolment.

### Where it stands right now

- **`gexis` runs the flashed image**, not an rsynced tree —
  `2026-09-25-gexis-player-v0.2.1-513-g8cbff39.img`, on a **new card**. The old
  one is kept intact and untouched, which is a better fallback than any
  archive. **Phase 9 holds on it**: no orange dots, no visible-and-unwired row,
  and `version` finally reports the build instead of `unknown`
  ([Finding 076](docs/findings/076-the-first-flash-since-the-settings-work.md)).
- **George's state was restored onto it** from the pre-flash copy: 41 settings,
  3,664 enrichment rows, the phone's pairing, and `idle_url`. Checked usable
  rather than merely present — 8 of 8 artist portraits served from the cache.
- **PR #26** is open with everything: https://github.com/gcarstoiu/gexis-player/pull/26
- **A new image is built and verified as a file**:
  `2026-09-25-gexis-player-v0.2.1-559-gf475cfa.img`, from `main` at the merge of
  PR #27 — so it carries all of Phase 10 and **none** of Phase 11
  ([Finding 081](docs/findings/081-the-first-image-with-the-plugin-stage.md)).
  `07-beszel` ran for the first time, `verify-image.sh` gained a section for it
  and passes, and the agent binary in the image is asserted to be the one that
  was enrolled and measured. **Nothing has been booted** — every statement about
  it is about a file. **Not flashed.**
- ~~**[ADR-0083](docs/decisions/0083-a-backup-leaves-the-device.md) is rsynced on
  top, not in the image.**~~ — **it is in the image now**, along with ADR-0085's
  ALSA default and the four plugin manifests. Backup, the share and a restore
  round trip were verified on the hardware before this; what the build settles is
  that the *stage* installs them.
- **The album-cover sweep has not been re-run** since the raw-name and
  collaboration fixes. 82 newly placed artists would now find release groups.
  George's low-cover report turned out to be the Bluetooth path (ADR-0080), so
  this is still owed and still unmeasured.

### Phase 11's order, and where it stands

**George, 2026-09-25:** *"start 11, with the aim as having plexamp as the new
renderer as a plugin."*

1. ~~**The adapter.**~~ — **done**, [ADR-0089](docs/decisions/0089-arbitration-carries-a-plugin-renderer.md),
   with the detail at the top of this file. It came first because everything
   else in the phase is written against it.
2. **Plexamp in its own repository**, speaking the contract, with **no core
   changes** — which is Phase 10's criterion 2, and the only thing that proves
   the renderer half of the contract is right. **Blocked on George**: see
   "Next, and it needs George" above.
3. **Freeze contract v1**, last, on that evidence.

### Still open, and none of it blocking

**Three decisions are labelled in the ADRs:**

- **Is 1.8× the right scale for the waiting screen?** A judgement, not a
  measurement: two services come to 680 px of the width and about 300 px of the
  height. George asked for *"not the entire height and width of the screen"*
  and this is the reading of it.
- **Should turning `headless` on hand tty1 back to a getty?** Today the screen
  goes blank until the next boot, which then reaches a login prompt normally
  (the kiosk's `Conflicts=getty@tty1` stops the getty and systemd does not
  start it again). Measured on the device.
- **Should `handoff_exempt_pairs` survive?** With a working threshold it
  changes no outcome — both its pairs are far under any value the bar offers.
  It stays because it is measured evidence and because removing published
  state is Phase 4 criterion 4's business (ADR-0078).

**And the device has a hardware flag worth George's eye.** `vcgencmd
get_throttled` read `0xd0000` last session: under-voltage, frequency capping
and the soft temperature limit have all *occurred* during that uptime —
historical bits, none current, at 74.5 °C and a full 1.8 GHz. Not a UI
measurement, but it is the kind of thing that makes measurements wander.

**The Beszel agent does not close this.** It cannot read those bits at all
([Finding 080](docs/findings/080-the-agent-enrolled.md)) — they come from
`vcgencmd get_throttled` over `/dev/vcio`, which it never opens. George gets
temperature and CPU over time, which is two of the four parts he asked for on
2026-09-18. **Whether something small should sample the bits themselves is a
decision nobody has taken.**

## From HANDOFF.md, 2026-09-27 (was the twenty-sixth session's narrative) — ADR-0091 and ADR-0092, Plexamp takes and gives back the device

## Start here

**[ADR-0091](docs/decisions/0091-a-plugin-renderer-is-taken-off-the-device.md) is
built and measured** ([Finding 089](docs/findings/089-the-takeover-after-adr-0091.md)).
Five commits, all landed separately so each can be reviewed on its own:

| | where | what |
|---|---|---|
| 1 | `arbitration.py` | the `sigterm_grace` and `sigkill_grace` rungs **poll** instead of sleeping blind — [Finding 016](docs/findings/016-polite-grace-blind-sleep.md)'s fix, which had only ever been applied to the polite rung |
| 2 | `adapters/plugin.py` | `PluginAdapter.signal_stop` always sends **SIGKILL** — a SIGTERM death is not a failure to systemd, so `Restart=on-failure` never fires and the renderer would not come back |
| 3 | `gexis-plexamp` | `polite_grace` **16.0 → 0.5** |
| 4 | `arbitration.py` | the ladder logs the **rung**, not a signal it no longer chooses |
| 5 | `plexamp.service` | `Wants=` moved to `[Unit]`, `StartLimitBurst` 5 → 20, `RestartSec` 5 → 1, and two `verify-image.sh` checks |

### Then ADR-0092, which George found by using it

He reported *"Cannot takeover with plexamp. The plexamp mobile app fails to
playback"* — and it was not ADR-0091. **Plexamp could not take the device from a
renderer that was holding it at all**, reproduced against LMS as well as Spotify.
The circle: Plexamp must open the ALSA device to start playing, and the plugin's
only evidence of an acquisition *was* playback starting.
[Finding 085](docs/findings/085-the-takeover-gaps-and-the-controls.md)'s
*"LMS → Plexamp, 0.2 s, five times"* was measured against an LMS that had already
let go, so this had never been tested.

[ADR-0092](docs/decisions/0092-a-play-queue-is-an-acquisition.md): a `playQueueID`
the plugin has not seen is the deliberate act, the refused timeline carries
everything needed to ask again, and `device_freed` — the hook ADR-0089 already had
for this — issues the play once the device is free. **No contract change.**
Measured at **0.55 s** from the controller's request to Plexamp holding a playing
LMS's device. Two commits in `gexis-plexamp`, none in the core.

**George has tried it from his phone** — *"Seems to work."* — which is the path
none of the measurements could reach.

### The image: built and verified, 2026-09-26

**`2026-09-26-gexis-player-v0.2.1-608-gd29ee48.img`**, 4.8 GiB, 700 s, manifest
annotated. `image/verify-image.sh` — **all checks passed**, including the four
that are new today:

```
ok   plexamp.service pulls the plugin in, from [Unit] where it counts
ok   the plugin tree is not nested
ok   the plugin in the image is the release it pins (a816fc5e7670)
ok   plexamp.service has the restart headroom a killed renderer needs
```

**The first attempt at this build was thrown away**, and it is the reason two of
those checks exist. `cp -a SRC DEST` copies *into* `DEST` when `DEST` exists, and
builds here run `CONTINUE=1` over a preserved rootfs — so the warm rebuild left
v0.2.0 in place and hid v0.2.1 at `src/gexis_plexamp/gexis_plexamp/`, which
`PYTHONPATH` does not import. The stage reported success in a second and the
verifier passed, because the file it looked for existed. Found by reading the
rootfs rather than the exit status; stopped at `export-image`, so no artefact
escaped.

**Still nothing booted.** The artefact is checked as a file, which
`docs/LESSONS.md` case 5 is explicit is not the same thing.

### Shipped: v0.2.1 is published and the stage pins it

`gcarstoiu/gexis-plexamp` **v0.2.1** is released, and
`image/stage-gexis/08-plexamp/01-run.sh` pins
`a816fc5e7670766a38288207a5add56ecf4d6df061e907011b9d5e799128553c`. **The pin was
verified against the published asset**, not assumed: downloaded after release and
compared, and separately `git archive --format=tar.gz --prefix=gexis-plexamp/` at
v0.2.0 was shown to reproduce *that* release byte-identically, so the command is
the release process rather than a guess at it.

Seeding the build cache to stand in for an unpublished asset was considered and
rejected on the way: `fetch-cached.sh`'s own comment says *"A build that has never
seen the cache has to work, or the cache becomes a hidden build dependency."*

### What it costs and what it bought

| | before | after |
|---|---|---|
| takeover, by the ladder's own clock | 12.6–14.2 s | **0.9 s** |
| device freed after the signal | — | **143 ms** |
| player answering again | never went away | **4.04 s** |
| six back-to-back takeovers | — | **nothing failed**, one restart each |

**The fifth commit is the one to read.** `Wants=gexis-plexamp.service` had sat
under `[Service]` since the stage was written, where systemd's answer is *"Unknown
key 'Wants' in section [Service], ignoring"* — so ADR-0090's *"one switch controls
the pair"* had never actually worked, and nothing noticed until a release ladder
started stopping the player for real. `verify-image.sh` now checks it **by
position**, because the key being present was never the part that was wrong.

**One claim was corrected the same day it was written.** ADR-0091 said the stale
"connected" clears because plex.tv's `presence` flips within ≤10.5 s. That was
measured on a unit that *stayed stopped*; with `Restart=on-failure` the player is
back in about a second and `presence` never flips — correctly, since a player you
cannot see is one you cannot cast back to. What changes is that the PMS session is
gone and the player reports `state="stopped"`.

### Why, in one paragraph

Plexamp gives the device back in ~14 s where LMS takes 0.4 s.
[Finding 088](docs/findings/088-making-plexamp-behave-like-the-other-renderers.md)
decomposed it: the stop is immediate (`BASS: Stopped in 0 ms`), output is
suspended at +3 s, and **the open PCM is held in `SETUP` for a further ~11 s**.
That is squeezelite's own behaviour — which is why `squeezelite.service` carries
`-C 1` — except that Plexamp exposes no `-C`, and **no runtime lever inside it
releases the device**: `audioDeviceUuid` re-initialises BASS and plays on,
`setSinksForSource` needs a mesh, `remoteControl` is not settable over HTTP at
all. The second complaint, the phone still showing the player as connected after
LMS takes over, has the **same single cause and it is ours**: the polite rung
polls for the whole of `polite_grace` and returns `POLITE` the moment the device
frees, so the rung always wins and the player is left running, registered and
claimed.

### The measurement that licences the design

| signal, `systemctl kill -s` | what systemd does |
|---|---|
| **SIGTERM** | unit `inactive`, `ExecMainStatus=15`, `Result=success`, `NRestarts=0` — **it does not come back** |
| **SIGKILL** | back by itself at t+0.6 s, `NRestarts=1`, plugin unit with it |

`pcm` stayed `closed` throughout both, and after a full restart: **Plexamp opens
the ALSA device when it plays, not when it starts.** That sentence is what makes
this safe. [Finding 013 §1](docs/findings/013-phase2c-attack-test-and-spotify-reliability-defects.md)'s
restart storm — shipped and reverted twice — needed a renderer that grabs the
device the moment it is back, and `LmsAdapter` carries the warning *"before
proposing a third."* **This is not a third attempt**: there is no restart hook,
`Restart=on-failure` is the only path back, and the storm's precondition is
absent by measurement.

### The four symptoms, and which of them are actually fixable

| | status |
|---|---|
| 14 s takeover | **fixed and measured: 0.9 s** (Finding 089) |
| phone still shows it connected after LMS takes over | **the cause is fixed** - the player is no longer left running and claimed. But `presence` does *not* flip (the restart beats the timeout); what changes is that the session is gone and the player reports stopped. **Whether the phone's chrome follows is unobserved** |
| panel waits for renderers until playback starts | **not fixable.** Nothing reaches the player when a controller selects it; ADR-0027 already says acquisition is deliberate |
| panel does not follow a phone disconnect | **not fixable, and not a defect.** A disconnect does not even stop playback, so the panel showing Plexamp as active is correct |
| *(found while testing)* could not take the device from a renderer holding it | **fixed and measured: 0.55 s**, from never (ADR-0092) |

The two "not fixable" rows are established across five places — the player's HTTP
routes, its timeline subscriber list, the PMS client table, the PMS session, and
pubsub — and corroborated by an independent implementation of the player side,
whose own source says *"Plexamp clients do not subscribe nor send wait=1."*
**Nobody needs to sweep this again.**

### The one lead still open

`/player/timeline/poll` is logged **zero** times by Plexamp, for any address,
including our own plugin which polls it every second. So the log shows commands
and not polls, and it cannot say whether the phone polls the timeline while it is
attached. **If it does, a sustained absence of polls is a real presence signal**
and the fourth row above stops being impossible. Answering it needs one
`tcpdump` on `:32500` while George's phone is attached — a minute of his time,
not a session's.

### Decision 2 is still George's, and independent of this one

The **Squeeze Plex Hub** route reaches the same DAC bit-identically
(`S32_LE 192000Hz 2ch` both ways, LMS handed the original `file.flac` from the
PMS, no transcode) and hands the device back in 1.0 s. It already advertises this
device's own squeezelite as a Plex target over GDM — it has been in George's
player list all along. The cost is that Plexamp's playback engine is replaced by
LMS's and Phase 11's plugin becomes a metadata shim. **Not rejected, not
started**, and ADR-0091 does not pre-empt it.

### Still open, and none of it blocking

- **Cross-rate takeover gaps.** Blocked since Phase 9, unchanged: a
  large scan found **zero** non-44.1 kHz files.
- **Gaps against Spotify and Bluetooth.** Neither can be made to take the device
  on request — they answer 409 to `activate`, correctly — so measuring them needs
  a phone.
- **Claiming** from the `claim_token` row. The row exists and the plugin accepts
  it; Plexamp's own setup still does the claiming. Not a Phase 11 criterion.
- **The Plex-metadata work is now phase 15**, last in the queue, after themes -
  George moved it there on 2026-09-26. It was 11a, sitting immediately next. It is
  drafted and not started, and still needs an ADR for where the Plex credential
  lives. [Finding 086](docs/findings/086-what-the-plex-server-could-answer.md) is
  the measurement it would be built on.
- **Plex lyrics.** `/library/streams/<id>` 404s for every one of 40 `lrc` streams
  sampled, unexplained.
- **A boot.** The image carries everything; **nothing built from it has been
  run.**
- **Everything is pushed.** `gexis-plexamp` `main` is pushed and released as
  **v0.2.1**, and `gexis-plexamp` has nothing outstanding.
- **Nothing outstanding.** PRs [#28](https://github.com/gcarstoiu/gexis-player/pull/28),
  [#29](https://github.com/gcarstoiu/gexis-player/pull/29) and
  [#30](https://github.com/gcarstoiu/gexis-player/pull/30) are all merged, R2D2 is
  **on `main` at the #30 merge**, the tree is clean, and
  `phase-11-plexamp-plugin` is fully merged and can be deleted whenever somebody
  wants to. `gexis-plexamp` `main` is pushed and released as **v0.2.1**.
- **Three PRs for one session**, because each merge landed while work continued on
  the same branch. Worth avoiding next time by branching again after a merge
  rather than pushing onto a branch whose PR has already gone in.

## 2026-09-27 blocks, moved 2026-09-28

The fixes branch that became PR #31, and the two Peppy branches (PRs #32 and
#33), all merged on 2026-09-27.

**Before this branch ships:**

1. ~~`gexis-plexamp` has two unreleased commits~~ **Released as v0.2.2**
   (2026-09-27): `9e8111d` (the ladder does not wait for Plexamp) and `0851615`
   (Plex's chevron). Pinned in `image/stage-gexis/08-plexamp/01-run.sh` at
   `83aed15c…`, **checked against the published asset** through both `gh` and the
   public URL the build fetches; `git archive` at the tag reproduces it.
2. **`gexis` runs all of this by hand, not from an image.** Core modules, Peppy's
   renderer and driver, the UI bundle, `plexamp.service` and its helper,
   `squeezelite.service` and `output.conf` were installed over the
   `v0.2.1-608-gd29ee48` image. **Reflashing that image undoes every fix below.**
   The next image has to be built from this branch.

### What changed, one line each (ADR or commit)

| | |
|---|---|
| backup | holds Plexamp's claim; go-librespot's **`state.json` only** - `config.yml` is the image's, and older archives still restore (it is skipped, not refused). Measured against the real 18:10 archive |
| startup | every unit is brought in line with its switch, **both ways, plugins included** (ADR-0077 amended) - a restore used to leave Plexamp and Beszel switched on and not running |
| Plexamp → Spotify | stuck progress bar: `polite_grace` 0, `release` answered at once, `device_held_by` reads `/proc` instead of `fuser` (2 ms vs 98) - ADR-0091 amended. **1 in 12 still loses** on the probe; accepted under ADR-0095 C |
| Plexamp restart | **starts idle, keeps its volume**: `plexamp-start-idle` rewrites `@Plexamp:state` before every start. Without it a killed Plexamp came back holding the DAC unasked (Finding 013 §1's precondition) or at volume 100 |
| volume | Spotify is **told** the level playing on takeover (go-librespot's answer is a constant 100 under `external_volume`); a plugin answers with its last reported level - ADR-0054 §5 amended |
| Spotify release | **pause, 0.25 s, stop** - a bare stop left Spotify's servers counting, so a transfer back jumped ahead or skipped the track |
| LMS | squeezelite plays through **`output_wait`** - an open that waits for a busy DAC: audio 5.5 → 2.3 s after *play* on a powered-off player (Finding 091, ADR-0095 as amended). **go-librespot stays on `output`** - two waiters deadlocked the core for 68 s. Every renderer call under the arbitration lock is bounded to 2 s |
| ADR-0093 | **immovable: squeezelite and go-librespot are never built or patched by us** |
| transition screen | shown on **every** takeover for `handoff_duration` (default **1.5 s**; the threshold row and ADR-0010's exempt pairs are gone - ADR-0094), announced **before** the new renderer, and appears at once instead of fading in |
| Plex mark | Plex's chevron at 512 px from the public-domain Commons SVG; the mark URL carries the file's hash, because a day's cache kept the old one on every panel surface |
| Peppy | badge **centred in the slot the skin draws** for 23 skins (`badge-slots.json`, from rendering all 99), **80% of its field** on every skin, a dark edge so LMS's mark holds on light skins |

### Then: branch `peppy-animated-skins`, stacked on the one above

**Turntable and cassette skins that move** (ADR-0096, George's six decisions,
all "recommended"): 90 more skins - 48 turntables, 20 tape recorders, 15
cassettes, 7 from `t1800` - fetched at build time and pinned by sha256; the
1280x720 packs letterboxed to 1280x800. Deployed on `gexis` by hand; **the
build stage (`05-peppy/01-run.sh`, new `02-run-chroot.sh`) has never run in a
real image build.** The first image built from here is its first test.

| | |
|---|---|
| motion | vinyl with the art on it, tonearm, reels - `gexis_peppy_motion.py`, 6° steps at 8 fps |
| drawing | **what moves repaints everything over it, in upstream's z-order** - the first cut flashed titles, half-drew art and "masked" the arm (George) |
| memory | PeppyMeter's needle cache **off**: it had grown the driver to 1.4 GB across the skins, rotation or not |
| text | the clock at the skin's own size; **27 ticker-only skins get a still "Title • Artist • Album" line** (George's choice A; the scroll stays deferred) |
| cost | 12-38% of one core vs 35% for George's static spectrum skin, 349-489 MB - [Finding 092](docs/findings/092-what-the-animated-skins-cost.md) |
| settings | corpora **Turntables** (48) and **Tapes** (39), by what a skin declares; **Animate turntables and tapes** and **Record speed** 33/45 (ADR-0022 [N], George's choice) |
| fixed after George looked | previews for all 189; 18 turntables' records (`album,theme` file names); Peppy's warnings, which upstream's `use.logging = False` silenced (LESSONS 43) |


**Then, branch `peppy-next` (PR #33, pushed):** **Image built from it:**
`image/deploy/2026-09-27-gexis-player-v0.2.1-680-g1a0042d.img` (735 s); rootfs
read and `verify-image.sh` passed, now covering the motion and gauge modules and
the badge slots. **Not flashed.** nine more badge slots (George's
Naim S+M and Kenwood Rev S+M among them); the animated skins' rows moved into
**Visualisation tweaks** (renamed from *Meters and spectrum tweaks*); and
[ADR-0097](docs/decisions/0097-what-the-visualiser-shows-beyond-the-title.md) -
the ticker scrolls, and progress, volume, mute/play/shuffle/repeat icons,
elapsed/total time and the next track are drawn. **Display only - George: the
visualiser is never actionable.** Smooth rotation is a setting, **Rotation:
Stepped (default) / Smooth** - George chose it after the numbers (Vertere 44 →
84-87 % of a core). All 90 animated skins swept on the panel after it, three frames each.

**Done 2026-09-27:** gexis-plexamp **v0.2.2** released and pinned; **PR #31**
(the fixes, into `main`) and **PR #32** (this branch, into the fixes branch -
retarget to `main` once #31 merges); **one image with everything**,
`image/deploy/2026-09-27-gexis-player-v0.2.1-664-gc0d64ed.img`, 735 s warm.
The new stage ran for the first time and letterboxed all three 720p packs; the
rootfs was read, not trusted (every change present, pictures 1280x800, no
`skins-letterbox` left behind); `verify-image.sh` passed - **it has no checks
for the animated packs yet**. **Not flashed.** Next: George flashes it; then the
ticker's scroll, smooth rotation and the extra fields, on a new branch.

Open here: smooth rotation is not built (stepped only, as measured); the
deferred keys (progress, elapsed/total time, volume, the ticker's scroll and
next track) leave their room empty; no rotation setting proposed - the numbers
did not call for one.

---

## From HANDOFF.md, 2026-09-28 (was the twenty-eighth session's narrative) — PR #34 merged, the image after it

## Start here

**PR #34 is merged** (a807110; George's comment on it records why a plugin was
withdrawn). **The image from it is built, verified and cleared for George to
flash:** `image/deploy/2026-09-28-gexis-player-v0.2.1-717-g44bad0a.img`,
sha256 `5bdcd871…1843`. 79 `verify-image.sh` checks pass, and a walk of 10,587
entries in the image found nothing of the withdrawn plugin; the same walk found
8 in the previous image (LESSONS 45). `stage-gexis` was rebuilt from stage 2 for
it. The withdrawn plugin's work is kept locally only; the pointer is in
`docs/SESSIONS.local.md`.

### Branches and PRs

| Branch | State | What is on it |
|---|---|---|
| `main` | a807110 | Everything to PR #34: Phase 12 (plugins fetch their software on the device, Remove) and 12b (Legal and Credits) |
| `phone-remote` | PR for review | ADR-0101's **phone mini player** (verified on George's phone); ADR-0102 (Settings stays a bookmark, with the gexis mark as its icon); **grim in the image** (`04-ui/00-packages`, checked by `verify-image.sh`); Phase 13a in DEVELOPMENT.md; LESSONS 45 |

### After George flashes

1. Restore his backup onto the fresh card. It is the first test of **restore,
   then download**: Plexamp's switch comes back on, Plexamp is downloaded at
   boot with its progress in the row, and starts signed in (its claim is in the
   backup). Then Remove on Plexamp.
2. The `phone-remote` PR, then an image with it.
3. **Debug logs** (below), on its own branch and PR.
4. Phase 13, then 13a, then 14.

### gexis

- Runs `phone-remote`'s core and UI, installed by hand. The flash replaces it
  with `main`; the mini player comes back with the next image.
- The withdrawn plugin's files, units, pins and settings are gone from it.

### Decided, not started

- **Debug logs: built on branch `debug-logs`** (ADR-0103; George: *"Persistent
  logs based on debug setting in Settings -> System. Off by default."*).
  Verified on gexis: on keeps the journal on the card and flushes memory into
  it; the logs **survived a reboot**; off removes the drop-in and the files
  and leaves systemd's folder. The startup check once took the image's empty
  `/var/log/journal` for kept logs and restarted journald for nothing; fixed
  (files, not the folder) before the PR.
- **Phase 13a, plugins you install and update** (George, 2026-09-28: a phase
  set before themes). Criteria in DEVELOPMENT.md. Its ADR comes first.
- **Settings as an installed app: not now** (ADR-0102). The HTTPS routes are
  kept there for later.

### Open, none blocking

- **LMS's power-on reaches the core 1.45-1.5 s after the press** - LMS's own
  status-push filter, now most of what is left of Finding 091's gap. A plain
  CometD subscription or the CLI's `listen` would be immediate (ADR-0095, *Not in
  this record*). **George, 2026-09-28: recorded, no action; he will watch for it
  in normal use.**
- **Bluetooth "Not provided", once**, 2026-09-26 22:08: `MediaPlayer1` appeared and
  no track information ever followed. George could not reproduce it the next
  morning and suspects the phone's battery saver. Not explained.
- **A paused Spotify is not an acquisition after a core restart**, and a later
  resume sends no `active` - so the core does not know Spotify took the device.
  Needs a restart during a pause to happen. Seen, not fixed. **George,
  2026-09-28: recorded, no action; he will watch for it in normal use.**
- **Hand-installed on `gexis`, not in the image:** `python3-pytest` (Peppy's tests
  only pass where pygame has fonts, which is the device). `grim` joins the image
  with the `phone-remote` PR (George: *"Keep grim in the image"*); until that
  image, reinstall it by hand after a flash.
- **The Restore row reads "4 paired"** (seen 2026-09-28): a list row's count is
  labelled "paired", Bluetooth's word, for backups too. Cosmetic, not fixed.
- Everything from before this session that is still open is in the archive's
  2026-09-27 block: the Squeeze Plex Hub route (decision 2), the timeline-poll
  lead, cross-rate gaps, Plex lyrics.

## From HANDOFF.md, 2026-09-30 — Phase 13 (first-boot setup), step 4 and George's review; merged as PR #37

# Handoff

Last updated: 2026-09-28 (twenty-ninth session, on R2D2).

## Start here

> **Done 2026-09-29:** George deleted the withdrawn plugin's public GitHub
> repository; checked gone (not in the account's list, API "could not
> resolve", public page 404). The local archive is untouched.

**PR #37's image, built from its head (ee6a365):**
`image/deploy/2026-09-29-gexis-player-v0.2.1-789-gee6a365.img`, sha256
`74dc726c…a045`, 83 `verify-image.sh` checks (the shutdown pause unit among
them), the core files identical to the commit. It includes the fresh start
(LMS paused as the device goes down, ADR-0095's 2026-09-29 measurements).

**Phase 13a is under way on `phase-13ac`, in a second worktree at
`~/projects/gexis-player-13a`** (kept apart so an image build here cannot pick it
up). Steps 1-3 and `tools/sample-plugin/`: tested on the device (then `sofa-pi`)
- the sample uploaded, listed, switched on under a temporary user, refused
everywhere outside its data folder, removed with nothing left. **The upload
notice's wording is a draft for George.** The device runs 13a's core and UI by
hand; the image above does not have them.


**Phase 13 (first-boot setup, ADR-0031, ADR-0104) is built through step 3 on
`phase-13`, PR #37, and every step was run on gexis with George.** The image
for step 4 is built and verified:
`image/deploy/2026-09-29-gexis-player-v0.2.1-759-g3d38d11.img`, sha256
`2d57de1a…7b8b`: it waits up to 20 s for wlan0 after switching the radio on,
retries a failed start in 15 s, and shows the radio's state with the reason.
(755-g6eb6439, the radio fix alone, failed the same way on the second blank
card.) The radio fix is 6eb6439 ( the first blank card, from
746-g14b1a95, could not raise the setup network - Wi-Fi is rfkill-blocked until
a country is set, ADR-0104's 2026-09-29 section, LESSONS 46). 81
`verify-image.sh` checks, the setup modules and the UI
bundle identical to the branch, no `/var/lib/gexis`, no saved Wi-Fi, no `wlan`
rfkill state. **George flashes it on a second card** (gexis's own card stays).

**Step 4's card: Option A (George, 2026-09-28).** Only Claude's SSH key goes
on it, **by hand** into the card's `firstrun.sh` (`SSH_PUBKEY=`, from
`image/provision.local.env`) - no Wi-Fi, name or time zone. `make provision`
cannot do that: it writes every field of its env file. The card is left in
R2D2 after flashing; **identify it with `lsblk` and tell George which device
before writing anything.** SSH on is the one way the card is not blank; setup
still sees a new device (no saved Wi-Fi), and the Wi-Fi country stays unset.
Without the key nothing could be read afterwards: not criterion 4's name, not
the country.

**Phase 9 criterion 0's revisit: done 2026-09-29, the waiver stands**
(Finding 101; George: *"really snappy"*, then *"We go with A"*). Settings open is
the one to watch.

**Decision owed (George, no hurry):** make `outputs.resolve`'s fallback prefer
a HAT over the Pi's own outputs. Today a card whose DAC is not the
`sndrpihifiberry` the shipped `output.conf` names falls back to the first output
with a volume control, likely the headphone jack; setup's Output step lists the
DAC but starts on the jack. George asked whether a HiFiBerry/IQaudIO DAC+ would
be recognised: listed by its own name if its EEPROM identifies it, read from
the code, never tried.

**Step 4 ran on 2026-09-29** on the second card (now `sofapi4`, <sofa-pi address>;
gexis's own card is out of the Pi). What it found and what was fixed, all on
`phase-13`, each deployed by hand and run with George:
- the radio is blocked on a blank card (6eb6439), then a race (3d38d11) -
  ADR-0104's 2026-09-29 section, LESSONS 46;
- **a rename left LMS unavailable since Phase 9e** (the core looked for
  `gexis`) - 84d0985, ADR-0048 amended;
- George's review: the panel as one step at a time readable from 2 m, "Phone
  connected" only with a DHCP lease, mobile-data warnings, the last screen
  with the Lyrion outcome apart, no idle clock or home screen during or at the
  end of setup, Change from Review returns to Review, the phone page's
  blurred backdrop, and **Lyrion only on the user's explicit choice** (find /
  address / off).
Seen on the last run (18:03): Joining → "SofaPi4 is on HomeNet" + "Found your
Lyrion server" → restart, no home screen between; the name in all four places
after it. **Not yet seen:** image 759's first-try setup network on a blank
card (the device's radio is long unblocked); the Music step with nothing
preselected on a new device; the scroll band on the phone (fix 6eaf8bd,
untested). The next image carries all of it.

Step 4's original plan: an image from `phase-13` on a card flashed with nothing pre-seeded (the
new-device path: setup network after 15 s, the "Set up gexis" hero, the name
reaching all four places, the Wi-Fi country on a card that never had one).

| Step | Commits | On gexis |
|---|---|---|
| 1. The core decides on setup, holds the setup network, retries every 5 min | 931e4d8 | open in 3.9 s; a phone on it left alone; home Wi-Fi back 3.6 s after the scan |
| 2. The panel shows the way in: network, password, two QR codes | 44dd4de | George joined and opened the page from both codes |
| 3. The phone's setup page; the core keeps the answers and applies them | cfa30d0 | wrong password refused in 14 s, setup back 0.7 s later with the reason, page resumed on Network; right password joined in 10 s |
| After George's review | b0e403c, 8de9e51, 4280626, 96337ff, da803f6 | Continue on Network goes to Review after a failed join; `clock_format` setting (Settings and setup); compact Display tiles; the panel's hero with a large icon (photographed: open, joining, failed); the reason from NM's `Error:` line, not its hint |

**Testing on gexis (no Ethernet):** a file `/run/gexis-setup-trial` with
`retry=<s>`, then restart `gexis-core`: the core opens the setup network over
the working Wi-Fi, and its own retry gives the Wi-Fi back once no phone is on.
Arm a transient guard timer as well (`image/tools/ap-trial.sh` shows the
shape). Screenshots during a trial: `systemd-run --uid=pi --on-active=N` with
`XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim`. **A trial that
finishes setup leaves a profile named after the network and `setup-done`;
remove both** (done after each run today).

**Not tested yet:** the new-device path and its hero; a rename (restarts the
device); changed time zone, output or Headless through setup; hidden and open
networks; Ethernet; the page on an iPhone. The phone page was seen by George
only, not photographed.

## From HANDOFF.md, 2026-10-02 — Phases 13c and 13a as they stood on 2026-09-30; both merged (PRs #42, #41)

## Start here

**Phase 13c (updates over the network) is under way on `phase-13c`**, in the
worktree `~/projects/gexis-player-13a` (13a merged as PR #41). Images built
there are hard-linked into `~/projects/gexis-player/image/deploy/` - George
flashes from there; name the full file when asking, and check
`/etc/gexis/image.info` after boot before testing anything.

| Step | State |
|---|---|
| 0. Tested set measured | Finding 104 |
| 1. Our parts as Debian packages | **ADR-0107.** Images 833 (first from packages), 849, 852, 856 built; 833 ran on sofa-pi |
| 2. Releases and the key | **ADR-0108** (amended: a release is four parts - ours, skins, rpi, debian - each a GitHub pre-release **named by its content**, so an unchanged part is never uploaded again; a signed `parts` file on the release page). Key `E63B…ABB7`, subkey only on R2D2, backup printed and on USB, deleted from R2D2. `packaging/release/build.sh` / `publish.sh` (paced ~450 uploads/h after GitHub's secondary rate limit blocked the account for ~20 min on 2026-09-30) |
| 3. The updater | **Built and shown on sofa-pi** (Finding 105): 833→849→852 updates, a deliberately broken release put back. `gexis-update check / install / scheduled` |
| 4. Settings migrations | Built |
| 5. Settings → System → Updates | **Rebuilt to ADR-0110** (George's findings after running an update himself, 2026-10-01): release numbers `x.y.z` from a `v` tag, approved with the notes; the Release tile with one button; the update modal with every step and a download bar; playback stops on consent (no silence wait), nothing resumes; the panel locked behind a full-screen message; night runs 03:00-04:00, only when nothing plays. Release notes signed on each release, shown under Release |
| 6. Our plugins updating | Met by releases (13a criterion 5, read from the code; a changed Plexamp pin not yet shown) |
| 7. One update from GitHub | **Done**: sofa-pi 852 → 867 in 56 s (by hand-placed updater, LESSONS 49), 867 → 871 by George himself. Found on the way and fixed: release tags hijacking versions (LESSONS 50), GitHub renaming `~` in 73 file names, packages not reproducible, editing a running publish script (LESSONS 51). **0.3.0** (ADR-0110) published to testing 2026-10-01; **0.3.1** follows once sofa-pi is on 0.3.0, so George sees the new screens. Proposed, not decided: each package file uploaded once, into pools (ADR-0108 amendment, apt and GitHub each tested) |

**New users start from an image** (ADR-0105 amended, George: *"A now with B
later"*): promoting a release to stable attaches `gexis-player.img.xz` (1.14 GiB,
signed) at `/releases/latest/download/gexis-player.img.xz`; a Raspberry Pi
Imager listing with the first public release.

**After 13c, decided (George, 2026-09-30: *"After 13c"*): go-librespot
0.9.0 -> 0.10.2** (four releases behind: 0.9.1, 0.10.0, 0.10.1, 0.10.2). Read
their notes for events, audio output and volume; change
`packaging/go-librespot/pins.sh`; test takeovers both ways, resume and
volume on the device; publish to testing - the first real use of the update
path for a component.

**Also 2026-09-30:** a restore brings the backup's device name back in all
four places (it had left LMS and the network disagreeing); a resumed Spotify
after a core restart is an acquisition; Claude Design's 13b handoff is stored
on branch `design-13b` (its stale `IMPLEMENTED-DIFFERENTLY.md` not taken), and
Attached screen / Screen rotation are in ADR-0022's inventory for 13b.
**Decided:** the output fallback stays (the user picks); passwordless `sudo`
decided when the first release is made; the GPL source offer for the OS
packages we publish is checked before then.


**Phase 13a (plugins you install and update) is built through criterion 4 on
`phase-13ac`**, in its own worktree at `~/projects/gexis-player-13a`, and run on
`sofa-pi` (the second card, <sofa-pi address>) with George. Upload from a phone
with progress and a result, a sandbox under the player's own unit (1 GB,
enforced - Finding 102), updates that restart a running plugin and keep its
switch, backups of settings and data, an optional manifest `area`
(ADR-0086 amended). **Criterion 5 - our own plugins updating from tested
versions - waits on 13c's repository.** The device runs this branch's core and
UI by hand; no image has them yet.

**A real streaming receiver was packaged and uploaded as a test plugin** (local
only, never on GitHub; its files stay in the local archive). It found five bugs in 13a, all
fixed; the costly one was the release ladder looking for a template unit's
processes in the wrong cgroup and answering "free" (LESSONS 47). What a
renderer author should do differently is in `docs/WRITING-A-PLUGIN.md`,
*What a real renderer taught us*. `tools/handover-check.py` repeats the
takeover-and-return check on the device (makes sound; 9 of 9 on 2026-09-30).

**Decided 2026-09-30 (George):** installing or removing a plugin keeps
restarting the core (ADR-0106); a cast a controller sends paused stays paused;
the DAC's click on a sample-rate change is recorded and accepted (Finding 103),
a driver-level mute not investigated.

**Phase 13 (first-boot setup) is merged (PR #37).** Its step-4 narrative is in
the archive's 2026-09-30 block. Its image:
`image/deploy/2026-09-29-gexis-player-v0.2.1-789-gee6a365.img`, sha256
`74dc726c…a045`, 83 `verify-image.sh` checks.

**Decided 2026-09-30 (George): the output fallback stays as it is** - *"no.
The user gets to select"*. A card whose DAC is not the `sndrpihifiberry` the
shipped `output.conf` names falls back to the first output with a volume
control (likely the headphone jack), and setup's Output step, which lists the
DAC by name, is where the user picks it. Not built: a preference for a HAT.

**The `pi` user's passwordless `sudo`** is decided when the first release is
made, not before (George, 2026-09-30; ADR-0107 decision 3).

**Phase 9 criterion 0's revisit: done 2026-09-29, the waiver stands**
(Finding 101; George: *"really snappy"*, then *"We go with A"*).

### Branches and PRs

| Branch | State | What is on it |
|---|---|---|
| `main` | f073fc2 | Everything to PR #37 (Phase 13, first-boot setup), and the design and brief PRs #38-#40 |
| `phase-13ac` | ahead of `main`, PR open | ADR-0105 and ADR-0106 accepted; Phase 13a criteria 1-4; ADR-0086 amended (`area`); Findings 102, 103; LESSONS 47; `docs/WRITING-A-PLUGIN.md`; `tools/sample-plugin`, `tools/sample-renderer`, `tools/handover-check.py`; the Spotify resume fix |

### gexis

- **Its own card is out of the Pi.** The Pi runs the second card as
  `sofa-pi` (<sofa-pi address>), with `phase-13ac`'s core and UI by hand, the
  memory controller on (`cgroup_enable=memory` added to `cmdline.txt` by hand,
  the original kept as `cmdline.txt.before-memcg`), the test plugin and the
  sample `tone` renderer (off). gexis's card needs a reflash and restore
  before it goes back. What follows is gexis's card as it was left.
- Flashed 2026-09-28 with `image/deploy/2026-09-28-gexis-player-v0.2.1-730-g66d931e.img`
  (sha256 `942d8582…eb79`, 80 `verify-image.sh` checks pass), provisioned, and
  George's backup restored. **Restore, then download worked**: Plexamp was
  fetched at boot in 31 s and runs. Not yet checked: that it came back signed
  in, and Remove on Plexamp.
- Runs `phase-13`'s core and UI **installed by hand** (not in an image), and
  `ap-trial.sh`. On its Wi-Fi it behaves as before: setup not needed. Its
  setup password is `naccw4n2` (in `/var/lib/gexis/setup-password`).
  `python3-pytest` is not reinstalled yet.
- The core's tests run on R2D2 from a venv: `python3 -m venv <dir>` and
  `pip install -e 'core[test]'` (none existed this session).
- It holds a saved connection "Pixel 10 Pro Network" from the restore - one of
  the configured networks ADR-0031's 5-minute retry would look for.

### Decided, not started

- **Phase 13c, updates over the network** (ADR-0105 accepted). 13a's
  criterion 5 rides on its repository. Then **13b, other screens**, waiting on
  Claude Design (`design/briefs/13b-screen-families.md`).
- **Settings as an installed app: not now** (ADR-0102). The HTTPS routes are
  kept there for later.

### Open, none blocking

- **LMS's power-on reaches the core 1.45-1.5 s after the press** - LMS's own
  status-push filter, now most of what is left of Finding 091's gap. A plain
  CometD subscription or the CLI's `listen` would be immediate (ADR-0095, *Not in
  this record*). **George, 2026-09-28: recorded, no action; he will watch for it
  in normal use.**
- **Bluetooth "Not provided", once**, 2026-09-26 22:08: `MediaPlayer1` appeared and
  no track information ever followed. George could not reproduce it the next
  morning and suspects the phone's battery saver. Not explained.
- ~~A paused Spotify is not an acquisition after a core restart~~ - **fixed
  2026-09-30** on `phase-13ac`: George hit it (a plugin upload restarts the
  core), it was reproduced on `sofa-pi`, and `playing` now acquires.
- **The Restore row reads "4 paired"** (seen 2026-09-28): a list row's count is
  labelled "paired", Bluetooth's word, for backups too. Cosmetic, not fixed.
- **A phone that opens `/` posts `/panel/painted`** (seen in Finding 099's
  trial). That call ends the boot animation (ADR-0043 §3), so a phone opening
  the page during boot would drop the splash before the panel draws. Read
  from the code, not seen happen.
- Everything older that is still open is in the archive's 2026-09-27 block:
  the Squeeze Plex Hub route (decision 2), the timeline-poll lead, cross-rate
  gaps, Plex lyrics.

---

## 2026-10-02 block, moved 2026-10-03

Last updated: 2026-10-02 (on R2D2).

## Start here

**Phase 13b (other screens) is built on `phase-13b`, in the main checkout,
waiting on hardware tests and its PR.** 13c (updates over the network) is
merged as PR #42 and 13a as PR #41; their narrative is in the archive's
2026-10-02 block. Releases are published from here to the testing channel:
**0.5.0 is the latest** (serial 10, 2026-10-02), after 0.3.0-0.3.3 and 0.4.0.

| Part of 13b | State |
|---|---|
| Families, Chromium zoom, screen.env, bar UI | Built, rendered against a fake core (ADR-0109) |
| The screen list | 110 HDMI models (foonerd's presets, MIT); George's four Waveshare screens marked Tested |
| Recognising, choosing, Keep this screen? | Built. **Amended 2026-10-02** (George: *"A and C"*): asked only when the picture changes (forced mode, scale, rotation) - the 10.1" is kept without asking, the 13.3" and the bars are asked; after setup the phone says so and the panel waits 2 minutes; a go-back resets Settings too. **Not yet in a release** |
| Setup's Screen and Visualiser steps | Built; the Visualiser step names the skin count (copy approved) |
| Skins per screen size (ADR-0111, decisions 1-15) | **All four steps built and in 0.5.0**: five `gexis-skins-<W>x<H>` packages (66-652 MB), none in the image, installed with consent by `gexis-update pack-install`; the visualiser draws the installed pack, a smaller one centred on black; Legal and Credits. A device that kept `gexis-skins` keeps it (marked manual) |
| Update UX (ADR-0110) | Built and used by George through 0.3.x |

**Next, in order:**
1. **0.5.1** with the Keep changes, when George asks (notes approved by him
   first; the release number is approved with them).
2. **Hardware**, as George's screens allow: the 13.3" (1920 x 1080 - the
   visualiser's speed on a Pi 4 feeds the hardware requirements, ADR-0111
   decision 12), the bars' modes and touch, recognition fingerprints for the
   three screens not yet seen, the letterboxed and centred skins by eye.
3. **Before the 13b PR** (ask George first): DEVELOPMENT.md's 13b
   acceptance rewritten to what was built, IMPLEMENTED-DIFFERENTLY entries
   (upload placement, playlist 420, the bar's deviations), optionally a
   round-3 brief for Claude Design.
4. **Phase 13d, DACs** (DEVELOPMENT.md): Volumio's DAC list, the DAC2 HD and
   IQaudio DAC+ first. An ADR first.

## From HANDOFF.md, 2026-10-08 - the release list, the 2026-10-07 state, 0.9.2-0.9.3 and the old Start here

**Release list before the first public release (2026-10-07, George's order):**
- Hardware feedback (was Report this hardware): steps 1-5 built; renamed and in two steps (2026-10-07); was owed - a kinder
  name ("hardware feedback"), and the sheet in two steps, screen then audio,
  the screen step skipped when headless or no screen is connected. Owed by
  George: the GitHub labels.
- Cable network (ADR-0123 step 2) - needs a cable.
- **Setup installs plugins and settles** - ADR-0128, Accepted and **built**
  2026-10-07 (f9f9a0c on phase-13d); checked in a browser against a test
  server, not yet on a freshly set-up device.
- **A general, thorough code check before release** (George): everything
  checked once more; **volume, the audio adapters and arbitration must work
  perfectly from the beginning** - dropped frames or a CSS flaw are not
  critical, anything in the audio path is. **Found by the 2026-10-07
  documents review, for this check:** an update whose core does not answer
  after the restart is reported failed but not rolled back; nothing is
  checked after an update's reboot; a takeover is not refused during an
  install (the panel is only locked) - ADR-0105/0110 promise all three.
  **George, 2026-10-07: build them** - **built** (f17cfab on phase-13d); not
  yet seen on a device: it needs a release published with it, then a second.
- ~~Reconcile the documents that contradict each other.~~ **Done 2026-10-07:** ARCHITECTURE.md, README, FAQ, manual, HARDWARE.md, plugin docs, the technical guide, nine ADRs amended (with *Not built* where the code does less), stale code comments, the dev proxy.
- Remove passwordless sudo from the image - last.

**2026-10-07 (state now):** the user manual, FAQ and technical guide are
**approved and released into the repo** (George: *"you can go ahead and
publish"*): on `phase-13b`/`phase-13d`, pushed, linked from README's new
Documentation section; they reach `main` with the next release PR. The
library's size is out of every current file (13d5eed; George: history
stays as it is). On gexis: core/ui/player `0.9.2+git32.b8a250b`, system and
lyrion-server `+git174.13d5eed` - Wi-Fi details with George's lock and
chevron fixes, and sheets above the phone's mini player (a laptop's screen
hid Close; checked at 4 desktop and 2 phone sizes, no button covered).
**The first public release** (George, 2026-10-07: today's changes are part
of it) needs, besides 13d's IQaudio test (George, on the v0.9.2 image), 13f's
tries and removing passwordless sudo: (1) **done 2026-10-07** - the notes of
every release being skipped (ADR-0110 amended; `r<tag>/history`, signed;
`whats_new_all`; on gexis as `+git56.937356a`). **Not yet seen end to end:**
the first release published with a history is the first that can show it,
and only to a device already running this updater - check it on the release
after 0.9.3; (2) ADR-0123 step 2, Cable (needs a cable in gexis); (3)
ADR-0124, software volume; (4) **ADR-0125, a problem report - built
2026-10-07** (`problem_report.py`, `POST /report`, the System row, the
GitHub issue form; tuned against gexis's real journal; packages
`0.9.2+git60.270b9bb` built, **not yet installed or tried end to end**:
gexis went offline when George's IQaudio card went in; e-mail route
george.carstoiu@gexis.net added 2026-10-07) and (5)
**ADR-0126, hardware reports from users** - both accepted 2026-10-07, rows
in ADR-0022; **owed by George: the project e-mail address** for problem
reports from people without GitHub.

**0.9.3 released 2026-10-07 on Testing (serial 26)**, from the tag `v0.9.3`
(c54684c), built in a worktree at the tag (`~/projects/gexis-player-r093`,
removable); image `image/deploy/2026-10-07-gexis-player-v0.9.3.img`, 111
checks passed. **PR #51 (`release-0.9.3` -> `main`) waits for George.**
**0.9.4 so far, on `phase-13d`:** Spotify's starting volume applied even when
Spotify is slow (c2a8f53); the Pi-DAC PRO recognised and Tested (Finding 114);
Bluetooth discoverable Always by default; Bluetooth takes the device when the
phone plays again (George: "bluetooth fix works"); **software volume, step 1**
(ADR-0124, Finding 115; tried silently on guestpi; not yet: HDMI through the
player, a full reboot, Spotify/Bluetooth driving it). guestpi runs
`0.9.3+git13`, software volume off, its volume and Lyrion's at 0. A fresh
card defaults to the Stable channel, which does not exist until a promotion.

**guestpi (2026-10-07):** George's second Pi with the IQaudio DAC+ and the
13.3", flashed from v0.9.2 (my key on it), now on the preview
`0.9.2+git60` + system `+git174`. **IQaudio and the 13.3" detected fine**
(George). Problem report tried end to end there (download from a phone-sized
browser; go-librespot's titles, phone name and account then taken out too).
Finding 113: opening screens drops more frames on the 13.3" (Home 9 %).
**Skin packs capped while in use** (ADR-0111 amended; George agreed "in
use" = playing or Spotify/Bluetooth active in the last 10 min): on guestpi,
12.5 MB/s idle, then 3.1-3.2 MB/s from the moment music played, resuming
the file (`+git73`). Not tried on the device: the Spotify/Bluetooth trigger
(needs a phone; unit-tested) and the return to full speed after 10 min. **Built, not yet seen:** the
screen applied during setup (ADR-0109 amended) - needs a fresh setup.

**0.9.2 released 2026-10-06 on Testing (serial 25), from `phase-13d`**
(tag v0.9.2 at 3225ec1): 13f's Lyrion menus behind Extended navigation,
Minimise (ADR-0122), the phone sheet in one row, the enrichment tile, the
on-the-go enrichment fixes, the update screen's end and progress. Image
`image/deploy/2026-10-06-gexis-player-v0.9.2.img` in the main checkout;
111 checks passed; check-upstream ok (Plexamp 4.13.2, Lyrion 9.1.1).
**PR #50 into `main` waits for George.** Phase 13d stays open (board
tests); 13f stays open (George's tries, the hidden-library hour).

**13f: Claude Design's look is built, Standard and Bar** (ADR-0118
accepted, A-J plus the handover notes and George's answers, 2026-10-06;
handover in `design/source/13f/`). Steps on `phase-13b`: 5ede1d5 (glyphs,
counts, letter index), 9e39b2f (standard screens), then fixes from
checking them against George's Lyrion - letter headers by Lyrion's
textkey, a rail jump that stays put, the search field's look, counts that
match what is shown (a last page counts the rows shown; J's entry is
Lyrion-counted), the 711 panel's album page and Album Artists card -
and **step 3, the bars** (4309aa4): LyrionLevel and LyrionSearch take
`bar`/`wide`; the letter-pair strip is one component, `bar/JumpStrip`,
shared with the bar Artists row (George: "consistent"); Play all and the
app logo in the head column; bar home gains My Music, Favourites, Apps
(196 x 300 sideways). **Album Artists** replaces Artists on both homes
(George, 2026-10-06). Standard checked at 711/800/853 and bars at 1280
and 1850 x 400, through the relay harness against George's Lyrion.
**Owed:** (1) done 2026-10-06 - `0.9.1+git42.ba6900a` installed on
gexis (George's go-ahead); Qobuz's context-menu albums now give `play`
tracks with add/next/play, and the album page checked on bar and
standard; (2) Play / Play next / Add never pressed on
George's system - his to try; (3) George's look at the bars, and note 7
(whether the strip reads as buttons) on a real bar.
Also on the 13d preview since 0.9.1: the update screen ends on the steps
until Done, install progress by package size, notes no longer cut
(ADR-0110 amended) - effective from the update after the one that
delivers them, so 0.9.2's notes must stay under 1,200 characters.

## Start here

**Work continues on `phase-13b` in the main checkout, and Phase 13d in its
own worktree, `~/projects/gexis-player-13d` (branch `phase-13d`). Releases
0.5.0 to 0.8.9 went to the testing channel (0.8.9 is serial 22,
2026-10-04).** `main` is merged through 0.8.8 (PR #46); **the 0.8.9 PR waits
for George to merge it** - he merges, Claude opens. Next: 13b's last screen
swaps (George), then testing 13d (its worktree), then **13f, Lyrion's own
menus** (added 2026-10-04, Finding 110; an ADR first). 0.8.8 was released
without a preview, at George's word: he tests the bars on releases, not
previews, and test releases keep their logs across restarts (Debug logs
default on for Testing). **George is testing the bars on 0.8.8**: the new
screen switched to before the panel starts (`gexis-screen-check.service`,
ADR-0109 amended again 2026-10-04) is not yet seen on hardware. **From 0.8.8, one PR per
release** (George, 2026-10-04): never push a release onto an open PR.
**Phases 13a, 13b, 13c and 13e are closed** (DEVELOPMENT.md; 13b on 2026-10-04).

| What | State |
|---|---|
| Lyrion server (ADR-0115, 19 decisions; Finding 109) | Shipped through 0.8.6. Measured on George's tens of thousands of files: scans 2 h 7 min (High) / 1 h 59 min (Normal), memory 1,876 / 1,191 MB, no audio gaps during a scan. Memory limit = the player's less 1 GB; Normal under 4 GB |
| Fetched software (ADR-0100 amended) | Pinned versions; `packaging/check-upstream.sh` before each release; a new pin is fetched by the update that brings it |
| Change logs (ADR-0116) | `release_notes.json` is the one source: the player's page, `CHANGELOG.md` on `main`, the signed notes |
| Screens (ADR-0109) | The 13.3" tested at 1920 x 1080 and recognised; a case listed once as its panel. **A new screen at start: a recognised one is switched to with Keep (amended 2026-10-04), any other asked about** - both swaps passed on George's panels, 2026-10-04. Crowd-sourced fingerprints postponed (recorded in the ADR). The 13.3"'s brief blackouts were its HDMI cable (LESSONS 56) |
| Skin picker (ADR-0050 amended) | 960 px previews made ahead for every installed pack |
| Released in 0.8.7 | The new-screen notice and its straight switch (29a3386, 88ee721, d91a4bc); a USB disk kept 7 days after unplugging (ADR-0115 decision 17, ddf088f); setup's copy fixes from the review (963857d-034fb33); genre pills kept to two rows on the artist page (7cd3e1b); skin packs fetched from the channel's release when the player's own is unpublished, a stale pack failure no longer shown, failures in words (efd329d); Finding 109's playback test; 13a/13c/13e closed |

**`gexis` right now (2026-10-06, evening):** the 13d preview with
`phase-13b` merged - core, player and ui `0.9.1+git60.4f0662e`, Extended
navigation on, kiosk.env back to its original (debug port off, checksum
2fecdd6d...). Check playback before any restart.

**After 0.9.2 (2026-10-06, night), on `phase-13b`:**
- Updater: apt-listchanges off (the install bar's 16 s at 0), DpkgShare's
  rate re-measured (3.5 MB/s), the bar held full before the tick
  (ADR-0110 amended); **Check for updates now runs a check-only unit**
  (`gexis-update-checknow.service`) - it had started the nightly unit,
  which installs on Automatic. Phone: Settings' lists end clear of the
  sheet (22 px, measured on every page). On gexis as preview
  `0.9.2+git5` except the check-only unit (committed after).
- **Panel speed: Finding 112, fixed.** The slower opens were the hidden
  visualiser drawing (57 % of a core while playing). George chose option 1:
  ADR-0019 amended - hidden, it does not draw (`/run/gexis/visualiser-shown`).
  Now 6 % hidden, shown in 0.3 s with a finished frame; every open at or
  below 29 September (1-3 % dropped). On gexis as preview core/player
  `0.9.2+git13.c8d3e83`, gexis-system `0.8.9+git160.0be27be`. `panel-frames.py`
  now ignores the hidden library and measures all 16 interactions.
- **ADR-0123 / ADR-0124 accepted 2026-10-07** (rows in ADR-0022), built one
  step at a time: **step 1, Wi-Fi details - built, on gexis**, then George's
  two findings fixed (one chevron; the lock alone at the line's end, open
  where the password is known, both the same 13 x 15): ui/player
  `0.9.2+git28`, core `0.9.2+git25` (restarted) on gexis; checked on the
  panel and on phones 412 and 360 px wide. docs-drafts and the manual page updated.
  **Next: step 2, Cable** (manual address, 60 s keep) - gexis has `eth0` but no
  cable plugged; **step 3, software volume** (`meter -> softvol -> card`;
  verify passthrough at 100 % and the HDMI placement).
- **Docs (drafts) - HELD until George gives the go-ahead** (2026-10-06:
  "Do not release them until I give the go ahead"): `docs/manual/`,
  `docs/FAQ.md`, `docs/tech/` live ONLY on the local branch `docs-drafts`
  (commit 74fc7f9), taken off `phase-13b` so no release carries them.
  Manual and FAQ published privately for his comments (watched);
  `docs/HARDWARE.md` updated and published as a commentable doc.
  The tech-docs pass listed where ADRs and `docs/ARCHITECTURE.md` disagree
  with the code (ADR-0105 §4, 0106 item 2, 0107's table, 0108's main text,
  0110, 0113, 0040 §1, 0031/0104 on setup; stale docstrings in volume.py,
  remote_volume.py, adapters/base.py, NowPlaying.svelte; vite dev proxy
  missing routes) - **to be reconciled, not yet done.**
- Plexamp 0.4.0 was already released and pinned (shipped in 0.9.2).

**Second round of George's findings (2026-10-06), built and on gexis:**
- One-tap search also for Qobuz's and Spotty's "Search" folders (opened
  straight to the field, their kept searches skipped - decision E).
- Phone sheet (ADR-0101 amended): one row of icons, open or closed; Now
  playing a toggle (`panel.now` reported; `minimise` ask added).
- Choppiness, measured with a fake phone on the real relay
  (scratchpad tools): (a) the core's event loop stalls the touchpad relay
  while it parses big Lyrion answers - ~135 ms in every ~170 for 2 s while
  All Artists' letter index (2.7 MB) was built; letter indexes now kept by
  list for 30 min; (b) bunches are spread on the panel: moves 60 % per
  frame, scrolls half per frame in whole pixels (ADR-0121 §3 amended); the
  browser's own smooth scroll was tried and measured worse (slow start,
  then 150-190 px jumps), reverted. **Still open:** a 104 ms main-thread
  hitch when the Album Artists grid draws its next rows (page work, not
  input); gexis's Wi-Fi power saving is on (not yet measured as a cause -
  a decision for George once measured); **item 4 ("redrawn more often")
  not reproduced** - the idle home paints nothing in 8 s; asked George
  what he sees and when.
- Enrichment: Lyrion Client's three rows are one tile, `sweep_all`
  (ADR-0022 inventory, ADR-0059 amended), last run kept in enrichment.db.
- On-the-go enrichment (traced by a subagent, claims checked): late covers
  now reach the screen (daemon looks ~90 s, panel 60 s), one fetch per
  track/provider and one search per artist at a time, providers search
  with the raw artist; 86 stored 'nobody' identities purged on gexis
  (logged), nobodies now expire after a week. Then (same evening, George: "Do this too"): queries as a catalogue
  holds the names (lead artist, trimmed album, bare title; live-checked:
  two traced Bluetooth tracks now get covers), covers asked only when the
  renderer sent none and first, album/artist answers cached without the
  duration, confidence stored with cached answers. **Kept as designed:**
  the per-provider 15-min backoff (a per-track one was weighed and refused:
  a down provider would be asked for every track).

**George's findings of 2026-10-06, all built and on gexis:** Qobuz's
unstreamable "* " albums open as album pages (tracks Not available, a
note in place of Play album); a library album gets lengths and a Release
block from the library; rail/strip drawn while the letter index is pending
(Albums, Genres and a genre's artists no longer jump); pointer: a tap
clears the ring, the queue button rings, sideways scroll shape, moves
applied once a frame (**choppiness not confirmed fixed** - his hands);
touchpad socket reopens when the phone's page returns; the phone's
Home/Now playing/Lyrics row moved between pad and volume; a whole
labelled field counts as a text field, search openers announce text entry
and the field takes focus as it opens (**the one-tap keyboard is untried
on a phone**). **ADR-0122 accepted and built**: Minimise (chevron, top
left over the art) shows the library as left; Home stays. **Owed:** the
hidden library's behaviour on the Pi over an hour (ADR-0122,
Consequences); George's look at the chevron.

**Next, in order:**
0. **Fixes after 0.9.0, on gexis, unreleased** (George's findings,
   2026-10-05): an update stops whoever is playing (4f1684d); the starting
   volume holds 3 s after Spotify takes over (e10b93e); Starting volume
   beside Spotify's switch (1ef73a8); the panel's post-update notes scroll
   and wait for Continue (1f5cd5f). The phone's notes scrolled in every
   test - George sends a screenshot next time.
0. **ADR-0121, the phone as touchpad and keyboard: built and on gexis**
   (1c46f74, a56430d, 6181168; after George's first try, a8130c9 speed
   150-400 %, 88f389d the choppy start, 78356e2 a bigger pad and a touch
   outside closes the sheet). Three of its four measurements done and in
   the ADR (31 ms round trip; taps drive the panel after two fixes; the
   kiosk 16-23 % of one core while moving). **Owed: the keyboard on George's
   Android** - he found no text field; Settings' text rows (e.g. Pexels API
   key, empty) have one. **No system cursor on the panel** since fd106a5 + 5b4042c
   (a blank labwc cursor theme in gexis-system; on gexis, checked by grim
   -c). **Gestures and pointer styles built and on gexis**
   (George took every recommendation, 2026-10-05; ADR-0121 §2-3 amended,
   Pointer style in ADR-0022): two fingers scroll (7ea1f87), pinch zooms
   1-3x and zooms out when the phone leaves; Dot and Arrow from Claude
   Design's *Cursors* handoff (`Gexis_DAC_Player_3.zip`), Dot first.
   Checked through a local relay, not on George's phone; the zoom's cost
   on the Pi is not measured. **George's second try** (2026-10-05): TheAudioDB key,
   Pexels API key and Pointer style had never accepted writes - not in
   `__main__`'s wired table; fixed, and a test now catches it (42c7236).
   The drawer holds while the pointer is on it, rings only on icon buttons
   and follow the screen (d84fb94), scroll lines on the pad (80ff8bc).
   **Home / Now playing / Lyrics in the phone's sheet** (ADR-0101
   amended; N1 not behind the touchpad, N2 greyed while nothing plays;
   55d6c1e): checked on gexis's panel (standard layout) - Lyrics, Lyrics
   off, Home, Now playing, each screenshotted, toggle state reported back.
   **The bar layout's lyrics switch is not tried on hardware.**
0. **Idle backgrounds checked** (George: "always the same" animals,
   2026-10-05; ADR-0047 §2e, W1-W3 as recommended): the pool was one page
   of 50 at a change a minute (52 pictures drawn 230 times in an
   afternoon). Now 200 a page, the page turning daily through three, no
   repeat until the page is spent (online and on-device), kept on disk in
   `/var/lib/gexis-core/wallpapers/state.json` - checked on gexis: 200
   animals, a restart did not ask Pixabay again (8da8fc7). Artist pictures
   pick among an artist's fanart backgrounds (3172c48). A face-placed
   picture failed its request - numpy floats - fixed (b8eb10c). **Not
   done**: a library over 1000 artists uses its first 1000 only; bars
   find 0-12 wide pictures per 200 (Animals none). Drags (queue order, list scrolling) are
   out by decision D. Not measured during playback.
0. **ADR-0120, bar backgrounds** (accepted 2026-10-05): step 1 (placement)
   and step 2 (TheAudioDB for
   backgrounds and the Enrichment updates, its key row) built and live on
   gexis; the shared key's album list holds one album per artist, so covers
   are asked per album. Step 3 (Pexels, the rename to *Pixabay API key*,
   the bar's source order measured) built and live too, **untried against
   Pexels itself**: it issues no new keys for now (George), so the row is
   empty.
   a Pexels key for step 3.
1. **Phase 13d** (ADR-0117, accepted 2026-10-04): built in the worktree,
   six commits, not on hardware. George tests later: the DAC2 HD unchanged
   (preview from `phase-13d`), the IQaudio DAC+ chosen under *Sound card
   board*, and the take-back with a board that is not fitted. **Tests in a
   worktree:** the scratchpad venv imports the main checkout's
   `gexis_core`; run them with `PYTHONPATH=src`.
2. **The copy review** (George, 2026-10-03): one page per area, built from the
   code, with screenshots, for him to comment on. **Setup** ("Setup Copy")
   and **Settings** ("Settings Copy", 2026-10-05) are done, every comment
   fixed on `phase-13b` (6061e10-15e7d56): shorter Audio texts, Fixed output
   hides the three volume rows, the artwork updates moved back to Enrichment
   under *Lyrion Client* (reversing 2026-09-25 at his request), counts in
   what a list holds, errors in words, "player" where the text means the
   player and "device" only for the hardware (his call). **The intermediate
   screens are the third page, not started.** Comments do not reach the
   session by themselves: watch the artifact and read its threads.
3. **ADR-0119, Plexamp claimed from Settings** - accepted and built,
   **live on gexis as a preview** (2026-10-05): the contract's new `row`
   event (47190f8), the row's *Claimed* / *Claim again* and links in notes
   (48d0718), `plexamp-run` (ab56c0c), and **gexis-plexamp 0.4.0, committed
   in its own repository (784242c), not pushed or released** - on gexis its
   files were laid over the 0.3.0 package by hand. A release needs a
   gexis-plexamp 0.4.0 release and its pin moved. *Claim again* on George's
   real player worked (2026-10-05, his token): a new Plex player, Plexamp's own
   settings started again; it plays through the DAC and the meters (George). The test player `gexis-claimtest` is his to remove from
   his Plex account.
4. **Phase 13d, DACs**: ADR-0117 accepted, built in its worktree, being
   tested on `gexis` (merged up with `phase-13b` for the preview).
5. **docs/HARDWARE.md** is a draft; what it lacks is listed at its end.

**Working rules learned this session** (also in memory): a change is seen on
George's player before a release is cut, installed as the **whole set of one
commit, `gexis-player` with it, reading every removal apt reports**
(LESSONS 55), and the core restarted and checked by behaviour only the new
code has (LESSONS 54). A setting read for a worker thread is read on the
core's own thread first (SQLite; it bit twice).

**How a release is made** (each step proven 2026-10-02): run
`packaging/check-upstream.sh` - a pin behind its maker is tried on George's
player first, then moved (ADR-0100, amended 2026-10-03); George sees every
change live on his player before any release; George approves the notes (impersonal, New / Fixed / Good to know, no restart promises -
publish.sh refuses them); add them, with the day, to
`core/src/gexis_core/release_notes.json`, regenerate `CHANGELOG.md` (`cd core
&& python -m gexis_core.changelog ../CHANGELOG.md`; a test checks it) and
commit (ADR-0116: publish.sh takes them from the tagged commit's file, and
the player shows them under Change logs); tag `vX.Y.Z` locally; `make image` (never commit while it
packages - a `.dirty` build); `image/verify-image.sh` on the image;
`packaging/release/build.sh <img>`; `packaging/release/publish.sh rX.Y.Z
--channel testing`; push the tag; then push the branch and open **one**
pull request into `main` for the release - **George merges it** (2026-10-03; ADR-0116 decision 7: Change logs
points at `main`'s `CHANGELOG.md`, so it is current once he has). `packaging/release/out` is a symlink into the
`gexis-player-13a` worktree, excluded in `.git/info/exclude`. Never edit a
script while it runs (LESSONS 51).

**Provisioning a card:** do it, don't hand it to George - `udisksctl mount`
needs no password where `sudo mount` does. A card meant to test setup gets
the SSH key only, since a saved Wi-Fi skips setup.

### Branches and PRs

| Branch | State | What is on it |
|---|---|---|
| `main` | Merged through 0.8.9 (PR #47) | Every release to date |
| `phase-13b` | 13b, closed; records since 0.8.9 not yet in a PR | Goes to `main` with the next release's PR |
| `phase-13d` | Worktree `~/projects/gexis-player-13d`; ADR-0117 and its build, with `phase-13b` merged in | Merged into the release branch once George's tests pass |
| tags | `v0.1.0`-`v0.8.9` all pushed (2026-10-04) | - |
| `design-13b` | Claude Design's 2026-09-30 handoff | Reference only |

### Devices

- **A card flashed 2026-10-02 with `2026-10-02-gexis-player-v0.5.0.img`**
  (97 `verify-image.sh` checks), SSH key only, set up by George from the
  phone and his backup restored: *"everything seems in place"*. His finding
  there - Keep asked at boot while he was at the phone - is what the 13b
  amendment above answers.
- **sofa-pi** (<sofa-pi address>) took every update 852 -> 0.3.3 by George's
  own hand; whether it is on 0.4.0 or 0.5.0 now was not checked this session.
- The core's tests run on R2D2 from a venv (`python3 -m venv <dir>`,
  `pip install -e 'core[test]'`); add pygame to run the render tests too.

### Decided, not started

- **Hardware requirements, minimum and recommended** - **started as
  `docs/HARDWARE.md`** (George, 2026-10-03), the Lyrion server its own
  optional section; what is not yet in it is listed at its end
  (ADR-0111 decision 12):
  card space for the skins, and the Pi's load at 1920 x 1080. **And the
  Lyrion server** (George, 2026-10-03: *"record the results for hardware
  recommendations"*; Finding 109): memory by library size - about 27 KB a
  file while scanning, 1,876 MB for tens of thousands of files, the player itself needing
  about 1 GB beside it, so no server on a 1 GB Pi (ADR-0115 decision 18);
  card space - 151 MB of library and 670 MB of artwork cache for those files;
  time - 2 h 7 min for a first scan over the network, 26 min to check.
- **go-librespot 0.9.0 -> 0.10.2** (George, 2026-09-30: *"After 13c"*) -
  the first real update of a component through a release.
- **New users start from an image** (ADR-0105 amended): promoting to stable
  attaches the signed image; a Raspberry Pi Imager listing with the first
  public release, which waits on 13a, 13b and 13c.
- **Before the first public release** (George's to-do list, 2026-10-03):
  - **Remove the `pi` user's passwordless `sudo`** (George: *"The removal of
    sudo should go to first release to-dos"*; ADR-0107 decision 3 left it to
    then). Development images keep it - Claude's SSH work on `gexis` uses it -
    so the release image is where it goes.
- **Settings as an installed app: not now** (ADR-0102).

### Open, none blocking

- **PeppyMeter's redraw area for a meter away from the corner** is offset by
  `meter.y`; letterboxing adds 40 px to it. Whether the driver's partial
  updates show it as smearing is unchecked (skin-packs report, 2026-10-01).
- **An image without skins starts `gexis-peppy`, which exits 1** ("no
  skins") until a pack arrives and the core restarts it. Harmless; one
  failed unit in the journal.
- **Choosing a screen restarts the player even when nothing visible
  changes** - out of the 2026-10-02 amendment's scope.
- **LMS's power-on reaches the core 1.45-1.5 s after the press** (George,
  2026-09-28: recorded, no action).
- **Bluetooth "Not provided", once**, 2026-09-26; not reproduced.
- **The Restore row reads "4 paired"** - Bluetooth's word for backups too.
- **A phone that opens `/` posts `/panel/painted`**, read from the code.
- Older open items are in the archive's 2026-09-27 and 2026-10-02 blocks.

## 2026-10-08 — the 0.9.4 block, moved here when 0.9.5 was cut

**0.9.4 released 2026-10-08 on Testing** (tag `v0.9.4`, release `r0.9.4`,
image `image/deploy/2026-10-08-gexis-player-v0.9.4.img`, 111 checks passed;
Plexamp 4.13.2 and Lyrion 9.1.1 the latest; Testing channel serial 27, its
signature checked with a device's keyring). **PR #52** waits for George.
In it: one Volume row - Hardware / Software / Fixed (ADR-0124, ADR-0127);
the visualiser on HDMI with Software volume (ADR-0055 §6 amended, Finding
116); Hardware feedback with the Reported state (ADR-0126); setup's Plugins
step and the settling screen (ADR-0128); updates that go back when the player
does not answer, check after a reboot and refuse takeovers (ADR-0105/0110 -
**only from updates made from 0.9.4 on**); Pexels removed; George's small
fixes. Docs reconciled with the code (ARCHITECTURE.md, README, the guides,
nine ADRs).

**Since 0.9.4, on `phase-13d` (for the next release's notes):**
- go-librespot 0.10.3 and Beszel 0.21.0 (agent and hub) - `check-upstream.sh`
  now checks both;
- the Beszel Hub public key row refuses a value that is not a key
  (`pattern`/`invalid` on text rows);
- a service whose unit failed says *could not start* on its switch;
- the Beszel heading in System says Connected / Connecting / Not connected
  (ADR-0129, amended the same day from the switch to the heading);
- Settings no longer slides sideways on a phone.
- the spectrum covers 50 Hz to 16 kHz at every rate, with five bass bars and
  a lift above 1 kHz (ADR-0130, Finding 117; gexis-peppyalsa -2, a second
  patch). On guestpi since 2026-10-08; George to look at it on the panel.

- restoring a backup in setup (ADR-0131): after Network, New player or
  Restore a backup; the file uploaded from the phone, checked, reviewed, then
  joined, applied, put back and restarted. Walked through in a browser
  against the real setup flow; **not yet on a freshly flashed card**, which is
  the only place it shows - George's test. On guestpi (core
  0.9.4+git29.7596821) its routes answer 409, as on any configured player.
  *Open* in the ADR: backups from a newer release are accepted, with a note.

**guestpi** (<guestpi address>, Pi-DAC PRO, 13.3"): runs all of that as a
preview (core 0.9.4+git11.38e9c93); its Beszel heading reads Connected. The
Hub public key was re-entered by 08:01 on 2026-10-08, after a test overwrote
it
(LESSONS 61). Not yet tried on it by George: Spotify on go-librespot 0.10.3,
the orange and red states. **gexis** is offline since its card swap.

## Moved 2026-10-10: Start here, 0.9.5 to 0.9.7

**0.9.5 cut 2026-10-08 for Testing** (tag `v0.9.5`, release `r0.9.5`, image
`image/deploy/2026-10-08-gexis-player-v0.9.5.img`; notes approved by George).
**PR #53** waits for George (Testing serial 28, signature checked; 111 image checks after the verify-image fix). 0.9.4 is PR #52 (merged). In 0.9.5:
- restoring a backup in setup (ADR-0131, amended twice the same day): after
  Network, New player or Restore a backup; the review is the new player's,
  with Change on every answer; a backup given another name leaves the first
  player's identities behind (*A second player*, on by default);
- the spectrum: 50 Hz to 16 kHz at every rate with a lift above 1 kHz
  (ADR-0130), and each skin draws the bars its panel holds (ADR-0056
  amended; Finding 117);
- the Beszel heading's Connected / Connecting / Not connected (ADR-0129), the
  Hub public key check, the failed-plugin note, go-librespot 0.10.3, Beszel
  0.21.0, Settings not sliding sideways on a phone.

**0.9.5 on a freshly flashed card (gexis's Pi, now ShelvesPi: DAC2 HD,
11.9" bar), 2026-10-08.** The restore in setup was tried, and failed in ways
now fixed on `phase-13d`, none of it released yet:
- the name, time zone, output and screen were never applied: written after
  the settings file was replaced, so the core's open store refused them
  (fixed: applied before the files go back; a real-store test);
- guestpi's DAC came back on a player with another one: **Output and Screen
  are now asked on every restore** (ADR-0131 amended again);
- a second player kept the first one's Beszel hub, key and token and
  Plexamp's claim token (settings, not files): now removed
  (`backups.IDENTITY_SETTINGS`);
- Plexamp was offered as a source although its download had failed:
  gexis-plexamp's first availability answer is now always sent (committed in
  that repository; **needs a 0.4.3 release and the pin moved**); the plugin
  contract now says a renderer is available from the moment it connects;
- Settings: a press on Download or Forget no longer presses the whole row;
  a confirmation on a bar is its own height, centred.

**The restarts George saw were power, not gexis**: 11 boots in the card's
journal, none with a shutdown, every journal file left unclosed, one
*Undervoltage detected*. The bar takes its power (and touch) from the Pi's
USB, the Pi a USB supply of unknown rating: recommended the official 5.1 V /
3 A supply, then the bar powered separately if it recurs; confirm with
`vcgencmd get_throttled` (read only) once the player is back.
The power cuts left **dpkg half-done** (the skins pack install, updates/0000);
finish it with George's say once the power is steady, dry run first. The
lighter square around the boot logo is unexplained by the code (every stage
paints #101a21 edge to edge); likely the first boot's mode before the bar's
`video=` was set. The address the router first gave the player was taken by
another device (NetworkManager's ACD refused it): the panel should say when
it has no IPv4 - not built.

**Local commits cleaned 2026-10-08** (George: "also clean the commits"): the
46 commits on `phase-13b`/`phase-13d` not on GitHub were rewritten so none
adds the home Wi-Fi's name or home-network test addresses, and the two
messages that pointed at the removal are neutral. Backups:
`backup/phase-13b-before-clean`, `backup/phase-13d-before-clean` - local
only, never pushed; delete once the next release is out. **PR #54** (the same
scrub on main) waits for George's merge. Addresses already public before
today (the dev machine, the LMS server, tests) stay: George, 2026-10-08,
*"Leave the old one be - no scrub"*.

**At the first Stable release** (George, 2026-10-09): revisit how the image
reaches people - most likely all three of ADR-0021's routes: the image file
with Raspberry Pi Imager's *Use custom* (`docs/INSTALL.md`, written), our own
Imager repository, and an application to Imager's community categories
(Raspberry Pi reviews it). The image file is published only on promotion to
Stable, so the installation guide's download works from then.

**0.9.7 cut 2026-10-09 for Testing** (tag `v0.9.7`, release `r0.9.7`,
serial 30, image `image/deploy/2026-10-09-gexis-player-v0.9.7.img`, 111
checks; notes approved). **PR #56** waits for George; PR #55 (0.9.6) is
merged. In it: the power-cut repair in the updater (dpkg finished, an
unreinstallable pack removed and fetched fresh, empty package lists dropped -
proven on ShelvesPi's damaged card, LESSONS 63), the visualiser without a
pack exiting cleanly, the bar's Minimise below the pull band pointing right,
gexis-plexamp 0.4.4. ShelvesPi still runs its 0.9.5 card, now repaired by
hand-run updater and with its pack; it is to be reflashed with 0.9.7.

**0.9.6 cut 2026-10-09 for Testing** (tag `v0.9.6`, release `r0.9.6`,
serial 29, image `image/deploy/2026-10-09-gexis-player-v0.9.6.img`, 111
checks; notes approved by George; channel verified from GitHub's API).
**PR #55** waits for George. PR #54 (the privacy clean-up) is merged and was
merged into the release. The worktree `~/projects/gexis-player-r096` sits at
the tag.

**2026-10-09.** A test image with every fix since 0.9.5 is built and
verified (111 checks): `image/deploy/2026-10-08-gexis-player-v0.9.5-66-g466956c.img`,
for George's clean-flash setup test - not a release; it fetches skins and
plugins from the published 0.9.5 Testing release. **gexis-plexamp 0.4.3**
released (Plexamp missing or not answering is unavailable from the first
poll) and pinned. **README rewritten and approved by George** (preview with
comments, 2026-10-09): one opening, Lyrion and plugins as their own sections,
first person singular and no self-promotion (memory), screenshots plus
`docs/SCREENSHOTS.md`, and animated visualiser captures in
`docs/assets/visualiser/` rendered off-screen by the real driver from a
public-domain Beethoven recording (pygame-ce, not the device's pygame). It
reaches GitHub's front page with the next release PR.

**guestpi** (Pi-DAC PRO, 13.3"): runs 0.9.5's code as a
preview. **Plexamp claimed again** later on 2026-10-08, after three claims
Plex refused (its sign-ins answered 200 and 401 within a second); the
wrapper's three faults it showed are fixed (ADR-0119 amended, gexis-plexamp
0.4.2, on guestpi). The store set aside then is still at
`~/.local/share/Plexamp.aside-20261008-121613` - delete it when convenient.
**gexis** is offline since its card swap.

**Since 0.9.5, on `phase-13d` (for the next release's notes):**
- Download a backup from *Settings → System → Restore* (ADR-0083 amended);
- Plexamp's claim: a failed claim leaves nothing behind, is told by Plexamp's
  exit, and the row says it (ADR-0119 amended; gexis-plexamp 0.4.2);
- the **Cable** row (ADR-0123): state, Automatic / Manual address, the 60 s
  Keep; and the same for the connected Wi-Fi network (decision 2). Both tried
  on guestpi end to end; guestpi back on DHCP on both.
  and **the cable wins**: Wi-Fi off while the cable carries the player, back
  without it (ADR-0123 amended; tried on guestpi with the port taken down);
- `verify-image.sh` with Beszel 0.21.0's binary checksums.
All of it is on guestpi (core 0.9.5+git31).

## From HANDOFF.md, 2026-10-11 - 0.9.8 and 0.9.9 as they stood when cut; both merged (PRs #57, #58)

**0.9.9 cut 2026-10-10 for Testing** (tag `v0.9.9`, release `r0.9.9`,
serial 33, image `image/deploy/2026-10-10-gexis-player-v0.9.9.img`, 113
checks; notes approved by George). **PR #58 open - George merges it.** No
preview on a device first: George asked for the release directly. In it:
- **The settling screen can be put away at once** (ADR-0128 amended):
  *Use the player now*, `POST /settling/hide`, `hidden` in `settling.json`;
  a failure brings it back (George confirmed).
- **Setup's Screen step: makers as chips**, one open at a time (ADR-0109
  amended).
- **The bar's 11.9" screen is recognised in setup** (its fingerprint, read on
  ShelvesPi: EDID `WSD`/`WaveShare-119`, touch `0712:000a`).
- **A restore switches on only plugins stored on** (ADR-0131's "not stored
  is on" withdrawn; sofapi had waited for a Lyrion Server never chosen).

**0.9.8 cut 2026-10-10 for Testing** (tag `v0.9.8`, release `r0.9.8`,
serial 32 after the rewrite below, image
`image/deploy/2026-10-10-gexis-player-v0.9.8.img`, 113 checks; notes approved
by George). **PR #57 merged 2026-10-10**; main merged back into both
branches. In it:
- **Reset to factory settings** (ADR-0132): hold 3 s; the wipe runs early in
  the next boot; music, playlists and Pictures stay; a reset screen on every
  surface. **TEMPORARY until the first public release**: a reset keeps its
  own boot's log and setup's on the card (`61-gexis-after-reset.conf`, code
  marked TEMPORARY in `journal.py`, `factory_reset.py`, `__main__.py`; on the
  to-do list).
- **The player's own wallpapers and Space pictures** (ADR-0133): 101
  pictures chosen by George in `wallpapers/` (package `gexis-wallpapers`,
  26 MB, credits.json), styles / time of day / seasons / holidays by
  country (Western or Orthodox Easter); Space pictures downloaded from
  NASA's library and ESA's Webb and Hubble feeds, with a built-in set.
- **The waiting screen** with the LMS client off: clock, wallpaper, source
  tiles (`WaitingHome` + the shared `Backdrop`).
- **Settings**: Device merged into System under headings; Version hidden;
  the `lms` source is shown as **Lyrion** everywhere.
- **Fixes**: setup's Wi-Fi WPA2 only; Lyrion finds our player by MAC;
  setup's restart after a restore (a skin install's shutdown block refused
  it - now the skins wait until setup is over, and a refused restart is
  asked again; LESSONS 64); a restore keeps every switch (a switch at its
  default was read as off) and the Plugins step lists only plugins
  (`built_in` was never set); Fixed output says it waits for a pause
  (ADR-0046 amended); the boot screen's seam on a bar (the ground drawn as
  an image of the still's colour - **not yet seen by George on a boot**);
  the bar's Minimise where the library's Back is; the tab titled with the
  player's name.

**Local history rewritten 2026-10-10 before pushing 0.9.8** (George: the
recommendation, "go ahead - I allow it"): ADR-0133 had linked the design
page in George's Claude account, the same kind of link CLAUDE.md keeps out of
commits. The sentence now says the options were on a private design page;
nothing else changed. Its backups and the older `-before-clean` ones were
deleted once 0.9.8 was merged. **Do not put `claude.ai/artifact` links in the
repository.**

## From HANDOFF.md, 2026-10-11 (evening) - 0.10.0 as it stood when cut (PR #59, merged), and the list then left before the first public release

**0.10.0 cut 2026-10-11 for Testing** (tag `v0.10.0`, release `r0.10.0`,
serial 34, image `image/deploy/2026-10-11-gexis-player-v0.10.0.img`, 113
checks; notes approved by George). **PR #59 open - George merges it.**
Previewed on sofapi step by step through the day. In it:
- **Display standby** (ADR-0135): the phone's *Screen* button; touch, music
  and the button wake it; *Scheduled standby* at up to six owner-set times
  with days (the new `intervals` row, our own time grid); woken during one,
  back off after 2 min unused (1-30). Output off measured on the 10.1"
  (touch still reaches the page; a "No signal" box for ~10 s, 30 s in).
  **Not yet seen:** the bars and the 13.3"; waking a bar keeping its turn
  (re-applied by the code); the schedule overnight on a real clock.
- **Display in sections**: Panel, Display standby, Touchpad, Volume, Photo
  service and location, Home screen, Idle screen, Visualiser; a background
  each for the home and idle screens (`waiting_*` keys); an *Idle screen*
  switch, off on new players, kept on by a migration (ADR-0133 amended three
  times).
- **Space pictures removed** (NASA/ESA download and the 12 built-in); Space
  and Calm are Pixabay searches; Seasons for Gexis wallpapers only; Holidays
  supersede online topics. A stored option a row no longer offers falls away
  when read.
- **Weather icon motion** (Finding 118: the idle screen's half core was its
  icons' animation; one animation costs what eleven do).
- **A network lost after boot** opens the setup network after 2 min (ADR-0134);
  simulated on sofapi, rejoined on its own at +7 min. A phone page that saw
  "joining" no longer gets stuck on setup.
- Settings: explanations beside the options (ten sheets); such sheets stay
  open until Close; only Fixed asks to confirm in Volume.

**Devices.** **sofapi** (Waveshare 10.1", Lyrion queue of George's - do not
clear it) and **ShelvesPi** (the bar) both run the `phase-13d` preview
0.10.0+git14 (ADR-0136's switcher needs two players), the bar's first update
since 0.9.8. George's reset-and-restore check on the bar is still owed, now
on this. **guestpi** offline.

**Next release, 0.10.1 - George testing first** (2026-10-11: "Let me test
some more and then we can cut another release"). In it, on `phase-13d` and
on both players as a preview (0.10.0+git29/31): the player switcher (ADR-0136;
a 34 px square at the right of the Settings title; the list kept warm, about
10 ms); setup's Keep warning only for a screen that changes what is applied
(ADR-0109 amended); the settling screen's *Installing…* step (ADR-0128
amended). Notes to be drafted and approved when he says so.

**Checked by George 2026-10-11:** a clean setup with a restore; setup
recognising the bar; the boot seam; display standby on the bar. **Still
owed:** standby on the 13.3" (guestpi offline); the tests listed below.
Phase 13g (the player in Home Assistant) is queued before themes, Phase 14a
(a sound bar on optical) after them; HDMI audio on the second port to revisit.

**Left before the first public release.** Tested by George 2026-10-10 on
sofapi: software volume kept across a reboot for LMS and Spotify; Fixed
chosen while playing waits for a pause (by design; now shown, ADR-0046
amended - not yet seen by George). Still to test: Fixed taking effect at a
pause, the volume-jump fixes (Spotify after a mode change, Bluetooth's late
level), HDMI with Software volume (visualiser; Bluetooth with the volume
raised), the small fixes, Hardware feedback on the real panel (pattern,
taps, tones, GitHub - labels exist), and a **freshly flashed card** (the
Plugins step, the settling screen, the screen applied in setup). The update
safety can only be seen on the release after 0.9.4. Claude to do: **the final thorough code check**
(George: everything once more; volume, the adapters and arbitration must
work perfectly from the start), the first public release, and removing
passwordless sudo from the image - last.

## From HANDOFF.md, 2026-10-12 - everything below the branches paragraph, as it stood when HANDOFF was trimmed to current state

HANDOFF.md was cut from about 600 lines to a short current-state page on
2026-10-12 (George: archive what costs tokens every session without being
needed). This is the text it replaced, verbatim - the 0.10.1 and 0.10.2 blocks,
the build environment of 2026-09-13, the machines table, the phase order and
the full list of things that bite. The condensed rules in HANDOFF.md point
back here. *One change to the verbatim text: two home-network addresses in the
machines table were replaced by placeholders, as the repository's rules require.*

**0.10.1 cut 2026-10-11 for Testing** (tag `v0.10.1`, release `r0.10.1`,
serial 35, image `image/deploy/2026-10-11-gexis-player-v0.10.1.img`, 113
checks; notes approved by George). **PR #60 merged** 2026-10-11; `main`
merged into both branches, `release-0.10.1` deleted, the release worktrees
removed. The GitHub forms on `main` now have text fields, which links fill.
In it: the player switcher (ADR-0136); plugins told when the output is Fixed
and Plexamp held at 100 there (ADR-0137, plugin **0.4.7** - 0.4.6 ran a second
poller and lost Plexamp after a restart in Fixed; never released); every
volume type change stops playback, and leaving Fixed restores the level
before it (ADR-0046 amended); Space as an OR of astronomy words (ADR-0133);
hardware feedback reviewed through and fixed (ADR-0126 amended twice); the
problem report in three steps with a checklist and one Send step shared with
hardware feedback (ADR-0138); Copy over http (`lib/copy.js`); the phone's
socket reconnecting on return; stepped sheets anchored at the top; package
versions held at 7 hex characters (`build.sh --abbrev=7`).

**Confirmed by George on the previews:** problem report and hardware feedback
(steps, Send both ways, pattern and tones, also on the panel), the instant
option tick, Copy, the switcher. **Still owed by George on 0.10.1:** volume
type changes (g04, g05), Plexamp's slider in Fixed (g22), the Space topic.
**For George, not blocking:** the bar's Plexamp needs a new claim token (Plex
signed it out); the bar on its own supply, then Claude reads
`vcgencmd get_throttled` again. The GitHub forms reached `main` with 0.10.1's merge.

**Devices.** sofapi (Waveshare 10.1"; its Lyrion queue is George's - do not
clear it) and ShelvesPi (the bar) run the `phase-13d` preview 0.10.0+git75,
which 0.10.1 supersedes on the Testing channel. guestpi offline.

**0.10.2 cut 2026-10-12 for Testing** (tag `v0.10.2`, release `r0.10.2`,
serial 36, image `image/deploy/2026-10-12-gexis-player-v0.10.2.img`, 116
checks; notes approved by George, shortened). **PR #61 merged** 2026-10-12;
`main` merged into both branches. Disk cleaned the same day (George): every
worktree but `-13d` removed, merged local branches deleted (all still on
GitHub), `image/deploy` holds only the 0.10.2 image, `packaging/out` emptied,
`make prune` run (the warm pi-gen stages kept). In it: the final code review's fixes (Finding
119: 77 confirmed, all addressed) and George's twelve answers to its
questions (ADR-0140 boot step; setup phone rule; update backups kept three;
reset clears flash-time settings; check during an install; cache bounded by
free space; photos re-asked after 30 days; Lyrion answers dropped on a
rescan; LMS takes the device back; request timeouts; output change stops
playback). Passwordless sudo gone from the image (ADR-0139): **test cards
need `DEV_SUDO="yes"` when provisioned**. Suite 2,255. sofapi and the bar run
the preview (0.10.1+git122). **Owed by George, inventory:** confirm the new
[H] values for ADR-0022 - SETUP_ACTIVE_S 600 s, KEEP_AUTOMATIC 3, the
cache's 2 GiB / 10 % / hourly, the 30-day photo re-ask, the 20 s / 120 s /
15 min request limits. **Not run on a device:** the headphone jack, switches
after the carry-through-dB change, the boot step in Software, a reset, a
cut-short update, setup over Ethernet.

**Then the first public release** (George, 2026-10-12): it waits for guestpi
(Phase 13d's two tests); Imager: the image file and *Use custom* at the
release, our own repository and the community application after; Stable
promotion with the image file (c16); README's "first Stable release is next".
George to test: 0.10.1's owed items, a freshly flashed card without a
restore, 13f's look. Phase 13g after the release.

**At the first Stable release** (George, 2026-10-09): revisit how the image
reaches people - most likely all three of ADR-0021's routes: the image file
with Raspberry Pi Imager's *Use custom* (`docs/INSTALL.md`, written), our own
Imager repository, and an application to Imager's community categories
(Raspberry Pi reviews it). The image file is published only on promotion to
Stable, so the installation guide's download works from then.

**Learned 2026-10-07/10:** now LESSONS 65-68, and the build notes in the
technical guide's release section (`docs/tech/updates-and-releases.md` §4).

## Build environment (2026-09-13) — read this before the next build

No Phase 4 work happened this session. What changed is the build host, and it
matters because **Claude runs every build** (George, 2026-09-13), which makes
one failure mode routine rather than incidental.

**1. Docker's `data-root` moved to `/home/docker`.** It was `/var/lib/docker`,
on `/` — 62G with 9.1G free — while `image/deploy/` is in the repo on `/home`
(396G). The low-disk warnings were always about `/`; deleting zips from
`image/deploy/` frees the partition that *wasn't* full. Moved with
`rsync -aHAX --numeric-ids` (overlay2 needs hardlinks, xattrs and numeric
ids); `/` went 9.1G → 26G free. The old tree is gone. Roll back by removing
`/etc/docker/daemon.json` if this ever needs undoing.

**2. `make prune` (new), run automatically by `make image`.** Two things
accumulated in the preserved volumes, neither a cache: `work/*/export-image/`
leaked one raw ~4.5GB image *per build* (pi-gen's `prerun.sh` deletes only
`${IMG_FILENAME}${IMG_SUFFIX}.img`, and our `IMG_SUFFIX` is the git-describe
version, different every build — the leak is ours, not pi-gen's), and
`deploy/` kept every build's output, which `build-docker.sh` re-streams to the
host each run. First run reclaimed **10,194 MB**; volumes 18.89GB → 8.20GB.

**This is what to reach for instead of `make clean`.** `clean` does
`docker rm -v pigen_work`, which destroys the volumes *including* the ~8.4GB
of stage rootfs trees that make a build warm. "Clear the disk warning" and
"lose the warm build" were the same command. `clean` still exists, for forcing
a genuinely cold build.

**3. `DEPLOY_COMPRESSION=none`** — `image/deploy/` now holds a raw
`<date>-gexis-player-<version>.img`, no `image_` prefix, no zip. Settled the
open call `image/README.md` had carried since 2026-09-05, and the deciding
reason is the division of labour: **Claude builds, George flashes** (George,
2026-09-13), and a raw `.img` goes straight into Raspberry Pi Imager. Costs
4.5GB against 1.28GB zipped; `mtools` inspection and `bmaptool` support come
along with it. **Do not re-propose compression to make the copy-out cheaper**
— that optimises the build host at the cost of the one manual step in the
loop. `make prune` and `make fetch-deploy` handle both halves of the cost.

**4. `make fetch-deploy` (new) — expect to need it.** `build-docker.sh:154`
ends every build with `docker cp …/deploy - | tar -xf -`, streaming the whole
directory through a pipe. Under host memory pressure **that** is the step that
dies, with the build itself already complete. Observed twice on 2026-09-13,
both times leaving a valid image in the volume.

Two traps here, both of which cost time this session:

- **There is no kernel OOM record.** The kill comes from the process
  supervising the build, so `journalctl | grep oom-kill` finds nothing and
  proves nothing. A correct diagnosis was retracted on exactly that
  non-evidence before the failure was reproduced live.
- **A fallback inside `make image` cannot work.** The signal reaches make
  (`make: *** [Makefile:127: image] Terminated`), so no recipe is left
  running. Recovery must be a separate invocation — hence the target.

`make fetch-deploy` copies per-file (no tar pipe; 44s for 4.5GB), skips
anything already present at the right size, and appends the manifest
annotation `image` would have. Verified: recovered image byte-identical,
manifest reporting the true 749s.

**5. The build bind-mounts the live working tree — do not edit `core/` while one
runs.** `PIGEN_DOCKER_OPTS` mounts `core`, `ui/dist`, `skins` and
`stage-gexis` **read-only into the container, not copies**, and each stage reads
them when it runs. An edit landing between two stages produces an image that is
half one commit and half another, **and the `.info` still reports the git-describe
version it started with**, so the artefact would name a commit whose contents it
does not have.

Nearly hit on 2026-09-25: `03-core` finished at container 17:22:06 and the first
edit of that session's next piece of work landed 25 seconds later on the host
clock. **The clocks are not the same** — the container runs two hours behind —
so the arithmetic proved nothing. What settled it was looking:

```
docker exec pigen_work_cont sh -c 'ls /pi-gen/work/*/stage-gexis/rootfs/opt/gexis-core/venv/lib/python3*/site-packages/gexis_core/adapters/'
```

The new module was absent, so the image held exactly the merged commit. **Check
that way, not by comparing timestamps**, and prefer starting a build from a
clean tree you then leave alone.

**Current warm-build baseline: 12m29s** (cold ~40m), 2026-09-13, with prune
and no compression. Latest artefact:
`image/deploy/2026-09-13-gexis-player-v0.2.1-98-gfec5067-dirty.img` —
**built and verified as a file, not yet flashed.** `04-ui` (labwc, the
`PAMName=login` seat, 1280x800, the Chromium flags) is still written entirely
from documentation and has never been run on hardware.

Commits: `3c13bd1` (prune), `987e84f` (raw .img), plus the `fetch-deploy`
commit, on `phase-3-core-daemon`.

## Machines

| Name | What it is | Notes |
|---|---|---|
| `R2D2` | **dev machine from 2026-09-17** | CachyOS, 12 cores, 31 GB RAM, **fish shell**. `<dev machine address>`. Replaced C3PO because builds kept being killed for low memory. Set up per `image/README.md`'s host prerequisites: Docker with `data-root` `/home/docker`, qemu-user-static-binfmt, `~/.local/bin/qemu-aarch64`, loop autoloaded via `/etc/modules-load.d/loop.conf`. Repo at `~/projects/gexis-player`, both `*.local.env` files and Claude's project memory copied from C3PO, its key authorized on `gexis`. UI builds, 444 core tests pass. |
| `C3PO` | former dev machine | CachyOS, 8 cores, 14 GB, **fish shell** — no heredocs. Hand it script files to run with `bash`, not pasted multi-line commands. Retired for builds 2026-09-17 (out of memory). |
| `rig` | Raspberry Pi 4, 4 GB | Raspberry Pi OS Lite 64-bit, Trixie. **Reference machine** — holds the environment Findings 002-004 were measured against. Not the build/test target. |
| `gexis` | Raspberry Pi 4 | Flashed from this project's own `make image` output. User `pi`. Reachable as `pi@gexis.local` by SSH key. **The image-built target** — Phase 2 onward is built and measured here. |
| SD card 2 | moOde | Reference install. Read-only recon source. Do not modify. |
| LMS server | `<LMS server address>` | For manual testing (arbitration base slot, etc). **CI gets a containerised throwaway instead — CI must not depend on this server being up.** |

**Provisioning a freshly flashed card:** `make provision DEVICE=/dev/sdX`
fills in `firstrun.sh`'s SSH key / Wi-Fi / hostname from
`image/provision.local.env` (gitignored, copy `image/provision.env.example`
to create it) and clears the card's stale SSH host key. See
`image/README.md`.

**Builds are versioned, starting 2026-09-07** (George: "can we start
giving release numbers to the builds"). `git describe --tags --always
--dirty` at build time, appended to the `.info` manifest as "Image
version: vX.Y.Z" — same place peppyalsa's commit and go-librespot's
version already live, not a new mechanism. First tag: `v0.1.0`
(annotated, on `phase-2b-arbitration`). No bump convention decided yet
(when to cut `v0.2.0` vs. just moving the tag) — tag manually before a
build worth naming, for now.

**Filenames carry the version too, starting 2026-09-11** (George asked).
The `.info`-only note above is now out of date on this point - the
plumbing concern it named (threading the version through pi-gen's own
two-pass `image/config` sourcing, which would need git access *inside*
the container that isn't there) turned out to have a simpler answer:
pi-gen already exposes `IMG_SUFFIX`, appended to every export-image
filename with no default of its own unless a stage sets one (none of
ours do), so the `Makefile`'s `image:` target now passes
`-e IMG_SUFFIX=-$(IMAGE_VERSION)` via `PIGEN_DOCKER_OPTS` - no
`image/config` change, no submodule edit. Confirmed the env var reaches
the container intact via a standalone `docker run -e` test (a plain host
environment variable does not cross that boundary on its own - `docker
run` only forwards what's explicitly passed) and confirmed the resulting
filename shape by simulating `build.sh`'s own variable-resolution lines
directly. The `image:` target's own manifest-lookup glob was widened
(`*-gexis-player.info` → `*-gexis-player*.info`) to still find the
now-longer filename - the exact class of thing that broke silently once
already (the multi-manifest annotation bug, Phase 2c's prerequisites) -
check this first if a future build's manifest looks unannotated again.

**First real `make image` run found it didn't work at all - the
filenames came out exactly as before, no version suffix.** Root cause:
`image/stage-gexis/EXPORT_IMAGE` (this project's own file, not the pinned
submodule - the mechanism that triggers pi-gen's export-image stage at
all, adapted from upstream's stage4/5 convention) unconditionally set
`IMG_SUFFIX=""` at its own top, sourced by `build.sh` right before the
export stage runs - silently clobbering whatever the Makefile had passed
in via the container's environment, every single build, before this was
noticed. The annotated `.info` manifest's own version line still worked
(a separate, host-side mechanism, unaffected) - only the filenames
themselves were wrong. Missed originally because the isolated
verification checked the env-var-passing mechanism and simulated
`build.sh`'s own variable-resolution lines directly, but never checked
whether anything sourced *after* those lines could still overwrite the
result - `EXPORT_IMAGE` files are exactly that, and this project's own
copy of the pattern wasn't audited. Fixed (`IMG_SUFFIX="${IMG_SUFFIX:-}"`,
preserves rather than clobbers), confirmed by the same isolated-simulation
method as before (sourcing the actual fixed file with `IMG_SUFFIX`
pre-set, exactly as the container would have it). **A second `make
image` run is what actually proves this** - the one that produced today's
reverted, currently-flashed image predates this fix.

## Phase order

```
0  reproducible image                     * merged - pi-gen, ADR-0021
1  measurements                           absorbed into 2 - needs 2's own renderers
2  audio layer + arbitration              * merged
3  core state daemon                      * merged
4  UI shell + idle + display-only nowplay * merged
5  visualisation service + Peppy screen   * merged
6  now playing, full                      * merged (PR #18)
7  library browse                         * merged (PR #19) - typed queries +
                                            our screens; SlimBrowse for radio
7a panel responsiveness                   * done - artwork at the size drawn,
                                            an instrument that survives its
                                            own scrutiny, and a baseline
                                            (Finding 034). Reaching the target
                                            is Phase 9 criterion 0
8  enrichment + lyrics                  * done 2026-09-18, checked by George
                                            on the panel. ADR-0040, twice
                                            amended by what the work measured
9  settings wiring + UI polish          * COMPLETE 2026-09-25 - all five
                                            criteria closed. 0 carries a
                                            revisit before 13
10 plugin contract                      * COMPLETE 2026-09-25 - criterion 3
                                            done, criterion 1 documented and
                                            versioned. Criterion 2 and the
                                            freeze go to 11, because 2 is the
                                            freeze's evidence. Themes left it
                                            for 14 and the defaults stayed in
                                            the core process, both George's;
                                            the Beszel agent was the test that
                                            it carries a non-renderer, and it
                                            amended the contract twice
11 Plexamp as a renderer, as a plugin   * COMPLETE 2026-09-25 - all six
                                            criteria, and Phase 10's criterion
                                            2 with them. ALSO the proof
                                            for 10. Its
                                            hardware check is pulled forward
                                            into 10 - Finding 075 says moOde
                                            built a Plexamp route and parked it.
                                            **Four defects closed 2026-09-26
                                            after George used it** (ADR-0091,
                                            ADR-0092): the 14 s handback, the
                                            phone still showing it connected,
                                            `activate` implemented but never
                                            declared, and - the one that matters
                                            - it could not take the device from
                                            a renderer that was holding it AT
                                            ALL. Criterion 2's *"takeover gaps
                                            measured against the other
                                            renderers"* was closed on Finding
                                            085, which turns out to have
                                            measured an LMS that had already let
                                            go; the criterion is better
                                            satisfied now than when it was
                                            signed off, and that record is
                                            corrected rather than left to read
                                            as if it had been right
12 plugins fetch their software on the  * COMPLETE 2026-09-28 (PR #34 merged)
   device; 12b Legal and Credits            Plexamp fetched from Plex, status /
                                            progress / Retry / Remove in its row;
                                            Legal and Credits approved
13 first boot without a network          CLOSED 2026-10-10 (George). All nine
                                            criteria met; the blank-card flash it
                                            last waited for has been done with every
                                            0.9.x image since.
13a plugins you install and update       CLOSED 2026-10-03. Decided 2026-09-28 (George): a phase
                                            before themes. Upload a plugin from a
                                            phone or computer, run it sandboxed,
                                            Remove it; updates from versions we
                                            have tested. ADR first
13b other screens                        CLOSED 2026-10-04 (George: "Close 13b").
                                            Standard and bar families, skins per
                                            resolution, the screen recognised in
                                            setup; the 11.9" bar's fingerprint added
                                            2026-10-10.
13c updates over the network             * CLOSED 2026-10-03; MERGED (PR #42); 13a merged (PR #41).
                                            Added 2026-09-28 (George: "Agreed to
                                            do before"). **The first public release
                                            image waits on 13a, 13b and 13c**
                                            (George, 2026-09-29). ADR-0021's in-place
                                            apt updates, never built: our parts as
                                            .debs, a signed repository, OS updates
                                            as they come or a tested snapshot
                                            (decide), backup before each update.
                                            ADR first
13d DACs we have not tested              Built and released. Closes (George,
                                            2026-10-10) after two tests on guestpi:
                                            Plexamp through the IQaudio Pi-DAC PRO,
                                            and a chosen board that is not fitted
                                            taken back. The DAC+ itself stays
                                            untested (not owned). Finding 114.
13e server plugins                       CLOSED 2026-10-03. Decided 2026-10-02 (George): after 13d,
                                            before the first public release. Lyrion
                                            server and Beszel hub, shipped in our
                                            releases; music first, scan impact
                                            measured. Pi-hole and AdGuard deferred.
                                            ADR first
13f Lyrion's own menus                   Built and released behind Extended
                                            navigation (ADR-0118). The hidden
                                            library's hour measured 2026-10-10 on
                                            the bar and sofapi: nothing (Finding
                                            118). Closes on George's look.
13g the player in Home Assistant          added 2026-10-11 (George): the player as a
                                            media player in the owner's Home Assistant;
                                            ADR first. Before themes
14 themes                                 cut out of 10. ADR-0016 calls themes
                                            plugins and plugins processes; a
                                            theme has no process - settle that
                                            first
14a a sound bar on optical (USB adapter)   added 2026-10-11 (George): a maximum sample
                                            rate per output; ADR first. After themes
15 the library answers for itself         moved here 2026-09-26 (George): "the
                                            entire discussion and in between
                                            phase for enrichment via Plex server
                                            gets [moved] to its own phase at the
                                            end of the phase queue after themes".
                                            Was 11a, inserted on
                                            2026-09-25. Leverage the Plex
                                            server's own metadata; internet
                                            providers stay as fallbacks, not
                                            removed. Measured first:
                                            Finding 086, which is what it has
                                            instead of a plan
```

Phases 9-13 were renumbered on 2026-09-16 (George). `docs/DEVELOPMENT.md`
holds each phase's acceptance criteria; this list is only the order.

## Things that will bite if forgotten

- **A history rewrite after previews strands the preview device** (the bar,
  2026-10-10). A package's version is `<tag>+git<count>.<hash>`; after a
  rewrite the release's packages keep the count but get new hashes, and dpkg
  then compares the hashes - `65.6709a60` sorted above `65.85d1002`, so 0.9.8
  was a downgrade to the bar and its update failed ("held broken packages").
  Players on real releases are unaffected. Put a preview device back on the
  release's own packages with `apt-get install --allow-downgrades`, dry run
  first.

- **The 13.3" panel's setup jams gexis's Wi-Fi** (measured 2026-10-05,
  0.9.0 preview, 5 GHz channel 36, signal -62 to -66 dBm either way): with
  the panel connected, 20-37 % of pings to the router lost, 80-1,260 ms
  average, link 6.5-27 Mb/s; unplugged, 0 % lost, 7 ms, 290-390 Mb/s. It
  shows as stuttering playback and Settings that fail to load on the phone.
  Wi-Fi power saving is not the cause (off was worse). **Swapped for the
  10.1" 1280x800, the same day: 0 % lost, 7-10 ms to the Lyrion server,
  290-325 Mb/s** - so it is the 13.3" FHD's setup (the panel, its supply or
  its cable; not split further). A network cable to the Pi avoids it.

- **Restarting `gexis-core` does not reload the panel.** `ui/dist` rsynced to
  `/opt/gexis-ui` reaches Chromium only on a page load, so a probe run after a
  daemon restart measures the *old* bundle faithfully and reports that the
  change does not work. **Port 9222 is not open on the image** (checked
  2026-09-26), so reload with `systemctl restart gexis-kiosk` and confirm the
  panel fetched the new bundle: `journalctl -u gexis-core | grep 'GET
  /assets/index-'` names it by hash. [LESSONS](docs/LESSONS.md) 10 and 38.

- **A flash wipes everything the device learned - back up first, from
  Settings.** *Back up now* (ADR-0083) writes an archive to the Backups share:
  both databases, `core.toml` and `device-name.env`, BlueZ's pairings, the
  Spotify pairing (go-librespot's `state.json` only - its `config.yml` is the
  image's), the Beszel fingerprint and **Plexamp's claim**
  (`~/.local/share/Plexamp`). **Copy it off the device** before flashing, and
  keep it **outside the repository** - `core.toml` carries `idle_url`, a
  per-display identifier that must never be committed.

  **After a flash:** copy the archive back into the share, *Restore* it, and let
  it reboot. Startup brings every unit in line with its switch (ADR-0077 as
  amended), so Plexamp and Beszel come back running and claimed - measured
  2026-09-26 with the units disabled as a fresh image ships them. Then:
  **re-pair the phone** only if the pairing was not in the archive, and
  **append C3PO's SSH key** (below). The sweeps are not needed: `enrichment.db`
  comes back with everything else.

  **Archives from before 2026-09-26 still restore.** They hold all of
  `/var/lib/go-librespot`; the restore takes `state.json` and skips the rest
  rather than refusing the archive.

  **Restoring wholesale carries dead keys** - `per_renderer_volume`,
  `boot_volume`, `idle_brightness`, `handoff_threshold`. Harmless:
  `Settings.value` reads the registry, not the store.

- **The journal is in RAM.** A reboot - including the one a restore does -
  destroys every log since boot. On 2026-09-26 that cost the logs of a bug
  George had just reproduced. Capture before rebooting (`ssh ... journalctl -f >
  file`); whether to make it persistent is a decision still owed.

- **Only squeezelite may use `output_wait`** (ADR-0095 as amended). Two renderers
  waiting for the DAC at once deadlocked the core for 68 s: the kernel hands a
  freed device to whichever waiter it wakes first, not the one arbitration chose.
  Do not move go-librespot, Plexamp or bluealsa onto it without answering that.

- **Plexamp restores its queue on every start** - `plexamp-start-idle` exists
  because a restored *paused* queue opens the DAC with nobody asking. Anything
  that restarts Plexamp outside `plexamp.service` (running `node js/index.js` by
  hand, as the claim does) bypasses it.

- **A plugin's mark is cached for a day**, which is safe only because its URL
  carries the file's hash (`Plugin.mark_url`). Anything that serves a picture
  under a fixed URL with a long `max-age` will be shown stale after it changes.

- **A reflashed card only has R2D2's SSH key.** `make provision` writes the
  one key in `image/provision.local.env`; C3PO's
  (`~/.ssh/c3po_id_ed25519.pub`) is appended by hand after first boot
  (George, 2026-09-17). Both keys are commented `desktop-to-dietpi`; compare
  fingerprints, not comments.

- **Deleting a stage does not delete what it installed** (LESSONS 45).
  `stage-gexis` reuses its rootfs across warm builds, so files from a removed
  stage stay in every image until its work directory is cleared:
  `docker run --rm --volumes-from pigen_work debian:trixie rm -rf
  /pi-gen/work/gexis-player/stage-gexis`. Stages 0-2 stay warm.
- **Never `docker start pigen_work`.** It re-runs pi-gen's entrypoint and
  starts a build — done accidentally on 2026-09-13 while inspecting the
  volumes, killed ~90s into stage0 (no damage: `lists/partial` and
  `dpkg/updates` were empty, `dpkg/status` untouched). To read the volumes,
  use a throwaway container, which is what `make prune` does:
  `docker run --rm --volumes-from pigen_work pi-gen:latest sh -c '…'`.
  Note the real build never starts `pigen_work` either — when it exists,
  `build-docker.sh` runs `pigen_work_cont` with `--rm --volumes-from`, so
  `pigen_work` is only a volume holder and its exit status is irrelevant.
- **`work/*/build.log` accumulates across `CONTINUE=1` runs.** Its first
  timestamp is not this build's start. Anything deriving a duration from it
  must take the *last* `Begin /pi-gen/stage0` to the *last* `Build finished`
  — a first cut of `fetch-deploy`'s annotation reported 4186s for a 749s
  build by spanning two runs.
- **An interrupted `docker cp … | tar -xf -` rewrites `deploy/`
  alphabetically** and can truncate a *previous* build's artefact, not just
  the current one. Cost a good image on 2026-09-12 (583MB of a real 1.05GB).
  `make prune` shrinks the blast radius by keeping only the current build in
  the volume; it does not remove it. Check sizes before trusting a
  `deploy/` file that a killed build touched.
- **Never reference an ALSA card by index.** 3 on `rig`, 2 on moOde, 1 on
  `gexis` — same DAC model, three different indices (Finding 005). Use
  `hw:sndrpihifiberry`.
- **`ctl.output`, not just `pcm.output`, in `output.conf`.** Mixer access
  (`squeezelite -V DAC`) resolves through the control interface, not the
  PCM slave chain — ADR-0009 was itself incomplete on this until Phase 2a.
- **`squeezelite -V <control>` does not fail on a bad mixer name** —
  confirmed from its source. It logs and silently falls back to software
  volume. `squeezelite.service`'s `ExecStartPre` is the actual assertion.
  As of 2026-09-08 (B2) the target is `hw:gexislmsvol`'s `Master`, a
  private `snd-dummy` control, not the real `DAC` — same risk, different
  target; the check was updated to match, don't let it drift back.
- **`alsactl monitor <card>` needs the `hw:` prefix** — `alsactl monitor
  gexislmsvol` fails with `Invalid CTL`, `alsactl monitor
  hw:gexislmsvol` works. Not documented in `alsactl(1)`'s own SYNOPSIS.
  Found 2026-09-08 wiring up `DummyMixerBridge`.
- **`amixer sget`'s value line format differs by control** — a control
  with distinct playback/capture volumes prints `Front Left: Playback
  216 [...]`; one without (e.g. a `snd-dummy` card's `Master`) prints
  `Front Left: 30 [...]` — no "Playback" word. `volume.py`'s `get_raw()`
  parses both now; a regex written against only the real DAC's format
  will silently return `None` for a dummy control.
- **gexis-player is GPL v3 (ADR-0025, 2026-09-08).** Every file we
  author under `core/src/gexis_core/` carries `# SPDX-License-Identifier:
  GPL-3.0-or-later` as its first line — see `docs/DEVELOPMENT.md`'s
  "Licence" section. Don't add it to a vendored third-party file.
- **A `.gitignore` fix on one branch does not protect other branches**
  working off the same tree. Run `./test-gitignored-credentials.sh` on
  whatever branch you're on if you're not sure.
- **`type plug` must not appear in the `output` chain.**
- **`alsa-lib` is pinned at `1.2.14-1+rpt1+deb13u1`** (moved from
  `1.2.14-1+rpt1`, 2026-09-12, George's decision — see ADR-0021's amended
  pin bullet). Findings 002/003 measured the older version; they are left
  as the measurements they were, not rewritten. **The failure mode to
  recognise:** a pinned version can vanish from the archive index and
  then `make image` fails outright at `stage-gexis/00-alsa` with
  `E: Version '...' for 'libasound2t64' was not found`. That is the pin
  working as intended (a hard stop, not silent drift) — check
  `archive.raspberrypi.com/debian`'s own `binary-arm64` `Packages` index
  for what is actually available before touching anything, rather than
  trusting apt's "however the following packages replace it" list, which
  names armhf and `-data` packages and reads like a restructure when it
  is only a point release. ADR-0021's deferred Q3 (snapshot-pinning the
  archive) is the standing fix and is still deferred.
- **`docs/DEVELOPMENT.md` on `main` is stale** — see above.
- **Adding a user to the `docker` group needs a new login session**, not
  just relaunching Claude Code — a shell spawned before the change keeps
  its old group list until it's re-created (new terminal / re-login).
  Check with `id` before assuming `docker` commands will work.
- **A failed `make image` leaves `pigen_work` behind even after
  `make clean`** if `clean` ran before the failing attempt rather than
  after it — `clean`'s `docker rm -v pigen_work` only removes what
  exists *at the time it runs*. Run `make clean` again after any failure,
  right before retrying.
- **An interrupted `make image` can leave a *previous* image truncated in
  `image/deploy/`, looking exactly like a valid one.** Found 2026-09-13.
  The build itself finished (15m18s, warm) and was killed by `C3PO`'s own
  low-memory condition during the final `docker cp ... | tar -xf -` that
  copies results out. That copy rewrites everything in `deploy/`
  alphabetically, so it had already overwritten the previous day's `.zip`
  and got part-way: 583 MB where the real file was 1.05 GB. Nothing says
  so — the filename and timestamp look normal, and flashing it would fail
  in some interesting way much later.
  **Recovery needs no rebuild.** `PRESERVE_CONTAINER=1` means the finished
  artefacts are still in the container: `docker cp
  pigen_work:/pi-gen/deploy/. <somewhere>` retrieves them from a *stopped*
  container (`docker exec` will not work on one). Check the recovered
  sizes against `unzip -t` before trusting either file.
- **Two images in `deploy/` is ~2.3 GB and the disk is 62 GB.** With the
  pi-gen container and its volumes also resident, 85% used is a normal
  post-build state. `make clean` reclaims the container's share; the
  images themselves are only removed by hand.
- **Don't assume `C3PO`'s tooling is on the image.** `xxd`, `bc`,
  `telnet`, `nc` aren't there (Lite base doesn't have them) — `od`,
  `curl`, `ss`, `fuser` are. Reach LMS's CLI (port 9090) via bash's
  `/dev/tcp` instead of `telnet`/`nc`. More broadly, never paste command
  blocks across machines without checking which host a shell is actually
  attached to first (see the method note above).
- **`systemctl is-active` does not mean "working."** squeezelite reported
  active while go-librespot held the ALSA device out from under it,
  retrying every 5s with no way to see that from unit status alone —
  found on hardware, 2026-09-06. Check the actual symptom (audio, or in
  this case `fuser` on the PCM node), not just unit state.
- **A commanded pause does not make squeezelite release faster than its
  `-C` idle timeout** — measured ~8.5s from an LMS CLI pause to the ALSA
  device actually freeing, 2026-09-06. Arbitration cannot get a fast
  release out of squeezelite through LMS's own pause command; see the
  hardware session above for what this means for criterion 4.
- **go-librespot's `server.port` and `zeroconf_port` are ephemeral if
  left unset** — measured differing across a single `systemctl restart`.
  `server.port` is now pinned (`config.yml`); `zeroconf_port` is left
  random on purpose, since nothing on this device needs to address it by
  a fixed port and it must stay reachable from off-device (the phone
  app) regardless of which port it lands on.
- **`$EDITOR` is unset on `C3PO`.** `git merge` without `--no-edit` stops
  waiting for `vi`, which isn't installed. Use `git commit --no-edit` (or
  set an explicit editor) rather than let it hang.
- **Bluetooth is rfkill soft-blocked by default on this image** —
  nothing in the unattended boot clears it (that's normally
  `raspi-config`'s interactive country-code step). `rfkill list` and
  `/sys/class/rfkill/*/soft` show it directly; `hciconfig hci0 up`'s
  error message names it explicitly. Don't trust `bluetoothd`'s own
  "Failed to set mode: Failed (0x03)" to self-diagnose this — it's the
  same underlying block, several layers removed. `rfkill` itself is on
  the image already (`/usr/sbin/rfkill`, needs `sudo` and isn't on a
  non-root `PATH` by default) — it was never actually missing, just not
  found by an unqualified `which rfkill`.
- **A stock `alsa-restore.service` fights any "boot volume is fixed,
  never restored" requirement.** It's enabled by default on Raspberry
  Pi OS Lite and does exactly the opposite. Mask it, don't just order
  your own unit to run after it and hope you win the race.
- **A lossy bidirectional bridge over two different scales needs echo
  suppression on *both* directions, and a single write can produce more
  than one incoming event.** A boolean "skip the next one" flag missed
  both — see the volume bridge fix above for the measured consequence
  (a real ratchet to zero) and the fix (a shared time-window, not a
  one-shot flag).
- **`bluetoothctl discoverable on` does NOT mean persistently
  discoverable.** BlueZ's `DiscoverableTimeout` defaults to 180s and
  silently reverts the adapter afterwards; `Pairable` has no such default
  and does persist, so the two behave differently despite being set the
  same way two lines apart. Cost us blocker 3 and 1h36m of a live debug
  session. Read `bluetoothctl show` back after setting it, rather than
  trusting "Changing discoverable on succeeded".
- **Build filenames now carry the version (2026-09-11)** — the
  `Makefile`'s `image:` target manifest-lookup glob is
  `*-gexis-player*.info`, not `*-gexis-player.info` — if a future edit
  narrows it back, the annotation step will silently stop finding the
  manifest again, the same shape as the multi-manifest bug this project
  already hit once (Phase 2c's prerequisites, `ls -t | head -1`).

## Working agreement

George is product manager: requirements, acceptance criteria, trade-offs, UX.
Claude handles implementation, tooling, tests, commits. Does not commit to
`main` — opens PRs.

Every architectural decision becomes a numbered ADR before implementation.
Findings state their scope: what was tested, under what conditions, what was
not. `docs/LESSONS.md` (PR #5) tracks recurring verification-methodology
failures, kept distinct from findings and ADRs.

## 2026-10-12 (evening): moved from HANDOFF at 0.11.0

The "Start here" blocks finished with by 0.11.0 (released and merged, PR #62),
word for word.

**Owed by George**
- Confirm the new [H] values for ADR-0022's inventory: `SETUP_ACTIVE_S`
  600 s, `KEEP_AUTOMATIC` 3, the cache's 2 GiB free / 10 % / hourly, the
  30-day photo re-ask, the 20 s / 120 s / 15 min request limits.
- Tests on 0.10.1-0.10.2: volume type changes (g04, g05), Plexamp's slider in
  Fixed (g22), the Space topic, a freshly flashed card without a restore
  (g24), setup over a network cable (g26), a USB DAC at its highest rate
  (g10), Phase 13f's look (g25).
- ADR-0141 (picture and sound on different HDMI ports): six decisions (g36).
  The screen on the bar's second port (g35).
- Decide the version (g27, 1.0.0 suggested) and allow Claude's device tests on
  the bar (g29: headphone jack, switches, the boot step in Software, a reset,
  a cut-short update).
- The bar's Plexamp needs a new claim token; the bar on its own supply, then
  Claude reads `vcgencmd get_throttled` again.

**Run on the bar 2026-10-12 and right** (Finding 119): the headphone jack
(0 % and Mute silent), levels carried across output and volume-type changes,
the boot step in Software. **Not run yet:** a cut-short update and a factory
reset (both need George), setup over Ethernet (g26).

**2026-10-12, the screen's port** (ADR-0109 amended): rotation now works on
an unlisted screen, and the screen is applied on the HDMI port it is on
(mode, touch via a generated labwc config, the kiosk window, standby). On
the bar: HDMI-A-1 unchanged, `labwc -C` running, turn and standby right.
Not yet run: a screen on HDMI-A-2 (g35). Seen in passing: the bar's
`screen.json` still says `provisional: true` long after setup - to look at.

**2026-10-12, plugins and the network** (ADR-0142): an uploaded plugin's own
mDNS responder made avahi rename a Pi (`name-2.local`). Uploaded units now
deny port 5353 and the core announces for a plugin that sends `announce`;
uploaded plugins switched on are started with the core; the switcher leaves
its own player out by a token. On guestpi and sofapi as previews. Learned on
the way: a systemd dynamic user cannot reach the system bus on our image.

**2026-10-12, a USB DAC and DSD** (Finding 120): the SMSL takes 32-bit only;
16/24-bit sources are widened to 32 bits, exact (ADR-0143); Squeezelite is
told rates up to 384 kHz on a DAC above it (Lyrion's 705.6/768 kHz played 16x
slow; now refused); native DSD64-256 from Lyrion with the volume Fixed
(ADR-0144; peppyalsa `-4` skips non-PCM, which had aborted the renderer).
Owed: Bluetooth to sofapi (g37). DSD test files are generated by
`tools/dsd-test-file/dsfgen.c` (a sigma-delta modulator writing DSF).

**Next: the first public release** (George, 2026-10-12). Phase 13d closed
2026-10-12; it waits for George's tests on today's preview. Then: promote to Stable with the image file
(c16; the installation guide's download works from then), README's "first
Stable release is next", Raspberry Pi Imager - the image file and *Use
custom* at the release, our own Imager repository and the community
application after (g14). **After it:** Phase 13g (the player in Home
Assistant), themes (14), a sound bar on optical (14a), the library answering
for itself (15) - each ADR first. HDMI audio on the second port: to revisit.

## Moved from HANDOFF 2026-10-14 (routine clean-up after 0.15.0's PR)

**From the power-cut test, in 0.13.0:** George's power cut on the bar (g34,
Finding 123) found the updater could not recover - its note for the boot was
an empty file (never synced), and every check said "current". Fixed: the
note is synced, a cut-short install is finished with no note (at boot and at
every check), only half-installed packages are reinstalled, the whole release
completed after. The bar recovered with the fixed code (run from a copy) and
is on the complete 0.12.0 set. Also: *Could not check for updates* says why
in words. **Not proved:** a second real cut with the fixed updater
installed - done 2026-10-14, passed. LESSONS 70.

## 2026-10-15: 1.0.0 to 1.0.2 - the setup network and the screen (moved from HANDOFF verbatim)

**Current release: 1.0.2** (2026-10-15; tag `v1.0.2`, release `r1.0.2`;
Testing serial 44, Stable serial 2, both read back and verified; image
`image/deploy/2026-10-15-gexis-player-v1.0.2.img`, 121 checks; the public
download verified byte for byte). It brings the setup network's channel
rotation and the stand-in watcher fixes. **PR #70 open for George to merge**
(README naming 1.0.2). After the merge: the post-merge steps, the routine
clean-up, remove `~/projects/gexis-player-rel-1.0.2`. Not seen on a device:
the jack taking over from a switched-off HDMI device.

**1.0.0 was promoted and pulled back the same night** (Finding 126): on the
11.9" bar the setup network could not be joined. 1.0.1's setup network takes
channel 1, 6 or 11, farthest from the screens' pixel-clock multiples
(ADR-0031 amended). **Settled 2026-10-15** (Finding 126, three test rounds,
three research reviews): the cause is the HDMI signal - changing only the
bar's clock (59.4 -> 35.5 MHz) brought channel 6 back; kiosk, CPU load,
Bluetooth and power saving made no difference; nothing radio-related changed
in our software or the OS since 0.9.1. Why it worked before: **open** - the
adapter swapped on 2026-10-14 at 19:25 was the suspect, but a cable in its
place fails the same way (10:13 run); what else changed physically is not on
record. The pixel-clock rule ignores neighbours:
on sofapi at 6-7 m only channel 6 was usable (channel 1 crowded).
**Decided (George, 2026-10-15):** keep the rule and add the rotation - the
next channel every 2 min until a phone joins, the join step counting down
(ADR-0031 amended), released in 1.0.2 after George tried it on the bar; the
2 minutes proposed for ADR-0022 as [H], not appended.
The bar's test card (`bedroompi.local`, in ShelvesPi's Pi) still runs 1.0.0
with the fix hand-copied - reflash it from the 1.0.1 image.

**Fixed in 1.0.2:** the stand-in watcher (ADR-0141 D5)
failed every 3 s in 1.0.0/1.0.1 - a settings read from a worker thread - so
the jack never stood in (a539d16d, LESSONS 73); once working, a missing
output was reported every 3 s (a816c24d, now once). On sofapi since
2026-10-15 09:47: no errors; the switch itself not yet tried with a receiver.

## 2026-10-16: 1.0.3 to 1.0.5 (moved from HANDOFF verbatim at the clean-up after PR #73)

**Current release: 1.0.5, on Stable** (2026-10-16; tag `v1.0.5`, release
`r1.0.5`; Stable serial 3, Testing serial 47, signatures verified through the
API and the public URL; image `image/deploy/2026-10-16-gexis-player-v1.0.5.img`,
123 checks, the public download byte for byte the checked image). It carries
1.0.3 and 1.0.4, which went to Testing only. **PR #73 (`release-1.0.5`, README
names 1.0.5) is open for George to merge**; #71 and #72 were closed unmerged.
After the merge: the post-merge steps (merge `origin/main` into both branches,
delete `release-1.0.5`, remove the `gexis-player-rel-1.0.5` worktree with
`git submodule deinit -f --all` and `worktree remove --force`, routine
clean-up). The 1.0.3 and 1.0.4 worktrees are still there too.

**The package cache (`~/.cache/gexis-player/debs`) was emptied by partial
builds** until 2026-10-16 (`packaging/build.sh core ui player` pruned every
skin pack not in its output), so 1.0.4 and 1.0.5 rebuilt the skin packs under
emulation, over an hour each. Fixed on `phase-13d` (833790d7, after the 1.0.5
tag): only a version a build replaced is pruned.
Not seen on a device: the jack taking over from a switched-off HDMI device
(ADR-0141 D5). The setup network's story is in Finding 126 and the archive;
why the bar worked before 2026-10-14 is still not known. The bar is
ShelvesPi (1.0.2, UI preview `1.0.2+git16`); bedroompi's card is out of it.

**Release build output lives in `~/.local/share/gexis-release-out`**, not in
a worktree: `packaging/release/out` in each release worktree is a symlink to
it (excluded in `.git/info/exclude`). `reuse.py` reuses a published file
only against a local copy of it, so the output removed with the 13a
worktree made 1.0.3's first build want every OS file uploaded again; the
copies were fetched back into `prior/` (1,004 files) and only the 10 changed
ones uploaded. Make the symlink before `build.sh` in every release worktree.

Suite 2,485 passed, 47 skipped (2026-10-16), run with the venv in
`~/.local/share/gexis-venv` (never under `/tmp`: LESSONS 74).

**Devices.** sofapi (Waveshare 10.1"; a test machine - its Lyrion queue may
be lost, George 2026-10-12; an SMSL USB DAC on it), the bar (ShelvesPi,
11.9") and guestpi (IQaudIO Pi-DAC PRO, 13.3") as read 2026-10-13:
sofapi and ShelvesPi (the bar) run a `phase-13d` preview, core and UI
`1.0.4+git3` (2026-10-16, after 1.0.4): headless hides the screen, port and
rotation rows; no press colour on settings options and Lyrion's list rows;
the players search keeps who answered (the phone's player switch was gone
since 2026-10-15: an announcement for `bedroompi-2` never resolved).
bedroompi did not answer on the network on 2026-10-16 evening; guestpi as read
2026-10-13, core `0.10.2+git63`. **Cards flashed
from now on have no passwordless sudo: provision test cards with
`DEV_SUDO="yes"`** (ADR-0139).

**Owed by George** (the shared to-do list has the detail)
- On a card flashed from the 0.12.0 image: setup without a restore (g24),
  setup over a network cable (g26).
- The screen on the bar's second HDMI port (g35).
- The spectrum on sofapi's panel after the change (Finding 122): whether the
  bars now look right.
- On sofapi: the meters falling with the volume, and *Visualiser tweaks* →
  *Needles follow the volume* and *Gain* (ADR-0146).
- Then: 1.0.0 cut from this code as the first Stable release.
- Done 2026-10-14: the fixes since 0.14.0 on sofapi (g46); Lyrion synced playback (7e/g09, passed); the bar's supply
  (g12: the undervoltage was the USB extension cord, 0x0 plugged in
  directly).

## 2026-10-18: Phase 14 and `next` - the day's work (moved from HANDOFF verbatim at the weekly clean-up)

**Phase 14 (`ph-first-use`) is built on its own branch, not merged**
(worktree `~/projects/gexis-player-14`, branch `ph-first-use` off
`next` (then `phase-13d`), pushed). **Reworked 2026-10-18 after George found it did not
follow the designs**: first use (part 1 setup and part 2 *Make it yours*) is
now one page, `FirstUsePage.svelte`, **generated** from Claude Design's
`design/source/14-first-use` by `tools/design/gen_personalise.py`. The markup
and styles are converted mechanically, the prototype's logic is kept
verbatim, and 40 asserted replacements call the core. Change the design, then
generate again; never restyle the `.svelte` by hand. Every screen was checked
side by side with the prototype. ADR-0149's decisions were revised (25,
including the two kept against the design: Output and the rename/second
player on a restore, George 2026-10-08). **sofapi runs it** (core `1.0.6+git87`, UI and player `+git88`; part 2 opens from Settings → System →
Personalise). Added 2026-10-18 at George's request: a Touchpad step in
part 2 (before the visualiser; preview with the pointer moving) and the
volume type under part 1's Output (`GET /setup/outputs`; ADR-0149 26-27). Then: Getting ready shows the
opening flow animation with the chosen sources and a status badge, and the
core keeps the Lyrion servers found (`discovery.Known`; the list answered in
3 ms on sofapi, was 2.8 s; ADR-0149 28-29). After George's part 2 test: Getting
ready names every stage of a download from the live component status (the
pack already in on sofapi had sat at 0 % for 30 s), and *Personalise* is at
the top of Display (ADR-0149 30-31).

**Tested, or nothing** (on `next`, merged into `ph-first-use`; George,
2026-10-18): every list of screens, boards and outputs shows *Tested* (here,
or reported working by owners) or no mark; a reported problem is a line
under the model; an output's name no longer carries its state (settings
migration 10 rewrote sofapi's stored output). ADR-0126, 0117 and 0109
amended; HARDWARE.md's table regenerated.

**The waiting screen's sources** (on `next`, 2026-10-18; George: reuse the
library's waiting footer without its bar): `WaitingServices` in a `bare`
form, the pulsing marks straight on the picture, and no hint line or
*Hint on the waiting screen* setting (migration 11); manual pictures retaken through the demo
front (scratchpad `holddemo.py`, ports 8097/8098, `lmsoff.flag`,
`DEMO_NAME`). Plexamp is one screen in part 2, its sign-in read from the
plugin (ADR-0149 32-34). Should list: DSI screens, weather on the waiting
screen. Since George's notes of 2026-10-18: part 2 is owed only until
the first boot after setup (`personalise.at_start`), a restore is pinned by
a test never to owe it, and the visualiser tweaks show only what the skin
type draws (on `next`, merged into `ph-first-use`). After George's full run
on a fresh card (2026-10-18): part 2's panel screen first, *Do it later* =
Spotify and Bluetooth, the core restarts once settled when part 2 sets a
Lyrion server, the output recommendation, Headless apart, the standby picker
(ADR-0149 35-41); on `next`: the setup password is `gexis-setup` always, a
show-password eye, plain HTTP stays and is explained, no text selection on
the panel, BlueZ's "Not Provided" is no title. *Personalise* is in ADR-0022 (George, 2026-10-18). Waiting
for George: his test of part 2, then part 1 on sofapi after *Reset to
factory settings* (his choice, instead of a fresh card), then the PR.

**The visualiser on the panel** (on `next`, merged into `ph-first-use`;
installed on sofapi as `gexis-system 1.0.6+git57`; George, 2026-10-18: a
shifted visualiser opened from the phone). labwc placed a meter window
restarted after a skin change offset from the corner; `labwc-rc.xml` now
maximises every window, and `gexis-kiosk-start` adds `MoveToOutput` to that
rule (ADR-0109 amended). Found on the way: a `gexis-system` upgrade reset
PeppyMeter's config to the image's skin path, and the meter refused to start
(a show answered 409) until the core's next skins pass, up to 5 min; preinst
and postinst now keep the five keys the core writes (ADR-0107 amended). On
sofapi after both: the config survived the upgrade, restart + show drew the
meter at 0,0 over the whole 1280×800 panel after ~1.5 s of black, and hide
brought the home screen back. The turntable is the first skin of the
`1280x720_g5_451_ms` corpus, centred with 40 px bands at 1280×800.

**The library's background with nothing playing** (on `next`, merged into
`ph-first-use`; George: "Just 1 from calm types", then "more colorful + take
c105649975.webp"): `PanelBackground` bleeds `calm/c105649975.webp` where
there is no artwork; no setting.

**Lyrion's music locations, chosen** (on `ph-first-use` only; core
`+git103`, UI `+git104` on sofapi; ADR-0115 decisions 20-24, ADR-0022 three
rows, George 2026-10-18): Music folder and USB drives are switches, off on a
new player; `lyrion-server.usb_folders` holds folders chosen per USB drive
(`lyrion_usb.py`, browsed in Settings and in part 2); a new drive is not
added (George: "1b"); removal causes Lyrion's full rescan, and each note
says so. Settings migration 12 keeps a player already running the server
as it was. Checked through the part 2 proxy against a local test drive
(`USBFAKE`, `SETON` in scratchpad `p2proxy.py`), phone and panel; never with
a real drive, and sofapi's server is off - to-do g56 is George's try.

**The backup review** (on `ph-first-use`, core and UI `+git105` on sofapi;
ADR-0131 amended 2026-10-18): the upload step's tile holds the file's name;
below it every setting the backup stores and what else it carries, a ticked
line each, by Settings section (`restore_review.py`, `inspect`'s
`sections`). Checked with George's own sofapi backup through `p1mock.py`
(`REALBK`, `PLUGDIR`). That backup has *Library on the screen* off.

**Shares in part 2** (on `ph-first-use`, core and UI `+git107` on sofapi;
ADR-0115 decision 25, George 2026-10-18): added shares carry *Forget*; an SMB
share opens into its folders at any depth (`lyrion_scan.folders`); the
server scan runs SMB and NFS at once and is reused a minute (sofapi: 2 s ->
1.1 s, then 52 ms); USB is a ghost row with no drive; the Music folder shows
its space. Not yet tried: a share added at a sub-folder actually mounting
(sofapi's server is off). Test fronts: scratchpad `fakeshares.py` (a
stand-in NAS on 8199) behind `p2proxy.py` with `SHAREUP`.

**Tick several** (on `ph-first-use`, `+git109` on sofapi; ADR-0115 decision
26, George 2026-10-18): drives, shares and folders carry tick boxes, rows
open, the path (`crumbs`) goes back up, one *Add N folders*; part 2 and
Settings. On sofapi, one real folder on George's NAS lists 499 folders.

## 2026-10-19: Phase 14 and 1.0.6 (moved from HANDOFF verbatim when 1.1.0 went to Testing)

**Current release: 1.0.6, on Stable** (2026-10-17; Stable serial 4, Testing
serial 48, signatures verified through the API and the public URL; image
`image/deploy/2026-10-17-gexis-player-v1.0.6.img`, 123 checks, the public
download byte for byte the checked image; built in 16 minutes, the skin
packs reused): *Add a backup* in Settings → Restore (ADR-0083 amended
2026-10-17), the backup fixes, the Settings header wrap. PR #74 merged by
George; post-merge steps and the routine clean-up done.

**Phase 14 (`ph-first-use`) is built, not merged** (worktree
`~/projects/gexis-player-14`). First use - part 1 setup and part 2 *Make it
yours* - is one page generated from Claude Design's
`design/source/14-first-use` by `tools/design/gen_personalise.py`: change the
design or the generator's asserted replacements, never the `.svelte` by
hand. Decisions: ADR-0149 1-41; ADR-0115 20-26 (Lyrion's music locations,
none preselected; USB and share folders ticked at any depth; *Forget* in
part 2); ADR-0131 amended (the backup review by Settings section). sofapi
runs core, UI and player `+git109`. Done on `next` and merged into it:
*Tested* or nothing, the waiting screen's pulsing marks, the visualiser's
window rule and PeppyMeter's keys kept across upgrades, the library's Calm
background. Test fronts in the scratchpad: `p2proxy.py` (part 2 on 8197/8198
against sofapi, writes held; `NOLYR`, `SETON`, `USBFAKE`, `SHAREUP`),
`fakeshares.py` (a stand-in NAS on 8199), `p1mock.py` (part 1 on 8196;
`REALBK`, `PLUGDIR`), `holddemo.py` with `pd/` (the demo library for
manual pictures). **Not tried on a device:** a USB drive's folders, and a
share added at a sub-folder mounting (sofapi's Lyrion server is off; to-do
g56). The day's narrative: `docs/HANDOFF-ARCHIVE.md`, 2026-10-18.

**The Music share's floor** (built 2026-10-18 on `ph-first-use`, `+git129`
on sofapi; ADR-0115 decision 27, ADR-0022 [H]; George: "4 GB fixed in
code"): below 4 GB free the share includes `read only = yes`
(`/run/gexis/music-share.conf`), above 4.5 GB it opens. Tried on sofapi by
closing it with `music_floor.apply`: a guest copy was refused, then went in
once open; never with a card actually full. *Where is your music?* groups
each source with its own actions (George, the same evening). Lyrion's
first minutes are now said step by step (ADR-0115 decision 28,
`lyrion_stage.py`): Getting ready and Settings → Sources → Lyrion Server
(heading indicator, read-only *Library* row with a bar, kept after Ready);
sofapi `+git139` reads *Ready, 760 songs on 47 albums*. **Seen 2026-10-18,
not yet looked into:** sofapi's new Lyrion server lists ShelvesPi and
GuestPi as its players. **Library category** (ADR-0150, `+git144` on sofapi): the Lyrion
server's rows under Settings → Library, `area: library` on the Plugins page,
*More for your library* links (Squeezer, Lyrion F-Droid, LyrPlay; not
iPeng). **Finding 127:** Lyrion keeps its old library through a rescan, so a
first scan leaves the home empty until it ends. **Option A built** (approved
on a screenshot; ADR-0115 decision 29, `+git146` on sofapi): a first read
of the library keeps the waiting screen with a large *Lyrion is reading
your music* block (`lyrion_stage` `first`); not yet seen on a real first
read - sofapi's library is read (`first: False`, no block). **George's full run, 2026-10-19 00:00
(`+git155` on sofapi):** browsing at one fixed height; Lyrion as a numbered
checklist in Getting ready; no empty Now Playing (`idleSource`); the
download counts as the first read; the waiting marks centred, Lyrion left
out during a first read; a Lyrion player on with an empty playlist at
startup is switched off, not taken (ADR-0027 amended - checked on sofapi:
the panel opens the library home, nothing current); Settings' shares on
their own tile, *Add share*, and the search without added shares.

## 2026-10-19: 1.1.0 on Testing, and George's findings on it (moved from HANDOFF verbatim when 1.1.1 was released)

**Current release: 1.1.0, on Testing** (2026-10-19; Testing serial 49, read
back with `gh release download channels`; Stable still 1.0.6, serial 4).
Image `image/deploy/2026-10-18-gexis-player-v1.1.0.img`, 123 checks; parts
`ours-6edee123e59c`, `skins-9c8185729dfd` (reused), `rpi-32fa9ea6c3e4`,
`debian-e13da7eb04f4` (the OS packages changed since 1.0.6). Notes
pre-approved by George. It carries Phase 14, first use in two parts
(`ph-first-use`, merged into `next`), and every finding of George's full run
of 18-19 October. **PR #75** merged by George (2026-10-19); the post-merge steps and the
routine clean-up are done (worktrees `-14` and `-rel-1.1.0` and the branches
`ph-first-use` and `release-1.1.0` gone). **Not promoted: George tests the
final parts first.** The 1.1.0 image is in the main checkout's
`image/deploy/`, and `r1.1.0/image.txt` in the release output was repointed
there (the build had recorded the worktree's path); 1.0.6's image stays
until 1.1.0 is on Stable. sofapi runs the preview `+git162`.
**Not tried on a device:** a USB drive's folders, a share added at a
sub-folder, and the *Lyrion is reading your music* block on a real first
read. **Seen 2026-10-18, not yet looked into:** sofapi's new Lyrion server
lists ShelvesPi and GuestPi as its players. Phase 14's narrative:
`docs/HANDOFF-ARCHIVE.md`, 2026-10-19.

**George's findings on 1.1.0 (2026-10-19), on `fix-first-use`** (worktree
`~/projects/gexis-player-fix`, from `next`; pushed, not merged): the panel
drawn once the core's first state is in; the visualiser switch at part 2's
step starts off and turning it on starts the skins; Lyrion's five numbered
steps on the waiting screen's plate (panel beside the clock, bars one row),
the settling dialog only for other downloads (`modal`); *More for your
library*'s links on their own line on a laptop; then, from George's
second test, the Lyrion plate smaller and centred (*Step n of 5*, the step
as its title; approved on renders), ticked shares and USB folders added at
Finish (they were dropped by *Next* - his shares never reached Lyrion),
and Material Skin counted in only once Lyrion serves `/material/`.
Then, from his third test: a new server's folders wait for its add-ons
(it had read the music during step 3), a first read held to its end, the
panel plate wider. ADR-0149 decisions 42-45, ADR-0115 decision 28 amended.
sofapi runs core, UI and player `+git16` since about 11:45. The server named after the home network is sofapi's own
Lyrion server, seen while sofapi was `raspberrypi` - not a second machine.
Owed: George's test, then 1.1.1.

## 2026-10-19: 1.1.1 on Stable, Phase 15 on `ph-api` (moved from HANDOFF verbatim when 1.2.0 was released)

**Current release: 1.1.1, on Stable** (2026-10-19; Stable serial 5,
Testing serial 50, both signatures good from the release key, read back
from GitHub; the public `gexis-player.img.xz` decompresses to the checked
image). Image `image/deploy/2026-10-19-gexis-player-v1.1.1.img`, 123
checks; parts `ours-9deec7268284`, `skins-9c8185729dfd` (reused),
`rpi-7325dbec7a52`, `debian-5d5dc927ef03`. It carries Phase 14 (1.1.0) and
the fixes from George's four tests of it on sofapi (ADR-0149 decisions
42-45, ADR-0115 decision 28 amended). **PR #76** was merged by George; post-merge steps and clean-up done. **Not tried on a
device:** a USB drive's folders; a new server's folders held for its
add-ons, and the plate through a whole first read (George's next reset).

**Phase 15 is now the public API (`ph-api`, ADR-0152)**; MPD, planned as
Phase 15 first, was parked the same day after measuring it on sofapi
(Finding 128, ADR-0151: George, *"Really too much risk for a small
benefit"*). On the branch `ph-api` (worktree `~/projects/gexis-player-api`,
pushed, CI green, not merged): `core/src/gexis_core/api/openapi.json`
(all 90 API routes; drafted group by group, merged, validated with
openapi-spec-validator), `core/tests/test_openapi.py` (the drift test), the
setting *API explorer* (`api_explorer`, System after Debug logs, off; ADR-0022
[N]), `/api` with Swagger UI 5.33.3 shipped in the core (every route tryable),
`.github/workflows/api-docs.yml` (the static page at each release tag;
**GitHub Pages must be switched on before the first such release**), three
faults fixed (radio's 502, a transport KeyError, `/skins` and Fanart), and the
docs (`docs/tech/api.md`, manual, FAQ, README). George's four fixes from testing it (2026-10-19) are on the branch too:
the Library's own *Lyrion Server: On* switch (a mirror row of the plugin's
switch), the Calm fallback picture behind the waiting screen (retried every
30 s; black stays black), *Navigation* as one choice Simple / Extended / Off
(`library_navigation`, the two old switches hidden with `shownAs`), and part 2
listing every server found even with one saved (ADR-0149 decision 46). The
stability marks are confirmed (ADR-0152 decision 8). From George's next
look (same day): the Library switch is only the switch (its download line,
version and Remove stay in Plugins; the line changing made the row jump),
its note and heading hold still, a switched-off service's heading carries
no reading, and Settings runs Library, Sources, Handoff, Audio, Display,
Enrichment, Plugins, System (manual reordered, its two Settings
screenshots retaken from the demo). sofapi runs core, ui and player
`1.1.1+git33`, core restarted by hand (LESSONS 77). **Waiting on George:** his test of the four fixes, and whether
he switched *API explorer* on (it reads on; it was off after my test). Then
`ph-api` into `next`, GitHub Pages on, the release.

## 2026-10-19: the suite, the next phases and the phase list as they stood before 1.2.0 (moved from HANDOFF verbatim at the clean-up after 1.2.0)

Suite 2,544 passed, 47 skipped (2026-10-18, on `ph-first-use`), with the venv in
`~/.local/share/gexis-venv` (never under `/tmp`: LESSONS 74).

**Next: George's test of Phase 14 on sofapi** (above): part 2, then part 1
after a factory reset, then a PR for `ph-first-use`. Still open from the release:
Raspberry Pi Imager, the image file and *Use custom* (g14). **After it**, in order
(`docs/DEVELOPMENT.md`, "Phases after the first public release"; refer to them
by ID): **15** MPD for real 5.1/7.1 (`ph-mpd`), **16** room correction with a
USB microphone (`ph-room-correction`), **17** the player in Home Assistant
(`ph-home-assistant`), **18** themes (`ph-themes`), **19** a sound bar on
optical (`ph-optical`), **20** the library answers for itself (`ph-library`),
**21** Lyrion's own menus' look (`ph-lyrion-menus`) - each ADR first.

Closed: 0-12, 13, 13a, 13b, 13c, 13d (2026-10-12, Finding 114's addendum),
13e, 13f (2026-10-12: shipped behind *Extended navigation*; its look is
`ph-lyrion-menus`) (`docs/DEVELOPMENT.md` holds each phase's acceptance criteria; the archive
holds the order as it was argued). **From 2026-10-13 phases are numbered
consecutively without letters, each with a stable ID** (George); the open ones
are 14-21. **Phase 14 is `ph-first-use`** (George, 2026-10-15): setup split into
a device part and a personal part, before MPD (now 15); ADR-0149 proposed, its
open points owed by George, then Claude Design.

## 2026-10-20: 1.2.0 on Stable (moved from HANDOFF verbatim when 1.3.0 was released)

**Current release: 1.2.0, on Stable** (2026-10-19; Stable serial 6,
Testing serial 51, both signatures good from the release key, read back
from GitHub; the public `gexis-player.img.xz` decompresses to the checked
image). Image `image/deploy/2026-10-19-gexis-player-v1.2.0.img`, 123
checks; parts `ours-c246c9c094c6`, `skins-9c8185729dfd` (reused),
`rpi-7325dbec7a52`, `debian-5d5dc927ef03`. It carries Phase 15, the public
API (`ph-api`, merged into `next`), and George's fixes from testing it on
sofapi. **GitHub Pages is on** (source GitHub Actions; the `github-pages`
environment lets `main` and `v*` tags deploy), so `api-docs.yml` publishes
the API description from each release tag. **PR #77** was merged by George the same day; post-merge steps and the
clean-up are done; the wiki Roadmap is pushed (Now 16 optical, Next 17 DSI
and 18 room correction). sofapi runs the preview `+git33`, equal in content
to 1.2.0. **The README's badge bar** (tests, release, licence, Raspberry Pi
4, API, PayPal) is on `docs` and `next`, for the next release PR.

## 2026-10-20: 1.3.0 on Stable, and what `next` held for 1.3.1 (moved from HANDOFF verbatim at the clean-up after 1.3.1)

**Current release: 1.3.0, on Stable** (2026-10-20; Stable serial 7,
Testing serial 52, both signatures good from the release key, read back from
GitHub; the public `gexis-player.img.xz` decompresses to the checked image).
Image `image/deploy/2026-10-20-gexis-player-v1.3.0.img`, 123 checks, and all
978 skins through the new whole-pack check (`make check-skins`, run by `make
image`); parts `ours-c886989caba4`, `skins-c272f4628d09` (new),
`rpi-7325dbec7a52`, `debian-5d5dc927ef03`. It carries Phase 16 (optical,
ADR-0155), the moon at night (ADR-0153), four more icon sets (ADR-0154), the
Static fix (Finding 129), the visualiser repaint (Finding 131) and aiohttp
3.14.4. **PR #79** was merged by George; post-merge steps and the clean-up are done
(the four feature branches and worktrees removed; the wiki Roadmap pushed
with George's OK: Now 17 DSI, Next 18 room correction and 19 Home
Assistant). The three aiohttp
alerts close when Dependabot rescans `main` (it holds 3.14.4).
GitHub Pages builds the API page from the `v1.3.0` tag.

**In `next`, for the next release** (2026-10-20): the idle countdown re-arms
whenever the idle screen goes away (sofapi was off its idle screen 12:30-20:22
after the visualiser took it down), and standby wakes on a tap read from the kernel while the
output is off, and reads the real screen at start (ADR-0135 amended:
ShelvesPi's bar stayed dark all day - its taps had no output to land on, and
the update's restart forgot the standby). Powering the display down with
`wlopm` was tried and dropped (3 s back); the bar's ~3 s is its own screen
resyncing (switching takes 0.05 s) - George: "Keep it as is". ShelvesPi runs
`1.3.0+git11` (both fixes; `wlopm` removed again), sofapi `1.3.0+git6` (the
idle fix). Branches `idle-rearm`, `standby-power` (superseded) and
`standby-touch` merged into `next`, to delete after the release.

**sofapi's HMTECH 7" (800x480, no touch) is tested** (2026-10-20, George:
"Record it as tested"): recognised by its EDID (HCT / "HDMI"). The page drawn
at 500x300 after a reboot was Chromium restoring a stored window size at the
new scale; the kiosk now forgets it at every start (three restarts checked,
full-screen each). Both in `next` (branch `kiosk-placement`). sofapi runs
`1.3.0+git16`. **The HMTECH 10.1" without touch (EDID DEL / "TLD1280",
1024x600) is tested too**, as our own entry (`screens.OUR_PRESETS`; the
vendored list's HMTECH 10.1" is the touch model); in `next`, checked by its
EDID in the tests, not again on the device. **Open:** it came up at 800x480 on
the first start after the boot that switched to it (Chromium stored 1004x580 in a
1024x600 work area: not full-screen), then full-screen on two restarts in a
row. A first start after a screen change may still miss full-screen.

## 2026-10-22: 1.3.1 on Stable, the preview on both players and the branches that made 1.4.0 (moved from HANDOFF verbatim when 1.4.0 was released)

**Current release: 1.3.1, on Stable** (2026-10-21; Stable serial 8,
Testing serial 53, both signatures good from the release key, read back from
GitHub; the public `gexis-player.img.xz` decompresses to the checked image).
Image `image/deploy/2026-10-20-gexis-player-v1.3.1.img`, 123 checks, 978
skins clean; parts `ours-2a97557a07d1`, `skins-67e037cab00f`,
`rpi-7325dbec7a52`, `debian-256b0ff5ed7a`. A fix release: the idle countdown
re-arms after the visualiser, standby wakes on a tap read from the kernel and
reads the real screen at start (ADR-0135 amended), the kiosk forgets
Chromium's stored window at every start, and the HMTECH 7" and 10.1" (both
without touch) are tested. A screen's few seconds back from standby are the
screen's own (the bar ~3 s; George: "Keep it as is"), in the release notes and
the FAQ. **PR #80** was merged by George; post-merge steps and the clean-up are
done. sofapi runs `1.3.0+git16`, ShelvesPi `1.3.0+git11` - previews of what
1.3.1 carries; they move to 1.3.1 by the update. GitHub reports 6 Dependabot
alerts on `main` (2 high, 4 moderate), all `vite` (the UI's build tool, not
on the player; fixed in 8.3.3), raised 20-21 Oct.

**Deferred until a bug report** (George, 2026-10-21; from 1.3.1): the HMTECH 10.1" came up at 800x480 on the first start
after the boot that switched to it (Chromium stored 1004x580 in a 1024x600
work area: not full-screen), then full-screen on two restarts in a row. A
first start after a screen change may still miss full-screen. The 10.1" was
checked by its EDID in the tests, not again on the device under the new
standby.

**Release build output lives in `~/.local/share/gexis-release-out`**: in each
release worktree, `ln -s` it to `packaging/release/out` before `build.sh`
(excluded in `.git/info/exclude`). `reuse.py` reuses a published file only
against a local copy, so losing that folder means re-uploading every OS file.

**Not an issue** (George, 2026-10-20): Squeezelite joining whichever Lyrion server answers first after a restart (Finding 130 point 6). **Open:** George's look at the moon before sunrise. sofapi
and ShelvesPi run previews of 1.3.1's fixes.

**Both players run one preview since 2026-10-22 13:10:** `preview-1021` with
every branch below merged in - gexis-ui and gexis-player `1.3.1+git64`,
gexis-system `git60`, gexis-core `git62` (George checking). The phone page's
viewport now has `interactive-widget=resizes-content` (`phone-sheet`), so the
mini player sits on the keyboard - for George to check on his phone. Core suite 2630 passed
on it, the visualiser's 127 with the device's pygame.

- **The visualiser takes over from the dashboard** (George, 2026-10-22: asked
  for or by its timeout; ADR-0156 decision 3 amended, `ph-ha-dashboard`):
  checked on sofapi with George's dashboard up, which was put back after.
- **No black frame when the visualiser opens** (`peppy-survive-resize`): a
  size event at the window's own size no longer takes the window again (it
  left full screen) - 3 shows in 4 had a black frame, 0 in 20 after.
- **Open: the visualiser button on the bar sometimes does nothing** (George,
  21 and 22 Oct). Not the tray's 2 s self-hide (George tapped at once); a
  tap whose finger moves ~12 px gives no click in Chromium (reproduced
  headless), not yet caught on George's finger: three recorded taps all
  worked. ShelvesPi's kiosk runs with a local DevTools port and a touch
  recorder in the page until the next reboot (`/run` drop-in
  `gexis-kiosk.service.d/zz-debug.conf`) - read `window.__rec` when it fails
  again, then remove it.

- **Fixed on `meter-before-softvol` (Finding 135, ADR-0124 amended, LESSONS
  81): with software volume the meters read the music after the cut** -
  `meter → copy → softvol` now; and a chain rewritten at the core's start
  restarts the renderers once the card is free (a running squeezelite never
  read the new file). Checked on sofapi end to end.
- **Fixed on `spectrum-box-follows` (Finding 136): a black box after a skin
  change** - PeppySpectrum kept the first spectrum skin's box. Reproduced on
  ShelvesPi (started on MarschalSpectrum, then Marschal S+M: 61 % black),
  gone with the fix (6 %, the skin's own shadow).

**In flight (2026-10-21), each on its own branch, none merged into `next`
yet:**
- `tap-no-flash` (rows: a tap shows only the selection), `peppy-quiet-repaint`
  (the repaint after a show painted out of sight; check-skins holds the level,
  978 pixel-exact; the skin packs' check left out of their version, with a
  floor at `96b8a42`), `album-track-artist` (a track's own artist when not the
  album's). All three together on **ShelvesPi as one preview**
  (`preview-1021`, `1.3.1+git11.8d12629`), George testing.
- `ph-ha-dashboard` (Phase 18): core, panel, buttons, schedule, docs,
  Finding 132; on **sofapi** (`1.3.1+git12.96d8129`), shown and its failure
  message checked by screenshot with a framable page. Not yet tried: the
  phone's and the tray's buttons, the schedule, standby over it, a real Home
  Assistant dashboard (George has no address yet; he declined changes to his
  Home Assistant - the player changes nothing there, ADR-0156 decision 8).
  A throwaway Home Assistant runs on R2D2 (`docker rm -f gexis-test-ha` when
  done).
- **Fixed, waiting for George's test: the visualiser crashed when its window
  was resized** (SEGV on both players 10-16 to 10-21; sofapi's photo of a
  640x480 box after standby). Branch `peppy-survive-resize`: the engines draw
  on a canvas, the window is only copied to; a raise asks for full screen;
  a hide with no window counts as hidden. Checked: sofapi six cases (show,
  a forced resize, standby cycles) and ShelvesPi five, same process, no
  crash, the whole skin each time; check-skins 978 clean. Cost: +3 % of a
  core with nothing playing; not yet measured with music.
- **Phone typing over the dashboard (ADR-0157 amended)**: key presses on the
  compositor's layout (US on the image); checked exact on sofapi with a
  stand-in login (`ph-ha-dashboard`, `phone-sheet`). Chromium's password
  manager off by policy (gexis-system). Not yet tried by George with his
  Home Assistant login.
- **Open: the visualiser button on ShelvesPi refused several taps** (George,
  21 Oct morning: nothing happened). The page received the taps (`/touch`)
  but sent no `/peppy/show`; cause not found by reading. Next: reproduce with
  injected taps (`tools/panel-touch.py`) once George is off the bar. The bar's
  touch controller also dropped off USB at 07:56 and 08:15 (about 1 s each).
  Seen once that evening (19:48:47): `wlrctl focus` found no window just after
  `fullscreen` acted on it, and the core's restart showed it 2.4 s later; not
  reproduced in ten tries (after skin changes, standby cycles, from maximised).
- **Fixed on `peppy-refused-no-restart`, not yet previewed: a show refused for
  standby restarted the visualiser** (ShelvesPi, 2026-10-21, reproduced): with
  the only screen off the new driver could not open a display and stayed
  gone. The core now restarts it only when a show was tried and found no
  window. Core suite 2606 passed.
- **Glass (foonerd) measured on ShelvesPi and sofapi** (Finding 133, the
  thorough run George asked for): cheaper than ours on every skin measured -
  2.1-3.8 times on ShelvesPi at matched work, 2.3-4.2 against our *Smooth*
  rotation - at a fifth to a third of the memory; its tap costs 2.6 % of a
  core at 44.1 kHz and 10.4 % at 192 kHz, in the audio process. Adopting it
  would be a project (tap in every chain, state channel, show/hide, fonts, our
  layers); a one-person project a month old. **George, 2026-10-22: stop for
  now - "Glass is too young now"; remind him at the beginning of 2027 and
  check it again** (to-do `glass-revisit-2027`). LESSONS 80: the first
  results measured our needles at rest.
- **Our visualiser made cheaper (George: *"Then let's do a first"*)** -
  branch `peppy-cheaper` (from `peppy-survive-resize`), Finding 134: one
  present a frame, the tonearm's turn kept, turning parts boxed by their
  reach. ShelvesPi, same work: turntables and tapes 20-33 % cheaper, on
  *Smooth* 28-46 %; needle and spectrum skins unchanged. In the ShelvesPi
  preview (`preview-1021` at `1.3.1+git31`, with `peppy-refused-no-restart`),
  not yet on sofapi. Left: the needle and spectrum skins (the present itself
  and the vendored engines' drawing) - George, 2026-10-22: stop here for now.

## 2026-10-22: PR #81 and the steps after its merge (moved from HANDOFF verbatim once they were done)

**PR #81 (`release-1.4.0` → `main`) waits for George's merge** - never
Claude's. Once he has merged it (`docs/tech/updates-and-releases.md` §4,
step 5, then `docs/ROUTINE-CLEANUP.md`):
- merge `origin/main` into `docs` and into `next`, push both;
- delete the merged branches on GitHub and locally: `release-1.4.0`,
  `album-track-artist`, `bar-controls-dimmed`, `meter-before-softvol`,
  `peppy-cheaper`, `peppy-quiet-repaint`, `peppy-refused-no-restart`,
  `peppy-survive-resize`, `ph-ha-dashboard`, `phone-sheet`, `preview-1021`,
  `spectrum-box-follows`, `tap-no-flash` (all are in `next`; check with
  `git merge-base --is-ancestor <b> origin/main` first);
- remove their worktrees (`~/projects/gexis-player-{artist,barctl,cheaper,
  dash,meter,preview,refused,repaint,resize,sheet,spectrum,tap}`) and the
  release worktree `~/projects/gexis-player-r140`;
- the routine clean-up; tick `rel-1-4-0` on the to-do list; mark Phase 18
  in the phases doc and the wiki Roadmap as George decides (show him first).
- Promotion to Stable is George's call, later; the README's "current
  release" line changes only then.

## 2026-10-24: ShelvesPi's `bar-wallpapers` preview (moved from HANDOFF verbatim once the branch was merged)

**ShelvesPi runs the preview `bar-wallpapers`** (since 2026-10-23 15:02;
it had updated itself to 1.4.0 before): gexis-core and gexis-player
`1.4.0+git22.8af98fa`, the rest 1.4.0's. **For George to look at before
1.4.0 goes to Stable.** On a bar the wide pictures now join the usual ones
(ADR-0120 amended 2026-10-23, George: *"lets go with 1"*): with Nature and
Animals each topic's wide page had held one picture since 19 October, the
same Roman snail, and the bar showed it every minute for five days. After
the install: three pictures in three minutes, all different, placed by
what they show; a screenshot showed a butterfly. Core suite 2630 passed, 48
skipped. The branch is not merged into `next` yet. **sofapi is still on
`preview-1021`** (core `1.3.1+git62`, the rest `git64`, 1.4.0's code) and
moves to 1.4.0 by the update.

## 2026-10-24: Phase 17 in progress (moved from HANDOFF verbatim when George closed it)

**Phase 18, a Home Assistant dashboard on the screen** (`ph-ha-dashboard`,
ADR-0156) was closed on 2026-10-22, released in 1.4.0 (George: *"Close
phase 18 - ha works fine"*). **In progress: Phase 17, DSI screens** (`ph-dsi`,
`~/projects/gexis-player-ph-dsi`, from `next`; started 2026-10-23, George:
*"Start phase 17"*). The screen is a Hosyond 7" DSI touch panel, 800x480,
in bedroompi; the firmware brings it up by itself (`display_auto_detect`,
overlay `vc4-kms-dsi-7inch`, as the original Touch Display), no EDID, touch
`edt_ft5x06` on I2C, backlight `/sys/class/backlight/10-0045`. Set as the
HMTECH 7" HDMI it half-works: everything aimed at `HDMI-A-1` fails, so the
180° rotation, standby and the kiosk background never apply. **ADR-0158 is
accepted** (George's five decisions, 2026-10-23) **and built on `ph-dsi`**
(pushed; core suite 2656 passed, 48 skipped): every DSI model in the list
that can run (58 of 68, plus *Raspberry Pi Touch Display or compatible*
for a panel found by its I2C controllers), a picked model's own name, the
DSI panel the screen unless an HDMI port is chosen, standby by the
backlight, *Screen brightness* on a DSI panel. **On bedroompi with George
at the panel** (ADR-0158, *Measured*): the start put the panel's entry in
place of the HMTECH at 180°, nothing asked, picture the right way up;
standby dark by the backlight and back at a touch; brightness steps
visible; touch right at all four corners (checked by hand). George decided
(2026-10-23) that a receiver or TV beside the panel (criterion 2) and a
freshly flashed card (criterion 1) will not be tested. **Second screen,
2026-10-24: Waveshare 10.1" DSI-TOUCH-A**, on its 2-lane entry, marked
tested; four-lane models hidden on a Pi 4 (D6). Its touch stopped reaching
the page once, until the panel restarted (ADR-0158, *Measured*). **Next, on
2026-10-25:** compare bedroompi's raw touches (`/tmp/touchwatch.txt`, the
recorder stops by itself at 14:52) with the core's `POST /touch` log; nothing
lost: Phase 17 closes. (On the panel, Hardware feedback only points to the phone, since it
ends on GitHub; George had taken that short sheet for a cut-off one.) `ph-dsi` merges into
`next` after Phase 17's acceptance.

## 2026-10-24: 1.4.0 on Testing and PR #81 (moved from HANDOFF verbatim when 1.5.0 went to Testing)

**Current release: 1.4.0, on Testing** (2026-10-22; Testing serial 54, its
signature good from the release key, read back with `gh release download
channels`; Stable unchanged at serial 8, 1.3.1). Tag `v1.4.0` on the
release-notes commit `527c3bd0`; `next` and `release-1.4.0` pushed there.
Image `image/deploy/2026-10-22-gexis-player-v1.4.0.img` (`verify-image.sh`
123/123 from the release worktree, 978 skins clean); parts
`ours-488ab973183a`, `skins-67e037cab00f`, `rpi-222df5468eaa`,
`debian-ddaba64c92a5`; build output in `~/projects/gexis-release-out/r1.4.0`.
Packages: gexis-core and gexis-player `1.4.0`, gexis-system
`1.3.1+git60.4f8ea32`, gexis-ui `1.3.1+git64.be7558c`; the skin packs are
1.3.0's published files (`1.2.0+git33.96b8a42`, copied, not rebuilt - a
rebuilt archive differs in bytes from the published one with the same files).
What it carries: Phase 18's Home Assistant dashboard (ADR-0156) with the
phone's touchpad and typing over it (ADR-0157), the phone's mini player
redesigned, a track's own artist on album pages, the visualiser cheaper on
turntables and tapes (Finding 134), and the fixes - the visualiser surviving
a screen change, no black frame on opening, over the dashboard when asked
for, a show refused in standby starting nothing, meters after software
volume (Finding 135), the spectrum box after a skin change (Finding 136),
dimmed bar controls, rows without a flash, the mini player on the phone's
keyboard, no password-save offer. `CHANGELOG.md` on `next` has the notes as
George approved them. CI: *Tests* passed on `release-1.4.0`, `next` and the
tag, and the tag's *API description* run too.

**PR #81 was merged by George** (2026-10-22); `main` is merged into `docs`
and `next`, the merged branches and worktrees are gone, and the routine
clean-up ran. Promotion to Stable is George's call, later; the README's
"current release" line changes only then.

## 2026-10-25: 1.5.0's previews, fixes and PR #82 (moved from HANDOFF verbatim after George merged PR #82)

**ShelvesPi runs the bar fixes' preview** (since 2026-10-24 21:35, ui and
player `1.4.0+git69.eed6457` later that evening, core `1.4.0+git53.5b660b4`; the
branch `preview-bar-1024` removed, everything in it now on `next`). Checked
there with the synthetic finger: a flick then a tap opens the visualiser
3/3 (0/3 before), a pulled tray stays open, one opened by a change from
elsewhere hides itself. **sofapi runs the Phase 19 preview** (below).

**bedroompi runs the preview `preview-1023`** (a card from an earlier life,
now with the Waveshare 10.1" DSI-TOUCH-A): `ph-dsi` with
`lms-server-restart` and `bar-wallpapers` merged in
(its branch removed 2026-10-24, everything in it now on `next`). Since 2026-10-24 15:11 gexis-core and gexis-player
`1.4.0+git45.561e337`, gexis-ui `1.4.0+git36.b8793e5`, gexis-system
`1.4.0+git29.d93d43f`. **`lms-server-restart` and `bar-wallpapers`**:
checked by George, merged into `next` 2026-10-24, branches deleted.
bedroompi had updated itself to 1.4.0 and kept a Lyrion server address that had
moved to sofapi, which has none: no library, an empty New Music strip, no
Lyrion on the waiting screen. George chose the right server in Settings at
19:51 and nothing changed - the server is read at the core's start. Now
the row carries `restart: "core"` and Settings restarts the core 1.5 s
after a save that changed it (ADR-0048 amended 2026-10-23, George:
*"Yes"*); tried there: the same server again kept the core, another one
restarted it onto the new address, and back. Core suite 2631 passed, 48
skipped. Its home strip is *Most played artists* (a setting from the
card's earlier life; *New Music* was only the empty strip's fallback title).

- **The visualiser button in the bar's tray opened it only on the second
  tap** (George, 21-24 Oct): fixed 2026-10-24. George's recorded taps: a tap
  within about a second of pulling the tray down got no click from Chromium
  (9 of 9, 0.52-0.97 s after the pull; Home the same), reproduced with an
  80 ms synthetic flick. The tray's buttons now act when the finger lifts on
  them (`press.lift`). `tools/panel-touch.py` works on the bar with the
  page's axes turned: page (x, y) is device (y / 400 x 1480, (1 - x / 1850)
  x 320). ShelvesPi's debug port, its helper files and the tunnel are
  closed.

- **Bar fixes, 2026-10-24, merged into `next` for 1.5.0:** `bar-pictures-retry` (a
  picture that failed to load was given up for the page's life - every album
  artist showed initials; now tried again after 15 s, 60 s, 5 min) and
  `bar-settings-fit` (sheets on a bar: the value beside its slider, a compact
  empty list, a long note scrolls - every sheet checked with mocked data at
  both bar sizes, `scratch/layout`), with `bar-tray-taps` (above) and
  `tray-stays-open` (George, 2026-10-24: a drawer or tray the user opened
  stays until closed, the visualiser takes over or Home opens; ADR-0022's
  row amended). Branches deleted.

**Phase 17, DSI screens** (`ph-dsi`, ADR-0158) was closed on 2026-10-24 by
George and merged into `next` for 1.5.0; the Waveshare's touch watch was lost
to a reboot of bedroompi (the stopped-touch case stays as ADR-0158 records
it). Phase 18 closed on 2026-10-22 with 1.4.0.

**In progress: Phase 19, the player in Home Assistant** (`ph-home-assistant`,
moved up and started 2026-10-24). **ADR-0160 accepted** the same day:
our own integration `gexis` in a new public repository
(`gcarstoiu/gexis-player-homeassistant`), a media player
plus *Screen*, *Dashboard* and *Visualiser* switches, `id` and `screen` on
`/player/status`; tested against a Home Assistant in Docker that hears
nothing on the network, a test player added by address. **Built:** the
player's side on `ph-home-assistant` (`~/projects/gexis-player-ph-home-assistant`,
pushed; `id` and `screen` on `/player/status`; core suite 2633 passed, 48
skipped, run with `PYTHONPATH=src` since the shared venv imports `next`'s
code); the integration in `~/projects/gexis-player-homeassistant` (local git,
one commit, not on GitHub yet): 17 tests pass on Home Assistant 2026.10.3's
test kit (`~/projects/ha-venv`), hassfest clean (Docker). **sofapi runs the
Phase 19 preview** (core and player 1.4.0+git49.c4af394, ui
1.4.0+git24.e505054, since 2026-10-24 19:22). Checked against a Home
Assistant 2026.10.3 in Docker (`~/projects/scratch/ha-test`, container
`gexis-ha-test`, stopped; no discovery loaded): criterion 2 and 4 hold
(0.53-0.64 s; ADR-0160 *Measured*), and criterion 3 (Finding 137: 46 min,
0 underruns, 0 XRUNs; the logging drop-in removed). **Open:** criterion 1 on
George's own Home Assistant. **On GitHub:**
`gcarstoiu/gexis-player-homeassistant` (public, 2026-10-24; tests, hassfest
and HACS pass; 0.1.0 released with 1.5.0). The player's side and the
documents (D6: manual *The player in Home Assistant*, FAQ, README feature
row, `docs/tech/api.md`) are on `next`, in 1.5.0.

server and bar wallpaper fixes. **PR #82 into `main` is open for George**,
its checks green since 2026-10-25 (the cancelled `next` run re-run);
after his merge: `main` into `docs` and `next`, delete `release-1.5.0` and its
worktree, the routine clean-up. The Home Assistant integration's 0.1.0 is
released on its own repository the same evening.

## 2026-10-25: Phase 19 in progress (moved from HANDOFF verbatim when Phase 19 closed)

**In progress: Phase 19, the player in Home Assistant** (`ph-home-assistant`,
started 2026-10-24, ADR-0160). In 1.5.0: `id` and `screen` on
`/player/status` and the documents. The integration
`gcarstoiu/gexis-player-homeassistant` 0.1.0 is released (2026-10-24; local
copy `~/projects/gexis-player-homeassistant`, tests on `~/projects/ha-venv`).
Criteria 2-4 hold against a Home Assistant 2026.10.3 in Docker
(`~/projects/scratch/ha-test`, container `gexis-ha-test`, stopped; ADR-0160
*Measured*, Finding 137). **Criterion 1 seen 2026-10-25** on George's own
Home Assistant: every player found by itself, the controls working. **His
findings that day widen the phase** (criteria 5-7, ADR-0160): the source
shown and not chosen, and *Home*, *Now playing* and *Lyrics* buttons - in
the integration's 0.2.0 (released 2026-10-25), the documents on
`ph-home-assistant`; a D-pad for the panel and
a dashboard card of our own (switcher, D-pad, quick actions; George's
design in Claude Design), each with an ADR first: ADR-0161 (the D-pad)
accepted 2026-10-25 (George). **Both built 2026-10-25 from George's design**
(`design/source/19/`: the card in the player's look, the teal ring, Jump;
the choices while building delegated to Claude and recorded in ADR-0161 and
ADR-0163): the D-pad on `ph-home-assistant` (`POST /panel/key`,
`ui/src/lib/dpad.js`), checked with mocked data at 1280x800, 1850x400 and
1280x400; the remote and the card in the integration's 0.3.0 (30 tests, hassfest
clean; released 2026-10-25 at George's request, so he can check it from
HACS). **sofapi
runs the preview** (core 1.5.0+git44.94ca2b7, ui and player
1.5.0+git49.8e939ff, system 1.4.0+git29.d93d43f; the ui and player
installed 2026-10-25 19:24 while playing, with George's go, kiosk
restarted). George's first check found three things, fixed in git49
(ADR-0161 13-16): the ring over the idle screen, left behind by a closing
drawer, kept by a touchpad tap. He decided the D-pad leaves the Home
Assistant dashboard's own page alone (ADR-0161 17). The card works on his
Home Assistant (the app needed a force stop to load it). His second round
(the transport by the source, as the player; Idle and Meters on the card) is
in the integration's 0.4.0, released 2026-10-25 (ADR-0163 11-14), and in
`idle_screen` on `/player/status` on `ph-home-assistant` (not on sofapi
yet: until it is, the card offers Idle there whether or not the idle screen
is on). Waiting for the rest of his check.
HACS's default
list (our icon in HACS's store): not before Phase 19 is finished (George,
2026-10-25). The
brief for Claude Design is `design/briefs/19-ha-card-and-dpad-focus.md`, and
`design/IMPLEMENTED-DIFFERENTLY.md` was brought up to date for it. George
settled its three open points the same day: Settings stays on a bar
(ADR-0109 amended); the attribution line and a bar's two-step *Attached
screen* stay as built. George handed the brief to Claude Design
(2026-10-25); the card's look (Home Assistant's theme or the player's) is
settled in the design. **0.2.0 on George's Home Assistant** (2026-10-25):
HACS offered no update and a forced re-download brought no new entities
until *Update information* and a restart; then the three buttons showed.
On the Docker Home Assistant (2026.10.3) 0.2.0 adds them to an entry made
under 0.1.0 and serves `brand/icon.png` (local brand images since 2026.3).
HACS's own list shows the placeholder: the public brands site has no gexis
image. The branch and worktree
stay until the phase closes.

## 2026-10-25: 1.5.0 on Stable, the players, the Attached screen fix (moved from HANDOFF verbatim when 1.6.0 went to Stable)

**Current release: 1.5.0, on Stable** (promoted 2026-10-25 at George's word:
Stable serial 9, Testing serial 55 since 2026-10-24, both signatures good
from the release key, read back with `gh release download channels`; the
public `gexis-player.img.xz` passes its checksum and signature and
decompresses to the checked image; r1.5.0 is GitHub's latest). Tag `v1.5.0` on the
release-notes commit `bfb0f647`; `next` and `release-1.5.0` pushed there.
Image `image/deploy/2026-10-24-gexis-player-v1.5.0.img` (`verify-image.sh`
123/123, 978 skins clean); parts `ours-17e046a32cf3`, `skins-67e037cab00f`,
`rpi-dea26bfd5ea8`, `debian-612079c6b5f1`; build output in
`~/projects/gexis-release-out/r1.5.0`. gexis-core and gexis-player `1.5.0`,
gexis-ui `1.4.0+git88.eaca532`, gexis-system `1.4.0+git29.d93d43f`.
What it carries: Phase 17's DSI screens, Phase 19's player side (`id`,
`screen`), the bar fixes (the tray's buttons on the first tap, settings
sheets that fit, pictures tried again, the tray staying open), the Lyrion
server and bar wallpaper fixes. **PR #82 was merged by George**
(2026-10-25); `main` is merged into `docs` and `next`, `release-1.5.0` and its
worktree are gone, and the routine clean-up ran. **PR #83** (README: 1.5.0
is the current release) was merged by George the same day; `main` is merged
into `docs` and `next`, and its branch and worktree are gone.

**The players** (2026-10-25): ShelvesPi runs 1.5.0 (the four bar fixes
checked there by George, all fine, 2026-10-25; no debug drop-in or DevTools
port left), sofapi the
Phase 19 preview (core and player `1.4.0+git49.c4af394`, ui
`1.4.0+git24.e505054`), bedroompi `preview-1023` (core and player
`1.4.0+git45.561e337`, ui `1.4.0+git36.b8793e5`, system
`1.4.0+git29.d93d43f`); all of it is in 1.5.0, a newer version.

- **Merged into `next` for the next release** (2026-10-25, `screen-name-tile`,
  branch deleted): Settings' *Attached screen* tile showed the stored
  `Maker/Model` and broke mid-word (a DSI panel read "Raspberry Pi/Touch
  Display or compati / ble" on a phone, in 1.5.0); now maker and model,
  wrapping between words. Checked with mocked data at the phone's, panel's
  and bar's size; no preview on a player (George: text only, and no DSI
  screen free).

## 2026-10-25: 1.6.0 released, Phase 19 closed (moved from HANDOFF verbatim after George merged PR #84)

**Current release: 1.6.0, on Stable** (2026-10-25: George asked for the
merge, release and promotion together and approved the notes). Testing
serial 56 and Stable serial 10, both signatures good from the release key,
read back with `gh release download channels`; the public
`gexis-player.img.xz`, downloaded through `releases/latest/download`, passes
its checksum and signature and decompresses to the checked image; r1.6.0 is
GitHub's latest. Tag `v1.6.0` on the release-notes commit `3f5e96d3`;
`release-1.6.0` and `next` pushed at `3188394a` (the tag plus documents only:
the README's current release and roadmap, Phases 23-26). Image
`image/deploy/2026-10-25-gexis-player-v1.6.0.img` (`verify-image.sh`
123/123 with `GEXIS_BUILD_CACHE` set - without it the plugin tarball is not
found, its comparison is skipped and 122 pass; 978 skins clean); parts
`ours-27290f57fb65`, `skins-67e037cab00f`, `rpi-0e5671e1892c`,
`debian-2e90e264cb7d`; build output in `~/projects/gexis-release-out/r1.6.0`;
release worktree `~/projects/gexis-player-r160`. gexis-core and gexis-player
`1.6.0`, gexis-ui `1.5.0+git49.8e939ff` (the same build as sofapi's
preview), gexis-system `1.4.0+git29.d93d43f`. What it carries: Phase 19's
player side (the D-pad, `POST /panel/key`, `idle_screen` on
`/player/status`) and the *Attached screen* name fix. **PR #84 waits for
George's merge** (checks green); after it: `main` into `docs` and `next`,
delete `release-1.6.0` on GitHub and locally, remove the release worktree,
the routine clean-up. Pins behind their makers at release
(`check-upstream.sh`): go-librespot 0.10.3 (0.10.5 out) and Beszel 0.21.0
(0.21.1 out) - a preview first (ADR-0100).

**Phase 19, the player in Home Assistant, closed 2026-10-25** (George,
after checking the D-pad on sofapi and the card on his own Home Assistant;
`docs/DEVELOPMENT.md`, ADR-0160, ADR-0161, ADR-0163). `ph-home-assistant` is
merged into `next` for 1.6.0 (core suite 2664 passed, 48 skipped) and its
branch and worktree are gone. The integration
`gcarstoiu/gexis-player-homeassistant` is at 0.4.1 (README: the D-pad needs
1.6.0; released after its checks passed, as HACS asks; local copy
`~/projects/gexis-player-homeassistant`, tests on `~/projects/ha-venv`; a
Home Assistant 2026.10.3 in Docker, `~/projects/scratch/ha-test`). **HACS's
default list**: applied 2026-10-25 at George's word, hacs/default#12691
(from his fork `gcarstoiu/default`); every automated check passed; it waits
for HACS's maintainers - do not ask them for a review (their template).

Branches (renamed 2026-10-18, George: Phase 13d was over and the names read
as open phases): **`docs`** in the main checkout holds the documents and
shared work (was `phase-13b`); **`next`** in `~/projects/gexis-player-next` is
the release branch, what the next release is built from (was `phase-13d`),
and `docs` is merged into it after each docs change. A phase's work has its
own branch (`ph-first-use`) and is merged into `next` once George's tests
pass. A release is built
from a worktree made at its tag, then removed.

**GitHub checks every push** (2026-10-18): `.github/workflows/tests.yml` runs
*Core tests* (Python 3.13) and *UI build*; `main`'s ruleset requires both and
a pull request; merged branches are deleted by GitHub; Dependabot alerts are
on (security alerts only, no version-bump PRs). On GitHub the visualiser's
tests run too (pygame's fonts work on 3.13): 2546 pass, against 2500 here.
*Releases built on GitHub* is a Should on the Roadmap (signing stays local;
a trial build first, for the disk).

**The players** (2026-10-25; all four idle and clean at the clean-up): sofapi runs 1.6.0 (core and player installed
over the Phase 19 preview at 21:54, dry run first, the core restarted after
the install; its ui was already 1.6.0's build); ShelvesPi 1.5.0 (no debug
drop-in or DevTools port left); bedroompi `preview-1023` as last recorded
(core and player `1.4.0+git45.561e337`). All of it is older than 1.6.0.

**Deferred until a bug report** (George, 2026-10-21; from 1.3.1): the HMTECH 10.1" came up at 800x480 on the first start
after the boot that switched to it (Chromium stored 1004x580 in a 1024x600
work area: not full-screen), then full-screen on two restarts in a row. A
first start after a screen change may still miss full-screen. The 10.1" was
checked by its EDID in the tests, not again on the device under the new
standby.

**Not an issue** (George, 2026-10-20): Squeezelite joining whichever Lyrion
server answers first after a restart (Finding 130 point 6). GitHub reported
6 Dependabot alerts on `main` (all `vite`, the UI's build tool, not on the
player), raised 20-21 Oct.

Then, in order (`docs/DEVELOPMENT.md`; refer
to them by ID): **21** room correction for the bass
(`ph-room-correction`), **22** room correction for the full range
(`ph-room-correction-full`), **23** AirPlay 2 (`ph-airplay`), **24**
multiroom for every source (`ph-multiroom`), **25** the plugin catalogue
(`ph-plugin-catalogue`), **26** internet radio without Lyrion (`ph-radio`)
- the four added 2026-10-25 from the ideas (George) - **27** themes
(`ph-themes`), **28** the library answers for itself (`ph-library`), **29**
Lyrion's own menus' look (`ph-lyrion-menus`); MPD is parked (`ph-mpd`, ADR-0151). Each ADR first. **Raspberry Pi Imager**
(ADR-0159, a task, not a phase): the install guide is corrected; our own
Imager list and Imager's settings not now; Imager's own list stays open, as
it is, with no further changes for now (George, 2026-10-24).

Closed: 0-19 (13 with letters a-f; Phase 15, the public API, on
2026-10-19 with 1.2.0; Phase 16, optical, with 1.3.0; Phase 18, the Home
Assistant dashboard, with 1.4.0; Phase 17, DSI screens, for 1.5.0; Phase 19,
the player in Home Assistant, for 1.6.0). Phases are numbered consecutively without letters,
each with a stable ID (George, 2026-10-13); the open ones are 20-29, with
MPD parked. `docs/DEVELOPMENT.md` holds each phase's acceptance criteria.

## 2026-10-26: Phase 20 in progress, before the build (moved from HANDOFF verbatim when it was built)

**Phase 20, the equaliser, in progress** (started 2026-10-25 after the
merge, George). Branch `ph-equaliser` in `~/projects/gexis-player-ph-equaliser`
(from `next`), not pushed yet; on it so far: go-librespot 0.10.5 and Beszel
0.21.1 (George: they go with this phase's preview; archives checked against
upstream's checksums, `verify-image.sh`'s binary checksums raised). ADR-0162
proposed; **the first measurement's silent part** done on sofapi the same
night (Finding 138: ten Peaking filters, 2-5 % of a core, no click when
dragged - CamillaDSP's GraphicEqualizer clicks; a rate change by letting the
loopback go and starting CamillaDSP at each stream's rate, 12-24 ms off a
stream's start). The kit is in `~/projects/scratch/eq-m1` (CamillaDSP 4.1.3,
`gen.py`, `pv/run.py`, `an2.py`, `an3.py`); sofapi was left as it was (kit
removed, `snd-aloop` unloaded). **Owed by George:** ADR-0162's three [N]
settings, and the brief `design/briefs/20-equaliser.md` handed to Claude
Design (nothing of the screens is built before he has seen the design).
**Next for Claude:** the measurement through the real card (the delay, the
DAC's clock, players in sync, the visualiser beside it, a DSD file through
Squeezelite) - it plays through the amplifier, so at a time George picks;
then the filter stage in the core (D1-D9).

## 2026-10-27: 1.7.0 on Testing, Phases 20 and 21 built and previewed, the card in 0.5.0 (moved from HANDOFF verbatim after George merged PR #85)

**Current release: 1.6.0, on Stable** (2026-10-25; Testing serial 56,
Stable serial 10). PR #84 merged by George the same day; `main` merged into
`docs` and `next`, `release-1.6.0` and its worktree gone, the routine
clean-up run. Image `image/deploy/2026-10-25-gexis-player-v1.6.0.img`; build
output in `~/projects/gexis-release-out/r1.6.0`. The release's detail is in
the archive (2026-10-25, 1.6.0).

**1.7.0 on Testing, not promoted** (2026-10-27; George: both phases for
testing, Stable later; the notes, shortened at his word, approved by him).
Phases 20 and 21 merged into `next` (2c63fa87; core suite 2751 passed, 48
skipped; the UI builds); tag `v1.7.0` on the notes commit `81dd559d`. Image
`image/deploy/2026-10-27-gexis-player-v1.7.0.img`, built from the tag in
`~/projects/gexis-player-r170` (944 s; `verify-image.sh` 129 checks passed;
the skins check clean); parts `ours-db936235e357`, `rpi-668ab304bc41`
(Chromium 156, new), `skins-67e037cab00f`, `debian-2e90e264cb7d`; build
output `~/projects/gexis-release-out/r1.7.0`. Testing serial 57 read back,
good signature; Stable still 1.6.0, serial 10. gexis-core and gexis-player
`1.7.0`, gexis-ui `1.6.0+git74.913b105` (the preview's build). sofapi has
the release's core and player (core restarted 18:00, no warnings). **R2D2's
`/` was full** (80 MB): Docker's containerd store keeps images there, not
in `/home/docker`, and pi-gen rebuilds its 1.16 GB build image every time;
the first image build failed on it. George chose removing the two
Squeezelite test images; with the dangling images pruned, 1.9 GB free after
the build. **PR #85 merged by George the same day**: `main` merged into
`docs` and `next`, `release-1.7.0` and `fix-backup-test` and their worktrees
gone, the routine clean-up run. **After it** (George): the remote's background inside the column
on a laptop (5596698e on `ph-phone-controls`, `next` merged in; on sofapi
since 18:21 - ui and player `1.7.0+git5.5596698`, its core `1.7.0` built
on the branch byte for byte the release's); the Harmony Hub ideas (an IR
receiver, a Bluetooth remote) drafted for the wiki's Should list, shown to
him, not pushed; the Home Assistant card started (D-pad only, the
equaliser's switch and setting; the registration fix and a version bump,
asked for through his dashboard session) - **built** on the integration's
`card-remote` (1f65d82, **released as 0.5.0** at George's word; tests 48 passed, checks green;
ADR-0163 *Built*; mocked-entity harness `~/projects/scratch/hacard`, `run.sh`;
the throwaway Home Assistant stopped again); the player's manual, FAQ and
README describe 0.5.0.
**Next:** George's word on Stable; the Harmony ideas for the wiki (drafted,
not pushed); the remote's laptop background into `next` after his look.

**Phase 20, the equaliser, on sofapi as a preview** (2026-10-26).
George, 2026-10-25: the three settings confirmed (ADR-0022), the design
handed over (`design/source/20`, look 3a), implement with the decisions left
to Claude recorded and shown to him, measure through a card after. Branch
`ph-equaliser` in `~/projects/gexis-player-ph-equaliser`, pushed:
go-librespot 0.10.5 and Beszel 0.21.1 (for this preview); the core
(`equaliser.py`, `eq_engine.py`, `eq_control.py`, `outputs.render(eq=True)`,
the routes, `equaliser` on `/state`, the Settings row); `gexis-camilladsp`
4.1.3 and `gexis-equaliser.service`, `snd-aloop` at boot; the UI
(`ui/src/screens/eq/`, the drawer, the bar's tray, the phone's mini
player); the documents. **George's try, 2026-10-26:** C1-C16 confirmed; D3
amended - the volume gives the lowering back, with the gentler top
(`volume.GiveBack`, only between the level and the control; the engine
gives it back on the quiet side of a change); no visualiser with the
equaliser on - Spotify's float, which the meter's 16-bit view cannot read
(Finding 138, *The meter and float*; lesson 82), mended by `output` taking
integers only; C17 (the note's wording) and C18 (a change is a short dip)
confirmed the same day. Core suite 2738 passed, 48 skipped; the note checked
from mocked data on every surface (`~/projects/scratch/eq-m2`:
`note_shots.py`, with eq-m1's `eq_layout.py`; the silent meter test
`meter_test.sh`). **On sofapi since 2026-10-26 10:50**, the equaliser off
as George left it: core `1.6.0+git18.09b35e4`, ui `1.6.0+git19.f3c8a9f`,
player `1.6.0+git20.8b3b945` (dry run first: 3 upgraded, nothing removed;
core and kiosk restarted, the panel on `index-0Jj3Qt9V.js`); system
`1.6.0+git13.6186a94`, camilladsp `4.1.3-1`, go-librespot `0.10.5-2`,
Beszel `0.21.1` from the first preview. **Not yet on the device:** the
give-back and the integer-only `output` with the equaliser on (switching it
on is George's setting to change: ask, or read back after he does). **Next:**
the measurement through sofapi's card (it plays through the amplifier: at a
time George picks), with the give-back's checks (ADR-0162 *Not yet done*);
the manual's drawer picture retaken with the demo library.

**Phase 21, the phone remote, being built** (2026-10-26; George: while he
tries Phase 20, two phases open). Branch `ph-phone-controls` in
`~/projects/gexis-player-ph-phone-controls`, from `ph-equaliser` with `next`
merged in. The design `design/source/21` (on `docs`; its Settings copy is
the repository's, as the bundle's had LAN addresses, and the bundle's
shared README was older than ours, so only its Phase 21 parts were taken).
[ADR-0164](docs/decisions/0164-the-phone-remote.md) accepted: George's
answers (both pads as drawn, the touchpad sending steps, so the pointer
leaves the phone; touch sizes as drawn; repeat cycles; the Home Assistant
card follows); Claude's C1-C14 for his confirmation (C12: Pointer speed and
style retired, ADR-0022, only once he confirms). **Built the same day**
(ADR-0164, *Built*), pushed: core suite 2745 passed, 48 skipped; checked from
mocked data against the design (`~/projects/scratch/ph21`: `remote_layout.py`
in `gexis-layout-core:1`, its `demo` flag for the manual's pictures from
the demo library; `remote_shots.py`, `variant_shot.py`, `typing_shot.py`
with `fake_panel.py`, in `gexis-layout:1`, on a `gexis-layout` network).
**On sofapi as a preview since 2026-10-26 21:19** (George asked for it;
sofapi idle; dry run first: 3 upgraded, nothing removed): core
`1.6.0+git50.18da13b`, ui `1.6.0+git49.b740c16`, player
`1.6.0+git50.18da13b` - Phase 20's too, the branch being built on it; the
other packages as Phase 20's preview left them (copied from its
`packaging/out` for the player's pins). Core and kiosk restarted, the panel
on `index-BhU4fWJL.js`, `/tmp/pv` removed. **George, the same evening:
Claude Design got the remote wrong.** **The second design came on
2026-10-27** (`Phone Remote v3`, imported on `docs`; v2 deleted, the
Settings copy still the repository's): the Trackpad drives the panel's
pointer again (ADR-0121's gestures, nothing drawn on the phone), the D-pad
the ring, no typing sheet, no shuffle or repeat on the phone, Fixed volume
as the panel's locked row with mute. ADR-0164 revised; George's answers the
same day: mute with Fixed volume where the output has a control
([ADR-0165](docs/decisions/0165-mute-with-fixed-output.md), the panel's
fixed rows too), the touch area giving way on phones under 780 px before
the page scrolls, the strips following the finger. Claude's C1-C13 for his
confirmation (C12 now keeps Pointer speed and style: nothing for ADR-0022);
**all confirmed by George the same day**.
**Rebuilt the same day** (ADR-0164, *Built (2026-10-27)*), pushed: core
suite 2751 passed, 48 skipped; checked from mocked data against the board
(`~/projects/scratch/ph21`: `run2.sh` / `batch2.sh` with `remote_shots2.py`
and `fake_panel2.py`, `run_manual2.sh` for the manual's pictures from the
demo library). **On sofapi as a preview since 2026-10-27 12:44** (sofapi
stopped; dry run first: 3 upgraded, nothing removed): core
`1.6.0+git60.3c5147e`, ui `1.6.0+git62.8367bb5`, player
`1.6.0+git63.6990a1d`; core and kiosk restarted, the panel on
`index-BfuMrj2Q.js`, no errors in the core's journal, `/tmp/pv` removed. The
first build's three debs are in `~/projects/scratch/ph21/first-build-debs`.
**George's findings the same day** (the EQ sheet to close with a swipe down;
Settings to show the remote's background) fixed on `ph-phone-controls`
(105f9bf4 UI, 48d64a91 docs and the manual's Settings picture), checked from
mocked data (`remote_shots2.py` modes `settings`, `swipe`; a `brightart`
flag for the contrast check), pushed; **on sofapi since 14:22** (stopped;
dry run: 2 upgraded, nothing removed): ui `1.6.0+git67.105f9bf`, player
`1.6.0+git68.48d64a9`, core unchanged; core and kiosk restarted, the panel on
`index-Bx9oVtwP.js`, no warnings, `/tmp/pv` removed; the rebuild's ui and
player debs in `~/projects/scratch/ph21/second-build-debs`. **George's next
two findings, the same afternoon**, his answers asked: the remote fills a
phone up to 480 px wide (C10 amended; his phone's browser is 427 px, and
the 412 px column left 7 px strips no dimming reached), and the touch area's
buttons (OK included) and both switches take the quick actions' ground
(the remote's `--remote-control-*` tokens dropped). 5c8235b9 UI, 6dcdeb93
docs (the four phone pictures retaken); checked from mocked data at 427,
412 and 800 wide (`remote_shots2.py` mode `edges`). **On sofapi since
14:57** while it played (George agreed; no restarts, the UI served from
disk): ui `1.6.0+git69.5c8235b`, player `1.6.0+git70.6dcdeb9`; the previous
pair in `~/projects/scratch/ph21/findings1-debs`. **George, the same
afternoon**: Settings' grey text over a bright cover kept as it is; the
wiki's Roadmap (Phase 21 under Now) pushed with his OK; **the EQ sheet's
switch without the box round it** (9fbbebf5, the manual's EQ picture
retaken; checked from mocked data at 427 and 360, `remote_shots2.py` mode
`eqpower`). **On sofapi since 15:55** (stopped; dry run: 2 upgraded,
nothing removed; no restarts): ui and player `1.6.0+git71.9fbbebf`; the
previous pair in `~/projects/scratch/ph21/findings2-debs`. Asked: whether
the panel's volume drawer, whose switch has the same box (Phase 20's
`EqQuick`), follows. **Then Settings, all of it, on the modals' solid grey**
(George; asked, the whole screen while it shows): `flat` on `Settings` and
`Equaliser`, a `--bg-panel` layer in `PhoneRemote` (0f1783cf, the manual's
Settings picture retaken; checked from mocked data at 427 and 800,
`remote_shots2.py` mode `flat`). **On sofapi since 16:15** (stopped; dry
run: 2 upgraded, nothing removed; no restarts): ui and player
`1.6.0+git72.0f1783c`; the previous pair in
`~/projects/scratch/ph21/findings3-debs`. **George's answers then**: the
panel's volume drawer loses its switch's box too (e5d09001 on
`ph-equaliser`, merged into `ph-phone-controls`; checked from mocked data,
the drawer Variable and Fixed, the bar's tray unchanged); a Settings
chooser's dimming stays below the top bar. **On sofapi since 16:37** (stopped;
dry run: 2 upgraded, nothing removed; the kiosk restarted for the panel,
no warnings): ui `1.6.0+git74.913b105`, player `1.6.0+git89.7f1b297`; the
previous pair in `~/projects/scratch/ph21/findings4-debs`. **The flaky
backup test fixed** on `fix-backup-test` (81415912: the upload test
compares the bytes it wrote; on Python 3.13, CI's, `gzip.compress` stamps
the second, so two calls a second apart differ; reproduced in
`python:3.13-slim` with a ticking clock, the old test failing and the new
passing), checks passed, merged into `next` (28c3f319) and `next` into
`ph-phone-controls`; its worktree `~/projects/gexis-player-fix-backup-test`
stays until the branch reaches `main` (ROUTINE-CLEANUP).
Rolling sofapi back to Phase 20's preview (core git18, ui git19, player
git20, in `ph-equaliser`'s `packaging/out`) only if George asks. Next:
George's look on sofapi, then the Home Assistant card (and its media player
reading `fixed_mute`).

## 2026-10-28: Phase 22 designed, built and previewed (previews 4-13), 1.8.0 on Testing (moved from HANDOFF verbatim after George merged PR #87)

**Current release: 1.7.0 on Stable, 1.8.0 on Testing (2026-10-28, below)** (promoted 2026-10-27 at George's
word: Stable serial 11, Testing serial 57, both read back with good
signatures; r1.7.0 is GitHub's latest; the public `gexis-player.img.xz`
through `releases/latest/download` passes its checksum and signature and
decompresses to the checked image). 1.7.0 carries Phases 20 and 21 (the
equaliser, the phone remote, mute with Fixed volume); PR #85 merged by George
the same day. README's current release: PR #86, merged by George the same day; `main`
merged into `docs` and `next`, its branch and worktree gone. Image
`image/deploy/2026-10-27-gexis-player-v1.7.0.img`; build output
`~/projects/gexis-release-out/r1.7.0`. The release's detail is in the
archive (2026-10-27, 1.7.0).

**Now: Phase 22, multiroom for every source** (`ph-multiroom`, worktree
`~/projects/gexis-player-ph-multiroom`; started 2026-10-27, designed and
built 2026-10-28). [ADR-0166](docs/decisions/0166-multiroom-for-every-source.md):
George's decisions 1-10 (10, 2026-10-28: Lyrion's syncs are Gexis groups),
C1-C6 confirmed, D1 as Finding 139 found it, the design `design/source/22/`
(picks 1a, 2a, 3a), and Claude's build decisions B1-B13, confirmed by
George the same day. Built: core (`group.py`, `multiroom.py`,
`snapcast.py`, the grouped chain in `outputs.py`, Lyrion's sync in the LMS
adapter, the `/group` routes), the UI on the phone, the panel and the bars,
the manual's section 6, the FAQ, the technical guide, README, the plugin
manual. **Preview 13** (core `1.7.0+git57.0f7eda3`, ui and player
`git58.1ae1e2c`, system `git38.d9a696d`, Debian's `snapserver` and
`snapclient` 0.31.0-1 installed from the downloaded files) on sofapi, the
bar, guestpi and bedroompi, the branch's head. George's findings so far,
each fixed: a group of sofapi and the bar did not play (preview 5,
`e476a4e`: the equaliser's watch held the first loopback, so the group's
card was never made and the renderers stayed stopped); the *All* slider
jumped back with the members at different levels (preview 6, B13); Spotify
cast to the leader after Lyrion played on the bar alone (preview 7: the
leader's client, stopped for Lyrion's sync, was not started again); and no
slider took a touchpad's sideways scroll - now every slider does (preview
8, ADR-0121 amended, Claude's S1-S3 confirmed by George); and the lead's
mute seemed not to work at the first tap (preview 9: the phone, back from
sleep, still held a socket sofapi had closed, so the mutes were done but
never shown - a page back after more than 5 s opens a fresh one); and the
bar silent after a cast to sofapi (preview 10: the half-minute round
rewrote its chain when sofapi missed a round, and the client stopped for
the rewrite was never started again; LESSONS 83); and a cast just after an
undo restarted mid-start (preview 11: alone only once nothing holds the
device, B3 amended, confirmed by George); and every Bluetooth stream
silent on sofapi after it left a group (preview 12: an idle renderer keeps
the ALSA configuration it read first, so bluealsa-aplay went on writing
into the group's loopback; the idle renderers now restart on a rewrite,
proven on guestpi and bedroompi; B2 amended, confirmed by George;
LESSONS 84 - the silence was first put down to the phone app, wrongly);
and, after George's test of the rest (Fixed, the equaliser and four
players in a group, the leader rebooted - all fine): Lyrion playing in the
leader's sync no longer stopped on joining (a Lyrion-app sync paused
itself), the level after a mute the renderer's own again, the equaliser's
switch moving at once (preview 13). **1.8.0 on Testing** (George,
2026-10-28; the notes approved by him): `ph-multiroom` merged into `next`
(6ec5070e; core 2800 passed, the UI builds); tag `v1.8.0` on the notes
commit `6a9d1a44`; image `image/deploy/2026-10-28-gexis-player-v1.8.0.img`,
built from the tag in `~/projects/gexis-player-r180` (993 s, its pi-gen
submodule initialised there first; `verify-image.sh` 134 checks passed);
build output `~/projects/gexis-release-out/r1.8.0` (new: gexis-core and
gexis-player 1.8.0, gexis-ui `1.7.0+git58.1ae1e2c`, gexis-system
`1.7.0+git38.d9a696d`, Debian's snapserver and snapclient 0.31.0-1);
Testing serial 58 read back, good signature; Stable still 1.7.0, serial 11.
**PR #87** (`release-1.8.0` into `main`) open for George to merge. The four
test players run preview 13 (the release's packages but the core, which
differs only by the notes). R2D2's `/` touched 213 MB free while pi-gen
rebuilt its image, 826 MB after. Still open: the 192 kHz measurement session,
the Home Assistant integration's release, back and forth between Lyrion-app
grouping and the player's.
After that fix, one phone app over Bluetooth still delivered silence -
recorded straight from BlueALSA, every sample zero, where another app read
-1.2 dBFS peak. It was silent on the phone's own speaker too: a session left
open when an uploaded test renderer was killed had broken the app; signed in
again, it played over Bluetooth and by casting (George, 2026-10-28). The plugin guide and
contract carry what an uploaded test renderer taught (leave a cast session
before letting go; read the device name as systemd's form). The leader fix
is checked by a test only: George's cast is the device check. The integration's join and unjoin: its `multiroom` branch
(`9744bb3`), for its release after the player's. **Open:** the measurement
with George (the delay, the rooms by ear, an hour without a dropout, the
cost with the equaliser and the visualiser, the gaps); Lyrion's half on a
test server waits for George - the test players cannot reach the Lyrion in
Docker here (gexis-test-lms) through R2D2's firewall, and a reverse SSH
tunnel was refused by the session's safety check. **To put back:** guestpi's
and bedroompi's `lms_server` point at that unreachable test server
(originals in `~/projects/scratch/ph22/restore/`), and the container
`gexis-test-lms` (Lyrion 9.1.2, on `/`) goes before the next image build.
The wiki Roadmap shows Phases 20 and 21 done and the Harmony Hub ideas
(pushed 2026-10-27 with his OK).


**Phases 20 (the equaliser) and 21 (the phone remote) closed 2026-10-27**
(George, with 1.7.0's promotion; `docs/DEVELOPMENT.md` has what each
criterion rests on). `ph-equaliser` is gone (in `main`). The remote's laptop
background (5596698e) was merged into `next` after 1.7.0 (222edb08), so
`ph-phone-controls` and its worktree stay until the next release takes it to
`main` (ROUTINE-CLEANUP). Left from Phase 20: the measurement through a card
(to-do `eq-measure`, at a time George picks). Mocked-data checks:
`~/projects/scratch/ph21` (`run2.sh`, `remote_shots2.py`, `run_manual2.sh`)
and `~/projects/scratch/hacard` (`run.sh`, the card).

## 2026-10-28 (evening): 1.9.0 on Testing - blocks moved by the routine clean-up

**Phase 22, multiroom for every source**, in 1.8.0 on Testing.
[ADR-0166](docs/decisions/0166-multiroom-for-every-source.md): George's
decisions 1-10, C1-C6, the design `design/source/22/`, Claude's build
decisions B1-B13, B2 and B3 amended - all confirmed by George. His tests
passed: joining and undoing from the phone, the panel and the bars; every
source in a group; Fixed, the equaliser and four players in one group; the
leader rebooted; Lyrion's half (after the sync fix of preview 13).
**Open:** the measurement session (ADR-0166 *Measured before it is called
done*; at 192 kHz the bar lost sync over Wi-Fi - whether to cap a group's
rate is decided with the figures); the Home Assistant integration's join and
unjoin (its `multiroom` branch, `9744bb3`), released after the player's;
back and forth between Lyrion-app grouping and the player's. The story of
the build and the previews is in the archive (2026-10-28).

**The players**: sofapi, the bar (ShelvesPi), guestpi and bedroompi on
Phase 22's preview 13 (2026-10-28): 1.8.0's packages but its core, which
differs only by the notes. Each has its own Lyrion server again.

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-10-28, after 1.8.0** (/home 214 -> 226 GB free, / 826 MB -> 1.9 GB).
**Now: Phase 23, AirPlay 2** (`ph-airplay`, started 2026-10-28; George:
a plugin, offered in first use) - **in 1.9.0 on Testing, marked *Limited
testing*** (George: released before it is tried, no Apple device yet).
[ADR-0167](docs/decisions/0167-airplay-2-as-a-plugin.md) accepted: George's
decisions 1-9, off for a player that updates, ADR-0022's row, the Legal and
credits wording. Shairport Sync 5.6.2 and NQPTP 1.2.9 are built by us
(`packaging/shairport-sync`, `packaging/nqptp`: Debian trixie has no AirPlay
2 receiver; their build libraries are installed by the build itself, for
want of space on `/`). The adapter is public, `gcarstoiu/gexis-airplay`
v0.1.0 (local copy `~/projects/gexis-airplay`). **Open:** a test with an
Apple device (to-do `ph23-test`), then T1-T9 put to George and the tag
removed; whatever the test shows is fixed then. Tried without one: the
receiver, NQPTP and plugin up on sofapi and guestpi, announced under the
device name. Upstream's source, read for the ADR, is in
`~/projects/scratch/ph23/upstream`.

From *Things that will bite*, kept elsewhere as rules (LESSONS 10, 38, 54, 55, 66, 77; Claude's memory: dry run as its own step, restart after a preview):

- **Dry-run every install** (`apt-get -s`) and read the removals: a lone UI
  package removes `gexis-player`; build the player meta-package with the rest.
- **Restarting `gexis-core` does not reload the panel**: restart
  `gexis-kiosk`, and confirm the new bundle by hash in the core's log
  (LESSONS 10, 38, 66).
- **`systemctl is-active` does not mean working**: check the symptom (audio,
  `fuser` on the PCM node).

## 2026-10-29: 1.9.0's release block, Phase 23 as Now, and the multiroom preview (moved from HANDOFF verbatim when 1.9.1 was cut)

**Current release: 1.9.0 on Testing, 1.7.0 on Stable** (2026-10-28:
Testing serial 59 read back with a good signature; Stable serial 11). 1.9.0
carries Phase 23 (AirPlay 2, marked *Limited testing*) and the group-latency
fix; PR #88 merged into `main` (2026-10-28). Release worktree
`~/projects/gexis-player-r190`; image
`image/deploy/2026-10-28-gexis-player-v1.9.0.img` (149 checks passed); build
output `~/projects/gexis-release-out/r1.9.0`. 1.8.0's story is in the
archive (2026-10-28). A release worktree needs its pi-gen submodule
initialised before `make image`.
**Now: Phase 23, AirPlay 2** (`ph-airplay`, closed as a branch) - in 1.9.0
on Testing, marked *Limited testing*: released before it is tried, no Apple
device yet (George, 2026-10-28). [ADR-0167](docs/decisions/0167-airplay-2-as-a-plugin.md)
accepted. Shairport Sync 5.6.2 and NQPTP 1.2.9 are built by us
(`packaging/shairport-sync`, `packaging/nqptp`); the adapter is
`gcarstoiu/gexis-airplay` (local copy `~/projects/gexis-airplay`). **Open:**
the test with an Apple device (to-do `ph23-test`), then T1-T9 to George and
the tag removed. The build's story is in the archive (2026-10-28, evening).

**Preview on all four players, for George's tests** (2026-10-28, late):
`1.9.0+git9.484bd6d`, core and player from `group-join-whole` (worktree
`~/projects/gexis-player-join`), into which `fix-lead-on-restart` is merged.
`group-join-whole`: another group is shown as a group and joined whole
(ADR-0166 decision 11, George's option A). `fix-lead-on-restart`: a source
takes the lead only once it plays (ADR-0166 amended; lesson 86) - before,
a member's core restart moved the lead with nothing playing. Seen after the
install: sofapi's restart left the lead with the bar. The lead is on the bar
since the earlier restart; music played on sofapi takes it back. Once
George's tests pass, both branches into `next`, then a release.

## 2026-10-31: 1.9.1's release block, Phase 24 built, tested and released, Phases 22-23 and the players (moved from HANDOFF verbatim after George merged PR #90)

**Current release: 1.9.1 on Testing, 1.7.0 on Stable** (2026-10-29:
Testing serial 60 read back with a good signature; Stable serial 11). 1.9.1
carries the two multiroom changes previewed on 2026-10-28: another group
shown and joined whole, and a source leads once it plays. PR #89 merged by
George (2026-10-29). Image `image/deploy/2026-10-29-gexis-player-v1.9.1.img`
(149 checks passed); build output `~/projects/gexis-release-out/r1.9.1`. A
release worktree needs its pi-gen submodule initialised before `make
image`.
**Before the next Stable promotion, remind George** (his request,
2026-10-28; to-do `ph22-eq-check`): a group heard in sync with the
equaliser on at one player only. 1.8.0 plays such a player about 46 ms late
(lesson 85); the fix, `c913bdc6`, is in 1.9.0 and 1.9.1 (not yet heard).
**Stable waits for the catalogue's release** (George, 2026-10-29): the
promotion comes after it, heard then, in one session with the two
measurements (to-dos `ph22-measure`, `eq-measure`).
**R2D2's `/` fills up**: Docker's containerd store keeps images on `/`, not
in `/home/docker`, and pi-gen rebuilds its 1.16 GB build image on every
image build, about 1.7 GB at a build's peak; check `df -h /` before one
(4.1 GB free on 2026-10-29, after the clean-up).
**Now: Phase 24, the plugin catalogue** (`ph-plugin-catalogue`), brought
forward with themes (25) before room correction (now 26 and 27), which still
cannot be auditioned (George, 2026-10-29).
[ADR-0168](docs/decisions/0168-a-plugin-catalogue.md) accepted the same day
(George's seven answers, each as recommended; no setting). Plan step 1
done: `gcarstoiu/gexis-plugins` public, GPL-3.0-or-later (local copy
`~/projects/gexis-plugins`; ADR-0168, *Built*); its main has a ruleset
(pull requests, the listing check required; the admin merges a tools change
past it). Steps 2 and 3, the core and the screens, built on
`ph-plugin-catalogue` (worktree
`~/projects/gexis-player-ph-plugin-catalogue`), checked from mocked data
(`~/projects/scratch/ph24`: `run.sh` with `catalogue_layout.py` and
`shots.py`), not yet on a player. George confirmed or changed their choices
the same evening (ADR-0168, *Confirmed and changed*): the notice before a
first install only, and a restore all in one go - both built. **The
catalogue key exists** (ADR-0168, *The catalogue key*): R2D2 keeps the
subkey in `~/projects/gexis-catalogue-key`; the master and revocation
certificate wait in `~/projects/gexis-catalogue-key-for-george` until
George has them, then that folder is deleted. **Step 4 done** (2026-10-30;
ADR-0168, *The first listing on a test player*): the samples
(`gcarstoiu/gexis-sample-plugins`, local copy
`~/projects/gexis-sample-plugins`) installed, updated, restored, withdrawn
and blocked on sofapi; `gexis-plugins` #1-#9 merged; **serial 4 published**
(both samples withdrawn; `tools/publish.sh`,
`GEXIS_CATALOGUE_GNUPGHOME=~/projects/gexis-catalogue-key`). The signature
is now `catalogue-<serial>.json.sig` (George, after GitHub's cache paired a
catalogue with the previous signature). The ADR's three measurements done.
Step 5 done the same day (the manual, the FAQ, *Writing a plugin*, the
README, the technical guide, on the phase branch). **The phase grew the
same evening** (George; ADR-0168, *Changed*): one store for every plugin
(option B of the mock-ups, a Claude Design canvas *Plugins: one look or one
store*), and declared permissions with a CEC plugin as the first to use
them, both before 1.10.0. Mock-ups approved; ADR-0169 (the store) and ADR-0170
(permissions `cec`, `gpio`, `usb`; a CEC plugin first) accepted the same
day. The loopback fix (`fix-panel-loopback`, merged into the
phase branch), the permissions and the store were built the same evening
and tried on sofapi, in that evening's preview (`1.9.1+git46.d41c73e`;
core, UI, system, player; replaced 2026-10-31, below). Pushed (George): both branches; `gexis-plugins` #10
(a version's permissions, an entry's area) and #11 (`tools/player-ref` at
the phase's `1e26c75e`, whose upload check knows permissions). CEC (ADR-0170, *CEC on a test player*):
sofapi's second HDMI port goes to a receiver feeding a TV; the bus, waking the
TV and taking the input shown; the plugin `tv-remote` 0.1.0 written
(`~/projects/gexis-tv-remote`, local) and running on sofapi. George's key
test (2026-10-31, ADR-0170): Back did nothing, Exit worked as Back; 0.1.1
(local, committed, not pushed; on sofapi since 10:38) tries its hello again
and logs a key it does not use. Next: Back again with 0.1.1, and the receiver's own remote, then the
plugin's public repository and listing (asked first).
**Found in George's test, 2026-10-31, fixed apart** (branches from `next`,
worktrees `~/projects/gexis-player-<branch>`, committed, not pushed; merged
into the phase branch locally, so they ship with 1.10.0 - George, the same
day; sofapi runs that preview, core `1.9.1+git54.c9e52ad`, UI and player
`1.9.1+git58.b2aa8e1`): `fix-group-lead` - a member's new source
was stopped before it played, so no member led since 1.9.1 (ADR-0166, *Fixed
2026-10-31*; lesson 87); `fix-group-list` - after *Undo group* the lists
showed the other player's old group with this player in it, *Not reachable*;
`fix-lyrics-wrap` - the Track tab's three lyric lines wrote over each other
when the current one wrapped (the manual's sentence changed with it).
**Found in George's TV-remote test the same afternoon, fixed apart** (the
same way: from `next`, committed, not pushed, merged into the phase branch
locally for 1.10.0; George's four decisions in ADR-0161, *Changed after
George's test with a TV remote*): `fix-dpad-reach` - the equaliser's switch
reached, a long biography read through, a slider's ring round its knob with
no arrows, no stop on the queue's hidden Remove, the A-Z letter lit instead
of the ring, Right on a queue row shows Remove (the manual and the technical
guide with it); `fix-album-title` - the title stops at three lines and the
cover gives way, so *Add to queue* stays above the mini player;
`fix-visualiser-size` - the visualiser's window back at the screen's size on
each show, after the TV's output came back at 640 x 480 (ADR-0147, *Amended
2026-10-31*; only a real drop shows it works). Lesson 88. Their preview is
built (core, system and player `1.9.1+git68.87294a6`, UI `1.9.1+git66.1e0411e`),
on sofapi since 17:57 (George's OK; dry run clean, core, kiosk and
visualiser restarted). Seen then: a visualiser stopped while it was still
starting ignored the stop for 90 s and was killed - the kiosk's restart had
already restarted it.
**George's second test the same evening**: CEC works; the ring was too thick
and lay over the Popular rows' numbers and lengths; the visualiser's first
press after a drop showed nothing (the core looked for the window as the
driver resized it, and restarted it). Fixed on the same branches (ADR-0161
25-26, ADR-0147): a 3 px band, a ring outside a row rather than over its
text (checked on every mocked screen at four sizes), and a show that asks
again before restarting. Second preview built (core `1.9.1+git72.04b0e1d`,
UI `1.9.1+git74.8426a20`, player `1.9.1+git76.fdc800e`), not yet installed.
Next, as George asked: the release (1.10.0), the plugin's repository and
listing, Stable.
The samples left `tools/`
for that repository. The wiki Roadmap shows the new order (pushed
2026-10-29 with George's OK).
**Found in step 3, fixed apart**: on a phone the confirm, its progress card
and the update dialog sat half off the screen (since 1.7.0); branch
`fix-remote-dialogs` (worktree `~/projects/gexis-player-fix-remote-dialogs`),
merged into the phase branch, into `next` after George's test. **sofapi
runs the phase's preview** (`1.9.1+git26.81918c4` core and player,
`1.9.1+git25.1b14a2e` UI; files in `~/gexis-pc`), which carries the fix:
George's phone test of the dialogs can be done there.
**`fix-vite`** (worktree `~/projects/gexis-player-fix-vite`): Vite 8.3.3
for the Dependabot alerts on its development server (George; six open on
2026-10-31, all Vite 8.3.0-8.3.2, all fixed by 8.3.3); the built
UI compared with 8.3.0's, the same mocked screens pixel for pixel; into
`next` with the next release.

**Phase 23, AirPlay 2** (`ph-airplay`), in 1.9.0 and 1.9.1 on Testing,
marked *Limited testing* (no Apple device yet).
[ADR-0167](docs/decisions/0167-airplay-2-as-a-plugin.md) accepted; the
adapter is `gcarstoiu/gexis-airplay` (local copy `~/projects/gexis-airplay`).
**Open:** the test with an Apple device (to-do `ph23-test`), then T1-T9 to
George and the tag removed.

**Phase 22, multiroom for every source**, in 1.8.0 to 1.9.1 on Testing;
[ADR-0166](docs/decisions/0166-multiroom-for-every-source.md) all confirmed
by George (D7 amended 2026-10-28: a player with the equaliser on plays
earlier by CamillaDSP's hold, fixed in 1.9.0, not yet heard; decision 11 and
the lead taken only on play, in 1.9.1). **Open:** the
check by ear before the next Stable promotion (above); the measurement
session (at 192 kHz the bar lost sync over Wi-Fi; a card's own delay, USB or
optical, is measured there too); the Home Assistant integration's join and
unjoin (its `multiroom` branch, `9744bb3`), released after the player's;
back and forth between Lyrion-app grouping and the player's. The tests and
the build's story are in the archive (2026-10-28).

**The players** (2026-10-29): all four on 1.9.1 through their updaters, on
Testing (sofapi moved from Stable to Testing for it, George), dpkg clean;
sofapi since 2026-10-30 on the phase's preview (above), no catalogue
plugins installed, DevTools off; `~/gexis-pd` removed. sofapi and the bar grouped;
AirPlay on at sofapi and guestpi. Each has its own Lyrion server. The old
preview folders are gone (of those named, only `gexis-lead` and `gexis-pj`
were still there, on sofapi and the bar).


## From HANDOFF, 2026-11-02 (1.11.0 on Testing; Phases 25 and 26 in progress)

**1.11.0 on Testing** (2026-11-01, serial 62, read back with a good
signature): Phase 25, themes, with the idle screen keeping today's look and
the FAQ's Roon over AirPlay; notes approved by George. PR #91 open for George
to merge; Stable still 1.10.0 until George promotes. Image
`image/deploy/2026-11-01-gexis-player-v1.11.0.img` (152 checks passed); build
output `~/projects/gexis-release-out/r1.11.0`; worktree
`~/projects/gexis-player-r1.11.0`.

**Now: Phase 25, themes** (`ph-themes`, worktree
`~/projects/gexis-player-themes`, pushed up to the ADR; local since), started
2026-11-01. [ADR-0171](docs/decisions/0171-themes.md) accepted (George: six
themes built in, one per player, the row in Display with Deep Teal the
default). **Built, not yet on a player**: the design's rule as
`ui/src/lib/themeRule.js`, `ui/scripts/themes.mjs` writing `themes.css`
(checked against the design by the build); today's colours and corners
through tokens - Deep Teal pixel-identical on 101 mocked screens (panel at
the 10", 7" and TV sizes, bar, phone); the monos from fontsource; a core test
against new literals. The harness: `~/projects/scratch/ph25/` (`run.sh`,
`capture.py`, `compare.py`; `THEME`, `COVER`, `EQ` for the mocked core; do
not edit `run.sh` while a capture runs). The equaliser stays as the rule
gives it on the light themes, and the idle screen keeps today's look
(George, 2026-11-01). **Open**: a preview on
sofapi, after George's OK; `gen_personalise.py` out of step since Phase 23
(the first-use page's header says so).

**Also now: Phase 26, Roon** (`ph-roon`, worktree
`~/projects/gexis-player-roon`), started 2026-11-01 (George).
[ADR-0172](docs/decisions/0172-roon.md) accepted: Roon Bridge as a plugin
(fetched on switch-on, Roon's own updates, a user of its own), through a
third `snd-aloop` card into `pcm.output`, Now Playing by Roon's extension API.
Roon over AirPlay already plays since 1.10.0 (classic AirPlay; Roon's
*Compatibility mode*; FAQ on `fix-roon-airplay`).



## From HANDOFF, 2026-11-02 (after 1.12.0's merge: Stable 1.10.0's detail, Phase 24, the players)

**Stable: 1.10.0** (2026-10-31: Testing
serial 61, Stable serial 12, each read back with a good signature; the image
downloaded through the README's link, its checksum matching). PR #90 merged
by George (2026-11-01). 1.10.0 carries Phase 24 (the plugin catalogue, one
store for every plugin, plugins that ask for more), the fixes from George's
two tests on 2026-10-31, the phone dialogs' fix and Vite 8.3.3. Image
`image/deploy/2026-10-31-gexis-player-v1.10.0.img` (152 checks passed);
build output `~/projects/gexis-release-out/r1.10.0`. Stable was promoted
without the two measurements (George; to-dos `ph22-measure`, `eq-measure`).
**R2D2's `/` fills up**: Docker's containerd store keeps images on `/`, not
in `/home/docker`, and pi-gen rebuilds its 1.16 GB build image on every
image build, about 1.7 GB at a build's peak; check `df -h /` before one
(4.7 GB free on 2026-11-01, after the clean-up).

**Phase 24, the plugin catalogue, closed 2026-10-31** with 1.10.0
(`docs/DEVELOPMENT.md`; its story is in the archive). The catalogue is
`gcarstoiu/gexis-plugins` (local copy `~/projects/gexis-plugins`; published
with `tools/publish.sh` and
`GEXIS_CATALOGUE_GNUPGHOME=~/projects/gexis-catalogue-key`), at serial 5:
TV remote (HDMI-CEC) 0.1.1 listed (#12), its source public at
`gcarstoiu/gexis-tv-remote` (local copy `~/projects/gexis-tv-remote`;
ADR-0170, *Published and listed*); the samples
(`gcarstoiu/gexis-sample-plugins`) withdrawn. The catalogue key's master
and revocation certificate still wait in
`~/projects/gexis-catalogue-key-for-george` until George has them, then
that folder is deleted. **Not yet seen on a player:** the visualiser's
window put back after a real drop of the TV's output (ADR-0147, *Amended
2026-10-31*); the store on a bar; a new player's setup writing its plugin
record, and Remove with *Keep* off for one of ours (ADR-0169). George's
phone test of the dialogs is still owed (to-do `fix-remote-dialogs-test`).
The mocked-screen checks (`~/projects/scratch/dpad`, `~/projects/scratch/ph24`)
build from `~/projects/gexis-player-next` unless `WT` names another worktree.

**The players** (2026-11-01): sofapi on the themes preview (core
`1.10.0+git9.da56e56`, UI and player `1.10.0+git12.a36666b`, from
`ph-themes`: the idle screen keeping today's look, George) with
`tv-remote` 0.1.1, DevTools off, its preview packages in `~/gexis-pc`; the
other three on 1.9.1 through their updaters (2026-10-29); all four on
Testing, where 1.10.0 is offered. sofapi and the bar grouped; AirPlay on at
sofapi and guestpi. Each has its own Lyrion server.

**Phase 22, multiroom for every source**, in every release since 1.8.0 and
on Stable with 1.10.0;
[ADR-0166](docs/decisions/0166-multiroom-for-every-source.md) all confirmed
by George; he found the group in sync before the promotion (2026-10-31).
**Open:** the measurement session (at 192 kHz the bar lost sync over Wi-Fi;
a card's own delay, USB or optical, is measured there too); the Home
Assistant integration's join and unjoin (its `multiroom` branch,
`9744bb3`), released after the player's; back and forth between Lyrion-app
grouping and the player's. The tests and the build's story are in the
archive (2026-10-28).

**The Home Assistant integration** (Phase 19, closed 2026-10-25):
`gcarstoiu/gexis-player-homeassistant` at 0.5.0 (2026-10-27: the card as the
phone remote, the equaliser's switch and setting, seeking, Fixed mute, the
app's registration fix; local copy
`~/projects/gexis-player-homeassistant`, tests on `~/projects/ha-venv`; a
Home Assistant 2026.10.3 in Docker, `~/projects/scratch/ha-test`). **HACS's
default list**: hacs/default#12691 (from George's fork `gcarstoiu/default`),
every automated check passed; it waits for HACS's maintainers - do not ask
them for a review (their template).


## From HANDOFF, 2026-11-02 (1.12.0 promoted to Stable)

**1.12.0 on Testing** (2026-11-02, serial 63, read back with a good
signature): Phase 26, Roon, with three fixes (the visualiser's tap and the
updater's stop sending the panel token, ADR-0170 *Two callers missed*; the
row of sources under the library narrowed to fit), built on 1.11.0 (themes,
Phase 25, serial 62). Notes approved by George; PRs #91 and #92 merged
by George (2026-11-02). Image
`image/deploy/2026-11-02-gexis-player-v1.12.0.img` (160 checks passed);
build output `~/projects/gexis-release-out/r1.12.0`. Stable still 1.10.0
until George promotes.

**Stable: 1.10.0** (2026-10-31, Stable serial 12; promoted without the
two measurements, to-dos `ph22-measure`, `eq-measure`); build output
`~/projects/gexis-release-out/r1.10.0`.

## From HANDOFF, 2026-11-03 (1.12.1 merged; Phase 27's branch merged and deleted)

28.36-1. Notes approved by George; signed on R2D2 with `publish.sh --sign`
(`packaging/release/out` linked to `~/projects/gexis-release-out` in
`-next` for it, then removed); every signature read back good. PR #94 for
George to merge; do not push `next` until its checks have finished.

plugin off and on, Roon Bridge's own update. sofapi runs preview packages
from `ph-roon` (in `~/gexis-pc`) and has the reboot marker set; the next
update reboots it once. **In progress:**

1-3), on its branch and worktree `~/projects/gexis-player-github-builds`,
merged into `next` and released in 1.12.1 (2026-11-03). Done (Finding 140):

way. **Left:** a card flashed from 1.12.1's image (criterion 4; sofapi updated
itself to it); a preview by `workflow_dispatch` once #94 is merged; then R2D2's
pi-gen container and build images removed (decision 3).

(2026-10-29). All four on Testing, which offers 1.12.0. sofapi and the bar

editable install): in another worktree run the suite with `PYTHONPATH=src`
from its `core/`, or it tests `next`'s code. **A preview of core needs the
player meta-package too** (it pins core exactly): `packaging/build.sh` with
every component and `player`, after copying the unchanged UI and system
packages from the release's build output (`repos/ours-*`).

**Release build output lives in `~/projects/gexis-release-out`**: in each
release worktree, `ln -s` it to `packaging/release/out` before `build.sh`
(excluded in `.git/info/exclude`). `reuse.py` reuses a published file only
against a local copy, so losing that folder means re-uploading every OS file.

**Stable: 1.12.0** (2026-11-02; Testing serial 63, Stable
serial 13, promoted by George the same day; each read back with a good
signature): Phase 26, Roon, with three fixes (the visualiser's tap and the
updater's stop sending the panel token, ADR-0170 *Two callers missed*; the
row of sources under the library narrowed to fit), built on 1.11.0 (themes,
Phase 25, Testing serial 62; left a pre-release, as 1.9.1 was). Notes
approved by George; PRs #91 and #92 merged by George (2026-11-02). Image
`image/deploy/2026-11-02-gexis-player-v1.12.0.img` (160 checks passed);
build output `~/projects/gexis-release-out/r1.12.0`. The two measurements
are still owed (to-dos `ph22-measure`, `eq-measure`).

**Phases 20 and 21 closed 2026-10-27** (the archive has their state). Left
from Phase 20: the measurement through a card (to-do `eq-measure`, at a time
George picks).

Next, Phase 27 (releases built on GitHub, ADR-0173 accepted), then 28 (room
correction for the bass) and 29-32 in order, each ADR first

## From HANDOFF, 2026-11-03 (1.13.0 on Testing; Phase 29 started)

**Testing: 1.12.1** (2026-11-03, serial 64), the first release built on
GitHub (run 41609042614; ADR-0173, *Built*): the build machinery, squeezelite,
peppyalsa, nqptp and shairport-sync from source archives, `rpi-eeprom`
28.36-1. Notes approved by George; signed on R2D2 with `publish.sh --sign`;
every signature read back good. PR #94 merged by George (2026-11-03), with
#93 (README: 1.12.0 is the current release).

**In progress:** Phase 27, releases built on GitHub
(`ph-github-builds`, added by George 2026-11-02; ADR-0173 accepted, decisions
1-3), released in 1.12.1 (2026-11-03; its branch merged and deleted). Done
(Finding 140): the trial; the `inputs`
mirror (a pre-release, 152 files listed in `packaging/inputs.tsv`, uploaded
from R2D2 with `packaging/inputs.sh publish`); the four cloned sources from
pinned archives (new revisions); earlier releases read from GitHub
(`packaging/release/published.py`); `sign.sh`, `publish.sh --upload` and
`--sign`; `.github/workflows/release.yml`, whose whole chain ran unsigned on
the branch in 19 minutes; 1.12.1 built, uploaded, attested and signed that
way; sofapi updated itself to it. **Left:** a card flashed from 1.12.1's image
(criterion 4, George); then R2D2's pi-gen container and build images removed
(decision 3). Check a
workflow parses before pushing it (`~/projects/ha-venv/bin/python` has PyYAML):
a `: ` in a one-line `run:` failed one push. **Started 2026-11-03:** Phase
28, Plexamp and Beszel as catalogue plugins (`ph-catalogue-plugins`,
ADR-0174 accepted: the plugin downloads Plexamp; players using them carried
over; setup keeps offering Plexamp), on its branch and worktree
`~/projects/gexis-player-catalogue-plugins`. Done: the sandbox gives catalogue
plugins `HOME`, the device name, a renderer's restart allowance, the connected
status and the page link; Beszel out of the release (`gexis-player`
conflicts with its packages) and carried over (`carry_over.py`);
`gcarstoiu/gexis-beszel` v0.21.1-1 public, listed (gexis-plugins #13, #14,
George, admin merge for the tools change), catalogue serial 6. Previewed on
sofapi 2026-11-03 (in `~/preview-ph28`): its agent came back from the catalogue
and reached its hub, the hub's data moved, the `beszel` user deleted - after a
fix: the old agent kept running, as our packages never stopped it on removal;
the carry-over now stops the old unit first. **Plexamp** (2026-11-03):
`gexis-plexamp` out of the release, its store, claim record and fetched
software carried into the plugin's folder; setup's part 2 installs it from
the catalogue (`POST /personalise/install`). `gcarstoiu/gexis-plexamp` v0.5.0
released (the plugin downloads Plexamp from its pin and runs it as its
child); gexis-plugins #15, #16 merged by George; catalogue serial 7.
Previewed on sofapi (`~/preview-ph28c`, branch at `f76baf31`): carried over
claimed, installed from the catalogue, switched on, no second download -
after a fix: systemd mounts the plugin's state folder `noexec`, so Plexamp's
native module failed to load; both sandbox units now set `ExecPaths=` for
it. George played and took it over on sofapi (2026-11-03): back 2.2 s after
the kill, idle, still claimed; at most 165 MB and 40 tasks (ADR-0174).
**Found then:** a backup takes the plugin's whole folder, so Plexamp's
software and its engine's cache (`~/Library/Caches`, 158 MB within the hour)
would go into every backup. Fixed: backups leave a plugin's `.cache` out
(branch `0dfcb857`), gexis-plexamp 0.5.1 keeps both there (gexis-plugins
#17, George; catalogue serial 8); the carry-over moves pi's caches too, and
a reset clears what 1.12.x left in pi's home. On sofapi (`~/preview-ph28d`,
branch at `389574e2`): 0.5.1 started signed in without downloading again; a
backup is 1.07 MB again. The preview's first build failed on a flaky
`| grep -q` under `pipefail` in `inputs.sh` (BUILD-TRAPS); that and three
more like it fixed on the branch. **Owed:** Plexamp played once on 0.5.1
(its engine's cache now through a link); George's look at the Plugins page;
then, agreed with George: a card from 1.12.1's image
(`image/deploy/2026-11-03-gexis-player-v1.12.1.img.xz`, also Phase 27's
flash), set up without Plexamp or Beszel, updated to the preview (nothing
installed, *Add plugins* lists them), then reset to factory settings for
first use offering Plexamp from the catalogue. Then 29, room correction for
the bass.

## From HANDOFF, 2026-11-04 (1.13.0's release PR merged; Phase 28's branch merged and deleted)

**Phases 25 (themes) and 26 (Roon) closed 2026-11-02** (George: satisfied
with Roon, nothing more measured; one release with everything). Roon's
plugin is `gcarstoiu/gexis-roon` (local `~/projects/gexis-roon`), 0.2.1
released with its asset and pinned in `packaging/roon/pins.sh`; Roon's
extension through Debian's `python3-roonapi`. **Left open** (ADR-0172,
*Built*): Roon took the output back eight seconds after Lyrion took it, the
cause not established (0.2.1 logs the pause's answer and the loopback's
states); not measured: bit-perfect, rates above 44.1 kHz, a group, the
plugin off and on, Roon Bridge's own update.

Closed: 0-21 and 24-26 (13 with letters a-f). Phases are numbered
consecutively without letters, each with a stable ID (George, 2026-10-13);
20 (the equaliser) and 21 (the phone remote) closed 2026-10-27 with 1.7.0,
24 (the plugin catalogue) 2026-10-31 with 1.10.0, 25 (themes) and 26
(Roon) 2026-11-02 with 1.11.0 and 1.12.0; 22 (multiroom) and 23 (AirPlay 2,
limited testing) on Stable with work open; 27 (releases built on GitHub)
in 1.12.1, a card still to flash; 28 (Plexamp and Beszel to the catalogue)
started; next 29-30 (room correction), 31-33; MPD parked. `docs/DEVELOPMENT.md`
holds each phase's acceptance criteria.


## From HANDOFF, 2026-11-06 (1.13.0 promoted to Stable, 1.14.0 on Testing)

**Testing: 1.13.0** (2026-11-03, serial 65): Plexamp and Beszel from the
catalogue (Phase 28). Built by run 41718806895 (`verify-image.sh` all checks
passed), signed on R2D2, read back good against the shipped key; Stable not
moved. Notes approved by George; release PR #95 merged 2026-11-04.

**Stable: 1.12.0** (2026-11-02, serial 13): Roon (Phase 26) and three
fixes, on 1.11.0 (themes; left a pre-release). Its image, the last built on
R2D2, was deleted 2026-11-04 (George). The two
measurements are still owed (to-dos `ph22-measure`, `eq-measure`).

## From HANDOFF, 2026-11-06 (Phase 29 on Testing; its branch merged and deleted)

**In progress: Phase 29**, room correction for the bass, **on Testing
with 1.14.0** (2026-11-06, George; `ph-room-correction` merged into `next`,
worktree `~/projects/gexis-player-room-correction`). ADR-0175: cuts only, below 250 Hz, towards a
gentle rise below 80 Hz, in the equaliser's stage; three positions (George,
2026-11-05, over five; most of them decide a cut, not any one), 60 dB at the
seat, each speaker alone, a tap and a 3 s countdown at each, the check (Skip allowed)
waiting for the tap too, a 10-minute timeout; A/B a saved switch; the UMIK-1
only, **its 90° file given from the phone** (decision 4 changed 2026-11-05:
miniDSP has no API, its terms forbid automated tools, and the microphone
gives no serial over USB). Claude Design's design is `design/source/29`
(George kept its proposals and new copy). **Built and tested on mocks**:
`room_dsp` (numpy), `room_correction`, `room_run`, `room_mic`,
`room_control`, the stage's 16 cut slots, the routes, the screens
(`ui/src/screens/room/`), the manual, FAQ, technical guide, hardware page
and README; layouts checked with made-up data (`~/projects/scratch/ph29/harness`).
**On sofapi** (George's UMIK-1, a USB-C unit): George's first full run
(2026-11-05, five positions at 50 dB) gave the three decisions above, and
showed the output left at 100 % after a run - the level before kept as the
shown percentage (fixed: the DAC's own level, put back through the bridge;
read back from the DAC on sofapi after a cancel, a restart mid-run and the
next run, Lesson 93). Then (George, 2026-11-05): cuts as deep as the target
takes, stacked where one is not enough; both speakers swept together, shown
as a third tab, never cut; boosts stay out (decision 2). sofapi holds the
cuts recalculated from three of the first run's positions. **Not yet:** the
cuts read from CamillaDSP while music plays (only readable then), a full run
at three positions with both, the level against a meter, two sweeps'
agreement at 60 dB, the stage's cost, the A/B bit-exactness. **Copy to confirm** with George:
the lines the design has no state for (`design/IMPLEMENTED-DIFFERENTLY.md`,
Phase 29).

## From HANDOFF, 2026-11-08 (1.15.0's release PR merged; Phase 35's branch merged and deleted)

**Before it, Testing: 1.14.0** (2026-11-06, serial 66): room correction for the bass
(Phase 29), with the kernel 6.18.60 and Mesa 26.2.6 from the Raspberry Pi
archive. Built by run 42261893617 (`verify-image.sh` all 151 checks passed,
as 1.13.0), signed on R2D2; the channel, each part, the notes and the history
read back good. Notes approved by George; release PR #96 merged by George
the same day. The API page's
deploy timed out in GitHub Pages' queue and passed on a re-run.

**Phase 35** (`ph-ha-page`, George 2026-11-07, now, while 30 waits): Home
Assistant puts a page of its own on the screen for a while (live cameras)
and takes it down. In the player, not a plugin; any touch closes it; a time
limit, else 10 minutes; a switch for each player, off; show and hide actions
in the integration. Measured the same day, one run and no more (George):
[Finding 142](docs/findings/142-a-live-camera-page-on-the-panel-while-music-plays.md) -
seven cameras fit beside music at 44.1 kHz on the plain path, with half the
DAC's margin, 1.6 cores more and 74 °C still rising. ADR-0176 accepted the
same day (George); built on `ph-ha-page` (worktree `~/projects/gexis-player-ph35`)
and the integration's `ha-page` (0.6.0, from `main`; `multiroom` left as it
is). Preview `1.14.0+git25.4b831af` on sofapi (2026-11-07 18:49, run
42397583346). Amended the same day (George, from the Home Assistant side):
one page kept loaded and hidden, a show of it only revealing it, in 1.15.0;
[Finding 143](docs/findings/143-a-home-assistant-page-kept-loaded-and-hidden.md)
measured it first (60-90 MB, no processor measurable); K1-K8 accepted and
built (`8a5b7e49`; the integration's `39672fe`). **George's tests passed**
on sofapi (2026-11-08, preview `1.14.0+git28.7174aad`): the page over the
idle screen, now playing, the visualiser and the dashboard; closed by a
touch, a D-pad key and its limit; standby woken and put back; a phone's
request winning; the kept page shown at once. Two fixes came of them
(`51879ad4`, `7174aad1`): what was under the page, or what a person asked
for, goes up before the page goes - now playing had shown for the
visualiser's raise. sofapi's kept page cleared, its test files removed.
Merged into `next` with George's OK; **on Testing with 1.15.0** (above).
After PR #97's merge: `ph-ha-page` and the integration's `ha-page` deleted,
the worktree `~/projects/gexis-player-ph35` removed.

## 2026-11-10 — the Testing block for 1.15.0, superseded by 1.16.0 (moved verbatim)

**Testing: 1.15.0** (2026-11-08, serial 67): a page from Home Assistant on
the screen (Phase 35), with zlib's Debian update. Built by run 42471673684
(`verify-image.sh` all 151 checks passed, as 1.14.0); its downloads from the
mirror and the published indexes took 26 and 20 minutes during GitHub's
incident with unauthenticated downloads, and signing (on R2D2) waited until
GitHub served the files again (a 503 first). The channel, each part, the
notes and the history read back good. Notes approved by George; release PR #97 merged by George
the same day. The integration's
0.6.0 released the same day (its `main` fast-forwarded to `ha-page`, tag and
release; notes approved by George); the Home Assistant session sent the
final names and fields.

## 2026-11-10 — the Testing block for 1.16.0 and the Stable block for 1.13.0, superseded by 1.16.1 on both (moved verbatim)

**Testing: 1.16.0** (2026-11-10, serial 68): room correction for the full
range (Phase 30, ADR-0177). Built by run 42852145429 (`verify-image.sh` all
151 checks passed, as 1.15.0); signed on R2D2; the channel (a good
signature, serial 68), the notes, the history and the parts read back good.
Notes approved by George; **release PR #98 for George to merge**. The tag
`v1.16.0` is lightweight (earlier ones annotated); `build.sh` reads tags
with `--tags`, so the versions are right.

**Stable: 1.13.0** (promoted by George 2026-11-06, serial 14; on Testing
since 2026-11-03, serial 65): Plexamp and Beszel from the catalogue (Phase
28), on 1.12.1 (releases built on GitHub). Read back with a good signature;
the image downloaded through README's link, its checksum and signature good.
README names 1.13.0 (on `main` with #96). The two measurements are
still owed (to-dos `ph22-measure`, `eq-measure`).

## 2026-11-10 — Phase 29, Phase 30 and Phase 35 narratives and the players line, after 1.16.1 on Stable (moved verbatim)

**In progress: Phase 29**, room correction for the bass, **on Testing
with 1.14.0** (2026-11-06, George; its branch merged and deleted - a fix goes
on a branch from `next`). ADR-0175 as built: cuts only below 250 Hz towards a
gentle rise below 80 Hz, in the equaliser's stage (16 cut slots), stacked as
deep as the target takes; three positions, most of them deciding a cut; 60 dB
at the seat; each speaker alone, then both together (shown as *Both*, never
cut); the check with Skip; the UMIK-1 only, its 90° file given from the phone;
the level before a run put back as the DAC's own (Lesson 93). Layouts are
checked with made-up data in `~/projects/scratch/ph29/harness` (it builds from
`-next`). sofapi has cuts recalculated from three of George's first run's
positions (it now runs Phase 35's preview, which carries the same code).
**Not yet:** the cuts read from CamillaDSP while music plays (only readable
then), a full run at three positions with both, the level against a meter,
two sweeps' agreement at 60 dB, the stage's cost, the A/B bit-exactness.
**Copy to confirm** with George: the lines the design has no state for
(`design/IMPLEMENTED-DIFFERENTLY.md`, Phase 29).

**The players** (2026-11-08): sofapi on 1.15.0 through its updater (George),
then Phase 30's research preview (the room measured again and kept
2026-11-10), then Phase 30's build (`~/preview-ph30b`, 1.15.0+git19.a1c989e,
2026-11-10; that measurement reads as bass-only), *Pages from Home
Assistant* on and no page kept loaded yet,
Plexamp 0.5.1 and Beszel from the catalogue; `rpi-eeprom-update` reports a bootloader update
available, not applied (not looked into). Roon's extension enabled in
George's Roon; the other three last seen on 1.9.1 through their updaters
(2026-10-29). All four on Testing, which offers 1.15.0. sofapi and the bar
grouped; AirPlay on at sofapi and guestpi. Each has its own Lyrion server.

After Phase 29: 30 (room correction for the full range) and 31-34 in order,
each ADR first. **Phase 30's research started 2026-11-07** (George): desk
research in [Finding 141](docs/findings/141-room-correction-above-the-bass-what-is-known.md);
the level only - the time-domain part is Phase 34 (George), which may end
without being built. George's decisions the same day are in
`docs/DEVELOPMENT.md` (the main seat, to 20 kHz, the speaker's own slope, at
most 3 dB, *Bass* or *Full range*, in groups as the bass). **The design**
arrived 2026-11-08 (`design/source/30/`; George's answers in
`docs/DEVELOPMENT.md`). **The measurement** (George, 2026-11-10, one run
with its check): [Finding 144](docs/findings/144-room-correction-above-the-bass-one-room-measured.md);
three positions kept (George). **[ADR-0177](docs/decisions/0177-room-correction-for-the-full-range.md)
accepted** the same day (George: decisions 1-4 as recommended, after asking
for the build to go ahead on them). **Built** the same day on
`ph-room-correction-full` (merged and deleted 2026-11-10): the
broad corrections, the reach, the split chart, the grouped corrections, the
drawer's three-way control, the new words; layouts checked with made-up data
in `~/projects/scratch/ph30/harness` (`WT` set to a worktree). **On Stable
with 1.16.1** (2026-11-10, George), Full range marked *Limited testing*; a
fix branch `ph30-testing-tag` (worktree `~/projects/gexis-player-ph30`) goes
once #99 is merged. sofapi runs 1.16.0's code as a preview. **Now:** George's
run at the full range on sofapi. sofapi's measurement of 10 Nov was kept by the research
preview, which stored no range, so the new one reads it as the bass's:
*Measure again for the full range*. **Owed:** the stage's cost at
44.1/96/192 kHz; acceptance 2 as a finding from a run checked at Full
range. The
throwaway `ph30-research` and the run's raw recordings (on sofapi and in
scratch) were deleted when the ADR was accepted; the curves worked out from
them stay in `scratch/ph30/measure/out`.

**Phase 35** (a page from Home Assistant on the screen, ADR-0176 as amended;
Findings 142-143) **on Testing with 1.15.0** (2026-11-08), with the
integration's 0.6.0; its branches and worktree removed after PR #97. **Not
yet on a player:** the heat take-down, a USB keyboard's key, one page
replacing another, the switch turned off while a page is up; acceptance 4
(192 kHz with room correction) not measured. Both updated by George the
same day; the Home Assistant session wires sofapi's cameras.

## 2026-11-10 — three standing notes now in docs/BUILD-TRAPS.md (moved verbatim)

**R2D2's `/` fills up**: Docker's
containerd store keeps images on `/`, not in `/home/docker`, and pi-gen
rebuilds its 1.16 GB build image on every image build, about 1.7 GB at a
build's peak; check `df -h /` before one (4.6 GB free on 2026-11-02, after
the clean-up).

**The release key** moved to `~/projects/gexis-release-key` (George,
2026-10-24): every release command sets
`GEXIS_RELEASE_GNUPGHOME=~/projects/gexis-release-key`; the scripts default
to `~/.gnupg-gexis-release`, which no longer exists.

**Release build output lives in `~/projects/gexis-release-out`**: link it to
`packaging/release/out` in the checkout `publish.sh` runs from (git-ignored;
remove the link after). Since ADR-0173 `reuse.py` reads the published
indexes, not these copies; George had the older releases' copies removed
(2026-11-04), 1.13.0's kept.

## 2026-11-15 — the Stable block for 1.16.1 and the Testing block for 1.16.2, superseded by 1.16.4 on both (moved verbatim)

**Stable: 1.16.1** (2026-11-10; serial 15): room correction's Full range marked *Limited testing* (George),
on 1.16.0 (room correction for the full range, Phase 30), with 1.14.0 (Phase
29) and 1.15.0 (Phase 35) - Stable came from 1.13.0. Built by run
42864483931 (`verify-image.sh` all 151 checks passed); signed on R2D2; both
channels read back with a good signature; `releases/latest` is r1.16.1 and
its image (1.1 GB) downloads through README's link, matching its checksum
and signature. Notes approved by George; PRs #98 and #99 merged by George
(README names 1.16.1). `v1.16.0` is
a lightweight tag (the others annotated); `build.sh` reads tags with
`--tags`, so its versions are right.

**Testing: 1.16.2** (2026-11-12, serial 70; Stable stays 1.16.1): the 55
fixes from the review of 1.16.1 (the four users see: ADR-0178) and a
group's buffer of a second (ADR-0166 amended). Built by run 43305560359
(`verify-image.sh` all 155 checks passed), signed on R2D2, read back with a
good signature; notes approved and PR #100 merged by George. **Owed after
the merge:** `main` into `docs` and `next` and the routine clean-up; Finding
145; then the worktrees (`gexis-player-fixes`, `gexis-player-fixes-b`,
`gexis-fix-*`, `gexis-review`, `gexis-review-fixes`,
`gexis-release-1.16.2`) and the local `fix-*` branches removed.
`publish.sh` keeps a serial floor in `out/serials/`.

## 2026-11-15 — the players line of 2026-11-10 (moved verbatim)

**The players** (2026-11-10): sofapi on the preview of 1.16.0's code
(`~/preview-ph30b`; its 10 Nov measurement reads as bass-only), *Pages from
Home Assistant* on, Plexamp 0.5.1 and Beszel from the catalogue;
`rpi-eeprom-update` reports a bootloader update available, not applied (not
looked into). Roon's extension enabled in George's Roon; the other three last
seen on 1.9.1 through their updaters (2026-10-29). All four on Testing, which
offers 1.16.1. sofapi and the bar grouped; AirPlay on at sofapi and guestpi.
Each has its own Lyrion server.

## 2026-11-15 — fix-mdns-block, the lists of players and a group change told to every player, released in 1.16.4 (moved verbatim)

**Players renamed `name-2`: fixed on `fix-mdns-block`** (worktree
`~/projects/gexis-player-fix-mdns`, off `next`; asked for by George
2026-11-14):
systemd drops the uploaded plugins' port-5353 block at every reload, so an
uploaded test renderer's own mDNS responder made avahi rename sofapi,
bedroompi and guestpi ([Finding 148](docs/findings/148-plugins-port-block-lost-at-reload.md),
ADR-0142 amended, Lesson 96). The core now sets the block again after each
reload (`mdns_block.py`), and the name repair retries every 30 min after its
five (ADR-0022's [H] row, confirmed), and since 25ec0855 sets the block
right after the core's own reload at start (3 s open before). Tests and CI
pass. **The preview (radio, this fix, the menu order and a group change
told to every player) on all four players**: sofapi, ShelvesPi and GuestPi
since 2026-11-14 19:44, BedroomPi since 20:50 (it had been playing), from
the temporary branch `preview-radio-mdns` at 8dc68f52 (run 43626907114;
`~/preview-all` on each, the packages only; mpv came with it on the three
new to radio): installed idle, rebooted - each kept its own name
(BedroomPi had been `bedroompi-2` on 1.16.2), every plugin blocked, the
block set again right after the core's own reload. Since 22:17 all four
run the branch at b11e28f4 (run 43641044154, `~/preview-relay` on each;
gexis-core and gexis-player git60, gexis-ui git58; installed idle, the core
restarted, not rebooted), with ADR-0136 item 5. The uploaded test
renderer's newer build is on bedroompi and guestpi (private notes).

**The lists of players in alphabetical order** (George 2026-11-14, ADR-0136
amended): built on `fix-players-order` (worktree
`~/projects/gexis-player-fix-order`, off `next`): this player in its place, a
group where its first player falls, `/players?fresh=1` when a list opens
(the 16:21 *Undo group* was George's; bedroompi's menu had shown the group
for up to a minute). Checked with invented players on the phone, panel and
bar (`PLAYERS=alone|mine` in `~/projects/scratch/ph31/harness`); the
manual's group picture retaken (`~/projects/scratch/ph22/manual/run-order.sh`).
The group volume's members alphabetical too (George), the manual's three
group pictures retaken. Item 5, a player reached only through another
(`via`), built there too (6840f817, 8ee9222d, e2265e00): mocked with
`PLAYERS=via|mine-via`. In the preview on all four.

**The Home Assistant integration's `radio` branch:** a stopped station shows
as paused with Play (George); the card keeps one column under its 440 px cap.

**A group change is told to every player** (George, ADR-0136 item 4): on the
players, a group made on ShelvesPi showed in sofapi's kept list 0.64 s later,
undone 1.48 s later, without sofapi being asked.

**Next: George's regression pass** covers all of it (to-do
`ph31-regression`, `fix-mdns-block`, `players-menu-order`); each branch then
merges into `next` on its own, `preview-radio-mdns` deleted after. Merging
`fix-players-order` and `ph-radio` both into `next` conflicts once in
`docs/tech/ui.md` (resolved on the preview branch: both sentences kept).

## 2026-11-15 — the multi-agent review of 1.16.1, its fixes released in 1.16.2 and its worktree removed (moved verbatim)

**A multi-agent review** of everything since 0.10.2 runs on a read-only
worktree at v1.16.1 (`~/projects/gexis-review`, George 2026-11-10): ten
reviewers, each finding checked by an independent refuter, then explained to
George by severity; **fixes only after his go**. Remove the worktree when it
is done.

## 2026-11-16 — the Testing block for 1.17.0 and the Stable block for 1.16.4, superseded by 1.17.0 on both (moved verbatim)

**Testing: 1.17.0** (2026-11-16, serial 73): internet radio (Phase 31),
after George's regression pass and his look at the touchpad fix on sofapi;
release run 43842724641, `verify-image.sh` all checks passed, the channel read
back with a good signature. **PR #104 into `main` for George.** After its
merge: the post-merge steps, then `ph-radio` and `preview-radio-mdns`
deleted (both merged).

**Stable: 1.16.4** (2026-11-15; Stable serial 16; George asked for it on
Stable once released): 1.16.2 (the 55 fixes from
the review of 1.16.1, ADR-0178; a group's buffer of a second), 1.16.3 and
1.16.4 reach Stable together from 1.16.1. **1.16.3** (PR #101): go-librespot
from upstream's own build of `master` at `775ba5883` (ADR-0181), for the
Android app closing while it casts, released from `main` as ADR-0182's
one-part patch release. **1.16.4** (PR #102, run 43725033111, `verify-image.sh`
all checks passed): Lyrion after a player leaves a group (CamillaDSP asked
every 2 s under a stream and started again; a play on a player already on
takes a free device), `fix-mdns-block` (Finding 148) and `fix-players-order`
(ADR-0136 as amended). Both channels read back with a good signature;
`releases/latest` is r1.16.4, README names it, its checksum matches and its
signature is there. Release output in `~/projects/gexis-release-out`: this
session signed without the `out` link (BUILD-TRAPS), so r1.16.3's was lost
with its worktree and rebuilt from GitHub (the published files and the three
parts' signed indexes; not the local `history.json`, `notes.md`, `notes.txt`).

## 2026-11-16 — Phases 22, 23, 27-31 and 35, closed by George with 1.17.0 on Stable (moved verbatim)

**Phase 27** (releases built on GitHub, ADR-0173) is in 1.12.1, on Stable
with 1.13.0. **Left:** a
card flashed from 1.12.1's image (criterion 4: the card below), then R2D2's
pi-gen container (8.9 GB) and build images (2.9 GB) removed (decision 3).

**Phase 28** (Plexamp and Beszel from the catalogue, ADR-0174) is on Stable
with 1.13.0:
`gcarstoiu/gexis-beszel` 0.21.1-1 and `gcarstoiu/gexis-plexamp` 0.5.1
(gexis-plugins #13-#17, merged by George), catalogue serial 8; sofapi runs
the branch's last preview (`~/preview-ph28d`) with both carried over.
**Owed:** Plexamp played once on 0.5.1 (its engine's cache now
through a link) and George's look at the Plugins page, on sofapi; a card
from `image/deploy/2026-11-03-gexis-player-v1.12.1.img.xz` (also Phase 27's)
set up without Plexamp or Beszel, then updated to 1.13.0 (nothing
installed, *Add plugins* lists them), then reset to factory settings for
first use offering Plexamp from the catalogue. **Not built:** ADR-0174's
"found while reading" setup fix - part 2 switches ours on without adding
them to the Plugins page's list (`plugin_store.ADDED`).

**Phase 29** (room correction for the bass, ADR-0175) **on Stable with
1.16.1**. **Not yet:** the cuts read from CamillaDSP while music plays, the
level against a meter, two sweeps' agreement at 60 dB, the stage's cost,
the A/B bit-exactness. The lines the design has no state for
(`design/IMPLEMENTED-DIFFERENTLY.md`, Phases 29 and 30) confirmed by George
2026-11-14.

**Phase 23, AirPlay 2** (`ph-airplay`), in every release since 1.9.0 and on
Stable with 1.10.0, marked *Limited testing* (no Apple device yet).
[ADR-0167](docs/decisions/0167-airplay-2-as-a-plugin.md) accepted; the
adapter is `gcarstoiu/gexis-airplay` (local copy `~/projects/gexis-airplay`).
**Open:** the test with an Apple device (to-do `ph23-test`), then T1-T9 to
George and the tag removed.

**Phase 22, multiroom for every source**, on Stable with 1.10.0
([ADR-0166](docs/decisions/0166-multiroom-for-every-source.md)). **Open:**
the measurement session (at 192 kHz the bar lost sync over Wi-Fi); the Home
Assistant integration's join and unjoin (its `multiroom` branch, `9744bb3`),
released after the player's; Lyrion-app grouping back and forth with the
player's.

**Phase 30** (room correction for the full range, ADR-0177, Finding 144)
**on Stable with 1.16.1**, Full range marked *Limited testing* (George).
**Now:** George's run at the full range on sofapi. **Owed:** the stage's cost
at 44.1/96/192 kHz; acceptance 2 as a finding from a run checked at Full
range. Layouts are checked with made-up data in
`~/projects/scratch/ph30/harness` (`WT` names the worktree). Phase 34 next
for room correction, research first; whether more positions help is checked
there (George).

**Phase 31** (internet radio without Lyrion, `ph-radio`) **started
2026-11-13**: ADR-0180 accepted; settings in ADR-0022. **mpv measured
2026-11-13** (Finding 146): confirmed. **The core built 2026-11-14** on
`ph-radio` (worktree `~/projects/gexis-player-radio`; what the build settled
is in ADR-0180's *The core, built*): directory, favourites, mpv as
`gexis-radio.service`, `/stations` routes, logos through the player,
settings, packaging. **The design arrived 2026-11-14** (`design/source/31/`;
its PNGs and per-artboard markup in `~/projects/scratch/ph31/design`);
George's answers in ADR-0180 (as drawn; an added station keeps playing;
logos through the player; six limits in ADR-0022). **The screens built
2026-11-14** on `ph-radio` (CI green at 439ac897): the panel, the bars, the
phone, Settings and first use, each checked against its artboards with
invented stations (`~/projects/scratch/ph31/harness`, `WT` names the
worktree; the screenshots in its `out/`). **Next:** the Home Assistant
integration's release (favourites as sources, the
media browser, the card's Radio view, C01–C06), released after the
player's; a preview on a player not in a group (sofapi's `output` feeds the
group's loopback): the rate at the card, the stage, 32 kHz, CPU, an hour. **Done 2026-11-14**
([Finding 147](docs/findings/147-internet-radio-through-the-real-chain.md)):
sofapi ungrouped, the preview of 439ac89 installed (mpv with it), measured,
grouped again with the bar; the preview is now the one on all four players
(below), for George's regression pass. Acceptance 7
restated by George as 7 % or less through the real chain: met. **The Home
Assistant integration built 2026-11-14** on its `radio` branch (pushed, not
merged; released after the player's, as multiroom): the favourites as
sources, the directory in the media browser and its search,
`gexis.radio_favourite`, the `gexis/radio` WebSocket command, the card's
Radio view (C01-C06; harness in `~/projects/scratch/ph31/card`). Its version
is bumped at its release.

**The Home Assistant integration's `radio` branch:** a stopped station shows
as paused with Play (George); the card keeps one column under its 440 px cap.

**George's regression pass of radio** (to-do `ph31-regression`) done
2026-11-16, its two findings fixed: a follower's phone drew Pause for the
group's station (the member publishes the leader's radio state, its
favourites its own), and the touchpad outline round Now Playing's Minimise
showed only near its middle (the covering check asked down the button's
middle; measured on the real Now Playing before and after,
`~/projects/scratch/ph31/ring/real.sh`, then seen by George on sofapi).
**The first preview of those fixes stopped sofapi's core at start**: the
follower fix's line in `main()` set `state_store.is_favourite` above
`state_store` (LESSONS 19: no test runs `main()`). sofapi was rolled back
within two minutes, the line moved, and `core/tests/test_main_order.py`
now reads `main()` for a name used before it is assigned.

**Phase 35** (a page from Home Assistant, ADR-0176 as amended) **on Stable
with 1.16.1**, with the integration's 0.6.0. **Not yet on a player:** the
heat take-down, a USB keyboard's key, one page replacing another, the switch
turned off while a page is up; acceptance 4 (192 kHz with room correction).

## 2026-11-18 — the 1.17.0 release block, a group's gaps, 1.18.0 to Testing, the daily job's first days, the players, the routine's last line (moved verbatim)

**Testing and Stable: 1.17.0** (2026-11-16; Testing serial 73, Stable
serial 17): internet radio (Phase 31), after George's regression pass and his
look at the touchpad fix on sofapi; release run 43842724641, `verify-image.sh`
all checks passed; PR #104 merged by George. Promoted the same day at his
word: both channels read back with a good signature, `releases/latest` is
r1.17.0 (its checksum matches, its signature is there, the image 1.15 GB).
**A group's gaps** ([Finding 154](docs/findings/154-group-gaps-from-wifi-scans.md),
George's report 2026-11-18): the core's Wi-Fi-name read let nmcli rescan
every ~43 s; a member's link stalled ~3 s and its Snapcast client dropped.
Fix on `fix-wifi-no-rescan` (52e7c30e, from `next`; 3,540 core tests
pass), merged into `preview-library-room`. **On both since 2026-11-18**
(George's go-ahead): shelvespi 19:37 (run 44365618347, core and player
git65 over 1.17.0), sofapi 19:45 (run 44365636530, git76 with Phase 32;
UI git51); no scan in 95 s on either, the group kept. **Muted group test**
(George asked, 20:42, 16 min, a directory station): no background scan, no
Snapcast line on either; but at 19:15 the access point steered shelvespi to
another, where even forced scans cost no audio - the cause is shown gone,
not the gaps on the link that had them (Finding 154). Lesson 97: the
restore's `stop` (no such command; a station stops on `pause`) failed and
the unmute let the station play aloud 10-15 s. Owed: George's ear in a
group.

**1.18.0 on Testing** (2026-11-18, George: everything; notes approved,
the Shairport line too): `v1.18.0` on the notes commit fae4fc9b of `next`;
release run 44396222512 (`verify-image.sh` all checks passed), signed here,
**Testing serial 74** read back with a good signature; Stable stays on
1.17.0. **PR #107 for George** (`release-1.18.0` into `main`); after its
merge: `main` into `docs` and `next`, the branch deleted, the routine
clean-up, and `fix-wifi-no-rescan`, `room-both`, `ph-library`,
`bump-shairport-sync-5.6.3`, `preview-library-room` deleted. Roadmap: Phase
32 *On Testing (1.18.0)*. Still owed for Phase 32: George seeing Plex's
lyrics on screen; for room-both: his listening; for Shairport Sync 5.6.3: a
play from an Apple device. **George's decisions (2026-11-18):** go-librespot 0.10.7 after 1.18.0, as
1.18.1 from its bot branch (`bump-go-librespot-0.10.7`; 0.10.6 contains
ADR-0181's commit; its checklist needs his phone). Beszel 0.21.2: tried on sofapi (the agent
reached its hub at once), released as gexis-beszel `v0.21.2-1`; Plexamp
0.6.0 released (`v0.6.0`, lowest release 1.18.0); both in the catalogue,
PR #18 merged at George's word, **serial 9** published and read back;
issue #106 closed. Shairport Sync 5.6.3, in 1.18.0: branch
`bump-shairport-sync-5.6.3` (267b0cef; its archive in the `inputs`
mirror), preview run 44391293146 on sofapi and on **guestpi** (George's
go-ahead; AirPlay on there): 5.6.3 runs, owns `org.gnome.ShairportSync`,
announces itself, the adapter reads its pipe; no warnings. sofapi and
guestpi on that build (core git87, player git90, UI git86; guestpi's
system git22). Shairport Sync and NQPTP now watched too (branch
`upstream-shairport-nqptp`, bd9aa254, George 2026-11-18): an issue when
one is behind; on `main` with the next release. PR #105 merged by George
2026-11-16; `main` merged into `docs` and `next`, `readme-1.17.0` gone.

**go-librespot is upstream's build of `775ba5883`** (ADR-0181), kept in the
`inputs` mirror with its source; `packaging/check-upstream.sh` reports it
waiting until a release contains the commit, which then replaces it by the
usual route. **ADR-0182 in `main`** (PR #103, merged by George 2026-11-16): `.github/workflows/upstream.yml` runs
`packaging/upstream-daily.sh` daily (a bump branch, its PR, tests and a
preview; an issue for what is not pinned here), `packaging/upstream-bump.py`
moves a pin, the steps and checklists in `docs/tech/updates-and-releases.md`.
**Owed by George:** *Allow GitHub Actions to create and approve pull
requests* is off, so its first PR would fail; the ADR's *Claude's choices*.
Its first run will open an issue for Beszel (0.21.1, 0.21.2 is out).

**The players** (2026-11-16): **sofapi** (2026-11-18) on the preview of
`preview-library-room` at c9059db2 (run 44182678762: gexis-core and
gexis-player 1.17.0+git49.c9059db, gexis-ui 1.17.0+git42.f471bc6,
gexis-system 1.17.0+git22.f0bee53), installed idle, core restarted and up. The other three on the preview branch
`preview-radio-mdns` (deleted 2026-11-16, merged) at 8897a71e (1.16.4 and
`ph-radio`; gexis-core and gexis-player 1.16.4+git31, go-librespot
775ba58-4; run 43725073814), installed idle, cores restarted. All four on
Testing, which now offers 1.17.0 (not yet installed on any); room correction
on at sofapi; each has its own Lyrion
server. Lyrion stops on a player that leaves its sync (Lyrion's own); the
screen now keeps Lyrion as the source.

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-11-16, after 1.17.0**: the closed phases' notes moved to the archive
(HANDOFF 2,633 words to about 2,000). Still owed: `docs/LESSONS.md` (5,183
words) cut back; the start-of-session set is about 9,400 words.

## 2026-11-18 — Phase 32's build step by step and Phase 29's bass, released in 1.18.0 (moved verbatim)

**In progress: 32**, the library answers for itself
(`ph-library`, George 2026-11-16, after the integration's 0.7.0):
[ADR-0184](docs/decisions/0184-plex-information-through-plexamps-claim.md)
**accepted** for acceptance 1 (George, 2026-11-16): Plexamp's claim lent by
the plugin through a new contract event, held in memory only; backups as
Plexamp's claim; its local server; Plex only where Plexamp is installed and
claimed; *Information from Plex* (on) beside Plexamp in Sources, in ADR-0022.
George agreed (2026-11-16) to the measurements on his library (acceptance
3-5): counts and timings only, no names, track listings or screenshots. U1 read from Plexamp 4.13.2's code
(`~/projects/scratch/ph32/plexamp-4.13.2`): `server:identifier` and
`@Plexamp:resources` (each server's connections and own token) in its
settings store. **Built 2026-11-16, covers first, not yet on a player:**
gexis-plexamp 0.6.0 on its branch `library` (lends the library from
Plexamp's files; the *Information from Plex* row in its manifest; 122 tests)
and the core on `ph-library` (worktree `~/projects/gexis-player-ph-library`):
the contract's `library` event, added within version 1; `plex.py` (held in
memory, one album index, the `plex-release` provider first, covers through
`/plex/cover/<key>/<stamp>`); the row greyed until the plugin reports a
claim; the visualiser asks the core for a cover named by its path (AirPlay's
too). 3,549 core tests pass. ADR-0184 *As built*. **On sofapi since 2026-11-17** (George's
go-ahead): the core, system and player packages of `ph-library`
(`1.17.0+git22.f0bee53`), and plugin 0.6.0 put in by the core's own
installer, its origin left as the catalogue's (0.5.1 kept as the previous
version); the library lent and taken, the row on and not greyed.
[Finding 149](docs/findings/149-plex-covers-as-built.md), counts only: 3,539
of LMS's 4,823 albums matched by name, a cover in 54-81 ms, 2 s for a host
that does not answer, no token or address in the logs. **Second step built 2026-11-17** (George: the
cover sweep asks Plex first; go on with artist pictures and biographies; he
expected popular tracks there too, and they are - sorted by `ratingCount`,
as Plexamp's DJ asks): ADR-0184's second step, `ph-library` 60796813 -
`plex-artist` (biography, picture, similar, popular) first in the chain and
on the artist page, ahead of LMS's own plugin; both sweep buttons ask Plex
first, stored apart (`plex-artist`, `plex-album` notes) so fanart's stay
behind it. 3,565 core tests pass. **On sofapi since 2026-11-17** (George's
go-ahead): core and player `1.17.0+git31.6079681` (preview run
44025601946), the sweep run once.
[Finding 150](docs/findings/150-plex-artists-and-sweep-as-built.md), counts
only: Plex's picture and biography on the page of every artist it holds by
name, *Popular* rows for 12 of 13 of them; 1,177 of 1,719 matches by the
lead artist only; after the sweep, Plex's picture on 556 of 948 artists and
169 of 270 sampled covers. George confirmed both calls of the second step
(Plex ahead of LMS's plugin; the portraits sweep too) and kept a
collaboration's page the lead artist's, as built (ADR-0184). **George is
finishing 32 first** (2026-11-17): acceptance 7 decided the same day -
sonic similarity, moods and styles, and ReplayGain all noted and left
(`docs/DEVELOPMENT.md`). **Third step built** (`ph-library` 744ac0e9, 3,571
core tests pass): LMS's CLI gives no MusicBrainz id, so after a miss by name
the core's own artist id finds the artist, and the album by its title
(Finding 152: +34 of 948 artists, +125 of 4,823 albums on sofapi). **On
sofapi since 2026-11-18** (George's go-ahead; run 44182678762): as built,
the same 34 artists and 127 album titles gained, 39 old misses forgotten
once; the sweep run again 2026-11-18 (George's go-ahead). **Lyrics (6)**
([Finding 153](docs/findings/153-plex-lyrics-are-rationed.md)): Plexamp's
request works, about five per ten minutes for the whole server, and LRCLIB
has more of them synced. **George chose Plex behind LRCLIB** (2026-11-18):
ADR-0184's fourth step, built (`ph-library` 62894680, 3,581 core tests
pass; gexis-plexamp's row note on its `library` branch, 8900c15) - asked
only when LRCLIB has no timed words, only while the panel shows lyrics,
not in a track's first 5 s; a refusal backs off `plex-lyrics` alone. **On
sofapi since 2026-11-18 19:05** (George's go-ahead, once idle; run
44291081262, core, player and UI git51): the core clean since, the group
kept; Plex's lyrics on screen not yet seen. The sweep's second run: 864
portraits of 948 artists, 3,820 covers of 5,114 albums. **Now playing checked on the core** (2026-11-18, sources only): the
playing artist's picture and biography from Plex; the cover Lyrion's own,
as built (Plex only where a source sends none). The catalogue lists 0.6.0 with the release that carries it, by
its `player` field.

- **29, the bass**: not measured - the cuts read from CamillaDSP while music
  plays, the level against a meter, two sweeps' agreement at 60 dB, the
  stage's cost, the A/B bit-exactness. **George heard it thin (2026-11-17,
  [Finding 151](docs/findings/151-room-correction-thins-the-voice-range.md)):**
  each speaker cut alone took 5.5-10 dB from what is heard together at
  80-190 Hz; cuts designed from the *Both* sweeps would not (predicted).
  George chose those (ADR-0175's amendment, with the research behind it),
  and a kept measurement redesigned at start. Built on `room-both`
  (f471bc63); its preview, with Phase 32's, from `preview-library-room`,
  on sofapi since 2026-11-17 (core and player 1.17.0+git47.faf38e6, UI
  git42.f471bc6): its measurement redesigned at start, six cuts the same
  on both, *Not checked*. Owed: George's listening, the bass rise judged by
  ear.

## 2026-11-18 — the integration's 0.7.0 release and the BedroomPi-GuestPi reachability, condensed in HANDOFF (moved verbatim)

**The Home Assistant integration's 0.7.0 released 2026-11-16** (George:
released before Phase 32, the card's group built now; then released at his
word without his look from HACS): internet radio (the favourites as
sources, the directory in the media browser, `gexis.radio_favourite`, the
card's Radio view), join and unjoin, and the card's group as the phone's
(ADR-0163 C8-C14; `gexis.set_group_volume`, `gexis.mute_group`). `main`
fast-forwarded to `019fe0f`, tagged and released (*Latest*); the pre-release
0.7.0b1 and the branches `radio`, `multiroom`, `release-0.7.0` deleted.
**Not yet seen in a real Home Assistant:** acceptance 8 (favourites from the
sources and the card; the media browser's browsing and search), join and
unjoin, the card's group - checked from mocked entities only
(`~/projects/scratch/ha-0.7.0/card`, `run.sh`). Harnesses:
`~/projects/scratch/ph31/card`, `ph31/harness`, `ph30/harness` (`WT` names
the worktree).

**BedroomPi and GuestPi cannot reach each other** (2026-11-14, George asked
why GuestPi was missing from BedroomPi's menu): the home network, not the
player. Each is on a different access point of the mesh; nothing sent from
one straight to the other arrives, over IPv4 or IPv6, before and after
BedroomPi's reboot, while multicast does - so each hears the other announced,
its status request times out. Every other pair answers. A group with only
those two would fail the same way. **Now each lists the other through
ShelvesPi** (ADR-0136 item 5, George chose it: *Can't group from here*, no
Join), seen on the players. On those two a list opening waits 2 s, up to 4 s
behind a background look, for the fresh answer; the kept list shows
meanwhile. Masked probes in
`~/projects/scratch/ph31/dbg/` (`reach.py`, `link.py`, `seen.py`).

## 2026-11-21 — 1.18.0 on Testing, 1.18.1 under way, ADR-0183 proposed, the players, the routine's last line, the phases, the hum's first tests (moved verbatim after 1.18.1)

**Testing: 1.18.0** (2026-11-18, serial 74; PR #107 merged by George):
Phase 32 (information from the Plex library first, ADR-0184), room
correction's bass from both speakers together (ADR-0175's amendment,
Finding 151), a group's gaps over Wi-Fi fixed (Finding 154: the core's
Wi-Fi-name read let nmcli rescan every ~43 s), Shairport Sync 5.6.3.
**Stable: 1.17.0** (serial 17). The plugin catalogue (serial 9) lists
gexis-plexamp 0.6.0 (lowest release 1.18.0) and gexis-beszel 0.21.2-1.
**Owed by George on 1.18.0:** Plex's lyrics seen on screen; his listening
to the bass from both speakers; his ear in a Spotify group (after the fix
the gaps could not be reproduced: the access point had moved shelvespi to
another, where a scan costs no audio); a play from an Apple device
(Shairport Sync 5.6.3, with `ph23-test`). Then Stable at his word.

**Next: 1.18.1** (George, 2026-11-18): go-librespot 0.10.7 (the daily job's
`bump-go-librespot-0.10.7`; 0.10.6 contains ADR-0181's commit, so our
development build goes) and **ADR-0183, accepted** (A: Spotify on the lead
paused, the chain rewritten under it, resumed; `spotify-group-change`
3759f835, `rechain.keep_spotify_playing`, 3,605 core tests pass), with
`upstream-shairport-nqptp` (Shairport Sync and NQPTP watched). All three on
`preview-1.18.1` (from `next`; the inputs list's conflict resolved to
Shairport 5.6.3 and go-librespot 0.10.7), preview run 44408717854, **on
sofapi since 2026-11-18 23:16** (George's go-ahead; core 1.18.0+git6, player
git13, go-librespot 0.10.7-4; idle, core clean, the group kept). Then George with his phone: go-librespot's checklist
(`docs/tech/updates-and-releases.md`) and ADR-0183's (a join and a leave
under Spotify on the lead: the music back, the phone keeps the player and
the position, the gap timed; the phone's Pause and Next still reach the
player; the follower in time; the equaliser on at the lead). GitHub Actions
may now open and approve pull requests (George, 2026-11-18; read back).

**Spotify on the lead through a group change** (George, 2026-11-15: it
should keep playing): a group change stops go-librespot, which ends the
cast. [ADR-0183](docs/decisions/0183-spotify-keeps-playing-on-the-lead-through-a-group-change.md)
**proposed**: pause it, rewrite, resume (go-librespot reopens its device on
resume with the ALSA configuration read afresh); not built until George
accepts it.

**The players** (2026-11-18): **sofapi** and **guestpi** on 1.18.0's code
before its tag (core 1.17.0+git87, player git90, UI git86, system git22,
Shairport Sync 5.6.3-1; run 44391293146); **shelvespi** on 1.17.0 with the
Wi-Fi fix (core and player git65, run 44365618347); **bedroompi** on 1.17.0.
All on Testing, which offers 1.18.0. sofapi leads a group with shelvespi;
room correction on at sofapi, its Plexamp library lent, its Beszel agent
0.21.2-1 (uploaded); AirPlay on at guestpi only. Each has its own Lyrion
server. Lyrion stops on a player that leaves its sync (Lyrion's own).

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-11-18, after 1.18.0**: five merged worktrees and six branches removed
(here and on GitHub); HANDOFF 3,232 words to about 1,950, the finished
blocks moved verbatim to the archive; ADR-0175's and ADR-0184's index rows
brought up to date; the repository scan clean, except that the home
network's name was not checked (reading it on a player was refused). Still
owed: `docs/LESSONS.md` (5,272 words) cut back; the start-of-session set is
about 9,500 words.

Closed: 0-31 and 35 (13 with letters a-f); 22, 23, 27-31 and 35 on
2026-11-16 (George, with 1.17.0 on Stable), what each left above. Phases are
numbered consecutively without letters, each with a stable ID (George,
2026-10-13). **In progress: 32**, the library answers for itself
(`ph-library`, George 2026-11-16): ADR-0184's four steps (covers; the
artist, popular tracks and both sweeps; MusicBrainz ids; lyrics behind
LRCLIB's) in 1.18.0 on Testing, with gexis-plexamp 0.6.0; Findings 149,
150, 152 and 153, measured on George's library with his consent (counts
and timings only, no names, track listings or screenshots). Left: George
seeing Plex's lyrics on screen; the phase closes at his word.
Then 33 (Lyrion's own menus: the look), 34 (room correction in time,
research first), 36 (Glass, a finding first); MPD parked. `docs/DEVELOPMENT.md` holds each phase's
acceptance criteria.

- **A hum with the touch cable in** (sofapi, 2026-11-17): causes, tests and
  remedies in `docs/HARDWARE.md`; George's tests come first.

**Phases 22, 23, 27 to 31 and 35 closed 2026-11-16** (George, with 1.17.0
on Stable). Each one's *Closed* paragraph in `docs/DEVELOPMENT.md` says what
was left, and the to-do list carries it; their full notes are in the archive
(2026-11-16).
- **22, multiroom**: the measurement session (at 192 kHz the bar lost sync
  over Wi-Fi); Lyrion-app grouping back and forth with the player's.
- **23, AirPlay 2** (*Limited testing*): the test with an Apple device
  (to-do `ph23-test`), then T1-T9 to George and the mark removed.
- **27 and 28**: a card flashed from
  `image/deploy/2026-11-03-gexis-player-v1.12.1.img.xz`, set up without
  Plexamp or Beszel, updated, then reset for first use offering Plexamp; then
  R2D2's pi-gen container (8.9 GB) and build images (2.9 GB) removed.
  Plexamp played once on 0.5.1 and George's look at the Plugins page, on
  sofapi. ADR-0174's setup fix (`plugin_store.ADDED`) not built.
- **29, the bass**: not measured - the cuts read from CamillaDSP while music
  plays, the level against a meter, two sweeps' agreement at 60 dB, the
  stage's cost, the A/B bit-exactness. Heard thin by George (Finding 151);
  the cuts now designed from both speakers together, in 1.18.0. Owed:
  George's listening, the bass rise judged by ear.
- **A hum with the touch cable in** (sofapi, 2026-11-17): gone completely
  (George, 2026-11-21) with a high-speed (480 Mb/s) USB isolator on the DAC's
  cable, the DAC still at USB 2.0 with every rate; on the touch cable it did
  nothing. `docs/HARDWARE.md` and the FAQ corrected on `docs`; they reach
  `main` with the next release.
- **30, the full range** (*Limited testing*): George's run at Full range on
  sofapi; the stage's cost at 44.1/96/192 kHz; acceptance 2 as a finding.
  Phase 34 next for room correction, research first.
- **31, internet radio**: the follower's Stop on a follower running 1.17.0
  (to-do `ph31-regression-fixes`). `core/tests/test_main_order.py` reads
  `main()` for a name used before it is assigned (LESSONS 19).
- **35, a page from Home Assistant**: not yet on a player - the heat
  take-down, a USB keyboard's key, one page replacing another, the switch
  turned off while a page is up; acceptance 4 (192 kHz with room
  correction).

## 2026-11-21 — 1.18.1 on Stable, Phase 32 closed, George's checks closed; HANDOFF trimmed (moved verbatim)

**Testing: 1.18.1** (2026-11-21, serial 75; PR #109 merged by George,
bringing in #108): Spotify keeps playing on the lead through a group change
(ADR-0183, A; a join's pause 1.77 s on sofapi, accepted by George) and
go-librespot 0.10.7 in place of ADR-0181's development build - Spotify only
(George, 2026-11-21: the room fixes wait for Phase 37's release). 1.18.0
(2026-11-18, serial 74) brought Phase 32, the bass from both speakers
together, the Wi-Fi rescan fix and Shairport Sync 5.6.3. **Stable: 1.18.1**
(serial 18, promoted 2026-11-21 at George's word; both channels read back
with a good signature, `releases/latest` is r1.18.1 with its signed image).
George found the bass from both speakers and a Spotify group good by ear;
the play from an Apple device (Shairport Sync 5.6.3 and Phase 23's test) was
closed by George without being done, so AirPlay stays marked *Limited
testing* until one is. The plugin catalogue (serial
9) lists gexis-plexamp 0.6.0 (lowest release 1.18.0) and gexis-beszel
0.21.2-1.

(ADR-0147, ADR-0169). George closed the phone test of the
dialogs and the 31 October fixes unchecked (2026-11-21; both in every release
since 1.10.0). The mocked-screen checks

**Phases 22, 23, 27 to 31 and 35 closed 2026-11-16** (George, with 1.17.0
on Stable): what each left is in its *Closed* paragraph in
`docs/DEVELOPMENT.md` and on the to-do list; the list as it stood is in the
archive (2026-11-21).

**The Home Assistant integration's 0.7.0** (released 2026-11-16 at George's
word): internet radio, join and unjoin, the card's group. **Seen by George
in his Home Assistant 2026-11-21: all good.**

**Open, small:** a preview's download still holds the skin packs (1.1 of
1.2 GB) though `release.yml` excludes them; `gen_personalise.py` out of step since Phase 23;
the mocked Settings → Display showed two *Screen port* rows
(`screen_port`, `screen_port_info`), not yet looked at on a player.

- **Glass** (foonerd's Rust PeppyMeter, Finding 133) is **Phase 36**
  (`ph-glass`, George 2026-11-13): a finding first (Glass as released, a
  fork of ours, or our own engine), then an ADR. The PeppyMeter,
  PeppySpectrum and peppy_screensaver forks we pin were archived on
  2026-10-04; every pinned download from foonerd's repositories still matched
  its checksum on 2026-11-13 (130).

**The Home Assistant integration**: `gcarstoiu/gexis-player-homeassistant`
0.7.0 (local

2026-11-21, after 1.18.1**: `spotify-group-change` removed (its worktree,
here and on GitHub; GitHub removed `release-1.18.1` and
`bump-go-librespot-0.10.7` itself); HANDOFF brought to the current state, the
finished blocks moved verbatim to the archive; then, at George's word,
`bump-go-librespot-0.10.6` and `preview-1.18.1` deleted. Still owed: `docs/LESSONS.md` (5,272 words) cut back.

- **The visualiser made cheaper, the rest left** (Finding 134; George,
  2026-10-22: stop here): the needle and spectrum skins are unchanged - the
  present itself and the vendored engines' drawing (to-do `viz-cheaper`).

Closed: 0-31 and 35 (13 with letters a-f); 22, 23, 27-31 and 35 on
2026-11-16 (George, with 1.17.0 on Stable), what each left above. Phases are
numbered consecutively without letters, each with a stable ID (George,
2026-10-13). **In progress: 37**, room measurement
reworked (above). **32** (the library answers for itself) closed 2026-11-21
(George, with 1.18.1 on Stable); left: ADR-0184's amendment (timed lyrics
first) on `fix-lyrics-timed-first` (43de3d8b; 3,608 core tests pass),
previewed on sofapi after George's room run, which keeps the research build
until then. Then 33 (Lyrion's own menus: the look), 36 (Glass,
a finding first); MPD parked. 34 (room correction in time) closed
2026-11-21 without being built (George, on Finding 155). `docs/DEVELOPMENT.md` holds each phase's
acceptance criteria.

by eye), a timing mark on every sweep; the head's weight and finer bass
detail kept only if the data shows them better. **First step, on sofapi**:
the research build `ph37-research` (af7d1134, never released: five
positions, each sweep's deconvolved response kept in
`/var/lib/gexis/room-research/`, never a recording), installed 2026-11-20
14:29 at George's word, with his consent to keep the responses and copy them
(about 30 MB) to `~/projects/scratch/ph37/`; both copies deleted after the
analysis.

**The plugin catalogue** (Phase 24, closed 2026-10-31):
`gcarstoiu/gexis-plugins` (local `~/projects/gexis-plugins`; `tools/publish.sh`
with `GEXIS_CATALOGUE_GNUPGHOME=~/projects/gexis-catalogue-key`), serial 9
(2026-11-18): TV remote 0.1.1, Plexamp 0.6.0, Beszel and its hub 0.21.2-1;
its pull requests are George's to merge, or Claude's at his word (#18). The catalogue key's master and revocation
certificate wait in `~/projects/gexis-catalogue-key-for-george` until George
has them. Not yet seen on a player: the visualiser back after a real drop of
the TV's output; the store on a bar; setup writing a plugin record; Remove
with *Keep* off (ADR-0147, ADR-0169). The mocked-screen checks
(`~/projects/scratch/dpad`, `ph24`, `ph26/sources`, `ph26/blog`) build from
`~/projects/gexis-player-next` unless `WT` names another worktree.

## 2026-11-29 — Phase 37 from 2026-11-20 to 2026-11-26: the research runs, the decisions from mock-ups, the previews on sofapi, Finding 160, D10-D12; the room work held; the players of 2026-11-24; the routine's last line (moved verbatim)

**Phase 37, room measurement reworked** (`ph-room-measurement`, worktree
`~/projects/gexis-player-room`;
[ADR-0187](docs/decisions/0187-room-measurement-reworked-setup-check-five-positions-timing-mark.md)
accepted 2026-11-20): a setup check, five positions around the head, a
timing mark on every sweep. **George's two runs of 2026-11-23** on the
research builds: [Finding 158](docs/findings/158-room-measurement-five-positions-on-sofapi.md)
(the head at half the weight and the finer bass detail kept) and
[Finding 159](docs/findings/159-room-measurement-timing-marks-on-sofapi.md)
(D3's heights, 52 dB: D4 proven in the bass, both confirmed; from 2 kHz the
pair played reads 1-3 dB under the added, unexplained; above the bass the
check names places 3-5 worse, corrections following the microphone's
place; the level reading moved 0.9 dB with the head placed again). **George
decided the together sweeps go** (2026-11-23), built: both added from each
speaker's sweeps by their marks, the check's head playing a pair and
logging the gap (`sets` in the run's state, the phone's rows following;
`ph-room-measurement` e5799dc4); the start screen says about 20 minutes
(George, the same day).
Both runs' responses deleted here and on sofapi; the text results stay in
`~/projects/scratch/ph37/run/` (scripts in `check/`, `d4/`).
**The branch** = `next` + `room-checks` + `room-chart` + five positions +
the new design + George's notes (the distance step lit, the check's *of
4*, the chart's *Each position* switch, drawing C) + the timing mark and
the distance step's lead + the together sweeps gone; the manual, technical
guide and API updated; the manual's room picture retaken 2026-11-26.
**Decided from mock-ups and built the same day** (George; mock-ups in
`~/projects/scratch/ph37/variants/sheet/`): each speaker's tab the speaker
alone in the bass too, with a line in the legend (ADR-0186 D4-D5; `room-chart`
f4fcdd37 merged, 99652be9), and **the speaker check** as its own step 3 of 5
- whistles at the head for distance, wiring and level, left and right at 2,
a list with *Check again* / *Measure*, a swap or crossed wire waiting for
*Check again*, the louder speaker turned down by a CamillaDSP `Gain`
(ADR-0187 D1-D2, C1-C2, as built; ca235a95; ADR-0022 [H] for both, confirmed).
Tested in the made-up room only.
**Decided from a canvas of mock-ups and built the same evening** (George:
A, B, B): **the speakers aligned on their own**
([ADR-0188](docs/decisions/0188-speakers-aligned-on-their-own.md): a
*Speakers* card with its own switch, its delay and level heard with room
correction on or off, *Check the speakers* running the check alone - *Keep*,
or after a measurement it leaves behind *Keep and measure* - and an amber
note on room correction's card until measured again); **the ringing** as a
small card after the check and **a card per dip** on the correction
(ADR-0187 D7-D8; C6, C7 and C9 computed and logged); `ph-room-measurement`
d71d7110. The canvas (private, George's) also holds the panel's and the bar's
screens for the switch (ADR-0188 C6), not built until George has seen them.
**George's answers (2026-11-24):** the dips' wording as built; ADR-0022's
four entries appended; the panel and bar to be built as drawn; the preview
installed. **sofapi** ran it from 2026-11-24 06:43 (core, player and UI
1.18.2+git30.d71d711, run 45262635911, at George's word): its
measurement's 0.23 ms delay came across as the speakers' alignment,
switched on, no level. **George ran *Check the speakers* on its own** the
same day (14:35, kept): the left delayed 0.17 ms and turned down
1.8 dB, 5.8 cm; not stale.
**The panel and the bar built as drawn** (2026-11-24, 3d65d70e: the two
switches named side by side, the stale note in the last measurement's card,
*Measure or check, from your phone*); **installed on sofapi** 2026-11-24
16:41 at George's word (player and UI 1.18.2+git31.3d65d70, run
45335936759; the core unchanged at git30, restarted). **George's third run** (2026-11-25, on that preview, 60 dB at the seat, the
DAC's filter *Sharp roll-off*; kept): 22 minutes, the check 12½ of them;
the speaker check 4.4 cm, the left 0.13 ms later and 1.6 dB down, the right
way round; the bass's cuts as on 23 Nov (43, 46 and 57 Hz, -12 dB at 46);
at 0.2 s the ringing at 50 Hz about 30 dB lower; above the bass within
2.0 and 1.5 dB (from 2.5 and 3.0); the pair added against the played from
2 to 5 kHz at most 0.8 dB (1-3 dB on 23 Nov; the level and the DAC's
filter both changed since); positions 2-4 about 2 dB further from the
target at a filter's frequency, which one not logged. [Finding 160](docs/findings/160-room-measurement-as-shipped-at-60-db-on-sofapi.md). Its log lines in
`~/projects/scratch/ph37/run/journal-1125.txt`.
**George (2026-11-25):** the check's results kept always, and the pair
played at its head; ADR-0187 amended - the check lower only where its sweeps
lack room, the filter behind a worse place logged - and the ticks centred,
built on `ph-room-measurement` 01b0c582 (core tests pass; ticks checked in a
mocked render). **George decided (2026-11-25):** the check takes out what makes it worse
(ADR-0187 D11 - first written D9, a clash, renumbered; built 9f9db7ac), the positions drawn one move at a time (D10,
F; built 583c0dbc), the room page as three steps with a history to go back
to (ADR-0189, B and H2; built 3e74271d - see its *As built*; 3685 core
tests pass, checked in mocked renders of B1-B4 and H2a-d). **sofapi** on the preview from
2026-11-25 18:56 (core, player and UI 1.18.2+git36.24f4d1c, run
45668744414, at George's word; idle first, dry run, core restarted, no
warnings): everything above and D12. The 25 Nov measurement was seeded as
the history's first entry by the 17:29 preview (git35.3e74271). **George decided (2026-11-25):** a run short of
60 dB stops and asks (ADR-0187 D12, C14) - built 24f4d1ca (3686 core
tests pass; the screen checked in a mocked render). ADR-0022 appended
(George confirmed, 2026-11-25). **2026-11-26:** the panel's last
measurement's card cut its fifth row of corrections off halfway (sofapi's
measurement needs five); **George chose** that the list scrolls, faded at
the card's foot while more lies below - built 59c95db2, checked in mocked
renders at the top and scrolled to the end, not yet on sofapi. The manual's
room picture retaken from the test suite's made-up room on the mocked panel
(8308f580; generator `~/projects/scratch/ph37/variants/gen_manual_fixture.py`).
**Next:** Phase 37's acceptance 5, with George; the release.
**Before Phase 37 closes** (George, 2026-11-21; acceptance 5): the level at
the seat against a meter, and the equaliser's and multiroom's measurements
through the amplifiers - George present for each.

**Room work held for Phase 37's release** (George, 2026-11-21; the two
finished fixes went out in 1.18.2): `room-checks` (0aee0318, ADR-0185
D1-D3, amended by ADR-0187: D1's check moves into the setup check);
`room-chart` (ADR-0186; D4's edits uncommitted in its worktree, on hold; its
full-Both preview, run 44606811416, never to be installed).

**The players** (2026-11-24): **sofapi** on Phase 37's preview
(core 1.18.2+git30.d71d711, player and UI git31.3d65d70, 1.18.2 with Phase 37's branch;
go-librespot 0.10.7-4, Shairport Sync 5.6.3-1), room correction on, a USB
isolator on its DAC's cable, in no group since the group test of 21 Nov. On 23 Nov its DAC fell
silent after the install while sofapi showed the stream running; a USB
replug brought it back (Lesson 98, cause open). That DAC's own PCM filter
was *Filter off* through the 23 Nov measurements, which plays it quieter;
George set *Sharp roll-off* on 24 Nov. **shelvespi** on
1.18.0. **guestpi** and **bedroompi** not read since 18 Nov. All on Testing,
which offers 1.18.1. AirPlay on at guestpi only; sofapi's Plexamp library
lent, its Beszel agent 0.21.2-1. Each has its own Lyrion server. Lyrion
stops on a player that leaves its sync (Lyrion's own).

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-11-21, after 1.18.2** (#110): the five merged branches and
`release-1.18.2` deleted here and on GitHub; the 1.12.1 card image (1.1 GB)
and 1.16 GB of dangling images removed; the ADR index complete, ADR-0182,
0184 and 0185 brought to 1.18.2; the repository scan clean. Earlier the same
day: LESSONS.md cut to 4,948 words, HANDOFF trimmed, seven worktrees and
R2D2's pi-gen machinery (about 9 GB) removed.

## 2026-12-04 — 1.18.3 and 1.19.0 on Testing, Phase 38 from 2026-12-01 to 1.19.1 (the check, the build, George's tries, B14-B16, D6-D7), the routine's last line (moved verbatim)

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

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-11-29, weekly**: no merged branch or worktree to remove (the room's and
the research builds' branches wait for Phase 37); nothing in `image/deploy/`
or `packaging/out/`; the one dangling image is held by a container; HANDOFF
cut to current state (Phase 37's story to 26 Nov archived verbatim); four
long rows of the ADR index shortened (0175, 0184, 0186, 0187; the detail is
in `INDEX-FULL.md`); the repository scan clean since the last run.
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


## 2026-12-05 — 1.19.1 promoted to Stable; the Stable block it replaced (moved verbatim)

**Stable: 1.18.2** (2026-11-21; Testing serial 76, Stable
serial 19, both read back with a good signature; released without a preview
at George's word): timed lyrics first (ADR-0184 items 7-10), the room's two
held fixes (`fix-room-grouped-after-undo`, `fix-room-screens`), first use's
AirPlay tag, the upstream watch of Shairport Sync and NQPTP. Squeezelite is
-4 (BUILD-TRAPS; `packaging/revisions.json` with it). PR #110 merged by
George 2026-11-21; `main` into `docs` and `next`. AirPlay stays *Limited
testing*. The
integration's **0.7.1** (the card's transport under the cover at 345 px and
under) released 2026-11-21 as Latest.

## 2026-12-07 — 1.20.0 on Testing and Stable; the 1.19.1 blocks it replaced (moved verbatim)

**Testing: 1.19.1** (2026-12-03, serial 79, read back with a good
signature; notes approved by George): Spotify's *Starting volume* also
under Spotify Soloist's settings, the one value (ADR-0190 D7). PR #114
merged by George 2026-12-04; `main` into `docs` and `next`;
`release-1.19.1` and `soloist-start-volume` deleted. Before it on Testing:
**1.19.0** (2026-12-02, serial 78, PR #113: Phase 38, a plugin may stand in
for a built-in source, `replaces`) and **1.18.3** (serial 77, PR #112: a
skip or seek in a group no longer stutters, ADR-0166). Plugin catalogue
**serial 12** (Spotify Soloist 0.1.4).

**Stable: 1.19.1** (promoted 2026-12-05 at George's word, over waiting
for 1.20.0: Stable users get Spotify Soloist's way round Spotify's
refusals now; Stable serial 20, read back from `gh release download
channels` with a good signature; `releases/latest` is r1.19.1, its image,
checksum and signature served). README names it in PR #115, merged by
George 2026-12-05 (`main` into `docs` and `next` 2026-12-06, `readme-1.19.1`
deleted). Before it on Stable: 1.18.2 (archive, 2026-12-05 block). AirPlay
stays *Limited testing*. The integration's **0.7.1** (the card's transport
under the cover at 345 px and under) released 2026-11-21 as Latest.


## 2026-12-07 — Phase 37 closed with 1.20.0 on Stable: the blocks on the Lyrion bugs, the stutter, the margin, the takeover volume, Phase 37 and the release (moved verbatim)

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

**Merged into `ph-room-measurement`**: `room-checks` and `room-chart`. The
research builds' branches `ph37-research` and `ph37-research-2` (one commit
each, never released) stay until the phase closes.

## 2026-12-07 — the routine's last line it replaced (moved verbatim)

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-12-04, after 1.19.1's PR** (owed since 1.18.3 and 1.19.0): the D7
worktree and branch removed here and on GitHub; 760 MB of dangling images
pruned (the one left is held by two stopped containers); nothing in
`image/deploy/`, `packaging/out/` or the players' `/tmp/pv`; HANDOFF trimmed
(Phase 38's story, the 1.18.3 and 1.19.0 blocks and the routine's last line
archived verbatim); README's Roadmap brought to the wiki's; the ADR indexes
complete; nothing new under §3 since the last run.

## 2026-12-07 — Phase 38 closed: its HANDOFF block (moved verbatim)

**Phase 38, Spotify's own receiver** (`ph-soloist`, ADR-0190; started
2026-12-01 at the highest priority, George): Spotify refuses go-librespot's
key request for some accounts (go-librespot #279, Spotify-side). The core's
part out since 1.19.0; the plugin `gcarstoiu/gexis-soloist` (local
`~/projects/gexis-soloist`): **0.1.8 in the catalogue** since 2026-12-07
(serial 13; for 1.20.0 and later, 0.1.4 still offered to older players). Records: Findings
161-164, ADR-0190 (D1-D8 George's, C1-C10, B1-B19), ADR-0162 amended,
Lesson 99; research in `~/projects/scratch/room-research/`, working files
in `~/projects/scratch/spotify-keys/`. Recorded,
not fixed: Squeezelite's change of rate at once refused 2 in 10 with the
equaliser's stage on (a 5 s silence); the stage's restart at go-librespot's
seeks. Later: a second account, the hand-over to the phone, P4 (a refused
account playing; nothing public claims it until then). The story to
2026-12-03 is in the archive (2026-12-04 block), to 1.20.0 in ADR-0190.

## 2026-12-07 — 1.20.1 on Testing and Stable; the 1.20.0 block and the #120 item it replaced (moved verbatim)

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
(`release-1.20.0`) merged by George 2026-12-07; `main` merged into `docs`
and `next`, the release branch removed, the routine clean-up run the same
day.

- **#120, a plugin started at boot misses its settings** (2026-12-07,
  George: fix it for a 1.20.1). The core is `Type=simple`, so the plugins'
  units start about ten seconds before their environment files are written;
  Spotify Soloist on sofapi waited for its key from the 10:24 boot until its
  unit was restarted by hand at 18:22 (announced again, NRestarts 0). ADR-0088
  amended and the plugin contract with it; the fix on `fix-plugin-env-boot`
  (worktree `~/projects/gexis-player-fix-plugin-env`, 3773 tests pass), its
  preview built on GitHub. **sofapi on the preview** (gexis-core and
  gexis-player `1.20.0+git21.09ef2f1`, installed at George's word 18:59, dry
  run 2 upgraded, 0 removed): a core restart restarted no plugin; the reboot
  at 19:00:17 started the plugins 0.6-1.2 s after the core and before their
  files again (Soloist: no key yet), the files came at 19:00:34 and the core
  restarted Beszel, Plexamp and Soloist; Soloist announced at 19:01:01, no
  failed unit, NRestarts 0. Soloist's restart waited out the core's own
  ~21 s pause at its start, there before the fix too (this morning's boot:
  files 10:25:00, plugins served from 10:25:25). Next: George's look from
  the Spotify app, then the 1.20.1 notes for his approval.

## 2026-12-07 — after 1.20.1: Phase 38's and Phase 37's closing blocks and the 1.20.0 summary (moved verbatim)

**Phase 38 closed 2026-12-07** (George; `ph-soloist`, ADR-0190): the
hand-over to the phone tried by him and fine; a second account and P4 (a
refused account playing) not at hand - P4 a watch item, nothing public
claims it. The plugin `gcarstoiu/gexis-soloist` (local
`~/projects/gexis-soloist`). The equaliser's stage's two stops left as they
are: issues #117 (Squeezelite's change of rate at once, refused 2 in 10, a
5 s silence) and #118 (the restart at go-librespot's seeks). Its block is
in the archive (2026-12-07, Phase 38 closed).

**Released in 1.20.0 (2026-12-07)**, their stories in the archive (2026-12-07
block): Lyrion's three bugs (Finding 165, ADR-0191); the stage's missed
stop (ADR-0162, 2026-12-04); the takeover volume, the level playing leads
(ADR-0194; AirPlay 0.1.1 keeps the sender's level, untried with an Apple
device); the equaliser's 3 dB margin and its hidden setting `eq_margin`
(ADR-0162 C2-C3). **The stutter at a skip** closed for now (George,
2026-12-06: none heard with Soloist 0.1.7/0.1.8); the stage's stops and
returns are logged with their gaps, to match the next hiccup to its cause.

**Phase 37, room measurement reworked** (`ph-room-measurement`), closed
2026-12-07 with 1.20.0 on Stable (George): acceptance 1-4 met, 5 moved to
Phase 39. Findings 158-160 and 166, ADR-0186-0189 and ADR-0192; results and
scripts in `~/projects/scratch/ph37/`, the release drafts in `ph37/release/`.
Its story is in the archive (2026-12-07 block). The research builds'
branches `ph37-research` and `ph37-research-2` deleted at George's word
(2026-12-07), here and on GitHub, with their worktree.

## 2026-12-12 — 1.22.0 on Testing: the 1.21.0 and 1.20.1 blocks, Phases 40 and 41, the players and the clean-up (moved verbatim)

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

## 2026-12-12 — 1.22.1 on Testing: its preparation, the updater and dbus, idle CPU, the players and the clean-up (moved verbatim)

**Testing: 1.22.1** (2026-12-12, at George's word: serial 84, read back
from `gh release download channels` with a good signature; notes approved
by George 2026-12-12): the updater and dbus, idle CPU, the credits,
go-librespot 0.10.8, Shairport Sync 5.8.2 (below). Release run
48968408112, the tag on the credits commit (eecb9c88). **PR #127 waits
for George's merge.** 1.22.0 (Phase 41 and the Undo-group fix, serial 83,
PR #126, merged by George) before it.

**1.22.1** (George, 2026-12-12: go-librespot 0.10.8 and
Shairport Sync 5.8.2 go in 1.22.1). `release-1.22.1` (worktree
`~/projects/gexis-player-rel-1.22.1`) is `next` with `fix-credits`
(Wheaten among glass_templates' designers; the image's build tools as
Raspberry Pi OS ships them), `fix-updater-dbus` (below),
`bump-shairport-sync-5.8.2` (issue #125; #124's 5.8.1 superseded, its
release page gone), the bot's `bump-go-librespot-0.10.8` (PR #122) and
`fix-idle-cpu` (below). Preview run 48956612695. Notes approved by George
2026-12-12 and committed (503d8355; local suite 3,726 passed).
**The preview on sofapi and guestpi since 2026-12-12 10:56 / 10:57**
(George's word; dry runs 5 upgraded, none removed; core, meter and kiosk
restarted, NRestarts 0, no warning but guestpi's one lost go-librespot
connection during its restart; guestpi's Shairport Sync 5.8.2 owns its
D-Bus name and is advertised, go-librespot 0.10.8 answers; the kits
removed). The credits' go-librespot entry had kept ADR-0181's build and
its mirror link since 1.18.1: back to the release's, with a test on
mirror links (eecb9c88; local suite 3,727 passed); the first tag
(0714265f) was moved for it before its build uploaded anything. The
`inputs` mirror lacked Phase 41's 50 downloads (1.22.0 fetched them
upstream); filled 2026-12-12. **Next:** George merges PR #127; then
`main` into `docs` and `next`, #122 seen as merged (its commit comes
with the release; else closed with a note), #124 and #125 closed by the
PR, and the routine clean-up.

**The updater and dbus** (2026-12-11): 1.21.0's tested set moved `dbus`;
the update's restart step restarted `dbus.service` live and logind lost
the bus, so 1.22.0's install failed on guestpi at `systemd-inhibit` and
went back cleanly. guestpi and bedroompi rebooted, then updated. Fixed on
`fix-updater-dbus` (ADR-0105 amended 2026-12-12): a dbus change reboots,
and a hold logind cannot give no longer fails the install. Until 1.22.1, a
Testing player not restarted since 1.21.0 needs one restart to take 1.22.0.

**Idle CPU** (Finding 168, ADR-0196; sofapi, 2026-12-11/12): 67-73 % of
one core while anything animates (home's waiting rings, the idle screen's
weather icons), 16-20 % with nothing moving; standby with the output off
13 %, with the output on under the black cover 67 % (paused in 1.22.1);
the meter loop's 2 % ends in 1.22.1. Visible motion kept as it is (George,
2026-12-12, from Finding 168's figures and four options).

**The players** (2026-12-11): all four on 1.22.0 through their updaters
(George: all players); dpkg clean, the core up, NRestarts 0, no failed unit
but bedroompi's backlight (#119: its backlight refused a brightness write
at the core's start; cause not looked into). bedroompi is headless, its
visualiser off by design. sofapi: room correction on, Spotify Soloist
0.1.8 on with George's key, a USB isolator on its DAC's cable, the DAC's
PCM filter *Sharp roll-off*; once fell silent after an install while a
stream ran (Lesson 98, cause open); its DevTools port off again since
2026-12-12 09:21. AirPlay on at guestpi only. Each has its own Lyrion
server; Lyrion stops on a player that leaves its sync (Lyrion's own).

**Routine clean-up** (`docs/ROUTINE-CLEANUP.md`, George 2026-10-12): after
every merged release PR, otherwise weekly on Sunday evening. **Last run:
2026-12-12, after 1.22.0's PR #126**: the worktrees and branches of
`fix-undo-lyrion`, `ph-glass` and `ph-lyrion-menus` removed (here and on
GitHub), `release-1.22.0` here; Phase 41's dry-run downloads and skin zips
in scratch; dangling images (1.1 GB); free space 219 → 227 GB; nothing in
`image/deploy/`, `packaging/out/` or the players' `/tmp`; HANDOFF trimmed
(the 1.21.0 and 1.20.1 blocks, Phases 40 and 41, the old players block
archived verbatim); the ADR indexes complete (188); nothing to replace in
tracked files.

## 2026-12-18 — 1.23.0 on Testing: the 1.22.1 Testing block and 1.23.0's preparation (moved verbatim)

**Testing: 1.22.1** (2026-12-12, at George's word: serial 84, read back
from `gh release download channels` with a good signature; notes approved
by George 2026-12-12): the updater and dbus (ADR-0105 amended 2026-12-12:
a dbus change reboots; a hold logind cannot give no longer fails the
install), idle CPU (ADR-0196, Finding 168: animations paused under the
standby cover, the meter loop only for a listener; visible motion kept,
George 2026-12-12), the credits, go-librespot 0.10.8 and Shairport Sync
5.8.2. Release run 48968408112, the tag on the credits commit (eecb9c88).
**PR #127** merged by George; `main` merged into `docs` and `next`; #122
shown as merged, #124 and #125 closed. Not seen on a device: the dbus path
of a real update (tests only), music through AirPlay or Spotify Connect on
1.22.1. 1.22.0 (Phase 41 and the Undo-group fix, serial 83, PR #126)
before it.

**Next Testing: 1.23.0** (George, 2026-12-17: Testing to Stable, development
to Testing). `next` at 459a6ae8: Phase 42, ADR-0198's fixes (F1-F24, F26,
through `fix-preview`), ADR-0199's five groups (reviewed), and
`fix-glass-controls` (a skin's play, pause, stop, seek, shuffle and repeat
reach the core, ADR-0195 amended). Full core suite 4025 passed (one older
Wi-Fi test updated for D4, then green); UI build green. Preview release run
50104124334 building; then sofapi at George's word, the notes for his
approval, the tag and the release PR. Follow-ups: vite 8.3.3 -> 8.3.7
(Dependabot #64/#65, the dev server only, not shipped) on its own branch
after the release.

## 2026-12-21 — 1.23.0 merged: Phases 40, 41 and 42, the full check's fixes and the last clean-up (moved verbatim)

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

## 2026-12-22 — 1.23.1 on Testing: the rescan fix's block (moved verbatim)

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

## 2026-12-22 — the routine clean-up of 2026-12-21 (moved verbatim)

**Last run:
2026-12-21, after 1.23.0's PR #128**: the twelve `fix-*` branches of 1.23.0
and `release-1.23.0` removed with their worktrees (here and on GitHub), and
the audit's frozen copy (1.2 GB); the `gexis-deb-builder` and arm64 Debian
base images (1.5 GB; a local build makes them again); free space 162 → 163
GB; nothing in `image/deploy/`, `packaging/out/` or sofapi's `/tmp`, no
DevTools port or tunnel open (bedroompi and guestpi did not answer; shelvespi
only at George's word); HANDOFF trimmed (Phases 40, 41 and 42's blocks, the
full check's fixes and the last clean-up archived verbatim); README's
Roadmap brought in step with the wiki (balance on Testing); the ADR indexes
complete (192); nothing to replace in tracked files.

## Moved from HANDOFF.md on 2026-12-23 (after 1.23.2)

**1.23.1** (Testing 2026-12-22: serial 86, read back from `gh release
download channels` with a good signature; notes approved by George
2026-12-21): `fix-library-rescan` (ADR-0191 amended, C9-C11) - albums
Lyrion added lately open again after a scan of Lyrion's; seen by George on
sofapi 2026-12-21, merged into `next` (073963ef). Release run 50894436888,
the tag on the notes commit (87e1d55c); core suite 4037 passed on `next`
after the merge. **PR #130** merged by George 2026-12-22; `main` merged
into `docs` and `next`, `fix-library-rescan` and its worktree removed.

**Vite 8.3.7** (Dependabot #64/#65, its dev server only): `fix-vite`
(ea1c17f6), merged into `next` 2026-12-22; the panel's bundle builds
byte-identical to 8.3.3's. The alerts close when it reaches `main` with
the next release; `fix-vite` and `~/projects/gexis-fix-vite` go then.

**Last run:
2026-12-22, after 1.23.1's PR #130**: `fix-library-rescan` and its worktree
removed (`release-1.23.1` deleted by GitHub); a finished mock-up folder in
the session scratchpad; free space 173 GB; nothing in `image/deploy/`,
`packaging/out/` or sofapi's `/tmp`, no DevTools port, tunnel or script of
Claude's left; two dangling Docker images left (one used by stopped
containers, one of another project's); the ADR indexes complete (192);
nothing to replace in tracked files. Kept: `ph-eq-balance` and its
worktree until Phase 42 closes, `fix-vite` until it reaches `main`.

## Moved 2026-12-31: 1.23.0 to 1.24.1 on Testing, Phase 42, the players on 1.22.1

**Testing: 1.24.1** (2026-12-30: serial 90, read back with a good signature;
notes approved by George the same day): another source taking over takes the
Home Assistant dashboard down (ADR-0156 amended 2026-12-29). Tag on e0e29ca4,
release run 52765306806. PR #135 merged by George 2026-12-30, clean-up done.
**Not seen on a screen yet:** dashboard up,
connect Spotify, it goes; pause and resume, it stays.
**1.24.0** (2026-12-26: serial 89, read back from `gh release
download channels` with a good signature; notes approved by George the same
day): Phase 43, the song's waveform as the progress bar (ADR-0201), George happy with the preview,
its animation included. Tag on 18cd8227, release run 52014899923. PR #133
merged by George 2026-12-27; branch and worktree removed. guestpi
installed 1.24.0 by itself (automatic updates, 2026-12-27 03:27); sofapi has
the preview 1.24.0+git6 (c9647845) since 2026-12-29.

**Open before Stable:** on sofapi while it plays, Lyrion's own position
against the bar (`scratch/waveform/lag.py`), hi-res, DSD, very long songs,
cue sheets; the first waveform within 5 s (four real songs: 2.8, 4.2, 4.4,
5.2 s). Later: the Home Assistant card, in the integration's own release.
Kits: `~/projects/scratch/seek-ui/wave.sh`, `fit2.sh`, `man43.sh` (pictures).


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


**Phase 42, balance and a fuller equaliser** (`ph-eq-balance` in
`~/projects/gexis-player-ph42`; ADR-0197, Finding 169): in 1.23.0 on
Testing (1.23.2 on top), closing at Stable; the branch and its worktree
kept until then.
**Open:** the defaults by George's ear, the visualiser beside the stage.
Kit `~/projects/scratch/ph42/meas/`; research notes
`~/projects/scratch/ph42/research.md`.


**The players** (2026-12-12): all four on 1.22.1 through their updaters
(George: all players; 13:23-13:29, each gated and dry-run first: 2
upgrades on sofapi and guestpi, from the preview, 5 on shelvespi and
bedroompi, nothing removed, no Debian package, no reboot); dpkg clean, the
core and meter up, NRestarts 0, no warning but the old core's one lost
go-librespot connection during its upgrade (back in 5 s), no failed unit
but bedroompi's backlight (#119: its backlight refused a brightness write
at the core's start; cause not looked into).
