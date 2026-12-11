"""ADR-0111: one skin pack per screen size, built by packaging/skin-packs.

`assemble.py` decides what a skin is and which ones repeat; `describe.py`
writes what a pack says about itself. Both run in the package builder, and
are imported here from there, as `test_letterbox` imports the stage's script.
The rest are the policy the record sets: no pack in the image, none in the
release's Depends, every pack in the release."""
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
HERE = REPO / "packaging" / "skin-packs"
sys.path.insert(0, str(HERE))

import assemble  # noqa: E402
import describe  # noqa: E402

SIZES = ("1920x1080", "1280x400", "1480x320", "800x480", "1280x800")


def meter(name, bgr, extra=""):
    return f"[{name}]\nmeter.type = circular\nbgr.filename = {bgr}\nindicator.filename = n.png\n{extra}\n"


def write(folder: Path, files: dict[str, bytes | str]) -> None:
    for rel, data in files.items():
        path = folder / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode() if isinstance(data, str) else data)


def run(tmp_path, gelo5: dict, catalog: dict[str, tuple[list, dict]], size="800x480",
        stock: dict | None = None, removed: list[str] | None = None, overrides: list[str] | None = None,
        lifted: list[str] | None = None, equaliser: list[str] | None = None, marks: bool = False):
    """`gelo5`: {"<top>/<folder>/<file>": data}. `catalog`: name -> (units,
    files), the units as catalog/index.json has them; a name starting with
    another size is that size's pack. `stock`: peppy_screensaver's files."""
    g = tmp_path / "gelo5"
    write(g, gelo5)
    cat = tmp_path / "cat"
    templates = []
    for name, (units, files) in catalog.items():
        write(cat / name, files)
        w, h = (name.split("_")[0] if re.match(r"^\d+x\d+_", name) else size).split("x")
        templates.append({"name": name, "width": int(w), "height": int(h), "sha256": "0" * 64,
                          "units": units})
    (tmp_path / "index.json").write_text(json.dumps({"templates": templates}))
    out = tmp_path / "out" / size
    extra = ["--letterbox", str(REPO / "image/stage-gexis/05-peppy/files/letterbox.py")]
    if stock is not None:
        write(tmp_path / "stock", stock)
        extra += ["--stock", str(tmp_path / "stock")]
    if marks:
        extra += ["--marks", str(REPO / "design/marks"), "--spotify", str(REPO / "ui/src/assets/icon-spotify.png")]
    for flag, rows in (("--removed", removed), ("--overrides", overrides), ("--lifted", lifted),
                       ("--equaliser", equaliser)):
        if rows is not None:
            table = tmp_path / f"{flag[2:]}.tsv"
            table.write_text("# a comment\nheader\n" + "".join(f"{r}\n" for r in rows))
            extra += [flag, str(table)]
    rc = assemble.main([
        "--size", size, "--index", str(tmp_path / "index.json"), "--catalog", str(cat),
        "--gelo5", str(g), "--out", str(out), "--work", str(tmp_path / "work"),
        "--report", str(tmp_path / "report.json"), *extra,
    ])
    report = json.loads((tmp_path / "report.json").read_text()) if rc == 0 else None
    return rc, out, report


GELO = {
    "templates/800x480_Gelo5 00-99 Skin_1000/meters.txt": meter("01G5_A", "a.png") + meter("02G5_B", "b.png"),
    "templates/800x480_Gelo5 00-99 Skin_1000/a.png": b"A",
    "templates/800x480_Gelo5 00-99 Skin_1000/b.png": b"B",
    "templates/800x480_Gelo5 00-99 Skin_1000/n.png": b"N",
    "templates/800x480_Gelo5 01-20 Skin_1001/meters.txt": meter("01G5_A", "a.png"),
    "templates/800x480_Gelo5 01-20 Skin_1001/a.png": b"A",
    "templates/800x480_Gelo5 01-20 Skin_1001/n.png": b"N",
}


def unit(folder, install="templates", src=None):
    return {"kind": "meter", "install": install, "from": f"{src or folder}/", "folder": folder}


def test_gelo5s_split_folders_repeat_its_merged_one_and_go(tmp_path):
    rc, out, report = run(tmp_path, GELO, {})
    assert rc == 0
    assert (out / "gelo5/templates/800x480/meters.txt").is_file()
    assert not (out / "gelo5-1001").exists()
    assert report["skins"] == 2
    assert report["dropped_skins"] == [{"pack": "gelo5-1001", "skin": "01G5_A",
                                        "file": "templates/meters.txt", "same_as": "gelo5: 01G5_A"}]


