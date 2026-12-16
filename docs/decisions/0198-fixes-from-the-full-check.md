# ADR-0198 — Fixes from the full check of 2026-12-15

**Status:** **Accepted** 2026-12-16. George asked for a full multi-agent
check of the player (2026-12-15) and, shown its overview, chose to fix every
high and medium finding together; how each is fixed is Claude's (the
technical calls), shown to him on a preview before any release.
**Amends:** [ADR-0141](0141-picture-and-sound-on-different-hdmi-ports.md) D5 (F1, F4),
[ADR-0045](0045-bluetooth-pairing-confirmation.md) (F17), [ADR-0115](0115-the-lyrion-server-as-a-plugin.md)
decision 14 (F18), [ADR-0083](0083-a-backup-leaves-the-device.md) (F11, F20),
[ADR-0166](0166-multiroom-for-every-source.md) D4 (F13),
[ADR-0197](0197-balance-and-a-fuller-equaliser.md) (F24-F26).

## Context

- **The check:** read-only, on a frozen copy of `ph-eq-balance` at
  47d6a970 (released `main`, `next` and the unreleased Phase 42), in 14
  areas: the core in ten parts, the panel, the phone and bars, packaging
  and the image, and the public documents against the code. Each finding
  above low was given to one or two verifiers told to refute it from the
  code; two were refuted, none stayed critical. 8 high, 18 medium and 43 low
  survived. Nothing ran on a device. The report stays off the repository
  until the fixes are released; Finding 171 records it then.
- **Known issues excluded:** #117, #118, #119 and the stutter at Spotify
  song changes under investigation.

## Decision

Each fix below states the behaviour after it. F1-F23 are in released
versions and go out in one patch release; F24-F26 are Phase 42's and go
into it before it ships.

**Volume**
- **F1 - Fixed volume belongs to the output it was chosen for** (high). An
  output standing in for a missing one (a USB DAC or optical adapter off,
  unplugged or not yet found at boot, as well as HDMI) never inherits Fixed:
  it plays at the Starting volume with its own control, as D5 of ADR-0141
  already does for HDMI. The stored choice is untouched and comes back with
  its output.
- **F2 - A group member's output change never ends at full scale** (high).
  The volume mode of the new output is applied when the output changes,
  whatever the group's mirrored state says; a new output that is not Fixed
  starts at the Starting volume.
- **F3 - The Starting-volume guard holds from the first moment of a
  takeover** (high). It is armed before the takeover's first write and
  before any report from the app is followed; a report that arrives before
  is held to the cap like any other.
- **F4 - The jack standing in for a Fixed HDMI output starts at the
  Starting volume**, never at a paused app's level.
- **F5 - Changing Maximum volume or the Volume curve keeps a mute.**
- **F6 - With two Bluetooth phones, the level follows the one playing**: a
  second phone connecting does not set it, and the panel keeps driving the
  phone that plays.
- **F7 - The phone's volume bars move the level on a drag along them or a
  tap**, not on the first touch: a scroll or a swipe that starts on one
  scrolls the page or closes the sheet.
- **F8 - A mute from a Lyrion app or Home Assistant mutes the output**;
  unmute brings the level back.

**Sources and room correction**
- **F9 - Reclaim Lyrion only when another source's session ended**, never
  after Lyrion itself was switched off, nor after a change of output or
  volume type.
- **F10 - A Cancel at any moment never leaves the player held**: a second
  one never interrupts putting the player back after a room run, and one
  that arrives while the microphone is being prepared starts nothing (the
  report's L5, the same risk); the device is always released and the
  level restored.
- **F11 - Backups carry room correction's history**, so a restored player
  keeps its earlier measurements and the one in use.
- **F12 - A calibration file is read in linear time**; a line no
  microphone file has is refused quickly.

**Groups**
- **F13 - When a one-server group's leader leaves Lyrion, its members follow
  it** to the group's stream instead of staying on paused Lyrion (high).
- **F14 - A member does not take the leader's own unsync for an app's**
  while the group's chain changes.
- **F15 - The group client's latency is worked out at the stream's rate**,
  so a pause or resume does not restart it.
- **F16 - A member whose Lyrion player is not known yet does not move the
  group's chain.**

**The device**
- **F17 - Every new Bluetooth device is confirmed on the panel before it
  plays** (high), including one that pairs without a code; an untrusted
  device is not authorised for audio (ADR-0045 as amended 2026-10-07).
- **F18 - Steps run as root never follow links in folders another account
  owns** (high): Lyrion's folders before its start and at install,
  go-librespot's configuration; a link there is refused.
- **F19 - The group pipe is opened only if it is one**, without following
  a link.
- **F20 - While the setup network is up, it reaches only setup**: the file
  shares and every service but the setup page are closed to it.
- **F21 - A screen found on the other port is moved there once**: after a
  revert, the player keeps the reverted setting until the owner chooses.
- **F22 - A plugin never stops the core from starting** (high): one whose
  settings are refused at start runs without them and is shown as needing
  attention.
- **F23 - Plex albums match on the full title first**, the year where one
  is given, so volumes and editions keep their own covers.

**Phase 42 (ADR-0197)**
- **F24 - A restart never changes the level heard with loudness on**
  (high): the give-back at start is worked out from the level in force.
- **F25 - The stage's place in the chain and the engine read Fixed the same
  way**: from the volume type in force, so loudness is either heard or not
  in the chain, never half of each.
- **F26 - The equaliser's channel is chosen only when a setting is picked**,
  never by the owner's own edits.

## Consequences

- Fixes on their own branches from `main` (F1-F23) and on `ph-eq-balance`
  (F24-F26); one preview merges them for sofapi, which keeps Phase 42.
- Each fix comes with a test that fails without it. The 43 low findings
  stay in the report for later.
- Public documents change where a fix alters what a user sees (F7, F17,
  F20, F21, F22).
