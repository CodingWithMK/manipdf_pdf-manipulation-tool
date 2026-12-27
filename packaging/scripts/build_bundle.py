"""Build the shared ManiPDF directory and exercise it outside the source tree."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]


def make_icon() -> None:
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    filename = "manipdf.icns" if sys.platform == "darwin" else "manipdf.ico"
    with Image.open(ROOT / "assets/images/ManiPDF_Logo.png") as image:
        image.save(build / filename)


def smoke(dist: Path) -> None:
    mac = sys.platform == "darwin"
    folder = dist / ("ManiPDF.app/Contents/MacOS" if mac else "ManiPDF")
    runtime = folder.parent / "Frameworks" if mac else folder / "_internal"
    if not runtime.is_dir():
        raise RuntimeError(f"Missing shared runtime at {runtime}")
    suffix = ".exe" if os.name == "nt" else ""
    cli = folder / ("manipdf" + suffix)
    gui = folder / ("manipdf-gui" + suffix)
    for executable in (cli, gui):
        if not executable.is_file():
            raise RuntimeError(f"Missing executable at {executable}")
    if not mac and list(folder.rglob("_internal")) != [runtime]:
        raise RuntimeError("Expected one shared _internal directory")
    with TemporaryDirectory() as tmp:
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONUTF8="1")
        env.pop("PYTHONPATH", None)
        for args in (
            [cli, "--help"],
            [cli, "--version"],
            [cli, "blank", "-o", "test.pdf"],
            [gui, "--smoke-test"],
        ):
            result = subprocess.run(
                args, cwd=tmp, env=env, timeout=60, check=True, stdout=subprocess.PIPE
            )
            if args[1] == "--help" and b"blank" not in result.stdout:
                raise RuntimeError("CLI help missing commands")
            if args[1] == "--version":
                from manipdf.core.version import VERSION

                if result.stdout.strip() != VERSION.encode():
                    raise RuntimeError("Frozen CLI version differs from source")
        if not (Path(tmp) / "test.pdf").read_bytes().startswith(b"%PDF-"):
            raise RuntimeError("Invalid frozen CLI output")
        bad = subprocess.run(
            [cli, "invalid-command"], cwd=tmp, env=env, capture_output=True, timeout=30
        )
        if not bad.returncode or not bad.stderr:
            raise RuntimeError("CLI must report errors on stderr")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean", action="store_true")
    parser.add_argument("--skip-smoke-test", action="store_true")
    parser.add_argument("--require-vendor", action="store_true")
    args = parser.parse_args()
    if args.require_vendor:
        from manipdf.core.runtime import get_dependency_status

        status = get_dependency_status()
        missing = [
            key
            for key in ("tesseract", "tessdata", "playwright")
            if status[key].source != "bundled"
        ]
        if missing:
            parser.error("Missing vendor payloads: " + ", ".join(missing))
    elif not any(p.is_file() for p in (ROOT / "vendor").rglob("*")):
        print("Warning: building without vendor payloads", file=sys.stderr)
    make_icon()
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm"]
    if args.clean:
        cmd.append("--clean")
    subprocess.run([*cmd, "packaging/manipdf.spec"], cwd=ROOT, check=True)
    if not args.skip_smoke_test:
        smoke(ROOT / "dist")


if __name__ == "__main__":
    main()
