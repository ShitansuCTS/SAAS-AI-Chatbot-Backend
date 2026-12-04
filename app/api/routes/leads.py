import logging

from fastapi import APIRouter, HTTPException

from app.memory.chat_memory import save_lead
from app.models.chat_models import LeadSubmissionRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["leads"])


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
