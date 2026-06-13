import time
from collections.abc import AsyncGenerator

from fastapi import HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import SessionLocal

_rate_limit_store: dict[str, list[float]] = {}


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides an async SQLAlchemy session.
    Ensures rollback on exception and automatic session closing.
    """
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def verify_api_key(request: Request) -> None:
    """
    Validates the API key when API_KEY is configured.
    """
    if not settings.API_KEY:
        return

    api_key = request.headers.get(settings.API_KEY_HEADER_NAME)
    if api_key != settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
        )


async def rate_limit(request: Request) -> None:
    """
    Applies a simple in-memory fixed-window rate limit for local deployments.
    """
    if settings.RATE_LIMIT_REQUESTS <= 0:
        return

    client_host = request.client.host if request.client else "unknown"
    api_key = request.headers.get(settings.API_KEY_HEADER_NAME)
    key = api_key or client_host
    now = time.monotonic()
    window_start = now - settings.RATE_LIMIT_WINDOW_SECONDS

    recent_requests = [
        timestamp
        for timestamp in _rate_limit_store.get(key, [])
        if timestamp >= window_start
    ]

    if len(recent_requests) >= settings.RATE_LIMIT_REQUESTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again later.",
        )

    recent_requests.append(now)
    _rate_limit_store[key] = recent_requests
