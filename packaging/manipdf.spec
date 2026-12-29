from pathlib import Path
from importlib.metadata import distribution
import sys

from PyInstaller.utils.hooks import collect_dynamic_libs

root = Path(SPECPATH).parent
src = root / "src"
vendor = root / "vendor"
datas = [(str(vendor), "vendor")] if vendor.is_dir() else []
datas.append((str(root / "assets/images/ManiPDF_Logo.png"), "manipdf/gui"))
datas.append((str(distribution("reportlab").locate_file("reportlab/fonts/Vera.ttf")), "reportlab/fonts"))
binaries = collect_dynamic_libs("pypdfium2_raw")
hidden = ["pypdf._crypt_providers._cryptography"]
datas.extend([(str(root / name), ".") for name in ("LICENSE","THIRD_PARTY_NOTICES.md")])
datas.append((str(root / "licenses"), "licenses"))
for name in ("pypdfium2", "pypdf", "reportlab", "Pillow", "cryptography", "PySide6-Essentials",
             "shiboken6", "typer", "pytesseract", "rich", "markdown-it-py", "mdurl", "pygments",
             "click", "cffi", "pycparser", "typing_extensions", "packaging", "shellingham", "annotated-doc", "charset-normalizer", "pyinstaller"):
    dist = distribution(name)
    for entry in dist.files or ():
        if ".." in entry.parts: continue
        if "licenses" in entry.parts or entry.name.lower().startswith(("license", "copying", "bitstream")):
            datas.append((str(dist.locate_file(entry)), str(Path("licenses",name,entry.parent))))
python_license = Path(sys.base_prefix) / "LICENSE.txt"
if python_license.exists():
    datas.append((str(python_license), "licenses/python"))


def analyze(kind, exclude):
    analysis = Analysis(
        [str(src / "manipdf" / kind / "entrypoint.py")],
        pathex=[str(src)], datas=list(datas), binaries=list(binaries),
        hiddenimports=list(hidden), excludes=["tkinter", "pytest", "PyQt5", "PyQt6", "fitz", "pymupdf", "PySide6.QtPdf", *exclude],
    )
    # Qt platform hooks collect unused input contexts and PDF image handlers.
    for files in (analysis.binaries, analysis.datas):
        files[:] = [item for item in files if not any(token in item[0].lower()
                    for token in ("virtualkeyboard", "qtvkb", "qt6pdf", "qpdf.", "qpdf/"))]
    return analysis


cli = analyze("cli", ["PySide6", "shiboken6", "manipdf.gui"])
gui = analyze("gui", ["PySide6.Qt" + mod for mod in (
    "3DCore", "3DRender", "3DExtras", "WebEngineQuick", "WebEngineCore", "WebEngineWidgets", "Qml", "Quick", "Multimedia",
    "Sql", "Test", "Bluetooth", "Sensors", "Positioning", "SerialPort",
)])
MERGE((cli, "manipdf", "manipdf"), (gui, "manipdf-gui", "manipdf-gui"))
icon = str(root / "build" / ("manipdf.icns" if sys.platform == "darwin" else "manipdf.ico"))
# COLLECT supplies shared files directly. Passing MERGE dependency references
# to EXE would trigger temporary extraction in the windowed bootloader.
desktop = EXE(PYZ(gui.pure), gui.scripts, exclude_binaries=True,
              name="manipdf-gui", console=False, icon=icon, upx=False)
terminal = EXE(PYZ(cli.pure), cli.scripts, exclude_binaries=True,
               name="manipdf", console=True, icon=icon, upx=False)
coll = COLLECT(desktop, terminal, cli.binaries, gui.binaries, cli.datas, gui.datas,
               name="ManiPDF", upx=False)
if sys.platform == "darwin":
    from runpy import run_path

    version = run_path(str(src / "manipdf/core/version.py"))["VERSION"]
    app = BUNDLE(coll, name="ManiPDF.app", icon=icon, version=version,
                 bundle_identifier="org.manipdf.desktop",
                 info_plist={"CFBundleExecutable": "manipdf-gui",
                             "CFBundleName": "ManiPDF",
                             "CFBundleDisplayName": "ManiPDF",
                             "CFBundleDocumentTypes": [{"CFBundleTypeExtensions": ["pdf"],
                                                        "CFBundleTypeRole": "Viewer"}]})
