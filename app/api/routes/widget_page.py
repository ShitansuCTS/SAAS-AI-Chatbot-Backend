from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(tags=["widget-page"])

WIDGET_HTML = (
    Path(__file__).resolve().parents[2]
    / "static"
    / "widget"
    / "chat-widget.html"
)


@router.get("/widget", include_in_schema=False)
@router.get("/widget/frame")
def get_widget_frame():
    return FileResponse(
        WIDGET_HTML,
        media_type="text/html",
        headers={"Cache-Control": "no-cache"},
    )
