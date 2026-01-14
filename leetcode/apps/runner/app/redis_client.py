import logging
from redis import Redis
from redis.exceptions import ResponseError
from .settings import get_settings

logger = logging.getLogger("runner.redis")
STREAM_NAME = "submission_jobs"
DLQ_STREAM_NAME = "submission_jobs_dlq"
GROUP_NAME = "runner-group"
CONSUMER_NAME = "runner"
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


def ensure_consumer_group() -> None:
    client = get_redis_client()
    try:
        client.xgroup_create(name=STREAM_NAME, groupname=GROUP_NAME, id="0-0", mkstream=True)
        logger.info("Created Redis stream group '%s' on '%s'", GROUP_NAME, STREAM_NAME)
    except ResponseError as exc:
        if "BUSYGROUP" in str(exc):
            logger.info("Redis stream group '%s' already exists", GROUP_NAME)
        else:
            logger.exception("Failed to create Redis consumer group")
            raise
