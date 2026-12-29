# ManiPDF redistribution

The [MIT license](LICENSE) covers original ManiPDF code. Other works retain their own licenses. Standalone builds include a licenses directory with upstream texts. Preserve those files when redistributing the app.

## PDF processing

- [pypdf](https://github.com/py-pdf/pypdf) uses BSD-3-Clause. AES support uses cryptography under its Apache-2.0 or BSD terms.
- [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) is available under Apache-2.0 or BSD-3-Clause. PDFium has a BSD-style license and embeds third-party code. Keep the PDFium build and dependency notices from the exact wheel.
- [ReportLab](https://www.reportlab.com/opensource/) uses a BSD license. Bitstream Vera is used under its separate license (included in licenses/reportlab/reportlab/fonts/bitstream-vera-license.txt in the bundle). Pillow also has its own license.

## Desktop runtime

ManiPDF uses unmodified Qt, PySide6 Essentials and Shiboken from The Qt Company Ltd and other contributors under LGPLv3 where available. See [LGPLv3](licenses/LGPL-3.0-only.txt) and the incorporated [GPLv3](licenses/GPL-3.0-only.txt). Qt Virtual Keyboard is excluded. No warranty is provided.

Users may modify and replace the shared libraries with compatible versions and reverse engineer for debugging those modifications. Close both programs before replacing the corresponding libraries in the installed runtime. Preserve the directory structure. The Windows shared runtime is under _internal.

Before publishing binaries, provide the exact corresponding sources, build scripts and required installation information for the distributed LGPL components using a compliant distribution method. For downloads, host matching source archives alongside each binary and clearly link them. Verify replacement works on each target including signed builds. Upstream [Qt archives](https://download.qt.io/archive/qt/) and [Qt for Python sources](https://code.qt.io/cgit/pyside/pyside-setup.git/) are references, not a source offer. Follow [Qt redistribution guidance](https://www.qt.io/development/open-source-lgpl-obligations).

## Release checks

Review the full inventory for each platform including Python, the PyInstaller bootloader exception, OS libraries, plugins, fonts, artwork, and any optional OCR, language and browser payloads. Retain all required copyright notices, license texts, attribution and source materials. A local build without vendor payloads cannot clear those payloads for redistribution.
