# SPDX-License-Identifier: GPL-3.0-or-later
"""Arbitration core entrypoint (`python -m gexis_core`). Runs the
supervisor and every adapter for the process lifetime - this is
`gexis-core.service` (image/stage-gexis/03-core).
"""
from __future__ import annotations

import asyncio
import functools
import logging
import math
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import aiohttp
from dbus_next import BusType
from dbus_next.aio import MessageBus

from gexis_core import alsa, bluetooth_adapter_state, bluetooth_agent, device_name, journal, meters, screen_detect, skins, wifi
from gexis_core import board_apply, panel_token, placement, plugin_permissions, plugin_store, screen_apply, screen_watch, screens, skin_packs, skin_previews
from gexis_core import mdns_block
from gexis_core import headphones as headphones_module
from gexis_core.adapters.base import VolumeMechanism
from gexis_core.adapters.bluetooth import BluetoothAdapter
from gexis_core.adapters.lms import LmsAdapter
from gexis_core.library import LASTSCAN_CHECK_S, LmsLibrary
from gexis_core.menus import LyrionMenus
from gexis_core.radio import RadioBrowser
from gexis_core.adapters.spotify import SpotifyAdapter
from gexis_core.adapters.radio import RadioAdapter, UNIT_NAME as RADIO_UNIT
from gexis_core import radio_directory, radio_favourites, radio_logos
from gexis_core import radio_service as radio_service_module
from gexis_core.arbitration import Supervisor
from dataclasses import replace

from gexis_core.config import Config
from gexis_core.start_guard import STEP_POINTS, StartGuard
# ADR-0193. Not the module itself: `volume`'s `start_level` is imported below.
from gexis_core.start_level import WAIT_S as APP_LEVEL_WAIT_S, AppLevels, start_value as app_start_value
from gexis_core.idle_page import probe as probe_idle_page
from gexis_core.wallpapers import Wallpapers
from gexis_core.weather import Weather
from gexis_core import metadata_file
from gexis_core.metadata_file import MetadataFileWriter
from gexis_core.artistinfo import PHOTO_LARGE, LmsArtistInfo
from gexis_core.enrichment import (
    ARTWORK_PROVIDERS,
    CONFIDENCE_MIN,
    PREFETCH_AFTER_S,
    Cache,
    EnrichmentService,
    TrackKey,
)
from gexis_core.providers import (
    FANART_BACKGROUND,
    TheAudioDBArtistImage,
    ArtistIdentity,
    CoverArtProvider,
    FanartArtistImage,
    Http,
    ListenBrainzPopular,
    ListenBrainzSimilar,
    LmsArtistProvider,
    LrclibLyrics,
    LmsReleaseProvider,
    MusicBrainzRelease,
    RecordingArtProvider,
    WikipediaBiography,
)
# `set_meter_smoothing` by name, not the module: `peppy` is a local
# further down (the controller), and a module import of the same name
# is shadowed by it - which is a 500 on the row, not an import error.
from gexis_core.peppy import (
    PeppyController,
    PeppyScreen,
    UnattendedPlayback,
    set_meter_skins,
    set_meter_smoothing,
)
from gexis_core import factory_reset, lyrion_addons, lyrion_folders, lyrion_memory, lyrion_stage, music_floor
from gexis_core.lyrion_shares import Shares as LyrionShares
from gexis_core.lyrion_usb import UsbFolders
from gexis_core.fanart import Fanart
from gexis_core.peppy_metadata import PeppyMetadataWriter, next_track
from gexis_core.model import BLANK_METADATA, Queue, TrackMetadata
from gexis_core import carry_over, connections, discovery, hardware_report, hardware_reports, personalise, settings_migrations, settling, updates, wired
from gexis_core.dashboard import Dashboard, DashboardSchedule, explain as explain_dashboard
from gexis_core.ha_page import PRELOAD_PATH as PAGE_PRELOAD_PATH, Page as HaPage, read_heat
from gexis_core.panel_input import PanelInput
from gexis_core import standby as standby_module
from gexis_core import waveform as waveform_module
from gexis_core.standby import Schedule, Standby
from gexis_core.settings import SettingsStore
# ADR-0127's `output_mode` row and ADR-0124's remembered software level, kept
# with the boot step that sets that level before the renderers start
# (ADR-0140), which reads them without importing the core.
from gexis_core.softvol_boot import (
    FIXED, HARDWARE, SOFTWARE, SOFTWARE_LEVEL_FIRST_DB, SOFTWARE_LEVEL_KEY, VOLUME_KEY,
    start_level, volume_mode,
)
from gexis_core.settings_registry import InvalidValue, Settings, UnknownSetting, catalogue_note, load_registry
from gexis_core.settings_registry import plugin_line as settings_registry_line
from gexis_core import settings_registry as settings_registry_module
from gexis_core.splash import Splash
from gexis_core.state import StateStore
from gexis_core import announce, backups, bluealsa_volume, components, outputs, plugin_env, plugins, uploads
from gexis_core import plugin_catalogue
from gexis_core import eq_control
from gexis_core import room_control as room_control_module
from gexis_core import room_history
from gexis_core import room_correction
from gexis_core import group as group_module
from gexis_core import multiroom as multiroom_module
from gexis_core import rechain
from gexis_core import snapcast
from gexis_core import eq_engine
from gexis_core.eq_engine import EqEngine
from gexis_core.players import own_id
from gexis_core.equaliser import (Equaliser, EqualiserError, MARGIN_DB as EQ_MARGIN_DB, latency_ms as eq_latency_ms,
                                  set_margin as eq_set_margin)
from gexis_core.setup_network import SetupNetwork
from gexis_core.setup_network import country_for as zone_country
from gexis_core.setup_flow import SetupFlow
from gexis_core.adapters.plugin import PluginAdapter
from gexis_core.plugin_artwork import PluginArtwork, Refused as ArtworkRefused
from gexis_core.plugin_server import PluginServer, unit_of_peer
from gexis_core.systemd import is_enabled as _unit_is_enabled
from gexis_core.systemd import disagreeing as disagreeing_units
from gexis_core.systemd import set_enabled as _set_unit_enabled
from gexis_core.systemd import restart_if_enabled as _restart_if_enabled
from gexis_core.systemd import unit_state as _unit_state
from gexis_core.artwork_sweep import ArtworkSweep
from gexis_core.plex import (LENDER as PLEX_LENDER, LYRICS_PROVIDER as PLEX_LYRICS, PlexArtist,
                              PlexLibrary, PlexLyrics, PlexRelease)
from gexis_core.bluealsa_volume import BluealsaVolume
from gexis_core.remote_volume import RemoteVolume
from gexis_core.volume import (
    DUMMY_CONTROL,
    DUMMY_MAX_RAW,
    DummyMixerBridge,
    VolumeBridge,
    carry_raw,
    current_scale,
    db_to_raw,
    get_raw,
    forget_mixers,
    Mute,
    renderer_value_to_hardware_raw,
    renderer_percent_to_value,
    level_after_fixed,
    hardware_raw_to_renderer_value,
    fixed_output as volume_fixed_output,
    hardware_max,
    hardware_silence,
    keep_level,
    level_kept,
    publish_attenuation,
    use_scale,
    set_ceiling_reader,
    set_curve_reader,
    set_fixed_output_reader,
    set_give_back,
    set_raw,
    slider_percent_to_raw,
    start_give_back,
    raw_to_db,
)
from gexis_core.wsserver import StateServer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

#: How a renderer is named to a person. Only where the id is not simply its
#: name capitalised, which today is LMS alone.
RENDERER_LABELS = {"lms": "LMS", "radio": "Internet radio"}

#: **ADR-0077.** Which Settings row switches each source on and off. The three
#: rows are `R` in ADR-0022's inventory - the design has always had them - and
#: until 2026-09-25 they stored a value and switched nothing off.
RENDERER_ROWS = {
    "lms": "lms_enabled",
    "spotify": "spotify_enabled",
    "bluetooth": "bt_enabled",
    "radio": "radio_enabled",
}

#: **ADR-0180: renderers whose unit the core starts itself**, when a station
#: is played, and stops when it stops - never enabled at boot. Their switch
#: stops them rather than disabling a unit, and a change of output loads the
#: station again rather than restarting a unit that may be stopped.
CORE_STARTED = frozenset({"radio"})

#: Every renderer's unit that holds `output` while it plays: stopped before
#: the chain is rewritten (LESSONS 21), so the new file is read on the next
#: open.
RENDERER_UNITS = ("squeezelite.service", "go-librespot.service", "bluealsa-aplay.service", RADIO_UNIT)

#: **ADR-0077: `headless` turns off three units, not one.** The kiosk is the
#: screen; the warm-up exists only to read the kiosk's binaries into the page
#: cache and is pure boot cost without it; PeppyMeter has nowhere to draw. The
#: core, the phone UI and audio are untouched.
#: `now` is False for the warm-up: its own unit file says warming is pointless
#: once the kiosk has started, so enabling it asks for it at the next boot
#: rather than running it here.
SCREEN_UNITS = (
    ("gexis-kiosk.service", True),
    ("gexis-panel-warmup.service", False),
    ("gexis-peppy.service", True),
)

#: **ADR-0081: how many times the daemon looks for a cover.** `for_track`
#: answers with what it has after its own wait and lets a slow provider finish
#: behind it, caching the result - so one ask can return nothing for a track
#: whose cover arrives a second later. Six seconds apart, as the panel's own
#: look-backs in `enrichment.js` for the same reason.
#: **Fifteen looks, about a minute and a half** (2026-10-06): three gave up
#: 32 s into a track, and a busy MusicBrainz answered "Summer"'s cover at
#: 65 s - cached, never shown, while it played. A look while the lookup is
#: still going waits on that same lookup (`EnrichmentService._ask`), so
#: looking again costs nothing.
COVER_LOOKS = 15
COVER_LOOK_BACK_S = 6.0

#: `bt_enabled` off powers the radio down as well as stopping the audio path,
#: and this is the unit that unblocks rfkill and powers it up at boot - so it
#: goes with it, or a reboot turns Bluetooth back on behind the row's back.
BLUETOOTH_SETUP_UNIT = "gexis-bluetooth-setup.service"

logger = logging.getLogger("gexis_core")

#: ADR-0174: the steps a catalogue plugin's own download may report, as a
#: component's (`components.BUSY`, installed, failed).
SOFTWARE_STATES = frozenset(components.BUSY | {"installed", "failed"})


async def set_unit_enabled(unit: str, enabled: bool, *, now: bool = True) -> None:
    """`systemd.set_enabled` off the event loop.

    Measured on the device 2026-09-25: `systemctl disable --now
    go-librespot.service` took **7.0 s**, all of it stopping the unit, and run
    inline that is 7 s in which the daemon answers nothing - no state pushes,
    no panel, no phone. The renderer being switched off is the one thing that
    is *expected* to take time, so this is the one call that must not be made
    inline.
    """
    await asyncio.to_thread(functools.partial(_set_unit_enabled, unit, enabled, now=now))


def _start_uploaded(installed, *, enabled=None, state=None, start=None) -> list[str]:
    """Start every uploaded plugin's unit that is switched on and not
    running; the units started. See its call in `main`."""
    from gexis_core import systemd
    enabled = enabled or _unit_is_enabled
    state = state or _unit_state
    start = start or systemd.start_unit
    started = []
    for plugin in installed:
        if not plugin.uploaded or not enabled(plugin.unit) or state(plugin.unit) in ("active", "activating"):
            continue
        subprocess.run(["systemctl", "reset-failed", plugin.unit], check=False, capture_output=True)
        start(plugin.unit)
        started.append(plugin.unit)
    if started:
        logger.info("uploads: started %s, switched on and not running", ", ".join(started))
    return started


def _restart_started_early(written, *, state=None, restart=None) -> list[str]:
    """**ADR-0088 as amended 2026-12-07 (#120).** Restart each plugin unit
    already running whose environment file this start has just written new
    or changed: it read the file before it was there, or as it was. At boot
    that is every plugin with values - the core is `Type=simple`, so the units
    ordered after it start with its process, about ten seconds before this
    runs - and Spotify Soloist, which waits for its key rather than exiting,
    never got it. `restart_if_enabled`'s restart: off stays off. A unit not
    running reads the file when it starts; the units restarted."""
    state = state or _unit_state
    restart = restart or _restart_if_enabled
    restarted = []
    for plugin in written:
        if state(plugin.unit) in ("active", "activating"):
            restart(plugin.unit)
            restarted.append(plugin.unit)
    if restarted:
        logger.info("plugins: restarted %s, started before their environment was written",
                    ", ".join(restarted))
    return restarted


def _plugin_units_at_start(installed, written) -> None:
    """The plugins' units at the core's start, in one thread and in order:
    those that read their environment too early, then those switched on and
    not running (see the call in `main`)."""
    _restart_started_early(written)
    _start_uploaded(installed)


async def restart_if_enabled(unit: str) -> None:
    """`systemd.restart_if_enabled` off the event loop, for the same reason
    `set_unit_enabled` is: it stops a process, and how long that takes is the
    process's business, not ours."""
    await asyncio.to_thread(functools.partial(_restart_if_enabled, unit))


def _row_keys(plugin) -> list[str]:
    """The keys of the rows a plugin brought, as the registry stores them -
    less an `enabled` of its own where the core gives it the switch: the
    registry keeps the switch, and wired after it the row's callback took
    its place, so switching never started or stopped the unit."""
    return [f"{plugin.id}.{row['key']}" for row in plugin.settings
            if row.get("key") and not (row["key"] == "enabled" and plugin.enabled_row is None)]


def _settled(installed: list, registry: list[dict]) -> list:
    """**The plugins whose rows the registry took** (the review of 1.16.1).
    `Settings.with_plugins` drops a plugin whose rows it refuses, so that
    one badly packaged plugin stops nothing else; wired all the same, its
    keys made `Settings` refuse to start - the core with it, at every boot,
    and no screen left to remove the plugin from."""
    registered = {row["key"] for group in registry for row in group["rows"] if row.get("key")}
    return [p for p in installed
            if (p.enabled_row or f"{p.id}.enabled") in registered
            and all(key in registered for key in _row_keys(p))]


def _env_values(plugin, settings) -> dict:
    """The values `_plugin_env` exports: each `env` row's, less those the
    registry refused at this start (ADR-0198 F22) - the plugin runs without
    them, and the core still starts."""
    values = {}
    for row in plugin.settings:
        if row.get("key") and row.get("env"):
            key = f"{plugin.id}.{row['key']}"
            try:
                values[key] = settings.value(key)
            except UnknownSetting:
                continue
    return values


def _chosen_server(config: Config, store: SettingsStore) -> Config:
    """`config`, with `lms_server` applied if one was chosen and is usable.

    A stored value that cannot be read as host:port is ignored with a log
    line rather than taking the daemon down on the next boot - the settings
    DB is user-writable and a bad value there must not brick the player.
    """
    chosen = store.get("lms_server")
    if not chosen:
        return config
    host, _, port = str(chosen).rpartition(":")
    try:
        config = replace(config, lms_host=host or str(chosen), lms_port=int(port))
    except ValueError:
        logger.warning("settings: ignoring lms_server %r: not host:port", chosen)
        return config
    logger.info("settings: lms_server chosen, using %s:%s", config.lms_host, config.lms_port)
    return config


async def _apply_discoverable(mode: str, attempts: int = 1) -> bool:
    """`bt_discoverable`, on the adapter. Live: discoverability is not
    audible and nothing about it is mid-session, so unlike a rename there
    is nothing to defer.

    `attempts` is for the one at startup. `gexis-bluetooth-setup.service`
    powers the adapter and nothing orders this after it, so the adapter can
    still be absent from the bus when the daemon comes up - and a setting
    that silently did not apply at boot is the defect this replaces, not one
    to reintroduce.
    """
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    try:
        for attempt in range(attempts):
            if await bluetooth_adapter_state.apply_discoverable(bus, mode):
                return True
            if attempt + 1 < attempts:
                await asyncio.sleep(2)
        return False
    finally:
        bus.disconnect()


def apply_device_name(name: str) -> None:
    """One name to four services (ADR-0048). Nothing restarts: the rename is
    restart-gated, and the panel says so. A target that refuses is logged
    here and reported to whoever asked - a half-renamed device with nothing
    on screen to say so only surfaces at the restart, hours after the cause.
    """
    written = device_name.apply(name)
    if written.ok:
        logger.info("device name: %r written, hostname %s", name, written.hostname)
    else:
        logger.warning("device name: %r not taken by %s", name, ", ".join(written.failed))


async def _set_timezone(zone: str) -> None:
    """`timedatectl`, which moves /etc/localtime and tells the clock. The
    daemon is root on this image, so there is no polkit prompt to answer."""
    process = await asyncio.create_subprocess_exec(
        "timedatectl", "set-timezone", zone,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
    )
    _, err = await process.communicate()
    if process.returncode:
        logger.warning("timezone: %s", err.decode("utf-8", "replace").strip())
    else:
        logger.info("timezone: set to %s", zone)


#: How often a refused restart is asked again, and for how long.
REBOOT_RETRY_S = 15.0
REBOOT_GIVE_UP_S = 30 * 60.0


async def _systemctl_reboot(*, retry_s: float = REBOOT_RETRY_S, give_up_s: float = REBOOT_GIVE_UP_S,
                            exec_=asyncio.create_subprocess_exec, sleep=asyncio.sleep) -> bool:
    """**Every restart the core asks for, until systemd takes it.**

    Found on the bar player (2026-10-10), after a factory reset and a
    restore in setup: the restored *Visualiser skins* started the pack's
    install at once, the updater holds a shutdown block while it installs
    (so a power cut cannot leave a half-written package), and systemd 257
    refuses even root's reboot while one is held - "Call to Reboot failed:
    Access denied". Asked twice a minute apart, the second refusal came four
    seconds before the install ended, and the panel stayed on setup's last
    screen. So the restart is asked again every `retry_s` until it is taken
    - an install ends in minutes - and the refusal is logged once, not every
    time. Returns whether it was taken."""
    waited = 0.0
    last = None
    while True:
        try:
            proc = await exec_("systemctl", "reboot", stdout=asyncio.subprocess.PIPE,
                               stderr=asyncio.subprocess.STDOUT)
            out, _ = await proc.communicate()
        except OSError as exc:
            logger.error("reboot: systemctl could not be run: %s", exc)
            return False
        if proc.returncode == 0:
            logger.info("reboot: systemd took the restart%s", f" after {waited:.0f} s" if waited else "")
            return True
        reason = out.decode(errors="replace").strip() or f"exit {proc.returncode}"
        if reason != last:
            logger.warning("reboot: refused (%s); asking again every %.0f s - an install holding a "
                           "shutdown block does this until it ends", reason, retry_s)
            last = reason
        if waited >= give_up_s:
            logger.error("reboot: still refused after %.0f min (%s); giving up", waited / 60, reason)
            return False
        await sleep(retry_s)
        waited += retry_s


async def _restore_done() -> None:
    """**ADR-0083: a restore reboots.** The archive is already written back by
    the time this runs; the pause is only so the answer reaches whoever asked
    before the device goes down under them."""
    logger.warning("restore: rebooting to come up on the restored state")
    await asyncio.sleep(1.5)
    await _systemctl_reboot()


async def _restart_for(key: str) -> None:
    """**ADR-0048, amended 2026-10-05: a rename restarts the device**
    (George: *"It should restart the device"*). The pause lets the answer -
    and the toast that says so - reach whoever saved it first."""
    logger.warning("settings: %s changed; restarting the device to apply it", key)
    await asyncio.sleep(1.5)
    await _systemctl_reboot()


async def _reboot() -> None:
    logger.info("reboot: requested from settings")
    await _systemctl_reboot()


async def _factory_reset(state_store) -> None:
    """**ADR-0132: the reset is asked for, then the device restarts**; the
    wipe itself runs early in the next boot (`gexis-factory-reset.service`),
    before anything holds the files it removes. `resetting` on `/state` puts
    the reset screen on the panel and every phone first (George, 2026-10-09:
    "Something needs to be shown to the user so he knows that the device is
    being reset"), and the restart waits long enough for it to arrive."""
    await asyncio.to_thread(factory_reset.request)
    state_store.set_resetting()
    logger.warning("factory reset: requested; restarting to wipe and come up in setup")
    await asyncio.sleep(3)
    await _systemctl_reboot()


#: ADR-0109 decision 5: how long the panel asks *Keep this screen?*, from its
#: first frame; and how long a panel that never draws gets before the device
#: goes back by itself (a dark screen never says it is dark).
#: Two minutes for every Keep (George, 2026-10-04: "A change to a different
#: screen should also wait 2 minutes"; a rotation and after setup already did).
KEEP_S = 120.0
NEVER_DRAWN_S = 120.0
#: After setup, which ends on the phone rather than beside the panel
#: (ADR-0109 as amended 2026-10-02, George: "C").
SETUP_KEEP_S = 120.0
#: How often the Lyrion server's music folders are compared with what is
#: mounted (ADR-0115): a USB disk plugged in appears within this.
LYRION_FOLDERS_S = 20.0
#: ADR-0115 decision 28: how often the loop looks while Lyrion gets ready.
LYRION_STAGE_S = 5.0
#: ADR-0115 decision 27: how often the Music share's floor is checked.
MUSIC_FLOOR_S = 60.0
#: ADR-0115: Lyrion's add-ons - restarted after this, to load what it
#: downloaded; asked again after this, if they are still missing.
LYRION_ADDONS_RESTART_S = 90.0
LYRION_ADDONS_RETRY_S = 600.0
#: How long a new server's folders wait for its add-ons (below) at most.
LYRION_FOLDERS_HOLD_S = 600.0
LYRION_ADDONS_DONE = Path("/var/lib/gexis/lyrion-addons.done")
#: Where Lyrion puts an add-on it installed (seen on George's player).
LYRION_PLUGINS = Path("/var/lib/squeezeboxserver/cache/InstalledPlugins/Plugins")


def _lyrion_setup_note(marker: Path = LYRION_ADDONS_DONE) -> str | None:
    """**The first start says what it is doing, and for how long** (George,
    2026-10-03: *"The user should be informed that it takes 2 to 3 minutes.
    Otherwise he won't understand what is happening."*; *"about 3 minutes"*
    after his own run took 3:00 from switch-on to Material). Until its add-ons
    are in, the server runs in Lyrion's plain skin and restarts once, so its
    switch says so; the row's own "Open http://..." follows."""
    if marker.exists():
        return None
    return (f"Setting up: Lyrion is installing Material Skin and its add-ons, and restarts once on "
            f"the way. This takes about 3 minutes. Then open http://{device_name.hostname() or 'gexis'}.local:9000")


def lyrion_located(value: Callable[[str], object], shares, usb) -> bool:
    """Whether the Lyrion server has somewhere to read music from: a saved
    share, the USB folders while switched on, or the Music folder while it
    holds some (the review of 1.16.1: a new player's, empty, was waited on
    for a scan that leaves no mark)."""
    return (bool(shares.points()) or (value("lyrion-server.usb") is True and bool(usb.all()))
            or (value("lyrion-server.music_folder") is True and lyrion_folders.holds_music(lyrion_folders.MUSIC)))


def lyrion_chosen(value: Callable[[str], object], shares, usb) -> bool:
    """Whether anywhere is chosen for the Lyrion server to read, music in it
    or not: an empty Music folder is read and found empty, not left to be
    chosen (the review of 1.16.1)."""
    return lyrion_located(value, shares, usb) or value("lyrion-server.music_folder") is True


def _lyrion_note(on: bool) -> str | None:
    """The Lyrion server's switch, in order: a player too small for it; a scan
    stopped for memory; the first start under way (ADR-0115 decision 18)."""
    small = lyrion_memory.too_small(lyrion_memory.total_mb())
    if small:
        return small
    if not on:
        return None
    stage = lyrion_stage.CURRENT
    if stage.get("phase") in ("starting", "addons", "waiting", "scanning"):
        return lyrion_memory.stopped_note() or f"{stage['label']}: {stage['line']}"
    return lyrion_memory.stopped_note() or _lyrion_setup_note()


def _setup_running(setup: dict | None) -> bool:
    """Setup is under way: on the setup network, or - over the cable
    (ADR-0031 amendment 8) - online with setup still needed. Its own restart
    is then the only one (review, 2026-10-12: a screen chosen during setup
    over Ethernet restarted the player half-way through Finish)."""
    return bool(setup and (setup.get("needed") or setup.get("network") in ("open", "joining", "failed")))


def screen_question(state: dict, now: float | None = None) -> dict | None:
    """What the panel shows while a screen waits for Keep, or None."""
    if not state.get("pending") or not state.get("current"):
        return None
    current = state["current"]
    previous = state.get("previous") or None
    model = screens.by_id(current["screen"])
    before = screens.by_id(previous["screen"]) if previous else None
    # The same screen on another port is not a rotation: it asks as a screen.
    rotation_only = bool(previous and previous["screen"] == current["screen"]
                         and (previous.get("connector") or screen_apply.CONNECTOR)
                         == (current.get("connector") or screen_apply.CONNECTOR))
    return {
        "model": f"{model.maker} {model.model}" if model else current["screen"],
        "untested": bool(model and not hardware_reports.shown_tested(model.tested, hardware_reports.screen(model.label))),
        "previous": (f"{before.maker} {before.model}" if before else None),
        "rotation_only": rotation_only,
        # Who may answer (Finding 125, 2026-10-14). `panel_buttons`: the
        # panel shows Keep and Go back - every listed panel, not a TV, a
        # screen in no list, a generic monitor mode or a model without touch.
        # `phone`: the phone may answer (ADR-0147 D3) - every screen whose
        # touch is not recognised by its USB fingerprint, since a listed
        # panel's touch may need a driver the player never installs, and a
        # panel with dead touch could otherwise only wait for the countdown.
        # A fingerprinted panel stays answered on itself (ADR-0109 D2).
        "panel_buttons": screen_detect.has_touch(current["screen"]),
        "phone": not screen_detect.touch_recognised(current["screen"]),
        "previous_rotation": f"{previous.get('rotation', 0)}°" if previous else "0°",
        "deadline": None,
        # Two minutes after setup, and for a rotation (George, 2026-10-04,
        # testing the bars: "For rotating screen we should also allow 2
        # minutes and not 30 seconds").
        "total": SETUP_KEEP_S if state.get("after_setup") or rotation_only else KEEP_S,
    }


def read_timezone(localtime: Path = Path("/etc/localtime")) -> str | None:
    # The /etc/localtime link is what the clock uses; /etc/timezone can be
    # stale (timedatectl updates only the link).
    target = str(localtime.resolve())
    marker = "/zoneinfo/"
    return target.split(marker, 1)[1] if marker in target else None


def plugin_metadata(renderer_id: str, raw) -> TrackMetadata:
    """**A plugin's metadata line, as the model** (contract v1).

    Generic: it reads the fields the contract names and ignores everything
    else. A plugin is written by somebody who cannot test against this
    device, so a bad value is dropped rather than raised - a renderer that
    sends a string where a number belongs should lose that field, not take
    the daemon down mid-track.

    `source_type` is **ours to set**, not the plugin's: it says which
    renderer supplied the metadata, and a plugin naming a different one
    would be lying about attribution the panel draws.

    **What cannot be published is dropped** (the review of 1.16.1): a
    character UTF-8 cannot encode (half an emoji, cut by its sender) stopped
    every broadcast, and a number that is not finite reached the screens as
    JSON they refuse.
    """
    def _text(value) -> str:
        return str(value).encode("utf-8", "ignore").decode("utf-8")

    raw = raw if isinstance(raw, dict) else {}
    text = ("track_id", "title", "artist", "album", "year", "artwork",
            "artwork_small", "codec", "transport", "repeat")
    fields = {k: _text(raw[k]) for k in text if raw.get(k) is not None}
    for number, cast in (("position", float), ("duration", float),
                         ("sample_rate", int), ("bit_depth", int)):
        try:
            if raw.get(number) is not None:
                value = cast(raw[number])
                if not math.isfinite(value):
                    raise ValueError(value)
                fields[number] = value
        except (TypeError, ValueError, OverflowError):
            logger.warning(
                "plugins: %s sent %s=%r, which is not a number",
                renderer_id, number, raw.get(number),
            )
    if isinstance(raw.get("shuffle"), bool):
        fields["shuffle"] = raw["shuffle"]
    unavailable = raw.get("unavailable")
    if isinstance(unavailable, list):
        fields["unavailable"] = frozenset(_text(u) for u in unavailable)
    return replace(BLANK_METADATA, source_type=renderer_id, **fields)


def plugin_queue(renderer_id: str, raw) -> Queue | None:
    """**A plugin's queue, as the model** (`{"t": "queue", "queue": [...]}`).

    It was stored as the plugin's own list, which has no `to_json`: once that
    plugin was active every broadcast raised, and the first one - inside
    `Supervisor.acquire` - ended the takeover before the outgoing renderer
    was released (code review, 2026-10-12). Each entry is read as a metadata
    line is; anything but a list is no queue, as before."""
    if not isinstance(raw, list):
        return None
    return Queue(items=tuple(plugin_metadata(renderer_id, item) for item in raw))


#: ADR-0124: the row, and where the software level is kept across restarts -
#: ALSA forgets a software control with its PCM, and makes it again at 0 dB.
#: How long after a change of output a renderer's first report above the level
#: playing is answered rather than followed: Spotify's came 12 s after its
#: restart on guestpi (2026-10-07), so twice that.
RESTART_HOLD_S = 30.0

async def _start_software_volume(card_output, store) -> None:
    """**Before anything plays** (ADR-0124): the software control made and
    set to the remembered level, and the card's own control parked at 0 dB,
    where it passes the software stage's samples on unchanged.

    The level, in order: the one remembered; else the card's own, which is
    what the listener was hearing when it was switched on; else quiet."""
    remembered, card_db = store.get(SOFTWARE_LEVEL_KEY), None
    if remembered is None and card_output.control and card_output.scale:
        raw = await get_raw(card_output.control)
        if raw is not None:
            card_db = card_output.scale.db(raw)
    # The same rule as the boot step's (ADR-0140), which set this already.
    db = start_level(remembered, card_db)
    if not await asyncio.to_thread(outputs.create_softvol_control):
        logger.warning("volume: the software control could not be made; the level stays where ALSA puts it")
    want = outputs.SOFTVOL_SCALE.raw(db)
    await set_raw(outputs.SOFTVOL_CONTROL, want, scale=outputs.SOFTVOL_SCALE)
    store.set(SOFTWARE_LEVEL_KEY, db)
    # **The card is parked only once the software level is in place, read
    # back** (2026-10-07: a misnamed control left the software stage at 0 dB,
    # the card was parked at 0 dB anyway, and a phone played at full level).
    got = await get_raw(outputs.SOFTVOL_CONTROL)
    if got != want:
        logger.error("volume: the software level did not take (wanted %s, read %s); "
                     "the card keeps its own level", want, got)
        return
    if card_output.control and card_output.scale:
        await set_raw(card_output.control, card_output.scale.top, scale=card_output.scale)
    logger.info("volume: software volume at %.2f dB on %s; %s", db, card_output.label,
                "its own control parked at 0 dB" if card_output.control else "it has no control of its own")


def standin_due(seen, now) -> bool:
    """**Whether the stand-in watcher switches** (ADR-0141 D5): `seen` is what
    the last switch of output put in force and `now` what is in force, each
    (stored choice, card, jack standing in). Only the output in force changing
    under the same stored choice is a port going or coming back; a new stored
    choice is the user's own change of output, whose switch is under way or
    queued behind `volume_change` (Finding 125 #10, 2026-10-14)."""
    return seen is not None and now[0] == seen[0] and now[1:] != seen[1:]


def _watch_renderers_cards(card: str) -> None:
    """**Which cards arbitration asks about** (ADR-0162, ADR-0166): the
    output's, or the equaliser's loopback while it is in the path - or, in a
    group, the group's loopback, and with Lyrion's own sync also the chain
    Squeezelite plays to. **Not where the group's loopback could not be
    made** (`WITHOUT_LOOPBACK`): the renderers play to the player's own
    chain, and asking about the missing card raised (the review of 1.16.1)."""
    chain = outputs.LOOPBACK if outputs.eq_in_path(card) else None
    group = outputs.group_in_path()
    if group and group != outputs.WITHOUT_LOOPBACK:
        alsa.set_renderers_card(outputs.GROUP_CARD)
        alsa.set_also_card((chain or card) if group == outputs.BUT_LYRION else None)
    else:
        alsa.set_renderers_card(chain)
        alsa.set_also_card(None)


