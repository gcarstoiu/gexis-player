#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Assemble one size's skin pack from verified, extracted archives (ADR-0111).

    assemble.py --size 800x480 --index index.json --catalog <dir> --gelo5 <dir>
                --out <root>/opt/gexis-peppy/packs/800x480 --report report.json
                --work <scratch> [--letterbox letterbox.py]

`<catalog>/<name>/` holds each catalog zip of the size extracted as it is;
`<gelo5>/` holds Gelo5's set for the size. Nothing here fetches or verifies a
download: build.sh has done that against the pins before this runs.

**What a skin is.** A PeppyMeter skin is one section of a `meters.txt` - the
picker offers section names, never folders - so a folder is not the unit:
Gelo5's `00-99` folder holds the same skins as its `01-20`...`81-99` folders,
and a catalog `g5_*` pack holds twenty of them under the same names. A skin's
identity is therefore **its section's keys and values, with every value that
names a file in its folder replaced by that file's SHA256**, plus, when it names
a spectrum (`spectrum.name`), that spectrum section taken the same way. The
section's own name is not part of it: two names for byte-identical pictures
and numbers are one skin shown twice. Two skins with the same identity are
shipped once - the first met, in this order: Gelo5's merged folders, Gelo5's
split folders, peppy_screensaver's stock skins (1280x800 only), then the
catalog by name, the letterboxed 1280x720 packs last - and the rest are
listed in the report with the skin they repeat.

**Two different skins under one name both ship** (ADR-0111 decision 13): the
later is renamed `<name> (<pack>)`, since the visualiser chooses by name.

**The layout is the one the visualiser already reads**, under a root of its own
per size so several sizes never collide (`gexis-peppy-driver.py`'s
`load_corpus` and `spectrum_base`):

    <out>/<pack>/templates/<W>x<H>/meters.txt (+ the pictures it names)
    <out>/<pack>/templates_spectrum/<W>x<H>/meters.txt, spectrum.txt (+ pictures)
    <out>/pack.json

Dropped as not part of any skin (ADR-0111 decision 8, and the archives'
packaging debris): every `preview.png`, macOS metadata (`__MACOSX/`, `._*`,
`.DS_Store`), `.py` helper scripts, and files outside a skin folder. Each is
named in the report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SECTION = re.compile(r"^\s*\[(?P<name>.+?)\]\s*$")
SAFE = re.compile(r"[^A-Za-z0-9._+-]")
GELO5_FOLDER = re.compile(r"^(?P<size>\d+x\d+)_Gelo5 (?P<what>.+)_(?P<id>\d+)$")
TEMPLATES = ("templates", "templates_spectrum")


class PackError(Exception):
    pass


_SHA256: dict[Path, str] = {}


def sha256(path: Path) -> str:
    """Each file is hashed once: a skin names the same background as its
    neighbours, and the 1920x1080 pack is most of a gigabyte."""
    if path not in _SHA256:
        _SHA256[path] = hashlib.sha256(path.read_bytes()).hexdigest()
    return _SHA256[path]


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="surrogateescape")


def blocks(text: str) -> list[tuple[str | None, list[str]]]:
    """The file as (section name, lines) blocks, the preamble's name None.
    Lines keep their endings, so joining the blocks is the file again."""
    out: list[tuple[str | None, list[str]]] = [(None, [])]
    for line in text.splitlines(keepends=True):
        head = SECTION.match(line.rstrip("\r\n"))
        if head:
            out.append((head.group("name"), [line]))
        else:
            out[-1][1].append(line)
    return out


def options(lines: list[str]) -> dict[str, str]:
    """A section's keys, the last of a repeated key winning, as configparser
    (strict=False) has it."""
    found: dict[str, str] = {}
    for line in lines[1:]:
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")) or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        found[key.strip()] = value.strip()
    return found


def in_folder(token: str, directory: Path) -> bool:
    """A value that names a file of the skin: a plain name, or a path inside
    the folder (`icons/Akai_play.png`), never one that leaves it."""
    return bool(token) and ".." not in token.split("/") and not token.startswith("/") \
        and (directory / token).is_file()


def named_files(values: dict[str, str], directory: Path) -> set[str]:
    """The files in `directory` that a section's values name - a value may
    list several (`cdart.png,Vinyl_CD.png`)."""
    names = set()
    for value in values.values():
        for token in value.split(","):
            if in_folder(token.strip(), directory):
                names.add(token.strip())
    return names


def identity(values: dict[str, str], directory: Path) -> list:
    out = []
    for key in sorted(values):
        tokens = []
        for token in values[key].split(","):
            t = token.strip()
            tokens.append("sha256:" + sha256(directory / t) if in_folder(t, directory) else t)
        out.append([key, tokens])
    return out


def debris(path: Path) -> str | None:
    """Why a file is not part of any skin, or None if it may be."""
    parts = path.parts
    if "__MACOSX" in parts or path.name.startswith("._") or path.name == ".DS_Store":
        return "macOS metadata"
    if path.name.lower() == "preview.png":
        return "preview (ADR-0111 decision 8)"
    if path.suffix.lower() == ".py":
        return "helper script, not read by the visualiser"
    return None


