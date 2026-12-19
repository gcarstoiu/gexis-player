"""ADR-0054 §1 — Bluetooth's level, straight from bluealsa, not through a mixer.

**Why this module exists.** Until 2026-09-23 the phone's AVRCP level reached
us through an ALSA mixer control: `bluealsa-aplay --volume=mixer` wrote
`gexisbtvol` and read it back, and our daemon watched that control. That
round trip is a loop, and it was measured wrong one time in three — 59 of
179 in George's own session, five of them jumping straight to 127 — because
bluealsa's AVRCP curve is about 10 dB per doubling while the control is
linear in dB, so converting between them quantises differently in each
direction (Finding 047 §2).

It also explained his *"connected and the volume was low even though on the
phone it was at max"*. `bluealsa-aplay(1)`: *"When the audio stream starts
then bluealsa-aplay will change the Bluetooth volume to match the current
setting of the ALSA mixer control."* The stale mixer value overwrites the
phone, by documented design.

So the mixer leaves the path. `--volume=none` keeps bluealsa's own volume
mode **native ("pass-through")**, which is the half worth having — the
stream still reaches the DAC at full scale, nothing is attenuated in
software — and the man page names this exact use: *"it can be used to allow
some other application to apply remote volume change requests."* This is
that application.

**The API**, from `org.bluealsa.PCM1(7)` on the device:

    uint16 Volume [readwrite]
      ... channel 1 (left) in the upper byte, channel 2 (right) in the
      lower byte. The highest bit of both bytes determines whether the
      channel is muted.  A2DP: 0-127

One writer in each direction and no mixer in between, so there is nothing
for a ratchet to live in.
"""
from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Callable

from dbus_next import Variant
from dbus_next.aio import MessageBus
from dbus_next.constants import BusType

logger = logging.getLogger("gexis_core.bluealsa_volume")

SERVICE = "org.bluealsa"
ROOT = "/org/bluealsa"
PCM_INTERFACE = "org.bluealsa.PCM1"
#: AVRCP's own range, and the one the property documents.
STEPS = 127
#: The phone's address in an object path - bluealsa's and BlueZ's alike.
_DEVICE = re.compile(r"/(dev_[0-9A-Fa-f_]+)")


def _device(path: str | None) -> str | None:
    match = _DEVICE.search(path or "")
    return match.group(1).upper() if match else None


def decode(value: int) -> int:
    """The louder of the two channels, ignoring mute.

    **Mute is deliberately not carried through.** It shares the byte with
    the level, and this device has its own mute (ADR-0034) which is not the
    phone's; conflating them would let a phone's mute strand the panel
    showing a level nobody can hear, or the reverse.
    """
    return max((value >> 8) & 0x7F, value & 0x7F)


def encode(level: int) -> int:
    """`level` on both channels, unmuted. Balance is not ours to set."""
    level = max(0, min(STEPS, int(level)))
    return (level << 8) | level


