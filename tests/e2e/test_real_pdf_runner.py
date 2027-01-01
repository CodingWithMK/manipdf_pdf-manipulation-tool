import os
import subprocess
import sys
from pathlib import Path

import pytest


def test_missing_input(tmp_path):
    run = subprocess.run(
        [
            sys.executable,
            "benchmarks/run.py",
            "--input",
            str(tmp_path / "missing.pdf"),
            "--dry-run",
        ],
        capture_output=True,
    )
    assert run.returncode == 2
    assert b"existing local PDF" in run.stdout


@pytest.mark.skipif(
    not os.getenv("MANIPDF_TEST_PDF"), reason="Supply a local real document explicitly"
)
def test_selected_document():

    from benchmarks.real_pdf.workspace import digest

    path = Path(os.environ["MANIPDF_TEST_PDF"]).resolve()
    before = digest(path)
    parent = Path("benchmark-results") / "acceptance"
    parent.mkdir(exist_ok=True, parents=True)
    previous = set(parent.iterdir())
    run = subprocess.run(
        [
            sys.executable,
            "benchmarks/run.py",
            "--input",
            str(path),
            "--output-dir",
            str(parent),
        ],
        stdin=subprocess.DEVNULL,
    )
    assert digest(path) == before
    (output,) = set(parent.iterdir()) - previous
    assert run.returncode in (0, 3)
    report = (output / "Report.html").read_text(encoding="utf8")
    assert all(s in report for s in ("CORE", "CLI", "GUI", "data:image/jpeg;base64,"))
    assert (output / "Watermark.pdf").is_file()
    assert (output / "Summary.json").is_file()
    assert all(
        p.is_file()
        and (p.name in ("Report.html", "Summary.json") or p.suffix == ".pdf")
        for p in output.iterdir()
    )
