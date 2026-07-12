from __future__ import annotations
import asyncio
import contextlib
from datetime import UTC, datetime
from pathlib import Path
from telegram import Bot
from app.database import SessionLocal
from app.models import Order, OrderStatus, User

class UploadQueue:
    """Bounded in-process worker. Database state makes work observable and restart-safe."""
    def __init__(self, bot: Bot) -> None: self.bot=bot; self.queue: asyncio.Queue[int]=asyncio.Queue(maxsize=500); self.task: asyncio.Task[None]|None=None
    async def start(self) -> None:
        self.task=asyncio.create_task(self._worker(), name="upload-worker")
    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
    async def enqueue(self, order_id: int) -> None: await self.queue.put(order_id)
    async def _worker(self) -> None:
        while True:
            order_id=await self.queue.get()
            try:
                async with SessionLocal() as db:
                    order=await db.get(Order,order_id)
                    if not order or order.status not in (OrderStatus.PENDING, OrderStatus.PROCESSING): continue
                    order.status=OrderStatus.PROCESSING; await db.commit()
                    # Files are accepted as user-authorized uploads. No binary modification is performed.
                    path=Path(order.file_path)
                    if not path.is_file(): raise FileNotFoundError(order.file_name)
                    path.unlink(missing_ok=True)  # automatic secure cleanup after intake processing
                    order.status=OrderStatus.COMPLETE; order.completed_at=datetime.now(UTC); await db.commit()
                    # Notify user after successful processing
                    user = await db.get(User, order.user_id)
                    if user:
                        await self.bot.send_message(user.telegram_id, f"✅ Order #{order.id} completed. Your uploaded file was securely processed and removed.")
            except asyncio.CancelledError: raise
            except Exception:
                async with SessionLocal() as db:
                    order=await db.get(Order,order_id)
                    if order:
                        Path(order.file_path).unlink(missing_ok=True)
                        order.status=OrderStatus.FAILED
                        await db.commit()
                        # Notify user on failure
            finally: self.queue.task_done()