def copy_unit(source: Path, target: Path, dropped: list[dict], label: str) -> None:
    """A skin folder's files into `target`, sub-folders kept (the animated
    packs' `icons/`), debris left behind and named."""
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(source)
        why = debris(rel)
        if why:
            dropped.append({"pack": label, "file": str(rel), "reason": why})
            continue
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target / rel)


class Assembly:
    def __init__(self, size: str, out: Path, work: Path):
        self.size = size
        self.out = out
        self.staging = work / "staging"
        self.seen: dict[str, tuple[str, str]] = {}   # identity -> (pack, section)
        self.packs: list[dict] = []
        self.dropped_skins: list[dict] = []
        self.dropped_files: list[dict] = []
        self.dropped_packs: list[dict] = []

    # -- dedup ---------------------------------------------------------------
    def spectrum_sections(self, pack_dir: Path) -> tuple[Path, dict[str, dict[str, str]]]:
        directory = pack_dir / "templates_spectrum" / self.size
        path = directory / "spectrum.txt"
        if not path.is_file():
            return directory, {}
        return directory, {name: options(lines) for name, lines in blocks(read_text(path)) if name}

    def admit(self, name: str, pack_dir: Path, source: dict) -> None:
        """Keep a staged pack's new skins, drop its repeats; drop the pack
        when nothing of it is new."""
        spec_dir, spectra = self.spectrum_sections(pack_dir)
        kept_total = 0
        plans = []
        for templates in TEMPLATES:
            directory = pack_dir / templates / self.size
            meters = directory / "meters.txt"
            if not meters.is_file():
                continue
            parsed = blocks(read_text(meters))
            keep, drop = [], []
            for section, lines in parsed:
                if section is None:
                    continue
                values = options(lines)
                ident = identity(values, directory)
                linked = values.get("spectrum.name")
                if linked and linked in spectra:
                    ident.append(["@spectrum", identity(spectra[linked], spec_dir)])
                key = hashlib.sha256(json.dumps(ident).encode("utf-8", "surrogateescape")).hexdigest()
                if key in self.seen:
                    drop.append((section, lines, self.seen[key]))
                else:
                    self.seen[key] = (name, section)
                    keep.append((section, lines))
            plans.append((directory, meters, parsed, keep, drop))
            kept_total += len(keep)

        for directory, meters, parsed, keep, drop in plans:
            for section, _lines, same in drop:
                self.dropped_skins.append({
                    "pack": name, "skin": section, "file": f"{directory.parent.name}/meters.txt",
                    "same_as": f"{same[0]}: {same[1]}",
                })
        if kept_total == 0:
            shutil.rmtree(pack_dir)
            self.dropped_packs.append({"pack": name, "source": source["name"],
                                       "reason": "every skin repeats one already in the pack"})
            return

        for directory, meters, parsed, keep, drop in plans:
            if not drop:
                continue
            dropped_names = {section for section, _l, _s in drop}
            orphan = set()
            for section, lines in parsed:
                if section in dropped_names:
                    orphan |= named_files(options(lines), directory)
            if keep:
                text = "".join("".join(lines) for section, lines in parsed if section not in dropped_names)
                meters.write_bytes(text.encode("utf-8", errors="surrogateescape"))
            else:
                meters.unlink()   # this folder repeats; the pack's other one does not
            # A picture only a dropped skin named goes with it.
            for f in sorted(orphan - self.referenced(directory)):
                (directory / f).unlink()

        target = self.out / name
        if target.exists():
            raise PackError(f"two packs would be {name}")
        shutil.move(str(pack_dir), str(target))
        self.packs.append({"dir": name, "source": source["name"], **source.get("extra", {}),
                           "skins": kept_total})

    def referenced(self, directory: Path) -> set[str]:
        names: set[str] = set()
        for txt in ("meters.txt", "spectrum.txt"):
            path = directory / txt
            if path.is_file():
                for section, lines in blocks(read_text(path)):
                    if section:
                        names |= named_files(options(lines), directory)
        return names

    def stage(self, name: str) -> Path:
        """A pack is staged apart and moved into place only once something of
        it is kept: `1280x400_rose rs150` and `1280x400_rose_rs150` are one
        name on disk, and the second is a repeat."""
        pack_dir = self.staging / str(len(self.packs) + len(self.dropped_packs))
        if pack_dir.exists():
            shutil.rmtree(pack_dir)
        return pack_dir


