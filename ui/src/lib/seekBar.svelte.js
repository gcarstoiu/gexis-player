// SPDX-License-Identifier: GPL-3.0-or-later
//
// Moving through a track on its progress bar (ADR-0200): a tap, a drag, or
// steps from the D-pad and a scroll (`dpadstep`). Shared by Now Playing, its
// bar layout and the phone's page without a screen.
//
// The bar shows where the finger is, then where it was let go until the
// player reports a position there. It is sent once, on release; a cancelled
// touch and a track that changes under the finger send nothing.
import { untrack } from 'svelte';
import { sendTransport } from './state.js';

//: One step, seconds.
export const STEP_S = 5;
//: The steps are sent once they stop for this long.
const STEPS_MS = 400;
//: A report this near is the seek's own, seconds.
const NEAR_S = 3;
//: With no such report the player's own position is shown again.
const GIVE_UP_MS = 3000;

/** `head` from `playhead`; `can()` whether the source seeks now; `read()`
 *  the current metadata. Call during component setup. */
export function seekBar(head, can, read) {
  let held = $state(null);
  let el = null;
  let wanted = null;
  let giveUp;
  let steps = null;

  const duration = () => head.duration ?? 0;
  const ready = () => can() && head.hasPosition && duration() > 0;
  const clamp = (v) => Math.max(0, Math.min(1, v));

  function drop() {
    clearTimeout(giveUp);
    clearTimeout(steps);
    el = null;
    steps = null;
    wanted = null;
    held = null;
  }

  function send() {
    const position = held * duration();
    wanted = position;
    clearTimeout(giveUp);
    giveUp = setTimeout(drop, GIVE_UP_MS);
    sendTransport('seek', { position }).catch((err) => {
      console.info('transport:', err.message);
      if (wanted === position) drop();
    });
  }

  function at(event) {
    const r = el.getBoundingClientRect();
    return r.width ? clamp((event.clientX - r.left) / r.width) : 0;
  }

  // A new track: whatever was held belonged to the one before.
  const track = $derived.by(() => {
    const m = read();
    return JSON.stringify([m?.title, m?.artist, m?.album, m?.duration]);
  });
  $effect(() => {
    void track;
    untrack(drop);
  });
  $effect(() => {
    const position = read()?.position ?? null;
    untrack(() => {
      if (wanted !== null && position !== null && Math.abs(position - wanted) < NEAR_S) drop();
    });
  });
  $effect(() => drop);

  return {
    get can() {
      return ready();
    },
    get held() {
      return held !== null;
    },
    get percent() {
      return held !== null ? held * 100 : head.percent;
    },
    get elapsed() {
      return held !== null ? held * duration() : head.elapsed;
    },
    down(event) {
      if (!ready() || el || event.button > 0) return;
      el = event.currentTarget;
      el.setPointerCapture?.(event.pointerId);
      clearTimeout(giveUp);
      clearTimeout(steps);
      steps = null;
      wanted = null;
      held = at(event);
    },
    move(event) {
      if (el) held = at(event);
    },
    up() {
      if (!el) return;
      el = null;
      send();
    },
    cancel() {
      if (el) drop();
    },
    step(event) {
      if (!ready() || el) return;
      clearTimeout(giveUp);
      clearTimeout(steps);
      wanted = null;
      held = clamp((held ?? head.elapsed / duration()) + (event.detail.step * STEP_S) / duration());
      steps = setTimeout(() => {
        steps = null;
        send();
      }, STEPS_MS);
    },
  };
}
