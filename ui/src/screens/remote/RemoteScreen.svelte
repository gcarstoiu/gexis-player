<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  ADR-0164 D2: the Remote page of a player with a screen (design/source/21,
  *Remote page: a player with a screen*). Top to bottom: now playing - the
  cover, and beside it the title, the artist and the transport - the
  progress to read, the touch area, which takes the height that is left,
  the quick actions and the volume row. Shorter than the drawing, the touch
  area gives way to its floor (C10) before the page scrolls.

  A station (ADR-0180, design/source/31 H17-H19): the station's name after
  the artist, and the heart at the transport's right.
-->
<script>
  import { active, available, metadata } from '../../lib/state.js';
  import { playhead, mmss } from '../../lib/playhead.svelte.js';
  import { seekBar, STEP_S } from '../../lib/seekBar.svelte.js';
  import WaveBar from '../../lib/WaveBar.svelte';
  import { waveform, waveLook } from '../../lib/waveform.js';
  import RemoteCover from './RemoteCover.svelte';
  import RemoteTransport from './RemoteTransport.svelte';
  import TouchArea from './TouchArea.svelte';
  import QuickActions from './QuickActions.svelte';
  import VolumeRow from './VolumeRow.svelte';
  import GroupMark from './GroupMark.svelte';

  let { artwork = null, onartfailed, pad, onpad, padSwitch, socket, onok, ontap, onsay, oneq, ongroup, onmark, onroom, onloudness } = $props();

  const hasTrack = $derived(!!$active);
  const head = playhead(() => $metadata);
  //: ADR-0201: the bar moves the track here too, and is the song's waveform
  //: where the setting asks for it.
  const seek = seekBar(head, () => hasTrack && $available.includes('seek'), () => $metadata);
  const wave = $derived(!!$waveLook && hasTrack && head.hasPosition);
  let screenHeight = $state(0);
  //: Lower on a short screen, as the page's other parts are (below).
  const short = $derived(screenHeight > 0 && screenHeight <= 700);
  const waveHeight = $derived(short ? 30 : 40);
  //: The station goes on the album line; it is the title when it sends nothing.
  const byline = $derived($active === 'radio'
    ? [$metadata?.artist, $metadata?.album !== $metadata?.title ? $metadata?.album : null].filter(Boolean).join(' · ')
    : $metadata?.artist);
</script>

<svelte:window bind:innerHeight={screenHeight} />

