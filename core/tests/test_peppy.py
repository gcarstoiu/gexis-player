"""Phase 5 criteria 6 and 8: who shows and hides the Peppy screen (ADR-0036)."""
from __future__ import annotations

import time
import subprocess
import pytest

from gexis_core.model import TrackMetadata
from gexis_core.peppy import (
    PeppyController,
    PeppyScreen,
    UnattendedPlayback,
    is_forced_track_change,
)


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


class FakeScreen:
    def __init__(self, visible=False):
        self.visible = visible
        self.calls = []

    def show(self):
        self.calls.append("show")
        self.visible = True
        return True

    def hide(self):
        self.calls.append("hide")
        self.visible = False
        return True

    async def show_async(self):
        return self.show()

    async def hide_async(self):
        return self.hide()


def playing(**kw):
    return TrackMetadata(transport="playing", **kw)


def test_the_timer_fires_after_five_minutes_of_unattended_playback():
    clock = FakeClock()
    timer = UnattendedPlayback(300, now=clock)
    timer.set_playing(True)

    clock.advance(299)
    assert not timer.due()
    clock.advance(2)
    assert timer.due()


def test_attention_restarts_it():
    clock = FakeClock()
    timer = UnattendedPlayback(300, now=clock)
    timer.set_playing(True)
    clock.advance(299)

    timer.attention()
    clock.advance(299)

    assert not timer.due()


def test_it_does_not_count_while_nothing_plays():
    clock = FakeClock()
    timer = UnattendedPlayback(300, now=clock)
    timer.set_playing(False)

    clock.advance(600)

    assert not timer.due()


def test_a_volume_change_is_not_attention():
    """ADR-0036, George: volume is the one thing people adjust without
    looking at the screen. The controller is never told about it."""
    clock = FakeClock()
    screen = FakeScreen()
    controller = PeppyController(screen, UnattendedPlayback(300, now=clock))
    controller.on_metadata(playing(title="A", position=10.0, duration=200.0))

    clock.advance(301)

    assert controller._timer.due()


def test_a_renderer_change_exits_to_now_playing():
    """Criterion 6."""
    screen = FakeScreen(visible=True)
    controller = PeppyController(screen, UnattendedPlayback(300))

    controller.on_active_change("spotify")

    assert screen.calls == ["hide"] and not screen.visible


def test_a_renderer_change_while_hidden_changes_nothing():
    screen = FakeScreen(visible=False)
    controller = PeppyController(screen, UnattendedPlayback(300))

    controller.on_active_change("spotify")

    assert screen.calls == []


def test_a_renderer_change_restarts_the_timer_so_the_screen_comes_back():
    clock = FakeClock()
    screen = FakeScreen(visible=True)
    controller = PeppyController(screen, UnattendedPlayback(300, now=clock))
    controller.on_metadata(playing(title="A", position=1.0, duration=200.0))

    clock.advance(299)
    controller.on_active_change("spotify")
    clock.advance(299)
    assert not controller._timer.due()

    clock.advance(2)
    assert controller._timer.due()


def test_touch_hides_it_and_restarts_the_timer():
    clock = FakeClock()
    screen = FakeScreen(visible=True)
    controller = PeppyController(screen, UnattendedPlayback(300, now=clock))
    controller.on_metadata(playing(title="A", position=1.0, duration=200.0))
    clock.advance(299)

    controller.on_touch()

    assert screen.calls == ["hide"]
    clock.advance(299)
    assert not controller._timer.due()


@pytest.mark.parametrize(
    ("position", "duration", "forced"),
    [
        (100.0, 200.0, True),      # skipped mid-track
        (198.0, 200.0, False),     # ran to the end
        (200.0, 200.0, False),
        (None, 200.0, False),      # a renderer that publishes no position
        (100.0, None, False),
    ],
)
def test_forced_versus_natural_track_change(position, duration, forced):
    assert is_forced_track_change(position, duration) is forced


def test_a_forced_track_change_is_attention_but_a_natural_one_is_not():
    clock = FakeClock()
    controller = PeppyController(FakeScreen(), UnattendedPlayback(300, now=clock))
    controller.on_metadata(playing(title="A", position=10.0, duration=200.0))

    clock.advance(20)
    controller.on_metadata(playing(title="B", position=0.0, duration=200.0))  # skipped at 30s
    clock.advance(200)
    assert not controller._timer.due()

    # B ran to its end (200 s since it started), which is not attention
    controller.on_metadata(playing(title="C", position=0.0, duration=200.0))
    clock.advance(101)
    assert controller._timer.due()


