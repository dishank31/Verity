"""Unit tests for invoice OCR utilities and Pydantic invoice schema validation."""
import io
import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from schemas.invoice import ExtractedInvoiceData
from utils import ocr


def _make_png_bytes(text: str = "INV-101") -> bytes:
    img = Image.new("RGB", (320, 120), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 40), text, fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_validate_and_extract_valid_invoice_image(monkeypatch):
    png_bytes = _make_png_bytes("Tax Invoice INV-2026-01 Total 1180")
    monkeypatch.setattr(ocr, "_is_tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "_ocr_with_pytesseract", lambda _img: "Tax Invoice INV-2026-01 Total 1180")

    res = ocr.extract_invoice_text(png_bytes, filename="bill.png", content_type="image/png")
    assert res.engine == "pytesseract"
    assert res.is_empty is False
    assert "INV-2026-01" in res.text


def test_reject_unsupported_file_type():
    with pytest.raises(ocr.UnsupportedFileTypeError) as exc:
        ocr.validate_uploaded_file(b"MZbinary", filename="malware.exe", content_type="application/octet-stream")
    assert exc.value.status_code == 415


def test_reject_corrupted_image():
    with pytest.raises(ocr.CorruptedFileError) as exc:
        ocr.validate_uploaded_file(b"not-actually-a-png", filename="bad.png", content_type="image/png")
    assert exc.value.status_code == 400


def test_reject_oversized_upload():
    big = b"x" * 2048
    with pytest.raises(ocr.FileTooLargeError) as exc:
        ocr.validate_uploaded_file(big, filename="big.png", content_type="image/png", max_bytes=1024)
    assert exc.value.status_code == 413


def test_empty_ocr_result_handled_gracefully(monkeypatch):
    png_bytes = _make_png_bytes("")
    monkeypatch.setattr(ocr, "_is_tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "_ocr_with_pytesseract", lambda _img: "   ")
    monkeypatch.setattr(ocr.settings, "OCR_ENABLE_EASYOCR_FALLBACK", False)

    res = ocr.extract_invoice_text(png_bytes, filename="blank.png", content_type="image/png")
    assert res.is_empty is True
    assert res.text == ""
    assert res.warnings


def test_ocr_extraction_failure_handled_gracefully(monkeypatch):
    png_bytes = _make_png_bytes("abc")
    monkeypatch.setattr(ocr, "_is_tesseract_available", lambda: True)

    def boom(_img):
        raise RuntimeError("tesseract crashed")

    monkeypatch.setattr(ocr, "_ocr_with_pytesseract", boom)
    monkeypatch.setattr(ocr.settings, "OCR_ENABLE_EASYOCR_FALLBACK", False)

    res = ocr.extract_invoice_text(png_bytes, filename="err.png", content_type="image/png")
    assert res.is_empty is True
    assert any("failed" in w.lower() for w in res.warnings)


def test_invoice_schema_valid_and_indian_dates():
    inv = ExtractedInvoiceData.model_validate({
        "invoice_number": "GST/2026/009",
        "invoice_date": "15/08/2026",
        "due_date": "30-08-2026",
        "seller_name": "Sharma Suppliers",
        "seller_gstin": "27ABCDE1234F1Z5",
        "subtotal": 1000.0,
        "cgst": 90.0,
        "sgst": 90.0,
        "total_amount": 1180.0,
        "line_items": [{"description": "Paper Ream", "quantity": 2, "unit_price": 500.0, "total_amount": 1000.0}],
    })
    assert str(inv.invoice_date) == "2026-08-15"
    assert str(inv.due_date) == "2026-08-30"
    assert inv.seller_gstin == "27ABCDE1234F1Z5"
    assert inv.payment_status == "unknown"
    assert inv.validation_warnings == []


def test_invoice_schema_rejects_negative_and_bad_dates():
    with pytest.raises(ValidationError):
        ExtractedInvoiceData.model_validate({"total_amount": -100})

    with pytest.raises(ValidationError):
        ExtractedInvoiceData.model_validate({"total_amount": 100, "invoice_date": "31/02/2026"})


def test_invoice_schema_flags_mismatch_and_invalid_gstin_without_fabricating():
    inv = ExtractedInvoiceData.model_validate({
        "seller_gstin": "BADGSTIN123",
        "subtotal": 1000.0,
        "tax_amount": 180.0,
        "total_amount": 1500.0,  # discrepancy of 320.0
    })
    assert inv.seller_gstin is None  # cleared, never fabricated
    assert inv.total_amount == 1500.0  # original preserved
    assert len(inv.validation_warnings) == 2
