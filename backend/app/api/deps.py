"""
Shared FastAPI dependencies injected into route handlers.
"""

from __future__ import annotations

from functools import lru_cache

from app.config.settings import Settings, get_settings
from app.core.auth import TokenManager


# Singleton token manager — created once, reused across requests.
_token_manager: TokenManager | None = None


def get_token_manager() -> TokenManager:
    """Return the shared TokenManager instance."""
    global _token_manager
    if _token_manager is None:
        _token_manager = TokenManager(get_settings())
    return _token_manager
