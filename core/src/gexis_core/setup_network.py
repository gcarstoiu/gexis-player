# SPDX-License-Identifier: GPL-3.0-or-later
"""**Setup mode and the setup network** (ADR-0031, ADR-0104).

Two questions, kept apart (ADR-0104 §1). *Does the device need setup* is a fact
about its configuration: no saved Wi-Fi and no `setup-done` marker. *Does it
need the setup network* is a fact about the radio right now: a configured
device that cannot reach its Wi-Fi at boot needs the network and not setup, and
a new device on Ethernet needs setup and not the network.

**At boot only.** A device that loses its Wi-Fi while running stays as it is
until it is restarted (George, 2026-09-28: *"Restarting is the way"*).

**One radio.** The setup network takes `wlan0` from the home Wi-Fi, so it
opens only when there is no home Wi-Fi to take it from, and a retry every five
minutes gives it back when a saved network comes into range - only while no
phone is on it, so nobody's setup is cut off (ADR-0031 amendment 7). A phone
counts only while someone is using the setup page (George, 2026-10-12).

**A trial on a configured device** (gexis has no Ethernet, ADR-0031's
Testing): `/run/gexis-setup-trial` present at startup opens the setup network
whatever the radio is doing. It is read once and deleted, it is in `/run` so a
reboot forgets it anyway, and the retry is what gives the home Wi-Fi back. A line `retry=<seconds>` in it
shortens the retry for the trial.
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
from pathlib import Path

from gexis_core import wifi
from gexis_core.wifi import join_reason

logger = logging.getLogger(__name__)

SSID = "gexis-setup"
#: The profile's name, which is also the network's. One name to look for when
#: a crash leaves it behind.
PROFILE = SSID


def join_profile(ssid: str) -> str:
    """**The profile a join from setup saves** (ADR-0199 D4): a name of its
    own, so a later join replaces only it - never one the image, Settings or
    the cable keeps, whatever network name is typed."""
    return f"gexis-wifi {ssid}"
#: **The setup network's password** (George, 2026-10-18: one for every
#: player): the network's own name, which WPA2's 8-63 characters allow
#: (amendment 1). Until then a player with a confirmed screen made one up and
#: showed it on the panel (ADR-0109 decision 5); a freshly flashed card never
#: had a confirmed screen, so it was the fixed one anyway.
PASSWORD = "gexis-setup"
#: **A player already set up, with a screen in use, makes one up again**
#: (ADR-0178 decision 2): the printed one let anyone in range join the setup
#: network of a player knocked off its Wi-Fi for two minutes. Read off a
#: screen and typed on a phone: no `0 o 1 l`, no capitals.
PASSWORD_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"
PASSWORD_LENGTH = 8
#: NetworkManager's shared mode hands this address to the device.
ADDRESS = "10.42.0.1"
#: **ADR-0198 F20: while the setup network is up it reaches only setup.**
#: Its addresses are denied to every service on `system.slice`; the core's
#: unit (the setup page) and NetworkManager's (DHCP and DNS) allow them.
SETUP_RANGE = "10.42.0.0/24"

STATE_DIR = Path("/var/lib/gexis")
DONE_MARKER = STATE_DIR / "setup-done"
PASSWORD_FILE = STATE_DIR / "setup-password"
TRIAL_FILE = Path("/run/gexis-setup-trial")
DRM = Path("/sys/class/drm")
IFACE = "wlan0"

#: George, 2026-09-28: 90 s at boot for a configured device.
CONFIGURED_WAIT_S = 90.0
#: A new device has nothing to wait for but a cable's link (ADR-0104 §3).
NEW_WAIT_S = 15.0
#: While open and nobody is on it, look for the saved networks this often.
RETRY_S = 300.0
POLL_S = 2.0

#: **ADR-0134: a network lost after boot.** How often the online player looks,
#: and how long without a network before the setup network opens as it does
#: at boot (George, 2026-10-11: "Yes, after 2 minutes"). A Wi-Fi roam passes
#: in less, and so does a join from Settings: `wifi.join` gives up at 45 s.
WATCH_S = 15.0
LOST_S = 120.0
#: After switching the radio on: how long to wait for NetworkManager to call
#: `wlan0` usable before asking it for the hotspot anyway.
WLAN_READY_S = 20.0
#: A setup network that did not start is tried again this soon, not at the
#: five-minute retry: nobody can set the device up until it is up.
FAILED_RETRY_S = 15.0
#: How often the panel's step follows the phones on the setup network.
PHONES_EVERY_S = 2.0
#: **ADR-0031 amendment (George, 2026-10-15): the next channel when no phone
#: has joined in this long.** The channel is chosen against the screen's own
#: interference (`quiet_channel`), but it knows nothing of the neighbours: on
#: sofapi at 6-7 m only one of the three channels was usable, and not the one
#: the screen alone would have suggested (Finding 126). The panel counts it
#: down.
ROTATE_S = 120.0
#: **A phone holds a configured player off its saved Wi-Fi only while someone
#: is using the setup page** (George, 2026-10-12, the final code review): a
#: request to the page or a `/setup/...` route this recently. A phone that
#: joined the setup network by itself and never opened the page held the
#: player off its home Wi-Fi for ever.
SETUP_ACTIVE_S = 600.0
RFKILL = Path("/sys/class/rfkill")
#: NetworkManager's dnsmasq writes the setup network's leases here.
LEASES = Path("/var/lib/NetworkManager/dnsmasq-wlan0.leases")


def needs_setup(saved_wifi: int, marker: Path = DONE_MARKER) -> bool:
    """ADR-0104 §2: no saved Wi-Fi and no marker. Either one means somebody
    configured this device, and a provisioned card has `preconfigured`."""
    return saved_wifi == 0 and not marker.exists()


def panel_attached(drm: Path = DRM) -> bool:
    """A screen on an HDMI connector, or a DSI panel (ADR-0158). The panel is
    on `HDMI-A-1` on gexis; whichever one it is on, a connected status is
    what counts."""
    try:
        connectors = list(drm.glob("card*-HDMI-A-*")) + list(drm.glob("card*-DSI-*"))
    except OSError:
        return False
    for connector in connectors:
        try:
            if (connector / "status").read_text().strip() == "connected":
                return True
        except OSError:
            continue
    return False


#: The 2.4 GHz channels the setup network may use: the three that do not
#: overlap one another.
CHANNELS = (1, 6, 11)
CHANNEL_MHZ = {1: 2412, 6: 2437, 11: 2462}


def pixel_clocks(drm: Path = DRM) -> list[float]:
    """The preferred mode's pixel clock, in MHz, of every connected HDMI
    screen - the first detailed timing of its EDID (bytes 54-55, in 10 kHz).
    A screen without a readable EDID adds nothing."""
    clocks = []
    try:
        connectors = sorted(drm.glob("card*-HDMI-A-*"))
    except OSError:
        return clocks
    for connector in connectors:
        try:
            if (connector / "status").read_text().strip() != "connected":
                continue
            edid = (connector / "edid").read_bytes()
        except OSError:
            continue
        if len(edid) >= 128:
            clock = (edid[54] | edid[55] << 8) / 100
            if clock > 0:
                clocks.append(clock)
    return clocks


def channel_order(clocks: list[float]) -> list[int]:
    """**The three channels in the order the setup network tries them**: the
    quiet one first (`quiet_channel`), then the others from the farthest
    from the screens' interference to the nearest. Ties keep 6, 1, 11."""
    if not clocks:
        return [6, 1, 11]

    def clearance(channel: int) -> float:
        mhz = CHANNEL_MHZ[channel]
        return min(abs(round(mhz / c) * c - mhz) for c in clocks)

    return sorted((6, 1, 11), key=clearance, reverse=True)


