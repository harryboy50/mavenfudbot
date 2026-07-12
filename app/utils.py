"""Small shared utilities."""
from datetime import UTC, datetime
def utcnow() -> datetime: return datetime.now(UTC)
