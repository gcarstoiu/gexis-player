"""ADR-0105 §4, ADR-0108: the updater's own judgement, without a device."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import io
import time
import json
import subprocess
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / "updater" / "gexis-update"


@pytest.fixture
def up(tmp_path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader("gexis_update", str(PATH))
    spec = importlib.util.spec_from_loader("gexis_update", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    monkeypatch.setattr(module, "STATE", tmp_path / "updates")
    # logind answers, as on a healthy device; never asked on this computer.
    monkeypatch.setattr(module, "can_hold", lambda: True)
    return module


def channel_text(channel="testing", serial=3, release="0.2.1+git900.abc1234"):
    return (f"Channel: {channel}\nSerial: {serial}\nDate: 2026-10-01T00:00:00Z\n"
            f"Release: {release}\nRepositories: r{release.replace('+', '-')} r{release.replace('+', '-')}-debian\n")


def serve(monkeypatch, up, text, verified=True):
    """The channel file as GitHub would hand it, and gpgv's verdict on it."""
    monkeypatch.setattr(up.urllib.request, "urlopen", lambda url, timeout=0: io.BytesIO(b"signed"))
    def fake_run(args, input=None, capture_output=False, **kw):
        assert args[0] == "gpgv", "only gpgv reads what came from the network"
        return subprocess.CompletedProcess(args, 0 if verified else 1, text.encode() if verified else b"", b"")
    monkeypatch.setattr(up.subprocess, "run", fake_run)


def test_a_verified_channel_is_read(monkeypatch, up):
    serve(monkeypatch, up, channel_text())
    ch = up.read_channel("testing")
    assert ch["Release"] == "0.2.1+git900.abc1234" and ch["_serial"] == 3


def test_an_unverified_channel_is_refused(monkeypatch, up):
    serve(monkeypatch, up, channel_text(), verified=False)
    with pytest.raises(up.Stop, match="not signed"):
        up.read_channel("testing")


def test_a_channel_with_nothing_on_it_says_so_in_words(monkeypatch, up, capsys):
    """George, 2026-10-13: the bar on Stable, before any release was
    promoted, showed the URL and "HTTP Error 404: Not Found"."""
    def missing(url, timeout=0):
        raise up.urllib.error.HTTPError(url, 404, "Not Found", {}, None)
    monkeypatch.setattr(up.urllib.request, "urlopen", missing)
    with pytest.raises(up.Stop) as stop:
        up.read_channel("stable")
    assert str(stop.value) == ("Nothing has been released on the Stable channel yet. "
                               "Test releases come out on Testing, under Update channel.")
    assert "channels/stable" in capsys.readouterr().err


def test_no_network_is_a_sentence_too(monkeypatch, up):
    def offline(url, timeout=0):
        raise up.urllib.error.URLError("Name or service not known")
    monkeypatch.setattr(up.urllib.request, "urlopen", offline)
    with pytest.raises(up.Stop, match="^The player could not reach the update server"):
        up.read_channel("testing")
    def broken(url, timeout=0):
        raise up.urllib.error.HTTPError(url, 503, "Unavailable", {}, None)
    monkeypatch.setattr(up.urllib.request, "urlopen", broken)
    with pytest.raises(up.Stop, match=r"answered with an error \(503\)"):
        up.read_channel("testing")


def test_a_serial_that_went_down_is_refused(monkeypatch, up):
    """ADR-0108: an old, genuinely signed file cannot hold a device back."""
    up.remember_serial("testing", 5)
    serve(monkeypatch, up, channel_text(serial=4))
    with pytest.raises(up.Stop, match="serial went down"):
        up.read_channel("testing")


def test_a_serial_file_a_power_cut_emptied_does_not_stop_every_check(monkeypatch, up):
    """**The review of 2026-10-12.** ShelvesPi's power cut left files just
    written at 0 bytes; an empty `serial-stable` made every check raise
    ValueError after saying "checking" - the tile stood at Checking… until
    someone deleted it over SSH. Unreadable, it counts as none seen."""
    up.STATE.mkdir(parents=True)
    for text in ("", "7\x00\x00", "garbage"):
        (up.STATE / "serial-testing").write_text(text)
        serve(monkeypatch, up, channel_text(serial=3))
        assert up.read_channel("testing")["_serial"] == 3


def test_the_serial_is_written_beside_and_renamed(monkeypatch, up):
    """So a cut mid-write leaves the serial before, never half of one."""
    up.remember_serial("testing", 5)
    real = Path.write_text

    def cut(self, text, *a, **k):
        real(self, text[:0])
        raise OSError("the power went")

    monkeypatch.setattr(Path, "write_text", cut)
    with pytest.raises(OSError):
        up.remember_serial("testing", 6)
    monkeypatch.setattr(Path, "write_text", real)
    assert (up.STATE / "serial-testing").read_text() == "5"


def test_a_channel_in_a_newer_format_says_the_updater_is_too_old(monkeypatch, up):
    """LESSONS 49: a layout this updater cannot read is named, not a 404."""
    serve(monkeypatch, up, "Format: 3\n" + channel_text())
    with pytest.raises(up.Stop, match="needs a newer updater"):
        up.read_channel("testing")


def test_a_channel_in_this_format_or_none_is_read(monkeypatch, up):
    for text in ("Format: 2\n" + channel_text(), channel_text()):
        serve(monkeypatch, up, text)
        assert up.read_channel("testing")["Release"] == "0.2.1+git900.abc1234"


def test_a_file_for_the_other_channel_is_refused(monkeypatch, up):
    serve(monkeypatch, up, channel_text(channel="stable"))
    with pytest.raises(up.Stop, match="says it is for"):
        up.read_channel("testing")


def test_the_tag_is_the_version_with_plus_spelled_as_dash(up):
    assert up.tag_of("0.2.1+git833.1006239") == "r0.2.1-git833.1006239"


def test_the_plan_reads_what_apt_would_change(monkeypatch, up):
    sim = ("Inst gexis-core [0.2.1+git828.523f5cc] (0.2.1+git900.abc1234 Gexis Player:r0.2.1-git900.abc1234 [arm64])\n"
           "Inst libfoo (1.0-1 Gexis Player:r0.2.1-git900.abc1234 [arm64])\n"
           "Remv gexis-plexamp [4.13.2-2+git5.aaaaaaa]\n"
           "Conf gexis-core (0.2.1+git900.abc1234 Gexis Player:r0.2.1-git900.abc1234 [arm64])\n")
    monkeypatch.setattr(up, "apt", lambda opts, *a: subprocess.CompletedProcess(a, 0, sim, ""))
    assert up.plan([], "0.2.1+git900.abc1234") == ([
        ("gexis-core", "0.2.1+git828.523f5cc", "0.2.1+git900.abc1234"),
        ("libfoo", None, "1.0-1"),
    ], [("gexis-plexamp", "4.13.2-2+git5.aaaaaaa")])


def view_of(up, opts):
    lists = next(o for o in opts if o.startswith("Dir::State::lists="))
    return Path(lists.split("=", 1)[1]).parent


def test_apt_sees_only_the_listed_repositories_and_prefers_them_when_going_back(up):
    opts = up.apt_env(["ours-aaa", "debian-bbb"], pins=["ours-aaa", "debian-bbb"])
    view = view_of(up, opts)
    sources = (view / "sources.list").read_text()
    assert sources.count("deb [signed-by=") == 2 and "/ours-aaa/ ./" in sources and "/debian-bbb/ ./" in sources
    parts = view / "sources.list.d"
    assert f"Dir::Etc::sourceparts={parts}" in opts and not any(parts.iterdir()), \
        "the device's own sources are not read: the parts folder is ours, and empty"
    prefs = (view / "preferences").read_text()
    assert prefs.count("Pin-Priority: 1001") == 2 and "a=debian-bbb" in prefs


def test_the_release_kept_for_going_back_does_not_replace_the_one_going_in(up):
    """Found on the device, 2026-09-30: one shared index, and the install
    found no gexis-player - the going-back fetch had replaced it."""
    going_in = up.apt_env(["ours-new", "debian-same"])
    going_back = up.apt_env(["ours-old", "debian-same"], pins=["ours-old", "debian-same"])
    cache = lambda opts: next(o for o in opts if o.startswith("Dir::Cache::archives="))
    assert view_of(up, going_in) != view_of(up, going_back)
    assert cache(going_in) == cache(going_back), "one cache: a file is the same file"


def test_a_release_with_a_parts_file_goes_back_to_its_parts(up, monkeypatch):
    """ADR-0108 as amended: a release is parts, named by content."""
    serve(monkeypatch, up, "Release: 0.2.1+git900.abc\nParts: ours-111 skins-222 rpi-333 debian-444\n")
    assert up.parts_of("0.2.1+git900.abc") == (["ours-111", "skins-222", "rpi-333", "debian-444"],) * 2


def test_a_release_from_before_parts_is_read_the_old_way(up, monkeypatch):
    def gone(url, timeout=0):
        raise OSError("404")
    monkeypatch.setattr(up.urllib.request, "urlopen", gone)
    assert up.parts_of("0.2.1+git852.13f1359") == (["r0.2.1-git852.13f1359", "r0.2.1-git852.13f1359-debian"],
                                                  ["r0.2.1-git852.13f1359"])


def test_an_unsigned_parts_file_is_refused(up, monkeypatch):
    serve(monkeypatch, up, "Release: 1\nParts: ours-x\n", verified=False)
    with pytest.raises(up.Stop, match="not signed"):
        up.parts_of("1")


def test_stable_is_the_channel_when_nothing_was_chosen(up, tmp_path, monkeypatch):
    monkeypatch.setattr(up, "SETTINGS_DB", tmp_path / "missing.db")
    assert up.channel_name(None) == "stable"


def test_an_update_never_restarts_itself_or_the_shutdown_pause(up, monkeypatch):
    """The first update on the device listed both: restarting the unit the
    updater runs as ends it mid-update, and stopping gexis-park pauses LMS."""
    files = "\n".join(f"/usr/lib/systemd/system/{u}" for u in
                      ("gexis-core.service", "gexis-park.service", "gexis-update-install.service",
                       "gexis-update-check.service", "gexis-update-check.timer"))
    restarted = []
    def fake_run(*args, check=True, env=None):
        if args[:2] == ("dpkg", "-L"):
            return subprocess.CompletedProcess(args, 0, files, "")
        if args[:2] == ("systemctl", "try-restart"):
            restarted.append(args[2])
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(up, "run", fake_run)
    monkeypatch.setattr(up, "REBOOT_MARKER", up.STATE / "no-marker")
    up.restart([("gexis-core", "1", "2")])
    assert restarted == ["gexis-core.service"]


