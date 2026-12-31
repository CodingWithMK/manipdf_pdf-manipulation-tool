macOS DMG Packaging Plan (Universal)
===================================

Goal
----
Create a universal macOS DMG that contains ManiPDF.app. The DMG will be unsigned and not notarized for the initial release. The DMG should be user-friendly (drag to Applications) and include a versioned filename: `ManiPDF-<version>-macos-universal.dmg`.

Strategy
--------
1. Build a universal Python environment on the macOS runner. There are two approaches:
   - Build two onedir outputs (x86_64 and arm64) on their respective runners, then use `lipo` to combine native binaries into a universal binary inside the .app. This is the most robust universal approach.
   - Alternatively, some GitHub runners provide universal-compatible Python; test whether a single build produces universal binaries. If not, use the two-build method.

2. Use PyInstaller `--onedir` to collect runtime files into a single folder structure. The shared spec creates `dist/ManiPDF.app` with both executables and an icon derived from `assets/images/ManiPDF_Logo.png`.

3. Create a DMG using `hdiutil` with a custom volume name and a symlink to `/Applications` to allow users to drag the .app into Applications.

Detailed steps
--------------
1. On macOS, run `uv sync --locked` and `uv run packaging/scripts/build_bundle.py`. The runner creates `build/manipdf.icns` and the spec sets the bundle metadata.
2. Verify both `dist/ManiPDF.app/Contents/MacOS/manipdf-gui` and `dist/ManiPDF.app/Contents/MacOS/manipdf`. Preserve the generated Frameworks and Resources structure.
3. Stage the app alongside a link to Applications and use `hdiutil` to create the DMG. Label the architecture accurately. Build separate images unless both executables and every native library support both architectures.

Testing
-------
- Test the DMG on both Intel and Apple Silicon Macs if possible.
- Without signing/notarization, macOS Gatekeeper will show warnings. Document these warnings in the release notes.

Pitfalls
--------
- PyInstaller and Qt plugins are often the main cause of runtime crashes. Verify the app loads and shows UI in both architectures.
- If your app uses system path lookups for Tesseract/LibreOffice, ensure the app can find them when running from a .app bundle; document how to install them.
