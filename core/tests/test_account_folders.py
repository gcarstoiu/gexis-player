"""ADR-0198 F18: steps run as root never follow a link in a folder another
account owns - Lyrion's folders before its start and at install, and
go-librespot's configuration at install.

Each script runs here as it is in the repository, its paths moved into a
temporary folder and its accounts replaced by the one running the test, so
no root is needed: a link that was followed shows as a changed target.
"""
from __future__ import annotations

import grp
import os
import pwd
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PREPARE = ROOT / "image/stage-gexis/10-lyrion/files/lyrion-prepare"
LYRION_BUILD = ROOT / "packaging/lyrion-server/build.sh"
SPOTIFY_BUILD = ROOT / "packaging/go-librespot/build.sh"

ME = pwd.getpwuid(os.getuid()).pw_name
MY_GROUP = grp.getgrgid(os.getgid()).gr_name


def _lyrion_paths(text: str, tmp: Path) -> str:
    return (text
            .replace("/var/lib/squeezeboxserver", str(tmp / "lib"))
            .replace("/var/log/squeezeboxserver", str(tmp / "log"))
            .replace("/var/lib/gexis-music", str(tmp / "music"))
            .replace("/usr/share/gexis/defaults/lyrion-server.prefs", str(tmp / "seed.prefs"))
            .replace("squeezeboxserver", ME)
            .replace("nogroup", MY_GROUP))


def _lyrion_tree(tmp: Path) -> Path:
    (tmp / "lib").mkdir()
    (tmp / "seed.prefs").write_text("wizardDone: 1\n")
    victim = tmp / "victim"
    victim.mkdir(mode=0o700)
    victim.chmod(0o700)
    return victim


def _prepare(tmp: Path) -> subprocess.CompletedProcess:
    script = _lyrion_paths(PREPARE.read_text(), tmp)
    return subprocess.run(["sh", "-c", script], capture_output=True, text=True)


def _lyrion_postinst(tmp: Path) -> subprocess.CompletedProcess:
    build = LYRION_BUILD.read_text()
    start = build.index("usermod -a -G audio squeezeboxserver || true\n")
    end = build.index("SMB=/etc/samba/smb.conf", start)
    block = _lyrion_paths(build[start:end].split("\n", 1)[1], tmp)
    return subprocess.run(["sh", "-ec", block], capture_output=True, text=True)


def _untouched(victim: Path) -> bool:
    return (victim.stat().st_mode & 0o777) == 0o700 and not any(victim.iterdir())


def test_prepare_makes_lyrions_folders_and_first_prefs(tmp_path):
    _lyrion_tree(tmp_path)
    for _ in range(2):
        done = _prepare(tmp_path)
        assert done.returncode == 0, done.stderr
    for folder in ("lib/prefs", "lib/cache", "log"):
        assert (tmp_path / folder).is_dir() and not (tmp_path / folder).is_symlink(), folder
    assert (tmp_path / "lib/prefs/server.prefs").read_text().startswith("wizardDone: 1\n")


@pytest.mark.parametrize("folder", ["lib/prefs", "lib/cache", "log"])
def test_prepare_refuses_a_link_in_lyrions_folders(tmp_path, folder):
    victim = _lyrion_tree(tmp_path)
    (tmp_path / folder).symlink_to(victim)
    done = _prepare(tmp_path)
    assert done.returncode != 0
    assert _untouched(victim)


def test_prepare_refuses_a_link_as_the_first_prefs(tmp_path):
    victim = _lyrion_tree(tmp_path)
    (tmp_path / "lib/prefs").mkdir()
    (tmp_path / "lib/prefs/server.prefs").symlink_to(victim / "server.prefs")
    done = _prepare(tmp_path)
    assert done.returncode != 0
    assert _untouched(victim)


def test_the_lyrion_postinst_makes_its_folders(tmp_path):
    _lyrion_tree(tmp_path)
    (tmp_path / "music").mkdir()
    done = _lyrion_postinst(tmp_path)
    assert done.returncode == 0, done.stderr
    for folder in ("lib/prefs", "lib/cache", "log", "music/Playlists"):
        assert (tmp_path / folder).is_dir(), folder
    assert (tmp_path / "lib/prefs/server.prefs").read_text() == "wizardDone: 1\n"


@pytest.mark.parametrize("folder", ["lib/prefs", "lib/cache", "music/Playlists"])
def test_the_lyrion_postinst_leaves_a_link_alone_and_installs(tmp_path, folder):
    """A failed postinst would leave the package half-configured, so a link
    is left as it is and said, never followed."""
    victim = _lyrion_tree(tmp_path)
    (tmp_path / "music").mkdir()
    (tmp_path / folder).symlink_to(victim)
    done = _lyrion_postinst(tmp_path)
    assert done.returncode == 0, done.stderr
    assert _untouched(victim)
    assert (tmp_path / folder).is_symlink()


def _spotify_postinst(tmp: Path) -> subprocess.CompletedProcess:
    build = SPOTIFY_BUILD.read_text()
    start = build.index("\t# Placed once")
    end = build.index("\t# Enabled on the first install only", start)
    block = (build[start:end]
             .replace("/var/lib/go-librespot", str(tmp / "spotify"))
             .replace("/usr/share/gexis/defaults/go-librespot/config.yml", str(tmp / "seed.yml")))
    return subprocess.run(["sh", "-ec", block], capture_output=True, text=True)


def test_the_spotify_postinst_places_and_completes_its_config(tmp_path):
    (tmp_path / "seed.yml").write_text("device_name: gexis\nnormalisation_disabled: true\n")
    done = _spotify_postinst(tmp_path)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "spotify/config.yml").read_text() == (tmp_path / "seed.yml").read_text()
    (tmp_path / "spotify/config.yml").write_text("device_name: Den\n")
    done = _spotify_postinst(tmp_path)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "spotify/config.yml").read_text().endswith("normalisation_disabled: true\n")


def test_the_spotify_postinst_never_writes_through_a_link(tmp_path):
    (tmp_path / "seed.yml").write_text("device_name: gexis\n")
    (tmp_path / "spotify").mkdir()
    victim = tmp_path / "core.toml"
    victim.write_text("[core]\n")
    (tmp_path / "spotify/config.yml").symlink_to(victim)
    done = _spotify_postinst(tmp_path)
    assert done.returncode == 0, done.stderr
    assert victim.read_text() == "[core]\n"
