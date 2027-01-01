import shutil

import numpy as np
import pytest

from bot.ocr import OcrResult, apply_rotation, detect_rotation, is_recognized, recognize
from tests.helpers import make_page, page_to_bgr

pytestmark = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")

LINES = ["Справка", "Иванов Иван Иванович", "Город Москва"]


def test_recognize_printed_russian_text():
    res = recognize(page_to_bgr(make_page(LINES)))
    assert "справка" in res.text.lower()
    assert "иванов" in res.text.lower()
    assert res.mean_confidence >= 60.0
    assert res.char_count == sum(1 for ch in res.text if not ch.isspace())


def test_recognize_blank_image_is_not_recognized():
    blank = np.full((800, 600, 3), 255, np.uint8)
    res = recognize(blank)
    assert res.char_count == 0
    assert res.mean_confidence == 0.0
    assert not is_recognized(res, 60.0, 10)


def test_is_recognized_thresholds():
    good = OcrResult(text="Справка 12345", mean_confidence=80.0, char_count=12)
    assert is_recognized(good, 60.0, 10)
    assert not is_recognized(good, 85.0, 10)
    assert not is_recognized(good, 60.0, 13)
    assert not is_recognized(OcrResult(text="", mean_confidence=0.0, char_count=0), 60.0, 10)


@pytest.mark.parametrize("k, expected", [(0, 0), (1, 90), (2, 180), (3, 270)])
def test_detect_rotation_and_fix(k, expected):
    upright = page_to_bgr(make_page(LINES))
    rotated = np.ascontiguousarray(np.rot90(upright, k=k))
    deg = detect_rotation(rotated)
    fixed = apply_rotation(rotated, deg)
    res = recognize(fixed)
    assert "справка" in res.text.lower()
    if k != 0:
        assert deg == expected


def test_detect_rotation_blank_returns_zero():
    assert detect_rotation(np.full((600, 800, 3), 255, np.uint8)) == 0


def test_apply_rotation_invalid_raises():
    with pytest.raises(ValueError):
        apply_rotation(np.zeros((10, 10), np.uint8), 45)
