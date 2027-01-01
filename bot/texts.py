WELCOME = "Привет! Пришли фото документа — одно или сразу несколько. Я сделаю аккуратный PDF и распознаю текст."
NOT_PHOTO = "Пришли, пожалуйста, фото документа (можно несколько сразу)."
PRIVATE = "Это приватный бот."
PROCESSING_BUSY = "Подожди, обрабатываю предыдущий документ…"
ERROR = "Не получилось обработать, попробуй ещё раз."
TOO_MANY = "Слишком много фото за раз (максимум {max_pages}), лишние я пропустил."


def status_processing(pages: int) -> str:
    return f"📸 Получил страниц: {pages}. Обрабатываю…"


def done_caption(pages: int, char_count: int) -> str:
    return f"Готово: страниц — {pages}, распознано символов — {char_count}."


def no_text_caption(pages: int) -> str:
    return f"Готово: страниц — {pages}. Текст не распознан."
