<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  **A row's More** (ADR-0118 N, O; Phase 40): Add to playlist (moved here
  from the row), Lyrion's favourites, the artist and the album, an app's
  own entries, and the item's details - Lyrion's own context menu for it,
  sorted by the core. The player's sheet, as Add to playlist's: a scrim
  that dims and never blurs, a panel in the middle, Close at its foot.

  `target` is a row of Lyrion's menus (`{handle}`) or one of the library's
  own (`{kind, id}`). Links go where the caller says: the library's own
  pages for its own rows, Lyrion's levels for its menus.
-->
<script>
  import { onMount } from 'svelte';
  import HeartIcon from '../lib/HeartIcon.svelte';
  import { failedText } from '../lib/library.js';
  import { libraryMore, menuDo, menuMore } from '../lib/menus.js';

  let {
    target,
    title = '',
    sub = '',
    art = null,
    //: The library's own item behind the row, for Add to playlist.
    library = null,
    //: The page the sheet is opened on (`{kind, id}`): no link back to it.
    at = null,
    bar = false,
    onplaylist,
    onlink,
    onentry,
    ondone,
    onclose,
  } = $props();

  let sheet = $state(null);
  let failed = $state(false);
  //: Lyrion no longer holds the item (a row from before a rescan).
  let gone = $state(false);
  let working = $state(false);

  onMount(async () => {
    //: Nothing to ask Lyrion about (a library playlist): Add to playlist alone.
    if (!target) {
      sheet = { title: null, favourite: null, links: [], entries: [], details: [] };
      return;
    }
    try {
      sheet = target.handle ? await menuMore(target.handle) : await libraryMore(target.kind, target.id);
    } catch (err) {
      failed = true;
      gone = err.gone === true;
      console.info('more:', err.message);
    }
  });

  const playlistable = $derived(!!library && ['track', 'album', 'artist', 'playlist'].includes(library.kind));
  const heading = $derived(title || sheet?.title || '');

  async function run(handle, message) {
    if (working) return;
    working = true;
    try {
      await menuDo(handle);
      ondone?.(message);
    } catch (err) {
      ondone?.(`Lyrion did not answer: ${err.message}`);
    } finally {
      working = false;
    }
  }

  function favourite() {
    const fav = sheet.favourite;
    run(fav.handle, fav.add ? `${heading} added to Lyrion's favourites` : `${heading} taken out of Lyrion's favourites`);
  }

  function entry(item) {
    if (item.opens) onentry?.(item);
    else run(item.handle, item.label);
  }
</script>

