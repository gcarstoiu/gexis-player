"""ADR-0115 decision 19, checked by ADR-0199 D9: Lyrion's first preferences
carry database memory Normal under 4 GB - also when the package's install,
not Lyrion's first start, placed them (a new card: the image installs the
package, so the first start always found them). Never once Lyrion or its
owner has written them.

`lyrion-prepare` runs as it is in the repository, as in
test_account_folders, with its memory read from a file of the test's."""
from __future__ import annotations

import subprocess
from pathlib import Path

from test_account_folders import PREPARE, _lyrion_paths, _lyrion_tree

SEED = "wizardDone: 1\n"


def _prepare(tmp: Path, total_kb: int) -> subprocess.CompletedProcess:
    (tmp / "meminfo").write_text(f"MemTotal:       {total_kb} kB\nMemFree:        1000 kB\n")
    script = _lyrion_paths(PREPARE.read_text(), tmp).replace("/proc/meminfo", str(tmp / "meminfo"))
    return subprocess.run(["sh", "-c", script], capture_output=True, text=True)


def _placed_by_the_install(tmp: Path, text: str = SEED) -> Path:
    _lyrion_tree(tmp)
    (tmp / "lib/prefs").mkdir()
    prefs = tmp / "lib/prefs/server.prefs"
    prefs.write_text(text)
    return prefs


def test_first_prefs_the_install_placed_get_normal_under_4_gb(tmp_path):
    prefs = _placed_by_the_install(tmp_path)
    for _ in range(2):
        done = _prepare(tmp_path, 1_900_000)
        assert done.returncode == 0, done.stderr
    assert prefs.read_text() == SEED + "dbhighmem: 0\n", "once, and only once"


def test_four_gb_keeps_lyrions_own_choice(tmp_path):
    prefs = _placed_by_the_install(tmp_path)
    done = _prepare(tmp_path, 3_900_000)
    assert done.returncode == 0, done.stderr
    assert prefs.read_text() == SEED


def test_prefs_lyrion_has_written_are_never_changed(tmp_path):
    prefs = _placed_by_the_install(tmp_path, SEED + "_version: 12\ndbhighmem: 1\n")
    done = _prepare(tmp_path, 1_900_000)
    assert done.returncode == 0, done.stderr
    assert prefs.read_text() == SEED + "_version: 12\ndbhighmem: 1\n"


def test_prefs_seeded_at_the_first_start_still_get_it(tmp_path):
    _lyrion_tree(tmp_path)
    done = _prepare(tmp_path, 1_900_000)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "lib/prefs/server.prefs").read_text() == SEED + "dbhighmem: 0\n"
