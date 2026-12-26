# SPDX-License-Identifier: GPL-3.0-or-later
"""The normalised playback model (Phase 3 criterion 1, DEVELOPMENT.md:346).

ADR-0014's seven skin fields (title, artist, album, artwork, sample rate,
remaining time, source type) plus position and duration - the minimum every
renderer adapter supplies, with absent fields left blank rather than the
screen blanked (ADR-0014's "blank that region, never the screen").

**Availability, George's decision 2026-09-12:** "backend reachable" - not
whether a renderer has a live session. LMS's CometD/JSON-RPC connection
being up, go-librespot's API responding, BlueZ being reachable with the
adapter powered - regardless of whether anything is actually playing on
that renderer right now. This is deliberately the minimum the UI needs:
only LMS ever gets an "activate" control from our own UI (Phase 4), and
`available` is what gates/explains that one control. Spotify and Bluetooth
are always taken over passively (a phone connects), so their availability
only ever feeds a status line, not a button - richer session-awareness
("is a phone actually connected right now") was explicitly deferred, not
built ahead of a criterion that would use it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from gexis_core.adapters.base import TRANSPORT_COMMANDS, Capabilities


@dataclass(frozen=True)
class TrackMetadata:
    """One renderer's current-track metadata. All fields default to blank
    (None) - a renderer that cannot supply one (Bluetooth's artwork and
    sample rate, ADR-0014) simply omits it, and JSON serialisation turns
    that into `null` for the UI to blank, never into a placeholder value.
    """

    #: **What the renderer calls this track**, when it calls it anything.
    #: Only the queue needs it: its rows are identified by where they sit,
    #: and a position is not an identity - removing one track hands every
    #: row below it a different track, which is a rewrite of the whole list
    #: rather than the removal of one row (ADR-0064). LMS supplies its own
    #: track id per queue row; the others have no queue at all.
    track_id: str | None = None
    title: str | None = None
    artist: str | None = None
    album: str | None = None
    #: The album's release year, as the library reports it. LMS carries one
    #: per track (songinfo tag `y`) and it is the library's own answer, so it
    #: is preferred over enrichment's `released` - which describes the
    #: *release* a lookup matched and can differ: a 1996 track on a 2025
    #: compilation reports 2025 there and 1996 here. Spotify and Bluetooth
    #: publish nothing, so the panel falls back to enrichment for those.
    year: str | None = None
    artwork: str | None = None
    #: **The same cover at the size the small places draw it** (ADR-0070).
    #: `artwork` is 500px because now playing's well is 500; the mini strip
    #: and the release tab draw 64, and were decoding a quarter of a million
    #: pixels to fill four thousand - on every screen, on every track. A
    #: renderer that has only one size leaves this None and they fall back.
    artwork_small: str | None = None
    sample_rate: int | None = None  # Hz
    #: Bits per sample, where the source says (LMS's `samplesize`: lossless
    #: and AAC files, not MP3). Shown only on the visualiser (ADR-0036 as
    #: amended 2026-10-02).
    bit_depth: int | None = None
    position: float | None = None  # seconds
    duration: float | None = None  # seconds
    source_type: str | None = None  # renderer_id of whoever supplied this
    #: playing / paused / stopped, normalised across the three renderers'
    #: very different vocabularies (LMS's `mode`, go-librespot's event
    #: names, BlueZ's `MediaPlayer1.Status`). Phase 4 criterion 3 needs a
    #: paused state to be visibly distinguishable; nothing published it
    #: before 4a.
    #:
    #: It lives on this object rather than beside it because every
    #: adapter reports it in the same event that carries the track fields
    #: - one callback, one dedup, one publish path - and because moOde's
    #: own flat metadata record does the same (`state=` alongside
    #: `artist=`), which metadata_file.py already mirrors.
    transport: str | None = None
    #: Codec name for renderers whose sample rate would be misleading -
    #: Bluetooth only, today. ADR-0019: "the decode rate is the codec's,
    #: not the source's. '44.1 kHz' beside a lossy stream is true and
    #: misleading at once." Published *beside* `sample_rate` rather than
    #: shoved into it: which one a screen shows is a presentation
    #: decision (Phase 4 criterion 3 puts the codec in the sample-rate
    #: field's place for Bluetooth), not a reason to make one field hold
    #: two types.
    codec: str | None = None
    #: Declared transport commands that cannot work right now (ADR-0037 §2's
    #: "can now" layer): LMS's next and previous on a one-item playlist,
    #: which only restart the stream (Finding 028). Not published inside
    #: `metadata`; `PlaybackState.controls` turns it into what is available.
    unavailable: frozenset[str] = frozenset()
    #: The renderer's own shuffle and repeat, for a renderer that declares
    #: them (ADR-0037): shuffle on/off, repeat "off" / "all" / "one". None
    #: for a renderer with no such thing. Published under `controls`.
    shuffle: bool | None = None
    repeat: str | None = None
    #: **A picture for when no cover is found** (ADR-0180 item 4): a radio
    #: station's logo. Not the renderer's own cover - which would stop the
    #: lookup (ADR-0081) - so the state applies it only where neither the
    #: renderer nor the lookup has one. Not published on its own.
    fallback_artwork: str | None = None
    #: **The file's type as LMS names it** (its tag `o`: "flc", "mp3",
    #: "dsf"...), for the visualiser's format badge only (ADR-0195 C16).
    #: Not published in the state.
    file_type: str | None = None

    @property
    def remaining_time(self) -> float | None:
        if self.position is None or self.duration is None:
            return None
        return max(self.duration - self.position, 0.0)

    def to_json(self) -> dict:
        return {
            "track_id": self.track_id,
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "year": self.year,
            "artwork": self.artwork,
            "artwork_small": self.artwork_small,
            "sample_rate": self.sample_rate,
            "bit_depth": self.bit_depth,
            "codec": self.codec,
            "remaining_time": self.remaining_time,
            "source_type": self.source_type,
            "position": self.position,
            "duration": self.duration,
            "transport": self.transport,
        }

    @classmethod
    def from_json(cls, data: dict, *, unavailable=frozenset(), shuffle=None, repeat=None) -> "TrackMetadata":
        """**Another player's track, as its `/state` publishes it** (ADR-0166
        D5). `remaining_time` is computed, and what cannot be done now
        arrives as `controls`, so the caller gives it."""
        def num(key):
            value = data.get(key)
            return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None
        def text(key):
            value = data.get(key)
            return value if isinstance(value, str) else None
        rate, bits = num("sample_rate"), num("bit_depth")
        return cls(track_id=text("track_id"), title=text("title"), artist=text("artist"),
                   album=text("album"), year=text("year"), artwork=text("artwork"),
                   artwork_small=text("artwork_small"),
                   sample_rate=int(rate) if rate is not None else None,
                   bit_depth=int(bits) if bits is not None else None,
                   position=num("position"), duration=num("duration"),
                   source_type=text("source_type"), transport=text("transport"), codec=text("codec"),
                   unavailable=frozenset(unavailable), shuffle=shuffle, repeat=repeat)


#: The blank metadata published when nobody holds the device (ADR-0027) -
#: every field None, matching ADR-0014's "blank the region" rule rather than
#: leaving the last active renderer's stale metadata on screen.
BLANK_METADATA = TrackMetadata()

@dataclass(frozen=True)
class Handoff:
    """A takeover in flight (Phase 4 criterion 4).

    The *pair* is the point, not just "something is happening": whether the
    UI shows a transition state at all is decided per pair on measured
    evidence (ADR-0010's "Handoff transition screen"), so the screen cannot
    make that decision without knowing which two renderers are involved.
    """

    from_renderer: str
    to_renderer: str

    def to_json(self) -> dict:
        return {"from": self.from_renderer, "to": self.to_renderer}


@dataclass(frozen=True)
class VolumeState:
    """The shared hardware mixer's level (Phase 4 criterion 8, ADR-0034).

    `percent` is the panel slider's position over -45..0dB, which is what a
    screen shows; `raw` and `db` are the hardware's own units.
    """

    raw: int
    db: float
    percent: int
    muted: bool = False

    def to_json(self) -> dict:
        return {"percent": self.percent, "raw": self.raw, "db": self.db, "muted": self.muted}


@dataclass(frozen=True)
class Queue:
    """What the active renderer has queued up, for the queue rail on now
    playing (ADR-0038 §1, design/data-contract.md).

    LMS only: the other two renderers hand us a stream and have no queue
    (`design/README.md`'s source table). `name`/`id` are the playlist it was
    loaded from, when it was - LMS reports them until the queue is changed,
    and `modified` says it has been (Finding 029 §7), which is what lets the
    rail say "from this playlist" honestly.
    """

    items: tuple[TrackMetadata, ...] = ()
    #: Which of `items` is playing.
    index: int = 0
    name: str | None = None
    id: int | None = None
    modified: bool = False

    def to_json(self) -> dict:
        return {
            "items": [item.to_json() for item in self.items],
            "index": self.index,
            "name": self.name,
            "id": self.id,
            "modified": self.modified,
        }

    @classmethod
    def from_json(cls, data: dict) -> "Queue":
        items = tuple(TrackMetadata.from_json(i) for i in data.get("items") or () if isinstance(i, dict))
        return cls(items=items, index=int(data.get("index") or 0), name=data.get("name"),
                   id=data.get("id"), modified=bool(data.get("modified")))


@dataclass(frozen=True)
class PlaybackState:
    """The whole payload published over the state WebSocket."""

    #: The renderer currently holding the device, or None - a routine state
    #: since ADR-0027 removed the permanent base slot, not an error.
    active: str | None
    #: renderer_id -> reachable, independent of `active` (see module
    #: docstring). Always has an entry for every known renderer.
    available: dict[str, bool] = field(default_factory=dict)
    #: The active renderer's metadata, or BLANK_METADATA when `active` is
    #: None - there is nothing to show, not something broken.
    metadata: TrackMetadata = field(default_factory=lambda: BLANK_METADATA)
    #: renderer_id -> its declared contract (Phase 3 criterion 2,
    #: ADR-0013). Static for the process lifetime - included in every
    #: broadcast anyway (cheap, unchanging) rather than split into a
    #: separate one-off message, so a client never has to remember state
    #: from two different message shapes to render anything.
    capabilities: dict[str, Capabilities] = field(default_factory=dict)
    #: A takeover in flight, or None. Criterion 4's transition state.
    handoff: Handoff | None = None
    #: The shared hardware mixer's level, or None before it has been read
    #: once (a real startup window, not an error).
    volume: VolumeState | None = None
    #: **ADR-0086.** One entry per installed source: id, name, kind, accent,
    #: status line and mark URL. Static for the process, like `capabilities`,
    #: and the reason the panel can draw a renderer it has never heard of.
    sources: tuple[dict, ...] = ()
    #: Bumped on every settings write (ADR-0035); a client refetches
    #: `GET /settings` when it moves.
    settings_revision: int = 0
    #: Bumped when the library's *pictures* change under the panel -
    #: today only when ADR-0059's sweep finishes. Separate from
    #: `settings_revision` because that one fires on every write, and the
    #: panel's answer to this is to throw away every artist photo it holds
    #: and ask again.
    pictures_revision: int = 0
    #: Bumped when Lyrion's library changed under the panel - a scan
    #: settled, or the one-list setting moved (ADR-0191 C9): ids the panel
    #: holds may mean other albums now, or none.
    library_revision: int = 0
    #: **Bumped when another player said its group changed** and this one
    #: has asked the others again (George, 2026-11-14): a list of players
    #: open on a screen reads `/players` again.
    players_revision: int = 0
    #: The active renderer's queue, or None where it has no such thing.
    queue: Queue | None = None
    #: **ADR-0046: `True` when the device is not attenuating at all.**
    #:
    #: Published rather than inferred, and that is the point of it: a
    #: renderer that has simply not reported its level yet looks exactly
    #: like fixed output from the outside, so `volume is None` cannot
    #: stand in for this. The panel drew a *disabled* slider for both
    #: cases, which the design named as the one outcome to avoid -
    #: "indistinguishable from a bug".
    fixed_output: bool = False
    #: **ADR-0165: muted with Fixed volume** - `None` where there is no such
    #: mute (Variable, or Fixed on an output with no control of its own to
    #: silence), else whether it is muted. `volume` stays absent in Fixed.
    fixed_mute: bool | None = None
    #: **ADR-0055 §6: whether the visualiser can have levels at all.**
    #:
    #: False on an output whose chain carries no meter - only HDMI on Fixed
    #: volume (ADR-0055 §6 as amended), where ALSA's `type meter` and the
    #: peppyalsa scope come apart over a conversion layer. Published for the
    #: same reason `fixed_output` is: the panel cannot tell "no levels yet"
    #: from "no levels ever", and a visualisation button that opens a dead
    #: screen is the shape ADR-0046 spent a record arguing against.
    meters: bool = True
    #: A Bluetooth pairing request waiting for an answer, or None
    #: (ADR-0045). Published here rather than on a channel of its own
    #: because the panel already subscribes to this and a request has to
    #: reach it within the agent's thirty seconds - and because the frame
    #: is dismissed by this going away, not by the panel's own countdown
    #: reaching zero.
    pairing: dict | None = None
    #: **ADR-0100 as amended: downloads a plugin makes when switched on**, by
    #: component name - phase, bytes of total, attempt, error. Published so
    #: the user is told what is happening while it happens.
    components: dict = field(default_factory=dict)
    #: **ADR-0101: what the panel shows, for the phone's mini player.**
    #: `visualiser` and `idle` say whether each is up; `idle_request` is the
    #: last ask from a phone - `{"show": bool, "seq": int}` - which the panel
    #: applies once per `seq`, so a panel that connects late still gets it.
    #: **As amended 2026-10-05**: `lyrics` - whether the panel's Now Playing
    #: shows its lyrics - and `view_request`, a phone's ask for Home, Now
    #: playing, Lyrics or Track (`{"to", "seq", "at"}`), applied the same way.
    #: **As amended 2026-10-06**: `now` - whether Now Playing is what the
    #: panel shows - so the phone's Now playing is a toggle; `minimise` joins
    #: the asks (ADR-0122).
    panel: dict = field(default_factory=lambda: {"visualiser": False, "idle": False, "idle_request": None,
                                                 "lyrics": False, "now": False, "view_request": None,
                                                 "standby": False})
    #: **ADR-0104: first-boot setup and the setup network**, as
    #: `SetupNetwork.public_status` - never the password, which the panel
    #: reads from `/setup/status` over loopback. None until it has decided.
    setup: dict | None = None
    #: **ADR-0110: an update the user can see** - the installed release, what
    #: the updater is doing (state, steps, the download's share), and
    #: `active` while an install runs, which locks the panel. Read from the
    #: updater's status file, so it survives the core's own restart.
    update: dict | None = None
    #: **ADR-0109: Keep this screen?** - the model now in use, the one it
    #: goes back to, whether it is untested or only a rotation, and when the
    #: countdown ends (epoch seconds; None until the panel has drawn).
    screen_confirm: dict | None = None
    #: ADR-0109, amended 2026-10-03: a different screen attached at start.
    screen_new: dict | None = None
    #: ADR-0126: the hardware report's screen check - the test pattern on the
    #: panel, asked for from a phone, and what the four corner taps measured.
    screen_check: dict | None = None
    #: ADR-0128: the first start after setup, until the downloads it chose
    #: have finished - `phase` and each item's state - or None.
    settling: dict | None = None
    #: ADR-0149: first use's part 2 - `pending` while a new player is owed it
    #: (the phone opens on it, the panel shows a code to it), else None.
    personalise: str | None = None
    #: ADR-0132: a factory reset was confirmed; the device restarts into it.
    resetting: bool = False
    #: ADR-0162: the equaliser for the output in use, as `eq_control.snapshot`
    #: gives it; None with no output.
    equaliser: dict | None = None
    #: ADR-0175: room correction for the output in use, as
    #: `room_control.summary` gives it - its switches, the last measurement's
    #: date and a run in progress; the curves are on `/room-correction`.
    room: dict | None = None
    #: **ADR-0166: the group this player is in**, as `group.view` gives it -
    #: the members with their levels, the leader, what plays - or None.
    group: dict | None = None
    #: **ADR-0180: internet radio** - the station, and whether it is
    #: connecting, playing, reconnecting, stopped or not answering - or None
    #: before a station has been played.
    radio: dict | None = None
    #: **ADR-0201: the playing track's waveform is ready** - `{"key": ...}`,
    #: its values at `GET /waveform` - or None.
    waveform: dict | None = None
    #: How many seconds ago `metadata.position` was so, while it plays: it is
    #: told only when something changes, and a page may open long after.
    position_age: float | None = None

    @property
    def controls(self) -> dict | None:
        """ADR-0037 §2: the active renderer's transport commands that would
        work now - declared, minus what it reports unavailable. None when
        nobody is active."""
        if self.active is None or self.active not in self.capabilities:
            return None
        declared = self.capabilities[self.active].controls & TRANSPORT_COMMANDS
        unavailable = set(self.metadata.unavailable)
        # ADR-0164 C2: a seek needs somewhere to go - a known duration.
        if not self.metadata.duration or self.metadata.duration <= 0:
            unavailable.add("seek")
        return {
            "available": sorted(declared - unavailable),
            "shuffle": self.metadata.shuffle if "shuffle" in declared else None,
            "repeat": self.metadata.repeat if "repeat" in declared else None,
        }

    def __post_init__(self) -> None:
        # Defensive copy: a caller mutating the dict it passed in must not
        # silently mutate an already-published state. `object.__setattr__`
        # is needed because the dataclass is frozen.
        object.__setattr__(self, "available", dict(self.available))
        object.__setattr__(self, "capabilities", dict(self.capabilities))

    def to_json(self) -> dict:
        return {
            "active": self.active,
            "available": dict(self.available),
            "metadata": self.metadata.to_json(),
            "capabilities": {rid: cap.to_json() for rid, cap in self.capabilities.items()},
            "handoff": self.handoff.to_json() if self.handoff else None,
            "volume": self.volume.to_json() if self.volume else None,
            "fixed_output": self.fixed_output,
            "fixed_mute": self.fixed_mute,
            "meters": self.meters,
            "sources": [dict(s) for s in self.sources],
            "settings_revision": self.settings_revision,
            "pictures_revision": self.pictures_revision,
            "library_revision": self.library_revision,
            "players_revision": self.players_revision,
            "controls": self.controls,
            "queue": self.queue.to_json() if self.queue else None,
            "pairing": self.pairing,
            "components": dict(self.components),
            "panel": dict(self.panel),
            "setup": dict(self.setup) if self.setup else None,
            "update": dict(self.update) if self.update else None,
            "screen_confirm": dict(self.screen_confirm) if self.screen_confirm else None,
            "screen_new": dict(self.screen_new) if self.screen_new else None,
            "screen_check": dict(self.screen_check) if self.screen_check else None,
            "settling": dict(self.settling) if self.settling else None,
            "personalise": self.personalise,
            "resetting": self.resetting,
            "equaliser": dict(self.equaliser) if self.equaliser else None,
            "room": dict(self.room) if self.room else None,
            "group": dict(self.group) if self.group else None,
            "radio": dict(self.radio) if self.radio else None,
            "waveform": dict(self.waveform) if self.waveform else None,
            "position_age": self.position_age,
        }
