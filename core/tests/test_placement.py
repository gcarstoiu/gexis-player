"""ADR-0120: where a background picture sits, by what it shows."""
from __future__ import annotations

import os

from pathlib import Path

import pytest

from gexis_core import placement as pl

BAR = (1280, 400)
NOTHING = lambda band: 0.0  # noqa: E731 - "what stands out" is at the top


def test_a_face_is_placed_by_its_eyes_a_third_down_the_band():
    # 1920x1080 on a bar: the band is 600 picture pixels tall.
    p = pl.decide(1920, 1080, BAR, faces=[(500, 200, 580)], subject=None, salient=NOTHING)
    band = 400 / (1280 / 1920)  # 600: the screen's height in picture pixels
    top = 580 - pl.EYES_AT * 600
    assert p.how == "faces" and p.width == 1.0 and not p.skip
    assert p.y == pytest.approx(top / (1080 - band))


def test_a_face_too_big_for_the_band_is_shrunk_while_it_fills_three_quarters():
    # A 700-pixel face; the band is 600: shrink until it fits.
    p = pl.decide(1920, 1080, BAR, faces=[(150, 700, 380)], subject=None, salient=NOTHING)
    assert p.how == "faces, shrunk" and pl.MIN_WIDTH <= p.width < 1.0 and not p.skip


def test_a_face_far_too_big_is_skipped_rather_than_half_the_screen_blurred():
    p = pl.decide(1920, 1080, BAR, faces=[(50, 900, 400)], subject=None, salient=NOTHING)
    assert p.skip and p.how == "faces, too big"


def test_an_animal_taller_than_the_band_keeps_its_top():
    # A goose from 100 to 1000: the band starts just above its head.
    p = pl.decide(1920, 1080, BAR, faces=[], subject=(100, 1000, 0.2), salient=NOTHING)
    assert p.how == "subject" and p.y == pytest.approx((100 - 0.06 * 600) / 480)


def test_a_close_up_animal_is_shrunk_or_skipped_by_its_top_half():
    fits = pl.decide(1920, 1080, BAR, faces=[], subject=(0, 1300, 0.7), salient=NOTHING)
    assert fits.how in ("subject, shrunk", "subject, too big")
    # A square photo (Lyrion's often are): the band is 400 of its 1280; a
    # close-up 1000 tall needs its top 500, so it is shrunk to 80 % wide.
    shrunk = pl.decide(1280, 1280, BAR, faces=[], subject=(0, 1000, 0.7), salient=NOTHING)
    assert shrunk.how == "subject, shrunk" and shrunk.width == pytest.approx(0.8)


def test_nothing_found_follows_what_stands_out_and_a_square_picture_too():
    p = pl.decide(1920, 1080, BAR, faces=[], subject=None, salient=lambda band: 480.0)
    assert p.how == "stands out" and p.y == pytest.approx(1.0)
    square = pl.decide(1000, 1000, BAR, faces=[(100, 150, 160)], subject=None, salient=NOTHING)
    assert square.y < 0.2, "a face near the top of a square photo keeps the band at the top"


def test_without_the_models_pictures_sit_where_they_always_did(tmp_path):
    p = pl.Placer(models=tmp_path).place(b"not a picture", BAR)
    assert p == pl.Placement() and p.y == pl.DEFAULT_Y


#: The real models and a photo with a face, on a developer's machine: the
#: models are fetched by the image build (ADR-0120), the photo is anyone's.
#: Neither is in the repository, so the test runs only when both are given.
MODELS_DIR = os.environ.get("GEXIS_TEST_MODELS")
FACE_PICTURE = os.environ.get("GEXIS_TEST_FACE_PICTURE")


@pytest.mark.skipif(not (MODELS_DIR and FACE_PICTURE), reason="set GEXIS_TEST_MODELS (the two .onnx models) and "
                    "GEXIS_TEST_FACE_PICTURE (a photo with a face) to run it")
def test_the_real_models_place_a_real_picture():
    pytest.importorskip("cv2")
    placer = pl.Placer(models=Path(MODELS_DIR))
    assert placer.place(Path(FACE_PICTURE).read_bytes(), BAR).how.startswith("faces")


