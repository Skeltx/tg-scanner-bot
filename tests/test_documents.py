import io
import re
from datetime import datetime

import docx
import pytest

from bot.documents import filenames, make_docx, make_pdf, make_txt, page_separator
from tests.helpers import make_page, to_jpeg_bytes


def test_page_separator():
    assert page_separator(2) == "— Страница 2 —"


def test_make_pdf_has_one_page_per_image():
    jpegs = [to_jpeg_bytes(make_page(["Стр 1"])), to_jpeg_bytes(make_page(["Стр 2"]))]
    pdf = make_pdf(jpegs)
    assert pdf.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page\b", pdf)) == 2


def test_make_pdf_empty_raises():
    with pytest.raises(ValueError):
        make_pdf([])


def test_make_docx_contains_text_and_separators():
    data = make_docx(["Первая страница", "Вторая страница"])
    d = docx.Document(io.BytesIO(data))
    paras = [p.text for p in d.paragraphs]
    assert paras == ["Первая страница", "— Страница 2 —", "Вторая страница"]


def test_make_txt_joins_pages_with_separator():
    assert make_txt(["Первый", "Второй"]) == "Первый\n\n— Страница 2 —\n\nВторой"


def test_filenames_russian_pattern():
    assert filenames(datetime(2027, 1, 1, 14, 30)) == (
        "Скан_2027-01-01_14-30.pdf",
        "Текст_2027-01-01_14-30.docx",
        "Текст_2027-01-01_14-30.txt",
    )
