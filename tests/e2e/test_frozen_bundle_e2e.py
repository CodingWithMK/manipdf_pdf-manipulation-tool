import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
APP = DIST / ("ManiPDF.app" if sys.platform == "darwin" else "ManiPDF")


@pytest.mark.skipif(not APP.exists(), reason="Build the native bundle first")
def test_native_bundle() -> None:
    runner = runpy.run_path(str(ROOT / "packaging/scripts/build_bundle.py"))
    runner["smoke"](DIST)
