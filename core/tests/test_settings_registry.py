"""ADR-0035: the settings registry and API."""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from gexis_core.settings import SettingsStore
from gexis_core.settings_registry import (
    Locked,
    ONLY_WHEN_ANY,
    SETTABLE,
    InvalidValue,
    NotSettable,
    NotWired,
    Settings,
    UnknownSetting,
    _check_pair,
    load_registry,
    validate,
    visible,
)
from gexis_core.state import StateStore
from gexis_core.wsserver import StateServer

DESIGN = Path(__file__).parents[2] / "design" / "source" / "Settings.dc.html"


def _rows():
    return [r for g in load_registry() for r in g["rows"] if r["type"] != "group"]


def test_the_shipped_registry_loads_and_every_number_is_bounded():
    rows = _rows()
    assert len({r["key"] for r in rows}) == len(rows)
    assert all("min" in r and "max" in r for r in rows if r["type"] == "number")


#: Design keys the registry does not have yet, **each owed to a named
#: subphase**. A key not owed to one is a key nobody planned for, which is
#: what this assertion catches.
#:
#: `handoff_duration` and `reboot` were on this list until 2026-09-20 and
#: were owed to nobody - George found both missing on the panel. Neither has
#: a feature behind it, so both belonged in 9d and landed there. **Checking
#: the list against the plan is the step that was skipped**; it is written
#: out here so the next omission is a test failure rather than a discovery.
#:
#: **It is empty now, and it can only shrink.** `skin` was the last entry:
#: the picker arrived in the 2026-09-22 drop and the row with it
#: (ADR-0051 §4).
#: Phase 13b's rows (ADR-0109, ADR-0022 inventory), built with the screen
#: and the skin plugins.
DESIGN_KEYS_NOT_YET_IN_THE_REGISTRY: set[str] = {"skin_size"}

#: A design key the registry **deliberately** does not have, which is a
#: different statement from "not yet" and has to be said out loud: ADR-0022's
#: amendment makes the drop the point of truth, so a row we decline is a
#: decision, not a gap.
#:
#: `weather_key` gates four rows in the drop on the assumption that a weather
#: provider needs a key. **Open-Meteo does not** (ADR-0047 §2a, Finding 043),
#: so the row would store nothing and gate on nothing. The three rows left
#: hang off `idle_weather` instead.
#:
#: `idle_minmax` hid the day's high and low. George, 2026-09-22: *"the min
#: and max option in settings you can remove as it is not needed"* - the
#: design draws both numbers in both forecast layouts, so the row existed to
#: turn off something nobody would.
#:
#: **This set only grows with George's agreement**, and both of these are
#: his.
#: `per_renderer_volume` joined them on 2026-09-23, with the machinery
#: behind it: since ADR-0054 §5 a renderer is *asked* where it is when it
#: takes the device, so a second copy of what the renderer already
#: remembers decides nothing. Measured before deleting: 12 acquisitions,
#: 12 answers, 0 fallbacks. George: "delete them".
#: `boot_volume` joined them the same day, with the unit behind it.
#: Measured over two boots: the converter comes up at -20 dB of its own
#: accord, nothing carries a level across a boot, and nothing plays before
#: a renderer acquires - at which point ADR-0054 §5 sets the level from the
#: renderer itself (Finding 047 §10). ADR-0018's boot level is amended out.
DESIGN_KEYS_WE_DECLINED = {
    "weather_key", "idle_minmax", "per_renderer_volume", "boot_volume",
    # ADR-0094, George 2026-09-26: "remove the Transition screen threshold
    # setting" - every takeover is shown, for the length the user sets.
    "handoff_threshold",
}


#: Rows the design draws that a later decision took out of the registry -
#: not declined, ended: ADR-0195 (George chose Glass, 2026-12-09) leaves the
#: needle fall time and the spectrum smoothing nothing to set, Glass having
#: ballistics of its own.
DESIGN_KEYS_ENDED = {"meter_fall", "spectrum_smoothing"}
#: Not a row. The Wi-Fi password sheet builds its key at runtime from the
#: network name - `k: 'wifi_pass_' + it[0]` - and the literal prefix is all
#: the regex below can see. It will never be a registry key. Nor is *Upload
#: a plugin*: Settings draws it itself on a phone (ADR-0106).
DESIGN_KEYS_THAT_ARE_NOT_ROWS = {"wifi_pass_", "plugin_upload"}

#: The design's own names for rows we named first (round 2 drew the Updates
#: group after 13c had built it; the review asked Claude Design to adopt
#: ours).
DESIGN_KEYS_NAMED_OTHERWISE = {"release": "update_status", "check_now": "update_check",
                               "update_now": "update_install",
                               # George, 2026-10-06: the design's three Lyrion
                               # Client rows are one tile.
                               "sweep_portraits": "sweep_all", "sweep_covers": "sweep_all",
                               "sweep_status": "sweep_all"}

#: Rows a plugin's manifest brings (ADR-0086), not the registry: the design
#: draws Beszel's and Plexamp's.
DESIGN_KEYS_FROM_MANIFESTS = {"plugin_beszel", "plugin_plexamp", "beszel_hub", "beszel_token"}


def test_registry_keys_are_the_designs_keys_apart_from_recorded_deviations():
    # Quoted either way: round 2 (2026-10-01) writes `k: "idle_timeout"`, and a
    # pattern for single quotes alone found no keys at all - the guard passed
    # by seeing nothing.
    design_keys = set(
        re.findall(r"\bk:\s*['\"]([a-z_0-9]+)['\"]", DESIGN.read_text())
    ) - DESIGN_KEYS_THAT_ARE_NOT_ROWS
    assert len(design_keys) > 50, "the design's keys were not found: the pattern no longer matches"
    design_keys = {DESIGN_KEYS_NAMED_OTHERWISE.get(k, k) for k in design_keys} - DESIGN_KEYS_FROM_MANIFESTS
    ours = {r["key"] for r in _rows()}
    # `idle_grace` was merged into `idle_timeout` (ADR-0033) and is gone
    # from the drop, so every outstanding gap belongs to 9g or 9h.
    # The declined rows are gone from the design since round 2; none may
    # come back.
    assert not design_keys & DESIGN_KEYS_WE_DECLINED
    assert design_keys - ours - DESIGN_KEYS_ENDED == DESIGN_KEYS_NOT_YET_IN_THE_REGISTRY
    # Every row below is one the 2026-09-20 drop stopped surfacing.
    # ADR-0022's amendment keeps them inventoried - George: "decisions. They
    # should still be kept on a list, but not used at this point in the
    # settings screen" - so they stay in the registry and gain
    # `surfaced: false` in 9d rather than being deleted.
    #
    # The four rows that used to be listed here as ours-only -
    # drawer_on_external, drawer_autohide, listenbrainz_token and fanart_key -
    # are in the design now; the drop adopted them.
    #
    # `wallpaper_topics`, `background_interval` and `background_brightness`
    # are 9g's, appended to ADR-0022's inventory on George's confirmation
    # (2026-09-21): Pixabay takes one category per request and the drop has
    # no row for which ones, for how often the picture changes, or for how
    # bright it is.
    # Round 2 (2026-10-01) drew several of these (the Updates group, Legal,
    # the visualiser's record speed...), so the rows only we have are a
    # subset of this recorded list: a new row of ours the design lacks must
    # be added here, with its reason.
    assert ours - design_keys <= {
        "api_loopback", "backup", "brightness",
        "confidence", "factory_reset", "idle_close", "image_build",
        "lms_player", "log_level", "plugins", "power", "release_ladder",
        "seek_reanchor", "spotify_name", "theme",
        # ADR-0120 §5, George's "1.a" (2026-10-05): the owner's own key,
        # TheAudioDB's shared test key without one.
        "theaudiodb_key",
        # ADR-0121 §7 (2026-10-05): the phone as the panel's touchpad.
        "phone_touchpad", "pointer_speed",
        # ADR-0121 §3, amended 2026-10-05: Claude Design's two cursor sets.
        "pointer_style",
        # ADR-0118 B (2026-10-05): Lyrion's own menus on the home screen.
        "lms_extended_nav",
        # ADR-0125 (2026-10-07): the problem report, downloaded.
        "problem_report",
        # ADR-0156 (George, 2026-10-21): a Home Assistant dashboard on the
        # screen - its address, its button, and its times in place of the
        # idle screen.
        "dashboard_url", "dashboard_button", "dashboard_schedule", "dashboard_times",
        # ADR-0197 (George, 2026-12-13): balance, loudness and crossfeed, each
        # output's, beside the equaliser; where loudness starts and its
        # strength (G8, George, 2026-12-14).
        "balance", "loudness", "crossfeed", "loudness_start", "loudness_strength",
        # ADR-0176 (George, 2026-11-07): a page from Home Assistant on the
        # screen, for a while - the owner's switch.
        "ha_pages",
        # ADR-0126 (2026-10-07): hardware reports from owners.
        "hardware_report",
        # ADR-0123 (2026-10-08): the cable, shown while one is plugged in.
        "cable",
        # ADR-0141 D2/D4 (George, 2026-10-12): the screen's port, one tile -
        # a choice on a two-port Pi, information on a one-port board.
        "screen_port", "screen_port_info",
        # ADR-0146 (George, 2026-10-13): the meters' gain, a fourth tweak,
        # and how far the needles follow the volume, a fifth.
        "meter_gain", "meter_follow",
        # ADR-0148 (George, 2026-10-14): the size of the screen's writing.
        "text_size",
        # ADR-0201 (George, 2026-12-25): the waveform's two looks, or the
        # plain bar.
        "progress_bar",
        # ADR-0149 (George, 2026-10-18, appended to ADR-0022's inventory on
        # his confirmation): the library on the screen, and first use's
        # part 2 asked again.
        "lms_library", "personalise",
        # ADR-0152 (George, 2026-10-19, appended to ADR-0022's inventory on
        # his confirmation): the API's own page on the player.
        "api_explorer",
        # George, 2026-10-19: Simple, Extended or Off, one choice over
        # lms_library and lms_extended_nav.
        "library_navigation",
        # ADR-0162 (George, 2026-10-25): the equaliser's row, which opens
        # its own page (design/source/20); the design's Settings predates it.
        "equaliser",
        # ADR-0175 (George, 2026-11-05): room correction's row, drawn in
        # design/source/29, not in the design's Settings.
        "room_correction",
        # ADR-0162 (George, 2026-12-06): the equaliser's margin, a hidden
        # setting - inventoried in ADR-0022, never drawn.
        "eq_margin",
        # ADR-0055, 2026-09-23: the design has no output picker, because
        # the design did not know the device has four playback outputs and
        # that two of them cannot be turned down.
        "output_device",
        # ADR-0180 (George, 2026-11-13, appended to ADR-0022's inventory on
        # his confirmation): internet radio's switch and *Popular here*'s
        # country, as the other sources' rows; the design's Settings
        # predates it.
        "radio_enabled", "radio_country",
        "background_brightness", "background_interval", "idle_clock",
        "time_display", "updates", "volume_managed", "wallpaper_topics",
        # ADR-0133, 2026-10-10: the player's own wallpapers, which the design
        # predates - styles, time of day, seasons, holidays.
        "wallpaper_styles", "wallpaper_time_of_day", "wallpaper_seasons", "wallpaper_holidays",
        "waiting_clock",
        # Finding 118: the weather icons' animations hold half a core; the
        # owner chooses (George, 2026-10-11).
        "idle_icon_motion",
        # ADR-0133 amended 2026-10-11 (second): the idle screen's switch, and
        # the home screen's own background (George).
        "idle_enabled", "waiting_background", "waiting_background_brightness",
        "waiting_background_interval", "waiting_wallpaper_topics", "waiting_wallpaper_styles",
        "waiting_wallpaper_time_of_day", "waiting_wallpaper_seasons", "waiting_wallpaper_holidays",
        # ADR-0135, 2026-10-11: display standby (George).
        "standby_schedule", "standby_times", "standby_wake",
        # ADR-0058, 2026-09-23: George asked for the three numbers that decide
        # how the visualisation *moves*. The design has no rows for them
        # because until this week nobody knew which knobs there were.
        "spectrum_smoothing", "meter_fall", "meter_smoothing",
        # ADR-0059, 2026-09-24: the two buttons George asked for and the row
        # that reports them. The design has no rows for these because the
        # design assumed LMS's pictures were the pictures.
        "sweep_portraits", "sweep_covers", "sweep_status",
        # ADR-0083, 2026-09-25: `backup` is the design's and this is its other
        # half. A backup nobody can put back is a file, not a backup - and the
        # design has no row for it because the design predates the device
        # holding anything worth losing.
        "restore",
        # ADR-0096 as amended, 2026-09-27: the animated skins' two rows, which
        # George chose from a proposal - the design predates skins that move.
        "skin_motion", "record_speed",
        # ADR-0097, 2026-09-27: George chose the setting after the numbers.
        "rotation_mode",
        # ADR-0195 C18, 2026-12-09: George's skins in rotation, after the
        # mock-ups - the design predates the collection's size.
        "skin_rotation",
        # George, 2026-09-28: the Setup design drew a clock format with
        # nothing behind it; he asked for it in Settings as well as setup.
        "clock_format",
        # ADR-0099, 2026-09-27: George asked for both pages.
        "legal", "credits",
        # ADR-0116, 2026-10-03: George asked for the last 10 releases' notes.
        "changelog",
        # ADR-0117 decision 3, 2026-10-04: George kept the setting, for a
        # DAC board that cannot name itself. The design predates boards.
        "sound_card_board",
        # ADR-0054 §5, amended 2026-09-28: George's cap on the starting level
        # of a renderer that is handed one (Spotify, and a plugin that declares `volume_handed`). The design
        # predates sources that keep their own.
        "start_max",
        # ADR-0103, 2026-09-28: George asked for persistent logs behind a
        # debug switch. The design predates a device worth debugging.
        "debug_logs",
        # ADR-0105 section 6, Phase 13c step 5: the Updates screen George
        # accepted with the ADR (installed version, check, update now,
        # Manual / Automatic), and the channel he confirmed on 2026-09-30.
        # The design predates updates over the network.
        "update_status", "update_check", "update_install", "update_channel",
        # George, 2026-10-01: the update gets its own tile.
        "software_update",
        # ADR-0111: the visualiser's skins, a switch on the Plugins screen.
        "visualiser_skins",
    }


