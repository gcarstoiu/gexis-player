"""`main()`'s own wiring, where it cannot be run here.

`main()` builds the whole daemon in one function - D-Bus, ALSA, systemd -
so what these check is read from its source, the way
`test_sources_off.py` checks the reconciliation - with, at the end, the
adapters' watch loops its renderer gate relies on. Each is a defect found
by the code review of 2026-10-12.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "src" / "gexis_core" / "__main__.py"


def _main_body() -> list[ast.stmt]:
    tree = ast.parse(MAIN.read_text())
    [main] = [n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "main"]
    return main.body


def test_no_output_at_all_does_not_leave_the_visualiser_flag_unbound():
    """`meters_available` was assigned only when an output was found and read
    unconditionally later, so the "no playback output found at all" path the
    log line means to survive raised UnboundLocalError and systemd gave up
    after five restarts - no panel, no phone."""
    body = _main_body()
    assigned = [
        i for i, stmt in enumerate(body)
        if isinstance(stmt, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "meters_available" for t in stmt.targets)
    ]
    branch = next(
        i for i, stmt in enumerate(body)
        if isinstance(stmt, ast.If) and "chosen_output is None" in ast.unparse(stmt.test)
    )
    assert assigned and assigned[0] < branch


def _closure(name: str) -> str:
    """The source of one function defined inside `main()`."""
    for node in ast.walk(ast.Module(body=_main_body(), type_ignores=[])):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.unparse(node)
    raise AssertionError(name)


def test_a_change_of_output_carries_every_kept_level_to_the_new_scale():
    """A change of output or volume type changed what a raw number means and
    kept the published level, Mute's and the one before Fixed as they were.
    The carry has to come straight after the new scale and before the Fixed
    choice, which records the level to come back to from the published one
    (Software -> Fixed recorded the software stage's raw and later wrote it
    to the DAC, up to full scale)."""
    switch = _closure("_switch_output")
    assert switch.index("use_scale(") < switch.index("_carry_levels(") < switch.index(
        "_apply_output_mode(force=True)"
    )
    carry = _closure("_carry_levels")
    for needle in ("forget_position()", "mute.carry(", "before_fixed['raw'] = carry_raw(",
                   "publish_volume(carry_raw("):
        assert needle in carry, needle


def test_a_change_of_output_puts_the_level_shown_on_the_new_card():
    """In Hardware the new card was left at whatever its control held, under a
    panel showing another level; in Fixed it was never taken to full scale."""
    switch = _closure("_switch_output")
    tail = switch[switch.index("forget_mixers()"):]
    assert "set_raw(volume_bridge.mixer_name, hardware_max())" in tail
    assert "volume_bridge.write_hardware(state_store.state.volume.raw)" in tail
    assert tail.index("write_hardware(") < tail.index("_restart_renderers(")


def test_fixed_writes_full_scale_to_the_control_in_use():
    """`config.mixer_name` is the control the daemon started with - the
    software stage after a start in Software, the old card's after a change of
    output - so Fixed wrote full scale to a control no longer in the chain."""
    apply = _closure("_apply_output_mode")
    assert "config.mixer_name" not in apply
    assert "set_raw(volume_bridge.mixer_name, hardware_max())" in apply


def test_from_fixed_to_software_starts_at_the_level_to_come_back_to():
    """With nothing published in Fixed and no software level stored,
    `_start_software_volume` read the card - at full scale in Fixed - and the
    software stage came up at 0 dB."""
    software = _closure("_set_software_volume")
    assert "level_after_fixed(before_fixed['raw']" in software


def test_a_switched_off_source_is_not_restarted_with_the_others():
    """A plain `systemctl restart` of the three renderer units starts one that
    is stopped and disabled: changing the output, the volume type or the
    visualiser's tuning brought a switched-off source back, outside
    arbitration (ADR-0077)."""
    for name in ("_switch_output", "_rewrite_output_conf", "_change_volume_type"):
        body = _closure(name)
        assert "'restart', 'squeezelite.service'" not in body, name
        # Directly, or through `_rewrite_output_conf`, checked here as well
        # (a change of volume type rewrites the output since ADR-0144).
        assert "_restart_renderers(" in body or "_rewrite_output_conf(" in body, name
    assert "renderer_enabled(rid)" in _closure("_restart_renderers")


def test_a_renderer_plugin_reopens_the_output_with_the_built_ins():
    """Only the three built-ins were stopped and restarted on a change of
    output, so a playing Plexamp kept the old card open while the volume and
    arbitration moved to the new one."""
    for name in ("_switch_output", "_rewrite_output_conf"):
        assert "*_plugin_renderer_units()" in _closure(name), name
    restart = _closure("_restart_renderers")
    assert "restart_if_enabled(unit) for unit in _plugin_renderer_units()" in restart
    assert "p.kind == 'renderer'" in _closure("_plugin_renderer_units")


def test_a_source_switch_waits_for_the_one_before_it():
    """Each write of a source row ran its own `_apply_renderer` with no lock,
    so a quick off -> on let the slower "off" finish last: Bluetooth's radio
    powered down, or go-librespot stopped, under a switch that said on. The
    row is read inside the lock, so the last tap wins."""
    apply = _closure("_apply_renderer")
    assert "async with renderer_locks.setdefault(renderer_id" in apply
    now = _closure("_apply_renderer_now")
    assert now.index("on = renderer_enabled(renderer_id)") < now.index("set_unit_enabled(")


def test_a_plugin_s_queue_is_published_as_a_queue():
    """A plugin's `queue` event was stored as its own list, which has no
    `to_json`: once the plugin was active every broadcast raised, starting
    with the one inside `Supervisor.acquire`, so the outgoing renderer was
    never released."""
    import json

    from gexis_core.__main__ import plugin_queue
    from gexis_core.model import Queue

    queue = plugin_queue("plexamp", [{"title": "a", "duration": "12"}, "not a track"])
    assert isinstance(queue, Queue)
    assert [item.title for item in queue.items] == ["a", None]
    assert queue.items[0].duration == 12.0 and queue.items[0].source_type == "plexamp"
    json.dumps(queue.to_json())
    assert plugin_queue("plexamp", {"items": []}) is None
    assert "plugin_queue(session.id" in _closure("_plugin_event")


def test_a_plugin_s_metadata_drops_what_cannot_be_published():
    """The review of 1.16.1: a character UTF-8 cannot encode - half an emoji,
    cut by its sender - and numbers that are not finite were kept. The first
    stopped every broadcast; the second reached the screens as JSON they
    refuse, or raised."""
    import json

    from gexis_core.__main__ import plugin_metadata

    line = ('{"title": "Song \\ud83c", "artist": "A\\udcff B", "position": NaN, "duration": "Infinity", '
            '"sample_rate": 1e400, "bit_depth": 24, "unavailable": ["next\\ud800"]}')
    m = plugin_metadata("plexamp", json.loads(line))
    assert (m.title, m.artist, m.unavailable) == ("Song ", "A B", frozenset({"next"}))
    assert (m.position, m.duration, m.sample_rate, m.bit_depth) == (None, None, None, 24)
    json.dumps(m.to_json(), allow_nan=False, ensure_ascii=False).encode("utf-8")


def test_a_plugin_title_cut_mid_emoji_reaches_the_screens(tmp_path):
    """As `main()` wires them: the moOde file's writer first, the broadcast
    after it."""
    import json

    from gexis_core.__main__ import plugin_metadata
    from gexis_core.adapters.base import Capabilities, VolumeMechanism
    from gexis_core.metadata_file import MetadataFileWriter
    from gexis_core.state import StateStore

    caps = Capabilities(audio_connection="output", acquisition_events=frozenset(), supports_artwork=False,
                        supports_sample_rate=False, volume_managed=False,
                        volume_mechanism=VolumeMechanism.DUMMY_MIXER)
    store = StateStore({"lms": caps})
    store.add_renderer("plexamp", caps)
    store.subscribe(MetadataFileWriter(tmp_path / "currentsong.txt").write)
    broadcasts = []
    store.subscribe(broadcasts.append)
    store.set_active("plexamp")
    message = json.loads('{"t": "metadata", "metadata": {"title": "Song \\ud83c", "artist": "A"}}')
    store.set_metadata("plexamp", plugin_metadata("plexamp", message["metadata"]))
    store.set_volume_raw(100)
    assert broadcasts[-2].metadata.title == "Song " and broadcasts[-1].volume.raw == 100
    assert "title=Song \n" in (tmp_path / "currentsong.txt").read_text()


class _Stop(BaseException):
    """Ends a `run()` loop from inside a test, as a cancel would."""


async def _second_watch_reached(adapter, watch_name, monkeypatch):
    calls = []

    async def watch(*_args):
        calls.append(1)
        if len(calls) == 1:
            raise ValueError("an empty reply")
        raise _Stop

    async def no_wait(_seconds):
        pass

    import asyncio as _asyncio
    monkeypatch.setattr(adapter, watch_name, watch)
    monkeypatch.setattr(_asyncio, "sleep", no_wait)
    available = []
    adapter.on_availability_change(available.append)
    try:
        await adapter.run(None, None)
    except _Stop:
        pass
    return len(calls), available


async def test_an_unexpected_error_does_not_end_lms_s_watch(monkeypatch):
    """LMS's `run()` caught only connection errors, so one malformed reply -
    ValueError, TypeError, IndexError - ended its watch for the life of the
    process, in silence."""
    from gexis_core.adapters.lms import LmsAdapter

    calls, available = await _second_watch_reached(
        LmsAdapter("127.0.0.1", 9000, "gexis"), "_watch", monkeypatch)
    assert calls == 2 and available == [False]


async def test_an_unexpected_error_does_not_end_spotify_s_watch(monkeypatch):
    from gexis_core.adapters.spotify import SpotifyAdapter

    calls, available = await _second_watch_reached(
        SpotifyAdapter("127.0.0.1", 3678), "_watch_events", monkeypatch)
    assert calls == 2 and available == [False]


def test_a_watch_that_ends_is_logged_and_started_again():
    gate = _closure("_run_renderer")
    assert "task.add_done_callback(ended)" in gate
    assert "if task is not None and task.done():" in gate


def test_setup_over_the_cable_counts_as_setup_running():
    """Review, 2026-10-12: setup over Ethernet runs 'online' with setup still
    needed; a screen chosen then restarted the player half-way through Finish."""
    from gexis_core.__main__ import _setup_running
    assert _setup_running({"network": "online", "needed": True})
    assert _setup_running({"network": "open", "needed": False})
    assert not _setup_running({"network": "online", "needed": False})
    assert not _setup_running(None)


def test_a_change_of_output_stops_the_source_playing_first():
    """George, 2026-10-12 (answer 12: "Yes"): switching the output while music
    plays stops the playing source first, as a change of volume type does
    (ADR-0046 amended 2026-10-11) - so nothing resumes onto the new output by
    itself, and whoever plays next starts fresh, with its Starting volume.
    Before the renderers are stopped, and under the same lock as a change of
    volume type, which also rewrites the output and restarts the renderers."""
    switch = _closure("_switch_output")
    assert "await supervisor.stop_active()" in switch
    assert switch.index("supervisor.stop_active()") < switch.index("'systemctl', 'stop'")
    change = _closure("_change_output")
    assert change.index("async with volume_change") < change.index("await _switch_output()")
    # George, 2026-10-18: the Volume row's limits follow the chosen output at
    # once, before the switch - setup writes the volume type right after it.
    assert re.search(r'"output_device": lambda _value=None: \(\s*_restrict_for_chosen_output\(\), asyncio\.ensure_future\(_change_output\(\)\)\)\[1\]',
                     MAIN.read_text())


def test_rotating_finds_the_screen_in_use_by_the_name_settings_shows():
    """ADR-0109 (George, 2026-10-12): *Screen rotation* on a screen laid out
    from its own mode logged "not a screen gexis knows" and turned nothing -
    the screen was looked up in the list by its Settings name, and an
    "Other screen" is in no list."""
    choose = _closure("_choose_screen")
    assert "screen_apply.named(" in choose and "screens.by_label(" not in choose


def test_a_screen_chosen_in_settings_is_applied_on_the_port_it_is_on():
    """ADR-0109 (George, 2026-10-12): a choice was always written for
    HDMI-A-1, so a screen on the second port lost its mode, touch and
    standby the moment it was chosen. ADR-0158: through `connector_for`,
    which puts a DSI model on DSI and anything else where `connector_now`
    finds the screen (its behaviour: test_screen_apply)."""
    choose = _closure("_choose_screen")
    assert "screen_apply.connector_for(model)" in choose


def test_fixed_on_an_output_with_no_control_writes_nothing():
    """sofapi's USB DAC, 2026-10-12: Fixed wrote full scale to the HAT's
    control name, which the card does not have, and warned for it. With no
    control, Fixed has already taken the software stage out: nothing to set."""
    source = MAIN.read_text()
    guard = source.index("fixed_on.control is None")
    write = source.index("await set_raw(volume_bridge.mixer_name, hardware_max())")
    assert guard < write
    assert "return" in source[guard:write]


def test_a_plugins_announcements_are_written_on_its_event_and_go_with_it():
    """ADR-0142: `announce` written through the checks, withdrawn at disconnect,
    and every plugin's cleared when the core starts."""
    source = MAIN.read_text()
    event = source[source.index("def _plugin_event"):]
    assert "announce.checked(" in event[:event.index("announce.write(")]
    gone = source[source.index("def _plugin_disconnected"):]
    assert "announce.withdraw(session.id)" in gone[:gone.index("supervisor.forget")]
    assert "announce.clear()" in source


