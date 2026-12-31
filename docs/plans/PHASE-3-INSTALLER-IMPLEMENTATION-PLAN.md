# ManiPDF Phase 3 (Optimized Blueprint): Dual Entrypoints, Case-Safe Multi-Executable Build & PyInstaller Spec

**System Scope & Baseline Reconciliation:** This optimized Phase 3 blueprint aligns the packaging and executable architecture with the current state of the `fix/gui-layout-widgets-theme-selector` branch. Auditing the current repository manifest highlights four structural changes that directly shape Phase 3:

* **Expanded GUI Module Structure:** `src/manipdf/gui/main.py` has expanded (~73 KB) and introduced a dedicated subpackage under `src/manipdf/gui/widgets/` (`theme_toggle.py`).
* **3-Tier Test Pyramid:** Flat test files have been reorganized into `tests/unit/`, `tests/integration/`, and `tests/e2e/`.
* **Phase 2 Independence:** `src/manipdf/core/runtime.py`, `packaging/`, and `pyproject.toml` packaging updates are not yet present on this branch (`src/manipdf/core/` remains at its pre-Phase 2 state).
* **Updated Distribution Docs:** `docs/plans/DISTRIBUTION_PHASES_PLAN.md` now exists in the repository and must remain synchronized with Phase 3 deliverables.

---

## 1. Git Branch Strategy & Merge Order

Ensure a clean base branch before starting Phase 3 so Phase 1 GUI fixes and Phase 2 runtime resolution stay aligned without drift:

* **Recommended Merge Sequence:**
  1. Merge `fix/gui-layout-widgets-theme-selector` into `main` via PR.
  2. If Phase 2 (`feat/bundled-runtime-dependencies`) is already completed, merge it into `main` first—**or**, if executing Phase 3 ahead of Phase 2, rely on the defensive freeze-path helper in Milestone 3.1 that integrates cleanly with `runtime.py` later.
* **Base Branch:** `main` (post-Phase 1 merge)
* **Target Phase 3 Branch:** `feat/pyinstaller-gui-cli-bundle`

```bash
git status
git branch -a
git checkout main
git pull origin main
git checkout -b feat/pyinstaller-gui-cli-bundle
```

---

## 2. Guiding Invariants & Architectural Philosophy