<div class="scrim" role="presentation" onclick={onclose}></div>
<div class="sheet" class:sheet--bar={bar} role="dialog" aria-label={`More for ${heading}`}
  ondpadback={(event) => { event.preventDefault(); onclose?.(); }}>
  <div class="head">
    {#if art}<span class="art"><img src={art} alt="" /></span>{/if}
    <div class="head__text">
      <span class="kicker">More</span>
      <span class="title">{heading}</span>
      {#if sub}<span class="sub">{sub}</span>{/if}
    </div>
  </div>

  <div class="body">
    {#if playlistable && !gone}
      <button class="item" type="button" onclick={() => onplaylist?.()}>
        <span class="glyph"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 6h11M4 11h11M4 16h7M17 14v6M14 17h6"></path></svg></span>
        <span class="item__label">Add to playlist</span>
      </button>
    {/if}

    {#if !sheet && !failed}
      {#each [1, 2, 3] as n (n)}<span class="skel"></span>{/each}
    {:else if gone}
      <p class="note">{failedText({ gone: true }, heading)}.</p>
    {:else if failed}
      <p class="note">Lyrion did not answer, so its favourites, the links and the details are missing.</p>
    {:else}
      {#if sheet.favourite}
        <button class="item" type="button" disabled={working} onclick={favourite}>
          <span class="glyph glyph--fav"><HeartIcon filled={!sheet.favourite.add} size={24} ink="var(--favourite)" /></span>
          <span class="item__label">{sheet.favourite.add ? "Add to Lyrion's favourites" : "Remove from Lyrion's favourites"}</span>
        </button>
      {/if}
      {#each sheet.links.filter((l) => !(at && l.kind === at.kind && l.id === at.id)) as link (link.handle)}
        <button class="item" type="button" onclick={() => onlink?.(link)}>
          <span class="glyph" class:glyph--artist={link.kind === 'artist'} class:glyph--album={link.kind === 'album'}>
            {#if link.kind === 'artist'}
              <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8" r="3.6"></circle><path d="M5 20a7 7 0 0 1 14 0"></path></svg>
            {:else}
              <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="3"></rect><circle cx="12" cy="12" r="3.4"></circle></svg>
            {/if}
          </span>
          <span class="item__label">{link.kind === 'artist' ? 'Go to the artist' : 'Go to the album'}</span>
          <!-- A credit other than the artist's own says which: *Composer · J. S. Bach*. -->
          <span class="item__meta">{link.kind === 'artist' && link.role && !/artist/i.test(link.role) ? `${link.role} · ` : ''}{link.name}</span>
          <span class="chev" aria-hidden="true"></span>
        </button>
      {/each}
      {#each sheet.entries as item (item.handle)}
        <button class="item" type="button" disabled={working && !item.opens} onclick={() => entry(item)}>
          <span class="glyph"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="5" cy="12" r="1.4"></circle><circle cx="12" cy="12" r="1.4"></circle><circle cx="19" cy="12" r="1.4"></circle></svg></span>
          <span class="item__label">{item.label}</span>
          {#if item.opens}<span class="chev" aria-hidden="true"></span>{/if}
        </button>
      {/each}
      {#if sheet.details.length}
        <div class="details__head"><span>Details</span><span class="rule"></span></div>
        <dl class="details">
          {#each sheet.details as [key, value], i (i)}
            <div class="fact"><dt>{key}</dt><dd>{value}</dd></div>
          {/each}
        </dl>
      {/if}
      {#if !playlistable && !sheet.favourite && !sheet.links.some((l) => !(at && l.kind === at.kind && l.id === at.id)) && !sheet.entries.length && !sheet.details.length}
        <p class="note">Lyrion offers nothing more for this.</p>
      {/if}
    {/if}
  </div>

  <button class="close" type="button" onclick={onclose}>Close</button>
</div>

<style>
  .scrim {
    position: absolute;
    inset: 0;
    z-index: 34;
    background: var(--bg-scrim);
  }
  .sheet {
    position: absolute;
    z-index: 35;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: 640px;
    max-height: calc(100% - 64px);
    background: var(--bg-panel);
    border: 1px solid var(--c-lms-22);
    border-radius: var(--r-26);
    padding: 26px 28px 24px;
    box-sizing: border-box;
    box-shadow: 0 34px 90px var(--c-black-60);
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .sheet--bar {
    width: min(760px, calc(100% - 48px));
    height: 376px;
    max-height: 376px;
    padding: 18px 22px;
    gap: 12px;
  }
  .head {
    display: flex;
    align-items: center;
    gap: 18px;
    min-width: 0;
    flex-shrink: 0;
  }
  .art {
    width: 64px;
    height: 64px;
    border-radius: var(--r-md);
    overflow: hidden;
    flex-shrink: 0;
    background: var(--bg-well);
    position: relative;
  }
  .art img {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .sheet--bar .art {
    width: 52px;
    height: 52px;
  }
  .head__text {
    display: flex;
    flex-direction: column;
    gap: 3px;
    min-width: 0;
  }
  .kicker {
    font-family: var(--font-mono);
    font-size: var(--t-label-sm);
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  .title {
    font-size: 24px;
    font-weight: 700;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .sub {
    font-size: 16px;
    color: var(--ink-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .body {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 4px;
    scrollbar-width: none;
    border-top: 1px solid var(--ink-line);
    padding-top: 10px;
  }
  .body::-webkit-scrollbar {
    display: none;
  }
  .item {
    height: 60px;
    flex-shrink: 0;
    border: 0;
    border-radius: var(--r-14);
    background: transparent;
    color: var(--ink);
    font: inherit;
    display: flex;
    align-items: center;
    gap: 16px;
    padding: 0 14px;
    text-align: left;
  }
  .item:active {
    background: var(--c-ink-06);
  }
  .item:disabled {
    opacity: 0.5;
  }
  .glyph {
    width: 24px;
    height: 24px;
    display: flex;
    color: var(--ink);
    flex-shrink: 0;
  }
  .glyph--fav {
    color: var(--favourite);
  }
  .glyph--artist {
    color: var(--accent-bluetooth);
  }
  .glyph--album {
    color: var(--accent-lms);
  }
  .item__label {
    flex: 1;
    min-width: 0;
    font-size: 20px;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .item__meta {
    max-width: 45%;
    font-family: var(--font-mono);
    font-size: 14px;
    color: var(--ink-quiet);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .chev {
    width: 9px;
    height: 9px;
    border-right: 2.4px solid var(--ink-tab-off);
    border-top: 2.4px solid var(--ink-tab-off);
    transform: rotate(45deg);
    margin: 0 4px 0 2px;
    flex-shrink: 0;
  }
  .skel {
    height: 52px;
    margin: 4px 0;
    border-radius: var(--r-14);
    background: var(--skeleton-line-1, var(--c-ink-06));
    flex-shrink: 0;
  }
  .note {
    margin: 10px 14px;
    font-size: 17px;
    line-height: 1.45;
    color: var(--ink-muted);
  }
  .details__head {
    display: flex;
    align-items: center;
    gap: 14px;
    margin: 12px 14px 6px;
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--ink-quiet);
    flex-shrink: 0;
  }
  .rule {
    flex: 1;
    height: 1px;
    background: var(--ink-line);
  }
  .details {
    margin: 0;
    padding: 0 14px 6px;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px 24px;
  }
  .fact {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  dt {
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  dd {
    margin: 0;
    font-size: 17px;
    font-weight: 600;
    color: var(--ink);
    overflow-wrap: anywhere;
  }
  .close {
    height: 56px;
    flex-shrink: 0;
    border-radius: var(--r-pill);
    border: 1px solid var(--c-ink-14);
    background: var(--ink-fill);
    color: var(--ink);
    font: inherit;
    font-size: 19px;
    font-weight: 700;
  }
  .sheet--bar .close {
    height: 48px;
  }
</style>
