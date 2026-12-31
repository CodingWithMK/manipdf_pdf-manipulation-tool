"""Unit tests for manipdf.core.advanced."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from manipdf.core.advanced import compare_pdfs, create_blank_pdf, ocr_pdf


def test_create_blank_pdf_a4_and_letter(tmp_path: Path) -> None:
    a4_out = tmp_path / "blank_a4.pdf"
    create_blank_pdf(a4_out, pages=3, size="a4")
    assert a4_out.exists()
    with PdfReader(a4_out) as doc:
        assert len(doc.pages) == 3
        assert round(doc.pages[0].mediabox.width) == 595
        assert round(doc.pages[0].mediabox.height) == 842

    letter_out = tmp_path / "blank_letter.pdf"
    create_blank_pdf(letter_out, pages=2, size="letter")
    with PdfReader(letter_out) as doc:
        assert len(doc.pages) == 2
        assert round(doc.pages[0].mediabox.width) == 612
        assert round(doc.pages[0].mediabox.height) == 792


def test_compare_pdfs_equal_and_unequal_lengths(
    sample_pdf: Path, another_pdf: Path, tmp_path: Path
) -> None:
    # Equal lengths (3 vs 3)
    other_3 = tmp_path / "other_3.pdf"
    create_blank_pdf(other_3, pages=3)
    out_equal = tmp_path / "compare_equal.pdf"
    compare_pdfs(sample_pdf, other_3, out_equal)
    with PdfReader(out_equal) as doc:
        assert len(doc.pages) == 3
        assert "Page 1" in doc.pages[0].extract_text()

    # Unequal lengths (3 vs 1 -> min is 1)
    out_unequal = tmp_path / "compare_unequal.pdf"
    compare_pdfs(sample_pdf, another_pdf, out_unequal)
    with PdfReader(out_unequal) as doc:
        assert len(doc.pages) == 1
        text = doc.pages[0].extract_text()
        assert "Page 1" in text
        assert "Another Page" not in text
        assert doc.pages[0].images

    identical = tmp_path / "identical.pdf"
    compare_pdfs(sample_pdf, sample_pdf, identical)
    with PdfReader(identical) as doc:
        assert doc.pages[0].extract_text().count("Page 1") == 1
        assert not doc.pages[0].images


def test_ocr_pdf_assembles_searchable_pages(sample_pdf: Path, tmp_path: Path) -> None:
    """Verify ocr_pdf renders each page, invokes pytesseract, and merges results."""
    calls: list[str] = []

    def fake_ocr(_img: object, extension: str, lang: str) -> bytes:
        assert extension == "pdf"
        calls.append(lang)
        from io import BytesIO

        buf = BytesIO()
        single = Canvas(buf)
        single.drawString(50, 790, f"OCR Page {len(calls)}")
        single.save()
        return buf.getvalue()

    output = tmp_path / "ocr_result.pdf"
    with (
        patch(
            "manipdf.core.advanced.configure_ocr_runtime",
            return_value=(Path("/fake/tesseract"), None),
        ),
        patch(
            "pytesseract.image_to_pdf_or_hocr",
            side_effect=fake_ocr,
        ),
    ):
        ocr_pdf(sample_pdf, output, language="deu")

    assert output.exists()
    assert calls == ["deu", "deu", "deu"]
    with PdfReader(output) as doc:
        assert len(doc.pages) == 3
        assert "OCR Page 1" in doc.pages[0].extract_text()
        assert "OCR Page 3" in doc.pages[2].extract_text()


def test_ocr_pdf_propagates_engine_error(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "ocr_fail.pdf"
    with (
        patch(
            "manipdf.core.advanced.configure_ocr_runtime",
            return_value=(Path("/fake/tesseract"), None),
        ),
        patch(
            "pytesseract.image_to_pdf_or_hocr",
            side_effect=RuntimeError("tesseract missing"),
        ),
    ):
        with pytest.raises(RuntimeError, match="tesseract missing"):
            ocr_pdf(sample_pdf, output)