def test_navigation_is_gone_and_lists_replaced_it():
    """ADR-0044 §1: `action` + `navigation: true` was a row that could never
    be wired - `run()` raised NotWired for it unconditionally - so a
    sub-screen behind one could never be finished. `list` means what it
    does, and nothing carries `navigation` any more."""
    assert not [r for r in _rows() if r.get("navigation")]
    lists = {r["key"] for r in _rows() if r["type"] == "list"}
    # `restore` joined them 2026-09-25 (ADR-0083). It is a list for the same
    # reason `bt_trusted` is: the items are found on the device, not written
    # down here, and each one is acted on rather than selected.
    assert lists == {"bt_trusted", "wifi", "lms_server", "restore"}
    # A list is navigation, not a value: it never takes a scalar write.
    assert all(r["type"] not in SETTABLE for r in _rows() if r["type"] == "list")


@pytest.mark.parametrize(
    ("row", "value", "ok"),
    [
        ({"key": "t", "type": "toggle"}, True, True),
        ({"key": "t", "type": "toggle"}, 1, False),
        ({"key": "c", "type": "choice", "options": ["A", "B"]}, "B", True),
        ({"key": "c", "type": "choice", "options": ["A", "B"]}, "C", False),
        ({"key": "n", "type": "number", "min": 1, "max": 60}, 5, True),
        ({"key": "n", "type": "number", "min": 1, "max": 60}, 61, False),
        ({"key": "n", "type": "number", "min": 1, "max": 60}, True, False),
        ({"key": "n", "type": "number", "min": 1, "max": 60}, float("nan"), False),
        ({"key": "x", "type": "text"}, "  http://a/  ", True),
        ({"key": "x", "type": "text"}, 42, False),
        ({"key": "x", "type": "text"}, "a" * 501, False),
    ],
)
def test_validate_by_row_type(row, value, ok):
    if ok:
        validate(row, value)
    else:
        with pytest.raises(InvalidValue):
            validate(row, value)


def test_text_is_trimmed():
    assert validate({"key": "x", "type": "text"}, "  http://a/  ") == "http://a/"


def test_a_number_row_without_bounds_is_rejected(tmp_path):
    path = tmp_path / "r.json"
    path.write_text(json.dumps([{"id": "g", "rows": [{"key": "n", "type": "number"}]}]))
    with pytest.raises(ValueError):
        load_registry(path)


REGISTRY = [
    {
        "id": "g",
        "label": "G",
        "rows": [
            {"type": "group", "label": "Sub"},
            {"key": "idle_timeout", "type": "number", "min": 1, "max": 60, "default": 5},
            {"key": "idle_url", "type": "text", "default": None},
            {"key": "version", "type": "readonly", "default": None},
            {"key": "power", "type": "action"},
            {"key": "bt_trusted", "type": "list", "empty": "Nothing paired."},
        ],
    }
]


@pytest.fixture
def store(tmp_path):
    s = SettingsStore(tmp_path / "settings.db")
    yield s
    s.close()


def test_stored_beats_config_beats_registry_default(store):
    settings = Settings(store, registry=REGISTRY, defaults={"idle_url": lambda: "http://from-config/"})
    assert settings.value("idle_timeout") == 5
    assert settings.value("idle_url") == "http://from-config/"
    store.set("idle_url", "http://from-user/")
    assert settings.value("idle_url") == "http://from-user/"


def test_unwired_rows_render_but_refuse_writes(store):
    settings = Settings(store, registry=REGISTRY)
    rows = {r.get("key"): r for r in settings.to_json()[0]["rows"]}
    assert rows["idle_timeout"]["value"] == 5 and rows["idle_timeout"]["wired"] is False
    assert "default" not in rows["idle_timeout"]
    with pytest.raises(NotWired):
        settings.set("idle_timeout", 10)
    assert store.get("idle_timeout") is None


def test_a_wired_write_stores_calls_back_and_bumps_revision(store):
    seen, bumps = [], []
    settings = Settings(store, registry=REGISTRY, wired={"idle_timeout": seen.append}, on_change=lambda: bumps.append(1))
    assert settings.set("idle_timeout", 10) == 10
    assert store.get("idle_timeout") == 10 and seen == [10] and bumps == [1]
    with pytest.raises(InvalidValue):
        settings.set("idle_timeout", 0)


def test_readonly_and_action_take_no_value_and_a_list_is_neither(store):
    settings = Settings(store, registry=REGISTRY, wired={"power": None})
    with pytest.raises(NotSettable):
        settings.set("version", "x")
    with pytest.raises(NotSettable):
        settings.run("idle_timeout")
    with pytest.raises(UnknownSetting):
        settings.value("nope")
    # A list is navigation with items: it is not an action, so it cannot be
    # run, and it is not settable, so it takes no scalar. Before ADR-0044
    # these rows were `action` + `navigation: true`, which `run()` rejected
    # with NotWired - a row that could never be wired, behind which a
    # sub-screen could never be finished.
    with pytest.raises(NotSettable):
        settings.run("bt_trusted")
    with pytest.raises(NotSettable):
        settings.set("bt_trusted", "anything")


def test_wiring_an_unknown_key_fails_at_startup(store):
    with pytest.raises(ValueError):
        Settings(store, registry=REGISTRY, wired={"nope": None})


async def test_settings_routes(store, monkeypatch):
    # `/settings` counts `bt_trusted`'s devices on the way out. Nothing here
    # is about BlueZ, and a test that reaches the system bus to find that
    # out is a test about the machine it runs on.
    async def no_bluetooth(call, *args):
        return []

    monkeypatch.setattr(StateServer, "_bluetooth", staticmethod(no_bluetooth))
    state = StateStore({})
    settings = Settings(
        store, registry=REGISTRY, wired={"idle_timeout": None}, on_change=state.bump_settings_revision
    )
    server = StateServer(state, settings=settings)
    async with TestClient(TestServer(server.make_app())) as client:
        body = await (await client.get("/settings")).json()
        assert body["groups"][0]["rows"][1]["key"] == "idle_timeout"
        saved = await client.put("/settings/idle_timeout", json={"value": 7})
        assert saved.status == 200
        assert state.state.to_json()["settings_revision"] == 1
        # The answer names the revision the save made, so the page that saved
        # reloads once, not again when the broadcast arrives (2026-10-16).
        assert (await saved.json())["revision"] == 1
        assert (await client.put("/settings/idle_timeout", json={"value": 99})).status == 400
        assert (await client.put("/settings/idle_url", json={"value": "x"})).status == 409
        assert (await client.put("/settings/version", json={"value": "x"})).status == 405
        assert (await client.put("/settings/nope", json={"value": 1})).status == 404
        assert (await client.put("/settings/idle_timeout", json={})).status == 400
        # A list is not an action: POSTing it is 405 (NotSettable), where an
        # action nobody has wired is 409 (NotWired). Before ADR-0044 this row
        # was `action` + `navigation: true` and gave 409 - a row that looked
        # runnable and never could be.
        assert (await client.post("/settings/bt_trusted")).status == 405
        assert (await client.post("/settings/power")).status == 409


async def test_surface_is_panel_from_loopback():
    server = StateServer(StateStore({}))
    async with TestClient(TestServer(server.make_app())) as client:
        assert await (await client.get("/surface")).json() == {"surface": "panel"}


def test_timezone_is_read_from_the_localtime_link(tmp_path):
    from gexis_core.__main__ import read_timezone

    zone = tmp_path / "usr/share/zoneinfo/Europe/Berlin"
    zone.parent.mkdir(parents=True)
    zone.write_bytes(b"TZif")
    link = tmp_path / "localtime"
    link.symlink_to(zone)
    assert read_timezone(link) == "Europe/Berlin"
    assert read_timezone(tmp_path / "missing") is None


def test_clearing_a_text_value_falls_back_to_config(store):
    settings = Settings(
        store, registry=REGISTRY, defaults={"idle_url": lambda: "http://from-config/"}, wired={"idle_url": None}
    )
    assert settings.set("idle_url", "http://from-user/") == "http://from-user/"
    assert settings.set("idle_url", "   ") == "http://from-config/"
    assert store.get("idle_url") is None


def _seed(tmp_path, text):
    path = tmp_path / "seed.json"
    path.write_text(text)
    return path


def test_a_flash_time_seed_beats_config_and_loses_to_a_stored_value(store, tmp_path):
    settings = Settings(
        store,
        registry=REGISTRY,
        defaults={"idle_url": lambda: "http://from-config/"},
        wired={"idle_timeout": None},
        seed_path=_seed(tmp_path, '{"idle_timeout": 12, "idle_url": "http://from-seed/"}'),
    )
    assert settings.value("idle_timeout") == 12
    assert settings.value("idle_url") == "http://from-seed/"
    settings.set("idle_timeout", 30)
    assert settings.value("idle_timeout") == 30


def test_a_missing_seed_is_normal(store, tmp_path):
    settings = Settings(store, registry=REGISTRY, seed_path=tmp_path / "absent.json")
    assert settings.value("idle_timeout") == 5


@pytest.mark.parametrize(
    "text",
    ['{"idle_timeout": 999}', '{"nope": 1}', "[1, 2]", "not json", '{"version": "x"}'],
)
def test_a_bad_seed_entry_is_dropped_not_fatal(store, tmp_path, text):
    settings = Settings(store, registry=REGISTRY, seed_path=_seed(tmp_path, text))
    assert settings.value("idle_timeout") == 5


def test_a_seeded_output_or_skin_is_kept_though_only_the_daemon_knows_the_options(store, tmp_path):
    """Review, 2026-10-12: the seed was checked against the module's
    placeholder resolvers, which offer nothing, so every flash-time output or
    skin was dropped as "not an available option"."""
    groups = [{"group": "g", "label": "G", "rows": [
        {"key": "output_device", "type": "choice", "optionsFrom": "output_device", "default": None},
        {"key": "skin", "type": "choice", "options": [], "optionsFrom": "skin_corpus", "default": None},
        {"key": "tz", "type": "choice", "options": [], "optionsFrom": "timezones", "default": "UTC"},
    ]}]
    settings = Settings(
        store, registry=groups,
        options={"output_device": lambda: ["dac-a", "hdmi"], "skin_corpus": lambda: ["skin-a"]},
        seed_path=_seed(tmp_path, '{"output_device": "dac-b", "skin": "skin-a", "tz": "Nowhere/Never"}'),
    )
    assert settings.value("output_device") == "dac-b", "a card not plugged in at boot is still the choice"
    assert settings.value("skin") == "skin-a"
    assert settings.value("tz") == "UTC", "a source the module can answer is still checked"
    bad = Settings(store, registry=groups, seed_path=_seed(tmp_path, '{"output_device": 3, "skin": " "}'))
    assert bad.value("output_device") is None and bad.value("skin") is None


# ── ADR-0044's six mechanics ──────────────────────────────────────────────

def _vis(rows, values):
    by = {r["key"]: r for r in rows if r.get("key")}
    return {r["key"] for r in rows if r.get("key") and visible(r, by, values)}


def test_surfaced_false_hides_a_row_the_api_still_publishes():
    """ADR-0022's amendment: the inventory keeps every row it ever decided on
    and the screen shows the design's. George: "decisions. They should still
    be kept on a list, but not used at this point in the settings screen."
    """
    rows = [
        {"key": "shown", "type": "toggle"},
        {"key": "kept", "type": "toggle", "surfaced": False},
    ]
    assert _vis(rows, {}) == {"shown"}


def test_only_when_matches_a_value_and_ANY_matches_anything_present():
    rows = [
        {"key": "on", "type": "toggle"},
        {"key": "key", "type": "text"},
        {"key": "exact", "type": "toggle", "onlyWhen": ["on", True]},
        {"key": "any", "type": "text", "onlyWhen": ["key", ONLY_WHEN_ANY]},
    ]
    assert _vis(rows, {"on": False, "key": None}) == {"on", "key"}
    assert _vis(rows, {"on": True, "key": ""}) == {"on", "key", "exact"}
    assert _vis(rows, {"on": False, "key": "abc"}) == {"on", "key", "any"}
    # False is "not present" for ANY, the same as None and "" - a toggle that
    # is off has not been given a value in the sense the sentinel means.
    assert "any" not in _vis(rows, {"key": False})


