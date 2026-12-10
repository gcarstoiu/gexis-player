# SPDX-License-Identifier: GPL-3.0-or-later
"""The skins' badge pictures (ADR-0195 C22, C23), drawn by the pack build.

**C22, the waveform clear of the word.** Seven picture designs draw a
waveform mirrored about a row (the row of its dots), its lower half running
down into the word under it. Its upper half lies clear of the word and gives
every bar, so the set is drawn again: each bar at its full height, standing
on a line above the word (shorter where the picture has no room), the word
set again in DejaVu Sans Bold fitted to the drawn letters, the line under it
kept as drawn. The word is found among the set's own words (each picture's
name in capitals, also with a "+"), as the one that best matches the drawn
picture wherever no bar covers it.

**C23, a source's mark.** One picture per source for each skin with a badge,
at the size of its box, the panel's mark for the source centred in it.
"""
from __future__ import annotations

import hashlib
import io
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf")
#: An SVG set drawn this many times its own size before it is read.
SVG_SCALE = 4
#: A word some sets draw under a name of their own (`rr`, Roon Ready).
EXTRA_WORDS = ("ROON",)
#: Below this match the word is not taken to be found, and the build fails.
FLOOR = 0.5
#: The sources whose badge is the renderer's mark: the host's keys.
SOURCES = ("spotify", "airplay", "bluetooth", "radio", "roon")
#: The marks' colours on a light face, from the panel's light theme (Sage)
#: for Bluetooth and the radio; AirPlay's grey darkened to the same weight.
LIGHT = {"airplay": "#4b5661", "bluetooth": "#2f5578", "radio": "#1b5f6b"}
#: The colour each SVG mark is drawn in (the panel's dark theme).
DARK = {"airplay": "#b9c4ce", "bluetooth": "#9fb4e8", "radio": "#8fc4d8"}


class BadgeError(Exception):
    pass


@lru_cache(maxsize=1)
def bold() -> str:
    for path in FONTS:
        if Path(path).is_file():
            return path
    raise BadgeError("DejaVu Sans Bold is not installed (fonts-dejavu-core)")


def mark_id(skin: str) -> str:
    """The id in a skin's mark pictures' names; the host computes the same."""
    return hashlib.sha1(skin.encode("utf-8", "surrogateescape")).hexdigest()[:10]


def mark_name(source: str, skin: str) -> str:
    return f"{source}_{mark_id(skin)}.png"


