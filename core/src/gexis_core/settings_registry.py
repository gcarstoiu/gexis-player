# SPDX-License-Identifier: GPL-3.0-or-later
"""The settings registry and its API behaviour (ADR-0035).

`settings_registry.json` is the executable form of ADR-0022's inventory,
keyed by the design's own keys. A row is *wired* when some feature reads its
value; only wired rows accept writes. Adding a setting is one row here plus
the code that reads it, in the same change as its feature.
"""
from __future__ import annotations

import json
import logging
import math
import re
from functools import lru_cache
from pathlib import Path
from collections.abc import Hashable
from typing import Any, Callable

from gexis_core import memo
from gexis_core.settings import SettingsStore

REGISTRY_PATH = Path(__file__).with_name("settings_registry.json")
SEED_PATH = Path("/etc/gexis/settings-seed.json")

#: `list` is settable in the sense that tapping an item chooses one, but it
#: never takes a scalar through the API: its items come from discovery, not
#: from the store (ADR-0044 §1). It is therefore in TYPES and not in SETTABLE
#: - except for `kind: "server"`, which `validate` admits on its own; see
#: there for why one shape of list stores a value and the others do not.
SETTABLE = {"toggle", "choice", "number", "text", "multi", "intervals"}

#: **ADR-0190 D7: a built-in's rows that still apply to what stands in for
#: it** - shown again under the stand-in plugin's own heading, mirrored (the
#: same key and the one stored value), while the built-in's switch reads off
#: there. Per built-in: its switch, then those rows. The core's list; a
#: manifest cannot add to it.
STAND_IN_ROWS = {"spotify": ("spotify_enabled", ("start_max",))}
#: `document` opens a page to read and holds no value (ADR-0099): Legal and
#: Credits, whose text the core serves at `/notices/<document>`.
TYPES = SETTABLE | {"readonly", "action", "group", "list", "document"}
TEXT_MAX = 500
#: The most a `multi` row with `optionsOpen` holds: every skin of the
#: largest pack, five times over (ADR-0195 C18).
OPEN_MOST = 2000

#: `onlyWhen: [key, value]` hides a row unless that key holds that value.
#: ANY means "holds anything non-empty" - the sentinel the design writes as
#: `{ any: true }` and the API carries as this string, because JSON has no
#: symbol and a bare `true` would be indistinguishable from a toggle's value.
ONLY_WHEN_ANY = "*any*"

#: `onlyWhen: [key, {"not": value}]` - shown unless the key holds *that*
#: value (ADR-0044 §3, amended 2026-09-21 for `background_brightness`, which
#: George asked to apply to *"all background types except black"*).
#:
#: **A negation rather than a list of the three that do apply.** The list
#: would be right today and wrong the day a fifth background is added, and
#: wrong silently - the new background would simply have no brightness
#: control and nothing would say why. An object rather than another string
#: sentinel because a setting's value is always a scalar, so this cannot be
#: mistaken for one.
ONLY_WHEN_NOT = "not"

#: `onlyWhen: [key, {"in": [a, b]}]` - shown while the key holds one of
#: these (ADR-0133 amended 2026-10-11: *Holidays* governs both wallpaper
#: backgrounds, and no third one). Where a negation would be right for every
#: background but one, it stays the better form, for the reason above.
ONLY_WHEN_IN = "in"

#: Sources a `choice` may draw its options from instead of a literal list
#: (ADR-0044 §4). Adding one is a code change, not a registry edit, which is
#: the point: an unknown name is a typo and must fail the load.
OPTION_SOURCES = {"skin_corpus", "timezones", "output_device", "screens", "boards", "screen_port",
                  "countries"}


@lru_cache(maxsize=1)
def _timezones() -> tuple[str, ...]:
    """Every zone this system knows, which is the honest list. The design
    curates about thirty-five and a user outside them cannot set their
    clock; `grouped` is what makes the full set navigable instead.

    Cached: it is a scan of the tzdata directory and it is read on every
    `GET /settings`, where nothing on the request path should be doing
    filesystem work it could have done once."""
    try:
        from zoneinfo import available_timezones
    except ImportError:  # pragma: no cover - stdlib since 3.9
        return ()
    return tuple(sorted(available_timezones()))


#: What each source resolves to, called when the payload is built. A source
#: with nothing behind it yet resolves to an empty list: the row is drawn,
#: has nothing to offer, and says so - the same shape as a `list` with no
#: items (ADR-0044 §4).
#:
#: **`skin_corpus` has no default resolver on purpose.** The skins it offers
#: depend on where the corpus is installed *and* on another row's current
#: value, neither of which this module knows; the daemon injects it
#: (`Settings(options=...)`, ADR-0051 §4) and a Settings built without one
#: offers nothing, which is what a device with no skins has.
#: `tuple` is "nothing, until the daemon injects a real resolver" - a
#: device that cannot read its corpus or its sound cards gets an empty
#: picker rather than a crash (ADR-0044 §4).
def _screens() -> tuple[str, ...]:
    """ADR-0109: the screens gexis offers, as `Maker/Model` for the grouped
    picker (makers, then that maker's models); ADR-0158 D6 filters by board."""
    from . import screens
    listed = tuple(s.label for s in screens.offered())
    in_use = _screen_in_use()
    return listed + (in_use,) if in_use and in_use not in listed else listed


def _screen_in_use() -> str | None:
    """**The screen in use, offered where the list has no such name** - one
    laid out from its own mode, `Other screen/W × H` (ADR-0109; George,
    2026-10-12). Without it the row's value was no option, the picker opened
    on a maker it did not list, and choosing it again was refused."""
    from . import screen_apply
    try:
        return screen_apply.settings_of(screen_apply.STATE)["screen"]
    except (KeyError, TypeError, ValueError, StopIteration):  # a state it cannot read offers the list
        return None


def _screen_tags() -> dict[str, str]:
    """*Tested* beside a model tested here or reported working; nothing
    beside the rest (ADR-0109 decision 1, as hardware_reports amends it
    2026-10-18)."""
    from . import screens
    from . import hardware_reports
    return {s.label: "Tested" for s in screens.all_screens()
            if hardware_reports.shown_tested(s.tested, hardware_reports.screen(s.label))}


def _screen_problems() -> dict[str, str]:
    """The line under a model owners reported a problem with."""
    from . import screens
    from . import hardware_reports
    out = {}
    for s in screens.all_screens():
        line = hardware_reports.problem(hardware_reports.screen(s.label))
        if line:
            out[s.label] = line
    return out


#: tzdata's own list of countries: code, then name (`iso3166.tab`).
ISO3166 = "/usr/share/zoneinfo/iso3166.tab"


