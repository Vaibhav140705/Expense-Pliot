from collections.abc import Generator

from app.core.settings import settings
from app.db.session import SessionLocal


def get_app_info():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
    }


def get_db() -> Generator:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()