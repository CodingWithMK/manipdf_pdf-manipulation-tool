"""Comprehensive CLI unit tests covering all ManiPDF commands and options."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
from typer.testing import CliRunner

from manipdf.cli.main import app

runner = CliRunner()


# --- Organization CLI Commands ---


def test_cli_merge_and_missing_input(
    sample_pdf: Path, another_pdf: Path, tmp_path: Path
) -> None:
    output = tmp_path / "cli_merged.pdf"
    result = runner.invoke(
        app, ["merge", str(sample_pdf), str(another_pdf), "--output", str(output)]
    )
    assert result.exit_code == 0
    assert output.exists()
    with PdfReader(output) as doc:
        assert len(doc.pages) == 4

    missing = runner.invoke(
        app, ["merge", str(tmp_path / "nope.pdf"), "--output", str(output)]
    )
    assert missing.exit_code == 1


def test_cli_split_and_missing_input(sample_pdf: Path, tmp_path: Path) -> None:
    output_dir = tmp_path / "cli_split"
    result = runner.invoke(
        app, ["split", str(sample_pdf), "--output-dir", str(output_dir)]
    )
    assert result.exit_code == 0
    assert len(list(output_dir.glob("*.pdf"))) == 3

    missing = runner.invoke(
        app, ["split", str(tmp_path / "nope.pdf"), "-d", str(output_dir)]
    )
    assert missing.exit_code == 1


def test_cli_delete_success_empty_and_invalid(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "cli_deleted.pdf"
    result = runner.invoke(
        app, ["delete", str(sample_pdf), "--pages", "1", "--output", str(output)]
    )
    assert result.exit_code == 0
    with PdfReader(output) as doc:
        assert len(doc.pages) == 2

    empty = runner.invoke(
        app, ["delete", str(sample_pdf), "--pages", "   ", "-o", str(output)]
    )
    assert empty.exit_code == 0
    assert "No pages selected" in empty.output

    invalid = runner.invoke(
        app, ["delete", str(sample_pdf), "--pages", "99", "-o", str(output)]
    )
    assert invalid.exit_code == 1

    missing = runner.invoke(
        app, ["delete", str(tmp_path / "missing.pdf"), "-p", "1", "-o", str(output)]
    )
    assert missing.exit_code == 1


def test_cli_rotate_and_missing_input(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "cli_rotated.pdf"
    result = runner.invoke(
        app,
        ["rotate", str(sample_pdf), "--pages", "0:90,2:180", "--output", str(output)],
    )
    assert result.exit_code == 0
    with PdfReader(output) as doc:
        assert doc.pages[0].rotation == 90
        assert doc.pages[1].rotation == 0
        assert doc.pages[2].rotation == 180

    missing = runner.invoke(
        app, ["rotate", str(tmp_path / "nope.pdf"), "-p", "0:90", "-o", str(output)]
    )
    assert missing.exit_code == 1


def test_cli_extract_combined_separate_and_validation(
    sample_pdf: Path, tmp_path: Path
) -> None:
    combined = tmp_path / "extracted.pdf"
    res_combined = runner.invoke(
        app, ["extract", str(sample_pdf), "-p", "1,3", "-o", str(combined)]
    )
    assert res_combined.exit_code == 0
    with PdfReader(combined) as doc:
        assert len(doc.pages) == 2

    sep_dir = tmp_path / "extracted_sep"
    res_sep = runner.invoke(
        app,
        [
            "extract",
            str(sample_pdf),
            "-p",
            "1-2",
            "--extract-as-separate",
            "-d",
            str(sep_dir),
        ],
    )
    assert res_sep.exit_code == 0
    assert sorted(p.name for p in sep_dir.glob("*.pdf")) == [
        "sample_p001.pdf",
        "sample_p002.pdf",
    ]

    # Missing required --output when not separate
    err_no_out = runner.invoke(app, ["extract", str(sample_pdf), "-p", "1"])
    assert err_no_out.exit_code == 1

    # Missing required --output-dir when separate
    err_no_dir = runner.invoke(
        app, ["extract", str(sample_pdf), "-p", "1", "--extract-as-separate"]
    )
    assert err_no_dir.exit_code == 1

    # Missing input file
    err_missing = runner.invoke(
        app, ["extract", str(tmp_path / "missing.pdf"), "-p", "1", "-o", str(combined)]
    )
    assert err_missing.exit_code == 1


def test_cli_sort_and_missing_input(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "cli_sorted.pdf"
    result = runner.invoke(
        app, ["sort", str(sample_pdf), "--order", "3,2,1", "--output", str(output)]
    )
    assert result.exit_code == 0
    with PdfReader(output) as doc:
        assert doc.pages[0].extract_text().strip() == "Page 3"
        assert doc.pages[2].extract_text().strip() == "Page 1"

    empty = runner.invoke(
        app, ["sort", str(sample_pdf), "--order", "  ", "-o", str(output)]
    )
    assert empty.exit_code == 0
    assert "No order specified" in empty.output

    missing = runner.invoke(
        app, ["sort", str(tmp_path / "nope.pdf"), "-r", "1", "-o", str(output)]
    )
    assert missing.exit_code == 1


def test_cli_nup_and_missing_input(sample_pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "cli_nup.pdf"
    result = runner.invoke(
        app,
        ["nup", str(sample_pdf), "--rows", "1", "--cols", "2", "--output", str(output)],
    )
    assert result.exit_code == 0
    with PdfReader(output) as doc:
        assert len(doc.pages) == 2

    missing = runner.invoke(app, ["nup", str(tmp_path / "nope.pdf"), "-o", str(output)])
    assert missing.exit_code == 1


def test_cli_overlay_and_missing_inputs(
    sample_pdf: Path, another_pdf: Path, tmp_path: Path
) -> None:
    output = tmp_path / "cli_overlay.pdf"
    result = runner.invoke(
        app, ["overlay", str(sample_pdf), str(another_pdf), "--output", str(output)]
    )
    assert result.exit_code == 0
    with PdfReader(output) as doc:
        assert len(doc.pages) == 3
        assert "Another Page" in doc.pages[0].extract_text()

    missing_base = runner.invoke(
        app,
        ["overlay", str(tmp_path / "nope.pdf"), str(another_pdf), "-o", str(output)],
    )
    assert missing_base.exit_code == 1

    missing_ovl = runner.invoke(
        app, ["overlay", str(sample_pdf), str(tmp_path / "nope.pdf"), "-o", str(output)]
    )
    assert missing_ovl.exit_code == 1


# --- Security CLI Commands ---


def test_cli_encrypt_decrypt_and_wrong_password(
    sample_pdf: Path, tmp_path: Path
) -> None:
    encrypted = tmp_path / "cli_encrypted.pdf"
    result = runner.invoke(
        app,
        ["encrypt", str(sample_pdf), "--output", str(encrypted)],
        input="password\npassword\n",
    )
    assert result.exit_code == 0

    decrypted = tmp_path / "cli_decrypted.pdf"
    result_ok = runner.invoke(
        app,
        ["decrypt", str(encrypted), "--output", str(decrypted)],
        input="password\n",
    )
    assert result_ok.exit_code == 0
    assert decrypted.exists()

    decrypted_bad = tmp_path / "cli_decrypted_bad.pdf"
    result_bad = runner.invoke(
        app,
        ["decrypt", str(encrypted), "--password", "wrong", "-o", str(decrypted_bad)],
    )
    assert result_bad.exit_code == 1
    assert not decrypted_bad.exists()

    missing = runner.invoke(
        app, ["encrypt", str(tmp_path / "nope.pdf"), "-p", "pw", "-o", str(encrypted)]
    )
    assert missing.exit_code == 1


def test_cli_redact_and_watermark(sample_pdf: Path, tmp_path: Path) -> None:
    redacted = tmp_path / "cli_redacted.pdf"
    res_red = runner.invoke(
        app, ["redact", str(sample_pdf), "--text", "Page 2", "--output", str(redacted)]
    )
    assert res_red.exit_code == 0
    with PdfReader(redacted) as doc:
        assert "Page 2" not in doc.pages[1].extract_text()

    watermarked = tmp_path / "cli_watermarked.pdf"
    res_wm = runner.invoke(
        app,
        [
            "watermark",
            str(sample_pdf),
            "--text",
            "SECRET",
            "--output",
            str(watermarked),
        ],
    )
    assert res_wm.exit_code == 0
    with PdfReader(watermarked) as doc:
        assert "SECRET" in doc.pages[0].extract_text()


# --- Modification CLI Commands ---


def test_cli_number_edit_text_and_compress(sample_pdf: Path, tmp_path: Path) -> None:
    numbered = tmp_path / "cli_numbered.pdf"
    res_num = runner.invoke(app, ["number", str(sample_pdf), "-o", str(numbered)])
    assert res_num.exit_code == 0
    with PdfReader(numbered) as doc:
        assert doc.pages[0].extract_text().strip().splitlines()[-1] == "1"

    edited = tmp_path / "cli_edited.pdf"
    res_edit = runner.invoke(
        app,
        [
            "edit-text",
            str(sample_pdf),
            "--search",
            "Page",
            "--replace",
            "Leaf",
            "--output",
            str(edited),
        ],
    )
    assert res_edit.exit_code == 0
    with PdfReader(edited) as doc:
        assert "Leaf" in doc.pages[0].extract_text()

    compressed = tmp_path / "cli_compressed.pdf"
    res_comp = runner.invoke(app, ["compress", str(sample_pdf), "-o", str(compressed)])
    assert res_comp.exit_code == 0
    assert compressed.exists()


# --- Conversion CLI Commands ---


def test_cli_to_pdf_files_directory_empty_and_office(tmp_path: Path) -> None:
    img_dir = tmp_path / "images"
    img_dir.mkdir()
    img1 = img_dir / "1.jpg"
    img2 = img_dir / "2.png"
    Image.new("RGB", (100, 100), color="red").save(img1)
    Image.new("RGB", (100, 100), color="blue").save(img2)

    out_dir_pdf = tmp_path / "cli_dir.pdf"
    res_dir = runner.invoke(app, ["to-pdf", str(img_dir), "-o", str(out_dir_pdf)])
    assert res_dir.exit_code == 0
    with PdfReader(out_dir_pdf) as doc:
        assert len(doc.pages) == 2

    out_files_pdf = tmp_path / "cli_files.pdf"
    res_files = runner.invoke(
        app, ["to-pdf", str(img1), str(img2), "-o", str(out_files_pdf)]
    )
    assert res_files.exit_code == 0
    with PdfReader(out_files_pdf) as doc:
        assert len(doc.pages) == 2

    empty_dir = tmp_path / "empty_imgs"
    empty_dir.mkdir()
    res_empty = runner.invoke(app, ["to-pdf", str(empty_dir), "-o", str(out_dir_pdf)])
    assert res_empty.exit_code == 0
    assert "No valid input files" in res_empty.output

    docx = tmp_path / "memo.docx"
    docx.write_bytes(b"fake")
    with patch("manipdf.core.conversions.office_to_pdf") as mock_office:
        res_office = runner.invoke(
            app, ["to-pdf", str(docx), "-o", str(tmp_path / "memo.pdf")]
        )
        assert res_office.exit_code == 0
        mock_office.assert_called_once_with(docx, tmp_path)

    missing = runner.invoke(
        app, ["to-pdf", str(tmp_path / "nope.png"), "-o", str(out_dir_pdf)]
    )
    assert missing.exit_code == 1


def test_cli_from_pdf_render_and_extract(sample_pdf: Path, tmp_path: Path) -> None:
    render_dir = tmp_path / "rendered"
    res_render = runner.invoke(
        app, ["from-pdf", str(sample_pdf), "--output-dir", str(render_dir)]
    )
    assert res_render.exit_code == 0
    assert len(list(render_dir.glob("*.png"))) == 3

    # Embedded image extraction
    img_path = tmp_path / "embed.png"
    Image.new("RGB", (40, 40), color="purple").save(img_path)
    pdf_with_img = tmp_path / "has_img.pdf"
    doc = Canvas(str(pdf_with_img))
    doc.drawImage(str(img_path), 0, 0)
    doc.save()

    extract_dir = tmp_path / "extracted_imgs"
    res_ext = runner.invoke(
        app,
        ["from-pdf", str(pdf_with_img), "--extract", "--output-dir", str(extract_dir)],
    )
    assert res_ext.exit_code == 0
    assert len(list(extract_dir.iterdir())) >= 1


# --- Advanced & GUI CLI Commands ---


def test_cli_blank_compare_ocr_and_gui(
    sample_pdf: Path, another_pdf: Path, tmp_path: Path
) -> None:
    blank_out = tmp_path / "blank.pdf"
    res_blank = runner.invoke(app, ["blank", "--pages", "4", "-o", str(blank_out)])
    assert res_blank.exit_code == 0
    with PdfReader(blank_out) as doc:
        assert len(doc.pages) == 4

    comp_out = tmp_path / "compared.pdf"
    res_comp = runner.invoke(
        app, ["compare", str(sample_pdf), str(another_pdf), "-o", str(comp_out)]
    )
    assert res_comp.exit_code == 0
    with PdfReader(comp_out) as doc:
        assert len(doc.pages) == 1

    ocr_out = tmp_path / "ocr.pdf"
    with patch("manipdf.core.advanced.ocr_pdf") as mock_ocr:
        res_ocr = runner.invoke(
            app, ["ocr", str(sample_pdf), "--lang", "deu", "-o", str(ocr_out)]
        )
        assert res_ocr.exit_code == 0
        mock_ocr.assert_called_once_with(sample_pdf, ocr_out, "deu")

    with patch(
        "manipdf.core.advanced.ocr_pdf",
        side_effect=RuntimeError("tesseract missing"),
    ):
        res_ocr_err = runner.invoke(app, ["ocr", str(sample_pdf), "-o", str(ocr_out)])
        assert res_ocr_err.exit_code == 1

    with patch("manipdf.gui.main.main") as mock_gui_main:
        res_gui = runner.invoke(app, ["gui"])
        assert res_gui.exit_code == 0
        mock_gui_main.assert_called_once()


def test_redact_missing_text(sample_pdf: Path, tmp_path: Path) -> None:
    target = tmp_path / "redact.pdf"
    result = runner.invoke(
        app, ["redact", str(sample_pdf), "-t", "absent", "-o", str(target)]
    )
    assert result.exit_code == 1
    assert "No matches" in result.stderr
    assert not target.exists()
