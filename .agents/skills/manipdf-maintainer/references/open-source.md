# Open-source review for ManiPDF

Keep the [MIT license](../../../../LICENSE) on original ManiPDF code. Third-party
software and artwork keep their own terms. Check what the user receives in a
wheel, shared desktop runtime and installer separately.

## Choose the smallest suitable dependency

1. Check the standard library and current engines first. Explain the capability
   gap or measured bottleneck before adding a dependency. Keep the CLI free of Qt.
2. Identify the exact release, upstream license files, selected license option,
   runtime role and target platforms. Check extras, transitive dependencies,
   native libraries, fonts, plugins, data and generated assets. A package name
   or registry label alone is insufficient.
3. Prefer permissively licensed options such as MIT, BSD or Apache-2.0. Retain
   required notices and attribution. For LGPL components document the linkage,
   source and replacement obligations. Keep GPL-only, AGPL, proprietary-only
   and unresolved components out of the distributed runtime under this project
   policy. Evaluate build tools separately, including any shipped bootloader.
4. Record the decision in the change review. Update `pyproject.toml`, `uv.lock`,
   the spec, exclusion tests and [third-party notices](../../../../THIRD_PARTY_NOTICES.md)
   where affected. If evidence is missing, identify the blocked artifact and
   keep the unreviewed component out of it.

## Existing boundaries

| Area | Reuse | Check on change |
|---|---|---|
| PDF | pypdf with crypto, PDFium through pypdfium2, ReportLab and Pillow | Inspect the exact PDFium build and dependency texts, crypto backend and any fonts included. |
| GUI | PySide6 Essentials and Shiboken under the applicable LGPLv3 option | Review each Qt module and plugin. The measured Windows build used Core, Gui, Widgets, Network and Svg. Recheck on every target. |
| External tools | Optional OCR, language packs, browser and office runtimes | Distinguish a system tool from a bundled copy. Audit each shipped binary and data file separately. |
| Historical benchmark | PyMuPDF and its fitz import only in isolated reference tooling | Keep them out of production imports, normal tests, lockfile, vendor staging and both executables. |

Avoid PyQt, Qt Virtual Keyboard and unused Qt PDF handlers in the bundle.
Essentials alone cannot prevent hooks from collecting an input plugin. Check
module names, plugin files and dependent libraries. A new module needs its own
upstream license check even when the binding already exists.

## Verify distribution

- Inspect dependency changes with `uv tree --locked --no-dev` and review the
  lockfile diff. Compare it with the actual installed files and native imports.
- Build both entry points together using the [packaging guide](infrastructure-packaging.md).
  Preserve replaceable libraries in the shared onedir layout. Run the frozen
  tests and inspect the final installer contents after installation.
- Verify the MIT text, notices, GPLv3 and LGPLv3 texts and component licenses
  are accessible. Provide matching LGPL sources, build instructions and any
  required installation information. Test replacement with compatible shared
  libraries on signed targets. Preserve users' modification and debugging rights.
- Record the OS, versions, bundled extras, license evidence, checks run and
  remaining release work. A smoke test cannot establish license compliance.

Consult [Qt LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations),
[Qt Virtual Keyboard licensing](https://doc.qt.io/qt-6/qtvirtualkeyboard-index.html)
and [pypdfium2 distribution notes](https://pypi.org/project/pypdfium2/) alongside
the exact shipped license files.
