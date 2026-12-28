# MIT distribution migration

The target is MIT for original ManiPDF sources, with Qt dynamically linked under its LGPL option. Keep the GUI and console program together.

1. Replace PyMuPDF in core and fixtures. Use pypdf for editing and encryption, PDFium for page rendering and search, and ReportLab for overlays.
2. Exclude the Qt virtual keyboard plugin and its native library. Check the final bundle as well as source imports.
3. Verify page ordering, redaction, extracted text, image conversion, previews and installed launchers in the existing test suite and the Windows build.
4. Include notices and identify remaining third-party distribution obligations before publication.
