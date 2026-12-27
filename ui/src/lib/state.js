// SPDX-License-Identifier: GPL-3.0-or-later
//
// The playback model, as a store fed by the WebSocket - ADR-0023: "views
// subscribe; nothing reads the socket directly." This module is the only
// thing in the UI that knows a socket exists.
//
// Reconnection matters more here than in an ordinary web app: the panel's
// Chromium is expected to stay up for months without restarting (Phase 4
// criterion 1), so it will outlive any number of gexis-core restarts. A
// page that needed reloading after a daemon restart would quietly become a
// screen showing stale state with no way for anyone to notice.
import { writable, derived } from 'svelte/store';

/** Raw payload from `/state`, or null before the first frame arrives.
 *
 * Named `playback`, not `state`: Svelte 5 has a `$state` rune, and a store
 * called `state` makes every `$state` in every component ambiguous - the
 * compiler warns about exactly this. Renamed once here rather than in
 * every component that will import it. */
export const playback = writable(null);

/** 'connecting' | 'open' | 'reconnecting' - for showing the connection honestly. */
export const connection = writable('connecting');
/** How often the socket has opened again after losing the core (ADR-0199
 *  E1): a core that restarted has forgotten what the panel told it. */
export const reopened = writable(0);
let lost = false;

const RECONNECT_MIN_MS = 500;
const RECONNECT_MAX_MS = 5000;

let socket = null;
let retryDelay = RECONNECT_MIN_MS;
let retryTimer = null;

