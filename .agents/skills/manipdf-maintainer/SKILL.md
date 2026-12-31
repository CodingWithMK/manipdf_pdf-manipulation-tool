---
name: manipdf-maintainer
description: >-
  Comprehensive maintenance handbook for ManiPDF covering code quality, core
  system architecture, MIT-compatible dependencies, Qt module licensing,
  packaging, performance regression prevention, and
  PySide6 UI design. Use when adding features, fixing bugs, refactoring core,
  CLI, or GUI code, updating PyInstaller/vendor packaging, reviewing PRs, or
  maintaining ManiPDF's quality, performance, and visual standards.
---

# ManiPDF Maintainer Guide

Project-specific invariants, architecture rules, efficiency standards, and UI
design contracts for maintaining **ManiPDF** (local, privacy-first PDF
manipulation suite). Pairs with `feature-workflow` and `karpathy-guidelines`.

## Start with the change

- For a library, Qt module, plugin, asset, vendor payload or packaging change,
  follow the [open-source review](references/open-source.md). Keep original
  ManiPDF code MIT-licensed and retain each dependency's terms.
- For PDF operations, startup, previews, concurrency or caching, use the
  [performance guide](references/performance.md). Verify output before timing.
- Apply both reviews when changing engines or moving work into native code.

## Quick Reference Map

- **Core & CLI/GUI code:** `src/manipdf/{core,cli,gui}/`
- **3-tier test suite:** `tests/{unit,integration,e2e}/` (shared fixtures in `tests/conftest.py`)
- **Distribution blueprint (source of truth):** `docs/plans/DISTRIBUTION_PHASES_PLAN.md`
- **Deep UI tokens, QSS & layout rules:** [UI Design System](./references/ui-design-system.md)
- **Deep packaging, freezing & vendor rules:** [Infrastructure & Packaging](./references/infrastructure-packaging.md)

---

## 1. Code Quality & Verification

### Mandatory Gates (Run Before Every Commit)
On Windows PowerShell 5.1, set `PYTHONUTF8=1` (prevents `cp1252` crashes on
Rich/emoji output) and chain commands with `;` (never `&&` or `||`):

```powershell
$env:PYTHONUTF8 = "1"
uv run ruff check .
uv run mypy src/
uv run pytest -v
```

- **Ruff (`pyproject.toml`):** `line-length = 88`, `target-version = "py312"`,
  rules `["E", "F", "B", "I", "UP"]` (ignoring `B008` for Typer defaults).
  Zero new violations allowed.
- **Mypy (`pyproject.toml`):** `strict = true`, `disallow_untyped_defs = true`,
  `python_version = "3.12"`. Type-annotate every new or edited function in `src/`.
- **Surgical cleanup:** Remove imports/variables your own edits orphan (e.g.,
  unused `import os` after migrating to `pathlib.Path`).

### 3-Tier Test Pyramid (Strict Placement)
Never place loose test files in the root `tests/` directory. Put tests in:

| Tier | Directory | Scope & Expectations |
| :--- | :--- | :--- |
| **Unit** | `tests/unit/` | Pure core logic (`core/*.py`), widgets (`ThemeSegmentedToggle`, `FileDropZone`, `PdfWorker`), runtime/path resolution, entrypoint dispatchers, spec AST checks. |
| **Integration** | `tests/integration/` | Real Typer `CliRunner` wiring (`test_cli.py`), `MainWindow` layout/QSS/bounds (`test_gui_layout.py`), packaging config (`pyproject.toml`, build scripts). |
| **E2E** | `tests/e2e/` | Real subprocess CLI runs (`test_cli_workflows_e2e.py`), real `QThreadPool` GUI-to-core runs (`test_gui_workflows_e2e.py`), and frozen bundle checks (`skipif` when `dist/` is unbuilt). |

- Reuse fixtures from `tests/conftest.py`: `qapp`, `sample_pdf` (3 pages),
  `another_pdf` (1 page), `rust_pdf` (6-page deterministic fallback).
- Enforce **non-vacuity**: verify outputs exist, start with `b"%PDF-"`, and have
  page count and text with `pypdf.PdfReader`. Render with PDFium and check pixels
  when appearance or redaction matters.
- For async GUI E2E tests, drain `QThreadPool.globalInstance().waitForDone(...)`
  plus `app.processEvents()` until `tab._is_busy is False`.

### Branching, Versioning & Commits
- Never commit directly to `main`; use semantic branches (`feat/...`, `fix/...`).
- Version bumps must stay synchronized across: `pyproject.toml`,
  `src/manipdf/core/version.py` (`VERSION`), `uv.lock`, `docs/CHANGELOG.md`,
  and `tests/unit/test_version.py`.
