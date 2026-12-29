"""Publish one portable report and one representative set of PDF outputs."""

import base64
import statistics
from collections import Counter, defaultdict
from contextlib import closing
from html import escape
from io import BytesIO
from urllib.parse import quote

from PIL import Image

from manipdf.core.render import render_image

LABELS = {
    "preview": (
        "Page preview",
        "Rendered the first preview window without changing the PDF.",
    ),
    "split": ("Split pages", "Saved each page as a separate document."),
    "extract": ("Extract pages", "Kept the first and last selected pages together."),
    "separate": ("Extract separately", "Saved the first and last pages individually."),
    "rotate": ("Rotate", "Turned the first page to 90 degrees."),
    "nup": (
        "Four pages per sheet",
        "Placed four consecutive pages in a two-by-two grid.",
    ),
    "encrypt": (
        "Encrypt",
        "Added password protection. The preview shows the unlocked page.",
    ),
    "watermark": (
        "Watermark",
        "Added a translucent diagonal BenchMarker from bottom left to top right. "
        "Dark text stays readable.",
    ),
    "number": (
        "Page numbers",
        "Added the page number and total at the foot of every page.",
    ),
    "compress": ("Compress", "Repacked page content while checking visual similarity."),
    "from-pdf": (
        "PDF to images",
        "Rendered each page to a 300 DPI image. The sample is embedded below.",
    ),
    "no-match": (
        "Missing redaction target",
        "A missing word should produce an error without creating a file.",
    ),
    "sort": (
        "Reverse page order",
        "Moved the final page to the front and reversed the remaining order.",
    ),
    "delete": (
        "Delete page",
        "Removed the first page. The former second page now opens the document.",
    ),
    "redact": (
        "Redact text",
        "Covered the search target and checked text removal and mask coverage.",
    ),
    "edit-text": (
        "Edit text",
        "Replaced the selected word with BenchMarker and checked for visible ink.",
    ),
    "images": (
        "Extract images",
        "Recovered embedded image objects. An object may only be part of a page.",
    ),
    "ocr": ("Recognize text", "OCR adds a searchable layer to rasterized pages."),
    "office": (
        "Office to PDF",
        "Office conversion needs an Office input and a local LibreOffice runtime.",
    ),
    "blank": (
        "Create blank PDF",
        "Created one empty page independently of the original.",
    ),
    "merge": ("Merge", "Reassembled the split pages in their original order."),
    "wrong-password": (
        "Reject wrong password",
        "Verified rejection without writing an unlocked copy.",
    ),
    "decrypt": (
        "Decrypt",
        "Removed the demo password and checked the recovered pages.",
    ),
    "to-pdf": (
        "Images to PDF",
        "Rebuilt the pages from exported images. The result is image-only.",
    ),
    "compare": (
        "Compare",
        "Blended corresponding original and watermarked pages equally.",
    ),
    "overlay": (
        "Overlay",
        "Repeated the watermarked first page at 35% opacity over every page.",
    ),
}


def describe(name):
    if name in LABELS:
        return LABELS[name]
    if name.startswith("rotation-"):
        _, angle, *step = name.split("-")
        action = {"edit": " then edit", "redact": " then edit and redact"}.get(
            next(iter(step), ""), ""
        )
        return (
            f"Rotate {angle} degrees{action}",
            "Set the first page rotation"
            + action
            + ". Check text placement and mask edges.",
        )
    return name, ""


def picture(path, index=0, password=None):
    if path.suffix.lower() == ".pdf":
        import pypdfium2 as pdfium

        with (
            closing(pdfium.PdfDocument(path, password=password)) as doc,
            closing(doc[index]) as page,
            render_image(page, min(2, 1000 / max(page.get_size()))) as image,
        ):
            return encode(image)
    with Image.open(path) as image:
        image.thumbnail((1000, 1000))
        return encode(image)


def encode(image):
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def representative(rows):
    return next(
        (r for r in rows if r["status"] in ("PASS", "REVIEW") and r["files"]), None
    )


def publish(folder, stage, name, row):
    title, _ = describe(name)
    from ..validators import natural

    files = sorted(
        (stage / path for path in row["files"] if path.lower().endswith(".pdf")),
        key=natural,
    )
    # Rotation stress cases share the same stages. Keep the final chained outputs.
    links = []
    for i, path in enumerate(files, 1):
        suffix = f" - page {i:02}" if len(files) > 1 else ""
        if name == "separate" and i == 2:
            suffix = " - last page"
        target = folder / (title + suffix + ".pdf")
        if target.exists():
            raise FileExistsError(target)
        path.replace(target)
        links.append(f'<a href="{quote(target.name)}">{escape(target.name)}</a>')
    return links