class BluealsaVolume:
    """Follows the A2DP sink PCM's `Volume`, and sets it.

    Survives bluealsa not being there: it is a separate service that has
    crashed before (Finding 045 §10), and nothing here may take the daemon
    with it.

    **With two phones, one is followed: the one playing** (ADR-0198 F6).
    A phone connecting while the followed one plays neither sets the level
    nor takes the panel's; one that starts playing while the followed one
    does not, does (`playing`), and so does the other when the followed one
    leaves.
    """

    def __init__(self, on_value: Callable[[int, int], None]) -> None:
        self._on_value = on_value
        self._bus: MessageBus | None = None
        self._path: str | None = None
        self._level: int | None = None
        self._properties = None
        #: Every phone's PCM: path -> [its properties interface, its level].
        self._pcms: dict[str, list] = {}
        #: The phones BlueZ says play, by address (`playing`).
        self._playing: set[str] = set()

    @property
    def level(self) -> int | None:
        """The phone's own level, or None when nothing is connected."""
        return self._level

    async def run(self) -> None:
        while True:
            try:
                await self._watch()
            except Exception as exc:  # noqa: BLE001 - bluealsa is a separate service
                logger.warning("bluealsa: volume watch failed (%s), retrying in 5s", exc)
            self._pcms.clear()
            self._forget()
            # The connection is let go of only here, where it has ended.
            self._bus = None
            await asyncio.sleep(5)

    async def _watch(self) -> None:
        bus = self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        try:
            await self._watch_on()
        finally:
            # ADR-0199 B5: the connection closes when its watch ends.
            if bus.connected:
                bus.disconnect()

    async def _watch_on(self) -> None:
        introspection = await self._bus.introspect(SERVICE, ROOT)
        root = self._bus.get_proxy_object(SERVICE, ROOT, introspection)
        manager = root.get_interface("org.freedesktop.DBus.ObjectManager")

        def added(path, interfaces):
            if PCM_INTERFACE in interfaces:
                asyncio.ensure_future(self._adopt(path, interfaces[PCM_INTERFACE]))

        def removed(path, interfaces):
            if PCM_INTERFACE in interfaces:
                self._gone(path)

        manager.on_interfaces_added(added)
        manager.on_interfaces_removed(removed)

        objects = await manager.call_get_managed_objects()
        pcms = [p for p, i in objects.items() if PCM_INTERFACE in i]
        logger.info("bluealsa: watching %s, %d PCM(s) present", ROOT, len(pcms))
        for path in pcms:
            await self._adopt(path, objects[path][PCM_INTERFACE])

        await self._bus.wait_for_disconnect()

    @staticmethod
    def _value(properties: dict, key: str, default=""):
        variant = properties.get(key)
        return variant.value if isinstance(variant, Variant) else default

    @classmethod
    def _is_ours(cls, properties: dict) -> bool:
        """The stream coming *from* the phone.

        **`Transport`, not `Mode`** - and getting that wrong is what made
        the first version of this module do nothing at all, silently, on
        2026-09-23. `bluealsa -p a2dp-sink` makes *us* the A2DP sink, so
        the transport is `A2DP-sink`; the PCM's `Mode` is the direction
        from the *client's* side, and a client reads this one, so its Mode
        is **"source"**. Filtering on `Mode == "sink"` matched nothing, and
        because nothing was logged when nothing matched, a total failure
        looked exactly like a phone not being connected.
        """
        return cls._value(properties, "Transport") == "A2DP-sink"

    async def _adopt(self, path: str, properties: dict) -> None:
        if not self._is_ours(properties):
            # **Logged, not passed over in silence.** See `_is_ours`.
            logger.info(
                "bluealsa: ignoring %s (Transport=%r Mode=%r)",
                path,
                self._value(properties, "Transport"),
                self._value(properties, "Mode"),
            )
            return
        if self._bus is None:
            return
        introspection = await self._bus.introspect(SERVICE, path)
        obj = self._bus.get_proxy_object(SERVICE, path, introspection)
        properties_interface = obj.get_interface("org.freedesktop.DBus.Properties")
        raw = properties.get("Volume")
        # **The level the phone already has, at the moment it connects.**
        # George, 2026-09-23: "doesn't the bluetooth protocol pass along
        # as well the volume upon connection so the phone and panel show
        # the same thing?" It does, and this is where we listen to it.
        self._pcms[path] = [properties_interface, decode(raw.value) if isinstance(raw, Variant) else None]

        def changed(interface, changed_properties, invalidated):
            if interface != PCM_INTERFACE or "Volume" not in changed_properties:
                return
            pcm = self._pcms.get(path)
            if pcm is None:
                return
            pcm[1] = decode(changed_properties["Volume"].value)
            if path == self._path:
                self._tell(pcm[1])

        properties_interface.on_properties_changed(changed)
        followed = self._path
        if followed is None or (_device(path) in self._playing and _device(followed) not in self._playing):
            self._follow(path)
        else:
            logger.info("bluealsa: %s connected while %s is followed; its level is not", path, followed)

    def playing(self, device_path: str, playing: bool) -> None:
        """Whether the phone at `device_path` (BlueZ's) plays. One that
        starts while the followed one does not is followed from now."""
        device = _device(device_path)
        if device is None:
            return
        if not playing:
            self._playing.discard(device)
            return
        self._playing.add(device)
        followed = _device(self._path)
        if followed == device or followed in self._playing:
            return
        path = next((p for p in self._pcms if _device(p) == device), None)
        if path is not None:
            self._follow(path)

    def _follow(self, path: str) -> None:
        logger.info("bluealsa: following %s", path)
        self._path = path
        self._properties, level = self._pcms[path]
        self._level = None
        if level is not None:
            self._tell(level)

    def _gone(self, path: str) -> None:
        """A phone's PCM went away; the other phone's, if one is there, is
        followed now - the playing one first."""
        self._pcms.pop(path, None)
        self._playing.discard(_device(path))
        if path != self._path:
            return
        logger.info("bluealsa: %s went away", path)
        self._forget()
        rest = sorted(self._pcms, key=lambda p: _device(p) not in self._playing)
        if rest:
            self._follow(rest[0])

    def _report(self, encoded: int) -> None:
        self._tell(decode(encoded))

    def _tell(self, level: int) -> None:
        if level == self._level:
            return
        self._level = level
        self._on_value(level, STEPS)

    def _forget(self) -> None:
        """The phone's PCM is gone. **The bus is not**: this also runs when a
        phone disconnects, with the connection and its InterfacesAdded watch
        still live, and clearing the bus here made the next phone's PCM be
        passed over in silence - volume following stopped for good after the
        first disconnect, until the core restarted (code review, 2026-10-12)."""
        self._path = None
        self._level = None
        self._properties = None

    async def set(self, level: int) -> None:
        """Put `level` on the phone. **Only ever a panel-originated value** —
        ADR-0053's invariant is that what a renderer reported is never sent
        back to it, and this is the one place that could break it."""
        if self._path is None or self._bus is None or self._properties is None:
            logger.debug("bluealsa: nothing connected, %s not sent", level)
            return
        try:
            await self._properties.call_set(
                PCM_INTERFACE, "Volume", Variant("q", encode(level))
            )
        except Exception as exc:  # noqa: BLE001 - a phone that will not take it
            logger.warning("bluealsa: setting volume to %s failed: %s", level, exc)