def test_only_when_is_transitive():
    """The weather stack: Location depends on the key, which depends on the
    toggle. Turning the toggle off has to take all of them, not just the row
    naming it."""
    rows = [
        {"key": "weather", "type": "toggle"},
        {"key": "weather_key", "type": "text", "onlyWhen": ["weather", True]},
        {"key": "location", "type": "text", "onlyWhen": ["weather_key", ONLY_WHEN_ANY]},
    ]
    assert _vis(rows, {"weather": True, "weather_key": "k"}) == {"weather", "weather_key", "location"}
    # The key is hidden, so Location goes with it even though its own
    # condition is satisfied.
    assert _vis(rows, {"weather": False, "weather_key": "k"}) == {"weather"}


def test_only_when_cycle_hides_rather_than_recursing():
    rows = [
        {"key": "a", "type": "toggle", "onlyWhen": ["b", True]},
        {"key": "b", "type": "toggle", "onlyWhen": ["a", True]},
    ]
    assert _vis(rows, {"a": True, "b": True}) == set()


def test_the_loader_rejects_a_vocabulary_that_cannot_work(tmp_path):
    def write(groups):
        path = tmp_path / "r.json"
        path.write_text(json.dumps(groups))
        return path

    def rows(*r):
        return [{"id": "g", "label": "G", "rows": list(r)}]

    # onlyWhen naming a key that does not exist
    with pytest.raises(ValueError, match="unknown setting"):
        load_registry(write(rows({"key": "a", "type": "toggle", "onlyWhen": ["nope", True]})))
    # warn naming an option that does not exist
    with pytest.raises(ValueError, match="warn names options"):
        load_registry(write(rows(
            {"key": "a", "type": "choice", "options": ["x"], "warn": {"y": "boom"}}
        )))
    # a per-option warn on something that is not a choice
    with pytest.raises(ValueError, match="only for a choice"):
        load_registry(write(rows({"key": "a", "type": "toggle", "warn": {"x": "boom"}})))
    # a row-level warn on a row that takes no value: there is no sheet to
    # show it in (ADR-0044 §2, amended 2026-09-22)
    with pytest.raises(ValueError, match="takes a value"):
        load_registry(write(rows({"key": "a", "type": "readonly", "warn": "boom"})))
    # optionsFrom naming a source nothing provides
    with pytest.raises(ValueError, match="unknown optionsFrom"):
        load_registry(write(rows({"key": "a", "type": "choice", "optionsFrom": "nope"})))
    # a choice with neither options nor optionsFrom
    with pytest.raises(ValueError, match="options or optionsFrom"):
        load_registry(write(rows({"key": "a", "type": "choice"})))
    # and the shapes that are fine
    load_registry(write(rows(
        {"key": "a", "type": "choice", "options": ["x"], "warn": {"x": "careful"}},
        {"key": "b", "type": "choice", "optionsFrom": "skin_corpus"},
        {"key": "c", "type": "list", "empty": "Nothing found."},
        {"key": "d", "type": "toggle", "onlyWhen": ["a", "x"]},
        # the string form: about the row, not about one of its values
        {"key": "e", "type": "text", "warn": "This one bites."},
    )))


def test_the_device_name_warning_says_what_this_device_does():
    """The 2026-09-22 drop gives `device_name` a warning that says saving
    *restarts the services*. **It does not**: ADR-0048 writes all four and
    applies none of them until the next restart, on purpose, so the drop's
    sentence would describe a device that does not exist. The mechanic is
    the design's; the wording is this device's.

    **Amended 2026-10-05:** saving it from Settings now restarts the device
    (George: *"It should restart the device"*), so the warning says that -
    his sentence again, replacing his 2026-09-22 one."""
    row = next(r for r in _rows() if r["key"] == "device_name")
    assert isinstance(row["warn"], str)
    assert row["restart"] is True
    assert row["warn"] == "Changing it will restart the device."


def test_the_shipped_registry_hides_the_inventoried_rows_and_shows_the_rest():
    rows = _rows()
    kept = [r for r in rows if r.get("surfaced") is False]
    # 17 since 2026-09-24: George asked to see the confidence threshold,
    # which ADR-0059 now gates the artwork sweep on ("I am not seeing the
    # confidence setting in the enrichment menu").
    #
    # **16 since 2026-09-25**: `backup` was surfaced and wired (ADR-0083),
    # having been inventoried and unwired since ADR-0022 - which cost a hand
    # copy over SSH the day the card was reflashed. `restore` arrived with it
    # and was surfaced from the start, so it never appears in this count.
    #
    # **15 since 2026-09-30**: `updates` (Manual / Automatic) is surfaced
    # with the mechanism it names (ADR-0105 section 6: "surfaced when the
    # mechanism exists").
    #
    # **17 since 2026-10-01**: `update_check` and `update_install` stop being
    # rows (ADR-0110 §2) - the Release tile's button and the update modal
    # run them, through the same action route.
    # 16 since ADR-0132 (2026-10-09): the factory reset is surfaced.
    # 17 since 2026-10-10: Version, which repeated Release (George: "Yes, you can remove").
    # 18 since ADR-0158 D5 (2026-10-23): Screen brightness is surfaced where
    # the player can set the backlight.
    # 17 since ADR-0171 (2026-11-01): the theme is surfaced, with its themes.
    # 18 since ADR-0162's amendment (George, 2026-12-06): the equaliser's
    # margin, a hidden setting.
    assert len(kept) == 18, "ADR-0022's amendment: inventoried, not surfaced (18: the equaliser's margin, 2026-12-06)"
    # Every one of them is still served by the API.
    assert all(r.get("key") for r in kept)
    # 54 at the start of 9d, plus the two rows the design has and the plan
    # had given to nobody (56), plus 9g's eleven: the design's nine
    # idle-screen keys minus `weather_key`, which a key-free provider leaves
    # gating nothing (ADR-0047 §2a), plus `wallpaper_topics`,
    # `background_interval` and `background_brightness`, all asked for by
    # George on 2026-09-21. Then 9h's three: `viz_stop`, `home_strip` and
    # `home_strip_count`. Then `idle_clock`, asked for on 2026-09-22, and
    # `skin`, the picker's own row, which the same day's drop drew
    # (ADR-0051 §4). Less `idle_minmax`, which George removed the same day.
    # `restore_ceiling` was added and withdrawn the same day without ever
    # being surfaced (ADR-0052's amendment), so it leaves no trace here.
    # Less `restore_floor` and `boot_default_scope`, which George ruled out
    # of scope on 2026-09-23 ("The other 2 you flagged - not needed"):
    # both were [?] rows, decisions owed rather than behaviour missing, and
    # the behaviour behind them stays hardcoded. Less `per_renderer_volume`
    # too, deleted with the memory it switched on and off, and
    # `boot_volume`, deleted with the unit that read it. Plus
    # `output_device`, ADR-0055's own. Plus ADR-0058's three: the numbers
    # that decide how the visualisation moves, which George asked for by
    # name on 2026-09-23. Plus ADR-0059's two buttons and their progress
    # row, on 2026-09-24.
    # 75 since 2026-09-25: `restore` (ADR-0083). **74 since 2026-09-26**:
    # `handoff_threshold`, removed by George (ADR-0094). **76 since
    # 2026-09-27**: `skin_motion` and `record_speed` (ADR-0096 as amended).
    # **77**: `rotation_mode` (ADR-0097). **79**: `legal` and `credits`
    # (ADR-0099). **80**: `start_max` (ADR-0054 §5, 2026-09-28; first as Spotify's own row).
    # **81**: `debug_logs` (ADR-0103, 2026-09-28). **82**: `clock_format`
    # (George, 2026-09-28, with Phase 13's setup). **86 since 2026-09-30**:
    # the Updates rows (ADR-0105 section 6) - Release, Check now, Update now,
    # and the channel.
    # **87**: Software update, its own tile (George, 2026-10-01). **89**:
    # Attached screen and Screen rotation (ADR-0109, Phase 13b). **90**:
    # Visualiser skins (ADR-0111). **91**: Change logs (ADR-0116). **92**:
    # Sound card board (ADR-0117). **93**: TheAudioDB key (ADR-0120,
    # 2026-10-05). **94**: Pexels API key (ADR-0120). **96**: Phone touchpad
    # and Pointer speed (ADR-0121). **97**: Pointer style (ADR-0121, amended).
    # **98**: Extended navigation (ADR-0118).
    # **96**: the Lyrion Client's three rows made one (George, 2026-10-06).
    # **97**: Problem report (ADR-0125, 2026-10-07). **98**: Software volume
    # (ADR-0124). **99**: Report this hardware (ADR-0126). **98**: Software
    # volume merged into Volume (ADR-0127). **97**: Pexels removed (George,
    # 2026-10-07).
    # **98**: Cable (ADR-0123, 2026-10-08). **102**: the player's own
    # wallpapers' four rows (ADR-0133, 2026-10-10). **104**: the waiting
    # screen's clock and hint (ADR-0133). **119**: Screen port and its one-port
    # information tile (ADR-0141 D2/D4, 2026-10-12). **120**: Gain
    # (ADR-0146, 2026-10-13). **121**: Needles follow the volume (ADR-0146
    # amended, the same day). **122**: Text size (ADR-0148, 2026-10-14).
    # **124**: Library on the screen and Personalise (ADR-0149, 2026-10-18).
    # **123**: the waiting screen's hint line removed (George, 2026-10-18).
    # **124**: API explorer (ADR-0152, 2026-10-19). **125**: Navigation, one
    # choice over the two switches it hides (George, 2026-10-19). **129**: the
    # Home Assistant dashboard's four rows (ADR-0156, 2026-10-21). **130**: the
    # Equaliser, which opens its own page (ADR-0162, 2026-10-25). **131**: Room
    # correction, beside it (ADR-0175, 2026-11-05). **132**: Pages from Home
    # Assistant, under the dashboard's rows (ADR-0176, 2026-11-07). **134**:
    # Internet radio's switch and country (ADR-0180, 2026-11-14). **135**: the
    # equaliser's margin, hidden (ADR-0162, 2026-12-06). **133**: the needle
    # fall time and the spectrum smoothing ended with Glass (ADR-0195,
    # 2026-12-09). **134**: Skins in rotation (ADR-0195 C18). **137**: Balance,
    # Loudness and Crossfeed (ADR-0197, 2026-12-13). **139**: where loudness
    # starts and its strength (ADR-0197 G8, 2026-12-14). **140**: Progress bar
    # (ADR-0201, 2026-12-25).
    assert len(rows) == 140
    # 59 since 2026-09-25: `backup` was surfaced and `restore` arrived with
    # it (ADR-0083), so the shown count gains two while the hidden one loses
    # one. **58 since 2026-09-26**, less the threshold row. **60 since
    # 2026-09-27**, with the animated skins' two. **64 since 2026-09-28**,
    # with Spotify's starting volume.
    # **65**, with Debug logs. **66**, with the clock format. **71**, with
    # the four Updates rows and `updates` surfaced (2026-09-30).
    # 69 when ADR-0110 folded Check now and Update now into the Release
    # tile; 70 with Software update (George, 2026-10-01); 72 with Attached
    # screen and Screen rotation; 73 with Visualiser skins; 74 with Change
    # logs (ADR-0116); 75 with Sound card board (ADR-0117); 76 with
    # TheAudioDB key (ADR-0120); 77 with Pexels API key (ADR-0120); 79 with
    # Phone touchpad and Pointer speed (ADR-0121); 80 with Pointer style;
    # 81 with Extended navigation (ADR-0118).
    # 79 with the Lyrion Client's three rows made one (George, 2026-10-06).
    # 80 with Problem report (ADR-0125); 81 with Software volume (ADR-0124);
    # 82 with Report this hardware (ADR-0126).
    # **81**: Software volume merged into Volume (ADR-0127). **80**: Pexels
    # removed.
    assert len(rows) - len(kept) == 122  # 122: Progress bar (ADR-0201); 121: where loudness starts and its strength (ADR-0197 G8); 119: Balance, Loudness and Crossfeed (ADR-0197); 116: Skins in rotation (ADR-0195 C18); 115: needle fall time and spectrum smoothing ended (ADR-0195); 117: Internet radio's two (ADR-0180); 115: Pages from Home Assistant (ADR-0176); 114: Room correction (ADR-0175); 113: the Theme (ADR-0171); 112: the Equaliser (ADR-0162); 111: Screen brightness (ADR-0158 D5); 110: the Home Assistant dashboard's four rows (ADR-0156); 106: Navigation shown, its two switches hidden; 107: API explorer (ADR-0152); 106: the waiting screen's hint removed (2026-10-18); 107: Library on the screen and Personalise (ADR-0149); 105: Text size (ADR-0148); 104: Needles follow the volume (ADR-0146 amended); 103: Gain (ADR-0146); 102: Screen port and its one-port tile (ADR-0141); 100: display standby (ADR-0135); 97: the idle switch and the home background (ADR-0133, 2026-10-11); 88: Weather icon motion (Finding 118); 87: Version hidden, it repeated Release; 88: the waiting screen's two rows (ADR-0133); 86: the own wallpapers (ADR-0133); 82: the factory reset (ADR-0132); 81: Cable (ADR-0123)