def quiet_channel(clocks: list[float]) -> int:
    """**The 2.4 GHz channel farthest from the screens' own interference**
    (George's bar, 2026-10-15: gexis-setup on channel 6 could not be joined,
    the phone seeing it come and go). An HDMI link radiates at multiples of
    its pixel clock: the 11.9" bar's 59.4 MHz has one at 2435.4 MHz, 1.6 MHz
    from channel 6 - with the display off, or on channel 1, the phone joined
    at once. sofapi's 77.0 MHz panel is clear of 6 and 2 MHz from 11, so no
    one channel suits every screen. Channel 6 - NetworkManager's own choice -
    when nothing is known."""
    # Ties keep the order of preference: 6 first, as before, then 1 and 11.
    return channel_order(clocks)[0]


#: Between the phone being told setup is finishing and the radio leaving it,
#: so the page's last screen - where to go next - arrives before the page
#: can no longer be reached.
HANDOVER_S = 3.0


def country_for(timezone: str | None, zone_tab: Path = Path("/usr/share/zoneinfo/zone.tab")) -> str | None:
    """The Wi-Fi country for a time zone, from tzdata's own table (ADR-0104
    §4). `zone.tab`, not `zone1970.tab`: the latter lists several countries
    for one zone (`Europe/Berlin` is `DE,DK,NO,SE,SJ` there)."""
    if not timezone:
        return None
    try:
        lines = zone_tab.read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        if line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 3 and parts[2] == timezone:
            return parts[0]
    return None


async def _rfkill_unblock_wifi() -> None:
    """`rfkill unblock wifi`, logged when it had anything to do. Never fatal:
    a device without rfkill has nothing blocked."""
    try:
        process = await asyncio.create_subprocess_exec(
            "rfkill", "unblock", "wifi",
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )
        _, err = await asyncio.wait_for(process.communicate(), 10)
    except (OSError, asyncio.TimeoutError) as exc:
        logger.info("setup: rfkill unblock not run: %s", exc)
        return
    if process.returncode:
        logger.warning("setup: rfkill unblock wifi: %s", err.decode(errors="replace").strip())


def setup_only_command(on: bool) -> list[str]:
    """system.slice's deny list, which is only ever this one, emptied and
    with `on` set to the setup network's range."""
    return ["systemctl", "--no-ask-password", "set-property", "--runtime", "system.slice", "IPAddressDeny=",
            *([f"IPAddressDeny={SETUP_RANGE}"] if on else [])]


async def _setup_only(on: bool) -> None:
    """ADR-0198 F20. Never fatal: a setup network that cannot be closed to
    the services still opens, as before, and says so."""
    try:
        process = await asyncio.create_subprocess_exec(
            *setup_only_command(on), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )
        _, err = await asyncio.wait_for(process.communicate(), 10)
    except (OSError, asyncio.TimeoutError) as exc:
        logger.warning("setup: services not %s the setup network: %s", "closed to" if on else "opened to", exc)
        return
    if process.returncode:
        logger.warning("setup: services not %s the setup network: %s", "closed to" if on else "opened to",
                       err.decode(errors="replace").strip())


