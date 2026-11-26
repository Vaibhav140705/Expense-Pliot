from pathlib import Path
from typing import Protocol
from uuid import uuid4

from app.core.settings import settings

UPLOAD_DIR = settings.receipt_storage_path.resolve()
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


class ReceiptStorage(Protocol):
    def save_receipt(self, content: bytes, extension: str) -> str: ...
    def delete_receipt(self, storage_path: str) -> None: ...
    def resolve_receipt(self, storage_path: str) -> Path: ...


class StorageService:

    @staticmethod
    def save_receipt(content: bytes, extension: str) -> str:
        filename = f"{uuid4()}{extension}"

        destination = UPLOAD_DIR / filename

        with destination.open("xb") as buffer:
            buffer.write(content)

        return str(destination)

    @staticmethod
    def delete_receipt(storage_path: str) -> None:
        path = Path(storage_path).resolve()
        upload_root = UPLOAD_DIR.resolve()
        if path.parent != upload_root:
            raise ValueError("Refusing to remove a path outside receipt storage")
        path.unlink(missing_ok=True)

    @staticmethod
    def resolve_receipt(storage_path: str) -> Path:
        path = Path(storage_path).resolve()
        upload_root = UPLOAD_DIR.resolve()
        if path.parent != upload_root or not path.is_file():
            raise FileNotFoundError("Receipt file was not found")
        return path