def gelo5_folders(root: Path, size: str) -> list[tuple[str, str, dict[str, Path]]]:
    """Gelo5's skin folders as (id, what, {templates|templates_spectrum:
    folder}), the merged `00-99` first, then by id. A Spec&Met set is one id
    in both of the archive's top folders: its meters in one, its spectrum in
    the other."""
    found: dict[str, tuple[str, dict[str, Path]]] = {}
    for top in sorted(p for p in root.iterdir() if p.is_dir()):
        if top.name in ("template", "templates"):
            kind = "templates"
        elif top.name in ("template_spectrum", "templates_spectrum"):
            kind = "templates_spectrum"
        else:
            raise PackError(f"Gelo5 {size}: unexpected top folder {top.name!r}")
        for folder in sorted(p for p in top.iterdir() if p.is_dir()):
            m = GELO5_FOLDER.match(folder.name)
            if not m or m.group("size") != size:
                raise PackError(f"Gelo5 folder {folder.name!r} is not one this build knows")
            found.setdefault(m.group("id"), (m.group("what"), {}))[1][kind] = folder
    merged = [i for i, (what, _f) in found.items() if what.startswith("00-99")]
    if len(merged) != 1:
        raise PackError(f"Gelo5 {size}: expected one 00-99 folder, found {merged}")
    order = merged + sorted(i for i in found if i not in merged)
    return [(i, found[i][0], found[i][1]) for i in order]


def assemble(args) -> dict:
    size = args.size
    out: Path = args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    work = args.work
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    a = Assembly(size, out, work)

    # -- Gelo5 -------------------------------------------------------------
    gelo = {"name": "Gelo5", "extra": {}}
    for top in sorted(args.gelo5.iterdir()):
        for loose in sorted(p for p in top.iterdir() if p.is_file()) if top.is_dir() else [top]:
            a.dropped_files.append({"pack": "Gelo5", "file": str(loose.relative_to(args.gelo5)),
                                    "reason": "outside any skin folder"})
    # **Upstream's own layout, not gexis-skins'.** A Spec&Met set's meters
    # stay in `templates/` and its spectrum in `templates_spectrum/`, as the
    # archive and the catalog have them. gexis-skins copied both into one
    # folder, and the spectrum's `<Name>_bgr.png` overwrote the meter's file
    # of the same name - which is what Finding 050 saw at 1280x800 (two
    # files; 3 to 14 per size elsewhere). Kept apart, nothing is overwritten
    # and nothing needs correcting; `check_backgrounds` holds that.
    #
    # The merged `00-99` folder is `gelo5`; every other folder is
    # `gelo5-<id>`, the split ones expected to go as repeats of `00-99`.
    for n, (ident, _what, kinds) in enumerate(gelo5_folders(args.gelo5, size)):
        name = "gelo5" if n == 0 else f"gelo5-{ident}"
        pack_dir = a.stage(name)
        for kind, folder in sorted(kinds.items()):
            copy_unit(folder, pack_dir / kind / size, a.dropped_files, name)
        a.admit(name, pack_dir, gelo)

    # -- peppy_screensaver's stock skins (decision 14) ---------------------
    # Its `templates*/<W>x<H>_custom_<n>/` folders, as gexis-skins installs
    # them at 1280x800: meters in one, spectra in the other.
    if args.stock is not None:
        stock = {"name": "foonerd/peppy_screensaver", "extra": {}}
        pack_dir = a.stage("stock")
        found = False
        for kind in TEMPLATES:
            folders = sorted((args.stock / kind).glob(f"{size}_custom_*"))
            if len(folders) > 1:
                raise PackError(f"peppy_screensaver has {len(folders)} {kind} folders for {size}")
            for folder in folders:
                copy_unit(folder, pack_dir / kind / size, a.dropped_files, "stock")
                found = True
        if not found:
            raise PackError(f"peppy_screensaver has no {size} folder")
        a.admit("stock", pack_dir, stock)

    # -- the catalog ---------------------------------------------------------
    index = json.loads(Path(args.index).read_text())
    wanted = {size}
    if size == "1280x800":
        wanted.add("1280x720")   # letterboxed, as gexis-skins does (ADR-0096)
    # The screen's own size first, then the letterboxed: a skin drawn for
    # the screen keeps its name over one moved onto it.
    entries = sorted((t for t in index["templates"] if f"{t['width']}x{t['height']}" in wanted),
                     key=lambda t: (f"{t['width']}x{t['height']}" != size, t["name"]))
    for t in entries:
        tsize = f"{t['width']}x{t['height']}"
        src = args.catalog / t["name"]
        if not src.is_dir():
            raise PackError(f"{t['name']} was not extracted to {src}")
        name = SAFE.sub("_", t["name"])
        source = {"name": "foonerd/peppy_templates",
                  "extra": {"catalog": t["name"], "zip_sha256": t["sha256"]}}
        if tsize != size:
            source["extra"]["letterboxed_from"] = tsize
        units = t["units"]
        pack_dir = a.stage(name)
        for u in units:
            unit_src = src / u["from"] if u["from"] else src
            if not unit_src.is_dir():
                raise PackError(f"{t['name']}: unit {u['from']!r} is not in the zip")
            if u["install"] not in TEMPLATES:
                raise PackError(f"{t['name']}: unit installs to {u['install']!r}")
            if tsize == size:
                copy_unit(unit_src, pack_dir / u["install"] / size, a.dropped_files, name)
                continue
            staged = work / name / u["install"]
            copy_unit(unit_src, staged, a.dropped_files, name)
            result = subprocess.run(
                [sys.executable, str(args.letterbox), str(staged), str(pack_dir / u["install"] / size),
                 "--from", tsize, "--to", size],
                capture_output=True, text=True,
            )
            if result.returncode != 0:
                shutil.rmtree(pack_dir, ignore_errors=True)
                a.dropped_packs.append({"pack": name, "source": source["name"],
                                        "reason": "letterbox refused: " + result.stderr.strip().split(": ", 2)[-1]})
                break
        else:
            a.admit(name, pack_dir, source)
        # Anything zipped beside the units (a preview, macOS metadata) is
        # named, so the report accounts for every file of every archive.
        unit_roots = {(src / u["from"]).resolve() if u["from"] else src.resolve() for u in units}
        for path in sorted(p for p in src.rglob("*") if p.is_file()):
            if not any(r == path.resolve() or r in path.resolve().parents for r in unit_roots):
                a.dropped_files.append({"pack": name, "file": str(path.relative_to(src)),
                                        "reason": debris(path.relative_to(src)) or "outside the install units"})

    # -- reviewed: duplicates left out, keys corrected ----------------------
    reviewed = apply_removals(a, args.removed) if args.removed else []
    fixed = apply_overrides(a, args.overrides) if args.overrides else []
    fixed += place_sample_rates(a)
    fixed += apply_lifts(a, args.lifted) if args.lifted else []
    fixed += apply_equaliser(a, args.equaliser) if args.equaliser else []

    # -- Finding 050, held ------------------------------------------------
    check_backgrounds(a)
    renamed = rename_clashes(a)
    left = clashes(a)
    if left:
        raise PackError(f"names still shared after renaming: {left[:5]}")
    # After the renames: each skin's marks carry its final name.
    marks = draw_marks(a, args.marks, args.spotify) if args.marks else 0

    report = {
        "size": size,
        "skins": sum(p["skins"] for p in a.packs),
        "packs": a.packs,
        "dropped_packs": a.dropped_packs,
        "dropped_skins": a.dropped_skins,
        "reviewed": reviewed,
        "fixed": fixed,
        "dropped_files": a.dropped_files,
        "renamed": renamed,
        "marks": marks,
    }
    return report


