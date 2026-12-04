import logging
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.memory.knowledge_sources import (
    KnowledgeSourceBusyError,
    begin_source_ingestion,
    mark_source_failed,
    mark_source_ready,
)
from app.services.sources.document_ingestion import extract_document_text
from app.vector_db.vector_store import store_document

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["documents"])


@router.post("/upload-document")
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename or ""
    source = None

    try:
        if not filename:
            raise HTTPException(
                status_code=400,
                detail="A filename is required."
            )

        try:
            source = begin_source_ingestion(
                name=filename,
                source_type=Path(filename).suffix.lower().lstrip(".") or "unknown",
                source_key=filename,
            )
        except KnowledgeSourceBusyError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except Exception as error:
            logger.exception("Could not register document source")
            raise HTTPException(
                status_code=500,
                detail="Unable to register the uploaded document."
            ) from error

        file_content = await file.read()

        document = extract_document_text(
            filename,
            file_content
        )

        if not document["content"].strip():
            raise ValueError("No extractable text found in the uploaded file.")

        document["source_id"] = str(source["id"])
        total_chunks = store_document(document)
        if total_chunks == 0:
            raise ValueError("No searchable text chunks were created.")

        source = mark_source_ready(source["id"], total_chunks)

        return {
            "message": "Document uploaded and stored successfully!",
            "filename": document["filename"],
            "total_chunks_stored": total_chunks,
            "source": source,
            "document": {
                "filename": document["filename"],
                "content": document["content"],
                "source_type": document.get("source_type", "document")
            }
        }

    except ValueError as error:
        if source is not None:
            mark_source_failed(source["id"], str(error))
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Document upload failed")
        if source is not None:
            mark_source_failed(source["id"], "Document processing failed.")
        raise HTTPException(
            status_code=500,
            detail="Unable to process the uploaded document."
        ) from error
    finally:
        await file.close()
