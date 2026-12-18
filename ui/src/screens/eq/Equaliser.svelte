<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Settings → Audio → Equaliser (ADR-0162; design/source/20, Turn 1, look 3a
  "Ridge"): on or off, the setting in use and its ten bands, the presets and
  the owner's own, Save as…, Rename and Delete, and the headroom note - for
  the output in use, which keeps its own.

  A parametric setting (ADR-0197) draws its free bands instead of the ten
  (EqParametric); a ten-band one can be made parametric with the same sound,
  and a headphone profile from OPRA added as one of the owner's.

  Three surfaces from one state: the panel (1280 x 800 family), the bars
  (logical height 400) and the phone (rows for the bands, the setting in a
  sheet). Choosing a setting glides the bands to their new levels; the
  setting itself is chosen at once.
-->
<script>
  import {
    BandSender, Glide, PbandsSender, addHeadphones, deleteEqualiser, equaliser, keptBy, note, outputPhrase,
    outputShort, renameEqualiser, saveEqualiser, searchHeadphones, setEqualiser,
  } from '../../lib/equaliser.svelte.js';
  import { pressing } from '../../lib/press.svelte.js';
  import opraLogo from '../../assets/opra-logo.png';
  import EqCurve from './EqCurve.svelte';
  import EqGraph from './EqGraph.svelte';
  import EqParametric from './EqParametric.svelte';
  import EqRows from './EqRows.svelte';

  //: `flat`: inside the phone's remote, the modals' solid grey, with no
  //: weave or veil (George, 2026-10-27).
  let { surface = 'panel', onback, onhome = null, flat = false } = $props();

  const press = pressing();
  const glide = new Glide();
  let error = $state(null);
  const sender = new BandSender((e) => (error = e.message));
  const pSender = new PbandsSender((e) => (error = e.message));
  //: Free bands as the finger set them, until the core's catch up.
  let localP = $state(null);
  //: Which side the free bands edit (ADR-0197 G4): both, or one.
  let channel = $state('both');
  //: The headphone sheet's search: what is typed, what came back.
  let query = $state('');
  let found = $state(null);
  let picked = $state(null);
  let searching = $state(false);
  //: The bands as the finger set them, until the core's catch up.
  let local = $state(null);
  let drag = $state(-1);
  //: null | 'save' | 'rename' | 'delete' | 'full' | 'pick' | 'headphones'
  let sheet = $state(null);
  let draft = $state('');
  let busy = $state(false);

  const FLAT = Array(10).fill(0);
  const eq = $derived($equaliser);
  const own = $derived(eq?.own ?? []);
  //: **The switch moves at once** (George, 2026-10-28: slow to react): the
  //: core takes seconds to put the equaliser in the chain or out, so the new
  //: position shows from the press, and goes back only if it is refused.
  let wanted = $state(null);
  let wantedTimer;
  const on = $derived(wanted ?? !!eq?.on);
  $effect(() => {
    if (wanted !== null && !!eq?.on === wanted) wanted = null;
  });
  const custom = $derived(eq?.sel === 'custom');
  const parametric = $derived(eq?.kind === 'parametric' && !!eq?.pbands);
  const pbands = $derived(localP ?? eq?.pbands ?? { left: [], right: [] });
  const ownOf = (key) => own.find((o) => o.key === key);
  const isOwn = $derived(!!eq && own.some((o) => o.key === eq.sel));
  const full = $derived(own.length >= (eq?.own_max ?? 10));
  const levels = $derived(glide.drawn ?? local ?? eq?.gains ?? FLAT);
  const told = $derived(eq ? note(eq) : null);
  const selName = $derived(!eq ? '' : custom ? 'Custom' : (eq.name ?? 'Flat'));
  const selMeta = $derived(!eq ? '' : custom ? (eq.from_name ? `From ${eq.from_name} · not saved` : 'Not saved')
    : isOwn ? (ownOf(eq.sel)?.origin === 'headphones' ? `Headphones · ${ownOf(eq.sel)?.credit ?? 'from OPRA'}`
      : parametric ? 'Yours · parametric' : 'Yours') : 'Preset');
  const phone = $derived(surface === 'phone');
  const bar = $derived(surface === 'bar');
  const nextName = $derived(`My setting ${own.length + 1}`);

  //: The core's bands have caught up with the finger: they are the truth again.
  $effect(() => {
    const g = eq?.gains;
    if (local && drag === -1 && g && g.every((v, i) => v === local[i])) local = null;
  });
  $effect(() => {
    if (localP && eq?.pbands && JSON.stringify(eq.pbands) === JSON.stringify(localP)) localP = null;
  });
  //: A setting chosen opens on Both when its two sides are the same, else on
  //: Left - not the owner's own edits, which lead to Custom from it and back
  //: (C12), so the side being edited stays (ADR-0198 F26).
  //: Saving what is being edited keeps the side too.
  let channelFor = null;
  let keepChannel = false;
  $effect(() => {
    const key = eq?.sel === 'custom' ? (eq?.from ?? 'custom') : eq?.sel;
    if (key === channelFor || !eq?.pbands) return;
    channelFor = key;
    if (keepChannel) {
      keepChannel = false;
      return;
    }
    channel = JSON.stringify(eq.pbands.left) === JSON.stringify(eq.pbands.right) ? 'both' : 'left';
  });
  let pSettle;
  function setPbands(next) {
    if (!on) return;
    localP = next;
    pSender.send(next);
  }
  function endP() {
    clearTimeout(pSettle);
    pSettle = setTimeout(() => (localP = null), 2000);
  }
  async function makeParametric() {
    error = null;
    try {
      await setEqualiser({ make_parametric: true });
    } catch (e) {
      error = e.message;
    }
  }
  //: Search as one types, the last request winning.
  let searchTimer;
  let searchSeq = 0;
  function search() {
    clearTimeout(searchTimer);
    picked = null;
    searchTimer = setTimeout(async () => {
      const q = query.trim();
      if (!q) {
        found = null;
        return;
      }
      const seq = ++searchSeq;
      searching = true;
      try {
        const out = await searchHeadphones(q);
        if (seq === searchSeq) found = out;
      } catch (e) {
        if (seq === searchSeq) error = e.message;
      } finally {
        if (seq === searchSeq) searching = false;
      }
    }, 300);
  }
  let settleTimer;
  function settle() {
    clearTimeout(settleTimer);
    settleTimer = setTimeout(() => {
      if (drag === -1) local = null;
    }, 2000);
  }

  function setBand(i, g) {
    if (!on) return;
    glide.stop();
    drag = i;
    const base = (local ?? eq.gains).slice();
    if (base[i] === g) return;
    base[i] = g;
    local = base;
    sender.send(base);
  }
  function endDrag() {
    drag = -1;
    settle();
  }

  async function choose(key) {
    if (sheet === 'pick') sheet = null;
    if (!on || !eq || key === eq.sel || key === 'custom') return;
    const target = [...eq.presets, ...own].find((o) => o.key === key);
    if (!target) return;
    // The glide is the ten bands'; free ones are drawn as they arrive.
    if (!parametric && target.kind !== 'parametric') glide.to(levels.slice(), target.gains);
    local = null;
    localP = null;
    try {
      await setEqualiser({ sel: key });
    } catch (e) {
      error = e.message;
      glide.stop();
    }
  }

  async function toggle() {
    if (!eq || busy) return;
    busy = true;
    error = null;
    wanted = !on;
    clearTimeout(wantedTimer);
    // Never held for good: what the core says wins in the end.
    wantedTimer = setTimeout(() => (wanted = null), 15000);
    try {
      await setEqualiser({ on: wanted });
    } catch (e) {
      error = e.message;
      wanted = null;
    } finally {
      busy = false;
    }
  }

  function openSheet(which) {
    error = null;
    if (which === 'save') {
      draft = nextName;
      sheet = full ? 'full' : 'save';
    } else if (which === 'headphones') {
      query = '';
      found = null;
      picked = null;
      sheet = full ? 'full' : 'headphones';
    } else {
      if (which === 'rename') draft = eq?.name ?? '';
      sheet = which;
    }
  }
  function closeSheet() {
    sheet = null;
    error = null;
  }
  async function confirm() {
    error = null;
    try {
      if (sheet === 'save') {
        keepChannel = true;
        try {
          await saveEqualiser(draft.trim() || nextName);
        } catch (e) {
          keepChannel = false;
          throw e;
        }
      } else if (sheet === 'rename') await renameEqualiser(eq.sel, draft.trim() || eq.name);
      else if (sheet === 'delete') {
        if (!parametric) glide.to(levels.slice(), eq.presets[0].gains);
        await deleteEqualiser(eq.sel);
      } else if (sheet === 'headphones') {
        if (!picked) return;
        await addHeadphones(picked);
      }
      sheet = null;
    } catch (e) {
      error = e.message;
    }
  }

  const sheets = $derived({
    save: { title: 'Save as…', note: `Saved settings are shared by every output. ${own.length} of ${eq?.own_max ?? 10} used.`,
      input: true, confirm: 'Save' },
    rename: { title: `Rename “${eq?.name ?? ''}”`, input: true, confirm: 'Rename' },
    delete: { title: `Delete “${eq?.name ?? ''}”?`, note: 'Its bands go. An output that uses it goes back to Flat.',
      confirm: 'Delete', danger: true },
    full: { title: 'Ten saved already', note: 'Ten of your own is the most there can be. Delete one, then save this setting.',
      confirm: 'OK', single: true },
    headphones: { title: 'Add a headphone profile', note: `Corrections for measured headphones. The one you add becomes one of yours, a parametric setting you can change. ${own.length} of ${eq?.own_max ?? 10} used.`,
      search: true, confirm: 'Add' },
    pick: { title: 'Setting', pick: true },
  });
  const shown = $derived(sheet ? sheets[sheet] : null);

  //: The list: Custom first when there is one, the presets, then the owner's.
  const items = $derived.by(() => {
    if (!eq) return [];
    const out = [];
    if (custom) out.push({ key: 'custom', name: 'Custom', custom: true });
    out.push({ head: 'Presets' });
    for (const p of eq.presets) out.push(p);
    out.push({ head: `Yours · ${own.length} of ${eq.own_max}` });
    for (const o of own) out.push(o);
    return out;
  });

  //: The list keeps the setting in use in view: on opening, and when it
  //: changes (a setting saved lands below the presets).
  function scrollToSelected(node, sel) {
    const show = () => requestAnimationFrame(() => {
      const t = node.querySelector('[data-sel="1"]');
      if (!t) return;
      const top = t.getBoundingClientRect().top - node.getBoundingClientRect().top;
      if (top < 0 || top + t.offsetHeight > node.clientHeight) node.scrollTop += top - node.clientHeight / 2;
    });
    show();
    return { update: show };
  }
  const back = () => press.act(() => onback?.());