def check_backgrounds(a: Assembly) -> None:
    """**A circular meter may not draw a spectrum's panel** (Finding 050):
    asked of the pictures, not the names. meter-background-check.awk
    compares file names across a whole pack, which held while a pack was one
    folder; with meters and spectra in folders of their own, a meter's
    `Marantz_bgr.png` and the spectrum's are different files, and only their
    bytes say whether the dial is under a blank panel."""
    failures = []
    for pack in sorted(p for p in a.out.iterdir() if p.is_dir()):
        panels: dict[str, str] = {}
        for spectrum in sorted(pack.rglob("spectrum.txt")):
            for section, lines in blocks(read_text(spectrum)):
                bgr = options(lines).get("bgr.filename", "") if section else ""
                if bgr and (spectrum.parent / bgr).is_file():
                    panels[sha256(spectrum.parent / bgr)] = f"{section} ({bgr})"
        for meters in sorted(pack.rglob("meters.txt")):
            for section, lines in blocks(read_text(meters)):
                values = options(lines) if section else {}
                bgr = values.get("bgr.filename", "")
                if values.get("meter.type") != "circular" or not bgr:
                    continue
                path = meters.parent / bgr
                if path.is_file() and sha256(path) in panels:
                    failures.append(f"{meters.relative_to(a.out)} [{section}] draws {bgr}, "
                                    f"the panel of spectrum {panels[sha256(path)]}")
    if failures:
        raise PackError("a meter draws a spectrum panel (Finding 050):\n  " + "\n  ".join(failures))


def label(pack: dict) -> str:
    """A pack's short name for a renamed skin: the catalog's name without
    its size or a trailing `_meters` (`1280x800_g5_420_meters` -> `g5 420`),
    `Gelo5 <id>` or `stock`."""
    name = pack.get("catalog") or pack["dir"]
    if pack["source"] == "Gelo5":
        return "Gelo5 " + name.removeprefix("gelo5-") if name != "gelo5" else "Gelo5"
    name = re.sub(r"^\d+x\d+_", "", name)
    name = re.sub(r"_meters$", "", name)
    return name.replace("_", " ").strip() or pack["dir"]


def table_rows(path: Path, size: str, width: int) -> list[list[str]]:
    rows = []
    lines = [l for l in read_text(path).splitlines() if l.strip() and not l.startswith("#")]
    for line in lines[1:]:   # the header
        cells = line.split("\t")
        if len(cells) != width:
            raise PackError(f"{path.name}: {width} columns wanted: {line!r}")
        if cells[0] == size:
            rows.append(cells)
    return rows


