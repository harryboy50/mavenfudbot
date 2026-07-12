"""Telegram handlers wired to the premium Maven Fud Bot UI."""
from __future__ import annotations
import logging
import uuid
from html import escape
from pathlib import Path
from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.config import get_settings
from app.database import SessionLocal
from app.license import display_license
from app.middleware import is_admin
from app.models import License, Order, Payment, PaymentStatus, User, OrderStatus
from app.security import safe_filename, valid_txid, log
from app.services import PLANS, active_subscription, audit, consume_upload, create_payment, get_or_create_user, statistics, usage, user_orders
from app.ui import PLAN_LABELS, back_menu, card, date, main_menu, money, payment_keyboard, plans_keyboard, value
log = logging.getLogger(__name__)
LOGO_PATH = Path(__file__).parent / "assets" / "maven-logo.png"

async def _user(db, update: Update) -> User:
    assert update.effective_user
    return await get_or_create_user(db, update.effective_user.id, update.effective_user.username, update.effective_user.first_name)

async def _welcome(update: Update, context: ContextTypes.DEFAULT_TYPE, send_photo: bool = False) -> None:
    assert update.effective_user and update.effective_message
    async with SessionLocal() as db:
        user = await _user(db, update)
        subscription = await active_subscription(db, user.id)
        used, remaining, _ = await usage(db, user)
        await db.commit()
    plan = PLAN_LABELS.get(subscription.plan, subscription.plan) if subscription else "Free Access"
    expiry = date(subscription.expires_at) if subscription else "No active plan"
    body = ("<b>🟢 WELCOME TO</b>\n\n"
            "<b>MAVEN FUD BOT</b>\n"
            "<i>Premium Digital Service Platform</i>\n\n"
            "<b>Secure • Fast • Professional</b>\n\n"
            f"👤 <b>User:</b> {escape(update.effective_user.full_name)}\n"
            f"🆔 <b>User ID:</b> <code>{user.telegram_id}</code>\n"
            f"💎 <b>Plan:</b> {plan}\n"
            f"📅 <b>Expiry:</b> {expiry}\n"
            f"📊 <b>Daily Usage:</b> {used}/{user.daily_limit}  •  {remaining} left\n"
            f"⚡ <b>Status:</b> {'ACTIVE' if subscription else 'INACTIVE'}")
    caption = card("MAVEN // COMMAND CENTER", body)
    if send_photo and LOGO_PATH.exists():
        await update.effective_message.reply_photo(photo=LOGO_PATH.open("rb"), caption=caption, parse_mode="HTML", reply_markup=main_menu())
    else:
        await update.effective_message.reply_text(caption, parse_mode="HTML", reply_markup=main_menu())

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_user
    async with SessionLocal() as db:
        user = await _user(db, update)
        await audit(db, user.telegram_id, "user_started")
        await db.commit()
    await _welcome(update, context, send_photo=True)

