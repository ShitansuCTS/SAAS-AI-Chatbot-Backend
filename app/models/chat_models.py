
from pydantic import BaseModel, HttpUrl, Field

class ChatRequest(BaseModel):
    question: str 
    session_id: str = "default"


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    show_lead_form: bool = False

 
class WebsiteIngestionRequest(BaseModel):
    url: HttpUrl
    max_pages: int | None = None


class AdminLoginRequest(BaseModel):
    password: str
class LeadSubmissionRequest(BaseModel):
    session_id: str
    name: str
    email: str | None = None
    phone: str | None = None
    consent: bool
