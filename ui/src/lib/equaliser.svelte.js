// SPDX-License-Identifier: GPL-3.0-or-later
//
// The equaliser (ADR-0162; design/source/20, look 3a "Ridge"): what every
// surface draws from, the requests that change it, and the drawing itself -
// the line through the knobs, the colours, the glide between settings.
//
// The state is the core's (`/state`'s `equaliser`): this module keeps only
// what is drawn while a finger moves a band or a setting glides in.
import { derived } from 'svelte/store';
import { playback } from './state.js';

/** The equaliser for the output in use, or null with no output (or an older core). */
export const equaliser = derived(playback, ($s) => $s?.equaliser ?? null);

async function call(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const parsed = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(parsed.error ?? `HTTP ${response.status}`);
  return parsed;
}

/** `on`, `sel`, `gains` or `band` with `gain`, for the output in use. */
export const setEqualiser = (changes) => call('PUT', '/equaliser', changes);
export const saveEqualiser = (name) => call('POST', '/equaliser/settings', { name });
export const renameEqualiser = (key, name) =>
  call('PUT', `/equaliser/settings/${encodeURIComponent(key)}`, { name });
export const deleteEqualiser = (key) => call('DELETE', `/equaliser/settings/${encodeURIComponent(key)}`);
/** ADR-0197 G6: OPRA's headphones matching `q`, and one added as one of the owner's. */
export const searchHeadphones = (q) => call('GET', `/equaliser/headphones?q=${encodeURIComponent(q)}`);
export const addHeadphones = (id) => call('POST', '/equaliser/headphones', { id });

/** **The bands while a finger moves them**: one request in flight, and only
 *  the latest after it, as the volume slider sends - so a drag is heard as
 *  it happens and never queues up behind itself. */
export class BandSender {
  #inFlight = false;
  #queued = null;
  #onerror;

  constructor(onerror = () => {}) {
    this.#onerror = onerror;
  }

  send(gains) {
    this.#queued = gains.slice();
    if (!this.#inFlight) this.#next();
  }

  async #next() {
    const gains = this.#queued;
    if (gains == null) return;
    this.#queued = null;
    this.#inFlight = true;
    try {
      await setEqualiser({ gains });
    } catch (error) {
      this.#onerror(error);
    } finally {
      this.#inFlight = false;
    }
    if (this.#queued != null) this.#next();
  }
}

/** **Free bands while a finger moves them** (ADR-0197), sent as the ten are:
 *  one request in flight, the latest after it. */
export class PbandsSender {
  #inFlight = false;
  #queued = null;
  #onerror;

  constructor(onerror = () => {}) {
    this.#onerror = onerror;
  }

