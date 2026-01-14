import logging
from redis import Redis
from .settings import get_settings

logger = logging.getLogger("api.redis")
STREAM_NAME = "submission_jobs"
DLQ_STREAM_NAME = "submission_jobs_dlq"
_redis_client: Redis | None = None


def get_redis_client() -> Redis:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


def check_redis() -> bool:
    client = get_redis_client()
    try:
        client.ping()
        logger.info("Redis connectivity check succeeded")
        return True
    except Exception:
        logger.exception("Redis connectivity check failed")
        return False
