from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Validated runtime configuration sourced only from environment variables."""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    bot_token: str
    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    fernet_key: str
    admin_telegram_ids: str = ""
    payment_wallet_address: str
    payment_currency: str = "USDT"
    max_upload_mb: int = 20
    upload_dir: Path = Path("uploads")
    log_level: str = "INFO"
    @property
    def admins(self) -> set[int]:
        return {int(value.strip()) for value in self.admin_telegram_ids.split(",") if value.strip().isdigit()}
    @property
    def has_invalid_admin_ids(self) -> bool:
        """True when the administrator setting contains a username or malformed ID."""
        return any(value.strip() and not value.strip().isdigit() for value in self.admin_telegram_ids.split(","))

@lru_cache
def get_settings() -> Settings: return Settings()
