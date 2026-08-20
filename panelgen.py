"""Run eurorack-panelgen directly from a source checkout, without installation."""
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parent
SOURCE_ROOT = REPOSITORY_ROOT / "src"
sys.path.insert(0, str(SOURCE_ROOT))

from eurorack_panelgen.cli import main

if __name__ == "__main__":
    main()
