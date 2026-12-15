<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Loudness's switch, close to the music (ADR-0197 G9, C23, C24): under room
  correction's in the panel's volume drawer (`drawer`), after it in the
  phone's volume row (`phone`), and in the bar's equaliser band, after its
  Edit (`bartray`): the tray's own row has no room left. One tap turns it on
  or off for the output in use - the same setting as the row in Settings →
  Audio, where its start and strength stay. Hidden with Fixed volume, as
  that row is.
-->
<script>
  import { equaliser, setEqualiser } from '../../lib/equaliser.svelte.js';

  //: `armsAt`: the drawer's or the tray's - one that came by itself takes
  //: no touch here before it (App.svelte, VOLUME_ARM_MS).
  let { host = 'drawer', armsAt = 0 } = $props();
  const armed = () => performance.now() >= armsAt;

  const eq = $derived($equaliser);
  //: The switch moves from the press; the core's word wins in the end
  //: (as the equaliser's, George, 2026-10-28).
  let wanted = $state(null);
  let wantedTimer;
  const on = $derived(wanted ?? !!eq?.loudness);
  $effect(() => {
    if (wanted !== null && !!eq?.loudness === wanted) wanted = null;
  });
  let busy = $state(false);
  let error = $state(null);

  async function toggle() {
    if (!eq || busy || !armed()) return;
    busy = true;
    error = null;
    wanted = !on;
    clearTimeout(wantedTimer);
    wantedTimer = setTimeout(() => (wanted = null), 15000);
    try {
      await setEqualiser({ loudness: wanted });
    } catch (e) {
      error = e.message;
      wanted = null;
    } finally {
      busy = false;
    }
  }

  const amount = (v) => String(Number(Number(v).toFixed(1)));
  const stateLine = $derived(!on ? 'Off'
    : `Starts below ${amount(eq?.loudness_start ?? 65)}% · ${amount(eq?.loudness_strength ?? 7)} dB`);
</script>

{#snippet glyph(size)}
  <!-- The bass and the treble raised: a bowl over the flat line. -->
  <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" stroke-width="2"
       stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M3 6c2.5 9 15.5 9 18 0"></path><path d="M3 19h18" opacity="0.55"></path>
  </svg>
{/snippet}

{#if eq && !eq.fixed}
  {#if host === 'drawer'}
    <div class="drawer">
      <div class="divider"></div>
      <div class="top">
        <div class="top__text">
          <div class="title">Loudness</div>
          <div class="state" class:is-amber={!!error}>{error ?? stateLine}</div>
        </div>
        <button type="button" class="power" aria-label="Loudness" aria-pressed={on} onclick={toggle}>
          <span class="switch" class:is-on={on}><span></span></span>
        </button>
      </div>
    </div>
  {:else if host === 'bartray'}
    <span class="rule"></span>
    <button type="button" class="power power--bar" aria-label="Loudness" aria-pressed={on} onclick={toggle}>
      <span class="power__name">Loudness</span>
      <span class="switch" class:is-on={on}><span></span></span>
    </button>
  {:else}
    <button type="button" class="chip" class:is-lit={on} aria-label="Loudness" aria-pressed={on} onclick={toggle}>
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
  /* The equaliser's switch alone: no box round it, the touch 58 px tall. */
  .power {
    height: 58px;
    padding: 0 12px;
    margin-right: -12px;
    box-sizing: border-box;
    background: none;
    border: 0;
    display: flex;
    align-items: center;
    flex-shrink: 0;
    color: inherit;
    font: inherit;
  }
  .switch {
    width: 60px;
    height: 34px;
    border-radius: var(--r-17);
    position: relative;
    box-sizing: border-box;
    display: block;
    background: var(--c-ink-08);
    border: 1px solid var(--c-ink-16);
  }
  .switch span {
    position: absolute;
    top: 3px;
    left: 3px;
    width: 26px;
    height: 26px;
    border-radius: 50%;
    display: block;
    background: var(--ink-quiet);
    transition: left 140ms ease;
  }
  .switch.is-on {
    background: var(--c-lms-32);
    border-color: var(--c-lms-50);
  }
  .switch.is-on span {
    left: 29px;
    background: var(--accent-lms);
  }
  /* The bar's: its name and switch in the equaliser's box. */
  .rule {
    width: 1px;
    height: 60px;
    flex-shrink: 0;
    background: var(--c-ink-08);
  }
  .power--bar {
    height: 60px;
    padding: 0 12px 0 20px;
    margin-right: 0;
    gap: 14px;
    border-radius: var(--r-15);
    background: var(--c-white-05);
    border: 1px solid var(--ink-line);
  }
  .power__name {
    font-size: 18px;
    font-weight: 600;
    white-space: nowrap;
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
