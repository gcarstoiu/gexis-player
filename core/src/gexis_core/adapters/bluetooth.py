# SPDX-License-Identifier: GPL-3.0-or-later
"""Bluetooth (A2DP) adapter, via BlueZ's system D-Bus API.

Transport per ARCHITECTURE.md §8's adapter table: `org.bluez.MediaPlayer1`,
watched via D-Bus `PropertiesChanged`. Acquisition is "A2DP profile
connect" (ADR-0010's table), not stream start - so this watches for a
MediaPlayer1 object to *appear* (via ObjectManager's InterfacesAdded),
which BlueZ only exposes once a phone has connected the A2DP+AVRCP
profiles, rather than watching PlaybackStatus on an object that may
already exist from a previous connection. Confirmed against a live phone
connect on `gexis`, 2026-09-08 - MediaPlayer1 does appear reliably on
connect.

**Second, earlier trigger added 2026-09-10 (Finding 010 §3, ADR-0010
amendment): also acquire on `org.bluez.MediaTransport1` appearing**, at
a `.../dev_XX/fdN` object path - confirmed both against BlueZ's own
doc/media-api.txt ("MediaTransport1 hierarchy", object path
`.../dev_XX_XX_XX_XX_XX_XX/fdX`) and directly in `gexis`'s own bluealsa
log, which shows `fdN` appearing via InterfacesAdded well before
`bluealsa-aplay` ever attempts to open its ALSA playback PCM. Finding
010 measured a ~1s gap between transport-start and `bluealsa-aplay`'s
PCM-open attempt racing our old MediaPlayer1-only trigger; this closes
it by acquiring at the earliest BlueZ control-plane signal available,
same "not stream start" spirit as MediaPlayer1 (the transport object
exists once profile negotiation begins, independent of whether audio is
flowing yet - it starts in "idle"/"pending" state, matching
media-api.txt's own State property, not "active"). Whichever of the two
signals arrives first wins; the other is a harmless idempotent re-fire
into `on_acquire()`.

release() disconnects the Device1 that owns the MediaPlayer1 - matches
ADR-0010's "Bluetooth: disconnect" (the AVRCP-pause alternative was
designed and explicitly rejected, see ADR-0010's "Rejected alternatives").
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Callable

from dbus_next import BusType, Variant
from dbus_next.aio import MessageBus

from gexis_core.adapters.base import Adapter, Capabilities, ReleaseAction, VolumeMechanism
from gexis_core.model import TrackMetadata
from gexis_core.systemd import kill_unit
from gexis_core.volume import DUMMY_CARD_BLUETOOTH

logger = logging.getLogger("gexis_core.adapters.bluetooth")

BLUEZ_SERVICE = "org.bluez"
OBJECT_MANAGER_IFACE = "org.freedesktop.DBus.ObjectManager"
PROPERTIES_IFACE = "org.freedesktop.DBus.Properties"
DEVICE_IFACE = "org.bluez.Device1"
MEDIA_PLAYER_IFACE = "org.bluez.MediaPlayer1"
MEDIA_TRANSPORT_IFACE = "org.bluez.MediaTransport1"

#: A Device1's object path, at the front of every object BlueZ nests under it.
_DEVICE_PATH = re.compile(r"/org/bluez/[^/]+/dev_[^/]+")
UNIT_NAME = "bluealsa-aplay.service"


#: **BlueZ's word for nothing** (George's panel, 2026-10-18: a phone that
#: sent no track showed *Not Provided* as the title). AVRCP fields a phone
#: leaves empty arrive as this text.
_NOT_GIVEN = frozenset({"", "not provided", "unknown"})


def _given(value):
    """The field, or None when it is BlueZ's placeholder."""
    if value is None:
        return None
    text = str(value).strip()
    return None if text.lower() in _NOT_GIVEN else text


def _ms_to_s(value) -> float | None:
    return value / 1000.0 if isinstance(value, (int, float)) else None


#: BlueZ's `MediaPlayer1.Status` values (org.bluez.MediaPlayer.rst) mapped
#: onto the normalised transport vocabulary (Phase 4 criterion 3). The two
#: seek states report as playing because that is what they are - audio is
#: running, the position is moving unusually - and "error" reports as None
#: rather than being invented as stopped, since we genuinely do not know.
TRANSPORT_STATUS = {
    "playing": "playing",
    "paused": "paused",
    "stopped": "stopped",
    "forward-seek": "playing",
    "reverse-seek": "playing",
}