@lru_cache(maxsize=1)
def country_names(path: str = ISO3166) -> dict[str, str]:
    """**Every country by its two-letter code**, as tzdata names it - the
    radio's *Popular here* (ADR-0180 item 2). Read once: the file is part
    of the image. Empty when it cannot be read; the row then offers none."""
    names: dict[str, str] = {}
    try:
        with open(path, encoding="utf-8") as table:
            for line in table:
                if line.startswith("#"):
                    continue
                code, _, name = line.rstrip("\n").partition("\t")
                if len(code) == 2 and name:
                    names[code] = name
    except OSError:
        return {}
    return names


def _countries() -> tuple[str, ...]:
    """The codes, in the order of their names."""
    names = country_names()
    return tuple(sorted(names, key=lambda code: names[code].casefold()))


def _boards() -> tuple[str, ...]:
    """ADR-0117 decision 3: Found by itself, then every board offered."""
    from . import board_apply
    return board_apply.options()


def _board_tags() -> dict[str, str]:
    """ADR-0117 decision 2, amended 2026-10-18: Tested, or nothing."""
    from . import board_apply
    return board_apply.tags()


def _board_problems() -> dict[str, str]:
    from . import board_apply
    return board_apply.problems()


#: `screen_port`: the ports a screen can be on (ADR-0141; ADR-0158 D3: a
#: DSI panel's too, while its driver is loaded or a port was chosen over
#: it) - the two HDMI ports until the daemon says what is there.
OPTION_RESOLVERS = {"timezones": _timezones, "skin_corpus": tuple, "output_device": tuple,
                    "screens": _screens, "boards": _boards, "screen_port": lambda: ("HDMI 1", "HDMI 2"),
                    "countries": _countries}
#: Sources only the daemon can answer: the resolvers above are placeholders
#: for them, and the daemon's own are injected into `Settings`.
INJECTED_ONLY = {"skin_corpus", "output_device", "screen_port"}

#: A word beside an option in the picker, by source: *Tested*, or nothing
#: (2026-10-18; was Tested / Untested / Known / Reported).
OPTION_TAGS = {"screens": _screen_tags, "boards": _board_tags}
#: A line under an option owners reported a problem with, by source.
OPTION_PROBLEMS = {"screens": _screen_problems, "boards": _board_problems}

logger = logging.getLogger("gexis_core.settings_registry")


class UnknownSetting(KeyError):
    pass


class NotWired(Exception):
    pass


class InvalidValue(ValueError):
    pass


class NotSettable(Exception):
    pass


def load_registry(path: Path = REGISTRY_PATH) -> list[dict]:
    return check(json.loads(path.read_text()))


def check(groups: list[dict]) -> list[dict]:
    """Every rule a row has to satisfy, whoever wrote it.

    **Split out of `load_registry` on 2026-09-25 so a plugin's rows go through
    the same door** (ADR-0086). A plugin is written elsewhere, by somebody who
    cannot test against this device, and the alternative to validating its
    rows is a Settings screen that draws something nobody checked.
    """
    seen: set[str] = set()
    for group in groups:
        for row in group["rows"]:
            kind = row["type"]
            if kind not in TYPES:
                raise ValueError(f"{row}: unknown row type {kind!r}")
            if kind == "group":
                continue
            key = row["key"]
            if row.get("mirror"):
                # The same row shown a second time, elsewhere (a Library
                # plugin's switch, below): one key, one value, checked once.
                continue
            if key in seen:
                raise ValueError(f"duplicate setting key {key!r}")
            seen.add(key)
            if kind == "number" and ("min" not in row or "max" not in row):
                raise ValueError(f"{key}: a number row needs min and max (ADR-0035)")
            if kind == "choice" and not (row.get("options") or row.get("optionsFrom")):
                raise ValueError(f"{key}: a choice row needs options or optionsFrom")
            source = row.get("optionsFrom")
            if source is not None and source not in OPTION_SOURCES:
                raise ValueError(f"{key}: unknown optionsFrom {source!r}")
            warn = row.get("warn")
            if warn is not None:
                # ADR-0044 §2, amended 2026-09-22 for `device_name`: **two
                # forms**. A string warns about the row - it is shown
                # whenever the sheet is open, because what it describes
                # happens whatever is typed. An object warns about one
                # option and appears when that option is picked, which only
                # a choice has.
                if isinstance(warn, str):
                    # **And an action** (ADR-0100, amended 2026-09-28): Remove
                    # deletes a download, and its sheet says what goes and what
                    # stays before the button is pressed.
                    if kind not in SETTABLE and kind != "action":
                        raise ValueError(f"{key}: warn is for a row that takes a value or an action")
                elif kind != "choice":
                    raise ValueError(f"{key}: a per-option warn is only for a choice row")
                else:
                    unknown = set(warn) - set(row.get("options") or ())
                    if unknown:
                        raise ValueError(f"{key}: warn names options that do not exist: {sorted(unknown)}")
            _check_only_when(key, row.get("onlyWhen"))

    # Deferred to a second pass: a row may depend on one declared after it.
    # **A heading's and a group's conditions too** (2026-10-05): theirs
    # govern every row under them - see `to_json`.
    keys = {r["key"] for g in groups for r in g["rows"] if r["type"] != "group"}
    for group in groups:
        _check_only_when(group.get("id", "?"), group.get("onlyWhen"))
        for row in group["rows"]:
            name = row.get("key") or row.get("label", "?")
            if row["type"] == "group":
                _check_only_when(name, row.get("onlyWhen"))
        for row in [group, *group["rows"]]:
            only = row.get("onlyWhen")
            for pair in (_conditions(only) if only is not None else []):
                if pair[0] not in keys:
                    name = row.get("key") or row.get("id") or row.get("label", "?")
                    raise ValueError(f"{name}: onlyWhen names unknown setting {pair[0]!r}")
    return groups


def _conditions(only: Any) -> list:
    """`onlyWhen` as a list of `[key, value]` pairs: one pair, or - since
    2026-10-05 - a list of them, all of which must hold (Starting volume
    next to Spotify: shown with Spotify on *and* the output variable)."""
    if isinstance(only, list) and only and isinstance(only[0], list):
        return only
    return [only]


def _check_only_when(name: str, only: Any) -> None:
    if only is None:
        return
    for pair in _conditions(only):
        _check_pair(name, pair)


def _check_pair(name: str, only: Any) -> None:
    if not isinstance(only, list) or len(only) != 2:
        raise ValueError(f"{name}: onlyWhen is [key, value]")
    if isinstance(only[1], dict) and set(only[1]) not in ({ONLY_WHEN_NOT}, {ONLY_WHEN_IN}):
        # A typo in the one key this form has would otherwise read as
        # "not equal to nothing", which is every value, which is a row
        # that never hides and never says why.
        raise ValueError(f"{name}: onlyWhen's object form is {{\"not\": value}} or {{\"in\": [values]}}")
    if isinstance(only[1], dict) and ONLY_WHEN_IN in only[1] and not (
            isinstance(only[1][ONLY_WHEN_IN], list) and only[1][ONLY_WHEN_IN]):
        raise ValueError(f"{name}: onlyWhen's \"in\" takes a non-empty list")


