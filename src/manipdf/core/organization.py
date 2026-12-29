"""Page operations using pypdf. All internal page indices are zero based."""

from pathlib import Path

from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.generic import (
    BooleanObject,
    DecodedStreamObject,
    DictionaryObject,
    FloatObject,
    NameObject,
)

from .render import copy_pages, rotate_document


def merge_pdfs(input_paths: list[Path], output_path: Path) -> None:
    if input_paths and copy_pages(input_paths, output_path):
        return
    writer = PdfWriter()
    for path in input_paths:
        writer.append(str(path))
    writer.write(output_path)


def _separate(
    path: Path, directory: Path, indices: list[int] | None, stem: str | None
) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(path)
    count = len(reader.pages)
    files = []
    for i in range(count) if indices is None else indices:
        if not 0 <= i < count:
            continue
        name = f"page_{i + 1}.pdf" if stem is None else f"{stem}_p{i + 1:03d}.pdf"
        writer = PdfWriter()
        writer.add_page(reader.pages[i])
        writer.write(directory / name)
        files.append(directory / name)
    return files


def split_pdf(input_path: Path, output_dir: Path) -> list[Path]:
    return _separate(input_path, output_dir, None, None)


def delete_pages(input_path: Path, page_indices: list[int], output_path: Path) -> None:
    reader = PdfReader(input_path)
    skip = set(page_indices)
    keep = [i for i in range(len(reader.pages)) if i not in skip]
    if not keep:
        raise ValueError("At least one page must remain.")
    writer = PdfWriter()
    writer.append(reader, pages=keep)
    writer.write(output_path)


def rotate_pages(
    input_path: Path, rotations: dict[int, int], output_path: Path
) -> None:
    if rotate_document(input_path, rotations, output_path):
        return
    writer = PdfWriter(clone_from=input_path)
    for index, angle in rotations.items():
        page = writer.pages[index]
        page.rotate(angle - page.rotation)
    writer.write(output_path)


def extract_pages(input_path: Path, page_indices: list[int], output_path: Path) -> None:
    if not page_indices:
        raise ValueError("Select at least one page.")
    if copy_pages([input_path], output_path, page_indices):
        return
    writer = PdfWriter()
    writer.append(str(input_path), pages=page_indices)
    writer.write(output_path)


def extract_pages_as_separate_pdfs(
    input_path: Path,
    page_indices: list[int],
    output_dir: Path,
    base_name: str | None = None,
) -> list[Path]:
    return _separate(input_path, output_dir, page_indices, base_name or input_path.stem)


def sort_pages(input_path: Path, order: list[int], output_path: Path) -> None:
    extract_pages(input_path, order, output_path)


def _place(
    target: PageObject,
    source: PageObject,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    """Fit a cropped page inside a cell, preserving aspect ratio."""
    if source.rotation:
        source.transfer_rotation_to_content()
    box = source.cropbox
    scale = min(width / box.width, height / box.height)
    transform = (
        Transformation()
        .translate(-box.left, -box.bottom)
        .scale(scale)
        .translate(
            x + (width - scale * box.width) / 2, y + (height - scale * box.height) / 2
        )
    )
    target.merge_transformed_page(source, transform)


def nup_pdf(input_path: Path, rows: int, cols: int, output_path: Path) -> None:
    if min(rows, cols) < 1:
        raise ValueError("Rows and columns must be positive.")
    reader = PdfReader(input_path)
    writer = PdfWriter()
    first = reader.pages[0]
    if first.rotation:
        first.transfer_rotation_to_content()
    w, h = first.cropbox.width, first.cropbox.height
    for index, page in enumerate(reader.pages):
        slot = index % (rows * cols)
        if slot == 0:
            sheet = writer.add_blank_page(w, h)
        row, col = divmod(slot, cols)
        _place(
            sheet, page, col * w / cols, (rows - row - 1) * h / rows, w / cols, h / rows
        )
    writer.write(output_path)


def _layer(writer: PdfWriter, source: PageObject, opacity: float) -> PageObject:
    """Composite once per page so opaque backgrounds cannot hide the base."""
    if source.rotation:
        source.transfer_rotation_to_content()
    box = source.cropbox
    layer = PageObject.create_blank_page(width=box.width, height=box.height)
    layer.cropbox = box
    layer.mediabox = box
    content = source.get_contents()
    if content is None:
        return layer
    form = DecodedStreamObject()
    form.set_data(content.get_data())
    form.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Form"),
            NameObject("/BBox"): box,
            NameObject("/Resources"): source.get("/Resources", DictionaryObject()),
            NameObject("/Group"): DictionaryObject(
                {
                    NameObject("/S"): NameObject("/Transparency"),
                    NameObject("/I"): BooleanObject(True),
                }
            ),
        }
    )
    alpha = DictionaryObject(
        {
            NameObject("/ca"): FloatObject(opacity),
            NameObject("/CA"): FloatObject(opacity),
        }
    )
    layer[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/XObject"): DictionaryObject(
                {
                    NameObject("/Stamp"): writer._add_object(
                        form.flate_encode().clone(writer)
                    )
                }
            ),
            NameObject("/ExtGState"): DictionaryObject({NameObject("/Blend"): alpha}),
        }
    )
    stream = DecodedStreamObject()
    stream.set_data(b"q /Blend gs /Stamp Do Q")
    layer[NameObject("/Contents")] = stream
    return layer


def _overlay(
    base: Path, other: Path, output: Path, *, pairwise: bool, opacity: float = 0.5
) -> None:
    if not 0 < opacity <= 1:
        raise ValueError("Opacity must be greater than zero and at most one.")
    writer = PdfWriter()
    stamps = PdfReader(other).pages
    shared = None if pairwise else _layer(writer, stamps[0], opacity)
    for i, page in enumerate(PdfReader(base).pages):
        if pairwise and i >= len(stamps):
            break
        target = writer.add_page(page)
        if target.rotation:
            target.transfer_rotation_to_content()
        box = target.cropbox
        _place(
            target,
            shared if shared is not None else _layer(writer, stamps[i], opacity),
            box.left,
            box.bottom,
            box.width,
            box.height,
        )
    writer.write(output)


def overlay_pdf(
    input_path: Path, overlay_path: Path, output_path: Path, opacity: float = 0.35
) -> None:
    _overlay(input_path, overlay_path, output_path, pairwise=False, opacity=opacity)
