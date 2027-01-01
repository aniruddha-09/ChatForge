"""Redis caching with graceful fallback."""

import json
import logging
from typing import Any, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

_redis = None


async def _get_redis():
    """Lazy Redis connection."""
    global _redis
    if _redis is None and settings.redis_url:
        try:
            import redis.asyncio as aioredis

            _redis = aioredis.from_url(
                settings.redis_url, decode_responses=True, socket_timeout=2
            )
            await _redis.ping()
            logger.info("Redis connected")
        except Exception as e:
            logger.warning(f"Redis unavailable: {e}")
            _redis = None
    return _redis


async def cache_get(key: str) -> Optional[Any]:
    """Get cached value."""
    r = await _get_redis()
    if not r:
        return None
    try:
        val = await r.get(f"chatforge:{key}")
        return json.loads(val) if val else None
    except Exception:
        return None


async def cache_set(key: str, value: Any, ttl: Optional[int] = None) -> bool:
    """Set cached value."""
    r = await _get_redis()
    if not r:
        return False
    try:
        await r.set(
            f"chatforge:{key}",
            json.dumps(value, default=str),
            ex=ttl or settings.cache_ttl,
        )
        return True
    except Exception:
        return False


async def cache_delete(key: str) -> bool:
    """Delete cached value."""
    r = await _get_redis()
    if not r:
        return False
    try:
        await r.delete(f"chatforge:{key}")
        return True
    except Exception:
        return False


async def cache_close():
    """Close Redis connection."""
    global _redis
    if _redis:
        await _redis.close()
        _redis = None
