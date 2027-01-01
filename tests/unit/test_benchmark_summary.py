import json
import subprocess
import sys
from copy import deepcopy

import pytest

from benchmarks.real_pdf.summary import display, publish


def test_saved_summary_and_comparison(tmp_path, capsys):
    rows = [
        dict(
            suite="cli",
            case="rotate",
            iteration=i,
            status=status,
            ms=ms,
            files=["private.pdf"],
        )
        for i, status, ms in [(0, "PASS", 999), (1, "PASS", 10), (2, "REVIEW", 30)]
    ]
    rows.append(dict(suite="core", case="rotate", iteration=1, status="FAIL"))
    data = dict(
        results=rows,
        password="secret",
        terms=["sensitive"],
        state="complete",
        started="today",
        revision="abcd",
        platform="Windows",
        python="3.12",
        input_sha256="hash",
        pages=2,
        selection="1,2",
        repeat=2,
        mode="benchmark",
        timeout=180,
        counts={"PASS": 1, "REVIEW": 1, "FAIL": 1},
    )
    publish(tmp_path, data)
    raw = (tmp_path / "Summary.json").read_text()
    assert all(value not in raw for value in ("private.pdf", "secret", "sensitive"))
    current = json.loads(raw)
    assert current["operations"]["cli/rotate"] == {"status": "REVIEW", "median_ms": 20}
    assert current["operations"]["core/rotate"]["median_ms"] is None
    old = deepcopy(current)
    old["operations"]["cli/rotate"]["median_ms"] = 40
    display(current, old)
    assert "-50.0%" in capsys.readouterr().out
    baseline = tmp_path / "earlier run.json"
    baseline.write_text(json.dumps(old), encoding="utf8")
    report = subprocess.run(
        [sys.executable, "benchmarks/report.py", tmp_path, "--baseline", baseline],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "cli/rotate" in report.stdout and "-50.0%" in report.stdout
    for key in ("input_sha256", "selection", "mode", "repeat", "state"):
        with pytest.raises(ValueError):
            display(current, {**old, key: "different"})
    with pytest.raises(ValueError, match="suites"):
        display(current, {**old, "operations": {}})
