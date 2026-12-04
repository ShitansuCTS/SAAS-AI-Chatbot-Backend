import os

from fastapi import APIRouter, HTTPException

from app.models.chat_models import AdminLoginRequest

router = APIRouter(prefix="/api", tags=["admin"])


@router.post("/admin/login")
def admin_login(request: AdminLoginRequest):
    admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
    if request.password != admin_password:
        raise HTTPException(status_code=401, detail="Invalid admin password")
    return {"message": "Login successful", "is_admin": True}
