#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""**Every skin of a pack, drawn by Glass** (ADR-0195; Finding 131's check
for the engine that ships now):

    check-glass.py <pack root> <W>x<H> <glass> <glass home> [--json <out>]

`<pack root>` is an installed pack's directory (`.../packs/<W>x<H>`),
`<glass>` Glass's display built for the machine running the check (its
x64 release, the same version the player's arm64 one is), `<glass home>`
the folder holding its `fonts` and `format-icons`. For each theme of the
pack - a `templates/<W>x<H>` folder with a `meters.txt` - Glass shows every
meter headless and writes each one's frame (`--snapshot`). A skin passes
when:

1. **It is drawn**: its frame is written.
2. **The frame is the pack's size**: Glass draws a theme at its folder's
   size, the pack's, whatever the skin's own pictures are.
3. **It is not blank**: more than one colour in the frame.

Exits 1 if any skin fails; a theme Glass refuses whole fails every skin in
it, with Glass's own last words.
"""
from __future__ import annotations

import argparse
import configparser
import json
import os
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

SETTLE_S = "0.3"
#: A theme of a few hundred meters, each shown for the settle.
TIMEOUT_S = 1800


def meters_of(path: Path) -> list[str]:
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.read(path, encoding="utf-8")
    return [s for s in parser.sections() if s != "current"]


def png_facts(path: Path) -> tuple[int, int, bool]:
    """Width, height, and whether more than one colour is in it - read from
    the PNG itself, so the check needs no image library."""
    data = path.read_bytes()
    width, height, depth, colour = struct.unpack(">IIBB", data[16:26])
    idat = b""
    at = 8
    while at < len(data):
        length = struct.unpack(">I", data[at:at + 4])[0]
        kind = data[at + 4:at + 8]
        if kind == b"IDAT":
            idat += data[at + 8:at + 8 + length]
        at += 12 + length
    raw = zlib.decompress(idat)
    channels = {2: 3, 6: 4, 0: 1, 4: 2}.get(colour, 4)
    stride = width * channels * depth // 8 + 1
    first = None
    for row in range(0, height, max(1, height // 64)):
        line = raw[row * stride + 1:(row + 1) * stride]
        for x in range(0, len(line), max(channels, len(line) // 64 // channels * channels)):
            pixel = line[x:x + channels]
            if first is None:
                first = pixel
            elif pixel != first:
                return width, height, True
    return width, height, False


def check(pack: Path, size: str, glass: Path, home: Path) -> dict:
    width, height = (int(v) for v in size.split("x"))
    report = {"size": size, "themes": 0, "skins": 0, "failed": []}
    # Both folders, as the player reads them (Gelo5's meters-and-spectrum
    # set keeps its meters.txt beside its spectrum).
    themes = sorted(pack.glob(f"*/templates/{size}/meters.txt")) + sorted(
        pack.glob(f"*/templates_spectrum/{size}/meters.txt"))
    for meters in themes:
        theme = meters.parent
        names = meters_of(meters)
        report["themes"] += 1
        report["skins"] += len(names)
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            spectrum = theme.parent.parent / "templates_spectrum" / size
            (work / "meter.txt").write_text(
                f"[current]\nmeter = random\nbase.folder = {theme.parent}\nmeter.folder = {size}\n"
                f"screen.width = {width}\nscreen.height = {height}\nframe.rate = 30\n"
                "font.light = builtin\nfont.regular = builtin\nfont.bold = builtin\nfont.italic = builtin\n"
                "start.animation = False\ntransition.type = none\nremote.server.enabled = false\n")
            (work / "spectrum.txt").write_text(
                f"[current]\nspectrum = \nbase.folder = {spectrum.parent}\nspectrum.folder = {size}\nsize = 30\n")
            out = work / "out"
            env = {**os.environ, "GLASS_HOME": str(home), "GLASS_CONFIG": str(work / "meter.txt"),
                   "GLASS_CHANNEL": str(work / "no-channel"), "HOME": str(work), "TMPDIR": str(work)}
            env.pop("DISPLAY", None)
            env.pop("WAYLAND_DISPLAY", None)
            try:
                run = subprocess.run([str(glass), "--headless", "--snapshot", str(out), "--settle", SETTLE_S],
                                     env=env, capture_output=True, text=True, timeout=TIMEOUT_S, check=False)
                said = (run.stderr or run.stdout).strip().splitlines()[-1:] or [""]
            except subprocess.TimeoutExpired:
                said = ["timed out"]
            frames = {p.stem: p for p in out.rglob("*.png") if not p.name.endswith(".thumb.png")}
            for name in names:
                frame = frames.get(name)
                where = f"{theme.parent.parent.name}/{name}"
                if frame is None:
                    report["failed"].append({"skin": where, "why": f"not drawn ({said[0]})"})
                    continue
                w, h, varied = png_facts(frame)
                if (w, h) != (width, height):
                    report["failed"].append({"skin": where, "why": f"drawn {w}x{h}, not {size}"})
                elif not varied:
                    report["failed"].append({"skin": where, "why": "blank: one colour"})
    return report


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("pack", type=Path)
    p.add_argument("size")
    p.add_argument("glass", type=Path)
    p.add_argument("home", type=Path)
    p.add_argument("--json", type=Path)
    args = p.parse_args(argv)
    report = check(args.pack, args.size, args.glass, args.home)
    for failure in report["failed"]:
        print(f"FAIL {args.size} {failure['skin']}: {failure['why']}")
    print(f"{args.size}: {report['skins'] - len(report['failed'])} of {report['skins']} skins drawn whole "
          f"by Glass, {report['themes']} themes")
    if args.json:
        args.json.write_text(json.dumps(report, indent=1))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
