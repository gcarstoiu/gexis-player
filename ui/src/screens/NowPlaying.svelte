<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Now Playing. Ported from design/now-playing.html; the styles are that
  file's, trimmed to what this screen uses. Controls appear when the active
  renderer declares them (capabilities[active].controls) and are disabled
  while not in controls.available (ADR-0037). Commands go to
  /transport/{command}; their result returns on /state.
-->
<script>
  import NavIcon from '../lib/NavIcon.svelte';
  import { onDestroy, untrack } from 'svelte';
  import { lyricsAsk, lyricsShown } from '../lib/panelView.js';
  import { parseSynced, sungOf, activeAt, anchorOf } from '../lib/lyrics.js';
  import { pressing } from '../lib/press.svelte.js';
  import SourceMark from '../lib/SourceMark.svelte';
  import VolumeIcon from '../lib/VolumeIcon.svelte';
  import LockIcon from '../lib/LockIcon.svelte';
  import { retryEnrichment, trackEnrichment } from '../lib/enrichment.js';
  import { artistsCached, foldedName, loadArtistGenres } from '../lib/library.js';
  import QueueRail from './QueueRail.svelte';
  import PanelGroupMark from './group/PanelGroupMark.svelte';
  import { group } from '../lib/group.svelte.js';
  import HeartIcon from '../lib/HeartIcon.svelte';
  import RadioMark from '../lib/RadioMark.svelte';
  import StationLogo from '../lib/StationLogo.svelte';
  import Icon from './radio/Icon.svelte';
  import { radio, addFavourite, removeFavourite, qualityLine } from '../lib/radio.js';

  import { sendTransport, fixedMute, fixedOutput, meters } from '../lib/state.js';
  import { playhead, mmss } from '../lib/playhead.svelte.js';
  import { seekBar, STEP_S } from '../lib/seekBar.svelte.js';
  import { playToggle } from '../lib/playToggle.svelte.js';

  // `rootless` is ADR-0079: with LMS off this screen *is* the home screen, so
  // there is no home to go to. The left button becomes Settings and the artist
  // line stops being a link - George, 2026-09-25: *"The home button is
  // replaced by settings button... Tapping in the artist does nothing."* An
  // absent `onartist` is what makes the line inert, so nothing here can offer
  // a page that is not reachable.
  let { active, metadata, volume, controls = [], available = [], shuffle = null, repeat = null, queue = null, onvolume, onvisualisation, ondashboard = null, onhome, onartist,
    //: George, 2026-10-14: the release title opens the album page.
    onalbum, onminimise = null, rootless = false } = $props();
  const artistLinked = $derived(!!onartist);
  //: The library's artists by folded name: a similar artist is a link only
  //: when the library has them (ADR-0079).
  let libraryNames = $state(new Set());
  $effect(() => {
    if (!artistLinked) return;
    artistsCached()
      .then((all) => (libraryNames = new Set(all.map((a) => foldedName(a.name)))))
      .catch(() => {});
  });

  const transport = $derived(metadata?.transport ?? null);

  //: **ADR-0166 (3a): the grouped mark, midway between the progress bar and
  //: the play control**, centred on the transport. Placed by that rule, from
  //: the footer's own layout - offsets, so a screen still sliding in is
  //: measured as it will stand.
  let footerEl = $state(null);
  let railEl = $state(null);
  let barEl = $state(null);
  let markTop = $state(null);
  function placeMark() {
    if (!footerEl || !railEl || !barEl) return;
    const play = barEl.querySelector('.btn--play') ?? barEl.querySelector('.bar__mid') ?? barEl;
    const railBottom = railEl.offsetTop + railEl.offsetHeight;
    const playTop = play.offsetParent === footerEl ? play.offsetTop : barEl.offsetTop;
    markTop = (railBottom + playTop) / 2;
  }
  $effect(() => {
    if (!$group || !footerEl) return;
    placeMark();
    const observer = new ResizeObserver(placeMark);
    observer.observe(footerEl);
    return () => observer.disconnect();
  });

  // An artwork URL that fails to load falls back to the pending glyph.
  let failedArtwork = $state(null);
  //: What the renderer sent, and only then what enrichment found. ADR-0012
  //: is additive-only: a cover looked up from a fuzzy AVRCP string must
  //: never replace one the renderer supplied, it can only fill a hole
  //: (George, 2026-09-18: no artwork at all over Bluetooth).
  const artwork = $derived.by(() => {
    const supplied = metadata?.artwork;
    if (supplied && supplied !== failedArtwork) return supplied;
    const found = artistInfo.enrichment?.album_art;
    return found && found !== failedArtwork ? found : null;
  });

  //: Home and the visualisation button say they were pressed, like the home
  //: screen's own tiles (ADR-0066, extended 2026-09-25).
  const press = pressing();

  //: For the 64px places. See ADR-0070.
  const smallArtwork = $derived(metadata?.artwork_small || artwork);

  const head = playhead(() => metadata);
  //: ADR-0200: the bar moves the track where the source can.
  const bar = seekBar(head, () => available.includes('seek'), () => metadata);

  // ADR-0037: shown when the renderer has the command.
  const hasPlayPause = $derived(controls.includes('play') && controls.includes('pause'));

  // The icon flips on press; see playToggle.svelte.js.
  const toggle = playToggle(() => transport, () => active);

  // Shuffle and repeat show what the renderer reports (LMS answers in about
  // 0.5 s, Finding 028), so unlike play they do not flip on press. Repeat
  // steps off -> all -> one, the design's order.
  const NEXT_REPEAT = { off: 'all', all: 'one', one: 'off' };

  async function skip(command, body) {
    try {
      await sendTransport(command, body);
    } catch (err) {
      console.info('transport:', err.message);
    }
  }

  // The queue is LMS-only in the design; shuffle and repeat follow the
  // renderer's declaration (ADR-0037).
  const lmsOnly = $derived(active === 'lms');

  // The badge counts what is still to come, not the track playing now -
  // the rail's own "Up next" (the design's `queueCount`).
  const upNext = $derived(Math.max(0, (queue?.items?.length ?? 0) - (queue?.index ?? 0) - 1));

  // The Artist, Release and Lyrics tabs (ADR-0040). **The lookup itself
  // lives in lib/enrichment.js**, because the mini strip needs the same
  // answer while this screen is not mounted at all - the library is open
  // exactly when the strip is on show (George, 2026-09-18: no cover on the
  // strip for a Bluetooth track whose cover had been found).
  let tab = $state('track');
  //: ADR-0101 as amended 2026-10-05: the phone's Lyrics toggle - applied
  //: once and cleared - and what this screen shows, told back.
  $effect(() => {
    const a = $lyricsAsk;
    if (!a) return;
    untrack(() => {
      tab = a.on ? 'lyrics' : 'track';
      lyricsAsk.set(null);
    });
  });
  $effect(() => {
    lyricsShown.set(tab === 'lyrics');
  });
  onDestroy(() => lyricsShown.set(false));
  const artistInfo = $derived($trackEnrichment);

  const initialsOf = (name) =>
    (name ?? '')
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((word) => word[0].toUpperCase())
      .join('') || '?';

  const info = $derived(artistInfo.enrichment);

  //: Both sources hard-wrap their text and separate paragraphs with a blank
  //: line. Rendered as one string the browser collapses every one of those
  //: into a single blob (George, 2026-09-18).
  const asParagraphs = (text) =>
    (text ?? '')
      .split(/\n\s*\n/)
      .map((block) => block.replace(/\s*\n\s*/g, ' ').trim())
      .filter(Boolean);
  const bioParagraphs = $derived(asParagraphs(info?.biography));
  const noteParagraphs = $derived(asParagraphs(info?.album_note));

  //: **Clamped with a fade, not scrolled.** The panel already scrolls, and a
  //: second scroller inside it takes the finger meant for the first - the
  //: same reason the artist page clamps its biography. Cut off with no fade
  //: and no control, the text just looked truncated (George, on the panel,
  //: 2026-09-20).
  //:
  //: **The whole block is the tap target and there is no More/Less.** George
  //: took the control away the next day - *"tapping in the text works
  //: perfectly as a toggle and the bottom fade indicates that there is more
  //: to be read"* - which makes the fade the only signal, so it is drawn
  //: only when something is actually under it. A fade over a note that is
  //: already whole would be the lie the control used to cover for.
  const FOLD_MAX = 128;
  let bioOpen = $state(false);
  let noteOpen = $state(false);
  let bioEl = $state(null);
  let noteEl = $state(null);
  let bioClipped = $state(false);
  let noteClipped = $state(false);
  //: `scrollHeight` is the content's height whether or not the clamp is on,
  //: so one test serves both states. Measured after a frame, because the
  //: paragraphs have only just been written into the element.
  //: The block is a tap target, so it answers the keyboard too - the panel
  //: and a phone take the same input, and a keyboard is one of them.
  function foldKey(event, toggle) {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    toggle();
  }
  function clipCheck(el, set) {
    if (!el) {
      set(false);
      return;
    }
    const frame = requestAnimationFrame(() => set(el.scrollHeight > FOLD_MAX + 2));
    return () => cancelAnimationFrame(frame);
  }
  $effect(() => {
    void bioParagraphs, tab;
    return clipCheck(bioEl, (v) => (bioClipped = v));
  });
  $effect(() => {
    void noteParagraphs, tab;
    return clipCheck(noteEl, (v) => (noteClipped = v));
  });
  //: The artist page carries the library's own genres for an artist (9c) and
  //: the design puts the same pills in this tab. LMS answers them by artist
  //: id, so the name a renderer reports has to be resolved through the
  //: library's cached artist list first - usually already in hand, and one
  //: small request when it is not. Fetched when the tab is opened rather
  //: than for every track, because most tracks are never looked at here.
  //:
  //: Nothing found means no pills. **The region blanks, never the screen**
  //: (ADR-0014): a renderer whose artist is not in this library - anything
  //: over Bluetooth or Spotify - simply has none.
  //: **Depended on by name, not by the metadata object** (2026-09-26). An
  //: effect reading `metadata?.artist` depends on the whole object, so any
  //: renderer that republishes it often re-ran this: it blanked the pills,
  //: re-fetched them and put them back, and the row vanishing and returning
  //: moved everything below it. George caught it on video: *"the artist tab in
  //: now playing jumps up and down."*
  //:
  //: **It only showed with Plexamp, and that is measured, not assumed.** The
  //: daemon does not tick: LMS pushed state **0.1 times a second** while
  //: playing, and the panel interpolates the playhead between reports. The
  //: Plexamp plugin was pushing **1.1 times a second** because its position had
  //: moved - twenty times the traffic - so the effect re-ran once a second
  //: there and effectively never for LMS. Measured with the old bundle and
  //: Plexamp playing: `pills=5/0`, `bioTop=271/242`, `similarTop=470/441`;
  //: with this fix, one value each. **The plugin was fixed too**, so neither
  //: half depends on the other.
  //:
  //: A `$derived` is memoised by value, so the same artist name does not
  //: retrigger anything. This is the whole fix; the blanking below is correct
  //: once it only happens when the artist actually changes.
  const artistName = $derived(metadata?.artist ?? null);
  let genres = $state([]);
  $effect(() => {
    const name = artistName;
    const open = tab === 'artist';
    genres = [];
    if (!name || !open) return;
    let dropped = false;
    (async () => {
      try {
        const wanted = foldedName(name);
        const match = (await artistsCached()).find((a) => foldedName(a.name) === wanted);
        if (!match) return;
        const found = await loadArtistGenres(match.id);
        if (!dropped) genres = found ?? [];
      } catch (err) {
        console.info('genres:', err.message);
      }
    })();
    return () => {
      dropped = true;
    };
  });

  //: A new track is a new text; neither fold survives it.
  $effect(() => {
    void info;
    bioOpen = false;
    noteOpen = false;
  });

  // An LRC body is `[mm:ss.xx] text` per line. Lines without a stamp are
  // kept - LRCLIB files carry `[ar:]`-style headers and blank beats - but
  // only stamped ones can be followed.
  const synced = $derived(parseSynced(info?.lyrics_synced));
  //: **A stamped line with no words is timing, not a lyric.** LRC bodies use
  //: them for the run-in, for instrumental breaks and for the outro, and
  //: following them literally leaves the panel blank in the middle of a song
  //: and again at the end - which reads as a fault rather than as silence
  //: (George, on the panel, 2026-09-20). So the words are kept apart from the
  //: timing: these are the lines that have any, each remembering where it sat
  //: so the clock can still be followed.
  const sungLines = $derived(sungOf(synced));
  const plainLines = $derived((info?.lyrics ?? '').split('\n'));
  //: The design keeps the compact Track panel while the lookup is running,
  //: so the screen does not jump from the tall block to the short one when
  //: the words arrive.
  //: Also while plain words are held back for timed ones that may still
  //: come (ADR-0184, 7): looking, never plain words and then a swap.
  const lyricsPending = $derived(artistInfo.state === 'loading' || artistInfo.lyricsPending);

  // Which synced line is current. The playhead interpolates between pushes
  // (playhead.svelte.js), so this follows the same clock the progress bar
  // does rather than a second one.
  const activeLine = $derived(synced.length ? activeAt(synced, head.elapsed) : -1);
  //: Which line the panel rests on: the last one that was sung. Through a
  //: gap - or after the final word - it stays there rather than emptying,
  //: and `singing` is false, so it is shown without the highlight.
  const anchor = $derived(anchorOf(sungLines, activeLine));
  const singing = $derived(anchor >= 0 && sungLines[anchor]?.src === activeLine);

  //: The design's compact synced view: **three** lines, one either side of
  //: the current one (2026-09-22, was five). Three at 32px need ~157px, and
  //: the rest of the column goes to the title block above rather than to
  //: more lyric context.
  const window3 = $derived.by(() => {
    if (!sungLines.length) return [];
    const at = Math.max(0, anchor);
    return [at - 1, at, at + 1]
      .filter((n) => n >= 0 && n < sungLines.length)
      .map((n) => ({ ...sungLines[n], n, distance: Math.abs(n - at) }));
  });
  //: **What of the three fits whole** (sofapi's TV, 2026-10-31: under a
  //: two-row title, the current line wrapped and the three were squeezed
  //: into the strip, writing over each other). Each keeps its height; when
  //: they do not fit, the line before gives way first, then the one after.
  //: The current line is always shown.
  let stripBox = $state(null);
  let stripEls = $state([]);
  let stripDropped = $state(new Set());
  $effect(() => {
    const lines = window3, box = stripBox;
    if (!box) return;
    const fit = () => {
      const now = lines.findIndex((l) => l.distance === 0);
      const gap = parseFloat(getComputedStyle(box).rowGap) || 0;
      const need = (keep) => keep.reduce((sum, i) => sum + (stripEls[i]?.offsetHeight ?? 0), 0) + gap * (keep.length - 1);
      const all = lines.map((_, i) => i);
      let keep = all;
      if (need(keep) > box.clientHeight + 0.5) keep = keep.filter((i) => i >= now);
      if (need(keep) > box.clientHeight + 0.5) keep = [now];
      stripDropped = new Set(all.filter((i) => !keep.includes(i)));
    };
    fit();
    const watch = new ResizeObserver(fit);
    watch.observe(box);
    return () => watch.disconnect();
  });
  //: The Lyrics tab shows the whole song, not a five-line window, and keeps
  //: the current line in view by translating the list - the design's own
  //: mechanism (`translateY(-(child.offsetTop - lead))`). Measured rather
  //: than computed from a line height, because a long line wraps and stops
  //: being one box tall.
  let lyricsBox = $state(null);
  let lineEls = $state([]);
  let lyricsShift = $state(0);
  $effect(() => {
    // Re-measure when the line changes, when the words change, and when the
    // tab is opened - lyricsBox is null until then.
    const i = anchor, box = lyricsBox, el = lineEls[i];
    if (!box || !el || i < 0) { lyricsShift = 0; return; }
    const lead = box.clientHeight / 2 - el.offsetHeight / 2;
    lyricsShift = Math.min(0, lead - el.offsetTop);
  });

  //: LMS first, enrichment second. See the markup for why the two differ.
  const year = $derived(metadata?.year ?? info?.released ?? null);

  const specs = $derived.by(() => {
    if (!info) return [];
    const out = [];
    if (info.released) out.push(['Released', info.released]);
    if (info.track_count) out.push(['Tracks', String(info.track_count)]);
    if (info.length_s) out.push(['Length', `${Math.round(info.length_s / 60)} min`]);
    if (info.label) out.push(['Label', info.label]);
    return out;
  });

  // ── ADR-0180: a station (design/source/31, picks 6c and 7b; P23-P31) ──
  const isRadio = $derived(active === 'radio');
  const station = $derived(isRadio ? ($radio?.station ?? null) : null);
  const radioState = $derived(isRadio ? ($radio?.state ?? null) : null);
  //: split: artist and title; whole: the line as the title; none: the
  //: station's name as the title (George, 2026-11-14).
  const radioLines = $derived(isRadio ? ($radio?.lines ?? 'split') : null);
  //: Reconnecting or not answering: the art sits back at 0.45.
  const struggling = $derived(radioState === 'reconnecting' || radioState === 'not_answering');
  //: The art: a found cover; else the station's logo, on a plate; else the
  //: radio mark on the radio's tint.
  const radioArt = $derived(!isRadio ? null : !artwork ? 'mark' : station?.logo && artwork === station.logo ? 'logo' : 'cover');
  let artSide = $state(500);
  //: What a station cannot fill: no release; and with nothing sent, no
  //: lyrics or artist either. Drawn at 0.30 and inert.
  const dimTabs = $derived(!isRadio ? [] : radioLines === 'none' ? ['lyrics', 'artist', 'release'] : ['release']);
  $effect(() => {
    if (dimTabs.includes(tab)) untrack(() => (tab = 'track'));
  });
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
  const tried = $derived(($radio?.tries ?? 3) === 3 ? 'three times' : `${$radio?.tries} times`);

  let queueOpen = $state(false);
  // Leaving LMS takes the rail's subject with it.
  $effect(() => {
    if (!lmsOnly) queueOpen = false;
  });
