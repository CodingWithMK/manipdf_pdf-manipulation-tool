# Study ManiPDF through one PDF

Start with the first and last pages of a trusted PDF. Follow the same file through these steps. The [engineering archive](HISTORY.md) contains the earlier architecture review and detailed exercises. Its engine diagrams describe the earlier PyMuPDF implementation.

```mermaid
flowchart LR
  CLI[Typer command] --> Core[Core operation]
  GUI[Qt tab] --> Worker[PdfWorker] --> Core
  Core --> Render[PDFium under shared lock]
  Core --> Edit[pypdf object graph]
  Core --> Draw[ReportLab canvas]
  Render --> Image[Pillow pixels]
```

## 1. Trace extraction from the CLI

Read [entrypoint](../src/manipdf/cli/entrypoint.py), then search for `extract` in [commands](../src/manipdf/cli/main.py). Follow page ranges into [parse_page_intervals](../src/manipdf/core/utils.py). Trace how one-based page numbers become zero-based indices. Compare a sorted selection with a requested order containing duplicates. Look for the list that preserves order and the set that removes duplicates.

## 2. Follow the document through Core

Read [organization](../src/manipdf/core/organization.py) and [copy_pages](../src/manipdf/core/render.py). Trace the PDFium fast path and pypdf fallback. Identify the conditions for encrypted files, annotations, repeated indices and catalog features. In N-up, draw a two-by-two grid and use divmod to place each slot. Follow the crop box, scale and translation into the target page.

## 3. Understand resource lifetimes

In [render](../src/manipdf/core/render.py), trace the shared lock and closing order of document, page and bitmap. The default BGR bitmap becomes an independent RGB image. In [conversions](../src/manipdf/core/conversions.py), compare rendering a whole page with extracting embedded images. The unique option uses a set of dimensions and decoded pixel digests. Inspect the DPI calculation for converting pixels to PDF points.

## 4. Check editing and security

Follow [modification](../src/manipdf/core/modification.py) through [text edits](../src/manipdf/core/text_edits.py). Identify when a text run can retain its original font and when the page must be rebuilt. Compare that with [redaction](../src/manipdf/core/security.py), which masks pixels and rebuilds searchable text. Check zero matches, rotation, extracted text and visible masks in the [fidelity tests](../tests/unit/test_visual_fidelity.py). For Compare, trace RGB differences into the one-bit highlight stencil in [advanced](../src/manipdf/core/advanced.py).

## 5. Trace infrastructure and test the result

Read [runtime](../src/manipdf/core/runtime.py) for bundled and system tool discovery. Follow the [spec](../packaging/manipdf.spec) for both launchers. For desktop behavior, read only PdfWorker and ToolTab.run_task in [GUI](../src/manipdf/gui/main.py). Identify the success and error signals that restore controls.

Run the [quick start](../benchmarks/QUICKSTART.md). Follow extract through [scenarios](../benchmarks/real_pdf/scenarios.py), [runner](../benchmarks/real_pdf/runner.py) and [validation](../benchmarks/real_pdf/validators/__init__.py). Explain why CLI startup affects a short operation and why output validation is timed separately.