def test_the_clock_can_be_turned_off_without_taking_the_screen_with_it():
    """George, 2026-09-22: *"another entry for disabling the clock (with
    current day) on the idle screen. this way a user can actually use the
    panel as a photo frame only."*

    So it hangs off the built-in screen like the background and the weather,
    and off nothing else: a picture frame is this screen with one thing
    turned off, not a fourth kind of screen.
    """
    rows = {r["key"]: r for r in _rows()}
    clock = rows["idle_clock"]
    assert (clock["type"], clock["default"]) == ("toggle", True)
    assert clock["onlyWhen"] == ["idle_screen", "Built in"]
    values = {k: rows[k].get("default") for k in rows}
    values["idle_enabled"] = True  # off on a new player since 2026-10-11
    assert visible(clock, rows, values)
    values["idle_screen"] = "External URL"
    assert not visible(clock, rows, values), "an external page replaces all of it"


def test_every_picture_background_carries_the_same_two_rows():
    """George, 2026-09-21: *"The picture rotation is not available for music
    library option. It should be common for all types that have a
    background: artists, online, or local media."*

    Brightness and rotation belong to *a picture*, and three of the four
    backgrounds are one. The Pixabay rows stay Pixabay's.
    """
    rows = {r["key"]: r for r in _rows()}
    values = {k: rows[k].get("default") for k in rows}
    values["idle_enabled"] = True
    for key in ("background_brightness", "background_interval"):
        assert rows[key]["onlyWhen"] == ["idle_background", {"not": "Black"}], key
        for background in ("Artist pictures", "Wallpapers online", "Wallpapers on device"):
            values["idle_background"] = background
            assert visible(rows[key], rows, values), f"{key} under {background}"
        values["idle_background"] = "Black"
        assert not visible(rows[key], rows, values), key
    # A topic list is about the service, not about the picture. The key is
    # shared by both screens since 2026-10-11, under *Photo service and
    # location*, and hangs off neither.
    assert rows["wallpaper_topics"]["onlyWhen"] == ["idle_background", "Wallpapers online"]
    assert rows["waiting_wallpaper_topics"]["onlyWhen"] == ["waiting_background", "Wallpapers online"]
    assert "onlyWhen" not in rows["wallpaper_key"]


def test_a_row_can_be_shown_for_everything_but_one_value():
    """ADR-0044 §3, amended: `onlyWhen: [key, {"not": value}]`.

    George asked for background brightness *"that can apply to all background
    types except black"*. A list of the three that do apply would be right
    today and silently wrong the day a fifth background is added - the new
    one would have no brightness control and nothing would say why.
    """
    rows = {r["key"]: r for r in _rows()}
    brightness = rows["background_brightness"]
    assert brightness["onlyWhen"] == ["idle_background", {"not": "Black"}]
    values = {k: rows[k].get("default") for k in rows}
    values["idle_enabled"] = True
    for background in ("Artist pictures", "Wallpapers online", "Wallpapers on device"):
        values["idle_background"] = background
        assert visible(brightness, rows, values), background
    values["idle_background"] = "Black"
    assert not visible(brightness, rows, values)
    # And it is still transitive: an external screen hides the idle
    # screen's background row, which hides this one (the waiting screen has
    # its own since 2026-10-11).
    values["idle_background"] = "Wallpapers online"
    values["idle_screen"] = "External URL"
    assert not visible(brightness, rows, values)


def test_a_malformed_negation_fails_the_load():
    """A typo in the one key this form has would read as "not equal to
    nothing", which is every value - a row that never hides and never says
    why."""
    good = [{"id": "g", "label": "G", "rows": [
        {"key": "a", "type": "toggle", "default": True},
        {"key": "b", "type": "toggle", "default": True, "onlyWhen": ["a", {"not": False}]},
    ]}]
    bad = json.loads(json.dumps(good))
    bad[0]["rows"][1]["onlyWhen"] = ["a", {"nto": False}]
    with tempfile.TemporaryDirectory() as tmp:
        for registry, ok in ((good, True), (bad, False)):
            path = Path(tmp) / "r.json"
            path.write_text(json.dumps(registry))
            if ok:
                load_registry(path)
            else:
                with pytest.raises(ValueError):
                    load_registry(path)


def test_the_brightness_row_carries_the_designs_own_value():
    """0.62 is what the design dims a background to, and what its own
    comment does the contrast arithmetic for. The row starts there rather
    than at something rounder."""
    row = next(r for r in _rows() if r["key"] == "background_brightness")
    assert (row["type"], row["unit"], row["default"]) == ("number", "%", 62)
    assert (row["min"], row["max"]) == (20, 100)


def test_a_multi_holds_a_set_and_never_an_empty_one():
    """ADR-0044 §7. Three rules the panel must not be trusted with, because
    the phone reaches the same route: known options only, no duplicates, and
    **never empty** - no category means no picture, which is a broken screen
    rather than a weaker selection."""
    row = {"key": "m", "type": "multi", "options": ["Nature", "Animals", "Music"]}
    assert validate(row, ["Nature"]) == ["Nature"]
    # Stored in the registry's order, not the order they were tapped, so two
    # devices holding the same set read out the same words.
    assert validate(row, ["Music", "Nature"]) == ["Nature", "Music"]
    assert validate(row, ["Nature", "Nature"]) == ["Nature"]
    for bad in ([], ["Nope"], "Nature", [1], None, {}):
        with pytest.raises(InvalidValue):
            validate(row, bad)


def test_the_skins_in_rotation_keep_ticks_beyond_the_type_and_may_be_empty():
    """ADR-0195 C18: the row lists one skin type's skins, but a tick in
    another type is kept, and none ticked is a value (every skin rotates)."""
    row = next(r for r in _rows() if r["key"] == "skin_rotation")
    assert (row["type"], row["optionsOpen"], row["allowEmpty"], row["default"]) == ("multi", True, True, [])
    assert row["onlyWhen"] == ["skin_rotate", True] and row["picker"] is True
    assert validate(row, [], options=["A"]) == []
    assert validate(row, ["B", "A", "B"], options=["A"]) == ["B", "A"]
    for bad in ("A", [1], [""], ["x" * 501], ["n"] * 2001):
        with pytest.raises(InvalidValue):
            validate(row, bad, options=["A"])


def test_the_wallpaper_topics_row_offers_pixabays_own_categories():
    """ADR-0047 §2a: George chose categories over search terms - *"We start
    with categories and see later if we need to add queries too"* - so the
    options are Pixabay's twenty and nothing of ours. A word here that
    Pixabay does not have is a request that returns nothing, and the failure
    would look like an empty sky rather than like a typo."""
    pixabay = {
        "backgrounds", "fashion", "nature", "science", "education", "feelings",
        "health", "people", "religion", "places", "animals", "industry",
        "computer", "food", "sports", "transportation", "travel", "buildings",
        "business", "music",
    }
    row = next(r for r in _rows() if r["key"] == "wallpaper_topics")
    assert row["type"] == "multi"
    # ADR-0133 amended 2026-10-11: Space and Calm, searches, join them.
    assert row["options"][:2] == ["Space", "Calm"]
    assert {o.lower() for o in row["options"][2:]} == pixabay
    # A default that is empty would be a row the validator itself refuses.
    assert row["default"] == ["Nature"]


def test_every_weather_row_hangs_off_the_toggle_now_that_there_is_no_key():
    """ADR-0047 §2a: Open-Meteo needs no key, so `weather_key` is not in the
    registry and the four rows the design hung off it hang off `idle_weather`
    - which itself hangs off the built-in screen."""
    rows = {r["key"]: r for r in _rows()}
    assert "weather_key" not in rows
    for key in ("idle_forecast", "idle_icons"):
        assert rows[key]["onlyWhen"] == ["idle_weather", True], key
    assert rows["idle_weather"]["onlyWhen"] == ["idle_screen", "Built in"]
    # The location serves the wallpapers' seasons and holidays too since
    # 2026-10-11, under *Photo service and location*: on its own.
    assert "onlyWhen" not in rows["weather_location"]
    # Transitively: an external URL hides the rest, not just the toggle.
    values = {k: rows[k].get("default") for k in rows}
    values["idle_enabled"] = True
    values["idle_screen"] = "External URL"
    for key in ("idle_weather", "idle_forecast", "idle_icons"):
        assert not visible(rows[key], rows, values), key


def test_a_server_list_stores_an_address_and_every_other_list_does_not():
    """ADR-0044 §1 draws the line inside the type: tapping a discovered
    server *sets the value*; a Wi-Fi or Bluetooth list is navigation and its
    readout is derived."""
    server = {"key": "lms_server", "type": "list", "kind": "server"}
    plain = {"key": "bt_trusted", "type": "list"}
    assert validate(server, " 192.168.1.10:9000 ") == "192.168.1.10:9000"
    with pytest.raises(InvalidValue):
        validate(server, "  ")
    with pytest.raises(InvalidValue):
        validate(server, 9000)
    with pytest.raises(NotSettable):
        validate(plain, "George's iPhone")


def test_set_refuses_a_navigation_list_before_it_asks_whether_it_is_wired(store):
    settings = Settings(store, registry=REGISTRY, wired={"bt_trusted": None})
    with pytest.raises(NotSettable):
        settings.set("bt_trusted", "anything")


def test_the_payload_carries_visibility_per_row(store):
    settings = Settings(store)
    rows = [r for g in settings.to_json() for r in g["rows"] if r.get("key")]
    assert all("visible" in r for r in rows)
    by = {r["key"]: r for r in rows}
    # Inventoried but not surfaced, and still published.
    assert by["log_level"]["visible"] is False
    assert by["log_level"]["type"] == "choice"
    # Conditional: show_transition defaults on, so its dependant is drawn.
    assert by["show_transition"]["value"] is True
    assert by["handoff_duration"]["visible"] is True


def test_the_transition_screen_has_a_length_and_no_threshold(store):
    """**ADR-0094, George 2026-09-26:** every takeover is shown, however quick,
    for the length the user sets; the threshold row is gone and the length
    defaults to 1.5 s."""
    settings = Settings(store)
    by = {r["key"]: r for g in settings.to_json() for r in g["rows"] if r.get("key")}
    assert "handoff_threshold" not in by
    assert by["handoff_duration"]["value"] == 1.5


# ── the derived options the picker lists (ADR-0051 §4) ───────────────────


def _skin_settings(store, offered, **kwargs):
    """The shipped registry, with the `skin` row's options coming from a
    stand-in for the installed corpus - which is what the daemon injects."""
    return Settings(store, options={"skin_corpus": lambda: list(offered)}, **kwargs)


def test_the_skin_row_offers_what_the_corpus_resolver_gives_it(store):
    settings = _skin_settings(store, ["01G5_Accuphase", "06G5_McIntosh"])
    row = next(
        r
        for g in settings.to_json()
        for r in g["rows"]
        if r.get("key") == "skin"
    )
    assert row["options"] == ["01G5_Accuphase", "06G5_McIntosh"]
    assert row["picker"] is True
    # The picker is for choosing *one* skin, so it is offered only when the
    # skin is not changing by itself.
    assert row["onlyWhen"] == ["skin_rotate", False]
    assert row["visible"] is False  # skin_rotate defaults to true


def test_a_skin_is_checked_against_the_corpus_and_not_against_the_registry(store):
    """The registry carries `"options": []` for this row - a literal check
    would refuse every skin there is."""
    settings = _skin_settings(store, ["01G5_Accuphase"], wired={"skin": None})
    assert settings.set("skin", "01G5_Accuphase") == "01G5_Accuphase"
    with pytest.raises(InvalidValue):
        settings.set("skin", "99G5_Not installed")


def test_a_settings_with_no_corpus_resolver_offers_no_skins(store):
    """A device whose corpus cannot be read has an empty picker, not a
    crash: the same shape as a `list` with no items (ADR-0044 §4)."""
    settings = Settings(store)
    row = next(r for g in settings.to_json() for r in g["rows"] if r.get("key") == "skin")
    assert row["options"] == []


def test_an_injected_resolver_has_to_name_a_source_that_exists(store):
    with pytest.raises(ValueError):
        Settings(store, options={"skin_korpus": list})


def _row(settings, key="output_mode"):
    return next(r for g in settings.to_json() for r in g["rows"] if r.get("key") == key)


