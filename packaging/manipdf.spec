from pathlib import Path
from importlib.util import find_spec
import sys

from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH).parent
src = root / "src"
vendor = root / "vendor"
datas = [(str(vendor), "vendor")] if vendor.is_dir() else []
datas.append((str(root / "assets/images/ManiPDF_Logo.png"), "manipdf/gui"))
binaries, hidden = [], []
for package in ("rapidocr", "onnxruntime"):
    if find_spec(package):
        data, libs, imports = collect_all(package)
        datas.extend(data)
        binaries.extend(libs)
        hidden.extend(imports)


def analyze(kind, exclude):
    return Analysis(
        [str(src / "manipdf" / kind / "entrypoint.py")],
        pathex=[str(src)], datas=list(datas), binaries=list(binaries),
        hiddenimports=list(hidden), excludes=["tkinter", "pytest", *exclude],
    )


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
