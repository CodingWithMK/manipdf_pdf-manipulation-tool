# ManiPDF Release Blueprint: GUI Remediation, All-in-One Bundling & Cross-Platform Installers

**System Scope:** This blueprint transitions **ManiPDF** from its current development state into a production-ready v1.0 release across **Windows, macOS, and Linux**. It addresses three primary pillars:
1. Fixing all layout, spacing, and widget defects across the GUI tabs and redesigning the sidebar theme selector.
2. Packaging external runtime engines (Tesseract OCR, Playwright/Chromium, LibreOffice integration) for an all-in-one download experience without manual post-install steps.
3. Delivering native GitHub Release installers that automatically install the desktop GUI and register the `manipdf` CLI in the system `PATH`.

---

## 1. Git Branch Strategy & Workspace Setup

All changes are isolated on semantic branches cut from `main` (never committed directly to `main`). Tracked macOS metadata files (`.DS_Store`, `src/.DS_Store`, `docs/.DS_Store`) are cleaned up during the first branch.

* **Base Branch:** `main`
* **Phase 1 (GUI & Sidebar Fix):** `fix/gui-layout-widgets-theme-selector`
* **Phase 2 (Dependency Bundling):** `feat/bundled-runtime-dependencies`
* **Phase 2.5 (On-Demand Optional Installer):** `feat/on-demand-dependency-installer`
* **Phase 3 (Dual Entrypoint & Build):** `feat/phase-3-build-and-optimization`
* **Phase 4–5 (Installers & CI/CD):** `feat/cross-platform-installers-ci`

```bash
git status
git branch -a
git checkout main
git pull origin main
git checkout -b fix/gui-layout-widgets-theme-selector
```

---

## 2. Guiding Invariants & Architectural Philosophy

* **Strict Core-Adapter Separation:** Business logic under `src/manipdf/core/` remains 100% free of PySide6 and Typer imports. GUI fixes touch only `src/manipdf/gui/`.
* **Bundled-First Binary Resolution:** External tools (`tesseract`, `soffice`, Chromium) are resolved deterministically at runtime in a fixed priority order: (1) bundled directory inside the app package (`sys._MEIPASS` / `vendor/`), (2) application data directory, (3) system `PATH` fallback.
* **Non-Blocking GUI:** Heavy PDF, OCR, and document conversion jobs run asynchronously in worker threads (`QThread` / `QRunnable`), preserving a sub-16 ms UI frame budget.
* **Windows Subsystem Parity:** On Windows, a `--windowed` executable must not be reused as the CLI entry point (as `stdout`/`stderr` are suppressed). The GUI (`manipdf-gui.exe`) and CLI (`manipdf.exe`) share a single `--onedir` bundle while maintaining separate executable entry points.
* **Test & Attribute Compatibility:** Refactoring `src/manipdf/gui/main.py` preserves existing signal/slot contracts and keeps the full test suite (`tests/test_gui.py`, `tests/test_cli.py`) passing.

---

## 3. Component & Defect Matrix (Current State vs. Target State)