def test_an_unavailable_option_is_greyed_not_hidden(store):
    """**ADR-0044's `unavailable`**, George 2026-09-23: *"while on outputs
    that do not support it, variable should be greyed out. I wouldn't hide
    this time as settings is different than the now playing screen when it
    comes to capabilities."*

    The opposite of the now-playing rule, on purpose: a screen for changing
    things should say what cannot be changed and why."""
    settings = Settings(store, wired={"output_mode": None})
    settings.set("output_mode", "Hardware")

    settings.restrict("output_mode", {"Hardware": "HDMI 1 has no volume control."})

    row = _row(settings)
    assert row["options"] == ["Hardware", "Software", "Fixed"]  # all still offered
    assert row["unavailable"] == {"Hardware": "HDMI 1 has no volume control."}
    assert row["value"] == "Software"  # what is in force: the next option (ADR-0127)
    with pytest.raises(Locked):
        settings.set("output_mode", "Hardware")


def test_the_stored_choice_is_untouched_and_comes_back(store):
    """*"When changing back to dac set the previously selected option."*
    The restriction sits **over** the store and never replaces it."""
    settings = Settings(store, wired={"output_mode": None})
    settings.set("output_mode", "Hardware")
    settings.restrict("output_mode", {"Hardware": "no volume control here"})
    assert settings.value("output_mode") == "Software"

    settings.restrict("output_mode", {})

    assert settings.value("output_mode") == "Hardware"


def test_a_greyed_choice_can_name_what_stands_in_for_it(store):
    """ADR-0155 decision 3: on the tested optical adapter Fixed, not the next
    option, stands in for Hardware; the store is still untouched."""
    settings = Settings(store, wired={"output_mode": None})
    settings.restrict("output_mode", {"Hardware": "no volume control here"}, instead="Fixed")
    assert settings.value("output_mode") == "Fixed"
    settings.set("output_mode", "Software")
    assert settings.value("output_mode") == "Software", "an owner's own choice stands"
    settings.restrict("output_mode", {"Hardware": "no volume control here"})
    store.set("output_mode", "Hardware")
    assert settings.value("output_mode") == "Software", "without instead, the next option as before"
    settings.restrict("output_mode", {})
    assert settings.value("output_mode") == "Hardware"


def test_with_no_previous_choice_the_rows_own_default_answers(store):
    """*"If there is no previous selection default to variable."* - Hardware
    since ADR-0127."""
    settings = Settings(store, wired={"output_mode": None})
    settings.restrict("output_mode", {"Hardware": "no volume control here"})
    settings.restrict("output_mode", {})

    assert settings.value("output_mode") == "Hardware"


def test_a_choice_a_user_had_already_made_is_still_settable(store):
    """Only the greyed option is refused, not the row."""
    settings = Settings(store, wired={"output_mode": None})
    settings.restrict("output_mode", {"Hardware": "no volume control here"})

    assert settings.set("output_mode", "Fixed") == "Fixed"


def test_a_row_with_nothing_greyed_carries_no_field(store):
    settings = Settings(store, wired={"output_mode": None})
    assert "unavailable" not in _row(settings)


def test_a_recommended_value_in_a_note_is_that_row_s_own_default():
    """**George, 2026-09-23:** *"Can you add in text the current values as
    recommended? This way if user forgets where he started from, he can
    always find back."*

    The note is prose and the default is a field, which is two places for
    one fact ([LESSONS](../../docs/LESSONS.md) case 20). This is what stops
    them drifting: change the default and the note has to move with it.
    """
    import re

    checked = 0
    for row in _rows():
        note = row.get("note") or ""
        match = re.search(r"Recommended:\s*([0-9]+)", note)
        if not match:
            continue
        checked += 1
        assert row.get("default") is not None, f"{row['key']} recommends a value it has no default for"
        assert int(match.group(1)) == row["default"], (
            f"{row['key']}: the note recommends {match.group(1)}, "
            f"the default is {row['default']}"
        )
        unit = row.get("unit")
        if unit:
            assert f"{row['default']}{'' if unit == '%' else ' '}{unit}" in note, (
                f"{row['key']}: the recommendation should carry its unit"
            )
    assert checked == 5, (
        "expected ADR-0058's one row left (ADR-0195), the confidence threshold, the "
        "idle and home backgrounds' brightness (2026-10-05, 2026-10-11) and "
        "the meters' gain (ADR-0146) to "
        f"recommend a value, found {checked}"
    )


def test_no_row_carries_markdown_the_panel_will_not_render():
    """**The panel prints a note verbatim.** `output_device`'s said
    `**HDMI costs three things**` and the panel drew the asterisks, which
    George saw on screen on 2026-09-24. Nothing renders markdown here, so
    nothing should write it."""
    import re

    for row in _rows():
        for field in ("note", "warn", "label", "placeholder"):
            value = row.get(field)
            texts = (
                list(value.values()) if isinstance(value, dict)
                else [value] if isinstance(value, str) else []
            )
            for text in texts:
                assert "**" not in text, f"{row['key']}.{field} has bold markdown: {text[:60]}"
                assert not re.search(r"\[[^\]]+\]\([^)]+\)", text), (
                    f"{row['key']}.{field} has a markdown link: {text[:60]}"
                )


# ---------------------------------------------------------------------------
# Phase 9 criterion 2: a row is wired when something acts on it.
# ---------------------------------------------------------------------------


def _one(key, kind="list", **extra):
    return [{"id": "g", "label": "G", "rows": [{"key": key, "type": kind, "label": key, **extra}]}]


def _wired_flag(settings, key):
    return next(r for g in settings.to_json() for r in g["rows"] if r.get("key") == key)["wired"]


def test_a_declared_list_row_reports_itself_wired(store):
    """`wifi` and `bt_trusted` act through `POST /settings/{key}/items`, not
    through `set` - joining a network, forgetting a device. Reporting them
    unwired made the panel mark two working rows `data-unwired`, which is
    criterion 2's own mechanism lying about them."""
    settings = Settings(store, registry=_one("wifi"), lists={"wifi"})
    assert _wired_flag(settings, "wifi") is True


def test_a_list_row_nobody_declared_stays_unwired(store):
    """Declared, not inferred from `type == "list"`: a future list row with no
    handler behind it must still report itself unwired, or this stops being a
    check at all."""
    settings = Settings(store, registry=_one("wifi"))
    assert _wired_flag(settings, "wifi") is False


def test_a_declared_list_row_still_refuses_a_write(store):
    """**Wired is not writable.** A list row is acted on per item, never by
    writing a value to it, and declaring it wired must not open a door that
    was shut. `NotSettable` rather than `NotWired`, which is the better
    refusal of the two: it says why, and it does not depend on the
    declaration."""
    settings = Settings(store, registry=_one("wifi"), lists={"wifi"})
    with pytest.raises(NotSettable):
        settings.set("wifi", "somenetwork")


def test_a_list_declaration_for_a_row_that_is_not_a_list_is_refused(store):
    with pytest.raises(ValueError, match="not"):
        Settings(store, registry=_one("skin", kind="text"), lists={"skin"})


def test_a_list_declaration_for_a_row_that_does_not_exist_is_refused(store):
    with pytest.raises(ValueError, match="not in the registry"):
        Settings(store, registry=_one("wifi"), lists={"nope"})


# ---------------------------------------------------------------------------
# ADR-0086: a plugin's rows, merged into the registry.
# ---------------------------------------------------------------------------


def _plugin(id="plexamp", kind="renderer", settings=()):
    from gexis_core.plugins import Plugin
    return Plugin(id=id, name=id.title(), kind=kind, unit=f"{id}.service",
                  accent="#e5a00d", settings=tuple(settings))


def _groups():
    return [
        {"id": "sources", "label": "Sources", "rows": [
            {"key": "lms_enabled", "type": "toggle", "label": "Enabled"}]},
        # **Where a plugin's switch goes** (George, 2026-09-25): *"create the
        # plugin category in settings and add in there only Beszel toggle."*
        {"id": "plugins", "label": "Plugins", "rows": []},
        {"id": "system", "label": "System", "rows": []},
    ]


def _keys(merged):
    return {g["id"]: [r["key"] for r in g["rows"] if r.get("key")] for g in merged}


def test_a_renderers_rows_land_in_sources_under_its_own_name():
    """The shape the three built-ins already have, so a fourth reads like the
    three rather than like an appendix - **but its switch is not there.**"""
    merged = Settings.with_plugins(
        _groups(), [_plugin(settings=[{"key": "quality", "type": "choice",
                                       "label": "Quality", "options": ["A", "B"]}])])
    sources = next(g for g in merged if g["id"] == "sources")
    assert [r.get("label") for r in sources["rows"]] == ["Enabled", "Plexamp", "Quality"]
    assert sources["rows"][1]["type"] == "group"
    # George, 2026-09-25: *"we need to separate a plugin from default
    # functionality for a user."* LMS's own `Enabled` stays in Sources; the
    # plugin's switch is a row in the Plugins list, named after the plugin.
    plugins = next(g for g in merged if g["id"] == "plugins")
    # Under a "Sources" heading since 2026-09-27 (George: "group the plugins
    # based on the area they operate in").
    assert [(r.get("key"), r["label"]) for r in plugins["rows"]] == [
        (None, "Sources"), ("plexamp.enabled", "Plexamp")]


def test_keys_are_prefixed_so_two_plugins_cannot_collide():
    """Two plugins both shipping `quality` would otherwise be a duplicate-key
    error nobody could act on."""
    row = {"key": "quality", "type": "toggle", "label": "Quality"}
    merged = Settings.with_plugins(
        _groups(), [_plugin("plexamp", settings=[row]), _plugin("example", settings=[row])])
    assert _keys(merged) == {
        "sources": ["lms_enabled", "plexamp.quality", "example.quality"],
        "plugins": ["plexamp.enabled", "example.enabled"],
        "system": [],
    }


def test_a_plugin_declaring_enabled_keeps_the_switch_and_its_other_rows():
    """`enabled` is the core's. Dropping the whole plugin over one row would
    cost it every other setting; letting the plugin's win would leave a switch
    that does not switch anything."""
    merged = Settings.with_plugins(_groups(), [_plugin("plexamp", settings=[
        {"key": "enabled", "type": "toggle", "label": "On"},
        {"key": "quality", "type": "toggle", "label": "Quality"},
    ])])
    assert _keys(merged) == {
        "sources": ["lms_enabled", "plexamp.quality"],
        "plugins": ["plexamp.enabled"],
        "system": [],
    }
    # The core's, not the plugin's - the label gives it away: the plugin called
    # its row "On" and the switch is named after the plugin.
    plugins = next(g for g in merged if g["id"] == "plugins")
    assert plugins["rows"][1]["label"] == "Plexamp", "after its area's heading"


def test_a_service_does_not_land_in_sources():
    merged = Settings.with_plugins(
        _groups(), [_plugin("beszel", kind="service",
                            settings=[{"key": "hub", "type": "text", "label": "Hub"}])])
    assert _keys(merged) == {
        "sources": ["lms_enabled"],
        "plugins": ["beszel.enabled"],
        "system": ["beszel.hub"],
    }


def test_rows_go_through_the_registrys_own_validation():
    """A plugin is written by somebody who cannot test against this device.
    The alternative to checking is a Settings screen drawing something nobody
    looked at."""
    bad = _plugin(settings=[{"key": "size", "type": "number", "label": "Size"}])  # no min/max
    merged = Settings.with_plugins(_groups(), [bad])
    sources = next(g for g in merged if g["id"] == "sources")
    assert [r.get("label") for r in sources["rows"]] == ["Enabled"]


def test_one_bad_plugin_does_not_cost_the_others():
    good = _plugin("example", settings=[{"key": "quality", "type": "toggle", "label": "Q"}])
    bad = _plugin("plexamp", settings=[{"key": "size", "type": "number", "label": "S"}])
    merged = Settings.with_plugins(_groups(), [bad, good])
    assert _keys(merged) == {
        "sources": ["lms_enabled", "example.quality"],
        "plugins": ["plexamp.missing", "example.enabled"],
        "system": [],
    }
    # **Including its switch.** A plugin dropped for a bad row must not leave a
    # toggle in the Plugins list for something that has no settings on screen;
    # a read-only row says it needs attention (ADR-0198 F22).
    rows = [r for g in merged for r in g["rows"] if r.get("key", "").startswith("plexamp.")]
    assert [(r["key"], r["type"]) for r in rows] == [("plexamp.missing", "readonly")]


def test_a_row_with_no_key_is_dropped_and_the_rest_kept():
    merged = Settings.with_plugins(
        _groups(), [_plugin(settings=[{"type": "toggle", "label": "Nameless"},
                                      {"key": "ok", "type": "toggle", "label": "Fine"}])])
    assert _keys(merged) == {
        "sources": ["lms_enabled", "plexamp.ok"],
        "plugins": ["plexamp.enabled"],
        "system": [],
    }


def test_the_original_registry_is_not_mutated():
    """`with_plugins` is called on the shipped registry; a caller that reloads
    must not find a plugin's rows already in it."""
    original = _groups()
    Settings.with_plugins(original, [_plugin(settings=[
        {"key": "quality", "type": "toggle", "label": "Q"}])])
    assert [r["key"] for r in original[0]["rows"]] == ["lms_enabled"]


