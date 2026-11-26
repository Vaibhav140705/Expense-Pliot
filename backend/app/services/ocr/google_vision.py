from pathlib import Path

from app.core.settings import settings
from app.services.ocr.base import (
    BaseOCRProvider,
    OCRProviderConfigurationError,
    OCRResult,
)


class GoogleVisionOCR(BaseOCRProvider):

    def __init__(self):
        credentials_path = settings.google_application_credentials
        if not credentials_path:
            raise OCRProviderConfigurationError(
                "Google Vision was selected, but GOOGLE_APPLICATION_CREDENTIALS "
                "is not configured. Set it to a service-account JSON file path."
            )

        path = Path(credentials_path).expanduser()
        if not path.is_file():
            raise OCRProviderConfigurationError(
                "Google Vision was selected, but the configured credentials file "
                "does not exist or is not a file."
            )

        try:
            from google.auth.exceptions import DefaultCredentialsError
            from google.cloud import vision
            from google.oauth2 import service_account

            credentials = service_account.Credentials.from_service_account_file(
                str(path)
            )
            self._vision = vision
            self.client = vision.ImageAnnotatorClient(credentials=credentials)
        except (DefaultCredentialsError, OSError, ValueError) as exc:
            raise OCRProviderConfigurationError(
                "Google Vision could not load the configured service-account "
                "credentials. Check GOOGLE_APPLICATION_CREDENTIALS."
            ) from exc

    def extract_text(
        self,
        image_path: str,
    ) -> OCRResult:

        with open(image_path, "rb") as image_file:
            content = image_file.read()

        image = self._vision.Image(content=content)

        response = self.client.document_text_detection(
            image=image
        )

        if response.error.message:
            raise Exception(response.error.message)

        text = response.full_text_annotation.text

        return OCRResult("google_vision", None, text)
        
