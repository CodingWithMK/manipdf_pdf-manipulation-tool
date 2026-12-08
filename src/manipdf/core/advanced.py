import io
from pathlib import Path

import fitz
import pytesseract
from PIL import Image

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
    tesseract_cmd, tessdata_dir = configure_ocr_runtime()
    if tesseract_cmd is None:
        raise RuntimeError(
            "Tesseract OCR was not found in the bundled vendor/ directory or "
            "system PATH. Please install Tesseract OCR or stage bundled "
            "vendor payloads."
        )

    if tessdata_dir is not None:
        _validate_tessdata_languages(language, tessdata_dir)

    with fitz.open(input_path) as doc, fitz.open() as ocr_doc:
        for page in doc:
            # 1. Render page to image
            pix = page.get_pixmap(dpi=300)
            img = Image.open(io.BytesIO(pix.tobytes()))

            # 2. Get OCR as PDF bytes for this page
            # pytesseract.image_to_pdf_or_hocr returns PDF bytes if extension is 'pdf'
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

            # 3. Insert into the new doc
            with fitz.open("pdf", pdf_page_bytes) as page_pdf:
                ocr_doc.insert_pdf(page_pdf)

        ocr_doc.save(output_path)


def create_blank_pdf(output_path: Path, pages: int = 1, size: str = "a4") -> None:
    """Create a blank PDF with specified number of pages and size."""
    doc = fitz.open()
    paper = fitz.paper_size(size)
    for _ in range(pages):
        doc.new_page(width=paper[0], height=paper[1])
    doc.save(output_path)
    doc.close()


def compare_pdfs(path1: Path, path2: Path, output_path: Path) -> None:
    """Compare two PDFs by overlaying them with different colors."""
    doc1 = fitz.open(path1)
    doc2 = fitz.open(path2)
    result_doc = fitz.open()

    for i in range(min(len(doc1), len(doc2))):
        p1 = doc1[i]

        # New page in result
        res_page = result_doc.new_page(width=p1.rect.width, height=p1.rect.height)

        # Overlay both documents
        res_page.show_pdf_page(res_page.rect, doc1, i)
        res_page.show_pdf_page(res_page.rect, doc2, i, overlay=True)

    result_doc.save(output_path)
    result_doc.close()
    doc1.close()
    doc2.close()
