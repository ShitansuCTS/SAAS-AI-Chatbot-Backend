from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class QuestionAnswerRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=10000)

    @field_validator("question", "answer")
    @classmethod
    def require_nonblank_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field must not be blank.")
        return value


class KnowledgeSourceResponse(BaseModel):
    id: UUID
    name: str
    source_type: str
    status: Literal["processing", "ready", "failed", "deleting"]
    chunks_stored: int
    pages_crawled: int = 0
    pages_failed: int = 0
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
