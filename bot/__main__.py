from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from dotenv import load_dotenv

from bot.config import load_settings
from bot.handlers import ScannerBot


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    load_dotenv()
    settings = load_settings()
    session = AiohttpSession(proxy=settings.proxy_url) if settings.proxy_url else None
    bot = Bot(token=settings.bot_token, session=session)
    app = ScannerBot(bot, settings)
    dispatcher = Dispatcher()
    dispatcher.include_router(app.router)
    try:
        await dispatcher.start_polling(bot)
    finally:
        await app.shutdown()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
