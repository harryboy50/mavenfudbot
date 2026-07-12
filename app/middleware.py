from __future__ import annotations
import time
import logging
from telegram import Update
from telegram.ext import Application, ContextTypes, TypeHandler
from app.config import get_settings

async def rate_limit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Per-user Redis-backed fixed-window limit; ignores internal updates."""
    user=update.effective_user
    if not user: return
    redis=context.application.bot_data["redis"]; key=f"rate:{user.id}:{int(time.time()//60)}"
    count=await redis.incr(key)
    if count==1: await redis.expire(key,60)
    if count>25: raise RuntimeError("Rate limit exceeded")

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logging.getLogger(__name__).exception("Unhandled update", exc_info=context.error)
    if isinstance(update,Update) and update.effective_message:
        await update.effective_message.reply_text("Something went wrong. Please try again shortly.")

def install_middleware(application: Application) -> None:
    application.add_handler(TypeHandler(Update, rate_limit), group=-1)
    application.add_error_handler(error_handler)

def is_admin(user_id: int) -> bool: return user_id in get_settings().admins
