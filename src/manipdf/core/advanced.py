import io
from contextlib import closing
from pathlib import Path

from pypdf import PdfWriter
from reportlab.lib import pagesizes

from manipdf.core.organization import _overlay
from manipdf.core.render import document, render_image
from manipdf.core.runtime import configure_ocr_runtime


def _validate_tessdata_languages(language: str, tessdata_dir: Path) -> None:
    """Verify every requested Tesseract language pack exists in tessdata_dir."""
    requested = [part.strip() for part in language.split("+") if part.strip()]
    missing = [
        lang
        for lang in requested
        if not (tessdata_dir / f"{lang}.traineddata").is_file()
    ]
    if missing:
        expected = ", ".join(f"{lang}.traineddata" for lang in missing)
        raise RuntimeError(
            f"OCR language pack unavailable for '{'+'.join(missing)}' in "
            f"'{tessdata_dir}' (missing: {expected})."
        )


def ocr_pdf(input_path: Path, output_path: Path, language: str = "eng") -> None:
    """Apply OCR to a PDF to make it searchable."""
    import pytesseract

    tesseract_cmd, tessdata_dir = configure_ocr_runtime()
    if tesseract_cmd is None:
        raise RuntimeError(
            "Tesseract OCR was not found in the bundled vendor/ directory or "
            "system PATH. Please install Tesseract OCR or stage bundled "
            "vendor payloads."
        )

    if tessdata_dir is not None:
        _validate_tessdata_languages(language, tessdata_dir)

    result = PdfWriter()
    with document(input_path) as doc:
        for i in range(len(doc)):
            with closing(doc[i]) as page, render_image(page, 300 / 72) as img:
                try:
                    pdf_page_bytes = pytesseract.image_to_pdf_or_hocr(
                        img, extension="pdf", lang=language
                    )
                except pytesseract.TesseractNotFoundError as e:
                    raise RuntimeError(
                        "Tesseract OCR executable could not be launched. "
                        "Verify the bundled vendor/ directory or system PATH."
                    ) from e
                except pytesseract.TesseractError as e:
                    raise RuntimeError(
                        f"Tesseract OCR failed for language '{language}': {e.message}"
                    ) from e

            result.append(io.BytesIO(pdf_page_bytes))
    result.write(output_path)


def create_blank_pdf(output_path: Path, pages: int = 1, size: str = "a4") -> None:
    dimensions = getattr(pagesizes, size.upper(), None)
    if pages < 1 or not isinstance(dimensions, tuple):
        raise ValueError("Choose a valid paper size and a positive page count.")
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(*dimensions)
    writer.write(output_path)


def compare_pdfs(path1: Path, path2: Path, output_path: Path) -> None:
    """Overlay corresponding pages up to the shorter input length."""
    _overlay(path1, path2, output_path, pairwise=True)
