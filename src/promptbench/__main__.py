"""Allow ``python -m promptbench``."""

import sys

from .cli import main

sys.exit(main())