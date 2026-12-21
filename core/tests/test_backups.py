# SPDX-License-Identifier: GPL-3.0-or-later
"""**ADR-0083: a backup leaves the device.**

The share is guest-writable, so an archive in it is not necessarily one we
made. Most of what is tested here is that.
"""
from __future__ import annotations

import gzip
import os
import tarfile
import time
from pathlib import Path

import pytest

from gexis_core import backups


def _device(root):
    """A device tree with the things a flash destroys."""
    (root / "var/lib/gexis-core").mkdir(parents=True)
    (root / "etc/gexis").mkdir(parents=True)
    (root / "var/lib/bluetooth/11:22").mkdir(parents=True)
    (root / "var/lib/go-librespot").mkdir(parents=True)
    (root / "var/lib/go-librespot/state.json").write_text('{"credentials": {}}')
    (root / "var/lib/gexis-core/settings.db").write_text("settings")
    (root / "var/lib/gexis-core/enrichment.db").write_text("enrichment")
    (root / "etc/gexis/core.toml").write_text('idle_url = "secret"')
    (root / "etc/gexis/device-name.env").write_text("GEXIS_DEVICE_NAME=gexis\n")
    (root / "var/lib/bluetooth/11:22/info").write_text("paired")
    # ADR-0174: Beszel's agent and hub are catalogue plugins, their data in
    # their own folders - the fingerprint, and the hub's history.
    (root / "var/lib/private/gexis-uploaded/beszel").mkdir(parents=True)
    (root / "var/lib/private/gexis-uploaded/beszel/fingerprint").write_text("ec4c41e0")
    (root / "var/lib/private/gexis-uploaded/beszel-hub").mkdir(parents=True)
    (root / "var/lib/private/gexis-uploaded/beszel-hub/data.db").write_bytes(b"hub")
    # ADR-0115: the Lyrion server's settings and saved playlists.
    (root / "var/lib/squeezeboxserver/prefs").mkdir(parents=True)
    (root / "var/lib/squeezeboxserver/prefs/server.prefs").write_text("---\n")
    (root / "var/lib/gexis-music/Playlists").mkdir(parents=True)
    (root / "var/lib/gexis-music/Playlists/Evening.m3u").write_text("#EXTM3U\n")
    # ADR-0174: Plexamp's store, in its plugin's own folder.
    (root / "var/lib/private/gexis-uploaded/plexamp/.local/share/Plexamp/Settings").mkdir(parents=True)
    (root / "var/lib/private/gexis-uploaded/plexamp/.local/share/Plexamp/Settings/%40Plexamp%3Auser%3Atoken").write_text("Stoken")
    # ADR-0106: an uploaded plugin's data and the list of them.
    (root / "var/lib/private/gexis-uploaded/radiofoo").mkdir(parents=True)
    (root / "var/lib/private/gexis-uploaded/radiofoo/state").write_text("learned")
    (root / "var/lib/gexis").mkdir(parents=True, exist_ok=True)
    (root / "var/lib/gexis/plugins-known.json").write_text('{"radiofoo": {"version": "1.0.0"}}')
    return root


def test_it_holds_what_a_flash_destroys(tmp_path):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)

    with tarfile.open(out / name) as archive:
        held = set(archive.getnames())
    for member in backups.MEMBERS:
        assert any(n == member or n.startswith(member + "/") for n in held), member


def test_it_holds_the_spotify_pairing(tmp_path):
    """**The one the first backup missed.** George reflashed, the restore put
    everything else back, and the device came up as a brand-new never-paired
    Spotify player - `credentials: {username: "", data: null}`."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)

    with tarfile.open(out / name) as archive:
        held = set(archive.getnames())
    assert "var/lib/go-librespot/state.json" in held


def test_the_spotify_sign_in_is_archived_as_pi_s(tmp_path):
    """ADR-0179: go-librespot has an account of its own, and its unit gives
    it the folder at every start. The archive names `pi` and `audio` for the
    sign-in, as every backup before had it, so an older release - whose
    go-librespot runs as pi - restores it to a user who can read it."""
    import pwd
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    with tarfile.open(out / name) as archive:
        sign_in = archive.getmember("var/lib/go-librespot/state.json")
        other = archive.getmember("var/lib/gexis-core/settings.db")
    assert (sign_in.uname, sign_in.gname) == ("pi", "audio")
    assert other.uname == pwd.getpwuid(os.getuid()).pw_name, "the rest as it is on disk"


def test_it_leaves_go_librespots_config_to_the_image(tmp_path):
    """**ADR-0095.** `config.yml` is the image's; restored over a newer image it
    would name the device the renderer used to use."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    (root / "var/lib/go-librespot/config.yml").write_text("audio_device: output")
    name = backups.create("gexis", out, root)

    with tarfile.open(out / name) as archive:
        held = set(archive.getnames())
    assert "var/lib/go-librespot/config.yml" not in held


def test_an_old_archive_restores_the_pairing_and_not_the_config(tmp_path):
    """Every backup made before this change holds the whole directory. It must
    still restore - the pairing is why it exists - without the config."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    (root / "var/lib/go-librespot/config.yml").write_text("audio_device: output")
    out.mkdir()
    old = out / "gexis-gexis-20260925-120000.tgz"
    with tarfile.open(old, "w:gz") as archive:
        archive.add(root / "var/lib/go-librespot", arcname="var/lib/go-librespot")
        archive.add(root / "var/lib/gexis-core/settings.db", arcname="var/lib/gexis-core/settings.db")
    fresh = tmp_path / "fresh"
    backups.restore(old.name, out, fresh)
    assert (fresh / "var/lib/go-librespot/state.json").exists()
    assert not (fresh / "var/lib/go-librespot/config.yml").exists()
    assert (fresh / "var/lib/gexis-core/settings.db").exists()


def test_anything_else_outside_the_list_is_still_refused(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (tmp_path / "evil").write_text("x")
    bad = out / "gexis-gexis-20260925-120001.tgz"
    with tarfile.open(bad, "w:gz") as archive:
        archive.add(tmp_path / "evil", arcname="etc/sudoers.d/evil")
    with pytest.raises(ValueError):
        backups.restore(bad.name, out, tmp_path / "fresh")


def test_it_holds_the_beszel_fingerprint(tmp_path):
    """**The same lesson, applied before it could be learned twice** (ADR-0087).
    The agent's fingerprint is the identity the hub binds this system to, so a
    reflash that loses it is a device the hub no longer recognises - which is
    exactly what happened to the Spotify pairing above."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)

    with tarfile.open(out / name) as archive:
        held = set(archive.getnames())
    assert "var/lib/private/gexis-uploaded/beszel/fingerprint" in held


def test_a_plugin_s_cache_stays_out(tmp_path):
    """ADR-0174: Plexamp's software and its engine's cache, 200 MB and more,
    live in its folder's `.cache` - downloaded or built again, never backed
    up. Its claim beside them is."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    folder = root / "var/lib/private/gexis-uploaded/plexamp"
    (folder / ".cache/plexamp/js").mkdir(parents=True)
    (folder / ".cache/plexamp/js/index.js").write_text("plexamp")
    (folder / ".cache/Library/Caches").mkdir(parents=True)
    (folder / "Library").symlink_to(".cache/Library")
    (root / "var/lib/private/gexis-uploaded/radiofoo/.cache").mkdir()
    (root / "var/lib/private/gexis-uploaded/radiofoo/.cache/tiles").write_text("x")
    name = backups.create("gexis", out, root)
    with tarfile.open(out / name) as archive:
        held = set(archive.getnames())
    assert not any("/.cache" in n or n.endswith("/Library") for n in held), sorted(held)
    assert "var/lib/private/gexis-uploaded/plexamp/.local/share/Plexamp/Settings/%40Plexamp%3Auser%3Atoken" in held
    assert "var/lib/private/gexis-uploaded/radiofoo/state" in held


def test_an_older_backup_s_beszel_and_plexamp_data_goes_back_where_it_was(tmp_path):
    """ADR-0174: a backup from before the move holds the agent's fingerprint,
    the hub's store and Plexamp's claim in their old places. They are put
    back there, and the carry-over moves them into the plugins' folders at
    the next start."""
    import io
    out = tmp_path / "out"
    out.mkdir()
    name = "gexis.backup.tar.gz"
    with tarfile.open(out / name, "w:gz") as archive:
        for path, data in (("var/lib/beszel-agent/fingerprint", b"ec4c41e0"),
                           ("var/lib/beszel-hub/data.db", b"hub"),
                           ("home/pi/.local/share/Plexamp/Settings/token", b"Stoken"),
                           ("var/lib/gexis-core/settings.db", b"settings")):
            info = tarfile.TarInfo(path)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    target = _device(tmp_path / "target")
    backups.restore_file(out / name, target, run=None)
    assert (target / "var/lib/beszel-agent/fingerprint").read_text() == "ec4c41e0"
    assert (target / "var/lib/beszel-hub/data.db").read_bytes() == b"hub"
    assert (target / "home/pi/.local/share/Plexamp/Settings/token").read_bytes() == b"Stoken"


def test_it_holds_the_plexamp_claim_and_puts_it_back(tmp_path):
    """**The third of these, and the one that was not caught in time.** George
    reflashed, restored, and Plexamp came up unclaimed and missing from the
    Plex player list; the claim token that made it is single-use. This one
    goes round the whole loop, because it is the first member under a home
    directory rather than /var/lib."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    token = "var/lib/private/gexis-uploaded/plexamp/.local/share/Plexamp/Settings/%40Plexamp%3Auser%3Atoken"

    with tarfile.open(out / name) as archive:
        assert token in set(archive.getnames())

    fresh = tmp_path / "fresh"
    fresh.mkdir()
    backups.restore(name, out, fresh)
    assert (fresh / token).read_text() == "Stoken"