#: A2DP codec IDs as they appear in `MediaTransport1.Codec` (a byte).
#: Phase 4 criterion 3 shows this where a sample rate would otherwise go,
#: per ADR-0019: "the decode rate is the codec's, not the source's."
#: 0xFF is A2DP's vendor-specific escape - aptX, LDAC and friends live
#: behind it and need the vendor ID parsed out of `Configuration` to name,
#: which is not done here: "vendor" is honest, a guess would not be.
A2DP_CODECS = {0x00: "SBC", 0x01: "MP3", 0x02: "AAC", 0x04: "ATRAC", 0xFF: "vendor"}


def _unwrap(props: dict) -> dict:
    """`org.freedesktop.DBus.ObjectManager`/`PropertiesChanged` values are
    dbus_next `Variant`s - `.value` unwraps to a plain Python value.
    The `device.get("Paired").value` idiom used throughout here
    rather than dbus_next's introspection-generated property getters, so
    this doesn't depend on BlueZ's introspection XML shape being what
    dbus_next's codegen expects.
    """
    return {key: variant.value for key, variant in props.items()}


#: MediaPlayer1's Shuffle ("off" / "alltracks" / "group") and Repeat ("off" /
#: "singletrack" / "alltracks" / "group"), against ADR-0037's names. A group
#: shuffle or repeat shows as on/all; the panel writes only the track-level
#: values.
REPEAT_FROM_BLUEZ = {"off": "off", "singletrack": "one", "alltracks": "all", "group": "all"}
REPEAT_TO_BLUEZ = {"off": "off", "one": "singletrack", "all": "alltracks"}


