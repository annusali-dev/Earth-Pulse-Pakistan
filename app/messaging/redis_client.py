import redis

from app.config.settings import settings

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    """One shared client; redis-py reconnects by itself on the next command."""
    global _client
    if _client is None:
        _client = redis.Redis(host=settings.redis_host, port=settings.redis_port, decode_responses=True,
                              socket_connect_timeout=2, socket_timeout=2)
    return _client
