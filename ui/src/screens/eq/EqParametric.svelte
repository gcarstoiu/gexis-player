<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  A parametric setting's free bands (ADR-0197 G3, G4; Phase 42's mock-ups):
  the true response on a 20 Hz - 20 kHz graph in the Ridge look, one numbered
  point for each band - dragged for frequency and gain at once - and the
  chosen band's type, frequency, gain and width on steppers, for exact
  values and the D-pad. *Channel* edits both sides together or one; the
  other side's curve is dashed where it differs.

  Panel and bars: the graph, the band chips with Add and Remove, then the
  controls. Phone: a small curve, then one row for each band; the chosen
  row opens with the same controls.
-->
<script>
  import {
    SPAN, TYPES, TYPE_NAMES, freeBand, freqText, fOf, gainText, qText, response, stepFreq, stepGain, stepQ,
    valueInk, xOf,
  } from '../../lib/equaliser.svelte.js';
  import { holdPoint } from './pointDrag.js';

  let {
    pbands,
    limits = { bands: 12 },
    surface = 'panel',
    disabled = false,
    channel = $bindable('both'),
    onchange,
    onend,
  } = $props();

  const phone = $derived(surface === 'phone');
  const bar = $derived(surface === 'bar');
  const id = `pq${Math.random().toString(36).slice(2, 8)}`;
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const linked = $derived(same(pbands.left, pbands.right));
  //: The side drawn and edited: Right shows the right's; Both and Left the left's.
  const bands = $derived(channel === 'right' ? pbands.right : pbands.left);
  const other = $derived(channel === 'right' ? pbands.left : pbands.right);
  let chosen = $state(0);
  const sel = $derived(bands.length ? Math.min(chosen, bands.length - 1) : -1);
  const band = $derived(sel >= 0 ? bands[sel] : null);
  const curve = $derived(response(bands));
  const otherCurve = $derived(!linked ? response(other) : null);
  const full = $derived(bands.length >= (limits?.bands ?? 12));

  //: The sides as the change leaves them: Both edits the two together.
  function put(list) {
    const next = channel === 'both' ? { left: list, right: list }
      : channel === 'left' ? { left: list, right: pbands.right } : { left: pbands.left, right: list };
    onchange?.(next);
  }
  function edit(i, change) {
    if (disabled) return;
    put(bands.map((b, k) => (k === i ? { ...b, ...change } : b)));
  }
  function add() {
    if (disabled || full) return;
    const b = freeBand(bands);
    put([...bands, b]);
    chosen = bands.length;
    onend?.();
  }
  function remove() {
    if (disabled || sel < 0) return;
    put(bands.filter((_, k) => k !== sel));
    chosen = Math.max(0, sel - 1);
    onend?.();
  }
  const step = (change) => {
    if (!band) return;
    edit(sel, change(band));
    onend?.();
  };

  // -- dragging a point: frequency across, gain up and down, by the
  // finger's travel once it is a drag (ADR-0199 A6) --
  let held = $state(-1);
  let hold = null;
  const yOf = (g) => (SPAN - Math.max(-SPAN, Math.min(SPAN, g))) / (2 * SPAN);
  function down(i, event) {
    if (disabled) return;
    event.stopPropagation();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    held = i;
    chosen = i;
    const plot = event.currentTarget.closest('.plot');
    hold = holdPoint(event, { x: xOf(bands[i].freq), y: yOf(bands[i].gain) }, plot.getBoundingClientRect());
  }
  function move(event) {
    const p = held !== -1 && hold ? hold.move(event) : null;
    if (!p) return;
    const gain = Math.max(-SPAN, Math.min(SPAN, Math.round((SPAN - p.y * 2 * SPAN) * 2) / 2));
    edit(held, { freq: stepFreq(fOf(p.x), 0), gain });
  }
  function up() {
    if (held === -1) return;
    held = -1;
    hold = null;
    onend?.();
  }
  const left = (f) => `${xOf(f) * 100}%`;
  const top = (g) => `${yOf(g) * 100}%`;
  const HZ = [[31.25, '31'], [62.5, '63'], [125, '125'], [250, '250'], [500, '500'], [1000, '1k'], [2000, '2k'],
    [4000, '4k'], [8000, '8k'], [16000, '16k']];
  const HZ_PHONE = [[31.25, '31'], [125, '125'], [500, '500'], [2000, '2k'], [8000, '8k']];
</script>

