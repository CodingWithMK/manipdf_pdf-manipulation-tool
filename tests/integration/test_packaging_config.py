import runpy
from importlib.metadata import distribution
from pathlib import Path

import pytest

from manipdf.core.version import VERSION

ROOT = Path(__file__).resolve().parents[2]


def test_installed_launchers():
    package = distribution("manipdf")
    assert package.version == VERSION
    for name, group in [("manipdf", "console_scripts"), ("manipdf-gui", "gui_scripts")]:
        (entry,) = package.entry_points.select(name=name, group=group)
        assert callable(entry.load())


def test_missing_executable_fails_before_smoke(tmp_path):
    import sys

    folder = tmp_path / "ManiPDF"
    runtime = folder / "_internal"
    if sys.platform == "darwin":
        runtime = tmp_path / "ManiPDF.app/Contents/Frameworks"
    runtime.mkdir(parents=True)
    runner = runpy.run_path(str(ROOT / "packaging/scripts/build_bundle.py"))
    with pytest.raises(RuntimeError, match="Missing executable"):
        runner["smoke"](tmp_path)
