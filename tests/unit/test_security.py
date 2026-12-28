"""Unit tests for manipdf.core.security."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from manipdf.core.security import (
    add_watermark_text,
    decrypt_pdf,
    encrypt_pdf,
    redact_text,
)


def test_encryption_decryption_roundtrip(sample_pdf: Path, tmp_path: Path) -> None:
    encrypted = tmp_path / "encrypted.pdf"
    decrypted = tmp_path / "decrypted.pdf"
    password = "secret_password"

    encrypt_pdf(sample_pdf, password, encrypted)
    assert encrypted.exists()

    with PdfReader(encrypted) as doc:
        assert doc.is_encrypted
        assert doc.decrypt("wrong") == 0

    assert decrypt_pdf(encrypted, password, decrypted) is True
    assert decrypted.exists()

    with PdfReader(decrypted) as doc:
        assert not doc.is_encrypted
        assert len(doc.pages) == 3
        assert doc.pages[0].extract_text().strip() == "Page 1"


def test_decrypt_wrong_password_returns_false(sample_pdf: Path, tmp_path: Path) -> None:
    encrypted = tmp_path / "encrypted.pdf"
    decrypted = tmp_path / "decrypted_fail.pdf"
    encrypt_pdf(sample_pdf, "correct", encrypted)

    assert decrypt_pdf(encrypted, "incorrect", decrypted) is False
    assert not decrypted.exists()


def test_decrypt_unencrypted_pdf_succeeds(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "unencrypted_copy.pdf"
    assert decrypt_pdf(sample_pdf, "unused", output) is True
    assert output.exists()
    with PdfReader(output) as doc:
        assert len(doc.pages) == 3


def test_redact_text_found_and_not_found(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "redacted.pdf"
    count = redact_text(sample_pdf, "Page 2", output)
    assert count == 1
    with PdfReader(output) as doc:
        assert "Page 2" not in doc.pages[1].extract_text()
        assert "Page 1" in doc.pages[0].extract_text()

    output_zero = tmp_path / "redacted_none.pdf"
    zero_count = redact_text(sample_pdf, "NONEXISTENT_TOKEN", output_zero)
    assert zero_count == 0
    with PdfReader(output_zero) as doc:
        assert len(doc.pages) == 3


def test_add_watermark_text_default_and_custom(
    sample_pdf: Path, tmp_path: Path
) -> None:
    output = tmp_path / "watermarked.pdf"
    add_watermark_text(
        sample_pdf, "CONFIDENTIAL", output, opacity=0.35, fontsize=36, rotate=90
    )
    assert output.exists()
    with PdfReader(output) as doc:
        assert len(doc.pages) == 3
        for page in doc.pages:
            assert "CONFIDENTIAL" in page.extract_text()


def test_redaction_after_replacement_masks_pixels(tmp_path: Path) -> None:
    from reportlab.pdfgen.canvas import Canvas

    from manipdf.core.modification import find_replace_text

    source = tmp_path / "source.pdf"
    edited = tmp_path / "edited.pdf"
    output = tmp_path / "masked.pdf"
    canvas = Canvas(str(source), pagesize=(240, 100))
    canvas.drawString(10, 60, "Sample Rust. Replace")
    canvas.save()
    assert find_replace_text(source, "Replace", "New", edited) == 1
    assert redact_text(edited, "Rust", output) == 1
    page = PdfReader(output).pages[0]
    assert "Rust" not in page.extract_text()
    assert "New" in page.extract_text()
    # Original ink bounds in PDF points projected onto the 300 dpi image.
    image = page.images[0].image
    region = image.crop(tuple(round(value * 300 / 72) for value in (55, 32, 77, 40)))
    assert region.convert("L").getextrema() == (0, 0)
