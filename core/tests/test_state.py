"""Unit tests for StateStore (Phase 3 criterion 1's aggregator)."""
from __future__ import annotations

from dataclasses import replace

from gexis_core.adapters.base import Capabilities, VolumeMechanism
from gexis_core.model import BLANK_METADATA, TrackMetadata
import pytest

from gexis_core.state import StateStore


def _caps(*renderer_ids: str) -> dict[str, Capabilities]:
    """A minimal capabilities dict for tests that only care about which
    renderers exist, not what any of them declare (Phase 3 criterion 2)."""
    return {
        rid: Capabilities(
            audio_connection="output",
            acquisition_events=frozenset(),
            supports_artwork=False,
            supports_sample_rate=False,
            volume_managed=False,
            volume_mechanism=VolumeMechanism.DUMMY_MIXER,
        )
        for rid in renderer_ids
    }


def test_starts_with_nobody_active_and_all_unavailable():
    store = StateStore(_caps("lms", "spotify", "bluetooth"))
    state = store.state
    assert state.active is None
    assert state.available == {"lms": False, "spotify": False, "bluetooth": False}
    assert state.metadata == BLANK_METADATA


def test_set_active_updates_state_and_notifies():
    store = StateStore(_caps("lms", "spotify"))
    seen = []
    store.subscribe(seen.append)

    store.set_active("lms")

    assert store.state.active == "lms"
    assert len(seen) == 1
    assert seen[0].active == "lms"


def test_set_active_to_same_value_does_not_notify():
    store = StateStore(_caps("lms"))
    store.set_active("lms")
    seen = []
    store.subscribe(seen.append)

    store.set_active("lms")

    assert seen == []


def test_set_available_updates_and_notifies():
    store = StateStore(_caps("lms", "spotify"))
    seen = []
    store.subscribe(seen.append)

    store.set_available("spotify", True)

    assert store.state.available == {"lms": False, "spotify": True}
    assert len(seen) == 1


def test_set_available_to_same_value_does_not_notify():
    store = StateStore(_caps("lms"))
    seen = []
    store.subscribe(seen.append)

    store.set_available("lms", False)  # already False by default

    assert seen == []


def test_set_available_rejects_unknown_renderer():
    store = StateStore(_caps("lms"))
    try:
        store.set_available("example", True)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_metadata_from_the_active_renderer_is_published():
    store = StateStore(_caps("lms", "spotify"))
    store.set_active("lms")
    metadata = TrackMetadata(title="Song", source_type="lms")

    store.set_metadata("lms", metadata)

    assert store.state.metadata == metadata


def test_metadata_from_an_inactive_renderer_is_not_published_but_is_remembered():
    """Recorded so becoming active shows metadata immediately rather than a
    blank screen for however long the first push after activation takes."""
    store = StateStore(_caps("lms", "spotify"))
    store.set_active("lms")
    seen = []
    store.subscribe(seen.append)

    store.set_metadata("spotify", TrackMetadata(title="Not shown yet", source_type="spotify"))

    assert store.state.metadata == BLANK_METADATA
    assert seen == []  # inactive renderer's metadata must not broadcast

    store.set_active("spotify")

    assert store.state.metadata.title == "Not shown yet"


def test_metadata_blanked_when_nobody_is_active():
    store = StateStore(_caps("lms"))
    store.set_active("lms")
    store.set_metadata("lms", TrackMetadata(title="Song", source_type="lms"))

    store.set_active(None)

    assert store.state.metadata == BLANK_METADATA


def test_identical_metadata_is_not_rebroadcast():
    """A renderer re-reporting the same data (e.g. a duplicate push) must
    not spam a broadcast - found live, 2026-09-12, from LMS's own
    change-driven CometD pushes still firing once a second while playing
    (the `time` field itself differs each time, so this alone doesn't
    silence that case - see adapters/lms.py's `subscribe:0` fix for that)."""
    store = StateStore(_caps("lms"))
    store.set_active("lms")
    metadata = TrackMetadata(title="Song", source_type="lms")
    store.set_metadata("lms", metadata)
    seen = []
    store.subscribe(seen.append)

    store.set_metadata("lms", TrackMetadata(title="Song", source_type="lms"))

    assert seen == []


