from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api.routes.widget_page import router as widget_page_router

from app.api.routes.admin import router as admin_router
from app.api.routes.chat import router as chat_router
from app.api.routes.health import router as health_router
from app.api.routes.leads import router as leads_router
from app.api.routes.sources.catalog import router as sources_router
from app.api.routes.sources.documents import router as documents_router
from app.api.routes.sources.qa import router as qa_router
from app.api.routes.sources.websites import router as websites_router
from app.api.routes.widget import router as widget_router
from app.memory.chat_memory import initialize_chat_table, initialize_leads_table
from app.memory.company_configuration import initialize_company_configuration_table
from app.memory.knowledge_sources import initialize_knowledge_sources_table

app = FastAPI(
    docs_url="/api/docs",
    openapi_url="/api/openapi.json"
)

app.mount(
    "/static",
    StaticFiles(directory=Path(__file__).resolve().parent / "static"),
    name="static"
)

@app.on_event("startup")
def startup_event():
    initialize_chat_table()
    initialize_leads_table()
    initialize_company_configuration_table()
    initialize_knowledge_sources_table()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://ai-saas-eta-dusky.vercel.app",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://saas-ai-chatbot-frontend.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health routes
app.include_router(health_router)

# Chat routes
app.include_router(chat_router)

# Admin routes
app.include_router(admin_router)

# Lead-capture routes
app.include_router(leads_router)

# Knowledge-source routes: documents, source catalog, websites, and manual Q&A
app.include_router(documents_router)
app.include_router(sources_router)
app.include_router(websites_router)
app.include_router(qa_router)

# Public widget appearance configuration
app.include_router(widget_router)

# Embedded chatbot page
app.include_router(widget_page_router)
