import logging

from fastapi import APIRouter, HTTPException

from app.memory.knowledge_sources import (
    KnowledgeSourceBusyError,
    begin_source_ingestion,
    mark_source_failed,
    mark_source_ready,
)
from app.models.chat_models import WebsiteIngestionRequest
from app.services.sources.website_ingestion import (
    crawl_website,
    normalize_url,
    validate_public_url,
)
from app.vector_db.vector_store import delete_source_documents, store_document

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin/sources", tags=["sources"])


@router.post("/websites", status_code=201)
def ingest_website(request: WebsiteIngestionRequest):
    start_url = normalize_url(str(request.url))

    try:
        validate_public_url(start_url)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    try:
        source = begin_source_ingestion(
            name=start_url,
            source_type="website",
            source_key=start_url,
        )
    except KnowledgeSourceBusyError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except Exception as error:
        logger.exception("Could not register website source")
        raise HTTPException(
            status_code=500,
            detail="Unable to register the website source."
        ) from error

    pages = []
    pages_failed = 0
    replacement_started = False

    try:
        pages, pages_failed = crawl_website(
            start_url,
            max_pages=request.max_pages,
        )

        if not pages:
            mark_source_failed(
                source["id"],
                "No readable pages could be crawled from this website.",
                pages_failed=pages_failed,
            )
            raise HTTPException(
                status_code=502,
                detail="No readable pages could be crawled from this website."
            )

        delete_source_documents(str(source["id"]))
        replacement_started = True

        chunks_stored = 0
        for page in pages:
            page["source_id"] = str(source["id"])
            chunks_stored += store_document(page)

        if chunks_stored == 0:
            raise ValueError("The crawled pages contained no searchable text.")

        source = mark_source_ready(
            source_id=source["id"],
            chunks_stored=chunks_stored,
            pages_crawled=len(pages),
            pages_failed=pages_failed,
        )

        return {
            "message": "Website crawled and stored successfully.",
            "source": source,
            "pages_crawled": len(pages),
            "pages_failed": pages_failed,
            "chunks_stored": chunks_stored,
        }

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Website ingestion failed")
        cleanup_succeeded = True
        if replacement_started:
            try:
                delete_source_documents(str(source["id"]))
            except Exception:
                cleanup_succeeded = False
                logger.exception("Could not clean up partially stored website chunks")

        mark_source_failed(
            source["id"],
            "Website ingestion failed. Check the backend logs for details.",
            chunks_stored=0 if replacement_started and cleanup_succeeded else None,
            pages_crawled=(
                0 if replacement_started and cleanup_succeeded else None
            ),
            pages_failed=pages_failed,
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to ingest the website."
        ) from error