def test_capabilities_are_published_and_static():
    caps = _caps("lms", "spotify")
    store = StateStore(caps)

    assert store.state.capabilities == caps
    # Unaffected by anything that changes active/available/metadata -
    # static for the process lifetime (Phase 3 criterion 2).
    store.set_active("lms")
    assert store.state.capabilities == caps


def test_capabilities_dict_is_copied_not_aliased():
    caps = _caps("lms")
    store = StateStore(caps)

    caps["spotify"] = _caps("spotify")["spotify"]

    assert "spotify" not in store.state.capabilities


def test_subscribers_see_the_final_combined_state_not_a_partial_one():
    store = StateStore(_caps("lms"))
    store.set_active("lms")
    seen = []
    store.subscribe(seen.append)

    store.set_metadata("lms", TrackMetadata(title="Song", source_type="lms"))

    assert seen[-1].active == "lms"
    assert seen[-1].metadata.title == "Song"


# --- Phase 4: handoff and volume ------------------------------------------


def test_handoff_publishes_the_pair_and_clears():
    store = StateStore(_caps("lms", "spotify"))
    seen = []
    store.subscribe(seen.append)

    store.set_handoff("lms", "spotify")
    assert store.state.handoff.to_json() == {"from": "lms", "to": "spotify"}

    store.set_handoff(None, None)
    assert store.state.handoff is None
    assert len(seen) == 2


def test_handoff_with_no_outgoing_renderer_publishes_nothing():
    """A cold acquisition is not a takeover - there is no pair."""
    store = StateStore(_caps("lms"))
    store.set_handoff(None, "lms")
    assert store.state.handoff is None


def test_repeating_the_same_handoff_does_not_rebroadcast():
    store = StateStore(_caps("lms", "spotify"))
    store.set_handoff("lms", "spotify")
    seen = []
    store.subscribe(seen.append)

    store.set_handoff("lms", "spotify")

    assert seen == []


def test_volume_is_published_as_percent_raw_db_and_muted():
    store = StateStore(_caps("lms"))

    store.set_volume_raw(240)

    assert store.state.volume.to_json() == {"percent": 100, "raw": 240, "db": 0.0, "muted": False}


def test_volume_percent_is_the_slider_position_on_the_shared_curve():
    """ADR-0034 as amended by ADR-0054 §3: the number shown is slider
    position on the one curve - cubic over 60 dB - so half travel is
    -15.5 dB, not the hardware control's own travel, where half was -60."""
    store = StateStore(_caps("lms"))

    store.set_volume_raw(209)

    published = store.state.volume.to_json()
    assert published["percent"] == 50
    assert published["db"] == -15.5


def test_a_renderers_own_number_overrides_the_derivation():
    """ADR-0053: while a renderer holds the device the panel shows *its*
    number. `raw` and `db` stay the hardware's own."""
    store = StateStore(_caps("lms"))

    store.set_volume_raw(209, percent=25)

    published = store.state.volume.to_json()
    assert published["percent"] == 25
    assert published["db"] == -15.5


def test_muted_is_published():
    store = StateStore(_caps("lms"))

    store.set_volume_raw(0, muted=True)

    assert store.state.volume.muted is True


def test_setting_the_same_volume_does_not_rebroadcast():
    store = StateStore(_caps("lms"))
    store.set_volume_raw(120)
    seen = []
    store.subscribe(seen.append)

    store.set_volume_raw(120)

    assert seen == []


def test_no_takeover_is_exempt_from_the_transition_screen():
    """**ADR-0094**, replacing Phase 4 criterion 4's exempt list: every
    takeover is shown, so the state no longer carries pairs to skip."""
    store = StateStore(_caps("lms", "spotify"))

    assert "handoff_exempt_pairs" not in store.state.to_json()


def test_fixed_output_is_published_rather_than_inferred():
    """**ADR-0046, and the reason the old `disabled={!volume}` was wrong
    rather than merely ugly**: a renderer that has not reported its level
    yet looks exactly like fixed output from outside, and the panel drew a
    greyed control for both - "indistinguishable from a bug"."""
    store = StateStore(_caps("lms"))
    assert store.state.to_json()["fixed_output"] is False

    store.set_fixed_output(True)

    assert store.state.to_json()["fixed_output"] is True