| Area / Component | Identified Defect (Current State) | Target State & Measurable Criteria | Architectural Rationale |
| :--- | :--- | :--- | :--- |
| **Organization Tabs (`Split`, `Delete`, `Sort`, `Rotate`)** | Massive vertical gaps between tab bar, description, drop zone, label, and input field; `Rotate` lacks an explicit label for the angle dropdown (`90`). | Standardized margins (`24, 20, 24, 24`), `12px–14px` layout spacing, `addStretch(1)` at the bottom of every tab; labels tightly paired to inputs (`6px`); explicit *"Rotation Angle:"* label above the `QComboBox`. | Without a trailing stretch, Qt distributes all remaining vertical space evenly across every direct child of a `QVBoxLayout`. |
| **Drop Zones (`FileDropZone` in `Split`, `Overlay`, etc.)** | Drop zones expand vertically without bounds (~250 px+), creating oversized blocks in `Overlay`. | `QSizePolicy(Expanding, Fixed)`; standard single drop zone `120–140 px` height; stacked dual drop zones (`Overlay`) `100–115 px` height. | Compact drop zones keep form controls and primary action buttons immediately visible without scrolling. |
| **Numeric Inputs (`N-up`, `Create Blank`)** | `QSpinBox` in `Create Blank` stretches across 100% of the window width; up/down stepper arrows are invisible in Dark Mode (blank dark rectangles). | `setFixedWidth(110–120)` for `Rows`/`Cols` (`N-up`) and `setFixedWidth(160)` for `Pages` (`Create Blank`); high-contrast QSS/SVG stepper arrows in both Dark and Light themes. | Native Qt spinbox arrows disappear when QSS overrides `border`/`background` unless explicit arrow styling or icons are defined. |
| **Sidebar Theme Selector** | Standard `QComboBox` sits flush against the bottom edge with no padding and renders a harsh black outer frame around the white popup list in Light Mode. | Modern **Segmented Pill Toggle** (`Light` / `Dark`) housed in a separated sidebar footer (`1px` top border, `16px` padding, rounded track with elevated active pill). | Using a dropdown for two binary states adds visual friction and cross-platform popup artifacts; a one-click segmented toggle matches modern desktop standards. |
| **Core Runtime Resolver (`utils.py`, `advanced.py`, `conversions.py`)** | Relies solely on pre-installed system binaries (`tesseract`, `libreoffice`) in `PATH`. | Centralized `resolve_*` helpers prioritizing `sys._MEIPASS/vendor/`, then per-user app-data `vendor/`, then system `PATH`. | Enables both bundled "download and run" builds and zero-admin on-demand installs without requiring manual `PATH` edits. |
| **Optional OCR & Office On-Demand Installer (CLI & GUI)** | No built-in way for end users to install optional OCR (Tesseract + `tessdata`) or Office (LibreOffice) engines; GUI lacks an *Office to PDF* tab. | `manipdf deps status/install` + `--install-missing` CLI flags, an *Office to PDF* GUI tab, and one-click async *"Install"* buttons installing portable payloads into per-user app-data (with OS package-manager fallback). | Keeps the base ManiPDF download lightweight while giving end users one-command / one-click setup for optional OCR and Office features. |
| **Packaging & CLI `PATH` Installers** | Existing planning docs (`windows-nsis.md`, `macos-dmg.md`, `pyinstaller-spec.md`) do not yet cover Linux packaging, all-in-one vendor bundling, or automated CLI `PATH` registration. | Unified PyInstaller multi-target spec plus NSIS (Windows), `.pkg`/`.dmg` (macOS), and `.deb`/`.AppImage` (Linux) with automated `manipdf` `PATH` registration. | Guarantees identical out-of-the-box ergonomics for both desktop GUI users and terminal power users. |

---

## 4. Target File Topology

```text
manipdf/
├── .gitignore                                # MODIFIED: Ensure .DS_Store, build/, dist/, vendor/ are ignored
├── .DS_Store                                 # DELETED: Remove macOS artifact
├── src/.DS_Store                             # DELETED
├── docs/.DS_Store                            # DELETED
├── main.py                                   # MODIFIED: Dual-mode entry point (GUI vs. CLI dispatch)
├── src/manipdf/
│   ├── cli/
│   │   └── main.py                           # MODIFIED: Adds `deps status/install` commands and `--install-missing` flags
│   ├── core/
│   │   ├── runtime.py                        # NEW: Centralized path resolution (bundled -> user app-data -> system PATH)
│   │   ├── installer.py                      # NEW: On-demand optional dependency installer (portable primary, OS pkg-mgr fallback)
│   │   ├── advanced.py                       # MODIFIED: Uses runtime.py for Tesseract & TESSDATA_PREFIX
│   │   └── conversions.py                    # MODIFIED: Uses runtime.py for LibreOffice & Playwright browser
│   └── gui/
│       ├── main.py                           # MODIFIED: Tab layout remediation, SpinBox QSS fixes, Segmented Theme Toggle, Office-to-PDF tab & on-demand install buttons
│       └── widgets/
│           ├── __init__.py                   # NEW
│           └── theme_toggle.py               # NEW: Reusable Segmented Control widget (Light | Dark)
├── packaging/
│   ├── manipdf.spec                          # NEW: PyInstaller --onedir multi-executable spec (ManiPDF GUI + manipdf CLI + vendor/)
│   ├── scripts/
│   │   └── fetch_vendors.py                  # NEW: CI script to download platform-specific Tesseract/Browser/Office payloads
│   ├── windows/
│   │   └── installer.nsi                     # NEW: NSIS script with EnVar plugin for automatic PATH registration
│   ├── macos/
│   │   ├── build_pkg.sh                      # NEW: Builds .pkg with postinstall symlink to /usr/local/bin/manipdf
│   │   └── dmg_settings.py                   # NEW: Optional drag-and-drop .dmg layout
│   └── linux/
│       ├── build_deb.sh                      # NEW: Builds .deb (/opt/manipdf, /usr/bin/manipdf, .desktop file)
│       └── build_appimage.sh                 # NEW: Builds portable .AppImage
├── .github/workflows/
│   └── release.yml                           # NEW: 3-OS build matrix (Windows, macOS, Linux) + GitHub Release upload
└── tests/
    ├── test_gui.py                           # MODIFIED: Tests for ThemeSegmentedToggle, DropZone bounds & tab layouts
    └── unit/
        ├── test_runtime.py                   # NEW: Unit tests for bundled-first & app-data binary resolution
        └── test_installer.py                 # NEW: Unit tests for portable download, checksum, and OS pkg-manager fallback
```

