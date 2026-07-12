"""Administrative authorization policy."""
from app.middleware import is_admin
__all__ = ["is_admin"]
