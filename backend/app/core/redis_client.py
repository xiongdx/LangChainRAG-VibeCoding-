"""Redis 客户端连接池 — 短超时，不可用时自动跳过并缓存状态"""

import redis.asyncio as aioredis
from app.config import get_settings

settings = get_settings()

# 全局 Redis 连接池 — 短超时避免阻塞
redis_pool = aioredis.ConnectionPool.from_url(
    settings.redis_url,
    max_connections=10,
    decode_responses=True,
    socket_connect_timeout=1,
    socket_timeout=1,
)

# 缓存 Redis 可用状态，避免每次请求都重试
_redis_available: bool | None = None  # None=未检测, True=可用, False=不可用


async def get_redis() -> aioredis.Redis | None:
    """获取 Redis 客户端，不可用或已检测到不可用则返回 None"""
    global _redis_available
    if _redis_available is False:
        return None

    try:
        client = aioredis.Redis(connection_pool=redis_pool)
        if _redis_available is None:
            await client.ping()
        _redis_available = True
        return client
    except Exception:
        _redis_available = False
        return None


async def close_redis():
    try:
        await redis_pool.disconnect()
    except Exception:
        pass