def test_a_skin_is_its_values_and_its_pictures_not_its_name(tmp_path):
    """The catalog's copy under another name and folder is a repeat; one
    whose picture differs by a byte is a skin of its own, shipped, and its
    shared name reported."""
    rc, out, report = run(tmp_path, GELO, {
        "800x480_g5_copy": ([unit("800x480_g5_copy")], {
            "800x480_g5_copy/meters.txt": meter("Another name", "a_renamed.png"),
            "800x480_g5_copy/a_renamed.png": b"A", "800x480_g5_copy/n.png": b"N"}),
        "800x480_g5_revised": ([unit("800x480_g5_revised")], {
            "800x480_g5_revised/meters.txt": meter("02G5_B", "b.png"),
            "800x480_g5_revised/b.png": b"B2", "800x480_g5_revised/n.png": b"N"}),
    })
    assert rc == 0
    assert not (out / "800x480_g5_copy").exists()
    assert (out / "800x480_g5_revised/templates/800x480/b.png").read_bytes() == b"B2"
    assert {d["pack"] for d in report["dropped_packs"]} == {"gelo5-1001", "800x480_g5_copy"}
    assert report["renamed"] == [{"pack": "800x480_g5_revised", "file": "templates/meters.txt",
                                  "from": "02G5_B", "to": "02G5_B (g5 revised)"}]


def test_a_shared_name_keeps_both_skins_and_renames_the_later(tmp_path):
    """Decision 13. Gelo5 keeps its names; the catalog's copy is renamed
    after its pack, with a number when that is taken too, and only the
    section header changes - its spectrum link stays."""
    revised = {"meters.txt": meter("02G5_B", "b.png", "spectrum.name = S") + meter("02G5_B (g5 x)", "c.png"),
               "b.png": b"B2", "c.png": b"C", "n.png": b"N"}
    rc, out, report = run(tmp_path, GELO, {
        "800x480_g5_x": ([unit("800x480_g5_x")], {f"800x480_g5_x/{k}": v for k, v in revised.items()}),
    })
    assert rc == 0
    text = (out / "800x480_g5_x/templates/800x480/meters.txt").read_text()
    assert "[02G5_B (g5 x 2)]\nmeter.type = circular\nbgr.filename = b.png" in text
    assert "spectrum.name = S" in text and "[02G5_B (g5 x)]" in text
    assert [r["to"] for r in report["renamed"]] == ["02G5_B (g5 x 2)"]


def test_a_partly_repeated_pack_keeps_its_new_skins_and_loses_the_rest(tmp_path):
    rc, out, report = run(tmp_path, GELO, {
        "800x480_mixed": ([unit("800x480_mixed")], {
            "800x480_mixed/meters.txt": "# header\n" + meter("01G5_A", "a.png") + meter("New", "c.png"),
            "800x480_mixed/a.png": b"A", "800x480_mixed/c.png": b"C", "800x480_mixed/n.png": b"N"}),
    })
    assert rc == 0
    folder = out / "800x480_mixed/templates/800x480"
    text = (folder / "meters.txt").read_text()
    assert "[New]" in text and "[01G5_A]" not in text and text.startswith("# header\n")
    assert not (folder / "a.png").exists()          # only the repeat named it
    assert (folder / "n.png").is_file()             # the kept skin still names it
    assert [p for p in report["packs"] if p["dir"] == "800x480_mixed"][0]["skins"] == 1


def test_previews_and_debris_are_left_out_and_sub_folders_kept(tmp_path):
    rc, out, report = run(tmp_path, GELO, {
        "800x480_tape": ([unit("800x480_tape")], {
            "800x480_tape/meters.txt": meter("Tape", "t.png", "playstate.icon = icons/play.png,icons/stop.png"),
            "800x480_tape/t.png": b"T", "800x480_tape/n.png": b"N",
            "800x480_tape/icons/play.png": b"P", "800x480_tape/icons/stop.png": b"S",
            "800x480_tape/preview.png": b"screenshot", "800x480_tape/.DS_Store": b"x",
            "800x480_tape/rescale.py": "print()",
            "__MACOSX/800x480_tape/._meters.txt": b"x"}),
    })
    assert rc == 0
    folder = out / "800x480_tape/templates/800x480"
    assert (folder / "icons/play.png").read_bytes() == b"P"
    assert not list(out.rglob("preview.png")) and not list(out.rglob(".DS_Store")) and not list(out.rglob("*.py"))
    reasons = {d["file"]: d["reason"] for d in report["dropped_files"] if d["pack"] == "800x480_tape"}
    assert reasons["preview.png"].startswith("preview")
    assert reasons["__MACOSX/800x480_tape/._meters.txt"] == "macOS metadata"


SPEC_AND_MET = {
    "template/800x480_Gelo5 00-99 Skin_1000/meters.txt": meter("01G5_A", "a.png"),
    "template/800x480_Gelo5 00-99 Skin_1000/a.png": b"A",
    "template/800x480_Gelo5 00-99 Skin_1000/n.png": b"N",
    "template/800x480_Gelo5 Spec&Met_1020/meters.txt": meter("107G5_Marantz S+M", "Marantz_bgr.png",
                                                             "spectrum.name = Marantz"),
    "template/800x480_Gelo5 Spec&Met_1020/Marantz_bgr.png": b"the dials",
    "template/800x480_Gelo5 Spec&Met_1020/n.png": b"N",
    "template_spectrum/800x480_Gelo5 Spec&Met_1020/spectrum.txt": "[Marantz]\nbgr.filename = Marantz_bgr.png\n",
    "template_spectrum/800x480_Gelo5 Spec&Met_1020/Marantz_bgr.png": b"the blank panel",
}


