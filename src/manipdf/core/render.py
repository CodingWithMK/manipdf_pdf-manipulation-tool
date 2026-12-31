"""Serialize PDFium calls, including native object destruction."""

from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from threading import RLock

import pypdfium2 as pdfium
from PIL import Image

_lock = RLock()


@contextmanager
def document(path: Path) -> Iterator[pdfium.PdfDocument]:
    with _lock, closing(pdfium.PdfDocument(path)) as doc:
        if doc.get_formtype():
            doc.init_forms()
        yield doc


def render_image(page: pdfium.PdfPage, scale: float) -> Image.Image:
    """Detach pixels before closing the native bitmap."""
    with closing(page.render(scale=scale)) as bitmap:
        # Default BGR pixels are copied into RGB by Pillow during decoding.
        image: Image.Image = bitmap.to_pil()
        return image


def copy_pages(
    paths: list[Path], target: Path, selection: list[int] | None = None
) -> bool:
    """Import plain pages only. Catalog features and annotations need pypdf."""
    from io import BytesIO

    from pypdf import PdfReader
    from pypdfium2.raw import FPDFPage_GetAnnotCount

    if selection is not None and len(set(selection)) != len(selection):
        return False
    data = BytesIO()
    with _lock, closing(pdfium.PdfDocument.new()) as output:
        for path in paths:
            reader = PdfReader(path)
            if reader.is_encrypted or set(reader.root_object) - {
                "/Type",
                "/Pages",
                "/Info",
            }:
                return False
            with document(path) as doc:
                indices = selection if selection is not None else range(len(doc))
                for i in indices:
                    if not 0 <= i < len(doc):
                        return False
                    with closing(doc[i]) as page:
                        if FPDFPage_GetAnnotCount(page) != 0:
                            return False
                output.import_pages(doc, pages=selection)
        output.save(data)
    target.write_bytes(data.getvalue())
    return True


def rotate_document(path: Path, rotations: dict[int, int], target: Path) -> bool:
    """Save the whole document so page references stay intact."""
    from io import BytesIO

    from pypdf import PdfReader

    reader = PdfReader(path)
    if reader.is_encrypted or set(reader.root_object) - {"/Type", "/Pages", "/Info"}:
        return False
    data = BytesIO()
    with document(path) as doc:
        for index, angle in rotations.items():
            if angle % 90 or not 0 <= index < len(doc):
                return False
            with closing(doc[index]) as page:
                page.set_rotation(angle % 360)
        doc.save(data)
    target.write_bytes(data.getvalue())
    return True
