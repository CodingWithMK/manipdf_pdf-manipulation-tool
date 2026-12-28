from collections.abc import Callable
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

from .text_edits import rewrite_matches


def stamp(
    input_path: Path,
    output_path: Path,
    draw: Callable[[Canvas, int, int, float, float], None],
) -> None:
    writer = PdfWriter(clone_from=input_path)
    for index, page in enumerate(writer.pages, 1):
        if page.rotation:
            page.transfer_rotation_to_content()
        box = page.cropbox
        w, h = float(box.width), float(box.height)
        data = BytesIO()
        canvas = Canvas(data, pagesize=(w, h))
        draw(canvas, index, len(writer.pages), w, h)
        canvas.save()
        page.merge_translated_page(
            PdfReader(data).pages[0], float(box.left), float(box.bottom)
        )
    writer.write(output_path)


def add_page_numbers(
    input_path: Path,
    output_path: Path,
    text_format: str = "Page {page} of {total}",
    fontsize: int = 10,
    margin_bottom: int = 20,
) -> None:
    def draw(canvas: Canvas, index: int, total: int, w: float, h: float) -> None:
        canvas.setFont("Helvetica", fontsize)
        canvas.drawCentredString(
            w / 2, margin_bottom, text_format.format(page=index, total=total)
        )

    stamp(input_path, output_path, draw)


def compress_pdf(input_path: Path, output_path: Path) -> None:
    writer = PdfWriter(clone_from=input_path)
    for page in writer.pages:
        page.compress_content_streams()
    writer.compress_identical_objects()
    writer.write(output_path)


def find_replace_text(
    input_path: Path, search_text: str, replace_text: str, output_path: Path
) -> int:
    return rewrite_matches(input_path, output_path, search_text, replace_text)