def leased_macs(path: Path, now: float) -> set[str]:
    """MACs with a lease that has not expired. dnsmasq's line is `expiry mac
    ip hostname client-id`; an expiry of 0 means infinite."""
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return set()
    found = set()
    for line in lines:
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            expiry = int(parts[0])
        except ValueError:
            continue
        if expiry == 0 or expiry > now:
            found.add(parts[1].lower())
    return found


def rfkill_state(root: Path = RFKILL) -> str:
    """The Wi-Fi radio's rfkill switches, as `rfkill soft=1 hard=0`."""
    try:
        for entry in sorted(root.iterdir()):
            if (entry / "type").read_text().strip() == "wlan":
                soft = (entry / "soft").read_text().strip()
                hard = (entry / "hard").read_text().strip()
                return f"rfkill soft={soft} hard={hard}"
    except OSError:
        pass
    return "rfkill unknown"


def start_failure(ready: str, radio: str) -> str:
    """Why the setup network did not start, as the panel says it."""
    if "soft=1" in radio or "hard=1" in radio:
        return "The player's Wi-Fi is switched off."
    if ready == "missing":
        return "No Wi-Fi was found on the player. Connect it by cable to set it up."
    return "Something stopped the player's Wi-Fi from starting."


def read_trial(path: Path = TRIAL_FILE) -> float | None:
    """The retry for a trial, or None when there is no trial. A trial file
    without a `retry=` line keeps the real five minutes."""
    try:
        text = path.read_text()
    except OSError:
        return None
    for line in text.splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "retry":
            try:
                return max(30.0, float(value))
            except ValueError:
                break
    return RETRY_S


def parse_devices(out: str) -> list[tuple[str, str, str, str]]:
    """`nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device` as tuples."""
    rows = []
    for line in out.splitlines():
        parts = wifi._fields(line)
        if len(parts) >= 4:
            rows.append((parts[0], parts[1], parts[2], parts[3]))
    return rows


def online(devices: list[tuple[str, str, str, str]]) -> str | None:
    """The device that gives this player a network, or None. `connected` is
    NetworkManager's word for an address and a route; the setup network's own
    connection is not a network to anyone but the phone on it."""
    for device, kind, state, connection in devices:
        if kind not in ("ethernet", "wifi"):
            continue
        if state.startswith("connected") and connection != PROFILE:
            return device
    return None


def ethernet_address(devices: list[tuple[str, str, str, str]]) -> bool:
    return any(k == "ethernet" and s.startswith("connected") for _, k, s, _ in devices)


def carrier(iface_root: Path = Path("/sys/class/net")) -> bool:
    """A cable with a link on any Ethernet port. Read from the kernel rather
    than NetworkManager: a link comes up before an address does."""
    try:
        ports = [p for p in iface_root.iterdir() if p.name.startswith(("eth", "en"))]
    except OSError:
        return False
    for port in ports:
        try:
            if (port / "carrier").read_text().strip() == "1":
                return True
        except OSError:
            continue
    return False


def _screen_kept() -> bool:
    from gexis_core import screen_apply

    return screen_apply.confirmed()


def password(own: bool, path: Path = PASSWORD_FILE) -> str:
    """`PASSWORD`, or with `own` one made up once and kept, so the password
    on the screen does not change under someone who read it before a
    restart."""
    if not own:
        return PASSWORD
    try:
        kept = path.read_text().strip()
        if len(kept) >= 8:
            return kept
    except OSError:
        pass
    made = "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(PASSWORD_LENGTH))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(made + "\n")
        path.chmod(0o600)
    except OSError as exc:
        logger.warning("setup: cannot keep the password (%s); it will change on restart", exc)
    return made