async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_message and update.effective_user
    await update.effective_message.reply_text(card("YOUR ACCOUNT ID", f"{value('Telegram numeric ID', update.effective_user.id)}\n\nUse this only for administrator configuration."), parse_mode="HTML", reply_markup=back_menu())

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.callback_query and update.effective_user
    query = update.callback_query
    await query.answer()
    action = query.data or "home"
    if action == "home":
        await _welcome(update, context)
        return
    async with SessionLocal() as db:
        user = await _user(db, update)
        subscription = await active_subscription(db, user.id)
        if action == "profile":
            license_record = await db.scalar(select(License).where(License.user_id == user.id))
            _, remaining, _ = await usage(db, user)
            body = (f"👤 <b>{escape(user.first_name or 'Member')}</b>\n"
                    f"@{escape(user.username or 'private_account')}\n\n"
                    f"{value('Telegram ID', user.telegram_id)}\n\n"
                    f"📅 <b>Member since:</b> {date(user.created_at)}\n"
                    f"💎 <b>Current plan:</b> {PLAN_LABELS.get(subscription.plan, 'Free Access') if subscription else 'Free Access'}\n"
                    f"⚡ <b>Subscription:</b> {'ACTIVE' if subscription else 'INACTIVE'}\n"
                    f"🔑 <b>License:</b> {'ACTIVE' if license_record and license_record.active else 'NOT ISSUED'}\n"
                    f"📤 <b>Uploads remaining:</b> {remaining}\n"
                    f"🏅 <b>Membership:</b> {'Premium' if subscription else 'Standard'}")
            title = "PROFILE // MEMBER CARD"
        elif action == "plans":
            body = ("<b>CHOOSE YOUR ACCESS TIER</b>\n\n"
                    "<b>1 Day</b>  •  $35  •  Immediate access\n"
                    "<b>7 Days</b>  •  $100  •  Better value\n"
                    "<b>15 Days</b>  •  $150  •  Extended access\n"
                    "<b>1 Month</b>  •  $250  •  Premium monthly\n"
                    "<b>Permanent</b>  •  $350  •  No expiry\n\n"
                    "Every plan includes secure licensing and 25 uploads per 24 hours.")
            await db.commit()
            await query.message.reply_text(card("PLANS // SECURE ACCESS", body), parse_mode="HTML", reply_markup=plans_keyboard())
            return
        elif action == "upload_info":
            used, remaining, reset = await usage(db, user)
            body = (f"<b>UPLOAD GATEWAY</b>\n\n"
                    f"Status: <b>{'READY' if subscription else 'LOCKED'}</b>\n"
                    f"Quota: <b>{remaining}</b> files remaining  •  {used}/{user.daily_limit} used\n"
                    f"Reset: {date(reset)}\n\n"
                    "Attach an authorized document directly in this chat. Files are validated, queued, processed, and automatically removed after completion.")
            title = "UPLOAD // SECURE INTAKE"
        elif action == "license":
            license_record = await db.scalar(select(License).where(License.user_id == user.id))
            body = display_license(license_record).replace("\n", "\n") if license_record else "No license has been issued yet. Purchase and verify a plan to activate your secure license."
            title = "LICENSE // VAULT"
        elif action == "orders":
            orders = await user_orders(db, user.id)
            rows = [f"<b>#{order.id}</b>  •  {escape(order.file_name)}\n{date(order.created_at)}  •  <code>{order.status.value.upper()}</code>" for order in orders]
            body = "\n\n".join(rows) if rows else "No processed upload orders yet. Your secure activity will appear here."
            title = "ORDERS // HISTORY"
        elif action == "usage":
            used, remaining, reset = await usage(db, user)
            body = f"📊 <b>Today’s usage:</b> {used}/{user.daily_limit}\n⚡ <b>Remaining uploads:</b> {remaining}\n🕐 <b>Reset time:</b> {date(reset)}\n\nQuota renews automatically every 24 hours."
            title = "USAGE // QUOTA"
        elif action == "support":
            body = "📞 <b>Telegram Support</b>\nContact your designated support channel.\n\n🕐 <b>Business hours:</b> 10:00–22:00 UTC\n⚡ <b>Typical response:</b> Under 24 hours\n\nInclude your Telegram ID and Order ID for faster assistance."
            title = "SUPPORT // CLIENT CARE"
        else:
            body = "🌐 <b>Language:</b> English\n🔔 <b>Notifications:</b> Enabled\n🎨 <b>Theme:</b> Cyber Dark\n\nYour settings are securely linked to your Telegram account."
            title = "SETTINGS // PREFERENCES"
        await db.commit()
    await query.message.reply_text(card(title, body), parse_mode="HTML", reply_markup=back_menu())

