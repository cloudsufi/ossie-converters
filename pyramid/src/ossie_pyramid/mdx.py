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

"""Translate Pyramid calculated measures (MDX-like) into ANSI SQL.

Pyramid calculated measures work on cube coordinates (``[Measures].[X]``,
``.CurrentMember``, ``YTD(...)``, tuples); Ossie metrics are SQL aggregations
over dataset fields. This POC supports one pattern:

    **Arithmetic over measures**, e.g.
    ``1 - [Measures].[SLA Breaches] / [Measures].[Incident Count]``
    -> ``1 - (SUM(incident_analysis.sla_breached)) / (COUNT(incident_analysis.incident_number))``

Each measure reference is replaced by the referenced measure's SQL in
parentheses; numbers, operators and spacing are kept as written. Anything else
(YTD, tuples, member references, other MDX functions) returns ``None`` and the
converter keeps the measure as an "unmapped measure" in the model's
custom_extensions instead of guessing.
"""

from __future__ import annotations

import re
from typing import Callable

# A measure reference such as [Measures].[SLA Compliance %]
_MEASURE_REF = re.compile(r"\[Measures\]\.\[((?:[^\]]|\]\])*)\]", re.IGNORECASE)

# What may remain once measure references are removed, for the expression to
# count as plain arithmetic: numbers, + - * /, parentheses and spaces.
_ARITHMETIC_ONLY = re.compile(r"^[\s0-9.+\-*/()]*$")


def translate(mdx: str, measure_sql: Callable[[str], str | None]) -> str | None:
    """Return ANSI SQL for ``mdx``, or None when it is not plain arithmetic.

    ``measure_sql`` maps a measure unique name (``[Measures].[X]``) to its SQL,
    or returns None for an unknown measure.
    """
    if not _MEASURE_REF.search(mdx) or not _ARITHMETIC_ONLY.match(_MEASURE_REF.sub("", mdx)):
        return None

    unknown = False

    def _replace(match: re.Match) -> str:
        nonlocal unknown
        sql = measure_sql(f"[Measures].[{match.group(1)}]")
        if sql is None:
            unknown = True
            return ""
        return f"({sql})"

    sql = _MEASURE_REF.sub(_replace, mdx).strip()
    return None if unknown else sql