async def test_the_route_passes_over_a_picture_too_big_and_places_the_next():
    """ADR-0120 §2: skipped for the next one; the panel gets `place`."""
    from aiohttp.test_utils import TestClient, TestServer

    from gexis_core.state import StateStore
    from gexis_core.wsserver import StateServer

    class Placer:
        def place(self, data, screen):
            assert screen == (1280, 400)
            return pl.Placement(skip=True, how="faces, too big") if data == b"close" else pl.Placement(y=0.2, how="faces")

    server = StateServer(StateStore({}), placer=Placer())
    server._settings = object()
    server._wallpapers = object()
    pictures = iter([{"url": "/a.jpg"}, {"url": "/b.jpg"}])

    async def next_background(keys=None):
        return next(pictures)

    async def picture_bytes(url):
        return b"close" if url == "/a.jpg" else b"fine"

    server._next_background = next_background
    server._picture_bytes = picture_bytes
    async with TestClient(TestServer(server.make_app())) as client:
        body = await (await client.get("/idle/wallpaper?w=1280&h=400")).json()
    assert body["url"] == "/b.jpg"
    assert body["place"] == {"y": 0.2, "width": 1.0, "how": "faces"}


def test_a_close_up_whose_top_half_fits_is_not_called_shrunk():
    p = pl.decide(1280, 853, BAR, faces=[], subject=(0, 700, 0.8), salient=NOTHING)
    assert p.how == "subject" and p.width == 1.0



def test_a_placement_from_the_detectors_numbers_is_json():
    """2026-10-05: faces come back as numpy float32, and `json.dumps` of a
    placement made from them raised - the request failed and the panel kept
    its picture."""
    import json

    import numpy as np

    # A 3:2 picture on a 16:10 panel: a 1200 px band in 1280, so the eyes
    # at 472 put its top 40 px down - inside the picture, not clamped.
    faces = [(np.float32(400.0), np.float32(90.0), np.float32(472.0))]
    found = pl.decide(1920, 1280, (1280, 800), faces=faces, subject=None, salient=lambda band: 0.0)
    assert 0 < found.y < 1
    assert found.how.startswith("faces")
    json.dumps(found.to_json())


def _png_header(w, h):
    import struct
    import zlib
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    chunk = struct.pack(">I", len(ihdr)) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))
    return b"\x89PNG\r\n\x1a\n" + chunk


class _RecordingCV2:
    IMREAD_COLOR = 1

    def __init__(self):
        self.decoded = 0

    def imdecode(self, *a):
        self.decoded += 1
        return None


def test_a_picture_too_large_to_decode_is_skipped_never_decoded():
    """ADR-0199 D5: a small file declaring 30000 x 30000 pixels would take
    about 2.7 GB to decode; it is passed over from its header alone."""
    placer = pl.Placer()
    placer._loaded, placer._cv2 = True, _RecordingCV2()
    p = placer.place(_png_header(30000, 30000), BAR)
    assert p.skip and placer._cv2.decoded == 0
    assert pl.Placer(models=Path("/nonexistent")).place(_png_header(30000, 30000), BAR).skip, \
        "skipped without the models too"


def test_a_camera_s_largest_picture_is_still_decoded():
    placer = pl.Placer()
    placer._loaded, placer._cv2 = True, _RecordingCV2()
    p = placer.place(_png_header(16320, 12240), BAR)  # a 200 MP phone sensor
    assert not p.skip and placer._cv2.decoded == 1


def test_the_size_is_read_from_each_kind_of_header():
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    image = np.zeros((23, 37, 3), np.uint8)
    for ext, params in ((".png", []), (".jpg", []), (".jpg", [cv2.IMWRITE_JPEG_PROGRESSIVE, 1]),
                        (".webp", [cv2.IMWRITE_WEBP_QUALITY, 80]), (".webp", [cv2.IMWRITE_WEBP_QUALITY, 101])):
        data = cv2.imencode(ext, image, params)[1].tobytes()
        assert pl.picture_size(data) == (37, 23), (ext, params)
    jpeg = cv2.imencode(".jpg", image)[1].tobytes()
    exif = b"\xff\xe1\x00\x10Exif\x00\x00" + b"\x00" * 8  # an APP1 segment before the frame
    assert pl.picture_size(jpeg[:2] + exif + jpeg[2:]) == (37, 23)
    vp8x = b"RIFF\x00\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x10\x00\x00\x00" + (29999).to_bytes(3, "little") * 2
    assert pl.picture_size(vp8x) == (30000, 30000)
    assert pl.picture_size(jpeg[:20]) is None and pl.picture_size(b"BM....") is None
