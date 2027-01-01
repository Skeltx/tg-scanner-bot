from __future__ import annotations

import io
from datetime import datetime
from typing import Sequence

import docx
import img2pdf


def page_separator(page_number: int) -> str:
    return f"— Страница {page_number} —"


def make_pdf(page_jpegs: Sequence[bytes]) -> bytes:
    pages = list(page_jpegs)
    if not pages:
        raise ValueError("no pages")
    return img2pdf.convert(*pages)


def make_docx(pages_text: Sequence[str]) -> bytes:
    document = docx.Document()
    for index, text in enumerate(pages_text):
        if index > 0:
            document.add_paragraph(page_separator(index + 1))
        for line in text.splitlines():
            document.add_paragraph(line)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def make_txt(pages_text: Sequence[str]) -> str:
    parts: list[str] = []
    for index, text in enumerate(pages_text):
        if index > 0:
            parts.append(page_separator(index + 1))
        parts.append(text)
    return "\n\n".join(parts)


def filenames(dt: datetime) -> tuple[str, str, str]:
    stamp = dt.strftime("%Y-%m-%d_%H-%M")
    return (
        f"Скан_{stamp}.pdf",
        f"Текст_{stamp}.docx",
        f"Текст_{stamp}.txt",
    )
