from math import atan2, cos, degrees, radians, sin
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

from .modification import stamp
from .text_edits import register_font, rewrite_matches


def encrypt_pdf(input_path: Path, password: str, output_path: Path) -> None:
    writer = PdfWriter(clone_from=input_path)
    writer.encrypt(password, owner_password=password, algorithm="AES-256")
    writer.write(output_path)


def decrypt_pdf(input_path: Path, password: str, output_path: Path) -> bool:
    reader = PdfReader(input_path)
    if reader.is_encrypted and not reader.decrypt(password):
        return False
    PdfWriter(clone_from=reader).write(output_path)
    return True


def redact_text(input_path: Path, text_to_redact: str, output_path: Path) -> int:
    return rewrite_matches(input_path, output_path, text_to_redact, None)


def add_watermark_text(
    input_path: Path,
    text: str,
    output_path: Path,
    opacity: float = 0.5,
    fontsize: int = 0,
    rotate: int = 0,
    position: str = "diagonal",
) -> None:
    def draw(canvas: Canvas, index: int, total: int, w: float, h: float) -> None:
        font = register_font()
        advance = canvas.stringWidth(text, font, 1)
        if position == "diagonal":
            # Balance the text width and height inside the visible page.
            angle = degrees(atan2(h, w)) + rotate
            c, s = abs(cos(radians(angle))), abs(sin(radians(angle)))
            size = min(
                w * 0.92 / (advance * c + 1.25 * s + 0.001),
                h * 0.92 / (advance * s + 1.25 * c + 0.001),
            )
            canvas.translate(w / 2, h / 2)
            canvas.rotate(angle)
            if fontsize:
                size = min(size, fontsize)
            canvas.setFont(font, size)
            canvas.setBlendMode("Multiply")
            canvas.setFillGray(0.65)
            canvas.setFillAlpha(opacity)
            canvas.drawCentredString(0, -0.35 * size, text)
            return
        c, s = abs(cos(radians(rotate))), abs(sin(radians(rotate)))
        extent = advance * s + 1.3 * c
        size = min(
            fontsize or 50,
            w * 0.8 / (advance * c + 1.3 * s + 0.001),
            h * 0.85 / (extent + 0.001),
            h * 0.045 if position != "center" else (fontsize or 50),
        )
        margin = max(h * 0.07, size * extent / 2 + h * 0.025)
        y = {"bottom": margin, "center": h / 2, "top": h - margin}[position]
        canvas.translate(w / 2, y)
        canvas.rotate(rotate)
        canvas.setFont(font, size)
        canvas.setFillGray(0.7)
        canvas.setFillAlpha(opacity)
        canvas.drawCentredString(0, -0.35 * size, text)

    stamp(input_path, output_path, draw, reusable=True)
