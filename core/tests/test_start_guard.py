"""ADR-0054 §5: the starting volume holds for a moment after it is handed.
Levels in percent; the caller compares a report against it in its own scale."""
from gexis_core.start_guard import HOLD_S, UNTOLD_MAX_S, StartGuard


def test_the_phone_s_own_level_arriving_at_once_is_answered():
    """2026-10-05: handed 60, Spotify reported 100 0.9 s later."""
    guard = StartGuard()
    guard.handed("spotify", 60, now=100.0)
    assert guard.held("spotify", now=100.9) == 60


def test_after_the_hold_everything_is_followed():
    guard = StartGuard()
    guard.handed("spotify", 60, now=100.0)
    assert guard.held("spotify", now=100.0 + HOLD_S + 0.1) is None, "after the hold, a person is heard"
    assert guard.held("spotify", now=200.0) is None


def test_only_the_renderer_handed_a_level_is_held():
    guard = StartGuard()
    guard.handed("spotify", 60, now=100.0)
    assert guard.held("lms", now=100.5) is None


def test_a_renderer_not_yet_told_is_held_until_it_is():
    """2026-10-07, guestpi: Spotify's session became active 3.7 s after it took
    the device, after the handoff had run out of time - and it started at 100."""
    guard = StartGuard()
    guard.handed("spotify", 60, now=100.0, told=False)
    assert guard.held("spotify", now=100.0 + HOLD_S + 2) == 60, "not told yet: still held"
    guard.told("spotify", now=106.0)
    assert guard.held("spotify", now=106.0 + HOLD_S - 0.1) == 60, "the hold runs from the telling"
    assert guard.held("spotify", now=106.0 + HOLD_S + 0.1) is None


def test_a_renderer_never_told_is_not_held_for_ever():
    guard = StartGuard()
    guard.handed("spotify", 60, now=100.0, told=False)
    assert guard.held("spotify", now=100.0 + UNTOLD_MAX_S + HOLD_S + 1) is None


def test_a_restart_holds_longer_than_a_takeover():
    """guestpi, 2026-10-07: go-librespot's first report after an output
    change came 12 s after its restart - past a takeover's 15 s would still
    hold it, but a slow reconnect would not; a restart holds 30 s."""
    guard = StartGuard()
    guard.handed("spotify", 20, now=0.0, told=False, untold_max_s=30.0)
    assert guard.held("spotify", now=20.0) == 20
    assert guard.held("spotify", now=31.0) is None


def test_a_takeover_waiting_for_the_app_s_level_is_untold_until_it_comes():
    """ADR-0193 C2: until the app's level comes (or the wait ends and the
    level playing is handed), the takeover is waiting."""
    guard = StartGuard()
    assert not guard.untold("soloist")
    guard.handed("soloist", 60, now=100.0, told=False, untold_max_s=3.0)
    assert guard.untold("soloist")
    assert guard.held("soloist", now=101.0) == 60, "a level above the cap is answered meanwhile"
    guard.told("soloist", now=101.0)
    assert not guard.untold("soloist")
    assert guard.held("soloist", now=101.0 + HOLD_S - 0.1) == 60, "and for the hold after it"


# ---- ADR-0194: the quiet hold -------------------------------------------------

from gexis_core.start_guard import ECHO_S, STEP_POINTS  # noqa: E402


def test_a_quiet_hold_follows_nothing_higher_or_lower_and_keeps_the_last():
    """George, 2026-12-05: the level playing leads. On sofapi the phone's 6
    came 1.7 s in and was followed (13 % then 6 %); now neither way."""
    guard = StartGuard()
    guard.handed("soloist", 13, now=100.0, told=False, quiet=True)
    assert guard.quiet("soloist", now=100.1), "held before it is told too"
    guard.told("soloist", now=100.2)
    assert guard.quiet("soloist", now=101.9)
    guard.ignore("soloist", 6.0, now=101.9)
    assert guard.finish("soloist", now=102.0) is None, "not before the hold is over"
    assert not guard.quiet("soloist", now=100.2 + HOLD_S + 0.01)
    assert guard.finish("soloist", now=100.2 + HOLD_S + 0.01) == (13, 6.0, True)
    assert guard.finish("soloist", now=110.0) is None, "closed once"
    assert guard.held("soloist", now=104.0) is None


def test_an_answering_hold_is_not_quiet_and_needs_no_closing():
    """Bluetooth's phone and a restarted renderer keep the 2026-10-05 hold."""
    guard = StartGuard()
    guard.handed("bluetooth", 40, now=100.0, told=False)
    assert not guard.quiet("bluetooth", now=100.5)
    assert guard.held("bluetooth", now=100.5) == 40
    assert guard.remaining("bluetooth", now=100.5) is None
    assert guard.finish("bluetooth", now=200.0) is None


def test_a_quiet_hold_never_told_closes_when_its_wait_runs_out():
    guard = StartGuard()
    guard.handed("spotify", 60, now=100.0, told=False, quiet=True)
    assert guard.remaining("spotify", now=101.0) == UNTOLD_MAX_S - 1
    assert guard.quiet("spotify", now=100.0 + UNTOLD_MAX_S - 0.1)
    assert guard.finish("spotify", now=100.0 + UNTOLD_MAX_S) == (60, None, False)


