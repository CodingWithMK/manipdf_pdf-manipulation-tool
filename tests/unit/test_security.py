"""Unit tests for manipdf.core.security."""

from __future__ import annotations

from pathlib import Path

import fitz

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

    with fitz.open(encrypted) as doc:
        assert doc.needs_pass
        assert doc.authenticate("wrong") == 0

    assert decrypt_pdf(encrypted, password, decrypted) is True
    assert decrypted.exists()

    with fitz.open(decrypted) as doc:
        assert not doc.needs_pass
        assert len(doc) == 3
        assert doc[0].get_text().strip() == "Page 1"


def test_decrypt_wrong_password_returns_false(
    sample_pdf: Path, tmp_path: Path
) -> None:
    encrypted = tmp_path / "encrypted.pdf"
    decrypted = tmp_path / "decrypted_fail.pdf"
    encrypt_pdf(sample_pdf, "correct", encrypted)

    assert decrypt_pdf(encrypted, "incorrect", decrypted) is False
    assert not decrypted.exists()


def test_decrypt_unencrypted_pdf_succeeds(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "unencrypted_copy.pdf"
    assert decrypt_pdf(sample_pdf, "unused", output) is True
    assert output.exists()
    with fitz.open(output) as doc:
        assert len(doc) == 3


def test_redact_text_found_and_not_found(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "redacted.pdf"
    count = redact_text(sample_pdf, "Page 2", output)
    assert count == 1
    with fitz.open(output) as doc:
        assert not doc[1].search_for("Page 2")
        assert doc[0].search_for("Page 1")

    output_zero = tmp_path / "redacted_none.pdf"
    zero_count = redact_text(sample_pdf, "NONEXISTENT_TOKEN", output_zero)
    assert zero_count == 0
    with fitz.open(output_zero) as doc:
        assert len(doc) == 3


def test_add_watermark_text_default_and_custom(
    sample_pdf: Path, tmp_path: Path
) -> None:
    output = tmp_path / "watermarked.pdf"
    add_watermark_text(
        sample_pdf, "CONFIDENTIAL", output, opacity=0.35, fontsize=36, rotate=90
    )
    assert output.exists()
    with fitz.open(output) as doc:
        assert len(doc) == 3
        for page in doc:
            assert "CONFIDENTIAL" in page.get_text()
