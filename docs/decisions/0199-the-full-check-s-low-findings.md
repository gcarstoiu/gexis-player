# ADR-0199 — The full check's low findings

**Status:** **Accepted** 2026-12-16. The low findings of the full check of
2026-12-15 (ADR-0198's context), fixed in five groups that ship with
Phase 42 (George, 2026-12-16). George decided L17's scope the same day; the
rest are technical calls, shown to him on a preview.
**Amends:** [ADR-0197](0197-balance-and-a-fuller-equaliser.md) C17 (A3),
[ADR-0170](0170-plugins-that-ask-for-more.md) decision 7 (D7).

## Context

43 low findings; two were already fixed by ADR-0198 (F10, F18). The 28 never
verified were given each to a skeptic on the code as it stands with
ADR-0198's fixes (2026-12-16): 26 confirmed or plausible, one refuted as a
defect (kept as hardening, E5), one in part. The report stays off the
repository until the fixes ship (ADR-0198).

## Decision

Each item states the behaviour after its fix, with a test that fails before
it where the fix is in code.

**A - The stage and the volume (in Phase 42)**
- **A1** A change of level never ends at a step of a give-back's walk: the
  walk and a ramp end at the ramp's target.
- **A2** A change made while a stream starts is given back only once the
  stage has it, never louder by its headroom first.
- **A3** The headroom is reckoned at each band's own centre as well as on
  the curve's spacing, so a narrow boost cannot clip unseen (C17).
- **A4** A malformed stored equaliser state is read leniently, its bad
  parts dropped and logged; the core always starts.
- **A5** The loudness slider builds a change on the value being applied,
  not the core's last.
- **A6** A parametric point moves only once the finger has moved a few
  pixels, by the finger's travel, not to its position (C9's limit kept).
- **A7** The manual says what turning loudness or crossfeed on or off does
  when it brings the stage in or out.

**B - Sources and robustness**
- **B1** The room's level step asks to try again when the sweep is not
  well over the room's own noise (ADR-0187 D12's rule).
- **B2** A Bluetooth source with no player is let go when it disconnects.
- **B3** A queued source switched off or gone while it waited is not given
  the device.
- **B4** A station tap whose release ran out of time leaves nothing of the
  old station playing.
- **B5** The core's system-bus connections close when their watch ends.
- **B6** The group's feeder finds the pipe again after snapserver restarts.
- **B7** One malformed status from another device is skipped; the group's
  handling goes on.
- **B8** While the cache is compacted, a note read is a miss and a write
  waits for the next; the core does not stall.
- **B9** A restore that fails part-way leaves the settings as they were,
  still writable.
- **B10** A member follows the leader's chain back as well as away (next to
  ADR-0198 F14).

**C - Plugins**
- **C1** A plugin's release wait is a finite number of seconds up to a
  maximum, stated in the contract.
- **C2** Every valid plugin id announces.
- **C3** An upload is streamed to disk, one at a time, its manifest
  bounded in size.
- **C4** A damaged or cut-short package is refused with its reason, its
  whole archive read before it is accepted.
- **C5** A plugin's connection to the core is the plugin its unit runs,
  whatever it says it is. **Plugins keep the API on the device as today**
  (George, 2026-12-16; ADR-0028, ADR-0170).
- **C6** Reserved names are refused as versions.
- **C7** A plugin's switch is its own row.
- **C8** The catalogue's background loop survives any error, and checks
  the signature before reading the list.
- **C9** The plugin guide, the contract and the technical guide say what
  the code does (restart timing, unknown events, the events and commands,
  the announce limits).

**D - The device and the system**
- **D1** An NFS server's root export is kept as given.
- **D2** The artwork sweep reads an artist's whole catalogue, a page at a
  time, at MusicBrainz's pace.
- **D3** The problem report leaves out USB devices' serial numbers.
- **D4** Setup's Wi-Fi join changes only the profile it made.
- **D5** A picture too large to decode safely is skipped.
- **D6** The cable that keeps its link but loses its address gives the
  Wi-Fi back after a grace (ADR-0123 as amended).
- **D7** Raw USB access goes only to plugins granted it, through a group of
  its own (ADR-0170 decision 7's "a group the grant adds").
- **D8** The boot partition's command line is written only when it changes,
  and durably.
- **D9** The packages' revision test covers their install scripts; Lyrion's
  first prefs carry decision 19's memory setting.

**E - The phone and the panel**
- **E1** After a core restart the panel reports what it shows again.
- **E2** A queue row is removed by its track, not a position that moved.
- **E3** A reconnecting phone is told when the panel's pointer is over a
  text field.
- **E4** A D-pad press that hangs gives up after a moment; later presses do
  not wait for it or replay in a burst.
- **E5** Another player's address is drawn as a link only when it is a web
  address.

## Consequences

- Group A on `ph-eq-balance`; B-E on their own branches from the fixes'
  preview, merged into Phase 42 once ADR-0198's patch release is in it.
- Public documents change where a user sees a change (A7, C9, D5, D7).

## Reviewed 2026-12-17

Each group's branch read by a reviewer of its own on the code, its tests
run against the code before the fixes (each fix's test fails there). Every
item does what it says. What the reviews found, fixed on the same branches
with a test each:

- **A2** a restart while a stream starts gives back at once; **A3** a
  shelf too close to flat adds no point; **A5** a send that fails forgets
  only itself; the manual's Balance and equaliser switch say when the output
  reopens; ADR-0197 C17's note.
- **B2** a transmitter goes with its transport while a phone's player is
  known; **B6** no feeder started once the server is going down.
- **C1** a wait past a float's range is refused as too long.
- **D2** MusicBrainz's special-purpose artists passed over; **D3** wwn-,
  ata-, nvme-, mmc- and scsi- disk names scrubbed; **D4** Forget deletes
  every profile of the network; **D5** a picture too large to decode never
  handed to the panel, and above 50 MP a sequential JPEG decoded at a
  fraction, any other picture passed over (200 MB at most).
- **E2** a row's check and its command held together.

Left as they are (low, outside the items or older than them): a shipped
plugin's unit can still say it is another shipped plugin (a manifest field
naming the adapter's unit would close it); a pid reused between
`SO_PEERCRED` and `/proc`; uploads and catalogue installs sharing no lock;
B7's checks not reaching a peer's `/state`; B8's key listing still waiting
on the compaction; B9's folder modes after the settings swap; A6's other
axis still snapped; B1's wording in a noisy room, a decision for George.
