"""Read a saved benchmark without opening the source PDF."""

import argparse
import json
from pathlib import Path

from real_pdf.summary import display


def read(path):
    if path.is_dir():
        path = path / "Summary.json"
    return json.loads(path.read_text(encoding="utf8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Run folder or Summary.json")
    parser.add_argument(
        "--baseline", type=Path, help="Earlier run folder or Summary.json"
    )
    args = parser.parse_args()
    try:
        display(read(args.run), read(args.baseline) if args.baseline else None)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(f"Cannot display benchmark summary ({exc})")
