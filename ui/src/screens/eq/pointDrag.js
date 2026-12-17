// SPDX-License-Identifier: GPL-3.0-or-later
//: **A parametric point held** (ADR-0199 A6): it moves once the finger has
//: travelled `DRAG_PX` (where the panel's sliders decide), then by the
//: finger's travel from where it was - never to the finger's place.
export const DRAG_PX = 8;

/** `at`: the point's place on the plot, 0-1 across and down; `rect`: the
 *  plot's box. `move(event)` gives its new place, or null before a drag. */
export function holdPoint(event, at, rect) {
  const x0 = event.clientX;
  const y0 = event.clientY;
  let moving = false;
  return {
    move(e) {
      const dx = e.clientX - x0;
      const dy = e.clientY - y0;
      if (!moving && Math.hypot(dx, dy) < DRAG_PX) return null;
      moving = true;
      return { x: at.x + dx / rect.width, y: at.y + dy / rect.height };
    },
  };
}
