import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status

from app.memory.knowledge_sources import (
    KnowledgeSourceBusyError,
    begin_source_deletion,
    delete_knowledge_source_record,
    list_knowledge_sources,
    mark_source_deletion_failed,
)
from app.models.source_models import KnowledgeSourceResponse
from app.vector_db.vector_store import delete_source_documents

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin/sources", tags=["sources"])


@router.get("", response_model=list[KnowledgeSourceResponse])
def get_sources():
    return list_knowledge_sources()


@router.delete(
    "/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_source(source_id: UUID):
    try:
        source = begin_source_deletion(source_id)
    except KnowledgeSourceBusyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except Exception as error:
        logger.exception("Could not start knowledge source deletion")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to start deleting this source.",
        ) from error

    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge source not found.",
        )

    try:
        delete_source_documents(str(source_id))
    except Exception as error:
        logger.exception("Could not delete source vectors")
        try:
            mark_source_deletion_failed(
                source_id,
                "Vector deletion failed. Retry deleting this source.",
            )
        except Exception:
            logger.exception("Could not record the source deletion failure")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not remove this source from the knowledge index. You can retry deletion.",
        ) from error

    try:
        delete_knowledge_source_record(source_id)
    except Exception as error:
        logger.exception("Could not delete source registry record")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Knowledge data was removed, but the source record could not be deleted. Retry the request.",
        ) from error

    return Response(status_code=status.HTTP_204_NO_CONTENT)
