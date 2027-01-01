import pytest
from bot.config import Settings, load_settings


def test_load_settings_parses_all_values():
    s = load_settings({
        "BOT_TOKEN": "123:abc",
        "ALLOWED_USER_IDS": " 1, 2 ,3, ",
        "OCR_LANG": "rus",
        "MAX_PAGES_PER_DOC": "5",
        "ALBUM_DEBOUNCE_SECONDS": "0.5",
        "MIN_OCR_CONFIDENCE": "70",
        "MIN_OCR_CHARS": "8",
        "TZ": "UTC",
        "PROXY_URL": "http://proxy:3128",
    })
    assert s == Settings(
        bot_token="123:abc",
        allowed_user_ids=frozenset({1, 2, 3}),
        ocr_lang="rus",
        max_pages_per_doc=5,
        album_debounce_seconds=0.5,
        min_ocr_confidence=70.0,
        min_ocr_chars=8,
        timezone="UTC",
        proxy_url="http://proxy:3128",
    )


def test_load_settings_defaults_without_allowed_ids():
    s = load_settings({"BOT_TOKEN": "t"})
    assert s.allowed_user_ids == frozenset()
    assert s.ocr_lang == "rus+eng"
    assert s.max_pages_per_doc == 20
    assert s.album_debounce_seconds == 2.0
    assert (s.min_ocr_confidence, s.min_ocr_chars) == (60.0, 10)
    assert s.timezone == "Europe/Moscow"
    assert s.proxy_url is None


@pytest.mark.parametrize("env", [{}, {"BOT_TOKEN": "   "}])
def test_load_settings_missing_token_raises(env):
    with pytest.raises(ValueError):
        load_settings(env)
