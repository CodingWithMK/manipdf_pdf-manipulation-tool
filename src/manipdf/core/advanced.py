import io
from contextlib import closing
from pathlib import Path

from PIL import ImageChops, ImageOps
from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.generic import (
    BooleanObject,
    DecodedStreamObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
)
from reportlab.lib import pagesizes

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

    from manipdf.core.render import document, render_image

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
    """Mark visible changes in red on the first PDF through the shorter input."""
    from manipdf.core.organization import _place
    from manipdf.core.render import document, render_image

    writer = PdfWriter()
    reader = PdfReader(path1)
    with document(path1) as base, document(path2) as other:
        for index in range(min(len(base), len(other))):
            target = writer.add_page(reader.pages[index])
            with closing(base[index]) as left, closing(other[index]) as right:
                w, h = left.get_size()
                # Bound memory on oversized sheets and normalize revision dimensions.
                scale = min(2, 1800 / max(w, h))
                with (
                    render_image(left, scale) as a,
                    render_image(
                        right,
                        min(w / right.get_width(), h / right.get_height()) * scale,
                    ) as b,
                ):
                    aligned = (
                        b
                        if a.size == b.size
                        else ImageOps.pad(b, a.size, color="white")
                    )
                    red, green, blue = ImageChops.difference(a, aligned).split()
                    delta = ImageChops.lighter(red, ImageChops.lighter(green, blue))
                    mask = delta.point(lambda value: 255 if value > 12 else 0, "1")
            if not mask.getbbox():
                continue
            # A PDF stencil needs one bit per pixel. Zero bits paint the current color.
            stencil = DecodedStreamObject()
            stencil.set_data(ImageChops.invert(mask).tobytes())
            stencil.update(
                {
                    NameObject("/Type"): NameObject("/XObject"),
                    NameObject("/Subtype"): NameObject("/Image"),
                    NameObject("/ImageMask"): BooleanObject(True),
                    NameObject("/Width"): NumberObject(mask.width),
                    NameObject("/Height"): NumberObject(mask.height),
                    NameObject("/BitsPerComponent"): NumberObject(1),
                }
            )
            layer = PageObject.create_blank_page(width=w, height=h)
            alpha = DictionaryObject({NameObject("/ca"): FloatObject(2 / 3)})
            layer[NameObject("/Resources")] = DictionaryObject(
                {
                    NameObject("/XObject"): DictionaryObject(
                        {
                            NameObject("/Diff"): writer._add_object(
                                stencil.flate_encode()
                            )
                        }
                    ),
                    NameObject("/ExtGState"): DictionaryObject(
                        {NameObject("/Highlight"): alpha}
                    ),
                }
            )
            stream = DecodedStreamObject()
            stream.set_data(
                (
                    "q /Highlight gs 1 0.12549 0.12549 rg "
                    f"{w:.6f} 0 0 {h:.6f} 0 0 cm /Diff Do Q"
                ).encode("ascii")
            )
            layer[NameObject("/Contents")] = stream
            if target.rotation:
                target.transfer_rotation_to_content()
            box = target.cropbox
            _place(
                target,
                layer,
                box.left,
                box.bottom,
                box.width,
                box.height,
            )
    writer.write(output_path)