def test_a_dbus_change_restarts_the_device(up, monkeypatch):
    """ADR-0105 amended 2026-12-12: dbus restarted under a running system
    took logind off the bus, and the next install could not hold off a
    shutdown."""
    monkeypatch.setattr(up, "REBOOT_MARKER", up.STATE / "no-marker")
    monkeypatch.setattr(up, "run", lambda *a, **kw: (_ for _ in ()).throw(AssertionError(a)))
    for package in ("dbus", "dbus-daemon", "dbus-system-bus-common"):
        assert up.restart([(package, "1.16.5", "1.16.6")]) == "reboot", package


def test_a_hold_logind_cannot_give_does_not_stop_an_install(up, monkeypatch, capsys):
    """ADR-0105 amended 2026-12-12: the step runs without the hold."""
    loader = importlib.machinery.SourceFileLoader("gexis_update_probe", str(PATH))
    spec = importlib.util.spec_from_loader("gexis_update_probe", loader)
    real = importlib.util.module_from_spec(spec)
    loader.exec_module(real)
    asked = []
    def logind_off(args, **kw):
        asked.append(args)
        return subprocess.CompletedProcess(args, 1, "", "Failed to inhibit: Connection timed out")
    monkeypatch.setattr(real.subprocess, "run", logind_off)
    assert real.hold("Installing 2") == []
    assert asked and asked[0][:len(real.INHIBIT)] == real.INHIBIT and asked[0][-1] == "true"
    assert "no hold on shutdown" in capsys.readouterr().err
    def logind_on(args, **kw):
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(real.subprocess, "run", logind_on)
    assert real.hold("Installing 2") == real.INHIBIT + ["--why=Installing 2"]


def test_manual_never_installs_at_night(up, monkeypatch):
    monkeypatch.setattr(up, "check", lambda args, **kw: ("testing", {"Release": "2", "_serial": 2}))
    monkeypatch.setattr(up, "setting", lambda key: "Manual" if key == "updates" else None)
    monkeypatch.setattr(up, "install", lambda args: (_ for _ in ()).throw(AssertionError("installed")))
    assert up.scheduled(None) == 0


def test_automatic_skips_a_release_that_failed_here_and_takes_a_newer_one(up, monkeypatch):
    """Finding 105: without this, a broken release is tried every night."""
    up.STATE.mkdir(parents=True, exist_ok=True)
    (up.STATE / "failed-testing").write_text("2")
    monkeypatch.setattr(up, "setting", lambda key: "Automatic" if key == "updates" else None)
    monkeypatch.setattr(up, "installed", lambda p: "1")
    monkeypatch.setattr(up, "playing", lambda: False)
    installs = []
    monkeypatch.setattr(up, "install", lambda args: installs.append(1) or 0)
    monkeypatch.setattr(up, "check", lambda args, **kw: ("testing", {"Release": "2", "_serial": 2}))
    up.scheduled(None)
    assert installs == [], "the failed release is not retried by itself"
    monkeypatch.setattr(up, "check", lambda args, **kw: ("testing", {"Release": "3", "_serial": 3}))
    up.scheduled(None)
    assert installs == [1], "a newer release is"


def test_a_release_s_signed_notes_are_read(up, monkeypatch):
    """2026-10-01: the release says what changed, signed like the channel."""
    serve(monkeypatch, up, "New: release notes.\n")
    assert up.release_notes("0.2.1+git900.abc1234") == "New: release notes."


def test_a_release_s_notes_are_kept_whole(up, monkeypatch):
    """2026-10-05: notes were cut at 1,200 characters - 0.9.0's and 0.9.1's
    ended mid-word ("Starting volume is now b") on the phone's dialog."""
    notes = "New\n" + "\n".join(f"• Change number {n}, said in a sentence of its own." for n in range(40))
    assert len(notes) > 1900
    serve(monkeypatch, up, notes + "\n")
    assert up.release_notes("0.2.1+git900.abc1234") == notes


def test_notes_that_do_not_verify_are_not_shown(up, monkeypatch):
    serve(monkeypatch, up, "anything", verified=False)
    assert up.release_notes("0.2.1+git900.abc1234") is None


def test_a_release_without_notes_updates_all_the_same(up, monkeypatch):
    def missing(url, timeout=0):
        raise OSError("404")
    monkeypatch.setattr(up.urllib.request, "urlopen", missing)
    assert up.release_notes("0.2.1+git900.abc1234") is None


def test_a_night_that_finds_music_does_not_wait_and_tries_tomorrow(up, monkeypatch):
    """ADR-0110 §4: nobody can be asked at night, so nothing is stopped."""
    monkeypatch.setattr(up, "setting", lambda key: "Automatic" if key == "updates" else None)
    monkeypatch.setattr(up, "installed", lambda p: "1")
    monkeypatch.setattr(up, "check", lambda args, **kw: ("testing", {"Release": "2", "_serial": 2}))
    monkeypatch.setattr(up, "playing", lambda: True)
    monkeypatch.setattr(up, "install", lambda args: (_ for _ in ()).throw(AssertionError("installed")))
    assert up.scheduled(None) == 0
    doc = json.loads((up.STATE / "status.json").read_text())
    assert doc["state"] == "available" and "tomorrow night" in doc["message"]


def fake_install(up, monkeypatch, *, fail_install=False, answers=True):
    """An install with apt, the core and the network replaced: what it
    reports, step by step."""
    seen, order = [], []
    real_report = up.report
    def report(state, **fields):
        real_report(state, **fields)
        seen.append(json.loads((up.STATE / "status.json").read_text()))
    monkeypatch.setattr(up, "report", report)
    monkeypatch.setattr(up, "check", lambda args, **kw: ("testing", {"Release": "2", "_serial": 2,
                                                                "Repositories": "ours-x", "_whats_new": "New."}))
    monkeypatch.setattr(up, "installed", lambda p: "1")
    monkeypatch.setattr(up, "parts_of", lambda v: (["ours-old"], ["ours-old"]))
    monkeypatch.setattr(up, "apt_env", lambda repos, pins=None: [])
    monkeypatch.setattr(up, "plan", lambda opts, v: ([("gexis-core", "1", "2")], [("gexis-plexamp", "4.1")]))
    def apt(opts, *args, prefix=None):
        if fail_install and "--no-download" in args and "dist-upgrade" in args and prefix and "--allow-downgrades" not in args:
            return subprocess.CompletedProcess(args, 100, "", "E: broken")
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(up, "apt", apt)
    def apt_progress(opts, *args, state, report_as, reporter=None, prefix=None, span=(0.0, 1.0), sizes=None):
        r = apt(opts, *args, prefix=prefix)
        if r.returncode == 0:
            up.PROGRESS["progress"] = span[1]
            up.report(state, **report_as)
        return r
    monkeypatch.setattr(up, "apt_progress", apt_progress)
    def apt_download(opts, *args, report_as):
        up.PROGRESS["progress"] = 0.5
        up.report("downloading", **report_as)
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(up, "apt_download", apt_download)
    monkeypatch.setattr(up, "back_up", lambda: order.append("backup") or "b.tgz")
    monkeypatch.setattr(up, "stop_playback", lambda: order.append("stop"))
    monkeypatch.setattr(up, "verify", lambda v: None)
    monkeypatch.setattr(up, "restart", lambda changes: order.append("restart") or "services: gexis-core.service")
    monkeypatch.setattr(up, "core_answers", lambda timeout=120: answers)
    monkeypatch.setattr(up, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    up.STATE.mkdir(parents=True, exist_ok=True)
    return seen, order


def test_an_install_reports_every_step_and_the_download_s_share(up, monkeypatch):
    """ADR-0110 §3: every step listed from the start, each marked as it goes."""
    seen, order = fake_install(up, monkeypatch)
    assert up.install(None) == 0
    first = next(s for s in seen if "steps" in s)
    assert list(first["steps"]) == list(up.STEPS) and set(first["steps"].values()) <= {"pending", "active"}
    assert any(s["state"] == "downloading" and s.get("progress") == 0.5 for s in seen)
    assert order == ["backup", "stop", "restart"], "playback stops after the backup, before the install"
    last = seen[-1]
    assert last["state"] == "done" and set(last["steps"].values()) == {"done"}
    assert last["whats_new"] == "New." and last["previous"] == "1"


def test_a_failed_install_marks_its_step_and_goes_back(up, monkeypatch):
    seen, order = fake_install(up, monkeypatch, fail_install=True)
    assert up.install(None) == 1
    last = seen[-1]
    assert last["state"] == "failed" and last["steps"]["install"] == "failed"
    assert last["attempted"] == "2"


#: apt's simulation of an update from 1.12.x to 1.13.0 or later.
REMOVES = "Remv gexis-plexamp [4.1]\nInst gexis-core [1] (2 Gexis Player:ours-x [arm64])\n"


def test_going_back_is_fetched_for_what_the_update_removes_too(up, monkeypatch):
    """The review of 1.16.1: 1.13.0's player conflicts with Plexamp and
    Beszel, which 1.12's depends on; installed from the image, they were
    never in the updater's cache, and going back could not put them back."""
    plan = up.plan
    seen, _ = fake_install(up, monkeypatch, answers=False)
    monkeypatch.setattr(up, "plan", plan)
    calls, real = [], up.apt

    def apt(opts, *args, prefix=None):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, REMOVES, "") if "-s" in args else real(opts, *args, prefix=prefix)

    monkeypatch.setattr(up, "apt", apt)
    assert up.install(None) == 1, "the core did not answer: it goes back"
    fetched = [a for a in calls if "--download-only" in a and "--reinstall" in a]
    assert any("gexis-core=1" in a for a in fetched) and any("gexis-plexamp=4.1" in a for a in fetched)
    assert any("--no-download" in a and "--allow-downgrades" in a for a in calls)


