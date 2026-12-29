from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

from .modification import stamp
from .text_edits import rewrite_matches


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
    fontsize: int = 50,
    rotate: int = 0,
) -> None:
    def draw(canvas: Canvas, index: int, total: int, w: float, h: float) -> None:
        canvas.translate(w / 2, h / 2)
        canvas.rotate(rotate)
        canvas.setFont("Helvetica", fontsize)
        canvas.setFillGray(0.7)
        canvas.setFillAlpha(opacity)
        canvas.drawCentredString(0, 0, text)

    stamp(input_path, output_path, draw, reusable=True)
