"""Administrative mutations separated from UI navigation."""
from __future__ import annotations
from datetime import UTC, datetime, timedelta
from html import escape
from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select
from app.database import SessionLocal
from app.models import License, Payment, PaymentStatus, User, Subscription
from app.services import PLANS, audit, confirm_payment
from app.ui import back_menu, card
from app.security import encrypt, license_key

async def handle_admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles all callbacks prefixed with 'admin:'."""
    assert update.callback_query and update.effective_user
    query = update.callback_query
    await query.answer()
    action, *payload = (query.data or "").split(":", 2)

    if action == "admin":
        if not payload or payload[0] == "home":
            # This could be a refresh or main menu for admin, not implemented as per request.
            # For now, we just acknowledge.
            return

        if payload[0] == "user_manager":
            await query.message.reply_text(card("❖ ADMIN // USER MANAGER ❖", "Please reply to this message with the numeric Telegram ID of the user you wish to manage.", "Enter a valid Telegram user ID."), parse_mode="HTML")
            return

        if payload[0] == "find_user":
            user_id = int(payload[1])
            await _display_user_management_panel(query.message, user_id)
            return

        if payload[0] == "add_sub_plan_select":
            user_id = int(payload[1])
            await query.message.edit_text(card("❖ ADMIN // ADD SUBSCRIPTION ❖", f"Select a plan to grant to user <code>{user_id}</code>.", "The subscription will be activated immediately."), parse_mode="HTML", reply_markup=admin_add_sub_plans_menu(user_id))
            return

        if payload[0] == "add_sub_confirm":
            user_id, plan = int(payload[1]), payload[2]
            duration = PLANS[plan][1]
            expires_at = "Permanent" if duration is None else (datetime.now(UTC) + duration).strftime('%d %b %Y')
            body = (f"{value('User ID', user_id)}\n"
                    f"{value('Plan', PLAN_LABELS[plan])}\n"
                    f"{value('Expires On', expires_at)}\n\n"
                    "Confirming will immediately activate this subscription and notify the user.")
            await query.message.edit_text(card("❖ ADMIN // CONFIRM ACTION ❖", body, "This action will be logged."), parse_mode="HTML", reply_markup=admin_add_sub_confirm_menu(user_id, plan))
            return

        if payload[0] == "add_sub_execute":
            user_id, plan = int(payload[1]), payload[2]
            async with SessionLocal() as db:
                user = await db.scalar(select(User).where(User.telegram_id == user_id))
                if not user:
                    await query.message.edit_text(card("❖ ERROR ❖", "User not found.", "Action cancelled."), parse_mode="HTML", reply_markup=back_menu("admin:find_user"))
                    return

                duration = PLANS[plan][1]
                now = datetime.now(UTC)
                expires = None if duration is None else now + duration

                # Create subscription
                sub = Subscription(user_id=user.id, plan=plan, expires_at=expires, active=True)
                db.add(sub)

                # Create or update license
                lic = await db.scalar(select(License).where(License.user_id == user.id))
                if lic:
                    lic.active = True
                    lic.expires_at = expires
                else:
                    db.add(License(user_id=user.id, encrypted_key=encrypt(license_key()), expires_at=expires, active=True))

                await audit(db, update.effective_user.id, "manual_subscription_add", f"user:{user_id}, plan:{plan}")
                await db.commit()

            # Notify user
            expiry_str = "Permanent" if expires is None else expires.strftime('%d %b %Y %H:%M UTC')
            user_msg = card("❖ SUBSCRIPTION ACTIVATED ❖", f"An administrator has activated a new subscription for your account.\n\n{value('Plan', PLAN_LABELS[plan])}\n{value('Expires', expiry_str)}\n{value('Status', '🟢 ACTIVE')}", "Welcome to premium access.")
            try:
                await context.bot.send_message(user_id, user_msg, parse_mode="HTML")
            except Exception as e:
                pass # User may have blocked the bot

            await query.message.edit_text(card("❖ SUCCESS ❖", f"Subscription <b>{PLAN_LABELS[plan]}</b> has been activated for user <code>{user_id}</code>.", "User has been notified."), parse_mode="HTML")
            await _display_user_management_panel(query.message, user_id) # Refresh panel
            return

async def handle_admin_user_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles the admin's reply with a user ID."""
    assert update.effective_message and update.effective_message.reply_to_message
    if not update.effective_message.text or not update.effective_message.text.isdigit():
        await update.effective_message.reply_text(card("❖ INVALID INPUT ❖", "Please provide a valid numeric Telegram ID.", "Try again."), parse_mode="HTML")
        return
    user_id = int(update.effective_message.text)
    await _display_user_management_panel(update.effective_message, user_id)

