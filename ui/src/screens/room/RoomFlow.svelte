<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Room correction on the phone, from *Before* to *Keep it* (ADR-0175,
  ADR-0177; design/source/29 R05-R27 and design/source/30 §5; the flow George
  settled on 2026-11-04 and 2026-11-05). The run itself is the player's
  (`room.run`): this page shows its step and sends the buttons, so a page
  closed and opened again picks up where it is.

  The calibration is the owner's to give (decision 4 as changed, George
  2026-11-05): the 90° file from miniDSP's page, chosen here.
-->
<script>
  import { alignedLine, bandWord, BOTH, capitalised, chartSpan, checkRows, correctionGroups, correctionsHeading,
    correctionsWho, correctionTail, cutFreq, countWord, cutGain, dipRows, dips, giveCalibration, levelLine, MOVES,
    outputShort, POSITIONS, resultWords, ringBands, ringDb, ringWidth, runRoom, sideName, sides,
    worseLine, takenLine, asksAboutSpeakers, checkedWhen, keptFacts, workHead, workLead,
    workRows } from '../../lib/room.svelte.js';
  import RoomChart from './RoomChart.svelte';
  import RoomSeat from './RoomSeat.svelte';

  //: `full`: GET /room-correction; `onback`: to Settings · Audio; `onpage`:
  //: to the page (after Keep it, or Back from Before once measured);
  //: `want`: what Before starts - the measurement, or the speaker check on
  //: its own (ADR-0188).
  let { full, onback, onpage, flat = false, want = 'measure' } = $props();

  const MINIDSP = 'https://www.minidsp.com/products/acoustic-measurement/umik-1';
  const run = $derived(full?.run ?? null);
  const ended = $derived(full?.ended ?? null);
  let error = $state(null);
  let sending = $state(false);
  //: ADR-0192 D1: *Something has changed* chosen (the speakers checked
  //: first); *Nothing has changed* when the screen opens.
  let changed = $state(false);
  let ch = $state('L');
  let reading = $state(false);
  //: A file refused (the design's *Choose another file* rows): which way.
  let refused = $state(null);
  let fileInput = $state(null);

  //: The page opened onto a run already going (the design's R18).
  let resumed = $state(false);
  let firstStep = $state(undefined);
  $effect(() => {
    const step = run ? `${run.step}:${run.position}:${run.checking}` : null;
    if (firstStep === undefined) {
      firstStep = step;
      resumed = !!run && run.step !== 'place';
    } else if (step !== firstStep) {
      resumed = false;
    }
  });

  //: Which screen: the run's step, or how it ended, or Before.
  const screenName = $derived.by(() => {
    if (run) {
      if (run.step === 'countdown') return 'move';
      if (run.step === 'move' && run.checking) return 'move';
      return run.step;
    }
    if (ended && (ended.how === 'cancelled' || ended.how === 'failed')) return 'cancelled';
    return 'before';
  });
  const inRun = $derived(!!run);
  const counting = $derived(run?.step === 'countdown');
  const n = $derived(run?.position ?? 1);
  const checking = $derived(!!run?.checking);
  //: ADR-0187: the speaker check's screens, before any measuring.
  const setup = $derived(!!run?.setup);
  //: ADR-0188: the speaker check on its own - three steps, ending on
  //: Keep; `stale`: what it found leaves the kept measurement behind.
  const alone = $derived(run ? run.mode === 'speakers' : ended ? ended.mode === 'speakers' : want === 'speakers');
  const stale = $derived(!!run?.stale);
  const unread = $derived(screenName === 'ready' && run?.distance_cm == null);
  const kept = $derived(full?.measured ?? null);
  const pending = $derived(full?.pending ?? null);
  const speaker = $derived(pending?.chart?.speakers?.[ch] ?? null);
  const freqs = $derived(pending?.chart?.freqs ?? []);
  const span = $derived(chartSpan(pending?.chart));
  //: How many positions this run measures (an older core says nothing: five).
  const count = $derived(run?.positions ?? (run ? 5 : POSITIONS));
  const tooQuiet = $derived(run?.step === 'level' && run.too_quiet);
  //: ADR-0192 D1, C1: Before asks whether the speakers changed since
  //: their last check; a run measured with them as kept counts four steps.
  const asks = $derived(!alone && !inRun && asksAboutSpeakers(full?.speakers));
  const keptRun = $derived(!!run?.kept);
  //: ADR-0187 D12 (George, 2026-11-25): short of the aim, it asks.
  const short = $derived(run?.step === 'level' && !!run.short);

  // ---- the buttons ---------------------------------------------------------------

  async function send(action, extra = {}) {
    if (sending) return;
    sending = true;
    error = null;
    try {
      await runRoom(action, extra);
    } catch (e) {
      error = e.message;
    } finally {
      sending = false;
    }
  }
  async function finish(action) {
    await send(action);
  }
  //: *Done* tells the player the end has been shown - always sent, even
  //: with the last button's request still in flight.
  async function sayDone() {
    try {
      await runRoom('done');
    } catch {
      // Nothing to show: the end stays until another page says it.
    }
  }
  async function doneAndLeave(toPage) {
    await sayDone();
    if (toPage) onpage?.();
    else onback?.();
  }
  //: How a run that has ended takes this page: kept, discarded or nothing to
  //: cut, to the page (ADR-0189 C1: there never measured too); cancelled,
  //: its own screen. An end
  //: this page did not see happen (the page opened after it) is cleared
  //: quietly, and Before shows.
  let sawRun = $state(false);
  let handled = $state(null);
  $effect(() => {
    if (run) sawRun = true;
  });
  $effect(() => {
    const how = ended?.how;
    if (!how || handled === how || run) return;
    handled = how;
    if (how !== 'kept' && how !== 'discarded' && how !== 'done') return;
    if (!sawRun) sayDone();
    else doneAndLeave(true);
  });

  async function pick(event) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = '';
    if (!file) return;
    reading = true;
    error = null;
    refused = null;
    try {
      await giveCalibration(await file.text(), file.name);
    } catch (e) {
      // The core's sentence, sorted into the design's three refusals.
      const said = e.message ?? '';
      refused = /0°/.test(said) ? 'zero' : /which microphone|serial/i.test(said) ? 'noserial'
        : /calibration file/i.test(said) ? 'bad' : null;
      if (!refused) error = said;
    } finally {
      reading = false;
    }
  }

  // ---- Before ---------------------------------------------------------------------

  const mic = $derived(full?.microphone ?? { state: 'absent', calibration: null });
  const cal = $derived(mic.calibration);
  const why = $derived(full?.why_not ?? null);
  const checks = $derived.by(() => {
    const out = [];
    if (mic.state === 'absent') {
      out.push({ kind: 'warn', name: 'Plug in the UMIK-1', sub: "Into one of the player's USB ports. It is found by itself." });
    } else if (mic.state === 'other') {
      out.push({ kind: 'warn', name: 'This microphone is not supported yet', sub: 'Room correction measures with the miniDSP UMIK-1 for now.' });
    } else {
      out.push({ kind: 'ok', name: 'Microphone', sub: cal ? `miniDSP UMIK-1 · ${cal.serial}` : 'miniDSP UMIK-1' });
    }
    if (mic.state !== 'found') {
      out.push({ kind: 'wait', name: 'Calibration', sub: 'Its file from miniDSP, once the microphone is found' });
    } else if (reading) {
      out.push({ kind: 'busy', name: 'Calibration', sub: 'Reading the file…' });
    } else if (refused) {
      const [name, sub] = {
        bad: ['This is not a calibration file', "Choose the 90° file downloaded from miniDSP's page."],
        zero: ['This is the 0° file', 'Choose the 90° one: the microphone points at the ceiling.'],
        noserial: ['No serial in this file', "Choose the file miniDSP gives for your microphone's serial."],
      }[refused];
      out.push({ kind: 'warn', name, sub, again: true });
    } else if (!cal) {
      out.push({ kind: 'warn', name: 'Its calibration file', sub: "Get the 90° file for this microphone from miniDSP's page, then choose it here.", give: true });
    } else if (cal.again) {
      // Kept by Phase 29 to 2 kHz only (George, 2026-11-08).
      out.push({ kind: 'warn', name: 'Choose its file again', sub: 'Needed now for the full range.', give: true });
    } else {
      out.push({ kind: 'ok', name: 'Calibration', sub: `From miniDSP for ${cal.serial} · ${cal.angle}°`, another: true });
    }
    const playing = full?.playing;
    if (why === 'grouped') {
      out.push({ kind: 'warn', name: 'In a group', sub: 'Leave the group to measure the room.' });
    } else if (why === 'busy') {
      out.push({ kind: 'warn', name: 'An update is installing', sub: 'Measure once it has finished.' });
    } else {
      // George, 2026-11-23: about 20 minutes, the check and the moves
      // included (Finding 159's run, without the together sweeps); the
      // check alone about two (ADR-0188 D1).
      // ADR-0192 C3: about 18 without the speaker check (Finding 166).
      const long = alone ? 'About two minutes' : asks && !changed ? 'About 18 minutes' : 'About 20 minutes';
      out.push({ kind: 'wait', name: 'A quiet room',
        sub: playing?.dsd ? `${long}. DSD is playing: it stops when you start.`
          : playing?.source ? `${long}. ${playing.source} is playing: it stops when you start.`
            : `${long}, music stops` });
    }
    return out;
  });

  // ---- each screen's words -------------------------------------------------------

  const moveText = (k) => (setup
    ? `${MOVES[k]}, still pointing at the ceiling.${k === 2 ? ' From there the left speaker should sound nearer.' : ''} Step back, then tap Check here.`
    : `${MOVES[k]}, still pointing at the ceiling. Step back, then tap Measure here.`);
  //: The correction for the speaker shown.
  const groups = $derived(correctionGroups(speaker));
  const resultPair = $derived(resultWords({ speaker, expectedMark: screenName === 'result' && !!run?.expected }));
  const worse = $derived(screenName === 'result' && !run?.expected && pending?.worse?.length ? worseLine(pending.worse) : '');
  const taken = $derived(screenName === 'result' && !run?.expected ? takenLine(pending?.taken) : '');
  //: ADR-0185 C2: more than 1 ms apart (`far_cm`).
  const farHead = $derived.by(() => {
    const d = run?.distance_cm ?? 0;
    return [`The ${d > 0 ? 'right' : 'left'} speaker is ${Math.round(Math.abs(d))} cm further away`,
      `The correction delays the ${d > 0 ? 'left' : 'right'} one so both reach your seat together. But more than ${run?.far_cm ?? 34} cm usually means a speaker or the seat is out of place: move it and check again, or ${alone ? 'carry on' : 'measure anyway'}.`];
  });
  //: ADR-0187 D1 (the screens George chose, 2026-11-23): what the speaker
  //: check found wrong, and what to do - the check runs again from there.
  const found = {
    polarity: ['One speaker is wired the other way round',
      'Its + and − are swapped compared with the other speaker, which thins the bass and blurs the centre.',
      'Turn the amplifier off, swap the two wires at one speaker, then check again.'],
    swapped: ['Left and right look swapped',
      'From position 2, to the left of your head, the right speaker sounded nearer: the left channel plays from the right speaker.',
      'Swap the two speaker cables at the amplifier, then check again. If the microphone went to the right of your head instead, just check again.'],
  };
  //: The speaker check's line above the heading, where the positions'
  //: tracker is while measuring.
  const checkLabel = $derived(!setup ? '' : screenName === 'ready' ? 'Speaker check · done'
    : screenName === 'timing' && n === 1 ? 'Speaker check · at your head'
      : (screenName === 'timing' || screenName === 'move') && n === 2 ? 'Speaker check · left and right' : 'Speaker check');
  const amber = $derived(tooQuiet || short || ['far', 'polarity', 'swapped'].includes(screenName));
  const head = $derived.by(() => {
    switch (screenName) {
      case 'before': return alone
        ? ['Check your speakers', "Short whistles from each speaker, heard with the microphone at your head and then to its left: how far each is, whether they are wired the same way and how loud each is. The nearer is delayed and the louder turned down, with room correction on or off."]
        : ['Correct what your room adds to the sound', "The player plays sweeps through your speakers and listens with a measurement microphone at your seat. It cuts the peaks your room adds to the bass, and above the bass evens out the room's broad bumps and dips by 3 dB at most, so your speakers keep their own balance."];
      case 'place': return ['Put the microphone where your head is', ''];
      case 'level': return tooQuiet
        ? [`Only ${run.level_db ?? '—'} dB at the seat`, "At the player's maximum level. Turn the amplifier up a little and try again."]
        : short ? [`Only ${run.level_db ?? '—'} dB at the seat`,
          `At the player's maximum level, short of the ${run.aim_db ?? 60}\u00a0dB aimed for. Turn the amplifier up a little and try again, or carry on at this level: the room's noise then weighs more in the measurement.`]
        : ['Finding the level', run.aim_db == null ? 'Listening to the room first.'
          : `Soft noise, getting louder until the microphone hears about ${run.aim_db} dB.`];
      case 'timing': return [setup ? (n === 1 ? 'Checking your speakers' : 'Left and right') : `Position ${n} of ${count}`, ''];
      case 'far': return farHead;
      case 'polarity':
      case 'swapped': return found[screenName].slice(0, 2);
      case 'ready': return ['Your speakers are ready', ''];
      case 'measure': return [`Position ${n} of ${count}`, ''];
      case 'move': return [setup && n === 1 ? 'Back to your head' : stays ? 'Position 1, where your head is'
        : n === 1 && (checking || done.length === 0) ? 'Move it back to position 1' : `Move it to position ${n}`, ''];
      case 'working': return [workHead(checking), workLead(checking)];
      case 'correction': return [correctionsHeading(groups[0].rows.length, groups[1].rows.length), ''];
      case 'nothing': return ['Nothing to correct', ''];
      case 'checking': return [`Checking at position ${n}`, ''];
      case 'result': return resultPair;
      case 'cancelled': return [alone ? 'Check cancelled' : 'Measuring cancelled', 'Nothing changed: the output is as it was. Music can play again.'];
      default: return ['', ''];
    }
  });
  const crumb = $derived(alone && ['place', 'level', 'timing', 'far', 'polarity', 'swapped', 'ready', 'move'].includes(screenName)
    ? (screenName === 'place' ? 'Step 1 of 3' : screenName === 'level' ? 'Step 2 of 3' : 'Step 3 of 3') : keptRun ? {
    // ADR-0192 C2: the speakers as kept - the microphone, the level, the
    // positions, the result.
    place: 'Step 1 of 4', level: 'Step 2 of 4', measure: checking ? 'Checking' : 'Step 3 of 4',
    move: checking ? 'Checking' : 'Step 3 of 4', working: checking ? 'Checking' : 'Step 4 of 4',
    correction: 'Step 4 of 4', nothing: 'Step 4 of 4', checking: 'Checking', result: 'Step 4 of 4',
  }[screenName] ?? '' : {
    before: `Settings · Audio · ${outputShort(full?.output)}`, cancelled: `Settings · Audio · ${outputShort(full?.output)}`,
    place: 'Step 1 of 5', level: 'Step 2 of 5', timing: 'Step 3 of 5', far: 'Step 3 of 5', polarity: 'Step 3 of 5',
    swapped: 'Step 3 of 5', ready: 'Step 3 of 5',
    measure: checking ? 'Checking' : 'Step 4 of 5',
    move: checking ? 'Checking' : setup ? 'Step 3 of 5' : 'Step 4 of 5', correction: 'Step 5 of 5', nothing: 'Step 5 of 5',
    checking: 'Checking', result: 'Step 5 of 5', working: checking ? 'Checking' : 'Step 5 of 5',
  }[screenName] ?? '');
  const tail = $derived.by(() => {
    if (screenName === 'place') return { text: `Music stops now, on every source.${full?.screen ? " The player's screen shows that it is measuring." : ''}`, ink: 'quiet' };
    if (screenName === 'correction') {
      // ADR-0187 D8: the dips in a card of their own, when the player
      // names them; the closing words then say only what is done above.
      return { text: correctionTail(dips(speaker, freqs), speaker, { dipCard: dipCard.length > 0 }), ink: 'quiet' };
    }
    if (screenName === 'nothing') return { text: 'Your room is already near the target, in the bass and above it, so there is nothing worth correcting. Room correction stays off.', ink: 'body' };
    if (screenName === 'result' && !run?.expected) return worse ? null : { text: 'No position is worse than before.', ink: 'ink' };
    if (screenName === 'result') return { text: 'The check was skipped: this is what the correction should do. Measure again to check it.', ink: 'body' };
    return null;
  });
  const track = $derived(Array.from({ length: count }, (_, k) => k + 1)
    .map((i) => ({ n: i, state: i < n || screenName === 'working' ? 'done' : i === n ? 'now' : 'next' })));
  const showTracker = $derived(!setup && ['timing', 'measure', 'move', 'checking', 'working'].includes(screenName));
  //: ADR-0192 C2: measured with the speakers as kept, the microphone is at
  //: the head already when position 1 comes.
  const stays = $derived(keptRun && !checking && n === 1 && done.length === 0);
  const showSeat = $derived(['place', 'timing', 'measure', 'move', 'checking'].includes(screenName));
  //: ADR-0185: the speakers' timing, once read - during the run, and with
  //: the correction it brings.
  const aligned = $derived(['measure', 'correction', 'nothing', 'result'].includes(screenName)
    ? (screenName === 'measure' ? alignedLine(run?.distance_cm)
      : [alignedLine(pending?.distance_cm, pending?.delay_ms), levelLine(pending?.level_db)].filter(Boolean).join(' ') || null)
    : null);
  const done = $derived(run?.done ?? []);
  //: The scale round the aim, as the design's 50 · 75 · 85 is round 75.
  const aim = $derived(run?.aim_db ?? 65);
  const levelPct = (db) => `${Math.max(0, Math.min(100, Math.round(((db - (aim - 25)) / 35) * 100)))}%`;

  //: The foot: [quiet, second, primary], each [label, action] or null.
  const foot = $derived.by(() => {
    const cancel = ['Cancel', () => send('cancel')];
    switch (screenName) {
      case 'before': return [null, null, alone ? ['Check the speakers', () => send('speakers'), !full?.can_measure]
        : ['Measure', () => send('measure', asks && !changed ? { speakers: 'kept' } : {}), !full?.can_measure]];
      case 'place': return [cancel, null, ['Start', () => send('start')]];
      case 'level': return [cancel, short ? ['Carry on anyway', () => send('next'), false, true] : null,
        tooQuiet || short ? ['Try again', () => send('again')] : null];
      case 'timing':
      case 'measure':
      case 'working': return [cancel, null, null];
      case 'far': return [['Check again', () => send('again')], null, [alone ? 'Carry on' : 'Measure anyway', () => send('next')]];
      case 'polarity':
      case 'swapped': return [cancel, null, ['Check again', () => send('again')]];
      case 'ready':
        // ADR-0188: on its own the list ends on Keep; when it leaves the
        // measurement behind, Keep or Keep and measure; nothing read,
        // nothing to keep.
        if (!alone) return [['Check again', () => send('again')], null, ['Measure', () => send('next')]];
        if (unread) return [['Discard', () => finish('discard')], null, ['Check again', () => send('again')]];
        if (stale) return [['Discard', () => finish('discard')], ['Keep', () => finish('keep'), false, true],
          ['Keep and measure', () => send('keep_and_measure')]];
        return [['Discard', () => finish('discard')], ['Check again', () => send('again'), false, true],
          ['Keep', () => finish('keep')]];
      case 'move': return counting ? [cancel, checking ? ['Skip', () => send('skip'), false, true] : null, null]
        : [cancel, checking ? ['Skip', () => send('skip'), false, true] : null,
          [setup ? 'Check here' : 'Measure here', () => send('next')]];
      case 'correction': return [['Discard', () => finish('discard')], null, ['Check it', () => send('check')]];
      case 'nothing': return [null, null, ['Done', () => finish('done')]];
      case 'checking': return [cancel, ['Skip', () => send('skip')], null];
      case 'result': return [['Discard', () => finish('discard')], null, ['Keep it', () => finish('keep')]];
      case 'cancelled': return [null, null, ['Done', () => doneAndLeave(!!full?.measured)]];
      default: return [null, null, null];
    }
  });
  //: Back from *Measuring cancelled* says the end has been shown, as Done
  //: does: the page went back to it at its next change (the review of 1.16.1).
  //: ADR-0189 C1: the page is there never measured too, so back is to it.
  const back = () => (screenName === 'cancelled' ? doneAndLeave(true) : onpage?.());

  //: ADR-0187 D7-D8 (George's choices B and B, 2026-11-23): the ringing
  //: for the speaker shown, on the result; the dips the bass keeps, on the
  //: correction.
  const rings = $derived(ringBands(speaker));
  const dipCard = $derived(dipRows(pending?.dips));

  //: A row while a position is measured (R16-R18): what the position
  //: sweeps, as the player says - each speaker; both too at the check's
  //: head, or where a mark was missed (ADR-0187 D4: both are otherwise
  //: added from the two, not played).
  const swept = $derived(run?.sets?.length ? run.sets : ['L', 'R']);
  function speakerRow(k) {
    const now = run?.speaker;
    const doneK = swept.indexOf(now) > swept.indexOf(k);
    const nowK = now === k;
    const noise = nowK && run?.noise;
    //: How many the set takes: two, the check more for playing lower
    //: (ADR-0185 C3; George, 2026-11-23: it said *sweep 3 of 2*).
    const many = run?.sweeps || 2;
    const words = capitalised(countWord(many));
    return {
      name: { L: 'Left speaker', R: 'Right speaker', both: 'Both speakers' }[k],
      kind: doneK ? 'ok' : nowK ? (noise ? 'warn' : 'playing') : 'wait',
      sub: doneK ? `${words} sweeps, they agree` : nowK ? (noise ? 'A noise spoiled this sweep. Measuring it again.' : `Playing · sweep ${run.sweep || 1} of ${many}`)
        : k === BOTH ? `${words} sweeps together, after the right` : `${words} sweeps, after the left`,
      amber: noise,
    };
  }