def test_a_natural_end_is_natural_when_the_renderer_reported_no_position_since_the_start():
    """Spotify's shape: position 0.0 at the start of a track and nothing more.
    Every track shorter than the timeout used to reset it."""
    clock = FakeClock()
    controller = PeppyController(FakeScreen(), UnattendedPlayback(300, now=clock))
    for title in ("A", "B", "C"):
        controller.on_metadata(playing(title=title, position=0.0, duration=240.0))
        clock.advance(120)
        controller.on_metadata(playing(title=title, position=0.0, duration=240.0))  # a volume broadcast
        clock.advance(120)
    controller.on_metadata(playing(title="D", position=0.0, duration=240.0))
    assert controller._timer.due()


def test_paused_time_does_not_count_towards_the_track_position():
    clock = FakeClock()
    controller = PeppyController(FakeScreen(), UnattendedPlayback(300, now=clock))
    controller.on_metadata(playing(title="A", position=0.0, duration=200.0))
    clock.advance(50)
    controller.on_metadata(TrackMetadata(title="A", position=0.0, duration=200.0, transport="paused"))
    clock.advance(500)
    controller.on_metadata(playing(title="A", position=0.0, duration=200.0))
    clock.advance(50)
    controller.on_metadata(playing(title="B", position=0.0, duration=200.0))  # 100 s in: a skip
    clock.advance(299)
    assert not controller._timer.due()


def test_missing_wlrctl_is_not_fatal():
    screen = PeppyScreen(wlrctl="/nonexistent/wlrctl", shown_path=None, settle_s=0)
    assert screen.show() is False
    assert screen.visible is False


async def test_the_routes(tmp_path):
    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    screen = FakeScreen(visible=True)
    controller = PeppyController(screen, UnattendedPlayback(300))
    server = StateServer(StateStore({}), peppy=controller)
    async with TestClient(TestServer(server.make_app())) as client:
        assert (await client.post("/touch")).status == 200
        assert screen.calls == ["hide"]
        assert (await client.post("/peppy/show")).status == 200
        assert screen.visible
        assert (await client.post("/peppy/hide")).status == 200
        assert (await client.post("/peppy/sideways")).status == 404


async def test_the_routes_answer_503_when_not_wired():
    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    server = StateServer(StateStore({}))
    async with TestClient(TestServer(server.make_app())) as client:
        assert (await client.post("/peppy/show")).status == 503
        assert (await client.post("/touch")).status == 200  # harmless, nothing to tell


def test_the_screen_passes_the_compositor_socket_to_wlrctl(monkeypatch):
    """The daemon runs as root with no session: without these, wlrctl exits
    with "XDG_RUNTIME_DIR is invalid or not set" (found on hardware)."""
    seen = {}

    def fake_run(args, **kwargs):
        seen["env"] = kwargs["env"]
        seen["args"] = args

        class Result:
            returncode = 0
            stderr = b""

        return Result()

    monkeypatch.setattr("gexis_core.peppy.subprocess.run", fake_run)
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", runtime_dir="/run/user/1000", wayland_display="wayland-0", shown_path=None, settle_s=0)

    assert screen.show() is True
    assert seen["env"]["XDG_RUNTIME_DIR"] == "/run/user/1000"
    assert seen["env"]["WAYLAND_DISPLAY"] == "wayland-0"
    assert seen["args"][:3] == ["/usr/bin/wlrctl", "toplevel", "focus"]


def test_a_long_pause_gives_no_credit_on_resume():
    clock = FakeClock()
    timer = UnattendedPlayback(300, now=clock)
    timer.set_playing(True)
    clock.advance(100)
    timer.set_playing(False)
    clock.advance(1000)
    timer.set_playing(True)
    clock.advance(299)
    assert not timer.due()
    clock.advance(1)
    assert timer.due()


