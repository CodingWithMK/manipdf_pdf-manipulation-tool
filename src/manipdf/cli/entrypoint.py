from multiprocessing import freeze_support


def launch() -> None:
    freeze_support()
    from manipdf.cli.main import app

    app()


if __name__ == "__main__":
    launch()
