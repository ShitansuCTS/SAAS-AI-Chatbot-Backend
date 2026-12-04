import logging
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from app.memory.knowledge_sources import (
    KnowledgeSourceBusyError,
    begin_source_ingestion,
    mark_source_failed,
    mark_source_ready,
)
from app.models.source_models import QuestionAnswerRequest
from app.services.sources.qa_ingestion import ingest_question_answer
from app.vector_db.vector_store import delete_source_documents

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin/sources", tags=["sources"])


@router.post("/qa", status_code=201)
def add_question_answer(request: QuestionAnswerRequest):
    try:
        source = begin_source_ingestion(
            name=request.question,
            source_type="qa",
            source_key=f"manual-qa:{uuid4()}",
        )
    except KnowledgeSourceBusyError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except Exception as error:
        logger.exception("Could not register manual Q&A source")
        raise HTTPException(
            status_code=500,
            detail="Unable to register the question and answer.",
        ) from error

    try:
        chunks_stored = ingest_question_answer(
            question=request.question,
            answer=request.answer,
            source_id=str(source["id"]),
        )
        if chunks_stored == 0:
            raise RuntimeError("No searchable text chunks were created.")

        source = mark_source_ready(source["id"], chunks_stored)
        return {
            "message": "Question and answer added successfully.",
            "source": source,
            "chunks_stored": chunks_stored,
        }
    except Exception as error:
        logger.exception("Manual Q&A ingestion failed")
        try:
            delete_source_documents(str(source["id"]))
        except Exception:
            logger.exception("Could not clean up partially stored Q&A chunks")

        mark_source_failed(
            source["id"],
            "Question and answer processing failed. Check the backend logs.",
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to save the question and answer.",
        ) from error
