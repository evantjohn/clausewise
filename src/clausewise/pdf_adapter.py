"""Bounded PDFium/Pillow preparation with strict source-local quotation checks.

No model calls, OCR, legal conclusions, or credentials. All PDFium operations,
including closure, are serialised across threads in this process.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from threading import RLock

from PIL import Image, UnidentifiedImageError
import pypdfium2 as pdfium

_PDFIUM_LOCK = RLock()
PDFIUM_VERSION = str(pdfium.PYPDFIUM_INFO.version)


class PreparationError(ValueError):
    """Evidence preparation failed; callers must not mark the source complete."""


@dataclass(frozen=True)
class Limits:
    max_pages: int = 100
    max_image_pages: int = 20
    max_edge: int = 1800
    max_png_bytes: int = 2 * 1024 * 1024
    max_base64_bytes: int = 16 * 1024 * 1024
    max_source_bytes: int = 20 * 1024 * 1024
    max_source_image_bytes: int = 10 * 1024 * 1024
    max_source_pixels: int = 20_000_000

    def __post_init__(self):
        if any(value <= 0 for value in vars(self).values()):
            raise ValueError("Preparation limits must be positive.")


@dataclass(frozen=True)
class Source:
    document_id: str
    filename: str
    sha256: str


@dataclass(frozen=True)
class ImageEvidence:
    source: Source
    page_number: int | None
    png: bytes
    width: int
    height: int
    interpretation: str = "not_interpreted"

    @property
    def base64_bytes(self) -> int:
        return 4 * ((len(self.png) + 2) // 3)


@dataclass(frozen=True)
class PageEvidence:
    page_number: int
    text: str
    image_objects: int
    image: ImageEvidence | None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class PreparedPDF:
    source: Source
    pages: tuple[PageEvidence, ...]
    extractor: str
    warnings: tuple[str, ...]


def _read_source(path: Path, root: Path, document_id: str, suffix: str, cap: int):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]*", document_id):
        raise PreparationError("A stable source identifier is required.")
    try:
        root = root.resolve(strict=True)
        resolved = path.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise PreparationError(f"{document_id}: source is missing or outside the source directory.") from exc
    if not resolved.is_file() or resolved.suffix.lower() != suffix:
        raise PreparationError(f"{document_id}: unsupported source type.")
    try:
        with resolved.open("rb") as handle:
            data = handle.read(cap + 1)
    except OSError as exc:
        raise PreparationError(f"{document_id}: source could not be read.") from exc
    if not data or len(data) > cap:
        raise PreparationError(f"{document_id}: source is empty or exceeds its byte limit.")
    return data, Source(document_id, resolved.name, sha256(data).hexdigest())


def _png(image: Image.Image, limits: Limits) -> tuple[bytes, int, int]:
    working = image.copy()
    try:
        working.thumbnail((limits.max_edge, limits.max_edge), Image.Resampling.LANCZOS)
        while True:
            output = BytesIO()
            working.save(output, "PNG", optimize=True)
            data = output.getvalue()
            if len(data) <= limits.max_png_bytes:
                return data, working.width, working.height
            if max(working.size) <= 200:
                raise PreparationError("Rendered image cannot meet its payload limit.")
            size = tuple(max(1, int(n * 0.8)) for n in working.size)
            smaller = working.resize(size, Image.Resampling.LANCZOS)
            working.close()
            working = smaller
    finally:
        working.close()


def check_image_budget(images: tuple[ImageEvidence, ...], limits: Limits = Limits()) -> None:
    """Apply once to the combined matter images, not just each individual source."""
    if sum(image.base64_bytes for image in images) > limits.max_base64_bytes:
        raise PreparationError("Combined matter images exceed the base64 payload limit.")


def prepare_png(path: Path, root: Path, document_id: str, limits: Limits = Limits()) -> ImageEvidence:
    data, source = _read_source(path, root, document_id, ".png", limits.max_source_image_bytes)
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise PreparationError(f"{document_id}: invalid PNG signature.")
    try:
        with Image.open(BytesIO(data)) as image:
            if image.format != "PNG" or image.width * image.height > limits.max_source_pixels:
                raise PreparationError(f"{document_id}: unsupported image or excessive dimensions.")
            image.verify()
        with Image.open(BytesIO(data)) as image:
            image.load()
            with image.convert("RGB") as rgb:
                png, width, height = _png(rgb, limits)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise PreparationError(f"{document_id}: image decoding failed or image is unsafe.") from exc
    result = ImageEvidence(source, None, png, width, height)
    check_image_budget((result,), limits)
    return result


def prepare_pdf(path: Path, root: Path, document_id: str, limits: Limits = Limits()) -> PreparedPDF:
    data, source = _read_source(path, root, document_id, ".pdf", limits.max_source_bytes)
    pages = []
    images = []
    try:
        with _PDFIUM_LOCK:
            with pdfium.PdfDocument(data) as document:
                if not 0 < len(document) <= limits.max_pages:
                    raise PreparationError(f"{document_id}: unsupported PDF page count.")
                for index in range(len(document)):
                    with closing(document[index]) as page:
                        with closing(page.get_textpage()) as textpage:
                            text = textpage.get_text_bounded()
                        image_objects = sum(obj.type == pdfium.raw.FPDF_PAGEOBJ_IMAGE for obj in page.get_objects())
                        warnings = []
                        rendered = None
                        if not text.strip():
                            if len(images) >= limits.max_image_pages:
                                raise PreparationError(f"{document_id}: too many image-based pages.")
                            width, height = page.get_size()
                            if width <= 0 or height <= 0:
                                raise PreparationError(f"{document_id}: invalid dimensions at page {index + 1}.")
                            with closing(page.render(scale=limits.max_edge / max(width, height), grayscale=True)) as bitmap:
                                with bitmap.to_pil().copy() as pil:
                                    png, pw, ph = _png(pil, limits)
                            rendered = ImageEvidence(source, index + 1, png, pw, ph)
                            images.append(rendered)
                            check_image_budget(tuple(images), limits)
                            warnings.append("No extractable text; page image prepared, not interpreted. A blank page is not necessarily a scan.")
                        elif image_objects:
                            warnings.append("Extracted text does not verify embedded image content; material image content needs separate review.")
                        pages.append(PageEvidence(index + 1, text, image_objects, rendered, tuple(warnings)))
    except PreparationError:
        raise
    except (pdfium.PdfiumError, OSError, ValueError, RuntimeError, OverflowError) as exc:
        raise PreparationError(f"{document_id}: PDF preparation failed; no complete source result is available.") from exc
    return PreparedPDF(source, tuple(pages), f"pdfium:{PDFIUM_VERSION}",
                       tuple(f"Page {p.page_number}: {w}" for p in pages for w in p.warnings))


def verify_quote(prepared: PreparedPDF, document_id: str, page_number: int, quote: str) -> bool:
    """Exact page-local matching, ignoring whitespace only; no fuzzy repairs."""
    if document_id != prepared.source.document_id or not quote.strip():
        return False
    if not isinstance(page_number, int) or isinstance(page_number, bool) or not 1 <= page_number <= len(prepared.pages):
        return False
    text = prepared.pages[page_number - 1].text
    return bool(text.strip()) and " ".join(quote.split()) in " ".join(text.split())
