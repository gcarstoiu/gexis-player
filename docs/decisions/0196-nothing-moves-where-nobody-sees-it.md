# ADR-0196 — Nothing moves where nobody sees it

**Status:** **Accepted** 2026-12-12 (Claude's, as changes that alter nothing
seen; George asked for idle CPU lowered without losing function, speed or
looks, 2026-12-11). Visible motion stays as it is (George, 2026-12-12).
**Relates to:** [ADR-0135](0135-display-standby.md) (standby),
[Finding 118](../findings/118-the-hidden-library-over-an-hour.md),
[Finding 168](../findings/168-idle-cpu-on-the-panel.md).

## Context

Finding 168: an idle panel costs 67-73 % of one core while anything
animates, 16-20 % with nothing moving. Two parts of that buy nothing
anyone sees.

## Decision

1. **The page pauses its animations under the standby cover.** While the
   panel is in standby, `html.standby-up` sets every animation's play
   state to paused; they resume as the cover goes. Where standby leaves
   the output on (a DSI panel, a TV carrying the sound) this is about 54
   points of one core for every hour of standby. Pages from elsewhere in an
   iframe keep their own.
2. **The meter service reads only for someone.** Its 30 Hz loop waits
   while no WebSocket client is connected and no PeppyMeter target is
   set, and starts again with the first client.

## Not changed

- **The Glass host's 10 Hz loop** (0.8 %): its reads are already gated on
  change times; a slower loop would delay the visualiser.
- **Visible motion** (the waiting rings, the weather icons): George kept
  it as it is (2026-12-12), from the costs in Finding 168 and four options
  (as now; *Static* stilling the rings too; motion in moments; fewer
  updates a second). *Weather icon motion* (Finding 118) unchanged.
