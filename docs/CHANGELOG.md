# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Overlay can match corresponding pages with `--pairwise`. Extra base pages remain intact.
- PDF to Images now supports extracting embedded images and keeping only
  unique decoded images. The CLI offers `from-pdf --unique`.

### Changed

- Compare highlights visual changes in red over one searchable base document.
- Numbering now uses digits by default and checks for occupied footer space.

### Fixed

- Text edits retain inline reading order in rebuilt pages. Supported WinAnsi
  text runs keep the original font and vector content.

## [0.3.0] - 2026-12-30

### Added

- Phase 3 builds the Windows GUI and CLI launchers in one PyInstaller
  `--onedir` folder. Both use the same runtime and ManiPDF logo. Keep the
  folder together. Native installation and PATH registration are still planned.
- Added bundled-first discovery and vendor staging for optional tools such as
  Tesseract and LibreOffice, with system installations as a fallback.
- Added Windows CI checks for source, wheel, launcher and frozen builds,
  including runtime parity, plugin selection and redistribution notices.
- Added [real PDF benchmarks](../benchmarks/README.md) for Core, CLI and GUI.
  Quick, benchmark and stress modes cover individual operations and workflows.
  Each run keeps named PDFs and one HTML report with embedded comparisons,
  timings and unavailable features. Keep these private. The report includes
  original content and the password for the encrypted example.