---

## 5. Phased Implementation Roadmap

### Phase 1: GUI Layout Remediation, Widget Polish & Sidebar Theme Selector
* **Goal:** Resolve all visual layout and widget sizing defects across every category (*Organization, Security, Modification, Conversions, Advanced*) and replace the sidebar `QComboBox` with a polished segmented theme toggle.
* **Deliverables:**
  * Clean up tracked `.DS_Store` files and lock down `.gitignore`.
  * Refactor `src/manipdf/gui/main.py` with standardized helpers (`_configure_tab_layout()`, `_create_field_group()`, `_create_action_row()`), trailing `addStretch(1)` per sub-tab, bounded heights on `FileDropZone`, and explicit max/fixed widths on `QLineEdit`, `QComboBox`, and `QSpinBox`.
  * Implement crisp, visible up/down stepper arrows for `QSpinBox` and dropdown indicators for `QComboBox` in both Dark and Light QSS themes.
  * Introduce `ThemeSegmentedToggle` in `src/manipdf/gui/widgets/theme_toggle.py` mounted inside a padded sidebar footer container (`1px` top divider, `16px` padding).
  * Expand `tests/test_gui.py` to assert theme toggling, drop-zone height caps, and spinbox width constraints.

### Phase 2: "All-in-One" Dependency Bundling & Runtime Resolver
* **Goal:** Ship all required external engines alongside ManiPDF so every feature works immediately after installation with zero manual setup.
* **Deliverables:**
  * Create `src/manipdf/core/runtime.py` exposing `get_bundle_root()`, `get_tesseract_cmd()`, `get_tessdata_dir()`, `get_playwright_browsers_path()`, and `get_libreoffice_cmd()`.
  * Update `src/manipdf/core/advanced.py` (configure `pytesseract.pytesseract.tesseract_cmd` and `TESSDATA_PREFIX`) and `src/manipdf/core/conversions.py` (configure `PLAYWRIGHT_BROWSERS_PATH` and resolved `soffice` path).
  * Create `packaging/scripts/fetch_vendors.py` to fetch platform-specific binaries prior to PyInstaller packaging:
    * **Tesseract OCR + `eng.traineddata` / `deu.traineddata`** (~35–50 MB) into `vendor/tesseract/`.
    * **Playwright Chromium (headless shell)** (~120 MB) via `PLAYWRIGHT_BROWSERS_PATH=vendor/playwright uv run playwright install chromium`.
    * **LibreOffice Strategy:** Packaged as a portable component or selectable installer payload (see Architectural Decision Matrix in Section 6).

### Phase 2.5: On-Demand Optional Dependency Installer (CLI & GUI)
* **Goal:** Keep heavy OCR (Tesseract + language packs) and Office-to-PDF (LibreOffice) engines optional so the base ManiPDF distribution stays lean, while allowing end users to install them effortlessly on demand via a CLI command/flag or a single GUI button.
* **Installation Strategy (Two-Tier):**
  * **Primary — Option A (Portable Direct Download into Per-User App Data):** Download, SHA-256 verify, and extract portable binaries and `.traineddata` packs directly into ManiPDF's writable per-user app-data directory (`%LOCALAPPDATA%\ManiPDF\vendor\` on Windows, `~/Library/Application Support/ManiPDF/vendor/` on macOS, `~/.local/share/manipdf/vendor/` on Linux). Requires zero admin/root privileges, works even when the app is installed in a read-only directory (`C:\Program Files`, `/Applications`), and needs no external package managers.
  * **Fallback — Option B (System Package Manager):** If no portable archive is available for the current OS/architecture or portable staging fails, fall back gracefully to the native OS package manager (`winget` on Windows, `brew` on macOS, `apt`/`dnf`/`pacman` on Linux) with clear progress output and actionable manual instructions as a final safety net.
