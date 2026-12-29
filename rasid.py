#!/usr/bin/env python3
"""Rasid launcher: works from a checkout and from /usr/bin after packaging."""

import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
CANDIDATES = (HERE, os.path.join(HERE, "..", "share", "rasid"), "/usr/share/rasid", "/usr/local/share/rasid")

for folder in CANDIDATES:
    if os.path.isdir(os.path.join(folder, "rasid")):
        sys.path.insert(0, os.path.abspath(folder))
        break

from rasid.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