  send(pbands) {
    this.#queued = pbands;
    if (!this.#inFlight) this.#next();
  }

  async #next() {
    const pbands = this.#queued;
    if (pbands == null) return;
    this.#queued = null;
    this.#inFlight = true;
    try {
      await setEqualiser({ pbands });
    } catch (error) {
      this.#onerror(error);
    } finally {
      this.#inFlight = false;
    }
    if (this.#queued != null) this.#next();
  }
}

// ---- free bands (ADR-0197) ---------------------------------------------------

export const TYPES = ['peak', 'low_shelf', 'high_shelf'];
export const TYPE_NAMES = { peak: 'Peak', low_shelf: 'Low shelf', high_shelf: 'High shelf' };
export const F_MIN = 10;
export const F_MAX = 20000;
export const G_MAX = 20;
export const Q_MIN = 0.1;
export const Q_MAX = 20;
//: The graph's span: 20 Hz to 20 kHz, ±12 dB as the ten bands draw it; a
//: band past ±12 sits on the edge and its value says how far.
export const X_LO = 20;
export const X_HI = 20000;
export const SPAN = 12;

/** RBJ cookbook biquads, as CamillaDSP computes them (the core's
 *  `equaliser._coeffs`): a band's response in dB at `f`. */
export function bandDb(band, f, fs = 48000) {
  const { type, freq, gain, q } = band;
  if (!gain || freq >= fs / 2) return 0;
  const a = 10 ** (gain / 40);
  const w0 = (2 * Math.PI * freq) / fs;
  const c = Math.cos(w0);
  const alpha = Math.sin(w0) / (2 * q);
  let b0, b1, b2, a0, a1, a2;
  if (type === 'peak') {
    [b0, b1, b2, a0, a1, a2] = [1 + alpha * a, -2 * c, 1 - alpha * a, 1 + alpha / a, -2 * c, 1 - alpha / a];
  } else {
    const sq = 2 * Math.sqrt(a) * alpha;
    const s = type === 'low_shelf' ? 1 : -1;
    b0 = a * ((a + 1) - s * (a - 1) * c + sq);
    b1 = s * 2 * a * ((a - 1) - s * (a + 1) * c);
    b2 = a * ((a + 1) - s * (a - 1) * c - sq);
    a0 = (a + 1) + s * (a - 1) * c + sq;
    a1 = -s * 2 * ((a - 1) + s * (a + 1) * c);
    a2 = (a + 1) + s * (a - 1) * c - sq;
  }
  const w = (2 * Math.PI * f) / fs;
  const [cw, sw, c2, s2] = [Math.cos(w), Math.sin(w), Math.cos(2 * w), Math.sin(2 * w)];
  const nr = b0 + b1 * cw + b2 * c2;
  const ni = -(b1 * sw + b2 * s2);
  const dr = a0 + a1 * cw + a2 * c2;
  const di = -(a1 * sw + a2 * s2);
  return 10 * Math.log10((nr * nr + ni * ni) / (dr * dr + di * di));
}

/** Where a frequency sits across the graph, 0 to 1 (log). */
export const xOf = (f) => Math.log(f / X_LO) / Math.log(X_HI / X_LO);
/** The frequency at 0 to 1 across the graph. */
export const fOf = (x) => X_LO * (X_HI / X_LO) ** Math.max(0, Math.min(1, x));

/** **The true response** of free bands, in a 1000 × `height` box where 0 dB
 *  is the middle and ±12 the edges: `line`, and `area` closed on 0 dB. */
export function response(bands, height = 240, points = 240) {
  const mid = height / 2;
  const perDb = mid / SPAN;
  const out = [];
  for (let i = 0; i <= points; i++) {
    const x = i / points;
    const f = fOf(x);
    const db = bands.reduce((sum, b) => sum + bandDb(b, f), 0);
    out.push(`${(x * 1000).toFixed(1)} ${(mid - Math.max(-SPAN - 2, Math.min(SPAN + 2, db)) * perDb).toFixed(1)}`);
  }
  const line = `M${out.join(' L')}`;
  return { line, area: `${line} L1000 ${mid} L0 ${mid} Z` };
}

/** 80 Hz, 1.2 kHz, 10 kHz. */
export function freqText(f, unit = true) {
  const t = f >= 1000 ? `${+(f / 1000).toFixed(f >= 10000 ? 1 : 2)}${unit ? '\u00a0kHz' : 'k'}`
    : `${Math.round(f)}${unit ? '\u00a0Hz' : ''}`;
  return t;
}
/** +3.0, −2.5 (a real minus). */
export const gainText = (g) => `${g > 0 ? '+' : g < 0 ? '−' : ''}${Math.abs(g).toFixed(1)}`;
export const qText = (q) => `Q\u00a0${q.toFixed(q < 10 ? 2 : 1).replace(/0$/, '')}`;

/** **The steps** a stepper or the D-pad takes: a semitone for frequency,
 *  0.5 dB for gain, a sixth of an octave's ratio for width; rounded to what
 *  the core keeps. */
export function stepFreq(f, dir) {
  const next = f * 2 ** (dir / 12);
  const round = next >= 1000 ? 10 : next >= 100 ? 1 : 0.1;
  return Math.max(F_MIN, Math.min(F_MAX, Math.round(next / round) * round));
}
export const stepGain = (g, dir) => Math.max(-G_MAX, Math.min(G_MAX, Math.round((g + dir * 0.5) * 2) / 2));
export const stepQ = (q, dir) => Math.max(Q_MIN, Math.min(Q_MAX, Math.round(q * 2 ** (dir / 6) * 100) / 100));

/** A new band where it is most needed: a peak at 0 dB in the widest gap
 *  between the bands there are. */
export function freeBand(bands) {
  const xs = [0, ...bands.map((b) => xOf(b.freq)).sort((a, b) => a - b), 1];
  let at = 0.5;
  let widest = -1;
  for (let i = 0; i < xs.length - 1; i++) {
    if (xs[i + 1] - xs[i] > widest) {
      widest = xs[i + 1] - xs[i];
      at = (xs[i] + xs[i + 1]) / 2;
    }
  }
  return { type: 'peak', freq: stepFreq(fOf(at), 0), gain: 0, q: 1 };
}

// ---- the drawing -------------------------------------------------------------

export const MIN = -12;
export const MAX = 12;
export const clamp = (g) => Math.max(MIN, Math.min(MAX, Math.round(g)));

/** A gain as the design writes it: +4, −1 (a real minus), 0. */
export function fmt(value) {
  const v = Math.round(value);
  return v > 0 ? `+${v}` : v < 0 ? `−${Math.abs(v)}` : '0';
}

/** A headroom in dB: 5 dB, 2.5 dB. */
//: The number and its unit kept on one line (a no-break space).
export const dbText = (h) => `${h % 1 ? h.toFixed(1) : String(h)}\u00a0dB`;

const BOOST_LOW = [239, 143, 122];
const BOOST_HIGH = [242, 179, 94];
const CUT_LOW = [127, 176, 220];
const CUT_HIGH = [164, 140, 232];
const ZERO = 'var(--ink-quiet)';
const mix = (a, b, t) => a.map((v, j) => Math.round(v + (b[j] - v) * t));

/** **A band's value colour** (the design's): a boost warms from coral to
 *  amber, a cut deepens from blue to violet, by |g| / 12; 0 is pale. */
export function valueInk(value) {
  const g = Math.round(value);
  const t = Math.min(1, Math.abs(g) / 12);
  if (g > 0) return `rgb(${mix(BOOST_LOW, BOOST_HIGH, t).join(',')})`;
  if (g < 0) return `rgb(${mix(CUT_LOW, CUT_HIGH, t).join(',')})`;
  return ZERO;
}

/** **The line through the knobs**, in a 1000 × 240 box where 0 dB is the
 *  middle and each band sits at the centre of its tenth: a monotone cubic
 *  (Fritsch-Carlson), so it never dips or overshoots between two bands;
 *  flat out to both edges. `area` closes it on 0 dB, for the fill. */
export function ridge(gains, height = 240) {
  const n = gains.length;
  const h = 1000 / n;
  const mid = height / 2;
  const perDb = mid / 12;
  const y = gains.map((v) => mid - v * perDb);
  const d = [];
  for (let i = 0; i < n - 1; i++) d.push((y[i + 1] - y[i]) / h);
  const m = y.map((_, i) => (i === 0 || i === n - 1 || d[i - 1] * d[i] <= 0) ? 0 : (2 * d[i - 1] * d[i]) / (d[i - 1] + d[i]));
  const f = (v) => v.toFixed(1);
  let line = `M0 ${f(y[0])} L${f(h / 2)} ${f(y[0])}`;
  for (let i = 0; i < n - 1; i++) {
    const x0 = i * h + h / 2;
    const x1 = x0 + h;
    line += ` C${f(x0 + h / 3)} ${f(y[i] + (m[i] * h) / 3)} ${f(x1 - h / 3)} ${f(y[i + 1] - (m[i + 1] * h) / 3)} ${f(x1)} ${f(y[i + 1])}`;
  }
  line += ` L1000 ${f(y[n - 1])}`;
  return { line, area: `${line} L1000 ${mid} L0 ${mid} Z` };
}

/** **The glide between settings** (the design's): each band eases from where
 *  it is drawn to its new level over 380 ms, ease-out cubic, band i starting
 *  32 ms × i after the lowest. Only the drawing moves; the setting is chosen
 *  at once. `drawn` is null when nothing glides. */
export class Glide {
  drawn = $state(null);
  #raf = 0;

