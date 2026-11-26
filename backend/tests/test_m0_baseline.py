import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

# Make this suite deterministic even when the invoking shell has an invalid
# DEBUG override; process environment values take precedence over backend/.env.
os.environ["DEBUG"] = "true"
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = ""

from app.core.settings import Settings, settings
from app.db.base import Base
from app.main import app
from app.schemas.health import HealthResponse
from app.services.ocr.base import OCRProviderConfigurationError
from app.services.ocr.factory import OCRFactory


class M0BaselineTests(unittest.TestCase):
    def test_settings_do_not_require_google_credentials(self):
        with patch.dict(os.environ):
            os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
            config = Settings(
                _env_file=None,
                app_name="ExpensePilot Test",
                app_version="test",
                debug=False,
                api_v1_prefix="/api/v1",
                database_url="postgresql://user:password@localhost/test_db",
                jwt_secret_key="test-only-secret-value",
                jwt_algorithm="HS256",
                access_token_expire_minutes=5,
                refresh_cookie_secure=True,
            )

        self.assertIsNone(config.google_application_credentials)
        production_config = Settings(
            _env_file=None,
            app_name="ExpensePilot Test",
            app_version="test",
            debug=False,
            api_v1_prefix="/api/v1",
            database_url="postgresql://user:password@localhost/test_db",
            jwt_secret_key="test-only-secret-value",
            jwt_algorithm="HS256",
            access_token_expire_minutes=5,
        )
        self.assertTrue(production_config.refresh_cookie_secure)

    def test_app_imports_without_google_credentials(self):
        backend_dir = Path(__file__).resolve().parents[1]
        env = os.environ.copy()
        env["DEBUG"] = "true"
        env["GOOGLE_APPLICATION_CREDENTIALS"] = ""
        script = """
import app.core.settings as core_settings
core_settings.settings = core_settings.Settings(
    _env_file=None,
    app_name='ExpensePilot Test',
    app_version='test',
    debug=True,
    api_v1_prefix='/api/v1',
    database_url='postgresql://user:password@localhost/test_db',
    jwt_secret_key='test-only-secret-value',
    jwt_algorithm='HS256',
    access_token_expire_minutes=5,
)
from app.main import app
assert not core_settings.settings.google_application_credentials
assert app.title == 'ExpensePilot Test'
"""

        result = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=backend_dir,
            env=env,
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_google_provider_reports_missing_credentials_when_selected(self):
        with patch.object(settings, "google_application_credentials", None):
            with self.assertRaisesRegex(
                OCRProviderConfigurationError,
                "GOOGLE_APPLICATION_CREDENTIALS",
            ):
                OCRFactory.get_provider("google_vision")

    def test_health_endpoint_matches_response_schema(self):
        messages = []
        incoming = iter(
            [
                {"type": "http.request", "body": b"", "more_body": False},
                {"type": "http.disconnect"},
            ]
        )

        async def receive():
            return next(incoming, {"type": "http.disconnect"})

        async def send(message):
            messages.append(message)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/api/v1/health",
            "raw_path": b"/api/v1/health",
            "query_string": b"",
            "root_path": "",
            "headers": [(b"host", b"testserver")],
            "client": ("testclient", 123),
            "server": ("testserver", 80),
            "state": {},
        }

        asyncio.run(app(scope, receive, send))
        response_start = next(m for m in messages if m["type"] == "http.response.start")
        response_body = b"".join(
            m.get("body", b"") for m in messages if m["type"] == "http.response.body"
        )
        self.assertEqual(response_start["status"], 200)
        response = HealthResponse.model_validate(json.loads(response_body))

        self.assertEqual(response.application, settings.app_name)
        self.assertEqual(response.version, settings.app_version)

    def test_current_models_are_registered(self):
        self.assertEqual(
            set(Base.metadata.tables),
            {"users", "expenses", "receipts", "receipt_processing_jobs", "refresh_tokens", "audit_logs", "ai_analyses", "merchant_preferences", "recurring_expenses", "recurring_expense_evidence"},
        )


if __name__ == "__main__":
    unittest.main()