def test_fixed_output_clears_the_level_and_keeps_it_clear():
    """There is nothing to show, and a stale number would have the panel
    hiding a slider while the mini strip still knew a percentage."""
    store = StateStore(_caps("lms"))
    store.set_volume_raw(180)
    assert store.state.volume is not None

    store.set_fixed_output(True)
    assert store.state.volume is None

    store.set_volume_raw(200)  # a mirror or the monitor, still running
    assert store.state.volume is None


def test_meters_say_whether_the_visualiser_can_have_levels():
    """**ADR-0055 §6**, George 2026-09-23: *"hide the button in now playing
    if the capability is not there anymore for this output."*

    Published for the same reason `fixed_output` is: the panel cannot tell
    "no levels yet" from "no levels ever"."""
    store = StateStore(_caps("lms"))
    assert store.state.to_json()["meters"] is True

    store.set_meters(False)

    assert store.state.to_json()["meters"] is False


# ---------------------------------------------------------------------------
# ADR-0081: the daemon owns the cover it found.
# ---------------------------------------------------------------------------


def _bt_store():
    return StateStore(_caps("bluetooth", "lms"))


BT_TRACK = TrackMetadata(artist="Artist C", album="Album C", title="Track D")


def test_a_found_cover_fills_the_hole_a_renderer_left():
    """George, 2026-09-25: the Bluetooth album art is not loaded into peppy
    once available. It was resolved in the browser, so the published state -
    which is all PeppyMeter and the moOde file ever see - stayed null."""
    store = _bt_store()
    store.set_active("bluetooth")
    store.set_metadata("bluetooth", BT_TRACK)
    assert store.state.metadata.artwork is None

    store.set_found_artwork("bluetooth", BT_TRACK, "http://caa/front-500.jpg")
    assert store.state.metadata.artwork == "http://caa/front-500.jpg"


def test_the_renderers_own_cover_always_wins():
    """ADR-0012 is additive-only: a cover looked up from a fuzzy AVRCP string
    must never replace one the renderer supplied."""
    store = _bt_store()
    store.set_active("bluetooth")
    store.set_metadata("bluetooth", BT_TRACK)
    store.set_found_artwork("bluetooth", BT_TRACK, "http://caa/found.jpg")

    supplied = replace(BT_TRACK, artwork="http://renderer/own.jpg")
    store.set_metadata("bluetooth", supplied)
    assert store.state.metadata.artwork == "http://renderer/own.jpg"


def test_a_found_cover_does_not_outlive_its_track():
    """**The reason it is keyed on the track.** Held per renderer and applied
    blind, it would sit on the next Bluetooth track for as long as the next
    lookup took, and a wrong cover on screen is worse than none."""
    store = _bt_store()
    store.set_active("bluetooth")
    store.set_metadata("bluetooth", BT_TRACK)
    store.set_found_artwork("bluetooth", BT_TRACK, "http://caa/found.jpg")

    store.set_metadata("bluetooth", TrackMetadata(artist="Artist C", album="Album D", title="Track E"))
    assert store.state.metadata.artwork is None


def test_a_position_update_keeps_the_cover():
    """The track key is artist/album/title - nothing that ticks while it
    plays - so a position push must not drop the cover and re-ask."""
    store = _bt_store()
    store.set_active("bluetooth")
    store.set_metadata("bluetooth", BT_TRACK)
    store.set_found_artwork("bluetooth", BT_TRACK, "http://caa/found.jpg")

    store.set_metadata("bluetooth", replace(BT_TRACK, position=42.0))
    assert store.state.metadata.artwork == "http://caa/found.jpg"


def test_a_cover_found_for_another_renderer_is_not_shown():
    store = _bt_store()
    store.set_active("bluetooth")
    store.set_metadata("bluetooth", BT_TRACK)
    store.set_found_artwork("lms", BT_TRACK, "http://caa/found.jpg")
    assert store.state.metadata.artwork is None


def test_finding_nothing_forgets_what_was_there():
    store = _bt_store()
    store.set_active("bluetooth")
    store.set_metadata("bluetooth", BT_TRACK)
    store.set_found_artwork("bluetooth", BT_TRACK, "http://caa/found.jpg")

    store.set_found_artwork("bluetooth", BT_TRACK, None)
    assert store.state.metadata.artwork is None


