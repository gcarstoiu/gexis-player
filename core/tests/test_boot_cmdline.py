"""ADR-0199 D8: gexis-system's postinst writes the boot partition's command
line only when it changes, and durably: beside it, synced, renamed over it,
and the rename synced. A rewrite at every update, never synced, could leave
it empty after a power cut, and the Pi unbootable.

The block runs here as it is in the repository, its file moved into a
temporary folder; `sync` is a stand-in that notes what it was asked."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "packaging/system/build.sh"

DONE = ("console=serial0,115200 console=tty3 root=PARTUUID=00000000-02 rootfstype=ext4 fsck.repair=yes "
        "rootwait cgroup_enable=memory quiet loglevel=0 logo.nologo vt.global_cursor_default=0 "
        "plymouth.ignore-serial-consoles splash\n")


def _run(tmp: Path) -> tuple[subprocess.CompletedProcess, list[str]]:
    build = BUILD.read_text()
    start = build.index("CMDLINE=/boot/firmware/cmdline.txt")
    end = build.index('if [ -f "$CONFIG" ]', start)
    block = build[start:end].replace("/boot/firmware", str(tmp / "boot")) + 'echo "changed=$changed"\n'
    bin_ = tmp / "bin"
    bin_.mkdir(exist_ok=True)
    (bin_ / "sync").write_text(f'#!/bin/sh\necho "$@" >> {tmp / "synced"}\n')
    (bin_ / "sync").chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}"}
    done = subprocess.run(["sh", "-ec", "changed=\n" + block], capture_output=True, text=True, env=env)
    synced = (tmp / "synced").read_text().splitlines() if (tmp / "synced").exists() else []
    return done, synced


def test_a_command_line_already_right_is_not_written(tmp_path):
    (tmp_path / "boot").mkdir()
    cmdline = tmp_path / "boot/cmdline.txt"
    cmdline.write_text(DONE)
    before = cmdline.stat()
    done, synced = _run(tmp_path)
    assert done.returncode == 0, done.stderr
    after = cmdline.stat()
    assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns), "not rewritten"
    assert "changed=\n" in done.stdout and synced == []
    assert sorted(p.name for p in (tmp_path / "boot").iterdir()) == ["cmdline.txt"]


def test_a_command_line_that_changes_is_written_beside_synced_and_renamed(tmp_path):
    (tmp_path / "boot").mkdir()
    cmdline = tmp_path / "boot/cmdline.txt"
    cmdline.write_text("console=serial0,115200 console=tty1 root=PARTUUID=00000000-02 rootfstype=ext4 "
                       "fsck.repair=yes rootwait\n")
    done, synced = _run(tmp_path)
    assert done.returncode == 0, done.stderr
    assert cmdline.read_text() == DONE
    assert "changed=1\n" in done.stdout
    assert sorted(p.name for p in (tmp_path / "boot").iterdir()) == ["cmdline.txt"], "nothing left beside it"
    folder = str(tmp_path / "boot")
    assert len(synced) == 2 and synced[0].startswith(folder + "/") and synced[0] != str(cmdline) \
        and synced[1] == folder, synced
    done, synced_again = _run(tmp_path)
    assert "changed=\n" in done.stdout and synced_again == synced, "the second time, nothing to do"
