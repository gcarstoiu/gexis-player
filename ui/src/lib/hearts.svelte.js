// SPDX-License-Identifier: GPL-3.0-or-later
//
// **Radio's heart, for stations outside Radio** (ADR-0118 K, Phase 40): a
// Lyrion station kept among the player's own favourites as a station added
// by its address is (the core gives it `{id, name, url, logo, listed}`).
// RadioScreen's own toggle, shared: a tap shows at once, the core's answer
// follows. No hearts while the favourites cannot be read (internet radio
// off).
import { addFavourite, favourites, refreshFavourites, removeFavourite, wantFavourites } from './radio.js';

export function hearts() {
  let ids = $state(null);
  let wanted = $state({});
  const stop = favourites.subscribe(($f) => (ids = $f ? new Set($f.map((s) => s.id)) : null));
  wantFavourites();
  return {
    /** Whether hearts are shown at all. */
    get on() {
      return ids !== null;
    },
    has(station) {
      return wanted[station.id] ?? (ids ? ids.has(station.id) : false);
    },
    async toggle(station) {
      const want = !this.has(station);
      wanted = { ...wanted, [station.id]: want };
      try {
        if (want) await addFavourite(station);
        else await removeFavourite(station.id);
        await refreshFavourites();
      } catch (err) {
        console.info('radio:', err.message);
      } finally {
        const { [station.id]: _, ...rest } = wanted;
        wanted = rest;
      }
    },
    stop,
  };
}