def test_a_spec_and_met_set_keeps_its_meter_picture_apart_from_its_spectrum(tmp_path):
    """**Finding 050's cause.** gexis-skins copied a set's meter folder and
    its spectrum folder into one, and the spectrum's `Marantz_bgr.png`
    overwrote the meter's. Kept apart, as upstream ships them, each has its
    own."""
    rc, out, _ = run(tmp_path, SPEC_AND_MET, {})
    assert rc == 0
    sm = out / "gelo5-1020"
    assert (sm / "templates/800x480/Marantz_bgr.png").read_bytes() == b"the dials"
    assert (sm / "templates_spectrum/800x480/Marantz_bgr.png").read_bytes() == b"the blank panel"
    assert (sm / "templates_spectrum/800x480/spectrum.txt").is_file()


def test_a_meter_that_draws_a_spectrum_panel_fails_the_build(tmp_path, capsys):
    broken = dict(SPEC_AND_MET)
    broken["template/800x480_Gelo5 Spec&Met_1020/Marantz_bgr.png"] = b"the blank panel"
    rc, _, _ = run(tmp_path, broken, {})
    assert rc == 1
    assert "draws Marantz_bgr.png, the panel of spectrum Marantz" in capsys.readouterr().err


def test_the_stock_skins_are_a_pack_of_their_own(tmp_path):
    """Decision 14: peppy_screensaver's `<size>_custom_<n>` folders, meters
    and spectra apart, as gexis-skins has them."""
    rc, out, report = run(tmp_path, GELO, {}, stock={
        "templates/800x480_custom_10/meters.txt": meter("gold", "g.png", "spectrum.name = s.1"),
        "templates/800x480_custom_10/g.png": b"G", "templates/800x480_custom_10/n.png": b"N",
        "templates/1280x800_custom_4/meters.txt": meter("other size", "g.png"),
        "templates_spectrum/800x480_custom_10/spectrum.txt": "[s.1]\nbgr.filename = p.png\n",
        "templates_spectrum/800x480_custom_10/p.png": b"P",
    })
    assert rc == 0
    assert (out / "stock/templates/800x480/meters.txt").read_text().startswith("[gold]")
    assert (out / "stock/templates_spectrum/800x480/spectrum.txt").is_file()
    assert [p for p in report["packs"] if p["dir"] == "stock"] == [
        {"dir": "stock", "source": "foonerd/peppy_screensaver", "skins": 1}]
    assert report["skins"] == 3


def test_a_1280x720_pack_with_a_spectrum_is_letterboxed_into_1280x800(tmp_path):
    """Decision 15: each unit is letterboxed in its own folder - the meter
    moved by its origin, the spectrum by its position."""
    pytest.importorskip("PIL.Image")   # letterbox.py measures the pictures
    gelo = {k.replace("800x480", "1280x800").replace("_1000", "_400"): v for k, v in GELO.items()
            if "01-20" not in k}
    name = "1280x720_g5_sm"
    rc, out, report = run(tmp_path, gelo, {
        name: ([unit(name, src=f"{name}/templates/{name}"),
                {**unit(name, "templates_spectrum", src=f"{name}/templates_spectrum/{name}"), "kind": "spectrum"}], {
            f"{name}/templates/{name}/meters.txt": "[SM]\nmeter.type = circular\nmeter.x = 10\nmeter.y = 10\n"
                                                    "bgr.filename = d.png\nspectrum.name = S\n",
            f"{name}/templates/{name}/d.png": b"D",
            f"{name}/templates_spectrum/{name}/spectrum.txt": "[S]\nspectrum.x = 5\nspectrum.y = 300\n",
        }),
    }, size="1280x800")
    assert rc == 0
    pack = out / name
    assert "meter.y = 50" in (pack / "templates/1280x800/meters.txt").read_text()
    assert "spectrum.y = 340" in (pack / "templates_spectrum/1280x800/spectrum.txt").read_text()
    assert [p["letterboxed_from"] for p in report["packs"] if p["dir"] == name] == ["1280x720"]


def test_describe_writes_the_pack_and_the_credits(tmp_path):
    rc, out, report = run(tmp_path, GELO, {})
    assert rc == 0
    stage = tmp_path / "stage"
    report_path = tmp_path / "report.json"
    assert describe.main([str(report_path), str(HERE / "pins.json"), str(stage)]) == 0
    assert not (stage / "usr/share/gexis/plugins").exists(), "the switch is the plugin row"
    pack = json.loads((stage / "opt/gexis-peppy/packs/800x480/pack.json").read_text())
    assert pack["size"] == "800x480" and pack["skins"] == 2
    assert [s["licence"] for s in pack["sources"]] == ["GPL-3.0"]
    assert pack["sources"][0]["pin"] == "sha256:" + json.loads((HERE / "pins.json").read_text())["gelo5"]["sets"]["800x480"]["sha256"]
    doc = stage / "usr/share/doc/gexis-skins-800x480"
    assert "GPL-3.0" in (doc / "copyright").read_text()
    assert "gelo5-1001: 01G5_A  =  gelo5: 01G5_A" in (doc / "dropped.txt").read_text()
    assert "Renamed (0):" in (doc / "renamed.txt").read_text()