def test_squeezelite_is_restarted_at_start_when_its_options_changed():
    """ADR-0143: it reads them only when it starts, and it starts before the
    core - so a first boot with a DAC above 384 kHz would keep no limit."""
    source = MAIN.read_text()
    block = source[source.index("squeezelite_env_was = _squeezelite_env()"):]
    block = block[:block.index("alsa.set_card(chosen_output.card)")]
    assert "outputs.card_running(" in block and '"restart", "squeezelite.service"' in block


def test_the_fixed_note_says_dsd_plays_natively_only_where_the_dac_takes_it():
    """ADR-0144: native DSD follows Fixed; said on the Volume row, and only
    for a DAC that takes DSD."""
    notes = _closure("_volume_notes")
    assert "outputs.native_dsd(chosen.card) is None" in notes and "return {}" in notes
    assert "DSD files play natively" in notes
    assert "VOLUME_KEY: lambda: _volume_notes()" in MAIN.read_text()


def test_the_screen_port_choice_moves_the_screen_and_forgets_itself():
    """ADR-0141 D2: shown only with both ports connected; choosing applies the
    screen on that port (Keep, restart), and the stored value goes so the row
    shows the port in use. ADR-0147 D1: the screen there - the panel, or a TV
    by its own mode - marked as chosen, so the start honours it."""
    body = _closure("_choose_screen_port")
    assert "settings_store.delete('screen_port')" in body
    assert "screen_watch.target(port)" in body
    assert "screen_apply.Applied(model.id, rotation, connector, chosen=True)" in body
    assert "screen_apply.choose(applied" in body and "_systemctl_reboot()" in body
    source = MAIN.read_text()
    assert '"screen_port": lambda: not settings_store.get("headless")' in source
    # One tile (George, 2026-10-12): what is on each port beside its choice,
    # an empty port greyed, and information only on a one-port board.
    assert '"screen_port": lambda: {_port_label(p.connector): _port_line(p.connector)' in source
    assert '"Nothing connected"' in source and '"screen_port_info": lambda: not settings_store.get("headless")' in source


