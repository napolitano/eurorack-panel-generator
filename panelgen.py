"""Run eurorack-panelgen directly from a source checkout, without installation."""

import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parent
SOURCE_ROOT = REPOSITORY_ROOT / "src"


def main() -> None:
    """Load the package from ``src`` and execute the command-line interface."""

    sys.path.insert(0, str(SOURCE_ROOT))
    from eurorack_panelgen.cli import main as cli_main

    cli_main()


if __name__ == "__main__":
    main()