* **Case-Insensitive Filesystem Safety (Critical for Windows & macOS):** Windows (NTFS) and macOS (default APFS) are case-insensitive. Emitting both `ManiPDF` and `manipdf` in the same output directory (`dist/ManiPDF/` or `ManiPDF.app/Contents/MacOS/`) causes one binary to **overwrite the other**. Across all three operating systems, compiled executables MUST be named **`manipdf-gui`** (GUI, `console=False`) and **`manipdf`** (CLI, `console=True`), while the bundle folder, macOS `.app` bundle (`CFBundleName` / `CFBundleDisplayName`), and desktop shortcuts remain branded **ManiPDF**.
* **Strict Core-Adapter & Zero-Qt CLI Isolation:** `src/manipdf/cli/entrypoint.py` and the CLI PyInstaller target must never import `PySide6`, `shiboken6`, or `manipdf.gui` at import time.
* **PyInstaller `--onedir` + Shared `_internal/`:** Never use `--onefile`. Both executables (`manipdf-gui` and `manipdf`) share one deduplicated `_internal/` directory via `MERGE` and a single `COLLECT`.
* **Freeze-Safe Asset & Vendor Resolution:** All UI icons, widget resources, and optional `vendor/` runtimes resolve deterministically via `sys._MEIPASS` / bundle root (compatible both with and without Phase 2's `runtime.py`).
* **Permissive Open-Source OCR Readiness (Apache 2.0 / MIT):** `packaging/manipdf.spec` conditionally collects `rapidocr` and `onnxruntime` (preferred self-contained Apache 2.0 CPU OCR engine) alongside `pytesseract` / `vendor/tesseract`, without hard-failing when optional engines are not yet installed.
* **3-Tier Test Pyramid Compliance:** All new entry-point and packaging tests live strictly inside `tests/unit/`, `tests/integration/`, and `tests/e2e/`—never as loose files in `tests/`.

---

## 3. Optimization & Delta Matrix (Original vs. Optimized Phase 3 Plan)

| Component | Original Phase 3 Plan | Optimized Phase 3 Plan | Architectural Rationale |
| :--- | :--- | :--- | :--- |
| **Executable Naming in Bundle** | `ManiPDF` (GUI) + `manipdf` (CLI) in the same directory. | `manipdf-gui` (GUI) + `manipdf` (CLI) on all 3 OSes; output folder/bundle remains `ManiPDF` / `ManiPDF.app`. | Eliminates fatal filename collisions on case-insensitive filesystems (NTFS / macOS APFS) and mirrors `[project.scripts]` in `pyproject.toml` 1:1. |
| **GUI Subpackages (`widgets/`)** | Assumed a single monolithic `gui/main.py`. | Explicit `collect_submodules("manipdf.gui")` in GUI target; explicit exclusion of `manipdf.gui` in CLI target. | Ensures `src/manipdf/gui/widgets/theme_toggle.py` (and future widgets) bundle cleanly without bloating the CLI binary. |
| **Phase 2 (`runtime.py`) Coupling** | Hard import dependency on `manipdf.core.runtime.get_bundle_root()`. | Defensive adapter (`src/manipdf/core/paths.py` or delegation wrapper to `runtime.py` when present). | Decouples Phase 3 so builds work immediately after Phase 1 and automatically absorb `vendor/` once Phase 2 merges. |
| **OCR Packaging Hooks** | Covered `pytesseract` only. | Conditional collection via `importlib.util.find_spec` for `rapidocr` (models/configs) + `onnxruntime` (DLLs/SOs/DYLIBs) plus `pytesseract` & `vendor/`. | Prevents missing `.onnx` weights or `onnxruntime_pybind11_state` runtime failures in frozen builds under the Apache 2.0 OCR policy. |
| **Test Placement** | Flat `tests/test_entrypoints.py`. | `tests/unit/test_entrypoints.py`, `tests/integration/test_packaging_config.py`, `tests/e2e/test_frozen_bundle_e2e.py`. | Matches the 3-tier test pyramid established on the current branch. |
| **Documentation Sync** | Audited `docs/plans/pyinstaller-spec.md` only. | Synchronizes `docs/plans/DISTRIBUTION_PHASES_PLAN.md` and `docs/plans/checklist.md` alongside `pyinstaller-spec.md`. | Prevents documentation drift between the distribution master plan and actual packaging artifacts. |

---

## 4. Target File Topology

```text
manipdf/
├── .gitignore                                # MODIFIED: Ensure build/, dist/, vendor/, *.spec.bak are ignored
├── pyproject.toml                            # MODIFIED: [project.scripts] (manipdf, manipdf-gui) + packaging dependency-group (pyinstaller)
├── main.py                                   # MODIFIED: Freeze-safe development dispatcher (GUI vs. CLI)
├── src/manipdf/
│   ├── core/
│   │   └── paths.py                          # NEW (optional if runtime.py absent): Freeze-safe get_bundle_root() / resolve_asset_path()
│   ├── cli/
│   │   └── entrypoint.py                     # NEW: Freeze-safe CLI entrypoint (UTF-8 stdio, zero PySide6)
│   └── gui/
│       ├── entrypoint.py                     # NEW: Freeze-safe GUI entrypoint (Windows AppUserModelID, High-DPI)
│       └── main.py                           # MODIFIED (minimal): Resolve relative asset/icon paths via get_bundle_root()
├── packaging/
│   ├── manipdf.spec                          # NEW: Cross-platform PyInstaller 6.x --onedir MERGE spec (manipdf-gui + manipdf)
│   └── scripts/
│       └── build_bundle.py                   # NEW: Automated build runner + bundle integrity & frozen CLI smoke tests
├── docs/plans/
│   └── DISTRIBUTION_PHASES_PLAN.md           # MODIFIED: Sync case-safe binary naming (manipdf-gui + manipdf) & test paths
└── tests/
    ├── unit/
    │   └── test_entrypoints.py               # NEW: Dispatcher logic, zero-Qt import check, spec AST validation
    ├── integration/
    │   └── test_packaging_config.py          # NEW: pyproject scripts, asset/bundle-root resolution, build_bundle.py CLI check
    └── e2e/
        └── test_frozen_bundle_e2e.py         # NEW: E2E smoke tests against built frozen binaries (skipped if dist/ unbuilt)
```

---

## 5. Phased Implementation Roadmap (Milestones 3.1 – 3.5)

### Milestone 3.1: Audit, Asset Hardening & Freeze Path Resolution
* **Goal:** Guarantee the expanded GUI (`gui/main.py` + `gui/widgets/theme_toggle.py`) launches cleanly in frozen mode without path errors and without hard-blocking on Phase 2.
* **Deliverables:**
  * Full audit of `docs/plans/DISTRIBUTION_PHASES_PLAN.md`, `docs/plans/pyinstaller-spec.md`, `pyproject.toml`, and every icon/file lookup inside `src/manipdf/gui/`.
  * Reuse `get_bundle_root()` from `src/manipdf/core/runtime.py` if present; otherwise create pure-stdlib `src/manipdf/core/paths.py` (`is_frozen()`, `get_bundle_root()`, `resolve_asset_path(*parts)`) designed for direct re-export by `runtime.py`.
  * Configure `pyproject.toml` with a `packaging` dependency group (`pyinstaller>=6.10.0`) and `[project.scripts]` entries (`manipdf = "manipdf.cli.entrypoint:main"`, `manipdf-gui = "manipdf.gui.entrypoint:main"`).

### Milestone 3.2: Freeze-Safe Dual Entrypoints
* **Goal:** Cleanly separate windowed desktop execution from console CLI execution with native Windows taskbar identity and UTF-8 terminal reliability.
* **Deliverables:**
  * `src/manipdf/cli/entrypoint.py`: Invokes `multiprocessing.freeze_support()`, defensively reconfigures Windows `stdout`/`stderr` to UTF-8, runs Typer with `prog_name="manipdf"`, and never imports `PySide6` or `manipdf.gui`.
  * `src/manipdf/gui/entrypoint.py`: Invokes `multiprocessing.freeze_support()`, sets Windows `SetCurrentProcessExplicitAppUserModelID("CodingWithMK.ManiPDF.Desktop")`, and launches `manipdf.gui.main`.
  * `main.py`: Lightweight dev dispatcher (`--gui` or no arguments -> GUI; any CLI arguments -> CLI).

### Milestone 3.3: Case-Safe PyInstaller Multi-Executable Spec (`packaging/manipdf.spec`)
* **Goal:** Produce a single lean `--onedir` bundle with zero filename collisions and zero duplicate Python/Qt libraries.
* **Deliverables:**
  * Dual `Analysis` targets (`gui_a` for `src/manipdf/gui/entrypoint.py`, `cli_a` for `src/manipdf/cli/entrypoint.py`) deduplicated via `MERGE((gui_a, "manipdf-gui", "manipdf-gui"), (cli_a, "manipdf", "manipdf"))`.
  * Strict exclusions:
    * Shared exclusions: heavy unused Qt modules (`QtWebEngine*`, `Qt3D*`, `QtQml`, `QtQuick`, `QtMultimedia`, `QtSql`, `QtTest`, `tkinter`, `pytest`).
    * CLI-only exclusions: `PySide6`, `shiboken6`, `manipdf.gui`.
  * Dynamic data/hook collection:
    * `collect_submodules("manipdf.gui")` for `theme_toggle.py` and future GUI widgets.
    * Conditional Apache 2.0 OCR hooks (`importlib.util.find_spec`) for `rapidocr` and `onnxruntime`, plus core hooks for `fitz`, `pypdf`, `PIL`, `pytesseract`, `playwright`, `typer`, and `rich`.
    * Optional `vendor/` directory and UI assets (`packaging/assets/`), logging a clear warning rather than failing during local dev builds without `vendor/`.
  * Single `COLLECT(..., name="ManiPDF")` bundling both `manipdf-gui` (`console=False`) and `manipdf` (`console=True`).
  * macOS `BUNDLE(coll, name="ManiPDF.app", ...)` with `CFBundleExecutable="manipdf-gui"`, `CFBundleDisplayName="ManiPDF"`, `CFBundleName="ManiPDF"`, version dynamically parsed from `src/manipdf/core/version.py`, and `.pdf` `CFBundleDocumentTypes`.

### Milestone 3.4: Automated Build & Smoke-Test Runner (`packaging/scripts/build_bundle.py`)
* **Goal:** Provide a single reproducible command for both local developer verification and Phase 5 GitHub Actions CI.
* **Deliverables:**
  * CLI flags: `--clean`, `--skip-smoke-test`, `--require-vendor`.
  * Post-build automated verification:
    1. Confirms both executables exist (`manipdf-gui` and `manipdf`, with `.exe` on Windows; inside `ManiPDF.app/Contents/MacOS/` on macOS).
    2. Confirms exactly one shared internal library folder (`_internal/` or `Contents/Frameworks/`).
    3. Runs frozen CLI smoke tests (`manipdf --help`, `manipdf --version`, and real blank-PDF generation inside `TemporaryDirectory` verifying `%PDF-` header bytes).

### Milestone 3.5: 3-Tier Test Coverage & Documentation Sync
* **Goal:** Full automated verification aligned with the repository's 3-tier test structure.
* **Deliverables:**
  * `tests/unit/test_entrypoints.py`
  * `tests/integration/test_packaging_config.py`
  * `tests/e2e/test_frozen_bundle_e2e.py` (cleanly skipped via `pytest.mark.skipif` when `dist/` has not been built locally, executing end-to-end once `build_bundle.py` completes).
  * Synchronized `docs/plans/DISTRIBUTION_PHASES_PLAN.md` and `docs/plans/checklist.md`.

---

## 6. Architectural Decision Matrix (Trade-offs)

| Technical Decision | Recommended Approach | Alternatives Considered | Trade-off Rationale |
| :--- | :--- | :--- | :--- |
| **Executable Naming (`manipdf-gui` + `manipdf`)** | Consistent `manipdf-gui` (GUI) + `manipdf` (CLI) in the same directory; app folder/bundle/shortcuts named `ManiPDF`. | `ManiPDF` + `manipdf` in the same directory. | On Windows (NTFS) and macOS (APFS), `ManiPDF` and `manipdf` collide as identical filenames. Distinct lowercase names eliminate overwrites permanently and align with `pyproject.toml`. |
| **Handling Absent `runtime.py`** | Defensive `paths.py` adapter delegating to `runtime.py` whenever present. | Hard-blocking Phase 3 until Phase 2 merges. | Lets Phase 3 be built and verified immediately on top of Phase 1 while integrating cleanly with Phase 2 without merge conflicts. |
| **RapidOCR / ONNX Hooks in `manipdf.spec`** | Conditional collection via `importlib.util.find_spec("rapidocr")` / `"onnxruntime"`. | Unconditional imports or deferring to Phase 5. | Prevents build failures before `rapidocr` is added to `pyproject.toml` while ensuring zero-friction ONNX DLL/model packaging as soon as it is installed. |
| **Frozen E2E Tests in `pytest`** | Dedicated `tests/e2e/test_frozen_bundle_e2e.py` with skip guard when `dist/` is absent. | Triggering PyInstaller during every `uv run pytest` run. | Keeps routine developer test runs fast (seconds), while CI and `build_bundle.py` exercise the real frozen binary end-to-end. |