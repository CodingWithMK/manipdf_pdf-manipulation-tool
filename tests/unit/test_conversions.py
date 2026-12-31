"""Unit tests for manipdf.core.conversions."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from manipdf.core.conversions import (
    extract_images_from_pdf,
    images_to_pdf,
    office_to_pdf,
    pdf_to_images,
)


def test_images_to_pdf(tmp_path: Path) -> None:
    img1 = tmp_path / "1.png"
    img2 = tmp_path / "2.jpg"
    Image.new("RGB", (120, 80), color="red").save(img1)
    Image.new("RGB", (100, 100), color="blue").save(img2)

    output = tmp_path / "images.pdf"
    images_to_pdf([img1, img2], output)
    assert output.exists()
    with PdfReader(output) as doc:
        assert len(doc.pages) == 2
        for page, codec in zip(doc.pages, ("/FlateDecode", "/DCTDecode"), strict=True):
            image = next(iter(page["/Resources"]["/XObject"].values())).get_object()
            assert image["/Filter"] == [codec]
        assert doc.pages[0].images[0].image.getpixel((0, 0)) == (255, 0, 0)
        assert doc.pages[1].images[0].data == img2.read_bytes()


def test_images_to_pdf_preserves_alpha_and_dpi(tmp_path: Path) -> None:
    path = tmp_path / "transparent.png"
    image = Image.new("RGBA", (144, 72), (15, 40, 70, 128))
    image.putpixel((0, 0), (255, 255, 255, 0))
    image.save(path, dpi=(144, 72))
    output = tmp_path / "transparent.pdf"
    images_to_pdf([path], output)

    with PdfReader(output, strict=True) as doc:
        page = doc.pages[0]
        assert float(page.mediabox.width) == pytest.approx(72, abs=0.02)
        assert float(page.mediabox.height) == pytest.approx(72, abs=0.02)
        assert page.images[0].image.getpixel((0, 0))[3] == 0
        assert page.images[0].image.getpixel((1, 0)) == (15, 40, 70, 128)


def test_pdf_to_images_respects_dpi(sample_pdf: Path, tmp_path: Path) -> None:
    low_dir = tmp_path / "low_dpi"
    high_dir = tmp_path / "high_dpi"
    low_imgs = pdf_to_images(sample_pdf, low_dir, dpi=72)
    high_imgs = pdf_to_images(sample_pdf, high_dir, dpi=144)

    assert len(low_imgs) == 3
    assert len(high_imgs) == 3
    assert all(p.exists() for p in low_imgs + high_imgs)
    with Image.open(low_imgs[0]) as im_low, Image.open(high_imgs[0]) as im_high:
        assert im_high.width > im_low.width
        assert im_high.height > im_low.height


def test_extract_images_from_pdf_present_and_absent(
    sample_pdf: Path, tmp_path: Path
) -> None:
    # PDF without images returns empty list
    empty_out = tmp_path / "no_imgs"
    assert extract_images_from_pdf(sample_pdf, empty_out) == []
    assert empty_out.exists()

    # PDF with embedded image extracts it cleanly
    pdf_path = tmp_path / "with_image.pdf"
    img_path = tmp_path / "source.png"
    Image.new("RGB", (50, 50), color="green").save(img_path)

    doc = Canvas(str(pdf_path))
    doc.drawImage(str(img_path), 0, 0)
    doc.showPage()
    doc.drawImage(str(img_path), 10, 10)
    doc.save()

    output_dir = tmp_path / "extracted"
    extracted = extract_images_from_pdf(pdf_path, output_dir)
    assert len(extracted) == 2
    assert len(extract_images_from_pdf(pdf_path, tmp_path / "unique", unique=True)) == 1
    assert all(p.exists() for p in extracted)


def test_office_to_pdf_success_and_error_paths(tmp_path: Path) -> None:
    docx_path = tmp_path / "report.docx"
    docx_path.write_bytes(b"dummy")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    fake_soffice = tmp_path / "soffice"

    with (
        patch(
            "manipdf.core.conversions.resolve_libreoffice_cmd",
            return_value=(fake_soffice, "bundled"),
        ),
        patch("manipdf.core.conversions.subprocess.run") as mock_run,
    ):
        result = office_to_pdf(docx_path, out_dir)
        assert result == out_dir / "report.pdf"
        mock_run.assert_called_once()
        cmd = mock_run.call_args.args[0]
        assert cmd[0] == str(fake_soffice)
        assert any(arg.startswith("-env:UserInstallation=file://") for arg in cmd)
        assert "--headless" in cmd

    with (
        patch(
            "manipdf.core.conversions.resolve_libreoffice_cmd",
            return_value=(fake_soffice, "system"),
        ),
        patch(
            "manipdf.core.conversions.subprocess.run",
            side_effect=subprocess.CalledProcessError(1, "soffice", stderr=b"bad doc"),
        ),
    ):
        with pytest.raises(RuntimeError, match="Office conversion failed: bad doc"):
            office_to_pdf(docx_path, out_dir)

    with (
        patch(
            "manipdf.core.conversions.resolve_libreoffice_cmd",
            return_value=(fake_soffice, "system"),
        ),
        patch(
            "manipdf.core.conversions.subprocess.run",
            side_effect=FileNotFoundError("no libreoffice"),
        ),
    ):
        with pytest.raises(RuntimeError, match="LibreOffice not found"):
            office_to_pdf(docx_path, out_dir)

    with patch(
        "manipdf.core.conversions.resolve_libreoffice_cmd",
        return_value=(None, "missing"),
    ):
        with pytest.raises(RuntimeError, match="LibreOffice not found"):
            office_to_pdf(docx_path, out_dir)
