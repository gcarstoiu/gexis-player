"""**Reset to factory settings** (ADR-0132).

Confirming in Settings writes `REQUEST` and restarts. At the start of the next
boot `gexis-factory-reset.service` runs this module, before NetworkManager,
Bluetooth, the renderers and the core, so nothing holds a file it removes, and
the player is back to a freshly flashed card: the same boot ends in setup.

`wipe()` takes a `root` so the tests can run it on a folder.
"""
from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path

from gexis_core import board_apply, device_name, screen_apply

logger = logging.getLogger("gexis_core.factory_reset")

#: Written by Settings; its presence at boot is the request.
REQUEST = Path("/var/lib/gexis/factory-reset")

#: Removed outright, files or folders, relative to the root (ADR-0132 §3).
REMOVED = (
    # Settings and what was built from them.
    "var/lib/gexis-core/settings.db", "var/lib/gexis-core/settings.db-wal", "var/lib/gexis-core/settings.db-shm",
    "var/lib/gexis-core/enrichment.db", "var/lib/gexis-core/enrichment.db-wal", "var/lib/gexis-core/enrichment.db-shm",
    "var/cache/gexis-core",
    # Room correction's history of measurements (ADR-0189), as the settings.
    "var/lib/gexis/room-history",
    # The page Home Assistant kept loaded: its address can carry a token
    # (ADR-0176 K1; the review of 1.16.1).
    "var/lib/gexis-core/page-preload.json",
    # The name.
    "etc/gexis/device-name.env", "etc/machine-info",
    # Network share passwords; kept debug logs.
    "etc/gexis/shares", "etc/systemd/journald.conf.d/60-gexis-debug-logs.conf",
    # Setup comes back (ADR-0104): no marker, no answers, nothing settling.
    "var/lib/gexis/setup-done", "var/lib/gexis/setup-answers.json", "var/lib/gexis/setup-backup.tgz",
    "var/lib/gexis/setup-password",
    "var/lib/gexis/settling.json",
    # The screen and the sound card board.
    "etc/gexis/screen.env", "var/lib/gexis/screen.json", "var/lib/gexis/screen-seen.json",
    "var/lib/gexis/board.json",
    # Downloads and plugins.
    "var/lib/gexis/components", "var/lib/gexis/plugins", "var/lib/gexis/plugins-known.json",
    "var/lib/gexis/updates/pack.json", "var/lib/gexis-uploaded", "var/lib/private/gexis-uploaded",
    # The downloaded wallpapers: Pixabay's and Space pictures (ADR-0133).
    "var/lib/gexis-core/wallpapers", "var/lib/gexis-core/space",
    "home/pi/plexamp",
    # Plexamp's caches as 1.12.x left them in pi's home: its engine's and its
    # own (ADR-0174 moves them into the plugin's folder).
    "home/pi/Library", "home/pi/.cache/Plexamp",
    # Identities.
    "var/lib/go-librespot/state.json", "var/lib/beszel-agent", "var/lib/beszel-hub",
    "home/pi/.local/share/Plexamp",
    # The Lyrion Server's settings and library.
    "var/lib/squeezeboxserver/prefs", "var/lib/squeezeboxserver/cache",
    "var/lib/gexis/lyrion-addons.done", "var/lib/gexis/lyrion-scan-stopped.json",
    "var/lib/gexis/lyrion-usb-seen.json",
    # **The settings chosen when the card was flashed** (George, 2026-10-12,
    # answer 4: "Yes"): firstrun.sh's `SETTINGS`, which the core reads as
    # defaults at every start. Left, a reset came back with them.
    "etc/gexis/settings-seed.json",
)
#: Emptied, the folder itself kept (its owner and mode belong to the image).
#: Never the music folder (`/var/lib/gexis-music`, with Lyrion's playlists)
#: or the Pictures share (`/var/lib/gexis-core/pictures`): what the owner put
#: there stays (George, 2026-10-09, amending ADR-0132).
EMPTIED = (
    # The backups kept on the player (George: deleted). **Emptied, not
    # removed** (the review of 2026-10-12): the folder is the Backups share,
    # `pi`'s and group-writable from gexis-core's postinst. Removed, the share
    # was gone until the first backup, which made it again as root's - and
    # Samba, writing as `pi`, refused every backup copied back into it.
    "var/lib/gexis-core/backups",
    "etc/NetworkManager/system-connections",
    "var/lib/bluetooth",
    "var/log/journal",
    # **The panel browser's profile** (the review of 2026-10-12): cookies,
    # storage, history and cache of every page the panel showed, an external
    # idle page's included. kiosk.env keeps it off ~/.config "so a factory
    # reset or a wipe of browser state is one directory"; the reset had not
    # wiped it. The folder is `pi`'s, so emptied; this runs before the kiosk.
    "var/lib/gexis-kiosk",
)
#: **The core's config, and the image's copy of it** (George, 2026-10-12,
#: answer 4). firstrun.sh appends the flash-time `idle_url` to `CORE_TOML`;
#: the reset puts back `DEFAULT_CORE_TOML`, which gexis-core installs and its
#: postinst copied into place on a fresh card - so the result is exactly that
#: card's. Nothing else the device needs lives in it: the LMS server is the
#: `lms_server` setting (ADR-0107), and the rest are the code's defaults.
CORE_TOML = "etc/gexis/core.toml"
DEFAULT_CORE_TOML = "usr/share/gexis/defaults/core.toml"
#: The image's own name and time zone (pi-gen's defaults; ADR-0132 §3).
HOSTNAME = "raspberrypi"
TIMEZONE = "Europe/London"
#: What Spotify is called on a fresh card (go-librespot-config.yml).
SPOTIFY_NAME = "gexis"
#: `cmdline.txt` entries the player adds: the Wi-Fi country.
ADDED_TO_CMDLINE = ("cfg80211.ieee80211_regdom=",)


