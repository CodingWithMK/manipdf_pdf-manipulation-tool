from unittest.mock import patch

from benchmarks.real_pdf.adapters import cli
from benchmarks.real_pdf.models import Case, Job, Profile


def test_cli_keeps_terms_out_of_process_args(tmp_path):
    profile = Profile(2, ("confidential",), 0, False, 2, 1)
    job = Job(
        Case("redact", "redact"),
        [tmp_path / "private.pdf"],
        tmp_path,
        profile,
        "password",
        5,
    )
    with patch.object(cli.subprocess, "run") as run:
        run.return_value.returncode = 0
        run.return_value.stderr = b""
        cli.execute(job)
    assert "confidential" not in str(run.call_args.args)
    assert b"confidential" in run.call_args.kwargs["input"]


def test_gui_case_controls(qapp):
    from benchmarks.real_pdf.adapters.gui import TABS, MainWindow, QPushButton, select
    from benchmarks.real_pdf.scenarios import scenarios

    win = MainWindow()
    try:
        for case in scenarios(Profile(2, ("one", "two"), 2, True, 1, 1), "gui"):
            if not case.skip:
                _, tab = select(win, TABS.get(case.action, case.action.capitalize()))
                assert tab.findChild(QPushButton, "PrimaryButton") is not None
    finally:
        win.close()
