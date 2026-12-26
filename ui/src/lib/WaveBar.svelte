<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  The progress bar as the song's waveform (ADR-0201), growing out of the
  plain bar when the values come. It fills its parent's width, `height` high
  and centred on the parent, and takes no touch: the parent is the slider.

  The played part is the same shape in the accent, uncovered by two shifts
  that cancel out - the compositor's work alone (Finding 057). The shape is
  drawn again only while it changes.
-->
<script>
  import { onDestroy, untrack } from 'svelte';
  import { bars, solid } from './wave.js';

  let { values = null, look = 'solid', percent = 0, held = false, height = 48, plain = 12, bar = 4, gap = 3,
    //: Where the waveform's middle stands above the plain bar's.
    lift = 0, accent = 'var(--src-accent)', ground = 'var(--c-ink-26)' } = $props();

  const GROW_MS = 900;
  const CHANGE_MS = 500;
  //: The state has no key for a moment between two songs: a waveform that is
  //: already kept follows without the bar showing between them.
  const HOLD_MS = 300;

  let width = $state(0);
  let from = $state.raw(untrack(() => values));
  let to = $state.raw(untrack(() => values));
  let t = $state(1);
  let frame = 0;
  let hold;

  const still = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null;

  function turnInto(next) {
    if (next === to) return;
    cancelAnimationFrame(frame);
    // Stopped half-way, it starts from the nearer end.
    from = t >= 0.5 ? to : from;
    to = next;
    if (still?.matches || !width) {
      from = next;
      t = 1;
      return;
    }
    const ms = from ? CHANGE_MS : GROW_MS;
    const start = performance.now();
    t = 0;
    const tick = (now) => {
      t = Math.min(1, Math.max(0, (now - start) / ms));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
  }
  $effect(() => {
    const next = values;
    untrack(() => {
      clearTimeout(hold);
      if (next) turnInto(next);
      else if (to) hold = setTimeout(() => turnInto(null), HOLD_MS);
    });
  });
  onDestroy(() => {
    cancelAnimationFrame(frame);
    clearTimeout(hold);
  });

  const d = $derived(!width ? '' : (look === 'bars' ? bars : solid)({ from, to, t, width, height, plain, bar, gap }));
  //: 0 plain, 1 a waveform: the centre line, and the lift.
  const wave = $derived((from ? 1 - t : 0) + (to ? t : 0));
</script>

<div class="wave" bind:clientWidth={width} style:height={`${height}px`} style:--pos={`${percent}%`}
  style:margin-top={`${-height / 2}px`} style:transform={`translateY(${-lift * wave}px)`} class:is-held={held} aria-hidden="true" data-dpad-box>
  {#if width}
    <svg {width} {height} style:fill={ground}><path {d} /></svg>
    <span class="played"><span class="back"><svg {width} {height} style:fill={accent}><path {d} /></svg></span></span>
    {#if look !== 'bars'}<span class="line" style:opacity={0.35 * wave}></span>{/if}
  {/if}
</div>

<style>
  .wave {
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    border-radius: var(--r-14);
    pointer-events: none;
  }
  svg {
    position: absolute;
    left: 0;
    top: 0;
    display: block;
  }
  .played,
  .back {
    position: absolute;
    inset: 0;
    display: block;
    transition: transform 500ms linear;
    will-change: transform;
  }
  .played {
    overflow: hidden;
    transform: translateX(calc(var(--pos) - 100%));
  }
  .back {
    transform: translateX(calc(100% - var(--pos)));
  }
  .is-held .played,
  .is-held .back {
    transition: none;
  }
  .line {
    position: absolute;
    left: 0;
    right: 0;
    top: calc(50% - 1px);
    height: 2px;
    background: var(--ink);
  }
</style>
