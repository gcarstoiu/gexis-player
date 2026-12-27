# SPDX-License-Identifier: GPL-3.0-or-later
"""**Multiroom on this player** (ADR-0166): what a group does here.

`group.Group` keeps the record and carries it between players; this puts it
in force, and answers the group's routes:

- **The chain** (D1): grouped, the renderers play into the group's loopback
  and the group's music comes back from the leader (`outputs.group_in_path`).
  Squeezelite keeps this player's own chain where every member uses one
  Lyrion server (`BUT_LYRION`, D2); elsewhere it plays into the loopback too
  (`ALL`, C3).
- **Snapcast** (D1): every member serves (`snapcast.Snapcast`), and plays
  from the leader - except while Lyrion plays here in Lyrion's own sync,
  when Squeezelite needs the card.
- **Lyrion's own sync** (D2, decision 10): the leader keeps Lyrion's sync as
  the group is; a sync made or undone in a Lyrion app groups or ungroups the
  players here too.
- **The leader moves with the source** (D4): a source started on a member
  makes it the leader; the old leader's own source stops (C1).
- **The group's Now Playing on a member** (D5): the leader's playback,
  mirrored into this player's state; its transport commands sent there.
- **The group volume** (D6): the *All* slider moves every Variable member the
  same share of its own way up or down; each member's own row is its own
  control.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Awaitable, Callable
from urllib.parse import urljoin

import aiohttp

from gexis_core import group as groups
from gexis_core import outputs
from gexis_core import waveform as waveforms
from gexis_core.adapters.base import TRANSPORT_COMMANDS, Capabilities
from gexis_core.group import Group, GroupError, Live, Member, Peers, Record, member_of
from gexis_core.model import Queue, TrackMetadata
from gexis_core.snapcast import sample_format_for

logger = logging.getLogger("gexis_core.multiroom")

#: The chain a group was last put in, so a start comes up with it before
#: the other members have been heard from.
CHAIN_PATH = Path("/var/lib/gexis/group-chain.json")
#: A sync seen in Lyrion this soon after one of ours is ours.
OWN_SYNC_S = 6.0
#: **How long a source started on a member has to play** before it counts
#: as one that only came up, and C1 stops it (sofapi, 2026-10-31: Lyrion,
#: active as its player switched on and playing only once the device was
#: free, was stopped within half a second, every time).
LEAD_WAIT_S = 10.0
#: How long this player's Lyrion player may go unfound - Squeezelite not yet
#: connected after a start - before it counts as none (ADR-0198 F16).
LYRION_FIND_S = 60.0
HTTP_TIMEOUT_S = 3.0


def read_chain(path: Path = CHAIN_PATH) -> str | None:
    try:
        value = json.loads(path.read_text()).get("chain")
    except (OSError, ValueError, AttributeError):
        return None
    return value if value in (outputs.BUT_LYRION, outputs.ALL) else None


def write_chain(value: str | None, path: Path = CHAIN_PATH) -> None:
    try:
        if value is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"chain": value}))
    except OSError as exc:
        logger.warning("multiroom: cannot keep the chain in %s: %s", path, exc)


def absolute(url: str | None, base: str) -> str | None:
    """A leader's picture, reachable from a member's page: a path on the
    leader's own server made into its full address."""
    if not url or "://" in url or url.startswith("data:"):
        return url
    return urljoin(base, url)


def mirror_of(state: dict, base: str) -> tuple | None:
    """**The leader's playback, as this player publishes it** (D5):
    (active, metadata, capabilities, source, queue, radio, waveform), from its
    `/state`."""
    active = state.get("active")
    if not active:
        return None
    caps_json = (state.get("capabilities") or {}).get(active) or {}
    capabilities = Capabilities.from_json(caps_json)
    controls = state.get("controls") or {}
    declared = capabilities.controls & TRANSPORT_COMMANDS
    unavailable = declared - set(controls.get("available") or ())
    meta = dict(state.get("metadata") or {})
    for key in ("artwork", "artwork_small"):
        meta[key] = absolute(meta.get(key), base)
    metadata = TrackMetadata.from_json(meta, unavailable=unavailable,
                                       shuffle=controls.get("shuffle"), repeat=controls.get("repeat"))
    source = next((dict(s) for s in state.get("sources") or [] if s.get("id") == active), None)
    if source and source.get("mark"):
        source["mark"] = absolute(source["mark"], base)
    queue_json = state.get("queue")
    queue = None
    if isinstance(queue_json, dict):
        for item in queue_json.get("items") or []:
            if isinstance(item, dict):
                for key in ("artwork", "artwork_small"):
                    item[key] = absolute(item.get(key), base)
        queue = Queue.from_json(queue_json)
    # ADR-0180: a station's state is its playback too - which station, and
    # whether it connects, plays or reconnects (George's regression pass,
    # 2026-11-15: a member's phone drew Pause, its own radio being stopped).
    radio = None
    if active == "radio" and isinstance(state.get("radio"), dict):
        radio = dict(state["radio"])
        if isinstance(radio.get("station"), dict):
            radio["station"] = {**radio["station"], "logo": absolute(radio["station"].get("logo"), base)}
    # ADR-0201: the leader's waveform, by its key; the member's `/waveform`
    # fetches the values from the leader.
    waveform = state.get("waveform")
    key = waveform.get("key") if isinstance(waveform, dict) else None
    return (active, metadata, capabilities, source, queue, radio, {"key": key} if isinstance(key, str) else None)


