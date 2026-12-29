import hashlib
import shutil
import tempfile
from datetime import datetime
from getpass import getpass
from pathlib import Path

from pypdf import PdfReader, PdfWriter


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def workspace(source, base, dry):
    root = Path(__file__).resolve().parents[2]
    base = base.expanduser().resolve()
    if base == source or (
        base.is_relative_to(root)
        and not base.is_relative_to(root / "benchmark-results")
    ):
        raise ValueError("Unsafe output location")
    if dry:
        return Path(tempfile.mkdtemp(prefix="manipdf-inspect-"))
    base.mkdir(exist_ok=True, parents=True)
    return Path(
        tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=base)
    )


def prepare(source, folder, selection=None):
    dest = folder / "input.pdf"
    with PdfReader(source) as reader:
        if reader.is_encrypted:
            if not reader.decrypt(getpass("Local PDF password: ")):
                raise ValueError("Locked input")
        if selection:
            indices = [int(x) - 1 for x in selection.split(",")]
            if any(i < 0 or i >= len(reader.pages) for i in indices):
                raise ValueError("Page out of bounds")
            writer = PdfWriter()
            for i in indices:
                writer.add_page(reader.pages[i])
            writer.write(dest)
        elif reader.is_encrypted:
            PdfWriter(clone_from=reader).write(dest)
        else:
            shutil.copyfile(source, dest)
    return dest


def estimate(info, size, plans, iterations):
    return sum(
        (
            info.pixels * 4
            if c.action
            in ("from-pdf", "to-pdf", "redact", "edit-text", "ocr", "images")
            else size * 2
        )
        + 1024**2
        for plan in plans.values()
        for c in plan
        if not c.skip
    ) * min(iterations, 2)
