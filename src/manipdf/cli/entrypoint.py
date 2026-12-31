import sys
from multiprocessing import freeze_support


def launch() -> None:
    freeze_support()
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if stream is not None and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
    from manipdf.cli.main import app

    app(prog_name="manipdf")


if __name__ == "__main__":
    launch()
