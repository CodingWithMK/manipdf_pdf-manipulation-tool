from multiprocessing import freeze_support


def launch() -> None:
    freeze_support()
    from manipdf.gui.main import main

    main()


if __name__ == "__main__":
    launch()
