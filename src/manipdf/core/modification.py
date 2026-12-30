from collections.abc import Callable
from contextlib import closing
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

from .render import document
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
    text_format: str = "{page}",
    fontsize: int = 10,
    margin_bottom: int = 20,
) -> None:
    if fontsize <= 0 or margin_bottom < 0:
        raise ValueError("Invalid page number size or margin.")

    def draw(canvas: Canvas, index: int, total: int, w: float, h: float) -> None:
        label = text_format.format(page=index, total=total)
        canvas.setFont("Helvetica", fontsize)
        half = canvas.stringWidth(label) / 2 + 3
        inset = max(30.0, half + 6)
        # Render only the displayed footer. This includes scanned captions and rules.
        with closing(doc[index - 1]) as page:
            crop = (0, 0, 0, max(0.0, page.get_height() - margin_bottom - fontsize - 4))
            with closing(
                page.render(scale=2, crop=crop, grayscale=True, draw_annots=True)
            ) as bitmap:
                strip = bitmap.to_pil()
                for x in (w / 2, w - inset, inset):
                    for y in (margin_bottom, min(12, margin_bottom)):
                        left, right = x - half, x + half
                        bottom, top = y - fontsize * 0.25 - 1, y + fontsize + 2
                        if left < 0 or right > w or bottom < 0 or top > h:
                            continue
                        bounds = (
                            int(left * 2),
                            strip.height - int(top * 2) - 1,
                            int(right * 2) + 1,
                            strip.height - int(bottom * 2),
                        )
                        if strip.crop(bounds).getextrema()[0] >= 235:
                            canvas.drawCentredString(x, y, label)
                            return
        raise ValueError(f"No clear footer for page {index}.")

    with document(input_path) as doc:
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