def test_a_plugin_with_no_settings_still_gets_a_switch():
    """It used to add nothing, which meant a plugin declaring no rows could
    not be turned off at all - the gap the Beszel agent found."""
    merged = Settings.with_plugins(_groups(), [_plugin()])
    assert _keys(merged) == {
        "sources": ["lms_enabled"], "plugins": ["plexamp.enabled"], "system": []}
    # **And no sub-heading over nothing.** A plugin with a switch and no
    # settings has nothing to head in Sources.
    sources = next(g for g in merged if g["id"] == "sources")
    assert [r.get("label") for r in sources["rows"]] == ["Enabled"]


def test_a_wired_callback_is_called_with_the_value_alone(store):
    """**The signature every wired row has**, and the one a plugin row has to
    match. Got this wrong on 2026-09-25: a two-argument callback stored the
    value and then 500'd the caller, so the write worked and the answer said
    it had not."""
    seen = []
    settings = Settings(
        store,
        registry=_one("plexamp.quality", kind="toggle"),
        wired={"plexamp.quality": lambda value: seen.append(value)},
    )
    settings.set("plexamp.quality", True)
    assert seen == [True]


def test_every_plugin_can_be_switched_off():
    """**The gap the Beszel agent found**, 2026-09-25. A plugin could declare
    rows and nothing could stop its unit - and `docs/DEVELOPMENT.md` says a
    service "only wants to be installed, started, kept running and switched
    off again. If the contract cannot express that, it is a renderer API
    wearing a plugin's name."

    Not something a plugin declares: one that forgot would be one nobody
    could turn off."""
    merged = Settings.with_plugins(_groups(), [_plugin("beszel", kind="service")])
    plugins = next(g for g in merged if g["id"] == "plugins")
    switch = next(r for r in plugins["rows"] if r.get("key") == "beszel.enabled")
    assert switch["type"] == "toggle"
    assert switch["default"] is True


def test_a_manifest_can_name_a_switch_that_already_exists():
    """The three built-ins do. Their rows predate this and do more than manage
    a unit, so they must not grow a second switch each."""
    from gexis_core.plugins import Plugin
    lms = Plugin(id="lms", name="LMS", kind="renderer", unit="squeezelite.service",
                 enabled_row="lms_enabled")
    merged = Settings.with_plugins(_groups(), [lms])
    assert _keys(merged) == {"sources": ["lms_enabled"], "plugins": [], "system": []}


def test_the_subgroup_is_the_plugins_name_and_then_its_rows():
    """The switch is not in it any more - it is in Plugins - so the sub-heading
    is followed straight by what the plugin declared."""
    merged = Settings.with_plugins(
        _groups(), [_plugin("beszel", kind="service",
                            settings=[{"key": "hub", "type": "text", "label": "Hub"}])])
    system = next(g for g in merged if g["id"] == "system")
    assert [r.get("key") or r["label"] for r in system["rows"]] == ["Beszel", "beszel.hub"]


def test_the_whole_subgroup_hides_when_the_switch_is_off():
    """**George, 2026-09-25:** *"When the toggle is off the entire subgroup is
    off."* The heading carries the condition too, so a client that filters on
    `onlyWhen` is not left with a separator over nothing."""
    merged = Settings.with_plugins(
        _groups(), [_plugin("beszel", kind="service", settings=[
            {"key": "hub", "type": "text", "label": "Hub"},
            {"key": "token", "type": "text", "label": "Token"}])])
    system = next(g for g in merged if g["id"] == "system")
    assert [r.get("onlyWhen") for r in system["rows"]] == [
        ["beszel.enabled", True], ["beszel.enabled", True], ["beszel.enabled", True]]


def test_a_row_that_declares_its_own_condition_keeps_it():
    """`visible` is transitive, so a chain inside a plugin still ends at the
    switch - forcing the switch onto every row would flatten a manifest's own
    nesting."""
    merged = Settings.with_plugins(
        _groups(), [_plugin("beszel", kind="service", settings=[
            {"key": "hub", "type": "text", "label": "Hub"},
            {"key": "token", "type": "text", "label": "Token",
             "onlyWhen": ["hub", "*any*"]}])])
    system = next(g for g in merged if g["id"] == "system")
    token = next(r for r in system["rows"] if r.get("key") == "beszel.token")
    assert token["onlyWhen"] == ["beszel.hub", "*any*"]


def test_a_manifests_onlyWhen_names_its_own_rows():
    """**ADR-0088, and what makes George's *"when enabled fields appear"*
    work.** A manifest writes `enabled`; the registry holds `beszel.enabled`,
    which is the switch ADR-0086 synthesised. Unprefixed it would be refused at
    load as an unknown setting and the whole plugin would vanish from the screen
    with a log line for company."""
    merged = Settings.with_plugins(
        _groups(), [_plugin("beszel", kind="service", settings=[
            {"key": "token", "type": "text", "label": "Token", "secret": True,
             "onlyWhen": ["enabled", True]}])])
    system = next(g for g in merged if g["id"] == "system")
    token = next(r for r in system["rows"] if r.get("key") == "beszel.token")
    assert token["onlyWhen"] == ["beszel.enabled", True]


def test_a_row_can_depend_on_another_row_of_the_same_plugin():
    merged = Settings.with_plugins(
        _groups(), [_plugin("beszel", kind="service", settings=[
            {"key": "hub", "type": "text", "label": "Hub"},
            {"key": "token", "type": "text", "label": "Token",
             "onlyWhen": ["hub", "*any*"]}])])
    system = next(g for g in merged if g["id"] == "system")
    token = next(r for r in system["rows"] if r.get("key") == "beszel.token")
    assert token["onlyWhen"] == ["beszel.hub", "*any*"]


def test_a_plugin_cannot_depend_on_a_core_row():
    """Prefixed unconditionally: a plugin able to depend on a core key would be
    coupled to a registry it does not ship with, and the breakage would arrive
    the day that key was renamed. It is refused, loudly, and the plugin's other
    rows go with it - the row it asked for does not exist."""
    merged = Settings.with_plugins(
        _groups(), [_plugin("beszel", kind="service", settings=[
            {"key": "token", "type": "text", "label": "Token",
             "onlyWhen": ["lms_enabled", True]}])])
    system = next(g for g in merged if g["id"] == "system")
    assert [r.get("key") for r in system["rows"]] == []


def test_a_hidden_row_is_published_and_marked_invisible(store):
    """ADR-0044 §6: the API publishes the row, the panel filters. A plugin's
    rows are no different, which is what lets a phone and the panel agree."""
    settings = Settings(
        store,
        registry=Settings.with_plugins(_groups(), [_plugin("beszel", kind="service", settings=[
            {"key": "token", "type": "text", "label": "Token", "default": None,
             "onlyWhen": ["enabled", True]}])]),
        wired={"beszel.enabled": lambda v: None, "beszel.token": lambda v: None},
    )
    def token():
        return next(r for g in settings.to_json() for r in g["rows"]
                    if r.get("key") == "beszel.token")
    settings.set("beszel.enabled", False)
    assert token()["visible"] is False
    settings.set("beszel.enabled", True)
    assert token()["visible"] is True


def test_fixed_output_hides_the_volume_rows(store):
    """George, 2026-10-05: with Output mode Fixed, Maximum volume, Starting
    volume and Volume curve are hidden entirely - there is no slider for
    them to shape."""
    settings = Settings(store, registry=load_registry(),
                        wired={"output_mode": lambda v: None, "spotify_enabled": lambda v: None})
    def shown():
        return {r["key"] for g in settings.to_json()
                for r in g["rows"] if r.get("key") and r["visible"]}
    volume_rows = {"max_ceiling", "start_max", "travel_curve"}
    settings.set("spotify_enabled", True)
    settings.set("output_mode", "Hardware")
    assert volume_rows <= shown()
    settings.set("output_mode", "Fixed")
    assert not volume_rows & shown()
    assert "output_mode" in shown()


def test_starting_volume_sits_with_spotify_and_hides_with_it(store):
    """George, 2026-10-05: Starting volume next to Spotify's switch, shown
    while Spotify is on and the output variable - two conditions on one row."""
    settings = Settings(store, registry=load_registry(),
                        wired={"output_mode": lambda v: None, "spotify_enabled": lambda v: None})
    sources = next(g for g in load_registry() if g["id"] == "sources")["rows"]
    keys = [r.get("key") for r in sources]
    assert keys.index("start_max") == keys.index("spotify_enabled") + 1
    def start_max():
        return next(r for g in settings.to_json() for r in g["rows"] if r.get("key") == "start_max")["visible"]
    settings.set("output_mode", "Hardware")
    settings.set("spotify_enabled", True)
    assert start_max() is True
    settings.set("spotify_enabled", False)
    assert start_max() is False


def test_the_artwork_updates_are_enrichment_s_lyrion_client_rows():
    """George, 2026-10-05: the two updates and their progress live in
    Enrichment, under a Lyrion Client heading that hides with Lyrion Client
    (ADR-0022, reversing the 2026-09-25 move into Sources). George,
    2026-10-06: one tile, both found, what was found shown in it."""
    enrich = next(g for g in load_registry() if g["id"] == "enrich")["rows"]
    heading = next(i for i, r in enumerate(enrich) if r.get("type") == "group")
    assert enrich[heading]["label"] == "Lyrion Client"
    assert enrich[heading]["onlyWhen"] == ["lms_enabled", True]
    assert [r["key"] for r in enrich[heading + 1:]] == ["sweep_all"]
    sources = next(g for g in load_registry() if g["id"] == "sources")["rows"]
    assert not any(r.get("key", "").startswith("sweep_") for r in sources)


def test_a_plugin_s_report_is_published_on_its_row_and_goes_with_it(store):
    """ADR-0119: a plugin says what its row is - Plexamp, *Claimed* - and the
    row carries it as `status`. Not stored: it goes when the plugin does."""
    settings = Settings(
        store,
        registry=Settings.with_plugins(_groups(), [_plugin("plexamp", kind="renderer", settings=[
            {"key": "claim_token", "type": "text", "label": "Claim token", "default": None}])]),
    )
    def row():
        return next(r for g in settings.to_json() for r in g["rows"]
                    if r.get("key") == "plexamp.claim_token")
    assert "status" not in row()
    assert settings.report("plexamp.claim_token", "done", "Claimed") is True
    assert row()["status"] == {"state": "done", "text": "Claimed"}
    assert settings.report("plexamp.claim_token", "done", "Claimed") is False, "a repeat changes nothing"
    settings.report("plexamp.claim_token", "failed", "Claimed", "The claim did not work.")
    assert row()["status"]["error"] == "The claim did not work."
    assert settings.forget_reports("plexamp.") is True
    assert "status" not in row()
    with pytest.raises(InvalidValue):
        settings.report("plexamp.claim_token", "half-done")
    with pytest.raises(UnknownSetting):
        settings.report("plexamp.nothing", "done")


def test_a_service_s_connection_is_indicated_on_its_heading_apart_from_reports(store):
    """ADR-0129 as amended (George, 2026-10-08: *"next in system, in the same
    place where the keys are added"*): the core's reading - *Connected* - is
    the `indicator` of the heading above the plugin's own rows, beside and
    independent of a plugin's `status` on its switch."""
    settings = Settings(store, registry=Settings.with_plugins(_groups(), [_plugin("beszel", kind="service", settings=[
        {"key": "key", "type": "text", "label": "Hub public key", "default": None}])]))
    def heading():
        return next(r for g in settings.to_json() for r in g["rows"]
                    if r.get("type") == "group" and r.get("indicatorOf") == "beszel.enabled")
    def switch():
        return next(r for g in settings.to_json() for r in g["rows"] if r.get("key") == "beszel.enabled")
    assert "indicator" not in heading()
    assert settings.indicate("beszel.enabled", "wait", "Connecting") is True
    assert heading()["indicator"] == {"tone": "wait", "text": "Connecting"}
    assert "indicator" not in switch(), "said once, where the keys are"
    assert settings.indicate("beszel.enabled", "wait", "Connecting") is False, "a repeat changes nothing"
    settings.report("beszel.enabled", "failed", error="Beszel could not start. Check its settings.")
    settings.indicate("beszel.enabled", "bad", "Not connected")
    assert heading()["indicator"]["tone"] == "bad" and switch()["status"]["state"] == "failed"
    assert settings.indicate("beszel.enabled", None) is True
    assert "indicator" not in heading() and "status" in switch()
    with pytest.raises(InvalidValue):
        settings.indicate("beszel.enabled", "green")


def test_popular_here_tags_the_time_zone_s_country_whatever_is_chosen(store, tmp_path):
    """ADR-0180, design/source/31 S01-S04: the row's line is its summary and
    the sheet's its note; *From your time zone* is beside the country the
    row falls back to, chosen or not; the heading reports on the switch."""
    settings = Settings(store, registry=load_registry(), seed_path=tmp_path / "absent.json",
                        defaults={"radio_country": lambda: "DE"},
                        options={"countries": lambda: ("AT", "DE")},
                        labels={"countries": lambda: {"AT": "Austria", "DE": "Germany"}})
    def row(key):
        return next(r for g in settings.to_json() for r in g["rows"] if r.get("key") == key)
    country = row("radio_country")
    assert country["value"] == "DE" and country["optionTags"] == {"DE": "From your time zone"}
    assert "defaultTag" not in country, "said as a tag, not as a field of its own"
    assert country["summary"].startswith("The country whose") and country["note"] == "Whose stations Popular here lists."
    store.set("radio_country", "AT")
    assert row("radio_country")["optionTags"] == {"DE": "From your time zone"}
    heading = next(r for g in settings.to_json() for r in g["rows"]
                   if r.get("type") == "group" and r.get("label") == "Internet radio")
    assert heading["indicatorOf"] == "radio_enabled" and "indicator" not in heading


