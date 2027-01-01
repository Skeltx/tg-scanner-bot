import asyncio
import re

import bot.handlers as handlers
from bot import texts
from bot.config import Settings
from bot.handlers import ScannerBot, is_allowed, is_image_document
from bot.pipeline import DocumentResult


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append(("message", chat_id, text))

    async def send_document(self, chat_id, document, caption=None, **kw):
        self.sent.append(("document", chat_id, document.filename, caption))

    async def download(self, file_id, destination):
        destination.write(b"fake:" + file_id.encode())
        return destination


def make_settings(**kw):
    base = dict(bot_token="t", allowed_user_ids=frozenset({1}), album_debounce_seconds=0.05)
    base.update(kw)
    return Settings(**base)


def test_is_image_document():
    assert is_image_document("image/jpeg", None)
    assert is_image_document("image/heic", "IMG.HEIC")
    assert is_image_document(None, "photo.JPG")
    assert is_image_document("application/octet-stream", "scan.png")
    assert not is_image_document("application/pdf", "doc.pdf")
    assert not is_image_document(None, None)


def test_is_allowed():
    s = make_settings(allowed_user_ids=frozenset({1, 2}))
    assert is_allowed(2, s)
    assert not is_allowed(3, s)
    assert not is_allowed(1, make_settings(allowed_user_ids=frozenset()))


def test_process_batch_recognized_sends_three_files(monkeypatch):
    monkeypatch.setattr(handlers, "build_document", lambda photos, settings: DocumentResult(
        pdf_bytes=b"%PDF-1", docx_bytes=b"DOCX", txt_text="Привет", pages=2, char_count=6, recognized=True))
    bot = FakeBot()
    app = ScannerBot(bot, make_settings())
    asyncio.run(app.process_batch(5, ["f1", "f2"]))
    kinds = [s[0] for s in bot.sent]
    assert kinds == ["message", "document", "document", "document"]
    assert bot.sent[1][2].startswith("Скан_") and bot.sent[1][2].endswith(".pdf")
    assert bot.sent[2][2].startswith("Текст_") and bot.sent[2][2].endswith(".docx")
    assert bot.sent[3][2].endswith(".txt")
    assert bot.sent[1][3] == texts.done_caption(2, 6)
    assert re.match(r"Скан_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}\.pdf$", bot.sent[1][2])


def test_process_batch_unrecognized_sends_only_pdf(monkeypatch):
    monkeypatch.setattr(handlers, "build_document", lambda photos, settings: DocumentResult(
        pdf_bytes=b"%PDF-1", docx_bytes=None, txt_text=None, pages=1, char_count=0, recognized=False))
    bot = FakeBot()
    app = ScannerBot(bot, make_settings())
    asyncio.run(app.process_batch(5, ["f1"]))
    assert [s[0] for s in bot.sent] == ["message", "document"]
    assert bot.sent[1][3] == texts.no_text_caption(1)


def test_process_batch_error_reports_friendly_message(monkeypatch):
    def boom(photos, settings):
        raise RuntimeError("bad image")

    monkeypatch.setattr(handlers, "build_document", boom)
    bot = FakeBot()
    app = ScannerBot(bot, make_settings())
    asyncio.run(app.process_batch(5, ["f1"]))
    assert bot.sent[-1] == ("message", 5, texts.ERROR)


def test_process_batch_busy_replies_busy(monkeypatch):
    import time

    def slow(photos, settings):
        time.sleep(0.2)
        return DocumentResult(b"%PDF", None, None, 1, 0, False)

    monkeypatch.setattr(handlers, "build_document", slow)

    async def scenario():
        bot = FakeBot()
        app = ScannerBot(bot, make_settings())
        await asyncio.gather(app.process_batch(5, ["f1"]), app.process_batch(5, ["f2"]))
        return bot.sent

    sent = asyncio.run(scenario())
    texts_sent = [s[2] for s in sent if s[0] == "message"]
    assert texts.PROCESSING_BUSY in texts_sent
    assert len([s for s in sent if s[0] == "document"]) == 1
