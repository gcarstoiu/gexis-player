# SPDX-License-Identifier: GPL-3.0-or-later
"""**Plugins a user uploads** (ADR-0106, Phase 13a).

Not part of Gexis Player, installed and run at the user's own risk. What this
module owns is the part that must be right whoever built the package:

- **Checked before anything is written.** The manifest parses and passes the
  contract's own validation; its id is nobody else's; no path in the archive
  escapes it; the command it names exists and is built for this machine.
- **Installed where nothing of ours lives**: `/var/lib/gexis/plugins/<id>/
  <version>/`, with `current` pointing at it and the previous version kept for
  one step back. Never under `/usr` or `/etc`.
- **Run by a unit the player writes.** The manifest carries no `unit`; the
  plugin runs under `gexis-uploaded-<kind>@<id>.service`, a template in the
  image with the sandbox in it (ADR-0106): a temporary user per run, the system
  read-only, the sound card only for a renderer, the network open.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import lzma
import re
import shutil
import tarfile
import tempfile
import zlib
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from gexis_core import plugins

logger = logging.getLogger("gexis_core.uploads")

UPLOADS = Path("/var/lib/gexis/plugins")
#: What the archive may weigh. Plexamp, the largest renderer this device
#: runs, is 14 MB compressed; this is room for a good deal more than that.
MAX_BYTES = 200 * 1024 * 1024
#: What it may unpack to, so a small archive cannot fill the card.
MAX_UNPACKED = 600 * 1024 * 1024
VERSION = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.+~-]{0,39}$")
#: Names `install` keeps beside the versions (ADR-0199 C6).
RESERVED = frozenset({"current"})
#: What plugin.json may weigh (ADR-0199 C3); the largest known is under 2 KB.
MAX_MANIFEST = 64 * 1024
#: Where an upload is streamed before it is checked (ADR-0199 C3). One at a
#: time, so a file here when the next begins was left by a stop.
PARTS = Path("/var/lib/gexis/plugin-upload")
#: What reading a damaged or cut-short archive raises (ADR-0199 C4).
_DAMAGED = (tarfile.TarError, OSError, EOFError, zlib.error, lzma.LZMAError)
#: ELF's `e_machine` for AArch64 - the Pi 4 running a 64-bit system.
EM_AARCH64 = 0xB7


class Refused(ValueError):
    """Why a package was not installed, in words a person can act on."""


class NeedsConsent(Exception):
    """ADR-0170: the package asks for permissions its person has not agreed
    to yet; nothing was installed. The screen lists them and sends it again."""

    def __init__(self, checked: "Checked", missing: tuple[str, ...]):
        super().__init__(f"{checked.id} asks for {', '.join(missing)}")
        self.checked, self.missing = checked, missing


@dataclass(frozen=True)
class Checked:
    manifest: dict
    id: str
    version: str
    kind: str
    run: str
    #: The version it replaced, or None for a first install.
    previous: str | None = None
    #: ADR-0170: what it asks for beyond the sandbox.
    permissions: tuple[str, ...] = ()


def unit_for(plugin_id: str, kind: str) -> str:
    """The unit an uploaded plugin runs under - never one it brings."""
    return f"gexis-uploaded-{kind}@{plugin_id}.service"


_UNIT = re.compile(r"^gexis-uploaded-(?:renderer|service)@([^/@]+)\.service$")


def plugin_of_unit(unit: str) -> str | None:
    """The id of the uploaded plugin a unit runs, `unit_for` read back; None
    for any other unit (ADR-0199 C5)."""
    found = _UNIT.match(unit or "")
    return found.group(1) if found else None


def _members(tar: tarfile.TarFile) -> list[tarfile.TarInfo]:
    """The members, none named twice with different contents and none inside
    a link: either lets an archive unpack a file over the one `check` read
    (the review of 1.16.1). A name listed twice the same, as `tar` does with
    a file named beside its folder, is one file."""
    members = tar.getmembers()
    links = {PurePosixPath(m.name) for m in members if m.issym()}
    seen: dict[PurePosixPath, tarfile.TarInfo] = {}
    total = 0
    for m in members:
        path = PurePosixPath(m.name)
        if path in seen and not _same(tar, seen[path], m):
            raise Refused(f"{m.name} is in the package twice")
        seen[path] = m
        if any(parent in links for parent in path.parents):
            raise Refused(f"{m.name} is inside a link in the package")
        if path.is_absolute() or ".." in path.parts:
            raise Refused(f"{m.name} points outside the package")
        if m.isdev() or m.isfifo():
            raise Refused(f"{m.name} is a device or a pipe")
        if m.issym() or m.islnk():
            target = PurePosixPath(m.linkname)
            resolved = (path.parent / target) if m.issym() else target
            if target.is_absolute() or ".." in PurePosixPath(*resolved.parts).parts:
                raise Refused(f"{m.name} links outside the package")
        total += max(m.size, 0)
        if total > MAX_UNPACKED:
            raise Refused("it unpacks to more than 600 MB")
    return members


def _same(tar: tarfile.TarFile, a: tarfile.TarInfo, b: tarfile.TarInfo) -> bool:
    if (a.type, a.size, a.linkname) != (b.type, b.size, b.linkname):
        return False
    return not a.isfile() or _digest(tar, a) == _digest(tar, b)


def _digest(tar: tarfile.TarFile, member: tarfile.TarInfo) -> bytes:
    digest = hashlib.sha256()
    with tar.extractfile(member) as data:
        for chunk in iter(lambda: data.read(1 << 20), b""):
            digest.update(chunk)
    return digest.digest()


def _executable_for_this_machine(data: bytes) -> bool:
    """An aarch64 ELF, or a script with an interpreter line."""
    if data[:4] == b"\x7fELF":
        return len(data) > 20 and int.from_bytes(data[18:20], "little") == EM_AARCH64
    return data[:2] == b"#!"


def upload_part(directory: Path | None = None) -> tuple[int, Path]:
    """ADR-0199 C3: an open file for the upload under way, in a folder only
    root reads; whatever an earlier one left there goes first."""
    directory = directory or PARTS
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    for old in directory.iterdir():
        if old.is_symlink() or old.is_file():
            old.unlink(missing_ok=True)
    fd, name = tempfile.mkstemp(suffix=".part", dir=directory)
    return fd, Path(name)


def _open(archive: bytes | Path) -> tarfile.TarFile:
    """The package as bytes (from the catalogue) or a file (an upload)."""
    try:
        if isinstance(archive, (bytes, bytearray)):
            return tarfile.open(fileobj=io.BytesIO(archive), mode="r:*")
        return tarfile.open(archive, mode="r:*")
    except (tarfile.TarError, OSError):
        raise Refused("it is not a .tar.gz package") from None
    except _DAMAGED:
        raise Refused("it is damaged or cut short") from None


@contextmanager
def _reading():
    """ADR-0199 C4: a damaged archive is a refusal with its reason."""
    try:
        yield
    except _DAMAGED:
        raise Refused("it is damaged or cut short") from None


def _read_through(tar: tarfile.TarFile, members: list[tarfile.TarInfo]) -> None:
    """ADR-0199 C4: read to its end, so a compressed archive's own check
    (gzip's CRC) is reached, and every member's data is there."""
    stream = tar.fileobj
    while stream.read(1 << 20):
        pass
    end = max((m.offset_data + m.size for m in members if m.isfile() and not m.issparse()), default=0)
    if stream.tell() < end:
        raise tarfile.ReadError("the archive ends inside a member")


def check(archive: bytes | Path, *, ours: set[str], installed: dict[str, str]) -> Checked:
    """Everything that decides whether the package goes in, before it does.

    `ours` are the ids that belong to the player (built in or shipped);
    `installed` maps an uploaded plugin's id to its installed version.
    """
    size = len(archive) if isinstance(archive, (bytes, bytearray)) else Path(archive).stat().st_size
    if size > MAX_BYTES:
        raise Refused("it is larger than 200 MB")
    with _open(archive) as tar:
        with _reading():
            members = _members(tar)
            _read_through(tar, members)
        # As named, `./` dropped: stripped of every leading dot, `.plugin.json`
        # was read as the manifest (the review of 1.16.1).
        names = {PurePosixPath(m.name).as_posix(): m for m in members}
        if "plugin.json" not in names:
            raise Refused("plugin.json is not at the top of the package")
        with _reading():
            stream = tar.extractfile(names["plugin.json"])
            data = stream.read(MAX_MANIFEST + 1) if stream is not None else b""
        if len(data) > MAX_MANIFEST:
            raise Refused(f"plugin.json is larger than {MAX_MANIFEST // 1024} KB")
        try:
            raw = json.loads(data)
        except ValueError:
            raise Refused("plugin.json is not readable JSON") from None
        if not isinstance(raw, dict):
            raise Refused("plugin.json is not an object")
        if "unit" in raw:
            raise Refused("an uploaded plugin may not bring its own unit; the player writes it")
        if raw.get("enabled_row") is not None:
            # ADR-0199 C7: its switch is its own, `<id>.enabled`.
            raise Refused("an uploaded plugin may not name its switch (enabled_row); the player gives it one")
        for field in ("version", "run"):
            if not isinstance(raw.get(field), str) or not raw[field]:
                raise Refused(f"plugin.json has no {field!r}")
        if not VERSION.match(raw["version"]):
            raise Refused(f"{raw['version']!r} is not a usable version")
        if raw["version"] in RESERVED:
            raise Refused(f"{raw['version']!r} is the player's own name for the version in use, "
                          "not a usable version")
        try:
            parsed = plugins.parse({**raw, "unit": "placeholder.service"})
        except plugins.BadManifest as exc:
            raise Refused(f"plugin.json: {exc}") from None
        if parsed.id in ours:
            raise Refused(f"{parsed.id!r} belongs to the player")
        # **Rows Settings would leave out are refused here** (ADR-0178
        # decision 4): installed, the plugin came up with no switch and no
        # settings, and nothing said why.
        from gexis_core.settings_registry import Settings, load_registry

        problems: dict[str, str] = {}
        # As the start builds them: with the Retry row of a plugin that
        # downloads its software (ADR-0198 F22).
        downloads = {parsed.id: parsed.id} if parsed.downloads else None
        Settings.with_plugins(load_registry(), [parsed], downloads, problems=problems)
        if parsed.id in problems:
            raise Refused(f"plugin.json: {problems[parsed.id]}")
        if installed.get(parsed.id) == raw["version"]:
            raise Refused(f"version {raw['version']} of {parsed.id} is already installed")
        run = PurePosixPath(raw["run"])
        if run.is_absolute() or ".." in run.parts or run.as_posix() not in names:
            raise Refused(f"the command {raw['run']!r} is not in the package")
        member = names[run.as_posix()]
        if not member.isfile():
            raise Refused(f"the command {raw['run']!r} is not a file")
        with _reading():
            head = tar.extractfile(member).read(64)
        if not _executable_for_this_machine(head):
            raise Refused(f"{raw['run']!r} is not built for this player (aarch64) or a script")
    return Checked(manifest=raw, id=parsed.id, version=raw["version"], kind=parsed.kind, run=run.as_posix(),
                   permissions=parsed.permissions)


def install(archive: bytes | Path, *, ours: set[str], root: Path = UPLOADS) -> Checked:
    """Check, then unpack beside what is there and switch `current` over.
    The version before it stays; anything older goes."""
    installed = {p.id: v for p, v in _installed_versions(root)}
    checked = check(archive, ours=ours, installed=installed)
    home = root / checked.id
    home.mkdir(parents=True, exist_ok=True)
    staging = home / f".{checked.version}.partial"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir()
    with _open(archive) as tar:
        # `data` refuses what `_members` already refused, as a second guard,
        # and drops setuid bits and ownership.
        tar.extractall(staging, filter="data")
    # **What is installed is what was checked** (the review of 1.16.1): the
    # manifest unpacked is read again, whatever the archive's trick.
    try:
        unpacked = json.loads((staging / "plugin.json").read_text())
    except (OSError, ValueError):
        unpacked = None
    if unpacked != checked.manifest:
        shutil.rmtree(staging, ignore_errors=True)
        raise Refused("plugin.json unpacks to something other than the one checked")
    (staging / checked.run).chmod((staging / checked.run).stat().st_mode | 0o555)
    target = home / checked.version
    shutil.rmtree(target, ignore_errors=True)
    staging.rename(target)
    previous = (home / "current").resolve().name if (home / "current").is_symlink() else None
    link = home / ".current.new"
    link.unlink(missing_ok=True)
    link.symlink_to(checked.version)
    link.replace(home / "current")
    for old in home.iterdir():
        if old.name.startswith(".") or old.name in ("current", checked.version, previous):
            continue
        if old.is_dir():
            shutil.rmtree(old, ignore_errors=True)
    logger.info("uploads: %s %s installed (previous %s)", checked.id, checked.version, previous)
    return replace(checked, previous=previous)


def _installed_versions(root: Path) -> list[tuple[plugins.Plugin, str]]:
    found = []
    try:
        homes = sorted(p for p in root.iterdir() if p.is_dir())
    except OSError:
        return found
    for home in homes:
        current = home / "current"
        manifest = current / "plugin.json"
        if not manifest.is_file():
            continue
        try:
            raw = json.loads(manifest.read_text())
            # ADR-0199 C7: an uploaded plugin's switch is always its own.
            plugin = plugins.parse({**raw, "unit": unit_for(raw.get("id", ""), raw.get("kind", "")),
                                    "enabled_row": None}, directory=current)
        except (OSError, ValueError) as exc:
            logger.warning("uploads: ignoring %s: %s", manifest, exc)
            continue
        if plugin.id != home.name:
            logger.warning("uploads: %s declares id %r; ignored", home, plugin.id)
            continue
        found.append((plugin, str(raw.get("version", ""))))
    return found


def installed(root: Path = UPLOADS, known: Path | None = None) -> list[plugins.Plugin]:
    """Every uploaded plugin whose current version reads, with the unit the
    player gives it, and whether it came from the catalogue (ADR-0168)."""
    mine = origins(known or KNOWN)
    return [replace(p, uploaded=True, catalogue=mine.get(p.id) == CATALOGUE)
            for p, _ in _installed_versions(root)]


def versions(root: Path = UPLOADS) -> dict[str, str]:
    """Every uploaded plugin's installed version, by id."""
    return {p.id: version for p, version in _installed_versions(root)}


#: **Which uploaded plugins this device has**, for backups (ADR-0106): a
#: backup keeps an uploaded plugin's settings and data, not its package, and
#: this is how a restored device knows what to ask for again.
KNOWN = Path("/var/lib/gexis/plugins-known.json")


def _read_known(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_known(path: Path, known: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(known, indent=1, sort_keys=True))
    tmp.replace(path)


def remember(root: Path = UPLOADS, path: Path = KNOWN) -> None:
    """Record every uploaded plugin now on the card, keeping the ones a
    restore brought back without their package, and where each came from."""
    known = _read_known(path)
    for plugin, version in _installed_versions(root):
        kept = {k: v for k, v in (known.get(plugin.id) or {}).items()
                if k in ("origin", "granted", "carried_on")}
        known[plugin.id] = {"name": plugin.name, "kind": plugin.kind, "area": plugin.area, "version": version,
                            **kept}
    _write_known(path, known)


#: **ADR-0168: a plugin installed from the catalogue**, as `origin` in the
#: record backups keep - so a restore installs it from there again.
CATALOGUE = "catalogue"


def known(path: Path = KNOWN) -> dict:
    """Every record, as stored."""
    return _read_known(path)


def record_missing(plugin_id: str, info: dict, path: Path = KNOWN) -> None:
    """ADR-0174: a plugin to be installed from where `info` says, as a restore
    records one brought back without its package."""
    entries = _read_known(path)
    entries[plugin_id] = {**info, **{k: v for k, v in (entries.get(plugin_id) or {}).items() if k == "granted"}}
    _write_known(path, entries)


def clear_flag(plugin_id: str, flag: str, path: Path = KNOWN) -> None:
    entries = _read_known(path)
    if isinstance(entries.get(plugin_id), dict) and entries[plugin_id].pop(flag, None) is not None:
        _write_known(path, entries)


def set_origin(plugin_id: str, origin: str | None, path: Path = KNOWN) -> None:
    known = _read_known(path)
    entry = known.setdefault(plugin_id, {})
    if origin:
        entry["origin"] = origin
    else:
        entry.pop("origin", None)
    _write_known(path, known)


def origins(path: Path = KNOWN) -> dict[str, str]:
    return {pid: info["origin"] for pid, info in _read_known(path).items()
            if isinstance(info, dict) and isinstance(info.get("origin"), str)}


def grant(plugin_id: str, names, path: Path = KNOWN) -> None:
    """ADR-0170: what the person adding it agreed to, kept with its record
    (and so in a backup); granted at the next start."""
    known = _read_known(path)
    entry = known.setdefault(plugin_id, {})
    if names:
        entry["granted"] = sorted(set(names))
    else:
        entry.pop("granted", None)
    _write_known(path, known)


def granted(path: Path = KNOWN) -> dict[str, tuple[str, ...]]:
    return {pid: tuple(info["granted"]) for pid, info in _read_known(path).items()
            if isinstance(info, dict) and isinstance(info.get("granted"), list)}


def grants(root: Path = UPLOADS, path: Path = KNOWN) -> dict[str, tuple[str, ...]]:
    """Each installed plugin's unit -> what it asks for and was agreed to:
    both, never one alone."""
    agreed = granted(path)
    return {unit_for(plugin.id, plugin.kind): tuple(n for n in plugin.permissions if n in agreed.get(plugin.id, ()))
            for plugin, _ in _installed_versions(root)}


def forget(plugin_id: str, path: Path = KNOWN) -> None:
    known = _read_known(path)
    if known.pop(plugin_id, None) is not None:
        _write_known(path, known)


def missing(root: Path = UPLOADS, path: Path = KNOWN) -> list[dict]:
    """Plugins the device knew and whose package is not here: after a
    restore, what has to be uploaded again. Settings and data are waiting."""
    here = {p.id for p, _ in _installed_versions(root)}
    return [{"id": pid, **info} for pid, info in sorted(_read_known(path).items()) if pid not in here]


#: Where systemd keeps a `DynamicUser` unit's `StateDirectory`, and the link
#: it makes to it.
STATE_PRIVATE = Path("/var/lib/private/gexis-uploaded")
STATE_LINK = Path("/var/lib/gexis-uploaded")


def remove_data(plugin_id: str, private: Path = STATE_PRIVATE, link: Path = STATE_LINK) -> None:
    """The plugin's own data, which Remove takes with it (ADR-0106)."""
    for place in (private / plugin_id, link / plugin_id):
        if place.is_symlink():
            place.unlink()
        elif place.is_dir():
            shutil.rmtree(place, ignore_errors=True)


def remove(plugin_id: str, root: Path = UPLOADS) -> bool:
    """Delete an uploaded plugin's versions. Its unit is stopped by the
    caller first; its data (the unit's state directory) goes with the unit."""
    home = root / plugin_id
    if not home.is_dir():
        return False
    shutil.rmtree(home)
    logger.info("uploads: %s removed", plugin_id)
    return True