def test_the_phone_rounding_the_level_told_is_not_followed_once():
    """sofapi, 2026-12-04: after each 60 handed back the phone sent 56, its
    nearest of 16 steps, 1.3-5 s later."""
    guard = StartGuard()
    guard.handed("soloist", 60, now=100.0, told=False, quiet=True)
    guard.told("soloist", now=100.0)
    assert guard.finish("soloist", now=100.0 + HOLD_S) == (60, None, True)
    assert guard.rounding("soloist", 56.0, now=104.5), "the phone's step"
    assert not guard.rounding("soloist", 56.0, now=104.6), "once: the next is a person"


def test_a_level_a_step_away_or_late_is_a_person():
    guard = StartGuard()
    guard.handed("soloist", 60, now=100.0, quiet=True)
    assert not guard.rounding("soloist", 60 + STEP_POINTS + 0.5, now=104.0)
    assert not guard.rounding("soloist", 56.0, now=100.0 + ECHO_S + 0.1)
    assert not guard.rounding("lms", 56.0, now=101.0), "only a renderer told by a quiet hold"


def test_the_rounding_seen_inside_the_hold_is_used_up():
    guard = StartGuard()
    guard.handed("soloist", 60, now=100.0, quiet=True)
    guard.ignore("soloist", 56.0, now=101.3)
    assert guard.finish("soloist", now=100.0 + HOLD_S) == (60, 56.0, True)
    assert not guard.rounding("soloist", 62.0, now=104.0), "a later report is followed"


def test_told_once_more_its_rounding_may_come_back():
    """C3's tell opens its own window (C4)."""
    guard = StartGuard()
    guard.handed("soloist", 60, now=100.0, quiet=True)
    guard.ignore("soloist", 81.0, now=101.6)
    assert guard.finish("soloist", now=103.0) == (60, 81.0, True)
    guard.retold("soloist", 60, now=103.0)
    assert guard.rounding("soloist", 56.0, now=105.0)


def test_the_renderer_s_echo_does_not_use_up_the_phone_s_rounding():
    """Handed 60, the renderer says 60 at once; the phone's 56 comes after
    the hold (1.3-5 s on sofapi) and is still its rounding."""
    guard = StartGuard()
    guard.handed("soloist", 60, now=100.0, quiet=True)
    guard.ignore("soloist", 60.0, now=100.1)
    assert guard.finish("soloist", now=100.0 + HOLD_S) == (60, 60.0, True)
    assert guard.rounding("soloist", 56.25, now=104.2), "the phone's step, after the hold"
    assert guard.rounding("soloist", 60.0, now=104.5), "an echo is always agreement"
    assert not guard.rounding("soloist", 56.25, now=104.8), "a second step is a person"


def _clock_and_sleep(start: float, on_sleep=None):
    """A clock that moves only when slept on; `on_sleep(now)` runs at each sleep."""
    now = [start]
    slept: list[float] = []

    async def sleep(s: float) -> None:
        if on_sleep is not None:
            on_sleep(now[0])
        slept.append(s)
        now[0] += s

    return (lambda: now[0]), sleep, slept


def test_a_hold_told_after_its_hand_over_closes_3_s_after_the_tell():
    """sofapi, 2026-12-06: the DAC came down (a hold not yet told, so
    `UNTOLD_MAX_S` to wait), the renderer was told 0.2 s later, and the
    closing tell came 15 s after the hand-over instead of 3 s after that."""
    import asyncio
    guard = StartGuard()
    guard.handed("soloist", 60, now=100.0, told=False, quiet=True)

    def tell_once(now: float) -> None:
        if now == 100.0:
            guard.told("soloist", now=100.2)

    clock, sleep, slept = _clock_and_sleep(100.0, tell_once)
    assert asyncio.run(guard.wait_over("soloist", clock, sleep)) is True
    assert 100.2 + HOLD_S <= clock() < 100.2 + HOLD_S + 0.05
    assert max(slept) <= HOLD_S + 0.01, "never asleep longer than a hold"


def test_a_hold_never_told_closes_when_its_untold_time_is_up():
    import asyncio
    guard = StartGuard()
    guard.handed("soloist", 60, now=100.0, told=False, quiet=True)
    clock, sleep, _ = _clock_and_sleep(100.0)
    assert asyncio.run(guard.wait_over("soloist", clock, sleep)) is True
    assert 100.0 + UNTOLD_MAX_S <= clock() < 100.0 + UNTOLD_MAX_S + 0.1
    assert guard.finish("soloist", now=clock()) == (60, None, False)


def test_no_quiet_hold_nothing_to_wait_for():
    import asyncio
    guard = StartGuard()
    guard.handed("bluetooth", 60, now=100.0)
    clock, sleep, slept = _clock_and_sleep(100.0)
    assert asyncio.run(guard.wait_over("bluetooth", clock, sleep)) is False
    assert asyncio.run(guard.wait_over("soloist", clock, sleep)) is False
    assert slept == []
