# ManiPDF Infrastructure, Runtime & Packaging Reference

Authoritative operational rules for dependencies, freeze-safe execution,
PyInstaller bundling, external runtimes, and the v1.0 distribution pipeline.
Master roadmap lives in `docs/plans/DISTRIBUTION_PHASES_PLAN.md` and
`docs/plans/README.md`.

---

## 1. Python & Dependency Toolchain

- **Package manager:** `uv` (`pyproject.toml` + `uv.lock`, `.python-version`, `requires-python = ">=3.12"`).
- **Build backend:** `hatchling` with wheel target `packages = ["src/manipdf"]`.
- **Console / GUI scripts (`[project.scripts]` target):**
  - `manipdf = "manipdf.cli.entrypoint:launch"` (CLI, zero Qt)
  - `manipdf-gui = "manipdf.gui.entrypoint:launch"` (Desktop GUI)
- **Packaging group:** Declare `pyinstaller>=6.15,<7` in `[dependency-groups]` (`packaging`) and sync with `uv sync --all-groups`.
- **Windows shell specifics:** Always set `$env:PYTHONUTF8 = "1"` before running
  `pytest`, `ruff`, `mypy`, or CLI commands on Windows PowerShell 5.1; use `;`
  and `$LASTEXITCODE` checks instead of `&&` / `||`.

---

## 2. Case-Safe Dual-Entrypoint & PyInstaller 6.x Rules

### Case-Insensitive Filesystem Safety (Non-Negotiable)
Windows (NTFS) and macOS (default APFS) are case-insensitive. Emitting `ManiPDF`
and `manipdf` executables in the same directory causes one to overwrite the other.

| Target | Windows | Linux | macOS (`.app`) | Console |
| :--- | :--- | :--- | :--- | :--- |
| **GUI Binary** | `dist/ManiPDF/manipdf-gui.exe` | `dist/ManiPDF/manipdf-gui` | `dist/ManiPDF.app/Contents/MacOS/manipdf-gui` | `False` |
| **CLI Binary** | `dist/ManiPDF/manipdf.exe` | `dist/ManiPDF/manipdf` | `dist/ManiPDF.app/Contents/MacOS/manipdf` | `True` |
| **Shared Libs** | `dist/ManiPDF/_internal/` | `dist/ManiPDF/_internal/` | `dist/ManiPDF.app/Contents/Frameworks/` | — |
| **Brand Name** | Folder `ManiPDF` / Shortcut `ManiPDF` | Folder `ManiPDF` / `.desktop` `ManiPDF` | `ManiPDF.app` (`CFBundleExecutable="manipdf-gui"`, `CFBundleName="ManiPDF"`, `CFBundleDisplayName="ManiPDF"`) | — |

### Freeze-Safe Entrypoints
1. **`src/manipdf/cli/entrypoint.py`:**
   - Call `multiprocessing.freeze_support()`.
   - On `sys.platform == "win32"`, defensively reconfigure `sys.stdout` and
     `sys.stderr` to `encoding="utf-8", errors="replace"` if `reconfigure` exists.
   - Invoke `app(prog_name="manipdf")` from `manipdf.cli.main`.
   - **Zero Qt invariant:** Verify via subprocess test that importing
     `manipdf.cli.entrypoint` never loads `PySide6`, `shiboken6`, or `manipdf.gui`.
2. **`src/manipdf/gui/entrypoint.py`:**
   - Call `multiprocessing.freeze_support()`.
   - On `sys.platform == "win32"`, defensively call
     `ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CodingWithMK.ManiPDF.Desktop")`
     inside `try / except Exception`.
   - Invoke `manipdf.gui.main.main()`.
3. **`main.py` (dev dispatcher):**
   - Call `multiprocessing.freeze_support()`.
   - Dispatch to GUI entrypoint when `len(sys.argv) <= 1` or `sys.argv[1:] == ["--gui"]`;
     otherwise dispatch to CLI entrypoint.

### PyInstaller 6.x Spec (`packaging/manipdf.spec`) Invariants
- **Always `--onedir` + `MERGE` + single `COLLECT`:** Never use `--onefile`.
- **Call order:** `Analysis` (`gui_a`, `cli_a` with `pathex=[str(REPO_ROOT / "src")]`)
  -> `MERGE((gui_a, "manipdf-gui", "manipdf-gui"), (cli_a, "manipdf", "manipdf"))`
  -> `PYZ` -> `EXE` (`exclude_binaries=True`) -> single `COLLECT(..., name="ManiPDF")`
  -> macOS `BUNDLE(..., name="ManiPDF.app")`.
- **No PyInstaller 5 legacy args:** Omit `win_no_prefer_redirects`,
  `win_private_assemblies`, and `cipher`.