- Stage file by file (`git add <path>`, never `git add -A`) and write semantic
  commits (`feat(scope):`, `fix(scope):`, `test(...):`, `docs(...):`, `chore(...):`).

---

## 2. Core System & Architecture

### Strict Core-Adapter Separation
ManiPDF enforces a strict three-layer boundary:

```text
src/manipdf/core/   -> Pure Python + PDF/OCR libs ONLY. Zero PySide6, shiboken6, typer, rich.
src/manipdf/cli/    -> Typer/Rich adapter. Zero top-level PySide6/shiboken6/manipdf.gui imports.
src/manipdf/gui/    -> PySide6 adapter. Calls core exclusively via ToolTab.run_task().
```

- **Core module responsibilities:**
  - `render.py`: serialized PDFium access, rendering, guarded page imports and rotation.
  - `text_edits.py`: search, masking and reconstruction of affected pages.
  - `organization.py`: merge, split, delete, rotate, extract (single & separate), sort, n-up, overlay.
  - `security.py`: AES-256 encrypt, decrypt, text redaction, text watermark.
  - `modification.py`: page numbers, compression, find & replace.
  - `conversions.py`: images-to-PDF, PDF-to-images, extract embedded images, Office-to-PDF.
  - `advanced.py`: OCR searchable PDF, blank PDF creation, visual comparison.
  - `utils.py`: `parse_page_intervals` (1-indexed user input -> 0-indexed `list[int]`), `get_page_count`, `get_pdf_thumbnails`.
  - `version.py`: single source of truth `VERSION`.
  - `runtime.py` / `paths.py`: stdlib-only freeze-safe path & bundled-first binary resolution.
- **Core API contract:** Accept `pathlib.Path`, raise standard Python exceptions
  (`FileNotFoundError`, `ValueError`, `RuntimeError`), never call `typer.Exit`,
  `sys.exit`, or `QMessageBox` from core.
- **CLI contract:** Validate input path existence up front with clear Rich error
  output and `raise typer.Exit(code=1)`. Keep `from manipdf.gui.main import main`
  strictly lazy inside the `gui` command (and excluded in CLI PyInstaller analysis).
- **Privacy & locality invariant:** All PDF processing runs 100% locally offline.
  Never introduce cloud APIs, telemetry, or network calls in core operations.
- **Freeze-safe paths & bundled-first externals:** Never load files/icons via
  CWD-relative strings (e.g., `"docs/images/..."`). Resolve assets via
  `get_bundle_root()` / `resolve_asset_path()`. Resolve external runtimes
  (`tesseract`, `tessdata`, `libreoffice`, `playwright`) in strict order:
  `(1) bundled vendor/ -> (2) app data (if present) -> (3) system PATH`.
- **Backward compatibility:** Preserve public widget/signal contracts tested
  across the suite (e.g., `MainWindow.theme_combo` alias, `ThemeSegmentedToggle.themeChanged`,
  `PageActionTab.indices_input`, `ToolTab._is_busy`).

---

## 3. Infrastructure & Packaging

See [Infrastructure & Packaging](./references/infrastructure-packaging.md) for
the full PyInstaller spec rules, vendor layout, and installer matrix. Key rules:

- **Toolchain:** `uv` (`uv.lock`), Python `>=3.12`, `hatchling` wheel backend
  targeting `src/manipdf`.
- **Case-safe dual executables (Windows NTFS & macOS APFS):** NEVER emit both
  `ManiPDF` and `manipdf` executables in the same directory. Always emit:
  - GUI binary: `manipdf-gui` (`manipdf-gui.exe` on Windows, `console=False`)
  - CLI binary: `manipdf` (`manipdf.exe` on Windows, `console=True`)
  - Folder / `.app` display name: `ManiPDF` (`dist/ManiPDF/` or `dist/ManiPDF.app`
    with `CFBundleExecutable = "manipdf-gui"`).
- **PyInstaller `--onedir` + `MERGE` + single `COLLECT`:** Never use `--onefile`.
  Share one deduplicated `_internal/` directory across GUI and CLI binaries.
- **Freeze-safe entrypoints:** Call `multiprocessing.freeze_support()` first in
  CLI, GUI, and `main.py`. Reconfigure Windows CLI `stdout`/`stderr` to UTF-8
  (`errors="replace"`). Set Windows GUI `AppUserModelID` defensively inside `try/except`.
- **Repo hygiene:** Keep `.gitignore` blocking `build/`, `dist/`, `vendor/`,
  `*.egg-info/`, `.DS_Store`, `*.spec.bak`, and cache dirs. Keep
  `docs/plans/DISTRIBUTION_PHASES_PLAN.md` synced when packaging architecture evolves.

---

## 4. Efficiency & Resource Hygiene

