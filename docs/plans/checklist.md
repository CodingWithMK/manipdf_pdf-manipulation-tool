Release Checklist
=================

Pre-release
-----------
- [ ] Confirm version number in pyproject.toml and src/manipdf/core/version.py
- [ ] Update docs/CHANGELOG.md with release notes for the new tag
- [x] Add MIT license for original code
- [ ] Confirm contributor and artwork rights before release.
- [ ] Publish matching LGPL source archives and test library replacement on each target.
- [x] Generate platform icons from `assets/images/ManiPDF_Logo.png` during the build.
- [x] Register the desktop and console launchers in `pyproject.toml`.
- [x] Document optional dependencies and platform readiness in the README.
- [ ] Run tests locally and in CI (pytest)
- [ ] Build locally on Windows and macOS (if possible) to iterate on PyInstaller .spec

CI & Build
----------
- [x] Define source and frozen Windows checks in `.github/workflows/ci.yml`.
- [ ] Verify the hosted CI result before tagging.
- [ ] Automate release artifact publication separately.
- [ ] Add `build/installer.nsi` NSIS script or generator script
- [ ] Make sure `assets/` files are checked into repo
- [x] Include the logo in the wheel, shared bundle, and both Windows executables.
- [ ] Run the strict vendor build and test OCR on a clean machine.
- [ ] Review dependency licenses, notices and source distribution obligations.
- [ ] For macOS universal, either ensure universal build or arrange for two-arch builds and lipo

Release
-------
- [ ] Tag the commit: `git tag -a vX.Y.Z -m "Release vX.Y.Z"`
- [ ] Push the tag: `git push origin vX.Y.Z`
- [ ] Monitor GitHub Actions to confirm all jobs succeed
- [ ] After the release is created, download artifacts and smoke-test on clean machines

Post-release
------------
- [ ] Update README with release download links
- [ ] Publish release notes to social channels if desired
- [ ] Collect user feedback and fix issues in follow-up patch releases

Notes
-----
This checklist assumes unsigned installers. If you later obtain signing certificates, add signing steps to the CI build jobs and re-run the release process with signed artifacts.
