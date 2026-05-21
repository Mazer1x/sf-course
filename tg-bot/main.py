"""Automatoria Telegram Bot — thin API client.

All survey logic lives on the FastAPI server.
The bot only renders API responses as Telegram messages.
"""

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage
import redis.asyncio as redis

from config import settings
from bot.handlers import chat

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    redis_client = redis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
    )
    fsm_storage = RedisStorage(redis=redis_client)
    bot = Bot(token=settings.effective_bot_token)
    dp = Dispatcher(storage=fsm_storage)

    dp.include_router(chat.router)

    logger.info("Bot starting (thin-client mode, API: %s)", settings.SURVEY_API_BASE)

    try:
        await dp.start_polling(bot)
    finally:
        await redis_client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