def test_the_jack_stands_in_and_is_never_fixed_while_it_does():
    """ADR-0141 D5 (George, 2026-10-12): fall back to the jack, back by itself,
    and the jack on its own control - Fixed would be full level into
    headphones."""
    source = MAIN.read_text()
    assert "_watch_standin()," in source
    assert "outputs.resolve(settings.value(\"output_device\"))" not in source, "every lookup goes through in_force"
    fixed = _closure("_fixed_wanted")
    assert "not outputs.in_force(settings.value('output_device'))[1]" in fixed
    assert "await _switch_output()" in _closure("_watch_standin")


def test_the_stand_in_watcher_leaves_a_change_of_output_to_the_one_who_made_it():
    """Finding 125 #10 (2026-10-14): the watcher kept what it last saw to
    itself, so every change of output the user made looked to it like a port
    going or coming back - within 3 s it logged a stand-in that was not one
    and switched the output a second time, outside the lock the user's own
    switch holds, stopping a source started in between. It acts now only on
    the output in force changing under the same stored choice, measured
    against what the last switch put in force."""
    from gexis_core.__main__ import standin_due

    hdmi = "HDMI 1"
    switched = (hdmi, "vc4hdmi0", False)            # what the last switch did
    assert not standin_due(None, switched)          # nothing seen yet
    assert not standin_due(switched, switched)
    # The receiver switched off: the same choice, the jack now in force.
    assert standin_due(switched, (hdmi, "Headphones", True))
    # And back.
    assert standin_due((hdmi, "Headphones", True), switched)
    # The user chose the jack: a new stored choice is the user's own switch,
    # which is under way or queued behind the lock - never the watcher's.
    assert not standin_due(("DAC2 HD", "sndrpihifiberry", False), ("Headphones", "Headphones", False))
    assert not standin_due(switched, ("HDMI 2", "Headphones", True))


