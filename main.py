from __future__ import annotations

import sys


__version__ = "0.1.0"


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] != "app":
        from language_helper.cli import main as cli_main

        cli_main()
        return

    try:
        from language_helper.kivy_app import run
    except ModuleNotFoundError:
        from language_helper.cli import main as cli_main

        cli_main()
        return

    if len(sys.argv) > 1 and sys.argv[1] == "app":
        sys.argv.pop(1)
    run()


if __name__ == "__main__":
    main()
