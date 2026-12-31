import re
from contextlib import closing
from math import ceil

from pypdf import PdfReader

from manipdf.core.render import document
from manipdf.core.runtime import get_dependency_status

from .models import Profile


def inspect(path, check_ocr=True):
    words = []
    pixels = largest = images = 0
    with PdfReader(path) as reader, document(path) as doc:
        if not len(doc) or len(doc) != len(reader.pages):
            raise ValueError("Inconsistent page count")
        for i, item in enumerate(reader.pages):
            images += len(item.images)
            with closing(doc[i]) as page:
                w, h = page.get_size()
                size = ceil(w * 300 / 72) * ceil(h * 300 / 72)
                pixels += size
                largest = max(largest, size)
                if len(words) < 2:
                    with closing(page.get_textpage()) as text:
                        for word in re.findall(
                            r"\b[A-Za-z]{5,18}\b", text.get_text_range()
                        ):
                            if word.lower() in words or word.lower() in "benchmarker":
                                continue
                            with closing(text.search(word)) as search:
                                if search.get_next():
                                    words.append(word.lower())
                            if len(words) == 2:
                                break
        return Profile(
            len(doc),
            tuple(words),
            images,
            english_ocr() if check_ocr else False,
            pixels,
            largest,
        )


def english_ocr():
    status = get_dependency_status()
    if not status["tesseract"].available:
        return False
    folder = status["tessdata"].path
    if folder:
        return (folder / "eng.traineddata").is_file()
    import subprocess

    try:
        probe = subprocess.run(
            [status["tesseract"].path, "--list-langs"], capture_output=True, timeout=10
        )
        return probe.returncode == 0 and b"eng" in probe.stdout.splitlines()
    except (OSError, subprocess.TimeoutExpired):
        return False
