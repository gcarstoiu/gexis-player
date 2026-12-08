// SPDX-License-Identifier: GPL-3.0-or-later
//
// ADR-0118: Lyrion's own menus, behind Extended navigation. As with Radio
// (ADR-0038 §5), the panel holds handles the core issued and never a Lyrion
// command: it asks for a list by handle, and for an item to be played,
// added or played next by handle.
import { writable } from 'svelte/store';
import { failed } from './library.js';

async function call(path, init) {
  const response = await fetch(path, init);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw failed(response, body);
  return body;
}

const post = (path, body) =>
  call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

/** The tiles Extended navigation adds: `[{key, id, label, handle}]`, empty
 *  while it is off. Kept between openings of Home, as the library's root is,
 *  so the cards do not arrive after the screen. */
export const menuTiles = writable([]);

export async function loadMenuTiles() {
  try {
    const body = await call('/menus');
    menuTiles.set(body.on ? body.tiles ?? [] : []);
  } catch {
    menuTiles.set([]);
  }
}

/** One page of a list: `{title, count, start, items}`. */
export const browseMenu = (handle, start = 0, count = 100) =>
  call(`/menus/browse?at=${encodeURIComponent(handle)}&start=${start}&count=${count}`);

/** Whether a list is long enough, and filed by letter, to be given the
 *  letter rail or strip (the handover's note 6) - asked before its index
 *  arrives, so the pending rail takes its place at once and the list does
 *  not move (George, 2026-10-06).
 *
 *  An album counts only when it carries Lyrion's letter (`textkey`, which
 *  the library's lists carry - Finding 029): since a streaming album is
 *  hinted "album" too (Finding 125 #26), counting every album drew the
 *  pending rail over a Spotify list of more than 30 albums and then took it
 *  away, moving the list (Finding 125 #26 follow-up, 2026-10-14). */
export function wantsLetters(got) {
  const items = got?.items ?? [];
  const lettered = items.filter(
    (r) => r.hint === 'artist' || r.hint === 'genre' || (r.hint === 'album' && r.letter),
  ).length;
  return (got?.count ?? 0) > 30 && lettered >= items.length * 0.6;
}

/** `play`, `add` or `next`, for an item Lyrion said can. */
export const menuAct = (handle, action) => post('/menus/act', { handle, action });

/** A search item, answered with typed text: its results, with their own
 *  `handle` to page and come back to. */
export const menuSearch = (handle, text) => post('/menus/search', { handle, text });

//: **Each list remembers list or tiles, on this device** (ADR-0118 I). Keyed
//: by where the list is - the labels that lead to it - since handles are
//: new each time.
const VIEW_KEY = 'gexis.menus.view';

function views() {
  try {
    return JSON.parse(localStorage.getItem(VIEW_KEY) ?? '{}') ?? {};
  } catch {
    return {};
  }
}

/** The view a list was last left in, or its default: **tiles for
 *  branches** - albums and playlists as covers, categories, genres and years
 *  as the design's tinted cards (George, 2026-10-05: "inside them have
 *  tiles") - and long rows for what plays, tracks and stations. */
export function viewFor(where, items) {
  const kept = views()[where];
  if (kept === 'list' || kept === 'tiles') return kept;
  const branches = items.filter((i) => i.kind === 'folder' || i.kind === 'container').length;
  return items.length && branches / items.length >= 0.6 ? 'tiles' : 'list';
}

export function keepView(where, view) {
  try {
    localStorage.setItem(VIEW_KEY, JSON.stringify({ ...views(), [where]: view }));
  } catch {
    // A panel without storage starts each list in its default view.
  }
}

/** **A row's More** (ADR-0118 O): Lyrion's context menu for a row of its
 *  menus, sorted - `{title, favourite, links, entries, details}`. */
export const menuMore = (handle) => call(`/menus/more?at=${encodeURIComponent(handle)}`);

/** The same for one of the library's own rows, by its kind and id - with
 *  Simple navigation too. */
export const libraryMore = (kind, id) => call(`/library/more?kind=${encodeURIComponent(kind)}&id=${encodeURIComponent(id)}`);

/** Lyrion's favourite or an app's own entry, from a sheet. */
export const menuDo = (handle) => post('/menus/do', { handle });

/** Where each letter starts in a list: `{letters: {A: 0, B: 412, ...}}`. */
export const menuLetters = (handle) => call(`/menus/letters?at=${encodeURIComponent(handle)}`);
