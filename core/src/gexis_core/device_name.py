# SPDX-License-Identifier: GPL-3.0-or-later
"""One name, written to the four places that advertise it (ADR-0048).

ADR-0022 §2 decided there is a single `device_name` and no per-service
override; §3 decided a rename is restart-gated. This is the mechanism, and
the part worth reading twice is that **nothing here takes effect now**.

The hostname and the Bluetooth alias *could* be set live. They are not: the
hostname is how the device is reached, so changing it from a phone is how
that phone loses its way back, and applying two of four immediately leaves
the device advertising one name over Bluetooth and another over LMS until
the next restart - a state nobody asked for and nobody can explain.

Every target is attempted and the result names the ones that failed. They
are four independent files and any one of them can refuse; a single boolean
would leave a device half-renamed with nothing on screen to say so.
"""
from __future__ import annotations

import json
import logging
import os
import re
import socket
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from gexis_core import plugin_env

logger = logging.getLogger(__name__)

#: What the image ships and what a name that sanitises to nothing falls back
#: to. The design's own fallback.
FALLBACK = "gexis"
#: What no name may carry into the four files: control characters (C0, DEL,
#: C1 - NEL among them), Unicode's line and paragraph separators, and lone
#: surrogates, which no encoder writes. Every line break here is a line of
#: someone else's choosing in an EnvironmentFile two renderer units read
#: (review, 2026-10-12). The settings row refuses the same set where it is
#: typed; this is for the ways in that do not pass the row - a restored
#: backup, setup's own rename.
UNWRITABLE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]+")
#: RFC 1123's limit on one label, which is what a `.local` name is.
HOSTNAME_MAX = 63

HOSTNAME_PATH = Path("/etc/hostname")
HOSTS_PATH = Path("/etc/hosts")
#: The image's interface to squeezelite's `-n`: the unit reads this rather
#: than carrying the name inside `ExecStart`, where only a drop-in restating
#: the whole command line could reach it (ADR-0048 §1).
ENV_PATH = Path("/etc/gexis/device-name.env")
ENV_KEY = "GEXIS_DEVICE_NAME"
LIBRESPOT_PATH = Path("/var/lib/go-librespot/config.yml")
#: BlueZ's adapter name. **Not `/etc/bluetooth/main.conf`'s `Name =`**,
#: which this wrote first and which does nothing: the shipped file says so
#: two lines above the setting - *"The plugin 'hostname' is loaded by
#: default and overides the Name set here so consider modifying
#: /etc/machine-info with variable PRETTY_HOSTNAME=<NewName> instead"* -
#: and the image had been setting it for months. It looked right only
#: because the hostname was the same string. Verified on the device
#: 2026-09-21: `Name = SofaPi` with no PRETTY_HOSTNAME gave `sofapi`;
#: PRETTY_HOSTNAME gave `SofaPi`.
MACHINE_INFO_PATH = Path("/etc/machine-info")


def sanitise(name: str) -> str:
    """The hostname for a typed name. Accents fold, case drops, anything
    outside `[a-z0-9-]` becomes a hyphen, and what is left is trimmed and
    capped. A name with nothing usable in it gives `gexis`, which is visible
    in the header rather than silently substituted (ADR-0022)."""
    folded = unicodedata.normalize("NFKD", name or "")
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    folded = re.sub(r"[^a-zA-Z0-9-]+", "-", folded).lower()
    return folded.strip("-")[:HOSTNAME_MAX].strip("-") or FALLBACK


@dataclass(frozen=True)
class Written:
    """What a rename managed. `ok` is every target, not most of them."""

    hostname: str
    failed: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.failed

    def to_json(self) -> dict:
        return {"hostname": self.hostname, "ok": self.ok, "failed": list(self.failed)}


