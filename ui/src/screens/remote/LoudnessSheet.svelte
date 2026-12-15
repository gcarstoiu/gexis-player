<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Loudness's sheet on the phone (ADR-0197 G10), from the volume row's
  Loudness chip: its slider, Off to 10 dB, where it starts, and the way to
  that in Settings while it is on. The EQ sheet's frame: the handle, the
  scrim and a swipe down close it.
-->
<script>
  import LoudnessQuick from '../eq/LoudnessQuick.svelte';

  let { open = false, onclose = () => {}, onstart = () => {} } = $props();

  // ── The swipe down ──────────────────────────────────────────────────────
  //: Below this a gesture has not said what it is yet; past it a sideways
  //: one is not the sheet's and a downward one pulls it.
  const DECIDE_AT = 12;
  //: Pulled further than this, or flicked, the sheet closes; short of it, it
  //: goes back.
  const CLOSE_AT = 80;
  const FLICK = 0.5; // px/ms, downwards
  //: The gesture in progress; nothing draws from it.
  let gesture = null;
  //: How far the finger has pulled the sheet down, while it does.
  let pull = $state(null);
  //: A pull ends with a click on whatever it started on; this is when the
  //: last one ended, so that click is not a tap.
  let pulled = 0;

  function grab(event) {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    // The slider's own: a drag on it is never the sheet's.
    if (event.target.closest?.('input[type="range"]')) return;
    gesture = { id: event.pointerId, x: event.clientX, y: event.clientY, trail: [], decided: false };
  }
  function drag(event) {
    if (!gesture || event.pointerId !== gesture.id) return;
    const dx = event.clientX - gesture.x;
    const dy = event.clientY - gesture.y;
    if (!gesture.decided) {
      if (Math.max(Math.abs(dx), Math.abs(dy)) <= DECIDE_AT) return;
      if (dy <= 0 || Math.abs(dx) > dy) {
        gesture = null;
        return;
      }
      gesture.decided = true;
      event.currentTarget.setPointerCapture(event.pointerId);
    }
    pull = Math.max(0, dy);
    // Its last 100 ms, for the speed it is let go at.
    const trail = gesture.trail;
    trail.push([event.timeStamp, pull]);
    while (trail.length > 2 && event.timeStamp - trail[0][0] > 100) trail.shift();
  }
  function release(event, cancelled = false) {
    if (!gesture || event.pointerId !== gesture.id) return;
    const { decided, trail } = gesture;
    gesture = null;
    const [t0, y0] = trail[0] ?? [0, 0];
    const [t1, y1] = trail.at(-1) ?? [0, 0];
    // A finger that stopped before it let go did not flick.
    const v = event.timeStamp - t1 > 100 || t1 <= t0 ? 0 : (y1 - y0) / (t1 - t0);
    if (!decided) return;
    pulled = Date.now();
    if (!cancelled && (pull > CLOSE_AT || v > FLICK)) onclose();
    pull = null;
  }
  function notTapped(event) {
    if (Date.now() - pulled > 320) return;
    event.stopPropagation();
    event.preventDefault();
  }
</script>

<div class="scrim" class:is-open={open} role="presentation" onclick={onclose}></div>
<div class="sheet" class:is-open={open} class:is-pulled={pull !== null} role="dialog" aria-label="Loudness"
     aria-hidden={!open} inert={!open} style:transform={pull !== null ? `translateY(${pull}px)` : null}
     onpointerdown={grab} onpointermove={drag} onpointerup={(e) => release(e)}
     onpointercancel={(e) => release(e, true)} onclickcapture={notTapped}>
  <button class="handle" type="button" aria-label="Close" onclick={onclose}></button>
  <LoudnessQuick host="sheet" {onstart} />
</div>

<style>
  .scrim {
    position: absolute;
    inset: 0;
    z-index: 50;
    background: var(--c-dark-04080a-55);
    opacity: 0;
    pointer-events: none;
    transition: opacity 260ms ease;
  }
  .scrim.is-open {
    opacity: 1;
    pointer-events: auto;
  }
  .sheet {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 51;
    background: var(--bg-panel);
    border-top: 1px solid var(--c-ink-16);
    border-radius: var(--r-card) var(--r-card) 0 0;
    padding: 10px 16px calc(22px + env(safe-area-inset-bottom, 0px));
    display: flex;
    flex-direction: column;
    gap: 14px;
    box-shadow: 0 -10px 32px var(--c-black-60);
    transform: translateY(calc(100% + 24px));
    transition: transform var(--remote-slide);
    /* Down is the sheet's; the slider takes its own. */
    touch-action: pan-x;
  }
  .sheet.is-open {
    transform: translateY(0);
  }
  /* Where the finger is. */
  .sheet.is-pulled {
    transition: none;
  }
  /* Drawn 36 x 4, touched 52 x 20. */
  .handle {
    align-self: center;
    width: 52px;
    height: 20px;
    margin: -8px 0;
    padding: 0;
    border: 0;
    background: none;
    display: grid;
    place-items: center;
    cursor: pointer;
  }
  .handle::before {
    content: '';
    width: 36px;
    height: 4px;
    border-radius: 2px;
    background: var(--c-ink-24);
  }
</style>
