"""Invoice & receipt file validation, image preprocessing, and OCR extraction.

Uses Pillow + pytesseract as the primary OCR path, with optional lazy-loaded
EasyOCR fallback when the system Tesseract binary is unavailable, and pypdf
for text-layer PDF documents.
"""
import io
import os
import re
import shutil
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

try:
    from config import settings
    from utils.logger import get_logger
except ImportError:
    from ..config import settings
    from .logger import get_logger

logger = get_logger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
ALLOWED_PDF_EXTENSIONS = {".pdf"}
ALLOWED_PDF_MIMES = {"application/pdf"}
ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP"}

_reader = None


class UploadValidationError(ValueError):
    """Base error for invalid uploaded files with an associated HTTP status code."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class FileTooLargeError(UploadValidationError):
    def __init__(self, max_bytes: int):
        mb = max_bytes / (1024 * 1024)
        super().__init__(f"File too large (max {mb:.1f} MB).", status_code=413)


class UnsupportedFileTypeError(UploadValidationError):
    def __init__(self, detail: str = "Unsupported file type. Allowed: JPG, JPEG, PNG, WebP, PDF."):
        super().__init__(detail, status_code=415)


class CorruptedFileError(UploadValidationError):
    def __init__(self, detail: str = "Uploaded file is corrupted or unreadable."):
        super().__init__(detail, status_code=400)


@dataclass
class OCRResult:
    text: str
    engine: str
    is_empty: bool
    warnings: List[str] = field(default_factory=list)


def _get_easyocr_reader():
    """Lazily initialize EasyOCR only when needed so app startup stays fast."""
    global _reader
    if _reader is None:
        import easyocr
        logger.info("Initializing EasyOCR reader...")
        _reader = easyocr.Reader(["en"], gpu=False)
    return _reader


def _is_tesseract_available() -> bool:
    cmd = getattr(settings, "TESSERACT_CMD", None)
    if cmd and os.path.exists(cmd):
        return True
    return shutil.which("tesseract") is not None


def validate_uploaded_file(
    data: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    *,
    allow_pdf: bool = True,
    max_bytes: Optional[int] = None,
) -> Tuple[str, str]:
    """Validate size, extension/content-type, and file integrity.

    Returns (kind, normalized_mime_type) where kind is 'image' or 'pdf'.
    Raises UploadValidationError subclasses on failure.
    """
    limit = max_bytes if max_bytes is not None else getattr(settings, "MAX_UPLOAD_BYTES", 15 * 1024 * 1024)
    if not data:
        raise CorruptedFileError("Uploaded file is empty.")
    if len(data) > limit:
        raise FileTooLargeError(limit)

    ext = os.path.splitext((filename or "").strip().lower())[1]
    mime = (content_type or "").split(";")[0].strip().lower()

    is_pdf_candidate = ext in ALLOWED_PDF_EXTENSIONS or mime in ALLOWED_PDF_MIMES
    is_img_candidate = ext in ALLOWED_IMAGE_EXTENSIONS or mime in ALLOWED_IMAGE_MIMES

    if not is_pdf_candidate and not is_img_candidate:
        raise UnsupportedFileTypeError(
            f"Unsupported file type ({mime or ext or 'unknown'}). Allowed: JPG, JPEG, PNG, WebP"
            + (", PDF." if allow_pdf else ".")
        )

    if is_pdf_candidate:
        if not allow_pdf:
            raise UnsupportedFileTypeError("PDF is not supported for this endpoint; upload JPG, JPEG, PNG, or WebP.")
        if not data.lstrip().startswith(b"%PDF"):
            raise CorruptedFileError("File header does not match a valid PDF document.")
        return "pdf", "application/pdf"

    # Verify image bytes using Pillow (guards against spoofed extensions / corrupted payloads)
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = (img.format or "").upper()
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise CorruptedFileError(f"Corrupted or invalid image file: {exc}") from exc

    if fmt not in ALLOWED_PIL_FORMATS:
        raise UnsupportedFileTypeError(
            f"Unsupported image format '{fmt}'. Allowed: JPG, JPEG, PNG, WebP."
        )

    norm_mime = {
        "JPEG": "image/jpeg",
        "PNG": "image/png",
        "WEBP": "image/webp",
    }.get(fmt, "image/jpeg")
    return "image", norm_mime


def preprocess_image_for_ocr(image_bytes: bytes) -> Image.Image:
    """Fix EXIF orientation, normalize colorspace, upscale small scans, and enhance contrast."""
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        # Convert to grayscale & boost contrast for sharper OCR
        gray = img.convert("L")
        w, h = gray.size
        if min(w, h) < 900:
            scale = min(3.0, 900.0 / max(1, min(w, h)))
            gray = gray.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
        gray = ImageOps.autocontrast(gray, cutoff=1)
        gray = gray.filter(ImageFilter.SHARPEN)
        return gray
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise CorruptedFileError(f"Unable to decode image for OCR: {exc}") from exc


def _ocr_with_pytesseract(img: Image.Image) -> str:
    import pytesseract
    cmd = getattr(settings, "TESSERACT_CMD", None)
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    return pytesseract.image_to_string(img, config="--oem 3 --psm 6")


def _ocr_with_easyocr(img: Image.Image) -> str:
    reader = _get_easyocr_reader()
    arr = np.array(img)
    results = reader.readtext(arr, detail=0)
    return "\n".join(results)


def extract_text_from_pdf(pdf_bytes: bytes) -> OCRResult:
    """Extract embedded text from PDF bytes safely using pypdf."""
    import pypdf
    try:
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = re.sub(r"\n{3,}", "\n\n", "\n".join(pages)).strip()
        warnings = []
        if not text:
            warnings.append("PDF contained no extractable text layer (possibly scanned PDF).")
        return OCRResult(text=text, engine="pypdf", is_empty=not bool(text), warnings=warnings)
    except Exception as exc:
        raise CorruptedFileError(f"Unable to read PDF document: {exc}") from exc


def extract_invoice_text(
    file_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    *,
    allow_pdf: bool = True,
) -> OCRResult:
    """Validate uploaded file, preprocess if image, and extract text via OCR/PDF."""
    kind, _ = validate_uploaded_file(
        file_bytes, filename=filename, content_type=content_type, allow_pdf=allow_pdf
    )
    if kind == "pdf":
        return extract_text_from_pdf(file_bytes)

    preprocessed = preprocess_image_for_ocr(file_bytes)
    warnings: List[str] = []
    text = ""
    engine = "none"

    # 1. Try pytesseract when binary is available
    if _is_tesseract_available():
        try:
            text = _ocr_with_pytesseract(preprocessed)
            engine = "pytesseract"
        except Exception as exc:
            logger.warning(f"pytesseract OCR failed: {exc}")
            warnings.append(f"Tesseract OCR failed: {type(exc).__name__}")

    # 2. Fallback to EasyOCR if enabled and text is still empty
    if not text.strip() and getattr(settings, "OCR_ENABLE_EASYOCR_FALLBACK", True):
        try:
            text = _ocr_with_easyocr(preprocessed)
            engine = "easyocr"
        except Exception as exc:
            logger.warning(f"EasyOCR fallback failed: {exc}")
            warnings.append(f"EasyOCR failed: {type(exc).__name__}")

    cleaned = re.sub(r"[ \t]+", " ", text).strip()
    if not cleaned:
        warnings.append("OCR produced no readable text from the uploaded image.")
    return OCRResult(text=cleaned, engine=engine, is_empty=not bool(cleaned), warnings=warnings)


def extract_text_from_image(image_bytes: bytes) -> str:
    """Backward-compatible wrapper returning extracted text string or '' on failure."""
    try:
        preprocessed = preprocess_image_for_ocr(image_bytes)
        text = ""
        if _is_tesseract_available():
            try:
                text = _ocr_with_pytesseract(preprocessed)
            except Exception as exc:
                logger.warning(f"pytesseract failed: {exc}")
        if not text.strip() and getattr(settings, "OCR_ENABLE_EASYOCR_FALLBACK", True):
            try:
                text = _ocr_with_easyocr(preprocessed)
            except Exception as exc:
                logger.warning(f"EasyOCR failed: {exc}")
        return re.sub(r"[ \t]+", " ", text).strip()
    except Exception as exc:
        logger.warning(f"Local OCR failed: {exc}")
        return ""
