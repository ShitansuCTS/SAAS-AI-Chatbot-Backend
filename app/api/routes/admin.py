import logging
import os

from fastapi import APIRouter, HTTPException

from app.memory.company_configuration import (
    get_company_configuration,
    update_company_configuration,
)
from app.models.chat_models import AdminLoginRequest
from app.models.company_configuration_models import (
    CompanyConfigurationResponse,
    CompanyConfigurationUpdateRequest,
)

router = APIRouter(prefix="/api", tags=["admin"])
logger = logging.getLogger(__name__)


@router.post("/admin/login")
def admin_login(request: AdminLoginRequest):
    admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
    if request.password != admin_password:
        raise HTTPException(status_code=401, detail="Invalid admin password")
    return {"message": "Login successful", "is_admin": True}


@router.get(
    "/admin/company-configuration",
    response_model=CompanyConfigurationResponse,
)
def get_admin_company_configuration():
    try:
        return get_company_configuration()
    except Exception as error:
        logger.exception("Could not retrieve company configuration")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve company configuration.",
        ) from error


@router.patch(
    "/admin/company-configuration",
    response_model=CompanyConfigurationResponse,
)
def update_admin_company_configuration(
    request: CompanyConfigurationUpdateRequest,
):
    try:
        settings = request.model_dump(
            exclude_unset=True,
            mode="json",
        )["settings"]
        return update_company_configuration(settings)
    except Exception as error:
        logger.exception("Could not update company configuration")
        raise HTTPException(
            status_code=500,
            detail="Unable to update company configuration.",
        ) from error
