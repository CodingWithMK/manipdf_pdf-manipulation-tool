import platform
import secrets
import shutil
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from .config import options
from .inspect_pdf import inspect
from .metrics import Session
from .models import Job
from .reports import save
from .scenarios import scenarios, select_cases
from .summary import publish
from .validators import ValidationError, artifacts, validate
from .workspace import digest, estimate, prepare, workspace


def exit_status(data):
    if data["state"] != "complete":
        return 2
    if any(r["status"] == "FAIL" for r in data["results"]):
        return 1
    if any(r["status"] != "PASS" for r in data["results"]):
        return 3
    return 0


def check(job, session, original):
    start = time.perf_counter()
    stats = session.request(job)
    if "error" in stats:
        return stats, "FAIL", stats["error"], []
    files = artifacts(job)
    stats["bytes"] = sum(f.stat().st_size for f in files)
    if job.case.action == "compress":
        stats["size_ratio"] = stats["bytes"] / original.stat().st_size
    stats["adapter_wall_ms"] = round(1000 * (time.perf_counter() - start), 2)
    start = time.perf_counter()
    try:
        reason = validate(job, original, files)
    except ValidationError as exc:
        return stats, "FAIL", str(exc), []
    stats["validation_ms"] = round(1000 * (time.perf_counter() - start), 2)
    return stats, "REVIEW" if reason else "PASS", reason, files


def run_suite(a, suite, plan, info, original, folder, data):
    session = Session(suite)
    retained = {r["case"] for r in data["results"] if r["files"]}
    try:
        for i in range(0 if a.mode == "benchmark" else 1, a.repeat + 1):
            outputs = {"source": [original]}
            password = data.setdefault("password", secrets.token_hex(12))
            for case in plan:
                deps = case.depends or ("source",)
                row = dict(
                    suite=suite,
                    case=case.name,
                    iteration=i,
                    inputs=list(deps),
                    files=[],
                    status="SKIPPED",
                    reason=case.skip,
                )
                if not case.skip:
                    if not all(outputs.get(k) for k in deps):
                        row.update(
                            status="BLOCKED",
                            reason="Unavailable prerequisite: "
                            + ", ".join(k for k in deps if not outputs.get(k)),
                        )
                    else:
                        dest = folder / suite / case.name / str(i)
                        if shutil.disk_usage(folder).free < max(
                            64 * 1024**2, info.largest * 4
                        ):
                            raise OSError("Insufficient space")
                        dest.mkdir(parents=True)
                        job = Job(
                            case,
                            [p for k in deps for p in outputs[k]],
                            dest,
                            info,
                            secrets.token_hex(16)
                            if case.action == "no-match"
                            else password,
                            a.timeout,
                        )
                        try:
                            stats, status, reason, files = check(job, session, original)
                            row.update(stats, status=status, reason=reason)
                            outputs[case.name] = files
                        except Exception as exc:
                            row.update(status="FAIL", reason=type(exc).__name__)
                        finally:
                            row["files"] = [
                                p.relative_to(folder).as_posix()
                                for p in sorted(dest.rglob("*"))
                                if p.is_file()
                            ]
                data["results"].append(row)
                print(suite, i, case.name, row["status"], flush=True)
            # Dependencies never cross iterations. Keep one measured example
            # and release duplicate exports before the next sample.
            for row in data["results"][-len(plan) :] if plan else ():
                if not row["files"]:
                    continue
                if (
                    i
                    and row["status"] in ("PASS", "REVIEW")
                    and row["case"] not in retained
                ):
                    retained.add(row["case"])
                    continue
                for relative in row["files"]:
                    (folder / relative).unlink()
                row["files"] = []
    finally:
        session.close()


def main(argv=None):
    a = options(argv)
    source = a.input.expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".pdf":
        print("Select an existing local PDF file.")
        return 2
    folder = None
    scratch = None
    data = None
    try:
        before = digest(source)
        output = workspace(source, a.output_dir, a.dry_run)
        scratch = tempfile.TemporaryDirectory(dir=output)
        folder = Path(scratch.name)
        original = prepare(source, folder, a.pages)
        info = inspect(original, not a.cases or "ocr" in a.cases.split(","))
        plans = {s: select_cases(list(scenarios(info, s)), a.cases) for s in a.suites}
        size = estimate(
            info, original.stat().st_size, plans, a.repeat + int(a.mode == "benchmark")
        )
        print(
            f"{info.pages} pages. Approximate disk budget {size / 2**20:.1f} MiB."
            " Actual size may vary."
        )
        if a.dry_run:
            for suite, plan in plans.items():
                for c in plan:
                    print(suite, c.name, c.skip or "eligible")
            return 0
        print("Private PDFs and report in", output)
        revision = (
            subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=Path(__file__).resolve().parents[2],
                capture_output=True,
                text=True,
            ).stdout.strip()
            if shutil.which("git")
            else ""
        )
        data = dict(
            schema=1,
            state="incomplete",
            started=datetime.now(UTC).isoformat(),
            revision=revision,
            platform=platform.system(),
            python=platform.python_version(),
            input_sha256=before,
            pages=info.pages,
            terms=info.words,
            selection=a.pages,
            mode=a.mode,
            cases=a.cases,
            repeat=a.repeat,
            timeout=a.timeout,
            suites=a.suites,
            estimated_bytes=size,
            results=[],
        )
        if size > shutil.disk_usage(folder).free:
            print(
                "Estimated output exceeds free space. "
                "Select fewer pages with --pages or reduce repeats."
            )
            raise OSError("Disk budget")
        for suite, plan in plans.items():
            run_suite(a, suite, plan, info, original, folder, data)
        data["state"] = "complete"
    except (Exception, KeyboardInterrupt) as exc:
        print("Run interrupted or preflight failed:", type(exc).__name__)
        if data is None:
            return 2
    finally:
        try:
            if data is not None:
                if not source.is_file() or digest(source) != before:
                    data["state"] = "source changed"
                save(output, data, folder)
                publish(output, data)
        finally:
            if scratch:
                scratch.cleanup()
                if a.dry_run or not any(output.iterdir()):
                    output.rmdir()
    return exit_status(data)
