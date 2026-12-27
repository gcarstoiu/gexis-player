# SPDX-License-Identifier: GPL-3.0-or-later
"""Owns the current PlaybackState (model.py) and notifies subscribers -
the WebSocket server, wsserver.py - whenever it changes.

Pure aggregation, no I/O of its own: the supervisor reports `active`
changes, each adapter reports its own availability and metadata, and this
module's only job is combining those into one coherent snapshot and firing
subscribers exactly when that snapshot actually changes - not on every
adapter event, so a metadata push from a renderer that is not currently
active does not spam a broadcast nobody's screen would show.
"""
from __future__ import annotations

import logging
import time
from dataclasses import replace
from typing import Callable, Mapping

from gexis_core.adapters.base import Capabilities
from gexis_core.model import (
    BLANK_METADATA,
    Handoff,
    PlaybackState,
    TrackMetadata,
    VolumeState,
)
from gexis_core.volume import raw_to_db, raw_to_slider_percent

logger = logging.getLogger("gexis_core.state")


class StateStore:
    def __init__(
        self,
        capabilities: Mapping[str, Capabilities],
        *,
        sources: tuple[dict, ...] = (),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """`capabilities` is the single source of truth for which
        renderers exist (Phase 3 criterion 2) - one dict, not a separate
        renderer-id list that could drift from it. Static for the process
        lifetime: every adapter declares the same contract regardless of
        configuration, so this is captured once here rather than re-read
        per broadcast.
        """
        self._clock = clock
        self._capabilities = dict(capabilities)
        #: **ADR-0086.** How each source presents itself - name, accent,
        #: status line, mark - read from the manifests at startup. Beside
        #: `capabilities` because it is the same kind of thing: static for the
        #: process, and the panel cannot draw a source without it. The three
        #: built-ins are in here on the same footing as any plugin, which is
        #: the point: the generic path is the one exercised on every boot.
        self._sources = tuple(sources)
        self._available: dict[str, bool] = {rid: False for rid in capabilities}
        self._metadata: dict[str, TrackMetadata] = {}
        #: When each renderer's position was told (monotonic), and the
        #: leader's under None: `position_age` in `/state`.
        self._positions: dict[str | None, tuple[tuple, float]] = {}
        self._queues: dict[str, object] = {}
        self._active: str | None = None
        self._handoff: Handoff | None = None
        self._volume: VolumeState | None = None
        self._fixed_output = False
        self._fixed_mute: bool | None = None
        self._meters = True
        self._settings_revision = 0
        self._pictures_revision = 0
        self._library_revision = 0
        self._players_revision = 0
        self._pairing: dict | None = None
        self._components: dict = {}
        self._panel: dict = {"visualiser": False, "idle": False, "idle_request": None,
                             "lyrics": False, "now": False, "view_request": None,
                             "standby": False}
        self._setup: dict | None = None
        self._update: dict | None = None
        self._screen_confirm: dict | None = None
        self._screen_new: dict | None = None
        self._screen_check: dict | None = None
        self._settling: dict | None = None
        self._personalise: str | None = None
        self._resetting = False
        self._equaliser: dict | None = None
        self._room: dict | None = None
        #: ADR-0166: the group's view, and on a member the leader's playback
        #: (`set_mirror`).
        self._group: dict | None = None
        self._mirror: tuple | None = None
        #: ADR-0180: the radio's own state (`adapters/radio.RadioState`).
        self._radio: dict | None = None
        #: ADR-0180: whether a station is one of this player's favourites,
        #: for the leader's station shown here (`_led_radio`).
        self.is_favourite: Callable[[str], bool] | None = None
        #: **ADR-0081: the cover the daemon found for a renderer that sent
        #: none.** `renderer_id -> (track, url)`, applied in `state` below
        #: only where the renderer's own artwork is absent. Keyed on the
        #: track, not just the renderer: held per renderer and applied blind,
        #: a found cover would attach to the *next* Bluetooth track for as
        #: long as the next lookup took, and a wrong cover on screen is worse
        #: than none (ADR-0012).
        self._found_artwork: dict[str, tuple[tuple[str, str, str], str]] = {}
        #: ADR-0201: `(renderer, track, key)` of the waveform that is ready,
        #: published only while that track is what plays.
        self._waveform: tuple[str, tuple[str, str, str], str] | None = None
        self._subscribers: list[Callable[[PlaybackState], None]] = []
        #: Subscribers that raised at their last call, by id: logged once.
        self._failing: set[int] = set()

    def subscribe(self, callback: Callable[[PlaybackState], None]) -> None:
        """Registered once, by the WebSocket server - not per client. The
        server itself tracks connected clients and fans a single broadcast
        out to them; sending the current state to a newly-connected client
        is the server's job (wsserver.py), not this store's.
        """
        self._subscribers.append(callback)

    @staticmethod
    def _track_of(metadata: TrackMetadata) -> tuple[str, str, str]:
        """What `_found_artwork` is keyed on - enough to say "this is still
        the same track" and nothing that ticks while it plays."""
        return (metadata.artist or "", metadata.album or "", metadata.title or "")

    def _position_told(self, whose: str | None, metadata: TrackMetadata, age: float = 0.0) -> None:
        """A position counts from when it was told: the same one sent again
        with a cover added keeps its time."""
        told = (self._track_of(metadata), metadata.duration, metadata.position, metadata.transport)
        if whose not in self._positions or self._positions[whose][0] != told:
            self._positions[whose] = (told, self._clock() - age)

    def _position_age(self, whose: str | None, metadata: TrackMetadata) -> float | None:
        if metadata.position is None or metadata.transport != "playing" or whose not in self._positions:
            return None
        return round(max(0.0, self._clock() - self._positions[whose][1]), 3)

    @property
    def state(self) -> PlaybackState:
        own = self.own()
        if self._active is None and self._mirror is not None:
            return self._mirrored(own)
        return own

    def own(self) -> PlaybackState:
        """This player's own state, with nothing mirrored (ADR-0166 D5)."""
        metadata = self._metadata.get(self._active, BLANK_METADATA) if self._active else BLANK_METADATA
        # ADR-0081. The renderer's own cover always wins; this fills the hole
        # where there is one, and only for the track it was found for.
        if self._active and metadata.artwork is None:
            found = self._found_artwork.get(self._active)
            if found is not None and found[0] == self._track_of(metadata):
                metadata = replace(metadata, artwork=found[1])
            elif metadata.fallback_artwork:
                # ADR-0180 item 4: a station's logo, where no cover is found.
                metadata = replace(metadata, artwork=metadata.fallback_artwork)
        waveform = None
        if self._waveform is not None and self._waveform[:2] == (self._active, self._track_of(metadata)):
            waveform = {"key": self._waveform[2]}
        return PlaybackState(
            active=self._active,
            queue=self._queues.get(self._active) if self._active else None,
            available=dict(self._available),
            metadata=metadata,
            capabilities=dict(self._capabilities),
            handoff=self._handoff,
            volume=self._volume,
            fixed_output=self._fixed_output,
            fixed_mute=self._fixed_mute,
            meters=self._meters,
            sources=self._sources,
            settings_revision=self._settings_revision,
            pictures_revision=self._pictures_revision,
            library_revision=self._library_revision,
            players_revision=self._players_revision,
            pairing=self._pairing,
            components=dict(self._components),
            panel=dict(self._panel),
            setup=dict(self._setup) if self._setup else None,
            update=dict(self._update) if self._update else None,
            screen_confirm=dict(self._screen_confirm) if self._screen_confirm else None,
            screen_new=dict(self._screen_new) if self._screen_new else None,
            screen_check=dict(self._screen_check) if self._screen_check else None,
            settling=dict(self._settling) if self._settling else None,
            personalise=self._personalise,
            resetting=self._resetting,
            equaliser=self._equaliser,
            room=self._room,
            group=self._group,
            radio=self._radio,
            waveform=waveform,
            position_age=self._position_age(self._active, metadata) if self._active else None,
        )

    def _mirrored(self, own: PlaybackState) -> PlaybackState:
        """**The group's Now Playing on a member** (ADR-0166 D5): nothing of
        this player's own plays, and the leader's playback is published as
        if it were - its source, track, controls and queue, and a station's
        state."""
        active, metadata, capabilities, source, queue, radio, waveform = self._mirror
        mine = replace(own, active=active, metadata=metadata, queue=queue, waveform=waveform,
                       position_age=self._position_age(None, metadata),
                       capabilities={**self._capabilities, active: capabilities})
        if source and not any(s.get("id") == active for s in self._sources):
            mine = replace(mine, sources=(*self._sources, dict(source)))
        if radio is not None:
            mine = replace(mine, radio=self._led_radio(radio))
        return mine

    def _led_radio(self, radio: dict) -> dict:
        """**The leader's station as this player shows it** (ADR-0180): the
        favourites on this player's screens are its own, so whether the
        station is one, and the list's revision, are this player's."""
        led = {**radio, "favourites": (self._radio or {}).get("favourites")}
        station = radio.get("station")
        if isinstance(station, dict):
            led["station"] = {**station, "favourite": bool(self.is_favourite and self.is_favourite(station.get("id")))}
        return led

    def set_mirror(self, mirror: tuple | None, position_age: float = 0.0) -> None:
        """ADR-0166 D5: `(active, metadata, capabilities, source, queue,
        radio, waveform)` of the leader's playback, shown while this player has nothing of its
        own active; None to show this player's own again. `position_age`: how
        old the leader said its position was."""
        if mirror == self._mirror:
            return
        if mirror is not None:
            self._position_told(None, mirror[1], position_age)
        self._mirror = mirror
        if self._active is None:
            self._notify()

    @property
    def mirrored(self) -> bool:
        """Whether the leader's playback is what is published now."""
        return self._active is None and self._mirror is not None

    def set_group(self, group: dict | None) -> None:
        """ADR-0166: the group's view changed."""
        if group == self._group:
            return
        self._group = group
        self._notify()

    def set_active(self, renderer_id: str | None) -> None:
        """Called by the supervisor whenever its own `active` changes
        (arbitration.py's `acquire`/`relinquish`) - not derived by polling,
        so this reflects a takeover the moment it happens.
        """
        if renderer_id == self._active:
            return
        logger.debug("state: active %s -> %s", self._active or "nobody", renderer_id or "nobody")
        self._active = renderer_id
        self._notify()

    def add_renderer(self, renderer_id: str, capabilities) -> None:
        """**A renderer that arrived after this store was built** (ADR-0089).

        The three built-ins are passed in at construction and never move; a
        plugin renderer connects minutes later. Until it has a slot here the
        panel cannot draw it and `set_available` refuses it by name - which is
        how the first plugin written outside this repository failed, with
        `unknown renderer 'plexamp'`, after everything else about it worked.

        Idempotent, because a plugin that reconnects is the ordinary case and
        not an error. Its availability starts **false**: connecting says the
        plugin is running, not that its renderer is ready.
        """
        if renderer_id in self._capabilities:
            return
        self._capabilities[renderer_id] = capabilities
        self._available[renderer_id] = False
        logger.info("state: %s has a slot", renderer_id)
        self._notify()

    def drop_renderer(self, renderer_id: str) -> None:
        """Its plugin went away.

        **What it leaves behind is deliberate.** The slot goes, so the panel
        stops offering a source nothing is behind; the *source description* from
        the manifest stays, because a plugin that is installed and not running
        is still installed (ADR-0086), and that is what the manifest is for.
        """
        if self._capabilities.pop(renderer_id, None) is None:
            return
        self._available.pop(renderer_id, None)
        self._metadata.pop(renderer_id, None)
        self._positions.pop(renderer_id, None)
        self._queues.pop(renderer_id, None)
        logger.info("state: %s no longer has a slot", renderer_id)
        self._notify()

    def set_available(self, renderer_id: str, available: bool) -> None:
        if renderer_id not in self._available:
            raise ValueError(f"unknown renderer {renderer_id!r}")
        if self._available[renderer_id] == available:
            return
        logger.info("state: %s availability -> %s", renderer_id, available)
        self._available[renderer_id] = available
        self._notify()

    def set_queue(self, renderer_id: str, queue) -> None:
        """Recorded per renderer like metadata, and published only for
        whoever is active. Only LMS reports one (ADR-0038 §5)."""
        if self._queues.get(renderer_id) == queue:
            return
        self._queues[renderer_id] = queue
        if renderer_id == self._active:
            self._notify()

    def set_found_artwork(self, renderer_id: str, metadata: TrackMetadata, url: str | None) -> None:
        """**A cover found for a track the renderer sent none for**
        (ADR-0081). Remembered against that track, so it cannot outlive it.

        `None` forgets, which is what a lookup that found nothing says: it
        stops a previous track's cover from applying if the metadata ever
        folds back to it.
        """
        if renderer_id not in self._available:
            raise ValueError(f"unknown renderer {renderer_id!r}")
        track = self._track_of(metadata)
        was = self._found_artwork.get(renderer_id)
        if url is None:
            if was is None:
                return
            del self._found_artwork[renderer_id]
        else:
            if was == (track, url):
                return
            self._found_artwork[renderer_id] = (track, url)
        logger.info(
            "state: %s cover for %s - %s",
            "found a" if url else "forgot the",
            track[2] or "nothing playing",
            url or "",
        )
        if renderer_id == self._active:
            self._notify()

    def set_waveform(self, renderer_id: str, metadata: TrackMetadata, key: str | None) -> None:
        """ADR-0201: the waveform of `metadata`'s track is ready, under
        `key`; None that there is none."""
        ready = (renderer_id, self._track_of(metadata), key) if key else None
        if ready == self._waveform:
            return
        self._waveform = ready
        if renderer_id == self._active:
            self._notify()

    def set_metadata(self, renderer_id: str, metadata: TrackMetadata) -> None:
        """Recorded for every renderer regardless of whether it is active -
        so that becoming active immediately has metadata to show rather
        than a blank screen for however long the first push takes - but
        only broadcast when it belongs to whoever is currently active and
        actually differs from what was last published. The equality check
        matters on its own merits (any adapter re-reporting identical data
        would otherwise spam a broadcast for nothing), but it does not
        replace fixing a renderer's own over-reporting at the source: LMS's
        `time` field ticks every second during playback, so even with this
        check a currently-playing LMS session still broadcasts on every
        genuine CometD push - see adapters/lms.py's `subscribe:0` comment
        for why those pushes are change-driven, not a fixed heartbeat.
        """
        if self._metadata.get(renderer_id) == metadata:
            return
        self._metadata[renderer_id] = metadata
        self._position_told(renderer_id, metadata)
        if renderer_id == self._active:
            self._notify()

    def set_handoff(self, from_renderer: str | None, to_renderer: str | None) -> None:
        """Called by the supervisor at both edges of a takeover (Phase 4
        criterion 4) - the pair when one starts, `(None, None)` when it
        finishes. Only a takeover *from* someone has a pair to report: a
        cold acquisition with nobody holding the device is not a handoff
        and publishes nothing.
        """
        handoff = (
            Handoff(from_renderer=from_renderer, to_renderer=to_renderer)
            if from_renderer is not None and to_renderer is not None
            else None
        )
        if handoff == self._handoff:
            return
        logger.info(
            "state: handoff %s",
            f"{handoff.from_renderer} -> {handoff.to_renderer}" if handoff else "finished",
        )
        self._handoff = handoff
        self._notify()

    def set_volume_raw(
        self, raw: int, *, muted: bool = False, percent: int | None = None
    ) -> None:
        """The shared hardware mixer moved (Phase 4 criterion 8). Takes the
        raw 0-240 value - the only unit the hardware actually has - and
        derives dB and slider percent (ADR-0034) here, so no caller has to
        know either scale to report a level.

        **`percent` overrides the derivation** (ADR-0053). While a renderer
        holds the device the number shown is *its* number, not one derived
        from the DAC: measured, LMS at 25 puts the DAC at -30 dB, which
        derives as 33, and George asked for 25 because 25 is what every
        other control showing that player says. `raw` and `db` stay the
        hardware's own throughout - they are facts about the DAC, and the
        drawer's dB readout is not a renderer's opinion.
        """
        if self._fixed_output:
            # ADR-0046: nothing is attenuating, so there is no level to
            # publish. Swallowed here rather than at every caller, because
            # the mirrors and the monitor all still run.
            return
        volume = VolumeState(
            raw=raw,
            db=raw_to_db(raw),
            percent=raw_to_slider_percent(raw) if percent is None else percent,
            muted=muted,
        )
        if volume == self._volume:
            return
        self._volume = volume
        self._notify()

    def set_fixed_output(self, fixed: bool) -> None:
        """ADR-0046. **The level is cleared with it**: in fixed mode there
        is no level to show, and leaving the last one published would have
        the panel hiding a slider while the mini strip still knew a
        number."""
        if fixed == self._fixed_output:
            return
        logger.info("state: output is %s", "fixed" if fixed else "variable")
        self._fixed_output = fixed
        if fixed:
            self._volume = None
        self._notify()

    def set_fixed_mute(self, muted: bool | None) -> None:
        """ADR-0165: mute with Fixed volume - `None` where there is none."""
        if muted == self._fixed_mute:
            return
        self._fixed_mute = muted
        self._notify()

    def set_meters(self, available: bool) -> None:
        """ADR-0055 §6: whether this output's chain can feed the
        visualiser."""
        if available == self._meters:
            return
        logger.info("state: visualiser levels %s", "available" if available else "unavailable")
        self._meters = available
        self._notify()

    def set_pairing(self, pairing: dict | None) -> None:
        """A Bluetooth pairing request, or None once it is answered or gone
        (ADR-0045). **Published the moment the agent asks**: the agent is
        holding BlueZ's handshake open while this travels, and the panel has
        the agent's whole window to be told, not a share of it."""
        # **A dict, not the agent's own object.** This goes straight into
        # `json.dumps` in the broadcast, where a dataclass raises and takes
        # every other state update with it until the request closes.
        if pairing is not None and not isinstance(pairing, dict):
            raise TypeError(f"pairing must be a dict, got {type(pairing).__name__}")
        if pairing == self._pairing:
            return
        self._pairing = pairing
        self._notify()

    def set_components(self, components: dict) -> None:
        """ADR-0100 as amended: what each download is doing. Published on a
        change only - the watcher reads twice a second while one is busy."""
        if components == self._components:
            return
        self._components = dict(components)
        self._notify()

    def set_setup(self, setup: dict | None) -> None:
        """ADR-0104: the setup network's public status, on a change only."""
        if setup is not None and "password" in setup and setup["password"] is not None:
            raise ValueError("the setup password is never broadcast (ADR-0104 §5)")
        if setup == self._setup:
            return
        self._setup = dict(setup) if setup is not None else None
        self._notify()

    def set_panel(self, **changes) -> None:
        """ADR-0101: what the panel shows (`visualiser`, `idle`) and the last
        idle request from a phone. Published on a change only."""
        panel = {**self._panel, **changes}
        if panel == self._panel:
            return
        self._panel = panel
        self._notify()

    def request_idle(self, show: bool) -> None:
        """ADR-0101: a phone asks the panel to show or hide its idle screen.
        Numbered, so the same ask twice is two asks."""
        seq = ((self._panel.get("idle_request") or {}).get("seq") or 0) + 1
        # `at` so a panel that reloads later does not act on an old ask.
        self.set_panel(idle_request={"show": bool(show), "seq": seq, "at": time.time()})

    def request_view(self, to: str) -> None:
        """ADR-0101 as amended 2026-10-05: a phone asks the panel for Home,
        Now playing, or Now playing on its Lyrics or Track tab. Numbered, as
        the idle ask is."""
        seq = ((self._panel.get("view_request") or {}).get("seq") or 0) + 1
        self.set_panel(view_request={"to": to, "seq": seq, "at": time.time()})

    def set_update(self, update: dict | None) -> None:
        """ADR-0110: what the updater is doing, on a change only."""
        if update == self._update:
            return
        self._update = dict(update) if update is not None else None
        self._notify()

    def set_screen_confirm(self, confirm: dict | None) -> None:
        """ADR-0109 decision 5: the question the panel shows, on a change only."""
        if confirm == self._screen_confirm:
            return
        self._screen_confirm = dict(confirm) if confirm is not None else None
        self._notify()

    def set_screen_new(self, question: dict | None) -> None:
        """ADR-0109, amended 2026-10-03: a different screen at start."""
        if question == self._screen_new:
            return
        self._screen_new = dict(question) if question is not None else None
        self._notify()

    def set_screen_check(self, check: dict | None) -> None:
        """ADR-0126: the test pattern on the panel, and its result."""
        if check == self._screen_check:
            return
        self._screen_check = dict(check) if check is not None else None
        self._notify()

    def set_settling(self, settling: dict | None) -> None:
        """ADR-0128: what the first start after setup is waiting for."""
        if settling == self._settling:
            return
        self._settling = dict(settling) if settling is not None else None
        self._notify()

    def set_personalise(self, value: str | None) -> None:
        """ADR-0149: `pending` while part 2 is owed, else None."""
        if value == self._personalise:
            return
        self._personalise = value
        self._notify()

    def set_resetting(self) -> None:
        """ADR-0132: a factory reset was confirmed and the device is about to
        restart. There is no way back from it, so no setter for False: the
        restart ends this state."""
        if self._resetting:
            return
        self._resetting = True
        self._notify()

    def set_equaliser(self, snapshot: dict | None) -> None:
        """ADR-0162: the equaliser changed - a band, a setting, the output in
        use, or DSD standing it aside."""
        if snapshot == self._equaliser:
            return
        self._equaliser = snapshot
        self._notify()

    def set_radio(self, radio: dict | None) -> None:
        """ADR-0180: the radio's station or state changed."""
        if radio == self._radio:
            return
        self._radio = radio
        self._notify()

    def set_room(self, summary: dict | None) -> None:
        """ADR-0175: room correction changed - switched, compared, measured,
        or a run's step."""
        if summary == self._room:
            return
        self._room = summary
        self._notify()

    @property
    def settings_revision(self) -> int:
        return self._settings_revision

    def bump_settings_revision(self) -> None:
        self._settings_revision += 1
        self._notify()

    def bump_players_revision(self) -> None:
        """The other players asked again after one said its group changed:
        a list open on a screen reads `/players` again."""
        self._players_revision += 1
        self._notify()

    def bump_pictures_revision(self) -> None:
        """The library's pictures changed under the panel.

        **Once per sweep, not once per artist.** The panel's answer is to
        drop every artist photo it is holding and ask again, which is right
        after a run and ruinous 917 times during one.
        """
        self._pictures_revision += 1
        self._notify()

    def bump_library_revision(self) -> None:
        """Lyrion's library changed under the panel: a scan settled on a new
        `lastscan`, or the one-list setting changed (ADR-0191 C9). The panel
        reads Home again and forgets what it holds by id."""
        self._library_revision += 1
        self._notify()

    def _notify(self) -> None:
        """**One subscriber failing stops none of the others** (the review of
        1.16.1): the moOde file's writer, first, raised on a title it could
        not encode, and no change reached the screens after it."""
        state = self.state
        for callback in self._subscribers:
            try:
                callback(state)
            except Exception:  # noqa: BLE001 - the others are still told
                if id(callback) not in self._failing:
                    self._failing.add(id(callback))
                    logger.exception("state: %s failed; the others were told",
                                     getattr(callback, "__qualname__", callback))
            else:
                self._failing.discard(id(callback))

