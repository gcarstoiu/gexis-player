"""ADR-0054 §1 — Bluetooth's level comes from bluealsa, not from a mixer.

The mixer round trip it replaces was measured wrong one time in three - 59
of 179 in George's own session, five of them jumping straight to 127 -
because bluealsa's AVRCP curve is ~10 dB per doubling and the control was
linear in dB (Finding 047 §2).

**The value path cannot be tested without a phone.** What is tested here is
the encoding, which is the part that can be got wrong silently, and the
behaviour with nothing connected, which is most of the time.
"""
from __future__ import annotations

import asyncio

import pytest

from gexis_core.bluealsa_volume import STEPS, BluealsaVolume, decode, encode


class TestTheVolumeProperty:
    """`org.bluealsa.PCM1(7)`, read off the device: *"channel 1 (left) is
    stored in the upper byte, channel 2 is stored in the lower byte. The
    highest bit of both bytes determines whether channel is muted. A2DP:
    0-127."*"""

    def test_the_scale_is_avrcps_own(self):
        assert STEPS == 127

    def test_both_channels_carry_the_level(self):
        assert encode(100) == (100 << 8) | 100
        assert decode(encode(100)) == 100

    def test_every_level_survives_the_encoding(self):
        assert all(decode(encode(value)) == value for value in range(STEPS + 1))

    def test_a_level_out_of_range_is_clamped_rather_than_wrapped(self):
        """**The wrap is the whole reason this module exists**: the phone
        asked for 0 and got 127 back, five times in six minutes. Nothing
        here may ever produce that shape."""
        assert decode(encode(-5)) == 0
        assert decode(encode(999)) == STEPS
        assert encode(999) <= 0x7F7F

    def test_mute_is_read_through_rather_than_carried(self):
        """Mute shares the byte with the level. This device has its own
        mute (ADR-0034) which is not the phone's, and conflating them would
        let a phone's mute strand the panel showing a level nobody can
        hear."""
        assert decode(0xC0C0) == 64  # both channels muted at 64
        assert decode(0x4040) == 64  # neither muted, same level

    def test_the_louder_channel_wins_an_unbalanced_pair(self):
        assert decode((100 << 8) | 20) == 100
        assert decode((20 << 8) | 100) == 100


class TestWithNothingConnected:
    """Which is most of the time, and is also what a crashed bluealsa looks
    like - it has crashed before (Finding 045 §10) and may not take the
    daemon with it."""

    @pytest.mark.asyncio
    async def test_setting_a_level_with_no_phone_is_quiet_not_fatal(self):
        reported = []
        volume = BluealsaVolume(on_value=lambda v, s: reported.append((v, s)))

        await volume.set(80)

        assert reported == []
        assert volume.level is None

    def test_a_repeated_value_is_not_republished(self):
        reported = []
        volume = BluealsaVolume(on_value=lambda v, s: reported.append((v, s)))

        volume._report(encode(64))
        volume._report(encode(64))
        volume._report(encode(65))

        assert reported == [(64, STEPS), (65, STEPS)]

    def test_a_disconnect_forgets_the_level(self):
        """A stale level is what made a phone connect quiet while showing
        maximum - the old path pushed the last mixer value at it."""
        volume = BluealsaVolume(on_value=lambda v, s: None)
        volume._report(encode(64))
        assert volume.level == 64

        volume._forget()

        assert volume.level is None


class TestWhichPcmIsOurs:
    """**The bug that made the first version do nothing at all.**

    `bluealsa -p a2dp-sink` makes this device the A2DP sink, so the
    transport is `A2DP-sink` - but a PCM's `Mode` is the direction from the
    *client's* side, and a client reads this one, so its Mode is "source".
    The first version filtered on `Mode == "sink"`, matched nothing, and
    logged nothing when it matched nothing, so a total failure looked
    exactly like a phone not being connected (George, 2026-09-23: *"The
    volume bar moves on the phone but nothing happens on the panel"*).
    """

    @staticmethod
    def _props(**kwargs):
        from dbus_next import Variant

        return {key: Variant("s", value) for key, value in kwargs.items()}

    def test_the_phones_stream_to_us_is_ours(self):
        assert BluealsaVolume._is_ours(self._props(Transport="A2DP-sink", Mode="source"))

    def test_a_stream_we_would_send_out_is_not(self):
        assert not BluealsaVolume._is_ours(
            self._props(Transport="A2DP-source", Mode="sink")
        )

    def test_a_headset_profile_is_not(self):
        for transport in ("HFP-AG", "HFP-HF", "HSP-AG", "HSP-HS"):
            assert not BluealsaVolume._is_ours(self._props(Transport=transport, Mode="source"))

    def test_a_pcm_with_no_properties_at_all_is_not_adopted_by_accident(self):
        assert not BluealsaVolume._is_ours({})


class _FakeBus:
    """Enough of dbus_next's bus for `_adopt`."""

    class _Obj:
        def get_interface(self, _name):
            class _Iface:
                def on_properties_changed(self, _callback):
                    pass
            return _Iface()

    async def introspect(self, _service, _path):
        return None

    def get_proxy_object(self, _service, _path, _introspection):
        return self._Obj()