def test_spotifys_stop_between_two_tracks_is_neither_a_skip_nor_a_restart():
    """The exact sequence go-librespot sent at a natural track end, recorded
    on the device 2026-09-16: "stopped" with position 0 on the old track, then
    the new track, then "playing" - all within 10 ms."""
    clock = FakeClock()
    controller = PeppyController(FakeScreen(), UnattendedPlayback(300, now=clock))
    controller.on_metadata(playing(title="Spider Silk", position=0.0, duration=386.267))
    clock.advance(200)
    controller.on_metadata(playing(title="Spider Silk", position=200.0, duration=386.267))
    clock.advance(186.2)
    controller.on_metadata(TrackMetadata(title="Spider Silk", position=0.002, duration=386.267, transport="stopped"))
    controller.on_metadata(TrackMetadata(title="The Poet", position=0.0, duration=300.0, transport="stopped"))
    clock.advance(0.01)
    controller.on_metadata(playing(title="The Poet", position=0.011, duration=300.0))
    clock.advance(113.8)  # 386.2 + 0.01 + 113.8 = five minutes of music
    assert controller._timer.due()


def test_a_short_stop_is_not_counted_and_not_reset():
    clock = FakeClock()
    timer = UnattendedPlayback(300, now=clock)
    timer.set_playing(True)
    clock.advance(200)
    timer.set_playing(False)
    clock.advance(5)
    timer.set_playing(True)
    clock.advance(99)
    assert not timer.due()
    clock.advance(1)
    assert timer.due()


@pytest.mark.asyncio
async def test_the_screen_is_minimised_at_startup_so_a_touch_can_dismiss_it():
    """**The defect this test exists for.** Whether the meter is up is held
    in memory, so a daemon started while it is on screen believed it was
    hidden - and `on_touch` only hides what it thinks is visible. George,
    2026-09-18: the meter could not be dismissed by touch at all after the
    daemon restarted under it, and the panel was unreachable behind it.
    Reconciling once at startup is what makes the two agree."""
    import asyncio

    screen = FakeScreen(visible=False)
    controller = PeppyController(screen, UnattendedPlayback(300), tick_s=0.01)

    task = asyncio.ensure_future(controller.run())
    await asyncio.sleep(0)
    task.cancel()

    assert screen.calls == ["hide"]

# ── viz_stop: the meter gives the screen back (9h) ───────────────────────


def test_silence_takes_the_screen_back_and_playback_does_not():
    """`viz_stop`. Without it the meter sits over the idle screen until a
    renderer closes or somebody taps the glass - and an idle screen nobody
    can see is an idle screen that does not exist.

    **Silence, not idleness**: the raise rule needs playback and this one
    needs its absence, so the two can never argue.
    """
    clock = [1000.0]
    timer = UnattendedPlayback(60, stop_after_s=120, now=lambda: clock[0])
    timer.set_playing(True)
    clock[0] += 3600
    assert not timer.stop_due(), "playing is never a reason to stop"

    timer.set_playing(False)
    clock[0] += 119
    assert not timer.stop_due()
    clock[0] += 2
    assert timer.stop_due()

    # And it starts over when the music does.
    timer.set_playing(True)
    assert not timer.stop_due()


def test_without_the_setting_nothing_stops():
    """The rule is a number or it is absent; absent is what the device did
    before 9h and must remain possible."""
    clock = [0.0]
    timer = UnattendedPlayback(60, now=lambda: clock[0])
    timer.set_playing(True)
    timer.set_playing(False)
    clock[0] += 100000
    assert not timer.stop_due()


def test_both_numbers_are_read_when_they_are_asked_for():
    """They come from Settings through a callable, so a change from the
    phone lands on the next tick rather than the next restart."""
    minutes = {"timeout": 10, "stop": 5}
    clock = [0.0]
    timer = UnattendedPlayback(
        lambda: minutes["timeout"] * 60,
        stop_after_s=lambda: minutes["stop"] * 60,
        now=lambda: clock[0],
    )
    assert (timer.timeout_s, timer.stop_after_s) == (600, 300)
    minutes["timeout"], minutes["stop"] = 1, 2
    assert (timer.timeout_s, timer.stop_after_s) == (60, 120)


async def test_the_controller_raises_the_meter_then_gives_the_screen_back():
    """The two rules in one run: playback raises it, silence takes it
    down, and neither can undo the other in the same tick."""
    import asyncio

    screen = FakeScreen(visible=False)
    clock = [0.0]
    timer = UnattendedPlayback(60, stop_after_s=120, now=lambda: clock[0])
    controller = PeppyController(screen, timer, tick_s=0.01)

    task = asyncio.ensure_future(controller.run())
    timer.set_playing(True)
    clock[0] += 61
    await asyncio.sleep(0.05)
    assert screen.visible, "playing and untouched should have raised it"

    timer.set_playing(False)
    clock[0] += 121
    await asyncio.sleep(0.05)
    task.cancel()
    assert not screen.visible
    assert screen.calls == ["hide", "show", "hide"]