def test_a_fetch_for_going_back_that_fails_says_going_back_will_not_be_possible(up, monkeypatch):
    plan = up.plan
    seen, _ = fake_install(up, monkeypatch)
    monkeypatch.setattr(up, "plan", plan)
    real = up.apt

    def apt(opts, *args, prefix=None):
        if "-s" in args:
            return subprocess.CompletedProcess(args, 0, REMOVES, "")
        if "--reinstall" in args and "gexis-plexamp=4.1" in args:
            return subprocess.CompletedProcess(args, 100, "", "E: Version '4.1' for 'gexis-plexamp' was not found")
        return real(opts, *args, prefix=prefix)

    monkeypatch.setattr(up, "apt", apt)
    assert up.install(None) == 0, "the update itself goes on"
    said = [s["message"] for s in seen if "going back will not be possible" in (s.get("message") or "")]
    assert said and "was not found" in said[0]


def test_apt_s_download_status_becomes_the_share_done(up, monkeypatch):
    lines = ["dlstatus:1:0.0000:Retrieving file 1 of 3\n", "dlstatus:2:42.5:Retrieving file 2 of 3\n",
             "Get:1 http://x y [1 kB]\n", "dlstatus:3:100:Done\n"]
    class Proc:
        def __init__(self, *a, **k):
            self.stdout = iter(lines)
            self.stderr = io.StringIO("")
            self.returncode = 0
        def wait(self):
            return 0
    monkeypatch.setattr(up.subprocess, "Popen", Proc)
    up.STATE.mkdir(parents=True, exist_ok=True)
    shares = []
    monkeypatch.setattr(up, "report", lambda state, **f: shares.append(up.PROGRESS.get("progress")))
    monkeypatch.setattr(up.time, "monotonic", iter(range(0, 100, 2)).__next__)
    r = up.apt_download([], "--download-only", "dist-upgrade", report_as={})
    assert r.returncode == 0 and up.PROGRESS["progress"] == 1.0
    assert 0.425 in shares


def test_dpkg_s_install_status_moves_the_install_bar_within_its_span(up, monkeypatch):
    # George, 2026-10-04: the install step showed no progress.
    lines = ["pmstatus:gexis-core:10.0:Preparing gexis-core\n", "Setting up gexis-core (2) ...\n",
             "pmstatus:gexis-ui:50:Installing gexis-ui\n", "pmstatus:dpkg-exec:100:Done\n"]
    class Proc:
        def __init__(self, *a, **k):
            self.stdout = iter(lines)
            self.stderr = io.StringIO("")
            self.returncode = 0
        def wait(self):
            return 0
    monkeypatch.setattr(up.subprocess, "Popen", Proc)
    up.STATE.mkdir(parents=True, exist_ok=True)
    up.PROGRESS.clear()
    seen = []
    monkeypatch.setattr(up, "report", lambda state, **f: seen.append((state, up.PROGRESS.get("progress"))))
    monkeypatch.setattr(up.time, "monotonic", iter(range(0, 100, 2)).__next__)
    up.apt_progress([], "--no-download", "dist-upgrade", state="installing", report_as={}, span=(0.0, 0.95))
    assert ("installing", 0.475) in seen and up.PROGRESS["progress"] == 0.95


#: dpkg's lines from 0.9.1's install on gexis (2026-10-05), and its archives.
INSTALL_091 = [("gexis-player", "Preparing gexis-player"), ("gexis-player", "Unpacking gexis-player"),
               ("gexis-player", "Installing gexis-player"), ("gexis-core", "Preparing gexis-core"),
               ("gexis-core", "Unpacking gexis-core")]
SIZES_091 = {"gexis-core": 75_691_828, "gexis-player": 13_540}


def test_dpkg_s_share_weighs_packages_by_size_and_moves_on_with_time(up):
    """George, 2026-10-05: 0 % for 35 s, then 42 %. The 13 KB package no
    longer counts as much as the 75 MB one, and while gexis-core unpacks the
    bar moves - never as far as the next action."""
    now = [0.0]
    dpkg = up.DpkgShare(SIZES_091, clock=lambda: now[0])
    for package, action in INSTALL_091:
        dpkg.saw(package, action)
    at_start = dpkg.share()
    assert 0.04 < at_start < 0.06, "gexis-player's own steps are next to nothing"
    shares = []
    for second in range(0, 61, 5):
        now[0] = second
        shares.append(dpkg.share())
    assert shares == sorted(shares) and shares[-1] > shares[0] + 0.3, shares
    assert all(s < 0.7 for s in shares), "never past where dpkg says unpacking ends"
    assert 0.25 < shares[3] < 0.55, f"after 15 s of a 35 s unpack: {shares[3]:.2f}"
    dpkg.saw("gexis-core", "Installing gexis-core")
    assert abs(dpkg.share() - 0.7) < 0.01
    for package in SIZES_091:
        dpkg.saw(package, f"Installed {package}")
    assert dpkg.share() == 1.0
    # An action seen again, or out of order, never takes the bar back.
    dpkg.saw("gexis-core", "Unpacking gexis-core")
    assert dpkg.share() == 1.0


def test_a_share_read_while_another_was_just_reported_still_reaches_the_screen(up, monkeypatch):
    """2026-10-05: lines within a second of the last report were not passed
    on, and dpkg then went quiet - the screen showed the older share. A
    timer passes on the newest one while apt is quiet."""
    reported, quiet = [], []

    def lines():
        yield "pmstatus:gexis-core:10.0:Preparing gexis-core\n"
        yield "pmstatus:gexis-core:33.3:Unpacking gexis-core\n"
        quiet.append(True)
        time.sleep(1.3)    # dpkg unpacking, saying nothing
        yield "pmstatus:dpkg-exec:100:Done\n"

    class Proc:
        def __init__(self, *a, **k):
            self.stdout = lines()
            self.stderr = io.StringIO("")
            self.returncode = 0
        def wait(self):
            return 0
    monkeypatch.setattr(up.subprocess, "Popen", Proc)
    up.STATE.mkdir(parents=True, exist_ok=True)
    up.PROGRESS.clear()
    monkeypatch.setattr(up, "report", lambda state, **f: reported.append((bool(quiet), up.PROGRESS.get("progress"))))
    monkeypatch.setattr(up.time, "monotonic", lambda: 0.0)   # never a second since the last
    up.apt_progress([], "--no-download", "dist-upgrade", state="installing", report_as={})
    assert (True, 0.333) in reported, reported


def test_an_install_s_bar_reaches_the_end(up, monkeypatch):
    seen, _ = fake_install(up, monkeypatch)
    assert up.install(None) == 0
    installing = [d.get("progress") for d in seen if d["state"] == "installing"]
    assert installing[0] == 0.0 and installing[-1] == 1.0


def test_only_a_skin_pack_is_installed_or_removed_this_way(up):
    """ADR-0111: the helper installs gexis-skins-<W>x<H> and nothing else."""
    for bad in ("gexis-core", "gexis-skins", "gexis-skins-1920x1080; rm -rf /", None):
        with pytest.raises(up.Stop):
            up.pack_install(bad)
    # Removing also takes today's gexis-skins, which kept devices have
    # (ADR-0111 decision 10); nothing else.
    for bad in ("gexis-core", "gexis-skins-1920x1080; rm -rf /", None):
        with pytest.raises(up.Stop):
            up.pack_remove(bad)


def test_a_pack_comes_from_the_installed_release_s_own_parts(up, monkeypatch):
    calls = []
    monkeypatch.setattr(up, "installed", lambda p: "0.4.0" if p == "gexis-player" else "0.4.0")
    monkeypatch.setattr(up, "parts_of", lambda v: (["ours-a", "skins-b"], ["ours-a", "skins-b"]) if v == "0.4.0" else None)
    monkeypatch.setattr(up, "apt_env", lambda repos, pins=None: calls.append(("env", repos, pins)) or ["opts"])
    monkeypatch.setattr(up, "apt", lambda opts, *a, **k: calls.append(("apt",) + a) or subprocess.CompletedProcess(a, 0, "", ""))
    def fetch(opts, name, activity):
        up.PROGRESS["progress"] = 0.5
        up.report_pack("downloading", package=name, message=f"fetching {name}")
        calls.append(("download", "--download-only", "install", name))
        return subprocess.CompletedProcess([], 0, "", "")
    monkeypatch.setattr(up, "pack_fetch", fetch)
    real = up.Activity
    monkeypatch.setattr(up, "Activity", lambda **kw: real(playing_now=lambda: False, follow=False))
    up.STATE.mkdir(parents=True, exist_ok=True)
    assert up.pack_install("gexis-skins-1920x1080") == 0
    assert calls[0] == ("env", ["ours-a", "skins-b"], ["ours-a", "skins-b"])
    assert ("download", "--download-only", "install", "gexis-skins-1920x1080") in calls
    assert ("apt", "--no-download", "install", "gexis-skins-1920x1080") in calls
    doc = json.loads((up.STATE / "pack.json").read_text())
    assert doc["state"] == "installed" and doc["package"] == "gexis-skins-1920x1080"
    assert not (up.STATE / "status.json").exists(), "a pack never writes the update's status"


def test_a_pack_for_an_unpublished_release_comes_from_the_channel_s(up, monkeypatch):
    # Found 2026-10-04: a preview (0.8.6+git16) has no release to read, and
    # every pack failed with apt's words on the row.
    envs = []
    monkeypatch.setattr(up, "installed", lambda p: "0.8.6+git16.d91a4bc")
    monkeypatch.setattr(up, "parts_of", lambda v: (["r0.8.6-git16.d91a4bc"], ["r0.8.6-git16.d91a4bc"]))
    monkeypatch.setattr(up, "channel_name", lambda given: "testing")
    monkeypatch.setattr(up, "read_channel", lambda ch: {"Repositories": "ours-f skins-9 rpi-d debian-7"})
    monkeypatch.setattr(up, "apt_env", lambda repos, pins=None: envs.append(repos) or repos)
    monkeypatch.setattr(up, "apt", lambda opts, *a, **k: subprocess.CompletedProcess(
        a, 100 if (a == ("update",) and opts[0].startswith("r0.8.6-git16")) else 0, "", ""))
    monkeypatch.setattr(up, "pack_fetch", lambda opts, name, activity: subprocess.CompletedProcess([], 0, "", ""))
    real = up.Activity
    monkeypatch.setattr(up, "Activity", lambda **kw: real(playing_now=lambda: False, follow=False))
    up.STATE.mkdir(parents=True, exist_ok=True)
    assert up.pack_install("gexis-skins-1920x1080") == 0
    assert envs == [["r0.8.6-git16.d91a4bc"], ["ours-f", "skins-9", "rpi-d", "debian-7"]]


