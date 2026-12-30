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
        assert doc.pages[0].extract_text().strip().splitlines()[-1] == "1"
        assert doc.pages[1].extract_text().strip().splitlines()[-1] == "2"
        assert doc.pages[2].extract_text().strip().splitlines()[-1] == "3"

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


def test_occupied_footer_preserves_destination(tmp_path: Path) -> None:
    import pytest
    from reportlab.pdfgen.canvas import Canvas

    source = tmp_path / "occupied.pdf"
    target = tmp_path / "output.pdf"
    target.write_bytes(b"existing")
    canvas = Canvas(str(source), pagesize=(200, 100))
    canvas.showPage()
    canvas.rect(0, 0, 200, 50, fill=1)
    canvas.save()
    with pytest.raises(ValueError, match="footer for page 2"):
        add_page_numbers(source, target)
    assert target.read_bytes() == b"existing"


def test_number_avoids_caption_in_rotated_crop(tmp_path: Path) -> None:
    from pypdf import PdfWriter
    from reportlab.pdfgen.canvas import Canvas

    from manipdf.core.render import document, render_image

    source = tmp_path / "cropped.pdf"
    target = tmp_path / "output.pdf"
    canvas = Canvas(str(source), pagesize=(140, 240))
    canvas.rect(80, 85, 40, 70, fill=1)
    canvas.save()
    writer = PdfWriter(clone_from=source)
    page = writer.pages[0]
    page.cropbox.lower_left = (20, 20)
    page.cropbox.upper_right = (120, 220)
    page.rotate(90)
    writer.write(tmp_path / "rotated.pdf")
    add_page_numbers(tmp_path / "rotated.pdf", target)
    with document(target) as doc:
        image = render_image(doc[0], 2).convert("L")
        assert image.size == (400, 200)
        assert image.crop((320, 140, 360, 170)).getextrema()[0] < 100


def test_replace_inline_preserves_punctuation_and_order(tmp_path: Path) -> None:
    from reportlab.pdfgen.canvas import Canvas

    from manipdf.core.render import document

    source = tmp_path / "source.pdf"
    target = tmp_path / "edit.pdf"
    canvas = Canvas(str(source))
    canvas.drawString(20, 500, "Alpha Smith, Beta Smith.")
    canvas.drawString(20, 460, "Next line")
    canvas.save()
    assert find_replace_text(source, "Smith", "Jones", target) == 2
    expected = "Alpha Jones, Beta Jones. Next line".split()
    assert PdfReader(target).pages[0].extract_text().split() == expected
    with document(target) as doc:
        page = doc[0]
        assert page.get_textpage().get_text_bounded().split() == expected


def test_edit_preserves_vector_font_and_suffix(tmp_path: Path) -> None:
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen.canvas import Canvas

    source = tmp_path / "source.pdf"
    target = tmp_path / "edit.pdf"
    canvas = Canvas(str(source))
    canvas.setFont("Times-Bold", 18)
    canvas.drawString(20, 500, "Smith, Alpha")
    canvas.save()
    writer = PdfWriter(clone_from=source)
    font = writer.pages[0]["/Resources"]["/Font"]["/F2"]
    font[NameObject("/FirstChar")] = NumberObject(32)
    font[NameObject("/LastChar")] = NumberObject(126)
    font[NameObject("/Widths")] = ArrayObject(
        NumberObject(stringWidth(chr(i), "Times-Bold", 1000)) for i in range(32, 127)
    )
    font[NameObject("/FontDescriptor")] = DictionaryObject(
        {NameObject("/FontName"): NameObject("/Times-Bold")}
    )
    writer.write(tmp_path / "widths.pdf")
    assert find_replace_text(tmp_path / "widths.pdf", "Smith", "Jones", target) == 1
    page = PdfReader(target).pages[0]
    assert page.extract_text().strip() == "Jones, Alpha"
    assert len(page.images) == 0
    assert b"/F2 18 Tf" in page.get_contents().get_data()
