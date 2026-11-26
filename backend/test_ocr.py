"""Manual, credentialed OCR smoke test; never runs during test discovery."""
from app.services.ocr.factory import OCRFactory


def main() -> None:
    ocr = OCRFactory.get_provider()
    result = ocr.extract_text("uploads/receipts/test.jpeg")
    print(result["raw_text"])


if __name__ == "__main__":
    main()
