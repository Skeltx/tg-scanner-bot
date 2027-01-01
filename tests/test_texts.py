from bot import texts


def test_processing_and_capture_texts_formatted():
    assert "3" in texts.status_processing(3)
    assert texts.done_caption(3, 1834) == "Готово: страниц — 3, распознано символов — 1834."
    assert texts.no_text_caption(2) == "Готово: страниц — 2. Текст не распознан."
    assert texts.PRIVATE == "Это приватный бот."
    assert "Подожди" in texts.PROCESSING_BUSY
    assert "20" in texts.TOO_MANY.format(max_pages=20)
    assert texts.WELCOME
    assert texts.NOT_PHOTO
    assert texts.ERROR