def test_a_pack_no_release_can_give_says_so_in_words(up, monkeypatch):
    monkeypatch.setattr(up, "installed", lambda p: "0.8.6+git16.d91a4bc")
    monkeypatch.setattr(up, "parts_of", lambda v: (["r-x"], ["r-x"]))
    def no_channel(ch):
        raise up.Stop("could not reach it")
    monkeypatch.setattr(up, "read_channel", no_channel)
    monkeypatch.setattr(up, "channel_name", lambda given: "stable")
    monkeypatch.setattr(up, "apt_env", lambda repos, pins=None: repos)
    monkeypatch.setattr(up, "apt", lambda opts, *a, **k: subprocess.CompletedProcess(a, 100, "", ""))
    up.STATE.mkdir(parents=True, exist_ok=True)
    with pytest.raises(up.Stop) as stop:
        up.pack_install("gexis-skins-1920x1080")
    assert str(stop.value) == up.UNREACHABLE and "apt" not in str(stop.value)


def test_a_kept_gexis_skins_is_marked_installed_by_hand(up, monkeypatch):
    """ADR-0111 decision 10: no release depends on it any more."""
    fake_install(up, monkeypatch)
    calls = []
    monkeypatch.setattr(up, "run", lambda *a, **k: calls.append(a) or subprocess.CompletedProcess(a, 0, "", ""))
    assert up.install(None) == 0
    assert ("apt-mark", "manual", "gexis-skins") in calls


def test_an_update_waits_for_a_pack_download_and_says_so(up, monkeypatch):
    """Found on George's player, 2026-10-03: the update failed on apt's lock
    while the core was downloading the 1920x1080 pack. One apt at a time."""
    import fcntl
    import threading

    up.STATE.mkdir(parents=True)
    other = (up.STATE / "apt-turn.lock").open("w")
    fcntl.flock(other, fcntl.LOCK_EX)          # the pack download, holding it
    said = []
    monkeypatch.setattr(up.time, "sleep", lambda s: None)
    threading.Timer(0.05, other.close).start()  # ...and finishing
    held = up.take_turn(lambda: said.append("waiting"))
    assert said == ["waiting"] and held is not None


def test_a_check_during_an_update_leaves_its_status_alone(up, monkeypatch):
    """**The review of 2026-10-12.** "Check for updates" took no lock, and
    wrote "checking" and then "available" over an install's status.json:
    the panel lock and the renderers' freeze lifted while dpkg ran, and a
    check that ended last could replace "restore the backup" with
    "available". While an update holds the status, a check says nothing."""
    import fcntl
    import sys

    up.STATE.mkdir(parents=True)
    up.report("installing", message="installing 2")
    other = (up.STATE / "status.lock").open("w")
    fcntl.flock(other, fcntl.LOCK_EX)          # the install, running
    checked = []
    monkeypatch.setattr(up, "check", lambda args, **kw: checked.append(args))
    monkeypatch.setattr(sys, "argv", ["gexis-update", "check"])
    assert up.main() == 0
    assert checked == [] and json.loads((up.STATE / "status.json").read_text())["state"] == "installing"

    other.close()                               # ...and finished
    assert up.main() == 0 and len(checked) == 1


def test_every_update_holds_the_status_while_it_runs(up, monkeypatch):
    import fcntl
    import sys

    seen = []

    def busy(args):
        probe = (up.STATE / "status.lock").open("w")
        try:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
            seen.append("free")
        except BlockingIOError:
            seen.append("held")
        probe.close()
        return 0

    for action, name in (("install", "install"), ("scheduled", "scheduled"), ("postboot", "postboot")):
        monkeypatch.setattr(up, name, busy)
        monkeypatch.setattr(sys, "argv", ["gexis-update", action])
        assert up.main() == 0
    assert seen == ["held", "held", "held"]


def test_a_turn_not_given_within_the_hour_is_a_failure(up, monkeypatch):
    import fcntl

    up.STATE.mkdir(parents=True)
    other = (up.STATE / "apt-turn.lock").open("w")
    fcntl.flock(other, fcntl.LOCK_EX)
    monkeypatch.setattr(up, "TURN_WAIT_S", 0)
    with pytest.raises(up.Stop, match="did not finish within an hour"):
        up.take_turn(lambda: None)
    other.close()


def test_apt_listchanges_is_off_for_an_install(up):
    """It read every package's changelog before dpkg began: 8.8 s for
    gexis-core on a Pi 4, the bar at 0 for 16 s (2026-10-06)."""
    assert up.APT_ENV["APT_LISTCHANGES_FRONTEND"] == "none"
    assert up.APT_ENV["DEBIAN_FRONTEND"] == "noninteractive"


def test_the_settings_button_checks_and_never_installs():
    """"Check for updates" started the nightly unit, whose `scheduled` run
    installs when Updates is Automatic (2026-10-06)."""
    from gexis_core import updates

    unit = Path(__file__).resolve().parents[1] / "updater" / "units" / updates.CHECK_UNIT
    assert updates.CHECK_UNIT != "gexis-update-check.service"
    exec_start = next(l for l in unit.read_text().splitlines() if l.startswith("ExecStart="))
    assert exec_start.split()[-1] == "check"
    build = (Path(__file__).resolve().parents[2] / "packaging" / "core" / "build.sh").read_text()
    assert updates.CHECK_UNIT in build


# --- ADR-0110 amended 2026-10-07: every skipped release's notes -------------

def _vkey(v):
    """dpkg's order for the versions these tests use: x.y.z, then a
    +gitN build of it after the release itself."""
    base, _, build = v.partition("+git")
    nums = tuple(int(p) for p in base.split("."))
    return nums + ((1, int(build.split(".")[0])) if build else (0, 0))


def serve_history(monkeypatch, up, releases, verified=True):
    text = json.dumps({"releases": releases})
    monkeypatch.setattr(up.urllib.request, "urlopen", lambda url, timeout=0: io.BytesIO(b"signed"))
    def fake_run(args, input=None, capture_output=False, **kw):
        if args[0] == "dpkg":
            a, op, b = args[2], args[3], args[4]
            assert op == "gt"
            return subprocess.CompletedProcess(args, 0 if _vkey(a) > _vkey(b) else 1, "", "")
        assert args[0] == "gpgv", "only gpgv reads what came from the network"
        return subprocess.CompletedProcess(args, 0 if verified else 1, text.encode() if verified else b"", b"")
    monkeypatch.setattr(up.subprocess, "run", fake_run)


HISTORY = {v: {"date": f"2026-10-0{i}", "notes": f"New\n• What {v} changed."}
           for i, v in enumerate(["0.9.5", "0.9.4", "0.9.3", "0.9.2", "0.9.1"], start=1)}


def test_every_release_after_the_installed_one_is_shown_newest_first(up, monkeypatch):
    """George, 2026-10-07: "the update screen should show all until the
    current one"."""
    serve_history(monkeypatch, up, HISTORY)
    got = up.release_history("0.9.4", "0.9.1")
    assert [e["release"] for e in got] == ["0.9.4", "0.9.3", "0.9.2"]
    assert got[0]["notes"] == "New\n• What 0.9.4 changed." and got[0]["date"] == "2026-10-02"


def test_a_build_between_releases_counts_as_its_release(up, monkeypatch):
    """A preview build of 0.9.2 already has what 0.9.2 changed."""
    serve_history(monkeypatch, up, HISTORY)
    assert [e["release"] for e in up.release_history("0.9.3", "0.9.2+git32.b8a250b")] == ["0.9.3"]


def test_a_history_that_does_not_verify_falls_back_to_the_notes(up, monkeypatch):
    serve_history(monkeypatch, up, HISTORY, verified=False)
    assert up.release_history("0.9.4", "0.9.1") is None


def test_a_release_without_a_history_falls_back_to_the_notes(up, monkeypatch):
    def missing(url, timeout=0):
        raise OSError("404")
    monkeypatch.setattr(up.urllib.request, "urlopen", missing)
    assert up.release_history("0.9.4", "0.9.1") is None


def test_a_long_history_keeps_the_newest_and_counts_the_rest(up, monkeypatch):
    long_notes = "New\n" + "• A change said at length. " * 600
    many = {f"0.{n}.0": {"date": "2026-10-01", "notes": long_notes} for n in range(1, 31)}
    serve_history(monkeypatch, up, many)
    got = up.release_history("0.30.0", "0.0.1")
    kept = [e for e in got if e["release"]]
    assert kept[0]["release"] == "0.30.0" and len(kept) < 30
    assert sum(len(e["notes"]) for e in kept) <= up.HISTORY_MAX
    assert got[-1] == {"release": None, "date": None, "earlier": 30 - len(kept)}


# --- ADR-0111 amended 2026-10-07: a pack downloads gently while in use -------

class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_in_use_while_something_plays_and_for_ten_minutes_after_a_phone(up):
    clock, playing = Clock(), [False]
    a = up.Activity(clock=clock, playing_now=lambda: playing[0], follow=False)
    assert not a.in_use(), "a quiet player downloads at full speed"
    a.saw()                       # "accepted zeroconf from ..." - nothing plays yet
    clock.t += up.QUIET_S - 1
    assert a.in_use()
    clock.t += 2
    assert not a.in_use(), "ten quiet minutes"
    playing[0] = True
    assert a.in_use()


def test_go_librespot_s_own_errors_are_not_a_person(up):
    assert up._activity_line('Oct 07 12:03:47 p go-librespot[2326]: level=info msg="accepted zeroconf from x"')
    assert not up._activity_line('Oct 07 12:59:53 p go-librespot[2326]: level=error msg="failed receiving dealer message"')
    assert up._activity_line("Oct 07 12:04:10 p bluealsa[893]: Adding new Stream End-Point")


