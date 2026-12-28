"""Rebuild affected pages from masked pixels, without original streams."""

from contextlib import closing
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from PIL import ImageDraw
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from .render import document

SCALE = 300 / 72


def _rebuild(
    page: pdfium.PdfPage,
    text: pdfium.PdfTextPage,
    matches: list[tuple[int, int]],
    replacement: str | None,
) -> BytesIO:
    data = BytesIO()
    w, h = page.get_size()
    canvas = Canvas(data, pagesize=(w, h))
    with closing(page.render(scale=SCALE, draw_annots=True)) as bitmap:
        pos = bitmap.get_posconv(page)
        image = bitmap.to_pil().convert("RGB")
        draw = ImageDraw.Draw(image)
        labels = []
        cursor = 0
        text.count_rects()
        for start, length in matches:
            if start > cursor:
                _search_layer(canvas, text, cursor, start - cursor, pos, h)
            cursor = start + length
            n = text.count_rects(start, length)
            if n <= 0:
                raise ValueError("Cannot locate matched text safely.")
            for i in range(n):
                x0, b, r, t = text.get_rect(i)
                # Cover ascenders and descenders even on reconstructed text.
                pad = (t - b) * 0.25
                b -= pad
                t += pad
                x, y = pos.to_bitmap(x0, b)
                u, v = pos.to_bitmap(r, t)
                left, right = sorted((x, u))
                top, bottom = sorted((y, v))
                draw.rectangle(
                    (left - 3, top - 3, right + 3, bottom + 3),
                    fill="black" if replacement is None else "white",
                )
                if replacement and i == 0:
                    labels.append(
                        (
                            left / SCALE,
                            h - bottom / SCALE,
                            (right - left) / SCALE,
                            (bottom - top) / SCALE,
                        )
                    )
        if cursor < text.count_chars():
            _search_layer(canvas, text, cursor, text.count_chars() - cursor, pos, h)
        canvas.drawImage(ImageReader(image), 0, 0, w, h)
        image.close()
    if replacement:
        for x, y, width, height in labels:
            size = min(
                height,
                width / max(0.01, canvas.stringWidth(replacement, "Helvetica", 1)),
            )
            if size <= 0:
                raise ValueError("Replacement has no visible area.")
            canvas.setFont("Helvetica", size)
            canvas.drawString(x, y, replacement)
    canvas.save()
    data.seek(0)
    return data


def _search_layer(
    canvas: Canvas,
    text: pdfium.PdfTextPage,
    start: int,
    count: int,
    pos: pdfium.PdfPosConv,
    height: float,
) -> None:
    # A whole line in a substitute font drifts from the rendered glyphs.
    # Position each glyph using the original advance box instead.
    obj = canvas.beginText()
    obj.setTextRenderMode(3)
    for index in range(start, start + count):
        char = text.get_text_range(index, 1)
        if not char or not char.isprintable():
            continue
        x0, b, x1, t = text.get_charbox(index, loose=True)
        x, y = pos.to_bitmap(x0, b)
        u, v = pos.to_bitmap(x1, t)
        size = abs(y - v) / SCALE
        if not size or x == u:
            continue
        width = canvas.stringWidth(char, "Helvetica", size)
        if width <= 0:
            continue
        obj.setFont("Helvetica", size)
        obj.setHorizScale(100 * abs(u - x) / (SCALE * width))
        obj.setTextOrigin(min(x, u) / SCALE, height - max(y, v) / SCALE + size * 0.18)
        obj.textOut(char)
    canvas.drawText(obj)


def rewrite_matches(
    source: Path, target: Path, term: str, replacement: str | None
) -> int:
    if not term.strip() or "\0" in term:
        raise ValueError("Enter non-empty search text.")
    original = PdfReader(source)
    writer = PdfWriter()
    total = 0
    with document(source) as doc:
        for i in range(len(doc)):
            with closing(doc[i]) as page, closing(page.get_textpage()) as text:
                matches = []
                with closing(text.search(term)) as search:
                    while hit := search.get_next():
                        matches.append(hit)
                if matches:
                    writer.add_page(
                        PdfReader(_rebuild(page, text, matches, replacement)).pages[0]
                    )
                    total += len(matches)
                else:
                    writer.add_page(
                        original.pages[i],
                        excluded_keys=["/Annots", "/AA"] if replacement is None else [],
                    )
    writer.write(target)
    return total
