from io import BytesIO

from PIL import Image

from manipdf.core import (
    advanced,
    conversions,
    modification,
    security,
    utils,
)
from manipdf.core import (
    organization as org,
)


def execute(job):
    op = job.case.action
    a, *rest = job.inputs
    out = job.output
    n = job.profile.pages
    folder = job.folder
    if op == "preview":
        count, imgs = utils.preview_window(a, 0, 12)
        if count != n or len(imgs) != min(n, 12):
            raise ValueError
        for i, img in enumerate(imgs):
            with Image.open(BytesIO(img)) as image:
                image.verify()
            (folder / f"preview-{i}.png").write_bytes(img)
        return
    if op == "no-match":
        try:
            security.redact_text(a, job.password, out)
        except ValueError as exc:
            if "No matches" in str(exc):
                return
            raise
        raise ValueError
    if op in ("decrypt", "wrong-password"):
        if security.decrypt_pdf(a, job.secret, out) != (op == "decrypt"):
            raise ValueError
        return
    actions = {
        "blank": lambda: advanced.create_blank_pdf(out),
        "split": lambda: org.split_pdf(a, folder),
        "merge": lambda: org.merge_pdfs(job.inputs, out),
        "extract": lambda: org.extract_pages(a, job.indices, out),
        "separate": lambda: org.extract_pages_as_separate_pdfs(a, job.indices, folder),
        "delete": lambda: org.delete_pages(a, [0], out),
        "rotate": lambda: org.rotate_pages(a, {0: job.case.angle}, out),
        "sort": lambda: org.sort_pages(a, list(reversed(range(n))), out),
        "nup": lambda: org.nup_pdf(a, 2, 2, out),
        "overlay": lambda: org.overlay_pdf(a, rest[0], out),
        "compare": lambda: advanced.compare_pdfs(a, rest[0], out),
        "encrypt": lambda: security.encrypt_pdf(a, job.secret, out),
        "redact": lambda: security.redact_text(a, job.term, out),
        "edit-text": lambda: modification.find_replace_text(
            a, job.term, "BenchMarker", out
        ),
        "number": lambda: modification.add_page_numbers(a, out),
        "watermark": lambda: security.add_watermark_text(a, "BenchMarker", out),
        "compress": lambda: modification.compress_pdf(a, out),
        "from-pdf": lambda: conversions.pdf_to_images(a, folder),
        "images": lambda: conversions.extract_images_from_pdf(a, folder),
        "to-pdf": lambda: conversions.images_to_pdf(job.inputs, out),
        "ocr": lambda: advanced.ocr_pdf(a, out),
    }
    actions[op]()