def remove_sections(meters: Path, names: set[str]) -> None:
    """Take whole sections out of a meters.txt, and every file only they
    named."""
    directory = meters.parent
    parsed = blocks(read_text(meters))
    orphan = set()
    for section, lines in parsed:
        if section in names:
            orphan |= named_files(options(lines), directory)
    keep = [(s, l) for s, l in parsed if s not in names]
    if any(s for s, _l in keep):
        meters.write_bytes("".join("".join(l) for _s, l in keep).encode("utf-8", "surrogateescape"))
    else:
        meters.unlink()
    referenced = set()
    for txt in ("meters.txt", "spectrum.txt"):
        if (directory / txt).is_file():
            for section, lines in blocks(read_text(directory / txt)):
                if section:
                    referenced |= named_files(options(lines), directory)
    for f in sorted(orphan - referenced):
        (directory / f).unlink()


def apply_removals(a: Assembly, table: Path) -> list[dict]:
    """**Duplicates left out after review** (ADR-0111, George 2026-10-02):
    a skin that another copy draws as well or better - identical renders,
    a letterboxed copy of a native one, Gelo5's skin and the catalog's
    revision of it - each row naming the copy kept. A row that matches
    nothing fails the build: a moved pin must not bring a duplicate back."""
    by_file: dict[Path, set[str]] = {}
    out = []
    for size, folder, kind, skin, cls, kept, reason in table_rows(table, a.size, 7):
        meters = a.out / folder / kind / a.size / "meters.txt"
        names = {n for n, _l in blocks(read_text(meters)) if n} if meters.is_file() else set()
        if skin not in names:
            raise PackError(f"removed.tsv: {folder}/{kind}: no skin {skin!r}")
        by_file.setdefault(meters, set()).add(skin)
        out.append({"pack": folder, "skin": skin, "class": cls, "kept": kept, "reason": reason})
    for meters, names in sorted(by_file.items()):
        remove_sections(meters, names)
    for pack in list(a.packs):
        root = a.out / pack["dir"]
        count = 0
        for kind in TEMPLATES:
            meters = root / kind / a.size / "meters.txt"
            if meters.is_file():
                count += sum(1 for n, _l in blocks(read_text(meters)) if n)
        if count == 0:
            shutil.rmtree(root)
            a.packs.remove(pack)
            a.dropped_packs.append({"pack": pack["dir"], "source": pack["source"],
                                    "reason": "every skin left out after review (removed.tsv)"})
        else:
            pack["skins"] = count
    return out


def apply_overrides(a: Assembly, table: Path) -> list[dict]:
    """**Per-skin corrections** (ADR-0111, George 2026-10-02): one key of
    one section, from the value upstream ships to ours, each with its
    reason. The old value must be what the pack holds, or the build fails -
    an upstream change is to be looked at, not overwritten."""
    out = []
    for size, folder, kind, skin, key, old, new, reason in table_rows(table, a.size, 8):
        meters = a.out / folder / kind / a.size / "meters.txt"
        if not meters.is_file():
            raise PackError(f"overrides.tsv: no {folder}/{kind}/meters.txt")
        parsed = blocks(read_text(meters))
        hits = 0
        for name, lines in parsed:
            if name != skin:
                continue
            if old == "-":
                # A key the skin does not have: added after its last setting.
                if key in options(lines):
                    raise PackError(f"overrides.tsv: {folder} [{skin}] already has {key}")
                last = max(i for i, l in enumerate(lines) if "=" in l and not l.lstrip().startswith(("#", ";")))
                ending = "\r\n" if lines[0].endswith("\r\n") else "\n"
                if not lines[last].endswith("\n"):
                    lines[last] += ending
                lines.insert(last + 1, f"{key} = {new}{ending}")
                hits += 1
                continue
            for i, line in enumerate(lines):
                m = re.match(r"^(\s*)([^=#;\[]+?)(\s*=\s*)(.*?)(\s*)$", line.rstrip("\r\n"))
                if m and m.group(2) == key:
                    if m.group(4) != old:
                        raise PackError(f"overrides.tsv: {folder} [{skin}] {key} is {m.group(4)!r}, not {old!r}")
                    ending = line[len(line.rstrip("\r\n")):]
                    lines[i] = f"{m.group(1)}{key}{m.group(3)}{new}{ending}"
                    hits += 1
        if hits != 1:
            raise PackError(f"overrides.tsv: {folder} [{skin}] {key} matched {hits} lines")
        meters.write_bytes("".join("".join(l) for _n, l in parsed).encode("utf-8", "surrogateescape"))
        out.append({"pack": folder, "skin": skin, "key": key, "from": old, "to": new, "reason": reason})
    return out


#: A sample-rate line wider than its box is cut, not scrolled: a moved box is
#: never narrower than this many times its font size ("352.8 kHz 24 bit").
SAMPLE_LINE_EMS = 8.5


