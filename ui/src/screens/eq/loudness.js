// SPDX-License-Identifier: GPL-3.0-or-later
//: Loudness's slider (ADR-0197 G10, G12): position 0 is Off, then 1 to
//: 20 dB in 0.5 dB steps.
export const STEPS = 39;
export const dbOf = (k) => 1 + (k - 1) / 2;
export const stepOf = (on, db) => (on ? Math.min(STEPS, Math.max(1, Math.round((Number(db) - 1) * 2) + 1)) : 0);

/** **Each let-go builds on the value being applied** (ADR-0199 A5): what
 *  was sent and is not yet heard back, else the core's word (`core`:
 *  `{ on, db }`). */
export function loudnessSends() {
  let sent = null;
  let count = 0;
  return {
    /** The step sent and not yet heard back; null: none. */
    get wanted() {
      return sent ? stepOf(sent.on, sent.db) : null;
    },
    heard(core) {
      if (sent && core.on === sent.on && stepOf(true, core.db) === stepOf(true, sent.db)) sent = null;
    },
    forget() {
      sent = null;
    },
    /** The number of the last change made, for `failed`. */
    get latest() {
      return count;
    },
    /** Change `n` was refused: forgotten only if no later one was made -
     *  a later let-go stands (review of ADR-0199 A5, 2026-12-17). */
    failed(n) {
      if (n === count) sent = null;
    },
    /** The changes for a let-go at step `k`; null when there are none. */
    change(k, core) {
      const base = sent ?? core;
      if (k === stepOf(base.on, base.db)) return null;
      const changes = {};
      if (k === 0) changes.loudness = false;
      else {
        if (!base.on) changes.loudness = true;
        if (dbOf(k) !== Number(base.db)) changes.loudness_strength = dbOf(k);
      }
      sent = { on: k > 0, db: k > 0 ? dbOf(k) : Number(base.db) };
      count += 1;
      return changes;
    },
  };
}
