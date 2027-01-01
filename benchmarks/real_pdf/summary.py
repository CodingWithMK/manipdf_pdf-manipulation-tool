"""Share only timing and workload metadata with the terminal report."""

import json
from collections import defaultdict
from statistics import median


def summarize(data):
    summary = {
        key: data[key]
        for key in (
            "state",
            "started",
            "revision",
            "platform",
            "python",
            "input_sha256",
            "pages",
            "selection",
            "mode",
            "repeat",
            "timeout",
            "counts",
        )
    }
    groups = defaultdict(list)
    for row in data["results"]:
        if row["iteration"]:
            groups[f"{row['suite']}/{row['case']}"].append(row)
    summary["operations"] = {}
    for key, rows in groups.items():
        statuses = {r["status"] for r in rows}
        times = [r["ms"] for r in rows if r["status"] in ("PASS", "REVIEW")]
        summary["operations"][key] = {
            "status": next(
                s
                for s in ("FAIL", "BLOCKED", "SKIPPED", "REVIEW", "PASS")
                if s in statuses
            ),
            "median_ms": median(times) if len(times) == data["repeat"] else None,
        }
    return summary


def display(current, baseline=None):
    if baseline is not None:
        if current["state"] != "complete" or baseline["state"] != "complete":
            raise ValueError("Cannot compare incomplete runs")
        for key in (
            "input_sha256",
            "selection",
            "pages",
            "mode",
            "repeat",
            "timeout",
            "platform",
            "python",
        ):
            if current[key] != baseline[key]:
                raise ValueError(f"Incompatible runs differ in {key}")
        if current["operations"].keys() != baseline["operations"].keys():
            raise ValueError("Choose runs with the same suites and cases")

    def label(run):
        return (
            f"{run['started']}  {(run['revision'] or 'unknown')[:10]}  {run['counts']}"
        )

    def timing(ms):
        return "-" if ms is None else f"{ms:.2f}"

    if baseline is not None:
        print("Baseline", label(baseline))
    print("Run     ", label(current))
    print(
        current["state"],
        current["mode"],
        current["pages"],
        "pages,",
        current["repeat"],
        "measured rounds, median milliseconds",
    )
    header = f"{'Layer/case':<30} {'Status':<8} {'Time':>12}"
    if baseline is not None:
        header += f"  {'Prior':<8} {'Prior time':>12} {'Change':>9}"
    print(header)
    for name, row in current["operations"].items():
        ms = row["median_ms"]
        line = f"{name:<30} {row['status']:<8} {timing(ms):>12}"
        if baseline is not None:
            old = baseline["operations"][name]
            prior = old["median_ms"]
            delta = f"{ms / prior - 1:+.1%}" if prior and ms is not None else "-"
            line += f"  {old['status']:<8} {timing(prior):>12} {delta:>9}"
        print(line)


def publish(folder, data):
    summary = summarize(data)
    path = folder / "Summary.json"
    path.write_text(json.dumps(summary, indent=2), encoding="utf8")
    display(summary)
    print("Saved", path)
