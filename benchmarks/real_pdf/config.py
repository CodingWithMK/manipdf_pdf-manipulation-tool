import argparse
from pathlib import Path

SUITES = ("core", "cli", "gui")


def options(argv=None):
    p = argparse.ArgumentParser(
        description="Check one local PDF. Generated copies can contain private data."
    )
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--suite", choices=(*SUITES, "all"), default="all")
    p.add_argument("--mode", choices=("quick", "benchmark", "stress"), default="quick")
    p.add_argument(
        "--pages", help="Use only these comma-separated 1-based page numbers"
    )
    p.add_argument(
        "--cases",
        help="Comma-separated case names, including prerequisites automatically",
    )
    p.add_argument("--repeat", type=int)
    p.add_argument("--timeout", type=int, default=180, help="Seconds per operation")
    p.add_argument("--output-dir", type=Path, default=Path("benchmark-results"))
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    if a.repeat is None:
        a.repeat = {"quick": 1, "benchmark": 7, "stress": 50}[a.mode]
    if min(a.repeat, a.timeout) < 1 or (a.mode == "quick" and a.repeat != 1):
        p.error("Use positive values and one run for quick mode.")
    a.suites = SUITES if a.suite == "all" else (a.suite,)
    return a
