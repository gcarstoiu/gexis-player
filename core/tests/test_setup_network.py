"""ADR-0104: when the device needs setup, and when the setup network opens."""
from __future__ import annotations

import asyncio

import pytest

from gexis_core import setup_network as sn


class FakeNM:
    """`nmcli` as far as the setup network asks it anything. `devices` is
    what `nmcli device` reports, and may be a list of reports to walk through
    one call at a time; `saved` maps SSID to connection name."""

    def __init__(self, *, devices=(), saved=None, in_range=(), hotspot_rc=0, up_rc=0):
        self.devices = devices if isinstance(devices, list) and devices and isinstance(devices[0], list) else [list(devices)]
        self.saved = dict(saved or {})
        self.in_range = set(in_range)
        self.hotspot_rc = hotspot_rc
        self.up_rc = up_rc
        self.calls: list[tuple] = []
        self.profiles: set[str] = set()
        self.unblocked = 0
        #: Set by `setup`, so the hotspot's moment can be read off the clock.
        self.clock = None
        self.hotspot_at = None

    async def __call__(self, *args, timeout=None):
        self.calls.append(args)
        if args[-1] == "device" and "DEVICE,TYPE,STATE,CONNECTION" in args:
            report = self.devices[0] if len(self.devices) == 1 else self.devices.pop(0)
            return 0, "\n".join(":".join(row) for row in report), ""
        if args[:4] == ("-t", "-f", "NAME,UUID,TYPE", "connection"):
            rows = [f"{name}:uuid-{name}:802-11-wireless" for name in self.saved.values()]
            rows += [f"{p}:uuid-{p}:802-11-wireless" for p in self.profiles]
            return 0, "\n".join(rows), ""
        if args[:3] == ("-t", "-f", "802-11-wireless.ssid"):
            name = args[-1].removeprefix("uuid-")
            ssid = next((s for s, n in self.saved.items() if n == name), name)
            return 0, f"802-11-wireless.ssid:{ssid}", ""
        if args[:4] == ("-t", "-f", "NAME", "connection"):
            return 0, "\n".join(sorted(self.profiles | set(self.saved.values()))), ""
        if args[:2] == ("-g", "IP4.ADDRESS"):
            return 0, "192.168.1.50/24\n", ""
        if args[:3] == ("device", "wifi", "hotspot"):
            if self.hotspot_at is None and self.clock is not None:
                self.hotspot_at = self.clock()
            if self.hotspot_rc == 0:
                self.profiles.add(sn.PROFILE)
            return self.hotspot_rc, "", "" if self.hotspot_rc == 0 else "Error: no AP mode"
        if args[:3] == ("connection", "delete", "uuid"):
            name = args[3].removeprefix("uuid-")
            self.profiles.discard(name)
            self.saved = {s: n for s, n in self.saved.items() if n != name}
            return 0, "", ""
        if args[:2] == ("connection", "delete"):
            self.profiles.discard(args[2])
            return 0, "", ""
        if args[:2] == ("connection", "add"):
            self.profiles.add(args[args.index("con-name") + 1])
            return 0, "", ""
        if args[:3] == ("connection", "up", sn.PROFILE):
            # The setup network brought up again as WPA2 only: not a join.
            return 0, "", ""
        if args[:2] == ("connection", "up"):
            return self.up_rc, "", "" if self.up_rc == 0 else "Error: secrets were required"
        if "list" in args and "--rescan" in args:
            return 0, "\n".join(sorted(self.in_range | {sn.SSID})), ""
        return 0, "", ""

    async def unblock(self):
        self.unblocked += 1
        self.calls.append(("rfkill", "unblock", "wifi"))

    #: ADR-0198 F20: whether every service but setup is closed to the setup
    #: network; None until asked.
    only_setup = None

    async def setup_only(self, on):
        self.only_setup = on
        self.calls.append(("setup-only", on))

    def did(self, *prefix):
        return [c for c in self.calls if c[: len(prefix)] == prefix]


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds
        # Yield, as a real sleep does, or a loop that only sleeps never lets
        # the test look at it.
        await asyncio.sleep(0)


def setup(tmp_path, nm, *, panel=True, carrier=False, stations=0, trial=None, screen_kept=False, headless=False):
    drm = tmp_path / "drm"
    (drm / "card1-HDMI-A-1").mkdir(parents=True)
    (drm / "card1-HDMI-A-1" / "status").write_text("connected\n" if panel else "disconnected\n")
    net = tmp_path / "net"
    (net / "eth0").mkdir(parents=True)
    (net / "eth0" / "carrier").write_text("1\n" if carrier else "0\n")
    trial_file = tmp_path / "trial"
    if trial is not None:
        trial_file.write_text(trial)
    clock = Clock()
    nm.clock = clock

    async def count():
        return stations() if callable(stations) else stations

    net = sn.SetupNetwork(
        run=nm, clock=clock, sleep=clock.sleep,
        marker=tmp_path / "setup-done",
        trial_file=trial_file, drm=drm, net_root=net, stations=count,
        unblock=nm.unblock, password_file=tmp_path / "setup-password",
        screen_kept=lambda: screen_kept, headless=lambda: headless,
    )
    # Never the build machine's own radios, nor its systemd.
    net._rfkill = tmp_path / "no-rfkill"
    net._setup_only = nm.setup_only
    return net, clock


WIFI_UP = [("wlan0", "wifi", "connected", "preconfigured"), ("lo", "loopback", "connected (externally)", "lo")]
NOTHING = [("wlan0", "wifi", "disconnected", "--"), ("eth0", "ethernet", "unavailable", "--")]
ETH_UP = [("eth0", "ethernet", "connected", "Wired connection 1"), ("wlan0", "wifi", "disconnected", "--")]


def run(coro):
    return asyncio.run(coro)


# -- needs setup (§2) ------------------------------------------------------


def test_a_saved_wifi_means_no_setup(tmp_path):
    assert not sn.needs_setup(1, tmp_path / "setup-done")


def test_the_marker_means_no_setup(tmp_path):
    (tmp_path / "setup-done").touch()
    assert not sn.needs_setup(0, tmp_path / "setup-done")