class BluetoothAdapter(Adapter):
    renderer_id = "bluetooth"
    release_action = ReleaseAction.DISCONNECT
    unit_name = UNIT_NAME
    # Phase 3 criterion 2. Two acquisition signals (Finding 010 §3,
    # ADR-0010 amendment): MediaTransport1 fires earlier than
    # MediaPlayer1 during profile negotiation, closing a ~1s race a
    # MediaPlayer1-only trigger used to lose. No artwork or sample rate -
    # MediaPlayer1's Track dict (org.bluez.MediaPlayer.rst) has no such
    # fields at all, confirmed by BlueZ's own doc and by a live phone
    # connection, 2026-09-12 (HANDOFF.md), matching ADR-0014's expectation.
    capabilities = Capabilities(
        audio_connection="output",
        acquisition_events=frozenset({"media_player_appeared", "media_transport_appeared"}),
        supports_artwork=False,
        supports_sample_rate=False,
        # Finding 006: Bluetooth's own volume path isn't understood well
        # enough yet to restore a remembered level for it - not the same
        # question as *how* its live volume gets bridged (below), which
        # is unrelated and already correctly wired.
        volume_managed=False,
        volume_mechanism=VolumeMechanism.DUMMY_MIXER,
        # ADR-0054 §1: the phone's level comes from bluealsa itself, not
        # from an ALSA control it was being echoed through.
        volume_over_bluealsa=True,
        dummy_mixer_card=DUMMY_CARD_BLUETOOTH,
        # ADR-0037, measured on one phone in Finding 028.
        # Shuffle and repeat: George, 2026-09-17, over the design's LMS-only
        # rule. BlueZ exposes them only when the phone's app supports them,
        # so they are disabled while the player has no such property.
        controls=frozenset({"play", "pause", "next", "previous", "shuffle", "repeat"}),
    )

    def __init__(self) -> None:
        self._bus: MessageBus | None = None
        self._connected_device_path: str | None = None
        #: The MediaPlayer1 object transport commands go to (ADR-0037).
        self._player_path: str | None = None
        self._on_metadata: Callable[[TrackMetadata], None] | None = None
        self._on_availability: Callable[[bool], None] | None = None
        #: ADR-0198 F6: told which phone plays, for the volume to follow it.
        self._on_playing: Callable[[str, bool], None] | None = None
        #: Track dict and Position (ms) are separate D-Bus properties that
        #: can change independently - merged the same way Spotify's
        #: "seek" event merges onto its last "metadata" event, so a
        #: Position-only update doesn't report a blank title/artist/album.
        self._last_track: dict = {}
        self._last_position_ms: int | None = None
        #: MediaPlayer1.Status, normalised (Phase 4 criterion 3).
        self._last_transport: str | None = None
        #: MediaPlayer1.Shuffle and .Repeat, raw; None while the player has
        #: not exposed them, which disables the buttons (ADR-0037 §3).
        self._last_shuffle: str | None = None
        self._last_repeat: str | None = None
        #: MediaTransport1.Codec, resolved to a name (criterion 3 shows it
        #: where a sample rate would go). Kept separately from the track
        #: because it belongs to the *connection*, not the track, and
        #: survives track changes within one session.
        self._last_codec: str | None = None

    def on_metadata_change(self, callback: Callable[[TrackMetadata], None]) -> None:
        """state.py hooks in here (Phase 3 criterion 1)."""
        self._on_metadata = callback

    def on_playing(self, callback: Callable[[str, bool], None]) -> None:
        """ADR-0198 F6: `callback(device_path, playing)` as each phone's
        player says whether it plays - when it connects and as it changes."""
        self._on_playing = callback

    def _tell_playing(self, player_path: str, status) -> None:
        if self._on_playing is not None and status is not None:
            self._on_playing(self._device_path_for_player(player_path),
                             TRANSPORT_STATUS.get(status) == "playing")

    def on_availability_change(self, callback: Callable[[bool], None]) -> None:
        """George's decision, 2026-09-12: "available" means BlueZ is
        reachable over D-Bus, independent of whether a phone is connected.
        True once the system bus connects, False while `run()`'s outer loop
        is in its retry sleep after losing the connection.
        """
        self._on_availability = callback

    def _report_metadata(self) -> None:
        if self._on_metadata is None:
            return
        self._on_metadata(
            TrackMetadata(
                title=_given(self._last_track.get("Title")),
                artist=_given(self._last_track.get("Artist")),
                album=_given(self._last_track.get("Album")),
                # No artwork or sample rate over AVRCP - MediaPlayer1's
                # Track dict (doc/org.bluez.MediaPlayer.rst) has no such
                # fields, matching ADR-0014's "Bluetooth supplies no
                # artwork" expectation rather than an omission here.
                position=_ms_to_s(self._last_position_ms),
                duration=_ms_to_s(self._last_track.get("Duration")),
                source_type="bluetooth",
                transport=self._last_transport,
                codec=self._last_codec,
                shuffle=None if self._last_shuffle is None else self._last_shuffle != "off",
                repeat=REPEAT_FROM_BLUEZ.get(self._last_repeat),
                unavailable=frozenset(
                    name
                    for name, value in (("shuffle", self._last_shuffle), ("repeat", self._last_repeat))
                    if value is None
                ),
            )
        )

    async def run(self, on_acquire, on_release) -> None:
        while True:
            try:
                await self._watch(on_acquire, on_release)
            except Exception as exc:  # noqa: BLE001 - keep watching regardless
                logger.warning("bluetooth: D-Bus watch failed (%s), retrying in 5s", exc)
                if self._on_availability is not None:
                    self._on_availability(False)
                await asyncio.sleep(5)

    async def _watch(self, on_acquire, on_release) -> None:
        bus = self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        try:
            await self._watch_on(on_acquire, on_release)
        finally:
            # ADR-0199 B5: the connection closes when its watch ends.
            if bus.connected:
                bus.disconnect()
            if self._bus is bus:
                self._bus = None

    async def _watch_on(self, on_acquire, on_release) -> None:
        introspection = await self._bus.introspect(BLUEZ_SERVICE, "/")
        root = self._bus.get_proxy_object(BLUEZ_SERVICE, "/", introspection)
        obj_manager = root.get_interface(OBJECT_MANAGER_IFACE)

        if self._on_availability is not None:
            self._on_availability(True)

        managed = await obj_manager.call_get_managed_objects()
        for path, ifaces in managed.items():
            if MEDIA_PLAYER_IFACE in ifaces:
                self._connected_device_path = self._device_path_for_player(path)
                self._player_path = path
                logger.info("bluetooth: MediaPlayer1 already present at %s on startup", path)
                self._seed_metadata(ifaces[MEDIA_PLAYER_IFACE])
                self._tell_playing(path, _unwrap(ifaces[MEDIA_PLAYER_IFACE]).get("Status"))
                asyncio.create_task(self._attach_media_player(path, on_acquire))
                self._acquire_if_already_playing(ifaces[MEDIA_PLAYER_IFACE], on_acquire)
            if MEDIA_TRANSPORT_IFACE in ifaces:
                # A phone already connected when the daemon started - its
                # codec is readable right now and would otherwise not be
                # known until the next reconnection.
                self._seed_codec(ifaces[MEDIA_TRANSPORT_IFACE])

        obj_manager.on_interfaces_added(
            lambda path, interfaces: self._handle_interfaces_added(path, interfaces, on_acquire)
        )
        obj_manager.on_interfaces_removed(
            lambda path, interfaces: self._handle_interfaces_removed(path, interfaces, on_release)
        )

        # Idle forever; callbacks above do the work. Exits (and the outer
        # loop reconnects) only if the bus connection itself drops.
        await self._bus.wait_for_disconnect()

    def _handle_interfaces_added(self, path: str, interfaces: dict, on_acquire) -> None:
        """Extracted from `_watch` as a bound method, not a closure, so it's
        directly unit-testable - the closure shape is exactly how the
        `on_properties_changed` bug (found live, 2026-09-12) went
        unnoticed: nothing exercised it without real D-Bus."""
        if MEDIA_PLAYER_IFACE in interfaces:
            self._connected_device_path = self._device_path_for_player(path)
            self._player_path = path
            logger.info("bluetooth: MediaPlayer1 appeared at %s (acquisition)", path)
            self._seed_metadata(interfaces[MEDIA_PLAYER_IFACE])
            self._tell_playing(path, _unwrap(interfaces[MEDIA_PLAYER_IFACE]).get("Status"))
            asyncio.create_task(self._attach_media_player(path, on_acquire))
            on_acquire()
        if MEDIA_TRANSPORT_IFACE in interfaces:
            self._connected_device_path = self._device_path_for_player(path)
            logger.info("bluetooth: MediaTransport1 appeared at %s (acquisition)", path)
            self._seed_codec(interfaces[MEDIA_TRANSPORT_IFACE])
            on_acquire()

    def _handle_interfaces_removed(self, path: str, interfaces: dict, on_release) -> None:
        # ADR-0199 B2: a source with no MediaPlayer1 of its own goes with its
        # transport - also while another device's player is known (review,
        # 2026-12-17: a phone and a transmitter connected together).
        own_player = self._player_path is not None and self._player_path.startswith(
            (self._connected_device_path or "\0") + "/")
        gone = MEDIA_PLAYER_IFACE in interfaces or (
            MEDIA_TRANSPORT_IFACE in interfaces and not own_player)
        if gone and path.startswith(self._connected_device_path or "\0"):
            logger.info("bluetooth: %s removed at %s (release)",
                        "MediaPlayer1" if MEDIA_PLAYER_IFACE in interfaces else "MediaTransport1", path)
            self._connected_device_path = None
            self._player_path = None
            self._last_track = {}
            self._last_position_ms = None
            self._last_transport = None
            self._last_shuffle = None
            self._last_repeat = None
            self._last_codec = None
            self._report_metadata()
            # George, 2026-09-12: found live via the state WebSocket - a
            # Bluetooth disconnect never told the supervisor, so `active`
            # stayed pointed at Bluetooth indefinitely instead of going
            # back to "nobody" (ADR-0027) even though the metadata above
            # was already (separately) blanked. An oversight in the
            # original ADR-0027 work, not a deliberate deferral - same
            # shape as SpotifyAdapter's identical fix. Safe to call
            # unconditionally: Supervisor.relinquish() ignores this unless
            # bluetooth is still the active renderer, so the echo of our
            # own takeover-driven Device1.Disconnect() (which also removes
            # MediaPlayer1) is a no-op.
            on_release()

    def _acquire_if_already_playing(self, player_props: dict, on_acquire) -> None:
        """A phone that was already playing when this daemon started holds
        the device, and nothing is going to say so.

        Acquisition is driven by objects *appearing* (`InterfacesAdded`),
        which is an edge: a `MediaPlayer1` that was already there produces
        none. So the core believed nobody held the device while a phone was
        playing through it - the panel showed its "waiting for a service"
        block over a playing track (George saw Spotify's half of this on
        2026-09-18; this is the same defect one adapter along).

        Only a *playing* status acquires. A paused phone left connected
        overnight is indistinguishable from one somebody abandoned, and
        claiming the device for it would take it from whoever has it.
        """
        props = _unwrap(player_props)
        if TRANSPORT_STATUS.get(props.get("Status")) != "playing":
            return
        logger.info("bluetooth: already playing at startup (acquisition)")
        on_acquire()

    def _seed_metadata(self, player_props: dict) -> None:
        """`player_props` is straight from ObjectManager (Variant-valued) -
        the initial snapshot, before any PropertiesChanged signal fires."""
        props = _unwrap(player_props)
        if "Track" in props:
            self._last_track = _unwrap(props["Track"])
        if "Position" in props:
            self._last_position_ms = props["Position"]
        if "Status" in props:
            self._last_transport = TRANSPORT_STATUS.get(props["Status"])
        self._last_shuffle = props.get("Shuffle")
        self._last_repeat = props.get("Repeat")
        self._report_metadata()

    def _seed_codec(self, transport_props: dict) -> None:
        """`transport_props` is `MediaTransport1`'s own snapshot from
        ObjectManager. The codec belongs to the connection rather than the
        track, so it is read once per connection here and then left alone -
        it does not change mid-session (a codec renegotiation would take a
        new transport object, which arrives as a fresh InterfacesAdded).
        """
        codec = _unwrap(transport_props).get("Codec")
        if codec is None:
            return
        self._last_codec = A2DP_CODECS.get(codec, "vendor")
        logger.info("bluetooth: codec %s (MediaTransport1.Codec=%s)", self._last_codec, codec)
        self._report_metadata()

    async def _attach_media_player(self, player_path: str, on_acquire=None) -> None:
        """Subscribes to this MediaPlayer1's own PropertiesChanged, so track
        changes and position updates after the initial snapshot are
        reported too - not just the acquisition edge `on_acquire()` needs.

        **Found broken on hardware, 2026-09-12** (George, testing against a
        real phone): `MediaPlayer1`'s own proxy interface has no
        `on_properties_changed` at all - confirmed by introspection,
        `PropertiesChanged` is a signal of the generic
        `org.freedesktop.DBus.Properties` interface, not of `MediaPlayer1`
        itself (whose own introspected `signals` list is empty). The fix is
        to get *that* interface's proxy instead - matching
        the `PROPERTIES_IFACE` idiom used for
        `call_set`, just for a signal instead of a method call. The
        double-unwrap for a dict-valued property like `Track` is unchanged
        and still not independently confirmed against a live payload
        (the crash above meant no payload was ever received to check).
        """
        try:
            introspection = await self._bus.introspect(BLUEZ_SERVICE, player_path)
            props = self._bus.get_proxy_object(
                BLUEZ_SERVICE, player_path, introspection
            ).get_interface(PROPERTIES_IFACE)
        except Exception as exc:  # noqa: BLE001 - metadata is best-effort
            logger.warning("bluetooth: could not attach to %s: %s", player_path, exc)
            return

        def on_properties_changed(interface_name, changed, invalidated):
            if interface_name != MEDIA_PLAYER_IFACE:
                # PropertiesChanged is per-object-path, not per-interface -
                # this object path could in principle carry another
                # interface's own changes too. Not observed in practice,
                # guarded rather than assumed away.
                return
            # `changed`'s values are Variants; "Track" is itself a
            # `dict[str, Variant]` (D-Bus `a{sv}`) once unwrapped once, so
            # it needs a second unwrap - the same two-level shape
            # `_seed_metadata` handles for the ObjectManager snapshot.
            changed = _unwrap(changed)
            if "Track" in changed:
                self._last_track = _unwrap(changed["Track"])
            if "Position" in changed:
                self._last_position_ms = changed["Position"]
            if "Status" in changed:
                was = self._last_transport
                self._last_transport = TRANSPORT_STATUS.get(changed["Status"])
                self._tell_playing(player_path, changed["Status"])
                # **Play on the phone takes the device** (2026-10-07, George on
                # guestpi: the volume "was 0 then nothing was heard, but then
                # as soon as I pushed the volume a bit higher then the volume
                # was much higher"). A phone connected and paused when the core
                # started - or paused long enough for another source to take
                # over - plays again on the link it already has: no object
                # appears, so no acquisition followed, Bluetooth never became
                # the active source, and its volume was not applied. The
                # supervisor ignores this when Bluetooth already has it.
                if (on_acquire is not None and self._last_transport == "playing"
                        and was != "playing"):
                    logger.info("bluetooth: playing again on %s (acquisition)", player_path)
                    on_acquire()
            if "Shuffle" in changed:
                self._last_shuffle = changed["Shuffle"]
            if "Repeat" in changed:
                self._last_repeat = changed["Repeat"]
            if {"Track", "Position", "Status", "Shuffle", "Repeat"} & changed.keys():
                self._report_metadata()

        props.on_properties_changed(on_properties_changed)

    @staticmethod
    def _device_path_for_player(player_path: str) -> str:
        # BlueZ nests MediaPlayer1 and MediaTransport1 under their owning
        # Device1, e.g. /org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF/player0. The
        # Device1 path is the `dev_` segment and everything before it.
        #
        # **Not "strip the last segment"** (code review, 2026-10-12): a
        # transport lives under its remote endpoint whenever BlueZ knows it -
        # `dev_XX/sep1/fd0` - and stripping one segment gave `dev_XX/sep1`,
        # which is no Device1. A transport appearing after the player (the
        # stream reopened after a call, a codec renegotiated) stored that, so
        # the phone leaving never relinquished and a takeover could not
        # disconnect it. Anything not shaped like a device path is stripped
        # by one segment, as before.
        match = _DEVICE_PATH.match(player_path)
        return match.group(0) if match else player_path.rsplit("/", 1)[0]

    async def play(self) -> bool:
        return await self._player_call("Play")

    async def pause(self) -> bool:
        return await self._player_call("Pause")

    async def next(self) -> bool:
        return await self._player_call("Next")

    async def previous(self) -> bool:
        return await self._player_call("Previous")

    async def shuffle(self, on: bool) -> bool:
        return await self._player_set("Shuffle", "alltracks" if on else "off")

    async def repeat(self, mode: str) -> bool:
        return await self._player_set("Repeat", REPEAT_TO_BLUEZ[mode])

    async def _player_set(self, prop: str, value: str) -> bool:
        """A writable MediaPlayer1 property. The phone's app decides whether
        it honours it; the result comes back as PropertiesChanged."""
        if self._bus is None or self._player_path is None:
            logger.warning("bluetooth: set %s with no known media player", prop)
            return False
        try:
            introspection = await self._bus.introspect(BLUEZ_SERVICE, self._player_path)
            props = self._bus.get_proxy_object(
                BLUEZ_SERVICE, self._player_path, introspection
            ).get_interface(PROPERTIES_IFACE)
            await props.call_set(MEDIA_PLAYER_IFACE, prop, Variant("s", value))
        except Exception as exc:  # noqa: BLE001 - a phone refusing is not our crash
            logger.warning("bluetooth: MediaPlayer1.%s = %s failed: %s", prop, value, exc)
            return False
        logger.info("bluetooth: MediaPlayer1.%s = %s on request", prop, value)
        return True

    async def _player_call(self, method: str) -> bool:
        """ADR-0037: an AVRCP command to the phone. The result comes back
        as MediaPlayer1's own PropertiesChanged; a phone may report it late
        (Previous, about 4 s - Finding 028)."""
        if self._bus is None or self._player_path is None:
            logger.warning("bluetooth: %s with no known media player", method)
            return False
        try:
            introspection = await self._bus.introspect(BLUEZ_SERVICE, self._player_path)
            player = self._bus.get_proxy_object(
                BLUEZ_SERVICE, self._player_path, introspection
            ).get_interface(MEDIA_PLAYER_IFACE)
            await getattr(player, f"call_{method.lower()}")()
        except Exception as exc:  # noqa: BLE001 - a phone refusing is not our crash
            logger.warning("bluetooth: MediaPlayer1.%s() failed: %s", method, exc)
            return False
        logger.info("bluetooth: MediaPlayer1.%s() on request", method)
        return True

    async def release(self) -> bool:
        if self._bus is None or self._connected_device_path is None:
            logger.warning("bluetooth: release() called with no known connected device")
            return False
        try:
            introspection = await self._bus.introspect(
                BLUEZ_SERVICE, self._connected_device_path
            )
            device = self._bus.get_proxy_object(
                BLUEZ_SERVICE, self._connected_device_path, introspection
            ).get_interface(DEVICE_IFACE)
            await device.call_disconnect()
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("bluetooth: Device1.Disconnect() failed: %s", exc)
            return False

    async def signal_stop(self, force: bool) -> None:
        kill_unit(UNIT_NAME, force=force)
