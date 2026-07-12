"""Cryptographic and input-safety helpers."""
import logging
import re
import secrets
from cryptography.fernet import Fernet
from app.config import get_settings

_TXID = re.compile(r"^[A-Za-z0-9_-]{8,256}$")
log = logging.getLogger(__name__)
def cipher() -> Fernet: return Fernet(get_settings().fernet_key.encode())
def encrypt(value: str) -> str: return cipher().encrypt(value.encode()).decode()
def decrypt(value: str) -> str: return cipher().decrypt(value.encode()).decode()
def license_key() -> str:
    return "MVN-" + "-".join(secrets.token_urlsafe(6).upper() for _ in range(4))
def valid_txid(value: str) -> bool: return bool(_TXID.fullmatch(value))
def safe_filename(name: str) -> str:
    name = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)[:180] or "upload.bin"
