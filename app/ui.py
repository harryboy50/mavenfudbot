"""Premium Telegram presentation primitives for Maven Fud Bot."""
from __future__ import annotations
from datetime import UTC, datetime
from html import escape
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

LINE = "━━━━━━━━━━━━━━━━━━━━━━"
PLAN_LABELS = {"1d": "1 Day", "7d": "7 Days", "15d": "15 Days", "month": "1 Month", "permanent": "Permanent"}

def card(title: str, body: str, footer: str = "🟢 <b>MAVEN FUD BOT</b>  •  Secure Digital Platform") -> str:
    return f"{LINE}\n<b>{title}</b>\n{LINE}\n\n{body}\n\n{LINE}\n{footer}"

def value(label: str, content: object) -> str:
    return f"<b>{label}</b>\n<code>{escape(str(content))}</code>"

def money(cents: int, currency: str = "USD") -> str:
    return f"{currency} ${cents / 100:,.0f}"

def date(value: datetime | None) -> str:
    return "Permanent" if value is None else value.astimezone(UTC).strftime("%d %b %Y • %H:%M UTC")

def remaining_days(expires_at: datetime | None) -> str:
    if expires_at is None: return "Permanent"
    return f"{max(0, (expires_at - datetime.now(UTC)).days)} days"

def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👤  My Profile", callback_data="profile"), InlineKeyboardButton("💳  Buy Plan", callback_data="plans")],
        [InlineKeyboardButton("📤  Upload File", callback_data="upload_info"), InlineKeyboardButton("🔑  My License", callback_data="license")],
        [InlineKeyboardButton("📜  Order History", callback_data="orders"), InlineKeyboardButton("📊  Usage", callback_data="usage")],
        [InlineKeyboardButton("📞  Support", callback_data="support"), InlineKeyboardButton("⚙️  Settings", callback_data="settings")],
    ])

def back_menu(cb: str = "home") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("◀️  Main Menu", callback_data=cb)]])

def plans_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("1 Day  •  $35", callback_data="buy:1d"), InlineKeyboardButton("7 Days  •  $100", callback_data="buy:7d")],
        [InlineKeyboardButton("15 Days  •  $150", callback_data="buy:15d"), InlineKeyboardButton("1 Month  •  $250", callback_data="buy:month")],
        [InlineKeyboardButton("♾️ Permanent  •  $350", callback_data="buy:permanent")],
        [InlineKeyboardButton("◀️  Main Menu", callback_data="home")],
    ])

def payment_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📋 Copy Wallet Address", callback_data="copy_address"), InlineKeyboardButton("🧾 Submit Transaction", callback_data="tx_help")],
        [InlineKeyboardButton("✖️ Cancel", callback_data="home")],
    ])
