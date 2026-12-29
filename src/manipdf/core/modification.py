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
    *,
    reusable: bool = False,
) -> None:
    writer = PdfWriter(clone_from=input_path)
    data = BytesIO()
    canvas = Canvas(data)
    pages = writer.pages
    total = len(pages)
    cache: dict[tuple[float, float, int], int] = {}
    overlays = []
    for index, page in enumerate(pages, 1):
        box = page.cropbox
        w, h = float(box.width), float(box.height)
        angle = page.rotation % 360
        key = (w, h, angle)
        if reusable and key in cache:
            overlays.append(cache[key])
            continue
        overlays.append(canvas.getPageNumber() - 1)
        cache[key] = overlays[-1]
        canvas.setPageSize((w, h))
        # Rotate the overlay into the page's coordinates. Keep /Rotate and
        # the underlying text matrix intact for subsequent edits.
        canvas.translate(*{0: (0, 0), 90: (w, 0), 180: (w, h), 270: (0, h)}[angle])
        canvas.rotate(angle)
        if angle in (90, 270):
            w, h = h, w
        draw(canvas, index, total, w, h)
        canvas.showPage()
    canvas.save()
    stamps = PdfReader(data).pages
    for page, overlay in zip(pages, overlays, strict=True):
        box = page.cropbox
        page.merge_translated_page(stamps[overlay], float(box.left), float(box.bottom))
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
