<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Home's house and the Home Assistant page's light bulb, the same drawings
     as on the phone (ADR-0200). -->
<script>
  import { STROKED } from '../screens/remote/icons.js';

  let { name, size = name === 'home' ? 32 : 28, color = 'var(--ink-strong)' } = $props();
</script>

<svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" style:stroke={color}><path d={STROKED[name]} /></svg>

<style>
  svg {
    display: block;
    flex-shrink: 0;
    fill: none;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
