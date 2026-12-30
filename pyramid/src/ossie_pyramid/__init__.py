# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.

"""Pyramid Analytics semantic model -> Apache Ossie (0.2.0.dev0) converter (POC).

Built on the official ``ossie`` Python library (package ``apache-ossie``).

Public entry points:

* :func:`ossie_pyramid.pyramid_to_ossie.convert` - Pyramid dict in, (OssieDocument, issues) out.
* :func:`ossie_pyramid.validate.validate_yaml` - library round trip + reference checks.
* ``ossie-pyramid`` / ``python -m ossie_pyramid`` - command line (see ``cli.py``).
"""

from .pyramid_to_ossie import convert
from .issues import ConversionIssue

__all__ = ["ConversionIssue", "convert"]
__version__ = "0.1.0"
