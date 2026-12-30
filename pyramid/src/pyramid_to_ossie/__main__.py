"""Allows ``python -m pyramid_to_ossie ...``."""

import sys

from .cli import main

sys.exit(main())
