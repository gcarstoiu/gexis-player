<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Now playing on a bar (ADR-0109, Bar family): one strip, 400 logical px
  tall and as wide as the screen (1200-2000). From Claude Design's round 2,
  `design/source/13b/Bar Frame.dc.html` (variant strip, sr main, pull down)
  and `Bar States.dc.html` (strip-*, lyr-*), where round 2 wins over round 1.

  Behaviour is now playing's (NowPlaying.svelte) wherever George's answers to
  the round-2 review say the bar matches the panel
  (design/briefs/13b-round2-review.md §1):
  - **5: progress as the panel shows it**, Bluetooth included - a bar with a
    position fills; without one it is the panel's faded separator and the
    times are hidden, never a bar stuck at zero.
  - **6: lyrics match the panel**: the switch is always there, and the words
    have the panel's Lyrics-tab states - looking, instrumental, synced,
    plain, none, and the error with Retry.
  - **8: a plugin with no mark** shows its initial in a ring (SourceMark).

  What a bar drops is dropped by design (ADR-0109 decision 7): the Artist and
  Release tabs. Home, the visualiser and the volume live in the pull-down
  tray (BarTray.svelte), which App.svelte mounts over every screen.

  **A station** (ADR-0180; design/source/31, §4, B16-B21, B33): the radio's
  rule, the heart beside the title and the radio mark at the far right, the
  quality on a line of its own, how the station is doing under it, the
  inert rule where the progress was, Stop for Pause. Its art is a found
  cover, else its logo on a plate, else the radio mark on the radio's tint.
