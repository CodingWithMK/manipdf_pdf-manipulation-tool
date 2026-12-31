"""Validation happens after the timed adapter call."""

import re
from contextlib import closing, nullcontext

from PIL import Image, ImageChops, ImageStat
from pypdf import PdfReader

from manipdf.core.render import document, render_image


def natural(path):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", path.name)]


def artifacts(job):
    if job.case.action in ("split", "separate", "from-pdf", "images", "preview"):
        return sorted(
            (f for f in job.folder.iterdir() if f.name != "window.png"), key=natural
        )
    return [job.output] if job.output.is_file() else []


class ValidationError(Exception):
    """Only fixed, document-free messages may be reported."""


def require(ok, reason):
    if not ok:
        raise ValidationError(reason)


def difference(a, b):
    return max(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 255


def compare_pages(source, target, indices, angle=None, lossy=False):
    review = False
    with document(source) as a, document(target) as b:
        require(len(b) == len(indices), "Unexpected page count")
        for j, i in enumerate(indices):
            with closing(a[i]) as left, closing(b[j]) as right:
                if j == 0 and angle is not None:
                    require(right.get_rotation() == angle, "Wrong rotation")
                    left.set_rotation(angle)
                require(
                    all(
                        abs(x - y) < 1
                        for x, y in zip(left.get_size(), right.get_size(), strict=True)
                    ),
                    "Changed page geometry",
                )
                scale = min(1, 900 / max(left.get_size()))
                with (
                    render_image(left, scale) as original,
                    render_image(right, scale) as result,
                ):
                    if result.size != original.size:
                        result = result.resize(original.size)
                    delta = difference(original, result)
                    require(
                        delta < (0.08 if lossy else 0.02), "Page appearance mismatch"
                    )
                    review |= delta > 0.001
    return "Check rendering differences" if review else ""


def check_mask(source, target, term, *, original_geometry=False, visible=False):
    matches = 0
    with document(source) as a, document(target) as b:
        for i in range(len(a)):
            with (
                closing(a[i]) as src,
                closing(b[i]) as dst,
                closing(src.get_textpage()) as txt,
                closing(dst.get_textpage()) as result,
            ):
                if original_geometry:
                    src.set_rotation(0)
                    dst.set_rotation(0)
                with closing(result.search(term)) as search:
                    require(not search.get_next(), "Target remains searchable")
                require(src.get_rotation() == dst.get_rotation(), "Rotation lost")
                if visible:
                    src = dst
                    txt = result
                with closing(txt.search("BenchMarker" if visible else term)) as search:
                    hits = list(iter(search.get_next, None))
                if not hits:
                    continue
                matches += len(hits)
                txt.count_rects()
                with (
                    closing(src.render(scale=2)) as bitmap,
                    render_image(dst, 2) as image,
                ):
                    pos = bitmap.get_posconv(src)
                    for hit in hits:
                        count = txt.count_rects(*hit)
                        require(count > 0, "Cannot locate target")
                        for k in range(count):
                            lft, bot, rgt, top = txt.get_rect(k)
                            x, y = pos.to_bitmap(lft, bot)
                            u, v = pos.to_bitmap(rgt, top)
                            box = (min(x, u), min(y, v), max(x, u), max(y, v))
                            require(
                                0 <= box[0] < box[2] <= image.width
                                and 0 <= box[1] < box[3] <= image.height,
                                "Invalid mask extent",
                            )
                            lo, hi = image.crop(box).convert("L").getextrema()
                            if visible:
                                require(hi - lo > 40, "Invisible replacement")
                            else:
                                require(hi == 0, "Incomplete mask")
    require(matches, "Missing positive target")
    return "Verify nearby content and complex layouts"


def validate(job, original, files):
    op = job.case.action
    n = job.profile.pages
    if job.expected_error:
        require(not files, "Unexpected output on rejection")
        return ""
    if op == "preview":
        if not files:
            require((job.folder / "window.png").is_file(), "No preview evidence")
        if files:
            require(len(files) == min(12, n), "Preview count")
            for path in files:
                with Image.open(path) as image:
                    image.verify()
        return ""
    require(files and all(p.stat().st_size for p in files), "Missing output")
    if op in ("images", "from-pdf"):
        require(
            len(files) == (n if op == "from-pdf" else job.profile.images), "Image count"
        )
        with document(original) as doc:
            for i, path in enumerate(files):
                with Image.open(path) as im:
                    im.load()
                    if op == "from-pdf":
                        with closing(doc[i]) as page:
                            require(
                                all(
                                    abs(px - pt * 300 / 72) < 2
                                    for px, pt in zip(
                                        im.size, page.get_size(), strict=True
                                    )
                                ),
                                "Image dimensions",
                            )
        return "Inspect image fidelity"
    if op in ("split", "separate"):
        ids = list(range(n)) if op == "split" else job.indices
        require(len(files) == len(ids), "File count")
        return (
            "Review page rendering"
            if any(
                [
                    compare_pages(original, f, [i])
                    for i, f in zip(ids, files, strict=True)
                ]
            )
            else ""
        )
    target = files[0]
    with PdfReader(target) as reader:
        if op == "blank":
            require(
                len(reader.pages) == 1 and not reader.pages[0].extract_text(),
                "Expected one blank page",
            )
            return ""
        if op == "encrypt":
            require(
                reader.is_encrypted
                and not reader.decrypt(job.password + "x")
                and reader.decrypt(job.password),
                "Password checks",
            )
        else:
            require(not reader.is_encrypted, "Unexpected encryption")
        indices = {
            "sort": list(reversed(range(n))),
            "delete": list(range(1, n)),
            "extract": job.indices,
        }.get(op, range(n))
        require(
            len(reader.pages) == ((n + 3) // 4 if op == "nup" else len(indices)),
            "Page count",
        )
        if op in ("edit-text", "redact", "watermark", "number", "ocr"):
            found = False
            for i, page in enumerate(reader.pages):
                text = page.extract_text()
                if op == "number":
                    require(
                        text.rsplit(None, 1)[-1:] == [str(i + 1)],
                        "Page number missing",
                    )
                if op == "watermark":
                    require("BenchMarker" in text, "Watermark missing")
                if op in ("edit-text", "redact"):
                    require(job.term not in text.lower(), "Target text retained")
                found |= bool(text.strip()) if op == "ocr" else "BenchMarker" in text
            if op in ("edit-text", "ocr"):
                require(found, "Expected text missing")
        if op == "encrypt":
            return ""
    if op == "redact":
        reason = check_mask(job.inputs[0], target, job.term)
        if job.inputs[0] != original:
            check_mask(original, target, job.term, original_geometry=True)
        return reason
    if op == "edit-text":
        return check_mask(job.inputs[0], target, job.term, visible=True)
    if op in ("number", "watermark", "nup", "compare", "overlay", "ocr"):
        layers = op in ("compare", "overlay")
        with (
            document(target) as doc,
            document(job.inputs[1]) if layers else nullcontext() as other,
        ):
            for i in range(len(doc)):
                with (
                    closing(doc[i]) as page,
                    render_image(page, min(1, 700 / max(page.get_size()))) as image,
                ):
                    require(image.width and image.height, "Unrenderable page")
                    if other is not None:
                        with (
                            closing(other[i if op == "compare" else 0]) as stamp,
                            render_image(
                                stamp, min(1, 700 / max(stamp.get_size()))
                            ) as reference,
                        ):
                            require(
                                image.size != reference.size
                                or ImageChops.difference(
                                    image.convert("RGB"), reference.convert("RGB")
                                ).getbbox(),
                                "Opaque stamp hides base page",
                            )
        return "Inspect placement, appearance and text accuracy"
    if op == "compress" and target.stat().st_size >= original.stat().st_size:
        compare_pages(original, target, indices)
        return "Compression did not reduce size"
    return compare_pages(
        original,
        target,
        indices,
        job.case.angle if op == "rotate" else None,
        op == "to-pdf",
    )