def test_the_stand_in_watcher_reads_the_setting_on_the_loop(tmp_path):
    """1.0.0 and 1.0.1: `_output_now` ran whole in a worker thread, and the
    settings store's SQLite connection refuses any thread but its own - every
    3 s "cannot tell the output in force", and the jack never stood in. The
    source tests above passed throughout; this one reads the store as the
    watcher did."""
    import asyncio
    import sqlite3

    import pytest

    from gexis_core.settings import SettingsStore

    store = SettingsStore(tmp_path / "settings.db")
    with pytest.raises(sqlite3.ProgrammingError):
        asyncio.run(asyncio.to_thread(store.get, "output_device", None))
    watch, now = _closure("_watch_standin"), _closure("_output_now")
    assert "to_thread(_output_now)" not in watch and "await _output_now()" in watch
    assert now.index("settings.value('output_device')") < now.index("asyncio.to_thread(outputs.in_force, stored)")


def test_the_stand_in_watcher_switches_under_the_lock_from_what_a_switch_recorded():
    """Finding 125 #10: what a switch put in force is shared, set by
    `_switch_output` itself, and the watcher switches only under
    `volume_change`, looking again once it holds it."""
    switch = _closure("_switch_output")
    assert "output_seen['value'] =" in switch
    watch = _closure("_watch_standin")
    assert "output_seen['value']" in watch and "last" not in re.findall(r"\b\w+\b", watch)
    held = watch.index("async with volume_change")
    assert watch.count("standin_due(") == 2 and watch.rindex("standin_due(") > held
    assert held < watch.index("await _switch_output()")