def test_the_skins_in_rotation_are_listed_by_type_and_kept_beyond_it(store, tmp_path):
    """ADR-0195 C18: the row carries each skin's type for its sections (the
    single Skin row does not), and a tick outside this type is stored."""
    settings = Settings(store, registry=load_registry(), seed_path=tmp_path / "absent.json",
                        wired={"skin_rotation": None},
                        options={"skin_corpus": lambda: ("Thorens", "Needles")},
                        groups={"skin_corpus": lambda: {"Thorens": "Turntables", "Needles": "VU meters"}})
    def row(key):
        return next(r for g in settings.to_json() for r in g["rows"] if r.get("key") == key)
    rotation = row("skin_rotation")
    assert rotation["optionGroups"] == {"Thorens": "Turntables", "Needles": "VU meters"}
    assert rotation["value"] == [] and rotation["visible"] is True
    assert "optionGroups" not in row("skin")
    assert settings.set("skin_rotation", ["Thorens", "Studio"]) == ["Thorens", "Studio"]
    assert settings.value("skin_rotation") == ["Thorens", "Studio"]
    assert settings.set("skin_rotation", []) == []


def test_headless_hides_every_setting_that_needs_a_screen(store):
    """George, 2026-10-05: with Headless on, the home screen, idle screen,
    visualiser and its tweaks, the volume drawer, the transition screen and
    all of Enrichment are hidden - by their headings' and group's conditions,
    on top of each row's own (`home_strip` keeps Lyrion Client's)."""
    settings = Settings(store, registry=load_registry(), wired={"headless": lambda v: None,
                                                                "idle_enabled": None, "skin_corpus": None})
    settings.set("idle_enabled", True)
    # Every tweak shows for All (each skin type's own are below).
    settings.set("skin_corpus", "All")
    def shown():
        return {r["key"] for g in settings.to_json() for r in g["rows"]
                if r.get("key") and r["visible"]}
    needs_a_screen = {
        "drawer_on_external", "drawer_autohide", "home_strip", "home_strip_count",
        "idle_screen", "idle_timeout", "viz_timeout", "viz_stop", "skin_corpus",
        "skin_motion", "show_transition", "handoff_duration",
        "enrichment", "lyrics", "confidence", "fanart_key", "visualiser_skins",
        "standby_schedule",
    }
    settings.set("headless", False)
    assert needs_a_screen - {"home_strip", "home_strip_count"} <= shown()
    settings.set("headless", True)
    assert not needs_a_screen & shown()
    assert "headless" in shown(), "the switch back stays"
    # The screen in use, its ports and its rotation say nothing without one
    # (George, 2026-10-16); the screen's tile showed the bar bedroompi once had.
    assert not {"screen", "screen_port", "screen_port_info", "rotation"} & shown()
    enrich = next(g for g in settings.to_json() if g["id"] == "enrich")
    assert not any(r["visible"] for r in enrich["rows"] if r.get("key"))


def test_the_visualiser_tweaks_follow_the_skin_type(store):
    """George, 2026-10-18: "hide the ones that do not correspond to the skin
    type". Measured on sofapi's 1280x800 pack: spectrum only in Spectrum and
    VU meters + spectrum; needles or bars in every type but Spectrum; a
    record in Turntables and most of Fanart, reels in Tapes."""
    settings = Settings(store, registry=load_registry(), wired={"skin_corpus": None})
    tweaks = {"meter_smoothing", "meter_follow", "meter_gain",
              "skin_motion", "record_speed", "rotation_mode"}

    def shown(corpus):
        settings.set("skin_corpus", corpus)
        return {r["key"] for g in settings.to_json() for r in g["rows"]
                if r.get("key") in tweaks and r["visible"]}

    both = {"meter_follow", "meter_gain"}
    needles = {"meter_smoothing"}
    assert shown("VU meters") == both | needles
    assert shown("Spectrum") == both
    assert shown("VU meters + spectrum") == both | needles
    assert shown("Turntables") == both | needles | {"skin_motion", "record_speed", "rotation_mode"}
    assert shown("Tapes") == both | needles | {"skin_motion", "rotation_mode"}, "a tape's reels keep their own speed"
    assert shown("Fanart") == both | needles | {"skin_motion", "record_speed", "rotation_mode"}
    assert shown("All") == tweaks


async def test_saving_the_device_name_from_settings_restarts_the_device(store):
    """ADR-0048, amended 2026-10-05 (George: "It should restart the device").
    The route restarts, not the row's callback: setup writes the same row
    through `Settings.set` and must not reboot halfway through."""
    import asyncio

    restarted = []

    async def restart(key):
        restarted.append(key)

    state = StateStore({})
    settings = Settings(store, registry=load_registry(), wired={"device_name": lambda v: None})
    server = StateServer(state, settings=settings, restart_device=restart)
    async with TestClient(TestServer(server.make_app())) as client:
        assert (await client.put("/settings/device_name", json={"value": "Kitchen"})).status == 200
        await asyncio.sleep(0)
        assert restarted == ["device_name"]
        await client.put("/settings/device_name", json={"value": "Kitchen"})
        await asyncio.sleep(0)
        assert restarted == ["device_name"], "the same name again restarts nothing"
    settings.set("device_name", "Hall")  # setup's way in
    await asyncio.sleep(0)
    assert restarted == ["device_name"]


async def test_choosing_a_lyrion_server_in_settings_restarts_the_core(store, monkeypatch):
    """George, 2026-10-23 (ADR-0048 amended): a server chosen in Settings
    was saved and not used - the core reads it at its start, and bedroompi
    went on asking the old address. Saving it restarts the core, never the
    device; the same address again restarts nothing, and setup's own write
    (through `Settings.set`) leaves the restart to part 2."""
    import asyncio

    ran, rebooted = [], []

    async def fake_exec(*args, **_k):
        ran.append(args)

    async def restart(key):
        rebooted.append(key)

    real_sleep = asyncio.sleep
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setattr(asyncio, "sleep", lambda s: real_sleep(0))
    state = StateStore({})
    settings = Settings(store, registry=load_registry(), wired={"lms_server": None})
    server = StateServer(state, settings=settings, restart_device=restart)
    async with TestClient(TestServer(server.make_app())) as client:
        assert (await client.put("/settings/lms_server", json={"value": "192.0.2.10:9000"})).status == 200
        for _ in range(3):
            await real_sleep(0)
        assert ran == [("systemctl", "restart", "gexis-core")]
        assert rebooted == [], "the core, not the device"
        await client.put("/settings/lms_server", json={"value": "192.0.2.10:9000"})
        for _ in range(3):
            await real_sleep(0)
        assert len(ran) == 1, "the same server again restarts nothing"
    settings.set("lms_server", "192.0.2.20:9000")  # setup's way in
    for _ in range(3):
        await real_sleep(0)
    assert len(ran) == 1


def test_every_row_shown_and_editable_is_wired():
    """2026-10-05: TheAudioDB key, Pexels API key (ADR-0120) and Pointer
    style (ADR-0121) were shown in Settings and refused every write - none
    was in `__main__`'s `wired`, and nothing checked. A row the panel shows
    for editing is wired there, or listed here with the reason it is not."""
    source = (Path(__file__).parent.parent / "src" / "gexis_core" / "__main__.py").read_text()
    # The `wired={...}` argument itself: a key read elsewhere in the file is
    # not a key that accepts writes.
    start = source.index("wired={") + len("wired=")
    depth = 0
    for end in range(start, len(source)):
        depth += {"{": 1, "}": -1}.get(source[end], 0)
        if depth == 0:
            break
    main = source[start:end + 1]
    editable = {"toggle", "number", "choice", "text", "multi"}
    not_wired_on_purpose = {
        # Rows the panel shows but answers itself, or that another path writes.
    }
    missing = sorted(
        r["key"] for g in json.loads((Path(__file__).parent.parent / "src" / "gexis_core" / "settings_registry.json").read_text()) for r in g["rows"]
        if r.get("key") and r.get("type") in editable and r.get("surfaced", True)
        and f'"{r["key"]}"' not in main and r["key"] not in not_wired_on_purpose
    )
    assert not missing, f"shown for editing, not wired in __main__: {missing}"


def test_output_mode_and_software_volume_become_one_row(tmp_path):
    """ADR-0127: Variable is Hardware, or Software where the toggle was on;
    Fixed stays Fixed; the toggle alone becomes Software."""
    from gexis_core import settings_migrations
    from gexis_core.settings import SettingsStore

    for before, after in [
        ({"output_mode": "Variable"}, "Hardware"),
        ({"output_mode": "Variable", "software_volume": True}, "Software"),
        ({"output_mode": "Fixed", "software_volume": True}, "Fixed"),
        ({"software_volume": True}, "Software"),
        ({"software_volume": False}, None),
        ({}, None),
    ]:
        store = SettingsStore(tmp_path / f"s{len(list(tmp_path.iterdir()))}.db")
        for key, value in before.items():
            store.set(key, value)
        settings_migrations.migrate(store)
        assert store.get("output_mode") == after, before
        assert store.get("software_volume") is None


def test_a_text_row_with_a_pattern_refuses_what_does_not_fit_and_says_why():
    """2026-10-07: a pasted paragraph as the Beszel hub's key left the agent
    failing at every start, and nothing said so."""
    import json
    from pathlib import Path

    from gexis_core.settings_registry import InvalidValue, validate

    manifest = Path(__file__).parent / "fixtures" / "beszel" / "plugin.json"
    row = next(r for r in json.loads(manifest.read_text())["settings"] if r["key"] == "key")
    key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFZVk7Y67bQyvENPVjSUAOS9eZvS+Cabc123"
    assert validate(row, key) == key
    assert validate(row, f"  {key} beszel@hub ") == f"{key} beszel@hub"
    assert validate(row, "") == "", "clearing is not a value"
    with pytest.raises(InvalidValue) as refused:
        validate(row, "Waiting on your answer: while the settling screen is up")
    assert str(refused.value).startswith("That is not the hub's public key")
    assert validate({"key": "x", "type": "text", "pattern": "(unclosed"}, "anything") == "anything", \
        "a pattern that does not compile does not lock the row"


def test_a_row_can_follow_the_hardware(store):
    """ADR-0123: the Cable row is there while a cable is plugged in - a
    provider, read with every listing; one that fails hides its row only."""
    there = {"on": False}
    settings = Settings(store, shown={"cable": lambda: there["on"]})
    def cable():
        return next(r for g in settings.to_json() for r in g["rows"] if r.get("key") == "cable")
    assert cable()["visible"] is False
    there["on"] = True
    assert cable()["visible"] is True
    broken = Settings(store, shown={"cable": lambda: 1 / 0})
    assert next(r for g in broken.to_json() for r in g["rows"] if r.get("key") == "cable")["visible"] is False
    with pytest.raises(ValueError):
        Settings(store, shown={"nothing": lambda: True})


def test_weather_icon_motion_hangs_off_the_weather_and_is_wired():
    """Finding 118: *Weather icon motion* - Animated (the design's, kept as
    the default) or Static - shows only with the weather on, and is a row
    the idle screen reads, so it takes writes."""
    rows = {r["key"]: r for r in _rows()}
    row = rows["idle_icon_motion"]
    assert row["options"] == ["Animated", "Static"] and row["default"] == "Animated"
    assert row["onlyWhen"] == ["idle_weather", True]
    # Since 2026-10-11 the explanation sits beside each option, short.
    assert row["note"] is None and all(len(n) < 80 for n in row["optionNotes"].values())
    main = (Path(__file__).parents[1] / "src" / "gexis_core" / "__main__.py").read_text()
    assert '"idle_icon_motion": None' in main



def test_holidays_show_for_either_wallpaper_background_and_no_other():
    """ADR-0133 amended 2026-10-11: `{"in": [...]}` - and, since the second
    amendment, Display in its sections with a background for each screen,
    in one order (George: *"background should be followed by Topics and then
    season toggle"*)."""
    rows = {r["key"]: r for r in _rows()}
    holidays = rows["wallpaper_holidays"]
    values = {k: rows[k].get("default") for k in rows}
    values["headless"] = False
    values["idle_enabled"] = True
    for background, shown in (("Gexis wallpapers", True), ("Wallpapers online", True),
                              ("Space pictures", False), ("Black", False)):
        values["idle_background"] = background
        assert visible(holidays, rows, values) is shown, background
    display = next(g for g in load_registry() if g.get("label") == "Display")
    heads = [r["label"] for r in display["rows"] if r.get("type") == "group"]
    assert heads == ["Panel", "Display standby", "Home Assistant dashboard", "Touchpad", "Volume", "Photo service and location", "Home screen",
                     "Idle screen", "Visualiser", "Visualiser tweaks"]
    keys = [r.get("key") for r in display["rows"]]
    order = ["background", "wallpaper_topics", "wallpaper_styles", "wallpaper_time_of_day",
             "wallpaper_seasons", "wallpaper_holidays", "background_brightness", "background_interval"]
    idle = keys[keys.index("idle_background"):keys.index("idle_background") + 8]
    home = keys[keys.index("waiting_background"):keys.index("waiting_background") + 8]
    assert idle == ["idle_" + order[0]] + order[1:]
    assert home == ["waiting_" + k for k in order]
    assert keys.index("idle_enabled") == keys.index(None, keys.index("waiting_background")) + 1