async def buy(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.callback_query
    query = update.callback_query
    await query.answer()
    plan = (query.data or "").split(":", 1)[1]
    async with SessionLocal() as db:
        user = await _user(db, update)
        payment = await create_payment(db, user, plan, get_settings().payment_currency)
        await db.commit()
    body = (f"💎 <b>Selected plan:</b> {PLAN_LABELS[plan]}\n"
            f"💵 <b>Price:</b> {money(payment.amount_cents)}\n"
            f"🪙 <b>Currency:</b> {escape(payment.currency)}\n"
            f"🌐 <b>Network:</b> Verify with support before sending\n\n"
            f"{value('Order ID', payment.order_id)}\n\n"
            f"{value('Wallet address', get_settings().payment_wallet_address)}\n\n"
            "<b>Instructions</b>\n1. Send the exact amount to the wallet.\n2. Submit your transaction ID.\n3. Wait for verification. Subscription activates only after confirmation.")
    await query.message.reply_text(card("PAYMENT // SECURE CHECKOUT", body), parse_mode="HTML", reply_markup=payment_keyboard())

async def tx(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_message and update.effective_user
    parts = update.effective_message.text.split(maxsplit=2)
    if len(parts) != 3 or not valid_txid(parts[2]):
        await update.effective_message.reply_text(card("TRANSACTION FORMAT", "Use:\n<code>/tx ORDER_ID TRANSACTION_ID</code>\n\nThe transaction ID must be 8–256 valid characters."), parse_mode="HTML", reply_markup=back_menu()); return
    async with SessionLocal() as db:
        user = await _user(db, update)
        payment = await db.scalar(select(Payment).where(Payment.order_id == parts[1], Payment.user_id == user.id))
        if not payment or payment.status != PaymentStatus.PENDING:
            await update.effective_message.reply_text(card("TRANSACTION // NOT FOUND", "No pending payment was found for this Order ID."), parse_mode="HTML", reply_markup=back_menu()); return
        if payment.transaction_id:
            await update.effective_message.reply_text(card("TRANSACTION // ALREADY SUBMITTED", "This payment already has a submitted transaction ID."), parse_mode="HTML", reply_markup=back_menu()); return
        payment.transaction_id = parts[2]; await audit(db, user.telegram_id, "transaction_submitted", payment.order_id)
        try: await db.commit()
        except IntegrityError:
            await db.rollback(); await update.effective_message.reply_text(card("TRANSACTION // DUPLICATE", "This transaction ID is already associated with another payment."), parse_mode="HTML", reply_markup=back_menu()); return
    await update.effective_message.reply_text(card("TRANSACTION // RECEIVED", "Your transaction has been securely submitted.\n\n<b>Status:</b> <code>PENDING VERIFICATION</code>\nYou will be notified after administrator review."), parse_mode="HTML", reply_markup=back_menu())

async def upload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_message and update.effective_user and update.effective_message.document
    message, doc, settings = update.effective_message, update.effective_message.document, get_settings()
    if doc.file_size and doc.file_size > settings.max_upload_mb * 1024 * 1024:
        await message.reply_text(card("UPLOAD // REJECTED", f"File exceeds the <b>{settings.max_upload_mb} MB</b> security limit."), parse_mode="HTML", reply_markup=back_menu())
        return
    
    await message.reply_text(card("UPLOAD // VALIDATING", "<code>●●○</code> Validating file and secure quota…"), parse_mode="HTML")

    async with SessionLocal() as db:
        user = await _user(db, update)
        if user.is_blocked or not await consume_upload(db, user):
            await message.reply_text(card("UPLOAD // ACCESS LOCKED", "An active subscription and remaining daily quota are required before uploading."), parse_mode="HTML", reply_markup=back_menu())
            return
        root = settings.upload_dir / str(user.id); root.mkdir(parents=True, exist_ok=True)
        path = root / f"{uuid.uuid4()}_{safe_filename(doc.file_name or 'upload.bin')}"
        try:
            await (await context.bot.get_file(doc.file_id)).download_to_drive(path)
            order = Order(user_id=user.id, file_name=safe_filename(doc.file_name or 'upload.bin'), file_path=str(path)); db.add(order); await db.flush(); await audit(db, user.telegram_id, "upload_queued", str(order.id)); await db.commit(); await context.application.bot_data["queue"].enqueue(order.id)
        except Exception:
            path.unlink(missing_ok=True); await db.rollback(); raise
    await message.reply_text(card("UPLOAD // PROCESSING", f"<code>●●●</code> Encrypted intake queued successfully.\n\n<b>Order:</b> <code>#{order.id}</code>\n<b>Status:</b> <code>PROCESSING</code>\nYou will receive a completion notification."), parse_mode="HTML", reply_markup=back_menu())

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_message and update.effective_user
    if not is_admin(update.effective_user.id): await update.effective_message.reply_text(card("ACCESS DENIED", "Administrator authorization is required."), parse_mode="HTML"); return
    async with SessionLocal() as db: users, payments, subscriptions = await statistics(db)
    body = f"👥 <b>Users:</b> {users}\n💳 <b>Payments:</b> {payments}\n💎 <b>Subscriptions:</b> {subscriptions}\n\n<code>/confirm ORDER_ID</code>\n<code>/fail ORDER_ID</code>\n<code>/revoke TELEGRAM_ID</code>\n<code>/extend TELEGRAM_ID DAYS</code>\n<code>/broadcast MESSAGE</code>"
    await update.effective_message.reply_text(card("ADMIN // OPERATIONS CENTER", body), parse_mode="HTML")

async def admin_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_message and update.effective_user
    if not is_admin(update.effective_user.id): return
    from app.handlers_admin import perform_admin_action
    await perform_admin_action(update, context)
