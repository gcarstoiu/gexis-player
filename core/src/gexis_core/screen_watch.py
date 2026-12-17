# SPDX-License-Identifier: GPL-3.0-or-later
"""**A new screen, noticed at start** (ADR-0109, amended 2026-10-03; George:
*"Upon boot couldn't we detect that a new display was connected and give the
user the choice to keep the new resolution?"*, then all three decisions as
recommended).

When a screen is kept, what it reported is remembered: EDID maker, name and
preferred mode. At each start what is attached is compared with that, and a
different screen is asked about - by name when a tested model is recognised,
by its size otherwise. **Not the touch controller**: a USB stick plugged in
would read as a new screen; it still counts toward recognising a model
(`screen_detect.suggest`). "Not now" is remembered for that screen. A player
that has nothing remembered yet - one updating to this - takes what is
attached as what was kept, and asks nothing.

**Every new screen is switched to before the panel starts** (amended again
2026-10-04; George, after the bars: *"we know the screen resolution so we
should render in that resolution already, asking the user whether to keep it
or not. If the display gets garbled up, after the 2 minutes we restart with
the previous setting in place. Also for resolutions like the bar's we should
put it into landscape automatically ... these apply on the go changes and not
when the setup takes care of things"*). `gexis-screen-check.service` runs
`at_start` before the core and the panel: the recognised model, else the one
listed model of that size, else the screen laid out from its own mode
(`screens.other`) - and the panel's first frame is the new screen's, with
Keep. A change of the kernel's mode (a bar's `video=`) restarts the device
first, before anything is drawn.

**Formerly: a recognised screen is switched to, not asked about** (amended 2026-10-04;
George: *"if we know that another display was connected why not show directly
in the correct resolution and ask the user to keep it?"*). The core does the
switching; this remembers that it was **tried**, so a switch that went back
- not kept, or no touch - is asked about at the next start instead of tried
again, and again.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from . import screen_detect, screens

logger = logging.getLogger(__name__)

STATE = Path("/var/lib/gexis/screen-seen.json")


def key(seen: screen_detect.Seen) -> list | None:
    """What makes a screen this screen, or None when nothing readable is
    attached (no EDID: nothing to tell one screen from another by).

    **A DSI panel by its port and its controller** (ADR-0158): no EDID, so
    `["DSI", <its panel controller's driver or None>, <its mode>]` - enough
    to see that a DSI panel has come where an HDMI screen was, or another
    kind of DSI panel; nothing tells two of one kind apart, and nothing
    needs to: they apply the same thing."""
    if not seen.connected or seen.preferred is None:
        return None
    size = f"{seen.preferred[0]}x{seen.preferred[1]}"
    if seen.dsi:
        known = {fp.panel for fp in screen_detect.FINGERPRINTS.values() if fp.panel}
        return ["DSI", next((d for d in seen.panel if d in known), None), size]
    if not (seen.edid_maker or seen.edid_name):
        return None
    return [seen.edid_maker, seen.edid_name, size]


def _read(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text())
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(doc: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1))
    tmp.replace(path)


def kept(seen: screen_detect.Seen, path: Path = STATE) -> None:
    """The screen attached now is the one in use."""
    k = key(seen)
    if k is None:
        return
    doc = _read(path)
    doc["kept"] = k
    # A screen kept is a fresh start: the next one recognised is switched to.
    doc.pop("tried", None)
    _write(doc, path)


def tried(k: list, path: Path = STATE) -> None:
    """A recognised screen was switched to without asking."""
    doc = _read(path)
    doc["tried"] = [*[t for t in doc.get("tried", []) if t != k], k]
    _write(doc, path)


def not_now(k: list, path: Path = STATE) -> None:
    doc = _read(path)
    declined = [d for d in doc.get("declined", []) if d != k]
    doc["declined"] = [*declined, k]
    _write(doc, path)


def question(seen: screen_detect.Seen, *, headless: bool, path: Path = STATE) -> dict | None:
    """What to ask about the screen attached now, or None."""
    if headless:
        return None
    k = key(seen)
    if k is None:
        return None
    doc = _read(path)
    if doc.get("kept") is None:
        # Updating to this: what is attached is what was kept.
        kept(seen, path)
        return None
    if k == doc["kept"] or k in doc.get("declined", []):
        return None
    model = screen_detect.suggest(seen)
    logger.info("screen: a different screen is attached (%s, was %s)", k, doc["kept"])
    return {
        "key": k,
        "size": k[2],
        "label": model.label if model else None,
        "name": f"{model.maker} {model.model}" if model else None,
        # Switched to once already and not kept: ask this time.
        "tried": k in doc.get("tried", []),
    }


def target(seen: screen_detect.Seen) -> screens.Screen:
    """What a new screen is switched to: the recognised model; else, for a
    bar, the one listed bar of exactly its mode; else itself, from its own mode.
    Several listed models of one size (1920 x 1080 has dozens) name none of
    them - the size alone does not say which."""
    model = screen_detect.suggest(seen)
    if model is not None:
        return model
    width, height = seen.preferred
    # **The mode as the panel reports it, orientation and all** (found in
    # the tests, 2026-10-04): a 1920 x 1200 monitor matched by size alone the
    # one listed model of that size - a Seeed 10.1" that is a 1200 x 1920
    # portrait panel turned - and would have been turned on its side.
    def native(s: screens.Screen) -> tuple[int, int]:
        return (s.height, s.width) if s.rotation in (90, 270) else (s.width, s.height)
    # **Only a bar is named by its size.** A bar's size is its own (1280 x
    # 400, 1480 x 320), and its preset carries the mode it needs; a standard
    # size is any monitor's, and naming a 1024 x 768 monitor after the one
    # small panel listed at that size would be a guess. Its layout is the
    # same either way.
    same = [s for s in screens.all_screens()
            if s.interface == "hdmi" and s.family == "bar" and native(s) == (width, height)]
    # A 4K TV is run at 1920 x 1080 (ADR-0147 D4).
    return same[0] if len(same) == 1 else screens.fitted(width, height)


def for_port(port: screen_detect.Seen, model: screens.Screen, kept) -> tuple[screens.Screen, int]:
    """**What a port chosen under *Screen port* takes, and at what turn**:
    `model`, what is on it (`target`, a TV held to 1080p), at 0° - unless
    `kept`, the screen last kept on that port, is still the one there, which
    comes back as it was (ADR-0147 How D1: the panel's rotation goes back
    with it to its port; ADR-0158 D2: a model picked keeps its name; the
    review of 1.16.1). Still the one there: the same model; on a DSI port,
    a DSI model, unless a panel recognised there needs other overlays; on
    HDMI, nothing recognised and the model's own mode the one reported."""
    back = screens.by_id(kept.screen_id) if kept is not None else None
    if back is None:
        return model, 0
    if back.id == model.id:
        return model, kept.rotation
    found = screen_detect.suggest(port)
    if port.dsi:
        same = back.interface == "dsi" and (found is None or found.overlays == back.overlays)
    else:
        native = (back.height, back.width) if back.rotation in (90, 270) else (back.width, back.height)
        same = back.interface == "hdmi" and found is None and port.preferred == native
    return (back, kept.rotation) if same else (model, 0)


