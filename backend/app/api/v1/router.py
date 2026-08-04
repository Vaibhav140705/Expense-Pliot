from app.api.v1.endpoints import (
    auth,
    expenses,
    health,
)
from fastapi import APIRouter

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(expenses.router)
api_router.include_router(auth.router)