def test_a_visualiser_not_running_with_skins_installed_is_started():
    """sofapi, 2026-10-18: a held restart of the visualiser, lost when the
    core restarted, left the phone's visualiser button with no window."""
    up = _closure("_visualiser_running")
    assert "skin_packs.installed" in up and "is-active" in up
    assert up.index("visualiser_held['settling']") < up.index("await _restart_visualiser()"), \
        "held while the settling screen is up, as the restart itself is"
    assert "asyncio.ensure_future(_visualiser_running())" in MAIN.read_text()


class _Card:
    """The level control, as the room run writes it through the bridge."""

    def __init__(self) -> None:
        self.written: list[int] = []

    async def write_hardware(self, raw: int) -> None:
        self.written.append(raw)


def _room_level(store: dict, card: _Card) -> tuple[dict, object]:
    """`_room_loud`, `_room_quiet` and the restart's put-back as `main()`
    defines them, over a store and the volume module's own scale."""
    import logging
    import types

    from gexis_core import volume as vol

    state = types.SimpleNamespace(volume=None)
    ns = dict(vol.__dict__)
    ns.update(
        settings_store=types.SimpleNamespace(get=store.get, set=store.__setitem__),
        state_store=types.SimpleNamespace(state=state), volume_bridge=card,
        mute=vol.Mute(card.write_hardware, lambda: None),
        fixed_now={"value": False}, room_level_up={"value": False},
        ROOM_VOLUME_KEY="_room_volume_before", logger=logging.getLogger("test"),
    )
    for name in ("_room_loud", "_room_quiet", "_room_volume_after_restart"):
        exec(_closure(name), ns)
    return ns, state