SETTINGS_DB = Path("/var/lib/gexis-core/settings.db")
CONNECTIONS = Path("/etc/NetworkManager/system-connections")


def _headless(db: Path = SETTINGS_DB) -> bool:
    """The Headless row, read-only - the core owns the store and is not up."""
    import sqlite3
    try:
        with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = 'headless'").fetchone()
        return bool(json.loads(row[0])) if row else False
    except (sqlite3.Error, ValueError):
        return False


def _setup_needed(connections: Path = CONNECTIONS) -> bool:
    """ADR-0104 §2, read from the files - NetworkManager is not up yet: no
    saved Wi-Fi and no `setup-done` marker. Setup's Screen step decides then."""
    from .setup_network import needs_setup
    try:
        wifi = sum(1 for f in connections.glob("*.nmconnection") if "type=wifi" in f.read_text())
    except OSError:
        wifi = 0
    return needs_setup(wifi)


def during_setup(seen: screen_detect.Seen | None = None, *, path: Path = STATE, files: dict | None = None) -> str:
    """**The attached screen, applied for setup's own screens** (ADR-0109
    amended 2026-10-07; George, on a 13.3": *"The QR codes on the screen were
    skewed to the left ... on a bar it could be problematic"*). The same
    choice as after setup - the recognised model, the one listed bar of its
    mode, else its own mode, scale only - but **provisional**: no Keep, and
    not counted as confirmed, so the setup network keeps its fixed password
    (ADR-0104). Setup's Screen step confirms it or replaces it. Once per
    setup: a screen already applied is left as it is."""
    import time as _time
    from . import screen_apply
    files = files or {}
    state = files.get("state", screen_apply.STATE)
    if screen_apply.read_state(state).get("current"):
        return "same"
    seen = screen_detect.seen() if seen is None else seen
    if not seen.connected or not seen.preferred:
        return "same"
    model = target(seen)
    applied = screen_apply.Applied(model.id, 0, seen.connector or screen_apply.CONNECTOR)
    where = {k: files[k] for k in ("env", "cmdline", "config") if k in files}
    restart = screen_apply.picture(**where)[0] != screen_apply.picture_of(applied)[0]
    screen_apply.write_files(applied, **where)
    screen_apply.write_state({"current": applied.to_json(), "previous": None, "pending": False,
                              "provisional": True, "since": _time.time()}, state)
    kept(seen, path)
    logger.info("screen: setup on %s, laid out as %s until setup's Screen step", key(seen), model.id)
    return "restart" if restart else "switched"


