import asyncio
import logging
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN, PORT
from database.db import init_db
from handlers import start, wallet, subscription, account, support, referral
from handlers.admin import admin_router
from utils.puzzlebot import handle_puzzlebot_webhook

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


async def health_check(request: web.Request) -> web.Response:
    """Health check برای Railway"""
    return web.Response(text="OK ✅")


async def run_web_server(bot: Bot) -> None:
    """
    یه HTTP server کوچیک کنار ربات اجرا میکنه.
    Railway باید یه port باز باشه — این سرور اونو handle میکنه.
    """
    app = web.Application()
    app["bot"] = bot  # bot رو به app پاس میدیم تا webhook بتونه ازش استفاده کنه

    app.router.add_get("/",                   health_check)
    app.router.add_get("/health",             health_check)
    app.router.add_post("/webhook/puzzlebot", handle_puzzlebot_webhook)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=PORT)
    await site.start()
    logger.info(f"✅ Web server started on port {PORT}")


async def main():
    bot = Bot(token=BOT_TOKEN)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # ثبت روترها
    dp.include_router(admin_router)
    dp.include_router(start.router)
    dp.include_router(wallet.router)
    dp.include_router(subscription.router)
    dp.include_router(account.router)
    dp.include_router(support.router)
    dp.include_router(referral.router)

    # راه‌اندازی دیتابیس
    await init_db()
    logger.info("✅ Database initialized")

    # هم web server هم polling رو با هم اجرا کن
    await asyncio.gather(
        run_web_server(bot),
        dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types()),
    )


if __name__ == "__main__":
    asyncio.run(main())
