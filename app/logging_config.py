import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from app.config import get_settings
def configure_logging() -> None:
    settings=get_settings(); Path("logs").mkdir(exist_ok=True)
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s", handlers=[logging.StreamHandler(), RotatingFileHandler("logs/bot.log",maxBytes=5_000_000,backupCount=5,encoding="utf-8")])
    # httpx logs full Telegram request URLs, which contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