def _replace_line(path: Path, pattern: str, line: str) -> None:
    """Rewrite the one line a pattern matches, or append it. Read, edit,
    write - the files are small and a rename is rare, so nothing here is
    worth streaming.

    **The line goes in through a function, not as a template** (review,
    2026-10-12): as a template its backslashes were read as escapes, so a
    player named 'AC\\DC' raised `bad escape \\D` before any file was
    written, and 'Den\\n' wrote a real newline."""
    text = path.read_text()
    new = _with_line(text, pattern, line)
    if new != text:
        path.write_text(new)


def _with_line(text: str, pattern: str, line: str) -> str:
    new, count = re.subn(pattern, lambda _match: line, text, count=1, flags=re.MULTILINE)
    if count == 0:
        new = text if text.endswith("\n") or not text else text + "\n"
        new += line + "\n"
    return new


def rewrite_plain(path: Path, edit: Callable[[str], str]) -> bool:
    """Rewrite a file in a folder another account owns, in place, only if it
    is a plain file with one name: never through a link (ADR-0198 F18).
    Raises OSError otherwise; returns whether the text changed."""
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "r+", encoding="utf-8") as file:
        seen = os.fstat(file.fileno())
        if not stat.S_ISREG(seen.st_mode) or seen.st_nlink != 1:
            raise OSError(f"{path} is not a plain file")
        text = file.read()
        new = edit(text)
        if new == text:
            return False
        file.seek(0)
        file.write(new)
        file.truncate()
    return True


def _write_hostname(host: str) -> None:
    HOSTNAME_PATH.write_text(host + "\n")
    if not HOSTS_PATH.exists():
        return
    # Debian's `127.0.1.1 <hostname>` line is what makes a machine able to
    # resolve its own name; without it sudo and anything else that tries
    # complains on every call.
    #
    # **Both names go on it while they differ.** A rename takes effect at the
    # restart (ADR-0048 §2), so between the two the system is still running
    # under the old name - and a hosts file naming only the new one would
    # leave the *current* hostname unresolvable for exactly that window. The
    # old alias is replaced outright by the next rename, so this never grows
    # past two.
    running = hostname()
    names = host if running in ("", host) else f"{host}\t{running}"
    _replace_line(HOSTS_PATH, r"^127\.0\.1\.1\s+.*$", f"127.0.1.1\t{names}")


def env_text(name: str) -> str:
    """`device-name.env` for `name`: the one line, and nothing else - four
    units read the file as their environment."""
    # Quoted the way systemd documents for an EnvironmentFile: unquoted, a
    # backslash is an escape there too, and 'AC\\DC' reached squeezelite as
    # 'ACDC' while the core looked for the name as typed.
    return f"{ENV_KEY}={plugin_env.quote(UNWRITABLE.sub(' ', name).strip())}\n"


def _write_env(name: str) -> None:
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    ENV_PATH.write_text(env_text(name))


def _write_librespot(name: str) -> None:
    # **A quoted scalar** (review, 2026-10-12). Unquoted, 'Kitchen: Main'
    # left go-librespot's config unparseable - Spotify Connect gone after the
    # restart, with the rename reported ok - '#2' was cut off as a comment
    # and '[Den]' became a list. A JSON string is a YAML double-quoted one.
    value = json.dumps(name, ensure_ascii=False)
    rewrite_plain(LIBRESPOT_PATH, lambda text: _with_line(text, r"^device_name:.*$", f"device_name: {value}"))


def _write_bluetooth(name: str) -> None:
    # Verbatim, spaces and capitals and all: PRETTY_HOSTNAME exists for a
    # human-readable name, which is exactly what the three display names
    # are. Read by bluetoothd at start, so it lands at the restart like the
    # other three rather than half-renaming a running device. Quoted, as
    # hostnamectl writes it: the file is read with systemd's env-file rules,
    # where an unquoted backslash is an escape.
    line = f"PRETTY_HOSTNAME={plugin_env.quote(name)}"
    MACHINE_INFO_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not MACHINE_INFO_PATH.exists():
        MACHINE_INFO_PATH.write_text(line + "\n")
        return
    _replace_line(MACHINE_INFO_PATH, r"^PRETTY_HOSTNAME=.*$", line)


