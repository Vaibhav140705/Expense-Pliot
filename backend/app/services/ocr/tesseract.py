"""Tesseract CLI adapter; initialization and executable checks are lazy."""
from __future__ import annotations

import shutil
import subprocess
import csv
import io

from app.services.ocr.base import BaseOCRProvider, OCRProviderConfigurationError, OCRResult


class TesseractOCR(BaseOCRProvider):
    def __init__(self, executable: str | None = None, timeout_seconds: int = 90) -> None:
        self.executable = executable or shutil.which("tesseract")
        self.timeout_seconds = timeout_seconds
        if not self.executable:
            raise OCRProviderConfigurationError(
                "Tesseract OCR was selected but the tesseract executable is not installed."
            )
        try:
            version_result = subprocess.run([self.executable, "--version"], check=True, capture_output=True, text=True, timeout=5, shell=False)
            self.version = version_result.stdout.splitlines()[0].strip()[:80]
        except (OSError, subprocess.SubprocessError, IndexError):
            self.version = None

    def extract_text(self, image_path: str) -> OCRResult:
        try:
            result = subprocess.run(
                [self.executable, image_path, "stdout", "tsv"],
                check=True,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                shell=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("Local OCR processing failed.") from exc
        rows = csv.DictReader(io.StringIO(result.stdout), delimiter="\t")
        grouped: dict[tuple[str, ...], list[tuple[str, float]]] = {}
        for row in rows:
            text = (row.get("text") or "").strip()
            if row.get("level") != "5" or not text:
                continue
            key = tuple(row.get(name, "") for name in ("page_num", "block_num", "par_num", "line_num"))
            try:
                confidence = max(0.0, min(1.0, float(row.get("conf", "-1")) / 100))
            except ValueError:
                confidence = 0.0
            grouped.setdefault(key, []).append((text, confidence))
        line_data = [(" ".join(word for word, _ in words), sum(conf for _, conf in words) / len(words)) for words in grouped.values()]
        return OCRResult("tesseract", self.version, "\n".join(line for line, _ in line_data), tuple(conf for _, conf in line_data))
