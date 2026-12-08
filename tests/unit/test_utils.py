"""Unit tests for manipdf.core.utils."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from PIL import Image

from manipdf.core.utils import (
    get_page_count,
    get_pdf_thumbnails,
    parse_page_intervals,
)


def test_parse_page_intervals_basic() -> None:
    assert parse_page_intervals("1, 3, 5", 10) == [0, 2, 4]
    assert parse_page_intervals("1-3, 5", 10) == [0, 1, 2, 4]
    assert parse_page_intervals("2, , 4,", 10) == [1, 3]


def test_parse_page_intervals_overlap_and_sorting() -> None:
    assert parse_page_intervals("1-5, 3-7", 10) == [0, 1, 2, 3, 4, 5, 6]
    assert parse_page_intervals("10, 1-2, 5", 10) == [0, 1, 4, 9]


def test_parse_page_intervals_out_of_bounds() -> None:
    with pytest.raises(ValueError, match="Page 0 out of bounds"):
        parse_page_intervals("0", 10)
    with pytest.raises(ValueError, match="Page 11 out of bounds"):
        parse_page_intervals("1, 11", 10)
    with pytest.raises(ValueError, match="Range 5-15 out of bounds"):
        parse_page_intervals("5-15", 10)
    with pytest.raises(ValueError, match="Range 0-2 out of bounds"):
        parse_page_intervals("0-2", 10)


def test_parse_page_intervals_invalid_syntax() -> None:
    with pytest.raises(ValueError, match="Invalid page syntax"):
        parse_page_intervals("1, abc", 10)
    with pytest.raises(ValueError, match="Invalid range: 5-1"):
        parse_page_intervals("5-1", 10)


def test_parse_page_intervals_no_sort_no_dedup() -> None:
    assert parse_page_intervals("3, 2, 1", 10, sort_and_deduplicate=False) == [2, 1, 0]
    assert parse_page_intervals("1, 1, 2", 10, sort_and_deduplicate=False) == [0, 0, 1]
    assert parse_page_intervals("1-2, 1", 10, sort_and_deduplicate=False) == [0, 1, 0]


def test_parse_page_intervals_empty() -> None:
    assert parse_page_intervals("", 10) == []
    assert parse_page_intervals("   ", 10) == []


def test_get_page_count(sample_pdf: Path, tmp_path: Path) -> None:
    assert get_page_count(sample_pdf) == 3
    with pytest.raises(FileNotFoundError, match="File not found"):
        get_page_count(tmp_path / "does_not_exist.pdf")


def test_get_pdf_thumbnails(sample_pdf: Path) -> None:
    thumbs_low = get_pdf_thumbnails(sample_pdf, dpi=36)
    thumbs_high = get_pdf_thumbnails(sample_pdf, dpi=72)

    assert len(thumbs_low) == 3
    assert len(thumbs_high) == 3

    img_low = Image.open(io.BytesIO(thumbs_low[0]))
    img_high = Image.open(io.BytesIO(thumbs_high[0]))
    assert img_low.format == "PNG"
    assert img_high.width > img_low.width
