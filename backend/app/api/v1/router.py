from app.api.v1.endpoints import (
    admin,
    ai,
    auth,
    dashboard,
    expenses,
    health,
    receipts,
    reports,
    recurring_expenses,
)
from fastapi import APIRouter

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(expenses.router)
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(receipts.router)
api_router.include_router(admin.router)
api_router.include_router(ai.router)
api_router.include_router(reports.router)
api_router.include_router(recurring_expenses.router)