async def main() -> None:
    config = Config.load()

    # Criterion 5: opened for the process lifetime, schema created if
    # missing. Nothing reads or writes a real setting through it yet -
    # ADR-0022's inventory (output mode, boot volume, device name, ...)
    # has no UI to change any of it before Phase 4 - but the store itself
    # is exercised for real here, not just in unit tests: this is what
    # proves the DB file and schema actually come up clean on the image.
    settings_store = SettingsStore()
    # ADR-0105 §5: what an update or a restored backup brings forward, before
    # anything reads a setting.
    settings_migrations.migrate(settings_store)
    logger.info("settings: store ready at %s", settings_store.path)
    # ADR-0162 C3: the equaliser's margin (hidden, `eq_margin`) before any
    # headroom is reckoned; a new value restarts the core.
    margin = eq_set_margin(settings_store.get("eq_margin", EQ_MARGIN_DB))
    if margin != EQ_MARGIN_DB:
        logger.info("equaliser: the margin above the curve is %.1f dB", margin)
    # ADR-0162: whether the equaliser is in the chain, read from the store by
    # every writer of output.conf - this start's included, so a player that
    # had it on comes up with it.
    # ADR-0175: room correction shares the stage - on for an output, or
    # measuring there, it is in the chain as well.
    # ADR-0197: so do balance, loudness and crossfeed, whether the equaliser
    # is on or not (loudness only where the volume is not Fixed).
    outputs.eq_in_path = lambda card: (
        Equaliser.from_settings(settings_store.get(eq_control.KEY)).output(card).stage_wanted(
            settings_store.get(VOLUME_KEY) == FIXED)
        or (room.in_path(card) if room is not None
            else room_correction.Room.from_settings(settings_store.get(room_correction.KEY)).in_path(card)))
    #: The equaliser's controller, made once the rest it needs exists.
    equaliser = None
    #: Room correction's (ADR-0175), the same.
    room = None
    # ADR-0166: a player in a group plays into the group's loopback - and
    # comes up so after a restart, before the other members are heard from.
    group_chain = {"value": multiroom_module.read_chain() if group_module.read() else None}
    outputs.group_in_path = lambda: group_chain["value"]
    #: Multiroom (ADR-0166), made once the server it answers through exists.
    multiroom = None
    dashboard: Dashboard | None = None  # on_active_change reads it; built further down

    # A server chosen from the Settings sheet (ADR-0044 §1's `kind: server`)
    # wins over the deployment's own address - but only from here, at
    # startup. Moving a running daemon to another server means dropping a
    # CometD subscription, re-resolving the player and re-arbitrating; that
    # is its own piece of work and its own record. **So the write is stored
    # and the switch happens on the next start**, which is what the panel
    # says when a server is picked.
    config = _chosen_server(config, settings_store)
    if not config.lms_host:
        logger.info("lms: no server address yet; LMS stays off until setup or Settings gives one")

    # **ADR-0055: the output decides the mixer control's name.** `DAC` on
    # this HAT, `PCM` on the Pi's own jack, none at all on HDMI - and the
    # card is discovered from its EEPROM, so the name is a property of
    # whatever board is fitted rather than of this project. Read from the
    # store directly, like `lms_server` above, because it has to be settled
    # before the volume bridges are built.
    # **ADR-0117 decision 3: a board chosen before this start made its card,
    # or goes back.** Before the output is resolved, so a go-back is not
    # first played to. The go-back restarts again, as the choice did.
    board_missing = board_apply.check([o.card for o in outputs.discover()])
    if board_missing is not None:
        settings_store.delete("sound_card_board")
        logger.warning("board: %s made no sound card; went back, restarting", board_missing)

        async def _board_restart() -> None:
            await asyncio.sleep(2.0)
            await _systemctl_reboot()
        asyncio.ensure_future(_board_restart())

    # ADR-0141 D5: the jack stands in for an HDMI output with nothing connected.
    chosen_output, standing_in = outputs.in_force(settings_store.get("output_device"))
    #: ADR-0124: the card as it is, before the software stage takes its place.
    card_output = chosen_output
    if chosen_output is not None and volume_mode(settings_store.get(VOLUME_KEY), chosen_output) == SOFTWARE:
        chosen_output = outputs.with_software_volume(chosen_output)
    # Nothing to draw without an output - and assigned before the branch, as
    # it is read unconditionally further down: with no output at all it was
    # unbound and the core died in a restart loop (code review, 2026-10-12).
    meters_available = False
    #: Whether `output.conf` was rewritten here, so the renderers read it.
    chain_rewritten = False
    if chosen_output is None:
        logger.error("outputs: no playback output found at all")
    else:
        # **The row shows the output as it is offered now** (ADR-0117): a
        # board the list names, or a state added, changes its option, and a
        # choice stored under the old one would match nothing on the row.
        # Straight to the store, as the screen rows are: through Settings
        # it would choose the output again.
        stored = settings_store.get("output_device")
        if stored and stored != chosen_output.option and \
                stored.split(outputs.SEP)[0] in (chosen_output.label, chosen_output.aka, chosen_output.card):
            settings_store.set("output_device", chosen_output.option)
            logger.info("outputs: the stored choice %r is now offered as %r", stored, chosen_output.option)
        def _squeezelite_env() -> str | None:
            try:
                return outputs.SQUEEZELITE_ENV.read_text()
            except OSError:
                return None
        squeezelite_env_was = _squeezelite_env()
        if outputs.write(chosen_output,
                         fixed=volume_mode(settings_store.get(VOLUME_KEY), chosen_output) == FIXED
                         and not standing_in):
            chain_rewritten = True
            logger.warning(
                "outputs: output.conf did not match %s and was rewritten; "
                "the renderers are restarted once the card is free",
                chosen_output.label,
            )
        if _squeezelite_env() != squeezelite_env_was:
            # ADR-0143: Squeezelite reads its options only when it starts, and
            # it started before this core (ADR-0140) - the chain too: a process
            # keeps the ALSA configuration it read first (LESSONS 81, 84), and
            # a rewritten chain restarts the renderers above. Restarted now,
            # unless it is playing: then the next change of output does it.
            if outputs.card_running(chosen_output.card):
                logger.info("outputs: squeezelite's options changed while %s plays; "
                            "they apply at its next start", chosen_output.label)
            else:
                logger.info("outputs: squeezelite's options changed; restarting it")
                subprocess.run(["systemctl", "restart", "squeezelite.service"], check=False, capture_output=True)
        # ADR-0055: arbitration asks about the output the device is
        # playing to, not about the card it shipped with (Finding 048 §5).
        alsa.set_card(chosen_output.card)
        # ADR-0162: with the equaliser on, about the loopback they play into;
        # ADR-0166: in a group, about the group's.
        _watch_renderers_cards(chosen_output.card)
        # ADR-0117: raw values mean what this output's control says they do.
        use_scale(chosen_output.scale)
        # ADR-0162 D3 as amended: the control holds the level with the
        # equaliser's headroom given back, as the store has it (and the boot
        # step wrote it) - in force before anything reads or writes it.
        # ADR-0198 F24: unless a core ran since this boot - then the control
        # holds what it gave back, loudness's share at its level included.
        set_give_back(start_give_back(eq_control.give_back_for(
            settings_store.get(eq_control.KEY), chosen_output,
            lift=room_correction.Room.from_settings(settings_store.get(room_correction.KEY)).lift(chosen_output.card)),
            chosen_output.control, chosen_output.scale or current_scale()))
        if chosen_output.software:
            await _start_software_volume(card_output, settings_store)
        if chosen_output.control:
            config = replace(config, mixer_name=chosen_output.control)
        logger.info(
            "outputs: playing to %s (hw:%s, control %s)",
            chosen_output.label,
            chosen_output.card,
            chosen_output.control or "none - fixed output",
        )
        # ADR-0055 §6: a converted chain carries no meter, so the
        # visualiser has nothing to draw and its button is not offered -
        # unless the software stage is in it (amended 2026-10-07).
        meters_available = (chosen_output.software or outputs.eq_in_path(chosen_output.card)
                            or outputs.needs_plug(chosen_output.card) is not True)

    # The player squeezelite announces, which a rename changes (ADR-0048).
    lms_player_name = device_name.lms_player(config.lms_player_name)
    lms = LmsAdapter(config.lms_host, config.lms_port, lms_player_name,
                     boot_marker=Path("/run/gexis/lms-boot-checked"))
    spotify = SpotifyAdapter(config.go_librespot_host, config.go_librespot_port)
    bluetooth = BluetoothAdapter()
    # **ADR-0180: internet radio**, the core's own renderer: the directory
    # (radio-browser.info), the player's favourites, and mpv started for a
    # station. `radio_service` is built further down, once the supervisor
    # and the settings exist; nothing resolves a station before then.
    radio_agent = f"GexisPlayer/{updates.short(updates.installed_release()) or 'unknown'}"
    stations = radio_directory.Directory(user_agent=radio_agent)
    # George, 2026-11-14: logos through the player, never from the screens.
    station_logos = radio_logos.Logos(user_agent=radio_agent)
    #: Raised on every change of the favourites, and published, so a panel,
    #: a phone and Home Assistant read the list again.
    favourites_revision = {"n": 0}

    def _favourites_changed() -> None:
        favourites_revision["n"] += 1
        _publish_radio()
    favourites = radio_favourites.Favourites(settings_store.get, settings_store.set,
                                             on_change=_favourites_changed)
    radio = RadioAdapter(user_agent=radio_agent,
                         resolve=lambda station: radio_service.resolve(station),
                         step=favourites.step,
                         is_favourite=lambda station_id: favourites.get(station_id) is not None,
                         logo_path=station_logos.path)

    def _publish_radio() -> None:
        published = {**radio.state.to_json(), "favourites": favourites_revision["n"]}
        if radio.state.station is not None:
            published["station"] = {**published["station"],
                                    "logo": station_logos.path(radio.state.station.logo),
                                    "favourite": favourites.get(radio.state.station.id) is not None}
        state_store.set_radio(published)
    radio.on_state_change(lambda _state: _publish_radio())
    adapters = {"lms": lms, "spotify": spotify, "bluetooth": bluetooth, "radio": radio}


    # Phase 3 criteria 1-2: the normalised playback model plus each
    # adapter's declared capabilities, published over the state WebSocket.
    # Wired to the supervisor's active-renderer changes and each adapter's
    # own metadata/availability reports below - constructed before
    # Supervisor for the same closure reason as volume_bridge (its
    # callbacks reference `supervisor`, assigned later).
    # **ADR-0086: every source describes itself in a manifest**, the three
    # built-ins included, so the panel's generic path is the one exercised on
    # every boot rather than a fallback nothing runs.
    shipped_plugins = plugins.installed()
    # ADR-0106: what the user uploaded, beside what the player ships. An
    # uploaded id can never shadow one of ours; the check refuses it at
    # upload, and this refuses it again if one was placed by hand.
    shipped_ids = {p.id for p in shipped_plugins}
    # **ADR-0174: ours that moved to the catalogue, carried over** - their
    # data into their own folders, and the ones this player used recorded for
    # the restore's path below to install from the catalogue - once: the
    # Plugins page's record loses their ids, so a Remove sticks.
    try:
        carry_over.carry(ours=shipped_ids, stored=settings_store.get,
                         added=plugin_store.read(settings_store.get(plugin_store.ADDED)),
                         write_added=lambda ids: settings_store.set(plugin_store.ADDED, sorted(ids)),
                         installed_packages=carry_over.installed_packages)
    except OSError as exc:
        logger.warning("carry-over: %s", exc)
    installed_plugins = shipped_plugins + [p for p in uploads.installed() if p.id not in shipped_ids]
    # What each plugin's row says it is (George, 2026-10-12): its version -
    # an upload's manifest, else the package that installed it - and the
    # program it downloads, as its pin names it.
    installed_plugins = plugins.with_software(
        plugins.with_package_versions(installed_plugins),
        {pin["PLUGIN"]: pin["LABEL"] for pin in components.pins().values()
         if pin.get("PLUGIN") and pin.get("LABEL")})
    # ADR-0106: what backups need to know, kept current at every start.
    try:
        uploads.remember()
    except OSError as exc:
        logger.warning("uploads: cannot record the uploaded plugins: %s", exc)
    # ADR-0170: what each plugin asked for and its person agreed to, granted
    # before this core starts any; one systemd started at boot, before these
    # were written, is restarted with them.
    try:
        regranted = plugin_permissions.apply(uploads.grants())
    except OSError as exc:
        regranted = []
        logger.warning("permissions: not written: %s", exc)
    # ADR-0172: Roon Bridge, where the Roon plugin is installed, sees its
    # loopback card alone.
    if Path("/usr/lib/systemd/system/gexis-roonbridge.service").exists():
        try:
            regranted += plugin_permissions.apply_card("gexis-roonbridge.service", outputs.ROON_CARD)
        except OSError as exc:
            logger.warning("permissions: Roon Bridge's card not written: %s", exc)
    if regranted:
        subprocess.run(["systemctl", "daemon-reload"], check=False, capture_output=True)
        subprocess.run(["systemctl", "try-restart", *regranted], check=False, capture_output=True)
        # Finding 148: that reload took the running plugins' port-5353 block
        # off; set again now, not seconds later when the watch starts
        # (sofapi, 2026-11-14: 3 s without it after boot).
        mdns_block.reapply()
    # ADR-0142: what was announced for plugins goes with the core that wrote
    # it; each plugin asks again when it connects.
    try:
        announce.clear()
    except OSError as exc:
        logger.warning("plugins: cannot clear old announcements: %s", exc)
    restored_missing = [m for m in uploads.missing() if m["id"] not in shipped_ids]
    if restored_missing:
        logger.info("uploads: restored without a package: %s", ", ".join(m["id"] for m in restored_missing))
    # **ADR-0168: the plugin catalogue** - other authors' plugins, installed
    # through the upload's path. Its last good read marks what it withdrew
    # or blocked before the rows are built; a plugin blocked now is
    # switched off before uploaded plugins are started.
    catalogue = plugin_catalogue.Service(
        release=updates.installed_release,
        installed=uploads.versions,
        from_catalogue=lambda: {k for k, v in uploads.origins().items() if v == uploads.CATALOGUE},
        ours=shipped_ids,
        install_archive=lambda archive, plugin_id, restart, permissions: _install_from_catalogue(
            archive, plugin_id, restart, permissions),
        granted=uploads.granted,
        switch_off=lambda plugin_id, why: _switch_off_blocked(plugin_id, why),
        restart_core=lambda: _restart_core_soon(),
        on_change=lambda: state_store.bump_settings_revision(),
    )
    installed_plugins = [
        replace(p, pulled=plugin_catalogue.pulled_for(catalogue.catalogue, p.id, p.version)) if p.catalogue else p
        for p in installed_plugins]
    blocked_at_start = catalogue.blocked()
    if installed_plugins:
        logger.info(
            "plugins: %s", ", ".join(f"{p.id} ({p.kind})" for p in installed_plugins)
        )
    else:
        logger.warning(
            "plugins: no manifests under %s - the panel will draw sources "
            "without names or marks", plugins.DEFAULT_DIR,
        )

    #: Whether the chosen output can feed the visualiser (ADR-0055 §6).
    meters_chain = {"ok": True}
    state_store = StateStore(
        {rid: adapter.capabilities for rid, adapter in adapters.items()},
        sources=tuple(p.to_json() for p in installed_plugins),
    )
    # A member's heart for the leader's station is its own favourites' (ADR-0180).
    state_store.is_favourite = lambda station_id: favourites.get(station_id) is not None

    # Criterion 4: moOde-compatible metadata file, subscribed the same way
    # StateServer is - a plain callback on every published state change.
    metadata_file_writer = MetadataFileWriter(metadata_file.allowed(Path(config.metadata_file_path)))
    state_store.subscribe(metadata_file_writer.write)

    # Criterion 3, 2026-09-12: which volume-bridging mechanism a renderer
    # needs is a declared capability (VolumeMechanism), not hardcoded by
    # name here - this section used to construct one VolumeBridge for
    # "spotify" and two DummyMixerBridge instances for "lms"/"bluetooth"
    # by hand.
    #
    # Exactly one SOFTWARE_API adapter is assumed below - the only case
    # that exists today (Spotify). A second one would need this revisited
    # (which one restore_volume's shared write_hardware() should use),
    # not because the capability model can't express two, but because
    # there is no real second example yet to derive that from (ADR-0013's
    # own instruction: derive from a working implementation, not ahead of
    # one).
    software_api_adapters = [
        adapter
        for adapter in adapters.values()
        if adapter.capabilities.volume_mechanism is VolumeMechanism.SOFTWARE_API
    ]
    if len(software_api_adapters) != 1:
        raise RuntimeError(
            f"expected exactly one SOFTWARE_API adapter, found {len(software_api_adapters)}"
        )

    # Constructed before Supervisor/restore_volume, which both need to
    # write through it (write_hardware()) rather than around it - its
    # get_active_renderer callback references `supervisor` by closure, so
    # it's fine that `supervisor` itself doesn't exist yet here; nothing
    # calls the callback until well after `supervisor` is assigned below.
    volume_bridge = VolumeBridge(
        config.mixer_name,
        software_api_adapters[0],
        get_active_renderer=lambda: supervisor.active,
        on_hardware_level=lambda raw: publish_volume(raw),
        # ADR-0053: Spotify says where its own volume is, and the panel
        # shows that rather than a second number derived from the DAC.
        on_renderer_value=lambda rid, value, steps: report_renderer_volume(
            rid, value, steps
        ),
        # ADR-0052 §3: the backstop for an absolute level that was never a
        # slider position (`_capped`) reads the ceiling `set_ceiling_reader`
        # installs below, as a percentage - it took the row here once, and
        # read it as dB.
    )
    async def restore_volume(renderer_id: str) -> None:
        """**ADR-0054 §5, and since 2026-09-23 there is nothing behind it.**

        The renderer is asked where it is and that is the answer. There is
        no remembered level to fall back to any more: the renderer's own
        memory is the real one - LMS keeps it per player, Spotify per
        device, a phone per device - and ours was a second, worse copy of
        it. Measured before deleting it: 12 acquisitions after §5 landed,
        12 answers, **0 fallbacks**.

        **A renderer that does not answer is left alone, deliberately.**
        Every one of them has an inbound path that will correct it within a
        second - bluealsa's PCM appearing, LMS's status push, Spotify's
        volume event - so the level self-corrects, and guessing at one
        meanwhile can only be wrong in a way nobody asked for.
        """
        if not await acquire_volume(renderer_id):
            logger.info(
                "volume: %s did not say where it is; leaving the level alone "
                "until it does",
                renderer_id,
            )

    # ADR-0034. Observes every level before it is published, so a change
    # from anywhere else ends mute in the same broadcast that shows it.
    mute = Mute(
        volume_bridge.write_hardware,
        lambda: state_store.state.volume.raw if state_store.state.volume else None,
    )

    #: ADR-0053. The panel's volume control is the active renderer's, so
    #: what the panel shows is the renderer's own number and what the panel
    #: sends goes to the renderer. `remote.percent()` is None when there is
    #: nothing to be a remote for, and then the hardware's own percentage is
    #: published exactly as before.
    #: ADR-0197 G5: the stage's engine, told the level for loudness once it
    #: exists (`EqEngine.set_level`).
    loudness_follows: dict = {"set": None}
    remote = RemoteVolume(
        get_active_renderer=lambda: supervisor.active,
        on_change=lambda: publish_volume(),
        # ADR-0054 §6: the hardware hears the panel at once rather than
        # after the trip through the renderer and back.
        on_level=lambda value, steps: asyncio.ensure_future(
            volume_bridge.write_hardware(renderer_value_to_hardware_raw(value, steps))
        ),
    )

    def _publish_cut(raw: int) -> None:
        """The dB the device cuts, for the meters (ADR-0057, ADR-0146 §3).
        Fixed cuts nothing, on every output - a USB DAC without a control
        of its own included, which writes no level to say so. **Loudness
        follows the same level** (ADR-0197 G5)."""
        publish_attenuation(hardware_max() if volume_fixed_output() else raw)
        if loudness_follows["set"] is not None:
            loudness_follows["set"](None if volume_fixed_output() else raw_to_db(raw))

    def publish_volume(raw: int | None = None) -> None:
        """One place builds the published level.

        `raw` is the hardware's, and `None` means "the same level as before,
        but something about how it should be *described* changed" - a
        renderer reported its own number, the active renderer changed, or
        the ceiling moved the scale.
        """
        if raw is None:
            volume = state_store.state.volume
            if volume is None:
                return
            raw = volume.raw
        else:
            # ADR-0146 §3: every level the panel is given, the meters are
            # given too - the start's, a change of output's, a change of
            # volume type's - not only the ones the mixer monitor sees.
            _publish_cut(raw)
        mute.observe(raw)
        state_store.set_volume_raw(raw, muted=mute.muted, percent=remote.percent())

    start_guard = StartGuard()
    #: **ADR-0193: the app's level at a takeover**, carried by a plugin's
    #: `acquire` or its first report before the takeover's volume step ran.
    app_levels = AppLevels()

    def _app_level(adapter) -> bool:
        caps = getattr(adapter, "capabilities", None)
        return bool(caps is not None and caps.volume_handed and caps.app_level)

    #: When this player's own level was last set from here (ADR-0166 D6).
    own_volume_sent = {"at": 0.0}

    def report_renderer_volume(renderer_id: str, value: int, steps: int) -> None:
        """**The one path from a renderer's number to the DAC** (ADR-0054 §3).

        Inbound only, and it must stay that way: `RemoteVolume.report` never
        sends, because 101 panel positions cannot name AVRCP's 128 values
        and closing that loop rebuilds Finding 045 §12's ratchet.

        Until 2026-09-23 there were three paths and three curves - Spotify's
        through `VolumeBridge`, LMS's and Bluetooth's through their dummy
        controls' declared dB, each derived by the renderer rather than by
        us. Now there is one, and the curve is
        `renderer_value_to_hardware_raw`.
        """
        # **ADR-0193: the app's level, before the takeover's volume step has
        # run** - kept for that step, which sets it in one go, not applied
        # here first at whatever it is.
        if app_levels.pending(renderer_id, time.monotonic()):
            app_levels.note(renderer_id, value, steps, time.monotonic())
            logger.info("volume: %s's app is at %s/%s; kept for its start", renderer_id, value, steps)
            return
        now = time.monotonic()
        reported = 100.0 * value / steps if steps > 0 else 0.0
        # **ADR-0194: for a moment after a renderer is handed its level,
        # nothing it reports moves the sound** (George, 2026-12-05: the level
        # playing leads, and the app is told). The phone's level arriving
        # from Spotify's servers after the takeover is not followed, higher
        # or lower, nor answered: `_close_hold` tells it once more when the
        # hold is over, if it ended a step away.
        if start_guard.quiet(renderer_id, now):
            start_guard.ignore(renderer_id, reported, now)
            logger.info("volume: %s reported %s/%s just after it was handed its level; the level playing stands",
                        renderer_id, value, steps)
            return
        # ADR-0194 C4: the phone rounding the level it was told to its own
        # steps (60 came back as 56 on sofapi) is not a person's hand.
        if start_guard.rounding(renderer_id, reported, now):
            logger.info("volume: %s reported %s/%s, its app's rounding of the level it was told; not followed",
                        renderer_id, value, steps)
            return
        # The starting volume holds for a moment (start_guard): the phone's
        # own slider arriving as it connects is not a request to go louder.
        held = start_guard.held(renderer_id, now)
        again = renderer_percent_to_value(held, steps) if held is not None else None
        if again is not None and value > again and supervisor.active == renderer_id:
            logger.info("volume: %s asked for %s/%s just after starting at %s; keeping the starting volume",
                        renderer_id, value, steps, again)
            # Through the renderer's own channel - its API, or for Bluetooth
            # the phone's level over AVRCP (ADR-0053) - which is the level
            # already playing, never the value it reported.
            asyncio.ensure_future(remote.send(held))
            start_guard.told(renderer_id, time.monotonic())
            return
        if (start_guard.untold(renderer_id) and supervisor.active == renderer_id
                and _app_level(adapters.get(renderer_id))):
            # ADR-0193 C2: the app's level, under the cap - where it starts.
            logger.info("volume: %s's app is at %s/%s; starting there", renderer_id, value, steps)
            start_guard.told(renderer_id, time.monotonic())
        # **Not while the outgoing renderer is being released** (review,
        # 2026-10-12): the incoming one's own reports reached the DAC before
        # the device was free, at the incoming level over the outgoing music.
        # Its level is set once the release is done (acquire_volume).
        if supervisor.releasing_for == renderer_id:
            logger.info("volume: %s reported %s/%s while the outgoing renderer is still being released; not applied",
                        renderer_id, value, steps)
            return
        remote.set_steps(renderer_id, steps)
        before = remote.percent() if supervisor.active == renderer_id else None
        remote.report(renderer_id, value)
        after = remote.percent() if supervisor.active == renderer_id else None
        # ADR-0166 D6: the source's own app moved the leader's level, not the
        # panel or the group's slider (whose echo can come back quantised).
        if (multiroom is not None and before is not None and after is not None and before != after
                and time.monotonic() - own_volume_sent["at"] > 2.0):
            multiroom.on_source_volume(before, after)
        raw = renderer_value_to_hardware_raw(value, steps)
        if supervisor.active != renderer_id:
            logger.debug(
                "volume: %s reported %s/%s while inactive, not applied",
                renderer_id, value, steps,
            )
            return
        logger.info(
            "volume: %s -> hardware (%s/%s -> %s/%s)", renderer_id, value, steps, raw, hardware_max()
        )
        asyncio.ensure_future(volume_bridge.write_hardware(raw))

    async def renderer_volume_moved(renderer_id: str) -> None:
        """A renderer's control moved; ask the renderer what it means.

        ADR-0054 §2: squeezelite's write to its dummy control is the fastest
        signal that LMS's volume changed (0.1 ms), but the value is
        squeezelite's curve of LMS's number, not the number. One RPC, ~13 ms,
        answers it; the status push that would also answer takes 525 ms.
        """
        adapter = adapters.get(renderer_id)
        getter = getattr(adapter, "get_volume", None)
        if getter is None:
            return
        value = await getter()
        if value is None:
            return
        report_renderer_volume(
            renderer_id, value, getattr(adapter, "VOLUME_STEPS", 100)
        )

    async def acquire_volume(renderer_id: str) -> bool:
        """ADR-0054 §5: a renderer is *asked* where it is when it takes the
        device, rather than having a remembered level written under it.

        George, 2026-09-23: *"when first connecting the volume was low even
        though on the phone it was at max... doesn't the bluetooth protocol
        pass along as well the volume upon connection so the phone and panel
        show the same thing?"* It does, and so do the other two - this is
        where we start listening to it. Returns False when the renderer has
        nothing to say, and the remembered level is used instead.
        """
        adapter = adapters.get(renderer_id)
        if adapter is not None and adapter.capabilities.volume_over_bluealsa:
            # The phone announced its level when it connected; bluealsa has
            # been holding it since (ADR-0054 §1).
            value, steps = bluetooth_volume.level, bluealsa_volume.STEPS
            if value is None:
                # **The phone's own level, arriving later, is not a request**
                # (George, guestpi, 2026-10-07: *"started lower and then as soon
                # as I increased the volume it went higher"* - the phone's first
                # report, 7 s in, was its remembered 56/127, far above what was
                # playing). Held like a starting volume: a first report above
                # the level playing is answered with that level.
                _hold_the_level_playing(renderer_id)
                return False
            logger.info("volume: bluetooth says it is at %s on acquisition", value)
            report_renderer_volume(renderer_id, value, steps)
            return True
        if adapter is not None and not getattr(adapter, "reports_real_volume", True):
            return await hand_level_to(renderer_id, adapter)
        getter = getattr(adapter, "get_volume", None)
        if getter is None:
            return False
        value = await getter()
        if getattr(adapter, "app_muted", False) is True:
            # ADR-0198 F8: muted in its own app, it takes the device muted.
            logger.info("volume: %s is muted in its app on acquisition", renderer_id)
            await set_mute(True)
            return True
        if value is None:
            return False
        logger.info("volume: %s says it is at %s on acquisition", renderer_id, value)
        report_renderer_volume(
            renderer_id, value, getattr(adapter, "VOLUME_STEPS", 100)
        )
        return True

    def _hold_the_level_playing(renderer_id: str, untold_max_s: float | None = None) -> None:
        """Arm the start guard at the level playing now, for a renderer that
        has not said where it is (start_guard)."""
        if volume_fixed_output():
            return
        volume = state_store.state.volume
        raw = mute.audible_raw(volume.raw if volume is not None else None)
        if raw is None:
            return
        start_guard.handed(renderer_id, hardware_raw_to_renderer_value(raw, 100), time.monotonic(),
                           told=False, untold_max_s=untold_max_s)

    async def hand_level_to(renderer_id: str, adapter) -> bool:
        """**ADR-0054 §5, amended 2026-09-26: the level already playing carries
        across.** For a renderer whose own answer is not a measurement -
        go-librespot under `external_volume` says 100 whatever the phone shows -
        the DAC's level goes to it instead, and the phone's slider follows.

        The DAC is not written: it is already there. What comes back is the
        renderer's echo of its new value, which lands within a rounding step of
        where the DAC already is. **Fixed output is left alone** - the DAC is at
        full scale there by design, and there is nothing to carry.

        **Amended 2026-09-28: Spotify starts no louder than `start_max`**, and
        since the same day neither does a plugin that declares `volume_handed`
        (George: *"60 is the max. If the previous renderer had less than 60 it
        stays to what the renderer had. If more than 60, then it comes down to
        60"*). Sources that keep their own volume can leave the DAC at
        full scale. Lowering is the one case where the DAC *is* written, and
        first: the acquisition's next step is `device_freed`, Spotify's retry,
        which must not start at the level being taken away.
        """
        if volume_fixed_output():
            app_levels.done(renderer_id)
            return False
        volume = state_store.state.volume
        raw = mute.audible_raw(volume.raw if volume is not None else None)
        if raw is None:
            app_levels.done(renderer_id)
            return False
        # Every renderer handed its level, not one named here (ADR-0054 §5,
        # amended again 2026-09-28): Spotify, and a plugin that declares
        # `volume_handed`.
        #
        # **The DAC comes down before the renderer is asked anything**
        # (2026-10-07, George on guestpi: *"Volume did start at 100% which
        # shouldn't have happened"*). Asking Spotify its scale first ran out of
        # the 2 s the supervisor allows while its session was still starting,
        # and the starting volume was never applied. Lowering is our own write;
        # the renderer is told when it answers - or, if it does not in time,
        # nothing it reports moves the sound until it is, and it is told when
        # the hold runs out (start_guard's quiet hold, ADR-0194).
        start_max = _number("start_max")
        if _app_level(adapter):
            return await _start_at_app_level(renderer_id, adapter, raw, start_max)
        cap_raw = (None if start_max is None
                   else renderer_value_to_hardware_raw(renderer_percent_to_value(start_max, 100), 100))
        lowered = cap_raw is not None and raw > cap_raw
        # **Held from the first moment** (ADR-0198 F3), lowered or not
        # (ADR-0193, the gap; ADR-0194 C1): before the DAC comes down and
        # before the renderer is asked its scale. A report in either was
        # followed, up to full scale, and a step cut off at 2 s held nothing.
        start_guard.handed(renderer_id, start_max if lowered else hardware_raw_to_renderer_value(raw, 100),
                           time.monotonic(), told=False, quiet=True)
        _close_hold_later(renderer_id)
        if lowered:
            logger.info("volume: %s starts no louder than %s%%; the DAC comes down first (%s -> %s of %s)",
                        renderer_id, int(start_max), raw, cap_raw, hardware_max())
            await volume_bridge.write_hardware(cap_raw)
            raw = cap_raw
        steps = await adapter.get_volume_steps()
        value = hardware_raw_to_renderer_value(raw, steps)
        if lowered:
            value = min(value, renderer_percent_to_value(start_max, steps))
        else:
            logger.info(
                "volume: %s cannot say where it is; handing it the level playing (%s/%s -> %s/%s)",
                renderer_id, raw, hardware_max(), value, steps,
            )
        remote.set_steps(renderer_id, steps)
        remote.report(renderer_id, value)
        await adapter.set_volume(value)
        start_guard.told(renderer_id, time.monotonic())
        return True

    #: ADR-0194 C3: one closing of the quiet hold per renderer.
    hold_closers: dict[str, asyncio.Future] = {}

    def _close_hold_later(renderer_id: str) -> None:
        old = hold_closers.pop(renderer_id, None)
        if old is not None:
            old.cancel()
        hold_closers[renderer_id] = asyncio.ensure_future(_close_hold(renderer_id))

    async def _close_hold(renderer_id: str) -> None:
        """**ADR-0194 C3: one tell when the hold is over.** A renderer whose
        last report in the hold was more than a phone step from the level
        playing is handed that level once more, so its app ends showing what
        plays: left showing another, the app's first touch would move the
        sound by the difference (2026-10-05: 100 shown while 60 played). A
        renderer never told in time is handed the level now."""
        if not await start_guard.wait_over(renderer_id):
            return
        closed = start_guard.finish(renderer_id, time.monotonic())
        hold_closers.pop(renderer_id, None)
        if closed is None or supervisor.active != renderer_id or volume_fixed_output():
            return
        _handed, last, told = closed
        volume = state_store.state.volume
        raw = mute.audible_raw(volume.raw if volume is not None else None)
        adapter = adapters.get(renderer_id)
        if raw is None or adapter is None:
            return
        playing = hardware_raw_to_renderer_value(raw, 100)
        if told and (last is None or abs(last - playing) <= STEP_POINTS):
            return
        try:
            steps = await adapter.get_volume_steps()
            value = hardware_raw_to_renderer_value(raw, steps)
            logger.info("volume: %s's app ended %s while %s%% plays; told the level playing once more (%s/%s)",
                        renderer_id, "untold" if not told else f"at {last:.0f}%", playing, value, steps)
            remote.set_steps(renderer_id, steps)
            remote.report(renderer_id, value)
            # Before it is sent: its echo came back 75 ms later on sofapi
            # (2026-12-06), before a `retold` after the send.
            start_guard.retold(renderer_id, playing, time.monotonic())
            await adapter.set_volume(value)
        except Exception as exc:  # noqa: BLE001 - the level is on the DAC already
            logger.warning("volume: %s did not take its level: %s", renderer_id, exc)

    async def _start_at_app_level(renderer_id: str, adapter, raw: int, start_max: float | None) -> bool:
        """**ADR-0193: a source starts at its app's level, no louder than
        `start_max`** (George, 2026-12-04: the phone at 80 comes down to 60, at
        50 it stays at 50; the level playing before no longer counts).

        Known at the takeover (C1): the DAC goes there in one step, up or
        down, and the cap is handed back only when the app was above it. Not
        yet known (C2): never louder than the cap meanwhile, and the
        renderer's first report within `APP_LEVEL_WAIT_S` is the app's level
        (`report_renderer_volume`); none, and the level playing is handed, as
        before. Either way a level above the cap is answered for `HOLD_S` (C3).
        """
        cap = 100.0 if start_max is None else float(start_max)
        # ADR-0198 F3: held to the cap from here, should the step be cut off
        # while the steps are asked (its reports are kept until then).
        start_guard.handed(renderer_id, cap, time.monotonic(), told=False)
        steps = await adapter.get_volume_steps()
        # From here its reports are applied: a level that came while the
        # steps were asked is in `app_levels` already.
        app_levels.done(renderer_id)
        remote.set_steps(renderer_id, steps)
        app = app_levels.take(renderer_id, time.monotonic())
        if app is not None:
            value, app_steps = app
            start, above = app_start_value(value, app_steps, cap, steps)
            start_raw = renderer_value_to_hardware_raw(start, steps)
            logger.info("volume: %s starts at its app's level, %s/%s%s (%s -> %s of %s)",
                        renderer_id, value, app_steps,
                        f", no louder than {cap:.0f}%" if above else "", raw, start_raw, hardware_max())
            # Before the write (ADR-0198 F3): a report during it is held too.
            start_guard.handed(renderer_id, cap, time.monotonic())
            await volume_bridge.write_hardware(start_raw)
            remote.report(renderer_id, start)
            if above:
                await adapter.set_volume(start)
                start_guard.told(renderer_id, time.monotonic())
            return True
        cap_raw = renderer_value_to_hardware_raw(renderer_percent_to_value(cap, 100), 100)
        # Before the write (ADR-0198 F3), as above.
        start_guard.handed(renderer_id, cap, time.monotonic(), told=False, untold_max_s=APP_LEVEL_WAIT_S)
        if raw > cap_raw:
            logger.info("volume: %s starts no louder than %.0f%% until its app says its level; "
                        "the DAC comes down first (%s -> %s of %s)",
                        renderer_id, cap, raw, cap_raw, hardware_max())
            await volume_bridge.write_hardware(cap_raw)
            raw = cap_raw
        else:
            logger.info("volume: %s waits up to %.0f s for its app's level, at %s of %s meanwhile",
                        renderer_id, APP_LEVEL_WAIT_S, raw, hardware_max())
        remote.report(renderer_id, hardware_raw_to_renderer_value(raw, steps))
        asyncio.ensure_future(_hand_if_app_silent(renderer_id, adapter, steps))
        return True

    async def _hand_if_app_silent(renderer_id: str, adapter, steps: int) -> None:
        """ADR-0193 C2: the app said nothing in time - the level playing
        (already no louder than the cap) is handed, as before ADR-0193."""
        await asyncio.sleep(APP_LEVEL_WAIT_S)
        if supervisor.active != renderer_id or not start_guard.untold(renderer_id):
            return
        volume = state_store.state.volume
        raw = mute.audible_raw(volume.raw if volume is not None else None)
        if raw is None:
            return
        value = hardware_raw_to_renderer_value(raw, steps)
        logger.info("volume: %s's app said nothing in %.0f s; handing it the level playing (%s/%s)",
                    renderer_id, APP_LEVEL_WAIT_S, value, steps)
        remote.report(renderer_id, value)
        try:
            await adapter.set_volume(value)
        except Exception as exc:  # noqa: BLE001 - the level is on the DAC already
            logger.warning("volume: %s did not take its level: %s", renderer_id, exc)
        start_guard.told(renderer_id, time.monotonic())

    # ADR-0052 §3, amended: the ceiling is the top of every scale, so the
    # row has to be readable from inside `volume.py`'s pure mapping
    # functions - a reader rather than a value, resolved per map.
    set_ceiling_reader(lambda: _number("max_ceiling"))
    # ADR-0022's inventory, wired 2026-09-23: which of the two curves maps
    # the slider's travel onto loudness (ADR-0054 §3).
    set_curve_reader(lambda: settings.value("travel_curve"))
    # ADR-0046. `output_mode` is what the *user* has chosen; `_fixed_now`
    # is what is in force, which lags it while something is playing.
    # ADR-0127: an output with no volume control no longer forces fixed
    # output - Software takes Hardware's place there - so Fixed is only
    # ever the user's choice.
    fixed_wanted = {"value": volume_mode(settings_store.get(VOLUME_KEY), card_output) == FIXED
                    and not standing_in}
    #: Whether the software stage is in the chain now (ADR-0124).
    software_on = {"value": bool(chosen_output is not None and chosen_output.software)}
    #: What the last switch of output put in force, as `_output_now` gives it:
    #: set by `_switch_output` itself, so the stand-in watcher measures a port
    #: going or coming back against it and never takes the user's own change
    #: of output for one (Finding 125 #10, 2026-10-14).
    output_seen = {"value": None}
    fixed_now = {"value": False}
    #: ADR-0165: muted with Fixed volume, where the output has a control.
    fixed_muted = {"value": False}
    set_fixed_output_reader(lambda: fixed_now["value"])
    # ADR-0137: the plugins are told when Fixed changes. Made further down; a
    # change before it exists reaches each plugin as it connects instead.
    plugin_server = None

    #: The level before Fixed, to come back to (`level_after_fixed`).
    before_fixed: dict[str, int | None] = {"raw": None}

    def _carry_levels(old) -> None:
        """**Every level kept as a raw, onto the scale now in force** (code
        review, 2026-10-12). A change of output or of volume type changes
        what a raw number means, and the published level, Mute's and the one
        before Fixed were replayed on the new scale as they were: muted in
        Software at -20 dB, switched to Hardware and unmuted, the DAC2 HD was
        written its top; a switch from the DAC to the jack read the DAC's
        -20 dB as the jack's full scale, and the restart guard held nothing.
        Called straight after `use_scale`, before anything can read them."""
        new = current_scale()
        if new == old:
            return
        volume_bridge.forget_position()
        mute.carry(old, new)
        before_fixed["raw"] = carry_raw(before_fixed["raw"], old, new)
        volume = state_store.state.volume
        if volume is not None:
            publish_volume(carry_raw(volume.raw, old, new))

    def _fixed_mute_offered() -> bool:
        """ADR-0165 §2: Fixed, and an output with a control of its own to
        silence - not one Fixed has nothing to write to."""
        if not fixed_now["value"]:
            return False
        output = outputs.in_force(settings.value("output_device"))[0]
        return output is None or output.control is not None

    def publish_fixed_mute() -> None:
        """`fixed_mute` in `/state` (ADR-0165 §3): `None` where there is no
        such mute, which also ends one that was."""
        if not _fixed_mute_offered():
            fixed_muted["value"] = False
            state_store.set_fixed_mute(None)
        else:
            state_store.set_fixed_mute(fixed_muted["value"])

    async def _apply_output_mode(force: bool = False) -> None:
        """Put the chosen mode into force, if now is a legal moment.

        **ADR-0018 requires the change to apply on the next track or after
        stop, and ADR-0046 keeps that**: switching to fixed output while
        music is playing would take the level to full scale mid-track, into
        an amplifier set for whatever it was hearing a second earlier.
        That is the loudest mistake this device can make, so it waits.
        """
        wanted = fixed_wanted["value"]
        if wanted == fixed_now["value"]:
            return
        # `force`: the change of volume type has just stopped playback
        # itself (ADR-0046 amended 2026-10-11); the state may not say so yet.
        if not force and state_store.state.metadata.transport == "playing":
            logger.info(
                "output: %s is chosen but something is playing; it applies after stop",
                "fixed" if wanted else "variable",
            )
            return
        fixed_now["value"] = wanted
        if wanted:
            # Kept to come back to (`level_after_fixed`): set_fixed_output
            # clears the published level.
            volume = state_store.state.volume
            before_fixed["raw"] = mute.audible_raw(volume.raw if volume is not None else None)
            # ADR-0165 §5: a change of volume type ends mute, Variable's too.
            mute.observe(hardware_max())
        # And Fixed's: from muted to Variable, the DAC goes from silence to
        # Variable's level, straight to it (`write_fixed` left no position
        # for a ramp to start from).
        fixed_muted["value"] = False
        state_store.set_fixed_output(wanted)
        publish_fixed_mute()
        if plugin_server is not None:
            plugin_server.tell_output(wanted)
        if wanted:
            # Nothing is attenuating, so the one level the DAC may hold is
            # full scale. Written directly: `write_hardware` now refuses
            # every write in this mode, including this one.
            # **An output with no control of its own has nothing to set**
            # (George, 2026-10-12, a USB DAC): Fixed takes the software stage
            # out of the chain, so it already plays at full scale. Writing
            # anyway went to the HAT's control name, which the card does not
            # have, and logged a warning for it.
            fixed_on = outputs.in_force(settings.value("output_device"))[0]
            if fixed_on is not None and fixed_on.control is None:
                logger.info("output: fixed - %s has no control of its own; nothing attenuates", fixed_on.label)
                # Nothing is written, so nothing would tell the meters: the
                # last cut stayed in force in Fixed (ADR-0146 §3).
                publish_attenuation(hardware_max())
                return
            logger.info("output: fixed - DAC to full scale, the panel can no longer lower it")
            # **The control in use now**, not the one the daemon started
            # with (code review, 2026-10-12): after a change of output, or
            # from a start in Software, that was another card's control or
            # the software stage, and Fixed played at the old attenuation.
            await set_raw(volume_bridge.mixer_name, hardware_max())
        else:
            logger.info("output: variable - the device attenuates again")
            # The level to come back to, never an app's recorded level: in
            # Fixed it played at full scale whatever its app said (a paused
            # Spotify at 100 put the jack standing in at 0 dB, ADR-0198 F4).
            raw = level_after_fixed(before_fixed["raw"], _number("start_max"))
            if raw is not None:
                logger.info("output: the DAC comes down from full scale to %s of %s", raw, hardware_max())
                await volume_bridge.write_hardware(raw)
                return
            _reapply_level()

    def _restrict_output_mode(output) -> None:
        """Grey `Hardware` out on an output that cannot attenuate; the row
        then shows Software, the next option (ADR-0127 §2).

        ADR-0055 §5. The row still opens and still draws both options -
        George: *"I wouldn't hide this time as settings is different than
        the now playing screen when it comes to capabilities"* - and the
        one that cannot be had says why.
        """
        if output is not None and output.control is None:
            # ADR-0155 decision 3: Fixed in its place on an output feeding a
            # device with its own volume (the tested optical adapter).
            settings.restrict(
                "output_mode",
                {HARDWARE: f"{output.label} has no volume control of its own."},
                instead=FIXED if output.fixed_by_default else None,
            )
        else:
            settings.restrict("output_mode", {})

    def _restrict_for_chosen_output() -> None:
        """**The Volume row's limits follow the output at once**, before the
        switch itself runs: setup writes the volume type straight after the
        output (George, 2026-10-18), and it must be judged against the
        output chosen, not the one before it."""
        try:
            _restrict_output_mode(outputs.in_force(settings.value("output_device"))[0])
        except Exception as exc:  # noqa: BLE001 - the switch restricts it again
            logger.warning("output: volume limits not updated yet: %s", exc)

    async def _switch_output() -> None:
        """Put the chosen output into `output.conf` and reopen everything.

        **ADR-0055 §2, George: a switch may interrupt playback.** ALSA reads
        this file when a PCM is *opened*, so a renderer already playing
        would carry on to the old card indefinitely; restarting them is
        what makes the change mean something.

        **This daemon is not restarted.** The chosen card brings its own
        volume control name - `DAC` here, `PCM` on the headphone jack, none
        at all on HDMI - and that name is set in place
        (`VolumeBridge.set_mixer_name`); the mixer handles open on the old
        card and libasound's cached configuration are freed
        (`forget_mixers`), so the next write opens the new card's.
        """
        stored = settings.value("output_device")
        base, standing = outputs.in_force(stored)
        # Before the first await: a switch under way is already seen, so the
        # stand-in watcher does not switch a second time (Finding 125 #10).
        output_seen["value"] = (stored, base.card if base else None, standing)
        # The row restricted for this output first: what is in force on it
        # (ADR-0127 §2) decides whether the software stage is in the chain.
        _restrict_output_mode(base)
        chosen = _with_software(base)
        if chosen is None:
            logger.error("outputs: nothing to switch to")
            return
        software_on["value"] = chosen.software

        # **What the user sees changes now, before the slow part** (George:
        # *"Changing the output is slow at changing the volume output type.
        # It should be nearly instant."*). None of it needs the sound card:
        # the greyed option and the visualiser button are consequences of
        # *which output was chosen*, which is already known. The volume type
        # itself - Fixed's padlock - is put in force below, once the new card
        # is the one written (ADR-0198 F2).
        alsa.set_card(chosen.card)
        old_scale = current_scale()
        use_scale(chosen.scale)
        volume_bridge.set_mixer_name(chosen.control or config.mixer_name)
        # Before the volume type is put in force below, whose Fixed takes
        # the level to come back to from the published one.
        _carry_levels(old_scale)
        # The monitor watches one card and was spawned for the old one; its
        # own loop restarts it, so ending it is enough to move it.
        volume_bridge.restart_monitor()
        # ADR-0162: with the equaliser on the meter sits over the loopback,
        # which every output's chain can carry.
        meters_chain["ok"] = (chosen.software or outputs.eq_in_path(chosen.card)
                              or outputs.needs_plug(chosen.card) is not True)
        _publish_meters()
        state_store.bump_settings_revision()

        # Long enough for the settings write to have been answered.
        await asyncio.sleep(0.5)
        # **Stopped before the file is written, not after.** The config is
        # rewritten under whoever holds the old card otherwise - and worse,
        # `needs_plug` has to *open* the new card to ask what it takes, so
        # a renderer still holding it makes the question unanswerable. That
        # is how HDMI was written back with no conversion layer at all on
        # 2026-09-23: the card was busy, the query returned nothing, and
        # nothing was taken for "needs nothing".
        #
        # **Whoever plays is stopped first** (George, 2026-10-12, answer 12:
        # "Yes"), as a change of volume type does (ADR-0046 amended
        # 2026-10-11): nobody holds the device, so nothing resumes onto the
        # new output by itself, and whoever plays next is a new takeover with
        # its Starting volume. Called from a change of volume type, it has
        # stopped them already and this finds nobody.
        stopped = await supervisor.stop_active()
        if stopped:
            logger.info("outputs: %s stopped for the change of output", stopped)
        logger.info("outputs: stopping the renderers to switch to %s", chosen.label)
        # ADR-0166: the group's client too - it holds the card in a group.
        if multiroom is not None:
            await multiroom.snap.listen(None)
        stop = await asyncio.create_subprocess_exec(
            "systemctl", "stop", *RENDERER_UNITS, *_plugin_renderer_units(),
        )
        await stop.wait()
        # **The new output's volume type is put in force here** (ADR-0198
        # F2), forced: nothing of ours plays now and the next write reaches
        # the new card. It waited for a stop that, on a group member showing
        # the leader's "playing", never came - and before that, Fixed's full
        # scale went through `output` to the old card.
        wanted = _fixed_wanted()
        outputs.write(chosen, tuning=_tuning(), fixed=wanted)
        # The mixer handles open on the old card are let go of: the next
        # write opens the new one's - before the equaliser follows, whose
        # give-back writes the new card's control (ADR-0162 D3 as amended).
        await forget_mixers()
        if fixed_now["value"] and not wanted:
            # ADR-0198 F1, F2, F4: an output that is not Fixed after one that
            # was starts no louder than the Starting volume.
            before_fixed["raw"] = level_after_fixed(before_fixed["raw"], _number("start_max"), capped=True)
        fixed_wanted["value"] = wanted
        await _apply_output_mode(force=True)
        await _equaliser_follows(chosen)
        # ADR-0124: **the software level in place before anything can play**
        # - on every change of output, not only when the row is switched on
        # (George, 2026-10-07: on HDMI the volume stayed the same throughout).
        if chosen.software:
            await _start_software_volume(outputs.in_force(settings.value("output_device"))[0], settings_store)
            raw = await get_raw(outputs.SOFTVOL_CONTROL)
            if raw is not None:
                # Through `publish_volume`, which keeps the mute it shows.
                publish_volume(raw)
        elif fixed_now["value"]:
            # Fixed carries to the new card as full scale: `_apply_output_mode`
            # writes it only on a change of mode, and the new card's control
            # was left at whatever it held (code review, 2026-10-12).
            await set_raw(volume_bridge.mixer_name, hardware_max())
        elif state_store.state.volume is not None:
            # **The level shown is the level the new card plays at** (code
            # review, 2026-10-12): its control was left at whatever it held -
            # the jack's own 0 dB, say - under a panel showing another level.
            await volume_bridge.write_hardware(state_store.state.volume.raw)
        # ADR-0165 §5: a change of output ends mute with Fixed volume, and
        # the new card may have no control to offer it on.
        fixed_muted["value"] = False
        publish_fixed_mute()
        # **This daemon is not restarted any more.** It was, to pick up the
        # new card's control name; that name is now settable in place
        # (`VolumeBridge.set_mixer_name`), and the restart was most of what
        # made the switch feel slow - the panel lost its websocket and
        # everything with it.
        # **A renderer restarted under the source playing says nothing true
        # about the volume** (George, guestpi, 2026-10-07: Spotify jumped to
        # full level 12 s after Volume went from Hardware to Software -
        # go-librespot's first report after its restart was 100). The source
        # keeps the device across the restart, so no takeover arms the start
        # guard; this does, for as long as a phone takes to reconnect. (Since
        # 2026-10-12 the source is stopped first, so this is only for one that
        # took the device in the meantime.)
        if supervisor.active is not None:
            _hold_the_level_playing(supervisor.active, untold_max_s=RESTART_HOLD_S)
        logger.info("outputs: starting the renderers again for %s", chosen.label)
        await _restart_renderers()
        if multiroom is not None:
            await multiroom.relisten()

    async def _change_output() -> None:
        """The output row (ADR-0055): under the lock a change of volume type
        takes, as both stop playback, rewrite the output and restart the
        renderers - one after the other, never interleaved."""
        async with volume_change:
            await _switch_output()

    async def _restart_renderers(wait: bool = False, keep: frozenset[str] = frozenset()) -> None:
        """**The renderers whose source is on, and only those** (ADR-0077).

        A plain `systemctl restart` of all three starts a unit that is stopped
        and disabled, so a change of output, of volume type or of the
        visualiser's tuning brought a switched-off source back until the next
        boot - with no adapter watching it, so outside arbitration and the
        volume chain: go-librespot offered to phones under a switch saying
        off, or squeezelite with no server finding one on the network by
        itself (code review, 2026-10-12)."""
        units = [adapters[rid].unit_name for rid in RENDERER_ROWS
                 if renderer_enabled(rid) and rid not in CORE_STARTED
                 and adapters[rid].unit_name not in keep]
        # ADR-0180: the radio's unit is started for a station, so it is not
        # restarted with the rest - a stopped one would start with nothing to
        # play. A station that was playing is loaded again.
        reopens = [adapters[rid].reopen() for rid in CORE_STARTED
                   if rid in adapters and renderer_enabled(rid) and adapters[rid].unit_name not in keep]
        # A renderer plugin's unit by its own switch, which is its unit's
        # enabled state (ADR-0086).
        plugin_restarts = [restart_if_enabled(unit) for unit in _plugin_renderer_units() if unit not in keep]
        if units:
            restart = await asyncio.create_subprocess_exec("systemctl", "restart", *units)
            if wait:
                await restart.wait()
        if plugin_restarts:
            if wait:
                await asyncio.gather(*plugin_restarts)
            else:
                for restart_plugin in plugin_restarts:
                    asyncio.ensure_future(restart_plugin)
        for reopen in reopens:
            if wait:
                await reopen
            else:
                asyncio.ensure_future(reopen)

    def _plugin_renderer_units() -> list[str]:
        """**A renderer plugin plays through `output` as the built-ins do**, and
        has to reopen it as they do (code review, 2026-10-12). Only the three
        built-ins were stopped and restarted, so on a change of output Plexamp
        went on playing to the old card while the volume and arbitration had
        moved to the new one; and holding the card, it made `outputs.write`
        unable to ask what the card needs (LESSONS case 21)."""
        return [p.unit for p in installed_plugins
                if p.kind == "renderer" and not p.built_in and p.unit]

    def _tuning() -> outputs.Tuning:
        """ADR-0058's two peppyalsa numbers: since ADR-0195 neither is a
        setting nor reaches `output.conf` (Glass has ballistics of its own);
        the defaults, so the writers' calls stay as they are."""
        return outputs.Tuning()

    def _with_software(output):
        """ADR-0124: the output as the software stage will play it, when the
        row is on."""
        if output is not None and settings.value(VOLUME_KEY) == SOFTWARE:
            return outputs.with_software_volume(output)
        return output

    async def _set_software_volume(on=None) -> None:
        """ADR-0124: switched on or off. **The level the listener hears
        carries across** - on, it becomes the software level; off, the card's
        own control is given it back before anything restarts, so neither
        way starts at full level. Then the output is put in place again,
        as a change of output is."""
        volume = state_store.state.volume
        db = volume.db if volume is not None else None
        if on and db is None and fixed_now["value"]:
            # **From Fixed, the level to come back to** - the one before
            # Fixed, or the Starting volume (`level_after_fixed`), as leaving
            # Fixed for Hardware gives. Nothing is published in Fixed, and with
            # no software level stored `_start_software_volume` read the card,
            # which Fixed holds at full scale: the software stage came up at
            # 0 dB (code review, 2026-10-12).
            raw = level_after_fixed(before_fixed["raw"], _number("start_max"))
            db = raw_to_db(raw) if raw is not None else SOFTWARE_LEVEL_FIRST_DB
        # The card as it is now - not as it was at start-up: the output may
        # have changed since.
        base = outputs.in_force(settings.value("output_device"))[0]
        if db is not None:
            if on:
                settings_store.set(SOFTWARE_LEVEL_KEY, db)
            elif volume is not None and base is not None and base.control and base.scale:
                # `carry_raw`, so a muted level goes over as silence.
                await set_raw(base.control, carry_raw(volume.raw, current_scale(), base.scale),
                              scale=base.scale)
        logger.info("volume: software volume %s at %s dB", "on" if on else "off", db)
        # The output is put in place again; switched on, `_switch_output`
        # makes the software control at the carried level before the
        # renderers reopen.
        await _switch_output()
        if not on and base is not None and base.control:
            raw = await get_raw(base.control)
            if raw is not None:
                publish_volume(raw)

    async def _rewrite_output_conf(reason: str, wait: bool = False) -> None:
        """Put the current output and tuning in `output.conf` and reopen.

        **The renderers stop first.** Not for politeness: `outputs.write`
        has to *open* the card to ask whether it needs a conversion layer,
        and a card someone is holding answers nothing (LESSONS case 21).
        They restart afterwards, which is also what makes the new file
        mean anything - ALSA reads it when a PCM is opened.
        """
        chosen = _with_software(outputs.in_force(settings.value("output_device"))[0])
        if chosen is None:
            logger.error("outputs: nothing to write the tuning to")
            return
        logger.info("outputs: stopping the renderers - %s", reason)
        if multiroom is not None:
            await multiroom.snap.listen(None)
        stop = await asyncio.create_subprocess_exec(
            "systemctl", "stop", *RENDERER_UNITS, *_plugin_renderer_units(),
        )
        await stop.wait()
        outputs.write(chosen, tuning=_tuning(), fixed=fixed_wanted["value"])
        await _equaliser_follows(chosen)
        await _restart_renderers(wait=wait)
        if multiroom is not None:
            await multiroom.relisten()

    async def _equaliser_follows(chosen) -> None:
        """**ADR-0162: the equaliser follows a rewritten chain** - after the
        file, before the renderers: arbitration asks the loopback while it
        is in the path, and CamillaDSP starts again to read the file."""
        _watch_renderers_cards(chosen.card)
        if equaliser is not None:
            await equaliser.sync(restart=True)

    def _apply_meter_smoothing(value=None) -> None:
        """`meter_smoothing` lives in the engine file the visualiser's host
        reads at start (Glass's `smooth.buffer.size`, ADR-0195) - so this
        restarts the visualiser, and only when the file actually changed."""
        window = int(value if value is not None else (settings.value("meter_smoothing") or 240))
        if not set_meter_smoothing(window, Path(config.meter_consumer_config)):
            return

        async def restart() -> None:
            await asyncio.create_subprocess_exec(
                "systemctl", "restart", "gexis-peppy.service"
            )

        asyncio.ensure_future(restart())

    def _start_sweep(kind: str) -> None:
        """ADR-0059. Refused rather than queued while the other one runs."""
        if not sweep.start(kind):
            logger.info("sweep: %s not started", kind)
        state_store.bump_settings_revision()

    def _fixed_wanted() -> bool:
        """Fixed, as chosen - except on an output standing in for the chosen
        one: the jack for an HDMI output (ADR-0141 D5, George, 2026-10-12),
        or another for a USB DAC that is not there (ADR-0198 F1). Fixed there
        would be full level into whatever is plugged in, headphones included,
        so it plays on its own control from the level to come back to, the
        Starting volume's. The stored choice stays Fixed for when it is back."""
        return (settings.value(VOLUME_KEY) == FIXED
                and not outputs.in_force(settings.value("output_device"))[1])

    volume_change = asyncio.Lock()

    async def _change_volume_type() -> None:
        """**Every change of volume type stops playback and reopens the
        renderers** (ADR-0046 amended 2026-10-11, George: *"enforce a renderer
        disconnect like it is between software and hardware"*). Fixed had
        waited for a pause and, measured on sofapi, only took hold when a
        renderer reconnected.

        Whoever plays is stopped first and nobody holds the device, so the
        source that comes back is a new takeover: its *Starting volume* is
        applied (George: Spotify came back at 100, the level it had when the
        switch stopped it). Then the new type is put in force - the software
        stage in or out with the level carried (ADR-0124), full scale for
        Fixed - and the renderers reopen on it."""
        async with volume_change:
            stopped = await supervisor.stop_active()
            if stopped:
                logger.info("volume: %s stopped for the change of volume type", stopped)
            fixed_wanted["value"] = _fixed_wanted()
            software = settings.value(VOLUME_KEY) == SOFTWARE
            if software != software_on["value"]:
                # Rewrites the output and restarts the renderers itself.
                await _set_software_volume(software)
                await _apply_output_mode(force=True)
                return
            await _apply_output_mode(force=True)
            # ADR-0144: Fixed or not decides native DSD - Squeezelite's
            # options and its chain - so the output is written again, which
            # stops and restarts the renderers.
            await _rewrite_output_conf("the volume type changed", wait=True)

    def _choose_volume(value=None) -> None:
        """ADR-0127: the Volume row - Hardware, Software or Fixed."""
        asyncio.ensure_future(_change_volume_type())

    def _stage_option(key: str, value) -> None:
        """**Balance, Loudness or Crossfeed set from Settings** (ADR-0197 C5):
        kept for the output in use in the equaliser's state, so the plain
        key the row was written under goes again and the row reads the
        output's own."""
        settings_store.delete(key)
        if equaliser is None:
            return

        async def apply() -> None:
            try:
                await equaliser.set_option(key, value)
            except EqualiserError as exc:
                logger.warning("equaliser: %s not set: %s", key, exc)
        asyncio.ensure_future(apply())

    def _balance_note() -> str:
        output = outputs.in_force(settings.value("output_device"))[0]
        where = f"For {output.label}. " if output is not None else ""
        return where + _room_level_note(output) + "The side it leans away from is turned down; the centre changes nothing."

    def _room_level_note(output) -> str:
        if output is None:
            return ""
        return room_correction.level_note(
            room_correction.Room.from_settings(settings_store.get(room_correction.KEY)).stage(output.card))

    def _equaliser_republish() -> None:
        """The equaliser's note says up to where on the slider its headroom is
        made up (ADR-0162 D3 as amended), which the ceiling and the curve
        move; so do the dB where loudness starts (ADR-0197 G8), so the stage
        follows too (`sync` publishes)."""
        if equaliser is not None:
            asyncio.ensure_future(equaliser.sync())

    def _reapply_level() -> None:
        """Put the level back where the *position* now says it belongs.

        Both `max_ceiling` and the volume curve change what a position
        means without anybody touching the volume, so the hardware has to
        be re-derived from the position rather than left where it is -
        otherwise a ceiling that came down leaves the device too loud, and
        a curve change leaves the slider pointing at the wrong level.

        Through the bridge, so it ramps rather than drops, and so the panel
        is republished: the number may not have moved but what it describes
        has.
        """
        level = remote.level()
        if mute.muted:
            # ADR-0198 F5: a mute stays; unmuting brings back the level the
            # position now gives.
            if level is not None:
                mute.keep(renderer_value_to_hardware_raw(*level))
            return
        if level is not None:
            value, steps = level
            raw = renderer_value_to_hardware_raw(value, steps)
        else:
            volume = state_store.state.volume
            if volume is None:
                return
            raw = slider_percent_to_raw(volume.percent)
        asyncio.ensure_future(volume_bridge.write_hardware(raw))

    async def _reclaim_lms() -> None:
        """**Take the device back for LMS when a session ends** (ADR-0022's
        `reclaim_lms`, wired 2026-09-25).

        **Off by design and opt-in by row.** ADR-0027 declines to do this:
        nothing is restored because nothing was stored, and the reclaims
        that were measured were spurious - a Spotify session ending because
        the phone locked would drag LMS back on. Somebody who wants it can
        have it; nobody gets it by accident.
        """
        lms_adapter = adapters.get("lms")
        if lms_adapter is None or not hasattr(lms_adapter, "activate"):
            return
        # ADR-0077: nothing reclaims the device for a source that is off.
        if not renderer_enabled("lms"):
            return
        try:
            await lms_adapter.activate()
            logger.info("reclaim: LMS taken back after the session ended")
        except Exception as exc:
            # Whoever released the device has already released it; failing
            # to take it back is not that renderer's problem.
            logger.warning("reclaim: could not take the device back for LMS: %s", exc)

    def on_active_change(renderer_id: str | None) -> None:
        state_store.set_active(renderer_id)
        # ADR-0156 as amended 2026-12-29: another source takes the dashboard down.
        if dashboard is not None:
            dashboard.source_changed(renderer_id)
        # ADR-0193: until its takeover's volume step runs, a renderer that
        # reports its app's level has that level kept, not applied.
        app_levels.took(renderer_id if (renderer_id is not None
                                        and _app_level(adapters.get(renderer_id))
                                        and not volume_fixed_output()) else None,
                        time.monotonic())
        # ADR-0166 D4: a source started on a member leads the group.
        if multiroom is not None:
            multiroom.on_local_active(renderer_id)
        # ADR-0053: the number on the panel belongs to whoever holds the
        # device, so a takeover changes what it means - from one renderer's
        # scale to another's, or to the hardware's own with nobody active.
        publish_volume()

    def on_session_end(renderer_id: str) -> None:
        # ADR-0198 F9: only another source's session ending, never Lyrion's own
        # power-off; the core's own stops (output, volume type) never get here.
        if renderer_id != "lms" and settings.value("reclaim_lms"):
            asyncio.ensure_future(_reclaim_lms())

    # ADR-0054 §1. Constructed before the supervisor because
    # `restore_volume` reaches it through `acquire_volume`; its own watch is
    # started with the rest of the long-running tasks below.
    bluetooth_volume = BluealsaVolume(
        on_value=lambda level, steps: report_renderer_volume("bluetooth", level, steps)
    )
    # ADR-0198 F6: with two phones, the level follows the one playing.
    bluetooth.on_playing(bluetooth_volume.playing)

    #: The updater's states from *Stop playback* on (core/updater/gexis-update).
    UPDATE_FROZEN = frozenset({"stopping", "installing", "restarting", "checking-device", "going-back"})

    def _installing() -> str | None:
        update = state_store.state.update or {}
        if update.get("active") and update.get("state") in UPDATE_FROZEN:
            return "an update is installing"
        return None

    supervisor = Supervisor(
        adapters,
        # By unit, which the supervisor keeps after a renderer is forgotten:
        # a plugin killed on release disconnects while this is still being
        # asked (Finding 096).
        device_busy=lambda renderer_id: (
            (unit := supervisor.unit_of(renderer_id)) is not None and alsa.device_held_by(unit)
        ),
        restore_volume=restore_volume,
        on_active_change=lambda renderer_id: on_active_change(renderer_id),
        on_session_end=on_session_end,
        on_handoff_change=state_store.set_handoff,
        # ADR-0077: a source that is switched off does not take the device,
        # whatever fired - an event from an instance that had not died yet,
        # `activate` from a phone, the reclaim above.
        enabled=lambda renderer_id: renderer_enabled(renderer_id),
        # ADR-0105 §4 step 4 (built 2026-10-07): from the moment the updater
        # stops playback until it is done, nothing takes the device.
        # ADR-0175: nor while the room is measured.
        frozen=lambda: _installing() or (room.frozen() if room is not None else None),
    )

    # ADR-0053's three channels. A renderer with a `set_volume` is driven
    # through it; Bluetooth has no API of its own and is driven through
    # bluealsa's D-Bus `Volume` property (ADR-0054 §1), which bluealsa
    # carries to the phone over AVRCP; a renderer with neither would still
    # show its number and keep the panel's own slider.
    for renderer_id, adapter in adapters.items():
        capabilities = adapter.capabilities
        if hasattr(adapter, "set_volume"):
            remote.register(
                renderer_id,
                steps=getattr(adapter, "VOLUME_STEPS", 100),
                send=adapter.set_volume,
            )
        elif capabilities.volume_over_bluealsa:
            # ADR-0054 §1. Not the mixer: `--volume=mixer` made a loop that
            # was measured wrong one time in three, and pushed a stale mixer
            # value at the phone whenever a stream started (Finding 047 §2).
            remote.register(
                renderer_id, steps=bluealsa_volume.STEPS, send=bluetooth_volume.set
            )
        if (
            hasattr(adapter, "on_volume_change")
            and capabilities.volume_mechanism is not VolumeMechanism.SOFTWARE_API
        ):
            # A SOFTWARE_API renderer's reports already reach
            # `report_renderer_volume` through VolumeBridge, which holds
            # this same callback and would be unsubscribed by a second
            # registration - `on_volume_change` keeps one, not a list.
            adapter.on_volume_change(
                lambda value, steps, rid=renderer_id: report_renderer_volume(
                    rid, value, steps
                )
            )
        if hasattr(adapter, "on_mute_change"):
            adapter.on_mute_change(lambda muted, rid=renderer_id: _renderer_muted(rid, muted))

    for renderer_id, adapter in adapters.items():
        adapter.on_metadata_change(lambda metadata, rid=renderer_id: state_store.set_metadata(rid, metadata))
        # Only LMS has a queue to report (ADR-0038 §5); the others hand us
        # a stream.
        if hasattr(adapter, "on_queue_change"):
            adapter.on_queue_change(lambda queue, rid=renderer_id: state_store.set_queue(rid, queue))
        adapter.on_availability_change(
            lambda available, rid=renderer_id: state_store.set_available(rid, available)
        )

    # ADR-0028's command surface. Both handlers live here rather than in
    # wsserver.py so that module stays transport-only and knows nothing
    # about adapters or mixer scales.
    async def activate(renderer_id: str) -> bool:
        # ADR-0077. The supervisor refuses it too, but refusing here means a
        # renderer that is off is not woken up first and then ignored - LMS's
        # `activate` powers a player on.
        if not renderer_enabled(renderer_id):
            logger.info("command: %s is switched off, not activating", renderer_id)
            return False
        adapter = adapters[renderer_id]
        activate_method = getattr(adapter, "activate", None)
        if activate_method is None:
            # Declared `activate` in capabilities but has no method - a
            # contract violation on our own side, not a user error.
            logger.error("command: %s declares activate but implements none", renderer_id)
            return False
        return await activate_method()

    async def transport(renderer_id: str, command: str, argument=None) -> bool:
        # ADR-0166 D5: on a member, the group's Now Playing is the leader's,
        # and so are its controls.
        if multiroom is not None and multiroom.mirroring():
            logger.info("command: %s to the group's leader", command)
            return await multiroom.forward_transport(command, argument)
        # ADR-0037. The route has already checked the declaration; a
        # declared command with no method is our own contract violation.
        method = getattr(adapters[renderer_id], command, None)
        if method is None:
            logger.error("command: %s declares %s but implements none", renderer_id, command)
            return False
        logger.info("command: %s %s%s", command, renderer_id, "" if argument is None else f" {argument}")
        return await (method() if argument is None else method(argument))

    async def set_volume(percent: float) -> bool:
        own_volume_sent["at"] = time.monotonic()
        # **ADR-0053: the panel is a remote first.** With something playing,
        # the position goes to that renderer's own control and reaches the
        # DAC the way its changes always have. `send` returns False only
        # when there is nothing to be a remote for, and then this is the
        # panel's own slider exactly as before.
        if await remote.send(percent):
            return True
        raw = slider_percent_to_raw(percent)
        logger.info("command: volume -> %.0f%% (raw %s/%s)", percent, raw, hardware_max())
        # Through the bridge, never set_raw() directly - the echo window is
        # what stops this write being read back as an external change and
        # bounced out to the active renderer (Finding 009 §1, which cost a
        # round of "volume is behind/inverted" reports).
        await volume_bridge.write_hardware(raw)
        return True

    async def set_mute(muted: bool) -> bool:
        logger.info("command: %s", "mute" if muted else "unmute")
        if fixed_now["value"]:
            return await _set_fixed_mute(muted)
        ok = await mute.set(muted)
        volume = state_store.state.volume
        if ok and volume is not None:
            # **The renderer's own number, as `publish_volume` gives it**
            # (ADR-0053): without it the level shown became the DAC's - on
            # sofapi, Bluetooth at 6 % came back from mute showing 39, and
            # the next touch sent 39 % to the phone (George, 2026-10-28).
            state_store.set_volume_raw(volume.raw, muted=mute.muted, percent=remote.percent())
        return ok

    def _renderer_muted(renderer_id: str, muted: bool) -> None:
        """**ADR-0198 F8: a mute from the source's own app** - a Lyrion app,
        Home Assistant's Squeezebox integration - mutes the output while that
        source holds the device, and its unmute puts the level back."""
        if supervisor.active != renderer_id:
            return
        logger.info("volume: %s was %s in its app", renderer_id, "muted" if muted else "unmuted")
        asyncio.ensure_future(set_mute(muted))

    async def _set_fixed_mute(muted: bool) -> bool:
        """**ADR-0165: mute with Fixed volume** silences the output's own
        control, and unmute gives it full scale back. False where there is
        nothing to silence with."""
        if not _fixed_mute_offered():
            return False
        if muted != fixed_muted["value"]:
            await volume_bridge.write_fixed(hardware_silence() if muted else hardware_max())
            fixed_muted["value"] = muted
        publish_fixed_mute()
        return True

    # Serve the UI only if a build is actually present. A configured path
    # that does not exist is normal, not an error: the core ships and runs
    # independently of the UI, and saying so in the log beats a stack trace
    # on a route nobody has installed yet.
    ui_dir = Path(config.ui_dir) if config.ui_dir else None
    if ui_dir is not None and not (ui_dir / "index.html").is_file():
        logger.info("wsserver: no UI build at %s, serving the API only", ui_dir)
        ui_dir = None

    idle_session = aiohttp.ClientSession()

    async def idle_page() -> dict:
        return await probe_idle_page(settings.value("idle_url") or "", idle_session)

    # ADR-0156: the same check for the Home Assistant dashboard, with the
    # sentence the panel shows when it cannot be (decision 8: what the user
    # has to set in Home Assistant, never set from here).
    async def dashboard_page() -> dict:
        found = await probe_idle_page(settings.value("dashboard_url") or "", idle_session)
        return {**found, "message": explain_dashboard(found.get("reason"))}

    # ADR-0176 P1: a page from Home Assistant is checked the same way before
    # it shows; the caller gets the sentence.
    async def page_check(url: str) -> dict:
        return await probe_idle_page(url, idle_session)

    # ADR-0047 §2a. Both share the idle screen's session: one screen, three
    # things it asks for, and a fourth connection pool would be a pool for
    # something that runs once every fifteen minutes.
    forecast = Weather(idle_session)
    # Beside the settings database rather than in /tmp: the pictures are
    # what the screen shows when the network is down, so they have to
    # survive a reboot (ADR-0047 §2a - the device is the cache).
    wallpapers = Wallpapers(
        idle_session, config.wallpaper_dir, local_dir=Path(config.pictures_dir)
    )
    # Space pictures (NASA and ESA) were taken out on 2026-10-11 (George:
    # Space is a Pixabay topic, not a background); what they had downloaded
    # goes once, here.
    shutil.rmtree(Path(config.wallpaper_dir).parent / "space", ignore_errors=True)

    # ADR-0051. The three visualisation rows describe what the renderer
    # draws, and the renderer is another process: it learns of a change by
    # re-reading one small file, on the same poll that already carries the
    # track. `settings` is assigned by this very statement and read only when
    # one of these is called, which is after it exists.
    # ADR-0111: the installed pack this screen uses; `peppy_skins_dir` is
    # where a device that kept today's gexis-skins has it.
    def skins_at() -> tuple[Path, str] | None:
        return skin_packs.current(legacy=Path(config.peppy_skins_dir))

    def skins_offered() -> list[str]:
        at = skins_at()
        return skins.names(at[0], str(settings.value("skin_corpus") or skins.ALL), resolution=at[1]) if at else []

    def first_skin() -> str | None:
        offered = skins_offered()
        return offered[0] if offered else None

    def publish_visualisation(_value: object = None) -> None:
        skins.write_selection(
            str(settings.value("skin_corpus") or skins.ALL),
            settings.value("skin"),
            settings.value("skin_rotate") is not False,
            motion=settings.value("skin_motion") is not False,
            record_rpm=skins.record_rpm(settings.value("record_speed")),
            smooth=settings.value("rotation_mode") == "Smooth",
            chosen=list(settings.value("skin_rotation") or []),
        )

    def apply_corpus(word: object) -> None:
        """A narrower corpus takes the skin in use with it (ADR-0051 §4).

        **A write, not a substitution.** If the stored skin is not in the new
        corpus the first one that is gets stored, so the row, the picker and
        the screen all say the same thing; `set` publishes on its way out.
        """
        offered = skins_offered()
        if settings.value("skin") in offered:
            publish_visualisation()
            return
        if offered:
            settings.set("skin", offered[0])
        else:
            publish_visualisation()

    def image_info() -> dict[str, str]:
        """What the image stage wrote about this build, or nothing.

        `key=value` a line, because it is read by a shell during the build
        as readily as by this. Unreadable or absent is not a failure: a
        device flashed before the stage existed simply does not know.

        **`built` falls back to `/etc/rpi-issue`**, which pi-gen writes on
        every image it makes, ours included - so a device flashed before the
        stage existed still reports the date its image was built, which is
        what the row asks. There is no equivalent for `version`: the git
        describe is ours and nothing else on the device carries it, so that
        one stays honest and says it does not know.
        """
        out = {}
        try:
            text = Path("/etc/gexis/image.info").read_text()
        except OSError:
            text = ""
        for line in text.splitlines():
            name, _, value = line.partition("=")
            if value:
                out[name.strip()] = value.strip()
        if not out.get("built"):
            try:
                # "Raspberry Pi reference 2026-09-19" on its first line.
                first = Path("/etc/rpi-issue").read_text().splitlines()[0]
            except (OSError, IndexError):
                first = ""
            stamp = re.search(r"\d{4}-\d{2}-\d{2}", first)
            if stamp:
                out["built"] = stamp.group(0)
        return out

    # ADR-0035. Defaults are what is true of this deployment today. A wired
    # row is read where it is used - the idle page probe here, the rest by
    # the UI - so none needs a callback.
    def _plugin_env(plugin) -> bool:
        """**Export what this plugin's rows say to its unit** (ADR-0088).

        True if the file changed. Every value comes from the registry, so a row
        never read by anything still exports what is stored - the plugin's
        process is the thing that reads it, and it is not running yet when this
        is first written.
        """
        if not plugin_env.has_env(plugin):
            return False
        values = _env_values(plugin, settings)
        try:
            return plugin_env.write(plugin, values)
        except OSError as exc:
            logger.warning("plugins: could not write %s's environment: %s", plugin.id, exc)
            return False

    def _plugin_setting(key: str, value) -> None:
        """**A plugin's own row was written** (ADR-0086, ADR-0088).

        Two things can happen and they are not alternatives. **The file is
        written whatever else does or does not happen**: a third-party binary
        reads its configuration from the environment and will never connect to
        the socket, and that is the case ADR-0088 exists for. Then the plugin is
        told over the socket if it is connected; one that is down misses
        nothing, since it is handed every current value in its `welcome`.
        """
        plugin_id, _, own = key.partition(".")
        plugin = next((p for p in installed_plugins if p.id == plugin_id), None)
        if plugin_id == "lyrion-server":
            # ADR-0115 decision 20: a location switched on or off reaches
            # Lyrion's list now, not at the loop's next pass.
            lyrion_wake.set()
        if plugin is not None and _plugin_env(plugin):
            # Environment is read once at exec, so a changed value means a
            # restart - of a unit that is *enabled*, whatever state its process
            # is in. A plugin switched on before it was configured is sitting in
            # `failed` precisely because the value just typed was missing.
            asyncio.ensure_future(restart_if_enabled(plugin.unit))
        session = plugin_server.sessions.get(plugin_id)
        if session is None:
            logger.info("plugins: %s is not connected; %s stored for its next start",
                        plugin_id, own)
            return

        async def tell() -> None:
            try:
                await session.send("setting", key=own, value=value)
            except Exception as exc:  # noqa: BLE001 - a refusal is the plugin's
                logger.warning("plugins: %s refused %s: %s", plugin_id, own, exc)

        asyncio.ensure_future(tell())

    #: **ADR-0100 as amended: which plugins download their software** when
    #: switched on, and under which component name. Read once: the pins are
    #: part of the image.
    downloads = {
        plugin.id: name for plugin in installed_plugins
        if (name := components.for_plugin(plugin.id)) is not None
    }
    # ADR-0174: a catalogue plugin that downloads its software itself, under
    # its own id, from what it reports (`software` messages).
    downloads.update({p.id: p.id for p in installed_plugins if p.uploaded and p.downloads})
    #: The last `software` message of each such plugin, shaped as a
    #: component's status, for the switch and setup to show.
    plugin_software: dict[str, dict] = {}

    def _plugin_software(plugin, state: str, **more) -> dict:
        record = {"name": plugin.id, "label": plugin.downloads, "from": "its maker", "state": state,
                  "received": None, "total": None, "attempt": None, "attempts": None, "error": None,
                  "updated": int(time.time())}
        record.update({k: v for k, v in more.items() if k in record and k != "name"})
        return record

    def _volume_notes() -> dict:
        """The Fixed note, with what it means for DSD on this DAC."""
        chosen = outputs.in_force(settings_store.get("output_device"))[0]
        if chosen is None or outputs.native_dsd(chosen.card) is None:
            return {}
        row = next((r for g in load_registry() for r in g["rows"] if r.get("key") == VOLUME_KEY), {})
        fixed = (row.get("optionNotes") or {}).get(FIXED, "")
        return {FIXED: f"{fixed} DSD files play natively on {chosen.label}.".strip()}

    def _standin_note() -> str | None:
        """The Output row's note while another output stands in for the
        chosen one; None otherwise."""
        chosen = settings_store.get("output_device")
        playing, standing = outputs.in_force(chosen)
        if playing is None or not standing:
            return None
        stored = outputs.resolve(chosen)
        if stored is not None and stored.card != playing.card:
            return (f"{stored.label} has nothing connected, so the headphone jack plays until it is back. "
                    "While it stands in, its volume is its own, not Fixed.")
        # ADR-0198 F1: the chosen output is not here at all.
        return (f"{chosen.split(outputs.SEP)[0]} is not connected, so {playing.label} plays until it is back. "
                "While it stands in, its volume is its own, not Fixed.")

    async def _watch_standin(every: float = 3.0) -> None:
        """**ADR-0141 D5: the jack in when an HDMI output goes, out when it
        comes back.** A receiver switched off drops its port; the output is
        switched to the jack, and back by itself when the port returns -
        each a change of output, which stops whoever plays."""
        # **Measured against what the last switch put in force, and switched
        # under the lock** (Finding 125 #10, 2026-10-14). It kept what it saw
        # to itself, so every change of output the user made looked like a
        # port going or coming back: within 3 s it logged a stand-in that was
        # not one and switched again - concurrently with the user's switch,
        # outside `volume_change` - restarting the renderers twice and
        # stopping a source started in between.
        while True:
            await asyncio.sleep(every)
            try:
                now = await _output_now()
            except Exception:  # noqa: BLE001 - a watch must not die quietly
                logger.exception("outputs: cannot tell the output in force")
                continue
            if output_seen["value"] is None:
                output_seen["value"] = now
                continue
            if not standin_due(output_seen["value"], now):
                continue
            async with volume_change:
                # Looked at again once the lock is held: a switch that held
                # it may have put this in force already.
                try:
                    now = await _output_now()
                except Exception:  # noqa: BLE001
                    logger.exception("outputs: cannot tell the output in force")
                    continue
                if not standin_due(output_seen["value"], now):
                    continue
                logger.info("outputs: %s", "the chosen output cannot play; another stands in"
                            if now[2] else "the chosen output is back; switching to it")
                state_store.bump_settings_revision()
                await _switch_output()

    async def _output_now() -> tuple:
        """The stored choice, and the card in force with whether the jack
        stands in for it - what `output_seen` holds. **The setting is read
        here, on the loop**: the settings store's connection belongs to the
        thread that opened it, so a read from a worker raised every 3 s and
        the jack never stood in (1.0.0, 1.0.1); only the look at the cards
        goes to a thread."""
        stored = settings.value("output_device")
        out, standing = await asyncio.to_thread(outputs.in_force, stored)
        return (stored, out.card if out else None, standing)

    def _all_components() -> dict:
        status = components.all_status()
        # ADR-0174: what catalogue plugins say of their own downloads.
        for plugin_id, record in plugin_software.items():
            status.setdefault(plugin_id, record)
        # Before it is in: the catalogue's download of a plugin part 2 chose,
        # on the bar that then shows the plugin's own (decision 3). Installed
        # is still installing - the core restarts, then the plugin says.
        for plugin_id in personalise.FROM_CATALOGUE:
            job = catalogue.jobs.get(plugin_id)
            if job is not None and plugin_id not in status:
                entry = catalogue.catalogue.entry(plugin_id) if catalogue.catalogue else None
                status[plugin_id] = {
                    "name": plugin_id, "label": (entry or {}).get("name", plugin_id), "from": "the plugin catalogue",
                    "state": {"downloading": "downloading", "failed": "failed"}.get(job.phase, "installing"),
                    "received": job.done, "total": job.total or None, "attempt": None, "attempts": None,
                    "error": job.error, "updated": int(time.time())}
        status["skins"] = skins_status()
        # ADR-0115 decision 28: after its download, what Lyrion is doing.
        stage = dict(lyrion_stage.CURRENT)
        if stage and status.get("lyrion", {}).get("state") == "installed":
            status["lyrion"] = {**status["lyrion"], "after": stage}
        # ADR-0149 decision 43: the numbered steps the waiting screen shows.
        if "lyrion" in status:
            status["lyrion"] = {**status["lyrion"], "steps": settling.lyrion_steps(status["lyrion"])}
        return status

    def _publish_components() -> None:
        state_store.set_components(_all_components())

    async def _watch_components() -> None:
        """What each download is doing, to the panel. Twice a second while one
        is busy, so a fast download still shows every phase it passes through;
        every two seconds otherwise."""
        while True:
            try:
                status = await asyncio.to_thread(_all_components)
                state_store.set_components(status)
                busy = any(s.get("state") in components.BUSY for s in status.values())
            except Exception:  # noqa: BLE001 - a watcher that dies tells nobody anything
                logger.exception("components: status read failed")
                busy = False
            await asyncio.sleep(0.5 if busy else 2.0)

    async def _retry_download(plugin) -> None:
        """The Retry under a failed download: clear the failure and start
        again. With the switch on that is the plugin's own unit, which pulls
        the download in; with it off, the download alone."""
        if plugin.uploaded:
            # ADR-0174: a catalogue plugin downloads at its own start.
            plugin_software[plugin.id] = _plugin_software(plugin, "preparing")
            _publish_components()
            if settings.value(f"{plugin.id}.enabled") is not False:
                await asyncio.to_thread(lambda: (
                    subprocess.run(["systemctl", "reset-failed", plugin.unit], check=False, capture_output=True),
                    subprocess.run(["systemctl", "restart", plugin.unit], check=False, capture_output=True)))
            return
        name = downloads[plugin.id]
        pin = components.pins().get(name)
        components.preparing(name, pin)
        _publish_components()
        fetch = f"gexis-fetch@{name}.service"
        # **Read here, on the loop's thread**: the settings store is SQLite, and
        # reading it from the worker below raised - which left the row saying
        # "Starting the download" over nothing (found on the panel, 2026-09-27).
        switched_on = settings.value(f"{plugin.id}.enabled") is not False

        def go() -> None:
            subprocess.run(["systemctl", "reset-failed", fetch, plugin.unit], check=False, capture_output=True)
            if switched_on:
                subprocess.run(["systemctl", "restart", plugin.unit], check=False, capture_output=True)
            else:
                subprocess.run(["systemctl", "start", fetch], check=False, capture_output=True)

        try:
            await asyncio.to_thread(go)
        except Exception as exc:  # noqa: BLE001 - said on the row, not swallowed
            logger.exception("components: retrying %s failed", name)
            components.failed(name, pin, f"The download could not be started again: {exc}")
            _publish_components()

    async def _remove_download(plugin) -> None:
        """**Remove** (ADR-0100, amended 2026-09-28): delete what a switched-off
        plugin downloaded. Refused while it is on - the screen only offers it
        then, and this is the same rule where it cannot be skipped. The fetch
        unit is stopped too: it stays `active (exited)` after it ran, and a
        switch-on that finds it active would start the software without
        downloading it again."""
        name = downloads[plugin.id]
        pin = components.pins().get(name) or {}
        if settings.value(f"{plugin.id}.enabled") is not False:
            logger.warning("components: %s is on; switch it off before removing %s", plugin.id, name)
            return
        fetch = f"gexis-fetch@{name}.service"
        # ADR-0115 decision 14: the Lyrion server's shares go with it - out
        # of the list here, on the store's own thread; unmounted, with their
        # logins, in the worker below.
        forgotten = lyrion_shares.forget_all() if plugin.id == "lyrion-server" else []
        if plugin.id == "lyrion-server":
            lyrion_usb.forget_all()

        def go() -> None:
            subprocess.run(["systemctl", "stop", plugin.unit, fetch], check=False, capture_output=True)
            subprocess.run(["systemctl", "reset-failed", fetch], check=False, capture_output=True)
            if plugin.id == "lyrion-server":
                lyrion_shares.unmount_all()
                for address in forgotten:
                    lyrion_shares.release(address)
                # Its add-ons are in the cache the pin's DATA deletes: asked
                # for again at the next start.
                LYRION_ADDONS_DONE.unlink(missing_ok=True)
            components.remove(name, pin)

        try:
            await asyncio.to_thread(go)
        except Exception:  # noqa: BLE001 - the row keeps saying what is on disk
            logger.exception("components: removing %s failed", name)
        _publish_components()

    #: One change at a time per plugin unit, and the switch read again once
    #: it is that change's turn (found on George's player, 2026-10-03: off,
    #: off, on within four seconds started three `systemctl`s at once; a slow
    #: `disable --now` finished after the `enable --now` and left the Lyrion
    #: server stopped under a switch that said on). The last tap wins.
    plugin_unit_locks: dict[str, asyncio.Lock] = {}

    async def _apply_plugin_unit(plugin, on: bool) -> None:
        lock = plugin_unit_locks.setdefault(plugin.unit, asyncio.Lock())
        async with lock:
            if plugin.enabled_row is None and plugin.id in settled_ids:
                on = settings.value(f"{plugin.id}.enabled") is not False
            if on and plugin.id in catalogue.blocked():
                # ADR-0168 decision 5: blocked stays off.
                logger.warning("catalogue: %s is blocked; not switched on", plugin.id)
                on = False
            if plugin.replaces and on:
                # ADR-0190 C8: the built-in it stands in for goes first, so
                # its name and the device are free when the plugin starts.
                _stand_in(plugin, True)
                await _apply_renderer(plugin.replaces)
            await _apply_plugin_unit_now(plugin, on)
            if plugin.replaces and not on:
                # ... and comes back after the plugin has gone, as its own
                # switch says.
                _stand_in(plugin, False)
                await _apply_renderer(plugin.replaces)

    def _stand_in(plugin, on: bool) -> None:
        """**ADR-0190 C8.** While a plugin that replaces a built-in source is
        on, that source's switch reads off, greyed, with the reason under it;
        what it stores is not touched, so switching the plugin off or removing
        it puts the source back as it was."""
        row = RENDERER_ROWS.get(plugin.replaces)
        if row is None:
            return
        if on:
            settings.restrict(row, {True: f"Off while {plugin.name} is on"}, instead=False)
        else:
            settings.restrict(row, {})
        state_store.bump_settings_revision()

    async def _apply_plugin_unit_now(plugin, on: bool) -> None:
        """**A plugin switched on or off** (ADR-0086 as amended).

        ADR-0077's machinery, pointed at a plugin's unit instead of a
        renderer's: enabled and started, or stopped and kept stopped. It is
        the same sentence for the same reason - a row whose effect ends at the
        next boot is a row that lies the second time you look at it.

        **The environment is written first** (ADR-0088), so a plugin being
        switched on for the first time starts with the values already typed in
        rather than starting blank and being restarted a moment later.
        """
        if on:
            _plugin_env(plugin)
            if plugin.id in downloads and plugin.uploaded:
                # ADR-0174: said at once, until the plugin's own report.
                if plugin_software.get(plugin.id, {}).get("state") != "installed":
                    plugin_software[plugin.id] = _plugin_software(plugin, "preparing")
                    _publish_components()
            elif plugin.id in downloads:
                # Told at once, before systemd has even begun: the user flipped
                # a switch and must see that something started.
                components.preparing(downloads[plugin.id], components.pins().get(downloads[plugin.id]))
                _publish_components()
        await set_unit_enabled(plugin.unit, on)
        if not on and plugin.id in downloads and not plugin.uploaded:
            # A finished download stays "active (exited)", which would make the
            # next switch-on skip checking what is on disk.
            fetch = f"gexis-fetch@{downloads[plugin.id]}.service"
            await asyncio.to_thread(subprocess.run, ["systemctl", "stop", fetch], check=False,
                                    capture_output=True)

    def _plugin_switch(plugin):
        return lambda on, p=plugin: asyncio.ensure_future(
            _apply_plugin_unit(p, on is not False)
        )

    registry = Settings.with_plugins(load_registry(), installed_plugins, downloads,
                                     missing=restored_missing)
    settled = _settled(installed_plugins, registry)
    settled_ids = {p.id for p in settled}

    def _switched_on(plugin) -> bool:
        """A plugin's switch. ADR-0198 F22: one whose rows the registry
        refused has none in it, and is on as its unit is left."""
        if plugin.id in settled_ids:
            return settings.value(plugin.enabled_row or f"{plugin.id}.enabled") is True
        return _unit_is_enabled(plugin.unit)

    #: The switch every plugin gets unless its manifest names a row that
    #: already exists - which the three built-ins do, because theirs predate
    #: this and do more than manage a unit.
    plugin_switches = {
        f"{plugin.id}.enabled": _plugin_switch(plugin)
        for plugin in settled
        if plugin.enabled_row is None
    }

    # ADR-0174: a carried-over plugin that was on, on again once installed -
    # stored as on, since a catalogue plugin's switch reads off by default.
    for carried_id in carry_over.to_switch_on({p.id for p in installed_plugins if p.uploaded}):
        carried = next(p for p in installed_plugins if p.id == carried_id)
        settings_store.set(f"{carried_id}.enabled", True)
        asyncio.ensure_future(_apply_plugin_unit(carried, True))
        logger.info("carry-over: %s switched on again", carried_id)

    #: **What that switch reads before anyone has touched it: whatever systemd
    #: says about the unit.** Not a value the manifest declares. Found on the
    #: device 2026-09-25 with a manifest defaulting to on beside a unit the image
    #: installs disabled - the row said "Enabled" for something that was neither
    #: running nor going to start. Read once here rather than per request: it is
    #: a subprocess, a settings screen reads every row at once, and a stored
    #: value takes over the moment the switch is used.
    plugin_switch_defaults = {
        key: (lambda on=_unit_is_enabled(plugin.unit): on)
        for plugin in settled
        if plugin.enabled_row is None
        for key in (f"{plugin.id}.enabled",)
    }

    #: Every row a plugin brought, keyed as the registry stores it. The
    #: callback is the same for all of them - tell the plugin - so the key is
    #: bound per row rather than passed: `Settings.set` calls a wired callback
    #: with the value and nothing else, as it does for every other row.
    plugin_rows = {
        key: (lambda value, key=key: _plugin_setting(key, value))
        for plugin in settled
        for key in _row_keys(plugin)
    }

    # **ADR-0111: the visualiser's skins follow the screen.** One pack per
    # device; the switch (`visualiser_skins`) says whether there is one. The
    # updater installs and removes it as root, from the release's own parts;
    # this only decides what is wanted and starts it. A failed download (no
    # network yet, during setup) is tried again every few minutes.
    SKINS_RETRY_S = 300.0
    UPDATER = "/usr/lib/gexis/gexis-update"
    skins_state = {"busy": False, "task": None, "waited": False, "starting": False}
    #: The setup network, once it exists (it is made further down): while
    #: the player still needs setup, the pack waits (below).
    setup_ref: dict = {"net": None}

    def _publish_meters() -> None:
        """ADR-0055 §6 and ADR-0111: the visualiser is there when the output
        can feed it and a skin pack is installed."""
        state_store.set_meters(bool(meters_chain["ok"]) and bool(skin_packs.installed()))

    def skins_status() -> dict:
        """The pack's line - and **preparing from the moment its install is
        asked for** (George, 2026-10-18: "if something is happening for long
        in the background then what is being done should be transparent"):
        until the updater reports its download, the status file says nothing
        is happening."""
        status = skin_packs.status()
        if skins_state["starting"] and status.get("state") not in ("downloading", "installing", "failed"):
            return {**status, "state": "preparing"}
        return status

    async def _run_updater(*args: str) -> int:
        proc = await asyncio.create_subprocess_exec(UPDATER, *args)
        return await proc.wait()

    async def _skins_ensure() -> None:
        if skins_state["busy"]:
            return
        # **Not while setup is still under way** (George, 2026-10-10: "That
        # should be handled in the settlement screen once the panel
        # reboots"). Setup writes Visualiser skins, and the install it
        # started held the updater's shutdown block over setup's own restart,
        # which systemd then refused (the bar player, twice). The pack waits
        # until setup is over - the next start, or the moment setup ends when
        # nothing restarts - and the settling screen shows it (ADR-0128).
        net = setup_ref["net"]
        if net is not None and net.needed and settings.value("visualiser_skins"):
            if not skins_state["waited"]:
                logger.info("skins: waiting until setup is over; the settling screen fetches them")
            skins_state["waited"] = True
            return
        skins_state["busy"] = True
        try:
            have = await asyncio.to_thread(skin_packs.installed)
            if settings.value("visualiser_skins"):
                want, extra = skin_packs.plan(skin_packs.screen_size(), have)
                if want is not None:
                    logger.info("skins: installing %s", skin_packs.package(want))
                    skins_state["starting"] = True
                    _publish_components()
                    try:
                        if await _run_updater("pack-install", skin_packs.package(want)) != 0:
                            return
                    finally:
                        skins_state["starting"] = False
                    have = await asyncio.to_thread(skin_packs.installed)
                    # Onto the new pack before the old one goes from under it.
                    await _configure_visualiser(installed=True)
                    _, extra = skin_packs.plan(skin_packs.screen_size(), have)
                if skin_packs.for_screen(*skin_packs.screen_size()) in have:
                    for size in extra:
                        await _run_updater("pack-remove", _package_on_disk(size))
            else:
                for size in have:
                    await _run_updater("pack-remove", _package_on_disk(size))
        finally:
            skins_state["busy"] = False
            await _configure_visualiser()
            _publish_meters()
            _publish_components()
            asyncio.ensure_future(_previews_ahead())

    #: ADR-0050, amended 2026-10-03: every skin's picker picture made ahead.
    previews_state = {"busy": False}

    async def _previews_ahead() -> None:
        if previews_state["busy"]:
            return
        previews_state["busy"] = True
        try:
            # Every pack this player has, not only the screen's (George,
            # 2026-10-03: "for all resolutions", then "B it is"): a screen
            # changed to another size finds its pictures made too.
            def pictures() -> list:
                out = []
                for size in skin_packs.installed():
                    root = skin_packs.root_of(size)
                    if root is None:
                        continue
                    out += [p for skin, where in skins.installed(root, resolution=f"{size[0]}x{size[1]}")
                            if (p := skins.preview_of(skin, where)) is not None]
                return out
            made = await asyncio.to_thread(lambda: skin_previews.make_ahead(pictures()))
            if made:
                logger.info("skins: %d picker previews made ahead", made)
        except Exception:  # noqa: BLE001 - the picker still makes one when asked
            logger.exception("skins: previews ahead failed")
        finally:
            previews_state["busy"] = False

    #: **The visualiser waits for the settling screen** (George's bar player,
    #: 2026-10-09: "after the download finished on the settling screen the
    #: whole player blinked and then showed the downloading modal again").
    #: Its pack landing restarted it, and its window opening over the
    #: settling screen was the blink. While that screen is up the restart is
    #: held here, and done when it goes (`_follow_settling`).
    visualiser_held = {"settling": False, "restart": False}

    async def _restart_visualiser() -> None:
        if visualiser_held["settling"]:
            visualiser_held["restart"] = True
            logger.info("peppy: restart held until the settling screen is gone")
            return
        visualiser_held["restart"] = False
        await asyncio.create_subprocess_exec("systemctl", "restart", "gexis-peppy.service")

    async def _configure_visualiser(installed: bool = False) -> None:
        """ADR-0111: PeppyMeter draws the pack skins_at() names, at its size.
        Restarted when its config changed, **or a pack has just been
        installed**: a visualiser that started before its pack was there
        ends ("no skin pack for this screen yet"), and its config may already
        name the folder the pack fills - sofapi after a fresh setup,
        2026-10-11, whose first visualiser had to be started from the phone."""
        at = skins_at()
        if at is None:
            return
        base = await asyncio.to_thread(skin_packs.first_folder, at[0], at[1])
        if base is None:
            return
        width, height = (int(n) for n in at[1].split("x"))
        changed = await asyncio.to_thread(set_meter_skins, Path(config.meter_consumer_config), base, at[1], width, height)
        if changed or installed:
            await _restart_visualiser()

    def _package_on_disk(size: tuple[int, int]) -> str:
        """A size's package: its pack, or the gexis-skins a device kept."""
        own = skin_packs.PACKS / f"{size[0]}x{size[1]}" / "pack.json"
        return skin_packs.package(size) if own.exists() else "gexis-skins"

    def _skins_kick() -> None:
        asyncio.ensure_future(_skins_ensure())

    async def _skins_loop() -> None:
        while True:
            await asyncio.sleep(SKINS_RETRY_S)
            try:
                await _skins_ensure()
            except Exception:  # noqa: BLE001 - a watcher that dies tells nobody anything
                logger.exception("skins: ensure failed")

    def _choose_board(value: str) -> None:
        """ADR-0117 decision 3: the board's overlay written, then a restart;
        the next start looks for its card (`board_apply.check`)."""
        try:
            changed = board_apply.choose(value)
        except ValueError:
            logger.warning("board: %r is not a board gexis offers; nothing written", value)
            return
        if not changed:
            return
        logger.info("board: %s written to config.txt; restarting", value)

        async def _restart() -> None:
            await asyncio.sleep(2.0)
            await _systemctl_reboot()
        asyncio.ensure_future(_restart())

    def _choose_screen(label: str | None = None, rotation: str | None = None) -> None:
        """ADR-0109: write the chosen screen and rotation for the next start
        (screen.env, and video= for a bar), then restart on it - unless
        setup is under way, which restarts when it finishes."""
        chosen = label if label is not None else settings.value("screen")
        # By the screen in use first: a rotation on an "Other screen" turned
        # nothing when this looked only in the list (ADR-0109; George,
        # 2026-10-12).
        model = screen_apply.named(chosen)
        if model is None:
            logger.warning("screen: %r is not a screen gexis knows; nothing applied", chosen)
            return
        turn = screen_apply.parse_rotation(rotation if rotation is not None else settings.value("rotation"))
        in_setup = _setup_running(state_store.state.setup)
        # On the port the screen is on - not always HDMI-A-1 (ADR-0109;
        # George, 2026-10-12). A port chosen under Screen port stays chosen
        # (Finding 125 #7, 2026-10-14).
        applied = screen_apply.applied_on(model.id, turn, screen_apply.connector_for(model))
        asks = screen_apply.choose(applied, after_setup=in_setup)
        logger.info("screen: %s at %d° on %s chosen; %s", model.id, turn, applied.connector,
                    "it waits for Keep on the panel" if asks else "the picture is unchanged, so it is kept")
        if in_setup:
            return

        async def _restart() -> None:
            await asyncio.sleep(2.0)
            await _systemctl_reboot()
        asyncio.ensure_future(_restart())

    def _port_label(connector: str | None) -> str:
        """`HDMI-A-2` as Settings says it: *HDMI 2*; a DSI panel's port is
        *DSI* (ADR-0158 D3), *DSI 2* on a board with two."""
        connector = connector or screen_apply.CONNECTOR
        if connector.startswith("DSI-"):
            number = connector.rsplit("-", 1)[-1]
            return "DSI" if number == "1" else f"DSI {number}"
        return f"HDMI {connector.rsplit('-', 1)[-1]}"

    def _port_connector(label: str) -> str:
        """*HDMI 2* back to `HDMI-A-2`, *DSI* to `DSI-1`."""
        if label.startswith("DSI"):
            return f"DSI-{label.split(' ', 1)[1] if ' ' in label else '1'}"
        return f"HDMI-A-{label.rsplit(' ', 1)[-1]}"

    def _screen_ports() -> list:
        """**The ports *Screen port* offers and chooses from**: those there
        are, and first a DSI panel an HDMI port was chosen over, whose driver
        line went with it (`screen_apply.left_dark`; the review of 1.16.1) -
        as connected, at its model's mode."""
        ports = screen_detect.ports()
        left = screen_apply.left_dark(ports)
        model = screens.by_id(left.screen_id) if left is not None else None
        if model is None:
            return ports
        size = (model.height, model.width) if model.rotation in (90, 270) else (model.width, model.height)
        return [screen_detect.Seen(True, left.connector, preferred=size), *ports]

    def _screen_name(connector: str) -> str | None:
        """The screen's name when `connector` is the screen's port, else
        None: a listed model by its maker and model; a screen in no list -
        a TV - by the name it gives (ADR-0147), "The screen" without one."""
        if settings.value("headless") or screen_detect.seen().connector != connector:
            return None
        current = screen_apply.read_state().get("current")
        model = screens.by_id(current.get("screen") or "") if isinstance(current, dict) else None
        if model is not None and not screens.OTHER.match(model.id):
            return f"{model.maker} {model.model}"
        port = next((p for p in screen_detect.ports() if p.connector == connector), None)
        return (port.edid_name if port else None) or "The screen"

    def _port_line(connector: str) -> str:
        """**What is on one HDMI port** (ADR-0141 D4; George, 2026-10-12:
        *"Shouldn't we have two entries, similar to audio output?"*): the
        screen by its model, anything else by the name it gives, and the
        port's sound when the output is that port."""
        port = next((p for p in _screen_ports() if p.connector == connector), None)
        if port is None or not port.connected:
            return "Nothing connected"
        parts = [_screen_name(connector) or port.edid_name or port.edid_maker
                 or ("DSI panel" if port.dsi else "Connected")]
        if alsa.card() == outputs.CARD_FOR_CONNECTOR.get(connector):
            parts.append("sound")
        return " · ".join(parts)

    def _output_line(output) -> str | None:
        """**The line under an output in the Output picker.** A USB DAC's
        details; for an HDMI port, what is on it and what sound it takes
        (George, 2026-10-13: *"like we have in the video output"*) - the
        screen by its model, as the Screen port tile names it, anything else
        by the name it gives: "LG TV · up to 192 kHz / 24-bit"."""
        connector = outputs.CONNECTORS.get(output.card)
        if connector is None:
            return output.details
        sound = outputs.hdmi_sound(output.card)
        if sound is None:
            return None
        name, takes = sound
        name = _screen_name(connector) or name
        return " · ".join(p for p in (name, takes) if p)

    def _choose_screen_port(label: str) -> None:
        """**ADR-0141 D2: the screen's port, when both have something on
        them**, and since ADR-0147 **the choice wins** (George, 2026-10-13:
        the LG TV chosen on HDMI 2 went back to the panel at every start).
        The screen applied is the one on that port - the panel recognised
        there, else the device by its own mode, a TV held to 1920 x 1080; the
        screen kept there last as it was, while it is still the one there -
        marked as chosen, so the start honours it over a known panel on the
        other port. A change of picture restarts and asks Keep; on a screen
        without touch, the phone answers (ADR-0147 D3). The stored setting
        goes: the row shows the port in use."""
        settings_store.delete("screen_port")
        connector = _port_connector(label)
        port = next((p for p in _screen_ports() if p.connector == connector and p.connected), None)
        if port is None or port.preferred is None:
            logger.warning("screen: nothing on %s to choose", connector)
            return
        current = screen_apply.read_state().get("current")
        was = screen_apply.Applied.of(current) if isinstance(current, dict) and current.get("screen") else None
        model = screen_watch.target(port)
        if (not port.dsi and screen_detect.suggest(port) is None
                and (size := screen_detect.tv_mode(connector)) is not None):
            # A TV, run at 1080p from its own list and held there by the
            # kernel's mode, whatever a receiver says at a start (ADR-0147).
            model = screens.other(*size, capped=True)
        # The panel's own model and rotation go with it back to its port:
        # the screen in use there, else the one kept there last (the review
        # of 1.16.1: back from a TV, the class at 0°).
        kept = was if was is not None and was.connector == connector else screen_apply.kept_on(connector)
        model, rotation = screen_watch.for_port(port, model, kept)
        if was is not None and was.connector == connector and was.screen_id == model.id and was.chosen:
            return
        in_setup = _setup_running(state_store.state.setup)
        applied = screen_apply.Applied(model.id, rotation, connector, chosen=True)
        asks = screen_apply.choose(applied, after_setup=in_setup)
        logger.info("screen: %s chosen on %s (was %s on %s); %s", model.id, connector,
                    was.screen_id if was else None, was.connector if was else None,
                    "it waits for Keep" if asks else "the picture is unchanged, so it is kept")
        if in_setup:
            return

        async def _restart() -> None:
            await asyncio.sleep(2.0)
            await _systemctl_reboot()
        asyncio.ensure_future(_restart())

    def _reports_note(key: str, reported: str | None) -> str | None:
        """ADR-0126 decision 5: the row's own note, then what owners
        reported; None leaves the note as it is."""
        if not reported:
            return None
        own = settings.row(key).get("note")
        return f"{own} {reported}" if own else reported

    # ADR-0123: the cable - its row is there while one is plugged in.
    cable = wired.Cable(on_change=lambda _pending: state_store.bump_settings_revision())
    # ADR-0123 decision 2: the connected Wi-Fi network's address, the same way.
    wifi_address = wired.Cable(device="wlan0", on_change=lambda _pending: state_store.bump_settings_revision())
    # **ADR-0149: first use's part 2**, owed by a new player once part 1
    # has finished, or again from Settings -> Display -> Personalise.
    def _personalise_owed(first: bool = True) -> None:
        personalise.mark_pending(first=first)
        state_store.set_personalise(personalise.PENDING)

    # **Navigation, one choice** (George, 2026-10-19: "Navigation, simple
    # extended or off is a single choice in a modal. Not two separate
    # toggles"): Simple, Extended or Off over `lms_library` and
    # `lms_extended_nav`, which the panel, the menus route and part 2 keep
    # reading and writing as they did.
    def _navigation_now() -> str:
        if settings.value("lms_library") is False:
            return "Off"
        return "Extended" if settings.value("lms_extended_nav") is True else "Simple"

    def _set_navigation(value: str) -> None:
        settings_store.delete("library_navigation")
        settings.set("lms_library", value != "Off")
        settings.set("lms_extended_nav", value == "Extended")

    owed_at_start = personalise.at_start()
    state_store.set_personalise(personalise.PENDING if owed_at_start else None)
    if owed_at_start is False:
        # Owed in an earlier boot and not answered: put off, as *Do it later*
        # does, once `settings` exists.
        async def _put_off_at_start() -> None:
            await asyncio.sleep(5)
            if personalise.state() == personalise.PENDING and personalise.at_start() is False:
                personalise.put_off(settings, personalise.first())
        asyncio.ensure_future(_put_off_at_start())

    # ADR-0169: one store for every plugin. Ours are added or not, a record
    # of its own; what is not added waits in *Add plugins*.
    optional_plugins = plugin_store.optional(installed_plugins)

    def _enabled_row(plugin) -> str:
        return plugin.enabled_row or f"{plugin.id}.enabled"

    def _first_added() -> list[str]:
        status = components.all_status()
        return plugin_store.first(
            [p.id for p in optional_plugins],
            on=lambda pid: settings.value(_enabled_row(next(p for p in optional_plugins if p.id == pid))) is True,
            downloaded=lambda pid: pid in downloads and (status.get(downloads[pid]) or {}).get("state") == "installed",
            skins=settings.value("visualiser_skins") is True)

    def _added() -> set[str]:
        stored = plugin_store.read(settings_store.get(plugin_store.ADDED))
        return stored if stored is not None else set(_first_added())

    settings = Settings(
        settings_store,
        shown={"cable": cable.shown,
               # ADR-0169: a plugin of ours not added shows in *Add plugins*,
               # not on the Plugins page.
               **{_enabled_row(p): (lambda pid=p.id: pid in _added()) for p in optional_plugins},
               "visualiser_skins": lambda: plugin_store.SKINS in _added(),
               # ADR-0141 D2: a choice only while both ports have something on them.
               "screen_port": lambda: not settings_store.get("headless")
               and len(_screen_ports()) >= 2,
               "screen_port_info": lambda: not settings_store.get("headless")
               and len(_screen_ports()) == 1,
               # ADR-0158 D5: only where the player can set the backlight.
               "brightness": lambda: standby_module.screen_backlight() is not None},
        registry=registry,
        defaults={
            # ADR-0162: the Equaliser row says what is in use.
            "equaliser": lambda: equaliser.summary() if equaliser is not None else "Off",
            # ADR-0197 C5: Balance, Loudness and Crossfeed are the output in
            # use's, kept in the equaliser's own state.
            **{key: (lambda key=key: equaliser.option(key) if equaliser is not None
                     else {"balance": 0.0, "loudness": False, "crossfeed": "Off"}[key])
               for key in eq_control.OPTIONS},
            # ADR-0175: the Room correction row says its state.
            "room_correction": lambda: (room.summary() or {}).get("row", "Not measured yet")
            if room is not None else "Not measured yet",
            "lms_server": lambda: f"{config.lms_host}:{config.lms_port}",
            # ADR-0141 D4: both HDMI ports, read when Settings is.
            "screen_port": lambda: _port_label(screen_apply.connector_now()),
            # A board with one HDMI port: what is on it, as information.
            "screen_port_info": lambda: next((f"{_port_label(p.connector)} · {_port_line(p.connector)}"
                                              for p in screen_detect.ports()), None),
            "lms_player": lambda: lms_player_name,
            "library_navigation": lambda: _navigation_now(),
            "idle_url": lambda: config.idle_url or None,
            "device_name": device_name.hostname,
            "timezone": read_timezone,
            # ADR-0180 item 2: the country of the time zone, as setup's Wi-Fi
            # country is, until it is set.
            "radio_country": lambda: zone_country(read_timezone()),
            "wifi": wifi.connected_ssid,
            # Nothing stored means the first skin the corpus offers, so the
            # picker opens on something rather than on nothing.
            "skin": first_skin,
            # ADR-0022's inventory: readonly, and it now reports what the
            # adapters actually declare rather than a literal that could
            # drift from them (`capabilities.volume_managed`).
            "volume_managed": lambda: ", ".join(
                sorted(
                    RENDERER_LABELS.get(renderer_id, renderer_id.capitalize())
                    for renderer_id, adapter in adapters.items()
                    if adapter.capabilities.volume_managed
                )
            )
            or "None",
            # ADR-0059. George's own wording: "X out of Y processed (searched
            # for), Z artist portraits found."
            "sweep_all": lambda: sweep.progress.sentence,
            # **Which build this is** (ADR-0022's `version` row, wired
            # 2026-09-25). The image writes `/etc/gexis/image.info` because
            # nothing on a running device reported it: the `.info` beside
            # the image in `deploy/` is on the build host, not here. A
            # device flashed before that stage existed says so rather than
            # showing an empty row.
            # **The release, from the installed gexis-player** (ADR-0107):
            # an update changes it and the image stamp does not. The stamp
            # stays the answer on a device older than packages.
            # ADR-0110 §1: the number (`0.2.4`); the long form is on the
            # Image build row, for support.
            "version": lambda: updates.short(updates.installed_release()) or image_info().get("version") or "unknown",
            # ADR-0105 section 6: what the updater last said.
            # George, 2026-10-01: Release only says what runs here, and on
            # which channel; Software update holds the rest.
            "update_status": lambda: updates.release_line(settings_store.get("update_channel") or "Stable"),
            "software_update": lambda: updates.sentence(),
            # ADR-0111: on where a pack is already installed - the devices
            # that had gexis-skins keep it, unasked (decision 10).
            "visualiser_skins": lambda: bool(skin_packs.installed()),
            # ADR-0117: what config.txt loads, which a go-back changes.
            "sound_card_board": board_apply.setting_value,
            # George, 2026-10-04: "all test releases come with the debug on,
            # so that logs are kept between reboots" - on by default on the
            # Testing channel; a choice made either way stands.
            "debug_logs": lambda: settings_store.get("update_channel") == "Testing",
            "image_build": lambda: " · ".join(x for x in (image_info().get("built"), updates.installed_release()) if x) or "unknown",
            # ADR-0086 as amended: a synthesised switch reads what systemd says
            # about the unit until somebody uses it.
            **plugin_switch_defaults,
        },
        # ADR-0051 §4: which skins there are depends on where they are
        # installed and on what `skin_corpus` holds, neither of which the
        # registry module can know.
        labels={"skin_corpus": lambda: skins.labels(skins_at()[0]) if skins_at() else {},
                # ADR-0180: *Popular here*'s countries by name.
                "countries": settings_registry_module.country_names},
        # ADR-0195 C18: the skins in rotation are listed by type.
        groups={"skin_corpus": lambda: (lambda at: skins.kinds(at[0], resolution=at[1])
                                        if at else {})(skins_at())},
        # George, 2026-10-05: a skin type this screen has no skins of is not
        # offered - greyed, with why (ADR-0044's `unavailable`), and a stored
        # one falls back to the first type that has some.
        restrictions={"skin_corpus": lambda: (lambda at: skins.unavailable_corpora(at[0], resolution=at[1])
                                              if at else {})(skins_at()),
                      # ADR-0141 D2: a port with nothing on it cannot take the
                      # screen - greyed, with why, in the picker.
                      "screen_port": lambda: {_port_label(p.connector): "Nothing connected"
                                              for p in screen_detect.ports() if not p.connected},
                      # ADR-0168 decision 5: a blocked plugin's switch does
                      # not turn on, and says why.
                      **{f"{plugin.id}.enabled":
                         (lambda plugin_id=plugin.id: catalogue.switch_unavailable(plugin_id))
                         for plugin in settled
                         if plugin.catalogue and plugin.enabled_row is None}},
        options={
            "skin_corpus": skins_offered,
            # ADR-0055 §1: discovered, not written down. Re-read on every
            # `/settings`, so plugging an HDMI cable in changes the list
            # without a restart.
            "output_device": lambda: [o.option for o in outputs.discover()],
            # ADR-0158 D3: a DSI panel's port beside the HDMI ones.
            "screen_port": lambda: [_port_label(p.connector) for p in _screen_ports()],
        },
        # A line under a USB DAC: what it reports it can do (George,
        # 2026-10-12). Worked out with the outputs, so asking costs nothing.
        # And under an HDMI port, what is on it and the sound it takes.
        option_notes={"output_device": lambda: {o.option: line for o in outputs.discover()
                                                if (line := _output_line(o))},
                      # ADR-0144: on a DAC that takes DSD, Fixed is what plays
                      # it natively - said where the choice is made.
                      VOLUME_KEY: lambda: _volume_notes(),
                      # ADR-0141 D4 (George, 2026-10-12: one tile, what is on
                      # each port beside its choice in the picker).
                      "screen_port": lambda: {_port_label(p.connector): _port_line(p.connector)
                                              for p in _screen_ports()}},
        # *Tested* beside an output tested here or reported working, and a
        # reported problem under it - as the screens and boards show them
        # (George, 2026-10-18).
        option_tags={"output_device": lambda: {o.option: "Tested" for o in outputs.discover() if o.shown_tested}},
        option_problems={"output_device": lambda: {o.option: o.problem for o in outputs.discover() if o.problem}},
        # The Release row's note: what the waiting or just-installed release
        # says changed (2026-10-01, George).
        notes={"software_update": updates.whats_new,
               # ADR-0197: which output Balance is for.
               "balance": lambda: _balance_note(),
               # ADR-0141 D5: why the jack is playing.
               "output_device": lambda: _standin_note(),
               "cable": cable.note,
               "sound_card_board": lambda: board_apply.note() or _reports_note(
                   "sound_card_board", hardware_report.board_reports(
                       outputs.resolve(settings_store.get("output_device")))),
               # ADR-0126 decision 5: what owners reported, on the screen row.
               "screen": lambda: _reports_note("screen", hardware_report.screen_reports(settings_store.get("screen"))),
               # The Lyrion server's first start says what it is doing.
               **({"lyrion-server.enabled": lambda: _lyrion_note(settings.value("lyrion-server.enabled") is True)}
                  if any(p.id == "lyrion-server" for p in settled) else {}),
               # ADR-0168: withdrawn or blocked by a read during the run, said
               # without waiting for a restart.
               **{f"{plugin.id}.enabled":
                  (lambda plugin_id=plugin.id, p=plugin: catalogue_note(
                      catalogue.pulled(plugin_id),
                      catalogue.summary(plugin_id) or settings_registry_line(p, "catalogue")))
                  for plugin in settled
                  if plugin.catalogue and plugin.enabled_row is None}},
        # Wired = something reads it (ADR-0035). The token is read on every
        # Popular lookup, so it takes effect as soon as it is typed.
        # Wired = something reads it, or something happens. `lms_server` is
        # read at the start (see `_chosen_server`), and saving it from
        # Settings restarts the core (its row's `restart: "core"`);
        # `timezone` and `reboot` act at once.
        # ADR-0047's rows are read where they are used: the two routes above
        # read the weather and wallpaper rows on every request, and the panel
        # reads the rest as it draws. None of them needs a callback, and all
        # of them are wired, because something reads every one.
        wired={"idle_url": None, "idle_timeout": None, "drawer_on_external": None,
               "drawer_autohide": None, "phone_touchpad": None, "pointer_speed": None,
               "pointer_style": None, "listenbrainz_token": None,
               # Text size: read by the panel as it draws (George, 2026-10-14).
               "text_size": None,
               # ADR-0201: read as a song starts, and by the screens.
               "progress_bar": lambda _value: waveforms.refresh(state_store.own()),
               # ADR-0171: the theme, read by the panel and phones as they draw.
               "theme": None,
               # ADR-0158 D5: the DSI panel's backlight, at once.
               "brightness": lambda value: standby_module.set_brightness(value),
               # ADR-0156: read where they are used - the address by the
               # dashboard's check, the button by the panel, the times by
               # the dashboard's schedule each tick.
               "dashboard_url": None, "dashboard_button": None,
               # ADR-0176: read by the page's route at each show; turned off,
               # the write's handler takes a page down.
               "ha_pages": None,
               "dashboard_schedule": None, "dashboard_times": None,
               # ADR-0118 B: read by the menus route and the panel's home.
               "lms_extended_nav": None,
               # ADR-0149: read by the panel, which shows the waiting home in
               # place of the library when it is off.
               "lms_library": None,
               # One choice for both (George, 2026-10-19): writes the two
               # above and keeps no value of its own, so it is always read
               # from them - part 2 writes them directly.
               "library_navigation": lambda value: _set_navigation(value),
               # ADR-0149: part 2 owed again - the phone opens on it, the
               # panel shows a code to it - until it is finished or put off.
               "personalise": lambda _=None: _personalise_owed(first=False),
               "fanart_key": None, "lms_server": None,
               # ADR-0059: read on every ask through `gate` and
               # `confidence_min`, so nothing has to happen on the write.
               "enrichment": None, "lyrics": None, "artwork_lookup": None,
               "confidence": None,
               "idle_screen": None, "idle_background": None,
               "background_brightness": None, "background_interval": None,
               "wallpaper_key": None, "wallpaper_topics": None,
               # ADR-0120: read on every fetch. Missed when they were added -
               # shown and refusing every write until 2026-10-05.
               "theaudiodb_key": None,
               "idle_weather": None,
               "weather_location": None, "idle_forecast": None,
               # ADR-0133: read when the next picture is chosen.
               "wallpaper_styles": None, "wallpaper_time_of_day": None,
               "wallpaper_seasons": None, "wallpaper_holidays": None,
               "waiting_clock": None,
               "idle_icons": None,
               # Finding 118: read by the idle screen as it draws the icons.
               "idle_icon_motion": None,
               # ADR-0133 amended 2026-10-11 (second): the idle screen's own
               # switch, and the home screen's background - all read by the
               # panel or the picture route as they are used.
               "idle_enabled": None,
               # ADR-0135: display standby. The schedule's rows are read where
               # the schedule is kept. The screen is put off on demand from the
               # phone's button (George, 2026-10-11: not a row as well).
               "standby_schedule": None, "standby_times": None, "standby_wake": None,
               "waiting_background": None, "waiting_background_brightness": None,
               "waiting_background_interval": None, "waiting_wallpaper_topics": None,
               "waiting_wallpaper_styles": None, "waiting_wallpaper_time_of_day": None,
               "waiting_wallpaper_seasons": None, "waiting_wallpaper_holidays": None,
               "viz_timeout": None, "viz_stop": None,
               # ADR-0022's handoff rows, wired 2026-09-25. Read where they
               # are used - the adapter at a takeover, the panel for the
               # transition screen - so none needs a callback.
               "restore_transport": None, "reclaim_lms": None,
               # The agent reads both per request; `bt_pairing` also needs
               # BlueZ told, because the capability is fixed when the agent
               # registers and `NoInputNoOutput` means BlueZ never asks.
               "bt_pairing": lambda mode: asyncio.ensure_future(_apply_pairing(mode)),
               "bt_autotrust": None,
               # ADR-0077's three source toggles, wired 2026-09-25. Off stops
               # and disables the renderer's unit, stops its adapter watching,
               # reports it unavailable and makes arbitration refuse it - a row
               # that only the panel honoured would not be a switch, because
               # all three sources are reachable without the panel.
               "lms_enabled": lambda _=None: asyncio.ensure_future(
                   _apply_renderer("lms")
               ),
               "spotify_enabled": lambda _=None: asyncio.ensure_future(
                   _apply_renderer("spotify")
               ),
               "bt_enabled": lambda _=None: asyncio.ensure_future(
                   _apply_renderer("bluetooth")
               ),
               # ADR-0180: off stops a station that plays; on waits for one.
               "radio_enabled": lambda _=None: asyncio.ensure_future(
                   _apply_renderer("radio")
               ),
               # Read when *Popular here* is asked for.
               "radio_country": None,
               # ADR-0077. Turning this on from the panel closes the panel; it
               # is reversible from a phone, and only from a phone.
               "headless": lambda value: asyncio.ensure_future(
                   _apply_headless(value)
               ),
               # ADR-0103: the journal kept on the card, or not.
               # ADR-0111: the pack for this screen, in or out.
               "visualiser_skins": lambda value: _skins_kick(),
               "debug_logs": lambda value: asyncio.ensure_future(
                   _apply_debug_logs(bool(value))
               ),
               # ADR-0152: read by /api at each request.
               "api_explorer": None,
               "show_transition": None, "handoff_duration": None,
               # ADR-0054 §5, amended 2026-09-28: read at each takeover that
               # hands a renderer its level.
               "start_max": None,
               # ADR-0052 §3: read on every map between a position and a
               # level, and re-applied here when it changes so the level
               # comes down at once if it is now above the ceiling.
               "max_ceiling": lambda _value=None: (_reapply_level(), _equaliser_republish()),
               # ADR-0054 §3's two curves, wired 2026-09-23. A change moves
               # the level under a slider that has not been touched, so it
               # is re-applied rather than waiting for the next change.
               "travel_curve": lambda _value=None: (_reapply_level(), _equaliser_republish()),
               # ADR-0197 C5: kept for each output in the equaliser's state, not
               # as one value; the row reads the output in use's again.
               "balance": lambda value: _stage_option("balance", value),
               "loudness": lambda value: _stage_option("loudness", value),
               "loudness_start": lambda value: _stage_option("loudness_start", value),
               "loudness_strength": lambda value: _stage_option("loudness_strength", value),
               "crossfeed": lambda value: _stage_option("crossfeed", value),
               # ADR-0046: chosen now, in force at the next legal moment.
               "output_mode": _choose_volume,
               # ADR-0055: rewrites output.conf, then restarts everything
               # that holds a PCM - including this daemon, which is how the
               # new card's control name gets picked up.
               "output_device": lambda _value=None: (
                   _restrict_for_chosen_output(), asyncio.ensure_future(_change_output()))[1],
               # Readonly: nothing to do on a write, and the value is the
               # live one below rather than the registry's literal.
               "volume_managed": None,
               # ADR-0051: read by the driver, through the file these write.
               "skin": publish_visualisation,
               "skin_rotate": publish_visualisation,
               # ADR-0195 C18: the skins in rotation, in the same file.
               "skin_rotation": publish_visualisation,
               # ADR-0096 as amended: the same file carries both.
               "skin_motion": publish_visualisation,
               "record_speed": publish_visualisation,
               "rotation_mode": publish_visualisation,
               "skin_corpus": apply_corpus,
               # ADR-0058. Two of the three are peppyalsa's and go in
               # `output.conf`; the third is PeppyMeter's own.
               "meter_smoothing": _apply_meter_smoothing,
               # ADR-0146: read by the meter service from the file, at once.
               "meter_follow": lambda value: meters.publish_needle_follow(
                   value if value is not None else settings.value("meter_follow")),
               "meter_gain": lambda value: meters.publish_gain(
                   value if value is not None else (settings.value("meter_gain") or 0)),
               "home_strip": None, "home_strip_count": None,
               "idle_clock": None,
               # George, 2026-09-28: read by the idle screen, asked in setup.
               "clock_format": None,
               "device_name": apply_device_name,
               "bt_discoverable": lambda mode: asyncio.ensure_future(
                   _apply_discoverable(mode)
               ),
               "timezone": lambda zone: asyncio.ensure_future(_set_timezone(zone)),
               # ADR-0059's two buttons. `start` refuses rather than queues
               # while the other is running - a queued button is a progress
               # bar that lies.
               # George, 2026-10-06: one tile - portraits and covers in one
               # walk, what it found shown in the tile.
               "sweep_all": lambda _=None: _start_sweep("all"),
               # Readonly, and listed here for the same reason
               # `volume_managed` is: it is how a row says it reports
               # something rather than nothing (ADR-0022's `version`).
               "version": None, "image_build": None,
               # ADR-0105 section 6. The updater runs in units of its own -
               # an install restarts the core - and reads `updates` and
               # `update_channel` itself; the core only starts it.
               "update_status": None,
               "update_check": lambda _=None: updates.start(updates.CHECK_UNIT),
               "update_install": lambda _=None: updates.start(updates.INSTALL_UNIT),
               "updates": None, "update_channel": None,
               "reboot": lambda _: asyncio.ensure_future(_reboot()),
               "factory_reset": lambda _: asyncio.ensure_future(_factory_reset(state_store)),
               # ADR-0109: a screen or rotation chosen is written for the
               # next start, and the device restarts on it - unless setup is
               # under way, which restarts by itself when it finishes.
               "screen": lambda value: _choose_screen(label=value),
               "sound_card_board": lambda value: _choose_board(value),
               "rotation": lambda value: _choose_screen(rotation=value),
               "screen_port": _choose_screen_port,
               # **ADR-0083.** A backup that stays on the device does not
               # survive the event it exists for, so this writes into a share
               # of its own. `restore` is the other half and is a `list` row -
               # its items are what is in that share, so one copied in from
               # another machine is offered too.
               "backup": lambda _=None: asyncio.ensure_future(_make_backup()),
               "restore": None,
               # ADR-0125: built and downloaded through its own route,
               # `POST /report`, which the browser saves as a file.
               "problem_report": None,
               # ADR-0126: through its own routes, `/hardware-report`.
               "hardware_report": None,
               # ADR-0123: its sheet changes the address through /network/cable.
               "cable": None,
               # ADR-0086: whatever the installed plugins brought. Wired
               # like any other row - something acts on it - and the thing
               # that acts is the plugin.
               **plugin_switches, **plugin_rows,
               # ADR-0100 as amended: Retry under a failed download.
               **{f"{plugin.id}.download": (lambda _value=None, p=plugin: asyncio.ensure_future(_retry_download(p)))
                  for plugin in settled if plugin.id in downloads},
               # ADR-0100, amended 2026-09-28: Remove, beside Retry.
               **{f"{plugin.id}.remove": (lambda _value=None, p=plugin: asyncio.ensure_future(_remove_download(p)))
                  for plugin in settled if plugin.id in downloads and not plugin.uploaded}},
        # **Phase 9 criterion 2.** These two act through
        # `POST /settings/{key}/items`, not through `set` - joining a network
        # and forgetting a device - so they are wired, and saying otherwise
        # made the panel mark two working rows `data-unwired`. `lms_server`
        # is a list too and is already in `wired` above, because something
        # also reads its value.
        lists={"wifi", "bt_trusted", "lyrion-server.shares", "lyrion-server.usb_folders"},
        on_change=state_store.bump_settings_revision,
    )
    # ADR-0190 C8: a plugin that stands in for a built-in source, switched
    # on, keeps that source off from the start - before any renderer runs.
    for stand_in in installed_plugins:
        if (stand_in.replaces and not stand_in.built_in
                and stand_in.id not in blocked_at_start and _switched_on(stand_in)):
            _stand_in(stand_in, True)
            logger.info("plugins: %s stands in for %s", stand_in.id, stand_in.replaces)

    # ADR-0115 decision 18: a 1 GB player is not offered the Lyrion server.
    lyrion_too_small = lyrion_memory.too_small(lyrion_memory.total_mb())
    if lyrion_too_small and any(p.id == "lyrion-server" for p in installed_plugins):
        settings.restrict("lyrion-server.enabled", {True: lyrion_too_small})

    # **Every plugin's environment** (ADR-0088). `/run` is tmpfs, so on a
    # fresh boot none of these files exists. The units that read them are
    # ordered after this daemon, but it is `Type=simple`: systemd started them
    # with its process, about ten seconds ago, so they read no file (#120).
    # Each one whose file is written new or changed now is restarted below if
    # it is running; a plugin whose values are unchanged gets no write and no
    # restart, so a core restart without a reboot touches no plugin.
    written = [plugin for plugin in installed_plugins if _plugin_env(plugin)]

    # **An uploaded plugin switched on is running once the core is**
    # (2026-10-12, a renderer uploaded to sofapi never ran): an upload
    # restarts the plugin's unit while this core does not know it yet - it
    # is refused, ends cleanly, and systemd has no failure to restart; the
    # core restarts next and knows it, but nothing started it again. So
    # whatever is switched on and not running is started here.
    for plugin in installed_plugins:
        if plugin.id in blocked_at_start:
            settings_store.set(f"{plugin.id}.enabled", False)
            await set_unit_enabled(plugin.unit, False)
    asyncio.ensure_future(asyncio.to_thread(_plugin_units_at_start, installed_plugins, written))

    # The fourth corpus word was `Random` until 2026-09-22 and is `All`
    # now; a device that stored the old one is moved over rather than left
    # holding a value its own row no longer offers.
    if settings.value("skin_corpus") == "Random":
        settings.set("skin_corpus", skins.ALL)


    # The driver starts with whatever this says, so it is written once here
    # rather than only on a change: a device that has never touched the three
    # rows still has to tell the renderer what they hold (ADR-0051 §1).
    publish_visualisation()

    # ADR-0045: the adapter's own switches, applied from the stored setting
    # rather than left to a shell script that could not express them, and
    # our own Agent1 so the question can reach the panel at all.
    pairing_agent = bluetooth_agent.Agent(
        # `to_json` here, not in the store: the agent publishes its own
        # object and the store holds what goes on the wire. Passing the
        # dataclass straight through made `json.dumps` raise inside the
        # broadcast, which took **every** state update with it for as long
        # as a request was open - not just the pairing field.
        publish=lambda request: _publish_pairing(request),
        # Read per request, not captured: changing either takes effect on
        # the next pair rather than on the next boot.
        confirm_required=lambda: settings.value("bt_pairing") != "PIN-free",
        should_trust=lambda: settings.value("bt_autotrust") is not False,
    )

    def _publish_pairing(request) -> None:
        """The request, and the screen it needs.

        **The visualiser is a separate process window, not a layer.** The
        panel can draw the pairing frame over its own idle screen because
        that is a div; it cannot draw over PeppyMeter, which is another
        X client entirely. A request arriving while the meter is up would
        be invisible for its whole thirty seconds and then lapse, with
        nothing on screen to explain it - ADR-0045's open question about
        what a request takes the screen from, answered: it takes it, and
        here is the half the panel cannot do for itself.

        `peppy` is assigned further down `main()`; a lambda would resolve
        it at call time and so does this, which is why the reference is
        safe despite reading like it is out of order.
        """
        state_store.set_pairing(request.to_json() if request is not None else None)
        if request is not None and request.state == "asking":
            # Off the loop: lowering the meter waits on wlrctl (review,
            # 2026-10-12).
            asyncio.ensure_future(peppy.request_async("hide"))
            # A request in standby was drawn under the black cover with the
            # output off, and expired unseen (review, 2026-10-12). `standby`
            # is assigned further down main(), before the agent registers.
            standby.used()
            if standby.may_be_dark:
                asyncio.ensure_future(standby.wake("pairing"))

    #: The agent's own bus, kept so the capability can be changed without a
    #: restart (ADR-0022's `bt_pairing`).
    pairing_bus: list = []

    async def _apply_pairing(mode: str) -> None:
        """Confirmation or PIN-free, applied now rather than at next boot.

        The capability is fixed when the agent registers, so this
        unregisters and registers again. George, 2026-09-25: *"confirmation
        is default, pin free as viable option."*
        """
        if not pairing_bus:
            return
        bus = pairing_bus[0]
        await bluetooth_agent.unregister(bus)
        await bluetooth_agent.register(
            bus, pairing_agent, bluetooth_agent.capability_for(mode)
        )

    async def _make_backup() -> None:
        """**Everything a flash destroys, into the Backups share** (ADR-0083).

        Off the loop: it reads the enrichment cache, which was 12 MB on
        George's device, and gzips it.
        """
        try:
            name = await asyncio.to_thread(
                backups.create, settings.value("device_name") or "gexis"
            )
        except Exception as exc:  # noqa: BLE001 - a backup is never fatal
            logger.warning("backup: failed: %s", exc)
            return
        logger.info("backup: %s", name)
        # The Restore row lists the share, so a new archive has to reach the
        # panel without it being reopened.
        state_store.bump_settings_revision()

    def renderer_enabled(renderer_id: str) -> bool:
        """**ADR-0077.** Whether that source is switched on.

        Unset reads as on: the rows default to true and an absent value is a
        device that has never been to Settings, not a device with no sources.
        A row that is not in `RENDERER_ROWS` - a plugin renderer, one day - has
        no switch and is always on.
        """
        if renderer_id == "lms" and not config.lms_host:
            # **No server, no LMS** (ADR-0107): nothing to connect to, and a
            # squeezelite left running would find a server by itself that the
            # core knows nothing about. Setup or Settings gives it one.
            return False
        row = RENDERER_ROWS.get(renderer_id)
        if row is None:
            return True
        return settings.value(row) is not False

    #: Set when a source row flips, so the run gates below re-read rather than
    #: poll. One event for all three: a wakeup is cheap and a gate that finds
    #: its own row unchanged goes straight back to waiting.
    sources_changed = asyncio.Event()

    async def _run_renderer(renderer_id: str, adapter, on_acquire, on_release) -> None:
        """**Run the adapter while its row is on, and not while it is off**
        (ADR-0077).

        The gate is here rather than inside the adapter because ADR-0013 says
        the three defaults implement the public plugin contract and are not
        special-cased - a plugin that read a settings row named after itself to
        decide whether to run would put that row in the contract. Whether a
        renderer runs at all is the core's business.

        Cancellation is the mechanism and it is safe to use: all three `run()`
        methods catch `Exception`, not `BaseException`, so a cancel propagates
        out of their retry loops instead of being swallowed and retried, and
        each closes its connection on the way out (an `async with`, or
        Bluetooth's `finally`). It also settles what would otherwise be permanent noise - with
        `go-librespot` stopped, the Spotify adapter's watch retries every five
        seconds forever, logging a warning each time.
        """
        task: asyncio.Task | None = None

        def ended(done: asyncio.Task) -> None:
            # **A watch that ends on its own is said, and started again**
            # (code review, 2026-10-12): kept here, it never had its exception
            # retrieved, so nothing reached the journal and the source stopped
            # being watched until a restart. Woken in 5 s, so one that keeps
            # ending cannot spin.
            if done.cancelled():
                return
            logger.error("sources: %s's watch ended (%r); starting it again in 5s",
                         renderer_id, done.exception())
            asyncio.get_running_loop().call_later(5, sources_changed.set)

        try:
            while True:
                wanted = renderer_enabled(renderer_id)
                if task is not None and task.done():
                    task = None
                if wanted and task is None:
                    logger.info("sources: %s is on, watching", renderer_id)
                    task = asyncio.ensure_future(adapter.run(on_acquire, on_release))
                    task.add_done_callback(ended)
                elif not wanted and task is not None:
                    logger.info("sources: %s is off, stopping its watch", renderer_id)
                    task.cancel()
                    # The adapter is gone, so nothing will report this itself.
                    # Said here rather than left at whatever it was, or the
                    # panel keeps offering a source that is switched off.
                    state_store.set_available(renderer_id, False)
                    task = None
                sources_changed.clear()
                await sources_changed.wait()
        finally:
            if task is not None:
                task.cancel()

    #: One change at a time per source, and the switch read again once it is
    #: that change's turn - as `plugin_unit_locks` does for a plugin's (code
    #: review, 2026-10-12: Bluetooth off and on within a few seconds left the
    #: slower "off" task disabling the setup unit and powering the radio down
    #: after the "on" had finished, under a switch that said on).
    renderer_locks: dict[str, asyncio.Lock] = {}

    async def _apply_renderer(renderer_id: str) -> None:
        """A source row was written: make the device match it (ADR-0077).
        The last tap wins."""
        async with renderer_locks.setdefault(renderer_id, asyncio.Lock()):
            await _apply_renderer_now(renderer_id)

    async def _apply_renderer_now(renderer_id: str) -> None:
        on = renderer_enabled(renderer_id)
        adapter = adapters.get(renderer_id)
        if adapter is None:
            return
        # The unit first. Off, this stops the renderer and keeps it stopped
        # across a reboot; on, it starts it and asks for it at the next boot
        # too. Both are idempotent, so a row rewritten to the value it already
        # had is a no-op rather than a restart.
        if renderer_id in CORE_STARTED:
            # ADR-0180: never enabled; off stops what plays, on waits for a
            # station to be played.
            if not on:
                await adapter.release()
        else:
            await set_unit_enabled(adapter.unit_name, on)
        if renderer_id == "bluetooth":
            await set_unit_enabled(BLUETOOTH_SETUP_UNIT, on)
            bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
            try:
                await bluetooth_adapter_state.set_powered(bus, on)
                if on:
                    # Powering up does not restore what the row asked for, and
                    # `gexis-bluetooth-setup.service` may not have re-run yet.
                    await bluetooth_adapter_state.apply_discoverable(
                        bus, settings.value("bt_discoverable") or bluetooth_adapter_state.DEFAULT_MODE
                    )
            finally:
                bus.disconnect()
        if not on:
            # **The renderer that was switched off must not stay the active
            # one** (found on the panel 2026-09-25, building ADR-0079: with
            # Spotify switched off mid-track, Now Playing went on showing its
            # track indefinitely). Its adapter's watch is cancelled below, so
            # the `inactive` event that would normally release the device
            # never arrives - nobody is left to report it. Said here instead,
            # which is what the adapter would have said.
            #
            # `relinquish` is ignored unless this renderer is still the active
            # one, so this is safe whatever was holding the device.
            await supervisor.relinquish(renderer_id)
            state_store.set_available(renderer_id, False)
        # Last, so the watch starts against a unit that is already running and
        # stops after the unit it was watching has gone.
        sources_changed.set()

    async def _apply_headless(headless) -> None:
        """**ADR-0077: `headless` turns off three units, not one.**

        Turning this on from the panel closes the panel - that is the row doing
        what it says, and it is reversible from a phone. The kiosk unit's own
        `ExecStopPost` puts the text console back, so the screen shows a
        console rather than a black panel nobody can tell from a failed boot.
        """
        wanted = not headless
        logger.info("display: headless=%s, local screen %s", bool(headless), "on" if wanted else "off")
        for unit, now in SCREEN_UNITS:
            await set_unit_enabled(unit, wanted, now=now)

    async def _apply_debug_logs(on: bool) -> None:
        """**ADR-0103.** Keep the journal on the card, or stop and delete it.
        Off the loop: it restarts `systemd-journald` and may delete a folder."""
        try:
            await asyncio.to_thread(journal.apply, on)
        except Exception:  # noqa: BLE001 - a switch that failed says so in the log
            logger.exception("journal: could not apply debug_logs=%s", on)

    async def _reconcile_debug_logs() -> None:
        """At startup the device follows the switch (ADR-0103 §4, as ADR-0077
        does for the others): a restore brings back the setting, not the file.
        Only a disagreement is acted on, so a fresh image restarts nothing."""
        # The keep-the-log-after-a-reset drop-in is gone (ADR-0132's
        # amendment of 2026-10-10, removed for the first public release); a
        # player reset under 0.10.x may still hold it, and its logs then go
        # with the check below.
        Path("/etc/systemd/journald.conf.d/61-gexis-after-reset.conf").unlink(missing_ok=True)
        on = settings.value("debug_logs") is True
        if not journal.matches(on):
            logger.info("journal: debug_logs is %s and the device disagrees; applying", on)
            await _apply_debug_logs(on)

    async def _reconcile_sources() -> None:
        """**Make the device match the rows at startup** (ADR-0077, as amended
        2026-09-26).

        **In both directions, and only where they disagree.** The settings and
        the units' enablement are stored in different places - the database and
        `/etc/systemd` - and a restore brings back only the first. Found when
        one did: `plexamp.enabled` came back on beside a unit the image ships
        disabled, and Plexamp was missing until the switch was flipped by hand.
        The first version enforced *off* only, reasoning that *on* is what the
        image ships; that was never true of a plugin.

        Only a disagreement is acted on, because the switch's own path does
        more than `enable --now` - Bluetooth's re-runs power-up and
        discoverability on top of `_bluetooth_setup`. A plugin switch nobody
        has touched reads the unit's own state, so it cannot disagree, and a
        fresh image stays as it ships.
        """
        wanted: dict[str, tuple[bool, object]] = {}
        for renderer_id in RENDERER_ROWS:
            adapter = adapters.get(renderer_id)
            # ADR-0180: a unit the core starts for a station is never enabled,
            # so it cannot disagree with its switch.
            if adapter is not None and renderer_id not in CORE_STARTED:
                wanted[adapter.unit_name] = (
                    renderer_enabled(renderer_id),
                    lambda r=renderer_id: _apply_renderer(r),
                )
        # ADR-0198 F22: a plugin the registry refused has no switch; its unit
        # is left as it is.
        for plugin in settled:
            if plugin.enabled_row is None:
                on = settings.value(f"{plugin.id}.enabled") is not False
                wanted[plugin.unit] = (on, lambda p=plugin, on=on: _apply_plugin_unit(p, on))
        headless = bool(settings.value("headless"))
        wanted[SCREEN_UNITS[0][0]] = (not headless, lambda h=headless: _apply_headless(h))

        units = {unit: on for unit, (on, _) in wanted.items()}
        for unit in await asyncio.to_thread(disagreeing_units, units):
            on, apply = wanted[unit]
            logger.info("sources: %s is %s at startup and its switch says %s, enforcing",
                        unit, "disabled" if on else "enabled", "on" if on else "off")
            await apply()

    async def _bluetooth_setup() -> None:
        # ADR-0077: nothing advertises a radio the row says is off. The agent
        # below still registers - it costs nothing, and turning the row back on
        # then has one rather than pairing falling back to whatever BlueZ's
        # default answers.
        if renderer_enabled("bluetooth"):
            await _apply_discoverable(
                settings.value("bt_discoverable") or bluetooth_adapter_state.DEFAULT_MODE, attempts=10
            )
        bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        pairing_bus.append(bus)
        await bluetooth_agent.register(
            bus,
            pairing_agent,
            bluetooth_agent.capability_for(settings.value("bt_pairing")),
        )
        async def _bluez_back() -> None:
            # BlueZ keeps agents in memory only: a restarted bluetoothd has
            # forgotten ours and the adapter's switches (review, 2026-10-12).
            if renderer_enabled("bluetooth"):
                await _apply_discoverable(
                    settings.value("bt_discoverable") or bluetooth_adapter_state.DEFAULT_MODE, attempts=10
                )
            await bluetooth_agent.register(
                bus, pairing_agent, bluetooth_agent.capability_for(settings.value("bt_pairing"))
            )

        await bluetooth_agent.follow_bluez(bus, _bluez_back)
        # The bus stays open for the process: an agent whose connection
        # closes is unregistered by BlueZ, silently, and pairing goes back
        # to whatever answered before.
        await bus.wait_for_disconnect()

    asyncio.ensure_future(_reconcile_sources())

    async def _reopen_the_rewritten_chain(card: str) -> None:
        """**A renderer already running keeps the chain it opened with**
        (Finding 135): sofapi's squeezelite, running since the evening
        before, played on through `meter → softvol` after `output.conf` had
        been rewritten at this core's start, through a stop and a new play -
        alsa-lib did not read the file again. So the renderers are restarted,
        as a change of output restarts them (ADR-0055 §2): once the card is
        free, never under something playing, and after the sources have
        been made to match their rows."""
        await asyncio.sleep(5)
        while await asyncio.to_thread(outputs.card_running, card):
            await asyncio.sleep(30)
        logger.info("outputs: restarting the renderers so they read the rewritten output.conf")
        await _restart_renderers()

    if chain_rewritten and chosen_output is not None:
        asyncio.ensure_future(_reopen_the_rewritten_chain(chosen_output.card))
    asyncio.ensure_future(_reconcile_debug_logs())
    asyncio.ensure_future(_watch_components())
    asyncio.ensure_future(_bluetooth_setup())

    # Phase 5 criteria 6 and 8 (ADR-0036). The meter process keeps running
    # whether or not it is on screen; this only raises and lowers it.
    # **Minutes, and read per tick** (9h). The row is in minutes because the
    # design draws it that way and because a number nobody can see the unit
    # of is a number nobody can set; reading it through a callable means a
    # change from the phone lands on the next tick rather than the next
    # restart.
    def _number(key: str) -> float | None:
        """A number row's value, or None when it is unset - the shape
        `max_ceiling` wants (ADR-0052 §3)."""
        try:
            value = settings.value(key)
        except Exception:  # noqa: BLE001 - a row that is not there is None
            return None
        return None if value is None else float(value)

    def minutes(key: str, fallback: float):
        def read() -> float:
            value = settings.value(key)
            return float(value) * 60 if value else fallback
        return read

    peppy_screen = PeppyScreen(
        runtime_dir=config.peppy_runtime_dir,
        wayland_display=config.peppy_wayland_display,
    )
    # ADR-0101: the phone's visualiser toggle says what the panel shows.
    peppy_screen.on_change = lambda shown: state_store.set_panel(visualiser=shown)

    # ADR-0135: display standby. The panel and the phones learn it from the
    # panel state; the visualiser goes down with the screen.
    def _standby_published(off: bool, reason: str | None) -> None:
        state_store.set_panel(standby=off)
        if off and peppy_screen.visible:
            asyncio.ensure_future(peppy_screen.hide_async())

    standby = Standby(publish=_standby_published)
    # ADR-0135: the owner's standby times. Their rows are read each tick.
    async def _reconcile_standby() -> None:
        from .standby import read_output
        # ADR-0158 D5: the brightness set, at every start - the kernel's
        # driver starts the backlight at its full.
        if standby_module.screen_backlight() is not None:
            standby_module.set_brightness(settings.value("brightness"))
        try:
            await standby.reconcile(await read_output(), standby_schedule.inside_now())
        except Exception:  # noqa: BLE001 - a screen check is no reason to stop
            logger.exception("standby: could not read the screen at start")

    # ADR-0156: a Home Assistant dashboard on the screen. It takes the
    # visualiser down when it comes up - one screen - and keeps it from
    # coming up by itself while it is there (decision 3).
    def _dashboard_published(shown: bool, by: str | None) -> None:
        state_store.set_panel(dashboard={"shown": shown, "by": by})
        if shown and peppy_screen.visible:
            asyncio.ensure_future(peppy_screen.hide_async())

    dashboard = Dashboard(publish=_dashboard_published)

    # ADR-0176: a page from Home Assistant on the screen, for a while. It
    # wakes a screen in standby and minimises the visualiser (not stopped,
    # so it comes back at once), and puts both back when it goes - unless a
    # person asked the panel for something else (P5, P6).
    async def _page_prepare() -> dict:
        token = {"standby": standby.off, "reason": standby.reason,
                 "visualiser": peppy_screen.visible}
        if standby.off:
            await standby.wake("page")
        if peppy_screen.visible:
            await peppy_screen.hide_async()
        return token

    async def _page_restore(token: dict, back: bool) -> None:
        if not back:
            return
        if token.get("standby"):
            await standby.sleep(token.get("reason") or "asked")
        elif token.get("visualiser"):
            await peppy.request_async("show")

    def _pages_on() -> bool:
        return settings.value("ha_pages") is True and settings.value("headless") is not True

    ha_page = HaPage(lambda state: state_store.set_panel(page=state),
                     prepare=_page_prepare, restore=_page_restore, heat=read_heat,
                     available=_pages_on, preload_path=PAGE_PRELOAD_PATH)
    state_store.set_panel(page=ha_page.state(), pages=_pages_on())
    # ADR-0157: the phone's taps and typing made real over a framed page,
    # in the panel's session - the same one the visualiser's wlrctl reaches.
    panel_input = PanelInput(runtime_dir=config.peppy_runtime_dir,
                             wayland_display=config.peppy_wayland_display)
    state_store.set_panel(dashboard={"shown": False, "by": None}, dashboard_time=False)
    dashboard_schedule = DashboardSchedule(
        dashboard, lambda key: settings.value(key),
        lambda inside: state_store.set_panel(dashboard_time=inside))

    standby_schedule = Schedule(
        standby, lambda key: settings.value(key),
        lambda: state_store.state.metadata.transport == "playing",
        # Not over Keep this screen? (Finding 125 #17, 2026-10-14), nor
        # under a page from Home Assistant: it waits for the page (ADR-0176 P5).
        blocked=lambda: state_store.state.screen_confirm is not None or ha_page.shown)
    peppy = PeppyController(
        peppy_screen,
        UnattendedPlayback(
            minutes("viz_timeout", 600),
            stop_after_s=minutes("viz_stop", 300),
        ),
        # ADR-0055 §6: nothing raises a screen this output cannot feed.
        has_levels=lambda: state_store.state.meters,
        # ADR-0135: nor one that is in standby; nor under a page from Home
        # Assistant, which puts it back when it goes (ADR-0176 P5).
        blocked=lambda: standby.off or ha_page.shown,
        # ADR-0156 as amended 2026-10-22: a show - asked for or the timer's -
        # takes the Home Assistant dashboard down and comes up in its place.
        before_show=lambda: dashboard.hide("visualiser"),
    )

    # **ADR-0055 §5.** An output with no volume control takes the choice
    # away, so the row says Fixed and refuses a write rather than offering
    # one that cannot be honoured. The user's own choice is never
    # overwritten - the lock sits *over* the stored value - so switching
    # back to an output that can attenuate hands it straight back.
    _restrict_output_mode(card_output)
    # The stored choice in force from the start - Fixed included, which was
    # only ever applied when an output forced it (found 2026-10-07).
    if fixed_wanted["value"]:
        asyncio.ensure_future(_apply_output_mode())
    elif standing_in and volume_mode(settings_store.get(VOLUME_KEY), card_output) == FIXED:
        # ADR-0198 F1: standing in for an output on Fixed, its control held
        # whatever it had - full scale, after Fixed on it before.
        start_raw = level_after_fixed(None, _number("start_max"))
        if start_raw is not None:
            asyncio.ensure_future(volume_bridge.write_hardware(start_raw))
    # ADR-0198 F1: what this start put in force, which the stand-in watcher
    # measures against - an output found before its first look (a DAC
    # enumerating late) was taken for one already in force.
    output_seen["value"] = (settings.value("output_device"), card_output.card if card_output else None, standing_in)

    meters_chain["ok"] = meters_available
    _publish_meters()

    previous_active = state_store.state.active
    previous_playing = state_store.state.metadata.transport == "playing"

    async def _find_cover(renderer_id: str, metadata) -> None:
        """**The cover for a track the renderer sent none for** (ADR-0081).

        Through the same `EnrichmentService` and cache the panel's
        `/enrichment` route uses, so the panel's own request - which arrives a
        moment later for the same track and asks every provider - is answered
        from the cache rather than repeating this.
        """
        key = TrackKey.of(metadata)
        for attempt in range(COVER_LOOKS):
            # The track may have changed while the last look was in flight.
            # `set_found_artwork` keys on the track so a late answer cannot
            # apply to the wrong one, but there is no point asking again.
            current = state_store.state
            if current.active != renderer_id or TrackKey.of(current.metadata) != key:
                return
            pending: list[str] = []
            try:
                found = await enrichment.for_track(key, renderer=renderer_id,
                                                   only=ARTWORK_PROVIDERS,
                                                   pending=pending)
            except Exception as exc:  # noqa: BLE001 - a lookup is never fatal
                logger.warning("cover: could not look one up for %r: %s", key.title, exc)
                return
            # **`for_track` answers with what it has after `WAIT_S` and lets
            # the slow ones finish behind it.** Found on the device
            # 2026-09-25: the first ask returned nothing and logged "coverart
            # is still going", the provider cached its answer a moment later,
            # and nobody ever asked again - so the cover existed on this
            # device and the meter still drew none. The panel already looks
            # back for exactly this reason (`enrichment.js`); the daemon has
            # to as well, or it is the panel's fallback all over again.
            if found.album_art or not pending:
                break
            if attempt + 1 < COVER_LOOKS:
                await asyncio.sleep(COVER_LOOK_BACK_S)
        state_store.set_found_artwork(renderer_id, metadata, found.album_art)

    def follow_playback(state) -> None:
        nonlocal previous_active, previous_playing
        # ADR-0135: music starting wakes a screen in standby.
        playing = state.metadata.transport == "playing"
        if playing and not previous_playing and standby.may_be_dark:
            asyncio.ensure_future(standby.wake("music"))
        previous_playing = playing
        # ADR-0018/0046: a mode change waits for playback to stop, and this
        # is where stopping is noticed.
        if fixed_wanted["value"] != fixed_now["value"]:
            asyncio.ensure_future(_apply_output_mode())
        if state.active != previous_active:
            previous_active = state.active
            peppy.on_active_change(state.active)
        peppy.on_metadata(state.metadata)

    state_store.subscribe(follow_playback)


    # What the Peppy screen draws (criterion 7). A separate file from
    # currentsong.txt, which is moOde's format for moOde's readers.
    peppy_writer = PeppyMetadataWriter(stand_ins={p.id: p.replaces for p in installed_plugins if p.replaces})
    state_store.subscribe(peppy_writer.write)

    # Phase 7 (ADR-0038): the same server, and the same player, the renderer
    # adapter talks to. Radio shares its HTTP session.
    # LMS's own artist photos and biographies, where the server has the
    # plugin (ADR-0040 §1). Shares the library's HTTP session.
    enrichment_cache = Cache()
    library = LmsLibrary(config.lms_host, config.lms_port, player_id=lambda: lms.player_id,
                         # ADR-0059: fanart covers the sweep found, LMS's otherwise.
                         store=enrichment_cache)
    # ADR-0071: a queue this daemon changed is re-read at once, instead of
    # waiting about 1.2s for LMS to report back something we just did.
    library.on_queue_changed(lms.queue_changed_by_us)
    # ADR-0191 C9: a scan the core sees is told to the panel, which holds
    # Home's ids until then.
    library.on_library_changed(state_store.bump_library_revision)
    # ADR-0022's `restore_transport`, wired 2026-09-25. Read at the moment
    # of the takeover rather than held, so a change takes effect without a
    # restart. `settings` is built below, hence the late binding.
    lms.on_restore_transport(lambda: settings.value("restore_transport"))
    # A play on a player already on takes the device only while nothing
    # holds it (after a group in Lyrion's sync: no power-on edge).
    lms.on_device_idle(lambda: supervisor.active is None)
    artistinfo = LmsArtistInfo(library.rpc, f"http://{config.lms_host}:{config.lms_port}",
                               store=enrichment_cache)
    # George, 2026-10-12 (answer 8): LMS's own answers in the enrichment
    # cache carry its ids too, so a rescan or another server drops them.
    artistinfo.on_forget(lambda: enrichment_cache.forget_providers(
        LmsArtistProvider.name, LmsReleaseProvider.name))
    # George, 2026-10-12 (answer 6): the cache grows only as far as the card
    # can afford - looked at now and hourly, off the event loop, never the
    # playing track's answers.
    asyncio.ensure_future(enrichment_cache.keep_tidy(
        lambda: TrackKey.of(state_store.state.metadata)))

    # ADR-0112: the playing artist's photos for the skins' fanart frame -
    # LMS's own tracks by id, any other source by an exact LMS name - fetched
    # on the artist's change and for the next track's artist ahead of it.
    fanart_session: dict[str, aiohttp.ClientSession] = {}

    async def _fanart_download(url: str) -> bytes | None:
        session = fanart_session.get("s")
        if session is None or session.closed:
            session = fanart_session["s"] = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))
        try:
            async with session.get(url) as response:
                return await response.read() if response.status == 200 else None
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            logger.info("fanart: %s not fetched (%r)", url, exc)
            return None

    # Finding 125 #22: the photos on disk are kept by LMS artist id, so they
    # go by the artist photos' own check when a rescan or another server
    # gives an id to someone else.
    fanart = Fanart(library.rpc, _fanart_download, f"http://{config.lms_host}:{config.lms_port}",
                    before=artistinfo.check_scope)
    artistinfo.on_renumber(fanart.drop)
    fanart_follow = {"key": None, "next": None}

    async def _fanart_for(state) -> None:
        key = fanart_follow["key"]
        paths = await fanart.for_artist(
            state.metadata.artist, lms.current_artist_id if state.active == "lms" else None)
        if fanart_follow["key"] != key:
            return  # the artist changed while this was fetched
        peppy_writer.fanart = [str(p) for p in paths]
        peppy_writer.write(state_store.state)

    async def _fanart_ahead(name: str) -> None:
        await fanart.for_artist(name)

    def follow_fanart(state) -> None:
        key = (state.active, state.metadata.artist)
        if key != fanart_follow["key"]:
            fanart_follow["key"] = key
            # Never the last artist's photos over this one's track: this runs
            # after the writer's own subscription, so it writes again.
            if peppy_writer.fanart:
                peppy_writer.fanart = []
                peppy_writer.write(state)
            if state.metadata.artist:
                asyncio.ensure_future(_fanart_for(state))
        upcoming = (next_track(state) or {}).get("artist")
        if upcoming and upcoming != fanart_follow["next"]:
            fanart_follow["next"] = upcoming
            asyncio.ensure_future(_fanart_ahead(upcoming))

    state_store.subscribe(follow_fanart)

    # ADR-0115: the Lyrion server's music folders - the Music folder, USB
    # disks, network shares - kept in its own list while it is switched on.
    lyrion_shares = LyrionShares(settings_store)
    # ADR-0115 decision 23: what Lyrion reads from each USB drive.
    lyrion_usb = UsbFolders(settings_store)
    try:
        lyrion_shares.migrate()  # ADR-0115 decision 15: passwords out of the store
    except Exception:  # noqa: BLE001 - the shares still mount from what is there
        logger.exception("lyrion: moving share passwords out of the store failed")

    async def _lyrion_rpc(command: list) -> dict:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.post("http://127.0.0.1:9000/jsonrpc.js",
                                    json={"id": 1, "method": "slim.request", "params": ["", command]}) as r:
                return (await r.json(content_type=None)).get("result") or {}

    lyrion_wake = asyncio.Event()
    lyrion_watch = lyrion_memory.Watch()
    lyrion_reads = lyrion_stage.Reads()
    #: ADR-0115 decision 12: asked once, through Lyrion's own plugin page; a
    #: restart loads them; asked again if they are still missing ten minutes
    #: on. Once they are all in, never again - one removed later stays removed.
    lyrion_asked = {"at": None, "restarted": False}

    async def _lyrion_addons() -> None:
        """**Installed means on disk, not ticked** (found on George's player,
        2026-10-03): Lyrion ticks an add-on's box as soon as it is asked and
        installs it only at its next start. Ticked was taken for installed,
        the restart never came, and Lyrion was left drawing a Material skin
        it did not have - a page with no skin at all. So: asked, restarted
        after LYRION_ADDONS_RESTART_S, and done only once every one is in
        its folder - and only then is Material made the skin."""
        if LYRION_ADDONS_DONE.exists():
            return
        have = await _lyrion_addons_in()
        # **Material as soon as it is in** (sofapi, 2026-10-19): Radio Now
        # Playing's download failed Lyrion's own check ("digest does not
        # match"), and waiting for all three left the server without its
        # skin and the checklist on step 3. The others are asked again.
        if have["MaterialSkin"] and not lyrion_asked.get("skin"):
            await _lyrion_rpc(["pref", "skin", "material"])
            lyrion_asked["skin"] = True
            logger.info("lyrion: Material Skin is in; it is the skin")
        if all(have.values()):
            LYRION_ADDONS_DONE.parent.mkdir(parents=True, exist_ok=True)
            LYRION_ADDONS_DONE.touch()
            logger.info("lyrion: add-ons installed (%s)", ", ".join(lyrion_addons.WANTED))
            state_store.bump_settings_revision()  # its switch stops saying "Setting up"
            return
        now = time.monotonic()
        if lyrion_asked["at"] is None or now - lyrion_asked["at"] > LYRION_ADDONS_RETRY_S:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
                async with session.get("http://127.0.0.1:9000" + lyrion_addons.PAGE) as r:
                    page = await r.text(errors="replace")
                missing = lyrion_addons.missing(page)
                if missing:
                    action, fields = lyrion_addons.submission(page)
                    async with session.post("http://127.0.0.1:9000" + action, data=fields) as r:
                        logger.info("lyrion: asked Lyrion to install %s (%s)", ", ".join(missing), r.status)
            # Ticked now, by us or before: they are installed at the restart.
            lyrion_asked.update(at=now, restarted=False)
            return
        if not lyrion_asked["restarted"] and now - lyrion_asked["at"] > LYRION_ADDONS_RESTART_S:
            lyrion_asked["restarted"] = True
            logger.info("lyrion: restarting it to install its add-ons")
            await asyncio.create_subprocess_exec("systemctl", "restart", "gexis-lyrion.service")

    async def _material_served() -> bool:
        """**Material is in once Lyrion serves it** (George, 2026-10-19: the
        server's page still showed the old design after the step said done).
        Its folder is there seconds before Lyrion, restarting to load it,
        answers - 7 s on sofapi; `/material/` is Material's own page, a 404
        until it is loaded."""
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
                async with session.get("http://127.0.0.1:9000/material/") as r:
                    return r.status == 200
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return False

    async def _lyrion_addons_in() -> dict:
        """Each add-on in its folder - Material only once it is served too."""
        have = {name: (LYRION_PLUGINS / name).is_dir() for name in lyrion_addons.WANTED}
        if have["MaterialSkin"] and not lyrion_asked.get("served"):
            lyrion_asked["served"] = await _material_served()
        have["MaterialSkin"] = have["MaterialSkin"] and bool(lyrion_asked.get("served"))
        return have

    def _set_lyrion_stage(status) -> None:
        """ADR-0115 decision 28: the stage from what `serverstatus` answered
        (None: no answer), published when it changes."""
        located = lyrion_located(settings.value, lyrion_shares, lyrion_usb)
        addons = ({name: True for name in lyrion_addons.WANTED} if LYRION_ADDONS_DONE.exists()
                  else {name: (LYRION_PLUGINS / name).is_dir() for name in lyrion_addons.WANTED})
        if not LYRION_ADDONS_DONE.exists():
            # Material only once Lyrion serves it (`_lyrion_addons_in`).
            addons["MaterialSkin"] = addons["MaterialSkin"] and bool(lyrion_asked.get("served"))
        now_stage = lyrion_stage.stage(status is not None, addons, status, located,
                                       chosen=lyrion_chosen(settings.value, lyrion_shares, lyrion_usb))
        # **A read that ends, or never comes, with nothing found** (the
        # review of 1.16.1): an empty share or USB folder leaves no mark.
        if status is not None and lyrion_reads.nothing_found(now_stage["phase"]):
            now_stage = lyrion_stage.found_nothing(now_stage)
        # **A slow answer is not a new start** (George, 2026-10-19: the
        # checklist went back and forth between steps 2 and 3): once
        # Lyrion has answered, a missed answer - its add-ons' restart, a
        # scan starting - keeps the step it is on.
        if status is None and lyrion_stage.CURRENT.get("phase") not in (None, "starting"):
            now_stage = dict(lyrion_stage.CURRENT)
        # **A first read stays one until it ends** (George, 2026-10-19: the
        # panel went from the add-ons to the library): Lyrion counts songs
        # as it finds them, so "no songs yet" ended the first read with its
        # first song, and the plate with it.
        if lyrion_stage.CURRENT.get("first") and now_stage["phase"] in ("waiting", "scanning"):
            now_stage["first"] = True
        if now_stage != lyrion_stage.CURRENT:
            if now_stage["phase"] != lyrion_stage.CURRENT.get("phase"):
                logger.info("lyrion: %s", now_stage["label"].lower())
            lyrion_stage.CURRENT.clear()
            lyrion_stage.CURRENT.update(now_stage)
            # The Lyrion Server heading in Settings: working, then Ready.
            try:
                if now_stage["phase"] == "ready":
                    settings.indicate("lyrion-server.enabled", "ok", now_stage["label"])
                elif now_stage["phase"] == "scanning" and now_stage.get("share") is not None:
                    settings.indicate("lyrion-server.enabled", "wait", f"Reading {round(now_stage['share'] * 100)} %")
                else:
                    settings.indicate("lyrion-server.enabled", "wait", now_stage["label"])
            except Exception:  # noqa: BLE001 - a heading that cannot say it is no reason to stop
                logger.debug("lyrion: indicator not set", exc_info=True)
            _publish_components()
            state_store.bump_settings_revision()

    async def _lyrion_folders_loop() -> None:
        """Shares mounted while the server is on and unmounted while it is
        off; then its folders brought up to date. Woken early when a share
        is added or forgotten."""
        first_pass = True
        while True:
            # ADR-0115 decision 28: every few seconds while Lyrion is still
            # getting ready, so the page follows it closely - and the first
            # pass at once (George, 2026-10-19: after part 2's core restart
            # the stage came 27 s late, and the panel showed the plain
            # waiting screen meanwhile).
            settled = lyrion_stage.CURRENT.get("phase") == "ready"
            if not first_pass:
                try:
                    await asyncio.wait_for(lyrion_wake.wait(), LYRION_FOLDERS_S if settled else LYRION_STAGE_S)
                except asyncio.TimeoutError:
                    pass
            first_pass = False
            lyrion_wake.clear()
            on = settings.value("lyrion-server.enabled") is True
            # George, 2026-10-19: USB drives cannot be switched on while no
            # drive is plugged in (switched on already, it stays: its folders
            # are kept 7 days). Woken when a drive comes: the next pass.
            try:
                plugged = await asyncio.to_thread(lyrion_usb.plugged)
                settings.restrict("lyrion-server.usb", {} if plugged else {True: "No USB drive plugged in"})
            except Exception:  # noqa: BLE001 - a row left as it was is no reason to stop the loop
                logger.debug("lyrion: usb switch not checked", exc_info=True)
            if on:
                # The stage first, before the shares are mounted and the
                # folders synced - those take seconds on a first pass.
                try:
                    early = await _lyrion_rpc(["serverstatus", 0, 0])
                except Exception:  # noqa: BLE001 - not answering yet is a stage too
                    early = None
                _set_lyrion_stage(early)
            if not on and lyrion_stage.CURRENT:
                lyrion_stage.CURRENT.clear()
                try:
                    settings.indicate("lyrion-server.enabled", None)
                except Exception:  # noqa: BLE001
                    pass
                _publish_components()
            try:
                if on:
                    await asyncio.to_thread(lyrion_shares.mount_all, lyrion_shares.all())
                else:
                    await asyncio.to_thread(lyrion_shares.unmount_all)
            except Exception:  # noqa: BLE001 - one bad share must not stop the rest
                logger.exception("lyrion: shares")
            if not on:
                continue
            # **A new server reads its music after its add-ons** (George,
            # 2026-10-19: the plate went from the add-ons straight to done):
            # given its folders at once, it read them while it was still
            # adding its add-ons - step 3 on the plate - and again after the
            # restart that loads them. Its folders wait for Material, at most
            # LYRION_FOLDERS_HOLD_S from the first pass that held them (no
            # internet, say), so the steps run in their order.
            held_since = lyrion_asked.setdefault("held_since", time.monotonic())
            if not (LYRION_ADDONS_DONE.exists() or lyrion_asked.get("served")
                    or time.monotonic() - held_since > LYRION_FOLDERS_HOLD_S):
                try:
                    await _lyrion_addons()
                except Exception as exc:  # no internet yet, or the server is busy
                    logger.debug("lyrion: add-ons not checked (%r)", exc)
                if not (LYRION_ADDONS_DONE.exists() or lyrion_asked.get("served")):
                    if not lyrion_asked.get("held"):
                        lyrion_asked["held"] = True
                        logger.info("lyrion: its folders wait for its add-ons")
                    continue
            try:
                # ADR-0115 decisions 20 and 23: the locations switched on.
                usb_chosen = (lyrion_usb.paths(lyrion_usb.all())
                              if settings.value("lyrion-server.usb") is True else [])
                await lyrion_folders.sync(_lyrion_rpc, saved=lyrion_shares.points(),
                                          music_on=settings.value("lyrion-server.music_folder") is True,
                                          usb_chosen=usb_chosen)
            except Exception as exc:  # starting, stopped, scanning: next time
                logger.debug("lyrion: folders not synced (%r)", exc)
            try:
                await _lyrion_addons()
            except Exception as exc:  # no internet yet, or the server is busy
                logger.debug("lyrion: add-ons not checked (%r)", exc)
            status = None
            try:
                # ADR-0115 decision 18: a scan stopped for memory is said on
                # the server's row until one finishes without a stop.
                status = await _lyrion_rpc(["serverstatus", 0, 0])
                highmem = (await _lyrion_rpc(["pref", "dbhighmem", "?"])).get("_p2")
                highmem = int(highmem) if str(highmem).isdigit() else None
                if lyrion_watch.update(bool(status.get("rescan")), highmem):
                    state_store.bump_settings_revision()
            except Exception as exc:  # starting: next time
                logger.debug("lyrion: scan state not read (%r)", exc)
            # ADR-0115 decision 28: what Lyrion is doing, for Getting ready
            # and the server's row.
            _set_lyrion_stage(status)
            if not lyrion_asked.get("versions_off"):
                # ADR-0100, amended 2026-10-03: we choose its version, so its
                # page does not offer others - set on servers made before the
                # seed prefs said so, once per start.
                try:
                    await _lyrion_rpc(["pref", "checkVersion", "0"])
                    lyrion_asked["versions_off"] = True
                except Exception as exc:  # starting: next time
                    logger.debug("lyrion: checkVersion not set (%r)", exc)

    asyncio.ensure_future(_lyrion_folders_loop())

    async def _music_floor_loop() -> None:
        """ADR-0115 decision 27: the Music share closes below 4 GB free and
        opens above 4.5 GB, checked every minute."""
        was = music_floor.is_closed()
        while True:
            try:
                space = await asyncio.to_thread(lyrion_folders.music_space)
                if space is not None:
                    now = music_floor.closed(space["free"], was)
                    if await asyncio.to_thread(music_floor.apply, now):
                        logger.warning("music floor: the Music share is %s (%s)",
                                       "closed, the card nearly full" if now else "open again", space["text"])
                        state_store.bump_settings_revision()
                    was = now
            except Exception:  # noqa: BLE001 - a check that dies would leave the share as it was
                logger.exception("music floor: check failed")
            await asyncio.sleep(MUSIC_FLOOR_S)

    asyncio.ensure_future(_music_floor_loop())

    async def _library_scan_loop() -> None:
        """ADR-0191 C9: Lyrion's scans looked at once a minute while it is
        on, not only when a screen reads - the panel would hold Home's ids
        from before a scan until it next opened Home."""
        while True:
            await asyncio.sleep(LASTSCAN_CHECK_S)
            if settings.value("lms_enabled") is False:
                continue
            try:
                await library.check()
            except Exception as exc:  # noqa: BLE001 - unreachable or starting: next minute
                logger.debug("library: scan state not read (%r)", exc)

    asyncio.ensure_future(_library_scan_loop())
    # ADR-0184: the Plex library the Plexamp plugin lends - held in memory,
    # asked first, its pictures served through the core.
    plex = PlexLibrary(store=enrichment_cache, allowed=lambda: _plex_allowed())
    # The library's grid reads the sweep's Plex covers first (ADR-0184,
    # second step, 4).
    library.plex = plex
    #: The row is the plugin's (`plexamp.plex_info`, on by default); a
    #: plugin too old to have it lends nothing either.
    PLEX_ROW = f"{PLEX_LENDER}.plex_info"

    def _plex_allowed() -> bool:
        try:
            return settings.value(PLEX_ROW) is not False
        except UnknownSetting:
            return True

    def _plex_row() -> bool:
        """ADR-0022: *Information from Plex* greyed, *Claim Plexamp first*,
        until the plugin says Plexamp is claimed. Returns whether that
        changed what the row shows."""
        said = settings.reported(f"{PLEX_LENDER}.claim_token")
        claimed = bool(said) and (said.get("state") == "done" or bool(said.get("text")))
        greyed = {} if claimed else {True: "Claim Plexamp first"}
        # Said again every time: a registry rebuilt for a plugin added or
        # removed must not lose it.
        try:
            settings.restrict(PLEX_ROW, greyed)
        except UnknownSetting:
            return False
        changed = plex_greyed.get("now") != greyed
        plex_greyed["now"] = greyed
        return changed

    plex_greyed: dict = {}
    _plex_row()

    # ADR-0040 §1: LMS's own plugin first where it answers, the key-free
    # providers behind it and for the renderers that have no LMS ids.
    http = Http()
    # One MusicBrainz lookup for the artist, shared: two providers needed the
    # same id and each was searching for it (see ArtistIdentity).
    identity = ArtistIdentity(http, store=enrichment_cache)
    # ADR-0059's two buttons, which share this walk: the album artists, their
    # MusicBrainz ids, and one fanart call each that answers the portrait and
    # every album cover at once (Finding 054 §9).
    sweep = ArtworkSweep(
        library,
        identity,
        http,
        enrichment_cache,
        fanart_key=lambda: settings.value("fanart_key"),
        theaudiodb_key=lambda: settings.value("theaudiodb_key"),
        # George, 2026-09-24: *"Use the confidence level for sure."* `Head`
        # resolved at 100 and there is no telling it is the right Head.
        confidence=lambda: int(settings.value("confidence") or 0),
        on_change=state_store.bump_settings_revision,
        # Once at the end: the panel's answer to this is to drop every
        # artist photo it holds and ask again.
        on_finish=state_store.bump_pictures_revision,
        # ADR-0184, second step, 4: both buttons ask the lent Plex library
        # first (George, 2026-11-17).
        plex=plex,
    )
    #: ADR-0059: Enrichment's own rows, wired at last. Each is a reason not
    #: to *ask* somebody rather than a reason to throw their answer away.
    #: `artwork_lookup` is the automatic half of the album-cover button
    #: (George, 2026-09-24: *"automatic way for sure"*) - new albums get a
    #: cover as they arrive, and the button does the library on demand.
    LYRIC_PROVIDERS = ("lrclib", PLEX_LYRICS)

    def _may_ask(name: str) -> bool:
        if settings.value("enrichment") is False:
            return False
        if name in LYRIC_PROVIDERS and settings.value("lyrics") is False:
            return False
        if name in ARTWORK_PROVIDERS and settings.value("artwork_lookup") is False:
            return False
        return True

    enrichment = EnrichmentService(
        [
            # **The lent Plex library first** (ADR-0184; Phase 32,
            # acceptance 2): nothing else reordered, and it answers only what
            # it has - an album's cover; an artist's biography, picture,
            # similar artists and popular tracks (the second step).
            PlexRelease(plex, allowed=_plex_allowed, identity=identity),
            PlexArtist(plex, allowed=_plex_allowed, identity=identity),
            # **Pictures before LMS, text after it** (George, 2026-09-18,
            # once the speed was measured). Fanart has a portrait for
            # artists the plugin has nothing for, and this list merges
            # field by field - fanart offers only a picture, so putting it
            # first takes the picture and leaves the biography to LMS.
            # At the artist page's size, as LMS's own pictures are (600 since
            # 2026-10-04: the bars' page draws 400, and 300 was soft).
            FanartArtistImage(http, identity, lambda: settings.value("fanart_key"),
                              proxy_base=f"http://{config.lms_host}:{config.lms_port}",
                              size=PHOTO_LARGE),
            # The same source, asked for the other shape: the idle screen's
            # background (ADR-0047 §1b). Only the idle route asks for it by
            # name, so no other screen pays for it.
            FanartArtistImage(http, identity, lambda: settings.value("fanart_key"),
                              proxy_base=f"http://{config.lms_host}:{config.lms_port}",
                              **FANART_BACKGROUND),
            # ADR-0120 §3: TheAudioDB's fanart when fanart.tv has none - after
            # it, so the merge keeps fanart.tv's where both answer.
            TheAudioDBArtistImage(http, identity, lambda: settings.value("theaudiodb_key"),
                                  proxy_base=f"http://{config.lms_host}:{config.lms_port}"),
            LmsArtistProvider(artistinfo, lambda: lms.current_artist_id),
            LmsReleaseProvider(library, artistinfo, lambda: lms.current_album_id),
            WikipediaBiography(http, identity),
            ListenBrainzSimilar(http, identity),
            # ADR-0022's inventory: a per-user token, read fresh so one
            # typed into Settings works without a restart.
            ListenBrainzPopular(http, identity,
                                lambda: settings.value("listenbrainz_token")),
            # Behind the LMS one, which answers from the library itself
            # and wins the merge where it has anything.
            MusicBrainzRelease(http),
            LrclibLyrics(http),
            # **The lent Plex library's lyrics, behind LRCLIB's** (ADR-0184,
            # fourth step; George, 2026-11-18): started once LRCLIB has
            # answered, only when it has no timed words, and only while the
            # lyrics are on screen (`/enrichment`). About five every ten minutes
            # for the whole server (Finding 153).
            PlexLyrics(plex, allowed=_plex_allowed, identity=identity),
            CoverArtProvider(http),
            # Last: the radio case, where there is no album to match on
            # (Phase 8 criterion 7).
            RecordingArtProvider(http),
        ],
        enrichment_cache,
        # ADR-0022's rows, wired 2026-09-24. Read on every ask, not captured
        # at startup: a threshold typed into Settings has to mean something
        # before the next reboot.
        confidence_min=lambda: int(
            settings.value("confidence") if settings.value("confidence") is not None
            else CONFIDENCE_MIN
        ),
        # Stored answers carry the LMS address in their picture links; they
        # follow the current one as they are read (review, 2026-10-12).
        lms_base=f"http://{config.lms_host}:{config.lms_port}",
        gate=_may_ask,
    )
    # Warm the Artist tab while the track plays, so opening it shows
    # something rather than a skeleton (George, 2026-09-18). Debounced,
    # because skipping through an album would otherwise fire a lookup per
    # track, and local-only: see EnrichmentService.prefetch for why the
    # key-free providers are not warmed speculatively.
    prefetch_task: asyncio.Task | None = None

    def warm_enrichment(state) -> None:
        nonlocal prefetch_task
        key = TrackKey.of(state.metadata)
        if key.is_empty() or state.metadata.transport != "playing":
            return
        if prefetch_task is not None and not prefetch_task.done():
            if getattr(prefetch_task, "gexis_key", None) == key:
                return
            prefetch_task.cancel()

        async def warm() -> None:
            # Long enough that a skipped track never costs a lookup.
            await asyncio.sleep(PREFETCH_AFTER_S)
            await enrichment.prefetch(key, renderer=state.active)
            # **ADR-0081: and the cover, for a renderer that sent none.**
            # Bluetooth over AVRCP, a radio stream. Here rather than when a
            # panel happens to ask, because PeppyMeter is another process
            # with no client for `/state` (ADR-0014) and its artwork cannot
            # depend on a browser page being alive and un-occluded - which is
            # exactly what raising the meter over the panel makes unlikely.
            #
            # **Not speculative, so `prefetch`'s local-only rule does not
            # bind it** (Finding 036): this is a track that demonstrably has
            # no cover, and the panel's own `/enrichment` asks these same two
            # providers for it moments later anyway. It rides this debounce
            # so that skipping through an album still costs nothing.
            # ADR-0180: a station's logo stands in for a cover not yet found.
            if state.active and (state.metadata.artwork is None
                                 or state.metadata.artwork == state.metadata.fallback_artwork):
                await _find_cover(state.active, state.metadata)

        prefetch_task = asyncio.ensure_future(warm())
        prefetch_task.gexis_key = key

    state_store.subscribe(warm_enrichment)

    # ADR-0201: the playing song's waveform, and the next one's, for the
    # progress bar. This player's own playback only: a member's is its leader's.
    waveforms = waveform_module.Waveforms(
        rpc=library.rpc, base_url=lambda: library.base_url,
        current=lambda: lms.current_track_id,
        publish=lambda metadata, key: state_store.set_waveform("lms", metadata, key),
        enabled=lambda: settings.value("progress_bar") != "Plain bar",
    )
    state_store.subscribe(lambda _state: waveforms.follow(state_store.own()))
    asyncio.ensure_future(waveforms.run())

    async def _check_lms_volume_control() -> None:
        """**Say so when LMS's player is on fixed volume** (Phase 9 criterion
        4, from the handoff's issues list).

        `digitalVolumeControl` at 0 means LMS moves its own number and always
        sends full level, so **no LMS volume change ever reaches the device**.
        George hit it on 2026-09-16 as *"phone volume does nothing while the
        panel is muted, and LMS's volume bar is frozen"* - and mute became a
        trap, because the one change that ends it (ADR-0034) never arrived.
        Nothing in this repository sets it and nobody set it by hand; the
        cause is still unknown.

        **This only says so.** Writing a pref on somebody's music server
        because we disagree with it is not ours to do, and the value is a
        real choice for anybody driving the DAC from elsewhere. A line in the
        journal turns an unexplainable symptom into a greppable one, which is
        the whole of what was missing.
        """
        for _ in range(15):
            if lms.player_id:
                break
            await asyncio.sleep(2)
        else:
            return
        try:
            answer = await library.rpc(
                ["playerpref", "digitalVolumeControl", "?"], lms.player_id
            )
        except Exception as exc:  # noqa: BLE001 - a check is never fatal
            logger.info("lms: could not read digitalVolumeControl: %s", exc)
            return
        value = str((answer or {}).get("_p2", ""))
        if value == "0":
            logger.warning(
                "lms: player %s has digitalVolumeControl=0 (fixed volume). LMS will "
                "move its own number and always send full level, so no volume change "
                "from LMS or a phone reaches this device, and mute cannot be ended "
                "from there. Set it to 1 in LMS's player settings.",
                lms.player_id,
            )
        elif value:
            logger.info("lms: digitalVolumeControl=%s on %s", value, lms.player_id)

    if renderer_enabled("lms"):
        asyncio.ensure_future(_check_lms_volume_control())

    async def _follow_updates() -> None:
        """**An update's progress reaches the screen** (ADR-0105 section 6,
        ADR-0110). The updater writes its status file as it goes; `/state`
        carries what it says as `update` (the modal, the panel's lock), and
        Settings is told when its *state* changes - not on every second of a
        download's progress, which only `update` follows. Read at start too,
        so a core the install restarted comes back still showing it. Every
        3 s, every second while an install runs."""
        last_state = None
        while True:
            view = await asyncio.to_thread(updates.view)
            state_store.set_update(view)
            key = (view.get("state"), view.get("release"), view.get("installed"))
            if last_state is not None and key != last_state:
                state_store.bump_settings_revision()
            last_state = key
            await asyncio.sleep(1 if view.get("active") else 3)

    asyncio.ensure_future(_follow_updates())

    async def _follow_settling() -> None:
        """**ADR-0128: the first start after setup, until it has settled.**
        What setup chose to wait for, read against the downloads' own state
        every two seconds while there is anything to wait for. Everything
        finished: *Ready*, briefly, then gone. Something failed: it stays
        until the owner's OK (`/settling/done`) - George: "Leave it for
        settings but inform user"."""
        ready_since = None
        while True:
            record = await asyncio.to_thread(settling.read)
            view = settling.view(record, _all_components()) if record else None
            if view and view["phase"] == "ready":
                ready_since = ready_since or time.monotonic()
                if time.monotonic() - ready_since > settling.READY_S:
                    await asyncio.to_thread(settling.end)
                    view = None
            else:
                ready_since = None
            state_store.set_settling(view)
            # Held while the screen is up, not while it is put away - and
            # while part 2 is owed: the skins now land during it (ADR-0149
            # decision 42), under the panel's Make it yours.
            visualiser_held["settling"] = (view is not None and not view["hidden"] and view["modal"]) \
                or state_store.state.personalise == personalise.PENDING
            if not visualiser_held["settling"] and visualiser_held["restart"]:
                logger.info("peppy: the settling screen is gone; restarting the visualiser held for it")
                await _restart_visualiser()
            await asyncio.sleep(2 if view else 10)

    asyncio.ensure_future(_follow_settling())

    async def _follow_service_plugins() -> None:
        """**A switched-on service that cannot start says so on its switch**
        (George, 2026-10-07: the Beszel agent failed at every start on a
        pasted key, and nothing in Settings said so). Its unit `failed`: the
        row says it could not start; running again: said no more. Only what
        this put there is cleared - a plugin's own report is its own."""
        said: set[str] = set()
        #: ADR-0129: since when each connecting service has been without a
        #: connection - switched on, started, or last connected.
        quiet_since: dict[str, float] = {}
        uids: dict[str, int | None] = {}
        while True:
            for plugin in installed_plugins:
                if plugin.kind != "service" or not plugin.unit:
                    continue
                row = plugin.enabled_row or f"{plugin.id}.enabled"
                try:
                    on = settings.value(row) is not False
                except Exception:  # noqa: BLE001 - a plugin without its row
                    continue
                state = await asyncio.to_thread(_unit_state, plugin.unit) if on else None
                if state == "failed":
                    changed = settings.report(row, "failed", error=f"{plugin.name} could not start. Check its settings.")
                    said.add(row)
                elif row in said:
                    changed = settings.report(row, None)
                    said.discard(row)
                else:
                    changed = False
                if plugin.connection:
                    changed = _indicate_connection(plugin, row, state, quiet_since, uids) or changed
                if changed:
                    state_store.bump_settings_revision()
            await asyncio.sleep(10)

    def _indicate_connection(plugin, row: str, state: str | None,
                             quiet_since: dict[str, float], uids: dict[str, int | None]) -> bool:
        """ADR-0129: *Connected*, *Connecting* or *Not connected* beside the
        switch of a service that connects somewhere; nothing while it is off."""
        if state is None:
            quiet_since.pop(row, None)
            return settings.indicate(row, None)
        # A catalogue plugin's user is made afresh for every run (ADR-0174):
        # looked up each time, never kept.
        if plugin.uploaded or plugin.unit not in uids or uids[plugin.unit] is None:
            uids[plugin.unit] = connections.unit_uid(plugin.unit)
        uid = uids[plugin.unit]
        connected = state == "active" and uid is not None and connections.established(uid)
        now = time.monotonic()
        if connected or state != "active":
            # A start begins the wait again; a failed unit is red at once.
            quiet_since[row] = now
        tone, text = connections.reading(state, connected, now - quiet_since.setdefault(row, now))
        return settings.indicate(row, tone, text)

    asyncio.ensure_future(_follow_service_plugins())

    def _settling_done() -> None:
        settling.end()
        state_store.set_settling(None)

    def _settling_hide() -> None:
        """ADR-0128 amended 2026-10-10: put away; the downloads go on."""
        settling.hide()
        # At once, not at the follower's next read two seconds on.
        record = settling.read()
        state_store.set_settling(settling.view(record, _all_components()) if record else None)

    def _offered_plugins() -> list[dict]:
        """ADR-0128 decision 1: every plugin the release ships beyond the
        built-in sources - its switch, what it downloads and from where, and
        the notice it must show first (ADR-0098)."""
        pins = components.pins()
        out = []
        for plugin in installed_plugins:
            if plugin.built_in or (plugin.uploaded and plugin.id not in personalise.FROM_CATALOGUE):
                continue
            component = downloads.get(plugin.id)
            pin = pins.get(component) or {} if component else {}
            out.append({
                "id": plugin.id, "name": plugin.name,
                "row": plugin.enabled_row or f"{plugin.id}.enabled",
                "summary": plugin.summary or (f"Downloaded from {pin.get('FROM')}." if pin.get("FROM") else None),
                "notice": plugin.notice,
                "component": component,
                "from": pin.get("FROM"),
            })
        # ADR-0174 decision 3: offered as before it moved, installed from
        # the catalogue when chosen.
        for plugin_id in personalise.FROM_CATALOGUE:
            entry = None if plugin_id in uploads.versions() else catalogue.offered(plugin_id)
            if entry is not None:
                out.append({"id": plugin_id, "name": entry["name"], "kind": entry["kind"],
                            "row": f"{plugin_id}.enabled", "summary": entry.get("summary"), "notice": None,
                            "component": plugin_id, "from": None, "catalogue": True})
        return out

    def _install_offered(plugin_id: str) -> dict:
        """ADR-0174 decision 3: a plugin part 2 offers from the catalogue,
        chosen there - installed as *Add plugins* installs it, and recorded
        as the carry-over records one: switched on once in, and installed
        at the next start if it did not get in now."""
        offered = next((p for p in _offered_plugins() if p["id"] == plugin_id and p.get("catalogue")), None)
        if offered is None:
            raise plugin_catalogue.Unavailable(f"{plugin_id} is not one part 2 installs")
        job = catalogue.start_install(plugin_id)
        uploads.record_missing(plugin_id, {"name": offered["name"], "kind": offered["kind"], "version": None,
                                           "origin": uploads.CATALOGUE, carry_over.SWITCH_ON: True})
        return job.to_json()
    # ADR-0111: the pack this screen wants every few minutes - and now, once
    # the attached screen has been compared (below), so a start that
    # switches screens does not first fetch the old screen's pack.
    asyncio.ensure_future(_skins_loop())
    asyncio.ensure_future(_previews_ahead())

    async def _visualiser_running() -> None:
        """**Skins installed and no visualiser running is put right at start**
        (sofapi, 2026-10-18). The visualiser ends at a first boot with no
        pack yet; the restart owed once the pack is in is held while the
        settling screen is up, in this process only - and a core restart
        before then (part 2 setting a Lyrion server restarts it) lost it, so
        the phone's visualiser button found no window."""
        await asyncio.sleep(15)
        if settings.value("headless") is True or not await asyncio.to_thread(skin_packs.installed):
            return
        proc = await asyncio.create_subprocess_exec("systemctl", "is-active", "--quiet", "gexis-peppy.service")
        if await proc.wait() == 0:
            return
        if visualiser_held["settling"]:
            visualiser_held["restart"] = True
            logger.info("peppy: not running with skins installed; started once the settling screen is gone")
            return
        logger.info("peppy: not running with skins installed; starting it")
        await _restart_visualiser()

    asyncio.ensure_future(_visualiser_running())
    # ADR-0168: the catalogue read a minute after the start and daily; what a
    # restore brought back from it without its package is installed again.
    asyncio.ensure_future(catalogue.run(
        restore=[m for m in restored_missing if m.get("origin") == uploads.CATALOGUE]))

    # **ADR-0109 decision 5: Keep this screen?** A screen chosen before this
    # start waits for a touch on the panel. The countdown starts at the
    # panel's first frame; a panel that never draws goes back by itself.
    screen_wait = {"task": None}

    def _sync_screen_settings() -> None:
        """**Settings names the screen the device uses**: screen.json is the
        record, the two rows its reflection. Written straight to the store,
        since writing the rows through Settings would choose the screen
        again (ADR-0109 as amended 2026-10-02). None is the row's default:
        no screen chosen. At start too: a restored backup replaces the
        settings but not the screen files, which stay the device's - George
        found Attached screen empty after restoring one from before 13b."""
        changed = False
        for key, value in screen_apply.settings_of().items():
            if settings_store.get(key) == value:
                continue
            changed = True
            if value is None:
                settings_store.delete(key)
            else:
                settings_store.set(key, value)
        if changed:
            logger.info("screen: Settings set to the screen in use")
            state_store.bump_settings_revision()

    _sync_screen_settings()
    # A kept screen's boot setting as this version writes it - a bar's
    # panel orientation (2026-10-04) - for the next start.
    try:
        if screen_apply.refresh():
            logger.info("screen: the kernel's video= brought up to date; it applies at the next start")
    except OSError:
        logger.exception("screen: the kept screen's files were not refreshed")

    async def _screen_go_back(reason: str) -> None:
        logger.warning("screen: %s; going back to the screen before", reason)
        await asyncio.to_thread(screen_apply.revert)
        _sync_screen_settings()
        state_store.set_screen_confirm(None)
        await asyncio.sleep(1.5)
        await _systemctl_reboot()

    async def _screen_countdown(seconds: float, reason: str) -> None:
        await asyncio.sleep(seconds)
        if screen_apply.read_state().get("pending"):
            await _screen_go_back(reason)

    def _screen_shown() -> None:
        """**The countdown starts when the question is on the screen**
        (George, 2026-10-14: on the bar moved to HDMI 2 the question appeared
        with about 40 % of its time left). It ran from the panel's first
        painted frame, which can come well before the question is seen; the
        panel now says when it has drawn the question itself (`/screen/shown`).
        Until then `NEVER_DRAWN_S` from the start still takes the player back."""
        question = state_store.state.screen_confirm
        if question is None or question.get("deadline") is not None:
            return
        # Drawn under the black cover with the output off, it would count
        # down unseen (Finding 125 #17, 2026-10-14), as a pairing request
        # did (review, 2026-10-12).
        standby.used()
        if standby.may_be_dark:
            asyncio.ensure_future(standby.wake("screen"))
        total = question.get("total") or KEEP_S
        state_store.set_screen_confirm({**question, "deadline": time.time() + total})
        if screen_wait["task"] is not None:
            screen_wait["task"].cancel()
        screen_wait["task"] = asyncio.ensure_future(_screen_countdown(total, f"nobody kept it within {total:g} s"))

    async def _screen_answer(action: str) -> dict:
        if action == "shown":
            _screen_shown()
            return {"shown": True}
        if action == "keep":
            await asyncio.to_thread(screen_apply.keep)
            if screen_wait["task"] is not None:
                screen_wait["task"].cancel()
            state_store.set_screen_confirm(None)
            logger.info("screen: kept")
            # ADR-0109, amended 2026-10-03: what a kept screen reports, so a
            # different one is noticed at the next start - from the port it
            # is on (the review of 1.16.1).
            await asyncio.to_thread(lambda: screen_watch.kept(screen_detect.applied_port()))
            # ADR-0111 decision 2: the kept screen's pack, the old one out.
            _skins_kick()
            return {"kept": True}
        asyncio.ensure_future(_screen_go_back("the panel asked to go back"))
        return {"going_back": True}

    _question = screen_question(screen_apply.read_state())
    if _question is not None:
        state_store.set_screen_confirm(_question)
        screen_wait["task"] = asyncio.ensure_future(
            _screen_countdown(NEVER_DRAWN_S, "the panel never drew on the new screen"))
    elif not _setup_running(state_store.state.setup):
        # ADR-0109, amended 2026-10-03: a different screen attached since
        # the last start is asked about - not while a Keep or setup is open.
        try:
            # The setting on this thread - SQLite answers only the thread that
            # opened it (as with the Lyrion shares) - the rest in a worker.
            headless = bool(settings.value("headless"))
            question = await asyncio.to_thread(
                lambda: screen_watch.question(screen_detect.seen(), headless=headless))
            # A new screen was switched to before the panel started
            # (`gexis-screen-check`, ADR-0109 as amended 2026-10-04), and a
            # switch waiting for Keep took the branch above. What is left to
            # ask about here is a screen whose switch went back.
            state_store.set_screen_new(question)
        except Exception:  # noqa: BLE001 - a question not asked is not a player not started
            logger.exception("screen: the attached screen was not compared")
    _skins_kick()

    async def _screen_new_answer(action: str) -> dict:
        """Use it (a recognised screen: the usual restart and Keep), Not now
        (that screen is not asked about again), or Choose (the panel opens the
        screen list; asked again at the next start if nothing is chosen)."""
        question = state_store.state.screen_new
        if question is None:
            return {"error": "nothing is being asked"}
        state_store.set_screen_new(None)
        if action == "later":
            await asyncio.to_thread(screen_watch.not_now, question["key"])
        elif action == "use" and question.get("label"):
            _choose_screen(question["label"])
        return {"ok": True}

    async def _restart_core_soon() -> None:
        """The plugin list and its settings rows are read at start, so a
        plugin arriving or leaving restarts the core - after the answer has
        gone back, as a restore does (ADR-0083)."""
        await asyncio.sleep(1.5)
        await asyncio.create_subprocess_exec("systemctl", "restart", "gexis-core")

    async def _upload_plugin(archive: bytes | Path, origin: str | None = None, restart: bool = True,
                             grant: tuple[str, ...] = ()) -> dict:
        # `archive`: an upload's file (ADR-0199 C3), or a catalogue download.
        # ADR-0170: what it asks for beyond the sandbox, agreed to now
        # (`grant`) or for an earlier version; else nothing is installed and
        # the screen asks. An update that asks for no more goes straight on.
        checked = await asyncio.to_thread(uploads.check, archive, ours=shipped_ids, installed=uploads.versions())
        agreed = set(grant) | set(uploads.granted().get(checked.id, ()))
        missing = tuple(n for n in checked.permissions if n not in agreed)
        if missing:
            raise uploads.NeedsConsent(checked, missing)
        checked = await asyncio.to_thread(uploads.install, archive, ours=shipped_ids)
        await asyncio.to_thread(uploads.grant, checked.id, checked.permissions)
        # ADR-0168: where it came from, for its row and for a restore. An
        # upload of a plugin first installed from the catalogue is an upload.
        await asyncio.to_thread(uploads.set_origin, checked.id, origin)
        # **A new version replaces the running one** (found 2026-09-30: the
        # renderer under test had its test3 installed and test2 went on
        # running - the unit had been started from the old folder, and
        # nothing restarted it). Only if switched on: an upload
        # never starts a plugin.
        unit = uploads.unit_for(checked.id, checked.kind)
        await restart_if_enabled(unit)
        # **After any catalogue install under way** (the review of 1.16.1):
        # the restart cut its download off, and it was lost.
        waits = catalogue.under_way() if restart else []
        if restart:
            asyncio.ensure_future(catalogue.restart_once_idle())
        # What the page tells the user: a first install arrives off; an update
        # keeps the switch as it was (George, 2026-09-30: the page said
        # "switched off" of an update that was running).
        return {"installed": checked.id, "version": checked.version, "kind": checked.kind,
                "previous": checked.previous,
                "enabled": await asyncio.to_thread(_unit_is_enabled, unit),
                "restarting": True, "waits_for": waits}

    async def _install_from_catalogue(archive: bytes, plugin_id: str, restart: bool = True,
                                      permissions: tuple[str, ...] = ()) -> dict:
        """ADR-0168: a listed archive, checked as an upload is and installed
        the same way; only its record says where it came from. A restore
        installs several, then restarts once. ADR-0170: it asks for exactly
        what its listing said, which its person agreed to before the
        download began."""
        checked = await asyncio.to_thread(uploads.check, archive, ours=shipped_ids, installed=uploads.versions())
        if checked.id != plugin_id:
            raise uploads.Refused(f"the archive is {checked.id}, not {plugin_id}")
        if tuple(sorted(checked.permissions)) != tuple(sorted(permissions)):
            raise uploads.Refused("it asks for other permissions than its listing says")
        return await _upload_plugin(archive, origin=uploads.CATALOGUE, restart=restart, grant=tuple(permissions))

    #: One restart however many plugins a read of the catalogue blocks.
    block_restart = {"scheduled": False}

    async def _switch_off_blocked(plugin_id: str, why: str) -> None:
        """ADR-0168 decision 5: off now, and the core restarted once so the
        plugin's row says why - unless it was blocked when this core started.
        The restart waits for a catalogue install under way."""
        plugin = next((p for p in installed_plugins if p.id == plugin_id), None)
        if plugin is None or plugin_id in blocked_at_start:
            return
        blocked_at_start[plugin_id] = why
        settings_store.set(f"{plugin_id}.enabled", False)
        await set_unit_enabled(plugin.unit, False)
        if not block_restart["scheduled"]:
            block_restart["scheduled"] = True
            asyncio.ensure_future(catalogue.restart_once_idle())

    async def _uninstall_plugin(plugin_id: str, keep: bool = False) -> bool:
        """Remove an uploaded or catalogue plugin. ADR-0169: with `keep`, its
        settings and data stay for when it is added again."""
        catalogue.jobs.pop(plugin_id, None)
        plugin = next((p for p in installed_plugins if p.id == plugin_id and p.uploaded), None)
        if plugin is None and any(m["id"] == plugin_id for m in restored_missing):
            # Restored without its package, and not wanted any more: its data,
            # its place in the list and its switch go.
            await asyncio.to_thread(uploads.remove_data, plugin_id)
            await asyncio.to_thread(uploads.forget, plugin_id)
            settings_store.delete(f"{plugin_id}.enabled")
            asyncio.ensure_future(catalogue.restart_once_idle())
            return True
        if plugin is None:
            return False
        await asyncio.to_thread(_set_unit_enabled, plugin.unit, False)
        await asyncio.to_thread(uploads.remove, plugin_id)
        await asyncio.to_thread(uploads.forget, plugin_id)
        if not keep:
            await asyncio.to_thread(uploads.remove_data, plugin_id)
            for row in plugin.settings:
                if row.get("key"):
                    settings_store.delete(f"{plugin_id}.{row['key']}")
        settings_store.delete(plugin.enabled_row or f"{plugin_id}.enabled")
        # After any catalogue install under way, as an upload's.
        asyncio.ensure_future(catalogue.restart_once_idle())
        return True

    def _store_view() -> dict:
        """ADR-0169: ours for *Add plugins*, each with whether it is added."""
        return {"ours": plugin_store.tiles(optional_plugins, _added())}

    def _set_added(plugin_id: str, on: bool) -> None:
        added = _added()
        (added.add if on else added.discard)(plugin_id)
        settings_store.set(plugin_store.ADDED, sorted(added))
        state_store.bump_settings_revision()

    async def _store_add(plugin_id: str) -> bool:
        """ADR-0169: one of ours added and switched on - its download as a
        switch-on starts it. The page has shown its notice first."""
        if plugin_id == plugin_store.SKINS:
            _set_added(plugin_id, True)
            settings.set("visualiser_skins", True)
            return True
        plugin = next((p for p in optional_plugins if p.id == plugin_id), None)
        if plugin is None:
            return False
        _set_added(plugin_id, True)
        settings.set(_enabled_row(plugin), True)
        return True

    async def _store_remove(plugin_id: str, keep: bool) -> bool:
        """ADR-0169: off, what it downloaded deleted, back to *Add plugins*.
        Without `keep`, its settings go too (George: kept unless the switch
        in the dialog is turned off)."""
        if plugin_id == plugin_store.SKINS:
            settings.set("visualiser_skins", False)
            _set_added(plugin_id, False)
            return True
        plugin = next((p for p in optional_plugins if p.id == plugin_id), None)
        if plugin is None:
            return await _uninstall_plugin(plugin_id, keep=keep)
        if settings.value(_enabled_row(plugin)) is not False:
            settings.set(_enabled_row(plugin), False)
        if plugin_id in downloads:
            await _remove_download(plugin)
        if not keep:
            for row in plugin.settings:
                if row.get("key"):
                    settings_store.delete(f"{plugin_id}.{row['key']}")
        _set_added(plugin_id, False)
        return True

    async def _park_renderers(stop_all: bool = False) -> bool:
        """**A fresh start after every restart** (George, 2026-09-29). The one
        renderer that resumes by itself is LMS: its server carries on when
        the player reconnects, whatever it is told while the player is away
        (ADR-0095's 2026-09-29 measurements). So as the device goes down its
        player is paused - queue and position kept. Spotify, Bluetooth and
        Plexamp do not resume by themselves. A power cut skips this; the
        first start after the boot pauses what the server resumed.

        **`stop_all` for an update** (ADR-0110 §4, fixed 2026-10-05): playback
        stops before the install, whoever is playing - Spotify kept playing
        through 0.9.0's (George)."""
        if stop_all:
            try:
                stopped = await supervisor.stop_active()
                if stopped:
                    logger.info("park: %s stopped for the update", stopped)
            except Exception as exc:  # the update goes on; its restart stops it anyway
                logger.warning("park: could not stop what was playing: %s", exc)
        try:
            await lms.pause()
            logger.info("park: the device is going down; LMS paused")
            return True
        except Exception as exc:  # the shutdown must not wait on the server
            logger.warning("park: LMS not paused: %s", exc)
            return False

    def _setup_changed(status: dict) -> None:
        state_store.set_setup(status)
        # A setup that ends without a restart: the pack it held back starts.
        if skins_state["waited"] and setup_ref["net"] is not None and not setup_ref["net"].needed:
            skins_state["waited"] = False
            _skins_kick()

    setup_network = SetupNetwork(on_change=_setup_changed,
                                 headless=lambda: settings_store.get("headless") is True)
    setup_ref["net"] = setup_network
    # ADR-0169 (George, 2026-10-30): an updated player starts from what is in
    # use. A new one leaves it to setup, which records what it chose.
    if plugin_store.read(settings_store.get(plugin_store.ADDED)) is None and not setup_network.needed:
        settings_store.set(plugin_store.ADDED, _first_added())
        logger.info("plugins: added from what is in use: %s", ", ".join(settings_store.get(plugin_store.ADDED)) or "none")
    setup_flow = SetupFlow(setup_network, settings, reboot=_reboot, plugins=_offered_plugins,
                           owed=_personalise_owed)
    asyncio.ensure_future(cable.follow())
    # ADR-0123 as amended (George, 2026-10-08): the cable wins over Wi-Fi.
    asyncio.ensure_future(wired.CableFirst().follow())
    # The Lyrion servers on the network, searched for in the background so
    # a page asking is answered at once (George, 2026-10-18).
    lyrion_known = discovery.Known()

    # ADR-0162: the equaliser - its engine on the loopback, and the controller
    # the routes and the screens use. Switching it on or off rewrites the
    # chain under the lock a change of output or volume type takes.
    async def _equaliser_reopen(reason: str) -> None:
        async with volume_change:
            await _rewrite_output_conf(reason, wait=True)

    async def _equaliser_gives_back(headroom: float) -> None:
        """ADR-0162 D3 as amended: the engine's headroom, given back at the
        level control of the output in use - when the engine says, which is
        on the quiet side of its own change."""
        output = _with_software(outputs.in_force(settings.value("output_device"))[0])
        await volume_bridge.give_back(
            eq_control.give_back_for(settings_store.get(eq_control.KEY), output, headroom))

    def _stage_changed(status: dict) -> None:
        if equaliser is not None:
            equaliser.publish()
        if room is not None:
            room.publish()

    equaliser_engine = EqEngine(on_change=_stage_changed,
                                give_back=_equaliser_gives_back)
    # ADR-0197 G5: loudness follows the level from here on, starting with
    # the one in force.
    loudness_follows["set"] = equaliser_engine.set_level
    if state_store.state.volume is not None and not volume_fixed_output():
        equaliser_engine.set_level(raw_to_db(state_store.state.volume.raw))
    equaliser = eq_control.EqualiserControl(
        settings_store, equaliser_engine,
        output=lambda: _with_software(outputs.in_force(settings.value("output_device"))[0]),
        fixed=lambda: fixed_now["value"],
        reopen=_equaliser_reopen,
        # ADR-0175: room correction's summary follows the output in use,
        # which the equaliser's sync is told of.
        publish=lambda snapshot: (state_store.set_equaliser(snapshot), room.publish() if room is not None else None),
        changed=state_store.bump_settings_revision,
        room_in_path=lambda card: room is not None and room.in_path(card),
        room_stage=lambda card: room.stage(card) if room is not None else None,
        bypassed=lambda card: room is not None and room.eq_bypassed(card),
    )

    # ADR-0175: room correction - its controller, and what a measurement
    # changes on the player: the device held, the volume at its maximum and
    # back, the stage's path.
    #: **The level before a measurement, kept in the store** until the run
    #: puts it back: a restart, a crash or a power cut mid-run would
    #: otherwise leave the output at the run's maximum (sofapi, 2026-11-05:
    #: a core restarted mid-run left it at 100 %, not 44).
    ROOM_VOLUME_KEY = "_room_volume_before"
    #: While a run holds the level up, the software level kept across
    #: restarts stays the one before it, so a restart mid-run comes up there.
    room_level_up = {"value": settings_store.get(ROOM_VOLUME_KEY) is not None}

    async def _room_take() -> None:
        await supervisor.stop_active()
        # A group undone under this player keeps its chain while a source
        # plays or is paused (multiroom B3); the run needs the player's own.
        if multiroom is not None:
            await multiroom.alone_now()

    async def _room_loud() -> None:
        """The output at its maximum for the run, **the DAC's own level kept
        first** - not the percentage shown, which is the playing renderer's
        own number while one is active (sofapi, 2026-11-05: two runs kept
        100 and left the output at full level)."""
        volume = state_store.state.volume
        if volume is not None and settings_store.get(ROOM_VOLUME_KEY) is None:
            settings_store.set(ROOM_VOLUME_KEY, {**keep_level(mute.audible_raw(volume.raw)),
                                                 "muted": bool(volume.muted)})
        if fixed_now["value"]:
            return
        room_level_up["value"] = True
        if volume is not None and volume.muted:
            await set_mute(False)
        raw = slider_percent_to_raw(100)
        logger.info("room: volume -> raw %s/%s for the measurement", raw, hardware_max())
        # Through the bridge, not `set_volume`, which sends to the active
        # renderer's own control while there is one.
        await volume_bridge.write_hardware(raw)

    async def _room_quiet() -> None:
        was = settings_store.get(ROOM_VOLUME_KEY)
        # Before the write, so the level put back is the one kept.
        room_level_up["value"] = False
        try:
            if not isinstance(was, dict) or fixed_now["value"]:
                return
            # On the scale in force now, which a change of output or volume
            # type during the run, or a restart, may have moved.
            raw = level_kept(was)
            if raw is None:
                # Kept as a percentage, before 2026-11-05's fix.
                raw = slider_percent_to_raw(float(was.get("percent", 0)))
            logger.info("room: volume back to raw %s/%s", raw, hardware_max())
            await volume_bridge.write_hardware(raw)
            if was.get("muted"):
                await set_mute(True)
        finally:
            settings_store.set(ROOM_VOLUME_KEY, None)

    async def _room_volume_after_restart() -> None:
        """A measurement cut short by a restart: the level it raised put
        back to the one before it."""
        if isinstance(settings_store.get(ROOM_VOLUME_KEY), dict):
            logger.info("room: a measurement was cut short; the level before it put back")
            await _room_quiet()

    async def _room_release() -> None:
        state_store.bump_settings_revision()

    def _room_playing() -> dict | None:
        """What a measurement would stop: the source playing, and whether it
        is native DSD (the design's Before states)."""
        active = supervisor.active
        meta = state_store.state.metadata
        if active is None or meta is None or meta.transport != "playing":
            return None
        name = next((s.get("name") for s in state_store.state.sources if s.get("id") == active), None)
        dsd = bool((meta.sample_rate or 0) >= 2_822_400 or meta.bit_depth == 1)
        return {"source": name, "dsd": dsd}

    room = room_control_module.RoomControl(
        settings_store,
        output=lambda: _with_software(outputs.in_force(settings.value("output_device"))[0]),
        kind=eq_control.kind_of,
        reopen=_equaliser_reopen,
        sync=lambda: equaliser.sync(),
        take=_room_take, release=_room_release, loud=_room_loud, quiet=_room_quiet,
        eq_on=lambda card: Equaliser.from_settings(settings_store.get(eq_control.KEY)).output(card).stage_wanted(
            fixed_now["value"]),
        dsd=lambda: bool(equaliser_engine.status().get("dsd")),
        # In a group, not on the chain an undone group leaves (multiroom B3).
        grouped=lambda: multiroom.grouped() if multiroom is not None else outputs.group_in_path() is not None,
        busy=_installing,
        screen=lambda: settings.value("headless") is not True,
        playing=_room_playing,
        address=lambda: f"{device_name.hostname()}.local:{config.state_port}",
        publish=state_store.set_room,
        changed=state_store.bump_settings_revision,
        # ADR-0189: every measurement and speaker check kept, to go back to.
        history=room_history.History(),
    )
    asyncio.ensure_future(equaliser.sync())
    asyncio.ensure_future(_room_volume_after_restart())
    room.publish()

    # ADR-0167 T9: covers a plugin hands over as bytes, served by the
    # state server at /plugins/<id>/artwork/<key>.
    plugin_art = PluginArtwork()
    # ADR-0180: what the radio's routes call. Playing a station takes the
    # device through the supervisor first, as any takeover does.
    radio_service = radio_service_module.RadioService(
        directory=stations, favourites=favourites, adapter=radio,
        acquire=supervisor.acquire, active=lambda: supervisor.active,
        enabled=lambda: renderer_enabled("radio"),
        country=lambda: settings.value("radio_country"), logos=station_logos)
    radio.on_station_learned(radio_service.learned)
    _publish_radio()
    state_server = StateServer(
        state_store,
        # ADR-0170: the panel proves itself; a plugin on loopback does not.
        panel_token=panel_token.ensure(),
        plugin_artwork=plugin_art,
        plex=plex,
        lyrion_known=lyrion_known,
        cable=cable,
        wifi_address=wifi_address,
        host=config.state_host,
        port=config.state_port,
        activate=activate,
        transport=transport,
        set_volume=set_volume,
        set_mute=set_mute,
        idle_page=idle_page,
        settings=settings,
        peppy=peppy,
        standby=standby,
        dashboard=dashboard,
        dashboard_page=dashboard_page,
        page=ha_page,
        page_check=page_check,
        panel_input=panel_input,
        equaliser=equaliser,
        headphones=headphones_module.Catalogue(user_agent=radio_agent),
        room=room,
        # Phase 7 (ADR-0038): the same server, and the same player, the
        # renderer adapter talks to.
        library=library,
        artistinfo=artistinfo,
        enrichment=enrichment,
        waveforms=waveforms,
        # ADR-0059: where the artwork sweep leaves what it found.
        notes=enrichment_cache,
        # ADR-0038 §8: the one SlimBrowse subtree, browsed by handles the
        # core issues.
        radio=RadioBrowser(library.rpc, lambda: lms.player_id, base_url=lambda: library.base_url),
        # ADR-0180: the player's own radio, with or without Lyrion.
        stations=radio_service,
        # ADR-0118: Lyrion's own menus, by the same handles, behind
        # Extended navigation.
        menus=LyrionMenus(library.rpc, lambda: lms.player_id, lambda: library.base_url,
                          exists=library.exists),
        # ADR-0045: the panel's answer, back to the agent that is holding
        # BlueZ's handshake open waiting for it.
        pairing_answer=pairing_agent.answer,
        # ADR-0083: what "restart the device" means is the daemon's to say.
        restore=_restore_done,
        restart_device=_restart_for,
        # ADR-0120: backgrounds placed by what they show. The models load on
        # the first picture, not at start.
        placer=placement.Placer(),
        lyrion_shares=lyrion_shares,
        lyrion_usb=lyrion_usb,
        lyrion_shares_changed=lambda: lyrion_wake.set(),
        own_server=lambda: (f"{device_name.address()}:9000"
                            if settings.value("lyrion-server.enabled") is True and device_name.address() else None),
        # ADR-0086: the panel asks for a source's mark by id; the daemon is
        # the only thing that knows where manifests live.
        plugins=installed_plugins,
        # ADR-0043: the panel reports its first painted frame and the boot
        # animation ends there, not when the kiosk unit goes active.
        splash=Splash(),
        # ADR-0104: first-boot setup and the setup network.
        setup=setup_network,
        setup_flow=setup_flow,
        # ADR-0109: what the attached screen reports, for the Screen step.
        screen_seen=screen_detect.seen,
        park=_park_renderers,
        screen_answer=_screen_answer,
        screen_new_answer=_screen_new_answer,
        settling_done=_settling_done,
        settling_hide=_settling_hide,
        # The first painted frame no longer starts Keep's countdown: the
        # question being drawn does (`_screen_shown`, 2026-10-14).
        on_painted=None,
        upload_plugin=_upload_plugin,
        uninstall_plugin=_uninstall_plugin,
        install_offered=_install_offered,
        # ADR-0169: one store for every plugin.
        store_view=_store_view,
        store_add=_store_add,
        store_remove=_store_remove,
        catalogue=catalogue,
        # ADR-0047: the idle screen's two providers.
        weather=forecast,
        wallpapers=wallpapers,
        # ADR-0050: the picker's previews are the skins' own pictures.
        skins_at=skins_at,
        ui_dir=ui_dir,
    )

    # The mixer's level at startup, so the published state carries one
    # before anybody touches the volume. `None` if amixer's output could
    # not be parsed, which stays None in the payload rather than becoming
    # a guessed number.
    initial_raw = await get_raw(config.mixer_name)
    if initial_raw is not None:
        state_store.set_volume_raw(initial_raw)
    # ADR-0146 §3: `/run` is empty after a boot, and the meters showed the
    # recording at full level until something moved the volume.
    if initial_raw is not None or volume_fixed_output():
        _publish_cut(initial_raw if initial_raw is not None else hardware_max())
    # ADR-0146 §4-5: the Gain row and the Needles row, for the meter service.
    meters.publish_gain(settings.value("meter_gain") or 0)
    meters.publish_needle_follow(settings.value("meter_follow"))

    if True:
        # ADR-0124: the software level kept across restarts - ALSA makes its
        # control again at 0 dB. Saved a second after it settles, not on
        # every step of a ramp; only while the row is on (it can be switched
        # on without a restart).
        level_save = {"task": None, "db": None}

        def _keep_software_level(state) -> None:
            if not software_on["value"] or room_level_up["value"]:
                return
            db = state.volume.db if state.volume is not None else None
            if db is None or db == level_save["db"]:
                return
            level_save["db"] = db
            if level_save["task"] is not None:
                level_save["task"].cancel()

            async def _save(value=db) -> None:
                await asyncio.sleep(1.0)
                settings_store.set(SOFTWARE_LEVEL_KEY, value)

            level_save["task"] = asyncio.ensure_future(_save())

        state_store.subscribe(_keep_software_level)

    def make_on_acquire(renderer_id: str):
        def _on_acquire() -> None:
            asyncio.create_task(supervisor.acquire(renderer_id))

        return _on_acquire

    def make_on_release(renderer_id: str):
        def _on_release() -> None:
            asyncio.create_task(supervisor.relinquish(renderer_id))

        return _on_release
    # B2, George's decision 2026-09-08: a DUMMY_MIXER renderer writes to
    # its own private snd-dummy control (image/stage-gexis/00-alsa's
    # modprobe config), not the real DAC directly - this mirrors that
    # control onto real hardware only while its renderer is active. See
    # volume.py's module docstring. One instance per such renderer (LMS,
    # Bluetooth today), built from each adapter's own declared capability
    # rather than named by hand.
    dummy_mixer_bridges = {
        renderer_id: DummyMixerBridge(
            renderer_id,
            adapter.capabilities.dummy_mixer_card,
            DUMMY_CONTROL,
            config.mixer_name,
            get_active_renderer=lambda: supervisor.active,
            # LMS fades the player out on pause by sending volume steps;
            # mirroring those published the user's volume as 0% and
            # remembered the faded level (George, 2026-09-17 - see
            # DummyMixerBridge, which waits for the control to settle
            # before reading this). Bluetooth's volume does not fade, so it
            # passes none and keeps its immediate mirroring.
            is_playing=(
                (lambda a=adapter: a.last_transport == "playing")
                if hasattr(adapter, "last_transport")
                else None
            ),
            # ADR-0053: only where the control holds the renderer's own
            # number, which each adapter declares. Bluetooth's does; LMS's
            # is squeezelite's curve of it.
            # ADR-0054 §2: the control's movement is an event, and the
            # number is read back from the renderer itself.
            on_moved=renderer_volume_moved,
        )
        for renderer_id, adapter in adapters.items()
        if adapter.capabilities.volume_mechanism is VolumeMechanism.DUMMY_MIXER
        # ADR-0054 §1: Bluetooth's control is nobody's any more - nothing
        # writes it and nothing reads it - so it gets no watcher.
        and not adapter.capabilities.volume_over_bluealsa
    }

    #: A connected renderer plugin's adapter, by id (ADR-0089). Only ever holds
    #: what is connected right now: a plugin that goes away is forgotten by the
    #: supervisor in the same breath.
    plugin_adapters: dict[str, PluginAdapter] = {}

    def _plugin_connected(session) -> None:
        """**ADR-0084/0086/0089.** A plugin said it is running.

        A `service` needs nothing further - being connected is the whole of
        what it does, which is the point of the `kind` split. A `renderer` gets
        an adapter built around this session and registered with the
        supervisor, which is what makes it a renderer rather than a connection.

        **A declaration this core cannot act on costs the plugin its
        connection**, not its arbitration: a renderer that was registered with
        wrong capabilities would be offered on the panel, chosen, and then fail
        to do what it said.
        """
        if session.kind != "renderer":
            return
        # Raising here refuses the connection and puts the reason on the wire:
        # the server calls this before `welcome` precisely so it can.
        adapter = PluginAdapter(session)
        supervisor.register(adapter)
        # **And a slot in the published state** (ADR-0089 as amended): without
        # one the panel cannot draw this source and `set_available` refuses it
        # by name, which is how the first external plugin failed after
        # everything else about it worked.
        state_store.add_renderer(session.id, adapter.capabilities)
        if adapter.capabilities.volume_managed:
            # **ADR-0053: the panel is a remote for what is playing.** The three
            # built-ins are registered at startup from this same shape; a plugin
            # arrives later and is registered here, and forgotten on the way out
            # so the panel stops offering a slider for a renderer that is gone.
            remote.register(
                session.id, steps=adapter.VOLUME_STEPS, send=adapter.set_volume,
            )
        plugin_adapters[session.id] = adapter
        # The adapter parks - the socket is its watch - but `run` is still what
        # holds its callbacks, and the supervisor's lifecycle is written around
        # a task per renderer.
        adapter.task = asyncio.ensure_future(
            adapter.run(make_on_acquire(session.id), make_on_release(session.id))
        )
        state_store.set_available(session.id, True)
        logger.info("plugins: %s is a renderer and arbitration carries it", session.id)

    def _plugin_disconnected(session) -> None:
        """**The renderer is gone** (ADR-0089).

        Forgotten by the supervisor, which clears `active` if it was the active
        one, and marked unavailable - the panel must not keep offering a source
        whose process has left.
        """
        # ADR-0142: nothing stays announced for a plugin that is not here.
        try:
            announce.withdraw(session.id)
        except OSError as exc:
            logger.warning("plugins: cannot withdraw %s's announcements: %s", session.id, exc)
        if settings.forget_reports(f"{session.id}."):
            state_store.bump_settings_revision()
        # ADR-0184: what the plugin lent goes with it.
        plex.withdraw(session.id)
        if session.id == PLEX_LENDER and _plex_row():
            state_store.bump_settings_revision()
        plugin_art.forget(session.id)
        adapter = plugin_adapters.pop(session.id, None)
        if adapter is None:
            return
        task = getattr(adapter, "task", None)
        if task is not None:
            task.cancel()
        supervisor.forget(session.id)
        remote.forget(session.id)
        state_store.drop_renderer(session.id)

    def _plugin_event(session, kind: str, message: dict) -> None:
        # Availability is the one event that means something without an
        # adapter: it is the panel's own question, and the state store has
        # held a slot per renderer since Phase 3.
        if kind == "announce":
            # ADR-0142: what a plugin wants found on the network, announced
            # by avahi under the Pi's own name - never by the plugin.
            try:
                services = announce.checked(message.get("services"),
                                            settings.value("device_name") or device_name.hostname())
            except announce.Refused as exc:
                logger.warning("plugins: %s asked to announce something refused: %s", session.id, exc)
                return
            try:
                announce.write(session.id, services)
            except OSError as exc:
                logger.warning("plugins: cannot announce for %s: %s", session.id, exc)
                return
            logger.info("plugins: announcing for %s: %s", session.id,
                        ", ".join(f"{s['name']} {s['type']} {s['port']}" for s in services) or "nothing")
            return
        if kind == "artwork":
            # ADR-0167 T9: a cover as bytes, kept for the metadata that names
            # it; any kind of plugin may send one, a renderer's is the use.
            try:
                key = plugin_art.put(session.id, message)
            except ArtworkRefused as exc:
                logger.warning("plugins: %s sent a cover that was refused: %s", session.id, exc)
                return
            logger.debug("plugins: %s handed over a cover, %s", session.id, key)
            return
        if kind == "software":
            # ADR-0174: a catalogue plugin's own download, shown on its switch
            # and in setup as ours are.
            plugin = next((p for p in installed_plugins if p.id == session.id and p.downloads), None)
            state = message.get("state")
            if plugin is None or state not in SOFTWARE_STATES:
                logger.warning("plugins: %s reported a download it does not declare, or %r", session.id, state)
                return
            plugin_software[session.id] = _plugin_software(
                plugin, state, **{k: message.get(k) for k in ("label", "from", "received", "total",
                                                              "attempt", "attempts", "error")
                                  if message.get(k) is not None})
            _publish_components()
            return
        if kind == "library":
            # ADR-0184: Plexamp's library, lent; never logged.
            plex.lend(session.id, message)
            return
        if kind == "row":
            # ADR-0119: a plugin says what one of its own rows is - a
            # service as much as a renderer, so before the adapter lookup.
            key = f"{session.id}.{message.get('key')}"
            try:
                changed = settings.report(key, message.get("state"),
                                          message.get("text"), message.get("error"))
            except (UnknownSetting, InvalidValue) as exc:
                logger.warning("plugins: %s reported an unusable row: %s", session.id, exc)
                return
            # ADR-0184: *Information from Plex* follows Plexamp's claim.
            if session.id == PLEX_LENDER and _plex_row():
                changed = True
            if changed:
                state_store.bump_settings_revision()
            return
        if kind == "available" and session.id in state_store.state.available:
            state_store.set_available(session.id, bool(message.get("available")))
            return
        adapter = plugin_adapters.get(session.id)
        if adapter is not None:
            # **ADR-0089: the socket is the watch.** These two are the edges
            # every other adapter finds by watching D-Bus or a WebSocket, and
            # they go the same place - `supervisor.acquire` and `relinquish`,
            # through the same callbacks `run` was handed.
            if kind == "acquire":
                # ADR-0193 C4: the app's level, when the plugin has it already.
                app_volume = message.get("app_volume")
                if adapter.capabilities.app_level and isinstance(app_volume, dict):
                    try:
                        value, steps = int(app_volume["value"]), int(app_volume.get("steps") or 100)
                    except (KeyError, TypeError, ValueError):
                        logger.warning("plugins: %s sent an unusable app_volume: %r", session.id, app_volume)
                    else:
                        app_levels.note(session.id, value, steps, time.monotonic())
                adapter.on_acquire()
                return
            if kind == "release":
                adapter.on_release()
                return
            if kind == "metadata":
                # **What is playing** (`docs/PLUGIN-CONTRACT.md`). The three
                # built-ins reach the same call through `on_metadata_change`;
                # this is the same destination by a different road.
                state_store.set_metadata(
                    session.id, plugin_metadata(session.id, message.get("metadata")),
                )
                return
            if kind == "queue":
                state_store.set_queue(session.id, plugin_queue(session.id, message.get("queue")))
                return
            if kind == "volume":
                # The renderer's own level changed - somebody turned it up in
                # the Plex app, or Plexamp restored what it had. Same
                # destination as every other renderer's report.
                try:
                    value = int(message["value"])
                    steps = int(message.get("steps") or adapter.VOLUME_STEPS)
                except (KeyError, TypeError, ValueError):
                    logger.warning("plugins: %s sent an unusable volume: %r",
                                   session.id, message)
                    return
                adapter.note_volume(value, steps)
                report_renderer_volume(session.id, value, steps)
                return
        logger.debug("plugins: %s sent %s", session.id, kind)

    plugin_server = PluginServer(
        installed_plugins,
        on_event=_plugin_event,
        on_connect=_plugin_connected,
        on_disconnect=_plugin_disconnected,
        # ADR-0086: a plugin's rows outlive its process, so it is handed
        # their current values rather than coming up on its own defaults.
        settings_for=lambda plugin_id: {
            key.split(".", 1)[1]: settings.value(key)
            for key in plugin_rows
            if key.startswith(f"{plugin_id}.")
        },
        # ADR-0137: whether the output is Fixed, told at connection.
        output_fixed=lambda: fixed_now["value"],
        # ADR-0199 C5: a connection is the plugin its unit runs.
        peer_unit=unit_of_peer,
    )

    # ADR-0166: multiroom - the group, Snapcast and Lyrion's own sync.
    def _group_me():
        player_id = own_id()
        if not player_id:
            return None
        return group_module.Member(id=player_id, name=settings.value("device_name") or device_name.hostname(),
                                   host=f"{device_name.hostname()}.local", port=config.state_port)

    async def _group_rechain() -> None:
        """The chain rewritten for the group, under the lock a change of
        output takes. **Renderers restarted and waited for only when one
        plays or holds the device** (bedroompi, 2026-10-28: waiting for all
        of them, Plexamp and the plugins with them, took a join 26 s). **The
        idle ones restart too, unwaited**: a renderer that has opened ALSA
        keeps the configuration it read first (LESSONS 81, 84) - on sofapi,
        out of a group, bluealsa-aplay went on writing every Bluetooth stream
        into the group's loopback."""
        async with volume_change:
            units = [a.unit_name for a in adapters.values() if getattr(a, "unit_name", None)]
            units += _plugin_renderer_units()
            held = [u for u in units if alsa.device_held_by(u)]
            lms_unit = adapters["lms"].unit_name if "lms" in adapters else None
            if group_renderers_stopped["value"]:
                group_renderers_stopped["value"] = False
                await _rewrite_output_conf("the group changed, the loopback was loaded again", wait=True)
                return
            if held == [lms_unit] or (not held and supervisor.active == "lms"):
                # **Lyrion playing here keeps playing** where its own chain
                # does not change: grouped with one Lyrion server it keeps
                # this player's chain (`BUT_LYRION`), so only `output`, which
                # nothing else holds, is new.
                if await _rechain_around_squeezelite():
                    return
            spotify_unit = adapters["spotify"].unit_name if "spotify" in adapters else None
            if supervisor.active == "spotify" and set(held) <= {spotify_unit}:
                # **ADR-0183: Spotify keeps playing on the lead** - paused,
                # the chain rewritten under it, resumed; its unit never
                # stopped, so the phone keeps the player.
                if await _rechain_around_spotify(adapters["spotify"]):
                    return
            if supervisor.active is not None or held:
                await _rewrite_output_conf("the group changed", wait=True)
                return
            chosen = _with_software(outputs.in_force(settings.value("output_device"))[0])
            if chosen is None:
                logger.error("outputs: nothing to write the group's chain to")
                return
            outputs.write(chosen, tuning=_tuning(), fixed=fixed_wanted["value"])
            await _equaliser_follows(chosen)
            await _restart_renderers(wait=False)
            logger.info("outputs: the group's chain is in place; nothing played, the renderers restart to read it")

    async def _rechain_around_spotify(spotify) -> bool:
        """The group's chain written under a paused Spotify (ADR-0183); False,
        and nothing written, when it cannot be (`rechain.keep_spotify_playing`)."""
        chosen = _with_software(outputs.in_force(settings.value("output_device"))[0])
        if chosen is None:
            return False

        async def rewrite() -> None:
            if multiroom is not None:
                await multiroom.snap.listen(None)
            others = [u for u in (*RENDERER_UNITS, *_plugin_renderer_units()) if u != spotify.unit_name]
            stop = await asyncio.create_subprocess_exec("systemctl", "stop", *others)
            await stop.wait()
            outputs.write(chosen, tuning=_tuning(), fixed=fixed_wanted["value"])
            await _equaliser_follows(chosen)
            # The others are idle here: restarted, not waited for.
            await _restart_renderers(wait=False, keep=frozenset({spotify.unit_name}))
            if multiroom is not None:
                await multiroom.relisten()

        return await rechain.keep_spotify_playing(
            spotify, holds=lambda: alsa.device_held_by(spotify.unit_name), rewrite=rewrite)

    def _wait_block(text: str | None) -> str | None:
        if not text or "pcm.output_wait {" not in text:
            return None
        start = text.index("pcm.output_wait {")
        return text[start:text.find("\n}", start) + 2]

    async def _rechain_around_squeezelite() -> bool:
        """The group's chain written under a playing Squeezelite, when its own
        part (`output_wait`) is unchanged; False, and nothing written, when
        it would change, or the card cannot be asked what it takes."""
        chosen = _with_software(outputs.in_force(settings.value("output_device"))[0])
        if chosen is None or outputs.needs_plug(chosen.card) is None:
            return False
        try:
            before = outputs.CONF_PATH.read_text()
        except OSError:
            return False
        # What `write` would put there, written aside first: the same call,
        # so DSD's chain and the widening come out as they would.
        aside = Path("/run/gexis/output.conf.group")
        try:
            aside.parent.mkdir(parents=True, exist_ok=True)
            aside.unlink(missing_ok=True)
            outputs.write(chosen, path=aside, tuning=_tuning(), fixed=fixed_wanted["value"])
            wanted = aside.read_text()
        except OSError:
            return False
        finally:
            aside.unlink(missing_ok=True)
        if _wait_block(before) is None or _wait_block(before) != _wait_block(wanted):
            return False
        outputs.write(chosen, tuning=_tuning(), fixed=fixed_wanted["value"])
        try:
            after = outputs.CONF_PATH.read_text()
        except OSError:
            after = None
        if _wait_block(after) != _wait_block(before):
            # The file as written differs where Squeezelite reads (DSD's
            # chain): it reopens, as any rewrite makes it.
            await _restart_renderers(wait=True)
        else:
            # The others, idle, read the new `output` only if restarted.
            await _restart_renderers(wait=False, keep=frozenset({"squeezelite.service"}))
        _watch_renderers_cards(chosen.card)
        logger.info("outputs: the group's chain is in place under Lyrion, which plays on")
        return True

    def _group_chain_card() -> tuple[str | None, bool, bool]:
        """The card the group's music plays to here, whether the chain in
        front of it takes 32 bits whatever the card does, and every rate (the
        equaliser's resampler, HDMI's conversion)."""
        output = _with_software(outputs.in_force(settings.value("output_device"))[0])
        if output is None:
            return None, True, True
        eq_on = outputs.eq_in_path(output.card)
        plug = outputs.needs_plug(output.card) is True
        return output.card, bool(eq_on or plug or outputs.widens(output.card)), bool(eq_on or plug)

    def _group_after_client(rate: int | None) -> float:
        """ADR-0166 D7 as amended: what comes after this player's client and
        Snapcast cannot see - CamillaDSP's hold on every sample while the
        equaliser is on, at the rate it plays to the card
        (`eq_engine.playing_rate`). None but that: the card's own delay is
        for the measurement."""
        output = _with_software(outputs.in_force(settings.value("output_device"))[0])
        if output is None or not outputs.eq_in_path(output.card):
            return 0.0
        return eq_latency_ms(eq_engine.playing_rate(output.card, rate or 44100))

    #: The renderers were stopped for the loopback's reload: the next chain
    #: rewrite starts them again, whether or not anything played.
    group_renderers_stopped = {"value": False}

    async def _before_loopback_reload() -> None:
        """**Nothing may hold a loopback while the module is loaded again**:
        the renderers, CamillaDSP and the equaliser engine's own watch
        (sofapi, 2026-10-28: the watch alone kept the module in use, the
        reload failed, and the renderers stopped for it stayed stopped)."""
        group_renderers_stopped["value"] = True
        await equaliser_engine.suspend()
        stop = await asyncio.create_subprocess_exec(
            "systemctl", "stop", *RENDERER_UNITS, eq_engine.UNIT, *_plugin_renderer_units())
        await stop.wait()

    multiroom = multiroom_module.Multiroom(
        store=state_store, players=state_server.players, snap=snapcast.Snapcast(), me=_group_me,
        local_active=lambda: supervisor.active, stop_source=supervisor.stop_active,
        rechain=_group_rechain, chain_card=_group_chain_card,
        set_own_volume=set_volume, set_own_mute=set_mute,
        screen=lambda: settings.value("headless") is not True,
        lms=lms, lms_on=lambda: renderer_enabled("lms"),
        before_reload=_before_loopback_reload, after_client=_group_after_client)
    outputs.group_in_path = lambda: multiroom.chain
    state_server.multiroom = multiroom
    lms.on_sync_change(multiroom.on_lyrion_sync)

    logger.info("gexis-core starting: adapters=%s", list(adapters))
    await asyncio.gather(
        # ADR-0077: through the gate, not directly - an adapter runs while its
        # source row is on and not while it is off.
        *(
            _run_renderer(rid, adapter, make_on_acquire(rid), make_on_release(rid))
            for rid, adapter in adapters.items()
        ),
        volume_bridge.run(),
        bluetooth_volume.run(),
        # ADR-0141 D5: the jack for an HDMI output with nothing connected.
        _watch_standin(),
        *(bridge.run() for bridge in dummy_mixer_bridges.values()),
        peppy.run(),
        # The `wifi` row's value, kept current from here rather than read on
        # the request path - where it measured 3.2 s and blocked everything.
        wifi.watch_connected(),
        # ADR-0104: decided once at boot; holds the setup network while it is
        # needed and gives the radio back to a saved network when one returns.
        setup_network.run(),
        # ADR-0134: and after boot, a network gone two minutes opens it again.
        setup_network.watch(),
        # ADR-0135: the screen off at the owner's standby times.
        standby_schedule.run(),
        # ADR-0156: the dashboard's times, in place of the idle screen.
        dashboard_schedule.run(),
        # ADR-0135 as amended 2026-10-20: the screen as it really is at start
        # - a standby outlives a core restart; this core would call it on.
        _reconcile_standby(),
        # ADR-0136: the other players on the network, kept warm for the phone.
        state_server.watch_players(),
        # ADR-0166: a group kept from before this start, in force again.
        multiroom.start(),
        # ADR-0084: the socket plugins connect to. Served for the life of the
        # process, beside the one the browser uses.
        plugin_server.run(),
        # ADR-0142, Finding 148: a systemd reload takes the uploaded plugins'
        # port-5353 block off; it is set again after each one.
        mdns_block.watch(),
        state_server.run(),
        lyrion_known.run(),
    )


if __name__ == "__main__":
    asyncio.run(main())
