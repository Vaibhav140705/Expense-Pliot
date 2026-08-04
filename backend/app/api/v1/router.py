from fastapi import APIRouter

from app.api.v1.endpoints import health, expenses

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(expenses.router)