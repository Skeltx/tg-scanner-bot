from __future__ import annotations

import asyncio
import io
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Sequence
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message

from bot import texts
from bot.config import Settings
from bot.documents import filenames
from bot.grouping import AlbumCollector, PendingPhoto
from bot.pipeline import build_document

log = logging.getLogger(__name__)

IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


def is_image_document(mime_type: str | None, file_name: str | None) -> bool:
    if mime_type and mime_type.lower() in IMAGE_MIME_TYPES:
        return True
    if file_name and Path(file_name).suffix.lower() in IMAGE_EXTENSIONS:
        return True
    return False


def is_allowed(user_id: int, settings: Settings) -> bool:
    return user_id in settings.allowed_user_ids


def _extract_image_file_id(message: Message) -> str | None:
    if message.photo:
        return message.photo[-1].file_id
    document = message.document
    if document is not None and is_image_document(document.mime_type, document.file_name):
        return document.file_id
    return None


class ScannerBot:
    def __init__(self, bot: Bot, settings: Settings) -> None:
        self.bot = bot
        self.settings = settings
        self.locks: dict[int, asyncio.Lock] = {}
        self.collector = AlbumCollector(
            settings.album_debounce_seconds,
            settings.max_pages_per_doc,
            self._on_album_ready,
        )
        self.router = self._build_router()

    async def _on_album_ready(
        self, chat_id: int, media_group_id: str, items: list[PendingPhoto]
    ) -> None:
        await self.process_batch(chat_id, [item.file_id for item in items])

    async def process_batch(self, chat_id: int, file_ids: Sequence[str]) -> None:
        lock = self.locks.setdefault(chat_id, asyncio.Lock())
        if lock.locked():
            await self.bot.send_message(chat_id, texts.PROCESSING_BUSY)
            return

        async with lock:
            started = time.monotonic()
            await self.bot.send_message(chat_id, texts.status_processing(len(file_ids)))
            try:
                photos: list[bytes] = []
                for file_id in file_ids:
                    buf = io.BytesIO()
                    await self.bot.download(file_id, destination=buf)
                    photos.append(buf.getvalue())

                result = await asyncio.to_thread(build_document, photos, self.settings)
                now = datetime.now(ZoneInfo(self.settings.timezone))
                pdf_name, docx_name, txt_name = filenames(now)
                caption = (
                    texts.done_caption(result.pages, result.char_count)
                    if result.recognized
                    else texts.no_text_caption(result.pages)
                )
                log.info(
                    "Processed chat_id=%s pages=%s recognized=%s chars=%s pdf_bytes=%s in %.2fs: %s",
                    chat_id,
                    result.pages,
                    result.recognized,
                    result.char_count,
                    len(result.pdf_bytes),
                    time.monotonic() - started,
                    pdf_name,
                )
                await self.bot.send_document(
                    chat_id,
                    BufferedInputFile(result.pdf_bytes, filename=pdf_name),
                    caption=caption,
                )
                if result.recognized:
                    await self.bot.send_document(
                        chat_id,
                        BufferedInputFile(result.docx_bytes or b"", filename=docx_name),
                    )
                    await self.bot.send_document(
                        chat_id,
                        BufferedInputFile((result.txt_text or "").encode("utf-8"), filename=txt_name),
                    )
            except Exception:
                log.exception("Failed to process document for chat_id=%s", chat_id)
                await self.bot.send_message(chat_id, texts.ERROR)

    def _check_access(self, message: Message) -> bool:
        user = message.from_user
        if user is None or not is_allowed(user.id, self.settings):
            if user is not None:
                log.warning("Unknown user id=%s", user.id)
            return False
        return True

    def _build_router(self) -> Router:
        router = Router()

        @router.message(Command("start", "help"))
        async def cmd_start(message: Message) -> None:
            if not self._check_access(message):
                await message.answer(texts.PRIVATE)
                return
            await message.answer(texts.WELCOME)

        @router.message(F.photo | F.document)
        async def on_photo(message: Message) -> None:
            if not self._check_access(message):
                if message.media_group_id is None:
                    await message.answer(texts.PRIVATE)
                return

            file_id = _extract_image_file_id(message)
            if file_id is None:
                await message.answer(texts.NOT_PHOTO)
                return

            if message.media_group_id:
                accepted = self.collector.add(
                    message.chat.id,
                    message.media_group_id,
                    PendingPhoto(message.message_id, file_id),
                )
                if not accepted:
                    await message.answer(
                        texts.TOO_MANY.format(max_pages=self.settings.max_pages_per_doc)
                    )
            else:
                await self.process_batch(message.chat.id, [file_id])

        @router.message()
        async def on_other(message: Message) -> None:
            if not self._check_access(message):
                await message.answer(texts.PRIVATE)
                return
            await message.answer(texts.NOT_PHOTO)

        return router

    async def shutdown(self) -> None:
        await self.collector.shutdown()
