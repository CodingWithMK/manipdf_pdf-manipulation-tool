import sys


def main() -> None:
    if len(sys.argv) == 1:
        from manipdf.gui.entrypoint import launch
    else:
        from manipdf.cli.entrypoint import launch
    launch()


if __name__ == "__main__":
    main()
