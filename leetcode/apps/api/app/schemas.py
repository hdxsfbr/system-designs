from typing import Any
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
