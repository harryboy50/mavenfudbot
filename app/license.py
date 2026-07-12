"""License-domain helpers kept independent from Telegram transport."""
from datetime import UTC, datetime
from app.models import License
from app.security import decrypt

def display_license(license_record: License) -> str:
    status = "Active" if license_record.active and (license_record.expires_at is None or license_record.expires_at > datetime.now(UTC)) else "Expired or revoked"
    return f"License: {decrypt(license_record.encrypted_key)}\nStatus: {status}\nExpires: {license_record.expires_at or 'Permanent'}"
