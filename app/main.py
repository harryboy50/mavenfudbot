"""Application entry point for long-polling deployment."""
from __future__ import annotations
import asyncio
import logging
from redis.asyncio import Redis
from telegram import Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters
from app.config import get_settings
from app.handlers import admin, admin_action, buy, menu, my_id, start, tx, upload, _user
from app.logging_config import configure_logging
from app.middleware import install_middleware
from app.queue import UploadQueue
from app.database import SessionLocal
from app.models import Order, OrderStatus
from sqlalchemy import select

from app.handlers_admin import handle_admin_user_search
async def post_init(application: Application) -> None:
    redis: Redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    await redis.ping()
    application.bot_data["redis"] = redis
    queue=UploadQueue(application.bot); application.bot_data["queue"] = queue; await queue.start()
    async with SessionLocal() as db:
        pending = list((await db.scalars(select(Order.id).where(Order.status == OrderStatus.PENDING))).all())
    for order_id in pending: # Correctly re-queue PENDING, not PROCESSING
        await queue.enqueue(order_id)
    await application.bot.set_my_commands([( "start", "Open Maven Fud Bot"), ("myid", "Show your Telegram numeric ID"), ("tx", "Submit payment transaction"), ("admin", "Admin dashboard")])

async def post_shutdown(application: Application) -> None:
    queue: UploadQueue|None=application.bot_data.get("queue")
    if queue: await queue.stop()
    redis: Redis|None=application.bot_data.get("redis")
    if redis: await redis.aclose()

def build_application() -> Application:
    settings=get_settings()
    app=Application.builder().token(settings.bot_token).post_init(post_init).post_shutdown(post_shutdown).build()
    install_middleware(app)
    app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("myid",my_id)); app.add_handler(CommandHandler("tx",tx)); app.add_handler(CommandHandler("admin",admin))
    for command in ("confirm","fail","revoke","extend","broadcast"): app.add_handler(CommandHandler(command,admin_action))
    app.add_handler(CallbackQueryHandler(buy,pattern=r"^buy:")); app.add_handler(CallbackQueryHandler(menu))
    app.add_handler(MessageHandler(filters.Document.ALL,upload))
    return app

def main() -> None:
    configure_logging(); logging.getLogger(__name__).info("Starting Maven Fud Bot")
    build_application().run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=False)

if __name__ == "__main__": main()