* **Deliverables:**
  * **Runtime Resolver Extension (`src/manipdf/core/runtime.py`):** Add `get_user_vendor_dir()` and enforce strict 3-tier resolution across all resolvers: **(1) Bundled `vendor/` (`"bundled"`) → (2) User App-Data `vendor/` (`"user"`) → (3) System `PATH` & OS fallbacks (`"system"`)**.
  * **Core Installer Engine (`src/manipdf/core/installer.py`):** Pure core module (zero PySide6/Typer imports) supporting `ocr` (Tesseract + selectable `tessdata` languages, default `eng,deu`) and `office` (LibreOffice), with atomic `.part` downloads, SHA-256 verification, cancellation/progress callbacks, Option A primary install, and Option B package-manager fallback (`method="auto" | "portable" | "system"`).
  * **CLI Integration (`src/manipdf/cli/main.py`):**
    * Add `manipdf deps status` to inspect availability, resolved paths, and sources (`bundled` / `user` / `system` / `missing`).
    * Add `manipdf deps install <ocr|office|all>` with `--lang` (for OCR languages) and `--method auto|portable|system`.
    * Add an opt-in `--install-missing` flag to `manipdf ocr` and `manipdf to-pdf` so users can auto-install missing optional tools in one command.
  * **GUI Integration (`src/manipdf/gui/main.py`):**
    * Add the missing **Office to PDF** sub-tab under *Conversions* wired to `conversions.office_to_pdf`.
    * Add live dependency status banners and one-click **"Install OCR Engine"** / **"Install LibreOffice"** buttons (with asynchronous `QThreadPool` progress feedback and zero UI blocking) inside the *OCR* and *Office to PDF* tabs so features activate immediately after install without restarting ManiPDF.
  * **Automated Tests (`tests/unit/test_installer.py`, `tests/unit/test_runtime.py`, `tests/integration/`):** Cover 3-tier resolution precedence (`bundled > user > system`), portable archive extraction & SHA-256 verification, Option B fallback invocation on portable failure, CLI `deps` subcommands and `--install-missing`, and GUI async install button / Office-to-PDF tab workflows.

### Phase 3: Unified Dual-Entrypoint (GUI + CLI) & PyInstaller Multi-Executable Spec
* **Goal:** Produce a single installation directory delivering both the desktop GUI app and the fast `manipdf` CLI binary without duplicating Python or Qt libraries.
* **Implementation:** [Build and verify both programs](pyinstaller-spec.md). The executable names differ by more than capitalization to support case-insensitive file systems. Native installers remain in Phase 4. The installed console and GUI launchers use the same startup functions as the frozen programs. The Windows CI workflow runs the source suite and tests both executables after building.
* **Deliverables:**
  * Update `main.py` and add a dedicated CLI entry point `src/manipdf/cli/entrypoint.py`: launching with no arguments starts the GUI; the CLI executable invokes Typer directly with full `stdout`/`stderr`/exit-code support.
  * Create `packaging/manipdf.spec` using PyInstaller `MERGE`:
    * Target 1: `manipdf-gui` (`console=False`, app icon, macOS `.app` bundle).
    * Target 2: `manipdf` (`console=True`, sharing the exact same `_internal/` dependency folder so size overhead stays minimal).
  * Bundle `vendor/` payloads cleanly via `datas`/`binaries` in `manipdf.spec`.