def test_a_pack_downloads_capped_in_use_and_restarts_when_that_changes(up, monkeypatch):
    clock, playing = Clock(), [False]
    a = up.Activity(clock=clock, playing_now=lambda: playing[0], follow=False)
    calls = []

    def apt_progress(opts, *args, state, report_as, reporter=None, stop_when=None, **kw):
        calls.append(any("Dl-Limit" in o for o in opts))
        if len(calls) == 1:
            playing[0] = True          # a phone starts playing mid-download
            assert stop_when(), "the watcher sees it"
            return subprocess.CompletedProcess(args, up.INTERRUPTED, "", "")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(up, "apt_progress", apt_progress)
    r = up.pack_fetch(["-o", "Dir::State=x"], "gexis-skins-1920x1080", a)
    assert r.returncode == 0
    assert calls == [False, True], "full speed, then capped, resuming the same download"


def test_a_pack_that_ends_on_its_own_is_not_restarted(up, monkeypatch):
    a = up.Activity(clock=Clock(), playing_now=lambda: False, follow=False)
    n = []
    monkeypatch.setattr(up, "apt_progress",
                        lambda opts, *args, stop_when=None, **kw: n.append(1) or subprocess.CompletedProcess(args, 100, "", "E: x"))
    assert up.pack_fetch([], "gexis-skins-1920x1080", a).returncode == 100 and n == [1]


def test_a_player_that_does_not_answer_after_the_update_goes_back(up, monkeypatch):
    """ADR-0105 §4 step 6, built 2026-10-07: until then it was reported
    failed and left on the new release."""
    seen, order = fake_install(up, monkeypatch, answers=False)
    assert up.install(None) == 1
    last = seen[-1]
    assert last["state"] == "failed" and last["attempted"] == "2"
    assert "Back on 1" in last["message"] and last["steps"]["check"] == "failed"
    assert any(s["state"] == "going-back" for s in seen)
    assert order == ["backup", "stop", "restart", "restart"], "the old release's code restarted too"
    assert (up.STATE / "failed-testing").read_text() == "2"


def _late(up, monkeypatch, answers):
    """An update that goes in, a core that answers as `answers` says, and a
    way back that apt cannot take (its packages not fetched)."""
    seen, order = fake_install(up, monkeypatch, answers=False)
    said = iter(answers)
    monkeypatch.setattr(up, "core_answers", lambda timeout=120: next(said))
    versions = {"gexis-player": "1"}
    monkeypatch.setattr(up, "installed", lambda p: versions.get(p, "1"))

    def apt(opts, *args, prefix=None):
        if "--allow-downgrades" in args and "--no-download" in args:
            return subprocess.CompletedProcess(args, 100, "", "E: Unable to fetch some archives")
        if "--no-download" in args:
            versions["gexis-player"] = "2"
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(up, "apt", apt)

    def apt_progress(opts, *args, state, report_as, reporter=None, prefix=None, span=(0.0, 1.0), sizes=None):
        return apt(opts, *args, prefix=prefix)
    monkeypatch.setattr(up, "apt_progress", apt_progress)
    return seen, order


def test_an_update_that_answers_late_and_cannot_go_back_stays_installed(up, monkeypatch):
    """The review of 1.16.1: the core slow past its two minutes, and the way
    back not possible - the old release's packages could not be fetched. The
    new release was whole and working, and the screen said *Did not update*
    and to restore the backup. Checked again, it is installed."""
    seen, order = _late(up, monkeypatch, [False, True])
    assert up.install(None) == 0
    last = seen[-1]
    assert last["state"] == "done" and set(last["steps"].values()) == {"done"}
    assert "answered late" in last["message"] and "restore" not in last["message"]
    assert any(s["state"] == "going-back" for s in seen), "going back was tried"
    assert not (up.STATE / "failed-testing").exists(), "not a release to skip"


def test_an_update_still_silent_where_going_back_cannot_says_so(up, monkeypatch):
    seen, order = _late(up, monkeypatch, [False, False])
    assert up.install(None) == 1
    last = seen[-1]
    assert last["state"] == "failed" and "Going back did not complete: restore the backup." in last["message"]


def reboot_install(up, monkeypatch, *, answers=True):
    seen, order = fake_install(up, monkeypatch, answers=answers)
    ran = []
    monkeypatch.setattr(up, "restart", lambda changes: order.append("restart") or "reboot")
    monkeypatch.setattr(up, "run", lambda *a, **k: ran.append(a) or subprocess.CompletedProcess(a, 0, "", ""))
    return seen, order, ran


def test_an_update_that_reboots_is_checked_after_the_boot(up, monkeypatch):
    """ADR-0105 §4 step 5, built 2026-10-07: before, the check was ticked
    before rebooting and nothing looked afterwards."""
    seen, order, ran = reboot_install(up, monkeypatch)
    assert up.install(None) == 0
    assert seen[-1]["state"] == "restarting" and seen[-1]["steps"]["restart"] == "active"
    assert seen[-1]["steps"]["check"] == "pending", "not ticked before the boot"
    assert ("systemctl", "reboot") in ran and up.pending().exists()

    assert up.postboot(None) == 0
    assert seen[-1]["state"] == "done" and set(seen[-1]["steps"].values()) == {"done"}
    assert not up.pending().exists()
    assert up.postboot(None) == 0, "a boot with nothing to check does nothing"


def test_a_boot_that_does_not_answer_goes_back_once(up, monkeypatch):
    seen, order, ran = reboot_install(up, monkeypatch, answers=False)
    assert up.install(None) == 0
    ran.clear()
    assert up.postboot(None) == 1
    last = seen[-1]
    assert last["state"] == "failed" and "Back on 1" in last["message"]
    assert ("systemctl", "reboot") in ran, "what went back lands at a boot"
    assert not up.pending().exists(), "the boot after going back is not checked again"


def _cache(up):
    cache = up.STATE / "apt" / "archives"
    (cache / "partial").mkdir(parents=True)
    for name in ("gexis-core_0.10.0_arm64.deb", "gexis-core_0.10.1_arm64.deb",
                 "gexis-skins-1920x1080_2_all.deb", "gexis-skins-1920x1080_3_all.deb",
                 "libfoo_1%3a2.0-1_arm64.deb", "libfoo_1%3a1.9-1_arm64.deb"):
        (cache / name).write_bytes(b"deb")
    (cache / "partial" / "gexis-skins-1920x1080_4_all.deb").write_bytes(b"half")
    (cache / "lock").write_text("")
    return cache


INSTALLED = "gexis-core 0.10.1\ngexis-skins-1920x1080 3\nlibfoo 1:2.0-1\n"


def test_the_cache_keeps_only_what_is_installed(up, monkeypatch):
    """**The review of 2026-10-12.** Every download - each release, each
    rollback copy, each new pack version - stayed in the private cache, and
    nothing ever cleaned it: a player on Testing would fill its card in
    months. What is installed now stays, because the next update's way back
    needs it; a half-fetched file stays for the download to resume."""
    cache = _cache(up)
    monkeypatch.setattr(up, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, INSTALLED, ""))
    up.prune_cache()
    assert sorted(p.name for p in cache.iterdir()) == [
        "gexis-core_0.10.1_arm64.deb", "gexis-skins-1920x1080_3_all.deb", "libfoo_1%3a2.0-1_arm64.deb",
        "lock", "partial"]
    assert (cache / "partial" / "gexis-skins-1920x1080_4_all.deb").exists()


def test_the_cache_is_left_whole_when_dpkg_cannot_say_what_is_installed(up, monkeypatch):
    cache = _cache(up)
    monkeypatch.setattr(up, "run", lambda *a, **k: subprocess.CompletedProcess(a, 2, "", "error"))
    up.prune_cache()
    assert len(list(cache.glob("*.deb"))) == 6


def test_the_cache_is_left_whole_while_a_boot_may_still_go_back(up, monkeypatch):
    cache = _cache(up)
    up.leave_for_the_boot({"how": "reboot"})
    monkeypatch.setattr(up, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, INSTALLED, ""))
    up.prune_cache()
    assert len(list(cache.glob("*.deb"))) == 6


def test_an_update_prunes_the_cache_when_it_ends(up, monkeypatch):
    pruned = []
    seen, order = fake_install(up, monkeypatch)
    monkeypatch.setattr(up, "prune_cache", lambda: pruned.append("update"))
    assert up.install(None) == 0
    assert pruned == ["update"]
    fake_install(up, monkeypatch, answers=False)
    monkeypatch.setattr(up, "prune_cache", lambda: pruned.append("went back"))
    assert up.install(None) == 1
    assert pruned == ["update"], "not after going back: Update now tries the same files again"


