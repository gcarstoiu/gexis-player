<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  ADR-0118, Phase 13f: one level of Lyrion's own menus, as Claude Design drew
  it (design/source/13f/, "Lyrion Standard"). One rule carries every level -
  **what an entry opens decides its shape**: branches are a glyph in a
  tinted disc (Radio's, design/screens.md §8) and navigate; albums and
  playlists with covers are a cover grid; tracks and stations are leaf rows
  that reveal Play · Play next · Add on the first tap and play on the second
  (screens.md, *Row actions*); a search entry is a field the phone types
  into (ADR-0121).

  Library.svelte holds the path, the header and the mini strip; this draws
  the region between them, and the region alone blanks for a state.
-->
<script>
  import { tick } from 'svelte';
  import Disc from '../lib/Disc.svelte';
  import Glyph from '../lib/Glyph.svelte';
  import JumpStrip from './bar/JumpStrip.svelte';
  import { dragScroll, fadeEdges } from './bar/sideways.svelte.js';
  import { rgba } from '../lib/glyphs.js';
  import { theme } from '../lib/theme.js';
  import { tone } from '../lib/themeRule.js';
  import { T, MY_MUSIC, MY_MUSIC_GROUPS, shapeFor, initials, railLetter, playCount, fact, levelLayout, hasCover, mmss, kickerOf } from '../lib/lyrionLooks.js';
  import RowActs from '../lib/RowActs.svelte';
  import StationRow from './radio/StationRow.svelte';
  import ListEnd from './radio/ListEnd.svelte';
  import { hearts } from '../lib/hearts.svelte.js';
  import { artistPhotos } from '../lib/library.js';
  import { portrait } from '../lib/portraits.js';
  import { onDestroy } from 'svelte';

  let {
    page = null,
    //: What led here: `opens` (My Music's word for its entry), `from` (the
    //: row that opened this level), `appTop` (an app's first level), `apps`,
    //: `favourites`, `app` (the app's name, for the states).
    ctx = {},
    letters = {},
    busy = null,
    loading = false,
    failed = null,
    onopen,
    onact,
    onsearchentry,
    onjump,
    onmore,
    onearlier,
    onretry,
    //: A row's More (ADR-0118 O): the row, for its sheet.
    onsheet,
    //: The level's own name, as its header shows it.
    label = null,
    //: The Bar family (the handover's §Frame — Bar): lists run sideways
    //: where a 400 px screen has room for one row, the letter strip
    //: replaces the rail, and the bar's head column holds the title and
    //: Play all. `wide` is the 1850 layout.
    bar = false,
    wide = false,
  } = $props();
  const D = $derived(bar ? 42 : 46);
  //: **Radio's heart on Lyrion's stations** (ADR-0118 K).
  const heart = hearts();
  onDestroy(heart.stop);

  const items = $derived(page?.items ?? []);
  const nonText = $derived(items.filter((r) => r.kind !== 'text'));

  const layout = $derived(levelLayout(page, ctx, { loading, failed }));

  // ── Leaf rows: one selected at a time ─────────────────────────────────
  let selected = $state(null);
  $effect(() => {
    page;
    selected = null;
  });
  //: **Only Play plays** (George, 2026-10-16): a second tap on the selected
  //: row puts its actions away, as Browse's columns do; it used to play.
  function tapLeaf(row) {
    selected = selected === row.handle ? null : row.handle;
  }
  //: **A search opens on its field, the phone's keyboard up** (George,
  //: 2026-10-14: "when opening a search ... the cursor should be in the
  //: search field and the keyboard should be shown on the phone"). An
  //: app's "Search" folder drawn as a row opened the folder - "New search"
  //: and the searches kept - where its card went to the field; and only
  //: entries marked `data-text-entry` raise the phone's keyboard with the
  //: tap (ADR-0121 §4), which a row was not.
  function tap(row) {
    if (row.kind === 'play') tapLeaf(row);
    else if (searchy(row)) onsearchentry?.(row);
    else if (row.kind !== 'text') {
      selected = null;
      onopen?.(row);
    }
  }

  // ── Letters: headers in the list, and the rail ─────────────────────────
  //: `letters` is null while the index is on its way: the rail or strip is
  //: drawn already, its letters inert, so nothing moves when it lands.
  const alphabetical = $derived(letters === null || Object.keys(letters).length > 0);
  const known = $derived(letters ?? {});
  const RAIL = ['#', ...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'];
  const counts = $derived.by(() => {
    const at = Object.entries(known).sort((a, b) => a[1] - b[1]);
    const out = {};
    at.forEach(([letter, pos], i) => (out[letter] = (at[i + 1]?.[1] ?? page?.count ?? pos) - pos));
    return out;
  });
  //: Lyrion's own letter where it gives one (it sorts "Jon Lord" under L),
  //: the label's otherwise.
  const letterOf = (r) => r.letter ?? railLetter(r.label);
  //: The rail lights the letter whose header was last scrolled past.
  let seen = $state(null);
  const onLetter = $derived(seen ?? (items.length ? letterOf(items[0]) : null));
  let rowsBox = $state(null);
  let coversBox = $state(null);
  $effect(() => {
    page?.handle;
    seen = null;
  });
  /** A letter on the rail: that letter's rows, its header at the top. */
  async function jump(l) {
    await onjump?.(l, known[l]);
    await tick();
    const head = rowsBox?.querySelector(`[data-letter="${l}"]`);
    if (head) head.scrollIntoView({ block: 'start' });
    else if (coversBox) coversBox.scrollTop = coversBox.scrollLeft = 0;
    seen = l;
  }
  //: A mouse drags a bar's sideways lists (sideways.svelte.js); the
  //: Standard family's lists run down and are left alone.
  function across(node, on) {
    if (!on) return {};
    const drag = dragScroll(node);
    const fade = fadeEdges(node);
    return { destroy() { drag?.destroy?.(); fade.destroy(); } };
  }
  const STRIP_TINT = { genres: '242, 164, 143', artists: '159, 180, 232', covers: '126, 214, 188' };
  function scrollOf(node) {
    for (let n = node.parentElement; n; n = n.parentElement) {
      const st = getComputedStyle(n);
      if (/auto|scroll/.test(st.overflowY) || /auto|scroll/.test(st.overflowX)) return n;
    }
    return null;
  }
  function watchLetters(box) {
    const node = box;
    let queued = false;
    const look = () => {
      queued = false;
      const top = box.getBoundingClientRect().top + 8;
      let found = null;
      for (const h of node.querySelectorAll('[data-letter]')) {
        if (h.getBoundingClientRect().top > top) break;
        found = h.dataset.letter;
      }
      seen = found;
    };
    const onScroll = () => {
      if (!queued) (queued = true), requestAnimationFrame(look);
    };
    box.addEventListener('scroll', onScroll, { passive: true });
    return { destroy: () => box.removeEventListener('scroll', onScroll) };
  }

  /** Rows with a header where the letter changes - unnamed ones gathered
   *  last under their own (the handover's Genres). */
  function lettered(rows, tint) {
    if (!alphabetical) return rows.map((r) => ({ row: r }));
    const named = rows.filter((r) => r.label);
    const unnamed = rows.filter((r) => !r.label && r.kind !== 'text');
    const out = [];
    let last = null;
    for (const r of named) {
      const l = letterOf(r);
      if (l !== last) {
        out.push({ head: l, meta: counts[l] ?? '', tint, first: last === null });
        last = l;
      }
      out.push({ row: r });
    }
    if (unnamed.length) {
      out.push({ head: 'No name', meta: 'Lyrion gives these no label', tint: T.slate, first: !out.length });
      out.push({ row: { ...unnamed[0], _unnamed: unnamed.length } });
    }
    return out;
  }

  // ── Years by decade ───────────────────────────────────────────────────
  const decades = $derived.by(() => {
    const out = new Map();
    for (const r of nonText) {
      const y = Number(r.label);
      const key = Number.isFinite(y) && y > 0 ? `${Math.floor(y / 10) * 10}s` : 'Other';
      if (!out.has(key)) out.set(key, []);
      out.get(key).push(r);
    }
    return [...out.entries()];
  });

  // ── The app album page (the handover's §7) ─────────────────────────────
  const album = $derived.by(() => {
    if (layout !== 'album') return null;
    const isTrack = (r) => r.kind === 'play' || (r.unavailable && r.kind === 'folder' && !!r.subtitle);
    const tracks = items.filter(isTrack);
    // A library album's facts come from the core (its titles); an app's are
    // its own text lines.
    const facts = page.facts ?? items.filter((r) => r.kind === 'text').map((r) => fact(r.label)).filter(([k, v]) => k && v);
    const links = items.filter((r) => !isTrack(r) && (r.kind === 'folder' || r.kind === 'container')).map((r) => ({ row: r, kv: fact(r.label) }));
    const year = (facts.find(([k]) => /released|year/i.test(k))?.[1] ?? '').match(/\b(19|20)\d{2}\b/)?.[0] ?? '';
    const minutes = Math.round(tracks.reduce((n, r) => n + (r.duration ?? 0), 0) / 60);
    //: Nothing here plays: Qobuz streams none of it (not licensed here, or
    //: not yet released - its "* ").
    const none = !!ctx.from?.unavailable || (tracks.length > 0 && tracks.every((r) => r.unavailable && !r.can?.length));
    //: **A playlist's tracks name their artist** (George, 2026-10-14:
    //: "Playlists in general should contain artist name besides track
    //: name", Spotify's and Qobuz's too). An app's playlist opens as this
    //: page, which drew titles only - right for one artist's album. Shown
    //: whenever the tracks' artists differ; the artist is the second line's
    //: part before the album: Spotty's "Artist • Album", Qobuz's "Artist -
    //: Album" (both read 2026-10-14).
    const artistOf = (r) => {
      const line = String(r.subtitle ?? '');
      return (line.includes(' • ') ? line.split(' • ')[0] : line.split(' - ')[0]).trim();
    };
    const mixed = new Set(tracks.map(artistOf).filter(Boolean)).size > 1;
    //: **A playlist says so** (George, 2026-10-14: "Play album" on a
    //: playlist, "in general for other services when playlists are
    //: displayed"): the service's own marker (the core's `hint`), else the
    //: list it came from ("Playlists", "My Playlists"), else tracks by
    //: different artists on a page the service did not call an album.
    const playlist = ctx.from?.hint === 'playlist'
      || (ctx.from?.hint !== 'album' && (/playlist/i.test(ctx.under ?? '') || mixed));
    return { tracks, facts: facts.slice(0, 5), links, year, minutes, none, playlist,
             artistOf: mixed ? artistOf : () => '' };
  });

  //: **The album page's artist is a link** (13f): the page's own Artist
  //: link, where the service gives one.
  const artistLink = $derived(album?.links.find((l) => /artist/i.test(l.kv[0]) && l.kv[1]) ?? null);

  // ── Cards at an app's first level: the search as a field-button, and
  //    several searches as one field with a chip per kind ─────────────────
  //: An app's "Search" folder (Qobuz's, Spotty's: "New search" and the
  //: searches before it) is a search too: decision E keeps no history, so
  //: it opens straight to the field (George, 2026-10-06: one tap).
  const searchy = (r) => r.kind === 'search' || (!!ctx.appTop && r.kind === 'folder' && /^search$/i.test(r.label));
  const searches = $derived(nonText.filter(searchy));
  const others = $derived(nonText.filter((r) => !searchy(r)));
  let kind = $state(0);
  $effect(() => {
    page;
    kind = 0;
  });

  // ── Loading: after a second, say who is being waited for ───────────────
  let slow = $state(false);
  $effect(() => {
    if (!loading) {
      slow = false;
      return;
    }
    const t = setTimeout(() => (slow = true), 1000);
    return () => clearTimeout(t);
  });

  function nearEnd(node) {
    const io = new IntersectionObserver((e) => e.some((x) => x.isIntersecting) && onmore?.(), { root: scrollOf(node), rootMargin: '600px' });
    io.observe(node);
    return { destroy: () => io.disconnect() };
  }
  //: Rows arriving above keep what is on screen where it is (a letter
  //: jumped to stays at the top).
  function nearStart(node) {
    const box = scrollOf(node);
    const io = new IntersectionObserver(async (e) => {
      if (!e.some((x) => x.isIntersecting) || !box) return;
      // A bar's sideways list keeps its place along x.
      const across = box.scrollWidth > box.clientWidth;
      const after = across ? box.scrollWidth - box.scrollLeft : box.scrollHeight - box.scrollTop;
      await onearlier?.();
      await tick();
      if (across) box.scrollLeft = box.scrollWidth - after;
      else box.scrollTop = box.scrollHeight - after;
    }, { root: box, rootMargin: '200px' });
    io.observe(node);
    return { destroy: () => io.disconnect() };
  }
  const more = $derived(page && (page.start ?? 0) + items.length < page.count);
  const earlier = $derived(page && (page.start ?? 0) > 0);
  const fmt = (n) => Number(n).toLocaleString('en-GB');

  // ── Radio's list conventions (ADR-0118 L) ─────────────────────────────
  //: The count over the list, not in the crumb: *140 albums*.
  const kicker = $derived(!bar && ['rows', 'covers'].includes(shapeOf(layout)) ? kickerOf(page) : null);
  //: Play all carries the count itself, at the head of a list that plays whole.
  const hasPlayAll = $derived(!bar && !!ctx.from?.can?.includes('play') && (layout === 'tracks' || layout === 'folder'));
  //: Rows that open end in a chevron; rows that play are selected first.
  const opens = (r) => r.kind === 'folder' || r.kind === 'container' || r.kind === 'node';
  //: A whole folder in hand: its folders, then its files, each counted.
  const sections = $derived.by(() => {
    if (layout !== 'folder' || more || earlier) return null;
    const lists = nonText.filter((r) => r.kind !== 'play');
    const plays = nonText.filter((r) => r.kind === 'play');
    if (!lists.length || !plays.length) return null;
    const files = ctx.from?.hint === 'folder' || ctx.opens === 'folder';
    const word = (n, one, many) => `${fmt(n)} ${n === 1 ? one : many}`;
    return [
      { label: files ? word(lists.length, 'folder', 'folders') : word(lists.length, 'list', 'lists'), rows: lists },
      { label: files ? word(plays.length, 'file', 'files') : word(plays.length, 'track', 'tracks'), rows: plays, leaves: true },
    ];
  });
  //: Lists that play their rows say how (Radio's *Select one to play it*).
  const leafList = $derived(layout === 'tracks' || (layout === 'favourites' && nonText.every((r) => r.kind === 'play')));
  function shapeOf(l) {
    return l === 'covers' ? 'covers' : ['genres', 'artists', 'ranked', 'tracks', 'favourites', 'folder', 'rowsl'].includes(l) ? 'rows' : l;
  }
  //: The end of a list wholly read: *End of Albums · 140 albums*.
  const ended = $derived(!bar && !more && !earlier && kickerOf(page) && ['rows', 'covers'].includes(shapeOf(layout))
    ? `End of ${label ?? page?.title ?? 'the list'} · ${kickerOf(page)}` : null);
</script>

{#snippet actionsFor(row, look = 'words')}
  <!-- One set with the library's (ADR-0118 N): Play · Play next · Add · More. -->
  <RowActs {look} can={row.can ?? []} more={!!row.more}
    onplay={() => onact?.(row, 'play')} onnext={() => onact?.(row, 'next')} onadd={() => onact?.(row, 'add')}
    onmore={() => onsheet?.(row)} />
{/snippet}

{#snippet rowOf(r, lead, opts = {})}
  {@const isSel = r.kind === 'play' && selected === r.handle}
  {@const pc = opts.plays ? playCount(r.label) : { label: r.label, plays: null }}
  {@const pic = lead.init && r.library?.kind === 'artist' ? $artistPhotos[r.library.id] : null}
  {#if r.station && r.kind === 'play'}
    <!-- **A stream is a station** (ADR-0118 K): Radio's row, its heart. -->
    <StationRow station={r.station} meta={r.subtitle ?? ''} selected={isSel} favourite={heart.has(r.station)} heart={heart.on}
      onselect={() => tapLeaf(r)} onplay={() => onact?.(r, 'play')} onheart={() => heart.toggle(r.station)} />
  {:else}
  <button
    class="row"
    class:row--two={!!r.subtitle || opts.two}
    class:is-sel={isSel}
    class:is-busy={busy === r.handle}
    type="button"
    data-text-entry={searchy(r) ? '' : undefined}
    onclick={() => tap(r)}
  >
    {#if opts.num != null}<span class="num" class:num--top={opts.num <= 3 && opts.podium}>{opts.num}</span>{/if}
    {#if lead.disc}<Disc name={lead.disc} tint={lead.tint} size={D} />{:else if lead.thumb && !hasCover(r)}<Disc name={r.subtitle || r.library ? 'Note' : 'Rss'} tint={r.subtitle || r.library ? T.coral : T.amber} size={D} />{:else if lead.thumb}<span class="thumb"><img src={r.image} alt="" loading="lazy" /></span>{:else if lead.init}<span class="init" class:init--pic={!!pic} use:portrait={r.library?.kind === 'artist' ? r.library.id : null}>{#if pic}<img src={pic} alt="" loading="lazy" />{:else}{initials(pc.label)}{/if}</span>{/if}
    <span class="row__text">
      <span class="row__label" class:is-unnamed={!r.label}>{r._unnamed ? 'No name' : pc.label || 'No name'}</span>
      {#if r.subtitle}<span class="row__sub">{r.subtitle}</span>{/if}
    </span>
    {#if isSel}
      {@render actionsFor(pc.plays != null ? { ...r, label: pc.label } : r)}
    {:else if r._unnamed}
      <span class="row__meta">{r._unnamed}</span>
    {:else if pc.plays != null}
      <span class="row__meta">{pc.plays} plays</span>
    {:else if r.unavailable && !r.can?.length && r.kind !== 'folder'}
      <span class="row__meta">Not available</span>
    {:else if r.duration}
      <span class="row__meta">{mmss(r.duration)}</span>
    {:else if opts.meta}
      <span class="row__meta">{opts.meta}</span>
    {/if}
    {#if opens(r) && !searchy(r)}<span class="chev chev--row" aria-hidden="true"></span>{/if}
  </button>
  {/if}
{/snippet}

{#snippet plainRow(r)}
  {@const look = r.kind === 'play' ? ['Note', T.coral] : r.kind === 'search' ? ['Search', T.ink] : r.kind === 'folder' && !r.hint ? ['Folder', T.mint] : shapeFor(r.label, r.hint)}
  {#if hasCover(r) && r.kind !== 'folder'}{@render rowOf(r, { thumb: true })}{:else}{@render rowOf(r, { disc: look[0], tint: look[1] })}{/if}
{/snippet}

{#snippet heads(entry)}
  <div class="head" class:head--first={entry.first} data-letter={entry.head.length === 1 ? entry.head : null}>
    <span class="head__label" style:color={tone(entry.tint, $theme)}>{entry.head}</span>
    <span class="head__rule"></span>
    <span class="head__meta">{entry.meta}</span>
  </div>
{/snippet}

{#snippet rail()}
  {#if alphabetical && bar}
    <div class="strip"><JumpStrip have={(l) => l in known} on={onLetter} tint={STRIP_TINT[layout] ?? STRIP_TINT.artists} onpick={jump} /></div>
  {:else if alphabetical}
    <div class="rail">
      {#each RAIL as l (l)}
        {@const have = l in known}
        <button class="rail__l" class:is-on={l === onLetter} class:is-have={have} type="button" disabled={!have} onclick={() => jump(l)}>{l}</button>
      {/each}
    </div>
  {/if}
{/snippet}

{#snippet stateBlock(glyph, tint, title, body, retry)}
  <div class="state">
    <Disc name={glyph} {tint} size={bar ? 72 : 92} />
    <div class="state__text">
      <div class="state__title">{title}</div>
      <div class="state__body">{body}</div>
      {#if retry}<button class="retry" type="button" onclick={() => onretry?.()}>Retry</button>{/if}
    </div>
  </div>
{/snippet}

{#snippet albumFacts()}
  {#if album.facts.length}
    {#if !bar}<div class="sechead sechead--release"><span>Release</span><i></i></div>{/if}
    <div class="facts">
      {#each album.facts as [k, v] (k)}<div><div class="facts__k">{k}</div><div class="facts__v">{v}</div></div>{/each}
    </div>
  {/if}
  {#if album.links.length}
    <div class="links">
      {#each album.links as l (l.row.handle)}
        <button class="link" type="button" onclick={() => tap(l.row)}><span class="link__k">{l.kv[0]}</span>{#if l.kv[1]}<span class="link__v">{l.kv[1]}</span>{/if}<span class="chev"></span></button>
      {/each}
    </div>
  {/if}
{/snippet}

{#snippet playAll(label)}
  {#if !bar && ctx.from?.can?.includes('play')}
    <div class="playall">
      <button class="playall__go" type="button" onclick={() => onact?.(ctx.from, 'play')}><span class="tri tri--l"></span><span>{label}</span></button>
      <span class="playall__rule"></span>
      <span class="playall__meta">{fmt(page.count)} {page.count === 1 ? 'track' : 'tracks'}</span>
    </div>
  {/if}
{/snippet}

<div class="level" class:level--bar={bar} class:level--wide={wide}>
  {#if layout === 'loading'}
    <div class="pad loading">
      {#if ctx.opens === 'covers'}
        <div class="covers">
          {#each [1, 0.85, 0.7, 0.55, 0.4, 0.3, 0.6, 0.5, 0.4, 0.3, 0.22, 0.16] as o, i (i)}
            <div class="skel" style:opacity={o}><div class="skel__art"></div><div class="skel__l"></div><div class="skel__s"></div></div>
          {/each}
        </div>
      {:else}
        <div class="skelrows">
          {#each [1, 0.85, 0.7, 0.55, 0.4, 0.3, 0.22] as o, i (i)}<div class="skelrow" style:opacity={o}></div>{/each}
        </div>
      {/if}
      {#if slow}<div class="waiting"><span class="dot"></span>Waiting for {ctx.app ?? 'Lyrion'}</div>{/if}
    </div>
  {:else if layout === 'unreachable'}
    {@render stateBlock('Cloud', T.coral, `${ctx.app ?? 'Lyrion'} isn’t answering`, 'Lyrion could not reach the service. Your library and the other apps are unaffected.', true)}
  {:else if layout === 'nothing'}
    {@render stateBlock('Folder', T.slate, 'Nothing here', items[0]?.kind === 'text' && items[0].label && items.length === 1 ? items[0].label : `Lyrion has no entries under ${ctx.from?.label ?? page.title ?? 'this'}.`, false)}
  {:else if layout === 'favEmpty'}
    {@render stateBlock('Heart', T.pink, 'No favourites yet', 'Favourites you add in Lyrion, from any app or the library, appear here.', false)}
  {:else if layout === 'notSignedIn'}
    {@render stateBlock('Person', T.slate, `${ctx.app ?? 'This app'} isn’t signed in`, `Sign in to ${ctx.app ?? 'it'} in Lyrion’s own settings. Its menus appear here once it is.`, false)}
  {:else if layout === 'groups' && bar}
    <!-- My Music on a bar: the groups run sideways, five rows each. -->
    <div class="bgroups" use:across={bar}>
      {#each MY_MUSIC_GROUPS as g (g.key)}
        {@const entries = items.filter((r) => (MY_MUSIC[r.id]?.[0] ?? 'more') === g.key)}
        {#if entries.length}
          <div class="bgroup">
            <div class="group__head"><span style:color={tone(g.ink, $theme)}>{g.name}</span><i></i></div>
            <div class="bgroup__grid">
              {#each entries as r (r.handle)}
                {@const look = MY_MUSIC[r.id] ?? ['more', ...shapeFor(r.label, r.hint)]}
                <button class="entry" class:is-busy={busy === r.handle} type="button" data-text-entry={r.id === 'myMusicSearch' || searchy(r) ? '' : undefined} onclick={() => tap(r)}>
                  <Disc name={look[1]} tint={look[2]} size={D} />
                  <span class="entry__label">{r.label}</span>
                </button>
              {/each}
            </div>
          </div>
        {/if}
      {/each}
    </div>
  {:else if layout === 'groups'}
    <!-- My Music: four columns, every entry visible from 711 to 853 tall. -->
    <div class="groups">
      {#each [0, 1, 2, 3] as column (column)}
        <div class="groups__col">
          {#each MY_MUSIC_GROUPS.filter((g) => g.column === column) as g (g.key)}
            {@const entries = items.filter((r) => (MY_MUSIC[r.id]?.[0] ?? 'more') === g.key)}
            {#if entries.length}
              <div class="group" style:flex={entries.length}>
                <div class="group__head"><span style:color={tone(g.ink, $theme)}>{g.name}</span><i></i></div>
                {#each entries as r (r.handle)}
                  {@const look = MY_MUSIC[r.id] ?? ['more', ...shapeFor(r.label, r.hint)]}
                  <button class="entry" class:is-busy={busy === r.handle} type="button" data-text-entry={r.id === 'myMusicSearch' || searchy(r) ? '' : undefined} onclick={() => tap(r)}>
                    <Disc name={look[1]} tint={look[2]} size={46} />
                    <span class="entry__label">{r.label}</span>
                  </button>
                {/each}
              </div>
            {/if}
          {/each}
        </div>
      {/each}
    </div>
  {:else if layout === 'apps'}
    <div class="pad scroll">
      <div class="cards" style:--rows={2} style:--cols={Math.ceil(nonText.length / 2)} use:across={bar}>
        {#each nonText as r (r.handle)}
          <button class="card" type="button" class:is-busy={busy === r.handle} data-text-entry={searchy(r) ? '' : undefined} onclick={() => tap(r)}>
            <span class="logo">{#if r.image}<img src={r.image} alt="" />{:else}{initials(r.label)}{/if}</span>
            <span class="card__text"><span class="card__label">{r.label}</span></span>
          </button>
        {/each}
      </div>
    </div>
  {:else if layout === 'cards'}
    <div class="pad scroll cardlevel">
      {#if searches.length}
        <!-- A search is a field-button; several are one field and a chip each. -->
        <button class="fieldbtn" type="button" data-text-entry onclick={() => onsearchentry?.(searches[kind] ?? searches[0])}>
          <Glyph name="Search" ink={T.ink} />
          <span class="fieldbtn__label">{searches.length >= 3 ? `Search ${ctx.app ?? ''} · ${searches[kind]?.label ?? ''}` : searches[0].label === 'Search' || /^search$/i.test(searches[0].label) ? `Search ${ctx.app ?? ''}` : searches[0].label}</span>
          <span class="fieldbtn__phone"><Glyph name="Phone" ink="var(--c-ink-62)" /><span>Type on your phone</span></span>
        </button>
        {#if searches.length >= 3}
          <div class="chips" use:across={bar}>
            {#each searches as s, i (s.handle)}
              <button class="chip" class:is-on={i === kind} type="button" onclick={() => (kind = i)}>{s.label}</button>
            {/each}
          </div>
        {/if}
      {/if}
      {#if others.length}
        {@const sections = searches.length >= 3 ? [['Lists', others]] : others.some((r) => r.kind === 'play') && others.some((r) => r.kind !== 'play') ? [['Mixes', others.filter((r) => r.kind !== 'play')], ['Streams', others.filter((r) => r.kind === 'play')]] : [[null, others]]}
        {#each sections as [headLabel, cards] (headLabel ?? 'all')}
          {#if headLabel}<div class="sechead"><span>{headLabel}</span><i></i></div>{/if}
          {@const rows = searches.length >= 3 || sections.length > 1 ? 1 : 2}
          <div class="cards" style:--rows={rows} style:--cols={Math.ceil(cards.length / rows)} use:across={bar}>
            {#each cards as r, i (r.handle)}
              {@const look = r.kind === 'play' ? ['Rss', [T.amber, T.pink, T.sky, T.green][i % 4]] : headLabel === 'Mixes' ? ['Arcs', [T.mint, T.sky, T.coral, T.blue, T.lilac, T.green][i % 6]] : shapeFor(r.label, r.hint)}
              {@const isSel = r.kind === 'play' && selected === r.handle}
              <button class="card" class:is-sel={isSel} class:is-busy={busy === r.handle} type="button" onclick={() => tap(r)}>
                <Disc name={look[0]} tint={look[1]} size={bar ? 42 : 54} />
                <span class="card__text">
                  <span class="card__label">{r.label || 'No name'}</span>
                  {#if r.subtitle}<span class="card__sub">{r.subtitle}</span>{/if}
                </span>
                {#if isSel}
                  <span class="card__play" role="presentation" onclick={(e) => { e.stopPropagation(); onact?.(r, 'play'); }}><span class="tri"></span>Play</span>
                {/if}
              </button>
            {/each}
          </div>
        {/each}
      {/if}
      {#if more}<div class="more" use:nearEnd></div>{/if}
    </div>
  {:else if layout === 'covers'}
    <div class="withrail">
      <div class="pad scroll coversl" bind:this={coversBox} use:across={bar}>
        {#if kicker}<div class="kick"><span>{kicker}</span></div>{/if}
        {#if earlier}<div class="more" use:nearStart></div>{/if}
        <div class="covers">
          {#each items as r, i (r.handle ?? `t${i}`)}
            {#if r.kind !== 'text'}
              <button class="cover" class:is-busy={busy === r.handle} class:is-off={r.unavailable} type="button" onclick={() => tap(r)}>
                <span class="cover__art">{#if hasCover(r)}<img src={r.image} alt="" loading="lazy" />{:else}{@const look = shapeFor(r.label, r.hint)}<Disc name={look[0]} tint={look[1]} size={bar ? 72 : 92} />{/if}</span>
                <span class="cover__t" class:is-unnamed={!r.label}>{r.label || 'No name'}</span>
                <span class="cover__s">{r.unavailable ? `Not available${r.subtitle ? ` · ${r.subtitle}` : ''}` : (r.subtitle ?? '')}</span>
              </button>
            {/if}
          {/each}
        </div>
        {#if more}<div class="more" use:nearEnd></div>{/if}
        {#if ended}<ListEnd text={ended} />{/if}
      </div>
      {@render rail()}
    </div>
  {:else if layout === 'years'}
    <div class="pad scroll years" use:across={bar}>
      {#each decades as [name, ys] (name)}
        <div class="decade">
          <div class="decade__label"><Disc name="Calendar" tint={T.amber} size={D} /><span>{name}</span></div>
          <div class="decade__years">
            {#each ys as r (r.handle)}
              <button class="year" type="button" class:is-busy={busy === r.handle} onclick={() => tap(r)}>{r.label}</button>
            {/each}
          </div>
        </div>
      {/each}
      {#if more}<div class="more" use:nearEnd></div>{/if}
    </div>
  {:else if layout === 'album' && album}
    <div class="albumpage">
      <div class="albumpage__side">
        <span class="albumpage__cover">{#if ctx.from?.image}<img src={ctx.from.image} alt="" />{/if}</span>
        {#if !bar}
          <div class="albumpage__title">{ctx.from?.label ?? page.title}</div>
          <div class="albumpage__by">
            {#if ctx.from?.subtitle && artistLink}<button class="albumpage__artist albumpage__artist--link" type="button" onclick={() => tap(artistLink.row)}>{ctx.from.subtitle}</button>{:else if ctx.from?.subtitle}<span class="albumpage__artist">{ctx.from.subtitle}</span>{/if}
            {#if album.year}<span class="albumpage__year">· {album.year}</span>{/if}
          </div>
        {/if}
        <div class="albumpage__acts">
          {#if album.none}<div class="albumpage__none">{ctx.app ?? 'The service'} can’t stream this album</div>{/if}
          {#if ctx.from?.can?.includes('play')}<button class="big big--play" type="button" onclick={() => onact?.(ctx.from, 'play')}><span class="tri tri--l"></span>{album.playlist ? 'Play playlist' : 'Play album'}</button>{/if}
          <!-- More beside Add to queue, a square of its own (ADR-0118 O): the
               cover keeps the height it has, as on the library's album page. -->
          {#if ctx.from?.can?.includes('add') || ctx.from?.more}
            <div class="albumpage__row">
              {#if ctx.from?.can?.includes('add')}<button class="big big--grow" type="button" onclick={() => onact?.(ctx.from, 'add')}><span class="plus plus--l"></span>{bar && ctx.from?.more ? 'Add' : 'Add to queue'}</button>{/if}
              {#if ctx.from?.more}<button class="big big--sq" type="button" aria-label="More" onclick={() => onsheet?.(ctx.from)}><span class="dots"><i></i><i></i><i></i></span></button>{/if}
            </div>
          {/if}
        </div>
      </div>
      <div class="albumpage__main scroll">
        {#if !bar}<div class="tracks__head"><span>Tracks</span><span>{album.tracks.length}{album.minutes ? ` · ${album.minutes} min` : ''}</span></div>{/if}
        {#each album.tracks as r, i (r.handle)}
          {@const isSel = selected === r.handle}
          {@const off = r.unavailable && !r.can?.length}
          <button class="trow" class:is-sel={isSel} class:is-off={off} type="button" disabled={off} onclick={() => tapLeaf(r)}>
            <span class="trow__n">{String(i + 1).padStart(2, '0')}</span>
            {#if album.artistOf(r)}
              <span class="trow__tt"><span class="trow__t">{r.label}</span><span class="trow__a">{album.artistOf(r)}</span></span>
            {:else}
              <span class="trow__t">{r.label}</span>
            {/if}
            {#if isSel}{@render actionsFor(r, bar ? 'glyphs' : 'words')}{:else if off}<span class="trow__d">Not available</span>{:else if r.duration}<span class="trow__d">{mmss(r.duration)}</span>{/if}
          </button>
        {/each}
        {#if !bar}{@render albumFacts()}{/if}
      </div>
      <!-- Only with something in it (George, 2026-10-15: a Qobuz playlist has no
           facts, and the empty column's border was "a strange separation line"). -->
      {#if bar && (album.facts.length || album.links.length)}<div class="albumpage__facts scroll">{@render albumFacts()}</div>{/if}
    </div>
  {:else}
    <!-- Rows: genres, artists, ranked, folders, tracks, favourites. -->
    {@const cols = layout === 'genres' || layout === 'artists' ? (wide ? 5 : 3) : layout === 'ranked' || layout === 'favourites' ? (wide ? 3 : 2) : wide ? 2 : 1}
    <div class="withrail">
      <div class="pad scroll rowsl" bind:this={rowsBox} use:watchLetters>
        {#if kicker && !sections && !hasPlayAll}<div class="kick"><span>{kicker}</span>{#if leafList}<span class="kick__hint">Select one to play it</span>{/if}</div>{/if}
        {#if layout === 'folder'}{@render playAll(ctx.from?.hint === 'folder' || ctx.opens === 'folder' ? 'Play folder' : 'Play all')}{/if}
        {#if layout === 'tracks'}{@render playAll('Play all')}{/if}
        {#if earlier}<div class="more" use:nearStart></div>{/if}
        {#if sections}
          {#each sections as sec (sec.label)}
            <div class="kick kick--sec"><span>{sec.label}</span>{#if sec.leaves}<span class="kick__hint">Select one to play it</span>{/if}</div>
            <div class="grid" style:grid-template-columns="repeat({wide ? 3 : 2}, minmax(0, 1fr))">
              {#each sec.rows as r (r.handle)}{@render plainRow(r)}{/each}
            </div>
          {/each}
        {:else}
        <div class="grid" style:grid-template-columns="repeat({cols}, minmax(0, 1fr))">
          {#each layout === 'genres' ? lettered(nonText, T.coral) : layout === 'artists' ? lettered(nonText, T.blue) : items.map((r) => ({ row: r })) as entry, i (entry.row?.handle ?? `h${i}-${entry.head ?? ''}`)}
            {#if entry.head}
              {@render heads(entry)}
            {:else if entry.row.kind === 'text'}
              <div class="textline">{entry.row.label}</div>
            {:else}
              {@const r = entry.row}
              {#if layout === 'genres'}
                {@render rowOf(r, { disc: 'Tag', tint: r.label ? T.coral : T.slate })}
              {:else if layout === 'artists'}
                {@render rowOf(r, { init: true })}
              {:else if layout === 'ranked'}
                {@render rowOf(r, { init: true }, { num: (page.start ?? 0) + i + 1, podium: true, plays: true })}
              {:else if layout === 'tracks'}
                {@render rowOf(r, { thumb: true }, { num: ctx.opens === 'tracks' ? (page.start ?? 0) + i + 1 : null, plays: ctx.opens === 'tracks', two: true })}
              {:else if layout === 'favourites'}
                {@const look = r.kind === 'play' && !hasCover(r) ? ['Note', T.coral] : r.kind === 'container' && !hasCover(r) ? (r.hint === 'album' ? ['Sleeve', T.mint] : ['Lines', T.coral]) : r.kind === 'folder' ? ['Folder', T.mint] : null}
                {#if look}{@render rowOf(r, { disc: look[0], tint: look[1] }, { two: true })}{:else}{@render rowOf(r, { thumb: true }, { two: true })}{/if}
              {:else}
                {@render plainRow(r)}
              {/if}
            {/if}
          {/each}
        </div>
        {/if}
        {#if more}<div class="more" use:nearEnd></div>{/if}
        {#if more && page.count > 1000}<div class="foot"><i></i>{fmt((page.start ?? 0) + 1)}–{fmt((page.start ?? 0) + items.length)} of {fmt(page.count)} · more as you scroll<i></i></div>{/if}
        {#if ended}<ListEnd text={ended} />{/if}
      </div>
      {@render rail()}
    </div>
  {/if}
</div>

<style>
  /* min-width 0: in a bar's row a sideways list must not widen the level. */
  .level { position: relative; flex: 1; min-height: 0; min-width: 0; display: flex; flex-direction: column; }
  .pad { padding: 22px 40px 24px; box-sizing: border-box; }
  .scroll { flex: 1; min-height: 0; overflow-y: auto; scrollbar-width: none; touch-action: pan-y; }
  .scroll::-webkit-scrollbar { display: none; }
  .withrail { flex: 1; min-height: 0; min-width: 0; display: flex; }
  .withrail > .scroll { min-width: 0; }
  .more { height: 1px; }
  button { font: inherit; color: inherit; background: none; border: 0; padding: 0; text-align: left; cursor: pointer; }
  /* A press shrinks a button - not a list row, which shows only its
     selection, in teal (George, 2026-10-15: "when tapping on a track, we
     should see only the selection not also this zoom out and in effect";
     2026-10-16: no lighting up on the press either; 2026-10-21: the
     cards too). */
  button:active:not(.row):not(.trow):not(.card) { transform: scale(0.95); }
  .is-busy { opacity: 0.6; }
  .is-unnamed { font-style: italic; color: var(--c-ink-62); }
  /* Radio's list conventions (ADR-0118 L): the count over the list, a
     chevron on what opens. */
  .kick { grid-column: 1 / -1; display: flex; align-items: center; justify-content: space-between; gap: 16px; min-height: 22px; margin: 0 8px 10px; font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.2em; text-transform: uppercase; color: var(--ink-quiet); }
  .kick--sec { margin-top: 14px; }
  .kick--sec:first-child { margin-top: 0; }
  .kick__hint { letter-spacing: 0.06em; text-transform: none; }
  .chev--row { width: 9px; height: 9px; border-right: 2.4px solid var(--ink-tab-off); border-top: 2.4px solid var(--ink-tab-off); transform: rotate(45deg); margin: 0 6px 0 2px; flex-shrink: 0; }
  .init--pic { background: var(--bg-well); border-color: var(--ink-line); overflow: hidden; position: relative; }
  .init--pic img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .albumpage__row { display: flex; gap: 10px; }
  .big--grow { flex: 1; min-width: 0; }
  .big--sq { width: 58px; padding: 0; flex-shrink: 0; }
  .level--bar .big--sq { width: 52px; }
  .dots { display: flex; gap: 4px; }
  .dots i { width: 5px; height: 5px; border-radius: 50%; background: var(--c-ink-90); display: block; }
  .albumpage__artist--link { text-decoration: underline; text-decoration-color: var(--c-artist-35); text-underline-offset: 4px; }

  /* Play, the triangle; Play next, the triangle and a bar; Add, a plus. */
  .tri { width: 0; height: 0; border-left: 12px solid var(--accent-lms); border-top: 8px solid transparent; border-bottom: 8px solid transparent; display: block; }
  .tri--l { border-left-width: 14px; border-top-width: 9px; border-bottom-width: 9px; }
  .plus { width: 14px; height: 14px; position: relative; display: block; }
  .plus::before, .plus::after { content: ''; position: absolute; border-radius: 2px; background: var(--c-ink-90); }
  .plus::before { left: 0; top: 5.75px; width: 14px; height: 2.5px; }
  .plus::after { left: 5.75px; top: 0; width: 2.5px; height: 14px; }
  .plus--l { width: 17px; height: 17px; }
  .plus--l::before { top: 7px; width: 17px; height: 3px; }
  .plus--l::after { left: 7px; width: 3px; height: 17px; }

  /* ── Rows ─────────────────────────────────────────────────────────── */
  .rowsl { display: flex; flex-direction: column; gap: 14px; }
  .grid { display: grid; column-gap: 16px; row-gap: 4px; align-content: start; }
  .row { min-width: 0; height: 60px; display: flex; align-items: center; gap: 16px; padding: 0 12px 0 8px; border-radius: var(--r-14); box-sizing: border-box; }
  .row--two { height: 64px; }
  .row.is-sel { background: var(--c-lms-16); }
  .row.is-sel .row__label { color: var(--accent-lms); }
  .row__text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .row__label { font-size: 20px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .row__sub { font-size: 15px; color: var(--c-ink-62); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .row__meta { font-family: var(--font-mono); font-size: 16px; color: var(--c-ink-62); flex-shrink: 0; }
  .num { font-family: var(--font-mono); font-size: 15px; color: var(--c-ink-62); width: 34px; text-align: right; flex-shrink: 0; }
  .num--top { color: var(--accent-warn); }
  .thumb { width: 46px; height: 46px; border-radius: var(--r-9); overflow: hidden; position: relative; flex-shrink: 0; background: var(--bg-well); box-shadow: inset 0 0 0 1px var(--ink-line); display: block; }
  .thumb img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .init { width: 46px; height: 46px; border-radius: 50%; flex-shrink: 0; background: var(--c-bluetooth-14); border: 1px solid var(--c-bluetooth-30); box-sizing: border-box; display: flex; align-items: center; justify-content: center; font-size: 16px; font-weight: 700; letter-spacing: 0.02em; color: var(--accent-bluetooth); }
  .textline { grid-column: 1 / -1; font-size: 16px; color: var(--c-ink-62); padding: 10px 8px; }
  .head { scroll-margin-top: 14px; grid-column: 1 / -1; display: flex; align-items: center; gap: 14px; padding-top: 14px; padding-bottom: 8px; }
  .head--first { padding-top: 0; }
  .head__label { font-family: var(--font-mono); font-size: 14px; font-weight: 700; letter-spacing: 0.18em; flex-shrink: 0; }
  .head__rule { flex: 1; height: 1px; background: var(--ink-line); }
  .head__meta { font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.1em; color: var(--ink-quiet); flex-shrink: 0; }
  .playall { display: flex; align-items: center; gap: 12px; flex-shrink: 0; }
  .playall__go { height: 56px; padding: 0 26px; border-radius: var(--r-15); background: var(--c-lms-14); border: 1px solid var(--c-lms-36); display: flex; align-items: center; gap: 13px; box-sizing: border-box; font-size: 19px; font-weight: 700; white-space: nowrap; }
  .playall__rule { flex: 1; height: 1px; background: var(--ink-line); }
  .playall__meta { font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--c-ink-62); }
  .foot { height: 56px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; gap: 12px; font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.16em; text-transform: uppercase; color: var(--c-ink-62); }
  .foot i { width: 40px; height: 4px; border-radius: 2px; background: var(--ink-fill-press); display: block; }

  /* ── The rail: letters the list has at 0.72, the rest at 0.28 and inert. */
  .rail { width: 58px; flex-shrink: 0; display: flex; flex-direction: column; align-items: center; justify-content: space-between; padding: 10px 0; box-sizing: border-box; border-left: 1px solid var(--ink-fill); }
  .rail__l { font-family: var(--font-mono); font-size: 13px; font-weight: 700; line-height: 1; color: var(--c-ink-28); padding: 2px 14px; }
  .rail__l.is-have { color: var(--ink-muted); }
  .rail__l.is-on { color: var(--accent-lms); }

  /* ── My Music ──────────────────────────────────────────────────────── */
  .groups { flex: 1; min-height: 0; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 24px; padding: 16px 40px; box-sizing: border-box; }
  .groups__col { min-width: 0; min-height: 0; display: flex; flex-direction: column; gap: 6px; }
  .group { display: flex; flex-direction: column; gap: 6px; min-height: 0; }
  .group__head { height: 30px; flex-shrink: 0; display: flex; align-items: center; gap: 12px; }
  .group__head span { font-family: var(--font-mono); font-size: 13px; font-weight: 700; letter-spacing: 0.2em; text-transform: uppercase; white-space: nowrap; }
  .group__head i { flex: 1; height: 1px; background: var(--ink-line); }
  .entry { flex: 1 1 0; min-height: 54px; max-height: 76px; border-radius: var(--r-18); background: var(--c-white-05); border: 1px solid var(--ink-line); display: flex; align-items: center; gap: 14px; padding: 0 16px 0 10px; box-sizing: border-box; }
  .entry__label { flex: 1; font-size: 19px; font-weight: 700; line-height: 1.15; min-width: 0; }

  /* ── Cards (Radio's), the field-button, chips ──────────────────────── */
  .cardlevel { display: flex; flex-direction: column; gap: 16px; }
  .cards { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-auto-rows: 96px; gap: 16px; }
  .card { min-width: 0; border-radius: var(--r-18); background: var(--c-white-05); border: 1px solid var(--ink-line); box-sizing: border-box; display: flex; align-items: center; gap: 18px; padding: 0 22px 0 20px; }
  .card.is-sel { background: var(--c-lms-16); }
  .card__text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .card__label { font-size: 21px; font-weight: 700; line-height: 1.15; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .card__sub { font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.06em; color: var(--c-ink-62); margin-top: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .card__play { height: 48px; padding: 0 18px; border-radius: var(--r-14); background: var(--c-lms-14); border: 1px solid var(--c-lms-36); display: flex; align-items: center; gap: 10px; font-size: 17px; font-weight: 700; }
  .logo { width: 60px; height: 60px; border-radius: var(--r-14); overflow: hidden; position: relative; flex-shrink: 0; background: var(--c-ink-12); display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 800; }
  .logo img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .fieldbtn { height: 72px; flex-shrink: 0; border-radius: var(--r-18); background: var(--ink-fill); border: 1px solid var(--c-ink-16); box-sizing: border-box; display: flex; align-items: center; gap: 16px; padding: 0 22px; }
  .fieldbtn__label { font-size: 21px; font-weight: 600; color: var(--ink-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; flex: 1; }
  .fieldbtn__phone { display: flex; align-items: center; gap: 10px; font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.2em; text-transform: uppercase; color: var(--c-ink-62); flex-shrink: 0; }
  .chips { display: flex; flex-wrap: wrap; gap: 10px; flex-shrink: 0; }
  .chip { height: 52px; padding: 0 20px; border-radius: 999px; display: flex; align-items: center; gap: 10px; box-sizing: border-box; background: var(--c-ink-06); border: 1px solid var(--c-ink-14); font-size: 18px; font-weight: 700; white-space: nowrap; }
  .chip.is-on { background: var(--c-lms-16); border-color: var(--c-lms-40); color: var(--accent-lms); }
  .sechead { display: flex; align-items: center; gap: 12px; padding-top: 6px; }
  .sechead span { font-family: var(--font-mono); font-size: 13px; font-weight: 700; letter-spacing: 0.2em; text-transform: uppercase; color: var(--c-ink-62); }
  .sechead i { flex: 1; height: 1px; background: var(--ink-line); }

  /* ── Covers ────────────────────────────────────────────────────────── */
  .covers { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 26px 22px; }
  .cover { min-width: 0; display: block; }
  .cover__art { width: 100%; aspect-ratio: 1; border-radius: var(--r-lg); overflow: hidden; position: relative; background: var(--bg-well); box-shadow: inset 0 0 0 1px var(--c-white-10); display: flex; align-items: center; justify-content: center; }
  .cover__art img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .cover__t { display: block; font-size: 17px; font-weight: 600; margin-top: 10px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .cover__s { display: block; font-size: 15px; color: var(--c-ink-62); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-height: 1.2em; }

  /* ── Years ─────────────────────────────────────────────────────────── */
  .years { display: flex; flex-direction: column; gap: 18px; padding-top: 18px; }
  .decade { display: grid; grid-template-columns: 132px minmax(0, 1fr); gap: 20px; align-items: start; }
  .decade__label { height: 64px; display: flex; align-items: center; gap: 12px; font-family: var(--font-mono); font-size: 17px; font-weight: 700; letter-spacing: 0.08em; color: var(--accent-warn); }
  .decade__years { display: grid; grid-template-columns: repeat(10, minmax(0, 1fr)); gap: 8px; }
  .year { height: 64px; border-radius: var(--r-14); background: var(--c-white-05); border: 1px solid var(--ink-line); display: flex; align-items: center; justify-content: center; box-sizing: border-box; font-family: var(--font-mono); font-size: 21px; font-weight: 600; text-align: center; }

  /* ── An app's album page ───────────────────────────────────────────── */
  .albumpage { flex: 1; min-height: 0; display: flex; gap: 36px; padding: 24px 40px; box-sizing: border-box; }
  .albumpage__side { width: 264px; flex-shrink: 0; display: flex; flex-direction: column; gap: 12px; }
  .albumpage__cover { width: 264px; height: 264px; border-radius: var(--r-lg); overflow: hidden; position: relative; flex-shrink: 0; background: var(--bg-well); box-shadow: inset 0 0 0 1px var(--c-white-10); display: block; }
  /* A short panel: the cover gives way, not the artist line. */
  @media (max-height: 760px) { .albumpage__cover { width: 200px; height: 200px; } }
  .albumpage__cover img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .albumpage__title { flex-shrink: 0; font-size: 24px; font-weight: 700; line-height: 1.2; margin-top: 4px; }
  .albumpage__by { flex-shrink: 0; display: flex; align-items: baseline; gap: 8px; font-size: 17px; white-space: nowrap; overflow: hidden; }
  .albumpage__artist { color: var(--accent-artist); font-weight: 600; overflow: hidden; text-overflow: ellipsis; }
  .albumpage__year { font-family: var(--font-mono); font-size: 15px; color: var(--c-ink-62); }
  .albumpage__acts { margin-top: auto; display: flex; flex-direction: column; gap: 10px; }
  .big { height: 58px; border-radius: var(--r-lg); background: var(--c-ink-06); border: 1px solid var(--c-ink-16); display: flex; align-items: center; justify-content: center; gap: 14px; box-sizing: border-box; font-size: 19px; font-weight: 700; white-space: nowrap; }
  .big--play { background: var(--c-lms-14); border-color: var(--c-lms-36); }
  .albumpage__main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .tracks__head { height: 36px; flex-shrink: 0; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid var(--c-ink-08); margin-bottom: 8px; font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.2em; text-transform: uppercase; color: var(--c-ink-62); }
  .trow { height: 60px; flex-shrink: 0; display: flex; align-items: center; gap: 18px; padding: 0 12px 0 16px; border-radius: var(--r-14); box-sizing: border-box; margin-bottom: 2px; }
  .trow.is-sel { background: var(--c-lms-16); }
  .trow.is-sel .trow__t, .trow.is-sel .trow__n { color: var(--accent-lms); }
  .trow__n { font-family: var(--font-mono); font-size: 15px; color: var(--c-ink-62); width: 26px; flex-shrink: 0; }
  .trow__d { font-family: var(--font-mono); font-size: 15px; color: var(--c-ink-62); flex-shrink: 0; }
  .trow.is-off { opacity: 0.5; cursor: default; }
  .trow.is-off:active { transform: none; }
  .cover.is-off .cover__art { opacity: 0.45; }
  .albumpage__none { font-size: 16px; line-height: 1.4; color: var(--ink-muted); padding: 12px 14px; border-radius: var(--r-14); background: var(--c-ink-05); border: 1px solid var(--ink-line); }
  .trow__t { flex: 1; min-width: 0; font-size: 20px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .trow__tt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
  .trow__tt .trow__t { flex: none; }
  .trow__a { font-size: 15px; color: var(--c-ink-62); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .trow.is-sel .trow__a { color: var(--c-lms-80); }
  .sechead--release { margin: 28px 0 14px; padding-top: 0; }
  .facts { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; }
  .facts__k { font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.18em; text-transform: uppercase; color: var(--c-ink-62); }
  .facts__v { font-size: 19px; font-weight: 600; margin-top: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .links { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 20px; padding-bottom: 8px; }
  .link { height: 52px; padding: 0 16px 0 20px; border-radius: 999px; background: var(--c-ink-06); border: 1px solid var(--c-ink-14); box-sizing: border-box; display: flex; align-items: center; gap: 10px; }
  .link__k { font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.16em; text-transform: uppercase; color: var(--c-ink-62); }
  .link__v { font-size: 18px; font-weight: 700; }
  .chev { width: 9px; height: 9px; border-right: 2.5px solid var(--ink-muted); border-top: 2.5px solid var(--ink-muted); transform: rotate(45deg); margin: 0 4px 0 2px; display: block; }

  /* ── States: the region blanks, never the screen ───────────────────── */
  .state { flex: 1; min-height: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px; padding: 24px 40px; box-sizing: border-box; text-align: center; }
  .state__title { font-size: 30px; font-weight: 700; letter-spacing: -0.01em; margin-top: 6px; white-space: nowrap; }
  .state__body { font-size: 19px; line-height: 1.5; color: var(--ink-muted); width: 560px; max-width: 100%; text-wrap: pretty; }
  .retry { height: 56px; padding: 0 30px; border-radius: 999px; background: var(--c-bluetooth-14); border: 1px solid var(--c-bluetooth-36); box-sizing: border-box; display: flex; align-items: center; margin-top: 8px; font-size: 19px; font-weight: 700; }
  .loading { flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 22px; overflow: hidden; }
  .skel__art { width: 100%; aspect-ratio: 1; border-radius: var(--r-lg); background: var(--ink-fill); }
  .skel__l { height: 14px; width: 78%; border-radius: var(--r-7); background: var(--c-ink-08); margin-top: 14px; }
  .skel__s { height: 12px; width: 52%; border-radius: var(--r-6); background: var(--c-ink-06); margin-top: 9px; }
  .skel, .skelrow { animation: pulse 1500ms ease-in-out infinite; }
  .skelrows { display: flex; flex-direction: column; gap: 8px; }
  .skelrow { height: 60px; border-radius: var(--r-14); background: var(--c-ink-05); }
  @keyframes pulse { 50% { filter: opacity(0.55); } }
  .waiting { display: flex; align-items: center; justify-content: center; gap: 12px; font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.2em; text-transform: uppercase; color: var(--c-ink-62); }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--accent-lms); display: block; }
  /* ── The Bar family (the handover's §Frame — Bar): 400 tall ─────────── */
  .level--bar .pad { padding: 22px 28px 22px; }
  .level--bar .withrail { flex-direction: column; }
  .strip { flex-shrink: 0; padding: 0 28px 22px; }
  .level--bar .row { height: 52px; border-radius: var(--r-md); gap: 14px; }
  .level--bar .row--two { height: 60px; }
  .level--bar .row__label { font-size: 19px; }
  .level--bar .row__sub { font-size: 14px; }
  .level--bar .thumb, .level--bar .init { width: 42px; height: 42px; }
  .level--bar .init { font-size: 15px; }
  .level--bar .head { padding-top: 10px; padding-bottom: 6px; }
  .level--bar .head--first { padding-top: 0; }
  /* Sideways: a finger pans them natively, the phone's touchpad scrolls x. */
  .level--bar .bgroups, .level--bar .coversl, .level--bar .years, .level--bar .cards, .level--bar .chips {
    overflow-x: auto; overflow-y: hidden; touch-action: pan-x; scrollbar-width: none; overscroll-behavior-x: contain;
  }
  .level--bar .bgroups::-webkit-scrollbar, .level--bar .coversl::-webkit-scrollbar, .level--bar .years::-webkit-scrollbar,
  .level--bar .cards::-webkit-scrollbar, .level--bar .chips::-webkit-scrollbar { display: none; }
  /* My Music: groups sideways, five 56 px rows in 250 px columns. */
  .bgroups { flex: 1; min-height: 0; display: flex; gap: 28px; padding: 22px 28px; box-sizing: border-box; }
  .bgroup { flex-shrink: 0; display: flex; flex-direction: column; gap: 8px; }
  .bgroup__grid { display: grid; grid-auto-flow: column; grid-template-rows: repeat(5, 56px); grid-auto-columns: 250px; gap: 6px 10px; }
  .bgroup .entry { max-height: none; min-height: 0; border-radius: var(--r-14); gap: 12px; padding: 0 12px 0 7px; }
  .bgroup .entry__label { font-size: 17px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  /* Cards: one or two rows of columns sharing the bar's width (George,
     2026-10-15: the apps "do not take the full width of the bar, but are
     grouped on one side") - at least 300 px, so more than fit flow sideways
     as before, and at most 520 px, so two or three are not stretched. */
  .level--bar .cardlevel { overflow: hidden; gap: 12px; }
  .level--bar .cards {
    grid-template-columns: repeat(var(--cols, 1), minmax(0, 1fr));
    grid-auto-flow: column;
    grid-template-rows: repeat(var(--rows, 2), 96px);
    gap: 14px;
    flex-shrink: 0;
    width: max(calc(var(--cols, 1) * 314px - 14px), min(100%, calc(var(--cols, 1) * 534px - 14px)));
  }
  .level--bar .card { gap: 14px; padding: 0 18px 0 16px; }
  .level--bar .card__label { font-size: 19px; }
  .level--bar .logo { width: 54px; height: 54px; }
  .level--bar .fieldbtn { height: 60px; border-radius: var(--r-lg); }
  .level--bar .fieldbtn__label { font-size: 19px; }
  .level--bar .chips { flex-wrap: nowrap; }
  .level--bar .chip { height: 48px; font-size: 17px; }
  /* Covers: one sideways row of 200 px covers above the strip. */
  .level--bar .coversl { display: flex; align-items: flex-start; }
  .level--bar .coversl > .more { width: 1px; height: 1px; flex-shrink: 0; }
  .level--bar .covers { display: flex; gap: 22px; }
  .level--bar .cover { width: 200px; flex-shrink: 0; }
  .level--bar .cover__t { font-size: 16px; margin-top: 8px; }
  .level--bar .cover__s { font-size: 14px; }
  .level--bar .loading .covers { overflow: hidden; }
  .level--bar .loading .skel { width: 200px; flex-shrink: 0; }
  /* Years: decades sideways, each five rows of 112 x 56 chips. */
  .level--bar .years { flex-direction: row; gap: 28px; padding-top: 18px; }
  .level--bar .decade { display: flex; flex-direction: column; gap: 8px; flex-shrink: 0; }
  .level--bar .decade__label { height: 42px; font-size: 15px; }
  .level--bar .decade__years { grid-template-columns: none; grid-auto-flow: column; grid-template-rows: repeat(5, 56px); grid-auto-columns: 112px; gap: 6px; }
  .level--bar .year { height: 56px; font-size: 19px; }
  /* The app album page: a 180 px cover column, the tracks, the facts. */
  .level--bar .albumpage { gap: 24px; padding: 22px 28px; }
  .level--bar .albumpage__side { width: 180px; gap: 10px; }
  .level--bar .albumpage__cover { width: 180px; height: 180px; border-radius: var(--r-14); }
  .level--bar .big { height: 52px; font-size: 17px; border-radius: var(--r-14); }
  .level--bar .trow { height: 50px; gap: 14px; }
  .level--bar .trow__t { font-size: 18px; }
  .level--bar .trow__a { font-size: 13px; }
  .albumpage__facts { width: 250px; flex-shrink: 0; padding-left: 24px; border-left: 1px solid var(--c-ink-08); }
  .level--wide .albumpage__facts { width: 420px; }
  .level--bar .facts { grid-template-columns: 1fr; gap: 10px; }
  .level--bar .facts > div { display: grid; grid-template-columns: 96px minmax(0, 1fr); align-items: baseline; gap: 10px; }
  .level--bar .facts__k { font-size: 11px; }
  .level--bar .facts__v { font-size: 16px; margin-top: 0; }
  .level--bar .links { margin-top: 16px; gap: 8px; }
  .level--bar .link { height: 44px; padding: 0 12px 0 16px; }
  .level--bar .link__v { font-size: 16px; }
  /* States: the disc on the left, the text on the right. */
  .level--bar .state { flex-direction: row; text-align: left; gap: 28px; }
  .level--bar .state__title { font-size: 28px; margin-top: 0; }
  .level--bar .state__body { font-size: 18px; width: 520px; margin-top: 8px; }
  .level--bar .retry { height: 52px; margin-top: 14px; }
  .state__text { display: flex; flex-direction: column; align-items: flex-start; }
  .level:not(.level--bar) .state__text { align-items: center; gap: 18px; }
</style>