<div class="page">
  <div class="now">
    <div class="cover"><RemoteCover {artwork} {hasTrack} onfailed={onartfailed} /></div>
    <div class="side" class:is-radio={$active === 'radio'}>
      <div class="text">
        <span class="title" class:is-none={!hasTrack}>{hasTrack ? ($metadata?.title ?? 'Playing') : 'Nothing playing'}</span>
        {#if hasTrack && byline}<span class="artist" class:is-station={$active === 'radio'}>{byline}</span>{/if}
      </div>
      <RemoteTransport heart="end" {onsay} />
    </div>
  </div>

  <!-- ADR-0166 (3a): the grouped mark, under the transport row, above the
       progress bar. -->
  <GroupMark onopen={onmark} gap={short ? 6 : 12} after={-2} height={18} />
  <div class="progress" class:is-idle={!hasTrack}>
    {#snippet line()}
      {#if wave}
        <WaveBar values={$waveform} look={$waveLook} percent={seek.percent} held={seek.held} height={waveHeight} plain={4} bar={3} gap={2}
                 accent="var(--accent-lms)" />
      {:else}
        <div class="bar" class:is-live={hasTrack && !head.hasPosition}>
          {#if hasTrack && head.hasPosition}<div class="bar__fill" class:is-held={seek.held} style:width={`${seek.percent}%`}></div>{/if}
        </div>
      {/if}
    {/snippet}
    {#if seek.can}
      <div class="rail rail--seek" class:is-wave={wave} role="slider" tabindex="-1" aria-label="Position"
           aria-valuemin="0" aria-valuemax={Math.round(head.duration ?? 0)} aria-valuenow={Math.round(seek.elapsed)}
           aria-valuetext={mmss(seek.elapsed)} data-step={STEP_S} ondpadstep={seek.step}
           onpointerdown={seek.down} onpointermove={seek.move} onpointerup={seek.up} onpointercancel={seek.cancel}>
        {@render line()}
      </div>
    {:else}
      <div class="rail" class:is-wave={wave}>{@render line()}</div>
    {/if}
    <div class="times">
      <span>{!hasTrack ? '0:00' : head.hasPosition ? mmss(seek.elapsed) : mmss($metadata?.position ?? 0)}</span>
      <span>{!hasTrack ? '0:00' : head.hasPosition ? mmss(head.duration) : 'live'}</span>
    </div>
  </div>

  <TouchArea {pad} {onpad} {padSwitch} {socket} {onok} {ontap} {onsay} />
  <QuickActions {onsay} />
  <div class="volume"><VolumeRow {oneq} {ongroup} {onsay} {onroom} {onloudness} /></div>
</div>

<style>
  .page {
    min-height: 100%;
    box-sizing: border-box;
    padding: 0 16px 16px;
    display: flex;
    flex-direction: column;
  }
  .now {
    flex-shrink: 0;
    display: flex;
    gap: 16px;
  }
  /* The cover gives way first on a narrow phone, to 96 (the design's). */
  .cover {
    width: var(--remote-cover);
    min-width: 96px;
    aspect-ratio: 1 / 1;
    align-self: flex-start;
    flex-shrink: 1;
  }
  .side {
    flex: 1 0 168px;
    min-width: 168px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 10px;
    padding: 2px 0;
  }
  /* A station's row holds the heart too (H17): 202 wide, so on a narrow
     phone the cover gives way first. */
  .side.is-radio {
    flex-basis: 202px;
    min-width: 202px;
  }
  .text {
    display: flex;
    flex-direction: column;
    gap: 3px;
    min-width: 0;
  }
  .title {
    font-size: 20px;
    font-weight: 700;
    line-height: 1.2;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    overflow-wrap: anywhere;
  }
  .title.is-none {
    color: var(--ink-quiet);
  }
  .artist {
    font-size: 15px;
    color: var(--ink-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* H17: *Claude Debussy · Morgenrot Klassik* wraps to a second line. */
  .artist.is-station {
    white-space: normal;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }
  .progress {
    flex-shrink: 0;
    margin-top: 12px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .progress.is-idle {
    opacity: 0.38;
  }
  .rail {
    position: relative;
  }
  .rail.is-wave {
    height: 40px;
  }
  .rail--seek {
    cursor: pointer;
    touch-action: none;
  }
  /* The plain line's touch area, over the gaps around it. */
  .rail--seek:not(.is-wave)::before {
    content: '';
    position: absolute;
    inset: -12px 0 -16px;
  }
  .bar {
    position: relative;
    height: 4px;
    border-radius: 2px;
    overflow: hidden;
    background: var(--c-ink-14);
  }
  /* No duration (Bluetooth, a live stream): the design's inert rule. */
  .bar.is-live {
    background: linear-gradient(90deg, var(--c-ink-00), var(--c-ink-15) 16%, var(--c-ink-15) 84%, var(--c-ink-00));
  }
  .bar__fill {
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    background: var(--accent-lms);
    transition: width 500ms linear;
  }
  .bar__fill.is-held { transition: none; }
  .times {
    display: flex;
    justify-content: space-between;
    font-family: var(--font-mono);
    font-size: 12px;
    line-height: 16px;
    color: var(--ink-quiet);
  }
  .volume {
    margin-top: 12px;
    flex-shrink: 0;
  }
  /* **One screen, no scrolling** (George, 2026-12-25, on a Pixel 10 above
     all): the touch area gives way first (TouchArea), then these. */
  @media (max-height: 740px) {
    .now {
      --remote-cover: 112px;
    }
    .title {
      -webkit-line-clamp: 1;
    }
  }
  @media (max-height: 700px) {
    .page {
      --remote-button: 48px;
      padding-bottom: 10px;
    }
    .volume {
      margin-top: 8px;
    }
    .rail.is-wave {
      height: 30px;
    }
    .progress {
      margin-top: 8px;
      gap: 2px;
    }
  }
</style>
