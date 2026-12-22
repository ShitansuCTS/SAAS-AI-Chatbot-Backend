import logging

from fastapi import APIRouter, HTTPException, Query

from app.memory.chat_memory import (
    get_chat_session_messages,
    list_chat_sessions,
    has_submitted_lead,

)
from app.models.chat_models import (
    ChatRequest,
    ChatResponse,
    ChatSessionDetail,
    ChatSessionSummary,
)
from app.services.chat.rag_service import generate_rag_answer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        if not has_submitted_lead(
            request.session_id,
            visitor_id=request.visitor_id,
        ):
            raise HTTPException(
                status_code=403,
                detail="Please submit the lead form before starting the chat."
        )
        result = generate_rag_answer(request.question, request.session_id)

        return ChatResponse(
            answer=result["answer"],
            session_id=request.session_id,
            # show_lead_form=result["show_lead_form"],
            suggested_questions=result["suggested_questions"],
            sources=result["sources"]        # This connects the source URLs collected in rag_service.py to your API response.

        )

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Chat request failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to generate a chat response. Please try again."
        ) from error


@router.get("/chat/sessions", response_model=list[ChatSessionSummary])
def get_sessions(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    try:
        return list_chat_sessions(limit=limit, offset=offset)
    except Exception as error:
        logger.exception("Could not retrieve chat sessions")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve chat sessions.",
        ) from error


@router.get(
    "/chat/sessions/{session_id}",
    response_model=ChatSessionDetail,
)
def get_session(session_id: str):
    try:
        messages = get_chat_session_messages(session_id)
    except Exception as error:
        logger.exception("Could not retrieve chat session %s", session_id)
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve this chat session.",
        ) from error

    if not messages:
        raise HTTPException(
            status_code=404,
            detail="Chat session not found.",
        )

    return {"session_id": session_id, "messages": messages}