### Non-Blocking GUI Concurrency
- **Never block the Qt main thread** with PDF, OCR, thumbnail, or subprocess I/O.
- Route all operations through `ToolTab.run_task(btn, loading_text, fn, *args, gui_context={...}, **kwargs)`:
  - `gui_context` is popped before invoking `PdfWorker(fn, *args, **kwargs)` so
    UI metadata never leaks into core function signatures.
  - `_is_busy` prevents duplicate concurrent clicks on the same tab.
  - `_cleanup_ui()` always restores button text/enabled state and cursor on both
    `finished` and `error` signals.

### PDF engine and memory

- Keep PDFium calls and native cleanup under the shared lock in `render.py`.
  Close child objects before their parents. Detach image data before closing bitmaps.
- Keep extraction previews bounded to the visible window plus a small margin.
  Keep the 300 dpi path for OCR and edited pages unless fidelity tests justify a change.
- Use the existing pypdf compression path. Compare size, visual quality and time.
  Never trade document semantics or redaction coverage for throughput.

### Asset & Bundle Size Efficiency
- Cache generated QSS chevron PNGs via `@lru_cache` in
  `Path(tempfile.gettempdir()) / "manipdf_gui_icons"` rather than regenerating on
  every repaint or committing binary icon variants.
- Render simple UI icons (sun, moon, chevrons) programmatically with `QPainter`
  at `2x` DPR for crisp HiDPI scaling at zero disk cost.
- In PyInstaller specs, **never** call `collect_all("PySide6")`; explicitly
  exclude unused Qt modules (`QtWebEngine*`, `Qt3D*`, `QtQml`, `QtQuick`,
  `QtMultimedia`, `QtSql`, `QtBluetooth`, `QtNfc`, `QtPositioning`, `QtSensors`,
  `QtSerialPort`, `QtTest`), `tkinter`, and `pytest`. Include only reviewed optional
  runtimes and inspect the final artifacts on each platform.

---

## 5. UI Design System

See [UI Design System](./references/ui-design-system.md) for the complete token
table, QSS checklist, and widget dimensions. Core rules for every GUI change:

- **Brand & Themes:** Qt `Fusion` style, accent `#E53935` (`#C62828` hover,
  `#B71C1C` pressed). Every new widget or QSS rule MUST be verified in **both**
  Dark (`#1E1E1E` / `#252526`) and Light (`#FAFAFA` / `#FFFFFF`) themes.
- **Standard Tab Anatomy:** Every `ToolTab` uses:
  1. `_configure_tab_layout(self.layout)` (`margins 24, 20, 24, 24`, `spacing 14`, `AlignTop`).
  2. `_create_description_label(...)` at top.
  3. Bounded `FileDropZone` (`135px` default; `compact=True` -> `105px` for dual-zone or preview tabs).
  4. `_create_field_group(label, widget)` (`6px` tight label-to-input gap, `FieldLabel` object name).
  5. `_create_action_row(primary_btn)` (right-aligned `PrimaryButton`, `12px` top margin).
  6. Trailing `layout.addStretch(1)` so controls pack cleanly at top (omit only
     when the tab contains an intentionally expandable list/preview like `Merge` or `Extract`).
- **Bounded Inputs:** Never let inputs stretch arbitrarily across wide windows:
  `QLineEdit` height `38px` / max width `520px`; `QComboBox` angle `160px`;
  `QSpinBox` `110px` (`N-up`) or `160px` (`Create Blank`).
- **Interactive Polish:** Set `Qt.CursorShape.PointingHandCursor` on buttons,
  drop zones, spinboxes, and toggles. Never rely on native `QSpinBox`/`QComboBox`
  arrows once QSS overrides borders—use the themed `_get_chevron_icon_url` tokens.
  Use `ThemeSegmentedToggle` inside `SidebarFooter` (`1px` top divider, `16px`
  padding) instead of dropdowns for binary theme switching.

---

## 6. Maintenance Checklist (Before Finishing Any Change)

1. **Architecture:** Zero Qt/Typer imports in `core/`; zero top-level Qt/GUI imports in `cli/`.
2. **Freeze safety:** No CWD-relative asset paths; external binaries resolved bundled-first.
3. **Efficiency:** Heavy work runs via `ToolTab.run_task`; close native resources and measure changed workloads.
4. **UI parity:** Both Dark and Light themes verified; tab uses layout helpers, bounded widths/heights, trailing stretch, and visible arrows.
5. **Tests:** Added/updated in the right tier (`unit`, `integration`, `e2e`) with non-vacuity assertions.
6. **Distribution:** Review new direct and transitive dependencies, Qt plugins, notices and source obligations. Record unresolved items before shipping.
7. **Verification:** `$env:PYTHONUTF8="1"; uv run ruff check .; uv run mypy src/; uv run pytest -v` all green.
