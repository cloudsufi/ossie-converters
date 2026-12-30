"""Pyramid Analytics semantic model -> Apache Ossie (0.2.0.dev0) converter (POC).

Built on the official ``ossie`` Python library (package ``apache-ossie``).

Public entry points:

* :func:`pyramid_to_ossie.converter.convert` - Pyramid dict in, (OssieDocument, issues) out.
* :func:`pyramid_to_ossie.validate.validate_yaml` - library round trip + reference checks.
* ``pyramid-to-ossie`` / ``python -m pyramid_to_ossie`` - command line (see ``cli.py``).
"""

from .converter import convert
from .issues import ConversionIssue

__all__ = ["ConversionIssue", "convert"]
__version__ = "0.1.0"
