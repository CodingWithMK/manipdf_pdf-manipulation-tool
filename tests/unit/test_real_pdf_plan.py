import json
from pathlib import Path

import pytest

from benchmarks.real_pdf.config import options
from benchmarks.real_pdf.models import Profile
from benchmarks.real_pdf.reports import save
from benchmarks.real_pdf.runner import exit_status, run_suite
from benchmarks.real_pdf.scenarios import scenarios
from benchmarks.real_pdf.workspace import workspace


@pytest.mark.parametrize(
    ("mode", "n"), [("quick", 1), ("benchmark", 7), ("stress", 50)]
)
def test_defaults(mode, n):
    args = options(["--input", "local.pdf", "--mode", mode])
    assert args.repeat == n
    assert set(args.suites) == {"core", "cli", "gui"}


def test_missing_prerequisites():
    plan = {x.name: x for x in scenarios(Profile(1, (), 0, False, 100, 100), "gui")}
    for name in (
        "redact",
        "ocr",
        "images",
        "office",
        "sort",
        "delete",
        "merge",
    ):
        assert plan[name].skip
    assert not plan["encrypt"].skip


@pytest.mark.parametrize("suite", ["core", "cli", "gui"])
def test_dependency_order(suite):
    done = {"source"}
    for case in scenarios(Profile(3, ("one", "two"), 1, True, 100, 100), suite):
        assert case.name not in done
        assert set(case.depends) <= done
        done.add(case.name)
    assert {"rotation-270-redact", "wrong-password", "merge", "to-pdf"} <= done


def test_reports_exclude_warmup_and_failures(tmp_path):
    rows = [
        dict(
            iteration=i,
            status=status,
            ms=ms,
            suite="core",
            case="merge",
            reason="<error>",
            files=["file name.pdf"],
            inputs=["split"],
        )
        for i, status, ms in [
            (0, "PASS", 10),
            (1, "FAIL", 25),
            (2, "PASS", 3),
            (3, "REVIEW", 5),
        ]
    ]

    data = dict(
        mode="benchmark",
        state="complete",
        results=rows,
        pages=1,
        repeat=3,
        suites=["core"],
    )
    for row in rows:
        row["files"] = []
    save(tmp_path, data, tmp_path)
    assert exit_status(data) == 1
    report = (tmp_path / "Report.html").read_text()
    assert "4 ms" in report and "&lt;error&gt;" in report
    assert data["counts"] == {"PASS": 1, "FAIL": 1, "REVIEW": 1}


def test_failed_step_blocks_dependents_only(tmp_path, monkeypatch):
    from benchmarks.real_pdf import runner

    def fake(job, *args):
        if job.case.name == "split":
            raise TimeoutError
        return {}, "PASS", "", []

    monkeypatch.setattr(runner, "check", fake)
    profile = Profile(2, (), 0, False, 1, 1)
    args = options(["--input", "private.pdf"])
    data = {"results": []}
    plan = [
        x for x in scenarios(profile, "core") if x.name in ("split", "merge", "number")
    ]
    run_suite(args, "core", plan, profile, Path("private.pdf"), tmp_path, data)
    assert {r["case"]: r["status"] for r in data["results"]} == {
        "split": "FAIL",
        "merge": "BLOCKED",
        "number": "PASS",
    }
    assert "private.pdf" not in json.dumps(data)


def test_output_safety(tmp_path, monkeypatch):
    from benchmarks.real_pdf import workspace as module

    project = tmp_path / "project"
    monkeypatch.setattr(
        module, "__file__", str(project / "benchmarks" / "real_pdf" / "workspace.py")
    )
    source = tmp_path / "source.pdf"
    with pytest.raises(ValueError):
        workspace(source, project, False)
    base = project / "benchmark-results"
    assert workspace(source, base, False) != workspace(source, base, False)


def test_case_selection_adds_prerequisites():
    from benchmarks.real_pdf.scenarios import select_cases

    plan = list(scenarios(Profile(2, ("one", "two"), 1, False, 1, 1), "core"))
    assert [c.name for c in select_cases(plan, "decrypt,merge")] == [
        "split",
        "encrypt",
        "merge",
        "decrypt",
    ]
    with pytest.raises(ValueError):
        select_cases(plan, "unknown")


def test_timeout_retires_worker():
    from unittest.mock import Mock

    from benchmarks.real_pdf.metrics import Session

    session = Session("core")
    proc = session.proc = Mock()
    conn = session.conn = Mock()
    conn.poll.return_value = False
    with pytest.raises(TimeoutError):
        session.request(Mock(timeout=1))
    proc.kill.assert_called_once()
    conn.close.assert_called_once()
    assert session.proc is None


def test_low_space_preserves_results(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from benchmarks.real_pdf import runner

    profile = Profile(1, (), 0, False, 1, 1)
    plan = list(scenarios(profile, "cli"))[:2]
    data = {"results": []}
    args = options(["--input", "private.pdf"])
    monkeypatch.setattr(runner.shutil, "disk_usage", lambda _: SimpleNamespace(free=1))
    with pytest.raises(OSError):
        run_suite(args, "cli", plan, profile, Path("private.pdf"), tmp_path, data)
    assert data["results"][0]["status"] == "SKIPPED"
    assert not (tmp_path / "cli").exists()


def test_interrupt_preserves_partial_results(tmp_path, monkeypatch):
    from benchmarks.real_pdf import runner

    profile = Profile(1, (), 0, False, 1, 1)

    def stop(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(runner, "check", stop)
    data = {"results": [], "state": "incomplete"}
    args = options(["--input", "private.pdf"])
    with pytest.raises(KeyboardInterrupt):
        run_suite(
            args,
            "cli",
            list(scenarios(profile, "cli"))[:2],
            profile,
            Path("private.pdf"),
            tmp_path,
            data,
        )
    assert exit_status(data) == 2
    assert data["results"][0]["status"] == "SKIPPED"
