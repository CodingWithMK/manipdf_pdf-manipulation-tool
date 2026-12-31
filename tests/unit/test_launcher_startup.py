import runpy
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from manipdf.cli import entrypoint as cli
from manipdf.gui import entrypoint as gui


@pytest.mark.parametrize("args", [[], ["--gui"], ["--gui", "--smoke-test"]])
def test_desktop_dispatch(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["main.py", *args])
    with (
        patch.object(gui, "launch") as desktop,
        patch.object(cli, "launch") as terminal,
    ):
        runpy.run_path(
            str(Path(__file__).resolve().parents[2] / "main.py"), run_name="__main__"
        )
        desktop.assert_called_once_with()
        terminal.assert_not_called()
        assert "--gui" not in sys.argv


def test_windows_streams(monkeypatch):
    with patch("manipdf.cli.main.app") as app:
        stream = Mock()
        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setattr(sys, "stdout", stream)
        monkeypatch.setattr(sys, "stderr", None)
        cli.launch()
        stream.reconfigure.assert_called_once_with(encoding="utf-8", errors="replace")
        app.assert_called_once_with(prog_name="manipdf")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows taskbar API")
def test_taskbar_identity():
    with patch(
        "ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID"
    ) as set_id:
        with patch("manipdf.gui.main.main") as desktop:
            gui.launch()
        set_id.assert_called_once_with("CodingWithMK.ManiPDF.Desktop")
        desktop.assert_called_once_with()