class SetupNetwork:
    """The decision at boot, the setup network while it is needed, and the
    five-minute retry. `status()` is what the panel and the phone read."""

    def __init__(
        self,
        *,
        run=None,
        clock=time.monotonic,
        wall=time.time,
        sleep=asyncio.sleep,
        marker: Path = DONE_MARKER,
        trial_file: Path = TRIAL_FILE,
        drm: Path = DRM,
        net_root: Path = Path("/sys/class/net"),
        stations=None,
        on_change=None,
        unblock=None,
        ready=None,
        password_file: Path = PASSWORD_FILE,
        screen_kept=None,
        headless=None,
    ) -> None:
        self._nmcli = run or wifi._run
        #: ADR-0178 decision 2: what decides a password of its own.
        self._password_file = password_file
        self._screen_kept = screen_kept or _screen_kept
        self._headless = headless or (lambda: False)
        #: **ADR-0109 decision 5: a screen is confirmed before setup trusts
        #: it.** Until one has been kept on the panel, the setup network uses
        #: the fixed password: a screen that is connected but dark would hide
        #: a made-up one.
        self._count_stations = stations or self._stations
        #: Phones the panel counts as joined. A test that fakes the stations
        #: fakes these too.
        self._count_ready = ready or (stations if stations is not None else self._ready_phones)
        self._leases = LEASES
        self._unblock = unblock or _rfkill_unblock_wifi
        self._setup_only = _setup_only
        self._rfkill = RFKILL
        self._clock = clock
        self._wall = wall
        self._sleep = sleep
        self._marker = marker
        self._trial_file = trial_file
        self._drm = drm
        self._net_root = net_root
        self._needed = False
        self._state = "starting"
        self._password: str | None = None
        self._panel = False
        self._reason: str | None = None
        self._opened_at: float | None = None
        #: ADR-0031 amendment 8: a new device on Ethernet is set up over it,
        #: at this address, and there is no setup network.
        self._lan_address: str | None = None
        #: The network a join is going for, shown on the panel while it runs.
        self._target: str | None = None
        #: The network the last join failed on; `_reason` says why. Apart,
        #: so the panel can put the name in its title and the reason under it.
        self._failed: str | None = None
        #: A join from setup is running: the retry keeps its hands off.
        self._busy = False
        #: Phones on the setup network, and whether one has opened the setup
        #: page: the panel's steps follow these (George, 2026-09-29: "We know
        #: once an user connects so we can show a success join briefly and
        #: move to the next step").
        self._phones = 0
        self._page_opened = False
        #: When a phone last asked the setup page anything (`SETUP_ACTIVE_S`).
        self._page_used_at: float | None = None
        #: When the retry first found a phone on the setup network: one that
        #: has just joined counts as about to use the page, for as long as
        #: a use of the page would (`SETUP_ACTIVE_S`).
        self._phone_since: float | None = None
        #: The last word, shown on the panel for a few seconds after a
        #: successful join: where the device went and what it found.
        self._finished: dict | None = None
        #: Called with `public_status()` whenever it changes: the state
        #: broadcast, which every phone reads too, so never the password.
        self._on_change = on_change
        self._published: dict | None = None
        #: The channels in the order they are tried, the one in use, and when
        #: the next one is due (`ROTATE_S`): on this clock for the loop, and
        #: as wall time for the panel's countdown. No deadline once a phone
        #: has joined.
        self._channels: list[int] = []
        self._channel_now: int | None = None
        self._rotate_at: float | None = None
        self._rotate_wall: float | None = None

    # -- what the panel and the phone read ---------------------------------

    def status(self) -> dict:
        """ADR-0104 §5's inputs, the password among them while the network is
        open. **For the panel only**: `/setup/status` hands this to a loopback
        caller and `public_status` to anyone else."""
        open_ = self._state == "open"
        if open_:
            address = f"http://{ADDRESS}:8090/"
        elif self._needed and self._state == "online" and self._lan_address:
            address = f"http://{self._lan_address}:8090/"
        else:
            address = None
        return {
            "needed": self._needed,
            "network": self._state,
            "ssid": SSID if open_ else None,
            "password": self._password if open_ else None,
            "address": address,
            "panel": self._panel,
            "reason": self._reason,
            "failed": self._failed,
            "target": self._target if self._state == "joining" else None,
            "phones": self._phones if open_ else 0,
            "finished": self._finished if self._state == "done" else None,
            "page_opened": self._page_opened and open_,
            "channel": self._channel_now if open_ else None,
            "rotate_at": self._rotate_wall if open_ and self._rotate_at is not None else None,
        }

    def public_status(self) -> dict:
        return {**self.status(), "password": None}

    def _publish(self) -> None:
        if self._on_change is None:
            return
        now = self.public_status()
        if now != self._published:
            self._published = now
            self._on_change(now)

    @property
    def needed(self) -> bool:
        return self._needed

    # -- NetworkManager ----------------------------------------------------

    async def _devices(self) -> list[tuple[str, str, str, str]]:
        rc, out, _ = await self._nmcli("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device")
        return parse_devices(out) if rc == 0 else []

    async def _saved_wifi(self) -> dict[str, str]:
        """SSID -> saved connection, less the setup network's own profile."""
        saved = await wifi.saved_ssids(run=self._nmcli)
        return {ssid: name for ssid, name in saved.items() if ssid != SSID and name != PROFILE}

    async def _in_range(self) -> set[str]:
        """What a scan sees, read while hosting (Finding 099: the phone stays
        on). The setup network sees itself, which is not a way home."""
        rc, out, _ = await self._nmcli(
            "-t", "-f", "SSID", "device", "wifi", "list", "--rescan", "yes",
            timeout=wifi.SCAN_TIMEOUT_S,
        )
        if rc != 0:
            return set()
        return {wifi._fields(l)[0] for l in out.splitlines()} - {SSID, ""}

    async def _stations(self) -> int:
        """Phones associated with the setup network. `iw`, not the neighbour
        table, which saw a phone 5 s late (Finding 099)."""
        try:
            process = await asyncio.create_subprocess_exec(
                "iw", "dev", IFACE, "station", "dump",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
            out, _ = await asyncio.wait_for(process.communicate(), 10)
        except (OSError, asyncio.TimeoutError):
            # Unknown counts as somebody there: a retry that cuts off a phone
            # is worse than one that waits another five minutes.
            return 1
        return sum(1 for line in out.decode("utf-8", "replace").splitlines() if line.startswith("Station"))

    async def _station_macs(self) -> set[str] | None:
        try:
            process = await asyncio.create_subprocess_exec(
                "iw", "dev", IFACE, "station", "dump",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
            out, _ = await asyncio.wait_for(process.communicate(), 10)
        except (OSError, asyncio.TimeoutError):
            return None
        return {line.split()[1].lower() for line in out.decode("utf-8", "replace").splitlines()
                if line.startswith("Station") and len(line.split()) > 1}

    async def _ready_phones(self) -> int:
        """**Phones that are associated and have been given an address.**
        Association alone came too early (George, 2026-09-29: "we show phone
        connected before the phone itself shows that it's connected", and a
        fast user would open the page before the phone could reach it). The
        lease is the setup network's own dnsmasq answering the phone, the
        step after which the phone can open the page."""
        macs = await self._station_macs()
        if not macs:
            return 0
        return len(macs & leased_macs(self._leases, time.time()))

    async def _address_of(self, device: str) -> str | None:
        """The IPv4 address a phone on the same network would open, without
        its prefix length."""
        rc, out, _ = await self._nmcli("-g", "IP4.ADDRESS", "device", "show", device)
        first = out.strip().split("|")[0].strip() if rc == 0 else ""
        return first.split("/")[0] or None

    async def _delete_profile(self, name: str) -> None:
        """Every profile called exactly `name`, each by its UUID: a name
        given bare to `nmcli` can read as one of its keywords."""
        rc, out, _ = await self._nmcli("-t", "-f", "NAME,UUID,TYPE", "connection", "show")
        for line in out.splitlines() if rc == 0 else []:
            parts = wifi._fields(line)
            if len(parts) >= 2 and parts[0] == name and parts[1]:
                await self._nmcli("connection", "delete", "uuid", parts[1])

    async def delete_leftover(self) -> None:
        """A profile a crash left behind. It is `autoconnect no`, but a profile
        nobody meant to keep is one nobody will think to look for."""
        rc, out, _ = await self._nmcli("-t", "-f", "NAME", "connection", "show")
        if rc == 0 and PROFILE in [wifi._fields(l)[0] for l in out.splitlines()]:
            await self._nmcli("connection", "delete", PROFILE)
            logger.info("setup: deleted a %s profile left from before", PROFILE)
        # And the services, closed to it by a core that stopped meanwhile.
        await self._setup_only(False)

    def _channel(self) -> int:
        clocks = pixel_clocks(self._drm)
        self._channels = channel_order(clocks)
        channel = self._channels[0]
        logger.info("setup: %s on channel %d (screens' pixel clocks: %s)", SSID, channel,
                    ", ".join(f"{c:g} MHz" for c in clocks) or "none known")
        return channel

    def _rotate_later(self) -> None:
        self._rotate_at = self._clock() + ROTATE_S
        self._rotate_wall = self._wall() + ROTATE_S

    def _rotate_never(self) -> None:
        self._rotate_at = self._rotate_wall = None

    async def _rotate(self) -> None:
        """**The next channel, nobody having joined on this one.** The same
        profile, password and name, brought up again on it: a phone still
        trying finds it there by itself."""
        order = self._channels or channel_order([])
        following = order[(order.index(self._channel_now) + 1) % len(order)] if self._channel_now in order else order[0]
        logger.info("setup: no phone joined %s on channel %s in %d s; trying channel %d",
                    SSID, self._channel_now, ROTATE_S, following)
        await self._nmcli("connection", "modify", PROFILE, "802-11-wireless.channel", str(following))
        rc, _, err = await self._nmcli("connection", "up", PROFILE, timeout=wifi.JOIN_TIMEOUT_S)
        if rc != 0:
            # As when the network did not start: the hold opens it again
            # within FAILED_RETRY_S, from the quiet channel.
            await self._setup_only(False)
            self._state = "failed"
            self._channel_now = None
            self._rotate_never()
            radio = rfkill_state(self._rfkill)
            self._reason = start_failure("connected", radio)
            logger.warning("setup: %s did not come back on channel %d: %s [%s]", SSID, following,
                           err.splitlines()[-1] if err else f"nmcli exited {rc}", radio)
            self._publish()
            return
        self._channel_now = following
        self._rotate_later()
        self._publish()

    async def open(self) -> bool:
        """Raise the setup network: the command Finding 099 measured, then
        `autoconnect no` so the profile can never come up by itself at boot in
        place of the home Wi-Fi."""
        self._panel = panel_attached(self._drm)
        # A screen in use: connected, kept on the panel (a dark one would hide
        # the password), and the player not set to run without one.
        shown = self._panel and self._screen_kept() and not self._headless()
        self._password = password(not self._needed and shown, self._password_file)
        await self.delete_leftover()
        # **The radio may be off.** Raspberry Pi OS starts every radio blocked
        # (`rfkill.default_state=0`) and pi-gen ships NetworkManager with
        # `WirelessEnabled=false` when the build sets no country, "to prevent
        # radiating on 5GHz bands until the WLAN regulatory domain is set". A
        # provisioned card lifts both by setting a country; a new one has
        # none, and the setup network failed with "device is not available"
        # on the first blank card (2026-09-29). Lifted here for the setup
        # network only, on 2.4 GHz, under the world domain; setup's Finish
        # sets the real country, which lifts it for good.
        await self._unblock()
        await self._nmcli("radio", "wifi", "on")
        # **Then wait for it.** Unblocking is not the chip being ready: on the
        # second blank card the hotspot was still refused with "device is
        # not available" (2026-09-29).
        ready = await self._wait_for_wlan()
        channel = self._channel()
        # Before anyone can join (ADR-0198 F20).
        await self._setup_only(True)
        rc, _, err = await self._nmcli(
            "device", "wifi", "hotspot", "ifname", IFACE, "con-name", PROFILE,
            "ssid", SSID, "band", "bg", "channel", str(channel), "password", self._password,
            timeout=wifi.JOIN_TIMEOUT_S,
        )
        await self._nmcli("connection", "modify", PROFILE, "connection.autoconnect", "no")
        if rc == 0:
            # **WPA2 only** (George's bar player, 2026-10-09: the QR code
            # showed and the phone could not join). `device wifi hotspot`
            # offers WPA3 beside WPA2 (key_mgmt "WPA-PSK WPA-PSK-SHA256 SAE"),
            # a phone that prefers WPA3 takes it, and the Pi's Wi-Fi firmware
            # fails WPA3's handshake as an access point ("brcmf_cyw_mgmt_tx:
            # TX Auth frame operation is timedout"). WPA3 needs management-
            # frame protection; with it off, NetworkManager offers WPA2 alone.
            # Tried on the player by hand first: the phone joined at once.
            await self._nmcli("connection", "modify", PROFILE, "802-11-wireless-security.pmf", "disable")
            # IPv4 only: the range the services are closed to (ADR-0198 F20).
            await self._nmcli("connection", "modify", PROFILE, "ipv6.method", "disabled")
            rc, _, err = await self._nmcli("connection", "up", PROFILE, timeout=wifi.JOIN_TIMEOUT_S)
        # Read back rather than trusted: this is the line that keeps the home
        # Wi-Fi from losing the radio to a leftover at boot.
        _, autoconnect, _ = await self._nmcli("-g", "connection.autoconnect", "connection", "show", PROFILE)
        if rc != 0:
            await self._setup_only(False)
            self._state = "failed"
            said = err.splitlines()[-1] if err else f"nmcli exited {rc}"
            radio = rfkill_state(self._rfkill)
            # **A sentence on the panel, the system's line in the log** (George,
            # 2026-10-03, reviewing the copy: "This needs to be fixed" - the
            # panel showed "Error: ... [wlan0 ...; rfkill ...]"). The detail
            # still matters on a blank card, and the log keeps it whole.
            self._reason = start_failure(ready, radio)
            logger.warning("setup: the setup network did not come up: %s [wlan0 %s; %s]", said, ready, radio)
            self._publish()
            return False
        self._state = "open"
        self._opened_at = self._clock()
        self._channel_now = channel
        self._rotate_later()
        self._publish()
        logger.info(
            "setup: %s is open at %s (%s password; autoconnect %s)",
            SSID, ADDRESS, "the fixed" if self._password == PASSWORD else "the panel's",
            autoconnect.strip() or "unknown",
        )
        return True

    def page_opened(self) -> None:
        """A phone loaded the setup page (`/setup/answers`): the panel moves
        from "open the page" to "carry on on your phone"."""
        if not self._page_opened:
            self._page_opened = True
            self._publish()

    def page_used(self) -> None:
        """A phone asked the setup page something: the page itself or a
        `/setup/...` route. Noted only while setup is on, so the Settings
        page used on the home network before it was lost is not somebody
        setting the player up."""
        if self._state in ("open", "failed", "joining"):
            self._page_used_at = self._clock()

    def _page_in_use(self) -> bool:
        return self._page_used_at is not None and self._clock() - self._page_used_at < SETUP_ACTIVE_S

    async def _watch_phones(self) -> None:
        """Keep `phones` current while the setup network is open. The last
        phone leaving takes the panel back to the first step."""
        while True:
            if self._state == "open":
                count = await self._count_ready()
                if count != self._phones:
                    self._phones = count
                    if count == 0:
                        self._page_opened = False
                    else:
                        # A phone has joined: this channel works, and stays.
                        self._rotate_never()
                    logger.info("setup: %d phone(s) on %s", count, SSID)
                    self._publish()
            elif self._phones:
                self._phones, self._page_opened = 0, False
            await self._sleep(PHONES_EVERY_S)

    def finished(self, ssid: str | None, library: dict, restarting, name: str | None = None) -> None:
        """The panel's last setup screen (George, 2026-09-29): the network it
        joined, what became of Lyrion, and whether it is restarting - and
        why: `name`, `screen` (ADR-0109) or `both`; True reads as `name`."""
        self._state = "done"
        restart_for = "name" if restarting is True else (restarting or None)
        self._finished = {"ssid": ssid, "library": library, "restarting": bool(restart_for),
                          "restart_for": restart_for, "name": name}
        self._publish()

    def done(self) -> None:
        """Setup finished (ADR-0104 §2): the marker is written by the caller;
        this device no longer needs setup."""
        self._needed = False
        self._lan_address = None
        self._state = "online"
        self._finished = None
        self._publish()

    async def join_new(self, ssid: str, password: str | None, hidden: bool = False,
                       hold: bool = False) -> tuple[bool, str | None]:
        """Save the network typed on the phone and join it (ADR-0104 §4).

        With one radio the setup network comes down first, so the phone loses
        the page here; the pause lets its last screen arrive. **A join that
        fails deletes what it saved** - a wrong password kept would be retried
        by NetworkManager for ever - and brings the setup network back, with
        the reason on the panel and the page (ADR-0031 amendment 5).
        """
        self._busy = True
        try:
            hosting = self._state == "open"
            self._state, self._target = "joining", ssid
            self._reason = self._failed = None
            self._publish()
            await self._sleep(HANDOVER_S)
            if hosting:
                await self.close()
            # Only setup's own profile is replaced. Any other profile for the
            # same network is left alone: on a configured device it may hold
            # the right password while this one is wrong.
            name = join_profile(ssid)
            await self._delete_profile(name)
            args = ["connection", "add", "type", "wifi", "ifname", IFACE,
                    "con-name", name, "ssid", ssid, "connection.autoconnect", "yes"]
            if hidden:
                args += ["802-11-wireless.hidden", "yes"]
            if password:
                args += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password]
            rc, _, err = await self._nmcli(*args)
            if rc == 0:
                rc, _, err = await self._nmcli("connection", "up", "id", name, timeout=wifi.JOIN_TIMEOUT_S)
            if rc == 0:
                logger.info("setup: joined %s", ssid)
                if hold:
                    # **Setup is not over at the join** (George, 2026-09-29:
                    # the home screen showed between the join and the last
                    # setup screen, for as long as the Lyrion search took).
                    # The caller ends it, with `finished` and `done`.
                    return True, None
                self._state, self._target = "online", None
                self._publish()
                return True, None
            reason = join_reason(rc, err)
            logger.warning("setup: could not join %s: %s (%s)", ssid, reason, err or rc)
            await self._delete_profile(name)
            self._target = None
            self._failed, self._reason = ssid, reason
            # **Back to the setup network only when it was the way in, or
            # there is no other** (review, 2026-10-12). Setup over the cable
            # (ADR-0031 amendment 8) is not hosting, and a mistyped password
            # there raised the setup network with no retry behind it, and left
            # Finish without Wi-Fi refused because the state was not 'online'.
            if hosting or (self._needed and online(await self._devices()) is None):
                await self.open()
            else:
                self._state = "online"
            self._publish()
            return False, reason
        finally:
            self._busy = False

    async def _wait_for_wlan(self) -> str:
        """Poll NetworkManager until `wlan0` is out of `unavailable`, for at
        most `WLAN_READY_S`. Returns the state it last saw."""
        start, state = self._clock(), "missing"
        while True:
            state = next((st for dev, kind, st, _ in await self._devices() if dev == IFACE), "missing")
            if state not in ("unavailable", "unmanaged", "missing"):
                waited = self._clock() - start
                if waited > 0:
                    logger.info("setup: %s became %s after %.1f s", IFACE, state, waited)
                return state
            if self._clock() - start >= WLAN_READY_S:
                logger.warning("setup: %s still %s after %.0f s", IFACE, state, WLAN_READY_S)
                return state
            await self._sleep(1.0)

    async def close(self) -> None:
        await self._nmcli("connection", "down", PROFILE)
        await self._nmcli("connection", "delete", PROFILE)
        await self._setup_only(False)
        self._opened_at = None
        self._channel_now = None
        self._rotate_never()

    # -- the decision and the retry ----------------------------------------

    async def run(self) -> None:
        try:
            await self._run()
        except asyncio.CancelledError:
            raise
        except Exception:  # pragma: no cover - a watcher must not die silently
            logger.exception("setup: the setup network's task failed")

    async def _run(self) -> None:
        retry = read_trial(self._trial_file)
        trial = retry is not None
        retry = retry or RETRY_S
        if trial:
            # Read once. A core that restarts mid-trial comes up as it would
            # after a reboot, which deletes the profile and lets the home
            # Wi-Fi reconnect.
            self._trial_file.unlink(missing_ok=True)
        saved = await self._saved_wifi()
        self._needed = needs_setup(len(saved), self._marker)
        self._panel = panel_attached(self._drm)
        if not trial:
            await self.delete_leftover()
        logger.info(
            "setup: %s; %d saved Wi-Fi network(s)%s",
            "needed" if self._needed else "not needed", len(saved),
            "; a trial, retry every %ds" % retry if trial else "",
        )

        if not trial:
            self._state = "waiting"
            self._publish()
            where = await self._wait_for_network()
            if where is not None:
                self._state = "online"
                if self._needed:
                    self._lan_address = await self._address_of(where)
                    # **The Wi-Fi radio on for setup's Wi-Fi step** (bedroompi,
                    # 2026-10-14: setup over the cable found "No networks").
                    # A new card's radio is blocked until a country is set
                    # (see `open`), and only opening the setup network
                    # lifted it - which a player on the cable never does.
                    # Scanning is passive under the world domain; Finish
                    # sets the real country.
                    await self._unblock()
                    await self._nmcli("radio", "wifi", "on")
                self._publish()
                logger.info("setup: on the network through %s; no setup network", where)
                return
        await self.open()
        phones = asyncio.ensure_future(self._watch_phones())
        try:
            await self._hold(retry)
        finally:
            phones.cancel()

    async def watch(self) -> None:
        """**ADR-0134: after boot, a lost network brings the setup network
        back.** Runs for the life of the core beside `run()` and acts only
        while the player is online and configured, so the boot decision and
        a setup network already open stay `run()`'s. Two minutes with no
        network - the same test as at boot, so an address refused by the
        router counts as none - and the setup network opens with the same
        screen, then `_hold` gives the radio back to a saved network in range
        every five minutes."""
        lost_since = None
        while True:
            await self._sleep(WATCH_S)
            if self._busy or self._needed or self._state != "online":
                lost_since = None
                continue
            if online(await self._devices()) is not None:
                if lost_since is not None:
                    logger.info("setup: the network is back")
                lost_since = None
                continue
            now = self._clock()
            if lost_since is None:
                lost_since = now
                logger.info("setup: no network; %s opens if it stays away %d s", SSID, LOST_S)
                continue
            if now - lost_since < LOST_S:
                continue
            logger.warning("setup: no network for %d s after boot; opening %s", LOST_S, SSID)
            lost_since = None
            await self.open()
            phones = asyncio.ensure_future(self._watch_phones())
            try:
                await self._hold(RETRY_S)
            finally:
                phones.cancel()

    async def _wait_for_network(self) -> str | None:
        """ADR-0104 §3. A configured device gets 90 s. A new one gets 15 s for
        a cable's link, and if a link came up, the 90 s for its address."""
        start = self._clock()
        while True:
            where = online(await self._devices())
            if where is not None:
                return where
            waited = self._clock() - start
            if self._needed and waited >= NEW_WAIT_S and not carrier(self._net_root):
                return None
            if waited >= CONFIGURED_WAIT_S:
                return None
            await self._sleep(POLL_S)

    async def _cable_back(self) -> bool:
        """Leave the setup network for a cable that has an address. A new
        player waits while a phone is on it: that phone may be half-way
        through setup, and setup over the cable can start once it leaves."""
        devices = await self._devices()
        if not ethernet_address(devices):
            return False
        if self._needed and await self._count_stations() > 0:
            return False
        where = next(d for d, k, st, _ in devices if k == "ethernet" and st.startswith("connected"))
        await self.close()
        self._state, self._target = "online", None
        self._reason = self._failed = None
        if self._needed:
            self._lan_address = await self._address_of(where)
        self._publish()
        logger.info("setup: on the network through %s again; %s closed", where, SSID)
        return True

    async def _hold(self, retry: float) -> None:
        """While open: every `retry` seconds with nobody on it - or nobody
        using the page, `SETUP_ACTIVE_S` - look for a saved network and go
        back to it. A join that fails brings the setup
        network back.

        **Until the device is online, not while the network is open**: a
        join from setup takes the network down and may bring it back, and a
        loop that ended when it went down would never retry again.

        **A cable that gets its address back ends it too** (review,
        2026-10-12). Only a saved Wi-Fi in range used to, so an Ethernet-only
        player that booted before its router, or lost it for two minutes
        (ADR-0134), kept the setup network up until a reboot - and every phone
        on the LAN got the setup page. ADR-0104 §3: the setup network never
        opens while Ethernet has an address. Looked for every `WATCH_S`, not
        at the five-minute retry, since the cable takes nothing from anyone."""
        # **Each time the setup network is held starts from scratch**
        # (Finding 125 #19, 2026-10-14). A phone still on it when the player
        # last left kept `_phone_since` set; hours later, when the network
        # reopened, a phone that had just joined was taken for that old one
        # and cut off at the first retry instead of getting SETUP_ACTIVE_S.
        self._phone_since = None
        self._page_used_at = None
        last = self._clock()
        while self._state != "online":
            due = retry - (self._clock() - last)
            wait = min(WATCH_S, max(due, POLL_S))
            if self._rotate_at is not None:
                # Woken for the channel's turn too, so the panel's countdown
                # is not left at 0:00.
                wait = min(wait, max(self._rotate_at - self._clock(), 0.5))
            await self._sleep(FAILED_RETRY_S if self._state == "failed" else wait)
            if self._busy or self._state not in ("open", "failed"):
                continue
            if await self._cable_back():
                return
            if self._state == "failed":
                await self.open()
                continue
            if self._rotate_at is not None and self._clock() >= self._rotate_at and self._phones == 0:
                await self._rotate()
                continue
            if self._clock() - last < retry:
                continue
            last = self._clock()
            # A new player has no saved network to go back to, so any phone
            # still holds it as before; a configured one is held only by a
            # phone using the page (SETUP_ACTIVE_S).
            phones = await self._count_stations()
            if phones == 0:
                self._phone_since = None
            elif self._phone_since is None:
                self._phone_since = self._clock()
            if phones > 0:
                # A phone that joined in the last SETUP_ACTIVE_S counts as
                # about to open the page: someone who has just joined to set
                # the player up must not see it leave first.
                joined_lately = self._clock() - self._phone_since < SETUP_ACTIVE_S
                # **Ten minutes, then the home network is looked for whoever
                # is on the page** (ADR-0178 decision 2): a page asked
                # something every so often held a player already set up off
                # its home Wi-Fi for as long as it was asked.
                held_long = self._opened_at is not None and self._clock() - self._opened_at >= SETUP_ACTIVE_S
                if self._needed or ((self._page_in_use() or joined_lately) and not held_long):
                    logger.info("setup: a phone is on %s; not looking for other networks", SSID)
                    continue
                logger.info("setup: a phone is on %s but nobody has used the page for %d s", SSID, SETUP_ACTIVE_S)
            saved = await self._saved_wifi()
            if not saved:
                continue
            in_range = await self._in_range()
            found = next((ssid for ssid in saved if ssid in in_range), None)
            if found is None:
                logger.info("setup: none of %d saved network(s) in range", len(saved))
                continue
            logger.info("setup: %s is in range; leaving %s to join it", found, SSID)
            await self.close()
            self._state = "joining"
            self._target = found
            self._publish()
            rc, _, err = await self._nmcli("connection", "up", saved[found], timeout=wifi.JOIN_TIMEOUT_S)
            if rc == 0:
                self._state = "online"
                self._reason = self._failed = None
                self._publish()
                logger.info("setup: back on %s", found)
                return
            self._failed, self._reason = found, join_reason(rc, err)
            logger.warning("setup: could not join %s: %s (%s); opening %s again", found, self._reason, err or rc, SSID)
            await self.open()
