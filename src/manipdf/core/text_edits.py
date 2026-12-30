"""Edit supported text runs in place. Always rebuild redactions from masked pixels."""

import zlib
from contextlib import closing
from ctypes import byref, c_double
from io import BytesIO
from math import pi
from pathlib import Path

import pypdfium2 as pdfium
from PIL import ImageDraw
from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
    StreamObject,
    TextStringObject,
)
from pypdfium2.raw import FPDFText_GetCharAngle, FPDFText_GetCharOrigin
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfgen.textobject import PDFTextObject

from .render import document

FONT = "ManiVera"


def register_font() -> str:
    if FONT not in pdfmetrics.getRegisteredFontNames():
        import reportlab

        font = Path(reportlab.__file__).parent / "fonts" / "Vera.ttf"
        pdfmetrics.registerFont(TTFont(FONT, str(font)))
    return FONT


SCALE = 300 / 72


def _rebuild(
    page: pdfium.PdfPage,
    text: pdfium.PdfTextPage,
    matches: list[tuple[int, int]],
    replacement: str | None,
) -> PageObject:
    register_font()
    data = BytesIO()
    w, h = page.get_size()
    canvas = Canvas(data, pagesize=(w, h))
    with closing(page.render(scale=SCALE, draw_annots=True)) as bitmap:
        pos = bitmap.get_posconv(page)
        image = bitmap.to_pil().convert("RGB")
        draw = ImageDraw.Draw(image)
        # Paint the background first so visible edits can follow reading order.
        canvas.addLiteral(f"q {w:.6f} 0 0 {h:.6f} 0 0 cm /Masked Do Q")
        obj = canvas.beginText()
        cursor = 0
        text.count_rects()
        for start, length in matches:
            if start > cursor:
                _search_layer(canvas, obj, text, cursor, start - cursor, pos, h)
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
                # Allow for italic overhang and antialiasing at print resolution.
                bleed = max(4, round((bottom - top) * 0.06)) + 3
                draw.rectangle(
                    (left - bleed, top - 3, right + bleed, bottom + 3),
                    fill="black" if replacement is None else "white",
                )
                if replacement and i == 0:
                    # Glyph bounds include descenders. Use the source baseline
                    # for horizontal text when PDFium supplies one in this box.
                    px, py = c_double(), c_double()
                    baseline = h - bottom / SCALE + pad
                    if FPDFText_GetCharOrigin(text, start, byref(px), byref(py)):
                        _, by = pos.to_bitmap(px.value, py.value)
                        if top <= by <= bottom:
                            baseline = h - by / SCALE
                    size = min(
                        (bottom - top) / SCALE,
                        (right - left)
                        / SCALE
                        / max(0.01, canvas.stringWidth(replacement, FONT, 1)),
                    )
                    if size <= 0:
                        raise ValueError("Replacement has no visible area.")
                    obj.setTextRenderMode(0)
                    obj.setTextOrigin(left / SCALE, baseline)
                    obj.setFont(FONT, size)
                    obj.textOut(replacement)
        if cursor < text.count_chars():
            _search_layer(
                canvas, obj, text, cursor, text.count_chars() - cursor, pos, h
            )
        obj.setTextRenderMode(0)
        canvas.drawText(obj)
        # Only use grayscale when every pixel is neutral. Avoid ASCII85 and
        # ReportLab's extra full-image hash for a single-use background.
        colors = image.getcolors(256)
        gray = colors is not None and all(r == g == b for _, (r, g, b) in colors)
        if gray:
            image = image.convert("L")
        background = StreamObject()
        background.set_data(zlib.compress(image.tobytes(), 6))
        background.update(
            {
                NameObject("/Type"): NameObject("/XObject"),
                NameObject("/Subtype"): NameObject("/Image"),
                NameObject("/Filter"): NameObject("/FlateDecode"),
                NameObject("/Width"): NumberObject(image.width),
                NameObject("/Height"): NumberObject(image.height),
                NameObject("/BitsPerComponent"): NumberObject(8),
                NameObject("/ColorSpace"): NameObject(
                    "/DeviceGray" if gray else "/DeviceRGB"
                ),
            }
        )
        image.close()
    canvas.save()
    data.seek(0)
    result = PdfReader(data).pages[0]
    resources = result["/Resources"]
    assert isinstance(resources, DictionaryObject)
    resources[NameObject("/XObject")] = DictionaryObject(
        {NameObject("/Masked"): background}
    )
    return result