def place_sample_rates(a: Assembly) -> list[dict]:
    """**The sample-rate line where PeppyMeter put it** (ADR-0195 C15, as
    amended 2026-12-10 on George's photos). In a centred skin whose line has
    no box of its own, PeppyMeter and the old engine centred it in the
    skin's text box, `playinfo.maxwidth`, starting at the line's position:
    Gelo5's `113G5_Old Spectrum S+M` puts it at x 170 in a 1250 box, so in
    the right-hand window at x 795. Glass makes the box only as wide as the
    line, and drew it over the clock at x 250. Each such line is given the
    skin's box as its own; one whose box starts left of the screen (where
    Glass, reading the position as unsigned, drew nothing) or runs past its
    right edge has it narrowed about the same centre, never narrower than
    the line. Only Gelo5's own sets (`gelo5*`) were drawn for PeppyMeter's
    rule; another pack's line on the screen is left to Glass's. Recorded
    with the overrides; a line left of the screen that is not centred in a
    box fails the build."""
    width = int(a.size.split("x")[0])
    out = []
    for meters in sorted(a.out.glob(f"*/templates/{a.size}/meters.txt")):
        pack = meters.parent.parent.parent.name
        parsed = blocks(read_text(meters))
        changed = False
        for name, lines in parsed:
            if name is None:
                continue
            o = options(lines)
            pos = o.get("playinfo.samplerate.pos", "")
            if not pos or "playinfo.samplerate.maxwidth" in o:
                continue
            parts = [p.strip() for p in pos.split(",")]
            centred = (o.get("playinfo.center") or o.get("playinfo.text.center") or "").lower() == "true"
            box = int(o.get("playinfo.maxwidth", "0") or 0)
            if not centred or not box:
                if parts[0].startswith("-"):
                    raise PackError(f"{pack} [{name}]: the sample rate at {pos} is not centred in a box")
                continue
            # On the screen, only Gelo5's own sets were drawn for PeppyMeter's
            # rule; a pack made for Glass places the line for Glass's (the
            # t1800 pack's between its badge and its clock).
            if not parts[0].startswith("-") and not pack.startswith("gelo5"):
                continue
            style = parts[2] if len(parts) > 2 and parts[2] else "light"
            least = round(SAMPLE_LINE_EMS * int(o.get(f"font.size.{style}", "20") or 20))
            centre = int(parts[0]) + box / 2
            own = int(2 * min(centre, width - centre, box / 2))
            x = round(centre - own / 2)
            if own < least:
                own, x = least, max(0, min(width - least, round(centre - least / 2)))
            new_pos = ",".join([str(x), *parts[1:]])
            # The last of a repeated key is the one read (options()).
            i = max(i for i, l in enumerate(lines) if re.match(r"^\s*playinfo\.samplerate\.pos\s*=", l))
            m = re.match(r"^(\s*)playinfo\.samplerate\.pos(\s*=\s*)", lines[i])
            ending = "\r\n" if lines[i].endswith("\r\n") else "\n"
            why = (f"centred at x {centre:g} in the skin's text box, as PeppyMeter drew it; "
                   "Glass makes the box as wide as the line")
            if new_pos != pos:
                lines[i] = f"{m.group(1)}playinfo.samplerate.pos{m.group(2)}{new_pos}{ending}"
                out.append({"pack": pack, "skin": name, "key": "playinfo.samplerate.pos",
                            "from": pos, "to": new_pos, "reason": why})
            lines.insert(i + 1, f"playinfo.samplerate.maxwidth = {own}{ending}")
            out.append({"pack": pack, "skin": name, "key": "playinfo.samplerate.maxwidth",
                        "from": "-", "to": str(own), "reason": why})
            changed = True
        if changed:
            meters.write_bytes("".join("".join(l) for _n, l in parsed).encode("utf-8", "surrogateescape"))
    return out


def set_last(lines: list[str], key: str, value: str) -> None:
    """A section's key set to a value, the last of a repeated key being the
    one read (options())."""
    pattern = re.compile(r"^(\s*)" + re.escape(key) + r"(\s*=\s*)")
    i = max(i for i, l in enumerate(lines) if pattern.match(l))
    m = pattern.match(lines[i])
    ending = "\r\n" if lines[i].endswith("\r\n") else "\n"
    lines[i] = f"{m.group(1)}{key}{m.group(2)}{value}{ending}"


