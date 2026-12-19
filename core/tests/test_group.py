"""ADR-0166 D3: the group's record, kept by every member, and its changes."""
from __future__ import annotations

import asyncio
import json

import pytest

from gexis_core import group as g

LIVING = g.Member("living", "Living Room", "livingroom.local")
KITCHEN = g.Member("kitchen", "Kitchen", "kitchen.local")
STUDY = g.Member("study", "Study", "study.local")
OFFICE = g.Member("office", "Office", "office.local")


class Clock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        self.now += 1
        return self.now


class Net:
    """Players that hand each other records as their HTTP API would."""

    def __init__(self, tmp_path):
        self.players: dict[str, g.Group] = {}
        self.applied: dict[str, list] = {}
        self.off: set[str] = set()
        self.tmp = tmp_path
        self.clock = Clock()

    def add(self, member: g.Member) -> g.Group:
        self.applied[member.id] = []

        async def send(to, record):
            if to.id in self.off or to.id not in self.players:
                raise OSError("not reachable")
            await self.players[to.id].receive(record)
            return True

        async def apply(old, new, pid=member.id):
            self.applied[pid].append((old, new))

        player = g.Group(me=lambda: member, send=send, apply=apply,
                         path=self.tmp / f"{member.id}.json", clock=self.clock)
        self.players[member.id] = player
        return player

    def statuses(self, *ids):
        """Each player's `/player/status`, as the half-minute round finds it."""
        return {pid: {"id": pid, "host": f"{pid}.local", "group": g.summary(self.players[pid].record)}
                for pid in ids}


def test_a_record_survives_its_json():
    record = g.Record.new(LIVING, KITCHEN, clock=lambda: 5.0)
    again = g.Record.from_json(json.loads(json.dumps(record.to_json())))
    assert again == record
    assert again.leader == "living" and again.ids() == ["living", "kitchen"]


def test_a_group_of_one_is_no_group():
    record = g.Record.new(LIVING, KITCHEN)
    assert record.without("kitchen", by="living").ended


def test_a_later_change_of_the_same_group_is_taken_and_an_earlier_one_not():
    record = g.Record.new(LIVING, KITCHEN, clock=lambda: 5.0)
    later = record.with_member(STUDY, by="living", clock=lambda: 6.0)
    assert g.accepts(record, later, "kitchen")
    assert not g.accepts(later, record, "kitchen")


def test_another_group_is_taken_only_by_a_player_in_it():
    mine = g.Record.new(OFFICE, KITCHEN, clock=lambda: 5.0)
    theirs = g.Record.new(LIVING, STUDY, clock=lambda: 7.0)
    assert not g.accepts(mine, theirs, "kitchen")
    joined = theirs.with_member(KITCHEN, by="living", clock=lambda: 8.0)
    assert g.accepts(mine, joined, "kitchen")


async def test_joining_makes_one_record_on_both_players_led_by_the_one_asked(tmp_path):
    net = Net(tmp_path)
    living, kitchen = net.add(LIVING), net.add(KITCHEN)
    record = await living.join(KITCHEN)
    assert living.record == kitchen.record == record
    assert record.leader == "living"
    # Each kept it, for the next start (decision 3), and put it in force after.
    assert g.read(tmp_path / "kitchen.json") == record
    await kitchen.settled()
    assert net.applied["kitchen"] == [(None, record)]


async def test_a_player_joined_from_another_group_leaves_it(tmp_path):
    net = Net(tmp_path)
    office, garage, living = net.add(OFFICE), net.add(g.Member("garage", "Garage", "garage.local")), net.add(LIVING)
    await office.join(g.Member("garage", "Garage", "garage.local"))
    await living.join(g.Member("garage", "Garage", "garage.local"))
    await asyncio.sleep(0)  # Garage's word to Office, sent beside its answer
    await asyncio.sleep(0)
    # Garage is in Living Room's group now; Office's group of one is gone.
    assert garage.record.ids() == ["living", "garage"]
    assert office.record is None


async def test_a_leader_joined_to_another_group_hands_its_own_on(tmp_path):
    """The review of 1.16.1: joined to Office's group (Home Assistant's join,
    a sync in a Lyrion app, the API), Living Room left Kitchen and Study a
    group led by a player no longer in it - silent, its leader shown off."""
    net = Net(tmp_path)
    living, kitchen, study, office = net.add(LIVING), net.add(KITCHEN), net.add(STUDY), net.add(OFFICE)
    await living.join(KITCHEN)
    await living.join(STUDY)
    await office.join(LIVING)
    await asyncio.sleep(0)  # Living Room's word to its old group, sent beside its answer
    await asyncio.sleep(0)
    assert living.record.ids() == ["office", "living"] and living.record.leader == "office"
    assert kitchen.record == study.record
    assert kitchen.record.ids() == ["kitchen", "study"] and kitchen.record.leader == "kitchen"


