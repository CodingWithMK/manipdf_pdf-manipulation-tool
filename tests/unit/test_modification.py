"""Unit tests for manipdf.core.modification."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from manipdf.core.modification import (
    add_page_numbers,
    compress_pdf,
    find_replace_text,
)


def test_add_page_numbers_default_and_custom(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "numbered.pdf"
    add_page_numbers(sample_pdf, output)
    assert output.exists()
    with PdfReader(output) as doc:
        assert "Page 1 of 3" in doc.pages[0].extract_text()
        assert "Page 2 of 3" in doc.pages[1].extract_text()
        assert "Page 3 of 3" in doc.pages[2].extract_text()

    custom_output = tmp_path / "numbered_custom.pdf"
    add_page_numbers(
        sample_pdf,
        custom_output,
        text_format="[{page}/{total}]",
        fontsize=12,
        margin_bottom=30,
    )
    with PdfReader(custom_output) as doc:
        assert "[1/3]" in doc.pages[0].extract_text()
        assert "[3/3]" in doc.pages[2].extract_text()


def test_compress_pdf(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "compressed.pdf"
    compress_pdf(sample_pdf, output)
    assert output.exists()
    with PdfReader(output) as doc:
        assert len(doc.pages) == 3
        assert doc.pages[0].extract_text().strip() == "Page 1"


def test_find_replace_text_match_and_no_match(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "replaced.pdf"
    count = find_replace_text(sample_pdf, "Page", "Leaf", output)
    assert count == 3
    with PdfReader(output) as doc:
        for page in doc.pages:
            text = page.extract_text()
            assert "Leaf" in text
            assert "Page" not in text

    no_match_out = tmp_path / "replaced_none.pdf"
    assert find_replace_text(sample_pdf, "MissingPhrase", "X", no_match_out) == 0
    with PdfReader(no_match_out) as doc:
        assert "Page 1" in doc.pages[0].extract_text()
