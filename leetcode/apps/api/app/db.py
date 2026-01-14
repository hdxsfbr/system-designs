import logging
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from .settings import get_settings

logger = logging.getLogger("api.db")
_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
    return _engine


def check_database() -> bool:
    engine = get_engine()
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        logger.info("Postgres connectivity check succeeded")
        return True
    except Exception:
        logger.exception("Postgres connectivity check failed")
        return False
