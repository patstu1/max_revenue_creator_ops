"""API rate limits (SlowAPI). Disable via RATE_LIMIT_ENABLED=false in .env."""

from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings

limiter = Limiter(
    key_func=get_remote_address,
    enabled=bool(settings.RATE_LIMIT_ENABLED),
    default_limits=["2000/minute"],
)