class TestTheNeedleSmoothingSetting:
    """ADR-0058. PeppyMeter averages the needle over N samples of a pipe it
    reads every 40 ms; the setting is the window in milliseconds, because
    "6 samples" means nothing to the person choosing it."""

    def test_milliseconds_become_samples(self):
        from gexis_core.peppy import meter_smoothing_samples

        assert meter_smoothing_samples(240) == 6
        assert meter_smoothing_samples(40) == 1
        assert meter_smoothing_samples(800) == 20
        # rounded to the nearest step, because nothing between them exists
        assert meter_smoothing_samples(100) == 3
        assert meter_smoothing_samples(119) == 3

    def test_zero_is_one_sample_not_no_smoothing(self):
        """A buffer of 0 turns PeppyMeter's averaging off rather than
        shortening it, which is a different thing."""
        from gexis_core.peppy import meter_smoothing_samples

        assert meter_smoothing_samples(0) == 1
        assert meter_smoothing_samples(-40) == 1

    def test_it_rewrites_only_that_line(self, tmp_path):
        from gexis_core.peppy import set_meter_smoothing

        conf = tmp_path / "config.txt"
        conf.write_text(
            "# a comment the engine's own writer would eat\n"
            "[data.source]\n"
            "polling.interval = 0.04\n"
            "smooth.buffer.size = 6\n"
            "step = 6\n"
        )
        assert set_meter_smoothing(400, conf) is True
        text = conf.read_text()
        assert "smooth.buffer.size = 10\n" in text
        assert "# a comment the engine's own writer would eat" in text
        assert "step = 6\n" in text
        assert "polling.interval = 0.04\n" in text

    def test_no_change_is_reported_as_no_change(self, tmp_path):
        """The caller restarts the visualiser on True, so an unchanged file
        must not say it changed."""
        from gexis_core.peppy import set_meter_smoothing

        conf = tmp_path / "config.txt"
        conf.write_text("smooth.buffer.size = 6\n")
        assert set_meter_smoothing(240, conf) is False

    def test_a_file_without_the_key_is_left_alone(self, tmp_path):
        from gexis_core.peppy import set_meter_smoothing

        conf = tmp_path / "config.txt"
        conf.write_text("[data.source]\nstep = 6\n")
        assert set_meter_smoothing(240, conf) is False
        assert conf.read_text() == "[data.source]\nstep = 6\n"

    def test_an_unreadable_file_is_not_a_crash(self, tmp_path):
        from gexis_core.peppy import set_meter_smoothing

        assert set_meter_smoothing(240, tmp_path / "nope.txt") is False


def test_the_screen_says_when_it_goes_up_or_down(monkeypatch):
    """ADR-0101: the phone's visualiser toggle shows what the panel shows."""
    class Result:
        returncode = 0
        stderr = b""

    monkeypatch.setattr("gexis_core.peppy.subprocess.run", lambda *a, **k: Result())
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=None, settle_s=0)
    seen = []
    screen.on_change = seen.append
    screen.show()
    screen.hide()
    assert seen == [True, False]


def test_peppymeter_is_pointed_at_the_pack_and_its_size(tmp_path):
    """ADR-0111: only [current]'s keys; a second call changes nothing."""
    from pathlib import Path

    from gexis_core.peppy import set_meter_skins

    conf = tmp_path / "config.txt"
    conf.write_text("# ours\n[current]\nbase.folder = /opt/gexis-peppy/skins/gelo5/templates\n"
                    "meter.folder = 1280x800\nscreen.width = 1280\nscreen.height = 800\n"
                    "[sdl.env]\nscreen.width = untouched\n")
    base = Path("/opt/gexis-peppy/packs/800x480/gelo5/templates")
    assert set_meter_skins(conf, base, "800x480", 800, 480) is True
    text = conf.read_text()
    assert f"base.folder = {base}\nmeter.folder = 800x480\nscreen.width = 800\nscreen.height = 480\n" in text
    assert text.startswith("# ours\n") and "screen.width = untouched" in text
    assert set_meter_skins(conf, base, "800x480", 800, 480) is False



