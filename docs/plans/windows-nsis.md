Windows NSIS Packaging Plan
===========================

Overview
--------
This document explains how to build ManiPDF on Windows using PyInstaller and then package it into an NSIS installer. The installer will include both the GUI executable and the CLI executable, create Start Menu and Desktop shortcuts, and install the CLI into a folder added to the user's PATH (optionally via a small wrapper exe).

File layout produced by PyInstaller (`--onedir`):

```text
dist/ManiPDF/
  manipdf-gui.exe
  manipdf.exe
  _internal/
```

NSIS installer goals
- Install files to %LOCALAPPDATA%\Programs\ManiPDF\
- Add the installation directory to the user PATH. Keep both programs alongside their shared runtime.
- Create Start Menu shortcuts and optional Desktop shortcut
- Add an uninstaller entry in Windows Control Panel
- Create a single .exe installer: ManiPDF-<version>-win-x64-setup.exe

Tools required (CI & local):
- Python 3.12
- uv with the locked packaging group
- NSIS (makensis)

Planned installer integration
-----------------------------
1. Run `uv sync --locked` and `uv run packaging/scripts/build_bundle.py` on Windows. Verify both launchers before packaging.
2. Use the generated `build/manipdf.ico` for the NSIS installer and uninstaller. Both Windows executables already embed this icon, derived from `assets/images/ManiPDF_Logo.png`.
3. Install the complete `dist/ManiPDF` tree. Point desktop and Start Menu shortcuts at `manipdf-gui.exe`. Use the application ID `CodingWithMK.ManiPDF.Desktop` for shortcut grouping.
4. Register one uninstaller. On removal, clean up only the PATH entry, shortcuts and files created by the installer.

Testing locally
--------------
Test the produced NSIS installer on a clean Windows VM (or real machine) to verify:
- Shortcuts created and working
- CLI is available through a new console or after re-login (PATH changes affect new shells)
- Uninstall works and removes files

Notes and pitfalls
------------------
- PATH modification: modifying HKCU environment PATH requires the user to log out or start a new shell to see the change. Consider creating a shortcut that runs the CLI from the installed folder.
- If you prefer not to modify PATH, place a shim at `%LOCALAPPDATA%\Microsoft\WindowsApps` which is already in user PATH on modern Windows, but requires special handling.
- NSIS script will likely need tweaks for localization and edge-cases.
