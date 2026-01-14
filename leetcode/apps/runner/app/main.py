import logging
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from .redis_client import check_redis

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("runner.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("runner started")
    redis_ok = await run_in_threadpool(check_redis)
    logger.info("Startup Redis connectivity: %s", redis_ok)
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def main() -> None:
    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=False)


if __name__ == "__main__":
    main()