def _jack():
    from gexis_core import mixer_scale
    return mixer_scale.Scale(raw_min=-10239, raw_max=400, db_min=-102.39, db_step=0.01)


async def test_the_level_before_a_measurement_goes_back_on_the_scale_in_force(monkeypatch):
    """**The review of 1.16.1.** The level before a run was kept as a bare
    raw and written back on whatever scale was in force at the end: the jack
    standing in for HDMI mid-run got the software stage's -30 dB (raw 240)
    as its own raw 240, above 0 dB."""
    import types

    from gexis_core import outputs
    from gexis_core import volume as vol

    soft, jack = outputs.SOFTVOL_SCALE, _jack()
    monkeypatch.setattr(vol, "_scale", soft)
    store, card = {}, _Card()
    ns, state = _room_level(store, card)
    state.volume = types.SimpleNamespace(raw=soft.raw(-30.0), muted=False)
    await ns["_room_loud"]()
    assert card.written[-1] == soft.top
    vol.use_scale(jack)
    await ns["_room_quiet"]()
    assert jack.db(card.written[-1]) == -30.0
    assert store["_room_volume_before"] is None


async def test_a_run_cut_short_goes_back_on_the_output_the_restart_came_up_on(monkeypatch):
    """A restart mid-run that comes up on another output (the review of
    1.16.1): the software stage's -30 dB was written to the DAC2 HD as its
    raw 240, its 0 dB."""
    import types

    from gexis_core import mixer_scale, outputs
    from gexis_core import volume as vol

    soft = outputs.SOFTVOL_SCALE
    monkeypatch.setattr(vol, "_scale", soft)
    store = {}
    ns, state = _room_level(store, _Card())
    state.volume = types.SimpleNamespace(raw=soft.raw(-30.0), muted=False)
    await ns["_room_loud"]()
    # The next start, on the DAC2 HD.
    vol.use_scale(mixer_scale.DAC2_HD)
    card = _Card()
    ns, _ = _room_level(store, card)
    await ns["_room_volume_after_restart"]()
    assert mixer_scale.DAC2_HD.db(card.written[-1]) == -30.0


async def test_a_level_kept_before_its_scale_was_goes_back_as_it_was(monkeypatch):
    """A run cut short on 1.16.1 kept no scale: its raw is the scale's in
    force, as it was taken then."""
    from gexis_core import mixer_scale
    from gexis_core import volume as vol

    monkeypatch.setattr(vol, "_scale", mixer_scale.DAC2_HD)
    card = _Card()
    ns, _ = _room_level({"_room_volume_before": {"raw": 180, "muted": False}}, card)
    await ns["_room_volume_after_restart"]()
    assert card.written == [180]


def test_the_carry_over_takes_carried_ids_out_of_the_plugins_page_record(tmp_path):
    """The review of 1.16.1: a carried plugin's id stayed in `_plugins_added`,
    so a Remove did not stick. The writer `main()` hands the carry-over, run
    on a real store."""
    from gexis_core import plugin_store
    from gexis_core.settings import SettingsStore
    [call] = [n for n in ast.walk(ast.Module(body=_main_body(), type_ignores=[]))
              if isinstance(n, ast.Call) and ast.unparse(n.func) == "carry_over.carry"]
    writer = next(k.value for k in call.keywords if k.arg == "write_added")
    store = SettingsStore(tmp_path / "settings.db")
    store.set(plugin_store.ADDED, ["beszel", "visualiser-skins"])
    write = eval(compile(ast.Expression(writer), str(MAIN), "eval"),
                 {"settings_store": store, "plugin_store": plugin_store})
    write({"visualiser-skins"})
    assert store.get(plugin_store.ADDED) == ["visualiser-skins"]