def test_pins_cover_the_five_sizes_and_nothing_else():
    pins = json.loads((HERE / "pins.json").read_text())
    assert set(pins["gelo5"]["sets"]) == set(SIZES)
    for entry in pins["gelo5"]["sets"].values():
        assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
        assert entry["file"].startswith("Gelo5_")
    # The 1280x800 set is the one gexis-skins always pinned (its build went
    # with ADR-0195; the sum is the one it held).
    assert pins["gelo5"]["sets"]["1280x800"]["sha256"] == (
        "3a0a99b1584915bc375bc6a2d137a22cbb29a45230ffb6e04a8ccb0bab466997")


def test_packaging_builds_every_pack_by_default():
    build = (REPO / "packaging/build.sh").read_text()
    line = re.search(r'^SKIN_PACKS="([^"]+)"', build, re.M).group(1).split()
    assert line == [f"skins-{s}" for s in SIZES]
    assert "$SKIN_PACKS" in re.search(r"^for pkg in \$\{\*:-([^}]+)\}", build, re.M).group(1)


def test_the_image_installs_no_skins():
    """ADR-0111 decision 9: the stage copies every package but the skins."""
    stage = (REPO / "image/stage-gexis/01-packages/00-run.sh").read_text()
    assert 'cp "${DEBS}"/*.deb' not in stage
    assert "gexis-skins_*|gexis-skins-*)" in stage
    verify = (REPO / "image/verify-image.sh").read_text()
    assert "/opt/gexis-peppy/skins /opt/gexis-peppy/packs" in verify


def test_the_release_does_not_depend_on_skins():
    """Decisions 9 and 10: nothing pulls a pack in, and a device that has
    gexis-skins keeps it. (gexis-player carried the screensaver's licence
    from it until ADR-0195, and still says it replaces gexis-skins.)"""
    player = (REPO / "packaging/player/build.sh").read_text()
    names = re.search(r"^for pkg in (.+?); do", player, re.M | re.S).group(1)
    assert "gexis-skins" not in names
    assert "Replaces: gexis-skins" in player


def test_the_release_carries_every_pack():
    release = (REPO / "packaging/release/build.sh").read_text()
    assert "for size in " + " ".join(SIZES) + "; do" in release
    assert "image_count + pack_count" in release


GELO_TWO = {k: v for k, v in GELO.items() if "01-20" not in k}


def test_a_reviewed_duplicate_is_left_out_with_what_only_it_named(tmp_path):
    """removed.tsv (George, 2026-10-02): the row's skin goes, and a picture
    only it named goes with it; the report names the copy kept."""
    rc, out, report = run(tmp_path, GELO_TWO, {}, removed=[
        "800x480\tgelo5\ttemplates\t02G5_B\ta\tgelo5: 01G5_A\trenders the same as the kept copy"])
    assert rc == 0
    folder = out / "gelo5/templates/800x480"
    assert "[02G5_B]" not in (folder / "meters.txt").read_text()
    assert not (folder / "b.png").exists() and (folder / "a.png").exists() and (folder / "n.png").exists()
    assert report["skins"] == 1
    assert report["reviewed"] == [{"pack": "gelo5", "skin": "02G5_B", "class": "a",
                                   "kept": "gelo5: 01G5_A", "reason": "renders the same as the kept copy"}]


def test_a_reviewed_row_that_matches_nothing_fails_the_build(tmp_path, capsys):
    rc, _, _ = run(tmp_path, GELO_TWO, {}, removed=[
        "800x480\tgelo5\ttemplates\tNo such skin\ta\tgelo5: 01G5_A\twhy"])
    assert rc == 1
    assert "no skin 'No such skin'" in capsys.readouterr().err


def test_an_override_changes_one_key_and_can_add_one(tmp_path):
    rc, out, report = run(tmp_path, GELO_TWO, {}, overrides=[
        "800x480\tgelo5\ttemplates\t01G5_A\tbgr.filename\ta.png\tb.png\ta typo",
        "800x480\tgelo5\ttemplates\t02G5_B\tplayinfo.artist.color\t-\t60,60,60\tfaint"])
    assert rc == 0
    sections = {n: assemble.options(l) for n, l in
                assemble.blocks((out / "gelo5/templates/800x480/meters.txt").read_text()) if n}
    assert sections["01G5_A"]["bgr.filename"] == "b.png"
    assert sections["02G5_B"]["playinfo.artist.color"] == "60,60,60"
    assert [f["key"] for f in report["fixed"]] == ["bgr.filename", "playinfo.artist.color"]


