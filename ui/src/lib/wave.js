// SPDX-License-Identifier: GPL-3.0-or-later
//
// The song's waveform as a shape (ADR-0201): plain numbers in, an SVG path
// out, for the solid shape and the separate bars, and every moment between
// one shape and the next. `null` for the values is the plain bar.

/** The level (0-1) at `x` (0-1) along `values` (0-100). */
export function level(values, x) {
  const at = Math.max(0, Math.min(1, x)) * (values.length - 1);
  const i = Math.floor(at);
  return (values[i] + ((values[i + 1] ?? values[i]) - values[i]) * (at - i)) / 100;
}

/** How far the place `x` is at `t` (0-1): a sweep from left to right. */
export function grown(x, t) {
  const e = Math.max(0, Math.min(1, t * 1.6 - x * 0.6));
  return 1 - (1 - e) ** 3;
}

const mix = (a, b, e) => a + (b - a) * e;

/** `from` turning into `to` at `t`, `width` by `height`, the plain bar
 *  `plain` high. */
export function solid({ from, to, t, width, height, plain, step = 2 }) {
  const c = height / 2, r = plain / 2;
  const n = Math.max(2, Math.round(width / step));
  const up = [], down = [];
  const half = (values, x) => {
    if (values) return Math.max(0.75, level(values, x) * c);
    const edge = Math.min(r, x * width, (1 - x) * width);
    return Math.sqrt(Math.max(0, r * r - (r - edge) ** 2));
  };
  for (let i = 0; i <= n; i += 1) {
    const x = i / n;
    const h = mix(half(from, x), half(to, x), grown(x, t));
    up.push(`${(x * width).toFixed(1)} ${(c - h).toFixed(2)}`);
    down.push(`${(x * width).toFixed(1)} ${(c + h).toFixed(2)}`);
  }
  return `M${up.concat(down.reverse()).join('L')}Z`;
}

/** The same as bars `bar` wide with `gap` between; plain, they touch. */
export function bars({ from, to, t, width, height, plain, bar, gap }) {
  const c = height / 2, r = plain / 2;
  const n = Math.max(1, Math.floor((width + gap) / (bar + gap)));
  const pitch = width / n;
  let d = '';
  for (let i = 0; i < n; i += 1) {
    const x = (i + 0.5) / n;
    const e = grown(x, t);
    // 0 while plain, 1 as a bar of its own.
    const own = mix(from ? 1 : 0, to ? 1 : 0, e);
    const w = mix(pitch, bar, own);
    const q = (w / 2) * own;
    const half = (values) => (values ? Math.max(bar / 2, level(values, x) * c) : r);
    const h = Math.max(q, mix(half(from), half(to), e));
    const left = (i + 0.5) * pitch - w / 2, arc = q.toFixed(2), flat = (w - 2 * q).toFixed(2);
    d += `M${left.toFixed(2)} ${(c - h + q).toFixed(2)}a${arc} ${arc} 0 0 1 ${arc} -${arc}h${flat}a${arc} ${arc} 0 0 1 ${arc} ${arc}`
      + `V${(c + h - q).toFixed(2)}a${arc} ${arc} 0 0 1 -${arc} ${arc}h-${flat}a${arc} ${arc} 0 0 1 -${arc} -${arc}Z`;
  }
  return d;
}
