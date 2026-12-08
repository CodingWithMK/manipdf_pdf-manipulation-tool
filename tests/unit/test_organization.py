"""Unit tests for manipdf.core.organization."""

from __future__ import annotations

from pathlib import Path

import fitz

from manipdf.core.advanced import create_blank_pdf
from manipdf.core.organization import (
    delete_pages,
    extract_pages,
    extract_pages_as_separate_pdfs,
    merge_pdfs,
    nup_pdf,
    overlay_pdf,
    rotate_pages,
    sort_pages,
    split_pdf,
)
from manipdf.core.security import add_watermark_text


def test_merge_pdfs(sample_pdf: Path, another_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "merged.pdf"
    merge_pdfs([sample_pdf, another_pdf], output)
    assert output.exists()
    with fitz.open(output) as doc:
        assert len(doc) == 4
        assert doc[0].get_text().strip() == "Page 1"
        assert doc[3].get_text().strip() == "Another Page"


def test_merge_pdfs_multiple_preserves_order(
    sample_pdf: Path, another_pdf: Path, tmp_path: Path
) -> None:
    output = tmp_path / "merged_multi.pdf"
    merge_pdfs([another_pdf, sample_pdf, another_pdf], output)
    with fitz.open(output) as doc:
        assert len(doc) == 5
        assert doc[0].get_text().strip() == "Another Page"
        assert doc[1].get_text().strip() == "Page 1"
        assert doc[4].get_text().strip() == "Another Page"


def test_split_pdf(sample_pdf: Path, tmp_path: Path) -> None:
    output_dir = tmp_path / "split" / "nested"
    generated = split_pdf(sample_pdf, output_dir)
    assert len(generated) == 3
    assert all(p.exists() for p in generated)
    for idx, page_file in enumerate(generated, start=1):
        assert page_file.name == f"page_{idx}.pdf"
        with fitz.open(page_file) as doc:
            assert len(doc) == 1
            assert doc[0].get_text().strip() == f"Page {idx}"


def test_delete_pages_single_and_multiple(sample_pdf: Path, tmp_path: Path) -> None:
    out_single = tmp_path / "deleted_single.pdf"
    delete_pages(sample_pdf, [0], out_single)
    with fitz.open(out_single) as doc:
        assert len(doc) == 2
        assert doc[0].get_text().strip() == "Page 2"
        assert doc[1].get_text().strip() == "Page 3"

    out_multi = tmp_path / "deleted_multi.pdf"
    delete_pages(sample_pdf, [0, 2], out_multi)
    with fitz.open(out_multi) as doc:
        assert len(doc) == 1
        assert doc[0].get_text().strip() == "Page 2"


def test_rotate_pages(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "rotated.pdf"
    rotate_pages(sample_pdf, {0: 90, 2: 270}, output)
    with fitz.open(output) as doc:
        assert doc[0].rotation == 90
        assert doc[1].rotation == 0
        assert doc[2].rotation == 270


def test_extract_pages(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "extracted.pdf"
    extract_pages(sample_pdf, [0, 2], output)
    with fitz.open(output) as doc:
        assert len(doc) == 2
        assert doc[0].get_text().strip() == "Page 1"
        assert doc[1].get_text().strip() == "Page 3"


def test_sort_pages(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "sorted.pdf"
    sort_pages(sample_pdf, [2, 1, 0], output)
    with fitz.open(output) as doc:
        assert [p.get_text().strip() for p in doc] == ["Page 3", "Page 2", "Page 1"]


def test_sort_pages_allows_duplicates(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "sorted_dup.pdf"
    sort_pages(sample_pdf, [0, 0, 2], output)
    with fitz.open(output) as doc:
        assert [p.get_text().strip() for p in doc] == ["Page 1", "Page 1", "Page 3"]


def test_nup_pdf_grids(sample_pdf: Path, tmp_path: Path) -> None:
    out_2x2 = tmp_path / "nup_2x2.pdf"
    nup_pdf(sample_pdf, 2, 2, out_2x2)
    with fitz.open(out_2x2) as doc:
        assert len(doc) == 1
        text = doc[0].get_text()
        assert "Page 1" in text and "Page 2" in text and "Page 3" in text

    out_1x2 = tmp_path / "nup_1x2.pdf"
    nup_pdf(sample_pdf, 1, 2, out_1x2)
    with fitz.open(out_1x2) as doc:
        assert len(doc) == 2


def test_overlay_pdf(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "overlaid.pdf"
    blank_path = tmp_path / "blank.pdf"
    overlay_path = tmp_path / "overlay.pdf"
    create_blank_pdf(blank_path, pages=1)
    add_watermark_text(blank_path, "STAMPED", overlay_path)

    overlay_pdf(sample_pdf, overlay_path, output)
    assert output.exists()
    with fitz.open(output) as doc:
        assert len(doc) == 3
        assert all("STAMPED" in page.get_text() for page in doc)


def test_extract_pages_as_separate_pdfs(sample_pdf: Path, tmp_path: Path) -> None:
    output_dir = tmp_path / "separate"
    generated = extract_pages_as_separate_pdfs(sample_pdf, [0, 2], output_dir, "doc")
    assert len(generated) == 2
    assert all(p.exists() for p in generated)
    assert generated[0].name == "doc_p001.pdf"
    assert generated[1].name == "doc_p003.pdf"

    with fitz.open(generated[0]) as doc:
        assert len(doc) == 1
        assert doc[0].get_text().strip() == "Page 1"
    with fitz.open(generated[1]) as doc:
        assert len(doc) == 1
        assert doc[0].get_text().strip() == "Page 3"


def test_extract_pages_as_separate_pdfs_default_base_name(
    sample_pdf: Path, tmp_path: Path
) -> None:
    output_dir = tmp_path / "separate_default"
    generated = extract_pages_as_separate_pdfs(sample_pdf, [0, 1], output_dir)
    assert [p.name for p in generated] == ["sample_p001.pdf", "sample_p002.pdf"]


def test_extract_pages_as_separate_pdfs_empty_and_invalid_indices(
    sample_pdf: Path, tmp_path: Path
) -> None:
    empty_dir = tmp_path / "separate_empty"
    assert extract_pages_as_separate_pdfs(sample_pdf, [], empty_dir, "doc") == []

    invalid_dir = tmp_path / "separate_invalid"
    generated = extract_pages_as_separate_pdfs(
        sample_pdf, [-1, 0, 99, 1], invalid_dir, "doc"
    )
    assert [p.name for p in generated] == ["doc_p001.pdf", "doc_p002.pdf"]


def test_extract_pages_as_separate_pdfs_creates_nested_dir(
    sample_pdf: Path, tmp_path: Path
) -> None:
    output_dir = tmp_path / "nonexistent" / "nested" / "dir"
    generated = extract_pages_as_separate_pdfs(sample_pdf, [0], output_dir, "doc")
    assert len(generated) == 1
    assert output_dir.exists()
    assert generated[0].parent == output_dir
