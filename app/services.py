from __future__ import annotations
import uuid
from datetime import UTC, datetime, timedelta
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import AuditLog, DailyUsage, License, Order, OrderStatus, Payment, PaymentStatus, Subscription, User
from app.security import encrypt, license_key

PLANS: dict[str, tuple[int, timedelta|None]] = {"1d": (3500,timedelta(days=1)), "7d":(10000,timedelta(days=7)), "15d":(15000,timedelta(days=15)), "month":(25000,timedelta(days=30)), "permanent":(35000,None)}

async def get_or_create_user(session: AsyncSession, telegram_id: int, username: str|None, first_name: str|None) -> User:
    user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
    if user: user.username, user.first_name = username, first_name; return user
    user = User(telegram_id=telegram_id, username=username, first_name=first_name); session.add(user); await session.flush(); return user

async def audit(session: AsyncSession, actor_id: int|None, action: str, detail: str|None=None) -> None:
    session.add(AuditLog(actor_id=actor_id, action=action, detail=detail))

async def active_subscription(session: AsyncSession, user_id: int) -> Subscription|None:
    now=datetime.now(UTC)
    return await session.scalar(select(Subscription).where(Subscription.user_id==user_id, Subscription.active.is_(True), (Subscription.expires_at.is_(None) | (Subscription.expires_at>now))).order_by(Subscription.created_at.desc()))

async def usage(session: AsyncSession, user: User) -> tuple[int, int, datetime]:
    now=datetime.now(UTC); start=now.replace(hour=0, minute=0, second=0, microsecond=0); reset=start+timedelta(days=1)
    row=await session.scalar(select(DailyUsage).where(DailyUsage.user_id==user.id, DailyUsage.period_start==start))
    count=row.count if row else 0
    return count, max(0, user.daily_limit-count), reset

async def consume_upload(session: AsyncSession, user: User) -> bool:
    if not await active_subscription(session,user): return False
    start=datetime.now(UTC).replace(hour=0,minute=0,second=0,microsecond=0)
    row=await session.scalar(select(DailyUsage).where(DailyUsage.user_id==user.id,DailyUsage.period_start==start).with_for_update())
    if row:
        if row.count >= user.daily_limit: return False
        row.count += 1
    else: session.add(DailyUsage(user_id=user.id,period_start=start,count=1))
    return True

async def create_payment(session: AsyncSession, user: User, plan: str, currency: str) -> Payment:
    if plan not in PLANS: raise ValueError("Unknown subscription plan")
    price,_=PLANS[plan]; payment=Payment(user_id=user.id,order_id=str(uuid.uuid4()),amount_cents=price,currency=currency,plan=plan)
    session.add(payment); await audit(session,user.telegram_id,"payment_created",payment.order_id); return payment

async def confirm_payment(session: AsyncSession, payment: Payment, admin_id: int) -> Subscription:
    if payment.status != PaymentStatus.PENDING: raise ValueError("Only pending payments can be confirmed")
    duration=PLANS[payment.plan][1]; now=datetime.now(UTC)
    subscription=Subscription(user_id=payment.user_id,plan=payment.plan,expires_at=None if duration is None else now+duration)
    payment.status=PaymentStatus.CONFIRMED; payment.confirmed_at=now; session.add(subscription)
    prior=await session.scalar(select(License).where(License.user_id==payment.user_id))
    if prior: prior.active=True; prior.expires_at=subscription.expires_at
    else: session.add(License(user_id=payment.user_id, encrypted_key=encrypt(license_key()), expires_at=subscription.expires_at))
    await audit(session,admin_id,"payment_confirmed",payment.order_id); return subscription

async def user_orders(session: AsyncSession, user_id: int) -> list[Order]:
    return list((await session.scalars(select(Order).where(Order.user_id==user_id).order_by(Order.created_at.desc()).limit(10))).all())

async def statistics(session: AsyncSession) -> tuple[int,int,int]:
    counts: list[int] = []
    for table in (User, Payment, Subscription):
        count = await session.scalar(select(func.count(table.id)))
        counts.append(int(count or 0))
    return counts[0], counts[1], counts[2]
