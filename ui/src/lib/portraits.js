// SPDX-License-Identifier: GPL-3.0-or-later
//
// **Portraits in Lyrion's artist lists** (ADR-0118 P, Phase 40): asked for
// only as a row comes into view (or nearly), twenty at a time, as the
// library's Album Artists asks for its cards (ADR-0040 §1, ADR-0068) - a
// list of thousands is neither read nor kept whole. A row with none keeps
// its initials. The answers land in `artistPhotos`, shared with the
// library's own screens.
import { get } from 'svelte/store';
import { artistPhotos, loadArtistPhotos } from './library.js';

const BATCH = 20;
let queue = new Set();
let timer = null;
let loading = false;

async function drain() {
  if (loading) return;
  loading = true;
  try {
    while (queue.size) {
      const ids = [...queue].slice(0, BATCH);
      for (const id of ids) queue.delete(id);
      await loadArtistPhotos(ids);
    }
  } finally {
    loading = false;
  }
}

/** Asks for an artist's portrait, coalesced with the others in view. */
export function wantPortrait(id) {
  if (id == null || get(artistPhotos)[id] !== undefined || queue.has(id)) return;
  queue.add(id);
  clearTimeout(timer);
  timer = setTimeout(drain, 120);
}

/** `use:portrait={id}` on a row: its portrait once it is on screen. */
export function portrait(node, id) {
  let current = id;
  const io = new IntersectionObserver((seen) => {
    if (seen.some((e) => e.isIntersecting)) wantPortrait(current);
  }, { rootMargin: '300px' });
  io.observe(node);
  return {
    update(next) {
      current = next;
    },
    destroy: () => io.disconnect(),
  };
}