def test_nothing_saved_and_no_marker_needs_setup(tmp_path):
    assert sn.needs_setup(0, tmp_path / "setup-done")


# -- the decision at boot (§3) ---------------------------------------------


def test_a_provisioned_card_on_its_wifi_never_opens_the_network(tmp_path):
    nm = FakeNM(devices=WIFI_UP, saved={"Home": "preconfigured"})
    net, _ = setup(tmp_path, nm)
    run(net.run())
    assert not net.needed and net.status()["network"] == "online"
    assert not nm.did("device", "wifi", "hotspot")
    assert net.status()["address"] is None, "nothing to show a configured device"
    assert net.status()["panel"], "known from the start, not only once the network opens"


def test_ethernet_with_an_address_never_opens_the_network_even_when_setup_is_needed(tmp_path):
    """ADR-0031 amendment 8: setup runs over Ethernet, and there is no AP."""
    nm = FakeNM(devices=ETH_UP)
    net, _ = setup(tmp_path, nm, carrier=True)
    run(net.run())
    assert net.needed and net.status()["network"] == "online"
    assert not nm.did("device", "wifi", "hotspot")
    assert net.status()["address"] == "http://192.168.1.50:8090/", "the page is on the LAN"


def test_a_new_player_on_the_cable_has_its_wifi_radio_switched_on(tmp_path):
    """bedroompi, 2026-10-14: setup over the cable said "No networks found".
    A new card's Wi-Fi is blocked until a country is set (Raspberry Pi OS),
    and only opening the setup network unblocked it - which a cabled player
    never does. Setup's Wi-Fi step scans, so the radio is switched on."""
    nm = FakeNM(devices=ETH_UP)
    net, _ = setup(tmp_path, nm, carrier=True)
    run(net.run())
    assert net.needed and net.status()["network"] == "online"
    assert nm.unblocked, "rfkill unblocked"
    assert nm.did("radio", "wifi", "on")
    assert not nm.did("device", "wifi", "hotspot")


def test_a_configured_player_on_the_cable_leaves_its_radio_alone(tmp_path):
    nm = FakeNM(devices=ETH_UP, saved={"Home": "preconfigured"})
    net, _ = setup(tmp_path, nm, carrier=True)
    run(net.run())
    assert not net.needed
    assert not nm.did("radio", "wifi", "on")


def test_a_new_device_without_a_cable_opens_after_15_s_not_90(tmp_path):
    nm = FakeNM(devices=NOTHING)
    net, clock = setup(tmp_path, nm, stations=1)

    async def go():
        task = asyncio.create_task(net.run())
        while nm.hotspot_at is None:
            await asyncio.sleep(0)
        task.cancel()
        return nm.hotspot_at

    opened = run(go())
    assert sn.NEW_WAIT_S <= opened < sn.CONFIGURED_WAIT_S


def test_a_new_device_with_a_link_but_no_address_waits_the_90_s(tmp_path):
    nm = FakeNM(devices=NOTHING)
    net, clock = setup(tmp_path, nm, carrier=True, stations=1)

    async def go():
        task = asyncio.create_task(net.run())
        while nm.hotspot_at is None:
            await asyncio.sleep(0)
        task.cancel()
        return nm.hotspot_at

    assert run(go()) >= sn.CONFIGURED_WAIT_S


def test_a_configured_device_waits_90_s_for_its_wifi(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"})
    net, clock = setup(tmp_path, nm, stations=1)

    async def go():
        task = asyncio.create_task(net.run())
        while nm.hotspot_at is None:
            await asyncio.sleep(0)
        task.cancel()
        return nm.hotspot_at

    assert run(go()) >= sn.CONFIGURED_WAIT_S
    assert not net.needed, "a configured device needs the network, not setup"


def test_wifi_that_arrives_inside_the_90_s_keeps_the_network_closed(tmp_path):
    nm = FakeNM(devices=[NOTHING] * 10 + [WIFI_UP], saved={"Home": "preconfigured"})
    net, clock = setup(tmp_path, nm)
    run(net.run())
    assert net.status()["network"] == "online" and clock.now < sn.CONFIGURED_WAIT_S
    assert not nm.did("device", "wifi", "hotspot")


# -- the network itself ------------------------------------------------------


def test_the_profile_is_made_never_to_come_up_by_itself(tmp_path):
    nm = FakeNM(devices=NOTHING)
    net, _ = setup(tmp_path, nm)
    run(net.open())
    assert nm.did("connection", "modify", sn.PROFILE, "connection.autoconnect", "no")


def test_a_leftover_profile_is_deleted_at_startup(tmp_path):
    nm = FakeNM(devices=WIFI_UP, saved={"Home": "preconfigured"})
    nm.profiles.add(sn.PROFILE)
    net, _ = setup(tmp_path, nm)
    run(net.run())
    assert nm.did("connection", "delete", sn.PROFILE) and sn.PROFILE not in nm.profiles


def test_a_new_player_s_password_is_gexis_setup_with_or_without_a_panel(tmp_path):
    """George, 2026-10-18: one password on every player - kept for a new one
    by ADR-0178 decision 2."""
    for panel in (True, False):
        nm = FakeNM(devices=NOTHING)
        net, _ = setup(tmp_path / str(panel), nm, panel=panel, screen_kept=True)
        net._needed = True
        run(net.open())
        assert net.status()["password"] == "gexis-setup"


def test_a_player_already_set_up_with_a_screen_shows_a_password_of_its_own(tmp_path):
    """**ADR-0178 decision 2.** The printed password let anyone in range join
    the setup network of a player knocked off its Wi-Fi. A player already set
    up, with a screen kept and in use, makes one up, kept so it does not
    change under someone who read it before a restart."""
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"})
    net, _ = setup(tmp_path, nm, screen_kept=True)
    run(net.open())
    made = net.status()["password"]
    assert made != "gexis-setup" and len(made) == 8 and set(made) <= set(sn.PASSWORD_ALPHABET)
    assert any(made in call for call in nm.calls), "the network itself uses it"
    assert (tmp_path / "setup-password").stat().st_mode & 0o777 == 0o600
    again, _ = setup(tmp_path / "again", FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}), screen_kept=True)
    again._password_file = tmp_path / "setup-password"
    run(again.open())
    assert again.status()["password"] == made
    assert net.public_status()["password"] is None


