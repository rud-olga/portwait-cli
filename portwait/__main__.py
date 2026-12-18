"""Allow ``python -m portwait``."""

import sys

from portwait.cli import main

if __name__ == "__main__":
    sys.exit(main())