#: **ADR-0135: an `intervals` row** - times of day on chosen days, as many
#: as the row's `max`. Each `{"from": "HH:MM", "until": "HH:MM", "days":
#: [...]}`; an interval may run past midnight, and its days are the days it
#: starts on.
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _intervals(row: dict, value: Any) -> list[dict]:
    if not isinstance(value, list):
        raise InvalidValue("expected a list of times")
    most = int(row.get("max") or 6)
    if len(value) > most:
        raise InvalidValue(f"at most {most}")
    out = []
    for item in value:
        if not isinstance(item, dict):
            raise InvalidValue("each time is a from, an until and its days")
        start, end, days = item.get("from"), item.get("until"), item.get("days")
        if not (isinstance(start, str) and _HHMM.match(start) and isinstance(end, str) and _HHMM.match(end)):
            raise InvalidValue("times are HH:MM")
        if start == end:
            raise InvalidValue("a standby time cannot start and end at the same time")
        if not isinstance(days, list) or not days or any(d not in DAYS for d in days):
            raise InvalidValue("choose at least one day")
        out.append({"from": start, "until": end, "days": [d for d in DAYS if d in days]})
    return out


def _stand_in_rows(plugin, switch: str, registry: list[dict]) -> list[dict]:
    """**ADR-0190 D7: the built-in's rows that still apply, under the plugin
    that stands in for it** - Spotify's *Starting volume* under Spotify
    Soloist's heading. A mirror: the same key, so `set` and `value` are the
    core row's and nothing new is stored. Shown while the plugin is on and
    the built-in's switch reads off (C8), with the core row's other
    conditions; the core row needs that switch on, so the two are never on
    the screen together."""
    stand_in = STAND_IN_ROWS.get(getattr(plugin, "replaces", None) or "")
    if stand_in is None:
        return []
    replaced_switch, keys = stand_in
    out = []
    for key in keys:
        original = next((r for g in registry for r in g["rows"]
                         if r.get("key") == key and not r.get("mirror")), None)
        if original is None:
            continue
        only = original.get("onlyWhen")
        others = [c for c in (_conditions(only) if only is not None else []) if c[0] != replaced_switch]
        out.append({**original, "mirror": True,
                    "onlyWhen": [[switch, True], [replaced_switch, False], *others]})
    return out


def visible(row: dict, rows: dict[str, dict], values: dict[str, Any]) -> bool:
    """Whether a row is shown, given every row and every current value.

    Two reasons a row can be absent from the screen and present in the API
    (ADR-0044 §3, §6): `surfaced: false` is permanent - the row is inventoried
    and not offered - and `onlyWhen` is conditional. **The API publishes both
    regardless; the panel filters**, so a phone and the panel agree without
    the daemon knowing which is asking.

    **The test is transitive.** A row whose dependency is itself hidden is
    hidden too: a condition on something nobody can see cannot be satisfied on
    purpose, and showing the dependant would offer a setting whose reason for
    existing is invisible. Every weather row depends on `idle_weather`, which
    depends on `idle_screen` being the built-in one - choosing an external URL
    has to take all five weather rows with it, not just the toggle.

    A cycle would otherwise recurse forever; `seen` makes one resolve to
    hidden rather than crashing the daemon, and the load-time check cannot
    catch it because each link is individually valid.
    """
    return _visible(row, rows, values, set())


def _visible(row: dict, rows: dict[str, dict], values: dict[str, Any], seen: set[str]) -> bool:
    if row.get("surfaced") is False:
        return False
    only = row.get("onlyWhen")
    if only is None:
        return True
    return all(_holds(row, pair, rows, values, seen) for pair in _conditions(only))


def _holds(row: dict, only: list, rows: dict[str, dict], values: dict[str, Any], seen: set[str]) -> bool:
    key, wanted = only
    if key in seen:
        logger.warning("settings: onlyWhen cycle at %r; hiding the row", key)
        return False
    parent = rows.get(key)
    if parent is not None and not _visible(parent, rows, values, seen | {row.get("key", "")}):
        return False
    held = values.get(key)
    if wanted == ONLY_WHEN_ANY:
        return held not in (None, "", False)
    if isinstance(wanted, dict) and ONLY_WHEN_IN in wanted:
        return held in wanted[ONLY_WHEN_IN]
    if isinstance(wanted, dict):
        return held != wanted[ONLY_WHEN_NOT]
    return held == wanted


def validate(row: dict, value: Any, *, options: Any = None) -> Any:
    kind = row["type"]
    if kind == "list":
        # ADR-0044 §1 draws the line inside the type: a Wi-Fi or Bluetooth
        # list is navigation and its readout is derived ("4 paired"), while a
        # server list *"sets the value"* when an item is tapped - the address
        # is the setting. Same sheet, same items, one of them stores.
        if row.get("kind") != "server":
            raise NotSettable(f"{row['key']} is a list and takes no value")
        if not isinstance(value, str) or not value.strip():
            raise InvalidValue("expected an address")
        return value.strip()[:TEXT_MAX]
    if kind not in SETTABLE:
        raise NotSettable(f"{row['key']} is {kind} and takes no value")
    if kind == "intervals":
        return _intervals(row, value)
    if kind == "toggle":
        if not isinstance(value, bool):
            raise InvalidValue("expected true or false")
    elif kind == "choice":
        # A derived choice is checked against what the source offers now,
        # not against the empty literal the registry carries (ADR-0044 §4).
        source = row.get("optionsFrom")
        if options is None:
            options = OPTION_RESOLVERS[source]() if source else row["options"]
        if value not in options:
            raise InvalidValue(
                f"expected one of {options}" if len(options) < 12 else "not an available option"
            )
    elif kind == "multi":
        # ADR-0044 §7. A set, with three rules the row would otherwise have
        # to trust the panel for: known options only, **never empty** -
        # no category means no picture, which is a broken screen rather
        # than a weaker selection - and stored in the registry's order so
        # the readout is stable whatever order they were tapped in.
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise InvalidValue("expected a list of options")
        if row.get("optionsOpen"):
            # ADR-0195 C18: **a selection that spans what is offered now** -
            # the skins in rotation keep their ticks in the other skin types,
            # which the row's options (this type's skins) do not list. Kept
            # as given, once each; empty only where the row allows it.
            if len(value) > OPEN_MOST or any(not v or len(v) > TEXT_MAX for v in value):
                raise InvalidValue("not a list of options")
            chosen = list(dict.fromkeys(value))
            if not chosen and not row.get("allowEmpty"):
                raise InvalidValue("at least one has to stay selected")
            return chosen
        options = row["options"]
        unknown = [v for v in value if v not in options]
        if unknown:
            raise InvalidValue(f"not an option: {unknown[0]}")
        chosen = [o for o in options if o in value]
        if not chosen:
            raise InvalidValue("at least one has to stay selected")
        return chosen
    elif kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise InvalidValue("expected a number")
        if not row["min"] <= value <= row["max"]:
            raise InvalidValue(f"expected {row['min']} to {row['max']}")
    elif kind == "text":
        if not isinstance(value, str):
            raise InvalidValue("expected text")
        value = value.strip()
        if len(value) > TEXT_MAX:
            raise InvalidValue(f"at most {TEXT_MAX} characters")
        # **The form a value must have** (2026-10-07: a Beszel key that was a
        # pasted paragraph left the agent failing at every start, and nothing
        # said so). `pattern` is matched whole; `invalid` is the sentence the
        # panel shows. Empty always passes - clearing a row is not a value.
        pattern = row.get("pattern")
        if pattern and value:
            try:
                ok = re.fullmatch(pattern, value) is not None
            except re.error:
                logger.warning("settings: %s has a pattern that does not compile; not checked", row.get("key"))
                ok = True
            if not ok:
                raise InvalidValue(row.get("invalid") or "not in the expected form")
    return value