-->
<script>
  import { onDestroy, untrack } from 'svelte';
  import { lyricsAsk, lyricsShown } from '../../lib/panelView.js';
  import SourceMark from '../../lib/SourceMark.svelte';
  import QueueRail from '../QueueRail.svelte';
  import { retryEnrichment, trackEnrichment } from '../../lib/enrichment.js';
  import { sendTransport } from '../../lib/state.js';
  import { playhead, mmss } from '../../lib/playhead.svelte.js';
  import { seekBar, STEP_S } from '../../lib/seekBar.svelte.js';
  import WaveBar from '../../lib/WaveBar.svelte';
  import { waveform, waveLook } from '../../lib/waveform.js';
  import { playToggle } from '../../lib/playToggle.svelte.js';
  import { parseSynced, sungOf, activeAt, anchorOf } from '../../lib/lyrics.js';
  import { pull, bandDrag, TRAY_H, trayAsk } from './tray.svelte.js';
  import BarMark from '../group/BarMark.svelte';
  import { group } from '../../lib/group.svelte.js';
  import HeartIcon from '../../lib/HeartIcon.svelte';
  import RadioMark from '../../lib/RadioMark.svelte';
  import StationLogo from '../../lib/StationLogo.svelte';
  import Icon from '../radio/Icon.svelte';
  import { radio, addFavourite, removeFavourite, qualityLine } from '../../lib/radio.js';

  // The props App.svelte gives NowPlaying, so the two are interchangeable.
  // `onhome` and `onvisualisation` are the tray's on a bar; they are accepted
  // here so App can pass one set to either screen.
  //: `minimiseLabel`: with Lyrion off the chevron goes back to Radio (B21).
  let { active, metadata, volume, controls = [], available = [], shuffle = null, repeat = null, queue = null, onvolume, onvisualisation, onhome, onartist, onminimise = null, minimiseLabel = 'Minimise', rootless = false } = $props();
  const artistLinked = $derived(!!onartist);

  const transport = $derived(metadata?.transport ?? null);
  const enrichment = $derived($trackEnrichment);
  const info = $derived(enrichment.enrichment);

  // Artwork as the panel takes it: the renderer's, then enrichment's (ADR-0012,
  // additive only), and a URL that fails falls back to the placeholder.
  let failedArtwork = $state(null);
  const artwork = $derived.by(() => {
    const supplied = metadata?.artwork;
    if (supplied && supplied !== failedArtwork) return supplied;
    const found = info?.album_art;
    return found && found !== failedArtwork ? found : null;
  });

  const head = playhead(() => metadata);
  //: ADR-0200: the bar moves the track where the source can.
  const bar = seekBar(head, () => available.includes('seek'), () => metadata);
  const toggle = playToggle(() => transport, () => active);
  const hasPlayPause = $derived(controls.includes('play') && controls.includes('pause'));
  //: **Removed when the source does not have it, dimmed when it cannot work
  //: right now** (ADR-0037 §3, as the panel does; George, 2026-10-21: "The
  //: rule was that we hide if the source is not capable otherwise they show
  //: up inactive"). Bluetooth without shuffle has no shuffle button; one
  //: song in Lyrion's queue dims previous, next and shuffle. The bar used to
  //: remove both, reading the design's *unsupported controls are removed*
  //: as "not available now" - the buttons vanished with a single song.
  const has = (what) => controls.includes(what);
  const can = (what) => has(what) && available.includes(what);
  const NEXT_REPEAT = { off: 'all', all: 'one', one: 'off' };
  async function skip(command, body) {
    try {
      await sendTransport(command, body);
    } catch (err) {
      console.info('transport:', err.message);
    }
  }

  const year = $derived(metadata?.year ?? info?.released ?? null);

  // ---- ADR-0180: a station (NowPlaying.svelte's, drawn the bar's way) ------
  const isRadio = $derived(active === 'radio');
  const station = $derived(isRadio ? ($radio?.station ?? null) : null);
  const radioState = $derived(isRadio ? ($radio?.state ?? null) : null);
  //: Reconnecting or not answering: the art sits back at 0.45.
  const struggling = $derived(radioState === 'reconnecting' || radioState === 'not_answering');
  //: The art: a found cover; else the station's logo, on a plate; else the
  //: radio mark on the radio's tint.
  const radioArt = $derived(!isRadio ? null : !artwork ? 'mark' : station?.logo && artwork === station.logo ? 'logo' : 'cover');
  //: The heart beside the title (7b): shown at once, the core's answer after.
  let favouriteWanted = $state(null);
  const favourite = $derived(favouriteWanted ?? !!station?.favourite);
  //: By value: every push of the state is a new station object.
  const stationId = $derived(station?.id ?? null);
  $effect(() => {
    void stationId;
    untrack(() => (favouriteWanted = null));
  });
  async function toggleFavourite() {
    if (!station) return;
    const want = !favourite;
    favouriteWanted = want;
    try {
      if (want) await addFavourite(station);
      else await removeFavourite(station.id);
    } catch (err) {
      favouriteWanted = null;
      console.info('radio:', err.message);
    }
  }
  $effect(() => {
    if (favouriteWanted !== null && !!station?.favourite === favouriteWanted) untrack(() => (favouriteWanted = null));
  });

  // The queue is LMS's alone, as on the panel.
  const lmsOnly = $derived(active === 'lms');
  const upNext = $derived(Math.max(0, (queue?.items?.length ?? 0) - (queue?.index ?? 0) - 1));
  let queueOpen = $state(false);
  $effect(() => {
    if (!lmsOnly) queueOpen = false;
  });

  // ---- lyrics: the panel's Lyrics tab, drawn the bar's way ----------------
  //: The switch replaces the title block with the words; it stays on across
  //: tracks, like a tab the panel leaves open.
  let lyricsOn = $state(false);
  //: ADR-0101 as amended 2026-10-05: the phone's Lyrics toggle - applied
  //: once and cleared - and what this screen shows, told back.
  $effect(() => {
    const a = $lyricsAsk;
    if (!a) return;
    untrack(() => {
      lyricsOn = a.on;
      lyricsAsk.set(null);
    });
  });
  $effect(() => {
    lyricsShown.set(lyricsOn);
  });
  onDestroy(() => lyricsShown.set(false));
  const synced = $derived(parseSynced(info?.lyrics_synced));
  const sung = $derived(sungOf(synced));
  const activeLine = $derived(synced.length ? activeAt(synced, head.elapsed) : -1);
  const anchor = $derived(anchorOf(sung, activeLine));
  const singing = $derived(anchor >= 0 && sung[anchor]?.src === activeLine);
  //: Three fixed slots - the line before, the one sung, the one after - so a
  //: line at either end of the song leaves its slot empty rather than moving
  //: the others up.
  const slots = $derived(
    sung.length ? [anchor - 1, anchor, anchor + 1].map((n) => ({ n, text: sung[n]?.text ?? '' })) : [],
  );
  const plainLines = $derived((info?.lyrics ?? '').split('\n'));
  //: The panel's order of precedence (NowPlaying.svelte, Lyrics tab).
  const lyricsState = $derived(
    enrichment.state === 'loading' || enrichment.lyricsPending ? 'loading'
      : info?.instrumental ? 'instrumental'
      : sung.length ? 'synced'
      : info?.lyrics ? 'plain'
      : enrichment.state === 'error' ? 'error'
      : 'none',
  );

  // ---- the pull-down band ---------------------------------------------------
  //: **The control under the finger wins.** Round 2 left two overlaps open
  //: (13b-round2-review.md §2): the 44px band runs across the strip's top
  //: edge and the lyrics switch starts 32px down, so their top 12px overlap.
  //: The switch sits above the band (z-index), so a touch on it is the
  //: switch's; the band only takes touches outside controls. The same rule
  //: settles the tray's slider against its close band (BarTray.svelte).
  const band = bandDrag(1, {
    onmove: (travel) => (pull.offset = travel),
    onend: ({ tap, travel, cancelled }) => {
      pull.offset = null;
      if (cancelled) return;
      // A tap opens it as well as a drag past a third of the way.
      if (tap || travel > TRAY_H * 0.35) onvolume?.();
    },
  });
  //: **A pull ends with the strip** (code review, 2026-10-12). `pull` is
  //: shared with the tray, which stays mounted: a strip swapped out under a
  //: finger on the band (a phone's Home, Settings opening, the source going)
  //: never saw its pointerup, so the tray went on following a pull that had
  //: ended - its scrim over every screen, and nothing left to clear it.
  onDestroy(() => (pull.offset = null));
</script>

<div
  class="strip"
  style:--src-accent={`var(--accent-${active}, var(--accent-lms))`}
  data-source={active ?? 'lms'}
  data-transport={transport ?? 'none'}
  data-artwork={artwork ? 'ok' : 'none'}
  data-position={head.hasPosition ? 'ok' : 'none'}
  data-lyrics={lyricsOn ? lyricsState : 'off'}
