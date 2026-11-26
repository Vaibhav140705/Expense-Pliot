from abc import ABC, abstractmethod
from dataclasses import dataclass


class OCRProviderConfigurationError(RuntimeError):
    """Raised when a selected OCR provider is not configured."""


@dataclass(frozen=True)
class OCRResult:
    provider: str
    provider_version: str | None
    raw_text: str
    line_confidences: tuple[float | None, ...] | None = None


class BaseOCRProvider(ABC):
    @abstractmethod
    def extract_text(self, image_path: str) -> OCRResult:
        raise NotImplementedError