def test_the_radio_s_unit_is_started_for_a_station_never_enabled_or_restarted():
    """ADR-0180: `gexis-radio.service` is static. Treated as the other
    sources' units, the switch would `enable --now` it - mpv idling from boot
    - the start-up check would find it "disagreeing" at every boot, and a
    change of output would `restart`, which starts a stopped unit."""
    from gexis_core.__main__ import CORE_STARTED, RENDERER_ROWS, RENDERER_UNITS
    from gexis_core.adapters.radio import RadioAdapter

    assert "radio" in CORE_STARTED and RENDERER_ROWS["radio"] == "radio_enabled"
    now = _closure("_apply_renderer_now")
    assert now.index("if renderer_id in CORE_STARTED") < now.index("set_unit_enabled(adapter.unit_name, on)")
    assert "await adapter.release()" in now
    assert "renderer_id not in CORE_STARTED" in _closure("_reconcile_sources")
    restart = _closure("_restart_renderers")
    assert "rid not in CORE_STARTED" in restart and ".reopen()" in restart
    # Stopped with the others before the chain is rewritten, so it reads the
    # new one when it opens the device again.
    assert RadioAdapter.unit_name in RENDERER_UNITS
    for name in ("_switch_output", "_rewrite_output_conf", "_before_loopback_reload"):
        assert "*RENDERER_UNITS" in _closure(name), name


def test_every_built_in_renderer_s_unit_is_stopped_before_the_chain_is_rewritten():
    """The list is written out once; a renderer added later must be in it."""
    from gexis_core.__main__ import RENDERER_UNITS
    from gexis_core.adapters.bluetooth import BluetoothAdapter
    from gexis_core.adapters.lms import LmsAdapter
    from gexis_core.adapters.radio import RadioAdapter
    from gexis_core.adapters.spotify import SpotifyAdapter

    for adapter in (LmsAdapter, SpotifyAdapter, BluetoothAdapter, RadioAdapter):
        assert adapter.unit_name in RENDERER_UNITS, adapter.__name__


def test_an_app_s_level_before_the_volume_step_is_kept_not_applied():
    """ADR-0193: the app's level arriving before the takeover's volume step is
    kept for it, ahead of the hold and of the DAC."""
    report = _closure("report_renderer_volume")
    assert report.index("app_levels.pending(") < report.index("start_guard.held(")
    assert report.index("app_levels.pending(") < report.index("volume_bridge.write_hardware(")


def test_a_handed_level_is_held_whether_or_not_the_dac_came_down():
    """ADR-0193, the gap: with the level before under the cap the core armed no
    hold, and a level arriving after the plugin's own 1 s reached the DAC."""
    hand = _closure("hand_level_to")
    assert hand.count("start_guard.handed(") == 1, "one hold, armed whether or not lowered"
    assert hand.index("start_guard.handed(") < hand.index("if lowered:")
    assert "if lowered:\n            start_guard.told(" not in hand
    assert hand.index("_app_level(adapter)") < hand.index("start_guard.handed(")


def test_the_app_s_level_is_taken_after_the_steps_are_asked():
    """A report that came while the steps were asked is in `app_levels`; the
    pending mark goes only once the step can no longer miss it."""
    start = _closure("_start_at_app_level")
    assert start.index("get_volume_steps()") < start.index("app_levels.done(") < start.index("app_levels.take(")


def test_no_name_is_imported_twice_into_the_core_s_main_module():
    """ADR-0193's first build imported the module `start_level` and, further
    down, `volume.start_level`: the second won, `main()` raised at its first
    use, and the core restarted in a loop on sofapi. Importing the module
    and every test passed - none of them runs `main()`."""
    import collections
    tree = ast.parse((Path(__file__).resolve().parents[1] / "src" / "gexis_core" / "__main__.py").read_text())
    names = collections.Counter()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            names.update(a.asname or a.name for a in node.names)
        elif isinstance(node, ast.Import):
            names.update(a.asname or a.name for a in node.names if a.asname or "." not in a.name)
    assert not [name for name, count in names.items() if count > 1]