>
  <div class="strip__veil"></div>
  <div class="strip__accent"></div>

  <div class="strip__body">
    <div class="art" class:art--station={radioArt === 'logo' || radioArt === 'mark'}>
      <!-- ADR-0122: back to the library as it was left, Now Playing down to
           the mini strip (George, 2026-10-06: the chevron top left). -->
      {#if onminimise}
        <button class="minimise" type="button" aria-label={minimiseLabel} data-dpad-back onclick={onminimise}><span class="minimise__chev"></span></button>
      {/if}
      {#if radioArt === 'logo'}
        <!-- ADR-0180: a station's logo on a plate, never stretched to a cover. -->
        <div class="art__plate" class:is-dim={struggling}>
          <StationLogo src={artwork} size={248} radius="var(--r-30)" />
        </div>
      {:else if radioArt === 'mark'}
        <div class="art__mark" class:is-dim={struggling}><RadioMark size={168} stroke={1.6} /></div>
      {:else if artwork}
        <img src={artwork} alt="" class:is-dim={struggling} onerror={() => (failedArtwork = artwork)} />
      {:else}
        <div class="art__empty">
          <div class="art__glyph"></div>
          <span>artwork pending</span>
        </div>
      {/if}
    </div>

    <div class="main">
      <div class="head">
        <div class="meta">
          {#if !lyricsOn && isRadio}
            <!-- §4 Bars: title, then the artist and the station (none when
                 the station sends nothing: its name is the title), the
                 quality line, and the status 40 under it. -->
            <div class="title title--radio" class:is-empty={!metadata?.title}>{metadata?.title ?? ''}</div>
            {#if metadata?.artist || metadata?.album}
              <div class="metaline metaline--radio">
                {#if metadata?.artist}<span class="artist">{metadata.artist}</span>{/if}
                {#if metadata?.album}<span class="album">{metadata.album}</span>{/if}
              </div>
            {/if}
            <div class="quality" class:quality--alone={!metadata?.artist && !metadata?.album}>{qualityLine(station)}</div>
            {#if radioState === 'reconnecting'}
              <div class="status" role="status">
                <span class="status__spin"><Icon name="spinner" size={26} width={3} /></span>
                <span class="status__head">Reconnecting</span>
                <span class="status__try">try {Math.max(1, $radio?.attempt ?? 1)} of {$radio?.tries ?? 3}</span>
              </div>
            {:else if radioState === 'not_answering'}
              <div class="status" role="status">
                <Icon name="warning" size={26} />
                <span class="status__head">The station is not answering</span>
                <span class="status__note">Play tries again.</span>
              </div>
            {/if}
          {:else if !lyricsOn}
            <div class="title" class:is-empty={!metadata?.title}>{metadata?.title ?? ''}</div>
            <div class="metaline">
              {#if artistLinked}
                <button class="artist artist--link" class:is-empty={!metadata?.artist} type="button"
                  disabled={!metadata?.artist} onclick={() => onartist(metadata.artist)}
                >{metadata?.artist ?? ''}</button>
              {:else}
                <span class="artist" class:is-empty={!metadata?.artist}>{metadata?.artist ?? ''}</span>
              {/if}
              <span class="album" class:is-empty={!metadata?.album}>{metadata?.album ?? ''}</span>
              {#if year}<span class="year">{year}</span>{/if}
            </div>
          {:else}
            <!-- No title and artist over the lyrics (George, 2026-10-04: "remove
                 the track name and artist to make more space for larger
                 lyrics"); the lines are centred, and larger. -->
            {#if lyricsState === 'loading'}
              <div class="skel"><span></span><span></span><span></span></div>
            {:else if lyricsState === 'instrumental'}
              <div class="lyrnote">Instrumental</div>
            {:else if lyricsState === 'synced'}
              <div class="synced">
                {#each slots as slot (slot.n)}
                  <div class="synced__line" class:is-now={slot.n === anchor && singing} class:is-near={slot.n !== anchor}>{slot.text}</div>
                {/each}
              </div>
              <div class="credit">From {info.lyrics_source}</div>
            {:else if lyricsState === 'plain'}
              <!-- Static - no line is lit, because nothing says which is
                   sung - and scrollable, as the panel's tab is: a song is
                   longer than four lines. -->
              <div class="plain">
                {#each plainLines as line, i (i)}<div class="plain__line">{line}</div>{/each}
              </div>
              <div class="credit">From {info.lyrics_source}</div>
            {:else if lyricsState === 'error'}
              <div class="offline">
                <span>Lyrics unavailable. Your library is unaffected.</span>
                <button class="offline__retry" type="button" onclick={retryEnrichment}>Retry</button>
              </div>
            {:else}
              <div class="lyrnote">No lyrics found for this track.</div>
            {/if}
          {/if}
        </div>

        <!-- The source's mark at the top right, where the lyrics switch was
             (George, 2026-10-04); the switch is with the transport. A
             station's heart beside it (7b; B16). -->
        {#if isRadio && station}
          <button class="fav" type="button" aria-label={favourite ? 'Remove from favourites' : 'Add to favourites'}
            aria-pressed={favourite} onclick={toggleFavourite}>
            <HeartIcon filled={favourite} size={30} />
          </button>
        {/if}
        <span class="mark" class:mark--radio={isRadio}><SourceMark source={active} size={isRadio ? 40 : 30} color="var(--src-accent)" /></span>
      </div>

      <div class="progress">
        <span class="progress__time">{mmss(bar.elapsed)}</span>
        {#snippet track()}
          {#if $waveLook && head.hasPosition}
            <!-- ADR-0201: the song's waveform, the plain bar until it is there. -->
            <WaveBar values={$waveform} look={$waveLook} percent={bar.percent} held={bar.held} height={$group ? 32 : 54} plain={10} />
          {:else}
            <div class="progress__track" data-dpad-box>
              <div class="progress__fill" class:is-held={bar.held} style:--pos={`${bar.percent}%`}></div>
            </div>
          {/if}
        {/snippet}
        {#if bar.can}
          <div class="progress__rail progress__rail--seek"
            role="slider" tabindex="-1" aria-label="Position"
            aria-valuemin="0" aria-valuemax={Math.round(head.duration ?? 0)} aria-valuenow={Math.round(bar.elapsed)}
            aria-valuetext={mmss(bar.elapsed)} data-step={STEP_S} ondpadstep={bar.step}
            onpointerdown={bar.down} onpointermove={bar.move} onpointerup={bar.up} onpointercancel={bar.cancel}>
            {@render track()}
          </div>
        {:else}
          <div class="progress__rail">{@render track()}</div>
        {/if}
        <span class="progress__time">-{mmss((head.duration ?? 0) - bar.elapsed)}</span>
      </div>

      <!-- ADR-0166 (design/source/22, 3a): the grouped mark, midway between
           the progress bar and the play control; a tap opens the tray on
           the group's band. -->
      {#if $group}
        <div class="groupmark">
          <BarMark onopen={() => { trayAsk.band = 'group'; onvolume?.(); }} />
        </div>
      {/if}

      <div class="transport">
        <div></div>
        <div class="transport__mid">
          {#if has('shuffle')}
            <button class="btn btn--toggle" class:is-on={shuffle === true} type="button" aria-label="Shuffle" aria-pressed={shuffle === true}
              disabled={!can('shuffle')} onclick={() => skip('shuffle', { on: shuffle !== true })}>
              <span class="i-shuffle"><i></i><i></i><i></i><i></i><b></b><b></b></span>
            </button>
          {/if}
          {#if has('previous')}
            <button class="btn btn--lg" type="button" aria-label={isRadio ? 'Previous favourite' : 'Previous'} disabled={!can('previous')} onclick={() => skip('previous')}><span class="i-prev"></span></button>
          {/if}
          {#if hasPlayPause}
            <!-- ADR-0180: for a station Pause stops it, so it is drawn as Stop;
                 reconnecting, a spinner. -->
            <button class="btn btn--play" type="button" data-dpad-main data-shows={toggle.shows}
              data-radio={isRadio ? (radioState === 'reconnecting' ? 'reconnecting' : 'stop') : null}
              aria-label={toggle.shows === 'playing' ? (isRadio ? 'Stop' : 'Pause') : 'Play'} onclick={toggle.toggle}>
              <span class="i-play"></span><span class="i-pause"></span>
              {#if isRadio}<span class="i-stop"></span><span class="i-spin"><Icon name="spinner" size={40} width={3.2} /></span>{/if}
            </button>
          {/if}
          {#if has('next')}
            <button class="btn btn--lg" type="button" aria-label={isRadio ? 'Next favourite' : 'Next'} disabled={!can('next')} onclick={() => skip('next')}><span class="i-next"></span></button>
          {/if}
          {#if has('repeat')}
            <button class="btn btn--toggle" class:is-on={repeat === 'all' || repeat === 'one'} type="button" aria-label={`Repeat ${repeat ?? 'off'}`}
              disabled={!can('repeat')} onclick={() => skip('repeat', { mode: NEXT_REPEAT[repeat ?? 'off'] })}>
              <span class="i-repeat"><i></i><i></i><i></i><i></i><b></b><b></b>{#if repeat === 'one'}<span class="i-repeat__one">1</span>{/if}</span>
            </button>
          {/if}
        </div>
        <div class="transport__right">
          <!-- With play, shuffle and the rest (George, 2026-10-04). -->
          <button class="lyrswitch" class:is-on={lyricsOn} type="button" aria-label="Lyrics" aria-pressed={lyricsOn}
            onclick={() => (lyricsOn = !lyricsOn)}>
            <i></i><i></i><i></i>
          </button>
          {#if lmsOnly}
            <button class="btn btn--queue" type="button" aria-label="Queue" onclick={() => (queueOpen = true)}>
              <i></i><i></i><i></i>
              {#if upNext}<span class="btn__badge" data-badge>{upNext}</span>{/if}
            </button>
          {/if}
        </div>
      </div>
    </div>
  </div>

  <!-- The tray's handle and the 44px band that pulls it: drag down, or tap. -->
  <div class="pullband" role="button" tabindex="-1" aria-label="Controls" data-dpad-skip
    onpointerdown={band.down} onpointermove={band.move} onpointerup={band.up} onpointercancel={band.cancel}
    onlostpointercapture={band.cancel}></div>
  <div class="handle"></div>

  {#if lmsOnly}
    <QueueRail open={queueOpen} {queue} onclose={() => (queueOpen = false)} />
  {/if}
</div>

<style>
  .strip {
    position: relative;
    width: 100%;
    height: var(--panel-h);
    overflow: hidden;
    user-select: none;
  }
  .strip__veil {
    position: absolute;
    pointer-events: none;
    inset: 0;
    background: var(--cover-veil);
  }
  /* A solid rule in the source's accent on a bar (Bar Frame, Bar States). */
  .strip__accent {
    position: absolute;
    inset: 0 0 auto 0;
    height: 3px;
    z-index: 3;
    background: var(--src-accent);
  }
  /* ADR-0180: a station's own rule. */
  .strip[data-source='radio'] .strip__accent {
    background: var(--radio-rule);
  }

  /* **The art from corner to corner** - the bar's full height, against its
     left edge, no inset (George, 2026-10-04); the rest keeps its margins. */
  .strip__body {
    position: absolute;
    inset: 0;
    display: flex;
    gap: 36px;
    padding: 0 40px 0 0;
  }

  .art {
    position: relative;
    width: var(--panel-h);
    height: var(--panel-h);
    flex-shrink: 0;
    overflow: hidden;
    background: var(--bg-well);
  }
  .art img {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }
  /* A station's logo on a plate, and the radio mark on its tint (B17). */
  .art--station {
    background: none;
  }
  .art__plate,
  .art__mark {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .art__plate {
    background: var(--station-logo-plate);
    box-shadow: inset 0 0 0 1px var(--station-logo-plate-line);
  }
  .art__mark {
    background: radial-gradient(90% 90% at 30% 25%, rgba(var(--c-radio-rgb), 0.24), rgba(var(--c-radio-rgb), 0.08));
    box-shadow: inset 0 0 0 1px rgba(var(--c-radio-rgb), 0.3);
  }
  .art .is-dim {
    opacity: 0.45;
  }

  /* The panel's placeholder at the strip's size (Bar States, strip-pending). */
  .art__empty {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 18px;
    background: linear-gradient(160deg, var(--c-lms-07), var(--c-artist-06));
  }
  .art__glyph {
    width: 96px;
    height: 96px;
    border-radius: var(--r-circle);
    border: 2px solid color-mix(in oklab, var(--accent-lms) 40%, transparent);
    display: grid;
    place-items: center;
  }
  .art__glyph::before {
    content: '';
    width: 24px;
    height: 24px;
    border-radius: var(--r-circle);
    background: color-mix(in oklab, var(--accent-lms) 45%, transparent);
  }
  .art__empty span {
    font-family: var(--font-mono);
    font-size: var(--t-label);
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }

  .main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    padding: 32px 0;
  }
  .head {
    display: flex;
    align-items: flex-start;
    gap: 20px;
    min-height: 0;
  }
  .meta {
    flex: 1;
    min-width: 0;
  }

  .title {
    font-size: 42px;
    line-height: 1.06;
    font-weight: 700;
    letter-spacing: var(--track-tight);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* Artist at most 62% of the line, the album the rest, the year kept
     (round 2, *Strip*). **Larger than the design, the year straight after
     the album** (George, 2026-10-04, on the bars: "increase the size of
     artist, album and year. Track title should stay the same ... the year
     ... should just come after the album, not at the end of the line"). */
  .metaline {
    display: flex;
    align-items: baseline;
    gap: 14px;
    margin-top: 12px;
    min-width: 0;
  }
  .artist {
    font-size: 36px;
    font-weight: 600;
    color: var(--accent-artist);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    flex-shrink: 1;
    min-width: 0;
    max-width: 62%;
  }
  /* The panel's link: 44px tall to the finger, no taller to the eye. */
  .artist--link {
    font: inherit;
    font-size: 36px;
    font-weight: 600;
    border: none;
    background: none;
    padding: 6px 0;
    margin: -6px 0;
    text-align: left;
  }
  .artist--link:active:not(:disabled) { color: var(--c-artist-hi); }
  .album {
    font-size: 32px;
    color: var(--ink-quiet);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    flex: 0 1 auto;
    min-width: 0;
  }
  .year {
    font-family: var(--font-mono);
    font-size: 28px;
    color: var(--ink-quiet);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .is-empty { visibility: hidden; }

  /* ---- a station (§4, Bars): title 44 from y 28, the second line at 94,
     the quality line at 150 (100 with no second line), the status 40 under
     it; the heart 60 and the radio mark 40 at the top right. ---- */
  .strip[data-source='radio'] .head { gap: 24px; }
  .title--radio {
    margin-top: -4px;
    font-size: 44px;
    line-height: 60px;
  }
  .metaline--radio { margin-top: 6px; }
  .quality {
    margin-top: 7px;
    font-family: var(--font-mono);
    font-size: 22px;
    line-height: 30px;
    letter-spacing: 0.04em;
    color: var(--ink-quiet);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .quality--alone { margin-top: 12px; }
  .status {
    margin-top: 10px;
    display: flex;
    align-items: center;
    gap: 12px;
    color: var(--accent-warn);
    min-width: 0;
  }
  .status__head {
    font-size: 24px;
    font-weight: 700;
    white-space: nowrap;
  }
  .status__try {
    font-family: var(--font-mono);
    font-size: 18px;
    color: var(--ink-muted);
  }
  .status__note {
    font-size: 18px;
    color: var(--ink-muted);
    white-space: nowrap;
  }
  .status__spin,
  .i-spin :global(svg) {
    animation: bar-np-spin 1s linear infinite;
  }
  .status__spin { display: flex; }
  @keyframes bar-np-spin {
    to { transform: rotate(360deg); }
  }
  /* Above the pull band, as the lyrics switch is: the control under the
     finger wins. */
  .fav {
    position: relative;
    z-index: 5;
    margin-top: -8px;
    width: var(--ctl);
    height: var(--ctl);
    border-radius: var(--r-circle);
    background: var(--ink-fill);
    border: 0;
    padding: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .fav:active { transform: scale(0.95); }

  /* ---- lyrics ---- */
  /* **The lyrics, centred and larger** in the space the title and artist
     left (George, 2026-10-04): the head takes what the progress leaves, and
     the lines sit in its middle. */
  .strip:not([data-lyrics='off']) .head { flex: 1; }
  .strip:not([data-lyrics='off']) .meta {
    align-self: stretch;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
  }
  .strip:not([data-lyrics='off']) .meta > * { max-width: 100%; }
  .synced {
    display: flex;
    flex-direction: column;
    gap: 6px;
    width: 100%;
  }
  .synced__line {
    font-size: 34px;
    line-height: 1.3;
    min-height: 1.3em;
    font-weight: 500;
    color: var(--c-ink-85);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    transition: color 320ms ease, opacity 320ms ease;
  }
  .synced__line.is-near { opacity: 0.42; }
  .synced__line.is-now {
    font-weight: 700;
    color: var(--accent-artist);
  }
  .plain {
    display: flex;
    flex-direction: column;
    gap: 2px;
    width: 100%;
    height: 156px;
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-width: none;
    touch-action: pan-y;
    -webkit-mask-image: linear-gradient(180deg, #000 70%, transparent 100%);
    mask-image: linear-gradient(180deg, #000 70%, transparent 100%);
  }
  .plain::-webkit-scrollbar { display: none; }
  /* A 26px pitch: what the design shows, where its four lines are squeezed
     into the 104px box (its lines shrink as flex items; these do not). */
  .plain__line {
    font-size: 30px;
    line-height: 38px;
    min-height: 38px;
    color: var(--c-ink-85);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    flex-shrink: 0;
  }
  .credit {
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.1em;
    color: var(--ink-quiet);
    margin-top: 8px;
  }
  .skel {
    margin-top: 16px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .skel span {
    display: block;
    height: 18px;
    border-radius: var(--r-5);
    background: var(--ink-line);
    animation: barSkel 1500ms ease-in-out infinite;
  }
  .skel span:nth-child(1) { width: 62%; }
  .skel span:nth-child(2) { width: 80%; animation-delay: 150ms; }
  .skel span:nth-child(3) { width: 48%; animation-delay: 300ms; }
  @keyframes barSkel {
    50% { opacity: 0.45; }
  }
  .lyrnote {
    margin-top: 14px;
    font-size: 22px;
    color: var(--ink-quiet);
  }
  /* The panel's error row, with Retry at the bar's 44px floor. */
  .offline {
    margin-top: 14px;
    max-width: 760px;
    display: flex;
    align-items: center;
    gap: 14px;
    min-height: 60px;
    border-radius: var(--r-14);
    background: var(--c-ink-05);
    border: 1px solid var(--c-ink-12);
    padding: 0 8px 0 18px;
  }
  .offline span {
    flex: 1;
    min-width: 0;
    font-size: 18px;
    color: var(--ink-muted);
  }
  .offline__retry {
    display: inline-flex;
    align-items: center;
    height: 44px;
    padding: 0 18px;
    border-radius: var(--r-10);
    background: var(--c-bluetooth-16);
    border: 1px solid var(--c-bluetooth-35);
    font-family: var(--font-mono);
    font-size: var(--t-label);
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--accent-bluetooth);
    flex-shrink: 0;
  }
  .offline__retry:active { background: var(--c-bluetooth-30); }

  .mark {
    height: 30px;
    display: flex;
    align-items: center;
    flex-shrink: 0;
  }
  .mark--radio {
    height: 40px;
    margin-top: 2px;
  }

  /* Three bars; on, the artist coral (Bar Frame's lyrBg / lyrLine / lyrInk).
     Above the pull band: see `band` in the script. */
  .lyrswitch {
    position: relative;
    z-index: 5;
    width: 60px;
    height: 60px;
    flex-shrink: 0;
    border-radius: 50%;
    padding: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 5px;
    background: var(--ink-fill);
    border: 1px solid var(--c-ink-12);
    --lyr-ink: var(--c-ink-66);
  }
  .lyrswitch.is-on {
    background: var(--c-artist-16);
    border-color: var(--c-artist-45);
    --lyr-ink: var(--accent-artist);
  }
  .lyrswitch:active { transform: scale(0.95); }
  .lyrswitch i {
    display: block;
    width: 24px;
    height: 3px;
    border-radius: 2px;
    background: var(--lyr-ink);
  }
  .lyrswitch i:nth-child(2) { width: 18px; }

  /* ---- progress: the panel's, laid out the bar's way ---- */
  .progress {
    margin-top: auto;
    display: flex;
    align-items: center;
    gap: 16px;
  }
  .progress__time {
    font-family: var(--font-mono);
    font-size: 16px;
    letter-spacing: 0.04em;
    color: var(--c-ink-62);
    flex-shrink: 0;
  }
  .progress__rail {
    flex: 1;
    position: relative;
    height: 10px;
  }
  /* The touch area: taller than the line (ADR-0200). */
  .progress__rail--seek { cursor: pointer; touch-action: none; }
  .progress__rail--seek::before {
    content: '';
    position: absolute;
    inset: -18px 0;
  }
  .progress__track {
    position: relative;
    height: 10px;
    border-radius: var(--r-pill);
    background: var(--c-ink-13);
    overflow: hidden;
  }
  /* Translated, not resized (Finding 057), as on the panel. */
  .progress__fill {
    position: absolute;
    inset: 0;
    border-radius: var(--r-pill);
    background: var(--src-accent);
    transform: translateX(calc(var(--pos, 0%) - 100%));
    transition: transform 500ms linear;
    will-change: transform;
  }
  .progress__fill.is-held { transition: none; }
  /* No position: the panel's faded separator, times hidden but holding
     their room, so it never reads as a bar stuck at zero. */
  .strip[data-position='none'] .progress__fill { display: none; }
  .strip[data-position='none'] .progress__track {
    background: linear-gradient(
      90deg,
      var(--c-ink-00),
      var(--c-ink-15) 16%,
      var(--c-ink-15) 84%,
      var(--c-ink-00)
    );
  }
  .strip[data-position='none'] .progress__time { visibility: hidden; }
  /* A station has no position: the inert rule alone, the bar's width, at
     y 236; grouped, at 204 with the chip at 224 (B20). */
  .strip[data-source='radio'] .progress__time { display: none; }
  .strip[data-source='radio'] .progress { margin-bottom: 8px; }
  .strip[data-source='radio'] .groupmark { margin-top: 2px; }
  .strip[data-source='radio'] .groupmark + .transport { margin-top: 16px; }

  /* ---- transport ---- */
  .transport {
    position: relative;
    z-index: 1;
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    margin-top: 22px;
  }
  /* **The grouped mark midway between the bar and the play control**
     (ADR-0166, 3a). The times share the progress row here, so the 22px
     between the rows cannot hold a 36px chip: grouped, the chip goes between
     them and the progress row rises into the room above it, the transport
     staying where it is. The track's bottom is 5.5px above its row's; 6 + 5.5
     above the chip, 12 below it. */
  .groupmark {
    position: relative;
    z-index: 1;
    margin-top: 6px;
    min-width: 0;
  }
  .groupmark + .transport { margin-top: 12px; }
  .transport__mid { display: flex; align-items: center; gap: 22px; }
  .transport__right { justify-self: end; display: flex; align-items: center; gap: 18px; }

  /* Dimmed, as on the panel: the source has it, it cannot work now. */
  .btn:disabled { opacity: 0.4; }
  .btn {
    width: var(--ctl);
    height: var(--ctl);
    border: 0;
    padding: 0;
    border-radius: var(--r-circle);
    background: var(--ink-fill);
    color: var(--ink);
    display: grid;
    place-items: center;
    flex-shrink: 0;
  }
  .btn:active { transform: scale(0.95); }
  .btn--lg {
    width: var(--ctl-lg);
    height: var(--ctl-lg);
    background: var(--c-ink-09);
  }
  .btn--play {
    width: var(--ctl-play);
    height: var(--ctl-play);
    background: var(--play-fill);
    color: var(--ink-on-accent);
    box-shadow: 0 0 22px var(--c-artist-22), 0 12px 30px var(--c-artist-35);
  }
  .i-play {
    width: 0;
    height: 0;
    border-left: 30px solid currentColor;
    border-top: 19px solid transparent;
    border-bottom: 19px solid transparent;
    margin-left: 8px;
  }
  .i-pause {
    width: 26px;
    height: 34px;
    background: linear-gradient(to right, currentColor 0 8px, transparent 8px 18px, currentColor 18px 26px);
  }
  .btn--play[data-shows='playing'] .i-play,
  .btn--play:not([data-shows='playing']) .i-pause { display: none; }
  /* ADR-0180: a station's Stop, and its spinner while it reconnects. */
  .i-stop,
  .i-spin { display: none; }
  .btn--play[data-radio] .i-pause { display: none; }
  .btn--play[data-radio='stop'][data-shows='playing'] .i-stop {
    display: block;
    width: 17px;
    height: 17px;
    border-radius: 3px;
    background: currentColor;
  }
  .btn--play[data-radio='reconnecting'] .i-play { display: none; }
  .btn--play[data-radio='reconnecting'] .i-spin { display: flex; }

  .i-prev,
  .i-next { display: flex; align-items: center; }
  .i-prev::before { content: ''; width: 3px; height: 19px; background: currentColor; border-radius: 2px; }
  .i-prev::after {
    content: '';
    width: 0;
    height: 0;
    border-right: 13px solid currentColor;
    border-top: 10px solid transparent;
    border-bottom: 10px solid transparent;
    margin-left: 3px;
  }
  .i-next::before {
    content: '';
    width: 0;
    height: 0;
    border-left: 13px solid currentColor;
    border-top: 10px solid transparent;
    border-bottom: 10px solid transparent;
    margin-right: 3px;
  }
  .i-next::after { content: ''; width: 3px; height: 19px; background: currentColor; border-radius: 2px; }

  .btn--toggle {
    background: var(--ink-fill);
    border: 1px solid var(--c-ink-12);
    --toggle-ink: var(--c-ink-66);
  }
  .btn--toggle.is-on {
    background: var(--c-lms-16);
    border-color: var(--c-lms-42);
    --toggle-ink: var(--accent-lms);
  }
  .i-shuffle { position: relative; width: 32px; height: 28px; display: block; }
  .i-shuffle i,
  .i-shuffle b { position: absolute; display: block; background: var(--toggle-ink); }
  .i-shuffle i:nth-child(1) { left: 0.5px; top: 13.5px; width: 17px; height: 3px; border-radius: 2px; transform: rotate(-54.5deg); }
  .i-shuffle i:nth-child(2) { left: 0.5px; top: 13.5px; width: 17px; height: 3px; border-radius: 2px; transform: rotate(54.5deg); }
  .i-shuffle i:nth-child(3) { left: 13px; top: 6.5px; width: 11px; height: 3px; }
  .i-shuffle i:nth-child(4) { left: 13px; top: 20.5px; width: 11px; height: 3px; }
  .i-shuffle b {
    background: none;
    width: 0;
    height: 0;
    border-left: 8px solid var(--toggle-ink);
    border-top: 5px solid transparent;
    border-bottom: 5px solid transparent;
  }
  .i-shuffle b:nth-child(5) { left: 24px; top: 3px; }
  .i-shuffle b:nth-child(6) { left: 24px; top: 17px; }

  .i-repeat { position: relative; width: 26px; height: 26px; display: block; }
  .i-repeat i,
  .i-repeat b { position: absolute; display: block; }
  .i-repeat i { background: var(--toggle-ink); border-radius: 1px; }
  .i-repeat i:nth-child(1) { left: 3px; top: 3px; width: 15px; height: 3px; }
  .i-repeat i:nth-child(2) { left: 3px; top: 3px; width: 3px; height: 14px; }
  .i-repeat i:nth-child(3) { left: 20px; top: 9px; width: 3px; height: 14px; }
  .i-repeat i:nth-child(4) { left: 8px; top: 20px; width: 15px; height: 3px; }
  .i-repeat b { width: 0; height: 0; border-left: 4px solid transparent; border-right: 4px solid transparent; }
  .i-repeat b:nth-child(5) { left: 17.5px; top: 2px; border-top: 7px solid var(--toggle-ink); }
  .i-repeat b:nth-child(6) { left: 0.5px; top: 17px; border-bottom: 7px solid var(--toggle-ink); }
  .i-repeat__one {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
    font-family: var(--font-mono);
    font-size: 12px;
    font-weight: 700;
    line-height: 1;
    color: var(--toggle-ink);
  }

  .btn--queue {
    background: var(--c-bluetooth-12);
    border: 1px solid var(--c-bluetooth-30);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 5px;
    position: relative;
  }
  .btn--queue i { width: 26px; height: 3px; border-radius: 2px; background: var(--accent-bluetooth); }
  .btn--queue i:last-of-type { width: 15px; }
  .btn__badge {
    position: absolute;
    top: -3px;
    right: -3px;
    min-width: 24px;
    height: 24px;
    padding: 0 6px;
    border-radius: 999px;
    background: var(--accent-bluetooth);
    color: var(--ink-on-accent);
    font-family: var(--font-mono);
    font-size: var(--t-label);
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  /* ---- the pull band ---- */
  .pullband {
    position: absolute;
    left: 0;
    right: 0;
    top: 0;
    height: 44px;
    z-index: 4;
    touch-action: none;
  }
  /* Centred on the space right of the art, which now runs edge to edge
     (George, 2026-10-04), not on the whole bar. */
  .handle {
    position: absolute;
    left: calc(var(--panel-h) + (100% - var(--panel-h)) / 2);
    top: 12px;
    width: 88px;
    height: 6px;
    margin-left: -44px;
    border-radius: 3px;
    background: var(--c-ink-42);
    z-index: 4;
    pointer-events: none;
  }
  /* ADR-0122: Minimise, over the art's top-left corner - **below the pull
     band** (George, 2026-10-09: it must not overlap the area that pulls the
     tray down). The band is the top 44 px across the whole strip and sits
     above the art, so a button from 14 px took the upper part of every tap
     as a pull. */
  /* The library's Back over a cover, to the pixel (BarLibrary's
     `.nav--over .round`; George, 2026-10-10: "the same position and size as
     the back button when navigating the library"). Its top 20px lie in the
     44px pull band: above it, as the lyrics switch is - the control under
     the finger wins, and the band keeps the rest of the bar's width. */
  .minimise {
    position: absolute;
    top: 24px;
    left: 24px;
    z-index: 5;
    width: var(--ctl);
    height: var(--ctl);
    border-radius: 50%;
    border: 0;
    background: var(--c-ground-55);
    display: grid;
    place-items: center;
    padding: 0;
    cursor: pointer;
  }
  .minimise:active {
    transform: scale(0.95);
    background: var(--ink-fill-press);
  }
  /* Pointing right, where the mini strip is on a bar (George, 2026-10-09);
     the panel's points down, to its own. */
  .minimise__chev {
    width: 14px;
    height: 14px;
    border-right: 3px solid var(--ink);
    border-bottom: 3px solid var(--ink);
    transform: translateX(-4px) rotate(-45deg);
  }
</style>
