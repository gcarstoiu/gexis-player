<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  **One set of row actions** (ADR-0118 N, Phase 40): Play · Play next · Add
  · More, for every track, album, artist and playlist row of the library
  and of Lyrion's menus (Radio keeps Play and the heart). In words where a
  row is wide enough - "Play next" and "Add" have no shape anyone reads at
  arm's length (13f, note 8) - and as glyphs where it is not: Browse's
  columns, a bar's rows. Add to playlist moved into More.

  `can` names what Lyrion or the library offers for the row; More shows
  when there is a sheet to open.
-->
<script>
  let {
    can = ['play', 'next', 'add'],
    more = true,
    //: `words` (Play, Play next, Add), `short` (▶, Next, Add: a bar's album
    //: page) or `glyphs` (44 px squares, labelled for the D-pad and readers).
    look = 'words',
    onplay,
    onnext,
    onadd,
    onmore,
  } = $props();
  const glyphs = $derived(look === 'glyphs');
  const words = $derived(look === 'words');
  function run(handler) {
    return (event) => {
      // The row under these selects itself on a tap; a tap here acts.
      event.stopPropagation();
      handler?.();
    };
  }
</script>

<span class="acts" class:acts--glyphs={glyphs}>
  {#if can.includes('play')}
    <button class="act act--play" class:act--sq={!words} type="button" aria-label="Play" onclick={run(onplay)}>
      <span class="tri"></span>{#if words}<span>Play</span>{/if}
    </button>
  {/if}
  {#if can.includes('next')}
    <button class="act" class:act--sq={glyphs} type="button" aria-label="Play next" onclick={run(onnext)}>
      {#if !(look === 'short')}<span class="nexti"><span class="tri tri--s"></span><b></b></span>{/if}
      {#if words}<span>Play next</span>{:else if look === 'short'}<span>Next</span>{/if}
    </button>
  {/if}
  {#if can.includes('add')}
    <button class="act" class:act--sq={glyphs} type="button" aria-label="Add to queue" onclick={run(onadd)}>
      {#if !(look === 'short')}<span class="plus"></span>{/if}
      {#if !glyphs}<span>Add</span>{/if}
    </button>
  {/if}
  {#if more}
    <button class="act act--sq" type="button" aria-label="More" onclick={run(onmore)}>
      <span class="dots"><i></i><i></i><i></i></span>
    </button>
  {/if}
</span>

<style>
  .acts {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }
  .acts--glyphs {
    gap: 6px;
  }
  .act {
    height: 48px;
    padding: 0 18px;
    border-radius: var(--r-14);
    background: var(--c-ink-06);
    border: 1px solid var(--c-ink-14);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    font-size: 17px;
    font-weight: 700;
    white-space: nowrap;
    color: var(--ink);
    flex-shrink: 0;
  }
  .act:active {
    transform: scale(0.95);
  }
  .act--play {
    background: var(--c-lms-14);
    border-color: var(--c-lms-36);
  }
  .act--sq {
    width: 48px;
    padding: 0;
  }
  .acts--glyphs .act {
    width: 44px;
    height: 44px;
    border-radius: var(--r-md);
  }
  .tri {
    width: 0;
    height: 0;
    border-left: 12px solid var(--accent-lms);
    border-top: 8px solid transparent;
    border-bottom: 8px solid transparent;
    display: block;
  }
  .act--sq .tri {
    margin-left: 3px;
  }
  .tri--s {
    border-left: 9px solid var(--c-ink-90);
    border-top-width: 6px;
    border-bottom-width: 6px;
    margin-left: 0;
  }
  .nexti {
    display: flex;
    align-items: center;
    gap: 2px;
  }
  .nexti b {
    width: 2.5px;
    height: 12px;
    border-radius: 1px;
    background: var(--c-ink-90);
    display: block;
  }
  .plus {
    width: 14px;
    height: 14px;
    position: relative;
    display: block;
  }
  .plus::before,
  .plus::after {
    content: '';
    position: absolute;
    border-radius: 2px;
    background: var(--c-ink-90);
  }
  .plus::before {
    left: 0;
    top: 5.75px;
    width: 14px;
    height: 2.5px;
  }
  .plus::after {
    left: 5.75px;
    top: 0;
    width: 2.5px;
    height: 14px;
  }
  .dots {
    display: flex;
    gap: 4px;
  }
  .dots i {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--c-ink-90);
    display: block;
  }
</style>