def at_start(seen: screen_detect.Seen | None = None, *, headless: bool | None = None,
             setup_needed: bool | None = None, path: Path = STATE, files: dict | None = None) -> str:
    """Before the panel: a different screen is switched to, pending a Keep.
    Returns what happened - "same", "pending" (a switch waits for Keep),
    "asks" (a switch here already went back: the core asks), "switched", or
    "restart" (the kernel's mode changed)."""
    from . import screen_apply
    if setup_needed if setup_needed is not None else _setup_needed():
        return during_setup(seen, path=path, files=files)
    # A switch made before this start's restart still waits for Keep - the
    # core shows that, and nothing here is asked (it logged "asks" for the
    # 7.9" bar, 2026-10-04, while Keep was on the panel).
    state = (files or {}).get("state", screen_apply.STATE)
    if screen_apply.read_state(state).get("pending"):
        return "pending"
    seen = screen_detect.seen() if seen is None else seen
    headless = _headless() if headless is None else headless
    # **A port chosen is the screen whatever it says it is** (ADR-0147):
    # a TV through a receiver introduces itself differently as the receiver
    # wakes, which would read as a different screen attached.
    current = screen_apply.read_state(state).get("current") or {}
    if current.get("chosen") and seen.connector == current.get("connector"):
        return "same"
    # **A TV chosen is the screen while it is off** (the review of 1.16.1):
    # on standby at a start - a power cut at night - it is not connected,
    # and the panel took over at 0 deg, asked Keep there and went back with
    # another restart. A screen without touch chosen stays; its picture
    # comes when it is switched on. A touch panel chosen and then unplugged
    # still gives way.
    if current.get("chosen") and seen.connector != current.get("connector") \
            and not screen_detect.has_touch(current.get("screen") or ""):
        logger.info("screen: %s chosen on %s, not connected now; it stays the screen",
                    current.get("screen"), current.get("connector"))
        return "same"
    q = question(seen, headless=headless, path=path)
    if q is None:
        return moved(seen, headless=headless, files=files)
    if q["tried"]:
        return "asks"
    model = target(seen)
    tried(q["key"], path)
    applied = screen_apply.Applied(model.id, 0, seen.connector or screen_apply.CONNECTOR)
    # `files`: screen_apply's env, cmdline, config and state, for a test.
    files = files or {}
    where = {k: files[k] for k in ("env", "cmdline", "config") if k in files}
    restart = screen_apply.picture(**where)[0] != screen_apply.picture_of(applied)[0]
    if not screen_apply.choose(applied, **files):
        kept(seen, path)
        return "same"
    logger.info("screen: %s attached, switched to %s before the panel starts", q["key"], model.id)
    return "restart" if restart else "switched"


def moved(seen: screen_detect.Seen, *, headless: bool, files: dict | None = None) -> str:
    """**The screen in use, on the port it is plugged into now** (ADR-0109;
    George, 2026-10-12: the screen was taken to be on HDMI-A-1). The same
    screen moved to the other port - or one on the second port since before
    the connector was kept - is applied again there: its touch, its standby
    and, for a bar, its `video=`. Where that changes the picture it waits for
    Keep, as any change of picture does, and a bar's new mode restarts
    first. A screen not connected now changes nothing: the port applied last
    stays. Returns as `at_start` does."""
    from . import screen_apply
    if headless or not seen.connected or not seen.connector:
        return "same"
    files = files or {}
    state = files.get("state", screen_apply.STATE)
    current = screen_apply.read_state(state).get("current")
    if not isinstance(current, dict) or screens.by_id(current.get("screen") or "") is None:
        return "same"
    was = screen_apply.Applied.of(current)
    if was.connector == seen.connector:
        return "same"
    model = screens.by_id(was.screen_id)
    screen_id = was.screen_id
    if (model.interface == "dsi") != seen.dsi and not screens.OTHER.match(model.id):
        # **An HDMI model is not the panel on the ribbon, nor a DSI model the
        # screen on HDMI** (ADR-0158; bedroompi, 2026-10-23: the HMTECH 7"
        # HDMI chosen while a DSI panel was the screen). The screen on the
        # port is applied instead - the recognised panel, else its own mode -
        # with the rotation the owner gave it.
        screen_id = target(seen).id
    applied = screen_apply.Applied(screen_id, was.rotation, seen.connector)
    if screen_apply.read_state(state).get("reverted") == applied.to_json():
        # ADR-0198 F21: moved there once and gone back; the setting gone back
        # to stays until the owner chooses (`choose` forgets the revert).
        logger.info("screen: %s on %s went back once; it stays on %s until a screen is chosen",
                    screen_id, seen.connector, was.connector)
        return "same"
    where = {k: files[k] for k in ("env", "cmdline", "config") if k in files}
    restart = screen_apply.picture(**where)[0] != screen_apply.picture_of(applied)[0]
    provisional = bool(screen_apply.read_state(state).get("provisional"))
    asks = screen_apply.choose(applied, **files)
    if provisional and not asks:
        # Still setup's screen, not one anybody has kept (ADR-0104's fixed
        # password depends on it): a move of port does not confirm it.
        screen_apply.write_state({**screen_apply.read_state(state), "provisional": True}, state)
    logger.info("screen: %s moved from %s to %s%s; %s", was.screen_id, was.connector, seen.connector,
                f", now {screen_id}" if screen_id != was.screen_id else "",
                "it waits for Keep" if asks else "the picture is unchanged, so it is kept")
    return "restart" if restart else "switched"


