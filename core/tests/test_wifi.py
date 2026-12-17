# SPDX-License-Identifier: GPL-3.0-or-later
"""The connected Wi-Fi network in detail (ADR-0123)."""
from __future__ import annotations

import pytest

from gexis_core import wifi

# --- ADR-0123: the connected network in detail ------------------------------

def test_the_signal_speed_and_band_are_read_from_their_sources():
    proc = ("Inter-| sta-|   Quality        |   Discarded packets\n"
            " face | tus | link level noise |  nwid  crypt\n"
            " wlan0: 0000   53.  -57.  -256        0      0      0    543      0        0\n")
    assert wifi._level_dbm(proc, "wlan0") == -57
    assert wifi._level_dbm(proc, "eth0") is None
    assert wifi._bitrate("wlan0  IEEE 802.11  ESSID:x\n  Bit Rate=390 Mb/s   Tx-Power=31 dBm") == "390 Mb/s"
    assert wifi._bitrate("Bit Rate=292.5 Mb/s") == "293 Mb/s"
    assert wifi._bitrate("Bit Rate=1.2 Gb/s") == "1.2 Gb/s"
    assert wifi._bitrate("no rate here") is None
    assert wifi._band("5580 MHz") == "5 GHz" and wifi._band("2437 MHz") == "2.4 GHz"


@pytest.mark.asyncio
async def test_the_connected_network_comes_with_its_details(monkeypatch):
    async def fake_run(*args, timeout=None):
        if "list" in args:
            return 0, "*:Home:65:116:5580 MHz\n :Other:40:6:2437 MHz\n", ""
        if "show" in args:
            return 0, "IP4.ADDRESS[1]:192.168.1.20/24\n", ""
        return 1, "", ""

    async def fake_quiet(*cmd, timeout=None):
        return "  Bit Rate=390 Mb/s"

    monkeypatch.setattr(wifi, "available", lambda: True)
    monkeypatch.setattr(wifi, "_run", fake_run)
    monkeypatch.setattr(wifi, "_quiet", fake_quiet)
    found = await wifi.connected_details()
    lines = dict(found["details"])
    assert found["name"] == "Home" and found["speed"] == "390 Mb/s"
    assert lines["Speed"] == "390 Mb/s" and lines["Band"] == "5 GHz · channel 116"
    assert lines["Address"] == "192.168.1.20" and lines["Signal"].endswith("65 %")


# --- Finding 154: reading the connected network never scans -----------------

@pytest.mark.asyncio
async def test_the_connected_network_is_read_without_a_scan(monkeypatch):
    asked = []

    async def fake_run(*args, timeout=None):
        asked.append(args)
        return 0, "no:Other\nyes:Home\n", ""

    monkeypatch.setattr(wifi, "_connected", None)
    monkeypatch.setattr(wifi, "available", lambda: True)
    monkeypatch.setattr(wifi, "_run", fake_run)
    assert await wifi.refresh_connected() == "Home"
    assert wifi.connected_ssid() == "Home"
    assert len(asked) == 1 and asked[0][-2:] == ("--rescan", "no")


# --- ADR-0199 D4: forgetting takes every saved connection of the network -------

@pytest.mark.asyncio
async def test_forget_deletes_every_connection_saved_for_the_network(monkeypatch):
    """Setup's `gexis-wifi <ssid>` beside an older connection named after the
    network: one Forget deletes both, so neither joins it again."""
    deleted = []
    profiles = {"u1": ("gexis-wifi Home", "Home"), "u2": ("Home", "Home"),
                "u3": ("preconfigured", "Other"), "u4": ("Wired connection 1", None)}

    async def fake_run(*args, timeout=None):
        if args[:5] == ("-t", "-f", "NAME,UUID,TYPE", "connection", "show"):
            return 0, "\n".join(f"{name}:{uuid}:{'802-3-ethernet' if ssid is None else '802-11-wireless'}"
                                for uuid, (name, ssid) in profiles.items()), ""
        if args[:3] == ("-t", "-f", "802-11-wireless.ssid"):
            return 0, f"802-11-wireless.ssid:{profiles[args[-1]][1]}", ""
        if args[:3] == ("connection", "delete", "uuid"):
            deleted.append(args[3])
            return 0, "", ""
        return 0, "no:Home\n", ""

    monkeypatch.setattr(wifi, "_run", fake_run)
    monkeypatch.setattr(wifi, "available", lambda: True)
    assert await wifi.saved_ssids(fake_run) == {"Home": "gexis-wifi Home", "Other": "preconfigured"}
    assert await wifi.forget("Home") == (True, None)
    assert deleted == ["u1", "u2"]
    assert await wifi.forget("Elsewhere") == (False, "That network is not saved.")
