import logging

from fastapi import APIRouter, HTTPException, Query

from app.memory.chat_memory import (
    has_submitted_lead,
    list_leads,
    save_lead,
)
from app.models.chat_models import (
    LeadResponse,
    LeadStatusResponse,
    LeadSubmissionRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["leads"])


@router.get("/leads/status", response_model=LeadStatusResponse)
def get_lead_status(
    visitor_id: str = Query(..., min_length=1, max_length=255),
):
    try:
        return {
            "has_submitted_lead": has_submitted_lead(visitor_id=visitor_id)
        }
    except Exception as error:
        logger.exception("Could not retrieve lead status")
        raise HTTPException(
            status_code=500,
            detail="Unable to verify lead submission status.",
        ) from error


@router.get(
    "/admin/leads",
    response_model=list[LeadResponse],
)
def get_admin_leads(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    try:
        return list_leads(limit=limit, offset=offset)
    except Exception as error:
        logger.exception("Could not retrieve captured leads")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve captured leads.",
        ) from error


@router.post("/leads")
def submit_lead(request: LeadSubmissionRequest):
    try:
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
            consent=request.consent,
            visitor_id=request.visitor_id,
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