def rsvg(data: bytes, width: int, height: int | None = None) -> Image.Image:
    args = ["rsvg-convert", "-w", str(width)] + (["-h", str(height)] if height else [])
    png = subprocess.run(args, input=data, capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGBA")


def load(path: Path) -> tuple[np.ndarray, bool]:
    """A picture as RGBA, an SVG drawn at SVG_SCALE times its width."""
    if path.suffix.lower() == ".svg":
        found = re.search(rb'\bwidth="([\d.]+)', path.read_bytes()[:2000])
        if not found:
            raise BadgeError(f"{path}: no width")
        return np.array(rsvg(path.read_bytes(), round(float(found.group(1)) * SVG_SCALE))), True
    return np.array(Image.open(path).convert("RGBA")), False


# ---------------------------------------------------------------- C22

def components(mask: np.ndarray) -> list[tuple[int, int, int, int, int]]:
    """(x0, y0, x1, y1, pixels) of each 8-connected piece of `mask`, from
    its runs: a run joins every run of the row above that it touches or
    meets at a corner."""
    parent: list[int] = []

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    runs: list[tuple[int, int, int]] = []   # (row, first, last)
    above: list[int] = []
    for y in range(mask.shape[0]):
        row = np.concatenate(([False], mask[y], [False])).astype(np.int8)
        edges = np.flatnonzero(np.diff(row))
        here = []
        j = 0
        for x0, x1 in zip(edges[::2], edges[1::2] - 1):
            i = len(runs)
            runs.append((y, int(x0), int(x1)))
            parent.append(i)
            while j < len(above) and runs[above[j]][2] < x0 - 1:
                j += 1
            k = j
            while k < len(above) and runs[above[k]][1] <= x1 + 1:
                a, b = root(above[k]), root(i)
                if a != b:
                    parent[b] = a
                k += 1
            here.append(i)
        above = here
    pieces: dict[int, list[int]] = {}
    for i, (y, x0, x1) in enumerate(runs):
        r = root(i)
        p = pieces.setdefault(r, [x0, y, x1, y, 0])
        p[0], p[1], p[2], p[3] = min(p[0], x0), min(p[1], y), max(p[2], x1), max(p[3], y)
        p[4] += x1 - x0 + 1
    return [tuple(v) for v in pieces.values()]


def measure(rgba: np.ndarray) -> dict:
    """The waveform's axis and bars, the word's rows, the line under it and
    the picture's colour."""
    a = rgba[..., 3]
    ink = a > 110
    h, w = ink.shape
    pieces = components(ink)
    if not pieces:
        raise BadgeError("an empty picture")
    big = max(pieces, key=lambda c: c[4])
    # The dots: small pieces level with each other, beside the biggest.
    small = [c for c in pieces if c is not big and c[3] - c[1] < h * 0.3 and c[2] - c[0] < w * 0.06
             and c[1] < big[1] + (big[3] - big[1]) * 0.6]
    centres = sorted(((c[1] + c[3]) / 2, c) for c in small)
    row: list = []
    for cy, _ in centres:
        group = [c for y, c in centres if abs(y - cy) <= max(2, h * 0.012)]
        if len(group) > len(row):
            row = group
    if len(row) < 2:
        raise BadgeError("no row of dots")
    axis = float(np.median([(c[1] + c[3]) / 2 for c in row]))
    ya = int(round(axis))
    upper = ink[: ya + 1]
    cols = upper.any(axis=0)
    bars = []
    x = 0
    while x < w:
        if cols[x]:
            x0 = x
            while x < w and cols[x]:
                x += 1
            top = int(np.nonzero(upper[:, x0:x].any(axis=1))[0][0])
            bars.append((x0, x - 1, top))
        else:
            x += 1
    cover = np.zeros((h, w), dtype=bool)
    for x0, x1, top in bars:
        cover[: int(round(2 * axis - top)) + 1, x0:x1 + 1] = True
    rows = ink[:, ~cover.any(axis=0)].any(axis=1)
    rows[: ya + 1] = False
    if not rows.any():
        raise BadgeError("no word under the waveform")
    yt = int(np.nonzero(rows)[0][0])
    any_row = ink.any(axis=1)
    yb = yt
    while yb + 1 < h and any_row[yb + 1]:
        yb += 1
    sub = yb + 1 if any_row[yb + 1:].any() else None
    solid = ink & ~cover & (a > 200)
    colour = tuple(int(v) for v in np.median(rgba[solid][:, :3], axis=0)) if solid.any() else (255, 255, 255)
    return {"axis": axis, "bars": bars, "cover": cover, "ink": ink, "yt": yt, "yb": yb, "sub": sub,
            "colour": colour}


@lru_cache(maxsize=1024)
def master(text: str) -> tuple[np.ndarray, int, int]:
    """`text` large, as alpha cropped to its ink columns, with the rows of
    the top and the foot of its capitals (an H's)."""
    f = ImageFont.truetype(bold(), 240)
    hb = f.getbbox("H")
    l, t, r, b = f.getbbox(text)
    top = min(t, hb[1])
    layer = Image.new("L", (r - l + 8, max(b, hb[3]) - top + 8), 0)
    ImageDraw.Draw(layer).text((4 - l, 4 - top), text, font=f, fill=255)
    arr = np.array(layer)
    cols = np.nonzero((arr > 110).any(axis=0))[0]
    return arr[:, cols[0]:cols[-1] + 1], 4 - top + hb[1], 4 - top + hb[3]


def fitted(text: str, x0: int, x1: int, yt: int, yb: int, shape: tuple[int, int]) -> np.ndarray:
    """`text` as alpha on a canvas of `shape`: its capitals from row yt to
    yb, its ink from column x0 to x1, a tail below the line kept."""
    arr, ct, cb = master(text)
    sy = (yb - yt + 1) / (cb - ct)
    sx = (x1 - x0 + 1) / arr.shape[1]
    w2, h2 = max(1, round(arr.shape[1] * sx)), max(1, round(arr.shape[0] * sy))
    img = np.array(Image.fromarray(arr).resize((w2, h2), Image.LANCZOS))
    top = yt - round(ct * sy)
    out = np.zeros(shape, dtype=np.uint8)
    r0, r1 = max(0, top), min(shape[0], top + h2)
    c0, c1 = max(0, x0), min(shape[1], x0 + w2)
    out[r0:r1, c0:c1] = img[r0 - top:r1 - top, c0 - x0:c1 - x0]
    return out


def word_rows(flac: Path) -> dict | None:
    """The set's word rows, from its FLAC picture: where a letter's tail
    joins the line below (Q), the rows the set's words take instead."""
    if not flac.is_file():
        return None
    m = measure(load(flac)[0])
    return {"yt": m["yt"], "yb": m["yb"], "sub": m["sub"]}


def equalise(path: Path, rows: dict | None, words: list[str]) -> tuple[np.ndarray, str, float]:
    """The picture with its waveform's upper half standing above the word:
    (RGBA, the word found, how well it matched)."""
    rgba, _ = load(path)
    m = measure(rgba)
    h, w = m["ink"].shape
    yt, yb, sub = m["yt"], m["yb"], m["sub"]
    if rows and (yb - yt) > 1.25 * (rows["yb"] - rows["yt"]):
        yb, sub = rows["yb"], rows["sub"]
    band = (m["ink"] & ~m["cover"])[yt:yb + 1]
    xs = np.nonzero(band.any(axis=0))[0]
    x0, x1 = int(xs[0]), int(xs[-1])
    look = ~m["cover"][yt:yb + 1]
    old = m["ink"][yt:yb + 1]
    scored = []
    for word in words:
        layer = fitted(word, x0, x1, yt, yb, m["ink"].shape)
        mine = layer[yt:yb + 1] > 110
        union = ((mine | old) & look).sum()
        scored.append((float((mine & old & look).sum() / max(1, union)), word, layer))
    own = path.stem.upper()
    scored.sort(key=lambda s: (-round(s[0], 3), s[1] != own, len(s[1])))
    score, word, layer = scored[0]
    if score < FLOOR:
        raise BadgeError(f"{path.name}: its word was not found (best {word}, {score:.2f})")
    layer = layer.copy()
    if sub is not None:
        layer[sub:] = 0
    # Each bar its full height (twice its upper half), standing on a line a
    # sixth of the word's height above it, as far as the room allows.
    cap = yb - yt + 1
    base = yt - max(2, round(cap * 0.16))
    margin = max(1, round(h * 0.02))
    half = m["axis"] - min(t for _, _, t in m["bars"])
    squeeze = min(1.0, (base - margin) / (2 * half)) if half > 0 else 1.0
    k = 4
    big = Image.new("L", (w * k, h * k), 0)
    draw = ImageDraw.Draw(big)
    for bx0, bx1, top in m["bars"]:
        tall = 2 * (m["axis"] - top) * squeeze
        radius = (bx1 - bx0 + 1) * k / 2
        draw.rounded_rectangle([bx0 * k, (base - tall) * k, (bx1 + 1) * k - 1, base * k + radius],
                               radius=radius, fill=255)
    draw.rectangle([0, base * k, w * k, h * k], fill=0)
    bars = np.array(big.resize((w, h), Image.LANCZOS))
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = m["colour"]
    out[..., 3] = np.maximum(bars, layer)
    if sub is not None:
        out[sub:] = rgba[sub:]
    return out, word, score


def equalise_set(folder: Path, colour: tuple[int, int, int] | None) -> list[tuple[str, str, float]]:
    """Every picture of a set redrawn in place; an SVG's as a PNG beside it
    in `colour` (the skin's, as Glass would tint the SVG), at twice the
    SVG's own size - still well over the badge's box."""
    pictures = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".png", ".svg"))
    stems = {p.stem for p in pictures}
    words = sorted({s.upper() for s in stems} | {s.upper() + "+" for s in stems} | set(EXTRA_WORDS))
    svg = any(p.suffix.lower() == ".svg" for p in pictures)
    if svg and any(p.suffix.lower() == ".png" for p in pictures):
        raise BadgeError(f"{folder}: a set of both SVG and PNG pictures")
    rows = {".png": word_rows(folder / "flac.png"), ".svg": word_rows(folder / "flac.svg")}
    done = []
    for p in pictures:
        out, word, score = equalise(p, rows[p.suffix.lower()], words)
        picture = Image.fromarray(out)
        if svg:
            if colour is None:
                raise BadgeError(f"{folder}: an SVG set with no colour to draw it in")
            out[..., :3] = colour
            picture = Image.fromarray(out)
            picture = picture.resize((picture.width * 2 // SVG_SCALE, picture.height * 2 // SVG_SCALE), Image.LANCZOS)
        picture.save(p.with_suffix(".png"), optimize=True)
        done.append((p.name, word, score))
    return done


# ---------------------------------------------------------------- C23

def luma(colour) -> float:
    r, g, b = colour[:3]
    return 0.299 * r + 0.587 * g + 0.114 * b


def mark(source: str, px: int, ink: tuple[int, int, int], light: bool, marks: Path, spotify: Path) -> Image.Image:
    """The panel's mark for `source`, `px` square, in the panel's colours
    (its light theme's on a light face); Roon, with no mark, its initial in
    a ring in the badge's ink."""
    if source == "spotify":
        return Image.open(spotify).convert("RGBA").resize((px, px), Image.LANCZOS)
    if source == "roon":
        k = 4
        big = Image.new("RGBA", (px * k, px * k), (0, 0, 0, 0))
        draw = ImageDraw.Draw(big)
        width = max(1.5, round(px / 15)) * k
        draw.ellipse([width / 2, width / 2, px * k - width / 2 - 1, px * k - width / 2 - 1],
                     outline=(*ink, 178), width=round(width))
        font = ImageFont.truetype(bold(), max(1, round(px * k / 2)))
        draw.text((px * k / 2, px * k / 2), "R", font=font, fill=(*ink, 255), anchor="mm")
        return big.resize((px, px), Image.LANCZOS)
    data = (marks / f"{source}.svg").read_bytes()
    if light:
        data = data.replace(DARK[source].encode(), LIGHT[source].encode())
    return rsvg(data, px, px)


def mark_picture(source: str, box: tuple[int, int], diameter: float, ink, light: bool,
                 marks: Path, spotify: Path) -> Image.Image:
    """The box's picture: the mark `diameter` across, centred in it."""
    w, h = box
    k = 4
    d = max(1, round(diameter * k))
    big = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    big.alpha_composite(mark(source, d, ink, light, marks, spotify),
                        (round((w * k - d) / 2), round((h * k - d) / 2)))
    return big.resize((w, h), Image.LANCZOS)


def colour_of(value: str | None) -> tuple[int, int, int] | None:
    try:
        parts = [int(v) for v in (value or "").split(",")[:3]]
    except ValueError:
        return None
    return tuple(max(0, min(255, v)) for v in parts) if len(parts) == 3 else None


def badge_box(values: dict[str, str]) -> tuple[int, int] | None:
    """The badge's box as Glass reads it: a dimension of its own, not 1,1."""
    if "playinfo.type.pos" not in values:
        return None
    try:
        w, h = (int(v) for v in values.get("playinfo.type.dimension", "").split(",")[:2])
    except ValueError:
        return None
    return (w, h) if w > 0 and h > 0 and (w, h) != (1, 1) else None


STYLE_SIZES = {"light": ("font.size.light", 30), "regular": ("font.size.regular", 35),
               "bold": ("font.size.bold", 40), "digi": ("font.size.digi", 40)}


def text_size(values: dict[str, str], box_h: int) -> int:
    """The badge's text size as Glass sets it: its own, else the sample
    rate's size held to 45 % of the box, at least 10."""
    def number(key, default):
        try:
            return int(values.get(key, ""))
        except ValueError:
            return default
    own = number("playinfo.type.fontsize", 0)
    if own > 0:
        return own
    parts = [p.strip().lower() for p in values.get("playinfo.samplerate.pos", "").split(",")]
    style = parts[2] if len(parts) > 2 else "light"
    if style == "italic":
        sample = number("font.size.italic", number("font.size.regular", 35))
    else:
        key, default = STYLE_SIZES.get(style, STYLE_SIZES["light"])
        sample = number(key, default)
    sample = max(1, sample)
    return min(max(min(sample, int(box_h * 0.45)), 10), max(sample, 10)) if box_h > 1 else sample


def face_luma(values: dict[str, str], directory: Path, box: tuple[int, int]) -> float | None:
    """How light the skin's face is under its badge: the median luma of its
    screen picture with its meter's background over it, inside the box (the
    badge is drawn above both, under the foreground). None when no picture
    covers most of the box."""
    try:
        x, y = (int(v) for v in values["playinfo.type.pos"].split(",")[:2])
        mx, my = int(values.get("meter.x", "0") or 0), int(values.get("meter.y", "0") or 0)
    except (KeyError, ValueError):
        return None
    w, h = box
    acc = np.zeros((h, w, 4), dtype=float)
    for key, ox, oy in (("screen.bgr", 0, 0), ("bgr.filename", mx, my)):
        name = values.get(key, "").strip()
        if not name or not (directory / name).is_file():
            continue
        try:
            with Image.open(directory / name) as im:
                crop = np.array(im.convert("RGBA").crop((x - ox, y - oy, x - ox + w, y - oy + h))).astype(float)
        except OSError:
            continue
        a = crop[..., 3:4] / 255
        acc[..., :3] = crop[..., :3] * a + acc[..., :3] * (1 - a)
        acc[..., 3:4] = a + acc[..., 3:4] * (1 - a)
    if acc[..., 3].mean() < 0.5:
        return None
    return float(np.median(acc[..., :3].reshape(-1, 3) @ np.array([0.299, 0.587, 0.114])))


def asked_for_pictures(values: dict[str, str]) -> bool:
    return values.get("playinfo.type.mode", "").strip().lower() == "icon"


def set_picture(folder: Path) -> Path | None:
    """The skin's own FLAC picture, the measure of its set (PNG first, as
    Glass takes it)."""
    for name in ("flac.png", "flac.svg"):
        if (folder / name).is_file():
            return folder / name
    return None


def picture_size(path: Path) -> tuple[float, float]:
    if path.suffix.lower() == ".svg":
        head = path.read_bytes()[:2000]
        w, h = (re.search(rb'\b' + k + rb'="([\d.]+)', head) for k in (b"width", b"height"))
        if not (w and h):
            raise BadgeError(f"{path}: no size")
        return float(w.group(1)), float(h.group(1))
    with Image.open(path) as im:
        return float(im.width), float(im.height)


def skin_marks(values: dict[str, str], icons: Path) -> tuple[tuple[int, int], float, tuple[int, int, int], bool] | None:
    """For one skin (`icons`, its folder's format-icons): its box, the
    mark's diameter, the badge's ink and whether its face is light; None
    for a skin with no badge."""
    box = badge_box(values)
    if box is None:
        return None
    w, h = box
    ink = colour_of(values.get("playinfo.type.color")) or colour_of(values.get("font.color")) or (255, 255, 255)
    own = set_picture(icons) if asked_for_pictures(values) and icons.is_dir() else None
    if own is not None:
        pw, ph = picture_size(own)
        diameter = 0.7 * ph * min(w / pw, h / ph)
        if own.suffix.lower() == ".png":
            rgba = np.array(Image.open(own).convert("RGBA"))
            solid = rgba[..., 3] > 200
            if solid.any():
                ink = tuple(int(v) for v in np.median(rgba[solid][:, :3], axis=0))
    else:
        diameter = min(1.3 * text_size(values, h), 0.9 * min(w, h))
    # A light face takes the panel's light-theme colours; with no picture
    # under the badge, a dark badge colour says the face is light.
    face = face_luma(values, icons.parent, box)
    light = face > 128 if face is not None else luma(ink) < 70
    return box, max(4.0, diameter), ink, light
