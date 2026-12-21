<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  ADR-0164: the phone's remote (design/source/21). The player picker and the
  Remote · Radio · Settings switch on top (ADR-0180, design/source/31 11a);
  under them the three pages side by side, sliding a page at a time: Remote -
  with a screen, now playing, the touch area, the quick actions and the
  volume row; without one, a large cover, a seek bar and larger transport -
  internet radio's page, and Settings as it is, without the mini player; the
  last two mounted on their first visit. Over them the player menu and the
  EQ sheet. Behind both, inside the column, the panel's background: the
  weave, the blurred cover where there is one, the veil (D9). While Settings shows, the whole screen
  takes the modals' solid grey, as Settings does (George, 2026-10-27).

  For a player with a screen, the touchpad's socket (ADR-0121) is open while
  Remote shows: the trackpad and its strips go over it, and the panel says
  over it when its pointer or its ring is on a text field and when one has
  focus, so the phone's own keyboard can type there (D7, C5).
-->
<script>
  import { onMount, untrack } from 'svelte';
  import { onPlayersChanged } from '../../lib/group.svelte.js';
  import { active, metadata, sources } from '../../lib/state.js';
  import { settingValues, settingsDevice } from '../../lib/settings.js';
  import { openTouchpad } from '../../lib/touchpad.js';
  import Settings from '../Settings.svelte';
  import mark from '../../assets/gexis-mark.svg';
  import RemoteScreen from './RemoteScreen.svelte';
  import RemoteNoScreen from './RemoteNoScreen.svelte';
  import PlayerMenu from './PlayerMenu.svelte';
  import EqSheet from './EqSheet.svelte';
  import LoudnessSheet from './LoudnessSheet.svelte';
  import GroupSheet from './GroupSheet.svelte';
  import UndoConfirm from './UndoConfirm.svelte';
  import RadioPage from './radio/RadioPage.svelte';
  import AddStationSheet from './radio/AddStationSheet.svelte';
  import RadioMark from '../../lib/RadioMark.svelte';
  import { group } from '../../lib/group.svelte.js';
  import { said } from './commands.js';
  import { FILLED } from './icons.js';

  let { openRow = null, onrowopened = null } = $props();

  const hasScreen = $derived($settingValues.headless !== true);

  //: C4: the cover, here for the background too; one that fails to load is
  //: the pending glyph's, and no blur behind it.
  let failedArt = $state(null);
  const artwork = $derived($active && $metadata?.artwork && $metadata.artwork !== failedArt ? $metadata.artwork : null);

  // ── The pages ───────────────────────────────────────────────────────────
  let page = $state('remote');
  const PAGES = ['remote', 'radio', 'settings'];
  const pageAt = $derived(PAGES.indexOf(page));
  let settingsSeen = $state(false);
  let settingsRow = $state(null);
  //: Radio's page, mounted on its first visit; its segment tapped while it
  //: shows takes it back to its top.
  let radioSeen = $state(false);
  let radioHome = $state(0);
  let radioPage = $state(null);
  let adding = $state(false);
  function toRadio() {
    if (page === 'radio') radioHome += 1;
    radioSeen = true;
    eqOpen = false;
    loudOpen = false;
    groupOpen = false;
    menuOpen = false;
    stopTyping();
    page = 'radio';
  }
  function toSettings(row = null) {
    settingsSeen = true;
    settingsRow = row;
    eqOpen = false;
    loudOpen = false;
    groupOpen = false;
    menuOpen = false;
    stopTyping();
    page = 'settings';
  }
  //: A row asked for from outside (a new screen's *Choose*) opens Settings on it.
  $effect(() => {
    const row = openRow;
    if (row) untrack(() => toSettings(row));
  });

  // ── The player picker ───────────────────────────────────────────────────
  let menuOpen = $state(false);
  let me = $state(null);
  let others = $state([]);
  //: The last list, remembered on this phone (ADR-0136, George 2026-10-11),
  //: so the menu has its players at once and the fresh answer replaces them.
  const KEPT = 'gexis.players';
  //: `fresh` when the menu opens: the player asks the others again if what
  //: it has is a few seconds old (George, 2026-11-14: a group undone a
  //: minute before still showed). The kept list shows meanwhile.
  async function loadPlayers(fresh = false) {
    try {
      const response = await fetch(fresh ? '/players?fresh=1' : '/players');
      if (!response.ok) return;
      const body = await response.json();
      me = body.self;
      others = body.others ?? [];
      try {
        localStorage.setItem(KEPT, JSON.stringify({ self: me, others }));
      } catch {
        // Not kept: the next visit waits for the answer.
      }
    } catch {
      // No list: this player alone.
    }
  }
  onMount(() => {
    try {
      const kept = JSON.parse(localStorage.getItem(KEPT) ?? 'null');
      if (kept) {
        me = kept.self ?? null;
        others = kept.others ?? [];
      }
    } catch {
      // Nothing kept.
    }
    loadPlayers();
    // A group changed on another player: the list as it is now.
    return onPlayersChanged(() => loadPlayers());
  });
  const sourceName = $derived($sources?.[$active]?.name ?? $active);
  //: ADR-0166: a member whose leader is off says so (design/source/22).
  const here = $derived({
    name: $settingsDevice.name || me?.name || 'gexis',
    state: $group?.silent && !$active ? 'Grouped · silent'
      : said({ transport: $active ? $metadata?.transport : null, renderer: sourceName }),
  });
  function toggleMenu() {
    menuOpen = !menuOpen;
    if (menuOpen) loadPlayers(true);
  }

  // ── The pad ─────────────────────────────────────────────────────────────
  //: C8: the one last used on this phone, Trackpad the first time; with
  //: Phone touchpad off, the D-pad alone.
  const PAD_KEPT = 'gexis.remote.pad';
  const padAllowed = $derived($settingValues.phone_touchpad !== false);
  let chosenPad = $state(readPad());
  function readPad() {
    try {
      return localStorage.getItem(PAD_KEPT) === 'dpad' ? 'dpad' : 'touch';
    } catch {
      return 'touch';
    }
  }
  function choosePad(p) {
    chosenPad = p;
    try {
      localStorage.setItem(PAD_KEPT, p);
    } catch {
      // Kept for this visit only.
    }
  }
  const pad = $derived(padAllowed ? chosenPad : 'dpad');

  // ── The socket, and typing (C5) ─────────────────────────────────────────
  let socket = $state(null);
  //: What the panel said in advance: its pointer over a text field, its
  //: ring on one.
  let overField = false;
  let ringField = false;
  let typeEl = $state(null);
  let typed = '';
  $effect(() => {
    if (!(hasScreen && padAllowed && page === 'remote')) return;
    const s = openTouchpad((message) => {
      if (message.t === 'over') overField = !!message.field;
      else if (message.t === 'ring') ringField = !!message.field;
      else if (message.t === 'focus' && !message.field) stopTyping();
      // ADR-0157: a character the player's keyboard layout cannot type.
      else if (message.t === 'untyped') say('Some characters could not be typed on the player');
    });
    socket = s;
    return () => {
      s.close();
      socket = null;
      overField = false;
      ringField = false;
      stopTyping();
    };
  });

  //: **The keyboard opens inside the touch** that taps or sends OK (ADR-0121
  //: §4), the one moment a browser allows it.
  function beforeTap() {
    if (overField) keyboard();
  }
  function beforeOk() {
    if (ringField) keyboard();
  }
  function keyboard() {
    if (!typeEl) return;
    typeEl.value = '';
    typed = '';
    // Not scrolled to: its caret is taller than the field, and the browser
    // moved the whole remote up for it.
    typeEl.focus({ preventScroll: true });
  }
  function stopTyping() {
    typed = '';
    if (typeEl) {
      typeEl.value = '';
      typeEl.blur();
    }
  }
  /** What changed in the hidden field, sent as text and backspaces, so a
   *  keyboard's suggestions and corrections arrive as the panel needs them. */
  function typedInput() {
    const now = typeEl.value;
    let same = 0;
    while (same < typed.length && same < now.length && typed[same] === now[same]) same += 1;
    for (let i = same; i < typed.length; i += 1) socket?.send({ t: 'key', key: 'Backspace' });
    if (now.length > same) socket?.send({ t: 'text', text: now.slice(same) });
    typed = now;
  }
  function typedKey(event) {
    if (event.key === 'Enter') {
      event.preventDefault();
      socket?.send({ t: 'key', key: 'Enter' });
    }
  }

  // ── The EQ sheet, the group's, and what is said ─────────────────────────
  let eqOpen = $state(false);
  let loudOpen = $state(false);
  //: ADR-0166: the group volume sheet, and Undo group's question.
  let groupOpen = $state(false);
  let undoAsked = $state(false);
  $effect(() => {
    if (!$group) {
      groupOpen = false;
      undoAsked = false;
    }
  });
  function openMenu() {
    menuOpen = true;
    loadPlayers(true);
  }
  let told = $state(null);
  let toldTimer;
  function say(text) {
    told = text;
    clearTimeout(toldTimer);
    toldTimer = setTimeout(() => (told = null), 2500);
  }