async def perform_admin_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_message and update.effective_user
    pieces = update.effective_message.text.split(maxsplit=1); command = pieces[0].split("@", 1)[0]; args = pieces[1].split(maxsplit=1) if len(pieces) == 2 else []
    async with SessionLocal() as db:
        if command == "/confirm" and args:
            payment = await db.scalar(select(Payment).where(Payment.order_id == args[0]))
            if not payment or not payment.transaction_id:
                await update.effective_message.reply_text(card("❖ NOT READY ❖", "Payment not found or transaction ID has not been submitted by the user.", "Action aborted."), parse_mode="HTML"); return
            if payment.status != PaymentStatus.PENDING:
                await update.effective_message.reply_text(card("❖ INVALID STATE ❖", f"Payment is not pending. Current status: <code>{payment.status.value.upper()}</code>", "Action aborted."), parse_mode="HTML"); return

            subscription = await confirm_payment(db, payment, update.effective_user.id); user = await db.get(User, payment.user_id); await db.commit()
            
            expiry_str = "Permanent" if subscription.expires_at is None else subscription.expires_at.strftime('%d %b %Y %H:%M UTC')
            user_msg = card("❖ SUBSCRIPTION ACTIVATED ❖", f"Your payment has been confirmed and your subscription is now active.\n\n{value('Plan', PLAN_LABELS.get(subscription.plan, 'N/A'))}\n{value('Expires', expiry_str)}\n{value('Status', '🟢 ACTIVE')}", "Thank you for your purchase.")
            await context.bot.send_message(user.telegram_id, card("SUBSCRIPTION // ACTIVATED", f"✅ <b>{subscription.plan}</b> access is now active.\n📅 Expiry: {subscription.expires_at or 'Permanent'}"), parse_mode="HTML")

            await update.effective_message.reply_text(card("PAYMENT // CONFIRMED", "Subscription and license have been activated."), parse_mode="HTML"); return

        if command == "/fail" and args:
            payment = await db.scalar(select(Payment).where(Payment.order_id == args[0]))
            if not payment or payment.status != PaymentStatus.PENDING:
                await update.effective_message.reply_text(card("❖ NOT FOUND ❖", "No pending payment matches this order ID.", "Action aborted."), parse_mode="HTML"); return
            payment.status = PaymentStatus.FAILED; await db.commit(); await update.effective_message.reply_text(card("PAYMENT // FAILED", "Payment status updated."), parse_mode="HTML"); return

        if command == "/revoke" and args and args[0].isdigit():
            user_id_to_revoke = int(args[0])
            user = await db.scalar(select(User).where(User.telegram_id == user_id_to_revoke))
            if not user:
                await update.effective_message.reply_text(card("❖ USER NOT FOUND ❖", f"No user found with ID <code>{user_id_to_revoke}</code>.", "Action aborted."), parse_mode="HTML"); return
            
            # Revoke active subscriptions
            active_subs = (await db.scalars(select(Subscription).where(Subscription.user_id == user.id, Subscription.active == True))).all()
            for sub in active_subs: sub.active = False
            
            # Revoke license
            license_record = await db.scalar(select(License).where(License.user_id == user.id))
            if license_record: license_record.active = False
            
            await audit(db, update.effective_user.id, "license_revoked", args[0]); await db.commit(); await update.effective_message.reply_text(card("LICENSE // REVOKED", "License has been securely revoked."), parse_mode="HTML"); return

        if command == "/extend" and len(args) == 2 and args[0].isdigit() and args[1].isdigit():
            user_id_to_extend, days = int(args[0]), int(args[1])
            user = await db.scalar(select(User).where(User.telegram_id == user_id_to_extend))
            if not user:
                await update.effective_message.reply_text(card("❖ USER NOT FOUND ❖", f"No user found with ID <code>{user_id_to_extend}</code>.", "Action aborted."), parse_mode="HTML"); return

            license_record = user and await db.scalar(select(License).where(License.user_id == user.id))
            if not license_record or license_record.expires_at is None: await update.effective_message.reply_text(card("LICENSE // UNAVAILABLE", "A non-permanent license is required."), parse_mode="HTML"); return
            license_record.expires_at += timedelta(days=int(args[1])); await db.commit(); await update.effective_message.reply_text(card("LICENSE // EXTENDED", "License validity has been extended."), parse_mode="HTML"); return

        if command == "/broadcast" and args:
            recipients = list((await db.scalars(select(User).where(User.is_blocked.is_(False)))).all()); await audit(db, update.effective_user.id, "broadcast", f"recipients={len(recipients)}"); await db.commit()
            delivered = 0
            for user in recipients:
                try: await context.bot.send_message(user.telegram_id, card("SYSTEM // ANNOUNCEMENT", args[0]), parse_mode="HTML", disable_web_page_preview=True); delivered += 1
                except Exception: pass
            await update.effective_message.reply_text(card("BROADCAST // COMPLETE", f"Delivered to <b>{delivered}/{len(recipients)}</b> members."), parse_mode="HTML"); return

    await update.effective_message.reply_text(card("ADMIN // COMMAND FORMAT", "Check the command and its required arguments."), parse_mode="HTML", reply_markup=back_menu())
