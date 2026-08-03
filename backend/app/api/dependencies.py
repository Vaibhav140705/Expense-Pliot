from app.core.settings import settings


def get_app_info():
    return {
        "application": settings.app_name,
        "version": settings.app_version,
    }