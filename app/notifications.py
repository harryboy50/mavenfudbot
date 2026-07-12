from datetime import UTC, datetime
from telegram import Bot
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Notification
async def notify(bot: Bot, session: AsyncSession, telegram_id: int, user_id: int, kind: str, body: str) -> None:
    session.add(Notification(user_id=user_id,kind=kind,body=body,sent_at=datetime.now(UTC)))
    await bot.send_message(telegram_id,body)