def load_seed(settings_rows: dict[str, dict], path: Path = SEED_PATH) -> dict[str, Any]:
    """Settings chosen at flash time (`make provision`). Treated as defaults,
    so a later change from a phone still wins. A seed is written by hand, so
    every entry is checked and a bad one is dropped with a log line rather
    than taking the daemon down."""
    try:
        seed = json.loads(path.read_text())
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        logger.warning("settings: ignoring %s: %s", path, exc)
        return {}
    if not isinstance(seed, dict):
        logger.warning("settings: ignoring %s: expected an object", path)
        return {}
    checked = {}
    for key, value in seed.items():
        row = settings_rows.get(key)
        if row is None:
            logger.warning("settings: %s has unknown setting %r", path, key)
            continue
        try:
            if row["type"] == "choice" and row.get("optionsFrom") in INJECTED_ONLY:
                # **Checked for its form only** (review, 2026-10-12): against
                # the placeholder resolver every seeded output or skin was
                # "not an available option" and dropped. Nor is the daemon's
                # own resolver the test - which sound cards are there at
                # boot is not which will be. Such a value is then read as a
                # stored one is: left alone, with what cannot be had said
                # through `unavailable`.
                if not isinstance(value, str) or not value.strip():
                    raise InvalidValue("expected the name of an option")
                checked[key] = value.strip()
            else:
                checked[key] = validate(row, value)
        except (InvalidValue, NotSettable) as exc:
            logger.warning("settings: %s: %s is invalid: %s", path, key, exc)
    return checked


#: **ADR-0044 §8, added 2026-09-23.** Raised when an option exists but the
#: hardware cannot honour it right now.
#:
#: The first version locked the whole *row*, which George corrected:
#: *"while on outputs that do not support it, variable should be greyed
#: out. I wouldn't hide this time as settings is different than the now
#: playing screen when it comes to capabilities."* So the row opens, both
#: options are drawn, and the one that cannot be had is greyed with its
#: reason - **the opposite of the now-playing rule, on purpose**: a screen
#: for changing things should show what could be changed and why it
#: cannot, where a screen for listening should not carry dead controls.
#: What a plugin may say its row is (ADR-0119).
STATUS_STATES = ("done", "failed")
#: **ADR-0129: a service's connection, said on its switch** - green, orange,
#: red. The core's own reading, not a plugin's report (ADR-0119), so the two
#: never contradict: Plexamp's `failed` still says *Claimed*.
INDICATOR_TONES = ("ok", "wait", "bad")
#: A few words or one sentence, not a log.
STATUS_TEXT_MAX = 160


class Locked(Exception):
    pass


def catalogue_note(pulled: tuple[str, str] | None, line: str | None = None) -> str:
    """A plugin from the catalogue says what it does on its row (its tag says
    where it came from, ADR-0169) - and why, if the catalogue withdrew or
    blocked it (ADR-0168)."""
    if pulled and pulled[0] == "blocked":
        return f"Blocked in the plugin catalogue, and switched off: {pulled[1]}"
    if pulled:
        return f"Withdrawn from the plugin catalogue: {pulled[1]}"
    return line or "From the plugin catalogue."


def plugin_line(plugin, origin: str | None = None) -> str | None:
    """**One line on what it does** (ADR-0169): its summary; else, for one
    not ours, what kind it is and where it came from."""
    summary = getattr(plugin, "summary", None)
    if summary:
        return summary
    kind = "A source" if getattr(plugin, "kind", "") == "renderer" else "A service"
    return {"file": f"{kind}, installed from a file.", "catalogue": f"{kind} from the plugin catalogue."}.get(origin)


