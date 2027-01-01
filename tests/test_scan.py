import io

import numpy as np
import pytest
from PIL import Image

from bot.scan import decode_image, encode_jpeg, scan_page
from tests.helpers import make_page, page_to_bgr, to_jpeg_bytes


def test_decode_image_jpeg_returns_bgr():
    img = make_page(["Справка"])
    arr = decode_image(to_jpeg_bytes(img))
    assert arr.shape == (1754, 1240, 3)
    assert arr.dtype == np.uint8


def test_decode_image_applies_exif_orientation():
    img = Image.new("RGB", (200, 100), "white")
    exif = Image.Exif()
    exif[274] = 6
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    arr = decode_image(buf.getvalue())
    assert arr.shape == (200, 100, 3)


def test_decode_image_png_with_alpha_on_white():
    img = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    arr = decode_image(buf.getvalue())
    assert arr.shape == (50, 50, 3)
    assert arr.mean() > 240


def test_decode_image_heic_roundtrip():
    pytest.importorskip("pillow_heif")
    img = make_page(["Справка"], size=(600, 400), font_size=32)
    buf = io.BytesIO()
    img.save(buf, format="HEIF")
    arr = decode_image(buf.getvalue())
    assert arr.shape == (400, 600, 3)


def test_decode_image_corrupt_raises():
    with pytest.raises(ValueError):
        decode_image(b"not an image")


def test_scan_page_crops_skewed_document_from_background():
    import cv2

    page = page_to_bgr(make_page(["Справка", "Иванов Иван Иванович"], size=(900, 1200)))
    canvas = np.full((1400, 1400, 3), (110, 100, 90), dtype=np.uint8)
    src = np.float32([[0, 0], [900, 0], [900, 1200], [0, 1200]])
    dst = np.float32([[350, 200], [1050, 230], [1020, 1180], [380, 1150]])
    matrix = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(page, matrix, (1400, 1400))
    mask = cv2.warpPerspective(np.full((1200, 900), 255, np.uint8), matrix, (1400, 1400))
    canvas[mask > 0] = warped[mask > 0]

    out = scan_page(canvas)
    assert out.ndim == 2
    assert out.shape[0] > out.shape[1]
    assert out[:40, :40].mean() > 200
    assert out.std() > 10


def test_scan_page_fallback_on_plain_gradient():
    grad = np.tile(np.linspace(80, 160, 800, dtype=np.uint8), (600, 1))
    bgr = np.dstack([grad, grad, grad])
    out = scan_page(bgr)
    assert out.ndim == 2
    assert out.shape == (600, 800)


def test_scan_page_downscales_large_input_to_work_width():
    big = page_to_bgr(make_page(["Справка"], size=(3000, 4000)))
    out = scan_page(big)
    assert out.shape[1] <= 1600
    assert out.shape[0] <= 2400


def test_encode_jpeg_accepts_gray_and_bgr():
    gray = np.full((100, 100), 255, np.uint8)
    assert encode_jpeg(gray).startswith(b"\xff\xd8")
    assert encode_jpeg(np.dstack([gray, gray, gray])).startswith(b"\xff\xd8")
