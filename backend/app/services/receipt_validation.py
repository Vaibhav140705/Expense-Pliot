"""Bounded validation for receipt images accepted by the current OCR adapter."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import struct
import zlib

from fastapi import HTTPException, UploadFile


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_IMAGE_PIXELS = 20_000_000


@dataclass(frozen=True)
class ValidatedReceipt:
    filename: str
    extension: str
    content: bytes


async def validate_receipt_upload(file: UploadFile, max_bytes: int) -> ValidatedReceipt:
    name = Path((file.filename or "").replace("\\", "/")).name
    extension = Path(name).suffix.lower()
    content_type = (file.content_type or "").lower().split(";", 1)[0].strip()
    content = await file.read(max_bytes + 1)

    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="Receipt image exceeds the upload size limit.")
    if not content:
        raise HTTPException(status_code=415, detail="Receipt must be a supported image.")

    # The current OCR adapter is verified with PNG images. Limit uploads to PNG
    # until another format has an equally strict parser and regression coverage.
    if extension != ".png" or content_type not in {"image/png", "application/octet-stream"}:
        raise HTTPException(status_code=415, detail="Only PNG receipt images are supported.")
    if not content.startswith(PNG_SIGNATURE):
        raise HTTPException(status_code=415, detail="File extension or media type does not match PNG content.")

    _validate_png(content)
    return ValidatedReceipt((name or "receipt.png")[:255], ".png", content)


def _validate_png(content: bytes) -> None:
    offset = len(PNG_SIGNATURE)
    width = height = bit_depth = color_type = interlace = None
    seen_idat = False
    idat_closed = False
    seen_iend = False
    compressed = bytearray()
    palette_seen = False

    try:
        while offset < len(content):
            if offset + 12 > len(content):
                raise ValueError("truncated PNG chunk")
            length = struct.unpack_from(">I", content, offset)[0]
            chunk_type = content[offset + 4 : offset + 8]
            end = offset + 12 + length
            if length > len(content) or end > len(content):
                raise ValueError("invalid PNG chunk length")
            data = content[offset + 8 : offset + 8 + length]
            expected_crc = struct.unpack_from(">I", content, offset + 8 + length)[0]
            if zlib.crc32(chunk_type + data) & 0xFFFFFFFF != expected_crc:
                raise ValueError("invalid PNG chunk checksum")

            if width is None:
                if chunk_type != b"IHDR" or length != 13:
                    raise ValueError("missing PNG header")
                width, height, bit_depth, color_type, compression, filtering, interlace = struct.unpack(
                    ">IIBBBBB", data
                )
                if not width or not height or width * height > MAX_IMAGE_PIXELS:
                    raise ValueError("invalid PNG dimensions")
                allowed_depths = {
                    0: {1, 2, 4, 8, 16},
                    2: {8, 16},
                    3: {1, 2, 4, 8},
                    4: {8, 16},
                    6: {8, 16},
                }
                if bit_depth not in allowed_depths.get(color_type, set()):
                    raise ValueError("invalid PNG color format")
                if compression != 0 or filtering != 0 or interlace not in (0, 1):
                    raise ValueError("unsupported PNG encoding")
            elif chunk_type == b"IHDR":
                raise ValueError("duplicate PNG header")

            if chunk_type == b"PLTE":
                if seen_idat or color_type in (0, 4) or length == 0 or length % 3 or length > 768:
                    raise ValueError("invalid PNG palette")
                palette_seen = True
            elif chunk_type == b"IDAT":
                if idat_closed:
                    raise ValueError("non-contiguous PNG image data")
                seen_idat = True
                compressed.extend(data)
            else:
                if seen_idat and chunk_type != b"IEND":
                    idat_closed = True
                # Reject unknown critical chunks; ancillary chunks remain allowed.
                if chunk_type[:1].isupper() and chunk_type not in {b"IHDR", b"PLTE", b"IDAT", b"IEND"}:
                    raise ValueError("unsupported critical PNG chunk")

            if chunk_type == b"IEND":
                if length != 0 or not seen_idat or end != len(content):
                    raise ValueError("invalid PNG end marker")
                seen_iend = True
                offset = end
                break

            offset = end

        if not seen_iend or width is None or height is None or bit_depth is None or color_type is None or interlace is None:
            raise ValueError("incomplete PNG image")
        if color_type == 3 and not palette_seen:
            raise ValueError("indexed PNG has no palette")

        channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
        passes = (
            [(0, 0, 1, 1)]
            if interlace == 0
            else [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
        )
        expected_size = 0
        for x0, y0, dx, dy in passes:
            pass_width = max(0, (width - x0 + dx - 1) // dx)
            pass_height = max(0, (height - y0 + dy - 1) // dy)
            if pass_width and pass_height:
                row_bytes = (pass_width * channels * bit_depth + 7) // 8
                expected_size += pass_height * (row_bytes + 1)

        decoder = zlib.decompressobj()
        decoded = decoder.decompress(bytes(compressed), expected_size + 1)
        if (
            len(decoded) != expected_size
            or decoder.unconsumed_tail
            or decoder.unused_data
            or not decoder.eof
        ):
            raise ValueError("invalid PNG image data")
        cursor = 0
        for x0, y0, dx, dy in passes:
            pass_width = max(0, (width - x0 + dx - 1) // dx)
            pass_height = max(0, (height - y0 + dy - 1) // dy)
            if pass_width and pass_height:
                row_bytes = (pass_width * channels * bit_depth + 7) // 8
                for _ in range(pass_height):
                    if decoded[cursor] > 4:
                        raise ValueError("invalid PNG row filter")
                    cursor += row_bytes + 1
    except (OverflowError, struct.error, zlib.error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="PNG image is malformed or unsupported.") from exc