def test_the_idle_screen_switch_hides_its_section_and_the_home_background_needs_lyrion_off():
    """ADR-0133 amended 2026-10-11 (second): the idle screen off by default,
    every row under it hidden when off; the home screen's background only
    with the Lyrion client off, without Artist pictures, at fresh defaults."""
    rows = {r["key"]: r for r in _rows()}
    assert rows["idle_enabled"]["default"] is False
    values = {k: rows[k].get("default") for k in rows}
    values["headless"] = False
    idle_rows = ["idle_screen", "idle_timeout", "idle_background", "background_brightness",
                 "idle_clock", "idle_weather", "idle_icon_motion"]
    assert not any(visible(rows[k], rows, values) for k in idle_rows)
    values["idle_enabled"] = True
    assert all(visible(rows[k], rows, values) for k in idle_rows)
    # Seasons are the Gexis wallpapers' alone (George, 2026-10-11).
    values["idle_background"] = "Wallpapers online"
    assert not visible(rows["wallpaper_seasons"], rows, values)
    values["idle_background"] = "Gexis wallpapers"
    assert visible(rows["wallpaper_seasons"], rows, values)
    home = rows["waiting_background"]
    assert "Artist pictures" not in home["options"] and home["default"] == "Gexis wallpapers"
    assert rows["waiting_wallpaper_styles"]["default"] == ["Calm"]
    values["lms_enabled"] = True
    assert not visible(home, rows, values)
    values["lms_enabled"] = False
    assert visible(home, rows, values) and visible(rows["waiting_wallpaper_styles"], rows, values)


def test_an_in_condition_must_name_a_list():
    with pytest.raises(ValueError):
        _check_pair("row", ["idle_background", {"in": "Black"}])
    with pytest.raises(ValueError):
        _check_pair("row", ["idle_background", {"in": []}])
    _check_pair("row", ["idle_background", {"in": ["Black"]}])



def test_a_stored_option_the_row_no_longer_offers_falls_away(store):
    """2026-10-11: sofapi had stored Wallpaper topics ["Space"] while Space
    was out of the row; the topics fell back to the default rather than
    staying empty and refusing every write that carried it. Season, which
    left for good, stands in for it here."""
    settings = Settings(store, registry=load_registry(), wired={"wallpaper_topics": None,
                                                               "idle_icon_motion": None})
    default = next(r for r in _rows() if r["key"] == "wallpaper_topics")["default"]
    store.set("wallpaper_topics", ["Season"])
    assert settings.value("wallpaper_topics") == default
    store.set("wallpaper_topics", ["Season", "Nature"])
    assert settings.value("wallpaper_topics") == ["Nature"]
    settings.set("wallpaper_topics", ["Nature", "Calm"])          # a write from that list lands
    store.set("idle_icon_motion", "Wobbly")
    assert settings.value("idle_icon_motion") == "Animated"


def test_every_option_description_names_an_option_and_is_short():
    """George, 2026-10-11: explanations beside the options, "short and to
    the point", instead of a paragraph over the sheet."""
    for row in _rows():
        notes = row.get("optionNotes")
        if not notes:
            continue
        assert set(notes) <= set(row["options"]), row["key"]
        assert all(len(n) <= 80 for n in notes.values()), row["key"]
        assert not row.get("note"), f"{row['key']}: a top note as well as the options' own"


def test_standby_times_take_intervals_on_days_and_refuse_what_cannot_be_kept():
    """ADR-0135: the owner's standby times - as many as six, each a from and
    an until (HH:MM, past midnight allowed) on at least one day."""
    row = next(r for r in _rows() if r["key"] == "standby_times")
    assert row["type"] == "intervals" and row["max"] == 6
    assert validate(row, row["default"]) == row["default"]
    night = {"from": "23:00", "until": "07:00", "days": ["Sun", "Mon"]}
    assert validate(row, [night]) == [{"from": "23:00", "until": "07:00", "days": ["Mon", "Sun"]}]
    assert validate(row, []) == []
    for bad in ([{"from": "7:00", "until": "08:00", "days": ["Mon"]}],
                [{"from": "24:00", "until": "08:00", "days": ["Mon"]}],
                [{"from": "08:00", "until": "08:00", "days": ["Mon"]}],
                [{"from": "08:00", "until": "09:00", "days": []}],
                [{"from": "08:00", "until": "09:00", "days": ["Funday"]}],
                [night] * 7, "23:00-07:00"):
        with pytest.raises(InvalidValue):
            validate(row, bad)


def test_option_notes_from_the_hardware_go_over_the_registrys(store):
    """A USB DAC's details under its name in Output (George, 2026-10-12)."""
    registry = [{"group": "Audio", "rows": [
        {"key": "output_device", "label": "Output", "type": "choice", "optionsFrom": "output_device",
         "default": None, "optionNotes": {"HDMI 1": "kept"}}]}]
    settings = Settings(store, registry=registry,
                        options={"output_device": lambda: ["HDMI 1", "SMSL USB DAC"]},
                        option_notes={"output_device": lambda: {"SMSL USB DAC": "USB 2.0"}},
                        option_tags={"output_device": lambda: {"SMSL USB DAC": "Tested"}},
                        option_problems={"output_device": lambda: {"SMSL USB DAC": "An owner reported a problem."}})
    [row] = settings.to_json()[0]["rows"]
    assert row["optionNotes"] == {"HDMI 1": "kept", "SMSL USB DAC": "USB 2.0"}
    # George, 2026-10-18: Tested beside it, a reported problem under it.
    assert row["optionTags"] == {"SMSL USB DAC": "Tested"}
    assert row["optionProblems"] == {"SMSL USB DAC": "An owner reported a problem."}


def test_a_plugins_switch_carries_its_version_line():
    from dataclasses import replace
    from gexis_core.plugins import Plugin
    plexamp = replace(Plugin("plexamp", "Plexamp", "renderer", "plexamp.service",
                             settings=({"key": "claim_token", "type": "text", "label": "Claim token"},)),
                      version="0.4.7", software="Plexamp 4.13.2")
    merged = Settings.with_plugins(load_registry(), [plexamp])
    [switch] = [r for g in merged for r in g["rows"] if r.get("key") == "plexamp.enabled"]
    assert switch["version"] == "Version 0.4.7"


def test_a_plugins_switch_carries_its_tag():
    """ADR-0167: AirPlay's *Limited testing*, beside its name on its switch."""
    from gexis_core.plugins import Plugin
    airplay = Plugin("airplay", "AirPlay", "renderer", "gexis-shairport-sync.service", tag="Limited testing")
    merged = Settings.with_plugins(load_registry(), [airplay])
    [switch] = [r for g in merged for r in g["rows"] if r.get("key") == "airplay.enabled"]
    assert switch["tag"] == "Limited testing" and switch["label"] == "AirPlay"


def test_navigation_is_one_choice_over_the_two_switches(tmp_path):
    """George, 2026-10-19: "Navigation, simple extended or off is a single
    choice in a modal. Not two separate toggles." The choice writes
    lms_library and lms_extended_nav and keeps no value of its own, so it
    follows them when part 2 writes them directly (wired as __main__ does)."""
    store = SettingsStore(tmp_path / "s.db")
    settings = None

    def now():
        if settings.value("lms_library") is False:
            return "Off"
        return "Extended" if settings.value("lms_extended_nav") is True else "Simple"

    def choose(value):
        store.delete("library_navigation")
        settings.set("lms_library", value != "Off")
        settings.set("lms_extended_nav", value == "Extended")

    settings = Settings(store, registry=load_registry(), defaults={"library_navigation": now},
                        wired={"library_navigation": choose, "lms_library": None, "lms_extended_nav": None})
    row = settings.row("library_navigation")
    assert row["type"] == "choice" and row["options"] == ["Simple", "Extended", "Off"]
    assert settings.row("lms_library")["surfaced"] is False and settings.row("lms_extended_nav")["surfaced"] is False
    assert settings.value("library_navigation") == "Simple"
    for value, library, extended in (("Extended", True, True), ("Off", False, False), ("Simple", True, False)):
        settings.set("library_navigation", value)
        assert (settings.value("lms_library"), settings.value("lms_extended_nav")) == (library, extended)
        assert store.get("library_navigation") is None, "no value of its own"
        assert settings.value("library_navigation") == value
    settings.set("lms_extended_nav", True)   # part 2, directly
    assert settings.value("library_navigation") == "Extended"


def test_a_switch_a_plugin_stands_in_for_reads_off_and_keeps_its_value(store):
    """**ADR-0190 C8.** While a plugin that replaces Spotify is on, Spotify's
    switch reads off, greyed with the reason - the panel draws a blocked
    toggle from `unavailable.true` - and cannot be turned on; its stored value
    is untouched and in force again once the plugin is off."""
    settings = Settings(store, wired={"spotify_enabled": None})
    settings.set("spotify_enabled", True)

    settings.restrict("spotify_enabled", {True: "Off while Spotify Soloist is on"}, instead=False)

    assert settings.value("spotify_enabled") is False
    row = _row(settings, "spotify_enabled")
    assert row["value"] is False
    assert json.loads(json.dumps(row["unavailable"])) == {"true": "Off while Spotify Soloist is on"}
    with pytest.raises(Locked):
        settings.set("spotify_enabled", True)
    assert store.get("spotify_enabled") is True

    settings.restrict("spotify_enabled", {})

    assert settings.value("spotify_enabled") is True
    assert "unavailable" not in _row(settings, "spotify_enabled")


def _stand_in():
    from gexis_core import plugins
    return plugins.parse({"id": "soloist", "name": "Spotify Soloist", "kind": "renderer",
                          "unit": "soloist.service", "replaces": "spotify",
                          "settings": [{"key": "key", "type": "text", "label": "Spotify key"}]})


def _start_rows(settings):
    rows = [r for g in settings.to_json() for r in g["rows"] if r.get("key") == "start_max"]
    core = next(r for r in rows if not r.get("mirror"))
    mirror = next(r for r in rows if r.get("mirror"))
    return core, mirror


def test_a_stand_in_shows_the_built_ins_starting_volume_under_its_own_heading():
    """ADR-0190 D7 (George, 2026-12-02): *Starting volume* stays under
    Spotify and shows in Spotify Soloist's own settings too, one value."""
    merged = Settings.with_plugins(load_registry(), [_stand_in()])
    sources = next(g for g in merged if g["id"] == "sources")
    heading = next(i for i, r in enumerate(sources["rows"])
                   if r["type"] == "group" and r.get("label") == "Spotify Soloist")
    mine = sources["rows"][heading + 1:]
    assert [r["key"] for r in mine] == ["soloist.key", "start_max"]
    assert mine[1]["mirror"] is True
    assert mine[1]["onlyWhen"] == [["soloist.enabled", True], ["spotify_enabled", False],
                                   ["output_mode", {"not": "Fixed"}]]
    assert sum(1 for g in merged for r in g["rows"]
               if r.get("key") == "start_max" and not r.get("mirror")) == 1


def test_a_plugin_that_stands_in_for_nothing_gets_no_mirror():
    merged = Settings.with_plugins(load_registry(), [_plugin(settings=[
        {"key": "quality", "type": "toggle", "label": "Q"}])])
    assert not any(r.get("mirror") for g in merged for r in g["rows"] if r.get("key") == "start_max")


def test_the_mirror_is_the_one_value_and_never_on_screen_with_the_core_row(store):
    settings = Settings(store, registry=Settings.with_plugins(load_registry(), [_stand_in()]),
                        wired={"start_max": None})
    core, mirror = _start_rows(settings)
    assert core["visible"] and not mirror["visible"], "Spotify's own receiver on: the row under Spotify"
    settings.restrict("spotify_enabled", {True: "Off while Spotify Soloist is on"}, instead=False)
    core, mirror = _start_rows(settings)
    assert mirror["visible"] and not core["visible"], "standing in: the row under the plugin"
    settings.set("start_max", 45)
    core, mirror = _start_rows(settings)
    assert core["value"] == mirror["value"] == 45
    assert mirror["wired"] is True
    store.set("output_mode", "Fixed")
    core, mirror = _start_rows(settings)
    assert not core["visible"] and not mirror["visible"], "Fixed: no starting volume anywhere"
    store.set("output_mode", "Hardware")
    store.set("soloist.enabled", False)
    settings.restrict("spotify_enabled", {})
    core, mirror = _start_rows(settings)
    assert core["visible"] and not mirror["visible"], "the plugin off: back under Spotify, as it was"
    assert core["value"] == 45
