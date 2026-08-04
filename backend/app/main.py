from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.settings import settings
from app.core.constants import API_TAGS

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    openapi_tags=API_TAGS,
    description="""
Expense Pilot API

A production-grade AI Expense Intelligence Platform.

Features:
- Expense Management
- Receipt Processing
- AI Insights
- Reports
- Authentication
""",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.include_router(
    api_router,
    prefix=settings.api_v1_prefix,
)

    
@app.get("/", tags=["Root"])
def root():
    return {
        "application": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": f"{settings.api_v1_prefix}/health",
        "status": "running",
    }