def apply_lifts(a: Assembly, table: Path) -> list[dict]:
    """**A text PeppyMeter drew over the foreground stays over it** (ADR-0195
    C19). PeppyMeter drew the texts after the meter, its foreground picture
    included; Glass draws the foreground last. For each listed skin, the
    foreground's pixels inside each listed box (screen pixels, the field's
    box) are laid onto the background picture and cleared from the
    foreground, both written as the skin's own copies: the text is drawn
    over the same pixels, and nothing else changes. The foreground must be
    the picture listed (the first 16 hex of its SHA256), or the build fails."""
    from PIL import Image

    out = []
    for size, folder, kind, skin, rects, digest, reason in table_rows(table, a.size, 7):
        directory = a.out / folder / kind / a.size
        meters = directory / "meters.txt"
        if not meters.is_file():
            raise PackError(f"lifted.tsv: no {folder}/{kind}/meters.txt")
        parsed = blocks(read_text(meters))
        lines = next((l for n, l in parsed if n == skin), None)
        if lines is None:
            raise PackError(f"lifted.tsv: no [{skin}] in {folder}")
        o = options(lines)
        fgr_name, bgr_name = o.get("fgr.filename"), o.get("bgr.filename")
        if not fgr_name or not bgr_name:
            raise PackError(f"lifted.tsv: {folder} [{skin}] has no foreground and background")
        if sha256(directory / fgr_name)[:16] != digest:
            raise PackError(f"lifted.tsv: {folder} [{skin}] {fgr_name} is not the picture listed")
        mx, my = int(o.get("meter.x", "0") or 0), int(o.get("meter.y", "0") or 0)
        fgr = Image.open(directory / fgr_name).convert("RGBA")
        bgr = Image.open(directory / bgr_name).convert("RGBA")
        for rect in rects.split(";"):
            x0, y0, x1, y1 = (int(v) for v in rect.split(","))
            box = (max(0, x0 - mx), max(0, y0 - my),
                   min(fgr.width, bgr.width, x1 - mx), min(fgr.height, bgr.height, y1 - my))
            if box[2] <= box[0] or box[3] <= box[1]:
                continue
            bgr.paste(Image.alpha_composite(bgr.crop(box), fgr.crop(box)), box[:2])
            fgr.paste(Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0)), box[:2])
        stem = SAFE.sub("_", skin)
        new_bgr = f"{Path(bgr_name).stem}.{stem}.lifted.png"
        new_fgr = f"{Path(fgr_name).stem}.{stem}.lifted.png"
        bgr.save(directory / new_bgr, optimize=True)
        fgr.save(directory / new_fgr, optimize=True)
        set_last(lines, "bgr.filename", new_bgr)
        set_last(lines, "fgr.filename", new_fgr)
        meters.write_bytes("".join("".join(l) for _n, l in parsed).encode("utf-8", "surrogateescape"))
        why = f"{reason} (foreground under {rects} moved into the background)"
        out += [{"pack": folder, "skin": skin, "key": "bgr.filename", "from": bgr_name, "to": new_bgr, "reason": why},
                {"pack": folder, "skin": skin, "key": "fgr.filename", "from": fgr_name, "to": new_fgr, "reason": why}]
    return out


def apply_equaliser(a: Assembly, table: Path) -> list[dict]:
    """**The format pictures' waveform stands clear of the word** (ADR-0195
    C22). Each listed set is redrawn in place (`badges.equalise_set`); an
    SVG set, which Glass tints to its one skin's badge colour, as PNGs in
    that colour. The set's FLAC picture must be the one listed (the first
    16 hex of its SHA256), and every picture's word must be found as drawn,
    or the build fails."""
    import badges

    out = []
    for size, folder, kind, digest, reason in table_rows(table, a.size, 5):
        directory = a.out / folder / kind / a.size
        icons = directory / "format-icons"
        flac = badges.set_picture(icons) if icons.is_dir() else None
        if flac is None or not (directory / "meters.txt").is_file():
            raise PackError(f"equaliser.tsv: no {folder}/{kind} set")
        if sha256(flac)[:16] != digest:
            raise PackError(f"equaliser.tsv: {folder} {flac.name} is not the picture listed")
        sections = [(n, options(l)) for n, l in blocks(read_text(directory / "meters.txt")) if n]
        skins = [n for n, o in sections if badges.asked_for_pictures(o)]
        colour = None
        if flac.suffix.lower() == ".svg":
            if len(skins) != 1:
                raise PackError(f"equaliser.tsv: {folder}'s SVG set serves {len(skins)} skins, not one")
            o = dict(sections)[skins[0]]
            colour = (badges.colour_of(o.get("playinfo.type.color")) or badges.colour_of(o.get("font.color"))
                      or (255, 255, 255))
        try:
            done = badges.equalise_set(icons, colour)
        except badges.BadgeError as exc:
            raise PackError(f"equaliser.tsv: {folder}: {exc}") from None
        out.append({"pack": folder, "skin": ", ".join(skins), "key": "format-icons",
                    "from": f"{len(done)} pictures as drawn",
                    "to": "the waveform's upper half standing above the word", "reason": reason})
    return out


