# Telegram Scanner Bot

[![CI](https://github.com/Skeltx/tg-scanner-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/Skeltx/tg-scanner-bot/actions/workflows/ci.yml)

Telegram-бот, который превращает фото печатных документов в аккуратный многостраничный PDF-скан и распознанный текст (DOCX + TXT).

Вся обработка идёт локально на вашем сервере: документы не отправляются в сторонние сервисы и не сохраняются на диске после ответа.

## Что умеет

- Принимает одно фото или **альбом** из нескольких фото (до 20 страниц за раз) — страницы попадают в документ в порядке отправки.
- Выравнивает лист по перспективе, убирает серый фон, делает страницу белой с тёмным текстом.
- Автоматически разворачивает страницы, повёрнутые на 90°/180°/270°.
- Понимает фото из Telegram, а также картинки, отправленные файлом: JPEG, PNG, WebP, HEIC/HEIF (учитывает EXIF-ориентацию и прозрачность).
- Распознаёт печатный русский и английский текст (Tesseract `rus+eng`).
- Присылает в ответ:
  - `Скан_ГГГГ-ММ-ДД_ЧЧ-ММ.pdf` — все страницы одним PDF;
  - `Текст_ГГГГ-ММ-ДД_ЧЧ-ММ.docx` — распознанный текст, страницы разделены строкой `— Страница 2 —`;
  - `Текст_ГГГГ-ММ-ДД_ЧЧ-ММ.txt` — то же простым текстом.
- Если текст не распознан (не документ или слишком плохое качество) — присылает только PDF с подписью «Текст не распознан».
- Приватный: отвечает только пользователям из белого списка `ALLOWED_USER_IDS`.
- Команды: `/start`, `/help` — краткая справка.

## Как это работает

1. Telegram присылает фото или альбом; альбом собирается по `media_group_id` и ждёт ~2 секунды тишины после последнего фото.
2. Каждое фото уменьшается до рабочей ширины 1600 px, декодируется с учётом EXIF/HEIC.
3. OpenCV находит границы листа (Canny + контуры), выпрямляет перспективу и выбеливает фон.
4. Tesseract OSD определяет поворот, Tesseract OCR распознаёт текст; при сбое OCR страница всё равно попадёт в PDF.
5. Собираются PDF (img2pdf), DOCX (python-docx) и TXT; файлы уходят в чат и нигде не сохраняются.

## Деплой на VPS (Docker)

Нужен VPS с Linux и установленными Docker и Docker Compose (`docker compose version`).

```bash
# 1. Клонировать репозиторий
git clone https://github.com/Skeltx/tg-scanner-bot.git
cd tg-scanner-bot

# 2. Создать .env и вписать BOT_TOKEN от @BotFather
cp .env.example .env
nano .env

# 3. Собрать и запустить
docker compose up -d --build

# 4. Смотреть логи
docker compose logs -f
```

**Как узнать свой Telegram user id:** напишите боту `/start` — в логах появится строка `Unknown user id=123456789`. Впишите этот id в `ALLOWED_USER_IDS` в `.env` (через запятую, если пользователей несколько) и перезапустите:

```bash
docker compose up -d
```

**Проверка:** отправьте боту альбом из 2–3 фото документа — должны прийти PDF, DOCX и TXT. Если отправить одно фото — придёт один комплект файлов.

**Обновление версии:**

```bash
git pull
docker compose up -d --build
```

### Без Docker (systemd)

Установите Python 3.11+, `tesseract-ocr`, `tesseract-ocr-rus`, `tesseract-ocr-osd`, затем:

```bash
python3 -m venv .venv
.venv/bin/pip install .
cp .env.example .env && nano .env
# пример unit-файла: deploy/tg-scanner-bot.service
```

## Настройки (`.env`)

| Переменная | По умолчанию | Описание |
|---|---|---|
| `BOT_TOKEN` | — (обязательно) | Токен бота от [@BotFather](https://t.me/BotFather) |
| `ALLOWED_USER_IDS` | пусто | Telegram user id через запятую, кому отвечает бот. Пусто = бот никого не обслуживает, а пишет id написавшего в лог |
| `OCR_LANG` | `rus+eng` | Языки Tesseract |
| `MAX_PAGES_PER_DOC` | `20` | Максимум фото в одном альбоме |
| `ALBUM_DEBOUNCE_SECONDS` | `2.0` | Сколько ждать тишины после последнего фото альбома |
| `MIN_OCR_CONFIDENCE` | `60.0` | Минимальная средняя уверенность OCR (0–100) |
| `MIN_OCR_CHARS` | `10` | Минимум непробельных символов, чтобы текст считался распознанным |
| `TZ` | `Europe/Moscow` | Часовой пояс для имён файлов |
| `PROXY_URL` | пусто | Необязательный HTTP(S)-прокси для доступа к `api.telegram.org` (если с сервера Telegram напрямую недоступен) |

## Локальная разработка

Нужны Python 3.11+ и Tesseract 5 с языками `rus`, `eng`, `osd`.

- Ubuntu/Debian: `sudo apt install tesseract-ocr tesseract-ocr-rus tesseract-ocr-osd`
- Windows: установщик [UB-Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) + файл `rus.traineddata` из [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) в папку `tessdata`

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"   # Windows
.venv/bin/pip install -e ".[dev]"       # Linux/macOS

.venv/Scripts/python -m pytest          # Windows
.venv/bin/python -m pytest              # Linux/macOS
```

Без установленного Tesseract OCR-тесты помечаются `skip`, остальные проходят. В CI (GitHub Actions) установлен Tesseract, прогоняются все тесты и собирается Docker-образ.

Запуск локально: создайте `.env` и выполните `.venv/Scripts/python -m bot` (или `.venv/bin/python -m bot`).

## Структура проекта

```
bot/
  __main__.py      # точка входа: python -m bot
  config.py        # настройки из окружения
  handlers.py      # хендлеры Telegram, доступ, альбомы, отправка файлов
  grouping.py      # сборка альбома (media group) с дебаунсом
  scan.py          # декодирование фото и очистка скана (OpenCV)
  ocr.py           # Tesseract, определение поворота, порог уверенности
  documents.py     # сборка PDF / DOCX / TXT и имена файлов
  pipeline.py      # конвейер «фото → результат»
  texts.py         # тексты сообщений
tests/             # pytest-тесты
deploy/            # пример systemd-юнита
```

## Ограничения

- Только печатный текст; рукопись не распознаётся.
- Простой DOCX/TXT без сохранения таблиц, шрифтов и вёрстки.
- Один альбом / одно сообщение = один документ.

## Лицензия

[MIT](LICENSE)
