# SPDX-License-Identifier: GPL-3.0-or-later
"""**Settings move forward with the code** (ADR-0105 §5, Phase 13c step 4).

An update replaces the code and keeps `settings.db`. A release that renames a
setting, removes one, or changes what its values mean must also carry what
moves the value a device has stored - or the device keeps a value nothing
reads, and the user's choice silently goes back to the default.

**How:** `MIGRATIONS` is an ordered list; the store records how many have
run (`SCHEMA_KEY`), and `migrate` runs the rest at the core's start, before
anything reads a setting. A device restoring an older backup is migrated on
the reboot that follows every restore.

**What makes it hold** (LESSONS 19-20: the checks that only ran in
production): `SHIPPED_KEYS` is every setting key a release has shipped. The
registry tests fail when a key leaves the registry without a migration that
renames or drops it here, and when the registry gains a key not added to
`settings_shipped_keys.json`. Plugins' keys (`<id>.<key>`) come and go with
the plugin and are not tracked.

**A migration is never removed or edited once shipped**: a device may be
several releases behind, and runs every one it has not run, in order.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("gexis_core.settings_migrations")

#: Where the store records how many migrations have run. Not a setting: no
#: row names it, and the settings API never lists it.
SCHEMA_KEY = "_settings_schema"

SHIPPED_KEYS_PATH = Path(__file__).with_name("settings_shipped_keys.json")


@dataclass(frozen=True)
class Migration:
    """One step. `renames` and `drops` are what it does to keys, declared so
    the tests can see that every key that left the registry was handled;
    `run` does it. `existing_only`: it is about what a device already set
    up was doing, so a new store - one that had run no migration before this
    start - records it as done without running it."""

    note: str
    run: Callable[[Any], None]
    renames: dict[str, str] = field(default_factory=dict)
    drops: frozenset[str] = frozenset()
    existing_only: bool = False


def rename(old: str, new: str, note: str,
           convert: Callable[[Any], Any] | None = None) -> Migration:
    """`old`'s stored value moves to `new` (converted if a function is given);
    a value already stored under `new` wins and `old` is dropped."""
    def run(store) -> None:
        value = store.get(old)
        if value is None:
            return
        if store.get(new) is None:
            store.set(new, convert(value) if convert else value)
        store.delete(old)
    return Migration(note=note, run=run, renames={old: new})


def drop(key: str, note: str) -> Migration:
    """A setting no release reads any more: its stored value goes."""
    return Migration(note=note, run=lambda store: store.delete(key), drops=frozenset({key}))


def convert(key: str, change: Callable[[Any], Any], note: str) -> Migration:
    """The same key, its stored value in a new form."""
    def run(store) -> None:
        value = store.get(key)
        if value is not None:
            store.set(key, change(value))
    return Migration(note=note, run=run)


#: The words an output's name carried after its dash until 2026-10-18.
_STATES = ("Reported with problems", "Reported", "Tested", "Known", "Detected")


def _without_state(value: str) -> str:
    for word in _STATES:
        if value.endswith(" — " + word):
            return value[: -len(" — " + word)]
        if " — " + word + " — " in value:  # unplugged, after the state
            return value.replace(" — " + word, "", 1)
    return value


def _one_volume_row(store) -> None:
    mode, software = store.get("output_mode"), store.get("software_volume")
    if mode == "Fixed":
        pass
    elif software:
        store.set("output_mode", "Software")
    elif mode == "Variable":
        store.set("output_mode", "Hardware")
    store.delete("software_volume")


def _lyrion_keeps_its_folders(store, seen: Path | None = None) -> None:
    if store.get("lyrion-server.enabled") is not True:
        return
    from gexis_core import lyrion_folders, lyrion_usb

    if store.get(lyrion_usb.MUSIC_KEY) is None:
        store.set(lyrion_usb.MUSIC_KEY, True)
    if store.get(lyrion_usb.SWITCH_KEY) is None:
        store.set(lyrion_usb.SWITCH_KEY, True)
    if store.get(lyrion_usb.KEY) is None:
        try:
            recent = json.loads((seen or lyrion_folders.USB_SEEN).read_text())
        except (OSError, ValueError):
            recent = {}
        root = str(lyrion_folders.USB) + "/"
        drives = sorted(f[len(root):] for f in (recent if isinstance(recent, dict) else {})
                        if f.startswith(root) and "/" not in f[len(root):])
        store.set(lyrion_usb.KEY, json.dumps([{"drive": d, "folder": "", "label": None} for d in drives]))


#: In the order they shipped. Append only.
MIGRATIONS: tuple[Migration, ...] = (
    # George, on the Settings copy review (2026-10-05): the forecast's
    # second layout still shows today's weather, so it is not "None".
    convert("idle_forecast", lambda v: "Today only" if v == "None" else v,
            "idle_forecast: None is called Today only"),
    # George, trying the touchpad (2026-10-05): "50 is way too slow" - the
    # range is 150 to 400 now. A slower speed kept from a preview is raised.
    convert("pointer_speed", lambda v: max(150, v) if isinstance(v, (int, float)) else v,
            "pointer_speed: at least 150 %"),
    # George, 2026-10-06: the Lyrion Client's three rows are one tile that
    # finds both and shows what it found. Buttons and a read-out: nothing
    # stored under them, dropped for the record.
    drop("sweep_portraits", "sweep_portraits: one tile, sweep_all"),
    drop("sweep_covers", "sweep_covers: one tile, sweep_all"),
    drop("sweep_status", "sweep_status: shown in sweep_all's tile"),
    # ADR-0127 (George, 2026-10-07): Output mode and Software volume are one
    # row. Variable is Hardware, or Software if the toggle was on; Fixed
    # stays Fixed - the software stage means nothing at full level.
    Migration(note="output_mode: Hardware, Software or Fixed; software_volume merged into it",
              run=lambda store: _one_volume_row(store), drops=frozenset({"software_volume"})),
    # George, 2026-10-07: "remove pexels completely as they are not providing
    # API keys anymore".
    drop("pexels_key", "pexels_key: Pexels removed"),
    # ADR-0133 (George, 2026-10-10): a new player starts on Gexis wallpapers,
    # and "an existing choice is kept" - including the one nobody stored, the
    # old default. A device already in use keeps Artist pictures.
    Migration(note="idle_background: an existing player keeps Artist pictures, the old default",
              run=lambda store: store.get("idle_background") is None and store.set("idle_background", "Artist pictures"),
              existing_only=True),
    # ADR-0133 amended 2026-10-11 (second): the idle screen can be switched
    # off, and is off on a new player (George). A player already in use keeps
    # it on - "Existing players keep it on".
    Migration(note="idle_enabled: an existing player keeps its idle screen on",
              run=lambda store: store.get("idle_enabled") is None and store.set("idle_enabled", True),
              existing_only=True),
    # George, 2026-10-18: an output is listed by its name alone, *Tested*
    # being a tag beside it. A choice stored as "SMSL USB DAC — Detected"
    # loses the word, so the list shows it chosen.
    convert("output_device", lambda v: _without_state(v) if isinstance(v, str) else v,
            "output_device: the name alone, without Tested / Known / Detected / Reported"),
    # George, 2026-10-18: the waiting screen's line "Start music from your
    # phone" is gone, and its switch with it.
    drop("waiting_hint", "waiting_hint: the waiting screen has no hint line"),
    # ADR-0115 decisions 20-21 (George, 2026-10-18): the Music folder and USB
    # drives are switches, off on a new player. A player whose Lyrion server
    # is on keeps reading both, every USB disk seen in the last 7 days whole
    # - or the update would take folders out, and Lyrion rescan everything.
    Migration(note="lyrion-server: a server already on keeps its Music folder and USB disks",
              run=lambda store: _lyrion_keeps_its_folders(store), existing_only=True),
    # ADR-0195: Glass draws the visualiser with ballistics of its own, and its
    # tap measures without peppyalsa's two settings.
    drop("spectrum_smoothing", "spectrum_smoothing: Glass smooths the bars itself (ADR-0195)"),
    drop("meter_fall", "meter_fall: Glass sets the needles' fall itself (ADR-0195)"),
)


def migrate(store, migrations: tuple[Migration, ...] = MIGRATIONS) -> int:
    """Run what this store has not run. Returns how many ran."""
    done = store.get(SCHEMA_KEY, 0)
    if not isinstance(done, int) or done < 0:
        logger.warning("settings: %s is %r, not a count; treating it as 0", SCHEMA_KEY, done)
        done = 0
    if done > len(migrations):
        # A store written by a newer release, under an older one - an older
        # image with a newer backup restored. Nothing here knows those steps;
        # the keys this release does not read are left for when it is newer.
        logger.warning("settings: the store is at %d migrations, this release knows %d; leaving it as it is",
                       done, len(migrations))
        return 0
    fresh = done == 0
    for number, step in enumerate(migrations[done:], start=done + 1):
        if not (fresh and step.existing_only):
            step.run(store)
        store.set(SCHEMA_KEY, number)
        logger.info("settings: migration %d - %s", number, step.note)
    return len(migrations) - done


def shipped_keys(path: Path = SHIPPED_KEYS_PATH) -> set[str]:
    return set(json.loads(path.read_text()))
