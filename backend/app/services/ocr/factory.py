from app.core.settings import settings


class OCRFactory:

    @staticmethod
    def get_provider(provider: str | None = None):
        selected = provider or settings.ocr_provider
        if selected == "tesseract":
            from app.services.ocr.tesseract import TesseractOCR
            return TesseractOCR()
        if selected == "google_vision":
            from app.services.ocr.google_vision import GoogleVisionOCR
            return GoogleVisionOCR()
        raise ValueError(f"Unsupported OCR provider: {selected}")