</script>

<div
  class="screen"
  style:--src-accent={`var(--accent-${active}, var(--accent-lms))`}
  data-source={active ?? 'lms'}
  data-transport={transport ?? 'none'}
  data-artwork={artwork ? 'ok' : 'none'}
  data-position={head.hasPosition ? 'ok' : 'none'}
>
  <!-- The weave and the artwork's bleed are drawn once for the whole panel
       (PanelBackground.svelte); this screen keeps only its own veil. -->
  <div class="screen__veil"></div>
  <div class="screen__accent"></div>

  <!-- **The mark alone, at 32px** (design, 2026-09-22). The word beside it
       went: the accent rule along the top edge and the mark itself already
       say which renderer this is, and a third statement in words was the
       one taking the most room. -->
  <span class="srcpill">
    <SourceMark source={active} size={32} color="var(--src-accent)" />
  </span>

  <div class="screen__body">
    <div class="top">
      <div class="art" class:art--station={radioArt === 'logo' || radioArt === 'mark' || struggling} bind:clientWidth={artSide}>
        <!-- ADR-0122: back to the library as it was left, Now Playing down to
             the mini strip (George, 2026-10-06: the chevron top left). -->
        {#if onminimise}
          <button class="minimise" type="button" aria-label="Minimise" data-dpad-back onclick={onminimise}><span class="minimise__chev"></span></button>
        {/if}
        {#if radioArt === 'logo'}
          <!-- ADR-0180: a station's logo on a plate, never stretched to a cover. -->
          <div class="art__plate" class:is-dim={struggling}>
            <StationLogo src={artwork} size={Math.round(artSide * 0.62)} radius="var(--r-30)" />
          </div>
        {:else if radioArt === 'mark'}
          <div class="art__mark" class:is-dim={struggling}>
            <RadioMark size={Math.round(artSide * 0.42)} stroke={1.6} />
          </div>
        {:else if artwork}
          <img src={artwork} alt="" class:is-dim={struggling} onerror={() => (failedArtwork = artwork)} />
        {:else}
          <div class="art__empty">
            <div class="art__glyph"></div>
            <span>artwork pending</span>
          </div>
        {/if}
      </div>

      <div class="meta">
        <div class="tabs" role="tablist" aria-label="Track detail">
          <button class="tab" data-tab="track" data-pointer="underline" type="button" role="tab" aria-selected={tab === 'track'} onclick={() => (tab = 'track')}>Track</button>
          <button class="tab" data-tab="lyrics" data-pointer="underline" type="button" role="tab" aria-selected={tab === 'lyrics'} disabled={dimTabs.includes('lyrics')} onclick={() => (tab = 'lyrics')}>Lyrics</button>
          <button class="tab" data-tab="artist" data-pointer="underline" type="button" role="tab" aria-selected={tab === 'artist'} disabled={dimTabs.includes('artist')} onclick={() => (tab = 'artist')}>Artist</button>
          <button class="tab" data-tab="release" data-pointer="underline" type="button" role="tab" aria-selected={tab === 'release'} disabled={dimTabs.includes('release')} onclick={() => (tab = 'release')}>Release</button>
        </div>

        <div class="panel">
          {#if tab === 'track'}
            <!-- One header, whether or not lyrics are there (design/screens.md
                 §1, and design/now-playing.css says it in as many words).
                 Until 2026-09-20 this branched: a 58px title when there were
                 no synced lyrics and a 38px "compact" variant when there
                 were, so the title jumped the moment lyrics arrived. The
                 design deletes the large variant rather than shrinking it -
                 the block is pinned to the top of the panel and the words,
                 when they exist, sit under a hairline below it. -->
            <div class="trackblock">
              <div class="title" class:title--radio={isRadio} class:is-empty={!metadata?.title}>{metadata?.title ?? ''}</div>
              {#if isRadio && station}
                <!-- 7b: the heart beside the title; a tap adds or removes the station. -->
                <button class="fav" type="button" aria-label={favourite ? 'Remove from favourites' : 'Add to favourites'}
                  aria-pressed={favourite} onclick={toggleFavourite}>
                  <HeartIcon filled={favourite} size={34} />
                </button>
              {/if}
              <!-- Artist, album and year share one baseline row. A station
                   that sends nothing has neither (its name is the title). -->
              {#if !isRadio || metadata?.artist || metadata?.album}
              <div class="metaline">
                <!-- The design links the artist line to that artist's page
                     (`onNpArtist`). -->
                {#if isRadio && !metadata?.artist}
                  <!-- The whole line as the title: the station's name alone. -->
                {:else if artistLinked}
                  <button
                    class="artist artist--link"
                    class:is-empty={!metadata?.artist}
                    type="button"
                    disabled={!metadata?.artist}
                    onclick={() => onartist(metadata.artist)}
                  >{metadata?.artist ?? ''}</button>
                {:else}
                  <!-- ADR-0079: not a disabled button. A control that looks
                       pressable and does nothing reads as a fault; this is
                       simply the artist's name. -->
                  <span class="artist" class:is-empty={!metadata?.artist}
                    >{metadata?.artist ?? ''}</span>
                {/if}
                {#if onalbum && metadata?.album && !isRadio}
                  <!-- George, 2026-10-14: the release title opens its album.
                       A station's name on this line is not an album. -->
                  <button class="album album--link" type="button"
                    onclick={() => onalbum(metadata.album, metadata.artist)}>{metadata.album}</button>
                {:else}
                  <span class="album" class:is-empty={!metadata?.album}>{metadata?.album ?? ''}</span>
                {/if}
                <!-- The release year. LMS first: it carries one per track
                     (songinfo tag `y`) and it is the library's own record.
                     Enrichment's `released` is the fallback - it describes
                     the *release* a lookup matched, so a 1996 track on a 2025
                     compilation reports 2025 there and 1996 here - and it is
                     the only source Spotify and Bluetooth have.
                     Rendered only when there is one, rather than holding an
                     empty slot open. -->
                {#if year && !isRadio}
                  <span class="year">{year}</span>
                {/if}
              </div>
              {/if}

              {#if isRadio}
                <!-- 7b: the quality on its own line, then the rule; under it
                     how the station is doing, when it is not well. -->
                <div class="quality">{qualityLine(station)}</div>
                <div class="trackblock__rule"></div>
                {#if radioState === 'reconnecting'}
                  <div class="status" role="status">
                    <span class="status__spin"><Icon name="spinner" size={34} width={3} /></span>
                    <span class="status__head">Reconnecting</span>
                    <span class="status__try">try {Math.max(1, $radio?.attempt ?? 1)} of {$radio?.tries ?? 3}</span>
                  </div>
                {:else if radioState === 'not_answering'}
                  <div class="status status--stack" role="status">
                    <span class="status__head"><Icon name="warning" size={32} />The station is not answering</span>
                    <span class="status__note">Tried {tried}. Play tries again.</span>
                  </div>
                {/if}
              {:else if sungLines.length || lyricsPending}
                <div class="trackblock__rule"></div>
                <!-- The words take whatever height is left and are centred in
                     it: the design positions the compact lyric view against
                     this box rather than giving it a height of its own. -->
                <div class="trackblock__body">
                  {#if sungLines.length}
                    <div class="lyrics lyrics--synced lyrics--fill" bind:this={stripBox}>
                      {#each window3 as line, i (line.n)}
                        <div class="lyrics__line" class:is-now={line.distance === 0 && singing}
                             class:is-dropped={stripDropped.has(i)} data-distance={line.distance} bind:this={stripEls[i]}>
                          {line.text}
                        </div>
                      {/each}
                    </div>
                  {:else}
                    <div class="looking">
                      <div class="looking__bar"></div>
                      <div class="looking__bar"></div>
                      <div class="looking__bar"></div>
                      <div class="looking__label">Looking for lyrics</div>
                    </div>
                  {/if}
                </div>
              {/if}
            </div>
          {:else if tab === 'lyrics'}
            <!-- No heading of its own: the tab already says Lyrics, and the
                 height goes to the words (George, 2026-10-07: five lines,
                 not three). -->
            <div class="artisttab">

              {#if lyricsPending}
                <div class="skel"><span></span><span></span><span></span></div>
              {:else if info?.instrumental}
                <div class="lyrics__none">Instrumental</div>
              {:else if sungLines.length}
                <!-- The whole song, scrolled to the current line. The Track
                     tab shows three lines because it shares the panel with
                     the header; this tab has the panel to itself, so every
                     line is drawn at a flat weight with only the sung one
                     lit - the fade belongs to the window, not here. -->
                <div class="lyrics lyrics--synced lyrics--scroll" bind:this={lyricsBox}>
                  <div class="lyrics__scroller" style:transform={`translateY(${lyricsShift}px)`}>
                    {#each sungLines as line, i (i)}
                      <div
                        class="lyrics__line"
                        class:is-now={i === anchor && singing}
                        bind:this={lineEls[i]}
                      >{line.text}</div>
                    {/each}
                  </div>
                </div>
                <div class="credit">From {info.lyrics_source}</div>
              {:else if info?.lyrics}
                <div class="lyrics lyrics--plain">
                  {#each plainLines as line, i (i)}
                    <div class="lyrics__line">{line}</div>
                  {/each}
                </div>
                <div class="credit">From {info.lyrics_source}</div>
              {:else if artistInfo.state === 'error'}
                <div class="offline">
                  <span>Lyrics unavailable. Your library is unaffected.</span>
                  <button class="offline__retry" type="button" onclick={retryEnrichment}>Retry</button>
                </div>
              {:else}
                <div class="lyrics__none">No lyrics found for this track.</div>
              {/if}
            </div>
          {:else if tab === 'release'}
            <div class="artisttab">
              <div class="artisttab__head">
                <span class="reltab__art">
                  <!-- 64px, so the row-sized cover (ADR-0070), not the
                       well's 500px one. -->
                  {#if smallArtwork}<img src={smallArtwork} alt="" />{/if}
                </span>
                <span class="reltab__titles">
                  {#if onalbum && metadata?.album}
                    <button class="reltab__name reltab__name--link" type="button"
                      onclick={() => onalbum(metadata.album, metadata.artist)}>{metadata.album}</button>
                  {:else}
                    <span class="reltab__name">{metadata?.album ?? 'No album'}</span>
                  {/if}
                  <span class="reltab__by">
                    {metadata?.artist ?? ''}{info?.released ? `  ·  ${info.released}` : ''}
                  </span>
                  {#if info?.release_type}
                    <span class="reltab__chips"><span class="reltab__chip">{info.release_type}</span></span>
                  {/if}
                </span>
              </div>

              <div class="sect">
                <span class="sect__label">About this release</span>
                <span class="sect__rule"></span>
                {#if artistInfo.state === 'loading'}<span class="sect__note">Looking…</span>{/if}
              </div>

              {#if artistInfo.state === 'loading'}
                <div class="skel"><span></span><span></span><span></span></div>
              {:else if info?.album_note}
                <div
                  class="bio"
                  class:is-clamped={!noteOpen && noteClipped}
                  style:max-height={noteOpen || !noteClipped ? null : `${FOLD_MAX}px`}
                  role="button"
                  tabindex="0"
                  aria-expanded={noteOpen}
                  bind:this={noteEl}
                  onclick={() => (noteOpen = !noteOpen)}
                  onkeydown={(e) => foldKey(e, () => (noteOpen = !noteOpen))}
                >
                  {#each noteParagraphs as para, i (i)}<p class="bio__para">{para}</p>{/each}
                </div>
                <div class="credit">
                  <span>From {info.album_note_source}</span>
                </div>
              {:else if artistInfo.state === 'error'}
                <div class="offline">
                  <span>Release details unavailable. Your library is unaffected.</span>
                  <button class="offline__retry" type="button" onclick={retryEnrichment}>Retry</button>
                </div>
              {:else}
                <div class="sect__empty">No notes for this release.</div>
              {/if}

              {#if specs.length}
                <div class="specs">
                  {#each specs as [k, v] (k)}
                    <div class="spec"><div class="spec__k">{k}</div><div class="spec__v">{v}</div></div>
                  {/each}
                </div>
              {/if}
            </div>
          {:else}
            <div class="artisttab">
              <div class="artisttab__head">
                <span class="artisttab__disc">
                  {#if artistInfo.enrichment?.artist_image}
                    <img src={artistInfo.enrichment.artist_image} alt="" />
                  {:else}
                    <span class="artisttab__initials">{initialsOf(metadata?.artist)}</span>
                  {/if}
                </span>
                <span class="artisttab__titles">
                  {#if artistLinked && metadata?.artist}
                    <!-- George, 2026-10-14: the name opens the artist page. -->
                    <button class="artisttab__name artisttab__name--link" type="button"
                      onclick={() => onartist(metadata.artist)}>{metadata.artist}</button>
                  {:else}
                    <span class="artisttab__name">{metadata?.artist ?? ''}</span>
                  {/if}
                  {#if genres.length}
                    <span class="artisttab__tags">
                      {#each genres as g, i (g)}
                        <span class="gtag gtag--{i % 3}">{g}</span>
                      {/each}
                    </span>
                  {/if}
                </span>
              </div>

              <div class="sect">
                <span class="sect__label">About</span>
                <span class="sect__rule"></span>
                {#if artistInfo.state === 'loading'}<span class="sect__note">Looking…</span>{/if}
              </div>

              {#if artistInfo.state === 'loading'}
                <!-- The design's skeleton: the layout must not jump when the
                     text arrives, so the space is held. -->
                <div class="skel"><span></span><span></span><span></span></div>
              {:else if artistInfo.enrichment?.biography}
                <div
                  class="bio"
                  class:is-clamped={!bioOpen && bioClipped}
                  style:max-height={bioOpen || !bioClipped ? null : `${FOLD_MAX}px`}
                  role="button"
                  tabindex="0"
                  aria-expanded={bioOpen}
                  bind:this={bioEl}
                  onclick={() => (bioOpen = !bioOpen)}
                  onkeydown={(e) => foldKey(e, () => (bioOpen = !bioOpen))}
                >
                  {#each bioParagraphs as para, i (i)}<p class="bio__para">{para}</p>{/each}
                </div>
                <!-- Wikipedia's CC BY-SA and MusicBrainz's CC BY-NC-SA both
                     require the credit beside the text (ADR-0040 §4). -->
                <div class="credit">
                  <span>From {artistInfo.enrichment.biography_source}</span>
                </div>
              {:else if artistInfo.state === 'error'}
                <div class="offline">
                  <span>Artist details unavailable. Your library is unaffected.</span>
                  <button class="offline__retry" type="button" onclick={retryEnrichment}>Retry</button>
                </div>
              {:else}
                <div class="sect__empty">Nothing found for this artist.</div>
              {/if}

              {#if artistInfo.enrichment?.similar?.length}
                <div class="sect">
                  <span class="sect__label">Similar artists</span>
                  <span class="sect__rule"></span>
                </div>
                <div class="similar">
                  {#each artistInfo.enrichment.similar as name (name)}
                    {#if artistLinked && libraryNames.has(foldedName(name))}
                      <!-- George, 2026-10-14: an artist named here opens that
                           artist's page, where the library has them. -->
                      <button class="similar__chip similar__chip--link" type="button"
                        onclick={() => onartist(name)}>{name}</button>
                    {:else}
                      <span class="similar__chip">{name}</span>
                    {/if}
                  {/each}
                </div>
              {/if}
            </div>
          {/if}
        </div>
      </div>
    </div>

    <div class="spacer"></div>

    <div class="footer" bind:this={footerEl}>
      <div class="progress">
        {#snippet track()}
          <div class="progress__track" data-dpad-box>
            <div class="progress__fill" class:is-held={bar.held} style:--pos={`${bar.percent}%`}></div>
          </div>
        {/snippet}
        {#if bar.can}
          <div class="progress__rail progress__rail--seek" bind:this={railEl}
            role="slider" tabindex="-1" aria-label="Position"
            aria-valuemin="0" aria-valuemax={Math.round(head.duration ?? 0)} aria-valuenow={Math.round(bar.elapsed)}
            aria-valuetext={mmss(bar.elapsed)} data-step={STEP_S} ondpadstep={bar.step}
            onpointerdown={bar.down} onpointermove={bar.move} onpointerup={bar.up} onpointercancel={bar.cancel}>
            {@render track()}
          </div>
        {:else}
          <div class="progress__rail" bind:this={railEl}>{@render track()}</div>
        {/if}
        <div class="progress__times">
          <span>{mmss(bar.elapsed)}</span><span>-{mmss((head.duration ?? 0) - bar.elapsed)}</span>
        </div>
      </div>

      {#if $group && markTop != null}
        <div class="group-mark" style:top={`${markTop}px`}>
          <PanelGroupMark g={$group} onopen={onvolume} />
        </div>
      {/if}

      <div class="bar" bind:this={barEl}>
        <div class="bar__left">
          <button
            class="btn btn--home"
            class:is-pressed={press.is('home')}
            type="button"
            aria-label={rootless ? 'Settings' : 'Home'}
            onpointerdown={() => press.down('home')}
            onpointerup={press.up}
            onpointercancel={press.up}
            onclick={() => press.act(onhome)}
          >
            {#if rootless}
              <span class="i-sliders"><i></i><b></b><i></i><b></b></span>
            {:else}
              <NavIcon name="home" />
            {/if}
          </button>
          {#if $meters}
            <!-- ADR-0055 §6: gone, not disabled, on an output that cannot
                 feed it - the same rule ADR-0046 sets for the volume
                 slider. A button that opens a dead screen is worse than no
                 button. -->
            <button
              class="btn"
              class:is-pressed={press.is('viz')}
              type="button"
              aria-label="Visualization"
              onpointerdown={() => press.down('viz')}
              onpointerup={press.up}
              onpointercancel={press.up}
              onclick={() => press.act(onvisualisation)}
            >
              <span class="i-meter">
                <i style="height:12px"></i><i style="height:22px"></i><i style="height:16px"></i><i style="height:8px"></i>
              </span>
            </button>
          {/if}
          {#if ondashboard}
            <!-- ADR-0156: the Home Assistant dashboard, when an address is set. -->
            <button
              class="btn"
              class:is-pressed={press.is('dash')}
              type="button"
              aria-label="Home Assistant dashboard"
              onpointerdown={() => press.down('dash')}
              onpointerup={press.up}
              onpointercancel={press.up}
              onclick={() => press.act(ondashboard)}
            >
              <NavIcon name="room" color="var(--c-ink-85)" />
            </button>
          {/if}
        </div>

        <div class="bar__mid">
          {#if controls.includes('shuffle')}
            <button class="btn btn--toggle" class:is-on={shuffle === true} type="button" aria-label="Shuffle" aria-pressed={shuffle === true} disabled={!available.includes('shuffle')} onclick={() => skip('shuffle', { on: shuffle !== true })}>
              <span class="i-shuffle"><i></i><i></i><i></i><i></i><b></b><b></b></span>
            </button>
          {/if}
          {#if controls.includes('previous')}
            <!-- ADR-0037 §3: has it but cannot work now - shown, disabled. -->
            <button class="btn btn--lg" type="button" aria-label={isRadio ? 'Previous favourite' : 'Previous'} disabled={!available.includes('previous')} onclick={() => skip('previous')}>
              <span class="i-prev"></span>
            </button>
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
          {#if controls.includes('next')}
            <button class="btn btn--lg" type="button" aria-label={isRadio ? 'Next favourite' : 'Next'} disabled={!available.includes('next')} onclick={() => skip('next')}>
              <span class="i-next"></span>
            </button>
          {/if}
          {#if controls.includes('repeat')}
            <button class="btn btn--toggle" class:is-on={repeat === 'all' || repeat === 'one'} type="button" aria-label={`Repeat ${repeat ?? 'off'}`} disabled={!available.includes('repeat')} onclick={() => skip('repeat', { mode: NEXT_REPEAT[repeat ?? 'off'] })}>
              <span class="i-repeat"><i></i><i></i><i></i><i></i><b></b><b></b>{#if repeat === 'one'}<span class="i-repeat__one">1</span>{/if}</span>
            </button>
          {/if}
        </div>

        <div class="bar__right">
          <button
            class="btn"
            class:is-fixed={$fixedOutput}
            type="button"
            aria-label={$fixedOutput ? 'Fixed output' : 'Volume'}
            disabled={!$fixedOutput && !volume}
            onclick={onvolume}
          >
            {#if $fixedOutput && $fixedMute}
              <!-- ADR-0165: muted shows as muted, not as the padlock. -->
              <VolumeIcon percent={100} muted />
            {:else if $fixedOutput}
              <!-- ADR-0046: the state is legible without opening anything. -->
              <LockIcon />
            {:else}
              <VolumeIcon percent={volume?.percent ?? null} muted={!!volume?.muted} />
            {/if}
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

  {#if lmsOnly}
    <QueueRail open={queueOpen} {queue} onclose={() => (queueOpen = false)} />
  {/if}
</div>

<style>
  .screen {
    position: relative;
    width: 1280px;
    height: var(--panel-h);
    overflow: hidden;
    user-select: none;
  }

  .screen__veil {
    position: absolute;
    pointer-events: none;
    inset: 0;
    background: var(--cover-veil);
  }

  .screen__accent {
    position: absolute;
    inset: 0 0 auto 0;
    height: 3px;
    background: linear-gradient(90deg, var(--src-accent), var(--accent-artist));
  }
  /* ADR-0180: a station's own rule. */
  .screen[data-source='radio'] .screen__accent {
    background: var(--radio-rule);
  }

  /* Mark and word only. The pill ground, border and radius were removed from
     the design on 2026-09-19 - the class keeps its name because everything
     that refers to it does, but there is no pill left. */
  .srcpill {
    position: absolute;
    top: 44px;
    right: 56px;
    z-index: 6;
    display: inline-flex;
    align-items: center;
    color: var(--src-accent);
  }
  /* **No pulse.** The badge used to animate its opacity forever while the
     transport was playing, which kept the whole panel composited at 60 fps -
     on the artist grid that was 15.3% of frames dropped on a screen nobody
     was touching, against 2.7% without it
     ([Finding 056](../../../docs/findings/056-why-a-still-panel-is-never-idle.md)).
     George, 2026-09-24: remove it from both surfaces. The badge still says
     which renderer is playing; it says it without breathing. */
  .screen__body {
    position: absolute;
    inset: 0;
    display: grid;
    grid-template-rows: var(--art) 1fr auto;
    padding: var(--pad-screen);
  }

  .top {
    display: grid;
    grid-template-columns: var(--art) minmax(0, 1fr);
    gap: 48px;
    min-height: 0;
  }

  .art {
    position: relative;
    width: var(--art);
    height: var(--art);
    border-radius: var(--r-card);
    overflow: hidden;
    background: var(--bg-well);
    box-shadow: 0 28px 64px var(--c-black-50);
  }
  .art img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }
  .art::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: var(--r-card);
    box-shadow: inset 0 0 0 1px var(--c-white-08);
    pointer-events: none;
  }

  .art__empty {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 20px;
    background: linear-gradient(160deg, var(--c-lms-07), var(--c-artist-06));
  }
  .art__glyph {
    width: 110px;
    height: 110px;
    border-radius: var(--r-circle);
    border: 2px solid color-mix(in oklab, var(--accent-lms) 40%, transparent);
    display: grid;
    place-items: center;
  }
  .art__glyph::before {
    content: '';
    width: 26px;
    height: 26px;
    border-radius: var(--r-circle);
    background: color-mix(in oklab, var(--accent-lms) 45%, transparent);
  }
  /* A station's logo on a plate, and the radio mark on its tint (P24, P25). */
  .art--station {
    background: none;
  }
  .art__plate,
  .art__mark {
    position: absolute;
    inset: 0;
    border-radius: var(--r-card);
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
  .art__empty span {
    font-family: var(--font-mono);
    font-size: var(--t-label);
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }

  .meta {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  .tabs {
    display: flex;
    align-items: center;
    gap: 34px;
    align-self: flex-start;
    flex-shrink: 0;
    margin-bottom: 18px;
    border-bottom: 1px solid var(--c-ink-12);
  }
  .tab {
    font-family: var(--font-mono);
    /* 19px, up from 17 (design, 2026-09-22): the whole meta column grew and
       the tab row grew with it. The 44px target is unchanged - it comes from
       the padding/negative-margin pair, not from the font. */
    font-size: var(--t-body);
    font-weight: 600;
    letter-spacing: var(--track-wide);
    text-transform: uppercase;
    white-space: nowrap;
    color: var(--ink-tab-off);
    min-height: var(--touch-min);
    padding: 16px 2px 9px;
    margin-top: -16px;
    border: 0;
    border-bottom: 3px solid transparent;
    background: none;
  }
  /* Each tab's selected ink and underline are ITS OWN fixed colour, never
     the source accent (design/README.md, "Changed 2026-09-19"). The source
     accent already carries the 3px rule along the top edge and the mark; a
     tab row that also tracked it would say the same thing three times and
     would recolour when the renderer changed, which the tab did not. */
  .tab[aria-selected='true'] { color: var(--ink); }
  /* What a station cannot fill (ADR-0180): at 0.30, inert. */
  .tab:disabled { color: var(--c-ink-30); }
  .tab[data-tab='track'][aria-selected='true']   { border-bottom-color: var(--ink); }
  .tab[data-tab='lyrics'][aria-selected='true']  { border-bottom-color: var(--accent-artist); }
  .tab[data-tab='artist'][aria-selected='true']  { border-bottom-color: var(--accent-bluetooth); }
  .tab[data-tab='release'][aria-selected='true'] { border-bottom-color: var(--accent-lms); }
  /* Under the phone's pointer (ADR-0121; George, 2026-10-14): the tab's own
     underline, as when selected, instead of an outline round it. */
  .tab:global([data-pointer-over]) { color: var(--ink); }
  .tab[data-tab='track']:global([data-pointer-over])   { border-bottom-color: var(--ink); }
  .tab[data-tab='lyrics']:global([data-pointer-over])  { border-bottom-color: var(--accent-artist); }
  .tab[data-tab='artist']:global([data-pointer-over])  { border-bottom-color: var(--accent-bluetooth); }
  .tab[data-tab='release']:global([data-pointer-over]) { border-bottom-color: var(--accent-lms); }

  .panel {
    margin-top: 36px;
    flex: 1;
    min-height: 0;
    position: relative;
  }

  /* Pinned to the panel, so the header sits at the top whether or not the
     words are under it. `.metalyrics` and its modifiers are gone with the
     second layout they belonged to. */
  .trackblock {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  .trackblock__rule {
    height: 1px;
    background: var(--c-ink-12);
    margin-top: 20px;
    flex-shrink: 0;
  }
  .trackblock__body {
    flex: 1;
    min-height: 0;
    position: relative;
    overflow: hidden;
    /* The strip is ghosted at both ends, not merely dimmer: transparent to
       opaque over the first 30% and back over the last 30% (design,
       2026-09-22, which widened it from 9%/91%). A static mask, not a
       filter - ADR-0041. */
    -webkit-mask-image: linear-gradient(180deg, transparent 0, #000 30%, #000 70%, transparent 100%);
    mask-image: linear-gradient(180deg, transparent 0, #000 30%, #000 70%, transparent 100%);
  }

  /* The Artist tab (ADR-0040), ported from the design's About and Similar
     blocks. It occupies the same box as the track block, so switching tabs
     moves nothing else on the screen. */
  /* The Artist, Lyrics and Release tabs occupy the same box as .trackblock,
     so switching tabs moves nothing else on the screen.

     **It is pinned and it scrolls**, which it was not before 2026-09-20.
     `min-height: 238px` with no maximum and no overflow meant long content
     simply grew out of the panel and drew over the transport and the progress
     bar underneath it - George saw it on a track whose lyrics are not synced,
     where the whole song renders as one block. The same fault kept the artist
     biography from scrolling: it was not that the text happened to fit, it
     was that anything longer overflowed silently. */
  .artisttab {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    gap: 14px;
    min-height: 0;
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-width: none;
    touch-action: pan-y;
  }
  .artisttab::-webkit-scrollbar { display: none; }
  .artisttab__head {
    display: flex;
    /* Top-aligned, so the disc stays beside the name when genre pills push
       the column taller - the design's own alignment. */
    align-items: flex-start;
    gap: 16px;
    flex-shrink: 0;
  }
  .artisttab__disc {
    width: 64px;
    height: 64px;
    border-radius: 50%;
    overflow: hidden;
    position: relative;
    flex-shrink: 0;
    background: var(--ink-fill);
    box-shadow: inset 0 0 0 1px var(--c-white-14);
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .artisttab__disc img {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .artisttab__initials {
    font-family: var(--font-mono);
    font-size: 22px;
    font-weight: 700;
    color: var(--ink-muted);
  }
  .artisttab__titles {
    flex: 1;
    min-width: 0;
  }
  .artisttab__name {
    display: block;
    /* Rides `--t-artist` with the Track header, 25 -> 35 (George, 2026-09-22:
       *"Grow both"*). The drop does not redraw this panel, but its own
       artist page draws this name at 34px - so the token's new value is
       within a pixel of what the design asks for here anyway. */
    font-size: var(--t-artist);
    font-weight: 700;
    color: var(--accent-artist);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .artisttab__tags {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 14px;
  }
  /* The design gives this panel's pills three accents in rotation rather
     than the one the library's artist page uses - a row of them is the only
     colour in the panel, and three reads as a set where one reads as a
     status. */
  .gtag {
    font-size: var(--t-label);
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: 6px 13px;
    border-radius: var(--r-pill);
    white-space: nowrap;
  }
  .gtag--0 {
    background: var(--c-lms-14);
    border: 1px solid var(--c-lms-30);
    color: var(--accent-lms);
  }
  .gtag--1 {
    background: var(--c-artist-14);
    border: 1px solid var(--c-artist-30);
    color: var(--accent-artist);
  }
  .gtag--2 {
    background: var(--c-bluetooth-14);
    border: 1px solid var(--c-bluetooth-30);
    color: var(--accent-bluetooth);
  }

  .reltab__art {
    width: 64px;
    height: 64px;
    border-radius: var(--r-10);
    overflow: hidden;
    position: relative;
    flex-shrink: 0;
    background: var(--bg-well);
    box-shadow: inset 0 0 0 1px var(--ink-line);
  }
  .reltab__art img {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .reltab__titles {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .reltab__name {
    /* Rides `--t-lead`, 22 -> 25 - see `.artisttab__name`. */
    font-size: var(--t-lead);
    font-weight: 700;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .reltab__by {
    font-size: var(--t-body-sm);
    color: var(--ink-quiet);
  }
  .reltab__chips {
    display: flex;
    gap: 7px;
    margin-top: 3px;
  }
  .reltab__chip {
    display: inline-flex;
    align-items: center;
    height: 26px;
    padding: 0 10px;
    border-radius: var(--r-sm);
    background: var(--c-bluetooth-14);
    border: 1px solid var(--c-bluetooth-30);
    font-family: var(--font-mono);
    font-size: var(--t-micro);
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--accent-bluetooth);
  }

  /* The design's compact Track panel fills the panel rather than sitting in
     a box of its own: the title block keeps its height, the rule follows,
     and the words take everything left over. Given a fixed height instead,
     the five lines are squeezed into the gap (George, 2026-09-18). */
  .artist--link {
    font: inherit;
    color: inherit;
    border: none;
    background: none;
    padding: 9px 0;
    margin: -9px 0;
    text-align: left;
    max-width: 100%;
  }
  .artist--link:active:not(:disabled) { color: var(--c-artist-hi); }

  .lyrics--fill {
    position: absolute;
    inset: 0;
  }

  .looking {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 16px;
    padding-right: 40px;
  }
  .looking__bar {
    height: 19px;
    border-radius: var(--r-6);
    background: var(--c-ink-09);
    animation: npSkel 1800ms ease-in-out infinite;
    width: 78%;
  }
  .looking__bar:nth-child(2) {
    width: 62%;
    background: var(--ink-fill);
    animation-delay: 220ms;
  }
  .looking__bar:nth-child(3) {
    width: 70%;
    background: var(--c-ink-05);
    animation-delay: 440ms;
  }
  .looking__label {
    font-family: var(--font-mono);
    font-size: var(--t-label-sm);
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--ink-quiet);
    margin-top: 8px;
  }

  .lyrics {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    text-wrap: pretty;
  }
  /* The scrolled full-song view: a fixed window with the list translated
     inside it, so the tab itself does not scroll and the current line stays
     put. `.lyrics--synced` alone (the Track tab) still centres its lines. */
  /* Specificity on purpose: `.lyrics--synced` centres its three lines and is
     written after this rule, so at equal weight it would win here too - and
     a list taller than its box, centred *and* translated, leaves the sung
     line off the top of the screen. That is what made the Lyrics tab look
     empty (George, on the panel, 2026-09-20). */
  .lyrics--synced.lyrics--scroll {
    flex: 1;
    min-height: 0;
    overflow: hidden;
    justify-content: flex-start;
    /* The sung line is held at the centre of the box, so it is never the
       one being faded. */
    /* Only the edges fade here (George, 2026-10-07: "only 3 rows are shown
       at a time for synced lyrics. Should be 5"): the 30%/70% ramp left the
       middle 40% clear, three lines of 70px. */
    -webkit-mask-image: linear-gradient(180deg, transparent 0, #000 7%, #000 93%, transparent 100%);
    mask-image: linear-gradient(180deg, transparent 0, #000 7%, #000 93%, transparent 100%);
  }
  .lyrics--scroll .lyrics__line {
    color: var(--ink-lyric-off);
  }
  .lyrics__scroller {
    display: flex;
    flex-direction: column;
    align-items: center;
    width: 100%;
    transition: transform 320ms ease;
    will-change: transform;
  }
  .lyrics--synced {
    align-items: center;
    justify-content: center;
    /* No gap: the per-line boxes above carry the spacing, and a gap on top
       of them would stack with it. */
    gap: 0;
    text-align: center;
  }
  /* Plain lyrics are the whole song in one block; the tab scrolls them. */
  .lyrics--plain {
    gap: 6px;
    flex: 0 0 auto;
  }

  .lyrics__line {
    font-size: 21px;
    line-height: 1.35;
    font-weight: 500;
    color: var(--ink-strong);
    transition: color 320ms ease, opacity 320ms ease;
  }
  /* In the Lyrics tab each line gets a fixed 70px box and is centred in it
     rather than being sized by its own text, so the window does not jitter
     as lines of different length scroll through it (`minHeight: LINE`). The
     Track tab's strip overrides this below. */
  .lyrics--synced .lyrics__line {
    font-size: 31px;
    font-weight: 500;
    min-height: 70px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  /* Inside the Track tab it is three lines at 32px, spaced by a gap rather
     than by a line box: the strip is centred in what the header leaves and
     each line is its own height (design, 2026-09-22). */
  .lyrics--fill {
    gap: 16px;
    overflow: hidden;
  }
  .lyrics--fill .lyrics__line {
    font-size: 32px;
    line-height: 1.3;
    min-height: 0;
    flex-shrink: 0;
    display: block;
    text-wrap: pretty;
  }
  /* Out of the strip, still measured at its width: it comes back as soon as
     there is room. */
  .lyrics--fill .lyrics__line.is-dropped {
    position: absolute;
    left: 0;
    right: 0;
    visibility: hidden;
  }
  .lyrics--synced .lyrics__line[data-distance='1'] { opacity: 0.42; }
  .lyrics__line.is-now {
    font-weight: 700;
    color: var(--accent-artist);
  }
  .lyrics__none {
    font-size: var(--t-body-sm);
    color: var(--ink-quiet);
  }

  .specs {
    display: flex;
    gap: 26px;
    flex-wrap: wrap;
  }
  .spec__k {
    font-family: var(--font-mono);
    font-size: var(--t-micro);
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  .spec__v {
    font-size: var(--t-body-sm);
    font-weight: 600;
    color: var(--ink);
    margin-top: 3px;
  }

  .sect {
    display: flex;
    align-items: baseline;
    gap: 12px;
    flex-shrink: 0;
  }
  .sect__label {
    font-family: var(--font-mono);
    font-size: var(--t-label-sm);
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  .sect__rule {
    flex: 1;
    height: 1px;
    background: var(--ink-line);
  }
  .sect__note {
    font-family: var(--font-mono);
    font-size: var(--t-micro);
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--ink-quiet);
    flex-shrink: 0;
  }
  .sect__empty {
    font-size: var(--t-body-sm);
    color: var(--ink-quiet);
  }

  .skel {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .skel span {
    display: block;
    height: 13px;
    border-radius: var(--r-4);
    background: var(--c-ink-09);
    animation: npSkel 1500ms ease-in-out infinite;
  }
  .skel span:nth-child(1) { width: 100%; }
  .skel span:nth-child(2) { width: 96%; animation-delay: 90ms; }
  .skel span:nth-child(3) { width: 58%; animation-delay: 180ms; }
  @keyframes npSkel {
    0%, 100% { opacity: 0.55; }
    50% { opacity: 1; }
  }

  .bio {
    font-size: 17px;
    line-height: 1.5;
    color: var(--ink-body);
    text-wrap: pretty;
  }
  /* A height with a fade, not a scroller and not `-webkit-line-clamp` -
     which needs `display: -webkit-box` and then shows one paragraph of
     several. The mask says there is more without pretending to count
     lines; the artist page's biography does the same. */
  .bio.is-clamped {
    overflow: hidden;
    -webkit-mask-image: linear-gradient(180deg, #000 58%, transparent 100%);
    mask-image: linear-gradient(180deg, #000 58%, transparent 100%);
  }
  .bio__para {
    margin: 0 0 10px;
  }
  .bio__para:last-child {
    margin-bottom: 0;
  }

  .credit {
    display: flex;
    align-items: center;
    gap: 14px;
    font-family: var(--font-mono);
    font-size: var(--t-micro);
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  /* Only drawn when the text is actually cut. The design's own toggle is
     this size and this colour. */

  .offline {
    display: flex;
    align-items: center;
    gap: 14px;
    height: 52px;
    border-radius: var(--r-14);
    background: var(--c-ink-05);
    border: 1px solid var(--c-ink-12);
    padding: 0 18px;
  }
  .offline span {
    flex: 1;
    min-width: 0;
    font-size: 16px;
    color: var(--ink-muted);
  }
  .offline__retry {
    display: inline-flex;
    align-items: center;
    height: 36px;
    padding: 0 15px;
    border-radius: var(--r-9);
    background: var(--c-bluetooth-16);
    border: 1px solid var(--c-bluetooth-35);
    font-family: var(--font-mono);
    font-size: var(--t-label-sm);
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--accent-bluetooth);
    flex-shrink: 0;
  }
  .offline__retry:active { background: var(--c-bluetooth-30); }

  .similar {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .similar__chip {
    display: inline-flex;
    align-items: center;
    height: 30px;
    padding: 0 12px;
    border-radius: var(--r-9);
    background: var(--c-bluetooth-14);
    border: 1px solid var(--c-bluetooth-30);
    font-size: 15px;
    color: var(--accent-bluetooth);
    white-space: nowrap;
  }

  .title {
    font-size: var(--t-title);
    line-height: 1.06;
    font-weight: 700;
    letter-spacing: var(--track-tight);
    text-wrap: pretty;
    margin: 0;
    /* No reserved two-line box: the block is pinned to the top of the
       panel and followed by a rule only when there are lyrics, so there is
       nothing below it to hold still. Clamped to two lines at 54px
       (design, 2026-09-22 - it was 38). */
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    flex-shrink: 0;
  }
  /* Artist, album and year on one baseline row. Replaces .artistline and
     .albumline, which stacked them. */
  .metaline {
    display: flex;
    align-items: baseline;
    gap: 12px;
    margin-top: 12px;
    min-width: 0;
    flex-shrink: 0;
  }
  /* A flex item on .metaline now, not an inline-block on its own line. The
     padding/negative-margin pair keeps the 44px touch target without adding
     height to the row (design/README.md's "Canvas" note). */
  .artist {
    font-size: var(--t-artist);
    font-weight: 600;
    color: var(--accent-artist);
    padding: 9px 0;
    margin: -9px 0;
    flex-shrink: 0;
    max-width: 60%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .album {
    font-size: var(--t-h2);
    line-height: 1.35;
    color: var(--ink-quiet);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* The release year, mono so it reads as a number rather than a word. */
  .year {
    font-family: var(--font-mono);
    font-size: var(--t-lead);
    color: var(--ink-quiet);
    white-space: nowrap;
    flex-shrink: 0;
  }

  .is-empty { visibility: hidden; }

  /* ADR-0180 (7b): the title stops short of the heart beside it. */
  .title--radio {
    padding-right: 84px;
  }
  .fav {
    position: absolute;
    right: 0;
    top: 6px;
    width: 68px;
    height: 68px;
    border-radius: var(--r-circle);
    background: var(--ink-fill);
    border: 0;
    padding: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .fav:active {
    transform: scale(0.95);
  }
  .quality {
    margin-top: 12px;
    font-family: var(--font-mono);
    font-size: 20px;
    letter-spacing: 0.04em;
    color: var(--ink-quiet);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    flex-shrink: 0;
  }
  .status {
    margin-top: 40px;
    display: flex;
    align-items: center;
    gap: 16px;
    color: var(--accent-warn);
    flex-shrink: 0;
  }
  .status--stack {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  .status__head {
    display: flex;
    align-items: center;
    gap: 14px;
    font-size: 30px;
    font-weight: 700;
  }
  .status__try {
    font-family: var(--font-mono);
    font-size: 20px;
    color: var(--ink-muted);
  }
  .status__note {
    font-size: 20px;
    color: var(--ink-muted);
  }
  .status__spin,
  .i-spin :global(svg) {
    animation: np-spin 1s linear infinite;
  }
  .status__spin {
    display: flex;
  }
  @keyframes np-spin {
    to { transform: rotate(360deg); }
  }

  .spacer { min-height: 0; }
  .footer { flex-shrink: 0; position: relative; }
  /* ADR-0166 (3a): centred on the transport (the footer's middle, where the
     transport's column is), its centre on the line `placeMark` measured;
     up to 680 wide, the names ellipsised past it. */
  .group-mark {
    position: absolute;
    left: 50%;
    z-index: 1;
    width: 680px;
    max-width: 100%;
    transform: translate(-50%, -50%);
    display: flex;
    justify-content: center;
    pointer-events: none;
  }
  .group-mark > :global(*) { pointer-events: auto; }

  .progress__rail {
    position: relative;
    height: 12px;
  }
  /* The touch area: taller than the line (ADR-0200). */
  .progress__rail--seek { cursor: pointer; touch-action: none; }
  .progress__rail--seek::before {
    content: '';
    position: absolute;
    inset: -18px 0;
  }
  .progress__track {
    position: absolute;
    inset: 0;
    border-radius: var(--r-pill);
    background: var(--c-ink-13);
    overflow: hidden;
  }
  /* **Translated, not resized** ([Finding 057](../../../docs/findings/057-the-progress-bar-is-what-keeps-the-panel-awake.md)).
     `width` cannot animate without layout, and the playhead ticks every
     500 ms against a 400 ms transition - so the old rule ran layout 80% of
     the time, on every screen that carries this strip. A still artist grid
     asked for 75 frames a run because of it, and 5 without.

     A full-width fill shifted left costs the compositor alone. **Not
     `scaleX`**, which George would have accepted: that squashes the pill's
     rounded caps, and the track already clips to its own radius, so there
     is nothing to give up. */
  .progress__fill {
    position: absolute;
    inset: 0 0 0 0;
    border-radius: var(--r-pill);
    background: var(--src-accent);
    transform: translateX(calc(var(--pos, 0%) - 100%));
    transition: transform 400ms linear;
    will-change: transform;
  }
  .progress__fill.is-held { transition: none; }
  .progress__times {
    display: flex;
    justify-content: space-between;
    margin-top: 13px;
    font-family: var(--font-mono);
    font-size: 16px;
    letter-spacing: 0.04em;
    color: var(--c-ink-62);
  }

  /* No position (Bluetooth): a separator faded at both ends, times hidden,
     so it never reads as a bar stuck at zero. */
  .screen[data-position='none'] .progress__fill { display: none; }
  .screen[data-position='none'] .progress__track {
    background: linear-gradient(
      90deg,
      var(--c-ink-00),
      var(--c-ink-15) 16%,
      var(--c-ink-15) 84%,
      var(--c-ink-00)
    );
  }
  .screen[data-position='none'] .progress__times { visibility: hidden; }

  .bar {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    margin-top: 26px;
  }
  .bar__left { justify-self: start; display: flex; align-items: center; gap: 14px; }
  .bar__mid { justify-self: center; display: flex; align-items: center; gap: 22px; }
  .bar__right { justify-self: end; display: flex; align-items: center; gap: 14px; }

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
  /* Pressed by shrinking, like play and the transport buttons (George,
     2026-09-16/17: the design's grey press fill reads as a flash). */
  .btn:not(:disabled):active,
  .btn.is-pressed:not(:disabled) {
    transform: scale(0.95);
  }
  /* Cannot work right now (ADR-0037 §3): dimmed, as the design dims an
     unavailable tab. */
  .btn:disabled {
    opacity: 0.4;
  }
  /* The one small control the design draws larger: 64px where the rest are
     60 (`onBrowse`, in both drops). Ours took `--ctl` with its neighbours
     and was 4px short - found re-reading the drawing on 2026-09-22. */
  .btn--home {
    width: 64px;
    height: 64px;
  }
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
  /* The design presses play by shrinking it, not by the other buttons' grey
     fill - which on this one read as a flash (George, 2026-09-16). */
  .btn--play:not(:disabled):active {
    background: var(--play-fill);
    transform: scale(0.95);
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

  /* ADR-0079's Settings button, in the Home button's place and at its size:
     two slider tracks with their handles at different positions, which is the
     library tile's own `glyph--sliders`. */
  .i-sliders {
    position: relative;
    width: 22px;
    height: 16px;
    display: block;
  }
  .i-sliders i,
  .i-sliders b {
    position: absolute;
    display: block;
    background: var(--ink-strong);
  }
  .i-sliders i {
    left: 0;
    width: 22px;
    height: 2px;
    border-radius: 1px;
    opacity: 0.6;
  }
  .i-sliders i:first-child { top: 3px; }
  .i-sliders i:nth-child(3) { top: 11px; }
  .i-sliders b { width: 6px; height: 6px; border-radius: 50%; }
  .i-sliders b:nth-child(2) { top: 1px; left: 5px; }
  .i-sliders b:nth-child(4) { top: 9px; left: 13px; }
  .i-meter { display: flex; align-items: flex-end; gap: 4px; height: 22px; }
  .i-meter i { width: 4px; border-radius: 2px; background: var(--ink-body); }

  /* Shuffle and repeat, off and on - the design's values. */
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
  /* Pressed by shrinking, like play (George, 2026-09-17: the design's grey
     press fill read as a flash here too). The fill stays what the state is. */
  .btn--toggle:not(:disabled):active,
  .btn--lg:not(:disabled):active {
    transform: scale(0.95);
  }
  .btn--toggle:not(:disabled):active { background: var(--ink-fill); }
  .btn--toggle.is-on:not(:disabled):active { background: var(--c-lms-16); }
  .btn--lg:not(:disabled):active { background: var(--c-ink-09); }
  .btn--toggle .i-shuffle i,
  .btn--toggle .i-repeat i { background: var(--toggle-ink); }
  .btn--toggle .i-shuffle b { border-left-color: var(--toggle-ink); }
  .btn--toggle .i-repeat b:nth-child(5) { border-top-color: var(--toggle-ink); }
  .btn--toggle .i-repeat b:nth-child(6) { border-bottom-color: var(--toggle-ink); }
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

  .i-shuffle { position: relative; width: 32px; height: 28px; display: block; }
  .i-shuffle i,
  .i-shuffle b { position: absolute; display: block; background: var(--ink-body); }
  .i-shuffle i:nth-child(1) { left: 0.5px; top: 13.5px; width: 17px; height: 3px; border-radius: 2px; transform: rotate(-54.5deg); }
  .i-shuffle i:nth-child(2) { left: 0.5px; top: 13.5px; width: 17px; height: 3px; border-radius: 2px; transform: rotate(54.5deg); }
  .i-shuffle i:nth-child(3) { left: 13px; top: 6.5px; width: 11px; height: 3px; }
  .i-shuffle i:nth-child(4) { left: 13px; top: 20.5px; width: 11px; height: 3px; }
  .i-shuffle b {
    background: none;
    width: 0;
    height: 0;
    border-left: 8px solid var(--ink-body);
    border-top: 5px solid transparent;
    border-bottom: 5px solid transparent;
  }
  .i-shuffle b:nth-child(5) { left: 24px; top: 3px; }
  .i-shuffle b:nth-child(6) { left: 24px; top: 17px; }

  .i-repeat { position: relative; width: 26px; height: 26px; display: block; }
  .i-repeat i,
  .i-repeat b { position: absolute; display: block; }
  .i-repeat i { background: var(--ink-body); border-radius: 1px; }
  .i-repeat i:nth-child(1) { left: 3px; top: 3px; width: 15px; height: 3px; }
  .i-repeat i:nth-child(2) { left: 3px; top: 3px; width: 3px; height: 14px; }
  .i-repeat i:nth-child(3) { left: 20px; top: 9px; width: 3px; height: 14px; }
  .i-repeat i:nth-child(4) { left: 8px; top: 20px; width: 15px; height: 3px; }
  .i-repeat b { width: 0; height: 0; border-left: 4px solid transparent; border-right: 4px solid transparent; }
  .i-repeat b:nth-child(5) { left: 17.5px; top: 2px; border-top: 7px solid var(--ink-body); }
  .i-repeat b:nth-child(6) { left: 0.5px; top: 17px; border-bottom: 7px solid var(--ink-body); }

  .btn--queue {
    background: var(--c-bluetooth-12);
    border: 1px solid var(--c-bluetooth-30);
    flex-direction: column;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    position: relative;
  }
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
    box-sizing: border-box;
  }
  .btn--queue i { width: 26px; height: 3px; border-radius: 2px; background: var(--accent-bluetooth); }
  .btn--queue i:last-of-type { width: 15px; }
  /* ADR-0122: Minimise, over the art's top-left corner. */
  .minimise {
    position: absolute;
    top: 14px;
    left: 14px;
    z-index: 2;
    width: 52px;
    height: 52px;
    border-radius: 50%;
    border: 1px solid var(--c-ink-24);
    background: var(--c-dark-0c1014-50);
    display: grid;
    place-items: center;
    padding: 0;
    cursor: pointer;
  }
  .minimise:active { transform: scale(0.94); }
  .minimise__chev {
    width: 14px;
    height: 14px;
    border-right: 3px solid var(--ink);
    border-bottom: 3px solid var(--ink);
    transform: translateY(-4px) rotate(45deg);
  }
  /* George, 2026-10-14: names and titles that open their page. They read
     as the words they were, with a press. */
  .album--link,
  .reltab__name--link,
  .artisttab__name--link {
    /* Their own size and colour stay (.album, .reltab__name,
       .artisttab__name); only a button's own look goes. */
    font-family: inherit;
    background: none;
    border: none;
    padding: 0;
    margin: 0;
    text-align: left;
    cursor: pointer;
  }
  /* A chip keeps its own look (.similar__chip); only what a button lacks. */
  .similar__chip--link {
    font-family: inherit;
    cursor: pointer;
  }
  .album--link:active,
  .reltab__name--link:active,
  .artisttab__name--link:active,
  .similar__chip--link:active {
    opacity: 0.7;
  }
</style>