def draw_marks(a: Assembly, marks: Path, spotify: Path) -> int:
    """**A source's badge is its renderer's mark** (ADR-0195 C23). For each
    skin with a badge, one picture per source, the size of its badge box,
    the panel's mark centred in it, named for the skin
    (`badges.mark_name`), since skins sharing a folder share its pictures.
    The host asks Glass for pictures in every skin, so a folder's format
    pictures that none of its skins asked for, never shown, would now
    replace their text: they are left out."""
    import badges

    drawn = 0
    for meters in sorted(a.out.glob(f"*/*/{a.size}/meters.txt")):
        directory = meters.parent
        icons = directory / "format-icons"
        sections = [(n, options(l)) for n, l in blocks(read_text(meters)) if n]
        if icons.is_dir() and not any(badges.asked_for_pictures(o) for _, o in sections):
            for f in sorted(icons.rglob("*")):
                if f.is_file():
                    a.dropped_files.append({
                        "pack": meters.parents[2].name, "file": str(f.relative_to(meters.parents[2])),
                        "reason": "a format picture no skin of its folder asked for, never shown "
                                  "(ADR-0195 C23: every skin now draws pictures)"})
            shutil.rmtree(icons)
        for name, o in sections:
            try:
                plan = badges.skin_marks(o, icons)
            except badges.BadgeError as exc:
                raise PackError(f"{meters.parents[2].name} [{name}]: {exc}") from None
            if plan is None:
                continue
            box, diameter, ink, light = plan
            icons.mkdir(exist_ok=True)
            for source in badges.SOURCES:
                picture = badges.mark_picture(source, box, diameter, ink, light, marks, spotify)
                picture.save(icons / badges.mark_name(source, name), optimize=True)
                drawn += 1
    return drawn


def rename_clashes(a: Assembly) -> list[dict]:
    """**Decision 13: a name two different skins share keeps both.** The
    visualiser chooses a skin by its section name, so the later of two
    (Gelo5 first, then the stock skins, then the catalog by name, the
    letterboxed packs last) becomes
    `<name> (<pack>)`, with a number if that is taken too. Only the section
    header changes: a skin's own keys never name a meter section, and its
    `spectrum.name` points into its own pack's spectrum.txt, which keeps its
    names."""
    # A new name must not be any skin's own name either, even one met later.
    own: set[str] = set()
    for pack in a.packs:
        for templates in TEMPLATES:
            meters = a.out / pack["dir"] / templates / a.size / "meters.txt"
            if meters.is_file():
                own |= {name for name, _l in blocks(read_text(meters)) if name}
    taken: set[str] = set()
    renamed = []
    for pack in a.packs:
        for templates in TEMPLATES:
            meters = a.out / pack["dir"] / templates / a.size / "meters.txt"
            if not meters.is_file():
                continue
            parsed = blocks(read_text(meters))
            changed = False
            for i, (name, lines) in enumerate(parsed):
                if name is None:
                    continue
                new = name
                if new in taken:
                    new = f"{name} ({label(pack)})"
                    n = 2
                    while new in taken or new in own:
                        new = f"{name} ({label(pack)} {n})"
                        n += 1
                    head = lines[0]
                    lines[0] = head.replace(f"[{name}]", f"[{new}]", 1)
                    renamed.append({"pack": pack["dir"], "file": f"{templates}/meters.txt",
                                    "from": name, "to": new})
                    changed = True
                taken.add(new)
            if changed:
                meters.write_bytes("".join("".join(l) for _n, l in parsed).encode("utf-8", "surrogateescape"))
    return renamed


def clashes(a: Assembly) -> list[dict]:
    """Skin names two packs share. The visualiser resolves a name to the
    first pack that has it, so the later one cannot be chosen by name."""
    where: dict[str, list[str]] = {}
    for pack in sorted(p for p in a.out.iterdir() if p.is_dir()):
        for templates in TEMPLATES:
            meters = pack / templates / a.size / "meters.txt"
            if meters.is_file():
                for name, _lines in blocks(read_text(meters)):
                    if name:
                        where.setdefault(name, []).append(f"{pack.name}/{templates}")
    return [{"skin": n, "in": w} for n, w in sorted(where.items()) if len(w) > 1]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--size", required=True)
    p.add_argument("--index", type=Path, required=True)
    p.add_argument("--catalog", type=Path, required=True)
    p.add_argument("--gelo5", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--letterbox", type=Path)
    p.add_argument("--stock", type=Path, help="peppy_screensaver, extracted (1280x800 only)")
    p.add_argument("--removed", type=Path, help="removed.tsv: duplicates left out after review")
    p.add_argument("--overrides", type=Path, help="overrides.tsv: per-skin key corrections")
    p.add_argument("--lifted", type=Path, help="lifted.tsv: foreground over a text, moved under it")
    p.add_argument("--equaliser", type=Path, help="equaliser.tsv: format pictures whose waveform is redrawn")
    p.add_argument("--marks", type=Path, help="the renderers' marks (design/marks), drawn for every badge")
    p.add_argument("--spotify", type=Path, help="Spotify's mark, as the panel shows it")
    args = p.parse_args(argv)
    try:
        report = assemble(args)
    except PackError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    args.report.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
    print(f"{args.size}: {report['skins']} skins in {len(report['packs'])} packs; "
          f"{len(report['dropped_skins'])} repeated skins and {len(report['dropped_packs'])} packs dropped, "
          f"{len(report['dropped_files'])} files left out, {len(report['renamed'])} renamed, "
          f"{report['marks']} marks drawn")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