class Settings:
    """`defaults` maps a key to a callable giving its value from deployment
    config or the running system. Precedence, highest first (ADR-0035 §4): a
    stored value, the flash-time seed, a `defaults` callable, the registry's
    own default."""

    @staticmethod
    def with_plugins(registry: list[dict], plugins, downloads=None, missing=(),
                     problems: dict | None = None) -> list[dict]:
        """**A plugin's rows, merged into the registry** (ADR-0086).

        **Two places, and the split is George's** (2026-09-25): *"create the
        plugin category in settings and add in there only Beszel toggle. When
        enabled then the config fields show up in system like now in the Beszel
        subgroup. When the toggle is off the entire subgroup is off."*

        - **The switch goes in `plugins`**, labelled with the plugin's name, so
          that category is the list of what is installed beyond the player
          itself. *"We need to separate a plugin from default functionality for
          a user."*
        - **Its own rows go where they belong** - a renderer's in `sources`, a
          service's in `system` - under a sub-heading carrying its name, which
          is the shape LMS, Spotify and Bluetooth already have.
        - **And they hide when the switch is off**, sub-heading included. The
          core applies that, whether or not the manifest asks for it: a plugin
          that is off has no configuration worth reading, and a manifest that
          forgot would leave fields on the screen for a process nobody can
          reach.

        **Keys are prefixed with the plugin's id.** Two plugins both shipping
        an `enabled` row would otherwise collide, and the second would be
        refused at load with a duplicate-key error nobody could act on. A
        plugin writes `enabled` and the registry holds `plexamp.enabled`.

        Rows that fail the registry's own rules are dropped with the reason
        logged, not raised: one badly packaged plugin must not stop the
        others, nor the device. `problems`, if given, is told each plugin
        dropped and why (the upload's check, ADR-0178 decision 4).
        """
        merged = [dict(g, rows=list(g["rows"])) for g in registry]
        by_id = {g.get("id"): g for g in merged}
        #: **The Plugins page, sorted by where each plugin works** (George,
        #: 2026-09-27: "Let's group the plugins based on the area they operate
        #: in - i.e. beszel is system, plexamp in sources"). Its `area`
        #: decides it (George, 2026-09-30), the same one that decides where
        #: the plugin's own settings go; absent, its kind does.
        by_area: dict[str, list[dict]] = {}

        def area_of(kind, area=None) -> str:
            area = area or ("sources" if kind == "renderer" else "system")
            return area if area in by_id and area != "plugins" else ("sources" if kind == "renderer" else "system")
        for plugin in plugins:
            if not plugin.settings and plugin.enabled_row is not None:
                # Nothing to add: its rows are the registry's already.
                continue
            area = area_of(plugin.kind, getattr(plugin, "area", None))
            target = by_id.get(area)
            if target is None:
                continue
            switch_group = by_id.get("plugins")
            switch = plugin.enabled_row
            switches = []
            if switch is None:
                # **Every plugin can be switched off** (ADR-0086 as amended).
                # Not something a plugin declares, because a plugin that
                # forgot to would be one nobody could turn off - and
                # "installed, started, kept running and switched off again" is
                # the whole of what `docs/DEVELOPMENT.md` says a service
                # wants. A manifest naming an existing row opts out, which is
                # how the built-ins keep the keys they have always had.
                #
                # **Labelled with the plugin's name, not "Enabled"**: it is a
                # row in a list of plugins now, not a row under a heading that
                # already said which plugin this is.
                switch = f"{plugin.id}.enabled"
                switches.append({"key": switch, "type": "toggle",
                                 "label": plugin.name, "default": True})
                if getattr(plugin, "tag", None):
                    # ADR-0167: a few words beside its name (Limited testing).
                    switches[-1]["tag"] = plugin.tag
                if getattr(plugin, "version_line", None) and plugin.version_line():
                    # A line of its own on the row (George, 2026-10-12).
                    switches[-1]["version"] = plugin.version_line()
                if getattr(plugin, "notice", None):
                    # ADR-0098: read and confirmed before it turns on.
                    switches[-1]["warn"] = plugin.notice
                page = None
                if getattr(plugin, "port", None):
                    # ADR-0114: where its own page is - the device's name is
                    # read when the registry is built, which a rename (a
                    # restart, ADR-0048) rebuilds.
                    from gexis_core import device_name as _name
                    page = f"Open http://{_name.hostname() or 'gexis'}.local:{plugin.port}"
                if page:
                    switches[-1]["note"] = page
                elif plugin_line(plugin):
                    # ADR-0169: every plugin's row says what it does.
                    switches[-1]["note"] = plugin_line(plugin)
                if getattr(plugin, "uploaded", False):
                    # ADR-0106: an upload arrives off. ADR-0169: its tag says
                    # it was uploaded; its note what it does.
                    switches[-1]["default"] = False
                    switches[-1]["uploaded"] = True
                    # ADR-0174: its page, if it has one, as ours show theirs.
                    switches[-1]["note"] = page or plugin_line(plugin, "file")
                if getattr(plugin, "catalogue", False):
                    # ADR-0168: from the catalogue - and why, if it was
                    # withdrawn or blocked there. Blocked stays off.
                    switches[-1]["catalogue"] = True
                    state = getattr(plugin, "pulled", None)
                    switches[-1]["note"] = catalogue_note(state, page or plugin_line(plugin, "catalogue"))
                    if state and state[0] == "blocked":
                        switches[-1]["blocked"] = True
            # **ADR-0100 as amended: a plugin that downloads its software says
            # so on its own switch** - where it is from, how far along it is,
            # and Retry when it failed, all inside the row (George, 2026-09-27:
            # "The status and the download need to be part of the pill itself
            # otherwise it floats"). Retry is an action row the API keeps and
            # the screen does not draw on its own.
            component = (downloads or {}).get(plugin.id)
            if component is not None:
                if switches:
                    switches[0]["component"] = component
                switches.append({"key": f"{plugin.id}.download", "type": "action",
                                 "label": "Retry download", "component": component,
                                 "surfaced": False, "note": None})
                # ADR-0100, amended 2026-09-28: Remove, offered in the same row
                # while the switch is off. It asks first, and says what stays.
                # Not for a catalogue plugin (ADR-0174): its download is its
                # own, and goes with it when it is removed.
                if not getattr(plugin, "uploaded", False):
                    switches.append({"key": f"{plugin.id}.remove", "type": "action",
                                     "label": f"Remove {plugin.name}", "component": component,
                                     "surfaced": False, "danger": True, "confirm": "Remove",
                                     "note": None,
                                     "warn": f"This deletes the software {plugin.name} downloaded. "
                                             + (getattr(plugin, "removes", None)
                                                or f"Its settings and sign-in stay on the device. "
                                                   f"Switching {plugin.name} on again downloads it again.")})
            if switches and switch_group is None:
                # A registry with no `plugins` category cannot hold the switch,
                # and a plugin with no switch is the thing ADR-0086's amendment
                # exists to prevent - so the plugin is dropped rather than
                # silently made permanent.
                logger.warning(
                    "plugins: %s cannot be added - this registry has no `plugins` "
                    "category to hold its switch", plugin.id,
                )
                continue
            # ADR-0129 as amended: a service's connection is said on the
            # heading above its own rows, where its keys are entered.
            heading = {"type": "group", "label": plugin.name, "accent": plugin.accent,
                       "onlyWhen": [switch, True], "indicatorOf": switch}
            rows = [heading]
            reserved = {"enabled"} if plugin.enabled_row is None else set()
            for row in plugin.settings:
                row = dict(row)
                if not row.get("key"):
                    logger.warning("plugins: %s has a row with no key", plugin.id)
                    continue
                if row["key"] in reserved:
                    # **`enabled` is the core's.** A plugin shipping its own
                    # would collide with the switch it gets for free, and
                    # dropping the whole plugin over one row would cost it
                    # every other setting it has. The switch wins, because a
                    # plugin nobody can turn off is the thing this exists to
                    # prevent.
                    logger.warning(
                        "plugins: %s declares %r, which is the core's own switch - "
                        "ignoring the plugin's and keeping the switch",
                        plugin.id, row["key"],
                    )
                    continue
                row["key"] = f"{plugin.id}.{row['key']}"
                only = row.get("onlyWhen")
                if isinstance(only, list) and len(only) == 2 and isinstance(only[0], str):
                    # **A manifest's `onlyWhen` names the plugin's own rows**
                    # (ADR-0088), prefixed exactly as `key` is - `enabled`
                    # becomes `beszel.enabled`, which is the switch ADR-0086
                    # synthesised, and that is what makes George's *"when
                    # enabled fields appear"* work. Unconditional rather than
                    # "unless it looks like a core key": a plugin able to
                    # depend on a core row would be coupled to a registry it
                    # does not ship with, and the breakage would arrive the day
                    # that key was renamed.
                    row["onlyWhen"] = [f"{plugin.id}.{only[0]}", only[1]]
                else:
                    # **Off means the whole subgroup is off** (George,
                    # 2026-09-25). Applied here rather than left to the
                    # manifest: every row of a plugin that is switched off is a
                    # field for a process nobody can reach. A row that declares
                    # its own condition keeps it, and `visible` is transitive -
                    # every chain inside a plugin ends at a row carrying this.
                    row["onlyWhen"] = [switch, True]
                rows.append(row)
            if len(rows) == 1:
                # A heading over nothing. The panel drops one anyway; not
                # publishing it is the same statement made once.
                rows = []
            elif area == "library" and switches and switches[0]["key"] == switch:
                # **A library is switched where it is set** (George,
                # 2026-10-19: "Toggle to turn off the lyrion server in the
                # library"): its heading stays when it is off, with its own
                # switch under it - the Plugins page's, mirrored, the same key
                # and value - and every other row still only while it is on.
                rows[0] = {k: v for k, v in rows[0].items() if k != "onlyWhen"}
                # Only the switch: the download line, version and Remove stay
                # on the Plugins row (George, 2026-10-19: the line changing
                # while the server stopped made the row jump; "remove the
                # remove button from the library").
                plain = {k: v for k, v in switches[0].items() if k not in ("component", "version", "uploaded")}
                rows.insert(1, {**plain, "mirror": True, "label": "On",
                                "note": f"Off, {plugin.name} stops; its library, folders and shares are kept "
                                        f"for when it is on again. Removing it is in Plugins."})
            try:
                check([{"id": "check", "label": "check", "rows": switches + rows}])
            except (ValueError, KeyError) as exc:
                logger.warning("plugins: %s's settings are not usable: %s", plugin.id, exc)
                if problems is not None:
                    problems[plugin.id] = str(exc)
                if switch_group is not None:
                    # ADR-0198 F22: shown as a plugin restored without its
                    # package is; it runs without these rows.
                    row = {"key": f"{plugin.id}.missing", "type": "readonly", "label": plugin.name,
                           "default": "Needs attention",
                           "note": "Its settings could not be used, so it runs without them."}
                    if getattr(plugin, "uploaded", False):
                        row.update(uploaded=True, note=row["note"] + " Remove it, or install a version"
                                                                     " that fixes them.")
                    by_area.setdefault(area, []).append(row)
                continue
            mirrors = _stand_in_rows(plugin, switch, merged)
            if mirrors:
                # After the check: theirs is of the plugin's own rows, and
                # these name the core's.
                rows = (rows or [heading]) + mirrors
            if switch_group is not None:
                by_area.setdefault(area, []).extend(switches)
            if getattr(plugin, "first", False):
                target["rows"][:0] = rows
            else:
                target["rows"].extend(rows)
        # **ADR-0106: uploaded plugins a restore brought back without their
        # package.** Not plugins - nothing runs, nothing is switched - only a
        # row saying what to upload again, under its kind.
        for gone in missing:
            from_catalogue = gone.get("origin") == "catalogue"
            by_area.setdefault(area_of(gone.get("kind"), gone.get("area")), []).append({
                "key": f"{gone['id']}.missing", "type": "readonly", "label": gone.get("name", gone["id"]),
                "default": "Installing again" if from_catalogue else "Upload again", "uploaded": True,
                "note": ("Restored from a backup. It is installed again from the plugin catalogue "
                         "once the player reaches it; its settings and data are waiting.")
                if from_catalogue else
                f"Restored from a backup. Upload version {gone.get('version', '?')} again "
                "to use it; its settings and data are waiting.",
            })
        switch_group = by_id.get("plugins")
        if switch_group is not None:
            accent = switch_group.get("accent")
            for group in merged:
                if by_area.get(group.get("id")):
                    switch_group["rows"].append({"type": "group", "label": group["label"], "accent": accent})
                    switch_group["rows"].extend(by_area[group["id"]])
        return merged

    def __init__(
        self,
        store: SettingsStore,
        *,
        registry: list[dict] | None = None,
        defaults: dict[str, Callable[[], Any]] | None = None,
        wired: dict[str, Callable[[Any], None] | None] | None = None,
        lists: set[str] | None = None,
        on_change: Callable[[], None] | None = None,
        options: dict[str, Callable[[], Any]] | None = None,
        notes: dict[str, Callable[[], str | None]] | None = None,
        seed_path: Path = SEED_PATH,
        labels: dict[str, Callable[[], dict]] | None = None,
        groups: dict[str, Callable[[], dict]] | None = None,
        restrictions: dict[str, Callable[[], dict]] | None = None,
        shown: dict[str, Callable[[], bool]] | None = None,
        option_notes: dict[str, Callable[[], dict]] | None = None,
        option_tags: dict[str, Callable[[], dict]] | None = None,
        option_problems: dict[str, Callable[[], dict]] | None = None,
    ) -> None:
        self._store = store
        #: key -> whether the row is there at all, for a row that follows the
        #: hardware rather than another setting - the Cable row, while a cable
        #: is plugged in (ADR-0123). Read with every listing.
        self._shown = shown or {}
        #: What each option is called on screen, by `optionsFrom` source,
        #: where the stored value is a key and not a name to read (the skins'
        #: section names, ADR-0111: George's "Brand · Model" names).
        self._labels = labels or {}
        #: Which section each option is listed under, by `optionsFrom`
        #: source: a skin's type, for the skins in rotation (ADR-0195 C18).
        self._option_groups = groups or {}
        self._groups = registry if registry is not None else load_registry()
        self._rows = {r["key"]: r for g in self._groups for r in g["rows"]
                      if r["type"] != "group" and not r.get("mirror")}
        self._defaults = defaults or {}
        self._wired = wired or {}
        #: **`list` rows that act through their own route** rather than
        #: through `set` - `POST /settings/{key}/items` (ADR-0044 §1). They
        #: are wired in the only sense the word has here, "something acts on
        #: it", and until 2026-09-25 they reported `wired: false` and the
        #: panel marked them `data-unwired`. That is Phase 9 criterion 2's
        #: own mechanism lying about two rows that work: `wifi` joins a
        #: network and `bt_trusted` forgets a device.
        #:
        #: Declared rather than inferred from `type == "list"`, because a
        #: future list row with no handler behind it must still report
        #: itself unwired. `set` keeps refusing all of them - a list row is
        #: not written by writing a value.
        self._lists = set(lists or ())
        # An injected resolver wins over the module's, because only the
        # daemon knows where the corpus is and what the other row holds
        # (ADR-0051 §4).
        self._options = {**OPTION_RESOLVERS, **(options or {})}
        #: key -> {option: why}, for choices the hardware cannot honour.
        #: Injected by the daemon, because only it knows what the sound
        #: card can do.
        self._unavailable: dict[str, dict[Any, str]] = {}
        self._instead: dict[str, Any] = {}
        #: key -> a callable giving {option: why} as things are now - for a
        #: set that changes with what is installed (the skin types a screen
        #: has none of, 2026-10-05), read when needed rather than pushed.
        self._restrictions = restrictions or {}
        #: key -> what a plugin last said about its own row (ADR-0119): a
        #: state the row is in, not a value. In memory only - it is the
        #: plugin's to say again, and goes when the plugin does.
        self._status: dict[str, dict[str, str]] = {}
        #: key -> the core's own reading of what the row switches (ADR-0129).
        self._indicators: dict[str, dict[str, str]] = {}
        unknown_sources = set(options or ()) - OPTION_SOURCES
        if unknown_sources:
            raise ValueError(f"not an option source: {sorted(unknown_sources)}")
        self._on_change = on_change
        #: key -> the row's note as it is now, for a note that changes with
        #: the device (the Release row's *What's new*). None keeps the
        #: registry's own note.
        self._notes = notes or {}
        #: key -> {option: a line under it} as things are now, over the
        #: registry's own `optionNotes` - for options the hardware names (a
        #: USB DAC's details, George, 2026-10-12).
        self._option_notes = option_notes or {}
        self._option_tags = option_tags or {}
        self._option_problems = option_problems or {}
        self._seed = load_seed(self._rows, seed_path)
        unknown = (set(self._defaults) | set(self._wired) | self._lists | set(self._notes)
                   | set(self._restrictions) | set(self._shown) | set(self._option_notes)
                   | set(self._option_tags) | set(self._option_problems)) - set(self._rows)
        if unknown:
            raise ValueError(f"not in the registry: {sorted(unknown)}")
        not_lists = {k for k in self._lists if self._rows[k]["type"] != "list"}
        if not_lists:
            raise ValueError(f"declared as list rows but are not: {sorted(not_lists)}")

    def _is_shown(self, key: str) -> bool:
        provider = self._shown.get(key)
        if provider is None:
            return True
        try:
            return bool(provider())
        except Exception as exc:  # noqa: BLE001 - a row, not the page
            logger.warning("settings: cannot tell whether %s is shown: %s", key, exc)
            return False

    def row(self, key: str) -> dict:
        try:
            return self._rows[key]
        except KeyError:
            raise UnknownSetting(key) from None

    def restrict(self, key: str, unavailable: dict[Any, str], instead: Any = None) -> None:
        """Grey out options the hardware cannot honour, or clear the set by
        passing an empty one. `instead` is what is in force in place of a
        greyed-out stored choice; without it, the first option still open
        (ADR-0155: Fixed, not Software, on the tested optical adapter).

        **The stored value is never touched**, which is what makes handing
        the choice back free. George: *"When changing back to dac set the
        previously selected option. If there is no previous selection
        default to variable."* - the first is the store, still there; the
        second is the row's own default.
        """
        self.row(key)
        if unavailable:
            self._unavailable[key] = dict(unavailable)
        else:
            self._unavailable.pop(key, None)
        if unavailable and instead is not None:
            self._instead[key] = instead
        else:
            self._instead.pop(key, None)

    def report(self, key: str, state: str | None, text: str | None = None,
               error: str | None = None) -> bool:
        """**A plugin says what its row is** (ADR-0119): `done` with a few
        words (*Claimed*), `failed` with a sentence, or None to say nothing.
        Returns whether that changed anything, so a plugin repeating itself
        costs no settings revision."""
        self.row(key)
        if state is None:
            return self._status.pop(key, None) is not None
        if state not in STATUS_STATES:
            raise InvalidValue(f"not a row state: {state!r}")
        status = {"state": state}
        if text:
            status["text"] = str(text)[:STATUS_TEXT_MAX]
        if error:
            status["error"] = str(error)[:STATUS_TEXT_MAX]
        if self._status.get(key) == status:
            return False
        self._status[key] = status
        return True

    def reported(self, key: str) -> dict | None:
        """What a plugin last said its row is (`report`), or None."""
        found = self._status.get(key)
        return dict(found) if found else None

    def indicate(self, key: str, tone: str | None, text: str | None = None) -> bool:
        """**What a switched-on service is doing, on the heading above its
        rows** (ADR-0129 as amended), keyed by its switch: `ok`, `wait` or `bad` with a word or two - *Connected*.
        None says nothing. Returns whether that changed anything."""
        self.row(key)
        if tone is None:
            return self._indicators.pop(key, None) is not None
        if tone not in INDICATOR_TONES:
            raise InvalidValue(f"not an indicator tone: {tone!r}")
        indicator = {"tone": tone, "text": str(text or "")[:STATUS_TEXT_MAX]}
        if self._indicators.get(key) == indicator:
            return False
        self._indicators[key] = indicator
        return True

    def forget_reports(self, prefix: str) -> bool:
        """A plugin that leaves takes what it said with it."""
        gone = [k for k in self._status if k.startswith(prefix)]
        for key in gone:
            del self._status[key]
        return bool(gone)

    @memo.once
    def _blocked(self, key: str) -> dict[Any, str] | None:
        """What cannot be had for this row now: pushed by `restrict`, or
        read from a restriction provider. Pushed wins."""
        if key in self._unavailable:
            return self._unavailable[key]
        provider = self._restrictions.get(key)
        if provider is None:
            return None
        try:
            return dict(provider()) or None
        except Exception as exc:  # noqa: BLE001 - nothing greyed beats a broken screen
            logger.warning("settings: what %s cannot offer is unknown: %s", key, exc)
            return None

    def all_rows(self) -> list[dict]:
        """Every row, plugins' included, in the registry's order."""
        return list(self._rows.values())

    def value(self, key: str) -> Any:
        row = self.row(key)
        blocked = self._blocked(key)
        if blocked:
            # What is in force, which is not what is stored: the stored
            # choice is waiting for the hardware that can honour it.
            stored = self._value(key)
            if stored in blocked:
                if self._instead.get(key) not in (None, *blocked):
                    return self._instead[key]
                for option in row.get("options") or ():
                    if option not in blocked:
                        return option
            return stored
        return self._value(key)

    def _value(self, key: str) -> Any:
        row = self.row(key)
        stored = self._store.get(key, _MISSING)
        if stored is not _MISSING:
            return self._still_offered(row, stored)
        if key in self._seed:
            return self._seed[key]
        if key in self._defaults:
            return self._defaults[key]()
        return row.get("default")

    @staticmethod
    def _still_offered(row: dict, stored: Any) -> Any:
        """**A stored choice the row no longer offers is not trusted.** An
        option taken out of the registry (Space and Season, 2026-10-11, after
        a player had stored Space) would otherwise stay in force and make the
        row refuse every write that carries it. A list keeps what is still
        offered and falls back to the default when nothing is; a single
        choice falls back to the default. Rows whose options come from the
        system (`optionsFrom`) are left alone: those change with the hardware
        and say so through `unavailable`."""
        options = row.get("options")
        if row.get("optionsFrom") is not None or not isinstance(options, list) or not options:
            return stored
        if row.get("type") == "multi" and isinstance(stored, list):
            kept = [v for v in stored if v in options]
            return kept if kept else row.get("default")
        if row.get("type") == "choice" and stored not in options:
            return row.get("default")
        return stored

    def to_json(self) -> list[dict]:
        """Every row, including the ones the screen will not draw.

        ADR-0044 §6: **the API publishes the row, the panel filters.** The
        rule itself stays here - it is transitive and cycle-sensitive, and one
        tested implementation beats the same recursion written twice - so each
        row carries the answer as `visible` and the panel does nothing but
        obey it. A client that wants the whole inventory (ADR-0022's
        catalogue) still has it.
        """
        values = {key: self.value(key) for key in self._rows}
        groups = []
        for group in self._groups:
            rows = []
            # **A heading governs its section, and a group all of it**
            # (George, 2026-10-05: with Headless on, every setting that needs
            # a screen is hidden - whole sections, and Enrichment whole). One
            # condition per row stays the rule; these stack on top of it, so
            # *Strip below the tiles* keeps Lyrion Client's and gains the
            # screen's from its heading.
            governing = [c for c in (group.get("onlyWhen"),) if c]
            heading = None
            for row in group["rows"]:
                if row["type"] == "group":
                    heading = row.get("onlyWhen")
                    # Switched off, a service says nothing: the Library's
                    # Lyrion heading stays when off, and kept its last
                    # "Ready" (2026-10-19).
                    if (row.get("indicatorOf") in self._indicators
                            and self.value(row["indicatorOf"]) is not False):
                        row = {**row, "indicator": dict(self._indicators[row["indicatorOf"]])}
                    rows.append(row)
                    continue
                public = {k: v for k, v in row.items() if k != "default"}
                source = row.get("optionsFrom")
                if source is not None:
                    public["options"] = list(self._options.get(source, tuple)())
                    if source in OPTION_TAGS:
                        public["optionTags"] = OPTION_TAGS[source]()
                    if source in OPTION_PROBLEMS:
                        public["optionProblems"] = OPTION_PROBLEMS[source]()
                    if source in self._labels:
                        public["optionLabels"] = self._labels[source]()
                    if source in self._option_groups and row["type"] == "multi":
                        public["optionGroups"] = self._option_groups[source]()
                # The value already worked out for `visible`: a row's
                # default can be a system read, and every one was being made
                # twice per request (2026-10-05).
                public["value"] = values[row["key"]]
                # Injected for a daemon's own list (the outputs): the same
                # *Tested* tags and problem lines as the static lists.
                if row["key"] in self._option_tags:
                    public["optionTags"] = self._option_tags[row["key"]]()
                # **The option the row falls back to, tagged** (ADR-0180,
                # design/source/31 S02): *From your time zone* beside the
                # time zone's country, whatever is chosen now.
                tag = public.pop("defaultTag", None)
                if tag:
                    fallback = (self._defaults[row["key"]]() if row["key"] in self._defaults
                                else row.get("default"))
                    if fallback is not None:
                        public["optionTags"] = {**public.get("optionTags", {}), str(fallback): tag}
                if row["key"] in self._option_problems:
                    public["optionProblems"] = self._option_problems[row["key"]]()
                if row["key"] in self._option_notes:
                    extra = self._option_notes[row["key"]]()
                    if extra:
                        public["optionNotes"] = {**(row.get("optionNotes") or {}), **extra}
                # A mirror keeps its own note: the switch's changing one (the
                # server's stage) is said by the heading above it, and
                # swapping it in moved everything below (2026-10-19).
                if row["key"] in self._notes and not row.get("mirror"):
                    note = self._notes[row["key"]]()
                    if note:
                        public["note"] = note
                # A row is wired when something acts on it. For most that is
                # a `set` callback; for a `list` it is the items route.
                public["wired"] = row["key"] in self._wired or row["key"] in self._lists
                blocked = self._blocked(row["key"])
                if blocked:
                    public["unavailable"] = dict(blocked)
                if row["key"] in self._status:
                    public["status"] = dict(self._status[row["key"]])
                public["visible"] = self._is_shown(row["key"]) and visible(row, self._rows, values) and all(
                    visible({"onlyWhen": c}, self._rows, values)
                    for c in governing + ([heading] if heading else [])
                )
                rows.append(public)
            groups.append({**group, "rows": rows})
        return groups

    def kept(self, key: str) -> Any:
        """A value the player keeps for itself - an `_`-key no row names
        (the software level, the hardware prompt's record)."""
        if not key.startswith("_"):
            raise UnknownSetting(f"{key} is a setting; read it with value()")
        return self._store.get(key)

    def keep(self, key: str, value: Any) -> None:
        if not key.startswith("_"):
            raise UnknownSetting(f"{key} is a setting; write it with set()")
        self._store.set(key, value)

    def set(self, key: str, value: Any) -> Any:
        row = self.row(key)
        # `validate` owns the question of what takes a value: a server list
        # does, every other list does not, and the rest follow SETTABLE.
        if row["type"] not in SETTABLE and row["type"] != "list":
            raise NotSettable(f"{key} is {row['type']} and takes no value")
        if row["type"] == "list" and row.get("kind") != "server":
            raise NotSettable(f"{key} is a list and takes no value")
        if key not in self._wired:
            raise NotWired(f"{key} is not wired yet")
        # `multi` rows take a list, which is not a dict key - and a list is
        # never an option anyway.
        blocked = self._blocked(key) or {}
        if isinstance(value, Hashable) and value in blocked:
            raise Locked(blocked[value])
        source = row.get("optionsFrom")
        value = validate(row, value, options=list(self._options[source]()) if source else None)
        if value == "" and row["type"] == "text":
            # Clearing a text value falls back to deployment config (ADR-0035 §4).
            self._store.delete(key)
            value = self.value(key)
        else:
            self._store.set(key, value)
        callback = self._wired[key]
        if callback is not None:
            callback(value)
        if self._on_change is not None:
            self._on_change()
        return value

    def run(self, key: str) -> None:
        row = self.row(key)
        if row["type"] != "action":
            raise NotSettable(f"{key} is {row['type']}, not an action")
        if key not in self._wired:
            raise NotWired(f"{key} is not wired yet")
        callback = self._wired[key]
        if callback is not None:
            callback(None)


_MISSING = object()
