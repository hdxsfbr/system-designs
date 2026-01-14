import logging
import uuid
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import check_database, get_session
from .models import Problem, Submission
from .redis_client import DLQ_STREAM_NAME, STREAM_NAME, check_redis, get_redis_client
from .schemas import (
    PaginatedProblemsResponse,
    ProblemDetail,
    ProblemListItem,
    SubmissionCreate,
    SubmissionResponse,
)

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


@app.get("/problems", response_model=PaginatedProblemsResponse)
def list_problems(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> PaginatedProblemsResponse:
    offset = (page - 1) * limit
    total = session.execute(select(func.count()).select_from(Problem)).scalar_one()
    results = (
        session.execute(
            select(Problem).order_by(Problem.created_at).offset(offset).limit(limit)
        )
        .scalars()
        .all()
    )
    items = [ProblemListItem.model_validate(result) for result in results]
    return PaginatedProblemsResponse(total=total, page=page, limit=limit, items=items)


@app.get("/problems/{slug}", response_model=ProblemDetail)
def get_problem_detail(
    slug: str,
    language: str = Query("python"),
    session: Session = Depends(get_session),
) -> ProblemDetail:
    problem = session.execute(select(Problem).where(Problem.slug == slug)).scalar_one_or_none()
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    stubs = problem.stubs or {}
    if language not in stubs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Stub for requested language is not available"
        )

    return ProblemDetail(
        slug=problem.slug,
        title=problem.title,
        difficulty=problem.difficulty,
        statement_md=problem.statement_md,
        stub=stubs[language],
    )


@app.post("/problems/{slug}/submit", response_model=SubmissionResponse, status_code=status.HTTP_201_CREATED)
def submit_solution(
    slug: str,
    payload: SubmissionCreate,
    session: Session = Depends(get_session),
) -> SubmissionResponse:
    problem = session.execute(select(Problem).where(Problem.slug == slug)).scalar_one_or_none()
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    if payload.language.lower() != "python":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only python submissions are supported")

    submission = Submission(
        problem_id=problem.id,
        language="python",
        code=payload.code,
        status="queued",
    )
    session.add(submission)
    session.commit()
    session.refresh(submission)

    client = get_redis_client()
    client.xadd(STREAM_NAME, {"submission_id": str(submission.id)})

    return SubmissionResponse.model_validate(submission)


@app.get("/submissions/{submission_id}", response_model=SubmissionResponse)
def get_submission(submission_id: uuid.UUID, session: Session = Depends(get_session)) -> SubmissionResponse:
    submission = session.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    return SubmissionResponse.model_validate(submission)


@app.get("/admin/dlq")
def get_dlq(limit: int = Query(50, ge=1, le=200)) -> dict[str, list[dict[str, str | int | None]]]:
    client = get_redis_client()
    entries = client.xrevrange(DLQ_STREAM_NAME, count=limit)
    items: list[dict[str, str | int | None]] = []
    for entry_id, data in entries:
        items.append(
            {
                "id": entry_id,
                "submission_id": data.get("submission_id"),
                "reason": data.get("reason"),
                "attempt_count": int(data.get("attempt_count", 0)) if data.get("attempt_count") is not None else None,
            }
        )
    return {"items": items}