#: The four, by the name the user would recognise.
TARGETS = ("Spotify", "Bluetooth", "Lyrion", "mDNS")


def apply(name: str) -> Written:
    """Write the name to all four. Takes effect at the next restart.

    The dispatch list is built here rather than held as a module constant:
    a constant binds each function at import, which made the hostname a
    `None` special case inside the loop and made the failure path
    unreachable from a test.
    """
    # A run of line breaks or other controls becomes one space rather than
    # refusing the rename: the files take what the person meant, on one line.
    name = UNWRITABLE.sub(" ", name).strip() or FALLBACK
    host = sanitise(name)
    steps = (
        ("Spotify", lambda: _write_librespot(name)),
        ("Bluetooth", lambda: _write_bluetooth(name)),
        ("Lyrion", lambda: _write_env(name)),
        # The only one that takes the sanitised form.
        ("mDNS", lambda: _write_hostname(host)),
    )
    failed = []
    for label, write in steps:
        try:
            write()
        except (OSError, ValueError) as exc:  # ValueError: a name the encoder refuses
            logger.warning("device name: %s not written: %s", label, exc)
            failed.append(label)
    return Written(hostname=host, failed=tuple(failed))


def apply_restored() -> Written | None:
    """**A restore brings the name back, everywhere** (George, 2026-09-30:
    *"For sure the backup name"*). A backup carries `device-name.env` - the
    name LMS and Spotify are announced by - and not the hostname or
    `machine-info`, which a rename also writes. Restoring gexis's backup onto
    a card set up as "Sofa PI" left LMS calling it `gexis` and the network
    calling it `sofa-pi`. So the restored name goes through `apply`, to all
    four, and lands at the reboot that follows every restore. None when the
    archive held no name."""
    name = lms_player("")
    return apply(name) if name else None


def lms_player(fallback: str, path: Path | None = None) -> str:
    """The name squeezelite announces to LMS: what `squeezelite.service`
    reads from `device-name.env` for its `-n`, which is what a rename writes.

    **The core finds its own player by this name**, so it has to be the same
    string squeezelite used. It was the configured `lms_player_name`
    ("gexis") until 2026-09-29, and every rename left LMS unavailable: the
    first blank card, set up as "Living Room Sofa", announced that name and the
    core kept looking for "gexis". Phase 9e's rename gate checked that the four
    services *advertised* the new name, not that the core could still find
    its own player (LESSONS 39). Both are read at start, and a rename applies
    at the next restart, so the two cannot disagree.
    """
    path = path or ENV_PATH
    try:
        return name_in(path.read_text()) or fallback
    except OSError:
        return fallback


def name_in(text: str) -> str | None:
    """The name a `device-name.env`'s text holds, or None."""
    for line in text.splitlines():
        key, _, value = line.partition("=")
        value = _unquoted(value.strip())
        if key.strip() == ENV_KEY and value.strip():
            return value.strip()
    return None


def _unquoted(value: str) -> str:
    """The value systemd hands the unit, for the forms this module writes:
    `plugin_env.quote`'s double quotes with `\\` and `"` escaped, or a bare
    word from an image older than the quoting."""
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return re.sub(r"\\(.)", lambda m: m.group(1), value[1:-1])
    return value


def hostname() -> str:
    return socket.gethostname()


def address() -> str | None:
    """The address this device is reached on, from the routing table.

    **Not `gethostbyname(gethostname())`**, which answers `127.0.1.1` on a
    Debian-derived image - true, and useless to someone trying to type it
    into a phone. A UDP socket "connected" to a documentation address
    (TEST-NET-1, RFC 5737) sends nothing and reports the interface that
    would carry it.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 9))
        return sock.getsockname()[0]
    except OSError:
        return None
    finally:
        sock.close()