#: **Where the panels' touch is ignored** (ADR-0147 D5 as amended): a udev
#: rule in /run, so it lasts one boot and is written afresh at each. labwc's
#: own per-device switch (`<libinput><device category=...>`) left the 10.1"
#: panel's touch working on sofapi, 2026-10-13; `LIBINPUT_IGNORE_DEVICE` is
#: libinput's own: the device is not opened at all.
TOUCH_RULES = Path("/run/udev/rules.d/90-gexis-panel-touch-off.rules")


def touch_rules(state: Path | None = None, rules: Path = TOUCH_RULES, run=None) -> list[str]:
    """While the screen in use has no touch of its own (a TV), every known
    touch panel's input is ignored; otherwise none is. Returns the USB ids
    ignored, and a DSI panel's I2C touch driver as `i2c:<driver>` (ADR-0158
    D3: with a TV chosen, the DSI panel is black and its touch ignored).
    `run` triggers udev (None: subprocess.run)."""
    from . import screen_apply, screen_detect
    current = screen_apply.read_state(state or screen_apply.STATE).get("current") or {}
    screen_id = current.get("screen")
    ids: list[str] = []
    if screen_id and not screen_detect.has_touch(screen_id):
        ids = sorted({fp.usb for fp in screen_detect.FINGERPRINTS.values() if fp.usb})
        # A DSI panel's touch only while the screen is elsewhere (a TV): on
        # the DSI connector, a model without touch is still on the panel
        # whose touch it is.
        if not str(current.get("connector") or "").startswith("DSI-"):
            ids += sorted({f"i2c:{fp.touch_i2c}" for fp in screen_detect.FINGERPRINTS.values() if fp.touch_i2c})
    had = rules.exists()
    if ids:
        rules.parent.mkdir(parents=True, exist_ok=True)
        lines = ["# Written at each start by gexis-screen-check (ADR-0147): the screen in use has",
                 "# no touch, so the touch panels' input is ignored."]
        for device in ids:
            if device.startswith("i2c:"):
                # An I2C touch controller has no USB ids; its driver names it.
                lines.append(f'ACTION=="add|change", SUBSYSTEM=="input", DRIVERS=="{device[4:]}", '
                             f'ENV{{LIBINPUT_IGNORE_DEVICE}}="1"')
                continue
            vendor, product = device.split(":")
            lines.append(f'ACTION=="add|change", SUBSYSTEM=="input", ATTRS{{idVendor}}=="{vendor}", '
                         f'ATTRS{{idProduct}}=="{product}", ENV{{LIBINPUT_IGNORE_DEVICE}}="1"')
        rules.write_text("\n".join(lines) + "\n")
    elif had:
        rules.unlink()
    if ids or had:
        import subprocess
        run = run or subprocess.run
        run(["udevadm", "control", "--reload"], check=False)
        run(["udevadm", "trigger", "--action=change", "--subsystem-match=input"], check=False)
        logger.info("screen: touch panels' input %s", f"ignored ({', '.join(ids)})" if ids else "used again")
    return ids


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        outcome = at_start()
    except Exception:  # noqa: BLE001 - the panel starts on what it had
        logger.exception("screen: the attached screen was not compared")
        return 0
    print(f"screen-check: {outcome}", flush=True)
    try:
        touch_rules()
    except Exception:  # noqa: BLE001 - touch as it was is not worth a boot
        logger.exception("screen: the panels' touch rules were not written")
    if outcome == "restart":
        import subprocess
        subprocess.run(["systemctl", "--no-block", "reboot"], check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
