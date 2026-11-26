import unittest

from app.services.ocr.base import OCRProviderConfigurationError
from app.services.ocr.tesseract import TesseractOCR
from app.services.receipt_extraction import extract_fields, requires_review


class ReceiptExtractionTests(unittest.TestCase):
    def test_receipt_values_are_parsed_with_provider_measured_confidence(self):
        text = "Coffee Shop\n2026-11-24\nSubtotal $10.00\nTax $2.30\nTotal $12.30"
        confidence = (0.95, 0.96, 0.92, 0.90, 0.98)
        fields, field_confidence = extract_fields(text, confidence)
        self.assertEqual(fields["merchant"], "Coffee Shop")
        self.assertEqual(fields["date"], "2026-11-24")
        self.assertEqual(fields["subtotal"], "10.00")
        self.assertEqual(fields["tax"], "2.30")
        self.assertEqual(fields["total"], "12.30")
        self.assertEqual(fields["currency"], "$")
        self.assertEqual(field_confidence["total"], 0.98)
        self.assertFalse(requires_review(field_confidence))

    def test_missing_or_low_provider_confidence_routes_to_review(self):
        fields, field_confidence = extract_fields("Coffee Shop\n24/11/2026\nTotal 12.30")
        self.assertEqual(fields["total"], "12.30")
        self.assertEqual(field_confidence, {})
        self.assertTrue(requires_review(field_confidence))
        self.assertTrue(requires_review({"merchant": 0.95, "date": 0.95, "total": 0.69}))

    def test_local_provider_fails_only_when_selected_and_binary_is_unavailable(self):
        from unittest.mock import patch
        with patch("app.services.ocr.tesseract.shutil.which", return_value=None):
            with self.assertRaises(OCRProviderConfigurationError):
                TesseractOCR()


if __name__ == "__main__":
    unittest.main()
