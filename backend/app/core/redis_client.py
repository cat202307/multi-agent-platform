"""Redis 客户端（懒加载单例）。"""

from functools import lru_cache

from app.core.config import settings


@lru_cache(maxsize=1)
def get_redis():
    import redis

    return redis.Redis.from_url(
        settings.redis_url, decode_responses=True
    )