def card(folder, stage, name, rows, data, originals):
    title, description = describe(name)
    if name in ("edit-text", "redact") and data.get("terms"):
        description += (
            " Target word is "
            + data["terms"][int(name == "edit-text" and len(data["terms"]) > 1)]
            + "."
        )
    if name == "encrypt":
        description += " Demo password is " + data["password"] + "."
    content = [
        f'<article id="{escape(name)}"><h2>{escape(title)}</h2>'
        f"<p>{escape(description)}</p>"
    ]
    for suite in data["suites"]:
        samples = [r for r in rows if r["suite"] == suite]
        if not samples:
            continue
        times = [
            r["ms"] for r in samples if "ms" in r and r["status"] in ("PASS", "REVIEW")
        ]
        timing = f"{statistics.median(times):,.0f} ms" if times else ""
        statuses = " / ".join(sorted({r["status"] for r in samples}))
        reasons = sorted(
            {r["reason"] for r in samples if r["status"] not in ("PASS", "REVIEW")}
        )
        content.append(
            f"<strong>{suite.upper()} &nbsp; {timing}</strong> "
            f"{statuses} {escape(', '.join(reasons))}<br>"
        )
    row = representative(rows)
    if row and name not in ("wrong-password", "no-match"):
        files = [stage / f for f in row["files"]]
        path = next((p for p in files if p.name != "window.png"), files[0])
        index = 1 if name == "overlay" and data["pages"] > 1 else 0
        if index not in originals:
            originals[index] = picture(stage / "input.pdf", index)
        before = originals[index]
        after = picture(path, index, data["password"] if name == "encrypt" else None)
        label = f"Selected page {index + 1}"
        if name == "blank":
            label = "Independent creation"
        if name == "compress":
            size = (stage / "input.pdf").stat().st_size
            content.append(
                f"<p>{size:,} bytes to {path.stat().st_size:,} bytes "
                f"({path.stat().st_size / size - 1:+.1%})</p>"
            )
        content.append(
            f"<section><figure>Before &middot; {label}"
            f'<img alt="Original page" src="{before}"></figure>'
            f"<figure>After &middot; {row['suite'].upper()} sample"
            f'<img alt="Result" src="{after}"></figure></section>'
        )
        # Preserve a standalone request even when no chained case ran.
        prefix = name.removesuffix("-edit")
        if name.endswith("-redact") or not any(
            r["case"] != name
            and r["case"].startswith(prefix + "-")
            and r["files"]
            and r["status"] in ("PASS", "REVIEW")
            for r in data["results"]
        ):
            content.extend(publish(folder, stage, name, row))
    return "".join(content) + "</article>"


def overview(groups, suites):
    """Show comparable elapsed times without scrolling through every sample."""
    yield "<table><tr><th>Operation</th>"
    for suite in suites:
        yield f"<th>{suite.upper()} (ms)</th>"
    yield "</tr>"
    for name, rows in groups.items():
        title = escape(describe(name)[0])
        yield f'<tr><td><a href="#{escape(name)}">{title}</a></td>'
        for suite in suites:
            samples = [r for r in rows if r["suite"] == suite]
            times = [
                r["ms"]
                for r in samples
                if "ms" in r and r["status"] in ("PASS", "REVIEW")
            ]
            if any(r["status"] in ("FAIL", "BLOCKED") for r in samples):
                label = "Check"
            elif times:
                label = f"{statistics.median(times):,.1f}"
            else:
                label = "Unavailable"
            yield f"<td>{label}</td>"
        yield "</tr>"
    yield "</table>"


def save(folder, data, stage):
    groups = defaultdict(list)
    for row in data["results"]:
        if row["iteration"]:
            groups[row["case"]].append(row)
    counts = Counter(r["status"] for rows in groups.values() for r in rows)
    data["counts"] = dict(counts)
    head = """<!doctype html>
    <meta charset="utf-8"><title>ManiPDF performance review</title>
    <style>body{max-width:1050px;margin:auto;padding:3%;background:#f0f4fa;
    color:#16314d;font:16px/1.6 system-ui}
    article,header{background:white;padding:2em;border-radius:16px;margin-bottom:20px;
    break-inside:avoid}
    table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
    td,th{text-align:right;padding:.25rem .55rem}tr:nth-child(even){background:#f0f4fa}
    td:first-child,th:first-child{text-align:left}
    section{display:flex;gap:2%}figure{margin:1em 0;width:49%;font-weight:600}
    img{display:block;width:100%;border:1px solid #ccd5dc;margin-top:6px}
    a{display:inline-block;color:#075c90;padding:5px 12px 5px 0}
    strong{display:inline-block;min-width:180px}h2{margin:0}
    @media(max-width:600px){section{display:block}figure{width:100%}}</style>"""
    originals = {}
    with (folder / "Report.html").open("w", encoding="utf8") as out:
        out.write(
            head
            + f"""<header><h1>ManiPDF performance review</h1>
        {data["pages"]} pages &middot; {escape(data["mode"])} &middot;
        {data["repeat"]} measured run(s) &middot; {escape(data["state"])}"""
        )
        out.write(
            "<p>" + " &middot; ".join(f"{n} {s}" for s, n in counts.items()) + "</p>"
        )
        out.write("""<p>PASS means the automated checks passed. REVIEW means
        the file passed those checks and needs visual inspection. SKIPPED means
        unavailable. FAIL and BLOCKED need investigation.</p>
        <p>Median time in milliseconds excludes validation and warm-up.
        CLI includes process launch. GUI includes window setup.
        Core measures the PDF function directly.</p>
        <p>Each example shows one operation. Rotation workflows retain the final
        PDFs. This private report includes original content. Inspect sensitive
        redactions separately.</p>""")
        if data.get("selection"):
            out.write(f"<p>Source pages &middot; {escape(data['selection'])}</p>")
        out.writelines(overview(groups, data["suites"]))
        out.write("</header>")
        for name, rows in groups.items():
            out.write(card(folder, stage, name, rows, data, originals))
