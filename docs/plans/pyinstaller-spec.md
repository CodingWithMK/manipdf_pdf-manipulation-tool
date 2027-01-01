# Build the ManiPDF desktop and CLI bundle

Use a native Python 3.12+ environment on each target OS. From the repository root run

```sh
uv sync --locked
uv run packaging/scripts/build_bundle.py
```

The build replaces the generated ManiPDF output directory. Keep the directory together when copying it. On Windows and Linux, open `dist/ManiPDF/manipdf-gui` or run `dist/ManiPDF/manipdf --help` (append `.exe` on Windows). Both share `_internal`. On macOS the spec also creates `dist/ManiPDF.app` with both programs in `Contents/MacOS`. macOS and Linux require separate native validation.

The root source launcher opens the GUI without arguments or with `--gui` and routes arguments to Typer. The dedicated console entry point always runs Typer. The frozen `gui` command starts its sibling desktop executable. The build generates platform icons from `assets/images/ManiPDF_Logo.png`. The wheel and frozen GUI carry the same image. The packaging dependency group is included in the default development environment. Use `uv sync --locked --no-dev --group packaging` for a build-only environment.

## Build options

- `--clean` clears PyInstaller caches before building.
- `--require-vendor` checks that the existing runtime resolvers find bundled Tesseract, language data and Playwright resources. The default staging script invokes the separately installed Playwright module. Use `uv run python packaging/scripts/fetch_vendors.py --components tesseract tessdata` for OCR alone and build without the strict flag. LibreOffice is optional. Review redistribution terms before shipping.
- `--skip-smoke-test` skips execution of the built programs. The default smoke test runs offscreen in a temporary directory, checks help, version, PDF output and invalid command handling, and starts and closes the GUI.

Development builds can omit vendor payloads. Such builds rely on installed tools for optional features. A passing smoke test does not certify OCR, browser automation, office conversion or installer behavior.

## Shared libraries

The spec analyzes the two entry points separately, excludes Qt from the CLI, and uses MERGE and one COLLECT to share libraries and data. Passing MERGE dependency references to EXE can cause temporary extraction and break Qt library discovery. Keep the shared files in COLLECT.

## Historical packaging examples

The following notes predate the dual executable build. Use the checked-in spec and runner above for current builds.

PyInstaller .spec and PySide6 packaging tips
===========================================

This document contains example .spec snippets and guidance to ensure PySide6 and its Qt plugins are included correctly in the PyInstaller build.

Why a .spec file?
-----------------
PyInstaller's command line works for many simple apps. For PySide6 apps, you often need a .spec to explicitly collect data files, dynamic libraries, and plugins.

Example simple .spec (templates)
--------------------------------
from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.hooks import copy_metadata
import PySide6
import os

# collect all PySide6 data
py_installs = collect_all('PySide6')
datas = py_installs[0]
hiddenimports = py_installs[1]
binaries = py_installs[2]

# ensure package metadata is included
datas += copy_metadata('pyside6')

block_cipher = None

a = Analysis(
    ['run_gui.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='ManiPDF', debug=False, bootloader_ignore_signals=False, strip=False, upx=True, console=False)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, strip=False, upx=True, name='ManiPDF')

Tips
----
- If your app fails to start with `Qt platform plugin not found`, ensure `PySide6/Qt/plugins/platforms` exists in the `dist` folder. You can add explicit data collection with `--add-data` or the .spec datas.
- Use PyInstaller hooks from `pyinstaller-hooks-contrib` which include many PySide6 helpers.
- On macOS, the Qt plugins need to be under `YourApp.app/Contents/MacOS/` in a structure that PySide6 expects or you must set `QT_PLUGIN_PATH` before starting.

Troubleshooting
---------------
- Use `pyinstaller --onedir --clean --log-level=DEBUG run_gui.py` to collect verbose logs while building.
- After build, run the produced executable from a terminal to see stdout/stderr; missing library messages are often visible there.
- Check for missing .dylib/.so/.dll files with `otool -L` (macOS) or `ldd` (Linux) on the main binary.
