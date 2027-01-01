from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Sequence

from bot.config import Settings
from bot.documents import make_docx, make_pdf, make_txt
from bot.ocr import apply_rotation, detect_rotation, is_recognized, recognize
from bot.scan import decode_image, encode_jpeg, scan_page

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class DocumentResult:
    pdf_bytes: bytes
    docx_bytes: bytes | None
    txt_text: str | None
    pages: int
    char_count: int
    recognized: bool


def build_document(photo_bytes: Sequence[bytes], settings: Settings) -> DocumentResult:
    photos = list(photo_bytes)
    if not photos:
        raise ValueError("no photos")

    jpegs: list[bytes] = []
    page_texts: list[str] = []
    any_recognized = False
    char_count = 0

    for data in photos:
        page = scan_page(decode_image(data))
        page = apply_rotation(page, detect_rotation(page))
        jpegs.append(encode_jpeg(page))
        try:
            result = recognize(page, settings.ocr_lang)
        except Exception:
            log.exception("OCR failed for a page; treating it as unrecognized")
            page_texts.append("")
            continue
        if is_recognized(result, settings.min_ocr_confidence, settings.min_ocr_chars):
            page_texts.append(result.text)
            any_recognized = True
            char_count += result.char_count
        else:
            page_texts.append("")

    pdf_bytes = make_pdf(jpegs)
    if not any_recognized:
        return DocumentResult(
            pdf_bytes=pdf_bytes,
            docx_bytes=None,
            txt_text=None,
            pages=len(photos),
            char_count=0,
            recognized=False,
        )
    return DocumentResult(
        pdf_bytes=pdf_bytes,
        docx_bytes=make_docx(page_texts),
        txt_text=make_txt(page_texts),
        pages=len(photos),
        char_count=char_count,
        recognized=True,
    )
