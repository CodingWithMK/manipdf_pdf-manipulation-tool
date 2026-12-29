from .models import Case


def scenarios(info, suite):
    multi = "" if info.pages >= 2 else "Requires two pages"
    text = "" if info.words else "No suitable searchable word"
    yield Case(
        "preview", "preview", skip="No standalone CLI preview" if suite == "cli" else ""
    )
    for op in (
        "split",
        "extract",
        "separate",
        "rotate",
        "nup",
        "encrypt",
        "watermark",
        "number",
        "compress",
        "from-pdf",
        "no-match",
    ):
        yield Case(op, op)
    for op in ("sort", "delete"):
        yield Case(op, op, skip=multi)
    for op in ("redact", "edit-text"):
        yield Case(op, op, skip=text)
    yield Case(
        "images",
        "images",
        skip="No GUI image extraction"
        if suite == "gui"
        else ("" if info.images else "No embedded images"),
    )
    yield Case(
        "ocr",
        "ocr",
        skip="" if info.ocr else "Tesseract or English language data unavailable",
    )
    yield Case("office", "office", skip="Requires an Office input")
    yield Case("blank", "blank")
    yield Case("merge", "merge", ("split",), multi)
    yield Case("wrong-password", "wrong-password", ("encrypt",))
    yield Case("decrypt", "decrypt", ("encrypt",))
    yield Case("to-pdf", "to-pdf", ("from-pdf",))
    for op in ("compare", "overlay"):
        yield Case(op, op, ("source", "watermark"))
    for angle in (0, 90, 180, 270):
        label = f"rotation-{angle}"
        reason = "" if len(info.words) >= 2 else "Needs two distinct searchable words"
        if suite == "gui" and angle == 0:
            reason = "GUI does not offer zero degrees"
        yield Case(label, "rotate", skip=reason, angle=angle)
        yield Case(label + "-edit", "edit-text", (label,), reason)
        yield Case(label + "-redact", "redact", (label + "-edit",), reason)


def select_cases(plan, names):
    if not names:
        return plan
    selected = set(names.split(","))
    unknown = selected - {c.name for c in plan}
    if unknown:
        raise ValueError("Unknown case")
    for case in reversed(plan):
        if case.name in selected:
            selected.update(case.depends)
    return [case for case in plan if case.name in selected]
