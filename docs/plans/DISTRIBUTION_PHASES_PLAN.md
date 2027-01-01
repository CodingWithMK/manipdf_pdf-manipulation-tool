# Distribution roadmap

## Delivered scope

- Phase 1 standardized desktop layout, widgets and theme selection.
- Phase 2 introduced bundled-first runtime discovery for optional tools. Review [manual setup](advanced_dependencies_setup.md) and the [build options](pyinstaller-spec.md) when choosing payloads. The default base build works without staged vendors. Strict vendor mode still requires Playwright resources even though the application exposes no browser operation. Decide whether to retire that check before enabling strict builds in release CI.
- Phase 3 supplies separate GUI and CLI launchers in one shared onedir runtime. Windows CI builds and smoke-tests the bundle. Verify macOS and Linux on native hosts before publishing them. Check notices, corresponding sources and shared library replacement using the [release checklist](checklist.md).

See the [engineering archive](../HISTORY.md) for completed milestones and original design tradeoffs. The remaining sections describe proposed work.

## Phase 2.5: On-Demand Optional Dependency Installer (CLI & GUI)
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

## Phase 4: Native Installers with Automatic CLI `PATH` Registration
* **Goal:** End users download one installer for their OS, run it, and can immediately launch the desktop app or execute `manipdf --help` in any terminal.
* **Deliverables:**
  * **Windows (`packaging/windows/installer.nsi`):** NSIS installer expanding on `docs/plans/windows-nsis.md`. Installs into `$PROGRAMFILES64\ManiPDF`, creates Start Menu/Desktop shortcuts pointing to `manipdf-gui.exe`, and registers `$INSTDIR` (housing `manipdf.exe`) into the system/user `PATH` via the NSIS `EnVar` plugin (with clean removal on uninstall).
  * **macOS (`packaging/macos/build_pkg.sh` + optional `.dmg`):** Standard `.pkg` installer placing `ManiPDF.app` into `/Applications/` and running a `postinstall` script to symlink `/usr/local/bin/manipdf` to `/Applications/ManiPDF.app/Contents/MacOS/manipdf`. Additionally provide an in-app menu action (*"Install CLI Command in PATH"*) for users opting for the drag-and-drop `.dmg`.
  * **Linux (`packaging/linux/build_deb.sh` + `build_appimage.sh`):** `.deb` package installing to `/opt/manipdf/`, symlinking `/usr/bin/manipdf`, and installing `/usr/share/applications/manipdf.desktop`; plus a portable `.AppImage` for non-Debian distributions.

## Phase 5: Automated GitHub Actions Release Pipeline & Verification
* **Goal:** Pushing a semantic Git tag (`v1.0.0`) automatically tests, builds, packages, smoke-tests, and publishes all OS installers to GitHub Releases.
* **Deliverables:**
  * `.github/workflows/release.yml` running a parallel 3-OS matrix (`windows-latest`, `macos-latest`, `ubuntu-latest`):
    1. Run `uv sync` and `uv run pytest` (fail-fast gate).
    2. Stage the reviewed optional components explicitly and verify their notices and versions.
    3. Run `pyinstaller packaging/manipdf.spec`.
    4. Build platform installers (`ManiPDF-Setup-Win64.exe`, `ManiPDF-macOS.pkg`, `ManiPDF-macOS.dmg`, `manipdf_amd64.deb`, `ManiPDF-x86_64.AppImage`).
    5. Execute automated CLI smoke tests (`manipdf --version`) and publish all artifacts plus `SHA256SUMS.txt` to GitHub Releases.
