import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from .db import check_database
from .redis_client import check_redis

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("api.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_ok = await run_in_threadpool(check_database)
    redis_ok = await run_in_threadpool(check_redis)
    logger.info("Startup connectivity check: postgres=%s redis=%s", db_ok, redis_ok)
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
async def readiness() -> JSONResponse:
    db_ok = await run_in_threadpool(check_database)
    redis_ok = await run_in_threadpool(check_redis)
    status_code = status.HTTP_200_OK if db_ok and redis_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        {"postgres": "ok" if db_ok else "error", "redis": "ok" if redis_ok else "error"},
        status_code=status_code,
    )
