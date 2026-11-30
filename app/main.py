import logging
import os

from fastapi import FastAPI, HTTPException, UploadFile, File
from app.services.document_ingestion import extract_document_text
import requests
from app.models.chat_models import ChatRequest, ChatResponse, WebsiteIngestionRequest, AdminLoginRequest, LeadSubmissionRequest
from app.services.rag_service import generate_rag_answer
from app.memory.chat_memory import initialize_chat_table, initialize_leads_table, save_lead
from app.services.website_ingestion import crawl_website, normalize_url
from app.vector_db.vector_store import store_document
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)

app = FastAPI(
    docs_url="/api/docs",
    openapi_url="/api/openapi.json"
)

@app.on_event("startup")
def startup_event():
    initialize_chat_table()
    initialize_leads_table()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://ai-saas-eta-dusky.vercel.app"
        
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
def read_root():
    return {"status": "healthy"}


@app.post("/api/admin/login")
def admin_login(request: AdminLoginRequest):
    admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
    if request.password != admin_password:
        raise HTTPException(status_code=401, detail="Invalid admin password")
    return {"message": "Login successful", "is_admin": True}

@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        result = generate_rag_answer(request.question, request.session_id)

        return ChatResponse(
            answer=result["answer"],
            session_id=request.session_id,
            show_lead_form=result["show_lead_form"]
        )

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Chat request failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to generate a chat response. Please try again."
        ) from error

    

@app.post("/api/leads")
def submit_lead(request: LeadSubmissionRequest):
    try:
        # Require at least one contact method
        if not request.email and not request.phone:
            raise HTTPException(
                status_code=400,
                detail="Please provide an email address or phone number."
            )

        if not request.consent:
            raise HTTPException(
                status_code=400,
                detail="Consent is required to submit your enquiry."
            )

        lead_id = save_lead(
            session_id=request.session_id,
            name=request.name,
            email=request.email,
            phone=request.phone,
            consent=request.consent
        )

        return {
            "message": "Your enquiry has been submitted successfully.",
            "lead_id": lead_id
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:
        logger.exception("Lead submission failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to submit your enquiry. Please try again."
        ) from error

        
@app.post("/api/upload-document")
async def upload_document(file: UploadFile = File(...)):
    try:
        file_content = await file.read()

        document = extract_document_text(
            file.filename or "",
            file_content
        )

        if not document["content"].strip():
            raise HTTPException(
                status_code=400,
                detail="No extractable text found in the uploaded file."
            )

        total_chunks = store_document(document)

        return {
    "message": "Document uploaded and stored successfully!",
    "filename": document["filename"],
    "total_chunks_stored": total_chunks,
    "document": {
        "filename": document["filename"],
        "content": document["content"],
        "source_type": document.get("source_type", "document")
    }
}

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    finally:
        await file.close()
