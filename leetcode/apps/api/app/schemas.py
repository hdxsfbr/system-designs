from typing import Any
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class ProblemListItem(BaseModel):
    slug: str
    title: str
    difficulty: str

    model_config = {"from_attributes": True}


class ProblemDetail(BaseModel):
    slug: str
    title: str
    difficulty: str
    statement_md: str
    stub: Any = Field(..., description="Starter code for the requested language")

    model_config = {"from_attributes": True}


class PaginatedProblemsResponse(BaseModel):
    total: int
    page: int
    limit: int
    items: list[ProblemListItem]


class SubmissionCreate(BaseModel):
    language: str
    code: str


class SubmissionResponse(BaseModel):
    id: UUID
    problem_id: UUID
    language: str
    code: str
    status: str
    verdict: str | None
    runtime_ms: int | None
    stdout: str | None
    stderr: str | None
    attempt_count: int
    last_error: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