@pytest.mark.asyncio
async def test_a_phone_that_reconnects_is_followed_again():
    """**Code review, 2026-10-12.** A PCM going away cleared the bus as well
    as the PCM, while the connection and its watch for new PCMs were still
    live - so the next phone's PCM was adopted into nothing, silently, and
    the phone's level never reached the player again until a restart."""
    from dbus_next import Variant

    reported = []
    volume = BluealsaVolume(on_value=lambda v, s: reported.append(v))
    volume._bus = _FakeBus()
    props = {"Transport": Variant("s", "A2DP-sink"), "Volume": Variant("q", encode(100))}
    await volume._adopt("/org/bluealsa/hci0/dev_X/a2dpsnk/source", props)
    assert volume.level == 100

    volume._forget()  # what the InterfacesRemoved handler does
    assert volume.level is None

    props["Volume"] = Variant("q", encode(40))
    await volume._adopt("/org/bluealsa/hci0/dev_Y/a2dpsnk/source", props)
    assert volume.level == 40 and reported == [100, 40]


# --- ADR-0198 F6: two phones - the level follows the one playing -------------

class _TwoPhoneBus:
    """Each PCM its own properties interface: its change handler, and the
    levels set on it."""

    def __init__(self):
        self.objects = {}

    async def introspect(self, _service, path):
        return path

    def get_proxy_object(self, _service, path, _introspection):
        bus = self

        class _Props:
            def __init__(self):
                self.changed, self.sets = None, []

            def on_properties_changed(self, callback):
                self.changed = callback

            async def call_set(self, _interface, _name, variant):
                self.sets.append(decode(variant.value))

        class _Obj:
            def get_interface(self, _name):
                return bus.objects.setdefault(path, _Props())

        return _Obj()


PHONE_1 = "/org/bluealsa/hci0/dev_64_9D_38_E3_E5_2A/a2dpsnk/source"
PHONE_2 = "/org/bluealsa/hci0/dev_AA_BB_CC_DD_EE_FF/a2dpsnk/source"


async def _phones(levels=(30, 127)):
    from dbus_next import Variant

    reported = []
    volume = BluealsaVolume(on_value=lambda v, s: reported.append(v))
    volume._bus = _TwoPhoneBus()

    async def connect(path, level):
        await volume._adopt(path, {"Transport": Variant("s", "A2DP-sink"), "Volume": Variant("q", encode(level))})

    await connect(PHONE_1, levels[0])
    return volume, reported, connect


def _change(volume, path, level):
    from dbus_next import Variant
    volume._bus.objects[path].changed("org.bluealsa.PCM1", {"Volume": Variant("q", encode(level))}, [])


@pytest.mark.asyncio
async def test_a_second_phone_connecting_does_not_set_the_level():
    """M4 of the full check: every new stream was adopted and its level
    reported at once, the old handlers kept, so a second phone connecting
    while the first played set the DAC to its own level (full scale with
    its slider at the top), and the panel drove the second phone."""
    volume, reported, connect = await _phones()
    volume.playing("/org/bluez/hci0/dev_64_9D_38_E3_E5_2A", True)
    await connect(PHONE_2, 127)
    _change(volume, PHONE_2, 120)
    assert reported == [30] and volume.level == 30
    await volume.set(50)
    assert volume._bus.objects[PHONE_1].sets == [50] and volume._bus.objects[PHONE_2].sets == []
    _change(volume, PHONE_1, 35)
    assert reported == [30, 35], "the phone that plays is still followed"


@pytest.mark.asyncio
async def test_the_phone_that_starts_playing_is_followed():
    volume, reported, connect = await _phones()
    await connect(PHONE_2, 90)
    volume.playing("/org/bluez/hci0/dev_64_9D_38_E3_E5_2A", False)
    volume.playing("/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF", True)
    assert reported == [30, 90] and volume.level == 90
    await volume.set(40)
    assert volume._bus.objects[PHONE_2].sets == [40]


@pytest.mark.asyncio
async def test_a_phone_playing_keeps_the_level_while_another_starts():
    volume, reported, connect = await _phones()
    await connect(PHONE_2, 127)
    volume.playing("/org/bluez/hci0/dev_64_9D_38_E3_E5_2A", True)
    volume.playing("/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF", True)
    assert reported == [30]


@pytest.mark.asyncio
async def test_when_the_followed_phone_leaves_the_other_is_followed():
    volume, reported, connect = await _phones()
    await connect(PHONE_2, 90)
    volume._gone(PHONE_1)
    assert reported == [30, 90] and volume.level == 90
    await volume.set(20)
    assert volume._bus.objects[PHONE_2].sets == [20]


class _SystemBus:
    """As much of the system bus as `_watch` uses; `fail` as when bluealsa
    is not there."""

    def __init__(self, fail=False):
        self.fail = fail
        self.connected = True

    async def connect(self):
        return self

    async def introspect(self, _service, _path):
        if self.fail:
            raise RuntimeError("org.freedesktop.DBus.Error.ServiceUnknown")

    def get_proxy_object(self, _service, _path, _introspection):
        return self

    def get_interface(self, _name):
        return self

    def on_interfaces_added(self, _callback):
        pass

    def on_interfaces_removed(self, _callback):
        pass

    async def call_get_managed_objects(self):
        return {}

    async def wait_for_disconnect(self):
        await asyncio.Event().wait()

    def disconnect(self):
        self.connected = False


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [True, False])
async def test_the_watchs_connection_closes_when_the_watch_ends(monkeypatch, fail):
    """ADR-0199 B5: failed, or cancelled with its source switched off."""
    from gexis_core import bluealsa_volume

    bus = _SystemBus(fail)
    monkeypatch.setattr(bluealsa_volume, "MessageBus", lambda bus_type=None: bus)
    volume = BluealsaVolume(on_value=lambda v, s: None)
    task = asyncio.ensure_future(volume._watch())
    for _ in range(5):
        await asyncio.sleep(0)
    if not fail:
        assert bus.connected
        task.cancel()
    with pytest.raises(RuntimeError if fail else asyncio.CancelledError):
        await task
    assert not bus.connected