- **Dynamic version:** Parse `VERSION` (fallback `__version__`) from
  `src/manipdf/core/version.py` using the existing version loader in the spec. Avoid hardcoded versions.
- **No `collect_all("PySide6")`:** Rely on PyInstaller's built-in PySide6 hooks
  and explicitly exclude unused Qt modules (`PySide6.QtWebEngine*`,
  `PySide6.Qt3D*`, `PySide6.QtQml`, `PySide6.QtQuick`, `PySide6.QtMultimedia`,
  `PySide6.QtSql`, `PySide6.QtBluetooth`, `PySide6.QtNfc`,
  `PySide6.QtPositioning`, `PySide6.QtSensors`, `PySide6.QtSerialPort`,
  `PySide6.QtTest`), `tkinter`, and `pytest`.
- Exclude `PySide6`, `shiboken6` and `manipdf.gui` from the CLI analysis.
  Let GUI hooks collect the reviewed subset. Filter both data and binaries
  before merging. Inspect both executable archives and the shared runtime.
- Use the [open-source review](open-source.md) when changing vendor payloads,
  hooks or lockfile versions. Keep local builds possible without vendor files.
  An installed package alone is never a reason to bundle it.
- Run `uv run --locked python packaging/scripts/build_bundle.py --clean`
  after source changes settle. If the core modules differ across entry points,
  rebuild both from the same revision and repeat the frozen smoke tests.


---

## 3. Freeze-Safe Paths & Bundled-First Runtime Resolution

Runtime path helpers (`src/manipdf/core/runtime.py` or minimal `paths.py`) MUST
use only the Python standard library:

- **`is_frozen()`:** `bool(getattr(sys, "frozen", False))`
- **`get_bundle_root()`:**
  1. Frozen with `sys._MEIPASS`: `Path(sys._MEIPASS)`
  2. Frozen without `_MEIPASS`: `Path(sys.executable).resolve().parent`
  3. Source checkout: walk parents until `pyproject.toml` is found
- **`resolve_asset_path(*parts)`:** Resolve relative to `get_bundle_root()`,
  falling back to `Path(sys.executable).resolve().parent` when frozen if needed.
- **External binary lookup priority (`runtime.py`):**
  1. Bundled `vendor/` inside bundle root (and next to `sys.executable` when frozen)
  2. Per-user app-data `vendor/` (Phase 2.5 on-demand installer tier)
  3. System `PATH` / standard OS install paths (`shutil.which(...)` + platform fallbacks)
- **Managed externals:** Tesseract (`tesseract` + `tessdata/*.traineddata`),
  LibreOffice (`libreoffice` / `soffice`), Playwright Chromium (optional).
- **Structured diagnostics:** Expose availability/source (`"bundled" | "system" | "missing"`)
  via `DependencyInfo` / `get_dependency_status()`.

---

## 4. Distribution Roadmap & Hygiene

| Phase | Branch | Focus |
| :--- | :--- | :--- |
| **Phase 1** | `fix/gui-layout-widgets-theme-selector` | GUI layout remediation, bounded widgets, QSS arrows, `ThemeSegmentedToggle`, 3-tier tests. |
| **Phase 2** | `feat/bundled-runtime-dependencies` | `core/runtime.py` bundled-first resolver + `packaging/scripts/fetch_vendors.py`. |
| **Phase 2.5** | `feat/on-demand-dependency-installer` | Per-user app-data `vendor/`, `core/installer.py`, `manipdf deps`, GUI install buttons. |
| **Phase 3** | `feat/pyinstaller-gui-cli-bundle` | Case-safe `manipdf-gui` + `manipdf` entrypoints, `packaging/manipdf.spec`, `packaging/scripts/build_bundle.py`, frozen E2E tests. |
| **Phase 4–5** | `feat/cross-platform-installers-ci` | Windows NSIS (`EnVar` `PATH`), macOS `.pkg` (`/usr/local/bin/manipdf`) + `.dmg`, Linux `.deb` + `.AppImage`, `.github/workflows/release.yml` 3-OS matrix + `SHA256SUMS.txt`. |

### Repository Hygiene Rules
- `.gitignore` MUST ignore `build/`, `dist/`, `vendor/`, `*.egg-info`,
  `manipdf.egg-info/`, `.venv`, `.DS_Store`, `.mypy_cache/`, `.pytest_cache/`,
  `.ruff_cache/`, and `*.spec.bak`.
- Never commit generated bundles, vendor binaries, `.DS_Store`, or local PDFs.
- Whenever a packaging convention changes (e.g., executable naming, test paths),
  update `docs/plans/DISTRIBUTION_PHASES_PLAN.md` and `docs/plans/README.md` in
  the same branch so future phases never drift.
