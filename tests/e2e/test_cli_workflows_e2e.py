"""End-to-end CLI workflow tests invoking the real manipdf CLI via subprocess."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from pypdf import PdfReader


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    """Execute manipdf CLI as a real subprocess."""
    cmd = [sys.executable, "-m", "manipdf.cli.main", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def test_e2e_organization_pipeline(rust_pdf: Path, tmp_path: Path) -> None:
    """E2E: extract -> rotate -> delete -> sort -> split -> merge roundtrip."""
    extracted = tmp_path / "step1_extracted.pdf"
    res = _run_cli("extract", str(rust_pdf), "-p", "1-5", "-o", str(extracted))
    assert res.returncode == 0, res.stderr
    with PdfReader(extracted) as doc:
        assert len(doc.pages) == 5

    rotated = tmp_path / "step2_rotated.pdf"
    res = _run_cli("rotate", str(extracted), "-p", "0:90,4:180", "-o", str(rotated))
    assert res.returncode == 0, res.stderr
    with PdfReader(rotated) as doc:
        assert doc.pages[0].rotation == 90
        assert doc.pages[4].rotation == 180

    deleted = tmp_path / "step3_deleted.pdf"
    res = _run_cli("delete", str(rotated), "-p", "3", "-o", str(deleted))
    assert res.returncode == 0, res.stderr
    with PdfReader(deleted) as doc:
        assert len(doc.pages) == 4

    sorted_pdf = tmp_path / "step4_sorted.pdf"
    res = _run_cli("sort", str(deleted), "-r", "4,3,2,1", "-o", str(sorted_pdf))
    assert res.returncode == 0, res.stderr
    with PdfReader(sorted_pdf) as doc:
        assert len(doc.pages) == 4
        assert doc.pages[0].rotation == 180
        assert doc.pages[3].rotation == 90

    split_dir = tmp_path / "step5_split"
    res = _run_cli("split", str(sorted_pdf), "-d", str(split_dir))
    assert res.returncode == 0, res.stderr
    split_files = sorted(split_dir.glob("page_*.pdf"))
    assert len(split_files) == 4

    merged = tmp_path / "step6_merged.pdf"
    res = _run_cli(
        "merge",
        *(str(p) for p in split_files),
        "-o",
        str(merged),
    )
    assert res.returncode == 0, res.stderr
    with PdfReader(merged) as doc:
        assert len(doc.pages) == 4
        assert doc.pages[0].rotation == 180
        assert doc.pages[3].rotation == 90


def test_e2e_security_and_modification_pipeline(rust_pdf: Path, tmp_path: Path) -> None:
    """E2E: extract -> edit-text -> redact -> watermark -> number -> compress
    -> encrypt -> decrypt."""
    subset = tmp_path / "subset.pdf"
    res = _run_cli("extract", str(rust_pdf), "-p", "1-3", "-o", str(subset))
    assert res.returncode == 0, res.stderr

    edited = tmp_path / "edited.pdf"
    res = _run_cli(
        "edit-text",
        str(subset),
        "--search",
        "Obsidian",
        "--replace",
        "ManiPDF",
        "-o",
        str(edited),
    )
    assert res.returncode == 0, res.stderr

    redacted = tmp_path / "redacted.pdf"
    res = _run_cli("redact", str(edited), "--text", "Rust", "-o", str(redacted))
    assert res.returncode == 0, res.stderr

    watermarked = tmp_path / "watermarked.pdf"
    res = _run_cli(
        "watermark", str(redacted), "--text", "E2E VERIFIED", "-o", str(watermarked)
    )
    assert res.returncode == 0, res.stderr

    numbered = tmp_path / "numbered.pdf"
    res = _run_cli("number", str(watermarked), "-o", str(numbered))
    assert res.returncode == 0, res.stderr

    compressed = tmp_path / "compressed.pdf"
    res = _run_cli("compress", str(numbered), "-o", str(compressed))
    assert res.returncode == 0, res.stderr

    encrypted = tmp_path / "encrypted.pdf"
    res = _run_cli(
        "encrypt", str(compressed), "--password", "e2ePass!", "-o", str(encrypted)
    )
    assert res.returncode == 0, res.stderr
    with PdfReader(encrypted) as doc:
        assert doc.is_encrypted

    # Wrong password must fail
    bad_decrypt = tmp_path / "bad_decrypt.pdf"
    res_bad = _run_cli(
        "decrypt", str(encrypted), "--password", "wrong", "-o", str(bad_decrypt)
    )
    assert res_bad.returncode == 1
    assert not bad_decrypt.exists()

    decrypted = tmp_path / "decrypted.pdf"
    res = _run_cli(
        "decrypt", str(encrypted), "--password", "e2ePass!", "-o", str(decrypted)
    )
    assert res.returncode == 0, res.stderr

    with PdfReader(decrypted) as doc:
        assert not doc.is_encrypted
        assert len(doc.pages) == 3
        first_page_text = doc.pages[0].extract_text()
        assert "E2E VERIFIED" in first_page_text
        assert "1" in first_page_text.splitlines()
        assert "ManiPDF" in first_page_text
        assert "Obsidian" not in doc.pages[0].extract_text()
        assert "Rust" not in doc.pages[0].extract_text()


def test_e2e_conversions_nup_overlay_and_compare(
    rust_pdf: Path, tmp_path: Path
) -> None:
    """E2E: extract -> from-pdf -> to-pdf -> nup -> blank -> overlay -> compare."""
    two_pages = tmp_path / "two_pages.pdf"
    res = _run_cli("extract", str(rust_pdf), "-p", "1-2", "-o", str(two_pages))
    assert res.returncode == 0, res.stderr

    img_dir = tmp_path / "rendered_imgs"
    res = _run_cli("from-pdf", str(two_pages), "-d", str(img_dir))
    assert res.returncode == 0, res.stderr
    assert len(list(img_dir.glob("*.png"))) == 2

    rebuilt = tmp_path / "rebuilt_from_imgs.pdf"
    res = _run_cli("to-pdf", str(img_dir), "-o", str(rebuilt))
    assert res.returncode == 0, res.stderr
    with PdfReader(rebuilt) as doc:
        assert len(doc.pages) == 2

    nup_out = tmp_path / "nup_1x2.pdf"
    res = _run_cli("nup", str(rebuilt), "-r", "1", "-c", "2", "-o", str(nup_out))
    assert res.returncode == 0, res.stderr
    with PdfReader(nup_out) as doc:
        assert len(doc.pages) == 1

    blank_stamp = tmp_path / "blank_stamp.pdf"
    res = _run_cli("blank", "-p", "1", "-o", str(blank_stamp))
    assert res.returncode == 0, res.stderr

    stamped_src = tmp_path / "stamped_src.pdf"
    res = _run_cli(
        "watermark", str(blank_stamp), "-t", "OVERLAY E2E", "-o", str(stamped_src)
    )
    assert res.returncode == 0, res.stderr

    overlaid = tmp_path / "overlaid.pdf"
    res = _run_cli("overlay", str(two_pages), str(stamped_src), "-o", str(overlaid))
    assert res.returncode == 0, res.stderr

    compared = tmp_path / "compared.pdf"
    res = _run_cli("compare", str(two_pages), str(overlaid), "-o", str(compared))
    assert res.returncode == 0, res.stderr
    with PdfReader(compared) as doc:
        assert len(doc.pages) == 2
        assert "OVERLAY E2E" not in doc.pages[0].extract_text()
        assert doc.pages[0].extract_text().count("Rust for Beginners") == 1
    with PdfReader(overlaid) as doc:
        assert "OVERLAY E2E" in doc.pages[1].extract_text()

    from manipdf.core.render import document, render_image

    with document(compared) as result:
        image = render_image(result[0], 1)
        red, green, _ = image.split()
        from PIL import ImageChops

        assert ImageChops.subtract(red, green).getextrema()[1] > 80


def test_e2e_extract_separate_pages(rust_pdf: Path, tmp_path: Path) -> None:
    """E2E: extract --extract-as-separate writes individually named page PDFs."""
    sep_dir = tmp_path / "separate_pages"
    res = _run_cli(
        "extract",
        str(rust_pdf),
        "-p",
        "1, 3",
        "--extract-as-separate",
        "-d",
        str(sep_dir),
    )
    assert res.returncode == 0, res.stderr
    generated = sorted(sep_dir.glob("*.pdf"))
    assert len(generated) == 2
    assert generated[0].name == f"{rust_pdf.stem}_p001.pdf"
    assert generated[1].name == f"{rust_pdf.stem}_p003.pdf"
    for pdf_path in generated:
        with PdfReader(pdf_path) as doc:
            assert len(doc.pages) == 1