def test_a_missing_member_is_skipped_not_fatal(tmp_path):
    """A device that has never paired anything has no /var/lib/bluetooth, and
    that is not an error."""
    root = _device(tmp_path / "root")
    for path in (root / "var/lib/bluetooth/11:22/info", root / "var/lib/bluetooth/11:22",
                 root / "var/lib/bluetooth"):
        path.rmdir() if path.is_dir() else path.unlink()

    name = backups.create("gexis", tmp_path / "out", root)
    assert (tmp_path / "out" / name).is_file()


def test_the_name_carries_the_device_and_the_time(tmp_path):
    name = backups.create("Living Room!", tmp_path / "out", _device(tmp_path / "root"))
    assert name.startswith("gexis-living-room-")
    assert backups.NAME.match(name)


def test_a_half_written_archive_is_never_listed(tmp_path, monkeypatch):
    """The share is read by a person who cannot tell a partial file from a
    whole one, so it is written aside and renamed."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"

    real = tarfile.open

    def explode(*args, **kwargs):
        handle = real(*args, **kwargs)
        original = handle.addfile

        def boom(*a, **k):
            original(*a, **k)
            raise OSError("no space left on device")

        handle.addfile = boom
        return handle

    monkeypatch.setattr(tarfile, "open", explode)
    with pytest.raises(OSError):
        backups.create("gexis", out, root)

    assert backups.available(out) == []
    assert not list(out.glob("*.tgz"))


def test_only_our_own_archives_are_listed(tmp_path):
    """Anyone on the LAN can drop anything in there."""
    out = tmp_path / "out"
    backups.create("gexis", out, _device(tmp_path / "root"))
    (out / "holiday-photos.tgz").write_text("not ours")
    (out / "notes.txt").write_text("not ours either")
    (out / "sub").mkdir()

    listed = backups.available(out)
    assert len(listed) == 1
    assert backups.NAME.match(listed[0].name)


def test_newest_first(tmp_path):
    out = tmp_path / "out"
    root = _device(tmp_path / "root")
    first = backups.create("gexis", out, root)
    time.sleep(0.01)
    (out / first).touch()
    second = out / "gexis-gexis-20200101-000000.tgz"
    second.write_bytes((out / first).read_bytes())
    import os
    os.utime(second, (0, 0))

    assert [a.name for a in backups.available(out)] == [first, second.name]


def test_a_missing_directory_is_no_backups_not_a_crash(tmp_path):
    assert backups.available(tmp_path / "never-made") == []


# ---------------------------------------------------------------------------
# Restore, where the share being writable by anyone starts to matter.
# ---------------------------------------------------------------------------


def _hostile(path, member_name, *, link_to=None):
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo(member_name)
        if link_to:
            info.type = tarfile.SYMTYPE
            info.linkname = link_to
            archive.addfile(info)
        else:
            payload = b"pwned"
            info.size = len(payload)
            import io
            archive.addfile(info, io.BytesIO(payload))


def test_restore_puts_it_back(tmp_path):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    (root / "var/lib/gexis-core/settings.db").write_text("clobbered")

    backups.restore(name, out, root)
    assert (root / "var/lib/gexis-core/settings.db").read_text() == "settings"


def test_a_name_that_is_not_ours_is_refused(tmp_path):
    for name in ("../../etc/passwd", "holiday.tgz", "gexis-x-1.tgz", "a/b.tgz"):
        with pytest.raises(ValueError):
            backups.restore(name, tmp_path, tmp_path)


def test_an_archive_that_writes_outside_our_paths_is_refused(tmp_path):
    """**The one that matters.** Anyone on the LAN can put a file in that
    share, and `extractall` would happily write `etc/shadow`."""
    out = tmp_path / "out"
    out.mkdir()
    name = "gexis-gexis-20260925-120000.tgz"
    _hostile(out / name, "etc/shadow")

    with pytest.raises(ValueError, match="refuses to write"):
        backups.restore(name, out, tmp_path / "root")
    assert not (tmp_path / "root").exists()


def test_a_link_is_never_made(tmp_path):
    """A symlink member is how an archive writes somewhere its names do not
    mention. Under our paths it is left out (Finding 125 #5: refusing the
    archive for it made backups unrestorable); anywhere else the archive is
    still refused."""
    import os
    out = tmp_path / "out"
    out.mkdir()
    name = "gexis-gexis-20260925-120000.tgz"
    _hostile(out / name, "var/lib/gexis-core/settings.db", link_to="/etc/shadow")

    backups.restore(name, out, tmp_path / "root")
    assert not os.path.lexists(tmp_path / "root/var/lib/gexis-core/settings.db")

    _hostile(out / name, "etc/shadow", link_to="/tmp/x")
    with pytest.raises(ValueError, match="refuses to write"):
        backups.restore(name, out, tmp_path / "elsewhere")
    assert not (tmp_path / "elsewhere").exists()


@pytest.mark.parametrize("member", [
    # Under an allowed path by its first characters, then back out.
    "var/lib/bluetooth/../../../etc/cron.d/evil",
    "var/lib/bluetooth/11:22/../../../../etc/cron.d/evil",
    # A sibling that only starts like one of ours.
    "var/lib/bluetoothX/evil",
    "var/lib/gexis-core/settings.db.evil",
    # Absolute, and spelled so a prefix match would not see it.
    "/var/lib/bluetooth/evil",
    "./var/lib/bluetooth/evil",
    "var/lib/bluetooth//evil",
])
def test_a_member_that_climbs_out_of_our_paths_is_refused(tmp_path, member):
    """**The review of 2026-10-12.** The check matched names by their first
    characters, so `var/lib/bluetooth/../../../etc/cron.d/evil` passed it;
    on the device's Python 3.13 `extractall` follows the `..`, as root, and
    the reboot after a restore runs what it planted. Here the root is a
    folder, so the escape lands inside it - which is where we look."""
    out = tmp_path / "out"
    out.mkdir()
    name = "gexis-gexis-20260925-120000.tgz"
    _hostile(out / name, member)
    root = tmp_path / "root"

    with pytest.raises(ValueError, match="refuses"):
        backups.restore(name, out, root)
    assert not (root / "etc/cron.d/evil").exists()
    assert not list(tmp_path.rglob("evil"))


@pytest.mark.parametrize("kind", [tarfile.LNKTYPE, tarfile.FIFOTYPE, tarfile.CHRTYPE, tarfile.BLKTYPE])
def test_a_hard_link_or_a_device_is_never_made(tmp_path, kind):
    """Left out under our paths (Finding 125 #5), refused anywhere else."""
    import os
    out = tmp_path / "out"
    out.mkdir()
    for where, root in (("var/lib/bluetooth/evil", tmp_path / "root"), ("etc/evil", tmp_path / "elsewhere")):
        name = "gexis-gexis-20260925-120000.tgz"
        with tarfile.open(out / name, "w:gz") as archive:
            info = tarfile.TarInfo(where)
            info.type = kind
            info.linkname = "/etc/shadow" if kind == tarfile.LNKTYPE else ""
            archive.addfile(info)
        if where.startswith("etc/"):
            with pytest.raises(ValueError, match="refuses"):
                backups.restore(name, out, root)
            assert not root.exists()
        else:
            assert backups.restore_file(out / name, root) == 0
            assert not os.path.lexists(root / where)


def test_a_setuid_bit_is_not_put_back(tmp_path):
    """A file under one of our paths, but marked to run as its owner."""
    import io
    out = tmp_path / "out"
    out.mkdir()
    name = "gexis-gexis-20260925-120000.tgz"
    with tarfile.open(out / name, "w:gz") as archive:
        info = tarfile.TarInfo("home/pi/.local/share/Plexamp/run")
        info.mode = 0o4755
        info.size = 5
        archive.addfile(info, io.BytesIO(b"pwned"))

    backups.restore(name, out, tmp_path / "root")
    assert (tmp_path / "root/home/pi/.local/share/Plexamp/run").stat().st_mode & 0o7000 == 0


def test_the_extraction_keeps_owners_and_refuses_what_escapes(tmp_path, monkeypatch):
    """**Not the default filter**: Python 3.13, on the device, has none (every
    file as the archive says, links and all), and 3.14's `data` would put
    Plexamp's claim back owned by root, where `pi` cannot write it. `tar`
    keeps owners and still refuses a path that leaves the root - decided
    for every member, now that the extraction is the module's own (Finding
    125 #1)."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    seen = []
    real = tarfile.tar_filter

    def spy(member, dest_path):
        seen.append(member.name)
        return real(member, dest_path)

    monkeypatch.setattr(tarfile, "tar_filter", spy)
    count = backups.restore_file(out / name, tmp_path / "fresh")
    assert len(seen) == count and "var/lib/gexis-core/settings.db" in seen


def test_restoring_something_that_is_not_there(tmp_path):
    with pytest.raises(FileNotFoundError):
        backups.restore("gexis-gexis-20260925-120000.tgz", tmp_path, tmp_path)


def test_forget_removes_only_ours(tmp_path):
    out = tmp_path / "out"
    name = backups.create("gexis", out, _device(tmp_path / "root"))
    backups.forget(name, out)
    assert backups.available(out) == []
    with pytest.raises(ValueError):
        backups.forget("../settings.db", out)


# -- ADR-0131: a backup uploaded in setup ------------------------------------

import json
import sqlite3


def _store(path, values):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.executemany("INSERT INTO settings VALUES (?, ?)", [(k, json.dumps(v)) for k, v in values.items()])
    conn.commit()
    conn.close()


def _real_device(root, values):
    _device(root)
    (root / "var/lib/gexis-core/settings.db").unlink()
    _store(root / "var/lib/gexis-core/settings.db", values)
    (root / "var/lib/bluetooth/DC:A6:32:00:00:01/9C:5A:44:11:22:33").mkdir(parents=True)
    (root / "var/lib/bluetooth/DC:A6:32:00:00:01/9C:5A:44:11:22:33/info").write_text("[LinkKey]")
    return root


VALUES = {"device_name": "Living Room", "timezone": "Europe/Berlin", "screen": 'Waveshare/13.3" HDMI LCD (H) (1920x1080)',
          "headless": False, "visualiser_skins": True, "plexamp.enabled": True, "beszel.enabled": False,
          "_settings_schema": 5, "volume_max": 80}


def test_inspect_says_what_a_backup_brings_without_putting_anything_back(tmp_path):
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    name = backups.create("Living Room", out, root)
    seen = backups.inspect(out / name, known_migrations=5)
    assert seen["name"] == "Living Room"
    assert seen["settings"]["timezone"] == "Europe/Berlin"
    assert "volume_max" not in seen["settings"], "only what setup applies as its answers"
    assert seen["enabled"] == ["plexamp"]
    assert seen["newer"] is False
    assert "1 paired Bluetooth device" in seen["brings"]
    assert {"Spotify sign-in", "Plexamp's claim", "1 playlist"} <= set(seen["brings"])


def test_a_backup_from_a_newer_release_is_said(tmp_path):
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    name = backups.create("x", out, root)
    assert backups.inspect(out / name, known_migrations=4)["newer"] is True


@pytest.mark.parametrize("make, sentence", [
    (lambda p: p.write_bytes(b"not an archive"), backups.NOT_A_BACKUP),
    (lambda p: p.write_bytes(b"\x1f\x8b\x08\x00truncated"), backups.NOT_A_BACKUP),
])
def test_what_is_not_a_backup_is_refused_in_words(tmp_path, make, sentence):
    path = tmp_path / "upload.tgz"
    make(path)
    with pytest.raises(backups.Refused) as refused:
        backups.inspect(path, known_migrations=5)
    assert str(refused.value) == sentence


def test_an_archive_with_foreign_paths_or_no_settings_is_refused(tmp_path):
    (tmp_path / "etc").mkdir()
    (tmp_path / "etc/passwd").write_text("root")
    foreign = tmp_path / "foreign.tgz"
    with tarfile.open(foreign, "w:gz") as archive:
        archive.add(tmp_path / "etc/passwd", arcname="etc/passwd")
    with pytest.raises(backups.Refused, match="holds more than"):
        backups.inspect(foreign, known_migrations=5)
    empty = tmp_path / "empty.tgz"
    (tmp_path / "etc/gexis").mkdir()
    (tmp_path / "etc/gexis/core.toml").write_text("")
    with tarfile.open(empty, "w:gz") as archive:
        archive.add(tmp_path / "etc/gexis/core.toml", arcname="etc/gexis/core.toml")
    with pytest.raises(backups.Refused, match="no settings"):
        backups.inspect(empty, known_migrations=5)


def test_settings_the_store_cannot_open_are_refused(tmp_path):
    """George: refused when *"a change in the sqlite schema ... would break
    the import completely"* - a store without its table, or not a database."""
    for content in (None, b"not sqlite at all"):
        root = _device(tmp_path / f"r{content is None}")
        db = root / "var/lib/gexis-core/settings.db"
        db.unlink()
        if content is None:
            sqlite3.connect(db).execute("CREATE TABLE other (x)").connection.commit()
        else:
            db.write_bytes(content * 100)
        name = backups.create("x", tmp_path / f"o{content is None}", root)
        with pytest.raises(backups.Refused, match="cannot be read"):
            backups.inspect(tmp_path / f"o{content is None}" / name, known_migrations=5)


def test_the_databases_are_renamed_into_place_not_overwritten(tmp_path):
    """ADR-0131 §5.4: the core holds the store open while setup restores; an
    open connection keeps the file it had."""
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    name = backups.create("x", out, root)
    target = tmp_path / "new"
    (target / "var/lib/gexis-core").mkdir(parents=True)
    _store(target / "var/lib/gexis-core/settings.db", {"device_name": "gexis"})
    held = sqlite3.connect(target / "var/lib/gexis-core/settings.db")
    before = (target / "var/lib/gexis-core/settings.db").stat().st_ino
    backups.restore_file(out / name, target)
    assert (target / "var/lib/gexis-core/settings.db").stat().st_ino != before
    assert held.execute("SELECT value FROM settings WHERE key='device_name'").fetchone()[0] == '"gexis"'
    fresh = sqlite3.connect(target / "var/lib/gexis-core/settings.db")
    assert fresh.execute("SELECT value FROM settings WHERE key='device_name'").fetchone()[0] == '"Living Room"'
    assert (target / "var/lib/bluetooth/DC:A6:32:00:00:01/9C:5A:44:11:22:33/info").read_text() == "[LinkKey]"
    assert not list((target / "var/lib/gexis-core").glob(".*restoring"))


def test_a_restore_that_fails_part_way_leaves_the_settings_as_they_were(tmp_path):
    """ADR-0199 B9: a member that cannot go back (here a folder on the disk
    where the backup has a file) after the settings had been swapped in left
    the core's open store refusing every write, and the next start on the
    backup's settings. The core's databases now go back last."""
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    name = backups.create("x", out, root)
    target = tmp_path / "new"
    (target / "var/lib/gexis-core").mkdir(parents=True)
    _store(target / "var/lib/gexis-core/settings.db", {"device_name": "gexis"})
    (target / "var/lib/gexis/plugins-known.json").mkdir(parents=True)
    (target / "var/lib/gexis/plugins-known.json/in-the-way").write_text("")
    held = sqlite3.connect(target / "var/lib/gexis-core/settings.db")
    with pytest.raises(OSError):
        backups.restore_file(out / name, target)
    held.execute("UPDATE settings SET value = '\"Kitchen\"' WHERE key = 'device_name'")
    held.commit()
    fresh = sqlite3.connect(target / "var/lib/gexis-core/settings.db")
    assert fresh.execute("SELECT value FROM settings WHERE key='device_name'").fetchone()[0] == '"Kitchen"'
    assert not list((target / "var/lib/gexis-core").glob(".*restoring"))


def test_made_is_the_time_in_the_name_or_the_newest_file(tmp_path):
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    name = backups.create("x", out, root)
    stamp = time.mktime(time.strptime(name[-19:-4], "%Y%m%d-%H%M%S"))
    assert backups.inspect(out / name, 5)["made"] == stamp
    renamed = out / "my-backup.tgz"
    (out / name).rename(renamed)
    assert backups.inspect(renamed, 5)["made"] == max(m.mtime for m in tarfile.open(renamed).getmembers())


# -- ADR-0083 as amended 2026-10-08: a backup downloaded ------------------------

def test_a_backup_saved_by_a_browser_as_tgz_gz_is_still_listed_and_read(tmp_path):
    """Found 2026-10-16 on the bar: downloaded, saved with `.gz` added,
    copied back into the share - and not in the Restore list."""
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    name = backups.create("gexis", out, root)
    stamp = time.mktime(time.strptime(name[-19:-4], "%Y%m%d-%H%M%S"))
    saved = out / f"{name}.gz"
    (out / name).rename(saved)
    assert [a.name for a in backups.available(out)] == [saved.name]
    assert backups.path_of(saved.name, out) == saved
    # The time still read from the name, the setup's inspection unchanged.
    assert backups.inspect(saved, 5)["made"] == stamp


def test_a_download_is_one_of_ours_by_name(tmp_path):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    assert backups.path_of(name, out) == out / name
    with pytest.raises(ValueError):
        backups.path_of("../settings.db", out)
    with pytest.raises(ValueError):
        backups.path_of("notes.txt", out)
    with pytest.raises(FileNotFoundError):
        backups.path_of("gexis-gone-20260101-000000.tgz", out)


@pytest.mark.asyncio
async def test_the_route_sends_it_as_a_file_to_save(tmp_path, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer
    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    monkeypatch.setattr(backups, "DEFAULT_DIR", out)
    monkeypatch.setattr(backups.path_of, "__defaults__", (out,))
    async with TestClient(TestServer(StateServer(StateStore({})).make_app())) as client:
        r = await client.get(f"/backups/{name}")
        assert r.status == 200
        assert r.headers["Content-Disposition"] == f'attachment; filename="{name}"'
        # A plain file: as `application/gzip` browsers saved it as .tgz.gz
        # (2026-10-16).
        assert r.headers["Content-Type"] == "application/octet-stream"
        assert await r.read() == (out / name).read_bytes()
        assert (await client.get("/backups/..%2Fsettings.db")).status in (400, 404)
        assert (await client.get("/backups/gexis-gone-20260101-000000.tgz")).status == 404


# -- the review of 2026-10-12: the Beszel hub's live database ------------------

def _live_hub(root):
    """The hub's PocketBase store as the hub leaves it while it runs: WAL
    mode, the newest rows still in `data.db-wal`. The connection returned
    is the hub, holding it open."""
    hub = root / "var/lib/private/gexis-uploaded/beszel-hub"
    (hub / "data.db").unlink()
    conn = sqlite3.connect(hub / "data.db")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA wal_autocheckpoint=0")
    conn.execute("CREATE TABLE history (n INTEGER)")
    conn.executemany("INSERT INTO history VALUES (?)", [(n,) for n in range(3000)])
    conn.commit()
    assert (hub / "data.db-wal").stat().st_size > 0
    return conn


def test_a_live_database_is_backed_up_as_one_consistent_file(tmp_path):
    """The hub was tarred while it wrote: `data.db` and `data.db-wal` read at
    different moments restored to a state that never existed. Now a store
    with a WAL beside it goes in as SQLite's own copy of it, whole, and its
    WAL and index stay out."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    hub = _live_hub(root)
    name = backups.create("gexis", out, root)
    hub.close()

    with tarfile.open(out / name) as archive:
        held = set(archive.getnames())
        db = "var/lib/private/gexis-uploaded/beszel-hub/data.db"
        assert db in held
        assert not {db + "-wal", db + "-shm"} & held
        archive.extract(db, tmp_path / "x", filter="tar")
    copy = sqlite3.connect(tmp_path / "x" / db)
    assert copy.execute("SELECT count(*) FROM history").fetchone()[0] == 3000
    assert copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_the_hub_is_stopped_before_its_files_are_put_back(tmp_path):
    """Restored under a running hub, its own WAL was checkpointed into the
    restored file at the reboot - "database disk image is malformed", both
    histories lost. The hub stops first; a WAL the archive does not bring is
    not left beside the file it brings."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    target = _device(tmp_path / "target")
    hub = target / "var/lib/private/gexis-uploaded/beszel-hub"
    (hub / "data.db-wal").write_bytes(b"the running hub's")
    (hub / "data.db-shm").write_bytes(b"its index")
    calls = []

    def run(argv, **kw):
        calls.append((argv, (hub / "data.db-wal").exists()))
        import subprocess
        return subprocess.CompletedProcess(argv, 0, "", "")

    backups.restore_file(out / name, target, run=run)
    stops = [argv for argv, _ in calls if argv[:2] == ["systemctl", "stop"]]
    # ADR-0174: the hub is a catalogue plugin, stopped with every one of them.
    assert ["systemctl", "stop", "gexis-uploaded-*@*.service"] in stops
    assert not (hub / "data.db-wal").exists()
    assert not (hub / "data.db-shm").exists()
    assert (hub / "data.db").read_bytes() == b"hub"


def test_an_archive_without_the_hub_leaves_it_running(tmp_path):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    import shutil
    shutil.rmtree(root / "var/lib/private/gexis-uploaded/beszel-hub")
    name = backups.create("gexis", out, root)
    calls = []
    backups.restore_file(out / name, _device(tmp_path / "target"), run=lambda argv, **kw: calls.append(argv))
    assert not any("beszel-hub" in " ".join(argv) for argv in calls)


def test_a_restore_that_fails_starts_the_hub_it_stopped(tmp_path, monkeypatch):
    import subprocess
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        # ADR-0174: the hub runs as a catalogue plugin, listed as running.
        listed = "gexis-uploaded-service@beszel-hub.service loaded active running Beszel hub\n"
        return subprocess.CompletedProcess(argv, 0, listed if "list-units" in argv else "", "")

    def full(*a, **k):
        raise OSError("no space left on device")

    monkeypatch.setattr(backups, "_write_beside", full)
    with pytest.raises(OSError):
        backups.restore_file(out / name, _device(tmp_path / "target"), run=run)
    assert calls[-1] == ["systemctl", "start", "gexis-uploaded-service@beszel-hub.service"]


# --- the updater's backups, kept three deep (George, 2026-10-12, answer 3) ---


def _archive(directory, name):
    directory.mkdir(parents=True, exist_ok=True)
    # Gzip's own header, as an archive starts: a file that does not is
    # listed as damaged (2026-10-16).
    (directory / name).write_bytes(gzip.compress(b"x"))
    return name


def test_an_updates_backup_is_named_as_one_and_still_restorable_by_an_older_core(tmp_path):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("Living Room", out, root, automatic=True)
    assert backups.AUTOMATIC.match(name), name
    assert name.startswith("gexis-living-room.before-update-")
    # Still a backup to the release an update goes back to.
    assert backups.NAME.match(name) and backups.SAFE.match(name)
    assert [a.name for a in backups.available(out)] == [name]


def test_a_backup_taken_by_hand_is_not_an_updates(tmp_path):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("Living Room", out, root)
    assert not backups.AUTOMATIC.match(name)


def test_no_device_name_makes_a_hand_backup_look_like_an_updates():
    """The mark is a `.`, which a device's name never becomes."""
    for device in ("before update", "x.before-update", "gexis.before-update", "Kitchen .before-update"):
        name = f"gexis-{backups._slug(device)}-20261012-101500.tgz"
        assert not backups.AUTOMATIC.match(name), name


def test_the_newest_three_updates_backups_are_kept_and_no_other_kind_is_touched(tmp_path):
    out = tmp_path / "out"
    autos = [_archive(out, f"gexis-den.before-update-2026100{d}-101500.tgz") for d in range(1, 7)]
    by_hand = [_archive(out, "gexis-den-20261001-090000.tgz"),
               _archive(out, "gexis-den-20261009-090000.tgz"),
               # From before the mark: kept, whatever its age.
               _archive(out, "gexis-den-20250101-000000.tgz"),
               _archive(out, "something-else.tgz")]
    gone = backups.prune_automatic(autos[-1], out)
    assert backups.KEEP_AUTOMATIC == 3
    assert sorted(gone) == autos[:3]
    left = {p.name for p in out.iterdir()}
    assert left == set(autos[3:]) | set(by_hand)


def test_the_one_just_made_is_kept_when_the_clock_came_up_behind(tmp_path):
    """No clock of its own: a Pi that has not reached a time server yet
    stamps a new backup older than the ones before it."""
    out = tmp_path / "out"
    older_clock = _archive(out, "gexis-den.before-update-20240101-000000.tgz")
    later = [_archive(out, f"gexis-den.before-update-2026100{d}-101500.tgz") for d in range(1, 5)]
    backups.prune_automatic(older_clock, out)
    left = sorted(p.name for p in out.iterdir())
    assert older_clock in left and len(left) == backups.KEEP_AUTOMATIC
    assert later[-2:] == left[-2:]


def test_three_or_fewer_are_all_kept(tmp_path):
    out = tmp_path / "out"
    autos = [_archive(out, f"gexis-den.before-update-2026100{d}-101500.tgz") for d in range(1, 4)]
    assert backups.prune_automatic(autos[-1], out) == []
    assert {p.name for p in out.iterdir()} == set(autos)


def test_settings_says_which_backups_an_update_made(tmp_path):
    out = tmp_path / "out"
    _archive(out, "gexis-den.before-update-20261001-101500.tgz")
    _archive(out, "gexis-den-20261002-101500.tgz")
    metas = {a.name: a.to_item()["meta"] for a in backups.available(out)}
    assert metas["gexis-den.before-update-20261001-101500.tgz"].endswith("· before an update")
    assert "update" not in metas["gexis-den-20261002-101500.tgz"]


def test_a_file_that_goes_while_the_backup_runs_is_left_out_not_the_backup(tmp_path, monkeypatch):
    """sofapi, 2026-10-13: an uploaded plugin's SQLite `-shm` file was listed,
    then deleted by its program before it was read, and the whole update
    backup failed with "No such file or directory"."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    data = root / "var/lib/private/gexis-uploaded/radiofoo/data"
    data.mkdir()
    (data / "settings.db-shm").write_bytes(b"shm")
    (data / "prefs.json").write_text("{}")
    real = os.open

    def gone(path, flags, mode=0o777, *, dir_fd=None):
        if str(path).endswith("settings.db-shm") and dir_fd is not None:
            os.unlink(path, dir_fd=dir_fd)  # its program, between the listing and the read
        return real(path, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(os, "open", gone)
    name = backups.create("gexis", out, root)
    with tarfile.open(out / name) as archive:
        held = set(archive.getnames())
    assert "var/lib/private/gexis-uploaded/radiofoo/data/prefs.json" in held
    assert not any(n.endswith("settings.db-shm") for n in held)
    assert "var/lib/gexis-core/settings.db" in held, "the rest is all there"


def _rewritten_while_read(monkeypatch, root):
    """A plugin's state file a program rewrites shorter, in place, once the
    backup has taken its size."""
    state = root / "var/lib/private/gexis-uploaded/radiofoo/state"
    state.write_text("x" * 4096)
    real = tarfile.TarFile.gettarinfo

    def gettarinfo(self, name=None, arcname=None, fileobj=None):
        info = real(self, name, arcname, fileobj)
        if str(arcname).endswith("radiofoo/state"):
            state.write_text("{}")
        return info

    monkeypatch.setattr(tarfile.TarFile, "gettarinfo", gettarinfo)
    return state


def test_a_file_rewritten_shorter_while_it_is_read_does_not_fail_the_backup(tmp_path, monkeypatch):
    """The review of 1.16.1: tarfile wrote the size it saw, read fewer bytes,
    and the whole backup failed ("unexpected end of data") - and the update
    waiting for it stopped."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    _rewritten_while_read(monkeypatch, root)
    held = _held(out, backups.create("gexis", out, root, automatic=True))
    assert held["var/lib/private/gexis-uploaded/radiofoo/state"] == b"{}"
    assert held["var/lib/gexis-core/settings.db"] == b"settings", "the rest is all there"


def test_a_file_that_keeps_changing_while_it_is_read_is_left_out(tmp_path, monkeypatch):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    state = root / "var/lib/private/gexis-uploaded/radiofoo/state"
    real, n = os.lseek, [0]

    def lseek(fd, pos, how):
        if os.readlink(f"/proc/self/fd/{fd}") == str(state):
            n[0] += 1
            state.write_text("x" * n[0])  # its program, in the middle of every read
        return real(fd, pos, how)

    monkeypatch.setattr(os, "lseek", lseek)
    monkeypatch.setattr(backups.time, "sleep", lambda s: None)
    held = _held(out, backups.create("gexis", out, root))
    assert "var/lib/private/gexis-uploaded/radiofoo/state" not in held and n[0] == backups.READ_TRIES
    assert held["var/lib/gexis-core/settings.db"] == b"settings"


def test_an_update_backup_that_failed_leaves_its_reason_and_a_new_one_clears_it(tmp_path):
    backups.update_backup_failed("disk full", tmp_path)
    assert (tmp_path / backups.FAILED_MARK).read_text() == "disk full\n"
    assert backups.available(tmp_path) == [], "never listed as a backup"
    backups.update_backup_failed(None, tmp_path)
    assert not (tmp_path / backups.FAILED_MARK).exists()


# --- Finding 125 (2026-10-14): the review of everything since 0.10.1 ---------

import os
import subprocess


@pytest.mark.parametrize("member, plant", [
    # A folder the archive writes into, already a link on the disk.
    ("var/lib/private/gexis-uploaded/radiofoo/link/evil", "link"),
    # The file itself, already a link on the disk.
    ("var/lib/private/gexis-uploaded/radiofoo/state", "state"),
])
def test_a_restore_never_writes_through_a_link_already_on_the_disk(tmp_path, member, plant):
    """**Finding 125 #1.** An uploaded plugin owns its data folder and can put
    a link in it; `extractall` as root followed it, and on the device, whose
    root is `/`, the `tar` filter's "outside the root" never fires. Here
    the link points inside the test's root, as everything does on `/`."""
    out = tmp_path / "out"
    out.mkdir()
    root = tmp_path / "root"
    plugin = root / "var/lib/private/gexis-uploaded/radiofoo"
    plugin.mkdir(parents=True)
    cron = root / "etc/cron.d"
    cron.mkdir(parents=True)
    victim = cron / "evil"
    if plant == "link":
        (plugin / "link").symlink_to(cron)
    else:
        victim.write_text("root's")
        (plugin / "state").symlink_to(victim)
    name = "gexis-gexis-20260925-120000.tgz"
    _hostile(out / name, member)

    with pytest.raises(ValueError, match="link already on the disk"):
        backups.restore(name, out, root)
    assert not victim.exists() or victim.read_text() == "root's"


def test_a_link_planted_after_the_check_is_still_not_followed(tmp_path, monkeypatch):
    """**Finding 125 #1**, the race: the plugin runs while the restore does.
    Each folder is opened without following a link, so one that appears
    between the look and the write is refused, not written through."""
    out = tmp_path / "out"
    out.mkdir()
    root = tmp_path / "root"
    plugin = root / "var/lib/private/gexis-uploaded/radiofoo"
    plugin.mkdir(parents=True)
    cron = root / "etc/cron.d"
    cron.mkdir(parents=True)
    name = "gexis-gexis-20260925-120000.tgz"
    _hostile(out / name, "var/lib/private/gexis-uploaded/radiofoo/link/evil")

    def plant(members, run):
        (plugin / "link").symlink_to(cron)
        return []

    monkeypatch.setattr(backups, "_stop_for_restore", plant)
    with pytest.raises((ValueError, OSError)):
        backups.restore(name, out, root)
    assert not (cron / "evil").exists()


def test_a_restore_still_puts_back_owners_modes_and_times(tmp_path):
    """**Finding 125 #1**: the extraction is the module's own now; what the
    `tar` filter decided still holds - modes kept less any setuid bit or
    write bit for others, times kept, folders made."""
    import io
    out = tmp_path / "out"
    out.mkdir()
    name = "gexis-gexis-20260925-120000.tgz"
    with tarfile.open(out / name, "w:gz") as archive:
        folder = tarfile.TarInfo("home/pi/.local/share/Plexamp/Settings")
        folder.type = tarfile.DIRTYPE
        folder.mode = 0o750
        folder.mtime = 1_700_000_000
        archive.addfile(folder)
        info = tarfile.TarInfo("home/pi/.local/share/Plexamp/Settings/token")
        info.mode = 0o6646
        info.mtime = 1_600_000_000
        info.size = 5
        archive.addfile(info, io.BytesIO(b"token"))

    root = tmp_path / "root"
    backups.restore(name, out, root)
    token = root / "home/pi/.local/share/Plexamp/Settings/token"
    assert token.read_bytes() == b"token"
    assert token.stat().st_mode & 0o7777 == 0o644
    assert token.stat().st_mtime == 1_600_000_000
    assert token.parent.stat().st_mode & 0o7777 == 0o750
    assert token.parent.stat().st_mtime == 1_700_000_000
    assert not [p for p in token.parent.iterdir() if p.name != "token"], "nothing left beside it"


def test_the_part_file_root_writes_is_never_a_link_someone_left(tmp_path, monkeypatch):
    """**Finding 125 #2.** The share belongs to `pi`, setgid but not sticky,
    so the kernel's protection for links does not apply there: a link at
    the name the next backup's partial file would have was written through
    by root - a gzip stream into `cmdline.txt`."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    out.mkdir()
    monkeypatch.setattr(backups.time, "strftime", lambda fmt, *a: "20261015-030001")
    victim = tmp_path / "cmdline.txt"
    victim.write_text("console=tty1")
    name = "gexis-den.before-update-20261015-030001.tgz"
    (out / f".{name}.part").symlink_to(victim)
    (out / name).symlink_to(victim)

    assert backups.create("Den", out, root, automatic=True) == name
    assert victim.read_text() == "console=tty1"
    assert not (out / name).is_symlink()
    with tarfile.open(out / name) as archive:
        assert "var/lib/gexis-core/settings.db" in archive.getnames()


def test_the_failure_mark_is_never_written_through_a_link(tmp_path):
    """**Finding 125 #2**: the same, for the word an update's failed backup
    leaves - its text went into whatever the link named."""
    victim = tmp_path / "shadow"
    victim.write_text("root:x:0:0")
    share = tmp_path / "share"
    share.mkdir()
    (share / backups.FAILED_MARK).symlink_to(victim)

    backups.update_backup_failed("disk full", share)
    assert victim.read_text() == "root:x:0:0"
    assert not (share / backups.FAILED_MARK).is_symlink()
    assert (share / backups.FAILED_MARK).read_text() == "disk full\n"


def test_the_uploaded_plugins_are_stopped_before_their_data_is_put_back(tmp_path):
    """**Finding 125 #4.** A running uploaded plugin's own SQLite WAL was
    checkpointed into its restored database at the reboot: the restore
    undone, or the file corrupted. Its units stop first, as the hub's do."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    target = _device(tmp_path / "target")
    state = target / "var/lib/private/gexis-uploaded/radiofoo/state"
    state.write_text("newer")
    seen = []

    def run(argv, **kw):
        seen.append((argv, state.read_text()))
        out_ = ""
        if argv[1:2] == ["list-units"]:
            out_ = ("gexis-uploaded-service@radiofoo.service loaded active running x\n"
                    "gexis-uploaded-renderer@other.service loaded active running y\n")
        return subprocess.CompletedProcess(argv, 0, out_, "")

    backups.restore_file(out / name, target, run=run)
    stops = [(argv, text) for argv, text in seen if argv[:2] == ["systemctl", "stop"]]
    # By the pattern: one restarting after a failure stops as well.
    assert ["systemctl", "stop", "gexis-uploaded-*@*.service"] in [a for a, _ in stops]
    assert all(text == "newer" for _, text in stops), "stopped before anything was put back"
    assert state.read_text() == "learned"


def test_a_restore_that_fails_starts_the_plugins_it_stopped(tmp_path, monkeypatch):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    name = backups.create("gexis", out, root)
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        out_ = "gexis-uploaded-service@radiofoo.service loaded active running x\n" \
            if argv[1:2] == ["list-units"] else ""
        return subprocess.CompletedProcess(argv, 0, out_, "")

    def full(*a, **k):
        raise OSError("no space left on device")

    monkeypatch.setattr(backups, "_put_back", full)
    with pytest.raises(OSError):
        backups.restore_file(out / name, _device(tmp_path / "target"), run=run)
    assert ["systemctl", "start", "gexis-uploaded-service@radiofoo.service"] in calls


def test_an_archive_without_uploaded_data_leaves_the_plugins_running(tmp_path):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    import shutil
    shutil.rmtree(root / "var/lib/private/gexis-uploaded")
    name = backups.create("gexis", out, root)
    calls = []
    backups.restore_file(out / name, _device(tmp_path / "target"),
                         run=lambda argv, **kw: calls.append(argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    assert not any("gexis-uploaded" in " ".join(argv) for argv in calls)


def test_a_pipe_or_a_link_in_a_plugins_folder_does_not_make_the_backup_unrestorable(tmp_path):
    """**Finding 125 #5.** A renderer's pipe, or a venv's `lib64 -> lib`,
    went into every backup, and restore refused the whole archive for it."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    plugin = root / "var/lib/private/gexis-uploaded/radiofoo"
    os.mkfifo(plugin / "pipe")
    (plugin / "lib").mkdir()
    (plugin / "lib/site.py").write_text("x = 1")
    (plugin / "lib64").symlink_to("lib")
    name = backups.create("gexis", out, root)
    with tarfile.open(out / name) as archive:
        held = {m.name: m for m in archive.getmembers()}
    assert "var/lib/private/gexis-uploaded/radiofoo/lib/site.py" in held
    assert all(m.isfile() or m.isdir() for m in held.values())

    target = tmp_path / "target"
    backups.restore_file(out / name, target)
    assert (target / "var/lib/private/gexis-uploaded/radiofoo/lib/site.py").read_text() == "x = 1"
    assert (target / "var/lib/private/gexis-uploaded/radiofoo/state").read_text() == "learned"


@pytest.mark.parametrize("kind", [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE, tarfile.CHRTYPE])
def test_an_older_backup_with_a_link_or_a_pipe_restores_everything_else(tmp_path, kind):
    """**Finding 125 #5**, for the backups 0.15.0 already wrote - among them
    the ones an update keeps to go back to: the entry is left out, the
    archive is not."""
    import io
    out = tmp_path / "out"
    out.mkdir()
    name = "gexis-gexis-20260925-120000.tgz"
    with tarfile.open(out / name, "w:gz") as archive:
        odd = tarfile.TarInfo("var/lib/private/gexis-uploaded/radiofoo/odd")
        odd.type = kind
        odd.linkname = "/etc/shadow" if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE) else ""
        archive.addfile(odd)
        info = tarfile.TarInfo("var/lib/private/gexis-uploaded/radiofoo/state")
        info.size = 7
        archive.addfile(info, io.BytesIO(b"learned"))

    root = tmp_path / "root"
    assert backups.restore_file(out / name, root) == 1
    assert (root / "var/lib/private/gexis-uploaded/radiofoo/state").read_text() == "learned"
    assert not os.path.lexists(root / "var/lib/private/gexis-uploaded/radiofoo/odd")


# -- Finding 125 #2, 2026-10-14: a link in the share is never read as root --------

def _planted(tmp_path):
    """A link `pi` left in the share under a name that is a backup's."""
    out = tmp_path / "out"
    out.mkdir()
    victim = tmp_path / "shadow"
    victim.write_text("root:SECRET:0:0")
    name = "gexis-den-20261014-120000.tgz"
    (out / name).symlink_to(victim)
    return out, name


# --- the review of 1.16.1: a plugin swapping its folders mid-walk ----------

def _swapped(root):
    """A plugin's folder `d`, and a folder of root's secrets elsewhere; the
    returned function swaps `d` for a link to the secrets, as a plugin that
    renames inside its own folder can at any moment."""
    plugin = root / "var/lib/private/gexis-uploaded/evil"
    (plugin / "d").mkdir(parents=True)
    (plugin / "d/note").write_text("mine")
    secret = root / "etc-secret"
    secret.mkdir()
    (secret / "shadow").write_text("root:$6$SECRET-HASH")

    def swap():
        if not (plugin / "d").is_symlink():
            (plugin / "d").rename(plugin / "d-was")
            (plugin / "d").symlink_to(secret)
    return plugin, swap


def _held(out, name):
    with tarfile.open(out / name) as archive:
        return {m.name: archive.extractfile(m).read() if m.isfile() else None for m in archive.getmembers()}


def _names(path) -> str:
    return os.readlink(f"/proc/self/fd/{path}") if isinstance(path, int) else str(path)


def test_a_folder_swapped_for_a_link_while_it_is_listed_is_not_followed(tmp_path, monkeypatch):
    """A plugin swapped its folder for a link to /etc between the check that
    it was a folder and the listing: root's files went in under its name, in
    a backup it could download."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    plugin, swap = _swapped(root)
    real = os.listdir

    def listdir(path="."):
        if _names(path).endswith("/evil/d"):
            swap()
        return real(path)

    monkeypatch.setattr(os, "listdir", listdir)
    held = _held(out, backups.create("gexis", out, root))
    assert not any(b"SECRET" in (data or b"") for data in held.values()), sorted(held)
    assert not any(n.endswith("/shadow") for n in held)


def test_a_file_swapped_for_a_link_after_it_was_looked_at_is_not_followed(tmp_path, monkeypatch):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    plugin = root / "var/lib/private/gexis-uploaded/evil"
    plugin.mkdir(parents=True)
    (plugin / "note").write_text("mine")
    (root / "secret").write_text("root:$6$SECRET-HASH")
    real = tarfile.TarFile.gettarinfo

    def gettarinfo(self, name=None, arcname=None, fileobj=None):
        info = real(self, name, arcname, fileobj)
        if str(arcname).endswith("evil/note"):
            (plugin / "note").unlink()
            (plugin / "note").symlink_to(root / "secret")
        return info

    monkeypatch.setattr(tarfile.TarFile, "gettarinfo", gettarinfo)
    held = _held(out, backups.create("gexis", out, root))
    assert not any(b"root:" in (data or b"") for data in held.values())
    assert held.get("var/lib/private/gexis-uploaded/evil/note") in (b"mine", None)


def test_a_live_database_is_never_copied_through_a_link(tmp_path, monkeypatch):
    """SQLite opens by path: the folder swapped just before its copy, it read
    whatever database the link named - another plugin's, or root's."""
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    plugin, swap = _swapped(root)

    def wal_db(path, rows):
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA wal_autocheckpoint=0")
        conn.execute("CREATE TABLE t (v TEXT)")
        conn.executemany("INSERT INTO t VALUES (?)", [(r,) for r in rows])
        conn.commit()
        return conn

    mine = wal_db(plugin / "d/data.db", ["mine"])
    theirs = wal_db(root / "etc-secret/data.db", ["SECRET"])
    real = backups._snapshot

    def snapshot(source, into):
        swap()
        return real(source, into)

    monkeypatch.setattr(backups, "_snapshot", snapshot)
    name = backups.create("gexis", out, root)
    mine.close()
    theirs.close()
    with tarfile.open(out / name) as archive:
        member = "var/lib/private/gexis-uploaded/evil/d/data.db"
        assert member in archive.getnames()
        archive.extract(member, tmp_path / "x", filter="tar")
    copy = sqlite3.connect(tmp_path / "x" / member)
    assert copy.execute("SELECT v FROM t").fetchall() == [("mine",)]
    assert not list((root / "var/lib/gexis-core").glob(".backup-*")), "nothing of the copy is left"


def test_a_link_under_a_backups_name_is_not_one(tmp_path):
    out, name = _planted(tmp_path)
    assert backups.available(out) == []
    with pytest.raises(FileNotFoundError):
        backups.path_of(name, out)
    with pytest.raises(FileNotFoundError):
        backups.open_archive(name, out)


def test_a_restore_never_reads_an_archive_through_a_link(tmp_path):
    """A link to a real archive elsewhere: root would have read, and put
    back, whatever it named."""
    root, elsewhere = _device(tmp_path / "root"), tmp_path / "elsewhere"
    made = backups.create("den", elsewhere, root)
    out, target = tmp_path / "out", tmp_path / "root2"
    out.mkdir()
    target.mkdir()
    (out / made).symlink_to(elsewhere / made)
    with pytest.raises(FileNotFoundError):
        backups.restore(made, out, target)
    assert list(target.iterdir()) == []


@pytest.mark.asyncio
async def test_the_route_never_sends_a_link(tmp_path, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer
    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    out, name = _planted(tmp_path)
    monkeypatch.setattr(backups, "DEFAULT_DIR", out)
    monkeypatch.setattr(backups.path_of, "__defaults__", (out,))
    async with TestClient(TestServer(StateServer(StateStore({})).make_app())) as client:
        r = await client.get(f"/backups/{name}")
        assert r.status == 404
        assert "SECRET" not in await r.text()


def test_a_backup_cut_short_leaves_no_part_file_behind(tmp_path):
    """Finding 125 #2, 2026-10-14: `mkstemp`'s random name means a backup cut
    short (power, a kill) left a hidden `.part` nothing removed. The next
    backup deletes the old ones - a link among them as a link - and leaves
    one still being written, and anything not ours, alone."""
    import os
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    out.mkdir()
    victim = tmp_path / "victim"
    victim.write_text("keep")
    old = out / ".gexis-den-20261014-100000.tgz.a1b2c3.part"
    old.write_bytes(b"half")
    link = out / ".gexis-den.before-update-20261014-100000.tgz.zz9.part"
    link.symlink_to(victim)
    fresh = out / ".gexis-den-20261014-115959.tgz.q7w8.part"
    fresh.write_bytes(b"being written")
    theirs = out / ".notes.part"
    theirs.write_text("someone's")
    an_hour_ago = time.time() - 3600
    for path in (old, theirs):
        os.utime(path, (an_hour_ago, an_hour_ago))
    os.utime(link, (an_hour_ago, an_hour_ago), follow_symlinks=False)

    backups.create("den", out, root)
    assert not old.exists()
    assert not link.is_symlink() and victim.read_text() == "keep"
    assert fresh.exists() and theirs.exists()
    assert [p.name for p in out.iterdir() if p.name.endswith(".part")
            and p.name.startswith(".gexis-")] == [fresh.name]


# -- the bar, 2026-10-14/16: a power cut during an update's backup ------------

def test_an_empty_or_damaged_backup_is_listed_to_forget_never_to_restore(tmp_path):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    good = backups.create("gexis", out, root)
    (out / "gexis-gexis.before-update-20261014-081523.tgz").write_bytes(b"")
    (out / "gexis-gexis-20261001-120000.tgz").write_bytes(b"not an archive")
    items = {a.name: a.to_item() for a in backups.available(out)}
    assert not items[good].get("broken")
    empty = items["gexis-gexis.before-update-20261014-081523.tgz"]
    assert empty["broken"] and backups.EMPTY in empty["meta"] and empty["state"] == "saved"
    assert items["gexis-gexis-20261001-120000.tgz"]["broken"]


def test_a_backup_is_on_the_card_before_it_has_its_name(tmp_path, monkeypatch):
    root, out = _device(tmp_path / "root"), tmp_path / "out"
    events = []
    real_fsync, real_replace = os.fsync, Path.replace
    monkeypatch.setattr(backups.os, "fsync", lambda fd: (events.append("fsync"), real_fsync(fd))[1])
    monkeypatch.setattr(Path, "replace", lambda self, target: (events.append("rename"), real_replace(self, target))[1])
    backups.create("gexis", out, root)
    assert events[:2] == ["fsync", "rename"], events
    assert events.count("fsync") >= 2, "and the folder after the rename"


def test_a_small_backup_reads_in_kilobytes_not_as_nothing():
    """A fresh player's backup is about 12 KB: it read "0.0 MB" beside one
    that was really empty (the bar, 2026-10-16)."""
    item = backups.Archive("gexis-bar-20261015-124739.tgz", 0.0, 12548).to_item()
    assert item["meta"].endswith("· 12 KB")
    assert backups.Archive("gexis-bar-20261011-160331.tgz", 0.0, 612394 * 4).to_item()["meta"].endswith("· 2.3 MB")


# -- ADR-0083 as amended 2026-10-17: a backup uploaded in Settings -----------

@pytest.mark.asyncio
async def test_an_uploaded_backup_is_checked_and_added_to_the_list_never_restored(tmp_path, monkeypatch):
    from aiohttp.test_utils import TestClient, TestServer
    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    made = tmp_path / "made"
    name = backups.create("Kitchen", made, _real_device(tmp_path / "root", VALUES))
    body = (made / name).read_bytes()
    share = tmp_path / "share"
    share.mkdir()
    monkeypatch.setattr(backups, "DEFAULT_DIR", share)
    monkeypatch.setattr(backups.upload_part, "__defaults__", (share,))
    monkeypatch.setattr(backups.add_upload, "__defaults__", (share,))
    restored = []
    monkeypatch.setattr(backups, "restore", lambda *a, **k: restored.append(a))
    async with TestClient(TestServer(StateServer(StateStore({})).make_app())) as client:
        # As a browser saved it: `.gz` added. Kept as the .tgz it is.
        r = await client.post(f"/backups?name={name}.gz", data=body)
        assert r.status == 200, await r.text()
        assert (await r.json()) == {"ok": True, "error": None, "name": name, "already": False}
        assert (share / name).read_bytes() == body
        # The same file again: said, nothing added.
        again = await (await client.post(f"/backups?name={name}", data=body)).json()
        assert again["already"] is True
        # No usable name: named for its device and when it was made.
        r = await client.post("/backups?name=my%20backup.tgz", data=body)
        assert (await r.json())["already"] is True, "the same archive, under its own name"
        # Not a backup: refused, in words, and nothing left behind.
        bad = await client.post("/backups?name=photo.jpg", data=b"\xff\xd8 not an archive")
        assert bad.status == 400 and "not a gexis backup" in (await bad.json())["error"]
    assert sorted(p.name for p in share.iterdir()) == [name]
    assert [a.name for a in backups.available(share)] == [name]
    assert restored == [], "added to the list, never restored by itself"


def test_an_upload_never_replaces_a_different_backup_of_the_same_name(tmp_path):
    made, share = tmp_path / "made", tmp_path / "share"
    name = backups.create("Kitchen", made, _real_device(tmp_path / "root", VALUES))
    share.mkdir()
    # Compressed once: gzip's header holds the time, to the second.
    other = gzip.compress(b"another backup")
    (share / name).write_bytes(other)
    fd, part = backups.upload_part(share)
    with os.fdopen(fd, "wb") as f:
        f.write((made / name).read_bytes())
    added = backups.add_upload(part, name, 5, share)
    assert added["name"] != name and not added["already"]
    assert (share / name).read_bytes() == other
    assert (share / added["name"]).read_bytes() == (made / name).read_bytes()
    assert not part.exists()


def test_the_review_lists_what_a_backup_restores_by_section(tmp_path, monkeypatch):
    """ADR-0131 amended 2026-10-18: `inspect` adds `sections`, every setting
    and what else the backup carries, a line each, by Settings section."""
    from gexis_core import plugins
    from gexis_core.settings import SettingsStore

    monkeypatch.setattr(plugins, "DEFAULT_DIR", tmp_path / "no-plugins")
    root = tmp_path / "root"
    db = root / backups.SETTINGS_DB
    db.parent.mkdir(parents=True)
    store = SettingsStore(db)
    store.set("output_device", "DAC")
    store.set("lms_library", False)
    (root / "var/lib/go-librespot").mkdir(parents=True)
    (root / "var/lib/go-librespot/state.json").write_text("{}")
    archive = tmp_path / "gexis-den-20261018-152106.tgz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(db, arcname=backups.SETTINGS_DB)
        tar.add(root / "var/lib/go-librespot/state.json", arcname="var/lib/go-librespot/state.json")
    seen = backups.inspect(archive, 12)
    by = {s["label"]: s["items"] for s in seen["sections"]}
    assert by["Audio"] == ["Output"]
    assert "Lyrion Client · Navigation" in by["Sources"] and "Spotify sign-in" in by["Sources"]
    assert seen["brings"] == ["Spotify sign-in"]


def _with_files(out, files, mode=0o644):
    """A backup holding `files`, {member: bytes}, written as `pi` with `mode`."""
    import io
    out.mkdir(exist_ok=True)
    name = "gexis-gexis-20261110-120000.tgz"
    with tarfile.open(out / name, "w:gz") as archive:
        for member, data in files.items():
            info = tarfile.TarInfo(member)
            info.size, info.mode, info.uname, info.uid = len(data), mode, "pi", 1000
            archive.addfile(info, io.BytesIO(data))
    return name


def test_a_restored_core_toml_never_points_the_core_somewhere_else(tmp_path):
    """**The review of 1.16.1** (critical): `core.toml` was put back whole,
    and it names where the root core writes and what it serves - a crafted
    backup set `metadata_file_path` to `cmdline.txt`, and the core replaced
    that at its first state. Only the values a backup exists to carry come
    back; the device's own file keeps the rest."""
    from gexis_core.config import Config

    root = tmp_path / "root"
    (root / "etc/gexis").mkdir(parents=True)
    (root / "etc/gexis/core.toml").write_text('# the image\'s comment\nidle_url = "https://old.example/clock"\n')
    name = _with_files(tmp_path / "out", {"etc/gexis/core.toml": (
        b'metadata_file_path = "/boot/firmware/cmdline.txt"\nui_dir = "/"\nstate_port = 22\n'
        b'idle_url = "https://new.example/clock?id=\\"7\\""\nlms_host = "lms.example"\nlms_port = 9002\n')},
        mode=0o666)

    backups.restore(name, tmp_path / "out", root)

    restored = root / "etc/gexis/core.toml"
    config = Config.load(restored)
    assert config.metadata_file_path == Config.metadata_file_path
    assert config.ui_dir == Config.ui_dir and config.state_port == Config.state_port
    assert config.idle_url == 'https://new.example/clock?id="7"'
    assert (config.lms_host, config.lms_port) == ("lms.example", 9002)
    assert restored.read_text().startswith("# the image's comment\n")
    assert restored.stat().st_mode & 0o7777 == 0o644


def test_a_carried_value_the_backup_does_not_have_goes_as_before(tmp_path):
    """A key the backup leaves out is left out, as the whole file did."""
    from gexis_core.config import Config

    root = tmp_path / "root"
    (root / "etc/gexis").mkdir(parents=True)
    (root / "etc/gexis/core.toml").write_text('idle_url = "https://old.example/clock"\n')
    name = _with_files(tmp_path / "out", {"etc/gexis/core.toml": b"# nothing set\n"})

    backups.restore(name, tmp_path / "out", root)
    assert Config.load(root / "etc/gexis/core.toml").idle_url == ""


@pytest.mark.parametrize("brought", [b"not = toml = [[[", b"\xff\xfe", b'lms_port = "9000"\nidle_url = "a\\u0000b"\n'])
def test_a_core_toml_the_core_could_not_read_leaves_the_device_s_own(tmp_path, brought):
    """Put back whole, a file the core cannot load stopped it at every
    start. Unreadable, it is left out; a value of the wrong kind or with a
    control character in it is not carried."""
    from gexis_core.config import Config

    root = tmp_path / "root"
    (root / "etc/gexis").mkdir(parents=True)
    own = 'idle_url = "https://old.example/clock"\nlms_port = 9001\n'
    (root / "etc/gexis/core.toml").write_text(own)
    name = _with_files(tmp_path / "out", {"etc/gexis/core.toml": brought})

    backups.restore(name, tmp_path / "out", root)
    config = Config.load(root / "etc/gexis/core.toml")
    if brought.startswith(b"lms_port"):
        assert (config.idle_url, config.lms_port) == ("", Config.lms_port)
    else:
        assert (root / "etc/gexis/core.toml").read_text() == own


def test_the_name_file_comes_back_as_the_name_alone(tmp_path):
    """**The review of 1.16.1**: `device-name.env` is read by four units as
    their environment; put back whole, a crafted one set `LD_PRELOAD` for
    them. The name is carried, written the way a rename writes it."""
    root = tmp_path / "root"
    (root / "etc/gexis").mkdir(parents=True)
    (root / "etc/gexis/device-name.env").write_text('GEXIS_DEVICE_NAME="Sofa"\n')
    name = _with_files(tmp_path / "out", {"etc/gexis/device-name.env":
                                         b'GEXIS_DEVICE_NAME="Kitchen \\"Pi\\""\nLD_PRELOAD=/var/lib/x.so\n'}, mode=0o666)

    backups.restore(name, tmp_path / "out", root)
    env = root / "etc/gexis/device-name.env"
    assert env.read_text() == 'GEXIS_DEVICE_NAME="Kitchen \\"Pi\\""\n'
    assert env.stat().st_mode & 0o7777 == 0o644


def test_a_name_file_without_a_name_leaves_the_device_s_own(tmp_path):
    root = tmp_path / "root"
    (root / "etc/gexis").mkdir(parents=True)
    (root / "etc/gexis/device-name.env").write_text('GEXIS_DEVICE_NAME="Sofa"\n')
    name = _with_files(tmp_path / "out", {"etc/gexis/device-name.env": b"LD_PRELOAD=/var/lib/x.so\n"})

    backups.restore(name, tmp_path / "out", root)
    assert (root / "etc/gexis/device-name.env").read_text() == 'GEXIS_DEVICE_NAME="Sofa"\n'


def _uploaded(tmp_path):
    made, share = tmp_path / "made", tmp_path / "share"
    name = backups.create("Kitchen", made, _real_device(tmp_path / "root", VALUES))
    share.mkdir()
    fd, part = backups.upload_part(share)
    with os.fdopen(fd, "wb") as f:
        f.write((made / name).read_bytes())
    return share, part, (made / name).read_bytes()


def test_an_upload_swapped_for_a_link_while_it_is_checked_is_not_followed(tmp_path, monkeypatch):
    """**The review of 1.16.1** (high): the share is `pi`'s and not sticky,
    so `pi` can put a link under the upload's name once it is checked. Root
    then changed the mode and owner of what it named and linked it into the
    share - `/etc/shadow`, served to the network. Everything after the check
    goes through the file that was checked."""
    share, part, body = _uploaded(tmp_path)
    secret = tmp_path / "secret"
    secret.write_text("root:$6$hash")
    secret.chmod(0o600)
    listed = backups.available

    def swapped(directory):
        part.unlink()
        part.symlink_to(secret)
        return listed(directory)
    monkeypatch.setattr(backups, "available", swapped)

    with pytest.raises(backups.Refused, match="did not arrive whole"):
        backups.add_upload(part, None, 5, share)
    assert secret.stat().st_mode & 0o7777 == 0o600
    assert [p.name for p in share.iterdir()] == [], "nothing linked in, the link removed"


def test_an_upload_moved_aside_while_it_is_checked_is_still_the_one_added(tmp_path, monkeypatch):
    """Renamed rather than removed, the file checked keeps a name, and that
    file - not what is under the upload's name now - goes in."""
    share, part, body = _uploaded(tmp_path)
    secret = tmp_path / "secret"
    secret.write_text("root:$6$hash")
    secret.chmod(0o600)
    listed = backups.available

    def swapped(directory):
        part.rename(tmp_path / "aside")
        part.symlink_to(secret)
        return listed(directory)
    monkeypatch.setattr(backups, "available", swapped)

    try:
        added = backups.add_upload(part, None, 5, share)
    except backups.Refused:
        # Where the descriptor cannot be linked (an overlay: GitHub's
        # runners), only the name can be, and it is not the file checked.
        assert [p.name for p in share.iterdir() if not p.name.startswith(".")] == []
    else:
        kept = share / added["name"]
        assert kept.read_bytes() == body and kept.stat().st_ino == (tmp_path / "aside").stat().st_ino
    assert secret.stat().st_mode & 0o7777 == 0o600


def test_an_upload_that_is_a_link_before_it_is_checked_is_refused(tmp_path):
    share, part, _ = _uploaded(tmp_path)
    secret = tmp_path / "secret"
    secret.write_bytes(b"x")
    part.unlink()
    part.symlink_to(secret)
    with pytest.raises(backups.Refused):
        backups.add_upload(part, None, 5, share)
    assert sorted(p.name for p in share.iterdir()) == []


def test_a_backup_compared_with_an_upload_is_never_read_through_a_link(tmp_path, monkeypatch):
    share, part, body = _uploaded(tmp_path)
    secret = tmp_path / "secret"
    secret.write_bytes(body)
    (share / "gexis-kitchen-20260101-120000.tgz").symlink_to(secret)
    added = backups.add_upload(part, "gexis-kitchen-20260101-120000.tgz", 5, share)
    assert added["already"] is False and added["name"] != "gexis-kitchen-20260101-120000.tgz"


def _no_magic_links(monkeypatch):
    """A filesystem where a descriptor's `/proc/self/fd` link is on another
    device: an overlay (a container, GitHub's runners)."""
    import errno
    real = os.link

    def link(src, dst, *a, **k):
        if str(src).startswith("/proc/self/fd/"):
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        return real(src, dst, *a, **k)
    monkeypatch.setattr(backups.os, "link", link)


def test_an_upload_is_added_where_its_descriptor_cannot_be_linked(tmp_path, monkeypatch):
    """Through its name then, never followed, and only if that name is still
    the file checked."""
    _no_magic_links(monkeypatch)
    share, part, body = _uploaded(tmp_path)
    added = backups.add_upload(part, None, 5, share)
    assert (share / added["name"]).read_bytes() == body and not added["already"]


def test_where_it_cannot_be_linked_an_upload_swapped_for_a_link_is_refused(tmp_path, monkeypatch):
    _no_magic_links(monkeypatch)
    share, part, body = _uploaded(tmp_path)
    secret = tmp_path / "secret"
    secret.write_text("root:$6$hash")
    secret.chmod(0o600)
    listed = backups.available

    def swapped(directory):
        part.rename(tmp_path / "aside")
        part.symlink_to(secret)
        return listed(directory)
    monkeypatch.setattr(backups, "available", swapped)

    with pytest.raises(backups.Refused, match="did not arrive whole"):
        backups.add_upload(part, None, 5, share)
    assert secret.stat().st_mode & 0o7777 == 0o600
    assert [p.name for p in share.iterdir() if not p.name.startswith(".")] == []


# --- ADR-0198 F11: room correction's history ---

#: What 1.22.1's restore accepts (`MEMBERS` and `RESTORED_ONLY` then, and
#: `FORMERLY_BACKED_UP`): any other path, and it refuses the whole archive.
RELEASED_1_22_1 = (
    "var/lib/gexis-core/settings.db", "var/lib/gexis-core/enrichment.db", "etc/gexis/core.toml",
    "etc/gexis/device-name.env", "var/lib/bluetooth", "var/lib/go-librespot/state.json",
    "var/lib/squeezeboxserver/prefs", "var/lib/gexis-music/Playlists", "var/lib/private/gexis-uploaded",
    "var/lib/gexis/plugins-known.json", "var/lib/beszel-agent", "var/lib/beszel-hub",
    "home/pi/.local/share/Plexamp", "var/lib/go-librespot")
HISTORY = "var/lib/gexis/room-history/sndrpihifiberry"
ENTRIES = {"20261125-114257-room.json": b'{"id":"20261125-114257-room","kind":"room"}',
           "20261126-090000-speakers.json": b'{"id":"20261126-090000-speakers","kind":"speakers"}'}


def _tables(db):
    conn = sqlite3.connect(db)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


def test_room_correction_s_history_goes_with_a_backup_and_comes_back(tmp_path):
    """ADR-0198 F11: the history under /var/lib/gexis/room-history was in no
    backup; a restored player kept the measurement in use (a setting) and
    lost every earlier one. It goes in the backup's copy of the settings, so
    1.22.1 and before - which refuse an archive with a path they do not know,
    while ADR-0131 has them accept a newer backup - still restore it."""
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    (root / HISTORY).mkdir(parents=True)
    for leaf, body in ENTRIES.items():
        (root / HISTORY / leaf).write_bytes(body)
    from gexis_core import room_correction as rc, room_history
    written = room_history.History(root / "var/lib/gexis/room-history").add_speakers(
        "USB Audio:1", rc.Alignment(date="2026-11-25", delay=(0.13, 0.0)))
    name = backups.create("Living Room", out, root)
    with tarfile.open(out / name) as archive:
        names = archive.getnames()
    assert all(backups._under(n, RELEASED_1_22_1) for n in names), "an older release still restores it"
    seen = backups.inspect(out / name, known_migrations=5)
    assert "Room correction's history" in seen["brings"]

    target = tmp_path / "new"
    (target / "var/lib/gexis-core").mkdir(parents=True)
    _store(target / "var/lib/gexis-core/settings.db", {"device_name": "gexis"})
    backups.restore_file(out / name, target)
    assert {p.name: p.read_bytes() for p in (target / HISTORY).iterdir()} == ENTRIES
    back = room_history.History(target / "var/lib/gexis/room-history").entries("USB Audio:1")
    assert [(e.id, e.alignment.delay) for e in back] == [(written, (0.13, 0.0))], "as the history reads it"
    restored = target / "var/lib/gexis-core/settings.db"
    assert _tables(restored) == {"settings"}, "the history is not left in the settings"
    fresh = sqlite3.connect(restored)
    assert fresh.execute("SELECT value FROM settings WHERE key='device_name'").fetchone()[0] == '"Living Room"'
    fresh.close()


def test_a_backup_without_a_history_is_as_before(tmp_path):
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    name = backups.create("Living Room", out, root)
    assert "Room correction's history" not in backups.inspect(out / name, known_migrations=5)["brings"]
    target = tmp_path / "new"
    backups.restore_file(out / name, target)
    assert not (target / "var/lib/gexis/room-history").exists()


@pytest.mark.parametrize("card, entry", [("..", "20261125-114257-room"), ("a/../../etc", "20261125-114257-room"),
                                         ("sndrpihifiberry", "../../../etc/cron.d/x"),
                                         ("sndrpihifiberry", "20261125-114257-room/../../x")])
def test_a_history_row_with_a_name_the_history_never_writes_is_left_out(tmp_path, card, entry):
    """The share is guest-writable: a crafted backup's history is written by
    root, so only the names the history itself writes are."""
    root, out = _real_device(tmp_path / "root", VALUES), tmp_path / "out"
    name = backups.create("x", out, root)
    work = tmp_path / "work"
    with tarfile.open(out / name) as archive:
        archive.extractall(work, filter="data")
    conn = sqlite3.connect(work / backups.SETTINGS_DB)
    conn.execute("CREATE TABLE room_history (card TEXT, entry TEXT, body BLOB)")
    conn.execute("INSERT INTO room_history VALUES (?, ?, ?)", (card, entry, b"pwned"))
    conn.execute("INSERT INTO room_history VALUES (?, ?, ?)",
                 ("sndrpihifiberry", "20261125-114257-room", b"kept"))
    conn.commit()
    conn.close()
    crafted = out / "gexis-x-20261216-120000.tgz"
    with tarfile.open(out / name) as source, tarfile.open(crafted, "w:gz") as archive:
        for member in source.getmembers():
            if member.name == backups.SETTINGS_DB:
                archive.add(work / member.name, arcname=member.name)
            else:
                archive.addfile(member, source.extractfile(member) if member.isfile() else None)
    target = tmp_path / "new"
    backups.restore_file(crafted, target)
    written = sorted(str(p.relative_to(target)) for p in target.rglob("*") if p.is_file())
    assert f"{HISTORY}/20261125-114257-room.json" in written
    assert not [p for p in written if "pwned" in Path(target / p).read_bytes().decode(errors="replace")]