@pytest.mark.parametrize("panel, kept, headless", [(False, True, False), (True, False, False), (True, True, True)])
def test_without_a_screen_in_use_a_set_up_player_keeps_gexis_setup(tmp_path, panel, kept, headless):
    """Nothing would show a made-up password: no screen connected, none kept
    (a dark one would hide it), or the player set to run without one."""
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"})
    net, _ = setup(tmp_path, nm, panel=panel, screen_kept=kept, headless=headless)
    run(net.open())
    assert net.status()["password"] == "gexis-setup"


def test_without_a_panel_the_password_is_the_fixed_one(tmp_path):
    nm = FakeNM(devices=NOTHING)
    net, _ = setup(tmp_path, nm, panel=False)
    run(net.open())
    assert net.status()["password"] == "gexis-setup" and not net.status()["panel"]


def test_the_password_is_shown_only_while_the_network_is_open(tmp_path):
    nm = FakeNM(devices=WIFI_UP, saved={"Home": "preconfigured"})
    net, _ = setup(tmp_path, nm)
    run(net.run())
    assert net.status()["password"] is None and net.status()["ssid"] is None


def test_a_network_that_does_not_come_up_says_why(tmp_path, caplog):
    """In a sentence on the panel, and in the system's words in the log
    (George, 2026-10-03: the raw line "needs to be fixed")."""
    nm = FakeNM(devices=NOTHING, hotspot_rc=4)
    net, _ = setup(tmp_path, nm)
    with caplog.at_level("WARNING"):
        run(net.open())
    assert net.status()["network"] == "failed"
    assert net.status()["reason"] == "Something stopped the player's Wi-Fi from starting."
    assert "no AP mode" in caplog.text


# -- the retry (§3, amendment 7) --------------------------------------------


def hold(net, nm, clock, until):
    async def go():
        task = asyncio.create_task(net.run())
        for _ in range(10_000):
            await asyncio.sleep(0)
            if until():
                break
        task.cancel()
    run(go())