def test_the_driver_is_told_when_the_screen_is_up(tmp_path, monkeypatch):
    """ADR-0019 as amended 2026-10-07: hidden, the visualiser draws nothing
    (57 % of a core while music played, Finding 112). The flag is `0` from
    the start and after a hide, `1` before a show - and the raise waits for
    the driver, so the first frame shown is finished."""
    flag = tmp_path / "visualiser-shown"
    order = []

    class Done:
        returncode = 0
        stderr = b""

    def fake_run(cmd, **kw):
        order.append((cmd[2], flag.read_text()))
        return Done()

    monkeypatch.setattr(subprocess, "run", fake_run)
    slept = []
    monkeypatch.setattr(time, "sleep", lambda s: slept.append(s))
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=flag, settle_s=0.25)
    assert flag.read_text() == "0"
    assert screen.show() is True
    # Glass's window is looked for first (ADR-0195), then raised; found at
    # once, nothing is slept.
    assert order[0] == ("find", "1") and order[-1] == ("focus", "1") and slept == []
    assert screen.hide() is True
    assert flag.read_text() == "0"


def test_a_show_that_finds_no_window_leaves_it_not_drawing(tmp_path, monkeypatch):
    flag = tmp_path / "visualiser-shown"

    class Failed:
        returncode = 1
        stderr = b"no window"

    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: Failed())
    monkeypatch.setattr(time, "sleep", lambda s: None)
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=flag)
    assert screen.show() is False
    assert flag.read_text() == "0"


async def test_a_show_with_no_window_starts_the_visualiser_again(monkeypatch):
    """guestpi, 2026-10-07: the driver's loop had ended, and every press said
    only *no Peppy screen window to act on*."""
    import asyncio

    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    class NoWindowUntilRestarted(FakeScreen):
        up = False

        def show(self):
            self.calls.append("show")
            self.visible = self.up
            return self.up

    screen = NoWindowUntilRestarted()
    controller = PeppyController(screen, UnattendedPlayback(300))
    server = StateServer(StateStore({}), peppy=controller)
    started = []

    class Done:
        async def wait(self):
            screen.up = True

    async def exec_(*args, **kw):
        started.append(args)
        return Done()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", exec_)
    monkeypatch.setattr(StateServer, "PEPPY_TRY_S", 0)
    async with TestClient(TestServer(server.make_app())) as client:
        assert (await client.post("/peppy/show")).status == 200
    assert started == [("systemctl", "restart", "gexis-peppy.service")]
    assert screen.visible


async def test_a_window_back_in_a_moment_is_shown_without_a_restart(monkeypatch):
    """sofapi, 2026-10-31: the driver was giving its window the screen's
    size back as the show asked wlrctl, which found none, and the visualiser
    was started again - the first press showed nothing."""
    import asyncio

    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    class BackOnTheSecondAsk(FakeScreen):
        def show(self):
            self.calls.append("show")
            self.visible = self.calls.count("show") > 1
            return self.visible

    screen = BackOnTheSecondAsk()
    controller = PeppyController(screen, UnattendedPlayback(300))
    server = StateServer(StateStore({}), peppy=controller)
    started = []

    async def exec_(*args, **kw):
        started.append(args)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", exec_)
    monkeypatch.setattr(StateServer, "PEPPY_TRY_S", 0)
    async with TestClient(TestServer(server.make_app())) as client:
        assert (await client.post("/peppy/show")).status == 200
    assert started == []
    assert screen.calls.count("show") == 2


async def test_a_show_refused_for_standby_starts_nothing(monkeypatch):
    """ShelvesPi, 2026-10-21: a show asked while the only screen was in
    standby restarted the driver with no output to open, and it could not
    start (*the video driver did not add any displays*) - the visualiser was
    gone until something started it again. A refused show tries no window,
    so it says nothing about the driver."""
    import asyncio

    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    screen = FakeScreen()
    controller = PeppyController(screen, UnattendedPlayback(300), blocked=lambda: True)
    server = StateServer(StateStore({}), peppy=controller)
    started = []

    async def exec_(*args, **kw):
        started.append(args)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", exec_)
    async with TestClient(TestServer(server.make_app())) as client:
        assert (await client.post("/peppy/show")).status == 409
    assert started == []
    assert "show" not in screen.calls
    assert controller.refused


