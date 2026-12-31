"""Run ManiPDF on one user-selected PDF. See benchmarks/README.md."""

import os
import sys
from pathlib import Path

if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["PYTHONUTF8"] = "1"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from real_pdf.runner import main

    raise SystemExit(main())
