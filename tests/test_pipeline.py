import re
import shutil

import pytest
from PIL import Image

from bot.pipeline import DocumentResult, build_document
from tests.helpers import make_page, make_settings, to_jpeg_bytes

needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")


@needs_tesseract
def test_build_document_with_text_returns_pdf_docx_txt():
    photos = [
        to_jpeg_bytes(make_page(["Справка", "Иванов Иван Иванович"])),
        to_jpeg_bytes(make_page(["Акт", "Номер 42"])),
    ]
    res = build_document(photos, make_settings())
    assert isinstance(res, DocumentResult)
    assert res.recognized is True
    assert res.pages == 2
    assert res.char_count > 0
    assert len(re.findall(rb"/Type\s*/Page\b", res.pdf_bytes)) == 2
    assert res.docx_bytes and res.txt_text
    assert "— Страница 2 —" in res.txt_text
    assert "иванов" in res.txt_text.lower()


@needs_tesseract
def test_build_document_without_text_returns_only_pdf():
    blank = to_jpeg_bytes(Image.new("RGB", (800, 600), "white"))
    res = build_document([blank], make_settings())
    assert res.recognized is False
    assert res.docx_bytes is None and res.txt_text is None
    assert res.pdf_bytes.startswith(b"%PDF")
    assert res.pages == 1


@needs_tesseract
def test_build_document_rotated_page_recognized():
    page = make_page(["Справка", "Иванов Иван Иванович"])
    sideways = page.rotate(90, expand=True)
    res = build_document([to_jpeg_bytes(sideways)], make_settings())
    assert res.recognized is True
    assert "справка" in (res.txt_text or "").lower()


def test_build_document_empty_raises():
    with pytest.raises(ValueError):
        build_document([], make_settings())


@needs_tesseract
def test_build_document_downscales_large_photo():
    big = make_page(["Справка", "Иванов Иван Иванович"], size=(3000, 4000))
    res = build_document([to_jpeg_bytes(big, quality=85)], make_settings())
    assert res.recognized is True
    assert "справка" in (res.txt_text or "").lower()
    box = re.search(rb"/MediaBox \[\s*0 0 ([\d.]+) ([\d.]+)\s*\]", res.pdf_bytes)
    assert box is not None
    assert float(box.group(1)) <= 1601 * 0.75


def test_build_document_ocr_failure_degrades_to_pdf_only(monkeypatch):
    def boom(image, lang="rus+eng"):
        raise RuntimeError("tesseract crashed")

    monkeypatch.setattr("bot.pipeline.recognize", boom)
    res = build_document([to_jpeg_bytes(make_page(["Справка"]))], make_settings())
    assert res.recognized is False
    assert res.docx_bytes is None and res.txt_text is None
    assert res.pdf_bytes.startswith(b"%PDF")
    assert res.pages == 1


@needs_tesseract
def test_build_document_mixed_pages_keeps_recognized_pages():
    photos = [
        to_jpeg_bytes(make_page(["Справка", "Иванов Иван Иванович"])),
        to_jpeg_bytes(Image.new("RGB", (800, 600), "white")),
    ]
    res = build_document(photos, make_settings())
    assert res.recognized is True
    assert res.pages == 2
    assert "— Страница 2 —" in (res.txt_text or "")