### Phase 4: Native Installers with Automatic CLI `PATH` Registration
* **Goal:** End users download one installer for their OS, run it, and can immediately launch the desktop app or execute `manipdf --help` in any terminal.
* **Deliverables:**
  * **Windows (`packaging/windows/installer.nsi`):** NSIS installer expanding on `docs/plans/windows-nsis.md`. Installs into `$PROGRAMFILES64\ManiPDF`, creates Start Menu/Desktop shortcuts pointing to `manipdf-gui.exe`, and registers `$INSTDIR` (housing `manipdf.exe`) into the system/user `PATH` via the NSIS `EnVar` plugin (with clean removal on uninstall).
  * **macOS (`packaging/macos/build_pkg.sh` + optional `.dmg`):** Standard `.pkg` installer placing `ManiPDF.app` into `/Applications/` and running a `postinstall` script to symlink `/usr/local/bin/manipdf` to `/Applications/ManiPDF.app/Contents/MacOS/manipdf`. Additionally provide an in-app menu action (*"Install CLI Command in PATH"*) for users opting for the drag-and-drop `.dmg`.
  * **Linux (`packaging/linux/build_deb.sh` + `build_appimage.sh`):** `.deb` package installing to `/opt/manipdf/`, symlinking `/usr/bin/manipdf`, and installing `/usr/share/applications/manipdf.desktop`; plus a portable `.AppImage` for non-Debian distributions.

### Phase 5: Automated GitHub Actions Release Pipeline & Verification
* **Goal:** Pushing a semantic Git tag (`v1.0.0`) automatically tests, builds, packages, smoke-tests, and publishes all OS installers to GitHub Releases.
* **Deliverables:**
  * `.github/workflows/release.yml` running a parallel 3-OS matrix (`windows-latest`, `macos-latest`, `ubuntu-latest`):
    1. Run `uv sync` and `uv run pytest` (fail-fast gate).
    2. Run `fetch_vendors.py` (backed by GitHub Actions cache).
    3. Run `pyinstaller packaging/manipdf.spec`.
    4. Build platform installers (`ManiPDF-Setup-Win64.exe`, `ManiPDF-macOS.pkg`, `ManiPDF-macOS.dmg`, `manipdf_amd64.deb`, `ManiPDF-x86_64.AppImage`).
    5. Execute automated CLI smoke tests (`manipdf --version`) and publish all artifacts plus `SHA256SUMS.txt` to GitHub Releases.

---

## 6. Architectural Decision Matrix (Trade-offs)

| Technical Decision | Recommended Approach | Alternatives Considered | Trade-off Rationale |
| :--- | :--- | :--- | :--- |
| **Windows GUI + CLI Binary** | PyInstaller `MERGE` producing two binaries (`manipdf-gui.exe` GUI + `manipdf.exe` Console) sharing one `--onedir` bundle. | Single `.exe` using `AttachConsole()`. | `AttachConsole()` on Windows breaks shell piping, PowerShell output redirection, and exit codes. Both executables share a single `_internal/` folder. |
| **macOS CLI `PATH` Setup** | Primary `.pkg` installer with `postinstall` symlink to `/usr/local/bin/manipdf` + secondary `.dmg` with GUI install button. | `.dmg` only. | Dragging an `.app` out of a `.dmg` into `/Applications` cannot execute scripts to modify `PATH`. Only a `.pkg` satisfies zero-touch CLI `PATH` installation during setup. |
| **Sidebar Theme Selector** | Custom `ThemeSegmentedToggle` (`QFrame` + two mutually exclusive pill `QPushButton`s). | Re-styling the existing `QComboBox`. | Qt renders `QComboBox` popups as native top-level windows, causing inconsistent borders across OSes. A segmented control renders pixel-identically across Windows, macOS, and Linux and switches themes in a single click. |
| **All-in-One LibreOffice Bundling** | Bundle Tesseract (~40 MB) + Chromium (~120 MB) unconditionally; offer LibreOffice as a selectable installer component (or publish *Standard* ~220 MB vs. *Full All-in-One* ~950 MB installers). | Force-bundle LibreOffice inside every single download. | A full LibreOffice runtime pushes package sizes past 1 GB. Providing an installer component toggle or *Standard* vs. *Full* release assets preserves full offline capability without penalizing users who already have Office/LibreOffice installed. |
| **On-Demand Optional Package Installer (Phase 2.5)** | **Option A (Primary):** Portable direct download into writable per-user app-data `vendor/` with SHA-256 verification; **Option B (Fallback):** OS package manager (`winget`/`brew`/`apt`). | Rely only on OS package managers, or bundle every optional engine inside the core installer. | Direct portable downloads into per-user app-data work without admin privileges, never fail on read-only install directories (`Program Files` / `/Applications`), and require no pre-installed package managers; falling back to `winget`/`brew`/`apt` covers platforms or components where no portable archive is published. |