def request(path: Path = REQUEST) -> None:
    """What Settings does: ask for the reset at the next boot."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(time.strftime("%Y-%m-%dT%H:%M:%SZ\n", time.gmtime()))


def _remove(target: Path) -> bool:
    if target.is_symlink() or target.is_file():
        target.unlink()
        return True
    if target.is_dir():
        shutil.rmtree(target)
        return True
    return False


def _empty(folder: Path) -> int:
    count = 0
    if folder.is_dir():
        for child in folder.iterdir():
            if _remove(child):
                count += 1
    return count


def _cmdline(text: str) -> str:
    words = [w for w in text.split() if not w.startswith(ADDED_TO_CMDLINE)]
    return " ".join(words)


def wipe(root: Path = Path("/"), run=subprocess.run) -> list[str]:
    """Everything back to a freshly flashed card. Returns what was done, for
    the log. Never raises for a single step: a reset that stops halfway is
    worse than one that goes on and says what it could not do."""
    done: list[str] = []

    def step(what: str, action) -> None:
        try:
            if action():
                done.append(what)
        except Exception as exc:  # noqa: BLE001 - one step must not stop the rest
            logger.warning("factory reset: %s failed: %s", what, exc)

    for rel in REMOVED:
        step(rel, lambda rel=rel: _remove(root / rel))
    for rel in EMPTIED:
        step(f"{rel}/*", lambda rel=rel: _empty(root / rel) > 0)

    def core_toml() -> bool:
        default, target = root / DEFAULT_CORE_TOML, root / CORE_TOML
        if not default.is_file():
            # No copy to go back to (a core from before the package shipped
            # one): without the file the core reads the code's defaults,
            # which is what the image's copy - comments only - amounts to.
            return _remove(target)
        if target.is_file() and target.read_bytes() == default.read_bytes():
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(f".{target.name}.reset")
        shutil.copyfile(default, partial)
        partial.chmod(0o644)
        partial.replace(target)
        return True
    step(CORE_TOML, core_toml)

    def hostname() -> bool:
        (root / "etc/hostname").write_text(HOSTNAME + "\n")
        hosts = root / "etc/hosts"
        if hosts.exists():
            lines = [f"127.0.1.1\t{HOSTNAME}" if line.startswith("127.0.1.1") else line
                     for line in hosts.read_text().splitlines()]
            hosts.write_text("\n".join(lines) + "\n")
        if root == Path("/"):
            # The kernel took the old name from /etc/hostname earlier in this
            # boot; setup would advertise it until the next start.
            run(["hostname", HOSTNAME], capture_output=True, text=True, check=False)
        return True
    step("hostname", hostname)

    def spotify_name() -> bool:
        config = root / "var/lib/go-librespot/config.yml"
        if not config.exists() and not config.is_symlink():
            return False

        def named(text: str) -> str:
            lines = [f"device_name: {SPOTIFY_NAME}" if line.startswith("device_name:") else line
                     for line in text.splitlines()]
            return "\n".join(lines) + "\n"
        # The Spotify account's folder: never through a link (ADR-0198 F18).
        device_name.rewrite_plain(config, named)
        return True
    step("Spotify's name", spotify_name)

    def timezone() -> bool:
        zone = root / "usr/share/zoneinfo" / TIMEZONE
        localtime = root / "etc/localtime"
        if localtime.is_symlink() or localtime.exists():
            localtime.unlink()
        localtime.symlink_to(Path("/usr/share/zoneinfo") / TIMEZONE if root == Path("/") else zone)
        (root / "etc/timezone").write_text(TIMEZONE + "\n")
        return True
    step("time zone", timezone)

    def cmdline() -> bool:
        path = root / "boot/firmware/cmdline.txt"
        if not path.exists():
            return False
        before = path.read_text()
        after = _cmdline(screen_apply.with_video(before.strip(), None)) + "\n"
        if after != before:
            # Never truncated in place on the FAT boot partition (the
            # review of 1.16.1): a power cut there leaves no `root=`.
            screen_apply.replace_durably(path, after)
            return True
        return False
    step("cmdline.txt", cmdline)

    def config_txt() -> bool:
        path = root / "boot/firmware/config.txt"
        if not path.exists():
            return False
        before = path.read_text()
        after = board_apply.with_block(before, None)
        if screen_apply.overlays_in(after):
            # **The screen's block goes too** (ADR-0158; the review of
            # 1.16.1): left, the reset's own boot found the panel up with no
            # screen chosen, laid it out without the block, and restarted.
            after = screen_apply.with_overlays(after, ())
        if after != before:
            screen_apply.replace_durably(path, after)
            return True
        return False
    step("config.txt", config_txt)

    def skin_packs() -> bool:
        if root != Path("/"):
            return False
        listed = run(["dpkg-query", "-W", "-f", "${Package} ${Status}\\n", "gexis-skins*"],
                     capture_output=True, text=True, check=False)
        packs = [line.split()[0] for line in listed.stdout.splitlines()
                 if line.strip().endswith("installed") and " not-installed" not in line]
        if not packs:
            return False
        run(["dpkg", "--purge", *packs], capture_output=True, text=True, check=False)
        return True
    step("skin packs", skin_packs)

    return done


def main() -> int:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(name)s: %(message)s")
    if not REQUEST.exists():
        return 0
    logger.info("factory reset: requested %s; wiping", REQUEST.read_text().strip())
    done = wipe()
    logger.info("factory reset: done - %s", ", ".join(done) or "nothing to remove")
    REQUEST.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