</script>

<div class="remote">
  <div class="column">
    <div class="weave" aria-hidden="true"></div>
    {#if artwork}<img class="blur" src={artwork} alt="" aria-hidden="true" />{/if}
    <div class="veil" aria-hidden="true"></div>
    <div class="ground" class:is-on={page === 'settings'} aria-hidden="true"></div>

    <div class="top">
      <button class="picker" type="button" aria-label="Choose a player" aria-expanded={menuOpen} onclick={toggleMenu}>
        <img src={mark} alt="" />
        <span class="picker__text">
          <span class="picker__name">{here.name}</span>
          <span class="picker__state">{here.state}</span>
        </span>
        <svg class="picker__chev" class:is-open={menuOpen} viewBox="0 0 24 24" aria-hidden="true"><path d={FILLED.chevron} /></svg>
      </button>
      <div class="pages-switch">
        <span class="pages-switch__ind" class:is-radio={page === 'radio'} style:transform={`translateX(${pageAt * 56}px)`}></span>
        <button class="seg" class:is-on={page === 'remote'} type="button" aria-label="Remote" aria-pressed={page === 'remote'}
                onclick={() => { page = 'remote'; menuOpen = false; }}>
          <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
            <rect x="7" y="2.5" width="10" height="19" rx="3" /><circle cx="12" cy="8" r="2" /><path d="M10.5 14h3M10.5 17.5h3" />
          </svg>
        </button>
        <button class="seg seg--radio" class:is-on={page === 'radio'} type="button" aria-label="Radio" aria-pressed={page === 'radio'}
                onclick={toRadio}>
          <RadioMark size={22} ink="currentColor" />
        </button>
        <button class="seg" class:is-on={page === 'settings'} type="button" aria-label="Settings" aria-pressed={page === 'settings'}
                onclick={() => toSettings()}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d={FILLED.settings} fill="currentColor" /></svg>
        </button>
      </div>
    </div>

    <div class="pages">
      <div class="track" style:transform={`translateX(${(-100 * pageAt) / 3}%)`}>
        <div class="page page--remote" inert={page !== 'remote'}>
          {#if hasScreen}
            <RemoteScreen {artwork} onartfailed={(a) => (failedArt = a)} {pad} onpad={choosePad} padSwitch={padAllowed}
                          {socket} onok={beforeOk} ontap={beforeTap}
                          onsay={say} oneq={() => { eqOpen = true; stopTyping(); }}
                          ongroup={() => { groupOpen = true; stopTyping(); }} onmark={openMenu}
                          onroom={() => toSettings('room_correction')}
                          onloudness={() => { loudOpen = true; stopTyping(); }} />
          {:else}
            <RemoteNoScreen {artwork} onartfailed={(a) => (failedArt = a)} onsay={say} oneq={() => (eqOpen = true)}
                            ongroup={() => (groupOpen = true)} onmark={openMenu}
                            onroom={() => toSettings('room_correction')} onloudness={() => (loudOpen = true)} />
          {/if}
        </div>
        <div class="page page--radio" inert={page !== 'radio'}>
          {#if radioSeen}
            <RadioPage bind:this={radioPage} bind:adding {artwork} home={radioHome} onremote={() => (page = 'remote')}
                       onsay={say} />
          {/if}
        </div>
        <div class="page page--settings" inert={page !== 'settings'}>
          {#if settingsSeen}
            <Settings openRow={settingsRow} onrowopened={() => { settingsRow = null; onrowopened?.(); }} switcher={false} flat />
          {/if}
        </div>
      </div>
    </div>

    {#if told}<div class="told" role="status">{told}</div>{/if}

    <input
      class="type"
      bind:this={typeEl}
      type="text"
      autocomplete="off"
      autocorrect="off"
      spellcheck="false"
      aria-label="Text for the player's screen"
      oninput={typedInput}
      onkeydown={typedKey}
    />

    <PlayerMenu open={menuOpen} {me} {others} {here} onclose={() => (menuOpen = false)}
                onundo={() => (undoAsked = true)} onsay={say} />
    <EqSheet open={eqOpen} onclose={() => (eqOpen = false)} onedit={() => toSettings('equaliser')} />
    <LoudnessSheet open={loudOpen} onclose={() => (loudOpen = false)} onstart={() => toSettings('loudness_start')} />
    <GroupSheet open={groupOpen} onclose={() => (groupOpen = false)} onsay={say} />
    <UndoConfirm open={undoAsked} onclose={() => (undoAsked = false)} onsay={say} />
    {#if radioSeen}
      <AddStationSheet open={adding && page === 'radio'} player={here.name} onclose={() => radioPage?.addClosed()}
                       onadded={(s) => radioPage?.added(s)} onsay={say} />
    {/if}
  </div>
</div>

<style>
  .remote {
    position: fixed;
    inset: 0;
    overflow: hidden;
    background: var(--bg-base);
    font-family: var(--font-ui);
    color: var(--ink);
    -webkit-tap-highlight-color: transparent;
    user-select: none;
    -webkit-user-select: none;
  }
  .weave {
    position: absolute;
    inset: -90px;
    background: var(--remote-weave);
    filter: blur(70px);
    transform: scale(1.14);
    pointer-events: none;
  }
  .blur {
    position: absolute;
    inset: -120px;
    width: calc(100% + 240px);
    height: calc(100% + 240px);
    object-fit: cover;
    filter: blur(72px) saturate(1.7);
    transform: scale(1.12);
    pointer-events: none;
  }
  .veil {
    position: absolute;
    inset: 0;
    background: var(--remote-veil);
    pointer-events: none;
  }
  /* Fades in with the slide to Settings, under the top bar too. */
  .ground {
    position: absolute;
    inset: 0;
    background: var(--bg-panel);
    opacity: 0;
    transition: opacity var(--remote-page);
    pointer-events: none;
  }
  .ground.is-on {
    opacity: 1;
  }
  /* C10: the design's column, at most 412 px wide on a larger screen; a
     phone wider than the drawing is filled, so nothing leaves strips at its
     edges (George, 2026-10-27, on a 427 px phone). The background is the
     column's: on a laptop the screen beside it stays plain (George, the
     same day). */
  .column {
    position: relative;
    overflow: clip;
    height: 100%;
    max-width: var(--remote-max-width);
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    padding-top: env(safe-area-inset-top, 0px);
    padding-bottom: env(safe-area-inset-bottom, 0px);
    box-sizing: border-box;
  }
  @media (max-width: 480px) {
    .column {
      max-width: none;
    }
  }
  .top {
    position: relative;
    flex-shrink: 0;
    padding: 10px 16px 12px;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .picker {
    flex: 1;
    min-width: 0;
    height: 54px;
    border-radius: var(--r-lg);
    background: var(--c-white-04);
    border: 1px solid var(--ink-line);
    box-sizing: border-box;
    padding: 0 8px 0 10px;
    display: flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;
    color: inherit;
    font: inherit;
    text-align: left;
  }
  .picker:active {
    background: var(--c-white-07);
  }
  .picker img {
    width: 30px;
    height: 30px;
    display: block;
    flex-shrink: 0;
  }
  .picker__text {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .picker__name {
    font-size: 16px;
    font-weight: 700;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .picker__state {
    font-size: 12px;
    color: var(--ink-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .picker__chev {
    width: 22px;
    height: 22px;
    flex-shrink: 0;
    fill: var(--ink-muted);
    transition: transform 160ms ease;
  }
  .picker__chev.is-open {
    transform: rotate(180deg);
  }
  .pages-switch {
    position: relative;
    display: flex;
    height: 54px;
    padding: 3px;
    border-radius: var(--r-lg);
    box-sizing: border-box;
    /* As the quick actions, not the drawing's dark ground (George,
       2026-10-27). */
    background: var(--remote-button-ground);
    border: 1px solid var(--remote-button-line);
    flex-shrink: 0;
  }
  .pages-switch__ind {
    position: absolute;
    left: 3px;
    top: 3px;
    width: 56px;
    height: 46px;
    border-radius: var(--r-13);
    background: var(--remote-select);
    transition: transform var(--remote-slide), background-color var(--remote-slide);
    pointer-events: none;
  }
  /* Radio's segment takes the radio's accent (design/source/31 §6). */
  .pages-switch__ind.is-radio {
    background: rgba(var(--c-radio-rgb), 0.2);
  }
  .seg {
    position: relative;
    width: 56px;
    border: 0;
    padding: 0;
    background: none;
    display: grid;
    place-items: center;
    cursor: pointer;
    color: var(--ink-muted);
    transition: color 200ms ease;
  }
  .seg.is-on {
    color: var(--accent-lms);
  }
  .seg--radio.is-on {
    color: var(--accent-radio);
  }
  .seg svg {
    width: 22px;
    height: 22px;
  }
  .pages {
    position: relative;
    flex: 1;
    min-height: 0;
    overflow: hidden;
  }
  .track {
    position: absolute;
    left: 0;
    top: 0;
    width: 300%;
    height: 100%;
    display: flex;
    transition: transform var(--remote-page);
  }
  .page {
    position: relative;
    width: calc(100% / 3);
    height: 100%;
    overflow: hidden;
  }
  /* C10: shorter than its floors, Remote scrolls under the top bar. */
  .page--remote {
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-width: none;
  }
  .page--remote::-webkit-scrollbar {
    display: none;
  }
  /* Settings keeps its own text selection, for the fields typed into. */
  .page--settings {
    user-select: text;
    -webkit-user-select: text;
  }
  .told {
    position: absolute;
    left: 16px;
    right: 16px;
    bottom: calc(76px + env(safe-area-inset-bottom, 0px));
    padding: 10px 14px;
    border-radius: var(--r-md);
    background: var(--bg-panel);
    border: 1px solid var(--c-ink-14);
    font-size: 14px;
    color: var(--accent-warn);
    /* Over the sheets too: Add by address's refusals are said here. */
    z-index: 60;
  }
  /* Focusable, so the phone's keyboard opens for it, and out of sight; at
     the top, where a keyboard coming up never covers it. */
  .type {
    position: absolute;
    left: 0;
    top: 0;
    width: 1px;
    height: 1px;
    opacity: 0;
    border: 0;
    padding: 0;
    font-size: 16px;
    pointer-events: none;
  }
</style>
