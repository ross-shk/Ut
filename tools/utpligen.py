#!/usr/bin/env python3
"""utpligen CLI wrapper — see tools/utpli/cli.py for the implementation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utpli.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
