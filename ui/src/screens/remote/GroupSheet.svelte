<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  ADR-0166 D6, design/source/22 (*Phone: group volume*): built as the EQ
  sheet is. *Group volume*, the sub-line, the *All* slider - which moves
  every Variable member the same share of its own way from where they were
  when the drag began, and unmutes them - a rule, then each member's own
  row: a slider with its mute inside, the locked row for a Fixed one (its
  mute where the output has a control to silence), *Not reachable* for one
  that is off. The note under them names the Fixed members. A swipe down closes it, as the
  handle and the scrim do.
-->
<script>
  import { onDestroy } from 'svelte';
  import { FILLED } from './icons.js';
  import {
    LevelSender, alphabetical, dragStart, fixedNote, group, groupLevel, levelsSub, setGroupMute, setMemberMute,
    setMemberVolume, stepped,
  } from '../../lib/group.svelte.js';
  import { SheetPull } from './sheetPull.svelte.js';
  import { track } from '../group/panelSlider.js';

  let { open = false, onclose = () => {}, onsay = () => {} } = $props();

  const g = $derived($group);
  const sheet = new SheetPull(() => onclose());
  const told = (error) => onsay(`Not changed: ${error.message}`);

  //: A slider let go keeps the finger's levels for SETTLE_MS, as the
  //: panel's do: the core's answer arrives through every member's /state,
  //: and the knob would jump back to the old levels first.
  const SETTLE_MS = 1500;
  const timers = {};
  function settleLater(key, clear) {
    clearTimeout(timers[key]);
    timers[key] = setTimeout(clear, SETTLE_MS);
  }
  onDestroy(() => Object.values(timers).forEach(clearTimeout));

  // ── The *All* slider ───────────────────────────────────────────────────
  const allSender = new LevelSender(groupLevel, told);
  let allDrag = $state(null); // { from, target, el, up }
  const variable = $derived((g?.members ?? []).filter((m) => m.reachable && !m.fixed && m.volume != null));
  const allFixed = $derived(!!g && variable.length === 0);
  const allLevel = $derived(allDrag ? Math.round(allDrag.target) : (g?.level ?? 0));
  const allMuted = $derived(!allDrag && !!g?.muted);

  //: ADR-0198 F7: a tap or a drag along a bar sets its level, not a swipe
  //: that began on it - down is the sheet's, or the list's (panelSlider.js).
  const allTrack = track((percent, first) => {
    if (!g || allFixed) return;
    if (first) allDrag = { from: dragStart(g), target: percent, el: null };
    allDrag.target = percent;
    allSender.send(allDrag.target, allDrag.from);
  }, () => allUp());
  function allDown(event) {
    if (!g || allFixed) return;
    allTrack.down(event);
  }
  //: A scroll along it (lib/scrollSlide.js), 2 a step, held as a drag is.
  function allStep(step) {
    if (!g || allFixed) return;
    const from = allDrag?.up ? allDrag.from : dragStart(g);
    allDrag = { from, target: Math.max(0, Math.min(100, allLevel + step * 2)), el: null, up: true };
    allSender.send(allDrag.target, from);
    const drag = allDrag;
    settleLater('all', () => { if (allDrag === drag) allDrag = null; });
  }
  function allUp() {
    if (!allDrag) return;
    allDrag.up = true;
    const drag = allDrag;
    settleLater('all', () => { if (allDrag === drag) allDrag = null; });
  }

  // ── A member's own row ─────────────────────────────────────────────────
  const memberSender = new LevelSender(setMemberVolume, told);
  let memberDrag = $state(null); // { id, level, el, up }
  function levelOf(m) {
    if (memberDrag?.id === m.id) return memberDrag.level;
    if (allDrag && m.id in allDrag.from) return stepped(allDrag.from, allDrag.target)[m.id];
    return m.volume ?? 0;
  }
  //: The member whose bar the finger landed on.
  let touched = null;
  const memberTrack = track((percent, first) => {
    const m = touched;
    if (!m) return;
    if (first) {
      memberDrag = { id: m.id, level: percent, el: null };
      if (m.muted) setMemberMute(m.id, false).catch(told);
    }
    memberDrag.level = percent;
    memberSender.send(m.id, percent);
  }, () => memberUp());
  function memberDown(event, m) {
    touched = m;
    memberTrack.down(event);
  }
  function memberStep(m, step) {
    if (m.muted && memberDrag?.id !== m.id) setMemberMute(m.id, false).catch(told);
    memberDrag = { id: m.id, level: Math.max(0, Math.min(100, levelOf(m) + step * 2)), el: null, up: true };
    memberSender.send(m.id, memberDrag.level);
    const drag = memberDrag;
    settleLater('member', () => { if (memberDrag === drag) memberDrag = null; });
  }
  function memberUp() {
    if (!memberDrag) return;
    memberDrag.up = true;
    const drag = memberDrag;
    settleLater('member', () => { if (memberDrag === drag) memberDrag = null; });
  }
  function tagOf(m) {
    if (!m.reachable) return 'Off';
    if (m.leads && !g.silent) return 'Leads';
    if (m.fixed) return 'Fixed';
    return m.me ? 'This one' : '';
  }
