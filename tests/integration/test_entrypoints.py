import subprocess
import sys
from pathlib import Path

from manipdf.core.version import VERSION


def test_cli_version_without_qt(tmp_path: Path) -> None:
    code = (
        "import sys; from manipdf.cli.entrypoint import launch; "
        "sys.argv = ['manipdf', '--version']; "
        "import atexit; atexit.register(lambda: print('PySide6' in sys.modules)); "
        "launch()"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    assert result.stdout.splitlines() == [VERSION, "False"]


def test_root_cli_dispatch(tmp_path: Path) -> None:
    launcher = Path(__file__).resolve().parents[2] / "main.py"
    subprocess.run(
        [sys.executable, str(launcher), "blank", "-o", "blank.pdf"],
        cwd=tmp_path,
        check=True,
        timeout=30,
    )
    assert (tmp_path / "blank.pdf").read_bytes().startswith(b"%PDF-")


def test_strict_build_rejects_system_fallback(monkeypatch, capsys) -> None:
    import runpy
    from unittest.mock import patch

    import pytest

    from manipdf.core.runtime import DependencyInfo

    runner = Path(__file__).resolve().parents[2] / "packaging/scripts/build_bundle.py"
    build = runpy.run_path(str(runner))
    monkeypatch.setattr(sys, "argv", ["build_bundle.py", "--require-vendor"])
    status = {
        key: DependencyInfo(key, True, Path("system"), "system")
        for key in ("tesseract", "tessdata", "playwright")
    }
    with patch("manipdf.core.runtime.get_dependency_status", return_value=status):
        with patch("subprocess.run") as run, pytest.raises(SystemExit) as error:
            build["main"]()
        run.assert_not_called()
    assert error.value.code == 2
    assert "Missing vendor payloads: tesseract" in capsys.readouterr().err
