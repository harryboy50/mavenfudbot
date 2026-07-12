from __future__ import annotations
from datetime import datetime
from enum import Enum
from sqlalchemy import BigInteger, Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase): pass
class PaymentStatus(str, Enum): PENDING="pending"; CONFIRMED="confirmed"; FAILED="failed"
class OrderStatus(str, Enum): PENDING="pending"; PROCESSING="processing"; COMPLETE="complete"; FAILED="failed"
class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True); telegram_id: Mapped[int]=mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str|None]=mapped_column(String(128)); first_name: Mapped[str|None]=mapped_column(String(256))
    daily_limit: Mapped[int]=mapped_column(Integer, default=25); is_blocked: Mapped[bool]=mapped_column(Boolean, default=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), server_default=func.now())
class Subscription(Base):
    __tablename__="subscriptions"
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    plan: Mapped[str]=mapped_column(String(32)); expires_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True)); active: Mapped[bool]=mapped_column(Boolean, default=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), server_default=func.now())
class License(Base):
    __tablename__="licenses"; __table_args__=(UniqueConstraint("user_id"),)
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey("users.id"), unique=True)
    encrypted_key: Mapped[str]=mapped_column(Text); expires_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True)); active: Mapped[bool]=mapped_column(Boolean, default=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), server_default=func.now())
class Payment(Base):
    __tablename__="payments"
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True); order_id: Mapped[str]=mapped_column(String(36), unique=True, index=True)
    amount_cents: Mapped[int]=mapped_column(Integer); currency: Mapped[str]=mapped_column(String(16)); plan: Mapped[str]=mapped_column(String(32)); status: Mapped[PaymentStatus]=mapped_column(SAEnum(PaymentStatus), default=PaymentStatus.PENDING)
    transaction_id: Mapped[str|None]=mapped_column(String(256), unique=True); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), server_default=func.now()); confirmed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
class Order(Base):
    __tablename__="orders"
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True); file_name: Mapped[str]=mapped_column(String(255)); file_path: Mapped[str]=mapped_column(Text)
    status: Mapped[OrderStatus]=mapped_column(SAEnum(OrderStatus), default=OrderStatus.PENDING); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), server_default=func.now()); completed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
class Notification(Base):
    __tablename__="notifications"
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey("users.id")); kind: Mapped[str]=mapped_column(String(64)); body: Mapped[str]=mapped_column(Text); sent_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
class AuditLog(Base):
    __tablename__="logs"
    id: Mapped[int]=mapped_column(primary_key=True); actor_id: Mapped[int|None]=mapped_column(BigInteger); action: Mapped[str]=mapped_column(String(128)); detail: Mapped[str|None]=mapped_column(Text); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), server_default=func.now())
class Setting(Base):
    __tablename__="settings"; key: Mapped[str]=mapped_column(String(128), primary_key=True); value: Mapped[str]=mapped_column(Text)
class DailyUsage(Base):
    __tablename__="daily_usage"; __table_args__=(UniqueConstraint("user_id", "period_start"),)
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey("users.id")); period_start: Mapped[datetime]=mapped_column(DateTime(timezone=True)); count: Mapped[int]=mapped_column(Integer, default=0)
