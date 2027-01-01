from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class Settings:
    bot_token: str
    allowed_user_ids: frozenset[int]
    ocr_lang: str = "rus+eng"
    max_pages_per_doc: int = 20
    album_debounce_seconds: float = 2.0
    min_ocr_confidence: float = 60.0
    min_ocr_chars: int = 10
    timezone: str = "Europe/Moscow"
    proxy_url: str | None = None


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    if env is None:
        env = os.environ

    token = env.get("BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("BOT_TOKEN is required")

    raw_ids = env.get("ALLOWED_USER_IDS", "")
    allowed = frozenset(int(part) for part in raw_ids.split(",") if part.strip())
    proxy_url = env.get("PROXY_URL", "").strip() or None

    return Settings(
        bot_token=token,
        allowed_user_ids=allowed,
        ocr_lang=env.get("OCR_LANG", "rus+eng"),
        max_pages_per_doc=int(env.get("MAX_PAGES_PER_DOC", "20")),
        album_debounce_seconds=float(env.get("ALBUM_DEBOUNCE_SECONDS", "2.0")),
        min_ocr_confidence=float(env.get("MIN_OCR_CONFIDENCE", "60.0")),
        min_ocr_chars=int(env.get("MIN_OCR_CHARS", "10")),
        timezone=env.get("TZ", "Europe/Moscow"),
        proxy_url=proxy_url,
    )