def test_the_retry_rejoins_a_saved_network_in_range_when_nobody_is_on(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home", "Neighbour"})
    net, clock = setup(tmp_path, nm, stations=0)
    hold(net, nm, clock, lambda: net.status()["network"] == "online")
    assert net.status()["network"] == "online"
    assert nm.did("connection", "up", "preconfigured")
    assert clock.now >= sn.CONFIGURED_WAIT_S + sn.RETRY_S


def test_the_retry_never_scans_in_the_first_ten_minutes_of_a_phone_using_the_page(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home"})

    def phone():
        # The phone on the setup page, asking it something now and then.
        net.page_used()
        return 1

    net, clock = setup(tmp_path, nm, stations=phone)
    hold(net, nm, clock, lambda: clock.now > sn.CONFIGURED_WAIT_S + sn.SETUP_ACTIVE_S - sn.WATCH_S)
    assert net.status()["network"] == "open"
    assert not [c for c in nm.calls if "--rescan" in c]


def test_a_set_up_player_goes_home_within_ten_minutes_whoever_keeps_the_page_open(tmp_path):
    """**ADR-0178 decision 2.** A page asked something every so often held a
    player already set up on its setup network for as long as it was asked,
    its home Wi-Fi back or not."""
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home"})

    def phone():
        net.page_used()
        return 1

    net, clock = setup(tmp_path, nm, stations=phone)
    hold(net, nm, clock, lambda: net.status()["network"] == "online")
    assert nm.did("connection", "up", "preconfigured")
    assert clock.now <= sn.CONFIGURED_WAIT_S + sn.SETUP_ACTIVE_S + sn.RETRY_S


def test_a_phone_that_never_opened_the_page_does_not_hold_the_player(tmp_path):
    """George, 2026-10-12: a phone that joined the setup network by itself
    and never opened the page does not keep the player off its Wi-Fi - once
    it has had SETUP_ACTIVE_S to open it, since one that has just joined may
    be about to."""
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home"})
    net, clock = setup(tmp_path, nm, stations=1)
    hold(net, nm, clock, lambda: net.status()["network"] == "online")
    assert net.status()["network"] == "online"
    assert nm.did("connection", "up", "preconfigured")
    # Held while it may be about to - and, since ADR-0178 decision 2, no
    # longer than ten minutes from the setup network's opening.
    assert net._phone_since is not None
    assert clock.now >= min(net._phone_since, sn.CONFIGURED_WAIT_S) + sn.SETUP_ACTIVE_S


def test_a_phone_idle_on_the_page_for_ten_minutes_no_longer_holds(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home"})
    stopped = sn.CONFIGURED_WAIT_S + 2 * sn.RETRY_S

    def phone():
        if clock.now < stopped:
            net.page_used()
        return 1

    net, clock = setup(tmp_path, nm, stations=phone)
    hold(net, nm, clock, lambda: net.status()["network"] == "online")
    assert net.status()["network"] == "online"
    # Ten minutes from the setup network's opening at the most (ADR-0178).
    assert clock.now >= min(stopped, sn.CONFIGURED_WAIT_S) + sn.SETUP_ACTIVE_S


def test_the_page_counts_for_ten_minutes(tmp_path):
    """A phone that used the page 2 min ago holds; 10 min ago, it does not."""
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"})
    net, clock = setup(tmp_path, nm)
    net._state = "open"
    clock.now = 1000.0
    net.page_used()
    clock.now += 120
    assert net._page_in_use()
    clock.now = 1000.0 + sn.SETUP_ACTIVE_S
    assert not net._page_in_use()
    assert sn.SETUP_ACTIVE_S == 600


def test_the_page_used_before_the_setup_network_opened_does_not_count(tmp_path):
    """The Settings page on the home network, minutes before it was lost, is
    not somebody setting the player up."""
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"})
    net, clock = setup(tmp_path, nm)
    net._state = "online"
    net.page_used()
    net._state = "open"
    assert not net._page_in_use()


def test_a_saved_network_out_of_range_keeps_the_setup_network(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Neighbour"})
    net, clock = setup(tmp_path, nm, stations=0)
    hold(net, nm, clock, lambda: clock.now > sn.CONFIGURED_WAIT_S + 3 * sn.RETRY_S)
    assert net.status()["network"] == "open" and not [c for c in nm.did("connection", "up") if c[2] != sn.PROFILE]


def test_the_setup_network_seeing_itself_is_not_a_way_home(tmp_path):
    """Finding 099: the scan while hosting lists `gexis-setup`."""
    nm = FakeNM(devices=NOTHING, in_range=set())
    nm.saved = {}
    net, clock = setup(tmp_path, nm, stations=0)
    hold(net, nm, clock, lambda: clock.now > sn.NEW_WAIT_S + 2 * sn.RETRY_S)
    assert net.status()["network"] == "open" and not [c for c in nm.did("connection", "up") if c[2] != sn.PROFILE]


def test_a_failed_rejoin_opens_the_setup_network_again_with_the_reason(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home"}, up_rc=4)
    net, clock = setup(tmp_path, nm, stations=0)
    hold(net, nm, clock, lambda: len([c for c in nm.did("connection", "up") if c[2] != sn.PROFILE]) == 1
         and net.status()["network"] == "open")
    assert net.status()["network"] == "open"
    assert net.status()["reason"] == "The password was not accepted."
    assert net.status()["failed"] == "Home"


# -- the trial ---------------------------------------------------------------


def test_a_trial_opens_the_network_over_working_wifi_and_is_read_once(tmp_path):
    nm = FakeNM(devices=WIFI_UP, saved={"Home": "preconfigured"}, in_range={"Home"})
    net, clock = setup(tmp_path, nm, stations=0, trial="retry=60\n")
    hold(net, nm, clock, lambda: net.status()["network"] == "online")
    assert nm.did("device", "wifi", "hotspot"), "the trial opens it with the Wi-Fi up"
    assert nm.did("connection", "up", "preconfigured"), "the retry gives the Wi-Fi back"
    # The fake clock is advanced by every task's sleep, the phone watcher's
    # included, so it runs a little ahead of a real one.
    assert clock.now == pytest.approx(60.0, abs=2 * sn.PHONES_EVERY_S)
    assert not (tmp_path / "trial").exists()


def test_a_trial_retry_is_never_shorter_than_30_s(tmp_path):
    (tmp_path / "t").write_text("retry=1\n")
    assert sn.read_trial(tmp_path / "t") == 30.0
    (tmp_path / "t").write_text("\n")
    assert sn.read_trial(tmp_path / "t") == sn.RETRY_S
    assert sn.read_trial(tmp_path / "missing") is None


def test_online_ignores_loopback_and_the_setup_network():
    assert sn.online([("lo", "loopback", "connected (externally)", "lo")]) is None
    assert sn.online([("wlan0", "wifi", "connected", sn.PROFILE)]) is None
    assert sn.online([("wlan0", "wifi", "connecting (getting IP configuration)", "Home")]) is None
    assert sn.online(ETH_UP) == "eth0"


# -- what is published (§5) --------------------------------------------------


def test_the_broadcast_follows_the_network_and_never_carries_the_password(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home"})
    seen = []
    net, clock = setup(tmp_path, nm, stations=0)
    net._on_change = seen.append
    hold(net, nm, clock, lambda: net.status()["network"] == "online")
    states = [s["network"] for s in seen]
    # The channel turning while nobody joins is broadcast too (ROTATE_S), the
    # network staying open.
    assert [x for i, x in enumerate(states) if i == 0 or x != states[i - 1]] == ["waiting", "open", "joining", "online"]
    assert all(s["password"] is None for s in seen)
    assert seen[1]["ssid"] == sn.SSID and seen[1]["address"] == "http://10.42.0.1:8090/"


def test_the_state_store_refuses_a_password():
    from gexis_core.state import StateStore

    store = StateStore({})
    with pytest.raises(ValueError):
        store.set_setup({"network": "open", "password": "naccw4n2"})
    store.set_setup({"network": "open", "password": None})
    assert store.state.to_json()["setup"]["network"] == "open"


def test_the_reason_is_networkmanagers_error_line_not_its_hint():
    """Found on gexis, 2026-09-28: the last line is a hint to run journalctl."""
    err = ("Error: Connection activation failed: The Wi-Fi network could not be found\n"
           "Hint: use 'journalctl -xe NM_CONNECTION=c936 + NM_DEVICE=wlan0' to get more details.")
    assert sn.join_reason(4, err) == "No network with that name is in range."
    err = ("Error: Connection activation failed: The base network connection was interrupted\n"
           "Hint: use 'journalctl -xe NM_CONNECTION=c936 + NM_DEVICE=wlan0' to get more details.")
    assert sn.join_reason(4, err) == "The base network connection was interrupted."
    wrong = ("Warning: password for '802-11-wireless-security.psk' not given in 'passwd-file' and nmcli cannot ask without '--ask' option.\n"
             "Error: Connection activation failed: Secrets were required, but not provided")
    assert sn.join_reason(4, wrong) == "The password was not accepted."
    assert sn.join_reason(124, "") == "It took too long. The network may be out of range."


def test_the_radio_is_switched_on_before_the_network_on_2_4_ghz(tmp_path):
    """Found on the first blank card, 2026-09-29: Raspberry Pi OS keeps Wi-Fi
    blocked until a country is set, and a new device has none."""
    nm = FakeNM(devices=NOTHING)
    net, _ = setup(tmp_path, nm)
    run(net.open())
    order = [c[:3] for c in nm.calls]
    assert order.index(("rfkill", "unblock", "wifi")) < order.index(("device", "wifi", "hotspot"))
    assert order.index(("radio", "wifi", "on")) < order.index(("device", "wifi", "hotspot"))
    hotspot = nm.did("device", "wifi", "hotspot")[0]
    assert hotspot[hotspot.index("band") + 1] == "bg", "nothing on 5 GHz before a country is known"


UNAVAILABLE = [("wlan0", "wifi", "unavailable", "--"), ("eth0", "ethernet", "unavailable", "--")]


def test_the_hotspot_waits_for_wlan0_to_become_available(tmp_path):
    """The second blank card, 2026-09-29: unblocked is not ready."""
    nm = FakeNM(devices=[UNAVAILABLE, UNAVAILABLE, UNAVAILABLE, NOTHING])
    net, clock = setup(tmp_path, nm)
    run(net.open())
    assert net.status()["network"] == "open"
    assert nm.hotspot_at == pytest.approx(3.0), "asked only once wlan0 was out of unavailable"


def test_a_radio_that_never_comes_says_so_on_the_panel(tmp_path):
    nm = FakeNM(devices=UNAVAILABLE, hotspot_rc=10)
    net, clock = setup(tmp_path, nm)
    rf = tmp_path / "rfkill" / "rfkill1"
    rf.mkdir(parents=True)
    (rf / "type").write_text("wlan\n"); (rf / "soft").write_text("1\n"); (rf / "hard").write_text("0\n")
    net._rfkill = tmp_path / "rfkill"
    run(net.open())
    assert clock.now == pytest.approx(sn.WLAN_READY_S)
    assert net.status()["network"] == "failed"
    assert net.status()["reason"] == "The player's Wi-Fi is switched off.", \
        "a sentence on the panel; the system's line is in the log (George, 2026-10-03)"


def test_why_the_setup_network_did_not_start_reads_as_a_sentence():
    assert sn.start_failure("unavailable", "rfkill soft=1 hard=0") == "The player's Wi-Fi is switched off."
    assert sn.start_failure("missing", "rfkill unknown").startswith("No Wi-Fi was found on the player.")
    assert sn.start_failure("disconnected", "rfkill soft=0 hard=0") == \
        "Something stopped the player's Wi-Fi from starting."
    for text in (sn.start_failure(r, f) for r in ("missing", "x") for f in ("rfkill unknown", "rfkill soft=0 hard=0")):
        assert "rfkill" not in text and "wlan0" not in text and "Error" not in text


def test_a_setup_network_that_did_not_start_is_tried_again_within_seconds(tmp_path):
    nm = FakeNM(devices=NOTHING, hotspot_rc=10)
    net, clock = setup(tmp_path, nm, stations=0)

    async def go():
        task = asyncio.create_task(net.run())
        for _ in range(10_000):
            await asyncio.sleep(0)
            if len(nm.did("device", "wifi", "hotspot")) == 2:
                break
        task.cancel()

    run(go())
    first, second = [i for i, c in enumerate(nm.calls) if c[:3] == ("device", "wifi", "hotspot")][:2]
    assert len(nm.did("device", "wifi", "hotspot")) == 2
    assert clock.now < sn.NEW_WAIT_S + 3 * sn.FAILED_RETRY_S < sn.RETRY_S, "not the five-minute retry"


def test_the_panel_follows_phones_joining_and_the_page_opening(tmp_path):
    """George, 2026-09-29: a step for joining, a moment for "connected", a
    step for the page. The core says which: phones on, page opened."""
    on = {"n": 0}
    nm = FakeNM(devices=NOTHING)
    net, clock = setup(tmp_path, nm, stations=lambda: on["n"])
    seen = []
    net._on_change = seen.append

    async def go():
        task = asyncio.create_task(net.run())
        async def until(pred):
            for _ in range(10_000):
                await asyncio.sleep(0)
                if pred():
                    return
            raise AssertionError("never")
        await until(lambda: net.status()["network"] == "open")
        assert net.status()["phones"] == 0 and not net.status()["page_opened"]
        on["n"] = 1
        await until(lambda: net.status()["phones"] == 1)
        net.page_opened()
        assert net.status()["page_opened"]
        on["n"] = 0
        await until(lambda: net.status()["phones"] == 0)
        assert not net.status()["page_opened"], "the last phone leaving starts over"
        task.cancel()

    run(go())
    assert all(s["password"] is None for s in seen)


def test_a_phone_counts_as_joined_only_once_it_has_an_address(tmp_path):
    """George, 2026-09-29: "Phone connected" showed before the phone itself
    did. Associated is not enough; a lease is."""
    leases = tmp_path / "leases"
    leases.write_text("1790000000 aa:bb:cc:dd:ee:01 10.42.0.228 Pixel-10-Pro 01:aa\n"
                      "0 aa:bb:cc:dd:ee:02 10.42.0.9 Laptop *\n")
    assert sn.leased_macs(leases, now=1789999999) == {"aa:bb:cc:dd:ee:01", "aa:bb:cc:dd:ee:02"}
    assert sn.leased_macs(leases, now=1790000001) == {"aa:bb:cc:dd:ee:02"}, "an expired lease is no one"
    assert sn.leased_macs(tmp_path / "missing", now=0) == set()

    net, _ = setup(tmp_path, FakeNM(devices=NOTHING))
    net._leases = leases
    async def macs(): return {"aa:bb:cc:dd:ee:01", "aa:bb:cc:dd:ee:03"}
    net._station_macs = macs
    import time as _t
    orig = _t.time
    try:
        _t.time = lambda: 1789999999
        assert run(net._ready_phones()) == 1, "associated without a lease is not yet joined"
    finally:
        _t.time = orig


def test_the_setup_network_offers_wpa2_only(tmp_path):
    """George's bar player, 2026-10-09: a phone preferring WPA3 could not
    join - the Pi's firmware fails WPA3's handshake as an access point. The
    hotspot is set to management-frame protection off, which leaves WPA2,
    and brought up again with it."""
    nm = FakeNM(devices=NOTHING)
    net, _ = setup(tmp_path, nm)
    run(net.open())
    hotspot = nm.calls.index(next(c for c in nm.calls if c[:3] == ("device", "wifi", "hotspot")))
    pmf = nm.calls.index(("connection", "modify", sn.PROFILE, "802-11-wireless-security.pmf", "disable"))
    up = nm.calls.index(("connection", "up", sn.PROFILE))
    assert hotspot < pmf < up


# -- ADR-0134: a network lost after boot -----------------------------------


def watching(net, clock, until, limit=4000.0):
    async def go():
        task = asyncio.create_task(net.watch())
        for _ in range(100_000):
            await asyncio.sleep(0)
            if until() or clock.now > limit:
                break
        task.cancel()
    run(go())


def online_player(tmp_path, nm, **kw):
    net, clock = setup(tmp_path, nm, **kw)
    net._needed = False
    net._state = "online"
    return net, clock


def test_two_minutes_without_a_network_after_boot_opens_the_setup_network(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"})
    net, clock = online_player(tmp_path, nm)
    watching(net, clock, lambda: nm.hotspot_at is not None)
    assert nm.hotspot_at is not None
    assert sn.LOST_S <= nm.hotspot_at <= sn.LOST_S + 2 * sn.WATCH_S
    assert net.status()["network"] == "open"


def test_a_short_drop_after_boot_leaves_the_setup_network_closed(tmp_path):
    drop = [NOTHING] * 4 + [WIFI_UP]          # a minute away, then back
    nm = FakeNM(devices=drop, saved={"Home": "preconfigured"})
    net, clock = online_player(tmp_path, nm)
    watching(net, clock, lambda: False, limit=600.0)
    assert nm.hotspot_at is None and net.status()["network"] == "online"


def test_the_watch_leaves_a_join_and_an_unfinished_setup_alone(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"})
    net, clock = online_player(tmp_path, nm)
    net._busy = True                            # a join from Settings
    watching(net, clock, lambda: False, limit=600.0)
    assert nm.hotspot_at is None
    nm2 = FakeNM(devices=NOTHING)
    net2, clock2 = online_player(tmp_path / "new", nm2)
    net2._needed = True                         # setup still running
    watching(net2, clock2, lambda: False, limit=600.0)
    assert nm2.hotspot_at is None


def test_after_the_setup_network_opens_a_saved_network_in_range_is_rejoined(tmp_path):
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home"})
    net, clock = online_player(tmp_path, nm)
    watching(net, clock, lambda: nm.hotspot_at is not None and net.status()["network"] == "online")
    assert nm.hotspot_at is not None and nm.did("connection", "up", "preconfigured")
    assert net.status()["network"] == "online"


def test_a_phone_on_a_reopened_setup_network_gets_its_own_grace(tmp_path):
    """Finding 125 #19: a phone left on the setup network last time kept the
    moment it was first seen; hours later the network reopened and a phone
    that had just joined was cut off at the first retry, not given its
    SETUP_ACTIVE_S."""
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured"}, in_range={"Home"})
    net, clock = online_player(tmp_path, nm, stations=1)
    # What the last time the setup network was open left behind, hours ago.
    net._phone_since = net._page_used_at = -4 * 3600.0
    watching(net, clock, lambda: nm.hotspot_at is not None and clock.now > nm.hotspot_at + sn.RETRY_S + sn.WATCH_S)
    assert nm.hotspot_at is not None and clock.now > nm.hotspot_at + sn.RETRY_S
    assert not nm.did("connection", "up", "preconfigured")
    assert net.status()["network"] == "open"


# -- the cable coming back (review, 2026-10-12) -----------------------------


def cable_back(net, nm, clock, *, after, limit=3000.0):
    """Run the boot decision with no network, then give the cable its address
    `after` seconds once the setup network is open."""
    async def go():
        task = asyncio.create_task(net.run())
        opened_at = None
        for _ in range(100_000):
            await asyncio.sleep(0)
            if opened_at is None and net.status()["network"] == "open":
                opened_at = clock.now
            if opened_at is not None and clock.now >= opened_at + after:
                nm.devices = [list(ETH_UP)]
            if task.done() or clock.now > limit:
                break
        task.cancel()
        return opened_at
    return run(go())


def test_a_configured_player_whose_cable_comes_back_closes_the_setup_network(tmp_path):
    """An Ethernet-only player that booted before its router (or lost the
    network for two minutes): the setup network opened, and only a saved
    Wi-Fi in range ever closed it - so with none it stayed 'open' until a
    reboot, and every phone on the LAN got the setup page."""
    nm = FakeNM(devices=NOTHING)
    (tmp_path / "setup-done").touch()
    net, clock = setup(tmp_path, nm, stations=0)
    opened_at = cable_back(net, nm, clock, after=60.0)
    assert opened_at is not None
    assert net.status()["network"] == "online" and net.status()["ssid"] is None
    assert nm.did("connection", "delete", sn.PROFILE)[-1:], "the setup network is taken down"
    assert clock.now <= opened_at + 60.0 + 2 * sn.WATCH_S, "within seconds, not the five-minute retry"


def test_the_cable_coming_back_does_not_cut_off_a_phone_doing_first_setup(tmp_path):
    """A new player: a phone on the setup network may be half-way through
    setup, so the setup network stays while one is on it."""
    nm = FakeNM(devices=NOTHING)
    net, clock = setup(tmp_path, nm, stations=1)
    cable_back(net, nm, clock, after=30.0, limit=1500.0)
    assert net.status()["network"] == "open"


def test_a_new_player_with_nobody_on_the_setup_network_moves_to_the_cable(tmp_path):
    nm = FakeNM(devices=NOTHING)
    net, clock = setup(tmp_path, nm, stations=0)
    cable_back(net, nm, clock, after=30.0)
    assert net.needed and net.status()["network"] == "online"
    assert net.status()["address"] == "http://192.168.1.50:8090/", "setup carries on over the cable"



def test_a_failed_join_during_setup_over_ethernet_stays_on_the_cable(tmp_path):
    """A mistyped Wi-Fi password during setup over the cable opened the setup
    network with nothing to retry it, and Finish without Wi-Fi was then
    refused because the state was no longer 'online'."""
    nm = FakeNM(devices=ETH_UP, up_rc=4)
    net, clock = setup(tmp_path, nm, carrier=True)
    run(net.run())

    async def go():
        return await net.join_new("Home", "wrongpass", hold=True)
    joined, reason = run(go())
    assert not joined and reason == "The password was not accepted."
    assert not nm.did("device", "wifi", "hotspot"), "no setup network on a cabled player"
    status = net.status()
    assert status["network"] == "online" and status["needed"]
    assert status["address"] == "http://192.168.1.50:8090/"
    assert status["failed"] == "Home" and status["reason"] == reason


def _edid(clock_mhz):
    """An EDID whose first detailed timing has this pixel clock."""
    e = bytearray(128)
    v = round(clock_mhz * 100)
    e[54], e[55] = v & 0xFF, v >> 8
    return bytes(e)


def _screen(tmp_path, name, clock_mhz, status="connected"):
    d = tmp_path / "drm" / f"card1-{name}"
    d.mkdir(parents=True)
    (d / "status").write_text(status + "\n")
    (d / "edid").write_bytes(_edid(clock_mhz) if clock_mhz else b"")
    return tmp_path / "drm"


def test_the_bar_s_screen_moves_the_setup_network_off_channel_6(tmp_path):
    """George's bar, 2026-10-15: the 11.9" panel's 59.4 MHz has a multiple
    at 2435.4 MHz, 1.6 MHz from channel 6, and the phone could not join;
    on channel 1, with the display on, it joined at once."""
    drm = _screen(tmp_path, "HDMI-A-1", 59.4)
    assert sn.pixel_clocks(drm) == [59.4]
    assert sn.quiet_channel(sn.pixel_clocks(drm)) in (1, 11)


def test_sofapi_s_panel_keeps_channel_6_and_never_11(tmp_path):
    """sofapi's 77.0 MHz panel: 27 MHz clear of channel 6, 2 MHz from 11."""
    drm = _screen(tmp_path, "HDMI-A-1", 77.0)
    assert sn.quiet_channel(sn.pixel_clocks(drm)) == 6


def test_no_screen_or_no_edid_keeps_channel_6(tmp_path):
    assert sn.quiet_channel(sn.pixel_clocks(tmp_path / "none")) == 6
    drm = _screen(tmp_path, "HDMI-A-1", None)
    assert sn.pixel_clocks(drm) == []
    assert sn.quiet_channel([]) == 6


def test_every_connected_screen_counts_and_a_disconnected_one_does_not(tmp_path):
    drm = _screen(tmp_path, "HDMI-A-1", 59.4)
    _screen(tmp_path, "HDMI-A-2", 77.0, status="disconnected")
    assert sn.pixel_clocks(drm) == [59.4]


def test_the_hotspot_is_raised_on_the_quiet_channel(tmp_path):
    nm = FakeNM(devices=NOTHING)
    net, _ = setup(tmp_path, nm, stations=1)
    drm = _screen(tmp_path / "bar", "HDMI-A-1", 59.4)
    net._drm = drm
    run(net.open())
    hotspot = next(c for c in nm.calls if "hotspot" in c)
    assert hotspot[hotspot.index("channel") + 1] in ("1", "11")


# -- the channel turns when nobody joins (ADR-0031, George 2026-10-15) ------


def test_the_channels_are_tried_quiet_first_then_by_clearance():
    """Finding 126: the bar's 59.4 MHz jams channel 6; sofapi's 77.0 MHz
    jams 11. The quiet one first, the one the screen jams last."""
    bar, sofa = sn.channel_order([59.4]), sn.channel_order([77.0])
    assert sorted(bar) == sorted(sofa) == [1, 6, 11]
    assert bar[-1] == 6 and sofa[-1] == 11
    assert bar[0] == sn.quiet_channel([59.4]) and sofa[0] == sn.quiet_channel([77.0])
    assert sn.channel_order([]) == [6, 1, 11], "nothing known: NetworkManager's own 6 first, as before"


def _open_and_watch(tmp_path, on, until):
    nm = FakeNM(devices=NOTHING)
    net, clock = setup(tmp_path, nm, stations=lambda: on["n"])
    net._wall = lambda: 1_000.0 + clock.now
    seen = []
    net._on_change = seen.append

    async def go():
        task = asyncio.create_task(net.run())
        for _ in range(20_000):
            await asyncio.sleep(0)
            if until(net, clock):
                break
        task.cancel()

    run(go())
    return net, nm, clock, seen


def test_with_nobody_joined_the_channel_turns_every_two_minutes(tmp_path):
    on = {"n": 0}
    channels = []

    def until(net, clock):
        c = net.status()["channel"]
        if c is not None and (not channels or channels[-1][0] != c):
            channels.append((c, clock.now, net.status()["rotate_at"]))
        return len(channels) >= 4

    net, nm, clock, seen = _open_and_watch(tmp_path, on, until)
    order = [c for c, _, _ in channels]
    assert order == [6, 1, 11, 6], "nothing known about the screen: 6, 1, 11 and round again"
    gaps = [b[1] - a[1] for a, b in zip(channels, channels[1:])]
    assert all(sn.ROTATE_S <= g < sn.ROTATE_S + 3 for g in gaps), gaps
    # The panel's countdown: a wall-clock deadline two minutes after each turn
    # (seen up to a WATCH_S sleep of the loop after the turn itself).
    assert all(sn.ROTATE_S - sn.WATCH_S <= rotate_at - 1_000.0 - at <= sn.ROTATE_S for _, at, rotate_at in channels), channels
    assert nm.did("connection", "modify", sn.PROFILE, "802-11-wireless.channel", "1")
    assert all(s["password"] is None for s in seen)


def test_a_phone_that_joins_keeps_the_channel_and_stops_the_countdown(tmp_path):
    on = {"n": 0}

    def until(net, clock):
        if net.status()["network"] == "open" and clock.now > sn.CONFIGURED_WAIT_S + 30:
            on["n"] = 1
        return clock.now > sn.CONFIGURED_WAIT_S + 3 * sn.ROTATE_S

    net, nm, clock, _ = _open_and_watch(tmp_path, on, until)
    status = net.status()
    assert status["phones"] == 1 and status["channel"] == 6
    assert status["rotate_at"] is None, "no countdown once a phone is on"
    assert not nm.did("connection", "modify", sn.PROFILE, "802-11-wireless.channel")


def test_the_channel_and_countdown_show_only_while_the_network_is_open(tmp_path):
    net, _ = setup(tmp_path, FakeNM(devices=NOTHING))
    assert net.status()["channel"] is None and net.status()["rotate_at"] is None
    net._channel_now, net._rotate_at, net._rotate_wall = 6, 10.0, 1_120.0
    net._state = "joining"
    assert net.status()["channel"] is None and net.status()["rotate_at"] is None
    net._state = "open"
    assert net.status()["channel"] == 6 and net.status()["rotate_at"] == 1_120.0


# -- ADR-0198 F20: the setup network reaches only setup ---------------------


def test_every_service_but_setup_is_closed_to_the_setup_network_while_it_is_up(tmp_path):
    nm = FakeNM(devices=NOTHING)
    net, _ = setup(tmp_path, nm)
    run(net.open())
    hotspot = nm.calls.index(next(c for c in nm.calls if c[:3] == ("device", "wifi", "hotspot")))
    assert ("setup-only", True) in nm.calls[:hotspot], "closed before anyone can join"
    assert nm.only_setup is True
    run(net.close())
    assert nm.only_setup is False


def test_a_setup_network_that_did_not_come_up_leaves_nothing_closed(tmp_path):
    nm = FakeNM(devices=NOTHING, hotspot_rc=10)
    net, _ = setup(tmp_path, nm)
    run(net.open())
    assert net.status()["network"] == "failed" and nm.only_setup is False


class _ChannelRefused(FakeNM):
    async def __call__(self, *args, timeout=None):
        if args[:3] == ("connection", "up", sn.PROFILE):
            self.calls.append(args)
            return 4, "", "Error: no AP mode"
        return await super().__call__(*args, timeout=timeout)


def test_a_channel_that_did_not_come_back_leaves_nothing_closed(tmp_path):
    nm = _ChannelRefused(devices=NOTHING)
    net, _ = setup(tmp_path, nm)
    net._state, net._channel_now, nm.only_setup = "open", 6, True
    run(net._rotate())
    assert net.status()["network"] == "failed" and nm.only_setup is False


def test_a_start_opens_what_a_stopped_core_left_closed(tmp_path):
    nm = FakeNM(devices=WIFI_UP, saved={"Home": "preconfigured"})
    nm.only_setup = True
    net, _ = setup(tmp_path, nm)
    run(net.run())
    assert net.status()["network"] == "online" and nm.only_setup is False


def test_the_setup_network_carries_no_ipv6(tmp_path):
    """Its IPv4 range is what the services are closed to; the setup page is
    reached at `ADDRESS`."""
    nm = FakeNM(devices=NOTHING)
    net, _ = setup(tmp_path, nm)
    run(net.open())
    off = nm.calls.index(("connection", "modify", sn.PROFILE, "ipv6.method", "disabled"))
    assert off < nm.calls.index(("connection", "up", sn.PROFILE))


def test_the_deny_is_on_every_service_and_only_its_own():
    """system.slice holds no list of its own, so emptying it takes nothing
    else away; set again, it is emptied first so it never grows."""
    head = ["systemctl", "--no-ask-password", "set-property", "--runtime", "system.slice", "IPAddressDeny="]
    assert sn.setup_only_command(True) == head + [f"IPAddressDeny={sn.SETUP_RANGE}"]
    assert sn.setup_only_command(False) == head


def test_only_the_setup_page_and_networkmanager_are_let_through():
    """The core serves the setup page; NetworkManager's dnsmasq gives the
    phone its address and answers its DNS."""
    import ipaddress
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    files = root / "image/stage-gexis/03-core/files"
    assert ipaddress.ip_address(sn.ADDRESS) in ipaddress.ip_network(sn.SETUP_RANGE)
    allow = f"IPAddressAllow={sn.SETUP_RANGE}\n"
    assert allow in (files / "gexis-core.service").read_text()
    assert allow in (files / "gexis-setup-network.conf").read_text()
    build = (root / "packaging/core/build.sh").read_text()
    assert "/usr/lib/systemd/system/NetworkManager.service.d/gexis-setup-network.conf" in build


def test_a_join_from_setup_changes_only_the_profile_it_made(tmp_path):
    """ADR-0199 D4: a network typed with the name of another profile - the
    image's "preconfigured", the cable's, or one Settings saved under the
    network's own name - leaves that profile alone, joined or not."""
    nm = FakeNM(devices=NOTHING, saved={"Home": "preconfigured", "Office": "Office"}, up_rc=4)
    net, _ = setup(tmp_path, nm)
    net._state = "open"

    async def go(ssid):
        return await net.join_new(ssid, "wrongpass", hold=True)
    for typed in ("preconfigured", "Wired connection 1", "Office"):
        joined, _ = run(go(typed))
        assert not joined
    deleted = [c for c in nm.did("connection", "delete") if c[2:] != (sn.PROFILE,)]
    assert deleted and all(c[3].startswith("uuid-" + sn.join_profile("")) for c in deleted), deleted
    assert nm.saved == {"Home": "preconfigured", "Office": "Office"}
    assert not any(p.startswith(sn.join_profile("")) for p in nm.profiles), "a failed join keeps nothing"


def test_a_second_join_from_setup_replaces_its_own_profile(tmp_path):
    nm = FakeNM(devices=NOTHING)
    net, _ = setup(tmp_path, nm)
    for _ in range(2):
        joined, _ = run(net.join_new("Home", "hunter22", hold=True))
        assert joined
    assert [p for p in nm.profiles if p != sn.PROFILE] == [sn.join_profile("Home")]
    add = nm.did("connection", "add")[-1]
    assert add[add.index("con-name") + 1] == sn.join_profile("Home") and add[add.index("ssid") + 1] == "Home"