def test_a_centred_sample_rate_left_of_the_screen_is_moved_onto_it(tmp_path):
    """ADR-0195: Glass draws no line at a negative x, where the old engine
    centred it in the box; the box comes onto the screen about the same
    centre (189 here), as wide as the screen allows, never narrower than the
    line (the second skin's centre, 20, gives a box from 0)."""
    centred = "playinfo.center = True\nplayinfo.maxwidth = 778\nfont.size.light = 20\n"
    rc, out, report = run(tmp_path, {
        "templates/800x480_Gelo5 00-99 Skin_1000/meters.txt":
            meter("01G5_A", "a.png", centred + "playinfo.samplerate.pos = -200,750,light")
            + meter("02G5_B", "b.png", centred + "playinfo.samplerate.pos = -369,40"),
        "templates/800x480_Gelo5 00-99 Skin_1000/a.png": b"A",
        "templates/800x480_Gelo5 00-99 Skin_1000/b.png": b"B",
        "templates/800x480_Gelo5 00-99 Skin_1000/n.png": b"N",
    }, {})
    assert rc == 0
    sections = {n: assemble.options(l) for n, l in
                assemble.blocks((out / "gelo5/templates/800x480/meters.txt").read_text()) if n}
    assert sections["01G5_A"]["playinfo.samplerate.pos"] == "0,750,light"
    assert sections["01G5_A"]["playinfo.samplerate.maxwidth"] == "378"
    assert sections["02G5_B"]["playinfo.samplerate.pos"] == "0,40"
    assert sections["02G5_B"]["playinfo.samplerate.maxwidth"] == "170"
    assert [(f["skin"], f["key"]) for f in report["fixed"]] == [
        ("01G5_A", "playinfo.samplerate.pos"), ("01G5_A", "playinfo.samplerate.maxwidth"),
        ("02G5_B", "playinfo.samplerate.pos"), ("02G5_B", "playinfo.samplerate.maxwidth")]


def test_a_centred_sample_rate_gets_the_skins_box_as_peppymeter_drew_it(tmp_path):
    """ADR-0195 C15 as amended (George's photos, 2026-12-10): a centred line
    with no box of its own was centred in the skin's text box; Glass makes
    the box as wide as the line, and drew it over the clock. The skin's box
    becomes the line's (A), narrowed about its centre where it would run off
    the screen (B: centred at 400 + 389 = 789, 11 from the edge, so 22 wide
    - under the line's least, 170, which then ends at the screen's edge);
    a line with its own box, or in a skin that is not centred, is left
    alone (C, D)."""
    centred = "playinfo.center = True\nplayinfo.maxwidth = 778\nfont.size.light = 20\n"
    rc, out, report = run(tmp_path, {
        "templates/800x480_Gelo5 00-99 Skin_1000/meters.txt":
            meter("01G5_A", "a.png", centred + "playinfo.samplerate.pos = 0,400,light")
            + meter("02G5_B", "b.png", centred + "playinfo.samplerate.pos = 400,40")
            + meter("03G5_C", "c.png", centred + "playinfo.samplerate.pos = 170,50\nplayinfo.samplerate.maxwidth = 90")
            + meter("04G5_D", "d.png", "playinfo.maxwidth = 778\nplayinfo.samplerate.pos = 170,50"),
        **{f"templates/800x480_Gelo5 00-99 Skin_1000/{c}.png": c.encode() for c in "abcdn"},
    }, {})
    assert rc == 0
    sections = {n: assemble.options(l) for n, l in
                assemble.blocks((out / "gelo5/templates/800x480/meters.txt").read_text()) if n}
    assert (sections["01G5_A"]["playinfo.samplerate.pos"], sections["01G5_A"]["playinfo.samplerate.maxwidth"]) == ("0,400,light", "778")
    assert (sections["02G5_B"]["playinfo.samplerate.pos"], sections["02G5_B"]["playinfo.samplerate.maxwidth"]) == ("630,40", "170")
    assert sections["03G5_C"]["playinfo.samplerate.maxwidth"] == "90"
    assert "playinfo.samplerate.maxwidth" not in sections["04G5_D"]
    assert [(f["skin"], f["key"]) for f in report["fixed"]] == [
        ("01G5_A", "playinfo.samplerate.maxwidth"),
        ("02G5_B", "playinfo.samplerate.pos"), ("02G5_B", "playinfo.samplerate.maxwidth")]


def test_a_sample_rate_left_of_the_screen_not_centred_fails_the_build(tmp_path, capsys):
    rc, _, _ = run(tmp_path, {
        "templates/800x480_Gelo5 00-99 Skin_1000/meters.txt":
            meter("01G5_A", "a.png", "playinfo.maxwidth = 778\nplayinfo.samplerate.pos = -200,750"),
        "templates/800x480_Gelo5 00-99 Skin_1000/a.png": b"A",
        "templates/800x480_Gelo5 00-99 Skin_1000/n.png": b"N",
    }, {})
    assert rc == 1
    assert "is not centred in a box" in capsys.readouterr().err


def test_an_override_whose_old_value_moved_fails_the_build(tmp_path, capsys):
    rc, _, _ = run(tmp_path, GELO_TWO, {}, overrides=[
        "800x480\tgelo5\ttemplates\t01G5_A\tbgr.filename\tother.png\tb.png\ta typo"])
    assert rc == 1
    assert "is 'a.png', not 'other.png'" in capsys.readouterr().err


