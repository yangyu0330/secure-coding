"""Strict image parsing and private upload storage."""

from __future__ import annotations

import io
import re
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, override

from PIL import Image, ImageOps, UnidentifiedImageError

if TYPE_CHECKING:
    from pathlib import Path

    from werkzeug.datastructures import FileStorage

MAX_IMAGE_BYTES: Final = 3 * 1024 * 1024
MAX_IMAGE_PIXELS: Final = 12_000_000
MIN_IMAGE_CONTAINER_BYTES: Final = 8
UUID_KEY_PREFIX: Final = r"(?P<product_id>[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-"
UUID_KEY_PATTERN: Final = (
    rf"{UUID_KEY_PREFIX}[89ab][0-9a-f]{{3}}-[0-9a-f]{{12}})\.(?P<suffix>jpg|png)"
)
STORED_KEY_PATTERN: Final = re.compile(UUID_KEY_PATTERN)


class ImageKind(StrEnum):
    """Supported canonical image encodings."""

    JPEG = "JPEG"
    PNG = "PNG"


@dataclass(frozen=True, slots=True)
class CleanImage:
    """Decoded, metadata-free canonical image."""

    data: bytes
    kind: ImageKind

    @property
    def suffix(self) -> str:
        """Return the controlled file extension for this encoding."""
        match self.kind:
            case ImageKind.JPEG:
                return "jpg"
            case ImageKind.PNG:
                return "png"


@dataclass(frozen=True, slots=True)
class ImageValidationError(ValueError):
    """Raised when upload bytes are not a safe supported image."""

    detail: str

    @override
    def __str__(self) -> str:
        """Return the boundary-safe validation detail."""
        return self.detail


def parse_image(upload: FileStorage | None) -> CleanImage | None:
    """Verify and fully decode an optional JPEG/PNG upload."""
    if upload is None or not upload.filename:
        return None
    raw = upload.stream.read(MAX_IMAGE_BYTES + 1)
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ImageValidationError(detail="image size is invalid")
    try:
        with Image.open(io.BytesIO(raw)) as candidate:
            kind = ImageKind(candidate.format)
            width, height = candidate.size
            candidate.verify()
        if width * height > MAX_IMAGE_PIXELS:
            raise ImageValidationError(detail="image pixel count is too large")
        _reject_trailing_data(raw, kind)
        with Image.open(io.BytesIO(raw)) as decoded:
            oriented = ImageOps.exif_transpose(decoded)
            _ = oriented.load()
            clean = _strip_metadata(oriented, kind)
    except (Image.DecompressionBombError, OSError, UnidentifiedImageError, ValueError) as error:
        if isinstance(error, ImageValidationError):
            raise
        raise ImageValidationError(detail="image could not be decoded") from error
    return CleanImage(data=clean, kind=kind)


def _reject_trailing_data(raw: bytes, kind: ImageKind) -> None:
    match kind:
        case ImageKind.PNG:
            expected_end = raw.rfind(b"IEND") + 8
        case ImageKind.JPEG:
            expected_end = raw.rfind(b"\xff\xd9") + 2
    if expected_end <= MIN_IMAGE_CONTAINER_BYTES or expected_end != len(raw):
        raise ImageValidationError(detail="image contains trailing data")


def _strip_metadata(image: Image.Image, kind: ImageKind) -> bytes:
    match kind:
        case ImageKind.JPEG:
            mode = "RGB"
        case ImageKind.PNG:
            mode = "RGBA" if "A" in image.getbands() else "RGB"
    pixels = image.convert(mode)
    clean = Image.new(mode, pixels.size)
    clean.paste(pixels)
    output = io.BytesIO()
    clean.save(output, format=kind.value)
    return output.getvalue()


def store_image(root: Path, product_id: uuid.UUID, image: CleanImage) -> str:
    """Atomically store a canonical image under a UUID-derived key."""
    root.mkdir(parents=True, exist_ok=True)
    key = f"{product_id}.{image.suffix}"
    temporary = root / f".{uuid.uuid4()}.tmp"
    try:
        _ = temporary.write_bytes(image.data)
        _ = temporary.replace(root / key)
    finally:
        temporary.unlink(missing_ok=True)
    return key


def remove_product_images(root: Path, product_id: uuid.UUID, *, keep: str = "") -> None:
    """Remove obsolete UUID-derived image variants after database success."""
    for suffix in ("jpg", "png"):
        key = f"{product_id}.{suffix}"
        if key != keep:
            (root / key).unlink(missing_ok=True)


def parse_stored_key(raw_key: str) -> tuple[uuid.UUID, str] | None:
    """Parse a stored key without accepting user-controlled paths."""
    matched = STORED_KEY_PATTERN.fullmatch(raw_key)
    if matched is None:
        return None
    return uuid.UUID(matched.group("product_id")), matched.group("suffix")
