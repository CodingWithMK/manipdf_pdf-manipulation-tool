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
        image: Image.Image = bitmap.to_pil().convert("RGB")
        return image
