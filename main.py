"""Application entry point for Logistic Assistant Telegram Bot (Webhook & Polling)."""

import asyncio
import hashlib
import logging
import os

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from dotenv import load_dotenv

from bot.handlers import register_all_handlers
from bot.services.http_client import http_manager

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("logistics-bot")

BOT_COMMANDS = [
    BotCommand(command="start", description="Main menu & overview"),
    BotCommand(command="route", description="Route & freight quote (FTL/LTL/Reefer/ADR/Express)"),
    BotCommand(command="cargo", description="CBM, LDM, trailer fill & chargeable weight"),
    BotCommand(command="rates", description="Live FX rates with daily trend & converter"),
    BotCommand(command="market", description="18 EU country tariffs & live diesel prices"),
    BotCommand(command="incoterms", description="Interactive Incoterms 2020 guide (11 rules)"),
    BotCommand(command="history", description="Saved lanes & 1-tap re-quoting"),
    BotCommand(command="settings", description="Language (8 langs) & quote currency"),
    BotCommand(command="help", description="Quick guide"),
]


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    register_all_handlers(dp)
    return dp


def create_bot(token: str) -> Bot:
    return Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def build_webhook_secret(token: str) -> str:
    custom = os.getenv("WEBHOOK_SECRET")
    if custom:
        return custom
    return hashlib.sha256(f"logistics-bot:{token}".encode("utf-8")).hexdigest()[:32]


async def register_bot_commands(bot: Bot) -> None:
    try:
        await bot.set_my_commands(BOT_COMMANDS)
    except Exception:
        logger.warning("Could not register Telegram slash commands", exc_info=True)


async def health_handler(request: web.Request) -> web.Response:
    return web.json_response({"status": "ok", "service": "logistics-bot", "version": "2.0"})


def create_webhook_app(
    bot: Bot,
    dp: Dispatcher,
    webhook_url: str,
    webhook_path: str,
    webhook_secret: str,
) -> web.Application:
    async def on_startup(app: web.Application) -> None:
        full_url = f"{webhook_url}{webhook_path}"
        logger.info("Setting Telegram webhook to %s", full_url)
        await bot.set_webhook(
            url=full_url,
            secret_token=webhook_secret,
            drop_pending_updates=False,
        )
        await register_bot_commands(bot)

    async def on_shutdown(app: web.Application) -> None:
        # Note: Do NOT delete webhook on shutdown — on Render free tier, instances
        # may recycle/restart and must remain registered so Telegram traffic
        # keeps routing seamlessly.
        await http_manager.close()

    app = web.Application()
    app.router.add_get("/", health_handler)
    app.router.add_get("/health", health_handler)
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)

    webhook_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=webhook_secret,
    )
    webhook_handler.register(app, path=webhook_path)
    setup_application(app, dp, bot=bot)
    return app


def run() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError(
            "BOT_TOKEN is not set. Add it to your .env file or hosting Environment Variables."
        )

    bot = create_bot(token)
    dp = create_dispatcher()
    webhook_base = (os.getenv("WEBHOOK_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")

    if webhook_base:
        webhook_path = os.getenv("WEBHOOK_PATH", "/webhook")
        if not webhook_path.startswith("/"):
            webhook_path = "/" + webhook_path
        webhook_secret = build_webhook_secret(token)
        port = int(os.getenv("PORT", "8080"))
        logger.info("Starting in WEBHOOK mode on 0.0.0.0:%s (base=%s)", port, webhook_base)
        app = create_webhook_app(bot, dp, webhook_base, webhook_path, webhook_secret)
        web.run_app(app, host="0.0.0.0", port=port)
    else:
        async def start_polling() -> None:
            logger.info("Starting in POLLING mode (local)")
            await bot.delete_webhook(drop_pending_updates=True)
            await register_bot_commands(bot)
            try:
                await dp.start_polling(bot)
            finally:
                await http_manager.close()
                await bot.session.close()

        asyncio.run(start_polling())


if __name__ == "__main__":
    run()