async def test_a_leader_joined_to_another_group_ends_a_group_of_two(tmp_path):
    net = Net(tmp_path)
    living, kitchen, office = net.add(LIVING), net.add(KITCHEN), net.add(OFFICE)
    await living.join(KITCHEN)
    await office.join(LIVING)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert kitchen.record is None


async def test_a_leader_gone_to_another_group_unheard_is_taken_out_with_the_lead_handed_on(tmp_path):
    net = Net(tmp_path)
    living, kitchen, study, office = net.add(LIVING), net.add(KITCHEN), net.add(STUDY), net.add(OFFICE)
    await living.join(KITCHEN)
    await living.join(STUDY)
    net.off.update({"kitchen", "study"})
    await office.join(LIVING)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    net.off.clear()
    living._owed.clear()  # its word lost, as across a restart
    await kitchen.reconcile({"living": {"id": "living", "group": g.summary(living.record)},
                             "study": {"id": "study", "group": g.summary(study.record)}})
    assert kitchen.record.ids() == ["kitchen", "study"] and kitchen.record.leader == "kitchen"


async def test_the_leader_cannot_be_removed_and_a_member_can(tmp_path):
    net = Net(tmp_path)
    living, kitchen, study = net.add(LIVING), net.add(KITCHEN), net.add(STUDY)
    await living.join(KITCHEN)
    await living.join(STUDY)
    with pytest.raises(g.GroupError):
        await kitchen.remove("living")
    record = await kitchen.remove("study")
    assert study.record is None
    assert living.record == kitchen.record == record and record.ids() == ["living", "kitchen"]


async def test_undo_ends_the_group_on_every_member(tmp_path):
    net = Net(tmp_path)
    living, kitchen, study = net.add(LIVING), net.add(KITCHEN), net.add(STUDY)
    await living.join(KITCHEN)
    await living.join(STUDY)
    await kitchen.undo()
    assert living.record is kitchen.record is study.record is None
    assert not (tmp_path / "living.json").exists()


async def test_a_source_started_on_a_member_makes_it_the_leader(tmp_path):
    net = Net(tmp_path)
    living, kitchen = net.add(LIVING), net.add(KITCHEN)
    await living.join(KITCHEN)
    record = await kitchen.lead()
    assert record.leader == "kitchen" and living.record.leader == "kitchen"


async def test_a_member_that_was_off_is_brought_up_to_date_when_seen(tmp_path):
    net = Net(tmp_path)
    living, kitchen, study = net.add(LIVING), net.add(KITCHEN), net.add(STUDY)
    await living.join(KITCHEN)
    await living.join(STUDY)
    net.off.add("study")
    record = await living.remove("kitchen")
    assert study.record.has("kitchen")  # it missed the change
    net.off.clear()
    await living.reconcile({"study": {"id": "study", "group": g.summary(study.record)},
                            "kitchen": {"id": "kitchen", "group": None}})
    assert study.record == record


async def _three(net):
    living, kitchen, study = net.add(LIVING), net.add(KITCHEN), net.add(STUDY)
    await living.join(KITCHEN)
    await living.join(STUDY)
    return living, kitchen, study


async def _rounds(net, first):
    """Every player's round, `first`'s before the others'."""
    for _ in range(2):
        for pid in (first, *[p for p in ("living", "kitchen", "study") if p != first]):
            await net.players[pid].reconcile(net.statuses(*[p for p in ("living", "kitchen", "study") if p != pid]))
    for player in net.players.values():
        await player.settled()


@pytest.mark.parametrize("first", ["study", "living"])
@pytest.mark.parametrize("restarted", [False, True])
async def test_an_undone_group_stays_undone_when_a_member_that_missed_it_comes_back(tmp_path, first, restarted):
    """The review of 1.16.1: Study, off at the undo, came back with the
    group it kept and sent it to the others, now in no group; they took it,
    and Kitchen's own music was stopped for a group undone."""
    net = Net(tmp_path)
    living, kitchen, study = await _three(net)
    net.off.add("study")
    await living.undo()
    await kitchen.settled()
    if restarted:
        net.add(LIVING)  # what it owed Study is gone with the restart
    joined = len(net.applied["kitchen"])
    net.off.clear()
    await _rounds(net, first)
    assert [p.record for p in net.players.values()] == [None, None, None]
    assert net.applied["kitchen"][joined:] == [], "nothing put in force again on Kitchen"