def test_a_quiet_hold_comes_before_anything_that_moves_the_sound():
    """ADR-0194 C2 and C4: inside the hold, and the phone's rounding after it,
    a renderer's report reaches neither the remote nor the DAC."""
    report = _closure("report_renderer_volume")
    quiet, rounding = report.index("start_guard.quiet("), report.index("start_guard.rounding(")
    assert report.index("app_levels.pending(") < quiet < rounding < report.index("start_guard.held(")
    assert rounding < report.index("remote.report(") < report.index("volume_bridge.write_hardware(")


def test_every_hand_over_holds_quietly_and_closes_the_hold():
    """ADR-0194 C1, C3: `hand_level_to`'s hold is quiet, and closed by one
    tell when it is over; Bluetooth's and a restart's are not. ADR-0198 F3:
    armed before the DAC is written and before the renderer is asked."""
    hand = _closure("hand_level_to")
    assert hand.count("quiet=True") == 1 and hand.count("_close_hold_later(") == 1
    held = hand.index("start_guard.handed(")
    assert held < hand.index("volume_bridge.write_hardware(") and held < hand.index("get_volume_steps()")
    assert "quiet=True" not in _closure("_hold_the_level_playing")
    close = _closure("_close_hold")
    assert close.index("start_guard.wait_over(") < close.index("start_guard.finish(")
    assert close.index("start_guard.finish(") < close.index("STEP_POINTS") < close.index("adapter.set_volume(")
    # Recorded before the send: the renderer's echo came back first (sofapi, 2026-12-06).
    assert close.index("start_guard.retold(") < close.index("adapter.set_volume(")
    assert "volume_bridge.write_hardware(" not in close, "the sound does not move"


def test_the_equaliser_s_margin_is_read_before_any_headroom():
    """ADR-0162 C3: `eq_margin` set once, right after the settings' migrations
    and before the equaliser's engine or any give-back is made."""
    src = MAIN.read_text()
    at = src.index('eq_set_margin(settings_store.get("eq_margin"')
    assert src.index("settings_migrations.migrate(settings_store)") < at
    assert at < src.index("give_back_for(") and at < src.index("EqEngine(")


def test_lyrion_is_reclaimed_only_when_another_source_s_session_ended():
    """ADR-0198 F9: with *Reclaim Lyrion* on, every change to nobody took
    Lyrion back - Lyrion powered off in its app came straight back on, and
    so did a change of output or volume type (`stop_active`). Run here: the
    active change no longer reclaims, the session's end does, not Lyrion's."""
    import types

    reclaimed = []
    fakes = {
        "state_store": types.SimpleNamespace(set_active=lambda rid: None),
        "app_levels": types.SimpleNamespace(took=lambda *a: None),
        "_app_level": lambda adapter: False, "adapters": {},
        "volume_fixed_output": lambda: False, "time": types.SimpleNamespace(monotonic=lambda: 0.0),
        "multiroom": None, "dashboard": None, "publish_volume": lambda: None,
        "settings": types.SimpleNamespace(value=lambda key: key == "reclaim_lms"),
        "asyncio": types.SimpleNamespace(ensure_future=lambda coro: reclaimed.append(coro)),
        "_reclaim_lms": lambda: "reclaim",
    }
    exec(_closure("on_active_change"), fakes)
    fakes["on_active_change"](None)
    assert reclaimed == [], "nobody holding the device is not a session ending"
    exec(_closure("on_session_end"), fakes)
    fakes["on_session_end"]("lms")
    assert reclaimed == [], "Lyrion switched off stays off"
    fakes["on_session_end"]("spotify")
    assert reclaimed == ["reclaim"]
    supervisor = next(n for n in ast.walk(ast.Module(body=_main_body(), type_ignores=[]))
                      if isinstance(n, ast.Call) and ast.unparse(n.func) == "Supervisor")
    assert "on_session_end" in {k.arg for k in supervisor.keywords}


def test_a_change_of_source_reaches_the_dashboard():
    """ADR-0156 as amended 2026-12-29. The dashboard is built after the
    supervisor, so the name has to be bound before a change can ask for it."""
    assert "dashboard.source_changed(renderer_id)" in _closure("on_active_change")
    source = MAIN.read_text()
    assert source.index("    dashboard: Dashboard | None = None") < source.index("def on_active_change(")