{#snippet channels()}
  <div class="seg" class:seg--phone={phone} role="group" aria-label="Channel">
    {#each [['both', 'Both'], ['left', 'Left'], ['right', 'Right']] as [key, label] (key)}
      <button type="button" class:is-on={channel === key} aria-pressed={channel === key}
              onclick={() => (channel = key)}>{label}</button>
    {/each}
  </div>
{/snippet}

{#snippet types()}
  <div class="seg seg--types" class:seg--phone={phone} role="group" aria-label="Type">
    {#each TYPES as t (t)}
      <button type="button" class:is-on={band?.type === t} aria-pressed={band?.type === t} disabled={!band}
              onclick={() => { edit(sel, { type: t }); onend?.(); }}>{TYPE_NAMES[t]}</button>
    {/each}
  </div>
{/snippet}

{#snippet steppers()}
  {#each [['Frequency', (b) => freqText(b.freq), (d) => (b) => ({ freq: stepFreq(b.freq, d) })],
          ['Gain', (b) => `${gainText(b.gain)} dB`, (d) => (b) => ({ gain: stepGain(b.gain, d) })],
          ['Width', (b) => qText(b.q), (d) => (b) => ({ q: stepQ(b.q, d) })]] as [label, text, by] (label)}
    <div class="step" class:step--phone={phone}>
      <button type="button" class="step__b" aria-label={`${label} down`} disabled={!band}
              onclick={() => step(by(-1))}>{'−'}</button>
      <span class="step__v">
        <small>{label}</small>
        <b style:color={label === 'Gain' && band ? valueInk(band.gain) : null}>{band ? text(band) : '–'}</b>
      </span>
      <button type="button" class="step__b" aria-label={`${label} up`} disabled={!band}
              onclick={() => step(by(1))}>+</button>
    </div>
  {/each}
{/snippet}

{#snippet picture(small)}
  <svg viewBox="0 0 1000 240" preserveAspectRatio="none" aria-hidden="true">
    <defs>
      <linearGradient id={id} gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="240">
        <stop offset="0" stop-color="#f2b35e" stop-opacity="0.95" />
        <stop offset="0.3" stop-color="#ef8f7a" stop-opacity="0.75" />
        <stop offset="0.5" stop-color="#ef8f7a" stop-opacity="0.26" />
        <stop offset="0.5" stop-color="#7fb0dc" stop-opacity="0.26" />
        <stop offset="0.7" stop-color="#7f9fe6" stop-opacity="0.75" />
        <stop offset="1" stop-color="#a48ce8" stop-opacity="0.95" />
      </linearGradient>
    </defs>
    {#each (small ? HZ_PHONE : HZ) as [f] (f)}
      <line x1={xOf(f) * 1000} x2={xOf(f) * 1000} y1="0" y2="240" class="grid" vector-effect="non-scaling-stroke" />
    {/each}
    <path d={curve.area} fill={`url(#${id})`} />
    {#if otherCurve}
      <path d={otherCurve.line} fill="none" class="other" stroke-width={small ? 1.5 : 2} stroke-dasharray={small ? '4 4' : '6 6'}
            vector-effect="non-scaling-stroke" />
    {/if}
    <path d={curve.line} fill="none" stroke="#f4f1ea" stroke-width={small ? 2 : 2.5} stroke-linejoin="round"
          vector-effect="non-scaling-stroke" />
  </svg>
{/snippet}

<div class="pq" class:pq--bar={bar} class:pq--phone={phone} class:is-off={disabled}>
  {#if !bar}
  <div class="tools">
    <span class="tools__meta">
      {bands.length} {bands.length === 1 ? 'band' : 'bands'}{#if !linked}{' · Left and Right differ'}{/if}
    </span>
    {#if !phone}<span class="tools__label">Channel</span>{/if}
    {@render channels()}
  </div>
  {/if}

  {#if phone}
    <div class="mini">
      <div class="plot plot--mini">
        <div class="zeroline"></div>
        {@render picture(true)}
        {#each bands as b, i (i)}
          <span class="dot" class:is-sel={i === sel} style:left={left(b.freq)} style:top={top(b.gain)}>{i + 1}</span>
        {/each}
      </div>
      <div class="hz hz--mini">
        {#each HZ_PHONE as [f, label] (f)}<span style:left={left(f)}>{label}</span>{/each}
      </div>
    </div>
    <div class="rows">
      {#each bands as b, i (i)}
        {#if i === sel}
          <div class="open">
            <div class="open__head">
              <span class="num num--sel">{i + 1}</span>
              <b>{TYPE_NAMES[b.type]} · {freqText(b.freq)}</b>
              <button type="button" class="link link--warn" onclick={remove} disabled={disabled}>Remove</button>
            </div>
            {@render types()}
            <div class="steps">{@render steppers()}</div>
          </div>
        {:else}
          <button type="button" class="row" onclick={() => (chosen = i)}>
            <span class="num">{i + 1}</span>
            <span class="row__t">{TYPE_NAMES[b.type]}<small>{freqText(b.freq)}</small></span>
            <span class="row__g" style:color={valueInk(b.gain)}>{gainText(b.gain)}</span>
            <span class="row__q">{qText(b.q)}</span>
          </button>
        {/if}
      {/each}
      <button type="button" class="add" onclick={add} disabled={disabled || full}>
        + {full ? `${limits?.bands ?? 12} bands, the most` : 'Add a band'}
      </button>
    </div>
  {:else}
    <div class="box">
      <div class="axis">
        <span style:top="0">+12</span>
        {#if !bar}<span style:top="25%">+6</span>{/if}
        <span class="zero" style:top="50%">0</span>
        {#if !bar}<span style:top="75%">{'−'}6</span>{/if}
        <span style:top="100%">{'−'}12</span>
      </div>
      <div class="plot" role="presentation" onpointermove={move} onpointerup={up} onpointercancel={up}>
        <div class="edge" style:top="0"></div>
        <div class="edge" style:top="100%"></div>
        <div class="zeroline"></div>
        {@render picture(false)}
        {#each bands as b, i (i)}
          <button type="button" class="knob" class:is-sel={i === sel} class:is-held={held === i}
                  style:left={left(b.freq)} style:top={top(b.gain)}
                  aria-label={`Band ${i + 1}: ${TYPE_NAMES[b.type]}, ${freqText(b.freq)}, ${gainText(b.gain)} dB`}
                  onpointerdown={(event) => down(i, event)} onpointermove={move} onpointerup={up}
                  onpointercancel={up} onclick={() => (chosen = i)}>
            <span>{i + 1}</span>
          </button>
        {/each}
      </div>
    </div>
    <div class="hz">
      <span class="hz__axis">Hz</span>
      <div class="hz__row">{#each HZ as [f, label] (f)}<span style:left={left(f)}>{label}</span>{/each}</div>
    </div>
    <div class="chips">
      <div class="chips__scroll">
        {#each bands as b, i (i)}
          <button type="button" class="chip" class:is-sel={i === sel} onclick={() => (chosen = i)}>
            <span class="num" class:num--sel={i === sel}>{i + 1}</span>{freqText(b.freq, false)}
          </button>
        {/each}
      </div>
      {#if bar}
        <!-- The bars' compact form: Add and Remove as buttons of their own,
             Channel beside them. -->
        <button type="button" class="chip chip--icon chip--add" aria-label="Add a band" onclick={add}
                disabled={disabled || full}>+</button>
        <button type="button" class="chip chip--icon chip--rm" aria-label={`Remove band ${sel + 1}`} onclick={remove}
                disabled={disabled || !band}>{'−'}</button>
        {@render channels()}
      {:else}
        <button type="button" class="chip chip--add" onclick={add} disabled={disabled || full}>+ Add band</button>
        {#if band}
          <button type="button" class="chip chip--rm" onclick={remove} disabled={disabled}>Remove {sel + 1}</button>
        {/if}
      {/if}
    </div>
    <div class="ctl">
      {#if bar}
        <!-- One button for the type on the bars, which steps through the three. -->
        <button type="button" class="typebtn" disabled={!band} aria-label={`Type: ${band ? TYPE_NAMES[band.type] : ''}`}
                onclick={() => { edit(sel, { type: TYPES[(TYPES.indexOf(band.type) + 1) % TYPES.length] }); onend?.(); }}>
          {band ? TYPE_NAMES[band.type] : '–'}
        </button>
      {:else}
        {@render types()}
      {/if}
      {@render steppers()}
    </div>
  {/if}
</div>

<style>
  .pq {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-top: 8px;
  }
  .pq--bar {
    gap: 8px;
    margin-top: 0;
  }
  .pq.is-off {
    pointer-events: none;
  }
  .tools {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-shrink: 0;
  }
  .tools__meta {
    flex: 1;
    min-width: 0;
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.06em;
    color: var(--ink-quiet);
  }
  .tools__label {
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  .seg {
    display: flex;
    gap: 4px;
    padding: 4px;
    border-radius: var(--r-14);
    background: var(--c-ink-04);
    border: 1px solid var(--ink-line);
    flex-shrink: 0;
  }
  .seg button {
    height: 44px;
    padding: 0 16px;
    border-radius: var(--r-10);
    font: inherit;
    font-size: 16px;
    font-weight: 600;
    color: var(--ink-muted);
    background: transparent;
    border: 0;
    white-space: nowrap;
  }
  .seg button.is-on {
    background: var(--c-lms-16);
    color: var(--accent-lms);
    box-shadow: inset 0 0 0 1px var(--c-lms-40);
  }
  .seg--phone {
    flex: 1;
  }
  .seg--phone button {
    flex: 1;
    height: 40px;
    padding: 0 8px;
    font-size: 15px;
  }

  /* -- the graph -- */
  .box {
    flex: 1;
    min-height: 120px;
    display: flex;
    margin-top: 14px;
  }
  .pq--bar .box {
    min-height: 90px;
    margin-top: 10px;
  }
  .axis {
    width: 44px;
    flex-shrink: 0;
    position: relative;
    font-family: var(--font-mono);
    font-size: 12px;
    color: var(--ink-quiet);
  }
  .axis span {
    position: absolute;
    left: 0;
    transform: translateY(-50%);
  }
  .axis .zero {
    color: var(--ink-body);
  }
  .plot {
    flex: 1;
    min-width: 0;
    position: relative;
    touch-action: none;
  }
  .edge {
    position: absolute;
    left: 0;
    right: 0;
    height: 1px;
    background: var(--c-ink-05);
  }
  .zeroline {
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    height: 1px;
    background: var(--c-ink-30);
    pointer-events: none;
  }
  svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    overflow: visible;
    pointer-events: none;
  }
  .grid {
    stroke: var(--c-ink-05);
    stroke-width: 1;
  }
  .other {
    stroke: rgba(244, 241, 234, 0.45);
  }
  .knob {
    position: absolute;
    width: 56px;
    height: 56px;
    margin: -28px 0 0 -28px;
    padding: 0;
    border: 0;
    background: transparent;
    display: flex;
    align-items: center;
    justify-content: center;
    touch-action: none;
    cursor: grab;
  }
  .knob span {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    box-sizing: border-box;
    border: 4px solid #f4f1ea;
    background: var(--ink-on-accent);
    color: #f4f1ea;
    box-shadow: 0 3px 10px var(--c-black-50);
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-mono);
    font-size: 13px;
    font-weight: 600;
  }
  .knob.is-sel span {
    background: #f4f1ea;
    color: var(--ink-on-accent);
    box-shadow: 0 0 0 8px rgba(244, 241, 234, 0.18), 0 3px 10px var(--c-black-50);
  }
  .pq--bar .knob span {
    width: 30px;
    height: 30px;
    border-width: 3px;
    font-size: 12px;
  }
  .hz {
    display: flex;
    height: 24px;
    flex-shrink: 0;
  }
  .hz__axis {
    width: 44px;
    flex-shrink: 0;
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.14em;
    color: var(--ink-quiet);
    line-height: 24px;
  }
  .hz__row {
    flex: 1;
    position: relative;
  }
  .hz__row span,
  .hz--mini span {
    position: absolute;
    transform: translateX(-50%);
    font-family: var(--font-mono);
    font-size: 15px;
    color: var(--ink-muted);
    line-height: 24px;
  }
  .pq--bar .hz {
    height: 20px;
  }
  .pq--bar .hz__row span {
    font-size: 14px;
    line-height: 20px;
  }

  /* -- chips and controls -- */
  .chips {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }
  .chips__scroll {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .pq--bar .chips__scroll {
    flex: 1;
  }
  .chip--icon {
    width: 48px;
    padding: 0;
    justify-content: center;
    font-size: 24px;
    font-weight: 400;
  }
  .pq--bar .chip--rm {
    margin-left: 0;
  }
  .pq--bar .chip {
    height: 44px;
  }
  .typebtn {
    height: 52px;
    min-width: 112px;
    padding: 0 14px;
    border-radius: var(--r-14);
    background: var(--c-lms-16);
    border: 1px solid var(--c-lms-40);
    color: var(--accent-lms);
    font: inherit;
    font-size: 15px;
    font-weight: 700;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .pq--bar .step__v small {
    display: none;
  }
  .pq--bar .step__b {
    width: 40px;
    font-size: 22px;
  }
  .pq--bar .step__v b {
    font-size: 15px;
  }
  .chip {
    height: 48px;
    padding: 0 14px;
    border-radius: var(--r-14);
    background: var(--c-white-05);
    border: 1px solid var(--ink-line);
    display: flex;
    align-items: center;
    gap: 8px;
    font-family: var(--font-mono);
    font-size: 15px;
    color: var(--ink-strong);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .chip.is-sel {
    background: var(--c-lms-14);
    border-color: var(--c-lms-40);
    color: var(--ink);
  }
  .chip--add {
    color: var(--accent-lms);
    border-style: dashed;
    font-family: inherit;
    font-weight: 600;
    font-size: 16px;
  }
  .chip--rm {
    margin-left: auto;
    color: var(--accent-warn);
    border-color: var(--c-warn-40);
    font-family: inherit;
    font-weight: 600;
    font-size: 16px;
  }
  .chip:disabled,
  .add:disabled,
  .step__b:disabled,
  .seg button:disabled {
    opacity: 0.4;
  }
  .num {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    box-sizing: border-box;
    border: 2px solid #f4f1ea;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-mono);
    font-size: 11.5px;
    font-weight: 600;
    flex-shrink: 0;
  }
  .num--sel {
    background: #f4f1ea;
    color: var(--ink-on-accent);
  }
  .ctl {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-shrink: 0;
  }
  .step {
    flex: 1;
    min-width: 0;
    height: 58px;
    border-radius: var(--r-15);
    background: var(--c-white-05);
    border: 1px solid var(--ink-line);
    display: flex;
    align-items: center;
  }
  .pq--bar .step,
  .pq--bar .seg button {
    height: 52px;
  }
  .pq--bar .seg button {
    height: 44px;
    padding: 0 12px;
    font-size: 15px;
  }
  .step__b {
    width: 46px;
    height: 100%;
    flex-shrink: 0;
    border: 0;
    background: transparent;
    color: var(--ink-strong);
    font: inherit;
    font-size: 26px;
  }
  .step__v {
    flex: 1;
    min-width: 0;
    text-align: center;
  }
  .step__v small {
    display: block;
    font-family: var(--font-mono);
    font-size: 11px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  .step__v b {
    display: block;
    font-family: var(--font-mono);
    font-size: 17px;
    font-weight: 600;
    white-space: nowrap;
  }

  /* -- the phone -- */
  .mini {
    border-radius: var(--r-18);
    background: var(--c-white-05);
    border: 1px solid var(--ink-line);
    padding: 14px 14px 4px;
  }
  .plot--mini {
    height: 120px;
  }
  .dot {
    position: absolute;
    width: 20px;
    height: 20px;
    margin: -10px 0 0 -10px;
    border-radius: 50%;
    box-sizing: border-box;
    border: 2px solid #f4f1ea;
    background: var(--ink-on-accent);
    color: #f4f1ea;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 600;
  }
  .dot.is-sel {
    background: #f4f1ea;
    color: var(--ink-on-accent);
  }
  .hz--mini {
    position: relative;
    height: 20px;
  }
  .hz--mini span {
    font-size: 11px;
    line-height: 20px;
  }
  .rows {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .row {
    min-height: 52px;
    border-radius: var(--r-md);
    background: var(--c-white-04);
    border: 1px solid var(--ink-line);
    padding: 0 12px;
    display: flex;
    align-items: center;
    gap: 11px;
    font: inherit;
    color: var(--ink);
    text-align: left;
  }
  .row__t {
    flex: 1;
    min-width: 0;
    font-size: 15px;
    font-weight: 600;
    white-space: nowrap;
  }
  .row__t small {
    margin-left: 6px;
    font-family: var(--font-mono);
    font-weight: 400;
    font-size: 13px;
    color: var(--ink-muted);
  }
  .row__g {
    font-family: var(--font-mono);
    font-size: 14px;
    font-weight: 600;
  }
  .row__q {
    width: 52px;
    text-align: right;
    font-family: var(--font-mono);
    font-size: 12.5px;
    color: var(--ink-quiet);
  }
  .open {
    border-radius: var(--r-14);
    background: var(--c-lms-08);
    border: 1px solid var(--c-lms-40);
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .open__head {
    display: flex;
    align-items: center;
    gap: 11px;
  }
  .open__head b {
    flex: 1;
    font-size: 15px;
    font-weight: 700;
  }
  .link {
    border: 0;
    background: transparent;
    font: inherit;
    font-size: 15px;
    font-weight: 600;
    min-height: 44px;
    padding: 0 6px;
  }
  .link--warn {
    color: var(--accent-warn);
  }
  .steps {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .step--phone {
    flex: none;
    height: 50px;
    border-radius: var(--r-md);
    background: var(--c-white-03);
  }
  .step--phone .step__v {
    display: flex;
    align-items: baseline;
    justify-content: center;
    gap: 10px;
  }
  .step--phone .step__v small,
  .step--phone .step__v b {
    display: inline;
  }
  .add {
    min-height: 52px;
    border-radius: var(--r-md);
    border: 1.5px dashed var(--c-lms-40);
    background: transparent;
    color: var(--accent-lms);
    font: inherit;
    font-size: 15px;
    font-weight: 700;
  }
</style>