def test_a_pack_made_for_glass_keeps_glass_s_sample_rate(tmp_path):
    """ADR-0195 C15 as amended: only Gelo5's own sets were drawn for
    PeppyMeter's rule; a catalog pack's line on the screen is Glass's (the
    t1800 pack places it between its badge and its clock)."""
    centred = "playinfo.center = True\nplayinfo.maxwidth = 480\nfont.size.light = 20\n"
    rc, out, report = run(tmp_path, GELO_TWO, {
        "800x480_t1800": ([unit("800x480_t1800")], {
            "800x480_t1800/meters.txt": meter("tubes", "t.png", centred + "playinfo.samplerate.pos = 335,525,light"),
            "800x480_t1800/t.png": b"T", "800x480_t1800/n.png": b"N"}),
    })
    assert rc == 0
    tubes = assemble.options(next(l for n, l in assemble.blocks(
        (out / "800x480_t1800/templates/800x480/meters.txt").read_text()) if n == "tubes"))
    assert "playinfo.samplerate.maxwidth" not in tubes and not report["fixed"]


def _png(path, colour, size=(40, 20)):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGBA", size, colour).save(buf, format="PNG")
    return buf.getvalue()


def test_a_text_under_the_foreground_is_drawn_over_it_again(tmp_path):
    """ADR-0195 C19: inside the listed box the foreground's pixels move onto
    the background and leave the foreground clear, in the skin's own copies
    (another skin sharing the pictures keeps them); a foreground that is not
    the one listed fails the build."""
    import hashlib
    from PIL import Image
    folder = "templates/800x480_Gelo5 00-99 Skin_1000"
    fgr, bgr = _png(None, (200, 0, 0, 255)), _png(None, (0, 0, 200, 255))
    files = {f"{folder}/meters.txt": meter("01G5_A", "b.png", "fgr.filename = f.png\nmeter.x = 0\nmeter.y = 0")
             + meter("02G5_B", "b.png", "fgr.filename = f.png\nmeter.x = 0\nmeter.y = 0\nplayinfo.title.pos = 1,1"),
             f"{folder}/b.png": bgr, f"{folder}/f.png": fgr, f"{folder}/n.png": b"N"}
    digest = hashlib.sha256(fgr).hexdigest()[:16]
    rc, out, report = run(tmp_path, files, {}, lifted=[
        f"800x480\tgelo5\ttemplates\t01G5_A\t10,5,20,15\t{digest}\tthe title under a bezel"])
    assert rc == 0
    sections = {n: assemble.options(l) for n, l in
                assemble.blocks((out / "gelo5/templates/800x480/meters.txt").read_text()) if n}
    a = sections["01G5_A"]
    assert (a["bgr.filename"], a["fgr.filename"]) == ("b.01G5_A.lifted.png", "f.01G5_A.lifted.png")
    assert (sections["02G5_B"]["bgr.filename"], sections["02G5_B"]["fgr.filename"]) == ("b.png", "f.png")
    lifted_bgr = Image.open(out / "gelo5/templates/800x480" / a["bgr.filename"]).convert("RGBA")
    lifted_fgr = Image.open(out / "gelo5/templates/800x480" / a["fgr.filename"]).convert("RGBA")
    assert lifted_bgr.getpixel((15, 10)) == (200, 0, 0, 255) and lifted_bgr.getpixel((30, 10)) == (0, 0, 200, 255)
    assert lifted_fgr.getpixel((15, 10))[3] == 0 and lifted_fgr.getpixel((30, 10)) == (200, 0, 0, 255)
    assert [f["key"] for f in report["fixed"]] == ["bgr.filename", "fgr.filename"]
    rc, _, _ = run(tmp_path / "again", files, {}, lifted=[
        "800x480\tgelo5\ttemplates\t01G5_A\t10,5,20,15\t0000000000000000\tthe title under a bezel"])
    assert rc == 1


def _waveform(word: str) -> bytes:
    """A format picture of the kind C22 redraws: dots and bars mirrored about
    row 70, the bars' lower halves running into `word` (rows 100-150)."""
    import badges
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in (16, 32, 352, 368):
        d.rounded_rectangle([x, 66, x + 7, 74], radius=4, fill=(255, 255, 255, 255))
    for i, x in enumerate(range(60, 340, 16)):
        half = 12 + (i * 37) % 44
        d.rounded_rectangle([x, 70 - half, x + 7, 70 + half], radius=4, fill=(255, 255, 255, 255))
    d.text((200, 100), word, font=ImageFont.truetype(badges.bold(), 70), fill=(255, 255, 255, 255), anchor="mt")
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _word_only(word: str):
    import badges
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("L", (400, 200), 0)
    ImageDraw.Draw(im).text((200, 100), word, font=ImageFont.truetype(badges.bold(), 70), fill=255, anchor="mt")
    return im