- Added a three-way engine comparison, [performance measurements](https://github.com/CodingWithMK/manipdf_pdf-manipulation-tool/blob/d6abcda411a54936d793b437a65c9767c48de43e/docs/PDF_ENGINE_OPTIMIZED.md),
  a repository review, study guides and maintainer guidance on licensing and
  performance regression testing.

### Changed

- Replaced PyMuPDF with pypdf, PDFium via pypdfium2 and ReportLab. Original
  ManiPDF code is MIT-licensed. Qt, PySide6, fonts and other dependencies
  retain their [separate terms](../THIRD_PARTY_NOTICES.md).
- Reduced startup work through deferred imports. Extract renders a bounded
  preview window and discards stale results. Eligible page imports and rotations
  use PDFium with a pypdf fallback. Identical stamps are reused.
- Watermarks now default to a fitted diagonal with multiply blending.
  The GUI offers placement choices. CLI options control position, size,
  opacity and angle.
- Overlay repeats the first stamp at 35% opacity by default. Set
  `--opacity 1` for full strength. Compare blends corresponding pages at 50%
  through the shorter input.
- Editing and redaction rebuild affected pages at 300 DPI. Unaffected pages
  avoid rasterization. Rebuilt pages can lose original vector detail.

### Fixed

- Redaction stops with an error when no text matches and writes no new PDF.
  Rotation is preserved and masks extend past the matched bounds to cover
  residual glyph edges observed after editing.
- Restored visible replacement text, aligned its baseline and preserved
  Turkish characters and word spacing in tested documents. Bundled Bitstream
  Vera also supplies readable text for offscreen GUI benchmark captures.

### Known issues

- Edits can change typeface, size and weight. Extracted replacement text can
  appear at the end of the page, including after subsequent redaction.
- Fixed footer placement can overlap captions and dense text. Check page
  numbers before distributing a document.
- Compare can duplicate searchable text and does not highlight differences.
  Overlay can repeat unwanted content from a full-page stamp on every page.
  See the [visual fidelity follow-up](https://github.com/CodingWithMK/manipdf_pdf-manipulation-tool/blob/d6abcda411a54936d793b437a65c9767c48de43e/docs/plans/VISUAL-FIDELITY.md).

## [0.2.1] - 2026-12-08

### Added
- **Segmented Theme Switcher**: Introduced `ThemeSegmentedToggle` (`src/manipdf/gui/widgets/theme_toggle.py`) with `QPainter`-rendered vector sun/moon icons, exclusive `Light` / `Dark` pill segments, `themeChanged` signal, and a padded sidebar footer with a `1px` top divider.
- **Standardized GUI Layout Helpers**: Added `_configure_tab_layout`, `_create_field_group`, and `_create_action_row` helpers in `src/manipdf/gui/main.py` for consistent margins, spacing, label-to-input pairing, and right-aligned primary action rows.
- **Categorized Test Suite (`unit`, `integration`, `e2e`)**: Expanded test coverage to 82 passing tests organized by test type (`tests/unit/`, `tests/integration/`, `tests/e2e/`), covering every core module, all 20 CLI commands/options, GUI layout/widget behaviors, real subprocess CLI workflows, and real async GUI-to-core workflows.
- **Release Blueprint Documentation**: Tracked `docs/plans/` in version control with `DISTRIBUTION_PHASES_PLAN.md` as the v1.0 source of truth and an updated `docs/plans/README.md` index.

### Changed
- **Sub-Tab Layouts & Sizing**: Refactored all 20 sub-tabs across *Organization*, *Security*, *Modification*, *Conversions*, and *Advanced* to pack controls cleanly toward the top with trailing stretch (preserving expandable stretch on `Merge` and `Extract`).
- **Bounded Drop Zones & Inputs**: Constrained `FileDropZone` vertical height (`135px` default; `105px` `compact=True` for dual-zone `Overlay`, `Compare`, and preview `Extract` tabs) and capped widths on text inputs (`520px`), `Rotate` angle selector (`160px`), `N-up` spinboxes (`110px`), and `Create Blank` page spinbox (`160px`).
- **Workspace Hygiene**: Removed tracked macOS `.DS_Store` files, removed deprecated planning documents from `docs/plans/`, and updated `.gitignore`.
- **Version Bump**: Bumped project version from `0.2.0` to `0.2.1` (`pyproject.toml`, `src/manipdf/core/version.py`, `uv.lock`).

### Fixed
- **Invisible `QSpinBox` & `QComboBox` Arrows**: Replaced unstyled native indicators with crisp anti-aliased chevron icons and cohesive borders/hover/popup QSS across both Dark and Light themes.
- **Missing Form Labels & Descriptions**: Added the missing `"Rotation Angle:"` label in `Organization → Rotate` and added description + `"Number of Pages:"` label in `Advanced → Create Blank`.
- **GUI Page Actions Crash**: Fixed `PageActionTab.run()` referencing non-existent `self.intervals_input` instead of `self.indices_input` when running `Delete`, `Sort`, or `Rotate` from the GUI.

## [0.2.0] - 2026-06-17

### Added
- **Extract Pages as Separate PDFs**: New feature in both CLI and GUI to extract specified pages as individual PDF files (one per page) with automatic zero-padded naming (e.g., `document_p001.pdf`, `document_p002.pdf`).
- **CLI**: Added `--extract-as-separate` / `-s` flag and `--output-dir` / `-d` option to `extract` command.
- **GUI**: Added checkbox "Extract each page as separate PDF file" with descriptive tooltip in the Selective Extract tab; prompts for output folder when enabled.
- **Core**: New `extract_pages_as_separate_pdfs()` function in `organization.py organization module with comprehensive test coverage (5 test cases including edge cases).

### Changed
- Updated version to 0.2.0 across all configuration files.

## [0.1.0] - 2026-04-13

### Added
- **GUI Application**: Launched a modern PySide6-based desktop interface with a sleek red-accented design and categorical sidebar navigation.
- **Asynchronous UI Engine**: Implemented non-blocking PDF processing using a centralized `QThreadPool` and `QRunnable` worker architecture.
- **Dynamic Theming**: Added support for System, Light, and Dark themes with seamless live switching.
- **Enhanced UX Elements**: Integrated transparent toast notifications (green for success, red for error), drag-and-drop animations, and loading states for all action buttons.
- **System Integration**: Registered professional ManiPDF branding for the system Dock/Taskbar and implemented rounded corners for the sidebar logo.
- **Recursive Directory Support**: The `to-pdf` command now automatically expands directories to collect and sort image files (CLI & GUI).
- **Local OCR Support**: Integrated `pytesseract` for searchable PDF generation in the Advanced module.
- **Find & Replace**: Implemented `edit-text` command for local text manipulation within PDFs.
- **CLI Robustness**: Added explicit file existence validation across all 15+ CLI commands with clear error reporting.
- **Comprehensive Testing**: Expanded test suite to 35+ tests, including new `test_gui.py`, `test_cli.py`, and `test_advanced.py`.

### Changed
- **Architecture Refinement**: Transitioned GUI state management to a centralized `run_task` pattern for guaranteed UI cleanup and error recovery.
- **Strict Locality Enforcement**: Removed `playwright` dependency to ensure 100% offline operation.
- **Visual Polish**: Improved contrast in Light Mode for descriptions, instructions, and placeholders.
- **Documentation**: Revamped `README.md` with absolute path examples and directory conversion guides.

### Fixed
- Resolved `SyntaxError` caused by incorrect semicolon-based compound statements in the GUI.
- Fixed `TypeError` in background workers by decoupling functional arguments from GUI context metadata.
- Corrected launch-state bug where the pointing hand cursor was inactive until the first interaction.
- Restored missing `QComboBox` arrows and visibility of dropdown items in Light Mode.
- Resolved `AttributeError` in the core redaction logic (`add_redact_annot`).

### Planned
- **Phase 6**: Cross-platform distribution using `PyInstaller`.
- **UI Enhancements**: Implement a `QGraphicsView` based PDF viewer component for visual editing.