@pytest.mark.parametrize("first", ["living", "kitchen"])
@pytest.mark.parametrize("restarted", [False, True])
async def test_a_member_that_left_while_the_leader_was_off_stays_out(tmp_path, first, restarted):
    """The review of 1.16.1 (C2): the leader off, Kitchen left to play on its
    own; the leader, back with the group it kept, sent it to Kitchen, which
    took it and stopped its own music."""
    net = Net(tmp_path)
    living, kitchen, study = await _three(net)
    net.off.add("living")
    left = await kitchen.leave()
    await kitchen.settled()
    if restarted:
        net.add(KITCHEN)
    joined = len(net.applied["kitchen"])
    net.off.clear()
    await _rounds(net, first)
    kitchen, living, study = (net.players[p] for p in ("kitchen", "living", "study"))
    assert kitchen.record is None and net.applied["kitchen"][joined:] == []
    assert living.record == study.record == left and left.ids() == ["living", "study"]


async def test_a_player_that_left_can_be_joined_to_the_same_group_again(tmp_path):
    net = Net(tmp_path)
    living, kitchen, study = await _three(net)
    await kitchen.leave()
    record = await living.join(KITCHEN)
    assert kitchen.record == record and record.ids() == ["living", "study", "kitchen"]
    await kitchen.leave()
    assert kitchen.record is None and living.record.ids() == ["living", "study"]


async def test_a_reflashed_member_is_given_the_group_again(tmp_path):
    """B10: nothing of the group on it, as on a new card."""
    net = Net(tmp_path)
    living, kitchen, study = await _three(net)
    for kept in tmp_path.glob("kitchen*"):
        kept.unlink()
    kitchen = net.add(KITCHEN)
    assert kitchen.record is None
    await living.reconcile(net.statuses("kitchen", "study"))
    assert kitchen.record == living.record and kitchen.record.has("kitchen")


async def test_the_leader_gone_leaves_the_others_grouped(tmp_path):
    # C2: the group is never undone by a player's absence alone.
    net = Net(tmp_path)
    living, kitchen, study = net.add(LIVING), net.add(KITCHEN), net.add(STUDY)
    await living.join(KITCHEN)
    await living.join(STUDY)
    net.off.add("living")
    await kitchen.reconcile({"study": {"id": "study", "group": g.summary(study.record)}})
    assert kitchen.record.leader == "living" and kitchen.record.ids() == ["living", "kitchen", "study"]
    # The next source started on one of them leads; the leader hears of it later.
    await study.lead()
    assert kitchen.record.leader == "study" and living.record.leader == "living"
    net.off.clear()
    await study.reconcile({"living": {"id": "living", "group": g.summary(living.record)},
                           "kitchen": {"id": "kitchen", "group": g.summary(kitchen.record)}})
    assert living.record.leader == "study"


def test_a_player_older_than_multiroom_is_no_member():
    assert g.member_of({"id": "x", "name": "Old", "host": "old.local"}) is None
    assert g.member_of({"id": "x", "name": "New", "host": "new.local", "multiroom": 1}) == \
        g.Member("x", "New", "new.local")


def test_the_all_slider_moves_every_member_the_same_share_of_its_own_travel():
    levels = {"living": 62, "kitchen": 48, "study": 35}  # mean 48.33
    up = g.step_levels(levels, 74.1667)  # half way from the mean to 100
    assert up == {"living": 81, "kitchen": 74, "study": 68}
    down = g.step_levels(levels, 24.1667)  # half way to 0
    assert down == {"living": 31, "kitchen": 24, "study": 18}
    assert g.step_levels(levels, 100) == {"living": 100, "kitchen": 100, "study": 100}
    assert g.step_levels(levels, 0) == {"living": 0, "kitchen": 0, "study": 0}
    # From the levels when the drag began, the way back gives them back.
    assert g.step_levels(levels, 48.3333) == levels


def test_a_member_at_the_top_does_not_hold_the_slider_back():
    """sofapi at 100 and the bar at 80: the mean follows the finger."""
    levels = {"sofa": 100, "bar": 80}
    for target in (91, 95, 99):
        moved = g.step_levels(levels, target)
        assert moved["sofa"] == 100
        assert abs(sum(moved.values()) / 2 - target) <= 0.5


def test_a_source_apps_volume_moves_the_others_the_same_share():
    # Spotify's slider takes the leader from 60 to 80, half its way up.
    assert g.follow_level(40, 60, 80) == 70
    assert g.follow_level(100, 60, 80) == 100
    # Down from 80 to 40, half its way to 0.
    assert g.follow_level(50, 80, 40) == 25
    assert g.follow_level(0, 80, 40) == 0
    assert g.follow_level(37, 0, 0) == 37


class Peers:
    def __init__(self, states, reachable):
        self.states, self.reachable = states, reachable


