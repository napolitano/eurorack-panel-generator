"""Run eurorack-panelgen directly from a source checkout, without installation."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from eurorack_panelgen.cli import main

if __name__ == "__main__":
    main()