def test_a_waveform_running_into_its_word_is_redrawn_above_it(tmp_path):
    """ADR-0195 C22: the listed set's waveform stands above its word, the
    word drawn again where it was; a FLAC picture that is not the one listed
    fails the build."""
    import hashlib
    import numpy as np
    from PIL import Image
    folder = "templates/800x480_Gelo5 00-99 Skin_1000"
    flac = _waveform("FLAC")
    files = {f"{folder}/meters.txt": meter("01G5_A", "a.png", "playinfo.type.pos = 0,0\n"
                                                             "playinfo.type.dimension = 200,100\nplayinfo.type.mode = icon"),
             f"{folder}/a.png": b"A", f"{folder}/n.png": b"N",
             f"{folder}/format-icons/flac.png": flac, f"{folder}/format-icons/mp3.png": _waveform("MP3")}
    digest = hashlib.sha256(flac).hexdigest()[:16]
    rc, out, report = run(tmp_path, files, {}, equaliser=[f"800x480\tgelo5\ttemplates\t{digest}\tinto the word"])
    assert rc == 0
    icons = out / "gelo5/templates/800x480/format-icons"
    for name, word in (("flac.png", "FLAC"), ("mp3.png", "MP3")):
        alpha = np.array(Image.open(icons / name).convert("RGBA"))[..., 3] > 110
        top = int(np.nonzero(np.array(_word_only(word)).any(axis=1))[0][0])
        # Nothing between the bars' foot and the word (its edge's row aside);
        # above it, the bars.
        assert not alpha[top - 7:top - 1].any() and alpha[:top - 8].any()
        # Below, the word alone, as drawn.
        drawn = np.array(_word_only(word))[top:] > 110
        mine = alpha[top:]
        assert (mine & drawn).sum() / (mine | drawn).sum() > 0.85
    assert [f["key"] for f in report["fixed"]] == ["format-icons"]
    rc, _, _ = run(tmp_path / "again", files, {}, equaliser=["800x480\tgelo5\ttemplates\t0000000000000000\tx"])
    assert rc == 1


def _alpha_box(path):
    import numpy as np
    from PIL import Image
    a = np.array(Image.open(path).convert("RGBA"))[..., 3] > 60
    ys, xs = np.nonzero(a)
    return xs.min(), ys.min(), xs.max(), ys.max()


def test_every_badge_gets_each_source_s_mark_centred_in_its_box(tmp_path):
    """ADR-0195 C23: one picture per source for each skin with a badge, the
    box's size, the mark centred in it and named for the skin; 1.3 times
    the badge's text size; the panel's light-theme colours on a light face
    (the skin's pictures under the badge, else a dark badge colour)."""
    import badges
    import numpy as np
    from PIL import Image
    folder = "templates/800x480_Gelo5 00-99 Skin_1000"
    files = {f"{folder}/meters.txt":
             meter("01G5_A", "a.png", "playinfo.type.pos = 10,10\nplayinfo.type.dimension = 80,40\n"
                                      "playinfo.type.color = 255,255,255\nfont.size.light = 20")
             + meter("02G5_B", "a.png", "playinfo.type.pos = 10,10\nplayinfo.type.dimension = 60,60\n"
                                        "playinfo.type.color = 0,0,0\nfont.size.light = 20")
             + meter("03G5_C", "a.png")
             + meter("04G5_D", "w.png", "playinfo.type.pos = 10,10\nplayinfo.type.dimension = 60,60\n"
                                        "playinfo.type.color = 255,255,255\nmeter.x = 0\nmeter.y = 0"),
             f"{folder}/a.png": b"A", f"{folder}/n.png": b"N", f"{folder}/w.png": _png(None, (240, 240, 240, 255), (100, 100))}
    rc, out, report = run(tmp_path, files, {}, marks=True)
    assert rc == 0 and report["marks"] == 15
    icons = out / "gelo5/templates/800x480/format-icons"
    assert sorted(p.name for p in icons.iterdir()) == sorted(
        badges.mark_name(s, n) for s in badges.SOURCES for n in ("01G5_A", "02G5_B", "04G5_D"))
    spotify = icons / badges.mark_name("spotify", "01G5_A")
    assert Image.open(spotify).size == (80, 40)
    x0, y0, x1, y1 = _alpha_box(spotify)
    # The text size: 20, held to 45 % of the 40-pixel box (18); the mark 1.3 times it.
    assert abs((x0 + x1) / 2 - 39.5) <= 0.5 and abs((y0 + y1) / 2 - 19.5) <= 0.5
    assert abs((x1 - x0 + 1) - 23.4) <= 1.5
    def ink(source, skin):
        rgba = np.array(Image.open(icons / badges.mark_name(source, skin)).convert("RGBA"))
        got = np.median(rgba[rgba[..., 3] > 200][:, :3], axis=0)
        return lambda want: bool(np.abs(got - np.array(want)).max() <= 6)
    assert ink("bluetooth", "01G5_A")((0x9f, 0xb4, 0xe8))
    assert ink("bluetooth", "02G5_B")((0x2f, 0x55, 0x78))
    assert ink("roon", "02G5_B")((0, 0, 0))
    # The face is judged from the skin's own pictures under the badge where
    # it has them: a light background, whatever the badge's colour.
    assert ink("bluetooth", "04G5_D")((0x2f, 0x55, 0x78))


