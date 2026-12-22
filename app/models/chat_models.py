
from uuid import uuid4

from datetime import datetime

from pydantic import BaseModel, HttpUrl, Field

class ChatRequest(BaseModel):
    question: str 
    session_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Reuse this ID to continue the same chat session."
    )
    visitor_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Persistent widget visitor ID used to verify lead submission."
    )
class ChatSource(BaseModel):
    title: str
    url: HttpUrl

class ChatResponse(BaseModel):
    answer: str
    session_id: str
    show_lead_form: bool = False
    suggested_questions: list[str] = Field(default_factory=list)
    sources: list[ChatSource] = Field(default_factory=list)

 
class ChatSessionSummary(BaseModel):
    session_id: str
    title: str
    last_question: str
    last_answer: str
    message_count: int
    last_message_at: datetime


class ChatSessionMessage(BaseModel):
    id: int
    question: str
    answer: str
    created_at: datetime


class ChatSessionDetail(BaseModel):
    session_id: str
    messages: list[ChatSessionMessage]


class WebsiteIngestionRequest(BaseModel):
    url: HttpUrl
    max_pages: int = Field(default=10, ge=1, le=20)


class AdminLoginRequest(BaseModel):
    password: str
class LeadSubmissionRequest(BaseModel):
    session_id: str
    visitor_id: str | None = Field(default=None, min_length=1, max_length=255)
    name: str
    email: str | None = None
    phone: str | None = None
    consent: bool


class LeadStatusResponse(BaseModel):
    has_submitted_lead: bool


class LeadResponse(BaseModel):
    name: str
    email: str | None = None
    phone: str | None = None
    session_id: str
    consent: bool
    status: str
    created_at: datetime