def test_the_view_puts_the_leader_first_and_means_the_variable_members():
    record = g.Record.new(LIVING, KITCHEN, STUDY)
    me = g.Live("kitchen", {"volume": {"percent": 48, "muted": False}, "fixed_output": False})
    peers = Peers({"living": {"volume": {"percent": 62, "muted": False}, "active": "lms",
                              "sources": [{"id": "lms", "name": "Lyrion"}],
                              "metadata": {"title": "Rempompi", "transport": "playing"}},
                   "study": {"fixed_output": True, "fixed_mute": False}},
                  {"living": True, "study": True})
    view = g.view(record, me, peers, mode="lyrion", joining=set(), screens={}, urls={})
    assert [m["id"] for m in view["members"]] == ["living", "kitchen", "study"]
    assert view["members"][0]["leads"] and view["members"][1]["me"]
    assert view["members"][2]["fixed"] and view["members"][2]["volume"] is None
    assert view["level"] == 55 and not view["muted"]
    assert view["source"]["name"] == "Lyrion" and view["title"] == "Rempompi"
    assert not view["silent"]


def test_the_leader_gone_makes_the_group_silent():
    record = g.Record.new(LIVING, KITCHEN)
    me = g.Live("kitchen", {"volume": {"percent": 42, "muted": False}})
    view = g.view(record, me, Peers({}, {"living": False}), mode="snapcast", joining=set(),
                  screens={}, urls={})
    assert view["silent"] and view["source"] is None
    assert not view["members"][0]["reachable"] and view["level"] == 42


async def test_a_member_is_told_before_the_player_asked_has_done_its_own_part(tmp_path):
    """guestpi, 2026-10-28: an undo reached the leader 27 s late, after the
    player asked had rewritten its own chain."""
    net = Net(tmp_path)
    living, kitchen = net.add(LIVING), net.add(KITCHEN)
    await living.join(KITCHEN)
    await living.settled()
    await kitchen.settled()
    slow = asyncio.Event()

    async def slow_apply(old, new):
        await slow.wait()
    kitchen._apply = slow_apply
    await kitchen.undo()
    assert living.record is None, "told at once"
    slow.set()
    await kitchen.settled()


@pytest.mark.parametrize("host", ["192.0.2.1\nLD_PRELOAD=/var/lib/gexis-core/pictures/x.so",
                                  "a b", "x.local/path?", "host\r", "-o", "h\x00"])
def test_a_member_s_host_is_a_name_or_an_address_and_nothing_else(host):
    """**The review of 1.16.1** (high): a record's host went into the
    snapclient's environment file as written, and a line break in it set
    `LD_PRELOAD` for a unit running as `pi`. A record naming one is not a
    group record."""
    with pytest.raises(ValueError):
        g.Member.from_json({"id": "x", "host": host})
    with pytest.raises(ValueError):
        g.Record.from_json({"id": "r", "revision": 1, "leader": "x", "members": [{"id": "x", "host": host}]})


@pytest.mark.parametrize("host", ["192.0.2.1", "sofapi.local", "living-room.local", "fe80::1", "[fe80::1%wlan0]", ""])
def test_names_and_addresses_still_make_members(host):
    assert g.Member.from_json({"id": "x", "host": host}).host == host


@pytest.mark.parametrize("restarted", [False, True])
async def test_a_member_removed_while_unreachable_learns_it_when_seen_again(tmp_path, restarted):
    """The review of 1.16.1: a record owed to a player taken out was sent
    only once the player that owed it was in no group, so a member removed
    as it dropped off went on playing the group's music."""
    net = Net(tmp_path)
    living, kitchen, study = net.add(LIVING), net.add(KITCHEN), net.add(STUDY)
    await living.join(KITCHEN)
    await living.join(STUDY)
    net.off.add("study")
    record = await living.remove("study")
    if restarted:
        living = net.add(LIVING)  # what it owed is gone with the restart
    net.off.clear()
    await living.reconcile(net.statuses("kitchen", "study"))
    await kitchen.reconcile(net.statuses("living", "study"))
    assert study.record is None
    assert living.record == kitchen.record == record


async def test_a_members_state_that_is_not_an_object_is_skipped():
    """ADR-0199 B7: a `/state` that is valid JSON but no object is not kept
    as the member's state; the next one is."""
    from aiohttp import web
    from aiohttp.test_utils import TestServer

    async def state(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_str("[1, 2]")
        await ws.send_str('{"active": "lms"}')
        await asyncio.sleep(5)
        return ws
    app = web.Application()
    app.router.add_get("/state", state)
    async with TestServer(app) as server:
        seen = []
        peers = g.Peers(lambda: seen.append(dict(peers.states)), lambda m: ("127.0.0.1", server.port))
        peers.follow([KITCHEN])
        for _ in range(200):
            if seen:
                break
            await asyncio.sleep(0.01)
        peers.stop()
        await asyncio.sleep(0)
        if peers._session is not None:
            await peers._session.close()
    assert seen and all(s.get("kitchen") == {"active": "lms"} for s in seen)