def test_format_pictures_no_skin_asked_for_go_and_a_set_sizes_the_mark(tmp_path):
    """ADR-0195 C23: every skin now draws pictures, so a folder's format
    pictures that none of its skins asked for, never shown, are left out;
    where a skin asked, its set stays and the mark stands 70 % as high as
    the set's pictures do in its box."""
    import badges
    folder = "templates/800x480_Gelo5 00-99 Skin_1000"
    other = "templates/800x480_Gelo5 Spec&Met_1001"
    box = "playinfo.type.pos = 0,0\nplayinfo.type.dimension = 200,200\n"
    files = {f"{folder}/meters.txt": meter("01G5_A", "a.png", box),
             f"{folder}/a.png": b"A", f"{folder}/n.png": b"N", f"{folder}/format-icons/flac.png": _png(None, (9, 9, 9, 255), (400, 200)),
             f"{other}/meters.txt": meter("02G5_B", "b.png", box + "playinfo.type.mode = icon"),
             f"{other}/b.png": b"B", f"{other}/n.png": b"N", f"{other}/format-icons/flac.png": _png(None, (9, 9, 9, 255), (400, 200))}
    rc, out, report = run(tmp_path, files, {}, marks=True)
    assert rc == 0
    gone = [f["file"] for f in report["dropped_files"] if "C23" in f["reason"]]
    assert gone == ["templates/800x480/format-icons/flac.png"]
    assert not (out / "gelo5/templates/800x480/format-icons/flac.png").exists()
    kept = out / "gelo5-1001/templates/800x480/format-icons"
    assert (kept / "flac.png").exists()
    x0, y0, x1, y1 = _alpha_box(kept / badges.mark_name("spotify", "02G5_B"))
    # The set's 400x200 pictures stand 100 high in the 200x200 box.
    assert abs((y1 - y0 + 1) - 70) <= 1.5


def test_the_tables_name_skins_of_the_five_sizes_only():
    for name, width in (("removed.tsv", 7), ("overrides.tsv", 8), ("lifted.tsv", 7), ("equaliser.tsv", 5)):
        lines = [l for l in (HERE / name).read_text().splitlines() if l and not l.startswith("#")]
        assert lines[0].split("\t")[0] == "size"
        for line in lines[1:]:
            cells = line.split("\t")
            assert len(cells) == width and cells[0] in SIZES, line


def test_a_display_name_is_brand_model_variant():
    import names
    overrides = names.load_overrides(HERE / "names.tsv")
    cases = {
        ("gelo5-420", "113G5_Old Spectrum S+M"): "Old Spectrum · S+M",
        ("1280x720_g5_710_Turntables", "144G5_01_Naim Turntable"): "Naim · Turntable · art on label",
        ("1280x720_g5_710_Turntables", "144G5_02_Naim Turntable"): "Naim · Turntable · art as record",
        ("1280x720_g5_710_Turntables", "144G5_03_Naim Turntable"): "Naim · Turntable · art beside",
        ("1280x800_t1800_pack7", "t1800_Fisher"): "Fisher",
        ("1280x800_naim_set", "Naim_Set"): "Naim · Set",
        ("1280x800_esoteric-grandioso-t1", "esoteric-grandioso-t1"): "Esoteric · Grandioso T1",
        ("stock", "orange"): "Volumio · Orange",
        ("stock", "black-white-spectrum"): "Volumio · Black & White · spectrum",
        ("gelo5", "42G5_Pioneer PLX-500"): "Pioneer · PLX-500",
        ("gelo5", "33G5_SonyK770 cassette"): "Sony · K770 Cassette",
        ("gelo5", "81G5_Weston ONLY meters"): "Weston · meters only",
        ("1920x1080_g5_FanartTape", "405G5_Otari Reel"): "Otari · Reel · fanart",
        ("1280x720_g5_FanarTurntable", "350G5_Denon DP62 Fanart"): "Denon · DP62 · fanart",
        ("gelo5", "11G5_Advanced X220"): "Advance · X220",
        ("800x480_dan_dagostino_mlife", "dan_dagostino_mlife (dan dagostino mlife)"): "Dan D'Agostino · M Life",
    }
    for (folder, name), want in cases.items():
        assert names.label(name, folder, overrides)[0] == want, name


def test_names_are_written_unique_and_twins_take_ii(tmp_path):
    import json
    import names
    root = tmp_path / "800x480"
    for folder, text in (("gelo5", "[12G5_Naim]\n[13G5_Naim 2]\n"), ("800x480_x", "[Naim]\n[Naim2]\n")):
        d = root / folder / "templates" / "800x480"
        d.mkdir(parents=True)
        (d / "meters.txt").write_text(text)
    assert names.main([str(root), "800x480"]) == 0
    got = json.loads((root / "names.json").read_text())["names"]
    assert got["gelo5/12G5_Naim"] == "Naim" and got["800x480_x/Naim"] == "Naim II"
    assert got["gelo5/13G5_Naim 2"] == "Naim · 2" and got["800x480_x/Naim2"] == "Naim · 2 II"
    assert len(set(got.values())) == len(got)