async def test_a_show_that_is_tried_again_is_no_longer_refused():
    """The mark is the last ask's: once the screen is back, a show is tried."""
    blocked = [True]
    screen = FakeScreen()
    controller = PeppyController(screen, UnattendedPlayback(300), blocked=lambda: blocked[0])
    assert await controller.request_async("show") is False
    assert controller.refused
    blocked[0] = False
    await controller.request_async("show")
    assert not controller.refused
    assert "show" in screen.calls


async def test_raising_and_lowering_never_hold_up_the_event_loop(tmp_path, monkeypatch):
    """Review, 2026-10-12: the settle was slept and wlrctl run on the loop,
    so every raise held volume and arbitration for at least 0.25 s, and a
    touch for a wlrctl round trip - up to 5 s with the compositor busy."""
    import asyncio

    class Done:
        returncode = 0
        stderr = b""

    def slow_wlrctl(cmd, **kw):
        time.sleep(0.2)
        return Done()

    monkeypatch.setattr(subprocess, "run", slow_wlrctl)
    shown = []
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=tmp_path / "shown", settle_s=0.25)
    screen.on_change = shown.append
    clock = [0.0]
    timer = UnattendedPlayback(60, now=lambda: clock[0])
    controller = PeppyController(screen, timer, tick_s=0.01)
    gaps = []

    async def the_rest_of_the_core():
        loop = asyncio.get_running_loop()
        last = loop.time()
        while True:
            await asyncio.sleep(0.01)
            gaps.append(loop.time() - last)
            last = loop.time()

    other = asyncio.ensure_future(the_rest_of_the_core())
    task = asyncio.ensure_future(controller.run())
    timer.set_playing(True)
    clock[0] += 61
    for _ in range(100):
        await asyncio.sleep(0.02)
        if screen.visible:
            break
    assert screen.visible and shown == [False, True]
    controller.on_touch()
    for _ in range(50):
        await asyncio.sleep(0.02)
        if not screen.visible:
            break
    task.cancel()
    other.cancel()
    assert not screen.visible and shown == [False, True, False]
    assert max(gaps) < 0.15, f"the loop waited {max(gaps):.2f} s"


async def test_a_touch_during_a_raise_lowers_it_after_not_before(tmp_path, monkeypatch):
    """With the raise off the loop, a touch while it settles must not be
    overtaken by it."""
    import asyncio

    class Done:
        returncode = 0
        stderr = b""

    order = _wlrctl_logged(monkeypatch, window_after=0.05)
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=tmp_path / "shown", settle_s=0.05)
    controller = PeppyController(screen, UnattendedPlayback(300))
    raising = asyncio.ensure_future(controller.request_async("show"))
    await asyncio.sleep(0.01)
    screen.visible = True               # as the panel believes, mid-raise
    controller.on_touch()
    await raising
    await asyncio.gather(*controller._lowering)
    assert order == ["fullscreen", "focus", "minimize"] and not screen.visible


def _wlrctl_logged(monkeypatch, window_after: float = 0.0):
    """wlrctl, logged - all but the looks for Glass's window, which find it
    `window_after` seconds in: the raise's settle, as the host starting Glass
    makes it (ADR-0195)."""
    class Done:
        returncode = 0
        stderr = b""

    order = []

    def run(cmd, **kw):
        if cmd[2] == "find":
            time.sleep(window_after)
            return Done()
        order.append(cmd[2])
        return Done()

    monkeypatch.setattr(subprocess, "run", run)
    return order


@pytest.mark.parametrize("event", ["touch", "source"])
async def test_a_touch_or_a_new_source_while_the_timer_s_raise_settles_still_lowers_it(tmp_path, monkeypatch, event):
    """Finding 125 #14 (2026-10-14): `visible` is set only once the raise
    has settled and wlrctl has focused the window, so a touch or a change of
    source in that window saw a hidden screen, lowered nothing, and the
    meter then came up over the panel the user had just touched."""
    import asyncio

    order = _wlrctl_logged(monkeypatch, window_after=0.1)
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=tmp_path / "shown", settle_s=0.1)
    clock = [0.0]
    timer = UnattendedPlayback(60, now=lambda: clock[0])
    controller = PeppyController(screen, timer, tick_s=0.01)
    task = asyncio.ensure_future(controller.run())
    timer.set_playing(True)
    clock[0] += 61
    for _ in range(100):                                     # the timer's raise, settling
        await asyncio.sleep(0.005)
        if order == ["minimize"] and screen._turn.locked():
            break
    assert order == ["minimize"] and not screen.visible      # mid-raise, as it really is
    if event == "touch":
        controller.on_touch()
    else:
        controller.on_active_change("spotify")
    for _ in range(100):
        await asyncio.sleep(0.01)
        if len(order) == 3:
            break
    await asyncio.gather(*controller._lowering)
    task.cancel()
    assert order == ["minimize", "fullscreen", "focus", "minimize"] and not screen.visible
    assert (tmp_path / "shown").read_text() == "0"


