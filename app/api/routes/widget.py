import logging

from fastapi import APIRouter, HTTPException

from app.memory.company_configuration import get_company_configuration
from app.models.company_configuration_models import (
    PublicWidgetConfigurationResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/widget", tags=["widget"])


@router.get(
    "/configuration",
    response_model=PublicWidgetConfigurationResponse,
)
def get_public_widget_configuration():
    try:
        settings = get_company_configuration()["settings"]
        return {
            "widget": {
                **settings["widget"],
                "logo_url": settings.get("logo_url"),
                "agent_name": settings.get("agent_name", "Nova"),
            }
        }
    except Exception as error:
        logger.exception("Could not retrieve public widget configuration")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve widget configuration.",
        ) from error