def _search_layer(
    canvas: Canvas,
    obj: PDFTextObject,
    text: pdfium.PdfTextPage,
    start: int,
    count: int,
    pos: pdfium.PdfPosConv,
    height: float,
) -> None:
    # Keep each word together so mixed writing directions cannot make
    # PDFium interpret separate glyph objects as separate lines.
    obj.setTextRenderMode(3)
    word = ""
    turn = 0
    left = right = bottom = top = 0.0

    def emit(space: bool = False) -> None:
        dx, dy = right - left, top - bottom
        size, advance = (dx, dy) if turn % 2 else (dy, dx)
        if not size or not advance or not word:
            return
        width = canvas.stringWidth(word, FONT, size)
        if width <= 0:
            return
        offset = size * 0.18
        transform = (
            (1, 0, 0, 1, left, bottom + offset),
            (0, 1, -1, 0, right - offset, bottom),
            (-1, 0, 0, -1, right, top - offset),
            (0, -1, 1, 0, left + offset, top),
        )[turn]
        obj.setFont(FONT, size)
        obj.setHorizScale(100 * advance / width)
        obj.setTextTransform(*transform)
        obj.textOut(word + (" " if space else ""))

    for index in range(start, start + count):
        char = text.get_text_range(index, 1)
        if not char or not char.isprintable() or char.isspace():
            emit(space=char == " ")
            word = ""
            continue
        x0, b, x1, t = text.get_charbox(index, loose=True)
        x, y = pos.to_bitmap(x0, b)
        u, v = pos.to_bitmap(x1, t)
        direction = round(-FPDFText_GetCharAngle(text, index) * 2 / pi) % 4
        if word and direction != turn:
            emit()
            word = ""
        turn = direction
        if not word:
            left = right = x / SCALE
            bottom = top = height - y / SCALE
        left, right = min(left, x / SCALE, u / SCALE), max(right, x / SCALE, u / SCALE)
        bottom, top = (
            min(bottom, height - y / SCALE, height - v / SCALE),
            max(top, height - y / SCALE, height - v / SCALE),
        )
        word += char
    emit()
    # PDF text state survives ET. Do not stretch later visible replacements.
    obj.setHorizScale(100)


def _edit_runs(page: PageObject, term: str, replacement: str, count: int) -> bool:
    """Fit a replacement to an isolated WinAnsi run without moving its suffix."""
    if not (term + replacement).isascii() or not replacement.isprintable():
        return False
    stream = page.get_contents()
    if stream is None:
        return False
    resources = page.get("/Resources")
    if resources is None:
        return False
    fonts = resources.get_object().get("/Font")
    if fonts is None:
        return False
    operations = []
    font_name = None
    edited = 0
    unsupported = False
    stack: list[tuple[bool, str | None]] = []
    for args, op in stream.operations:
        if op == b"q":
            stack.append((unsupported, font_name))
        elif op == b"Q":
            if not stack:
                return False
            unsupported, font_name = stack.pop()
        elif op in (b"Tz", b"Tc", b"Tw", b"Tr", b'"'):
            unsupported = True
        if op == b"Tf":
            font_name = args[0]
        if op not in (b"TJ", b"Tj") or font_name is None:
            operations.append((args, op))
            continue
        parts = args[0] if op == b"TJ" else args
        run = "".join(x for x in parts if isinstance(x, str))
        if not run.lower().startswith(term.lower()):
            operations.append((args, op))
            continue
        if unsupported:
            return False
        font = fonts.get_object()[font_name]
        if (
            font.get("/Encoding") != "/WinAnsiEncoding"
            or "/ToUnicode" in font
            or "/Widths" not in font
            or "/FirstChar" not in font
            or not run.isascii()
            or any(isinstance(x, bytes) for x in parts)
        ):
            return False
        descriptor = font.get("/FontDescriptor")
        if not descriptor or any(
            k in descriptor.get_object()
            for k in ("/FontFile", "/FontFile2", "/FontFile3")
        ):
            return False
        widths = font["/Widths"]
        first = int(font["/FirstChar"])
        if any(
            not 0 <= ord(c) - first < len(widths) or widths[ord(c) - first] <= 0
            for c in term + replacement + run[: len(term)]
        ):
            return False
        remaining = len(term)
        advance = 0.0
        suffix = ArrayObject()
        for part in parts:
            if remaining == 0:
                suffix.append(part)
            elif isinstance(part, str):
                chunk = part[:remaining]
                advance += sum(widths[ord(c) - first] for c in chunk)
                remaining -= len(chunk)
                if len(chunk) < len(part):
                    suffix.append(TextStringObject(part[len(chunk) :]))
            else:
                advance -= float(part)
        scale = 100 * advance / sum(widths[ord(c) - first] for c in replacement)
        if not 50 <= scale <= 200:
            return False
        operations.extend(
            [
                ([FloatObject(scale)], b"Tz"),
                ([TextStringObject(replacement)], b"Tj"),
                ([NumberObject(100)], b"Tz"),
            ]
        )
        if suffix:
            operations.append(([suffix], b"TJ"))
        edited += 1
    if edited != count:
        return False
    stream.operations = operations
    page[NameObject("/Contents")] = stream
    return True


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
            with closing(doc[i]) as page:
                # Work in the original page coordinate system and restore /Rotate
                # on the output. PDFium changes only the in-memory document.
                rotation = page.get_rotation()
                if rotation:
                    page.set_rotation(0)
                with closing(page.get_textpage()) as text:
                    matches = []
                    with closing(text.search(term)) as search:
                        while hit := search.get_next():
                            matches.append(hit)
                    if matches:
                        if replacement and _edit_runs(
                            original.pages[i], term, replacement, len(matches)
                        ):
                            writer.add_page(original.pages[i])
                        else:
                            writer.add_page(
                                _rebuild(page, text, matches, replacement).rotate(
                                    rotation
                                )
                            )
                        total += len(matches)
                    else:
                        writer.add_page(
                            original.pages[i],
                            excluded_keys=["/Annots", "/AA"]
                            if replacement is None
                            else [],
                        )
    if replacement is None and not total:
        raise ValueError("No matches found. No redacted PDF was written.")
    writer.write(target)
    return total
