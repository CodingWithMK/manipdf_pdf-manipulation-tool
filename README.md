<p align="center">
  <img src="assets/images/ManiPDF_Logo.png" alt="ManiPDF logo" width="132">
</p>

# ManiPDF

[![CI](https://github.com/CodingWithMK/manipdf_pdf-manipulation-tool/actions/workflows/ci.yml/badge.svg)](https://github.com/CodingWithMK/manipdf_pdf-manipulation-tool/actions/workflows/ci.yml)
[![Python 3.12 and newer](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![PySide6](https://img.shields.io/badge/Desktop-PySide6-276749?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Code style: Ruff](https://img.shields.io/badge/lint-Ruff-261230?logo=ruff)](https://docs.astral.sh/ruff/)

ManiPDF processes PDF files locally. Use the desktop application to preview pages and select ranges, or run the same operations from a terminal to automate recurring tasks. Document processing requires no account or upload.

[Install](#installation) · [Desktop](#desktop) · [CLI examples](#command-line) · [Build](#standalone-build) · [Contribute](#contributing) · [Changelog](docs/CHANGELOG.md)

## Installation

**Source installation is the supported starting point for this branch.** The Windows standalone build includes both interfaces. Native installers and automatic `PATH` registration are planned. macOS and Linux bundles still need native verification.

### From a checkout with uv

Install [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/). The project requires Python 3.12 or newer. These commands select Python 3.12 and install the locked dependencies into a local virtual environment.

```sh
git clone https://github.com/CodingWithMK/manipdf_pdf-manipulation-tool.git
cd manipdf_pdf-manipulation-tool
uv python install 3.12
uv sync --locked --no-dev
uv run --no-dev manipdf --version
uv run --no-dev manipdf-gui
```

Run the commands from the checkout. To use the examples below without the `uv run --no-dev` prefix, activate the environment first.

| Shell | Activation command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Command Prompt | `.venv\Scripts\activate.bat` |
| Bash or Zsh | `source .venv/bin/activate` |

### With pip

From the repository root, run `python -m venv .venv`, activate it as shown above, then install from the checkout.

```sh
python -m pip install .
manipdf --help
manipdf-gui
```

Both installation methods provide the `manipdf` console command and the `manipdf-gui` desktop launcher. To remove a pip installation from the active environment, run `python -m pip uninstall manipdf`.

### Optional tools

| Task | Requirement | Verify locally |
| --- | --- | --- |
| Make scanned pages searchable | [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) and trained data for the selected language | `tesseract --list-langs` |
| Convert Office files to PDF | [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/) | `soffice --version` |

ManiPDF checks bundled tools before system installations. For a source installation, ensure the corresponding executable is discoverable on `PATH` and restart the application after changing it. Ordinary PDF operations work without these tools.

## Desktop

Launch `manipdf-gui` or run `manipdf gui`. To extract a chapter, open **Extract**, drop a PDF onto the file area, and scroll through its previews. Enter a range such as `2-5, 8` and choose **Extract Selected Pages**. Enable the separate pages option to save one file per page instead of a single PDF.

Use a new output name to keep the original. Check the resulting document before sharing it, especially after OCR, text replacement, or redaction. Editing and redaction rebuild matching pages as 300 dpi images with an approximate search layer. Links, annotations, forms, fonts and accessibility information can be lost. This is not a document sanitizer. Text search cannot locate words stored only as pixels in a scan.

## Command line

Run `manipdf --help` for the full command list or `manipdf extract --help` for command-specific options. Quote paths containing spaces.

### Try a complete workflow

This example creates a six-page document, extracts three pages, then adds page numbers. Run it in an empty working directory.

```sh
manipdf blank --pages 6 -o sample.pdf
manipdf extract sample.pdf --pages "1-2, 5" -o selection.pdf
manipdf number selection.pdf -o numbered.pdf
```

**Page numbering matters.** `extract` and `delete` count from 1. The CLI `rotate` command uses zero-based `index:degrees` pairs. To rotate the first page clockwise by 90 degrees, use `--pages "0:90"`.

### Common operations

```sh
manipdf merge "Part 1.pdf" "Part 2.pdf" -o report.pdf
manipdf split report.pdf --output-dir pages
manipdf extract report.pdf --pages "1-3" --extract-as-separate --output-dir selected
manipdf rotate report.pdf --pages "0:90,1:180" -o rotated.pdf
manipdf nup report.pdf --rows 2 --cols 2 -o handout.pdf
manipdf compress report.pdf -o compact.pdf
manipdf encrypt report.pdf -o protected.pdf
```

`encrypt` and `decrypt` prompt for the password when you omit `--password`. Use the prompt to keep passwords out of shell history.

```sh
manipdf to-pdf cover.png photo.jpg -o portfolio.pdf
manipdf from-pdf portfolio.pdf --output-dir rendered
manipdf from-pdf portfolio.pdf --extract --output-dir embedded
manipdf ocr scan.pdf --lang eng -o searchable.pdf
manipdf to-pdf proposal.docx -o proposal.pdf
```

`from-pdf` renders pages by default. `--extract` exports every embedded image occurrence. Use `--unique` to keep only the first copy of each decoded image. The GUI offers these modes in **PDF to Images**. For Office conversion, pass one document at a time. LibreOffice uses the input filename stem and the directory specified by `-o`.

| Other operations | Commands |
| --- | --- |
| Reorder, remove, or superimpose pages | `sort`, `delete`, `overlay` |
| Edit or mark content | `edit-text`, `watermark`, `redact` |
| Unlock or compare documents | `decrypt`, `compare` |

### Reviewing document changes

- Page numbering adds digits in the footer. ManiPDF tries several positions and stops before writing if none has enough clear space.
- Overlay repeats the first stamp by default. Choose **Match corresponding pages** or pass `--pairwise` to match pages in order. Extra base pages remain unchanged.
- Compare highlights visible differences in red through the shorter document. Only the first PDF supplies searchable text. Small changes below the rendering threshold can be missed.
- Text editing preserves the original font for supported WinAnsi runs. Other edits rebuild affected pages at 300 DPI and may change typography. Use Redact for sensitive information and inspect the output.

## Standalone build

Build on the target operating system. The build command replaces the generated application directory.

```sh
uv sync --locked
uv run --locked packaging/scripts/build_bundle.py
```

On Windows, keep `dist/ManiPDF/` together. Double-click `manipdf-gui.exe` for the desktop application or run `.\dist\ManiPDF\manipdf.exe --help` in PowerShell. Both executables use the same `_internal` directory. The recipient does not need a separate Python installation.

The default build runs smoke tests outside the checkout. Optional external tools are included only when staged. See [build options and vendor checks](docs/plans/pyinstaller-spec.md) and the [release checklist](docs/plans/checklist.md).

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Shell cannot find `manipdf` | Activate the environment, use `uv run --no-dev manipdf --help`, or supply the full path to the bundled executable. |
| OCR cannot load a language | Compare `--lang` with `tesseract --list-langs` and install the missing language data. |
| Desktop application fails after copying | Copy the entire bundle, including `_internal`, and use the build for your operating system. |
| Output cannot be saved | Close viewers that lock the destination and choose a writable directory. |

## Testing and benchmarking

Follow the [benchmark quick start](benchmarks/QUICKSTART.md) to select a local PDF, test Core, CLI and GUI, and compare two runs in your terminal.

## Contributing

1. [Open an issue](https://github.com/CodingWithMK/manipdf_pdf-manipulation-tool/issues) with the OS, ManiPDF version, reproduction steps, and expected output. Use synthetic documents and remove private information from logs.
2. Create a focused branch. Keep PDF operations in [core](src/manipdf/core), terminal behavior in [cli](src/manipdf/cli), and Qt widgets and background tasks in [gui](src/manipdf/gui).
3. Add regression tests in [unit](tests/unit), [integration](tests/integration), or [end-to-end](tests/e2e) as appropriate. Check desktop changes in both themes.
4. Run the checks below. Open a pull request with the behavior change, test results, and screenshots for visible changes.

```sh
uv sync --locked
uv run --locked ruff check .
uv run --locked mypy src/
uv run --locked pytest -q
```

For headless tests set `QT_QPA_PLATFORM=offscreen`. On Windows set `PYTHONUTF8=1`. The frozen application test skips when the native bundle is absent. Rebuild it before testing packaging changes. [CI](.github/workflows/ci.yml) checks the Windows source suite, wheel, and native bundle.

## Licensing

Original ManiPDF code is available under the [MIT license](LICENSE). PDF operations use pypdf, PDFium through pypdfium2, and ReportLab. The shared installer includes dynamically loaded Qt and PySide6 libraries under separate terms. Review [third-party notices and release obligations](THIRD_PARTY_NOTICES.md) before redistribution. See the [release checklist](docs/plans/checklist.md).