class Multiroom:
    def __init__(self, *, store, players, snap, me: Callable[[], Member | None],
                 local_active: Callable[[], str | None],
                 stop_source: Callable[[], Awaitable[object]],
                 rechain: Callable[[], Awaitable[None]],
                 chain_card: Callable[[], tuple[str | None, bool, bool]],
                 set_own_volume: Callable[[float], Awaitable[bool]],
                 set_own_mute: Callable[[bool], Awaitable[bool]],
                 screen: Callable[[], bool],
                 lms=None, lms_on: Callable[[], bool] = lambda: False,
                 before_reload=None, after_reload=None,
                 after_client: Callable[[int | None], float] = lambda rate: 0.0,
                 group_path: Path = groups.PATH, chain_path: Path = CHAIN_PATH, peers=None) -> None:
        self._store = store
        self._players = players
        #: What this player last said of its group to the others (George,
        #: 2026-11-14): a change is told to every player at once.
        self._told: dict | None = None
        self._telling: set[asyncio.Task] = set()
        self.snap = snap
        self._me = me
        self._local_active = local_active
        self._stop_source = stop_source
        self._rechain = rechain
        self._chain_card = chain_card
        #: ADR-0166 D7 as amended: the delay after this player's client that
        #: Snapcast cannot see (the equaliser's), in ms, at a rate.
        self._after_client = after_client
        self._set_own_volume = set_own_volume
        self._set_own_mute = set_own_mute
        self._screen = screen
        self._lms = lms
        self._lms_on = lms_on
        self._before_reload = before_reload
        self._after_reload = after_reload
        self._chain_path = chain_path
        self.group = Group(me=me, send=self._send, apply=self._apply, path=group_path)
        self.peers = peers if peers is not None else Peers(self._changed, self._address)
        #: What `outputs.group_in_path` answers: None alone.
        self.chain: str | None = read_chain(chain_path) if self.group.record else None
        #: A source started here, its claim to lead on the way (D4).
        self._claiming = False
        #: **A source here that would lead, waiting to play** (the bar,
        #: 2026-10-28: three seconds after its core restarted, Lyrion came up
        #: as its active source and it took the group from sofapi, though
        #: nothing played). It leads once it plays, and not if it goes.
        self._wants_lead: str | None = None
        self._wants_since = 0.0
        #: The group ended while this player led and played: it plays on
        #: through its own server until the stream ends (*the music stays on
        #: the leader*), then plays alone.
        self._alone_when_idle = False
        self._lms_commanded = 0.0
        self._refresh_task: asyncio.Task | None = None
        self._session: aiohttp.ClientSession | None = None
        self._statuses: dict[str, dict] = {}
        #: The client's format for the stream last heard of, and its rate
        #: (ADR-0198 F15), kept while nothing plays so a pause does not
        #: restart it.
        self._format: str | None = None
        self._rate: int | None = None
        self._lyrion_unfound: float | None = None
        snap.on_change = self._changed

    # -- what others ask about this player -------------------------------------

    def status(self) -> dict:
        """What this player adds to `/player/status` (ADR-0136): its group
        API, its group, its Lyrion, its level."""
        state = self._store.state
        lyrion = None
        lms = self._lms
        if lms is None or not self._lms_on():
            self._lyrion_unfound = None
        elif lms.player_id and lms.server_id:
            self._lyrion_unfound = None
            lyrion = {"server": lms.server_id, "player": lms.player_id}
        else:
            # ADR-0198 F16: on, its player not found yet - unknown, not absent.
            now = time.monotonic()
            self._lyrion_unfound = self._lyrion_unfound or now
            if now - self._lyrion_unfound < LYRION_FIND_S:
                lyrion = {"server": None, "player": None}
        volume = state.volume
        mine = self._me()
        return {"multiroom": groups.PROTOCOL, "port": mine.port if mine else 8090,
                "group": groups.summary(self.group.record),
                "lyrion": lyrion,
                "volume": {"percent": volume.percent, "muted": volume.muted} if volume else None,
                "fixed": state.fixed_output}

    @property
    def record(self) -> Record | None:
        return self.group.record

    async def relisten(self) -> None:
        """The client back as the group wants it, after the chain was
        rewritten under it (a change of output, of tuning)."""
        await self._listen()

    def mirroring(self) -> bool:
        return self._store.mirrored and self._local_active() is None

    # -- start -----------------------------------------------------------------------

    def watch(self) -> None:
        """The players' rounds and this player's own state, looked at as they
        change - the first thing `start` does."""
        self._players.on_refresh = self._seen
        self._store.subscribe(lambda _state: (self._lead_if_playing(), self._changed()))

    async def start(self) -> None:
        """At the core's start: a group kept from before is put back in force
        (decision 3). The chain was written with it already (`chain`) - or,
        where none was read, it is put in force here."""
        self.watch()
        record = self.group.record
        if record is None:
            return
        logger.info("multiroom: in a group of %d, led by %s, since before this start",
                    len(record.members), record.leader)
        self.peers.follow(self._others(record))
        if self.chain is None:
            # **`output.conf` was written for a player alone** at this start
            # (the fallback's chain is not read, or none was kept): with the
            # group's only written down, the member was silent (the review
            # of 1.16.1).
            if await self._card_or_fallback():
                await self._set_chain(self._chain_for(record))
        else:
            await self._card_or_fallback()
        await self.snap.serve(True)
        await self._listen()
        self._changed()

    # -- the group's routes -------------------------------------------------------------

    async def join(self, player_id: str) -> Record:
        member = self._member(player_id)
        if member is None:
            raise GroupError("that player cannot be grouped: it is not found, or older than multiroom")
        return await self.group.join(member)

    async def remove(self, player_id: str) -> Record:
        return await self.group.remove(player_id)

    async def enter(self, leader_id: str) -> None:
        """**Another group, joined as a whole** (ADR-0166 decision 11): this
        player, alone, asks that group's leader to add it - the leader's own
        Join, so the leader's group stays as it was, with one player more.
        The record arrives from the leader, as for any join."""
        if self.group.record is not None:
            raise GroupError("this player is in a group: leave it first")
        me = self.group.me
        if not me:
            raise GroupError("this player has no id yet")
        status = self._players.status_of(leader_id) or self._statuses.get(leader_id) or {}
        summary = status.get("group") or {}
        if summary.get("leader") != leader_id:
            raise GroupError("that player does not lead a group")
        if not await self._post(leader_id, "/group/join", {"player": me}):
            raise GroupError(f"{status.get('name') or 'that group'} did not take this player")
        logger.info("multiroom: asked %s to add this player to its group", status.get("name") or leader_id)

    async def leave(self) -> Record:
        record = self.group.record
        if record is not None and record.leader == self.group.me:
            raise GroupError("the leader cannot leave; undo the group instead")
        return await self.group.leave()

    async def undo(self) -> Record:
        return await self.group.undo()

    def grouped(self) -> bool:
        """In a group - not merely on its chain, which a leader keeps after
        an undo while its source plays or is paused (B3)."""
        return self.group.record is not None

    async def alone_now(self) -> bool:
        """**The group's chain given up at once** where the group is undone
        but this player, which led it, plays on through it (B3): a room
        measurement, its source stopped, needs the player's own chain
        (sofapi, 2026-11-19: undone with the radio paused, the chain stayed
        the group's and the room asked to leave a group that was gone)."""
        if self.group.record is not None or not self._alone_when_idle:
            return False
        await self._alone()
        return True

    async def receive(self, data: dict) -> bool:
        try:
            record = Record.from_json(data)
        except (KeyError, TypeError, ValueError) as exc:
            raise GroupError(f"not a group record: {exc}") from exc
        return await self.group.receive(record)

    def view(self) -> dict | None:
        return self._store.state.group

    async def group_volume(self, target: float, start: dict | None = None) -> dict[str, int]:
        """**The *All* slider** (D6): `start` holds the Variable members'
        levels when the drag began (the design's `_gBase`), so a drag down to
        nothing and back keeps the balance; without it, their levels now."""
        view = self.view() or {}
        variable = {m["id"]: m["volume"] for m in view.get("members") or []
                    if m["reachable"] and not m["fixed"] and m["volume"] is not None}
        if isinstance(start, dict):
            levels = {k: int(v) for k, v in start.items()
                      if k in variable and isinstance(v, (int, float)) and not isinstance(v, bool)}
        else:
            levels = variable
        moved = groups.step_levels(levels, target)
        muted = {m["id"] for m in view.get("members") or [] if m["muted"]}
        await asyncio.gather(*(self._member_volume(k, v, unmute=k in muted) for k, v in moved.items()))
        return moved

    async def group_mute(self, muted: bool) -> None:
        """Every reachable member muted or not - a Fixed one too, where its
        output has a control to silence (ADR-0165)."""
        view = self.view() or {}
        targets = [m["id"] for m in view.get("members") or []
                   if m["reachable"] and (not m["fixed"] or m["fixed_mute"] is not None)]
        await asyncio.gather(*(self.member_mute(k, muted) for k in targets))

    async def member_volume(self, player_id: str, percent: float) -> bool:
        return await self._member_volume(player_id, percent)

    async def member_mute(self, player_id: str, muted: bool) -> bool:
        if player_id == self.group.me:
            return await self._set_own_mute(muted)
        return await self._post(player_id, "/volume/mute", {"muted": muted})

    async def _member_volume(self, player_id: str, percent: float, unmute: bool = False) -> bool:
        if player_id == self.group.me:
            ok = await self._set_own_volume(percent)
            if unmute:
                await self._set_own_mute(False)
            return ok
        ok = await self._post(player_id, "/volume", {"percent": percent})
        if unmute:
            await self._post(player_id, "/volume/mute", {"muted": False})
        return ok

    async def forward_transport(self, command: str, argument=None) -> bool:
        """A member's play, pause, skip or seek, sent to the leader (D5)."""
        record = self.group.record
        if record is None:
            return False
        body = None
        if command == "seek":
            body = {"position": argument}
        elif command == "shuffle":
            body = {"on": argument}
        elif command == "repeat":
            body = {"mode": argument}
        return await self._post(record.leader, f"/transport/{command}", body)

    def on_source_volume(self, before: int, after: int) -> None:
        """**A source's own app moved the leader's level** (D6): Spotify's
        slider, a volume-handing plugin. The other Variable members move the
        same share of their own way. Lyrion's apps set each player's own (its sync group
        has a volume of its own)."""
        record = self.group.record
        if record is None or record.leader != self.group.me or after == before:
            return
        if self._local_active() == "lms" and self.chain == outputs.BUT_LYRION:
            return
        view = self.view() or {}
        for m in view.get("members") or []:
            if m["me"] or not m["reachable"] or m["fixed"] or m["volume"] is None:
                continue
            level = groups.follow_level(m["volume"], before, after)
            asyncio.ensure_future(self._post(m["id"], "/volume", {"percent": level}))

    # -- what happens here ----------------------------------------------------------------

    def on_local_active(self, renderer_id: str | None) -> None:
        """This player's own source changed (the supervisor's `active`)."""
        record = self.group.record
        if record is None:
            if self._alone_when_idle:
                # Undone, playing on through its own server: alone once idle.
                self._changed()
            return
        me = self.group.me
        if renderer_id is None:
            self._wants_lead = None
            asyncio.ensure_future(self._listen())
            self._changed()
            return
        lyrion_here = renderer_id == "lms" and self.chain == outputs.BUT_LYRION
        if lyrion_here:
            # Squeezelite plays to this player's own card, in Lyrion's sync.
            asyncio.ensure_future(self.snap.listen(None))
            if record.leader == me:
                asyncio.ensure_future(self._lms_follow())
        if record.leader == me:
            self._wants_lead = None
            if not lyrion_here:
                # It hears its own source through the group's server: Lyrion's
                # sync had the client let go of the card (sofapi, 2026-10-28:
                # Spotify after Lyrion played on the bar alone).
                asyncio.ensure_future(self._listen())
            return
        # **Only music that plays here leads** (George, 2026-10-28): a source
        # that only came up - Lyrion at a core's start - waits for it, and is
        # stopped if it has not played by `LEAD_WAIT_S` (`_settle`).
        if self._wants_lead != renderer_id:
            self._wants_lead, self._wants_since = renderer_id, time.monotonic()
            asyncio.get_running_loop().call_later(LEAD_WAIT_S, self._changed)
        self._lead_if_playing()

    def _lead_if_playing(self) -> None:
        """The waiting source leads now, if it plays and is still this
        player's active one; Lyrion playing in the group's own sync never
        does (its leader plays it too)."""
        renderer_id = self._wants_lead
        record = self.group.record
        if renderer_id is None or record is None or self._claiming:
            return
        if self._local_active() != renderer_id or record.leader == self.group.me:
            self._wants_lead = None
            return
        state = self._store.state
        if state.active != renderer_id or (state.metadata.transport if state.metadata else None) != "playing":
            return
        lyrion_here = renderer_id == "lms" and self.chain == outputs.BUT_LYRION
        leader_state = self.peers.states.get(record.leader) or {}
        leader_up = self.peers.reachable.get(record.leader, False)
        if lyrion_here and ((leader_up and leader_state.get("active") == "lms") or self._in_lyrions_sync(record)):
            # The group plays Lyrion already: this is its sync.
            self._wants_lead = None
            return
        self._wants_lead = None
        self._claiming = True

        async def claim() -> None:
            try:
                await self.group.lead()
            finally:
                self._claiming = False
                self._changed()
        logger.info("multiroom: %s plays here; this player leads the group", renderer_id)
        asyncio.ensure_future(claim())

    def on_lyrion_sync(self, master: str | None, others: tuple[str, ...]) -> None:
        """**A sync made or undone in Lyrion** (decision 10): Lyrion's groups
        are Gexis groups. Ours, made by the leader to follow the group, are
        known by their time."""
        if time.monotonic() - self._lms_commanded < OWN_SYNC_S:
            return
        asyncio.ensure_future(self._from_lyrion(master, others))

    # -- inside -----------------------------------------------------------------------

    def _others(self, record: Record) -> list[Member]:
        me = self.group.me
        return [m for m in record.members if m.id != me]

    def _member(self, player_id: str) -> Member | None:
        status = self._players.status_of(player_id) or self._statuses.get(player_id)
        return member_of(status) if status else None

    def _address(self, member: Member) -> tuple[str, int]:
        found = self._players.addresses.get(member.id)
        return found if found else (member.host, member.port)

    async def _http(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT_S))
        return self._session

    async def _post(self, player_id: str, path: str, body: dict | None) -> bool:
        record = self.group.record
        member = (record.member(player_id) if record else None) or self._member(player_id)
        if member is None:
            return False
        host, port = self._address(member)
        try:
            session = await self._http()
            async with session.post(f"http://{host}:{port}{path}", json=body) as response:
                return response.status == 200
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
            logger.info("multiroom: %s did not take %s: %s", member.name, path, exc)
            return False

    async def _send(self, member: Member, record: Record) -> bool:
        host, port = self._address(member)
        session = await self._http()
        async with session.post(f"http://{host}:{port}/group/record",
                                json={"record": record.to_json()}) as response:
            return response.status == 200

    async def _seen(self, statuses: dict[str, dict]) -> None:
        """The players found on the network, every half minute: kept for the
        Lyrion checks, and the group reconciled with them."""
        self._statuses = statuses
        await self.group.reconcile(statuses)
        record = self.group.record
        if record is not None:
            chain = self._chain_for(record)
            if self.chain == outputs.WITHOUT_LOOPBACK and not self.snap.card_loaded():
                chain = self.chain
            if chain != self.chain and not self._alone_when_idle:
                logger.info("multiroom: the group's chain is now %s", chain)
                await self._set_chain(chain)
                # The client let go of the card for the rewrite: back to the
                # group (the bar, 2026-10-28: silent until the group changed).
                await self._listen()
            await self._lms_follow()
        self._changed()

    def _lyrion_of(self, player_id: str) -> dict | None:
        if player_id == self.group.me:
            return self.status().get("lyrion")
        status = self._statuses.get(player_id) or self._players.status_of(player_id) or {}
        return status.get("lyrion")

    def _in_lyrions_sync(self, record: Record) -> bool:
        """**Lyrion plays here in its own sync with the group's leader**, on
        one server, so Lyrion carries the group (D2) - not this player's own
        music to stop (C1). Stopping it paused the sync it plays in (the
        bar, 2026-10-28: synced in a Lyrion app while it played). **So too
        where the group can no longer be Lyrion's sync** (C3) until the
        leader takes it out of the sync (`_lms_follow`; the review of 1.16.1:
        a player off the group's Lyrion joined, and a member's stop paused
        the leader's Lyrion)."""
        lms = self._lms
        if lms is None or self._local_active() != "lms":
            return False
        leader = (self._lyrion_of(record.leader) or {}).get("player")
        master, others = lms.sync_group
        return bool(leader) and leader in {master, *others}

    def _chain_for(self, record: Record) -> str:
        """`BUT_LYRION` where every member plays Lyrion from one server, so
        Lyrion's own sync can carry it; else `ALL` (C3). **A member not heard
        from this round keeps the chain as it is**: its Lyrion is unknown, not
        absent (the bar, 2026-10-28: sofapi, starting a 192 kHz stream, missed
        one round, and the bar's chain went to `all` and back). So does one
        whose Lyrion player is not found yet (ADR-0198 F16). A member takes
        the leader's chain then, where it has it (ADR-0199 B10)."""
        servers = set()
        for member in record.members:
            if self.chain in (outputs.ALL, outputs.BUT_LYRION) and not self._known(member.id):
                return self._leaders_chain(record) or self.chain
            lyrion = self._lyrion_of(member.id)
            if not lyrion or not lyrion.get("server"):
                return outputs.ALL
            servers.add(lyrion["server"])
        return outputs.BUT_LYRION if len(servers) == 1 else outputs.ALL

    def _known(self, player_id: str) -> bool:
        """Heard from this round, its Lyrion off or found."""
        if player_id != self.group.me and not (self._statuses.get(player_id)
                                                or self._players.status_of(player_id)):
            return False
        lyrion = self._lyrion_of(player_id)
        return lyrion is None or bool(lyrion.get("server") and lyrion.get("player"))

    def _leaders_chain(self, record: Record) -> str | None:
        """The group's chain as its leader says it (ADR-0198 F14): it can
        move before a member that has not heard what it has."""
        if record.leader == self.group.me or not self.peers.reachable.get(record.leader):
            return None
        chain = ((self.peers.states.get(record.leader) or {}).get("group") or {}).get("chain")
        return chain if chain in (outputs.ALL, outputs.BUT_LYRION) else None

    async def _apply(self, old: Record | None, new: Record | None) -> None:
        me = self.group.me
        if new is not None:
            self.peers.follow(self._others(new))
        else:
            self.peers.stop()
        if old is None and new is not None:
            if new.leader != me and not self._in_lyrions_sync(new):
                await self._stop_own("it joined a group")
            await self._enter(new)
        elif old is not None and new is not None:
            if old.leader == me and new.leader != me and self._local_active() is not None:
                await self._stop_own("another player leads the group now")
            chain = self._chain_for(new)
            if self.chain == outputs.WITHOUT_LOOPBACK and not self.snap.card_loaded():
                chain = self.chain
            if chain != self.chain:
                await self._set_chain(chain)
            await self._listen()
        elif old is not None and new is None:
            await self._leave(old)
        asyncio.ensure_future(self._lms_follow())
        self._changed()

    async def _stop_own(self, why: str) -> None:
        stopped = await self._stop_source()
        if stopped:
            logger.info("multiroom: %s stopped here - %s (C1)", stopped, why)

    async def _card_or_fallback(self) -> bool:
        """The group's loopback made, the renderers it stopped started again
        (the chain rewritten), or - if it cannot be made - the player's own
        chain with the group's music into it (`outputs.WITHOUT_LOOPBACK`).
        Called at the start too, where the chain was written before."""
        reloaded = {"value": False}

        async def before() -> None:
            reloaded["value"] = True
            if self._before_reload is not None:
                await self._before_reload()
        made = await self.snap.ensure_card(before, self._after_reload)
        if not made:
            logger.error("multiroom: the group's loopback could not be made; this player hears "
                         "the group, and what starts here plays here alone, until it restarts")
            if self.chain != outputs.WITHOUT_LOOPBACK:
                await self._set_chain(outputs.WITHOUT_LOOPBACK)
            elif reloaded["value"]:
                await self._rechain()
            return False
        if self.chain == outputs.WITHOUT_LOOPBACK and self.group.record is not None:
            await self._set_chain(self._chain_for(self.group.record))
        elif reloaded["value"] and self.chain is not None:
            # The renderers were stopped for the reload: the chain written
            # again starts them.
            await self._rechain()
        return True

    async def _enter(self, record: Record) -> None:
        self._alone_when_idle = False
        if await self._card_or_fallback():
            await self._set_chain(self._chain_for(record))
        # Else the fallback's chain is in force already.
        await self.snap.serve(True)
        await self._listen()

    async def _set_chain(self, chain: str | None) -> None:
        self.chain = chain
        write_chain(chain, self._chain_path)
        # The client lets go of the card first: the chain is asked of it.
        await self.snap.listen(None)
        await self._rechain()

    async def _leave(self, old: Record) -> None:
        lms = self._lms
        if lms is not None and self._lms_on() and lms.sync_group[1]:
            self._lms_commanded = time.monotonic()
            if old.leader == self.group.me:
                # Lyrion stops a player taken out of its sync and plays on
                # with the rest, so the leader takes the members out and
                # stays in (sofapi, 2026-12-11: it took itself out, and the
                # music stayed on the member).
                members = {(self._lyrion_of(m.id) or {}).get("player") for m in self._others(old)}
                for player in sorted(set(lms.sync_group[1]) & members):
                    await lms.unsync(player)
            else:
                await lms.unsync()
        active = self._local_active()
        # Lyrion on this player's own chain is not restarted by it (B2).
        holds = active is not None and not (active == "lms" and self.chain == outputs.BUT_LYRION)
        if old.leader == self.group.me and (self.snap.rate is not None or holds):
            # The music stays on the leader: through its own server until
            # nothing holds the device, a pause included (B3 as amended; the
            # review of 1.16.1: a paused source was restarted at the undo).
            self._alone_when_idle = True
            logger.info("multiroom: the group is undone; playing on alone once nothing holds the device")
            return
        await self._alone()

    async def _alone(self) -> None:
        self._alone_when_idle = False
        await self.snap.listen(None)
        await self.snap.serve(False)
        self._store.set_mirror(None)
        self.chain = None
        write_chain(None, self._chain_path)
        await self._rechain()
        logger.info("multiroom: playing alone")

    async def _listen(self) -> None:
        record = self.group.record
        if record is None:
            if not self._alone_when_idle:
                await self.snap.listen(None)
            return
        if self._local_active() == "lms" and self.chain == outputs.BUT_LYRION:
            await self.snap.listen(None)
            return
        me = self.group.me or ""
        if record.leader == me:
            host = "127.0.0.1"
            rate = self.snap.rate
        else:
            leader = record.member(record.leader)
            host = self._address(leader)[0] if leader else None
            rate = ((self.peers.states.get(record.leader) or {}).get("group") or {}).get("rate")
        if rate:
            self._rate = rate
        card, takes_32, any_rate = self._chain_card()
        if rate or self._format is None:
            self._format = sample_format_for(card, takes_32, rate, any_rate)
        # **Snapcast keeps the clients in time at the device each one opens**
        # (sofapi, 2026-10-28: with its equaliser on it played about 46 ms
        # behind the bar - CamillaDSP's chunk and its card's buffer come
        # after the loopback the client writes to). That delay is the
        # client's latency, so it plays that much earlier.
        latency = round(self._after_client(rate or self._rate))
        await self.snap.listen(host, me, self._format, latency)

    def _changed(self) -> None:
        """Something the group's view or this player's part in it depends on
        changed: looked at once, a moment later."""
        if self._refresh_task is not None and not self._refresh_task.done():
            return
        try:
            self._refresh_task = asyncio.get_running_loop().create_task(self._refresh())
        except RuntimeError:
            pass

    async def _refresh(self) -> None:
        await asyncio.sleep(0.05)
        record = self.group.record
        # **Alone once nothing holds the device**, not as soon as its stream
        # pauses: going alone rewrites the chain and restarts whoever holds
        # it (sofapi, 2026-10-28: a cast taking over after an undo was
        # restarted mid-start, and its session lost).
        if self._alone_when_idle and self.snap.rate is None and self._local_active() is None:
            await self._alone()
        self._publish(record)
        self._tell_others(record)
        self._mirror(record)
        if record is not None and not self._claiming:
            await self._settle(record)
            # The stream's rate may want another format of the client: only a
            # change restarts it (`Snapcast.listen`).
            if self.snap.listening:
                await self._listen()

    def _publish(self, record: Record | None) -> None:
        me = self.group.me
        if record is None or me is None:
            self._store.set_group(None)
            return
        state = self._store.own()
        own = {"volume": state.volume.to_json() if state.volume else None,
               "fixed_output": state.fixed_output, "fixed_mute": state.fixed_mute,
               "active": state.active, "sources": [dict(s) for s in state.sources],
               "metadata": state.metadata.to_json()}
        joining: set[str] = set()
        if record.leader == me:
            if self.snap.rate is not None:
                joining = {m.id for m in record.members
                           if m.id != me and not self.snap.caught_up(m.id)}
        else:
            led = ((self.peers.states.get(record.leader) or {}).get("group") or {})
            joining = {m["id"] for m in led.get("members") or [] if m.get("joining")}
        screens = {pid: bool(s.get("screen", True)) for pid, s in self._statuses.items()}
        urls = {pid: s.get("url") for pid, s in self._statuses.items()}
        mine = self._me()
        if mine is not None:
            urls[me] = f"http://{mine.host}:{mine.port}/"
        mode = "lyrion" if (self.chain == outputs.BUT_LYRION and
                            ((self.peers.states.get(record.leader) or own).get("active") == "lms")) else "snapcast"
        names = {pid: s.get("name") for pid, s in self._statuses.items() if s.get("name")}
        if mine is not None:
            names[me] = mine.name
        view = groups.view(record, Live(me, own, self._screen()), self.peers, mode=mode,
                           joining=joining, screens=screens, urls=urls, names=names)
        if view is not None and record.leader == me:
            view["source"] = groups.source_of(own)
            view["transport"] = own["metadata"].get("transport")
            view["title"] = own["metadata"].get("title")
            view["silent"] = False
            view["rate"] = self.snap.rate
            view["chain"] = self.chain
        self._store.set_group(view)

    def _tell_others(self, record: Record | None) -> None:
        """**A group made, changed or undone, told to every other player**
        (George, 2026-11-14: undone on sofapi, it still showed on the bar's
        list, which asked the others only every 30 s). What `/player/status`
        says of the group is what the others list; when it changes, each is
        told, and its list asks again."""
        said = groups.summary(record)
        if said == self._told:
            return
        self._told = said
        tell = getattr(self._players, "tell_others", None)
        if tell is None:
            return
        task = asyncio.ensure_future(tell())
        self._telling.add(task)
        task.add_done_callback(self._telling.discard)

    def _mirror(self, record: Record | None) -> None:
        me = self.group.me
        if record is None or record.leader == me or self._local_active() is not None:
            self._store.set_mirror(None)
            return
        leader = record.member(record.leader)
        state = self.peers.states.get(record.leader)
        if leader is None or not state or not self.peers.reachable.get(record.leader):
            self._store.set_mirror(None)
            return
        host, port = self._address(leader)
        age = state.get("position_age")
        self._store.set_mirror(mirror_of(state, f"http://{host}:{port}/"),
                               position_age=age if isinstance(age, (int, float)) and age > 0 else 0.0)

    async def leader_waveform(self) -> dict | None:
        """ADR-0201: the leader's `/waveform`, for a member's screens; None
        where it gives none."""
        record = self.group.record
        leader = record.member(record.leader) if record is not None else None
        if leader is None or record.leader == self.group.me:
            return None
        host, port = self._address(leader)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
                async with session.get(f"http://{host}:{port}/waveform") as answer:
                    body = await answer.json() if answer.status == 200 else None
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            logger.info("multiroom: the leader's waveform did not come: %s", exc)
            return None
        return body if waveforms.valid(body) else None

    async def _settle(self, record: Record) -> None:
        """**Only the leader's source plays** (C1, D4): a member's own source
        still active after another took the lead is stopped - unless it is
        Lyrion playing in the group's own sync, or a source started here that
        has `LEAD_WAIT_S` to play and lead (decision 4 as amended)."""
        me = self.group.me
        active = self._local_active()
        if record.leader == me or active is None:
            return
        if active == self._wants_lead and time.monotonic() - self._wants_since < LEAD_WAIT_S:
            return
        if self._in_lyrions_sync(record) and not self._left_on_lyrion(record):
            # Lyrion plays the leader's player too, whose state may not say so
            # yet: stopping it here would pause the sync everywhere.
            return
        if active == "lms" and self.chain == outputs.BUT_LYRION:
            leader_state = self.peers.states.get(record.leader) or {}
            if leader_state.get("active") == "lms" or not self.peers.reachable.get(record.leader):
                return
        await self._stop_own("another player leads the group")

    def _left_on_lyrion(self, record: Record) -> bool:
        """**The leader plays another source, and Lyrion here nothing**
        (ADR-0198 F13): its release paused the sync and switched only its
        own player off, so this one's, paused in it, is not the group's."""
        leader = self.peers.states.get(record.leader) or {}
        if not self.peers.reachable.get(record.leader) or leader.get("active") in (None, "lms"):
            return False
        return self._store.own().metadata.transport != "playing"

    # -- Lyrion's own sync (D2, decision 10) ------------------------------------------------

    async def _lms_follow(self) -> None:
        """The leader keeps Lyrion's sync as the group is: every member's
        player synced to its own, and switched on while Lyrion plays here -
        or, where Lyrion cannot sync the group (C3), none of them."""
        record = self.group.record
        lms = self._lms
        if (record is None or lms is None or not self._lms_on() or lms.player_id is None
                or record.leader != self.group.me):
            return
        if self.chain == outputs.ALL:
            # Out of this one's sync, so a member's own stop - Lyrion's
            # pause - does not pause the music here (the review of 1.16.1).
            members = {(self._lyrion_of(m.id) or {}).get("player") for m in self._others(record)}
            synced = set(lms.sync_group[1]) & members
            if synced:
                # The members hear the chain before Lyrion's word (ADR-0198 F14).
                self._publish(record)
                self._lms_commanded = time.monotonic()
                for player in sorted(synced):
                    await lms.unsync(player)
                logger.info("multiroom: Lyrion cannot sync the group; %d out of its sync", len(synced))
            return
        if self.chain != outputs.BUT_LYRION:
            return
        wanted = set()
        for member in self._others(record):
            lyrion = self._lyrion_of(member.id) or {}
            if lyrion.get("player"):
                wanted.add(lyrion["player"])
        current = set(lms.sync_group[1])
        missing = wanted - current
        known_gexis = {(s.get("lyrion") or {}).get("player") for s in self._statuses.values()}
        extra = (current - wanted) & known_gexis
        if self._local_active() == "lms":
            # Lyrion plays here: every member's player on, so it plays too.
            for player in sorted(wanted):
                await lms.power_on(player)
        if not missing and not extra:
            return
        if missing:
            self._publish(record)   # ADR-0199 B10, as F14 above
        self._lms_commanded = time.monotonic()
        for player in sorted(missing):
            await lms.sync_with(player)
        for player in sorted(extra):
            await lms.unsync(player)
        logger.info("multiroom: Lyrion's sync follows the group (%d in, %d out)", len(missing), len(extra))

    async def _from_lyrion(self, master: str | None, others: tuple[str, ...]) -> None:
        lms = self._lms
        if lms is None or not self._lms_on() or lms.player_id is None:
            return
        me = self.group.me
        by_player = {(s.get("lyrion") or {}).get("player"): pid for pid, s in self._statuses.items()
                     if (s.get("lyrion") or {}).get("player")}
        gexis = sorted(by_player[p] for p in others if p in by_player)
        record = self.group.record
        if not others:
            if (record is not None and self.chain == outputs.BUT_LYRION
                    and self._leaders_chain(record) == outputs.ALL):
                # ADR-0198 F14: the leader's own unsync (C3), its chain moved
                # ahead of this one's - not one made in a Lyrion app.
                logger.info("multiroom: taken out of Lyrion's sync by the leader; the group's chain is now %s",
                            outputs.ALL)
                await self._set_chain(outputs.ALL)
                await self._listen()
                self._changed()
                return
            # Unsynced in Lyrion: out of the group here too.
            if record is not None and self.chain == outputs.BUT_LYRION:
                logger.info("multiroom: unsynced in Lyrion; leaving the group")
                if record.leader == me:
                    rest = [m.id for m in self._others(record)]
                    if rest:
                        record = await self.group.hand_over(rest[0])
                if record is not None and record.leader != me:
                    await self.group.leave()
            return
        leader = (self._lyrion_of(record.leader) or {}).get("player") if record is not None else None
        if (record is not None and self.chain == outputs.ALL and leader and leader in {master, *others}
                and self._leaders_chain(record) == outputs.BUT_LYRION):
            # ADR-0199 B10: put back in the leader's sync, its chain moved
            # back ahead of this one's (F14 the other way).
            logger.info("multiroom: synced in Lyrion by the leader; the group's chain is now %s",
                        outputs.BUT_LYRION)
            await self._set_chain(outputs.BUT_LYRION)
            await self._listen()
            self._changed()
        # The one who acts: Lyrion's master, or the first of the Gexis
        # players synced when the master is not one.
        actor = by_player.get(master) if master in by_player or master == lms.player_id else None
        if master == lms.player_id:
            actor = me
        if actor is None:
            actor = min([me or "", *gexis])
        if actor != me:
            return
        for pid in gexis:
            record = self.group.record
            if record is None or not record.has(pid):
                member = self._member(pid)
                if member is not None:
                    logger.info("multiroom: synced in Lyrion with %s; grouped here too", member.name)
                    await self.group.join(member)