def test_a_found_cover_broadcasts():
    """Nothing else pushes a state after the lookup returns, so this is what
    reaches PeppyMeter's file and the panel."""
    store = _bt_store()
    store.set_active("bluetooth")
    store.set_metadata("bluetooth", BT_TRACK)
    seen = []
    store.subscribe(lambda s: seen.append(s.metadata.artwork))

    store.set_found_artwork("bluetooth", BT_TRACK, "http://caa/found.jpg")
    assert seen == ["http://caa/found.jpg"]


def _store():
    return StateStore(_caps("lms"))


def test_a_renderer_can_be_added_after_the_store_was_built():
    """**ADR-0089 as amended.** A plugin renderer had arbitration and no place
    in the published state: it failed as `unknown renderer` from
    `set_available`, after the handshake, the adapter and the registration had
    all worked. Without a slot the panel cannot draw the source at all."""
    store = _store()
    with pytest.raises(ValueError):
        store.set_available("plexamp", True)

    store.add_renderer("plexamp", _caps("plexamp")["plexamp"])
    assert store.state.available["plexamp"] is False
    store.set_available("plexamp", True)
    assert store.state.available["plexamp"] is True
    assert "plexamp" in store.state.capabilities


def test_adding_the_same_renderer_twice_is_not_an_error():
    """A plugin that reconnects is the ordinary case, and its availability must
    not be reset by the reconnection itself."""
    store = _store()
    store.add_renderer("plexamp", _caps("plexamp")["plexamp"])
    store.set_available("plexamp", True)
    store.add_renderer("plexamp", _caps("plexamp")["plexamp"])
    assert store.state.available["plexamp"] is True


def test_dropping_a_renderer_takes_its_slot_and_leaves_the_manifest():
    """The slot goes, so the panel stops offering a source nothing is behind.
    The source description stays: a plugin that is installed and not running is
    still installed (ADR-0086)."""
    store = StateStore(_caps("lms"), sources=({"id": "plexamp", "name": "Plexamp"},))
    store.add_renderer("plexamp", _caps("plexamp")["plexamp"])
    store.set_available("plexamp", True)

    store.drop_renderer("plexamp")
    assert "plexamp" not in store.state.available
    assert "plexamp" not in store.state.capabilities
    assert [s["id"] for s in store.state.sources] == ["plexamp"]


def test_dropping_one_that_was_never_there_is_quiet():
    store = _store()
    store.drop_renderer("never-here")
    assert set(store.state.available) == {"lms"}


def test_a_subscriber_that_fails_does_not_stop_the_others(caplog):
    """The review of 1.16.1: the moOde file's writer, the first subscriber,
    raised on a title it could not encode, and from then on no change - the
    volume's included - reached the screens. Logged once while it fails."""
    store = StateStore(_caps("lms"))

    def fails(state):
        raise UnicodeEncodeError("utf-8", "\ud83c", 0, 1, "surrogates not allowed")
    seen = []
    store.subscribe(fails)
    store.subscribe(seen.append)
    store.set_active("lms")
    store.set_volume_raw(100)
    assert [s.active for s in seen] == ["lms", "lms"] and seen[-1].volume.raw == 100
    assert len([r for r in caplog.records if r.name == "gexis_core.state"]) == 1


def test_a_page_opened_later_is_told_how_old_the_position_is():
    now = [100.0]
    store = StateStore({"lms": Capabilities.from_json({})}, clock=lambda: now[0])
    age = lambda: store.state.to_json()["position_age"]
    assert age() is None
    song = TrackMetadata(title="t", position=1.5, duration=200.0, transport="playing")
    store.set_metadata("lms", song)
    store.set_active("lms")
    now[0] = 160.0
    assert age() == 60.0
    # A cover found meanwhile is not a new position; the next one told is.
    store.set_metadata("lms", replace(song, artwork="http://x/c.jpg"))
    assert age() == 60.0
    store.set_metadata("lms", replace(song, position=61.4))
    assert age() == 0.0
    store.set_metadata("lms", replace(song, position=61.4, transport="paused"))
    assert age() is None


def test_a_members_position_is_as_old_as_the_leader_says():
    now = [100.0]
    store = StateStore({"lms": Capabilities.from_json({})}, clock=lambda: now[0])
    song = TrackMetadata(title="t", position=1.5, duration=200.0, transport="playing")
    store.set_mirror(("lms", song, Capabilities.from_json({}), None, None, None, None), position_age=30.0)
    now[0] = 105.0
    assert store.state.to_json()["position_age"] == 35.0
