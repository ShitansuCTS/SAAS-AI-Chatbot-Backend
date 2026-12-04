
from uuid import uuid4

from pydantic import BaseModel, HttpUrl, Field

class ChatRequest(BaseModel):
    question: str 
    session_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Reuse this ID to continue the same chat session."
    )


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    show_lead_form: bool = False

 
class WebsiteIngestionRequest(BaseModel):
    url: HttpUrl
    max_pages: int = Field(default=10, ge=1, le=20)


class AdminLoginRequest(BaseModel):
    password: str
class LeadSubmissionRequest(BaseModel):
    session_id: str
    name: str
    email: str | None = None
    phone: str | None = None
    consent: bool