</script>

<div class="scrim" class:is-open={open} role="presentation" onclick={onclose}></div>
<div class="sheet" class:is-open={open} class:is-pulled={sheet.pull !== null} role="dialog" aria-label="Group volume"
     aria-hidden={!open} inert={!open} style:transform={sheet.pull !== null ? `translateY(${sheet.pull}px)` : null}
     onpointerdown={sheet.grab} onpointermove={sheet.drag} onpointerup={(e) => sheet.release(e)}
     onpointercancel={(e) => sheet.release(e, true)} onclickcapture={sheet.notTapped}>
  <button class="handle" type="button" aria-label="Close" onclick={onclose}></button>
  {#if g}
    <div class="head">
      <div class="title">Group volume</div>
      <div class="sub">{levelsSub(g)}</div>
    </div>
    <div class="all">
      <span class="all__name">All</span>
      <div class="all__bar" role="slider" tabindex="0" aria-label="Group volume" aria-valuemin="0" aria-valuemax="100"
           aria-valuenow={allLevel} data-step="2" ondpadstep={(e) => allStep(e.detail.step)}
           onpointerdown={allDown} onpointermove={allTrack.move} onpointerup={allTrack.up}
           onpointercancel={allTrack.up}>
        <span class="fill" class:is-muted={allMuted} style:width={`${allFixed ? 0 : allLevel}%`}></span>
        <span class="value" class:is-dark={!allMuted && allLevel > 86}>{allFixed ? 'Fixed' : allMuted ? 'Off' : allLevel}</span>
      </div>
    </div>
    <div class="rule"></div>
    <div class="rows">
      {#each alphabetical(g.members) as m (m.id)}
        {@const level = levelOf(m)}
        {@const muted = m.muted && memberDrag?.id !== m.id && !(allDrag && m.id in allDrag.from)}
        <div class="member">
          <span class="who">
            <span class="who__name">{m.name}</span>
            <span class="who__tag" class:is-lead={m.leads && !g.silent}>{tagOf(m)}</span>
          </span>
          {#if !m.reachable}
            <span class="off">Not reachable</span>
          {:else if m.fixed}
            <div class="fixed" class:has-mute={m.fixed_mute !== null} aria-label="Fixed output">
              {#if m.fixed_mute !== null}
                <button class="mute mute--fixed" type="button" aria-label={m.fixed_mute ? 'Unmute' : 'Mute'}
                        aria-pressed={m.fixed_mute} onclick={() => setMemberMute(m.id, !m.fixed_mute).catch(told)}>
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path d={m.fixed_mute ? FILLED.muted : FILLED.speaker} /></svg>
                </button>
              {/if}
              <span class="lock" aria-hidden="true"><span class="lock__shackle"></span><span class="lock__body"></span></span>
              <span class="fixed__text">Fixed output</span>
            </div>
          {:else}
            <div class="bar" role="slider" tabindex="0" aria-label={`${m.name} volume`} aria-valuemin="0"
                 aria-valuemax="100" aria-valuenow={muted ? 0 : level} data-step="2"
                 ondpadstep={(e) => memberStep(m, e.detail.step)}
                 onpointerdown={(e) => memberDown(e, m)} onpointermove={memberTrack.move}
                 onpointerup={memberTrack.up} onpointercancel={memberTrack.up}>
              <span class="fill" class:is-muted={muted} style:width={`${level}%`}></span>
              <button class="mute" class:is-dark={!muted && level > 14} type="button" aria-label={muted ? 'Unmute' : 'Mute'}
                      aria-pressed={muted} onpointerdown={(e) => e.stopPropagation()}
                      onclick={() => setMemberMute(m.id, !m.muted).catch(told)}>
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d={muted ? FILLED.muted : FILLED.speaker} /></svg>
              </button>
              <span class="value" class:is-dark={!muted && level > 86}>{muted ? 'Off' : level}</span>
            </div>
          {/if}
        </div>
      {/each}
    </div>
    <div class="note">{fixedNote(g)}</div>
  {/if}
</div>

<style>
  .scrim {
    position: absolute;
    inset: 0;
    z-index: 52;
    background: var(--c-dark-04080a-55);
    opacity: 0;
    pointer-events: none;
    transition: opacity 260ms ease;
  }
  .scrim.is-open {
    opacity: 1;
    pointer-events: auto;
  }
  .sheet {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 53;
    max-height: calc(100% - 40px);
    box-sizing: border-box;
    background: var(--bg-panel);
    border-top: 1px solid var(--c-ink-16);
    border-radius: var(--r-card) var(--r-card) 0 0;
    padding: 10px 16px calc(22px + env(safe-area-inset-bottom, 0px));
    display: flex;
    flex-direction: column;
    gap: 12px;
    box-shadow: 0 -10px 32px var(--c-black-60);
    transform: translateY(calc(100% + 24px));
    transition: transform var(--remote-slide);
    /* Down is the sheet's, as on the EQ sheet; the rows scroll their own way. */
    touch-action: pan-x;
  }
  .sheet.is-open {
    transform: translateY(0);
  }
  .sheet.is-pulled {
    transition: none;
  }
  .handle {
    align-self: center;
    flex-shrink: 0;
    width: 52px;
    height: 20px;
    margin: -8px 0;
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
    position: relative;
  }
  .handle::after {
    content: '';
    position: absolute;
    left: 8px;
    top: 8px;
    width: 36px;
    height: 4px;
    border-radius: 2px;
    background: var(--c-ink-24);
  }
  .head {
    flex-shrink: 0;
  }
  .title {
    font-size: 19px;
    font-weight: 700;
  }
  .sub {
    font-family: var(--font-mono);
    font-size: 13px;
    letter-spacing: 0.06em;
    margin-top: 4px;
    color: var(--ink-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .all {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .all__name {
    width: 104px;
    flex-shrink: 0;
    font-size: 15px;
    font-weight: 700;
    color: var(--group-ink);
  }
  .all__bar,
  .bar {
    position: relative;
    flex: 1;
    min-width: 0;
    border-radius: var(--r-md);
    background: var(--remote-vol-ground);
    overflow: hidden;
    cursor: pointer;
    /* Down is the sheet's pull, from the pointer's moves (ADR-0198 F7). */
    touch-action: none;
    outline: none;
  }
  .all__bar {
    height: 44px;
    border: 1px solid var(--c-lms-35);
    box-sizing: border-box;
  }
  .bar {
    height: 36px;
    /* A member's: up and down is the list's (ADR-0198 F7). */
    touch-action: pan-y;
  }
  .fill {
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    background: var(--accent-lms);
  }
  .fill.is-muted {
    opacity: 0.35;
  }
  .value {
    position: absolute;
    right: 16px;
    top: 0;
    bottom: 0;
    display: flex;
    align-items: center;
    font-family: var(--font-mono);
    font-size: 16px;
    font-weight: 600;
    pointer-events: none;
    color: var(--ink);
  }
  .value.is-dark {
    color: var(--remote-vol-ink-on-fill);
  }
  .rule {
    flex-shrink: 0;
    height: 1px;
    background: var(--ink-line);
  }
  .rows {
    min-height: 0;
    overflow-y: auto;
    touch-action: pan-y;
    scrollbar-width: none;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .rows::-webkit-scrollbar {
    display: none;
  }
  .member {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 40px;
  }
  .who {
    width: 104px;
    flex-shrink: 0;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .who__name {
    font-size: 15px;
    font-weight: 700;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .who__tag {
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    white-space: nowrap;
    color: var(--ink-quiet);
  }
  .who__tag:empty {
    display: none;
  }
  .who__tag.is-lead {
    color: var(--group-ink);
  }
  .mute {
    position: absolute;
    left: 4px;
    top: 2px;
    width: 32px;
    height: 32px;
    border-radius: var(--r-10);
    border: 0;
    padding: 0;
    background: none;
    display: grid;
    place-items: center;
    cursor: pointer;
    color: var(--ink);
  }
  .mute.is-dark {
    color: var(--remote-vol-ink-on-fill);
  }
  .mute svg {
    width: 24px;
    height: 24px;
    fill: currentColor;
  }
  .fixed {
    position: relative;
    flex: 1;
    min-width: 0;
    height: 36px;
    border-radius: var(--r-md);
    background: var(--remote-fixed-ground);
    border: 1px solid var(--remote-touch-line);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 0 12px;
  }
  .fixed.has-mute {
    padding-left: 44px;
  }
  .mute--fixed {
    left: 3px;
    top: 1px;
  }
  .lock {
    position: relative;
    width: 14px;
    height: 16px;
    flex-shrink: 0;
    display: block;
  }
  .lock__shackle {
    position: absolute;
    left: 2px;
    top: 0;
    width: 10px;
    height: 8px;
    border: 2px solid var(--c-ink-70);
    border-bottom: none;
    border-radius: var(--r-5) var(--r-5) 0 0;
    box-sizing: border-box;
    display: block;
  }
  .lock__body {
    position: absolute;
    left: 0;
    bottom: 0;
    width: 14px;
    height: 9px;
    border-radius: 2.5px;
    background: var(--c-ink-70);
    display: block;
  }
  .fixed__text {
    flex: 1;
    min-width: 0;
    font-size: 14px;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .off {
    flex: 1;
    min-width: 0;
    height: 36px;
    border-radius: var(--r-md);
    border: 1px dashed var(--c-ink-16);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    padding: 0 14px;
    font-size: 14px;
    color: var(--ink-quiet);
  }
  .note {
    flex-shrink: 0;
    font-size: 14px;
    line-height: 1.4;
    color: var(--ink-quiet);
    text-wrap: pretty;
  }
</style>
