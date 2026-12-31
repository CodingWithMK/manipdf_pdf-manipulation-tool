"""Raster and extraction regressions for rebuilt and composited pages."""

from contextlib import closing
from pathlib import Path

from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from manipdf.core.organization import overlay_pdf
from manipdf.core.render import document, render_image
from manipdf.core.text_edits import register_font, rewrite_matches


def test_visible_edit_and_searchable_neighbors(tmp_path: Path) -> None:
    source, edited, masked = (tmp_path / name for name in ("a.pdf", "b.pdf", "c.pdf"))
    page = Canvas(str(source), pagesize=(300, 160))
    page.setFont(register_font(), 18)
    label = "Uluda\u011f Organlar\u0131"
    page.drawString(20, 120, label)
    page.drawString(20, 70, "Replace")
    page.drawString(20, 20, "Sensitive")
    page.save()
    assert rewrite_matches(source, edited, "Replace", "Visible") == 1
    assert rewrite_matches(edited, masked, "Sensitive", None) == 1
    for path in (edited, masked):
        assert label in PdfReader(path).pages[0].extract_text()
        with document(path) as doc, closing(doc[0]) as p, render_image(p, 2) as im:
            assert im.crop((40, 150, 175, 180)).convert("L").getextrema() == (0, 255)
    with document(masked) as doc, closing(doc[0]) as p, render_image(p, 2) as im:
        assert im.crop((45, 260, 190, 276)).convert("L").getextrema() == (0, 0)


def test_opaque_stamp_blends_as_one_layer(tmp_path: Path) -> None:
    base, stamp, result = (tmp_path / name for name in ("a.pdf", "b.pdf", "c.pdf"))
    for path, gray in ((base, 0), (stamp, 1)):
        page = Canvas(str(path), pagesize=(120, 80))
        page.setFillGray(gray)
        for _ in range(2):
            page.rect(0, 0, 120, 80, stroke=0, fill=1)
        page.save()
    overlay_pdf(base, stamp, result, 0.5)
    with document(result) as doc, closing(doc[0]) as p, render_image(p, 1) as im:
        assert im.size == (120, 80)
        assert 125 <= im.convert("L").getpixel((60, 40)) <= 130


def test_diagonal_watermark_keeps_dark_ink(tmp_path: Path) -> None:
    from manipdf.core.security import add_watermark_text

    source = tmp_path / "page.pdf"
    output = tmp_path / "watermark.pdf"
    page = Canvas(str(source), pagesize=(400, 300))
    page.setFillGray(1)
    page.rect(0, 0, 400, 300, fill=1, stroke=0)
    page.setFillGray(0)
    page.rect(0, 140, 400, 20, fill=1, stroke=0)
    page.save()
    add_watermark_text(source, "BenchMarker", output)
    with document(output) as doc, closing(doc[0]) as p, render_image(p, 1) as im:
        gray = im.convert("L")
        assert gray.crop((0, 141, 400, 159)).getextrema() == (0, 0)
        assert gray.crop((0, 200, 125, 300)).getextrema()[0] < 245
        assert gray.crop((275, 0, 400, 100)).getextrema()[0] < 245
        assert gray.crop((0, 0, 125, 100)).getextrema() == (255, 255)
