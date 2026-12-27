import sys
from multiprocessing import freeze_support


def launch() -> None:
    freeze_support()
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "CodingWithMK.ManiPDF.Desktop"
        )
    from manipdf.gui.main import main

    main()


if __name__ == "__main__":
    launch()
