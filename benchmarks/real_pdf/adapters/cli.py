import json
import subprocess
import sys
from pathlib import Path

# Pass document text in a private pipe.
BOOT = """
import json,sys,time,os
sys.path.insert(0,os.path.join(os.getcwd(),"benchmarks"))
sys.path.insert(0,os.path.join(os.getcwd(),"src"))
sys.argv=["manipdf", *json.load(sys.stdin)]
from manipdf.cli.entrypoint import launch
try:
    launch()
finally:
    cpu=time.process_time()*1000
    from real_pdf.metrics import memory
    print("BENCHMARK_METRICS",json.dumps(dict(cpu_ms=cpu,**memory())),file=sys.stderr)
"""


def execute(job):
    op = job.case.action
    command = {
        "wrong-password": "decrypt",
        "images": "from-pdf",
        "separate": "extract",
        "no-match": "redact",
    }.get(op, op)
    args = [command] if op == "blank" else [command, *map(str, job.inputs)]
    if op in ("split", "images", "from-pdf", "separate"):
        args += ["--output-dir", str(job.folder)]
    else:
        args += ["-o", str(job.output)]
    if op in ("encrypt", "decrypt", "wrong-password"):
        args += ["--password", job.secret]
    if op in ("redact", "no-match"):
        args += ["--text", job.term if op == "redact" else job.password]
    if op == "watermark":
        args += ["--text", "BenchMarker"]
    if op == "edit-text":
        args += ["--search", job.term, "--replace", "BenchMarker"]
    if op == "images":
        args += ["--extract"]
    if op == "rotate":
        args += ["--pages", f"0:{job.case.angle}"]
    if op == "delete":
        args += ["--pages", "1"]
    if op == "sort":
        args += ["--order", ",".join(map(str, range(job.profile.pages, 0, -1)))]
    if op in ("extract", "separate"):
        args += ["--pages", ",".join(str(i + 1) for i in job.indices)]
    if op == "separate":
        args += ["--extract-as-separate"]
    proc = subprocess.run(
        [sys.executable, "-c", BOOT],
        cwd=Path(__file__).resolve().parents[3],
        input=json.dumps(args).encode(),
        capture_output=True,
        timeout=job.timeout,
    )
    if job.expected_error:
        message = b"No matches" if op == "no-match" else b"Incorrect password"
        if proc.returncode != 1 or message not in proc.stdout + proc.stderr:
            raise RuntimeError("unexpected error")
    elif proc.returncode:
        raise RuntimeError("CLI failure")
    metrics = {}
    for line in proc.stderr.splitlines():
        if line.startswith(b"BENCHMARK_METRICS "):
            metrics = json.loads(line.split(b" ", 1)[1])
    return {"exit_code": proc.returncode, **metrics}
