"""ADR-0193: a source starts at its app's level, no louder than the starting
volume (George, 2026-12-04: the phone at 80 comes down to 60, at 50 it stays)."""
from gexis_core.start_level import FRESH_S, AppLevels, start_value


def test_an_app_under_the_cap_starts_where_it_is():
    assert start_value(50, 100, 60.0, 100) == (50, False)
    assert start_value(60, 100, 60.0, 100) == (60, False), "at the cap is not above it"


def test_an_app_above_the_cap_starts_at_the_cap_and_is_handed_it():
    assert start_value(80, 100, 60.0, 100) == (60, True)
    assert start_value(100, 100, 60.0, 100) == (60, True)


def test_the_level_is_carried_to_the_renderer_s_own_scale():
    """AirPlay's sender and Spotify's 65535 steps are not the panel's 100."""
    assert start_value(32768, 65535, 60.0, 100) == (50, False)
    assert start_value(50, 100, 60.0, 65535) == (32768, False)
    assert start_value(100, 100, 60.0, 65535) == (39321, True)


def test_a_level_out_of_range_is_held_to_the_scale():
    assert start_value(150, 100, 60.0, 100) == (60, True)
    assert start_value(-5, 100, 60.0, 100) == (0, False)


def test_a_report_before_the_volume_step_is_kept_for_it():
    """2 December: Spotify's level came in the same second as the takeover; it
    is kept for the volume step rather than applied first."""
    levels = AppLevels()
    levels.took("soloist", now=10.0)
    assert levels.pending("soloist", now=10.1)
    levels.note("soloist", 69, 100, now=10.1)
    levels.done("soloist")
    assert not levels.pending("soloist", now=10.2), "after the step, reports are applied"
    assert levels.take("soloist", now=10.2) == (69, 100)
    assert levels.take("soloist", now=10.3) is None, "taken once"


def test_only_the_renderer_that_took_the_device_waits():
    levels = AppLevels()
    levels.took("soloist", now=10.0)
    levels.took("airplay", now=11.0)
    assert not levels.pending("soloist", now=11.1)
    assert levels.pending("airplay", now=11.1)
    levels.took(None, now=12.0)
    assert not levels.pending("airplay", now=12.1), "nobody, or a source that says no app level"


def test_a_step_that_never_runs_does_not_swallow_the_slider():
    levels = AppLevels()
    levels.took("soloist", now=10.0)
    assert not levels.pending("soloist", now=10.0 + FRESH_S + 0.1)


def test_an_old_level_is_not_this_connection_s():
    """Soloist's level from before the device became active may be another
    device's (ADR-0190 B14): too old, and the core waits for the next."""
    levels = AppLevels()
    levels.note("soloist", 40, 100, now=10.0)
    assert levels.take("soloist", now=10.0 + FRESH_S + 0.1) is None
    levels.note("soloist", 0, 0, now=20.0)
    assert levels.take("soloist", now=20.1) is None, "no scale, no level"
