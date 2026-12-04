import logging

from fastapi import APIRouter, HTTPException

from app.models.chat_models import ChatRequest, ChatResponse
from app.services.chat.rag_service import generate_rag_answer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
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