async def test_a_touch_during_a_raise_the_user_asked_for_leaves_it_up(tmp_path, monkeypatch):
    """Finding 125 #14's lower is for the timer's raise only (2026-10-14):
    a tap on the panel's meter button sends /touch and /peppy/show back to
    back, so a touch landing while the requested raise settles is that same
    tap, and lowering on it took down the meter the user had just asked for."""
    import asyncio

    order = _wlrctl_logged(monkeypatch, window_after=0.05)
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=tmp_path / "shown", settle_s=0.05)
    controller = PeppyController(screen, UnattendedPlayback(300))
    raising = asyncio.ensure_future(controller.request_async("show"))
    await asyncio.sleep(0.01)
    assert not screen.visible                                # mid-raise
    controller.on_touch()
    await raising
    await asyncio.gather(*controller._lowering)
    assert order == ["fullscreen", "focus"] and screen.visible
    assert (tmp_path / "shown").read_text() == "1"


@pytest.mark.parametrize("which", ["smoothing", "skins"])
def test_peppymeter_s_config_is_replaced_whole_never_rewritten_in_place(tmp_path, which):
    """Review, 2026-10-12: rewritten in place, a power cut could leave it cut
    short - and both setters only rewrite keys already there, so it was
    never mended and the visualiser stayed dead."""
    import os

    from gexis_core.peppy import set_meter_skins, set_meter_smoothing

    conf = tmp_path / "config.txt"
    conf.write_text("[current]\nbase.folder = /old\nmeter.folder = a\nscreen.width = 800\n"
                    "screen.height = 480\n[data.source]\nsmooth.buffer.size = 6\n")
    conf.chmod(0o640)
    before = conf.stat().st_ino
    if which == "smoothing":
        assert set_meter_smoothing(400, conf) is True
    else:
        assert set_meter_skins(conf, tmp_path / "pack", "b", 1280, 720) is True
    assert conf.stat().st_ino != before, "a new file renamed into place"
    assert oct(conf.stat().st_mode & 0o777) == oct(0o640)
    assert [p.name for p in tmp_path.iterdir()] == ["config.txt"]
    assert "smooth.buffer.size = " in conf.read_text() and "[current]" in conf.read_text()
    if os.geteuid() == 0:
        return                          # root writes anywhere
    os.chmod(tmp_path, 0o500)           # nowhere to put the new one: the old one stands
    try:
        assert set_meter_smoothing(800, conf) is False
        assert "[current]" in conf.read_text()
    finally:
        os.chmod(tmp_path, 0o700)


def test_a_raise_asks_for_full_screen_first_so_a_window_moved_by_standby_comes_back(monkeypatch, tmp_path):
    """George's photo, sofapi, 2026-10-21: after display standby the
    visualiser came up in a 640 x 480 box - the TV's size - in the panel's
    corner. labwc moves windows to the other output while the panel's is off
    and leaves them there; full screen puts the window back over the panel."""
    class Done:
        returncode = 0
        stderr = b""

    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: (calls.append(cmd[2:]), Done())[1])
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=tmp_path / "shown", settle_s=0)
    assert screen.show() is True
    assert calls == [["fullscreen", "title:Glass"], ["focus", "title:Glass"]]


def test_a_hide_that_finds_no_window_is_hidden_all_the_same(monkeypatch, tmp_path):
    """A driver that died left the core believing it was up: the phone's
    Meters stayed lit and every hide failed on a window that was gone."""
    class Missing:
        returncode = 1
        stderr = b""

    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: Missing())
    told = []
    screen = PeppyScreen(wlrctl="/usr/bin/wlrctl", shown_path=tmp_path / "shown", settle_s=0)
    screen.on_change = told.append
    screen.visible = True
    assert screen.hide() is True and not screen.visible and told == [False]