</script>

{#snippet toggleSwitch()}
  <span class="switch" class:is-on={on}><span></span></span>
{/snippet}

{#snippet list(inSheet)}
  {#each items as it, n (it.head ?? it.key)}
    {#if it.head}
      <div class="head" class:head--first={n === 0}>
        {#if !bar && !inSheet}<span class="head__dot"></span>{/if}
        <span class="head__text">{it.head}</span><span class="head__rule"></span>
      </div>
    {:else}
      {@const sel = eq.sel === it.key}
      <button type="button" class="item" class:is-sel={sel} data-sel={sel ? '1' : '0'}
              aria-pressed={sel} onclick={() => choose(it.key)}>
        <span class="ring"><span></span></span>
        <span class="item__name">{it.name}</span>
        {#if it.custom}
          {#if bar && !inSheet}<span class="item__dot"></span>{:else}<span class="item__meta">Not saved</span>{/if}
        {:else if it.origin === 'headphones' && !bar}
          <span class="item__kind">Headphones</span>
        {:else if it.kind === 'parametric' && !bar}
          <span class="item__kind">Parametric</span>
        {/if}
      </button>
    {/if}
  {/each}
  <button type="button" class="item item--add" onclick={() => openSheet('headphones')}>
    <span class="item__plus">+</span><span class="item__name">Headphone profile</span>
  </button>
{/snippet}

{#snippet actions()}
  <div class="actions" class:is-off={!on}>
    <button type="button" class="btn" class:btn--primary={custom && !full} class:is-dim={full}
            onclick={() => openSheet('save')}>Save as…</button>
    {#if !parametric && !phone}
      <button type="button" class="btn" onclick={makeParametric}>Make parametric</button>
    {/if}
    {#if isOwn}
      <button type="button" class="btn" onclick={() => openSheet('rename')}>Rename</button>
      <button type="button" class="btn btn--danger" onclick={() => openSheet('delete')}>Delete</button>
    {/if}
  </div>
{/snippet}

{#snippet badge()}
  <span class="badge" class:badge--amber={told.amber}>{told.badge}</span>
{/snippet}

<div class="eq" class:eq--bar={bar} class:eq--phone={phone} class:eq--flat={flat} data-dpad-layer>
  {#if bar}
    <div class="ground ground--bar"></div>
  {:else if !flat}
    <div class="weave"></div>
  {/if}
  {#if !flat}<div class="veil" class:veil--bar={bar}></div>{/if}

  {#if !eq}
    <div class="frame">
      <div class="top">
        <button class="back" class:is-pressed={press.is('back')} type="button" aria-label="Back" data-dpad-back
                onpointerdown={() => press.down('back')} onpointerup={press.up} onpointercancel={press.up}
                onclick={back}><span></span></button>
        <div class="top__text"><div class="title">Equaliser</div></div>
      </div>
      <p class="none">There is no output to set it for.</p>
    </div>
  {:else if bar}
    <div class="frame frame--bar">
      <div class="side">
        <div class="side__buttons">
          <button class="back back--bar" class:is-pressed={press.is('back')} type="button" aria-label="Back" data-dpad-back
                  onpointerdown={() => press.down('back')} onpointerup={press.up} onpointercancel={press.up}
                  onclick={back}><span></span></button>
          {#if onhome}
            <button class="home" class:is-pressed={press.is('home')} type="button" aria-label="Home"
                    onpointerdown={() => press.down('home')} onpointerup={press.up} onpointercancel={press.up}
                    onclick={() => press.act(onhome)}><span class="grid"><i></i><i></i><i></i><i></i></span></button>
          {/if}
        </div>
        <div class="title title--bar">Equaliser</div>
        <div class="crumb crumb--bar">Audio · {outputShort(eq.output)}</div>
        <div class="side__rest"></div>
        <button type="button" class="power power--bar" aria-pressed={on} onclick={toggle}>
          <span class="power__state" class:is-on={on}>{on ? 'On' : 'Off'}</span>
          {@render toggleSwitch()}
        </button>
      </div>
      <div class="list list--bar" class:is-off={!on} use:scrollToSelected={eq?.sel}>{@render list(false)}</div>
      <div class="content">
        <div class="content__top">
          <div class="content__text">
            <div class="namerow">
              <span class="selname">{selName}</span>
              <span class="selmeta" class:is-amber={custom}>{selMeta}</span>
            </div>
            <div class="barnote" class:is-amber={told.amber}>{told.text}</div>
          </div>
          {@render actions()}
        </div>
        <div class="card card--bar" class:is-off={!on} class:is-dsd={on && eq.dsd}>
          {#if parametric}
            <EqParametric {pbands} limits={eq.limits} surface="bar" disabled={!on} bind:channel
                          onchange={setPbands} onend={endP} />
          {:else}
            <EqGraph {levels} bands={eq.bands} surface="bar" {drag} disabled={!on}
                     onset={setBand} onend={endDrag} />
          {/if}
        </div>
      </div>
    </div>
  {:else if phone}
    <div class="frame">
      <div class="top top--phone">
        <button class="back" class:is-pressed={press.is('back')} type="button" aria-label="Back" data-dpad-back
                onpointerdown={() => press.down('back')} onpointerup={press.up} onpointercancel={press.up}
                onclick={back}><span></span></button>
        <div class="top__text">
          <div class="title title--phone">Equaliser</div>
          <div class="crumb">Settings · Audio</div>
        </div>
      </div>
      <div class="scroll">
        <button type="button" class="pcard" aria-pressed={on} onclick={toggle}>
          <span class="pcard__text">
            <span class="pcard__title">Equaliser</span>
            <span class="pcard__note">For {outputPhrase(eq.output)}. Each output keeps its own.</span>
          </span>
          {@render toggleSwitch()}
        </button>
        <button type="button" class="pcard pcard--setting" class:is-off={!on} onclick={() => openSheet('pick')}>
          <span class="pcard__text">
            <span class="pcard__title">Setting</span>
            <span class="pcard__note" class:is-amber={custom}>{selMeta}</span>
          </span>
          <span class="pcard__value">{selName}</span>
          <span class="chev"></span>
        </button>
        <div class="phone-actions">
          {@render actions()}
          {#if !parametric}
            <button type="button" class="btn btn--phone-extra" class:is-off={!on} onclick={makeParametric}>
              Make parametric
            </button>
          {/if}
        </div>
        {#if parametric}
          <div class:is-off={!on} class:is-dsd={on && eq.dsd} class="rowsbox">
            <EqParametric {pbands} limits={eq.limits} surface="phone" disabled={!on} bind:channel
                          onchange={setPbands} onend={endP} />
          </div>
          <div class="pnote pnote--free">
            <span class="badge badge--phone" class:badge--amber={told.amber}>{told.badge}</span>
            <span class="pnote__text">{told.text}</span>
          </div>
        {:else}
        <div class="card card--phone" class:is-off={!on} class:is-dsd={on && eq.dsd}>
          <EqCurve {levels} bands={eq.bands} {drag} />
          <div class="pnote">
            <span class="badge badge--phone" class:badge--amber={told.amber}>{told.badge}</span>
            <span class="pnote__text">{told.text}</span>
          </div>
        </div>
        <div class="bandshead">
          <span>Bands</span><span class="head__rule"></span><span class="bandshead__range">{'−'}12 to +12 dB</span>
        </div>
        <div class:is-off={!on} class:is-dsd={on && eq.dsd} class="rowsbox">
          <EqRows {levels} bands={eq.bands} {drag} disabled={!on} onset={setBand} onend={endDrag} />
        </div>
        {/if}
      </div>
    </div>
  {:else}
    <div class="frame">
      <div class="top">
        <button class="back" class:is-pressed={press.is('back')} type="button" aria-label="Back" data-dpad-back
                onpointerdown={() => press.down('back')} onpointerup={press.up} onpointercancel={press.up}
                onclick={back}><span></span></button>
        <div class="top__text">
          <div class="title">Equaliser</div>
          <div class="crumb">Audio · for {outputPhrase(eq.output)} · each output keeps its own</div>
        </div>
        <button type="button" class="power" aria-pressed={on} onclick={toggle}>
          <span class="power__state" class:is-on={on}>{on ? 'On' : keptBy(eq) ? 'Off' : 'Off · bit-perfect'}</span>
          {@render toggleSwitch()}
        </button>
      </div>
      <div class="body">
        <div class="list" class:is-off={!on} use:scrollToSelected={eq?.sel}>{@render list(false)}</div>
        <div class="right">
          <div class="card" class:is-off={!on} class:is-dsd={on && eq.dsd}>
            <div class="namerow">
              <span class="selname">{selName}</span>
              <span class="selmeta" class:is-amber={custom}>{selMeta}</span>
            </div>
            {#if parametric}
              <EqParametric {pbands} limits={eq.limits} surface="panel" disabled={!on} bind:channel
                            onchange={setPbands} onend={endP} />
            {:else}
              <EqGraph {levels} bands={eq.bands} surface="panel" {drag} disabled={!on}
                       onset={setBand} onend={endDrag} />
            {/if}
          </div>
          <div class="foot">
            <div class="foot__note">
              {@render badge()}
              <span class="foot__text">{told.text}</span>
            </div>
            {@render actions()}
          </div>
        </div>
      </div>
    </div>
  {/if}

  {#if error && !sheet}
    <div class="toast" role="status">{error}</div>
  {/if}

  {#if shown}
    <div class="scrim" role="presentation" onclick={closeSheet}></div>
    <div class="sheet" role="dialog" aria-label={shown.title}
         ondpadback={(event) => { event.preventDefault(); closeSheet(); }}>
      <div class="sheet__head">
        <div class="sheet__title">{shown.title}</div>
        {#if shown.note}<div class="sheet__note">{shown.note}</div>{/if}
      </div>
      {#if shown.pick}
        <div class="sheet__list" use:scrollToSelected={eq?.sel}>{@render list(true)}</div>
      {/if}
      {#if shown.search}
        <!-- ADR-0197 G6: OPRA's headphones; no on-screen keyboard on the
             panel (ADR-0121). -->
        <input class="field" type="search" bind:value={query} oninput={search} autocomplete="off"
               spellcheck="false" aria-label="Headphones" placeholder="Maker or model" />
        {#if !phone}
          <div class="sheet__hint">Type with a keyboard on the player, or from the phone’s touchpad.</div>
        {/if}
        <div class="found">
          {#if searching && !found}
            <div class="found__none">Fetching the list of headphones…</div>
          {:else if found && !found.results.length}
            <div class="found__none">No headphones match “{query.trim()}”.</div>
          {:else if found}
            {#each found.results as r (r.id)}
              <button type="button" class="item found__item" class:is-sel={picked === r.id}
                      aria-pressed={picked === r.id} onclick={() => (picked = r.id)}>
                <span class="ring"><span></span></span>
                <span class="found__text">
                  <span class="item__name">{r.name}</span>
                  <span class="found__by">EQ by {r.author}{r.details ? ` · ${r.details}` : ''} · {r.kind}</span>
                </span>
              </button>
            {/each}
            {#if found.count > found.results.length}
              <div class="found__none">{found.count - found.results.length} more: type more of the name.</div>
            {/if}
          {/if}
        </div>
        <div class="opra">
          <img class="opra__logo" src={opraLogo} alt="OPRA" />
          <span>Profiles from <a href="https://github.com/opra-project/OPRA" target="_blank" rel="noreferrer">OPRA</a>,
            Roon Labs' open database of headphone corrections · CC BY-SA 4.0</span>
        </div>
      {/if}
      {#if shown.input}
        <!-- No on-screen keyboard on the panel: a keyboard on the player, or
             the phone's touchpad, types here (ADR-0121). -->
        <input class="field" type="text" bind:value={draft} maxlength="40" autocomplete="off"
               spellcheck="false" aria-label="Name"
               onkeydown={(event) => event.key === 'Enter' && confirm()} />
        {#if !phone}
          <div class="sheet__hint">Type with a keyboard on the player, or from the phone’s touchpad.</div>
        {/if}
      {/if}
      {#if error}<div class="sheet__error">{error}</div>{/if}
      <div class="sheet__actions">
        {#if !shown.single}
          <button type="button" class="sbtn" data-dpad-back onclick={closeSheet}>{shown.pick ? 'Close' : 'Cancel'}</button>
        {/if}
        {#if !shown.pick}
          <button type="button" class="sbtn sbtn--confirm" class:sbtn--danger={shown.danger}
                  class:is-dim={shown.search && !picked}
                  onclick={() => (shown.single ? closeSheet() : confirm())}>{shown.confirm}</button>
        {/if}
      </div>
    </div>
  {/if}
</div>

<style>
  .eq {
    position: absolute;
    inset: 0;
    z-index: 30;
    overflow: hidden;
    background: var(--bg-base);
    color: var(--ink);
    -webkit-tap-highlight-color: transparent;
  }
  /* On the phone, under the mini player (its scrim 19, its sheet 20), which
     stays over every page (ADR-0101). */
  .eq--phone {
    z-index: 18;
  }
  .eq--flat {
    background: var(--bg-panel);
  }
  .weave {
    position: absolute;
    inset: -90px;
    background: repeating-linear-gradient(var(--weave-angle), var(--bg-weave-a) 0 48px, var(--bg-weave-b) 48px 96px);
    filter: blur(70px);
    transform: scale(1.14);
  }
  .ground--bar {
    position: absolute;
    inset: 0;
    background: var(--c-weave-m);
  }
  .veil {
    position: absolute;
    inset: 0;
    background: var(--cover-veil-deep);
  }
  .veil--bar {
    background: var(--cover-veil-strong);
  }
  .frame {
    position: relative;
    height: 100%;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  .frame--bar {
    flex-direction: row;
  }
  .none {
    padding: 40px 36px;
    font-size: 19px;
    color: var(--ink-muted);
  }

  /* -- the head -- */
  .top {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 18px;
    padding: 0 36px;
    min-height: 92px;
    border-bottom: 1px solid var(--c-ink-09);
  }
  .top--phone {
    gap: 16px;
    padding: 14px 18px;
    min-height: 78px;
  }
  .top__text {
    flex: 1;
    min-width: 0;
  }
  .title {
    font-size: 25px;
    font-weight: 700;
    letter-spacing: -0.01em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .title--phone {
    font-size: 23px;
  }
  .title--bar {
    font-size: 26px;
    margin-top: 8px;
    line-height: 1.15;
  }
  .crumb {
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.06em;
    color: var(--ink-quiet);
    margin-top: 4px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .crumb--bar {
    font-size: 15px;
    margin-top: 0;
  }
  .back,
  .home {
    width: 56px;
    height: 56px;
    border-radius: 50%;
    flex-shrink: 0;
    border: 0;
    padding: 0;
    background: var(--ink-fill);
    display: flex;
    align-items: center;
    justify-content: center;
    color: inherit;
  }
  .back span {
    width: 13px;
    height: 13px;
    border-left: 3px solid var(--ink);
    border-bottom: 3px solid var(--ink);
    transform: rotate(45deg);
    margin-left: 10px;
  }
  .back--bar,
  .home {
    width: 60px;
    height: 60px;
  }
  .back--bar span {
    width: 14px;
    height: 14px;
    margin-left: 11px;
  }
  .grid {
    width: 22px;
    height: 22px;
    display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 1fr 1fr;
    gap: 3.5px;
  }
  .grid i {
    border-radius: 2px;
    background: var(--c-ink-85);
  }
  .back:active,
  .home:active,
  .is-pressed {
    transform: scale(0.95);
  }

  .power {
    display: flex;
    align-items: center;
    gap: 16px;
    height: 58px;
    padding: 0 14px 0 20px;
    border-radius: var(--r-15);
    background: var(--c-white-05);
    border: 1px solid var(--ink-line);
    color: inherit;
    flex-shrink: 0;
  }
  .power--bar {
    gap: 12px;
    height: 60px;
    padding: 0 12px 0 16px;
  }
  .power__state {
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    white-space: nowrap;
    color: var(--ink-muted);
  }
  .power--bar .power__state {
    flex: 1;
    min-width: 0;
    text-align: left;
    font-size: 15px;
  }
  .power__state.is-on {
    color: var(--accent-lms);
  }
  .switch {
    width: 60px;
    height: 34px;
    border-radius: var(--r-17);
    flex-shrink: 0;
    position: relative;
    box-sizing: border-box;
    display: block;
    background: var(--c-ink-08);
    border: 1px solid var(--c-ink-16);
    transition: background 140ms ease;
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

  /* -- the panel's body -- */
  .body {
    flex: 1;
    min-height: 0;
    display: flex;
    gap: 24px;
    padding: 22px 36px 26px;
  }
  .list {
    width: 300px;
    flex-shrink: 0;
    overflow-y: auto;
    scrollbar-width: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
    transition: opacity 160ms ease;
  }
  .list::-webkit-scrollbar {
    display: none;
  }
  .is-off {
    opacity: 0.4;
    pointer-events: none;
  }
  .card.is-dsd,
  .rowsbox.is-dsd {
    opacity: 0.5;
  }
  .head {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 14px 2px 6px;
    flex-shrink: 0;
  }
  .head__dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    flex-shrink: 0;
    background: var(--accent-lms);
  }
  .head__text {
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--accent-lms);
    flex-shrink: 0;
    white-space: nowrap;
  }
  .head__rule {
    flex: 1;
    height: 1px;
    background: var(--ink-line);
  }
  .item {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 14px;
    min-height: 56px;
    padding: 0 16px;
    border-radius: var(--r-14);
    box-sizing: border-box;
    background: var(--c-white-04);
    border: 1px solid var(--ink-line);
    color: var(--ink-body);
    text-align: left;
    font: inherit;
  }
  .item.is-sel {
    background: var(--c-lms-14);
    border-color: var(--c-lms-40);
    color: var(--ink);
  }
  .ring {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    flex-shrink: 0;
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    border: 2px solid var(--c-ink-30);
  }
  .ring span {
    width: 11px;
    height: 11px;
    border-radius: 50%;
    background: var(--accent-lms);
    display: none;
  }
  .item.is-sel .ring {
    border-color: var(--accent-lms);
  }
  .item.is-sel .ring span {
    display: block;
  }
  .item__name {
    flex: 1;
    min-width: 0;
    font-size: 17px;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .item__meta {
    flex-shrink: 0;
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    white-space: nowrap;
    color: var(--accent-warn);
  }
  /* ADR-0197: a setting's kind, and the way to a headphone profile. */
  .item__kind {
    flex-shrink: 0;
    font-family: var(--font-mono);
    font-size: 11.5px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    white-space: nowrap;
    color: var(--ink-quiet);
  }
  .item--add {
    border-style: dashed;
    border-color: var(--c-ink-28);
    background: transparent;
    color: var(--ink-strong);
  }
  .item__plus {
    width: 22px;
    flex-shrink: 0;
    text-align: center;
    font-size: 24px;
    font-weight: 400;
    color: var(--accent-lms);
  }
  .found {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    scrollbar-width: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .found__item {
    min-height: 64px;
  }
  .found__text {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .found__by {
    font-family: var(--font-mono);
    font-size: 12.5px;
    color: var(--ink-quiet);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .found__none {
    font-size: 15px;
    color: var(--ink-muted);
    padding: 8px 2px;
  }
  .opra {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 13px;
    line-height: 1.4;
    color: var(--ink-quiet);
  }
  .opra a {
    color: var(--accent-lms);
  }
  .opra__logo {
    width: 64px;
    height: auto;
    flex-shrink: 0;
  }
  .pnote--free {
    margin-top: 4px;
    border-top: 0;
  }
  .btn--phone-extra {
    height: 44px;
    padding: 0 18px;
    border-radius: var(--r-md);
    font-size: 15px;
  }
  .btn--phone-extra.is-off {
    opacity: 0.4;
    pointer-events: none;
  }
  .item__dot {
    flex-shrink: 0;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--accent-warn);
  }

  .right {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .card {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    border-radius: var(--r-xl);
    background: var(--c-white-05);
    border: 1px solid var(--ink-line);
    padding: 20px 24px 14px;
    box-sizing: border-box;
    transition: opacity 160ms ease;
  }
  .namerow {
    display: flex;
    align-items: baseline;
    gap: 14px;
    flex-shrink: 0;
    min-width: 0;
  }
  .selname {
    font-size: 26px;
    font-weight: 700;
    letter-spacing: -0.01em;
    white-space: nowrap;
  }
  .selmeta {
    flex: 1 1 auto;
    min-width: 0;
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.06em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--ink-quiet);
  }
  .is-amber {
    color: var(--accent-warn) !important;
  }
  .foot {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 58px;
  }
  .foot__note {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 14px;
  }
  .foot__text {
    flex: 1;
    min-width: 0;
    font-size: 15px;
    line-height: 1.4;
    color: var(--c-ink-78);
    text-wrap: pretty;
  }
  .badge {
    flex-shrink: 0;
    min-width: 64px;
    height: 36px;
    padding: 0 10px;
    border-radius: var(--r-10);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-mono);
    font-size: 15px;
    font-weight: 600;
    white-space: nowrap;
    background: var(--ink-fill);
    border: 1px solid var(--c-ink-14);
    color: var(--ink);
  }
  .badge--amber {
    background: var(--c-warn-14);
    border-color: var(--c-warn-40);
    color: var(--accent-warn);
  }
  .badge--phone {
    min-width: 54px;
    height: 30px;
    padding: 0 8px;
    border-radius: var(--r-9);
    font-size: 13px;
  }
  .actions {
    display: flex;
    gap: 10px;
    flex-shrink: 0;
  }
  .btn {
    height: 58px;
    padding: 0 24px;
    border-radius: var(--r-15);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    font: inherit;
    font-size: 17px;
    font-weight: 600;
    white-space: nowrap;
    background: var(--ink-fill);
    border: 1px solid var(--c-ink-14);
    color: var(--ink);
  }
  .btn:active,
  .sbtn:active,
  .item:active {
    transform: scale(0.95);
  }
  .btn--primary {
    background: var(--c-lms-16);
    border-color: var(--c-lms-40);
    color: var(--accent-lms);
    font-weight: 700;
  }
  .btn--danger {
    background: var(--c-warn-14);
    border-color: var(--c-warn-40);
    color: var(--accent-warn);
  }
  .btn.is-dim {
    opacity: 0.5;
  }

  /* -- the bars -- */
  .side {
    width: 220px;
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 28px 24px 24px;
    box-sizing: border-box;
    border-right: 1px solid var(--c-ink-09);
  }
  .side__buttons {
    display: flex;
    gap: 10px;
  }
  .side__rest {
    flex: 1;
  }
  .list--bar {
    width: clamp(250px, 18%, 340px);
    padding: 12px 20px 24px 24px;
    box-sizing: border-box;
    border-right: 1px solid var(--c-ink-09);
    -webkit-mask-image: linear-gradient(180deg, #000 82%, transparent 100%);
    mask-image: linear-gradient(180deg, #000 82%, transparent 100%);
  }
  .list--bar .head {
    padding: 12px 2px 6px;
  }
  .list--bar .item__name {
    font-size: 18px;
  }
  .content {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 22px 32px 22px 24px;
    box-sizing: border-box;
  }
  .content__top {
    display: flex;
    align-items: center;
    gap: 20px;
    min-height: 60px;
    flex-shrink: 0;
  }
  .content__text {
    flex: 1;
    min-width: 0;
  }
  .eq--bar .selmeta {
    font-size: 15px;
  }
  .barnote {
    font-size: 16px;
    line-height: 1.3;
    margin-top: 4px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--ink-muted);
  }
  .eq--bar .btn {
    height: 60px;
    padding: 0 22px;
    font-size: 18px;
  }
  .card--bar {
    border-radius: var(--r-20);
    padding: 8px 18px;
  }

  /* -- the phone -- */
  .scroll {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    scrollbar-width: none;
    padding: 14px 16px calc(24px + env(safe-area-inset-bottom, 0px));
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .scroll::-webkit-scrollbar {
    display: none;
  }
  .pcard {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 18px;
    border-radius: var(--r-15);
    padding: 14px 20px;
    box-sizing: border-box;
    background: var(--c-white-05);
    border: 1px solid var(--ink-line);
    color: inherit;
    text-align: left;
    font: inherit;
  }
  .pcard--setting {
    min-height: 78px;
  }
  .pcard__text {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .pcard__title {
    font-size: 18px;
    font-weight: 600;
  }
  .pcard__note {
    font-size: 14px;
    line-height: 1.36;
    color: var(--ink-quiet);
    margin-top: 5px;
    text-wrap: pretty;
  }
  .pcard__value {
    font-family: var(--font-mono);
    font-size: 15px;
    flex-shrink: 0;
    color: var(--ink-strong);
  }
  .chev {
    width: 11px;
    height: 11px;
    border-right: 2.5px solid var(--c-ink-42);
    border-top: 2.5px solid var(--c-ink-42);
    transform: rotate(45deg);
    flex-shrink: 0;
  }
  .phone-actions .actions {
    flex-wrap: wrap;
    gap: 8px;
    padding: 4px 0 6px;
  }
  .phone-actions .btn {
    height: 44px;
    padding: 0 18px;
    border-radius: var(--r-md);
    font-size: 15px;
  }
  .card--phone {
    flex: none;
    border-radius: var(--r-18);
    padding: 14px 14px 10px;
  }
  .pnote {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    margin-top: 12px;
    padding-top: 12px;
    border-top: 1px solid var(--c-ink-08);
  }
  .pnote__text {
    flex: 1;
    min-width: 0;
    font-size: 14px;
    line-height: 1.4;
    color: var(--c-ink-78);
    text-wrap: pretty;
    padding-top: 5px;
  }
  .bandshead {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px 2px 4px;
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  .bandshead__range {
    letter-spacing: 0.1em;
    text-transform: none;
    white-space: nowrap;
  }

  /* -- sheets -- */
  .scrim {
    position: absolute;
    inset: 0;
    z-index: 40;
    background: var(--bg-scrim);
  }
  .sheet {
    position: absolute;
    z-index: 41;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: calc(100% - 44px);
    max-width: 560px;
    max-height: calc(100% - 24px);
    background: var(--bg-panel);
    border: 1px solid var(--c-ink-14);
    border-radius: var(--r-xl);
    box-shadow: 0 30px 70px var(--c-black-50);
    box-sizing: border-box;
    padding: 26px;
    display: flex;
    flex-direction: column;
    gap: 18px;
  }
  .sheet__title {
    font-size: 22px;
    font-weight: 700;
    text-wrap: pretty;
  }
  .sheet__note {
    font-size: 15px;
    line-height: 1.4;
    color: var(--ink-quiet);
    margin-top: 8px;
    text-wrap: pretty;
  }
  .sheet__list {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    scrollbar-width: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .sheet__list .head {
    padding: 12px 2px 6px;
  }
  .sheet__list .head__text {
    font-size: 12px;
  }
  .sheet__list .item {
    gap: 16px;
    padding: 0 18px;
  }
  .field {
    flex-shrink: 0;
    width: 100%;
    box-sizing: border-box;
    height: 62px;
    border-radius: var(--r-14);
    background: var(--c-dark-080c10-60);
    border: 1px solid var(--c-lms-45);
    padding: 0 18px;
    font-family: var(--font-mono);
    font-size: 17px;
    color: var(--ink);
    outline: none;
    user-select: text;
  }
  .field:focus {
    border-color: var(--accent-lms);
  }
  .sheet__hint {
    flex-shrink: 0;
    font-family: var(--font-mono);
    font-size: 13px;
    line-height: 1.5;
    letter-spacing: 0.02em;
    color: var(--ink-quiet);
    margin-top: -8px;
    text-wrap: pretty;
  }
  .sheet__error,
  .toast {
    font-size: 15px;
    line-height: 1.4;
    color: var(--accent-warn);
  }
  .toast {
    position: absolute;
    z-index: 35;
    left: 50%;
    bottom: 28px;
    transform: translateX(-50%);
    background: var(--c-dark-16232c-97);
    border: 1px solid var(--c-warn-40);
    border-radius: var(--r-14);
    padding: 14px 22px;
    max-width: calc(100% - 48px);
  }
  .sheet__actions {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .sbtn {
    flex: 1;
    height: 58px;
    border-radius: var(--r-15);
    background: var(--ink-fill);
    border: 1px solid var(--c-ink-14);
    font: inherit;
    font-size: 17px;
    font-weight: 600;
    color: var(--ink);
  }
  .sbtn--confirm {
    font-weight: 700;
    background: var(--c-lms-16);
    border-color: var(--c-lms-40);
    color: var(--accent-lms);
  }
  .sbtn--danger {
    background: var(--c-warn-20);
    border-color: var(--c-warn-50);
    color: var(--accent-warn);
  }
</style>
