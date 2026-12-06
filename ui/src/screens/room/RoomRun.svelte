<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  The panel and the bars while the room is measured (ADR-0175; design/source/29
  N08-N12, B05, B06, B08; the words of design/source/30 §5): display only - the
  run is followed on the phone. What it is doing, a progress bar, the
  positions, what the sweeps sound like, and that sources can play again when
  it ends.
-->
<script>
  let { run, bar = false } = $props();

  //: An older core says nothing: five.
  const count = $derived(run.positions ?? 5);

  //: ADR-0188: the speaker check on its own - no positions to follow.
  const alone = $derived(run.mode === 'speakers');
  //: ADR-0192 C4: the work after the sweeps, named as on the phone.
  const head = $derived(alone ? 'Checking the speakers'
    : run.step === 'working' ? (run.checking ? 'Comparing before and after' : 'Working out the correction')
      : run.checking ? 'Checking the room' : 'Measuring the room');
  const speaker = (k) => (k === 'L' ? 'Left speaker' : k === 'R' ? 'Right speaker' : 'Both speakers');
  const line = $derived.by(() => {
    //: ADR-0187: the speaker check, before any position is measured.
    const at = run.setup ? 'Speaker check' : `Position ${run.position} of ${count}`;
    switch (run.step) {
      case 'level': return 'Finding the level · soft noise, getting louder';
      case 'place':
      case 'move': return `${at} · Moving the microphone`;
      case 'countdown': return `${at} · ${run.setup ? 'Whistles' : 'Sweeps'} in ${run.count}`;
      case 'timing': return `${at} · ${run.position === 1 ? 'Distance, wiring and level' : 'Left and right'}`;
      case 'far':
      case 'polarity':
      case 'swapped':
      case 'ready': return `${at} · On the phone`;
      case 'measure':
      case 'checking': return `${at} · ${speaker(run.speaker ?? 'L')}`;
      case 'working': return `All ${count} positions ${run.checking ? 'checked' : 'measured'}`;
      default: return 'Waiting for the phone';
    }
  });
  const pct = $derived(`${Math.round((run.progress ?? 0) * 100)}%`);
  const track = $derived(Array.from({ length: count }, (_, k) => k + 1).map((i) => ({
    n: i, state: i < run.position || run.step === 'working' ? 'done' : i === run.position ? 'now' : 'next',
  })));
</script>

{#snippet phoneGlyph(size)}
  <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="7" y="2.5" width="10" height="19" rx="2.5"></rect><path d="M11 18.5h2"></path></svg>
{/snippet}

<div class="run" class:run--bar={bar} role="status" aria-live="polite">
  {#if bar}<div class="ground"></div>{:else}<div class="weave"></div>{/if}
  <div class="veil"></div>
  {#if bar}
    <div class="row">
      <div class="left">
        <span class="mark">Room correction</span>
        <div class="head">{head}</div>
        <div class="quiet">Please keep quiet throughout</div>
      </div>
      <div class="right">
        <div class="line">{line}</div>
        <div class="bar"><div class="bar__fill" style="width:{pct}"></div></div>
        <div class="follow">{@render phoneGlyph(22)}<span>{alone ? 'Short whistles from each speaker.' : 'The sweeps rise to a high whistle.'} Follow it on the phone.</span></div>
      </div>
    </div>
  {:else}
    <div class="stack">
      <span class="mark">Room correction</span>
      <div class="head">{head}</div>
      <div class="quiet">Please keep quiet throughout</div>
      <div class="block">
        <div class="line">{line}</div>
        <div class="bar"><div class="bar__fill" style="width:{pct}"></div></div>
        {#if !alone}
          <div class="track">
            {#each track as t (t.n)}
              <span class="pos pos--{t.state}"><span class="pos__seg"></span>{t.n}</span>
            {/each}
          </div>
        {/if}
      </div>
      <div class="notes">
        <span>{alone ? 'Short whistles from each speaker, a few seconds at a time.' : 'The sweeps rise from a low rumble to a high whistle.'}</span>
        <span class="follow">{@render phoneGlyph(24)}<span>Follow it on the phone. Sources can play again when it ends.</span></span>
      </div>
    </div>
  {/if}
</div>

<style>
  .run {
    position: absolute;
    inset: 0;
    z-index: 60;
    overflow: hidden;
    background: var(--bg-base);
    color: var(--ink);
    user-select: none;
  }
  .weave {
    position: absolute;
    inset: -90px;
    background: repeating-linear-gradient(var(--weave-angle), var(--bg-weave-a) 0 48px, var(--bg-weave-b) 48px 96px);
    filter: blur(70px);
    transform: scale(1.14);
  }
  .ground {
    position: absolute;
    inset: 0;
    background: var(--c-weave-m);
  }
  .veil {
    position: absolute;
    inset: 0;
    background: var(--cover-veil-deep);
  }
  .stack {
    position: relative;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 22px;
    padding: 0 120px;
    box-sizing: border-box;
    text-align: center;
  }
  .mark {
    font-family: var(--font-mono);
    font-size: 15px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    white-space: nowrap;
    color: var(--accent-lms);
  }
  .head {
    font-size: 64px;
    font-weight: 800;
    letter-spacing: -0.02em;
    line-height: 1.05;
  }
  .quiet {
    font-size: 26px;
    font-weight: 600;
    white-space: nowrap;
    color: var(--ink-body);
  }
  .block {
    display: flex;
    flex-direction: column;
    gap: 14px;
    width: 640px;
    margin-top: 18px;
  }
  .line {
    font-family: var(--font-mono);
    font-size: 22px;
    letter-spacing: 0.04em;
    color: var(--ink);
  }
  .bar {
    position: relative;
    height: 12px;
    border-radius: var(--r-6);
    background: var(--rc-run-track);
  }
  .bar__fill {
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    border-radius: var(--r-6);
    background: var(--accent-lms);
    transition: width 300ms ease;
  }
  .track {
    display: flex;
    gap: 6px;
  }
  .pos {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    font-family: var(--font-mono);
    font-size: 14px;
    color: var(--ink-quiet);
  }
  .pos--now {
    color: var(--ink);
  }
  .pos__seg {
    width: 100%;
    height: 4px;
    border-radius: 2px;
    display: block;
    background: var(--c-ink-12);
  }
  .pos--done .pos__seg {
    background: var(--accent-lms);
  }
  .pos--now .pos__seg {
    background: var(--c-lms-50);
  }
  .notes {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
    margin-top: 22px;
    font-size: 20px;
    color: var(--ink-muted);
  }
  .notes > span {
    white-space: nowrap;
  }
  .follow {
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 20px;
    color: var(--ink-muted);
  }
  .follow span {
    white-space: nowrap;
  }
  .follow svg {
    flex-shrink: 0;
  }

  /* -- the bars: one row -- */
  .row {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    gap: 56px;
    padding: 0 64px;
    box-sizing: border-box;
  }
  .left {
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .run--bar .head {
    font-size: 48px;
    white-space: nowrap;
  }
  .run--bar .quiet {
    font-size: 22px;
  }
  .right {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .run--bar .line {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .run--bar .follow {
    margin-top: 0;
    font-size: 19px;
  }
  .run--bar .follow span {
    overflow: hidden;
    text-overflow: ellipsis;
  }
</style>
