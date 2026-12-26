// SPDX-License-Identifier: GPL-3.0-or-later
//
// The playing song's waveform (ADR-0201): the state says under which key one
// is ready, `/waveform` gives its values. Here, not in a screen, so every
// screen that opens finds it already read.
import { derived, writable } from 'svelte/store';

import { active, playback } from './state.js';
import { settingValues } from './settings.js';

/** `{ key, values }`, or null. */
const read = writable(null);
const key = derived(playback, ($s) => $s?.waveform?.key ?? null);

let wanted = null;
let retry;
async function fetchFor(k, again) {
  try {
    const r = await fetch('/waveform');
    const body = r.ok ? await r.json() : null;
    if (k !== wanted) return;
    if (body?.key === k && Array.isArray(body.values) && body.values.length > 1) {
      read.set({ key: k, values: body.values });
      return;
    }
  } catch {
    if (k !== wanted) return;
  }
  // A member's leader can be a moment behind; then the plain bar stays.
  if (again > 0) retry = setTimeout(() => fetchFor(k, again - 1), 1500);
}
key.subscribe((k) => {
  if (k === wanted) return;
  wanted = k;
  clearTimeout(retry);
  if (k) fetchFor(k, 2);
});

/** The values to draw now; null while there are none. */
export const waveform = derived([key, read], ([$k, $r]) => ($k && $r?.key === $k ? $r.values : null));

/** How the bar is drawn: 'solid', 'bars', or null for the plain bar - for
 *  Lyrion's music alone, the only source with a waveform. */
export const waveLook = derived([active, settingValues], ([$a, $v]) => {
  if ($a !== 'lms') return null;
  if ($v.progress_bar === 'Separate bars') return 'bars';
  return $v.progress_bar === 'Plain bar' ? null : 'solid';
});
