# ManiPDF Plans & Release Blueprint Index

This directory tracks ManiPDF's active v1.0 release roadmap and supporting packaging/setup references.

> **Source of Truth:** Always start with [`DISTRIBUTION_PHASES_PLAN.md`](./DISTRIBUTION_PHASES_PLAN.md). Where older packaging or setup docs conflict with it, `DISTRIBUTION_PHASES_PLAN.md` wins.

---

## 1. Active Roadmap Overview (`DISTRIBUTION_PHASES_PLAN.md`)

| Phase | Target Branch | Scope | Status |
| :--- | :--- | :--- | :--- |
| **Phase 1 — GUI Layout, Widget Polish & Theme Selector** | `fix/gui-layout-widgets-theme-selector` | Standardized top-packed sub-tab layouts, bounded `FileDropZone` heights, explicit `QSpinBox`/`QComboBox` QSS arrows, `ThemeSegmentedToggle` sidebar footer, `.DS_Store` cleanup, expanded `unit`/`integration`/`e2e` test suite. | **Done** |
| **Phase 2 — All-in-One Dependency Bundling & Runtime Resolver** | `feat/bundled-runtime-dependencies` | `src/manipdf/core/runtime.py` bundled-first binary resolution, `packaging/scripts/fetch_vendors.py` for Tesseract + Playwright Chromium + LibreOffice strategy. | **Done** |
| **Phase 2.5 — On-Demand Optional Dependency Installer (CLI & GUI)** | `feat/on-demand-dependency-installer` | Per-user app-data `vendor/` resolution tier, `src/manipdf/core/installer.py` (Option A portable download primary, Option B OS package-manager fallback), `manipdf deps` CLI + `--install-missing`, GUI *Office to PDF* tab & one-click async install buttons. | **Pending** |
| **Phase 3 — Dual Entrypoint (GUI + CLI) & PyInstaller Spec** | `feat/pyinstaller-gui-cli-bundle` | Dual GUI (`ManiPDF`) + CLI (`manipdf`) entrypoints sharing one `--onedir` `_internal/` bundle via `packaging/manipdf.spec` (`MERGE`). | **Pending** |
| **Phase 4 — Native OS Installers & CLI `PATH` Setup** | `feat/cross-platform-installers-ci` | Windows NSIS (`EnVar` `PATH`), macOS `.pkg` (`/usr/local/bin/manipdf` symlink) + optional `.dmg`, Linux `.deb` + `.AppImage`. | **Pending** |
| **Phase 5 — Automated 3-OS GitHub Actions Release Pipeline** | `feat/cross-platform-installers-ci` | `.github/workflows/release.yml` 3-OS matrix (`windows-latest`, `macos-latest`, `ubuntu-latest`), `uv` test gate, vendor cache, smoke tests, `SHA256SUMS.txt`. | **Pending** |

---

## 2. Relevant Reference Documents

These documents support upcoming implementation phases alongside `DISTRIBUTION_PHASES_PLAN.md`:

| Document | Supports | Quick Summary & Alignment Notes |
| :--- | :--- | :--- |
| [`DISTRIBUTION_PHASES_PLAN.md`](./DISTRIBUTION_PHASES_PLAN.md) | **Phases 1–5 (Primary)** | Master v1.0 release blueprint, defect matrix, target file topology, and architectural trade-offs. |
| [`pyinstaller-spec.md`](./pyinstaller-spec.md) | Phase 3 | PySide6 `collect_all` / `copy_metadata` patterns and Qt plugin troubleshooting. Phase 3 expands this from single-target `run_gui.py` to a multi-target `MERGE` spec (`packaging/manipdf.spec`). |
| [`windows-nsis.md`](./windows-nsis.md) | Phase 4 (Windows) | NSIS installer structure, shortcuts, uninstaller, and Windows testing pitfalls. Phase 4 moves the script to `packaging/windows/installer.nsi` and replaces manual registry string edits with the NSIS `EnVar` plugin. |
| [`macos-dmg.md`](./macos-dmg.md) | Phase 4 (macOS) | `.app` bundle layout, `Info.plist`, `hdiutil`, and `lipo` universal binary workflow. Phase 4 makes `.pkg` (`packaging/macos/build_pkg.sh`) the primary installer for automatic `/usr/local/bin/manipdf` `PATH` setup, keeping `.dmg` as a secondary option. |
| [`checklist.md`](./checklist.md) | Phase 5 (Release QA) | Pre-release, CI, tagging, and post-release verification checklist. Expand with Linux `.deb`/`.AppImage`, `vendor/` payloads, and `manipdf --version` CLI `PATH` smoke tests when executing Phase 5. |
| [`advanced_dependencies_setup.md`](./advanced_dependencies_setup.md) | Developer / Manual Setup | Manual installation guide for system Tesseract OCR and LibreOffice on macOS, Windows, and Linux. Needed until Phase 2 bundling ships, and remains useful for developers or non-bundled LibreOffice installs. *(Note: current `core/conversions.py` invokes `libreoffice`, not `soffice`.)* |
