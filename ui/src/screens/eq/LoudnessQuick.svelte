<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Loudness, close to the music (ADR-0197 G9, G10, C23-C26): one slider, all
  the way left *Off*, then the strength, 1 to 20 dB (G12). Under room correction's
  in the panel's volume drawer (`drawer`); in the bar's equaliser band, after
  its Edit (`bartray`: the tray's own row has no room left); on the phone a
  chip after room correction's in the volume row (`phone`), which opens a
  sheet holding the slider (`sheet`, in remote/LoudnessSheet.svelte). The
  same settings as Settings → Audio's rows, where its start stays. Hidden
  with Fixed volume, as those rows are.
-->
<script>
  import { equaliser, setEqualiser } from '../../lib/equaliser.svelte.js';

  //: `armsAt`: the drawer's or the tray's - one that came by itself takes
  //: no touch here before it (App.svelte, VOLUME_ARM_MS). `onopen`: the
  //: phone's chip opens the sheet; `onstart`: the sheet's way to where it
  //: starts, in Settings.
  let { host = 'drawer', armsAt = 0, onopen = null, onstart = null } = $props();
  const armed = () => performance.now() >= armsAt;

  const eq = $derived($equaliser);

  //: G10: position 0 is Off, then 1 to 20 dB in 0.5 dB steps (G12).
  const STEPS = 39;
  const dbOf = (k) => 1 + (k - 1) / 2;
  const stepOf = (on, db) => (on ? Math.min(STEPS, Math.max(1, Math.round((Number(db) - 1) * 2) + 1)) : 0);
  const amount = (v) => String(Number(Number(v).toFixed(1)));
  const valueText = (k) => (k === 0 ? 'Off' : `${amount(dbOf(k))} dB`);

  const core = $derived(stepOf(!!eq?.loudness, eq?.loudness_strength ?? 7));
  //: C25: the number follows the finger (`draft`); the setting is written
  //: when it lets go, and shown as sent (`wanted`) until the core says so.
  let draft = $state(null);
  let wanted = $state(null);
  let wantedTimer;
  $effect(() => {
    if (wanted !== null && core === wanted) wanted = null;
  });
  const step = $derived(draft ?? wanted ?? core);
  const on = $derived(step > 0);
  const pct = $derived((step / STEPS) * 100);
  let error = $state(null);

  function moved(event) {
    if (!armed()) {
      event.currentTarget.value = String(step);
      return;
    }
    draft = Number(event.currentTarget.value);
  }

  async function letGo(event) {
    const k = Number(event.currentTarget.value);
    draft = null;
    if (!armed()) {
      event.currentTarget.value = String(step);
      return;
    }
    if (!eq || k === core) return;
    const changes = {};
    if (k === 0) changes.loudness = false;
    else {
      if (!eq.loudness) changes.loudness = true;
      if (dbOf(k) !== Number(eq.loudness_strength)) changes.loudness_strength = dbOf(k);
    }
    if (!Object.keys(changes).length) return;
    error = null;
    wanted = k;
    clearTimeout(wantedTimer);
    // Never held for good: what the core says wins in the end.
    wantedTimer = setTimeout(() => (wanted = null), 15000);
    try {
      await setEqualiser(changes);
    } catch (e) {
      error = e.message;
      wanted = null;
    }
  }

  const startLine = $derived(`Starts below ${amount(eq?.loudness_start ?? 65)}%`);
</script>

{#snippet range(cls)}
  <input class="range {cls}" type="range" min="0" max={STEPS} step="1" value={step} style:--pct="{pct}%"
         aria-label="Loudness" aria-valuetext={valueText(step)} oninput={moved} onchange={letGo} />
{/snippet}

{#snippet slide()}
  <div class="slide">
    <span class="end">Off</span>
    {@render range('')}
    <span class="end">20 dB</span>
  </div>
{/snippet}

{#snippet glyph(size)}
  <!-- The bass and the treble raised: a bowl over the flat line. -->
  <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" stroke-width="2"
       stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M3 6c2.5 9 15.5 9 18 0"></path><path d="M3 19h18" opacity="0.55"></path>
  </svg>
{/snippet}

{#if eq && !eq.fixed}
  {#if host === 'drawer' || host === 'sheet'}
    <div class="block block--{host}">
      {#if host === 'drawer'}<div class="divider"></div>{/if}
      <div class="top">
        <div class="top__text">
          <div class="title">Loudness</div>
          <div class="state" class:is-amber={!!error}>{error ?? startLine}</div>
        </div>
        <span class="value" class:is-off={!on}>{valueText(step)}</span>
      </div>
      {@render slide()}
      {#if host === 'sheet' && on && onstart}
        <button class="more" type="button" onclick={onstart}>Where it starts, in Settings<span class="more__chev"></span></button>
      {/if}
    </div>
  {:else if host === 'bartray'}
    <span class="rule"></span>
    <div class="bar">
      <div class="bar__text">
        <span class="bar__name">Loudness</span>
        <span class="bar__value" class:is-off={!on}>{error ? 'Not changed' : valueText(step)}</span>
      </div>
      {@render range('range--bar')}
    </div>
  {:else}
    <button type="button" class="chip" class:is-lit={on} aria-label="Loudness" onclick={() => onopen?.()}>
      {@render glyph(18)}<span class="chip__text">{on ? 'On' : 'Off'}</span>
    </button>
  {/if}
{/if}

<style>
  /* As room correction's and the equaliser's in the drawer. */
  .divider {
    height: 1px;
    background: var(--ink-line);
    margin: 24px 0 20px;
  }
  .top {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .top__text {
    flex: 1;
    min-width: 0;
  }
  .title {
    font-size: 19px;
    font-weight: 600;
  }
  .block--sheet .title {
    font-weight: 700;
  }
  .state {
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.06em;
    margin-top: 5px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--ink-muted);
  }
  .is-amber {
    color: var(--accent-warn);
  }
  .value {
    flex-shrink: 0;
    font-size: 22px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--ink);
  }
  .value.is-off,
  .bar__value.is-off {
    color: var(--ink-muted);
  }
  .slide {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-top: 6px;
  }
  .end {
    flex-shrink: 0;
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.1em;
    color: var(--ink-quiet);
  }
  /* Settings' slider (its `.range`), so the two read as one control. */
  .range {
    flex: 1;
    min-width: 0;
    height: 56px;
    margin: 0;
    background: none;
    -webkit-appearance: none;
    appearance: none;
    touch-action: none;
  }
  .range::-webkit-slider-runnable-track {
    height: 14px;
    border-radius: 999px;
    background: linear-gradient(
      to right,
      var(--accent-lms) 0 var(--pct),
      var(--c-ink-13) var(--pct) 100%
    );
  }
  .range::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 34px;
    height: 34px;
    margin-top: -10px;
    border-radius: 50%;
    background: var(--ink);
    box-shadow: 0 2px 10px var(--c-black-45);
  }
  .more {
    margin-top: 8px;
    width: 100%;
    height: 48px;
    border-radius: var(--r-14);
    box-sizing: border-box;
    background: var(--ink-fill);
    border: 1px solid var(--c-ink-14);
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    font: inherit;
    font-size: 16px;
    font-weight: 600;
    color: var(--ink);
    cursor: pointer;
  }
  .more:active {
    transform: scale(0.98);
  }
  .more__chev {
    width: 8px;
    height: 8px;
    border-right: 2px solid var(--ink-quiet);
    border-top: 2px solid var(--ink-quiet);
    transform: rotate(45deg);
    display: block;
  }
  /* The bar's: its name and value, then the slider, in the equaliser's band. */
  .rule {
    width: 1px;
    height: 60px;
    flex-shrink: 0;
    background: var(--c-ink-08);
  }
  .bar {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 18px;
  }
  .bar__text {
    display: flex;
    flex-direction: column;
    gap: 4px;
    width: 92px;
  }
  .bar__name {
    font-size: 18px;
    font-weight: 600;
    white-space: nowrap;
  }
  .bar__value {
    font-family: var(--font-mono);
    font-size: 15px;
    letter-spacing: 0.06em;
    white-space: nowrap;
    color: var(--ink);
  }
  .range--bar {
    flex: none;
    width: 240px;
  }
  /* As room correction's chip. */
  .chip {
    height: var(--remote-button);
    padding: 0 12px 0 11px;
    border-radius: var(--remote-button-radius);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    gap: 6px;
    flex: none;
    background: var(--ink-fill);
    border: 1px solid var(--c-ink-14);
    color: var(--ink-body);
    font: inherit;
  }
  .chip__text {
    font-size: 13px;
    font-weight: 700;
    white-space: nowrap;
  }
  .chip.is-lit {
    background: var(--c-lms-12);
    border-color: var(--c-lms-45);
    color: var(--accent-lms);
  }
  .chip:active {
    transform: scale(0.95);
  }
  @media (max-width: 379px) {
    /* A narrow phone: the glyph carries it, with its colour and its name. */
    .chip__text {
      display: none;
    }
  }
</style>
