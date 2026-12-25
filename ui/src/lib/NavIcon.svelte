<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Home's house, the Home Assistant page's light bulb and Settings' gear, the
     same drawings as on the phone (ADR-0200). -->
<script>
  import { FILLED, STROKED } from '../screens/remote/icons.js';

  let { name, size = name === 'home' ? 32 : 28, color = 'var(--ink-strong)' } = $props();
</script>

{#if name === 'settings'}
  <svg class="is-filled" viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" style:fill={color}><path d={FILLED.settings} /></svg>
{:else}
  <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" style:stroke={color}><path d={STROKED[name]} /></svg>
{/if}

<style>
  svg {
    display: block;
    flex-shrink: 0;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  svg:not(.is-filled) {
    fill: none;
  }
</style>
