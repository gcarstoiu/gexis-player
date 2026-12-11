<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  ADR-0118 E and the handover's note 4: a search from Lyrion's menus. The
  field is in Library's header and the phone types into it (ADR-0121); this
  runs every search the entry offers - My Music's five together, or one
  app's - when typing pauses, and shows what came back grouped by kind, with
  a chip per kind to narrow it.
-->
<script>
  import Disc from '../lib/Disc.svelte';
  import Glyph from '../lib/Glyph.svelte';
  import { T, initials, shapeFor } from '../lib/lyrionLooks.js';
  import { menuSearch } from '../lib/menus.js';
  import { theme } from '../lib/theme.js';
  import { tone } from '../lib/themeRule.js';
  import RowActs from '../lib/RowActs.svelte';
  import RIcon from './radio/Icon.svelte';
  import { artistPhotos } from '../lib/library.js';
  import { portrait } from '../lib/portraits.js';

  //: **The matched letters lit** (ADR-0118 M, Radio's search): a name in
  //: pieces, the typed text's marked (case folded only).
  function parts(name, query) {
    const q = (query || '').trim().toLowerCase();
    const full = name || '';
    if (q.length < 2) return [{ text: full, hit: false }];
    const low = full.toLowerCase();
    const out = [];
    let at = 0;
    for (let i = low.indexOf(q); i >= 0; i = low.indexOf(q, at)) {
      if (i > at) out.push({ text: full.slice(at, i), hit: false });
      out.push({ text: full.slice(i, i + q.length), hit: true });
      at = i + q.length;
    }
    if (at < full.length) out.push({ text: full.slice(at), hit: false });
    return out;
  }

  //: On a bar the field is the content's own, at its top (the handover's
  //: §9: "the field sits at the top of the content, chips under it");
  //: the Standard family's is in Library's header.
  let { rows = [], text = $bindable(''), ctx = {}, onopen, onact, onsheet, bar = false, wide = false } = $props();

  //: The designer's tints for the five, by the order Lyrion lists them.
  const KIND_TINT = { artists: T.blue, albums: T.mint, works: T.lilac, songs: T.coral, playlists: T.sky };
  const tintOf = (label) => KIND_TINT[(label || '').toLowerCase()] ?? T.sky;

  let results = $state([]);
  let searched = $state('');
  let running = $state(false);
  let only = $state(null);
  let selected = $state(null);

  $effect(() => {
    const words = text.trim();
    if (!words) {
      results = [];
      searched = '';
      return;
    }
    const timer = setTimeout(async () => {
      running = true;
      const got = await Promise.all(
        rows.map((row) => menuSearch(row.handle, words).then((page) => ({ row, page })).catch(() => ({ row, page: null })))
      );
      if (text.trim() !== words) return;
      results = got.filter((g) => g.page);
      searched = words;
      running = false;
      selected = null;
    }, 500);
    return () => clearTimeout(timer);
  });

  const fmtN = (n) => Number(n).toLocaleString('en-GB');
  const shown = $derived(results.filter((g) => !only || g.row.handle === only));
  const total = $derived(results.reduce((n, g) => n + (g.page.items.filter((r) => r.kind !== 'text').length ? g.page.count : 0), 0));
  const hasCover = (r) => !!r.image && !/\/html\//.test(r.image);

  function tap(row) {
    if (row.kind === 'play') {
      // Only Play plays (George, 2026-10-16); a second tap puts the actions away.
      selected = selected === row.handle ? null : row.handle;
    } else if (row.kind !== 'text') onopen?.(row);
  }

  //: The search field takes focus as it opens, so text typed on the phone
  //: lands in it from the tap that opened it (ADR-0121).
  function focusOnOpen(node) {
    requestAnimationFrame(() => node.focus({ preventScroll: true }));
  }
</script>