function socketUrl() {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${location.host}/state`;
}

/** The track's `position_at`: when it was at `position`, on this page's clock.
 *  The core says how long ago that was (`position_age`). */
function stamped(state) {
  if (state?.metadata) state.metadata.position_at = performance.now() - (state.position_age ?? 0) * 1000;
  return state;
}

export function connect() {
  clearTimeout(retryTimer);
  retryTimer = null;
  const ws = new WebSocket(socketUrl());
  socket = ws;

  ws.addEventListener('open', () => {
    connection.set('open');
    retryDelay = RECONNECT_MIN_MS;
    if (lost) reopened.update((n) => n + 1);
    lost = false;
  });

  ws.addEventListener('message', (event) => {
    try {
      playback.set(stamped(JSON.parse(event.data)));
    } catch {
      // A frame we cannot parse is a bug on the publishing side; dropping
      // it keeps the last good state on screen rather than blanking it.
    }
  });

  ws.addEventListener('close', () => {
    // A socket already replaced (reconnected when the page came back) says
    // nothing about the connection any more.
    if (ws !== socket) return;
    lost = true;
    connection.set('reconnecting');
    retryTimer = setTimeout(connect, retryDelay);
    // Backing off matters because the common cause of a close is the
    // daemon restarting, which takes seconds - a tight retry loop would
    // hammer it through its own startup.
    retryDelay = Math.min(retryDelay * 2, RECONNECT_MAX_MS);
  });

  ws.addEventListener('error', () => ws.close());
}

//: **Back in front, connected at once** (George, 2026-10-11: the test pattern
//: "didn't work" the first time). A phone's browser drops this socket while
//: it is in the background and freezes the retry; brought back, the page
//: waited out its back-off - seven seconds on sofapi, during which every
//: press of *Show the test pattern* looked like nothing, since the sheet
//: hears the pattern is up through this socket.
//:
//: **And after a while away, a fresh socket even if this one says open**
//: (George, 2026-10-28: the group's mute "doesn't work from the first
//: try"). A phone asleep misses the close: sofapi dropped the phone's socket
//: at 10:08:40, the phone came back still holding it as open, and for 68 s
//: every mute it sent was done but never heard of, so each tap sent mute
//: again. A new socket costs one snapshot.
const STALE_AFTER_MS = 5000;
if (typeof document !== 'undefined') {
  let hiddenAt = null;
  const reconnectNow = () => {
    if (document.visibilityState !== 'visible') {
      hiddenAt ??= Date.now();
      return;
    }
    const away = hiddenAt === null ? 0 : Date.now() - hiddenAt;
    hiddenAt = null;
    if (!socket) return;
    const held = socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING;
    if (held && away < STALE_AFTER_MS) return;
    const old = socket;
    retryDelay = RECONNECT_MIN_MS;
    connect();
    // Its close says nothing now: `connect` replaced it.
    if (held) old.close();
  };
  document.addEventListener('visibilitychange', reconnectNow);
  window.addEventListener('pageshow', reconnectNow);
  window.addEventListener('online', reconnectNow);
}

/** Convenience views, so components never reach into the payload shape. */
export const active = derived(playback, ($s) => $s?.active ?? null);
export const metadata = derived(playback, ($s) => $s?.metadata ?? null);
export const availability = derived(playback, ($s) => $s?.available ?? {});
export const volume = derived(playback, ($s) => $s?.volume ?? null);
// ADR-0046: published, never inferred. A renderer that has not reported
// its level yet looks exactly like fixed output from here, which is why
// `!volume` was the wrong test and drew a disabled slider for both.
export const fixedOutput = derived(playback, ($s) => $s?.fixed_output === true);
//: ADR-0165: muted with Fixed volume - null where there is no such mute.
export const fixedMute = derived(playback, ($s) => $s?.fixed_mute ?? null);
// ADR-0055 §6: whether this output's chain can feed the visualiser at all.
// Absent (an older core) means yes, which is what every output but HDMI is.
export const meters = derived(playback, ($s) => $s?.meters !== false);
export const handoff = derived(playback, ($s) => $s?.handoff ?? null);
/** What each renderer has (ADR-0037 §2's static layer), by renderer id. */
export const capabilities = derived(playback, ($s) => $s?.capabilities ?? {});

/** **ADR-0086: how each source presents itself**, from its manifest - name,
 *  accent, status line, mark URL. Keyed by id, because every screen that
 *  wants it has an id in hand and none of them wants a list.
 *
 *  The three built-ins are in here on the same footing as any plugin. That is
 *  the point: a screen that reads this draws a renderer it has never heard of
 *  without being edited, and the path is exercised on every boot rather than
 *  being a fallback nobody runs. */
export const sources = derived(playback, ($s) =>
  Object.fromEntries(($s?.sources ?? []).map((source) => [source.id, source])),
);
/** What the active renderer can do right now (ADR-0037 §2's "can now"). */
export const available = derived(playback, ($s) => $s?.controls?.available ?? []);
/** The active renderer's own shuffle (bool) and repeat ('off'|'all'|'one'). */
export const shuffle = derived(playback, ($s) => $s?.controls?.shuffle ?? null);
export const repeat = derived(playback, ($s) => $s?.controls?.repeat ?? null);
/** What LMS has queued, for the rail on now playing; null for the renderers
 *  that have no queue (ADR-0038 §1). */
export const queue = derived(playback, ($s) => $s?.queue ?? null);
/** A Bluetooth pairing request waiting for an answer (ADR-0045), or null.
 *  **The frame lives and dies by this**, not by its own countdown: the agent
 *  is holding BlueZ's handshake open and it is the one that lets go. */
export const pairing = derived(playback, ($s) => $s?.pairing ?? null);
// ADR-0100 as amended: what each plugin's download is doing, live.
export const components = derived(playback, ($s) => $s?.components ?? {});
//: ADR-0101: what the panel shows, and the phone's last idle request.
export const panel = derived(playback, ($s) => $s?.panel ?? { visualiser: false, idle: false, idle_request: null, lyrics: false, view_request: null });

/** ADR-0104: first-boot setup and the setup network, or null before the core
 *  has decided. Never carries the password: the panel asks `/setup/status`
 *  for that over loopback (`setupPassword`). */
export const setup = derived(playback, ($s) => $s?.setup ?? null);
//: ADR-0110: what the updater is doing - the modal's steps, and `active`,
//: which locks the panel while an install runs.
export const update = derived(playback, ($s) => $s?.update ?? null);
//: **The moment Update (or Continue) is tapped** (George, 2026-10-15, on the bar: "first
//: the small modal is shown and then after a few seconds the full screen
//: overlay takes over. We should go directly to the overlay"). The lock
//: waited for the updater to report `active`, a few seconds after the tap;
//: the panel raises it on this instead.
export const updateAsked = writable(0);
//: ADR-0109 decision 5: Keep this screen? - asked while a newly chosen
//: screen waits for a touch on the panel.
export const screenConfirm = derived(playback, ($s) => $s?.screen_confirm ?? null);
export const answerScreen = (answer) => post(`/screen/${answer}`);
//: ADR-0109, amended 2026-10-03: a different screen attached at start.
export const screenNew = derived(playback, ($s) => $s?.screen_new ?? null);
export const answerNewScreen = (answer) => post(`/screen-new/${answer}`);
//: ADR-0126: the hardware report's test pattern, and what the taps measured.
export const screenCheck = derived(playback, ($s) => $s?.screen_check ?? null);
export const showScreenCheck = (show) => post('/hardware-report/screen', { show });
export const sendScreenCheck = (result) => post('/hardware-report/screen/result', result);
//: ADR-0149: first use's part 2 - `pending` while it is owed, else null.
export const personalise = derived(playback, ($s) => $s?.personalise ?? null);
export const personaliseLater = () => post('/personalise/later');
//: ADR-0128: the first start after setup, until it has settled.
export const settling = derived(playback, ($s) => $s?.settling ?? null);
export const settlingDone = () => post('/settling/done');
export const settlingHide = () => post('/settling/hide');
//: ADR-0132: a factory reset was confirmed and the player is restarting into
//: it. Latched for the life of the page: once the player goes, the socket
//: drops and later frames would say nothing - the screen must stay, with how
//: to reach setup. A page loaded after the restart starts fresh.
export const resetting = writable(false);
playback.subscribe(($s) => {
  if ($s?.resetting) resetting.set(true);
});

/** The setup network's password, which the core gives to the panel only. */
export async function setupPassword() {
  const r = await fetch('/setup/status');
  if (!r.ok) throw new Error(`setup status ${r.status}`);
  return (await r.json()).password ?? null;
}

/**
 * Commands go over REST, never the socket (ADR-0028). Returns the parsed
 * body on success and throws with the server's own message on failure -
 * "LMS unreachable" has to reach the user, which is the whole reason that
 * record chose REST.
 */
async function post(path, body, signal) {
  const response = await fetch(path, {
    method: 'POST',
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
  const parsed = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(parsed.error ?? `HTTP ${response.status}`);
  return parsed;
}

export const activate = (rendererId) => post(`/renderer/${rendererId}/activate`);
export const setVolume = (percent) => post('/volume', { percent });
export const setMute = (muted) => post('/volume/mute', { muted });

/** ADR-0037: to whichever renderer is active. The result arrives on /state;
 *  the button shows what the renderer reports, never what was pressed. */
export const sendTransport = (command, body) => post(`/transport/${command}`, body);

/** Phase 5 criterion 8: the Visualization button raises the Peppy screen. */
export const showPeppy = () => post('/peppy/show');
export const hidePeppy = () => post('/peppy/hide');
//: ADR-0101: the phone's idle toggle, and the panel saying what it shows.
export const requestIdle = (show) => post(`/panel/idle/${show ? 'show' : 'hide'}`);
/** ADR-0135: the panel's screen off (`true`) or back on. */
export const requestStandby = (off) => post(`/panel/standby/${off ? 'on' : 'off'}`);
/** ADR-0156: the Home Assistant dashboard up or down. `by: 'schedule'` is the
 *  panel putting it up in place of the idle screen, which the schedule's end
 *  takes down again; anything else is a person's. */
/** ADR-0157: a real tap, text or key on the panel, over a framed page. */
export const panelInput = (input) => post('/panel/input', input);
export const requestDashboard = (show, by) =>
  post(`/panel/dashboard/${show ? 'show' : 'hide'}${by === 'schedule' ? '?by=schedule' : ''}`);
// ADR-0176: a page from Home Assistant taken down by a touch or a key on
// the panel (`by`), which the core takes from the panel only.
export const hidePage = (by) =>
  post(`/panel/page/hide${by === 'touch' || by === 'key' ? `?by=${by}` : ''}`);
// `{ idle }`, `{ lyrics }` or both: what the panel shows (ADR-0101).
export const reportShown = (shown) => post('/panel/shown', shown);
// ADR-0101 as amended 2026-10-05: 'home', 'now', 'lyrics', 'track' or
// 'minimise'.
export const goTo = (to) => post(`/panel/go/${to}`);
//: ADR-0161: a D-pad key on the panel - the phone's remote (ADR-0164) sends
//: them as Home Assistant's D-pad does.
export const pressKey = (key, signal) => post('/panel/key', { key }, signal);

/** Accept or reject the open pairing request. A 409 means the window closed
 *  while the finger was moving - the answer did not land, and the frame has
 *  already been told so by `pairing` changing under it. */
export const answerPairing = (accept) => post(`/bluetooth/pairing/${accept ? 'accept' : 'reject'}`);

/** The daemon cannot see touches - they land in whichever window owns the
 *  screen - so the panel tells it, to restart the unattended-playback timer
 *  (ADR-0036). Fire and forget: a failed report must never block a tap. */
export function reportTouch() {
  fetch('/touch', { method: 'POST' }).catch(() => {});
}

/** ADR-0043: the boot animation is held until the panel has actually drawn
 *  something, rather than being dropped when the kiosk unit goes active -
 *  the panel is still a second or two from its first frame at that point,
 *  and that gap is where a flash of black would show.
 *
 *  Fire and forget, and safe to call again: a reload reports a first frame
 *  a second time and the daemon treats that as a no-op. */
export function reportPainted() {
  fetch('/panel/painted', { method: 'POST' }).catch(() => {});
}
