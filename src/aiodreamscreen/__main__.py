"""Allow ``python -m aiodreamscreen``."""

import sys

from .cli import main

sys.exit(main())