<div class="search" class:search--bar={bar} class:search--wide={wide}>
  {#if bar}
    <label class="field">
      <Glyph name="Search" ink="var(--ink)" />
      <input class="field__in" use:focusOnOpen type="search" placeholder="Type with a keyboard, or on your phone" bind:value={text} autocomplete="off" spellcheck="false" />
      {#if text}<button class="field__clear" type="button" aria-label="Clear" onclick={() => (text = '')}><RIcon name="clear" size={18} width={2.4} /></button>{/if}
    </label>
  {/if}
  {#if !text.trim() || (!searched && running)}
    <div class="state">
      <Disc name="Phone" tint={T.mint} size={bar ? 72 : 92} />
      <div class="state__text">
        <div class="state__title">Type what to look for</div>
        <div class="state__body">
          With a keyboard, or on your phone. Results come as you type{rows.length > 1 ? `, across all ${rows.length === 5 ? 'five' : rows.length} searches` : ''}.
        </div>
      </div>
    </div>
  {:else if searched && !total}
    <div class="state">
      <Disc name="Search" tint={T.slate} size={bar ? 72 : 92} />
      <div class="state__text">
        <div class="state__title">Nothing for “{searched}”</div>
        <div class="state__body">
          {rows.length > 1 ? `No ${rows.map((r) => r.label.toLowerCase().replace(/s$/, '')).join(', ').replace(/, ([^,]*)$/, ' or $1')} matches.` : 'Nothing matches.'} Try fewer letters, or check the spelling.
        </div>
      </div>
    </div>
  {:else}
    <div class="scroll">
      {#if rows.length > 1}
        <div class="chips">
          <button class="chip" class:is-on={!only} type="button" onclick={() => (only = null)}>All<span class="chip__n">{total}</span></button>
          {#each results as g (g.row.handle)}
            {@const n = g.page.items.filter((r) => r.kind !== 'text').length ? g.page.count : 0}
            <button class="chip" class:is-on={only === g.row.handle} class:is-none={!n} type="button" onclick={() => (only = g.row.handle)}>{g.row.label}<span class="chip__n">{n}</span></button>
          {/each}
          {#if !bar}<span class="chips__hint">Type with a keyboard, or on your phone</span>{/if}
        </div>
      {:else if !bar}
        <div class="chips"><span class="chips__hint">Type with a keyboard, or on your phone</span></div>
      {/if}
      <div class="grid">
        {#each shown as g (g.row.handle)}
          {@const found = g.page.items.filter((r) => r.kind !== 'text')}
          {#if found.length}
            <div class="head"><span style:color={tone(tintOf(g.row.label), $theme)}>{g.row.label} · {fmtN(g.page.count)}</span><i></i></div>
            {#each found as r (r.handle)}
              {@const isSel = r.kind === 'play' && selected === r.handle}
              <button class="row" class:is-sel={isSel} class:row--two={!!r.subtitle} type="button" onclick={() => tap(r)}>
                {#if r.hint === 'artist'}{@const pic = r.library?.kind === 'artist' ? $artistPhotos[r.library.id] : null}<span class="init" class:init--pic={!!pic} use:portrait={r.library?.kind === 'artist' ? r.library.id : null}>{#if pic}<img src={pic} alt="" loading="lazy" />{:else}{initials(r.label)}{/if}</span>
                {:else if hasCover(r)}<span class="thumb"><img src={r.image} alt="" loading="lazy" /></span>
                {:else}{@const look = shapeFor(r.label, r.hint)}<Disc name={look[0]} tint={look[1]} size={bar ? 42 : 46} />{/if}
                <span class="row__text"><span class="row__label">{#each parts(r.label, searched) as p, k (k)}{#if p.hit}<em>{p.text}</em>{:else}{p.text}{/if}{/each}</span>{#if r.subtitle}<span class="row__sub">{r.subtitle}</span>{/if}</span>
                {#if isSel}
                  <RowActs look={bar ? 'short' : 'words'} can={r.can ?? []} more={!!r.more}
                    onplay={() => onact?.(r, 'play')} onnext={() => onact?.(r, 'next')} onadd={() => onact?.(r, 'add')}
                    onmore={() => onsheet?.(r)} />
                {:else if r.kind !== 'play'}
                  <span class="chev" aria-hidden="true"></span>
                {/if}
              </button>
            {/each}
          {/if}
        {/each}
      </div>
    </div>
  {/if}
</div>

<style>
  .search { flex: 1; min-height: 0; min-width: 0; display: flex; flex-direction: column; }
  .scroll { flex: 1; min-height: 0; overflow-y: auto; padding: 22px 40px 24px; box-sizing: border-box; display: flex; flex-direction: column; gap: 14px; scrollbar-width: none; touch-action: pan-y; }
  button { font: inherit; color: inherit; background: none; border: 0; padding: 0; text-align: left; cursor: pointer; }
  /* Not a result row, which shows only its selection (George, 2026-10-15
     and 2026-10-21: a tap is the selection, no effect). */
  button:active:not(.row) { transform: scale(0.95); }
  .chips { display: flex; flex-wrap: wrap; gap: 10px; flex-shrink: 0; }
  .chip { height: 52px; padding: 0 20px; border-radius: 999px; display: flex; align-items: center; gap: 10px; box-sizing: border-box; background: var(--c-ink-06); border: 1px solid var(--c-ink-14); font-size: 18px; font-weight: 700; white-space: nowrap; }
  .chip.is-on { background: var(--c-lms-16); border-color: var(--c-lms-40); color: var(--accent-lms); }
  .chip.is-none { color: var(--c-ink-62); }
  .chip__n { font-family: var(--font-mono); font-size: 14px; font-weight: 400; color: var(--c-ink-62); }
  .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 16px; row-gap: 4px; align-content: start; }
  .head { grid-column: 1 / -1; display: flex; align-items: center; gap: 14px; padding: 14px 0 8px; }
  .head span { font-family: var(--font-mono); font-size: 14px; font-weight: 700; letter-spacing: 0.18em; }
  .head i { flex: 1; height: 1px; background: var(--ink-line); }
  .row { min-width: 0; height: 60px; display: flex; align-items: center; gap: 16px; padding: 0 12px 0 8px; border-radius: var(--r-14); box-sizing: border-box; }
  .row--two { height: 64px; }
  .row.is-sel { background: var(--c-lms-16); grid-column: 1 / -1; }
  .row.is-sel .row__label { color: var(--accent-lms); }
  .row__text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .row__label { font-size: 20px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .row__sub { font-size: 15px; color: var(--c-ink-62); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .thumb { width: 46px; height: 46px; border-radius: var(--r-9); overflow: hidden; position: relative; flex-shrink: 0; background: var(--bg-well); display: block; }
  .thumb img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .init { width: 46px; height: 46px; border-radius: 50%; flex-shrink: 0; background: var(--c-bluetooth-14); border: 1px solid var(--c-bluetooth-30); box-sizing: border-box; display: flex; align-items: center; justify-content: center; font-size: 16px; font-weight: 700; color: var(--accent-bluetooth); }
  .row__label em { font-style: normal; color: var(--accent-lms); }
  .chev { width: 9px; height: 9px; border-right: 2.4px solid var(--ink-tab-off); border-top: 2.4px solid var(--ink-tab-off); transform: rotate(45deg); margin: 0 6px 0 2px; flex-shrink: 0; }
  .init--pic { background: var(--bg-well); border-color: var(--ink-line); overflow: hidden; position: relative; }
  .init--pic img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .chips__hint { margin-left: auto; align-self: center; font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.06em; color: var(--ink-quiet); white-space: nowrap; }
  .state { flex: 1; min-height: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px; padding: 24px 40px; box-sizing: border-box; text-align: center; }
  .state__title { font-size: 30px; font-weight: 700; letter-spacing: -0.01em; margin-top: 6px; white-space: nowrap; }
  .state__body { font-size: 19px; line-height: 1.5; color: var(--ink-muted); width: 560px; max-width: 100%; }
  .state__text { display: flex; flex-direction: column; align-items: center; gap: 18px; }
  /* ── A bar: the field on top, results four across (five at 1850). ── */
  .field { flex-shrink: 0; height: 60px; margin: 22px 28px 0; box-sizing: border-box; display: flex; align-items: center; gap: 16px; padding: 0 20px; border-radius: var(--r-lg); background: var(--ink-fill); border: 1.5px solid var(--accent-lms); }
  .field__in { flex: 1; min-width: 0; appearance: none; background: none; border: 0; outline: none; padding: 0; font: inherit; font-size: 22px; font-weight: 600; color: var(--ink); caret-color: var(--accent-lms); }
  .field__in::placeholder { color: var(--c-ink-40); }
  .field__in::-webkit-search-cancel-button { display: none; }
  .field__clear { width: 44px; height: 44px; border-radius: 50%; background: var(--ink-fill); color: var(--ink-muted); display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
  .search--bar .scroll { padding: 14px 28px 22px; gap: 10px; }
  .search--bar .chips { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; touch-action: pan-x; }
  .search--bar .chip { height: 48px; font-size: 17px; }
  .search--bar .grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .search--wide .grid { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .search--bar .head { padding: 8px 0 4px; }
  .search--bar .row { height: 52px; border-radius: var(--r-md); gap: 12px; }
  .search--bar .row--two { height: 58px; }
  .search--bar .row__label { font-size: 17px; }
  .search--bar .row__sub { font-size: 13px; }
  .search--bar .thumb, .search--bar .init { width: 42px; height: 42px; }
  .search--bar .state { flex-direction: row; text-align: left; gap: 28px; }
  .search--bar .state__text { align-items: flex-start; gap: 8px; }
  .search--bar .state__title { font-size: 28px; margin-top: 0; }
  .search--bar .state__body { font-size: 18px; width: 520px; }
</style>