def test_a_pack_prunes_the_cache_once_installed(up, monkeypatch):
    pruned = []
    monkeypatch.setattr(up, "installed", lambda p: "0.10.1")
    monkeypatch.setattr(up, "parts_of", lambda v: (["r0.10.1"], ["r0.10.1"]))
    monkeypatch.setattr(up, "apt_env", lambda repos, pins=None: repos)
    monkeypatch.setattr(up, "apt", lambda opts, *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(up, "heal", lambda opts: None)
    monkeypatch.setattr(up, "pack_fetch", lambda opts, name, activity: subprocess.CompletedProcess([], 0, "", ""))
    real = up.Activity
    monkeypatch.setattr(up, "Activity", lambda **kw: real(playing_now=lambda: False, follow=False))
    monkeypatch.setattr(up, "prune_cache", lambda: pruned.append(1))
    up.STATE.mkdir(parents=True, exist_ok=True)
    assert up.pack_install("gexis-skins-1920x1080") == 0 and pruned == [1]


class PowerCut(BaseException):
    """The power going: nothing after it in the process runs."""


def cut_install(up, monkeypatch):
    """An install the power stops in the middle of dpkg."""
    seen, order = fake_install(up, monkeypatch)
    real = up.apt_progress

    def apt_progress(opts, *args, state, **kw):
        if state == "installing":
            raise PowerCut()
        return real(opts, *args, state=state, **kw)

    monkeypatch.setattr(up, "apt_progress", apt_progress)
    with pytest.raises(PowerCut):
        up.install(None)
    return seen, order


def test_an_install_leaves_its_check_for_the_boot_before_dpkg_starts(up, monkeypatch):
    """**The review of 2026-10-12.** pending-check.json was written only for
    a planned reboot, so an install the power cut short left nothing for the
    boot: dpkg dirty, postinsts never run, verify never run - and once
    gexis-player was unpacked at the new version, every later check said
    "current" and never reached `heal`."""
    cut_install(up, monkeypatch)
    left = json.loads(up.pending().read_text())
    assert left["how"] == "cut-short" and left["target"] == "2" and left["current"] == "1"
    assert left["repos"] == ["ours-x"] and left["back_repos"] == ["ours-old"]
    assert left["steps"]["install"] == "active"


def test_the_boot_after_a_cut_short_install_finishes_it_and_checks_it(up, monkeypatch):
    seen, _ = cut_install(up, monkeypatch)
    healed, envs = [], []
    monkeypatch.setattr(up, "interrupted", lambda: (True, ["gexis-core"]))
    monkeypatch.setattr(up, "apt_env", lambda repos, pins=None: envs.append(repos) or ["-o", "x"])
    monkeypatch.setattr(up, "heal", lambda opts: healed.append(opts))
    assert up.postboot(None) == 0
    assert envs[0] == ["ours-x"] and healed == [["-o", "x"]], "finished from the release going in"
    # Finding 125 #6: finished, the device restarts, and that boot checks it.
    assert seen[-1]["state"] == "restarting" and up.pending().exists()
    monkeypatch.setattr(up, "interrupted", lambda: (False, []))
    assert up.postboot(None) == 0
    assert healed == [["-o", "x"]], "not finished twice"
    assert seen[-1]["state"] == "done" and set(seen[-1]["steps"].values()) == {"done"}
    assert not up.pending().exists()


def test_a_cut_short_install_that_cannot_be_finished_goes_back(up, monkeypatch):
    seen, _ = cut_install(up, monkeypatch)
    monkeypatch.setattr(up, "interrupted", lambda: (True, ["gexis-core"]))

    def heal(opts):
        raise up.Stop(up.CUT_SHORT)

    monkeypatch.setattr(up, "heal", heal)
    assert up.postboot(None) == 1
    last = seen[-1]
    assert last["state"] == "failed" and "Back on 1" in last["message"]
    assert last["steps"]["install"] == "failed"
    assert not up.pending().exists()


def test_an_update_that_ends_leaves_nothing_for_the_boot(up, monkeypatch):
    fake_install(up, monkeypatch)
    assert up.install(None) == 0
    assert not up.pending().exists()
    fake_install(up, monkeypatch, fail_install=True)
    assert up.install(None) == 1
    assert not up.pending().exists(), "gone back already; the boot has nothing to check"


AUDIT_BROKEN = ("The following packages are in a mess due to serious problems during\n"
                "installation.  They must be reinstalled for them (and any packages\n"
                "that depend on them) to function properly:\n"
                " gexis-skins-1480x320 (no description available)\n\n"
                "The following packages are missing the list control file in the\n"
                "database, they need to be reinstalled:\n"
                " gexis-skins-1480x320 (no description available)\n")


def _dpkg(monkeypatch, up, tmp_path, journal, audits, configure_rc=0):
    """A dpkg cut short: a journal file until `--configure -a` runs, and
    `dpkg --audit` answering from `audits` in turn. Every command recorded."""
    updates = tmp_path / "dpkg-updates"
    updates.mkdir()
    if journal:
        (updates / "0000").write_text("x")
    monkeypatch.setattr(up, "DPKG_UPDATES", updates)
    calls = []
    left = list(audits)

    def fake_run(*args, check=True, env=None):
        calls.append(list(args))
        if args[:2] == ("dpkg", "--audit"):
            out = left.pop(0) if left else ""
            return subprocess.CompletedProcess(args, 0, out, "")
        if args[:3] == ("dpkg", "--configure", "-a"):
            for f in updates.iterdir():
                f.unlink()
            return subprocess.CompletedProcess(args, configure_rc, "", "")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(up, "run", fake_run)
    applied = []
    monkeypatch.setattr(up, "apt", lambda opts, *a, prefix=None: applied.append(list(a))
                        or subprocess.CompletedProcess(a, 0, "", ""))
    (tmp_path / "updates").mkdir(exist_ok=True)
    return calls, applied


def test_a_clean_dpkg_is_left_alone(monkeypatch, up, tmp_path):
    calls, applied = _dpkg(monkeypatch, up, tmp_path, journal=False, audits=[""])
    up.heal(["-o", "x"])
    assert ["dpkg", "--configure", "-a"] not in calls and applied == []


def test_an_install_cut_short_is_finished_then_the_broken_package_reinstalled(monkeypatch, up, tmp_path):
    """ShelvesPi, 2026-10-08: a power cut mid-install; every apt run since
    refused with "dpkg was interrupted". The updater finishes it, and the
    pack that lost its file list is installed again."""
    calls, applied = _dpkg(monkeypatch, up, tmp_path, journal=True,
                           audits=[AUDIT_BROKEN, AUDIT_BROKEN, ""])
    up.heal(["-o", "x"])
    assert ["dpkg", "--configure", "-a"] in calls
    assert applied == [["--allow-change-held-packages", "install", "--reinstall", "gexis-skins-1480x320"]]
    assert "dpkg --configure -a" in (tmp_path / "updates" / "apt.log").read_text()


def test_configure_alone_can_be_enough(monkeypatch, up, tmp_path):
    calls, applied = _dpkg(monkeypatch, up, tmp_path, journal=True, audits=["", ""])
    up.heal(["-o", "x"])
    assert ["dpkg", "--configure", "-a"] in calls and applied == []


def test_a_pack_apt_cannot_reinstall_is_removed_for_a_fresh_install(monkeypatch, up, tmp_path):
    """ShelvesPi again, with the first version of this: the half-installed
    pack's exact version was in no repository, so apt could not reinstall
    it. A pack is removed, and the install that follows fetches it fresh."""
    calls, applied = _dpkg(monkeypatch, up, tmp_path, journal=True,
                           audits=[AUDIT_BROKEN, AUDIT_BROKEN, AUDIT_BROKEN, ""])
    up.heal(["-o", "x"])
    assert ["dpkg", "--remove", "--force-remove-reinstreq", "gexis-skins-1480x320"] in calls


def test_anything_else_that_cannot_be_finished_says_so(monkeypatch, up, tmp_path):
    """Never removes a package of the player itself."""
    core = AUDIT_BROKEN.replace("gexis-skins-1480x320", "gexis-core")
    calls, _ = _dpkg(monkeypatch, up, tmp_path, journal=True, audits=[core, core, core])
    with pytest.raises(up.Stop, match="cut short"):
        up.heal(["-o", "x"])
    assert not any(c[:2] == ["dpkg", "--remove"] for c in calls)


def test_empty_package_lists_are_dropped_before_an_update(up, tmp_path, monkeypatch):
    """ShelvesPi after its power cuts: every saved list at 0 bytes, kept by
    apt's "Hit" forever - no package could be found. They are thrown away so
    apt fetches them again; real lists and apt's lock stay."""
    lists = tmp_path / "updates" / "apt" / "ecd84854c1b3ae58" / "lists"
    lists.mkdir(parents=True)
    (lists / "x_skins-bbb_._Packages").write_text("")
    (lists / "x_skins-bbb_._InRelease").write_text("signed")
    (lists / "x_ours_._Packages").write_text("Package: gexis-core\n")
    (lists / "lock").write_text("")
    seen = []
    monkeypatch.setattr(up, "run", lambda *a, **k: seen.append(sorted(p.name for p in lists.iterdir()))
                        or subprocess.CompletedProcess(a, 0, "", ""))
    up.apt(["-o", "x"], "update")
    assert seen == [["lock", "x_ours_._Packages", "x_skins-bbb_._InRelease"]]


def test_the_backup_before_an_update_is_asked_for_as_one(up, monkeypatch, tmp_path):
    """George, 2026-10-12, answer 3: the core names it as an update's and
    keeps the newest three of those, so the updater has to say so."""
    monkeypatch.setattr(up, "BACKUPS", tmp_path / "backups")
    (tmp_path / "backups").mkdir()
    asked = []

    def core(req, timeout=0):
        asked.append((req.full_url, req.get_method()))
        (tmp_path / "backups" / "gexis-den.before-update-20261012-101500.tgz").write_bytes(b"x")
        return io.BytesIO(b"{}")

    monkeypatch.setattr(up.urllib.request, "urlopen", core)
    assert up.back_up() == "gexis-den.before-update-20261012-101500.tgz"
    assert asked == [(f"{up.CORE}/settings/backup?before=update", "POST")]


# --- George's power-cut test on the bar, 2026-10-13 --------------------------

def test_the_note_for_the_boot_is_on_the_card_before_dpkg_starts(up, monkeypatch):
    """The bar's note was an empty file after the power cut: renamed, never
    synced. The file and the folder are synced now."""
    synced = []
    real = up.os.fsync
    monkeypatch.setattr(up.os, "fsync", lambda fd: synced.append(fd) or real(fd))
    up.leave_for_the_boot({"target": "2"})
    assert len(synced) == 2
    assert json.loads(up.pending().read_text()) == {"target": "2"}


def _cut_short_no_note(up, monkeypatch, busy=False):
    """dpkg says an install was cut short; whatever note there was is gone."""
    states = [(True, ["gexis-core"]), (False, [])]
    reports, healed, ran = [], [], []
    monkeypatch.setattr(up, "dpkg_busy", lambda: busy)
    monkeypatch.setattr(up, "interrupted", lambda: states.pop(0) if len(states) > 1 else states[0])
    monkeypatch.setattr(up, "installed", lambda p: "0.12.0" if p == "gexis-player" else None)
    monkeypatch.setattr(up, "parts_of", lambda v: (["ours-x"], ["ours-x"]))
    monkeypatch.setattr(up, "apt_env", lambda repos, pins=None: ["-o", "x"])
    monkeypatch.setattr(up, "apt", lambda opts, *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(up, "heal", lambda opts, prefix=None: healed.append(opts))
    monkeypatch.setattr(up, "verify", lambda v: None)
    monkeypatch.setattr(up, "stop_playback", lambda: None)
    monkeypatch.setattr(up, "channel_name", lambda given: given or "testing")
    monkeypatch.setattr(up, "run", lambda *a, check=True, **k: ran.append(list(a)) or subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(up, "report", lambda state, **f: reports.append((state, f.get("message"))))
    return reports, healed, ran


def test_a_boot_with_an_emptied_note_still_finishes_the_install(up, monkeypatch):
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    up.STATE.mkdir(parents=True, exist_ok=True)
    up.pending().write_text("")
    assert up.postboot(None) == 0
    assert healed == [["-o", "x"]], "finished from the half-installed release's own repositories"
    assert ["systemctl", "reboot"] in ran
    left = json.loads(up.pending().read_text())
    assert left["target"] == "0.12.0" and left["how"] == "reboot", "the next boot checks it"


def test_a_check_after_a_cut_short_install_does_not_call_it_current(up, monkeypatch):
    """The bar: "0.12.0 is testing's release" with gexis-core half-installed."""
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    assert up.check(None) is None
    assert healed and ["systemctl", "reboot"] in ran
    assert "current" not in [state for state, _ in reports]


def test_an_install_running_now_is_not_taken_for_one_cut_short(up, monkeypatch):
    reports, healed, ran = _cut_short_no_note(up, monkeypatch, busy=True)
    assert up.finish_cut_short() is False
    assert healed == [] and ran == []


def test_one_that_cannot_be_finished_says_so(up, monkeypatch):
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    monkeypatch.setattr(up, "interrupted", lambda: (True, ["gexis-core"]))
    with pytest.raises(up.Stop) as stop:
        up.finish_cut_short()
    assert str(stop.value) == up.CUT_SHORT
    assert ["systemctl", "reboot"] not in ran


AUDIT_BAR = ("The following packages are in a mess due to serious problems during\n"
             "installation.  They must be reinstalled for them (and any packages\n"
             "that depend on them) to function properly:\n"
             " gexis-core           Gexis Player's core, in its own Python environment\n\n"
             "The following packages have been unpacked but not yet configured.\n"
             "They must be configured using dpkg --configure or the configure\n"
             "menu option in dselect for them to work:\n"
             " gexis-player         Gexis Player, one release\n"
             " gexis-system         Gexis Player's system files\n")


def test_only_what_must_be_installed_again_is_reinstalled(monkeypatch, up, tmp_path):
    """The bar after George's power cut (2026-10-13), as dpkg --audit put it:
    gexis-core half installed, gexis-player and gexis-system unpacked and
    waiting for it. Reinstalling all three stopped apt ("No file name for
    gexis-system:arm64"); gexis-core alone is reinstalled, then dpkg
    configures the other two."""
    calls, applied = _dpkg(monkeypatch, up, tmp_path, journal=False,
                           audits=[AUDIT_BAR, AUDIT_BAR, ""])
    up.heal(["-o", "x"])
    assert applied == [["--allow-change-held-packages", "install", "--reinstall", "gexis-core"]]
    assert calls.count(["dpkg", "--configure", "-a"]) == 2, "configured again after the reinstall"


def test_the_repair_finishes_the_whole_release_not_only_dpkg(up, monkeypatch):
    """The bar after the repair: dpkg clean, gexis-player 0.12.0, and four
    OS packages the install had not reached still old - which every check
    after would have called current."""
    _cut_short_no_note(up, monkeypatch)
    applied = []
    monkeypatch.setattr(up, "apt", lambda opts, *a, **k: applied.append(list(a))
                        or subprocess.CompletedProcess(a, 0, "", ""))
    assert up.finish_cut_short() is True
    assert ["--allow-change-held-packages", "dist-upgrade"] in applied
    assert ["--allow-change-held-packages", "install", "gexis-player=0.12.0"] in applied


def test_the_updater_and_the_core_name_the_same_backup_marker(up):
    from gexis_core import backups
    assert up.BACKUP_FAILED == backups.FAILED_MARK and up.BACKUPS == backups.DEFAULT_DIR


def test_a_backup_that_failed_stops_the_update_at_once(up, monkeypatch, tmp_path):
    """sofapi, 2026-10-13: two minutes on "backing up" for a backup that had
    failed in a second."""
    shares = tmp_path / "backups"
    shares.mkdir()
    monkeypatch.setattr(up, "BACKUPS", shares)

    def core_fails(req, timeout=0):
        (shares / up.BACKUP_FAILED).write_text("No such file or directory\n")
        return io.BytesIO(b"{}")

    monkeypatch.setattr(up.urllib.request, "urlopen", core_fails)
    slept = []
    monkeypatch.setattr(up.time, "sleep", lambda s: slept.append(s))
    with pytest.raises(up.Stop, match="^The backup before the update did not work"):
        up.back_up()
    assert slept == [], "stopped on the first look, not after the wait"


def test_an_old_failure_does_not_stop_a_new_backup(up, monkeypatch, tmp_path):
    import os as _os
    shares = tmp_path / "backups"
    shares.mkdir()
    old = shares / up.BACKUP_FAILED
    old.write_text("an earlier one\n")
    _os.utime(old, (1, 1))
    monkeypatch.setattr(up, "BACKUPS", shares)

    def core_writes(req, timeout=0):
        (shares / "gexis-x-before-update-1.tgz").write_bytes(b"x")
        return io.BytesIO(b"{}")

    monkeypatch.setattr(up.urllib.request, "urlopen", core_writes)
    assert up.back_up() == "gexis-x-before-update-1.tgz"


def test_a_link_at_the_failure_mark_is_no_mark(up, monkeypatch, tmp_path):
    """Finding 125 #2, 2026-10-14: the share is `pi`'s, so a link at the
    mark's name made root stop the update and print whatever it named. A
    link is not the core's word; the backup that appears is taken."""
    shares = tmp_path / "backups"
    shares.mkdir()
    secret = tmp_path / "shadow"
    secret.write_text("root:SECRET\n")
    (shares / up.BACKUP_FAILED).symlink_to(secret)
    monkeypatch.setattr(up, "BACKUPS", shares)
    looks = []

    def core_writes(req, timeout=0):
        return io.BytesIO(b"{}")

    def sleep(s):
        looks.append(s)
        (shares / "gexis-x-before-update-1.tgz").write_bytes(b"x")

    monkeypatch.setattr(up.urllib.request, "urlopen", core_writes)
    monkeypatch.setattr(up.time, "sleep", sleep)
    printed = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    assert up.back_up() == "gexis-x-before-update-1.tgz"
    assert looks, "the mark was looked at before the backup appeared"
    assert not any("SECRET" in line for line in printed)


def test_a_failure_mark_that_is_a_file_is_still_read(up, monkeypatch, tmp_path):
    shares = tmp_path / "backups"
    shares.mkdir()
    monkeypatch.setattr(up, "BACKUPS", shares)
    monkeypatch.setattr(up.urllib.request, "urlopen",
                        lambda req, timeout=0: (shares / up.BACKUP_FAILED).write_text("disk full\n") and io.BytesIO(b"{}"))
    printed = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    with pytest.raises(up.Stop):
        up.back_up()
    assert any("disk full" in line for line in printed)


# --- Finding 125 (the review since 0.10.1, 2026-10-14) ----------------------

def _check_button(up, monkeypatch):
    """`gexis-update check`, as gexis-update-checknow.service runs it."""
    import sys
    monkeypatch.setattr(sys, "argv", ["gexis-update", "check"])
    return up.main()


def test_check_for_updates_hands_a_cut_short_release_to_the_install_unit(up, monkeypatch):
    """**Finding 125 #3.** The Settings button's unit is killed after 300 s;
    a whole release repaired inside it - gexis-core reinstalled, the OS
    packages dist-upgraded - was cut short again, with nothing left for the
    boot. The check starts the install's unit, which has no limit, and
    returns."""
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    applied = []
    monkeypatch.setattr(up, "apt", lambda opts, *a, **k: applied.append(list(a))
                        or subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(up, "playing", lambda: False)
    assert _check_button(up, monkeypatch) == 0
    assert healed == [] and applied == [], "nothing repaired under the 300 s unit"
    assert ["systemctl", "start", "--no-block", "gexis-update-install.service"] in ran
    assert ["systemctl", "reboot"] not in ran
    assert reports[-1][0] == "checking-device", "the panel's lock holds while the install unit runs"
    assert "current" not in [state for state, _ in reports]


def test_the_repair_of_a_cut_short_release_blocks_a_shutdown_and_stops_playback(up, monkeypatch):
    """**Finding 125 #3.** Run where it may take as long as it needs, the
    repair swaps packages as an install does: playback stopped first, and
    every apt run under systemd-inhibit."""
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    prefixes, order = [], []
    monkeypatch.setattr(up, "apt", lambda opts, *a, prefix=None: prefixes.append((a[-1], prefix))
                        or subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(up, "heal", lambda opts, prefix=None: healed.append(prefix) or order.append("heal"))
    monkeypatch.setattr(up, "stop_playback", lambda: order.append("stop"))
    assert up.finish_cut_short() is True
    assert order == ["stop", "heal"]
    assert healed and healed[0][:len(up.INHIBIT)] == up.INHIBIT
    for what, prefix in prefixes:
        if what != "update":
            assert prefix and prefix[:len(up.INHIBIT)] == up.INHIBIT, what


def test_the_install_unit_has_no_time_limit_and_the_button_s_has_one():
    """What the hand-over relies on (Finding 125 #3)."""
    units = Path(__file__).resolve().parents[1] / "updater" / "units"
    assert "TimeoutStartSec=infinity" in (units / "gexis-update-install.service").read_text()
    assert "TimeoutStartSec=300" in (units / "gexis-update-checknow.service").read_text()


def test_a_cut_short_skin_pack_is_not_a_release_to_finish(up, monkeypatch):
    """**Finding 125 #16.** A power cut while a pack installed left dpkg
    dirty with only the pack broken; the next check took it for a release
    cut short, reinstalled the release already there and restarted the
    device, mid-playback. A pack is the pack path's to finish - its own
    `heal`, and an install's - and the check goes on to read the channel."""
    for where in (up.REPAIR_HERE, up.REPAIR_HAND_OVER, up.REPAIR_IF_QUIET):
        reports, healed, ran = _cut_short_no_note(up, monkeypatch)
        monkeypatch.setattr(up, "interrupted", lambda: (True, ["gexis-skins-1480x320"]))
        applied = []
        monkeypatch.setattr(up, "apt", lambda opts, *a, **k: applied.append(list(a))
                            or subprocess.CompletedProcess(a, 0, "", ""))
        monkeypatch.setattr(up, "playing", lambda: False)
        assert up.finish_cut_short(where) is False, where
        assert healed == [] and ran == [], where
        assert applied == [], "nothing read, simulated or installed"


def test_a_night_with_music_leaves_a_cut_short_release_for_later(up, monkeypatch):
    """**Finding 125 #16.** The nightly check repaired and rebooted in any
    update mode, whatever was playing. While something plays it does
    neither, and says why; the next quiet check finishes it."""
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    monkeypatch.setattr(up, "playing", lambda: True)
    monkeypatch.setattr(up, "setting", lambda key: (_ for _ in ()).throw(AssertionError("read on")))
    assert up.scheduled(None) == 0
    assert healed == [] and ["systemctl", "reboot"] not in ran
    assert reports[-1][0] == "failed" and "nothing is playing" in reports[-1][1]

    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    monkeypatch.setattr(up, "playing", lambda: False)
    assert up.scheduled(None) == 0
    assert healed and ["systemctl", "reboot"] in ran, "a quiet night finishes it"


def test_check_for_updates_with_music_hands_nothing_over(up, monkeypatch):
    """**Finding 125 #16.** Nobody asked for an install or a restart."""
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    monkeypatch.setattr(up, "playing", lambda: True)
    assert _check_button(up, monkeypatch) == 0
    assert healed == [] and ran == []
    assert reports[-1][0] == "failed" and "nothing is playing" in reports[-1][1]


def test_a_boot_that_finishes_a_cut_short_install_restarts_the_device(up, monkeypatch, tmp_path):
    """**Finding 125 #6.** postboot finished the release - the new core,
    UI and system packages - and reported it installed, while the old core
    went on running until some unrelated reboot, and the reboot marker a
    system package's postinst left turned the next update into a reboot.
    It restarts the device now, as the install it finishes would have, and
    the boot after checks it."""
    seen, _ = cut_install(up, monkeypatch)
    marker = tmp_path / "reboot-required"
    marker.write_text("")
    monkeypatch.setattr(up, "REBOOT_MARKER", marker)
    dirty = [True]
    monkeypatch.setattr(up, "interrupted", lambda: (True, ["gexis-core"]) if dirty[0] else (False, []))
    monkeypatch.setattr(up, "heal", lambda opts, prefix=None: dirty.__setitem__(0, False))
    ran = []
    monkeypatch.setattr(up, "run", lambda *a, **k: ran.append(list(a)) or subprocess.CompletedProcess(a, 0, "", ""))
    assert up.postboot(None) == 0
    assert ["systemctl", "reboot"] in ran
    assert seen[-1]["state"] == "restarting" and seen[-1]["reboot"] is True
    assert "done" not in [s["state"] for s in seen]
    assert not marker.exists(), "the reboot lands what the marker asked for"
    left = json.loads(up.pending().read_text())
    assert left["how"] == "reboot" and left["target"] == "2" and left["current"] == "1"
    assert left["steps"]["install"] == "done" and left["steps"]["check"] == "pending"

    ran.clear()
    assert up.postboot(None) == 0
    assert ["systemctl", "reboot"] not in ran
    assert seen[-1]["state"] == "done" and set(seen[-1]["steps"].values()) == {"done"}
    assert not up.pending().exists()


def test_a_repair_with_no_note_clears_the_reboot_marker_it_reboots_for(up, monkeypatch, tmp_path):
    """**Finding 125 #6**, `finish_cut_short`'s side: its reboot lands what a
    package asked a boot for; the marker is not left for the next update."""
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    marker = tmp_path / "reboot-required"
    marker.write_text("")
    monkeypatch.setattr(up, "REBOOT_MARKER", marker)
    assert up.finish_cut_short() is True
    assert ["systemctl", "reboot"] in ran and not marker.exists()


def _handed_over(up, monkeypatch):
    """A cut-short release the button handed to the install unit: the
    marker it left, and the install unit's run of `install` after it."""
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    monkeypatch.setattr(up, "playing", lambda: False)
    assert _check_button(up, monkeypatch) == 0
    assert up.repair_marker().exists(), "left before the install unit is started"
    return reports, healed, ran


def _no_channel(up, monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("the channel was read")
    monkeypatch.setattr(up, "check", refuse)
    monkeypatch.setattr(up, "read_channel", refuse)
    monkeypatch.setattr(up, "release_notes", refuse)


def test_the_hand_over_is_repair_only(up, monkeypatch):
    """**Finding 125 #3, 2026-10-14.** The install unit a check started
    finishes the release cut short and nothing else: no channel read, no
    newer release installed - a check never ends in an install."""
    reports, healed, ran = _handed_over(up, monkeypatch)
    applied = []
    monkeypatch.setattr(up, "apt", lambda opts, *a, **k: applied.append(list(a))
                        or subprocess.CompletedProcess(a, 0, "", ""))
    _no_channel(up, monkeypatch)
    # dpkg still dirty when the install unit's turn comes.
    monkeypatch.setattr(up, "interrupted", lambda: (True, ["gexis-core"]) if not healed else (False, []))
    assert up.install(None) == 0
    assert not up.repair_marker().exists(), "read once"
    assert healed and ["systemctl", "reboot"] in ran
    installs = [a for a in applied if "install" in a and "--reinstall" not in a]
    assert installs == [["--allow-change-held-packages", "install", "gexis-player=0.12.0"]], \
        "only the release already there, finished"


def test_the_hand_over_finding_nothing_left_installs_nothing(up, monkeypatch):
    """Finding 125 #3: dpkg finished by the time the install unit runs (a
    pack's own repair, say) - still no channel read and no install."""
    reports, healed, ran = _handed_over(up, monkeypatch)
    monkeypatch.setattr(up, "interrupted", lambda: (False, []))
    _no_channel(up, monkeypatch)
    monkeypatch.setattr(up, "apt", lambda *a, **k: (_ for _ in ()).throw(AssertionError("apt ran")))
    assert up.install(None) == 0
    assert not up.repair_marker().exists()
    assert healed == [] and ["systemctl", "reboot"] not in ran
    from gexis_core.updates import INSTALLING
    assert reports[-1][0] not in INSTALLING, "the panel's lock is let go"


def test_a_hand_over_that_cannot_start_the_unit_leaves_no_marker(up, monkeypatch):
    reports, healed, ran = _cut_short_no_note(up, monkeypatch)
    monkeypatch.setattr(up, "playing", lambda: False)
    monkeypatch.setattr(up, "run", lambda *a, check=True, **k: subprocess.CompletedProcess(a, 1, "", ""))
    assert _check_button(up, monkeypatch) == 1
    assert not up.repair_marker().exists(), "a later Update now is not made repair-only"


def test_an_install_without_the_marker_reads_the_channel_as_before(up, monkeypatch):
    seen, order = fake_install(up, monkeypatch)
    checked = []
    monkeypatch.setattr(up, "check", lambda args, **kw: checked.append(kw) or
                        ("testing", {"Release": "2", "_serial": 2, "Repositories": "ours-x", "_whats_new": "New."}))
    assert not up.repair_marker().exists()
    assert up.install(None) == 0
    assert checked and seen[-1]["state"] == "done" and seen[-1]["release"] == "2"


def test_a_stale_repair_request_does_not_make_an_install_repair_only(up, monkeypatch):
    """**Finding 125 #3, the second review.** A request left by a unit that
    never reached `install` (it waited out a pack, or failed) is ignored
    once older than REPAIR_REQUEST_S, so a later real install reads the
    channel as usual."""
    import json as _json
    seen, order = fake_install(up, monkeypatch)
    checked = []
    monkeypatch.setattr(up, "check", lambda args, **kw: checked.append(kw) or
                        ("testing", {"Release": "2", "_serial": 2, "Repositories": "ours-x", "_whats_new": "New."}))
    up.repair_marker().parent.mkdir(parents=True, exist_ok=True)
    up.repair_marker().write_text(_json.dumps({"release": "1", "at": time.time() - up.REPAIR_REQUEST_S - 60}))
    assert up.install(None) == 0
    assert not up.repair_marker().exists(), "removed all the same"
    assert checked and seen[-1]["state"] == "done" and seen[-1]["release"] == "2"


def test_progress_written_from_two_threads_at_once_never_kills_the_pack(up):
    """bedroompi, 2026-10-14: a skin pack stuck at 26 %. apt's progress is
    sent from the timer thread and the reading loop at once; with one fixed
    `pack.json.tmp` a rename took the other's file and the second rename
    raised, killing the whole pack install. Each write now has its own
    temporary file, under the reporting lock."""
    import threading
    errors = []

    def hammer(n):
        try:
            for i in range(300):
                up.PROGRESS["progress"] = i / 300
                up.report_pack("downloading", package="gexis-skins-1480x320", message=f"t{n}")
                up.report("downloading", message=f"t{n}")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=hammer, args=(n,)) for n in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert json.loads((up.STATE / "pack.json").read_text())["state"] == "downloading"
    assert not list(up.STATE.glob(".*.tmp")), "no temporary file left behind"


def test_a_pack_install_that_dies_says_failed(up, monkeypatch):
    """A pack install that raises something unexpected leaves the row
    "failed", not frozen at its last share."""
    monkeypatch.setattr(up, "take_turn", lambda *a, **k: None)
    monkeypatch.setattr(up, "pack_install", lambda name: (_ for _ in ()).throw(RuntimeError("boom")))
    import sys
    monkeypatch.setattr(sys, "argv", ["gexis-update", "pack-install", "gexis-skins-1480x320"])
    with pytest.raises(RuntimeError):
        up.main()
    doc = json.loads((up.STATE / "pack.json").read_text())
    assert doc["state"] == "failed" and "unexpectedly" in doc["message"]


def test_the_update_s_stop_proves_it_is_the_panel_s(up, monkeypatch, tmp_path):
    """ADR-0170 made `park` the panel's; the update's stop went without the
    token, was refused, and the update went on with playback running."""
    monkeypatch.setattr(up, "PANEL_TOKEN", tmp_path / "panel-token")
    (tmp_path / "panel-token").write_text("this-boot\n")
    asked = []
    monkeypatch.setattr(up.urllib.request, "urlopen",
                        lambda req, timeout=0: asked.append(req) or io.BytesIO(b"{}"))
    up.stop_playback()
    assert [(r.full_url, r.get_header("X-gexis-panel")) for r in asked] == [
        (f"{up.CORE}/renderers/park?stop=all", "this-boot")]