</script>

{#snippet mark(kind)}
  <span class="mark mark--{kind}" aria-hidden="true">
    {#if kind === 'ok'}<svg class="tick" viewBox="0 0 26 26"><path d="M8.5 13.3l3.2 3.1 5.8-6.6" /></svg>{/if}
    {#if kind === 'warn'}!{/if}
    {#if kind === 'playing'}<span class="bars"><i></i><i></i><i></i></span>{/if}
  </span>
{/snippet}

<div class="flow" class:flow--flat={flat}>
  {#if !flat}<div class="weave"></div><div class="veil"></div>{/if}
  <div class="frame">
    <div class="top">
      {#if !inRun}
        <button class="back" type="button" aria-label="Back" data-dpad-back onclick={back}><span></span></button>
      {/if}
      <div class="top__text">
        <div class="title">{inRun ? (alone ? 'Check the speakers' : 'Measure the room') : 'Room correction'}</div>
        <div class="crumb">{crumb}</div>
      </div>
    </div>

    <div class="scroll">
      {#if resumed && inRun}
        <div class="banner"><span class="banner__dot"></span><span>Picked up where it is. The measuring went on while this page was closed.</span></div>
      {/if}

      {#if showTracker}
        <div class="tracker">
          <div class="tracker__bar">{#each track as t (t.n)}<span class="seg seg--{t.state}"></span>{/each}</div>
          <span class="tracker__text">{screenName === 'working' ? (checking ? `Checked at all ${countWord(count)} positions` : `All ${countWord(count)} positions measured`)
            : checking || screenName === 'checking' ? `Checking · position ${n} of ${count}` : `Position ${n} of ${count}`}</span>
        </div>
      {/if}

      {#if checkLabel}
        <div class="tracker"><span class="tracker__text">{checkLabel}</span></div>
      {/if}

      {#if head[0]}
        <div class="headblock">
          <div class="head" class:is-amber={amber}>{head[0]}</div>
          {#if screenName === 'result' && run?.expected}<span class="flag">Not checked</span>{/if}
          {#if head[1]}<div class="lead">{head[1]}</div>{/if}
        </div>
      {/if}

      {#if screenName === 'before'}
        <div class="card checks">
          {#each checks as c, i (c.name)}
            <div class="check" class:check--rule={i > 0}>
              {@render mark(c.kind)}
              <div class="check__text">
                <div class="check__name" class:is-amber={c.kind === 'warn'}>{c.name}</div>
                <div class="check__sub">{c.sub}</div>
              </div>
            </div>
            {#if c.again}
              <div class="give">
                <button type="button" class="chip chip--lit" onclick={() => fileInput?.click()}>Choose another file</button>
              </div>
            {/if}
            {#if c.give}
              <div class="give">
                <a class="chip chip--quiet" href={MINIDSP} target="_blank" rel="noopener noreferrer">miniDSP's page</a>
                <button type="button" class="chip chip--lit" onclick={() => fileInput?.click()}>Choose the file</button>
              </div>
            {/if}
            {#if c.another}
              <div class="give give--another">
                <button type="button" class="linkish" onclick={() => fileInput?.click()}>Choose another file</button>
              </div>
            {/if}
          {/each}
          <input class="file" type="file" accept=".txt,text/plain" bind:this={fileInput} onchange={pick} />
        </div>
        {#if asks}
          <!-- ADR-0192 D1 (George, 2026-12-04: A): asked, not checked again. -->
          <div class="card ask">
            <span class="ask__label">Your speakers</span>
            <div class="ask__when">{checkedWhen(full.speakers)}</div>
            <div class="facts">{#each keptFacts(full.speakers) as f (f)}<span class="fact">{f}</span>{/each}</div>
            <div class="ask__rule"></div>
            <div class="ask__q" id="ask-q">Has anything changed since?</div>
            <div class="choices" role="radiogroup" aria-labelledby="ask-q">
              <button type="button" class="choice" class:is-on={!changed} role="radio" aria-checked={!changed} onclick={() => (changed = false)}>
                <span class="radio"></span>
                <span class="choice__text"><span class="choice__name">Nothing has changed</span>
                  <span class="choice__sub">The room is measured with the speakers as they are. About 18 minutes.</span></span>
              </button>
              <button type="button" class="choice" class:is-on={changed} role="radio" aria-checked={changed} onclick={() => (changed = true)}>
                <span class="radio"></span>
                <span class="choice__text"><span class="choice__name">Something has changed</span>
                  <span class="choice__sub">A speaker moved or turned, a cable, the amplifier or your seat. The speakers are checked first. About 20 minutes.</span></span>
              </button>
            </div>
          </div>
        {/if}
        {#if !alone}
          <div class="card power is-dim">
            <div class="power__text"><div class="power__title">Room correction</div><div class="power__note">Measure first</div></div>
            <span class="switch"><span></span></span>
          </div>
        {/if}
      {/if}

      {#if screenName === 'level'}
        <div class="card level">
          <div class="level__read">
            <span class="level__db" class:is-amber={tooQuiet || short}>{run.level_db ?? '—'}</span>
            <span class="level__unit">dB at the seat</span>
          </div>
          <div class="track">
            <div class="track__fill" class:is-amber={tooQuiet || short} style="width:{run.level_db == null ? '0%' : levelPct(run.level_db)}"></div>
            <div class="track__aim" style="left:{levelPct(aim)}"></div>
          </div>
          <div class="scale"><span>{aim - 25}</span><span class="scale__aim">{aim} dB · the aim</span><span>{aim + 10}</span></div>
        </div>
        <div class="note">Never above the maximum level set for this output.</div>
      {/if}

      {#if showSeat}
        <RoomSeat active={screenName === 'place' ? 1 : n} done={screenName === 'place' || setup ? [] : done}
                  playing={['timing', 'measure', 'checking'].includes(screenName) ? run?.speaker : null}
                  moving={screenName === 'move'} />
      {/if}

      {#if screenName === 'place'}
        <div class="after">On a stand at ear height, pointing at the ceiling. Then keep the room quiet throughout: the sweeps rise from a low rumble to a high whistle.</div>
      {:else if screenName === 'move' && !counting}
        <div class="after">{stays ? 'The microphone stays where it is, still pointing at the ceiling. Step back, then tap Measure here.' : moveText(n)}</div>
      {:else if screenName === 'checking'}
        <div class="after">{n === 1 ? 'Sweeps with the correction on, from each speaker and both together.' : 'Sweeps with the correction on, from each speaker.'}</div>
      {/if}

      {#if screenName === 'timing'}
        <div class="card speakers">
          <div class="check">
            {@render mark('playing')}
            <div class="check__text">
              <div class="check__name">Short whistles</div>
              <div class="check__sub">{n === 1 ? 'The left, the right, then the left again.' : 'From here, to the left of your head, the left speaker should sound nearer.'}</div>
            </div>
          </div>
          {#if n === 1}
            {#each [['How far each speaker is', 'From the same whistles.'], ['Wired the same way', 'From the same whistles.'], ['How loud each is', 'From the same whistles.']] as [name, sub] (name)}
              <div class="check check--rule">
                {@render mark('wait')}
                <div class="check__text"><div class="check__name">{name}</div><div class="check__sub">{sub}</div></div>
              </div>
            {/each}
          {/if}
        </div>
        <div class="note">A few seconds. Keep quiet until the whistles stop.</div>
      {/if}

      {#if screenName === 'polarity' || screenName === 'swapped'}
        <div class="after">{found[screenName][2]}</div>
      {/if}

      {#if screenName === 'working'}
        <!-- ADR-0192 D2 (George, 2026-12-04: A): the parts ticked off. -->
        <div class="card checks" aria-live="polite">
          {#each workRows(run.parts, checking) as r, i (r.key)}
            <div class="check" class:check--rule={i > 0}>
              {@render mark(r.state === 'done' ? 'ok' : r.state === 'now' ? 'busy' : 'wait')}
              <div class="check__text">
                <div class="check__name" class:is-next={r.state === 'next'}>{r.name}</div>
                {#if r.sub}<div class="check__sub">{r.sub}</div>{/if}
              </div>
            </div>
          {/each}
        </div>
      {/if}

      {#if screenName === 'ready'}
        <div class="card speakers">
          {#each checkRows(run, alone && stale ? kept : null) as r, i (r.name)}
            <div class="check" class:check--rule={i > 0}>
              {@render mark(r.kind)}
              <div class="check__text">
                <div class="check__name" class:is-amber={r.kind === 'warn'}>{r.name}</div>
                <div class="check__sub">{r.sub}</div>
              </div>
            </div>
          {/each}
        </div>
        {#if !alone}
          <div class="after">Moved a speaker or a cable? Check again before measuring.</div>
        {:else if stale}
          <!-- ADR-0188 D2: the check leaves the kept measurement behind. -->
          <div class="worse worse--stale" role="status">
            <span class="worse__mark">!</span>
            <span class="worse__text">
              <span class="worse__title">Room correction no longer fits exactly</span>
              <span>It was measured on {kept?.day} with the speakers as they were then. In the bass the two now add up differently, so its cuts can miss. Measure again for it to fit.</span>
            </span>
          </div>
        {:else if !unread}
          <div class="after">Keep it, and this output plays with the delay and the level from now on, room correction on or off.{kept ? ' Room correction stays as it was measured.' : ''}</div>
          <div class="note">Moved a speaker or a cable? Check again first.</div>
        {/if}
      {/if}

      {#if aligned && screenName === 'measure'}
        <div class="after">{aligned}</div>
      {/if}

      <!-- The check as the measuring (George, 2026-11-19): a sweep it plays
           again is said, as it is while measuring (ADR-0185 D4). -->
      {#if screenName === 'measure' || screenName === 'checking'}
        <div class="card speakers">
          {#each swept as k, i (k)}
            {@const s = speakerRow(k)}
            <div class="check" class:check--rule={i > 0}>
              {@render mark(s.kind)}
              <div class="check__text">
                <div class="check__name">{s.name}</div>
                <div class="check__sub" class:is-amber={s.amber}>{s.sub}</div>
              </div>
            </div>
          {/each}
        </div>
        {#if screenName === 'checking'}
          <div class="note">Each sweep ends in a high whistle: keep quiet until it stops. Skip keeps the correction as it is worked out, marked Not checked.</div>
        {:else}
          <div class="note">Nothing to do while it runs, about a minute a position. Each sweep ends in a high whistle: keep quiet until it stops.</div>
        {/if}
      {/if}

      {#if counting}
        <div class="count">
          <span class="count__ring">{run.count}</span>
          <span class="count__text">{setup ? 'Whistles' : 'Sweeps'} in {run.count}. Stay where you are and keep quiet.</span>
        </div>
      {/if}

      {#if ['correction', 'nothing', 'result'].includes(screenName) && pending}
        <div class="segs" role="group" aria-label="Speaker">
          {#each sides() as k (k)}
            <button type="button" class="segbtn" class:is-sel={ch === k} aria-pressed={ch === k} onclick={() => (ch = k)}>{sideName(k)}</button>
          {/each}
        </div>
        <div class="card chartcard">
          {#if screenName === 'correction'}
            <div class="chartcard__head">
              <div class="chartcard__title">{resultPair[0]}</div>
              <div class="chartcard__line">{resultPair[1]}</div>
            </div>
          {/if}
          <RoomChart surface="phone" {freqs} {speaker} {span}
                     kind={screenName === 'nothing' ? '' : screenName === 'result' && !run?.expected ? 'measured' : 'expected'} />
        </div>
      {/if}

      {#if screenName === 'correction' && pending}
        <div class="card cuts">
          <span class="who">{correctionsWho(ch, groups[0].rows.length, groups[1]?.rows.length ?? 0)}</span>
          {#each groups as g, i (g.name)}
            <div class="group" class:group--first={i === 0}>
              <span class="group__name">{g.name}</span><span class="rule"></span><span class="group__kind">{g.kind}</span>
            </div>
            {#if g.rows.length}
              <div class="cuts__grid">
                {#each g.rows as c, j (j)}
                  <div class="cut"><span class="cut__f">{cutFreq(c)}</span><span class="cut__g" class:is-up={c.gain > 0}>{cutGain(c)}</span></div>
                {/each}
              </div>
            {:else}
              <div class="empty">{g.empty}</div>
            {/if}
          {/each}
        </div>
      {/if}

      {#if screenName === 'correction' && dipCard.length}
        <div class="card dipcard">
          <div class="dipcard__head">
            <span class="dipcard__title">Dips left as they are</span>
            <span class="dipcard__lead">In the bass only cuts: more power does not fill a dip. What causes each, and what may help:</span>
          </div>
          {#each dipCard as d (d.freq)}
            <div class="dip">
              <div class="dip__top"><span class="dip__f">{d.freq}</span><span class="dip__db">{d.depth}</span></div>
              {#if d.tag}<span class="dip__tag dip__tag--{d.tone}">{d.tag}</span>{/if}
              <span class="dip__text">{d.text}</span>
            </div>
          {/each}
        </div>
      {/if}

      {#if screenName === 'result' && rings.length}
        <!-- ADR-0187 D7: what is left of a note 0.2 s later, before and after. -->
        <div class="card ringcard">
          <div class="ringcard__head">
            <span class="ringcard__title">Ringing in the bass</span>
            <span class="ringcard__lead">What is left of a note 0.2 s later. Shorter is cleaner.</span>
          </div>
          {#each rings as r (r.hz)}
            <div class="band">
              <span class="band__hz">{bandWord(r.hz)}</span>
              <span class="band__bars">
                <span class="band__bar band__bar--before" style="width:{ringWidth(r.before)}"></span>
                {#if r.after != null}<span class="band__bar band__bar--after" style="width:{ringWidth(r.after)}"></span>{/if}
              </span>
              <span class="band__db">{ringDb(r.before)}<br />{ringDb(r.after)}</span>
            </div>
          {/each}
          <div class="ringcard__key">
            <span class="key"><span class="key__swatch key__swatch--before"></span>Before</span>
            <span class="key"><span class="key__swatch key__swatch--after"></span>{run?.expected ? 'After, expected' : 'After, measured'}</span>
          </div>
        </div>
      {/if}

      {#if worse}
        <div class="worse" role="status"><span class="worse__mark">!</span><span>{worse}</span></div>
      {/if}
      {#if taken}
        <div class="tail tail--quiet">{taken}</div>
      {/if}

      {#if aligned && screenName !== 'measure'}
        <div class="tail tail--quiet">{aligned}</div>
      {/if}
      {#if tail}
        <div class="tail tail--{tail.ink}">{tail.text}</div>
      {/if}
      {#if error}<div class="error" role="status">{error}</div>{/if}
    </div>

    {#if foot[0] || foot[1] || foot[2]}
      <div class="foot" class:foot--tight={!!(foot[0] && foot[1] && foot[2])}>
        {#if foot[0]}<button type="button" class="btn btn--quiet" onclick={foot[0][1]} disabled={sending}>{foot[0][0]}</button>{/if}
        {#if foot[1]}<button type="button" class="btn btn--second" class:btn--fit={foot[1][3]} onclick={foot[1][1]} disabled={sending}>{foot[1][0]}</button>{/if}
        {#if foot[2]}<button type="button" class="btn btn--primary" class:is-dim={foot[2][2]} disabled={foot[2][2] || sending}
                             onclick={foot[2][1]}>{foot[2][0]}</button>{/if}
      </div>
    {/if}
  </div>
</div>

<style>
  .flow {
    position: absolute;
    inset: 0;
    z-index: 18;
    overflow: hidden;
    background: var(--bg-base);
    color: var(--ink);
    -webkit-tap-highlight-color: transparent;
    user-select: none;
  }
  .flow--flat {
    background: var(--bg-panel);
  }
  .weave {
    position: absolute;
    inset: -90px;
    background: repeating-linear-gradient(var(--weave-angle), var(--bg-weave-a) 0 48px, var(--bg-weave-b) 48px 96px);
    filter: blur(70px);
    transform: scale(1.14);
  }
  .veil {
    position: absolute;
    inset: 0;
    background: var(--cover-veil-deep);
  }
  .frame {
    position: relative;
    height: 100%;
    display: flex;
    flex-direction: column;
  }
  .top {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 16px;
    box-sizing: border-box;
    border-bottom: 1px solid var(--c-ink-09);
    padding: 14px 18px;
    min-height: 78px;
  }
  .back {
    width: 56px;
    height: 56px;
    border-radius: 50%;
    background: var(--ink-fill);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    border: 0;
    padding: 0;
    color: inherit;
  }
  .back:active {
    transform: scale(0.95);
  }
  .back span {
    width: 13px;
    height: 13px;
    border-left: 3px solid var(--ink);
    border-bottom: 3px solid var(--ink);
    transform: rotate(45deg);
    margin-left: 10px;
  }
  .top__text {
    flex: 1;
    min-width: 0;
  }
  .title {
    font-size: 23px;
    font-weight: 700;
    letter-spacing: -0.01em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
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
  .scroll {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    scrollbar-width: none;
    box-sizing: border-box;
    padding: 16px 16px 28px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .scroll::-webkit-scrollbar {
    display: none;
  }
  .banner {
    flex-shrink: 0;
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 12px 14px;
    border-radius: var(--r-md);
    background: var(--c-lms-10);
    border: 1px solid var(--c-lms-35);
    font-size: 14px;
    line-height: 1.4;
    text-wrap: pretty;
  }
  .banner__dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--accent-lms);
    flex-shrink: 0;
    margin-top: 6px;
  }
  .tracker {
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .tracker__bar {
    display: flex;
    gap: 4px;
  }
  .seg {
    flex: 1;
    height: 4px;
    border-radius: 2px;
    background: var(--c-ink-12);
  }
  .seg--done {
    background: var(--accent-lms);
  }
  .seg--now {
    background: var(--c-lms-50);
  }
  .tracker__text {
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  .headblock {
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding-top: 2px;
  }
  .head {
    font-size: 25px;
    font-weight: 800;
    letter-spacing: -0.015em;
    line-height: 1.15;
    text-wrap: balance;
  }
  .lead {
    font-size: 16px;
    line-height: 1.45;
    color: var(--c-ink-78);
    text-wrap: pretty;
  }
  .is-amber {
    color: var(--rc-without);
  }
  .flag {
    align-self: flex-start;
    height: 28px;
    padding: 0 10px;
    border-radius: var(--r-sm);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    font-family: var(--font-mono);
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    background: var(--rc-flag-fill);
    border: 1px solid var(--c-warn-40);
    color: var(--rc-without);
  }
  .card {
    flex-shrink: 0;
    border-radius: var(--r-15);
    background: var(--c-white-05);
    border: 1px solid var(--ink-line);
  }
  .check {
    display: flex;
    align-items: flex-start;
    gap: 14px;
    padding: 16px 18px;
    box-sizing: border-box;
  }
  .speakers .check {
    padding: 15px 18px;
  }
  .check--rule {
    border-top: 1px solid var(--c-ink-08);
  }
  .check__text {
    flex: 1;
    min-width: 0;
  }
  .check__name {
    font-size: 17px;
    font-weight: 600;
    line-height: 1.3;
    text-wrap: pretty;
  }
  .check__sub {
    font-size: 14px;
    line-height: 1.4;
    color: var(--ink-quiet);
    margin-top: 3px;
    text-wrap: pretty;
  }
  .check__sub.is-amber {
    color: var(--rc-without);
  }
  .mark {
    width: 26px;
    height: 26px;
    flex-shrink: 0;
    position: relative;
    display: block;
    margin-top: -1px;
    border-radius: 50%;
    box-sizing: border-box;
  }
  .mark--ok {
    background: var(--c-lms-16);
  }
  /* George, 2026-11-25: the tick off the circle's centre - drawn centred on
     the circle's own box. */
  .tick {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    fill: none;
    stroke: var(--accent-lms);
    stroke-width: 2.5;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .mark--wait {
    border: 2px dashed var(--c-ink-40);
    transform: scale(0.85);
  }
  .mark--warn {
    background: var(--c-warn-16);
    color: var(--rc-without);
    font-family: var(--font-mono);
    font-weight: 700;
    font-size: 15px;
    line-height: 26px;
    text-align: center;
  }
  .mark--busy {
    border: 2.5px solid var(--c-lms-20);
    border-top-color: var(--accent-lms);
    transform: scale(0.85);
    animation: spin 900ms linear infinite;
  }
  .mark--playing {
    background: var(--accent-lms);
  }
  .bars {
    position: absolute;
    left: 7px;
    top: 7px;
    width: 12px;
    height: 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .bars i {
    width: 2px;
    border-radius: 1px;
    background: var(--ink-on-accent);
    display: block;
  }
  .bars i:nth-child(1) { height: 6px; }
  .bars i:nth-child(2) { height: 12px; }
  .bars i:nth-child(3) { height: 8px; }
  @keyframes spin {
    to { transform: scale(0.85) rotate(360deg); }
  }
  @media (prefers-reduced-motion: reduce) {
    .mark--busy { animation: none; }
  }
  .give {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 0 18px 18px 58px;
  }
  .give--another {
    padding-top: 0;
    margin-top: -8px;
  }
  .chip {
    height: 48px;
    padding: 0 16px;
    border-radius: var(--r-md);
    box-sizing: border-box;
    display: inline-flex;
    align-items: center;
    font: inherit;
    font-size: 15px;
    font-weight: 700;
    text-decoration: none;
    color: inherit;
  }
  .chip:active {
    transform: scale(0.95);
  }
  .chip--quiet {
    background: var(--c-ink-05);
    border: 1px solid var(--ink-line);
    color: var(--ink-body);
  }
  .chip--lit {
    background: var(--c-lms-16);
    border: 1px solid var(--c-lms-55);
    color: var(--accent-lms);
  }
  .linkish {
    border: 0;
    padding: 6px 0;
    background: none;
    font: inherit;
    font-size: 14px;
    font-weight: 600;
    color: var(--accent-lms);
  }
  .file {
    display: none;
  }
  /* ADR-0192 D1: the question, as drawn (1A). */
  .ask {
    padding: 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .ask__label {
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--ink-quiet);
  }
  .ask__when {
    font-size: 18px;
    font-weight: 650;
    line-height: 1.25;
  }
  .facts {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .fact {
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.04em;
    min-height: 26px;
    padding: 4px 10px;
    border-radius: 999px;
    box-sizing: border-box;
    display: inline-flex;
    align-items: center;
    background: var(--c-ink-08);
    color: var(--c-ink-78);
  }
  .ask__rule {
    height: 1px;
    background: var(--ink-line);
  }
  .ask__q {
    font-size: 17px;
    font-weight: 650;
  }
  .choices {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .choice {
    display: flex;
    gap: 14px;
    align-items: flex-start;
    width: 100%;
    padding: 15px 16px;
    border-radius: var(--r-md);
    box-sizing: border-box;
    border: 1px solid var(--c-ink-16);
    background: var(--c-ink-05);
    font: inherit;
    color: inherit;
    text-align: left;
    cursor: pointer;
  }
  .choice.is-on {
    border-color: var(--c-lms-50);
    background: var(--c-lms-16);
  }
  .radio {
    width: 22px;
    height: 22px;
    margin-top: 1px;
    border-radius: 50%;
    border: 2px solid var(--c-ink-40);
    box-sizing: border-box;
    flex-shrink: 0;
    position: relative;
  }
  .choice.is-on .radio {
    border-color: var(--accent-lms);
  }
  .choice.is-on .radio::after {
    content: '';
    position: absolute;
    inset: 4px;
    border-radius: 50%;
    background: var(--accent-lms);
  }
  .choice__text {
    display: flex;
    flex-direction: column;
    gap: 3px;
    min-width: 0;
  }
  .choice__name {
    font-size: 17px;
    font-weight: 700;
    line-height: 1.3;
  }
  .choice__sub {
    font-size: 14px;
    line-height: 1.4;
    color: var(--ink-quiet);
  }
  .check__name.is-next {
    color: var(--ink-quiet);
    font-weight: 500;
  }
  .power {
    display: flex;
    align-items: center;
    gap: 18px;
    padding: 14px 20px;
    box-sizing: border-box;
  }
  .power.is-dim {
    opacity: 0.5;
  }
  .power__text {
    flex: 1;
    min-width: 0;
  }
  .power__title {
    font-size: 18px;
    font-weight: 600;
  }
  .power__note {
    font-size: 14px;
    color: var(--ink-quiet);
    margin-top: 4px;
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
  }
  .level {
    border-radius: var(--r-18);
    padding: 20px 20px 18px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .level__read {
    display: flex;
    align-items: baseline;
    gap: 10px;
  }
  .level__db {
    font-family: var(--font-mono);
    font-size: 56px;
    font-weight: 600;
    line-height: 1;
    letter-spacing: -0.02em;
    color: var(--accent-lms);
  }
  .level__db.is-amber {
    color: var(--rc-without);
  }
  .level__unit {
    font-size: 17px;
    font-weight: 600;
    color: var(--ink-muted);
  }
  .track {
    position: relative;
    height: 12px;
    border-radius: var(--r-6);
    background: var(--rc-run-track);
  }
  .track__fill {
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    border-radius: var(--r-6);
    background: var(--accent-lms);
    transition: width 300ms ease;
  }
  .track__fill.is-amber {
    background: var(--rc-without);
  }
  .track__aim {
    position: absolute;
    top: -6px;
    bottom: -6px;
    width: 2px;
    margin-left: -1px;
    background: var(--ink);
  }
  .scale {
    display: flex;
    white-space: nowrap;
    justify-content: space-between;
    font-family: var(--font-mono);
    font-size: 12px;
    color: var(--ink-quiet);
  }
  .scale__aim {
    color: var(--ink);
  }
  .note {
    font-size: 14px;
    line-height: 1.45;
    color: var(--ink-quiet);
    padding: 0 4px;
    text-wrap: pretty;
  }
  .after {
    font-size: 16px;
    line-height: 1.45;
    color: var(--c-ink-78);
    text-wrap: pretty;
    padding: 0 2px;
  }
  .count {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 18px;
    padding: 14px 18px;
    border-radius: var(--r-18);
    background: var(--c-lms-08);
    border: 1px solid var(--c-lms-35);
  }
  .count__ring {
    width: 72px;
    height: 72px;
    border-radius: 50%;
    box-sizing: border-box;
    border: 3px solid var(--accent-lms);
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-mono);
    font-size: 38px;
    font-weight: 600;
    color: var(--accent-lms);
    flex-shrink: 0;
  }
  .count__text {
    font-size: 16px;
    line-height: 1.4;
    text-wrap: pretty;
  }
  .segs {
    flex-shrink: 0;
    align-self: flex-start;
    display: flex;
    gap: 4px;
    padding: 3px;
    border-radius: var(--r-14);
    background: var(--ink-fill);
  }
  .segbtn {
    height: 42px;
    padding: 0 20px;
    border-radius: var(--r-11);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    font: inherit;
    font-size: 15px;
    font-weight: 700;
    background: transparent;
    border: 1px solid transparent;
    color: var(--c-ink-78);
  }
  .segbtn.is-sel {
    background: var(--c-lms-16);
    border-color: var(--c-lms-55);
    color: var(--accent-lms);
  }
  .chartcard {
    border-radius: var(--r-18);
    padding: 14px 12px 12px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .chartcard__head {
    padding: 0 4px;
  }
  .chartcard__title {
    font-size: 18px;
    font-weight: 700;
  }
  .chartcard__line {
    font-size: 14px;
    line-height: 1.4;
    color: var(--c-ink-78);
    margin-top: 3px;
    text-wrap: pretty;
  }
  /* The corrections in two groups (1g). */
  .cuts {
    padding: 14px 18px 16px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .who {
    font-size: 17px;
    font-weight: 700;
  }
  .group {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 8px;
  }
  .group--first {
    margin-top: 4px;
  }
  .group__name {
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    white-space: nowrap;
    color: var(--ink-quiet);
  }
  .group__kind {
    font-size: 13px;
    white-space: nowrap;
    color: var(--ink-quiet);
  }
  .rule {
    flex: 1;
    height: 1px;
    background: var(--ink-line);
  }
  .cuts__grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px 18px;
  }
  .empty {
    font-size: 15px;
    line-height: 1.4;
    color: var(--c-ink-78);
  }
  .worse {
    flex-shrink: 0;
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 12px 14px;
    border-radius: var(--r-md);
    background: var(--rc-without-fill);
    border: 1px solid var(--c-warn-40);
    font-size: 15px;
    line-height: 1.4;
    text-wrap: pretty;
  }
  .worse--stale {
    background: var(--rc-without-fill);
  }
  .worse__text {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 14px;
    color: var(--c-ink-78);
  }
  .worse__title {
    font-size: 16.5px;
    font-weight: 700;
    color: var(--rc-without);
  }
  /* ADR-0187 D8: a card per dip (George's B, 2026-11-23). */
  .dipcard__head,
  .ringcard__head {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .dipcard__head {
    padding: 14px 16px 4px;
  }
  .dipcard__title,
  .ringcard__title {
    font-size: 17px;
    font-weight: 700;
  }
  .dipcard__lead,
  .ringcard__lead {
    font-size: 14px;
    line-height: 1.4;
    color: var(--ink-quiet);
    text-wrap: pretty;
  }
  .dip {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 12px 16px;
  }
  .dip + .dip {
    border-top: 1px solid var(--c-ink-08);
  }
  .dip__top {
    display: flex;
    align-items: baseline;
    gap: 10px;
    font-family: var(--font-mono);
  }
  .dip__f {
    font-size: 16px;
    font-weight: 600;
  }
  .dip__db {
    font-size: 13px;
    color: var(--ink-quiet);
  }
  .dip__tag {
    align-self: flex-start;
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.06em;
    border-radius: var(--r-pill);
    padding: 3px 10px;
  }
  .dip__tag--blue {
    background: var(--rc-dip-cancel-fill);
    color: var(--rc-dip-cancel);
  }
  .dip__tag--amber {
    background: var(--rc-without-fill);
    color: var(--rc-without);
  }
  .dip__tag--grey {
    background: var(--c-ink-08);
    color: var(--c-ink-78);
  }
  .dip__text {
    font-size: 14.5px;
    line-height: 1.45;
    color: var(--c-ink-78);
    text-wrap: pretty;
  }
  /* ADR-0187 D7: the ringing as a small card (George's B, 2026-11-23). */
  .ringcard {
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .band {
    display: grid;
    grid-template-columns: 58px minmax(0, 1fr) 70px;
    gap: 10px;
    align-items: center;
  }
  .band__hz {
    font-family: var(--font-mono);
    font-size: 13px;
    color: var(--c-ink-78);
  }
  .band__bars {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .band__bar {
    height: 9px;
    border-radius: var(--r-pill);
  }
  .band__bar--before,
  .key__swatch--before {
    background: var(--rc-before);
  }
  .band__bar--after,
  .key__swatch--after {
    background: var(--rc-after);
  }
  .band__db {
    font-family: var(--font-mono);
    font-size: 12.5px;
    line-height: 1.35;
    text-align: right;
    color: var(--ink-quiet);
    font-variant-numeric: tabular-nums;
  }
  .ringcard__key {
    display: flex;
    gap: 16px;
  }
  .key {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 13px;
    color: var(--c-ink-78);
  }
  .key__swatch {
    width: 18px;
    height: 9px;
    border-radius: var(--r-pill);
  }
  .worse__mark {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    flex-shrink: 0;
    background: var(--c-warn-16);
    color: var(--rc-without);
    font-family: var(--font-mono);
    font-weight: 700;
    font-size: 13px;
    line-height: 22px;
    text-align: center;
  }
  .cut {
    display: flex;
    align-items: baseline;
    white-space: nowrap;
    justify-content: space-between;
    gap: 8px;
    font-family: var(--font-mono);
    font-size: 15px;
    font-variant-numeric: tabular-nums;
  }
  .cut__f {
    color: var(--c-ink-78);
  }
  .cut__g {
    font-weight: 600;
    color: var(--rc-before);
  }
  .cut__g.is-up {
    color: var(--rc-after);
  }
  .tail {
    font-size: 15px;
    line-height: 1.45;
    padding: 0 4px;
    text-wrap: pretty;
  }
  .tail--quiet {
    color: var(--ink-quiet);
  }
  .tail--body {
    color: var(--c-ink-78);
  }
  .tail--ink {
    color: var(--ink);
  }
  .error {
    font-size: 15px;
    line-height: 1.4;
    color: var(--rc-without);
    padding: 0 4px;
  }
  .foot {
    flex-shrink: 0;
    display: flex;
    gap: 10px;
    padding: 12px 16px 22px;
    box-sizing: border-box;
    border-top: 1px solid var(--c-ink-09);
    background: var(--c-ground-55);
  }
  .btn {
    height: 52px;
    padding: 0 20px;
    border-radius: var(--r-15);
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    font: inherit;
    font-size: 16px;
    white-space: nowrap;
    color: inherit;
  }
  .btn:active {
    transform: scale(0.97);
  }
  .btn--quiet {
    font-weight: 600;
    color: var(--ink-body);
    background: var(--c-ink-05);
    border: 1px solid var(--ink-line);
  }
  .btn--quiet:active {
    transform: scale(0.95);
  }
  .btn--second {
    flex: 1;
    font-weight: 700;
    background: var(--c-ink-08);
    border: 1px solid var(--c-ink-16);
  }
  .btn--fit {
    flex: 0 0 auto;
    padding: 0 16px;
  }
  .btn--primary {
    flex: 1;
    font-weight: 800;
    background: var(--accent-lms);
    color: var(--ink-on-accent);
    border: 0;
  }
  .foot--tight .btn {
    padding: 0 14px;
  }
  .btn.is-dim {
    opacity: 0.4;
    pointer-events: none;
  }
</style>