  static DURATION = 380;
  static STEP = 32;

  to(from, target) {
    cancelAnimationFrame(this.#raf);
    const start = this.drawn ?? from;
    if (!start || start.every((v, i) => v === target[i])) {
      this.drawn = null;
      return;
    }
    // The first frame draws the old levels, not the new ones.
    this.drawn = start.slice();
    const t0 = performance.now();
    const ease = (x) => 1 - Math.pow(1 - x, 3);
    const end = (target.length - 1) * Glide.STEP + Glide.DURATION;
    const tick = (now) => {
      const elapsed = now - t0;
      if (elapsed >= end) {
        this.drawn = null;
        return;
      }
      this.drawn = target.map((v, i) => {
        const k = Math.max(0, Math.min(1, (elapsed - i * Glide.STEP) / Glide.DURATION));
        return start[i] + (v - start[i]) * ease(k);
      });
      this.#raf = requestAnimationFrame(tick);
    };
    this.#raf = requestAnimationFrame(tick);
  }

  stop() {
    cancelAnimationFrame(this.#raf);
    this.drawn = null;
  }
}

const NOUN = { DAC: 'DAC', Optical: 'optical output', Headphones: 'headphone jack', 'USB DAC': 'USB DAC' };

/** What the output is called in the crumbs: *the DAC, HiFiBerry DAC+ HD*;
 *  HDMI by its own name, *HDMI 1*. */
export function outputPhrase(output) {
  if (!output) return '';
  const { kind, name } = output;
  if (kind === 'HDMI') return name;
  const noun = NOUN[kind] ?? kind;
  return name.toLowerCase() === noun.toLowerCase() ? `the ${noun}` : `the ${noun}, ${name}`;
}

/** The output in a word, for the bar's crumb: *DAC*, *HDMI*, *Optical*. */
export const outputShort = (output) => (output ? (output.kind === 'Headphones' ? 'Jack' : output.kind) : '');

/** **The headroom note** (ADR-0162 D3; the curve and 3 dB more whenever a
 *  band is off 0 dB, amended 2026-12-05), and what stands in its place:
 *  `{ badge, text, amber }`. */
export function note(eq) {
  if (!eq.on && keptBy(eq)) return { badge: 'Off', text: `Off. ${keptBy(eq)}`, amber: false };
  if (!eq.on) return { badge: 'Off', text: 'Off. The sound is untouched, bit-perfect.', amber: false };
  if (eq.dsd) {
    return { badge: 'DSD', text: 'DSD plays untouched. The equaliser stands aside for this track and is back for the next PCM one.', amber: false };
  }
  const h = eq.headroom_db;
  if (h > 0 && eq.fixed) {
    return {
      badge: `−${dbText(h)}`,
      text: `Lowered by ${dbText(h)} so it does not clip. With Fixed volume the music plays ${dbText(h)} quieter: turn the amplifier up to match.`,
      amber: true,
    };
  }
  if (h > 0) return { badge: `−${dbText(h)}`, text: `Lowered by ${dbText(h)} so it does not clip${givenBack(eq)}`, amber: false };
  return { badge: '0 dB', text: 'Every band at 0, so nothing is lowered.', amber: false };
}

/**
 * ADR-0162 D3 as amended: the volume gives the lowering back, all of it up
 * to `given_up_to` per cent of the slider. A core that does not say ends
 * the sentence as the design had it.
 */
function givenBack(eq) {
  if (!eq.gives_back) return '.';
  // One line on the bars: the part that matters inside 80 characters.
  if (eq.given_up_to == null || eq.given_up_to >= 100) return '; the volume gives it back at any level.';
  return `; the volume gives it back up to ${eq.given_up_to}%.`;
}

const KEPT = { balance: 'balance', loudness: 'loudness', crossfeed: 'crossfeed', room: 'room correction' };

/** **What keeps the stage in the path with the equaliser off** (ADR-0197):
 *  the sentence, or '' when nothing does and the output is bit-perfect. */
export function keptBy(eq) {
  const parts = (eq?.stage_kept_by ?? []).map((k) => KEPT[k]).filter(Boolean);
  if (!parts.length) return '';
  const list = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}`;
  return `Not bit-perfect: ${list} ${parts.length === 1 ? 'is' : 'are'} in use.`;
}

/** The setting in use as the quick change names it: *Rock · preset*. */
export function stateLine(eq) {
  if (!eq.on) return { text: keptBy(eq) ? 'Off' : 'Off · bit-perfect', amber: false };
  if (eq.dsd) return { text: `${eq.name ?? 'Flat'} · stands aside while DSD plays`, amber: false };
  if (eq.sel === 'custom') return { text: 'Custom · not saved', amber: true };
  const own = eq.own.some((o) => o.key === eq.sel);
  return { text: `${eq.name ?? 'Flat'} · ${own ? 'yours' : 'preset'}`, amber: false };
}

/** The quick change's shorter note: nothing when there is nothing to say. */
export function quickNote(eq) {
  if (!eq.on) return { text: '', amber: false };
  if (eq.dsd) return { text: 'DSD plays untouched. The equaliser is back for the next PCM track.', amber: false };
  const h = eq.headroom_db;
  if (h > 0 && eq.fixed) {
    return { text: `Lowered by ${dbText(h)} so it does not clip. With Fixed volume, turn the amplifier up ${dbText(h)} to match.`, amber: true };
  }
  if (h > 0 && eq.gives_back) {
    // Given back: as loud as Flat, so there is only the top to speak of.
    if (eq.given_up_to == null || eq.given_up_to >= 100) return { text: '', amber: false };
    return { text: `As loud as Flat up to ${eq.given_up_to}% of the volume; above it, up to ${dbText(h)} quieter so it does not clip.`, amber: false };
  }
  if (h > 0) return { text: `Lowered by ${dbText(h)} so it does not clip.`, amber: false };
  return { text: '', amber: false };
}
