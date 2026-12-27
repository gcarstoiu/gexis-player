# SPDX-License-Identifier: GPL-3.0-or-later
"""ADR-0200: Now Playing's bars seek through one implementation, only where
the source can, and Home, Settings and the Home Assistant page have the
phone's icons."""
from pathlib import Path

import pytest

UI = Path(__file__).parents[2] / "ui" / "src"
PLAYER = [UI / "screens" / "NowPlaying.svelte", UI / "screens" / "bar" / "BarNowPlaying.svelte"]
PHONE = UI / "screens" / "remote" / "RemoteNoScreen.svelte"
REMOTE = UI / "screens" / "remote" / "RemoteScreen.svelte"


@pytest.mark.parametrize("path", [*PLAYER, PHONE, REMOTE], ids=lambda p: p.name)
def test_the_bar_takes_every_touch_from_the_shared_code(path):
    text = path.read_text()
    name = "seek" if path == REMOTE else "bar"
    for event, call in (("pointerdown", "down"), ("pointermove", "move"), ("pointerup", "up"),
                        ("pointercancel", "cancel"), ("dpadstep", "step")):
        assert f"on{event}={{{name}.{call}}}" in text
    assert "transport/seek" not in text and "'seek'," not in text


@pytest.mark.parametrize("path", PLAYER, ids=lambda p: p.name)
def test_a_source_that_cannot_seek_gets_no_slider(path):
    text = path.read_text()
    assert "available.includes('seek')" in text
    assert text.index("{#if bar.can}") < text.index('aria-label="Position"') < text.index("{:else}", text.index("{#if bar.can}"))


def test_home_the_dashboard_and_settings_have_one_icon_each():
    for path in UI.rglob("*.svelte"):
        text = path.read_text()
        assert "i-tiles" not in text and "--sliders" not in text and "i-sliders" not in text, path
        assert 'class="grid"><i>' not in text, path
        for label, icon in (("Home", "home"), ("Home Assistant dashboard", "room")):
            at = text.find(f'aria-label="{label}"')
            if at >= 0:
                button = text[at:text.index("</button>", at)]
                assert f'name="{icon}"' in button or f"STROKED.{icon}" in button, (path, label)
