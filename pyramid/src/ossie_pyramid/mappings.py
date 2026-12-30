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

"""Static lookup tables and identifier helpers shared by the converter.

Kept separate from ``pyramid_to_ossie.py`` so the mapping rules can be reviewed and
extended without reading the conversion flow.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Ossie spec constants
# ---------------------------------------------------------------------------

# Vendor token for `custom_extensions` (spec 0.2.0.dev0). `vendor_name` is free-form
# (extensions/vendors.md); Pyramid is not in the registry yet, so we use an
# upper-case token in the registry's style.
VENDOR_PYRAMID = "PYRAMID"

# Max identifier length recommended by the Ossie expression language spec.
MAX_IDENTIFIER_LENGTH = 128

# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

# Pyramid dataType (compared case-insensitively) -> value of ossie.OssieDataType.
# The Ossie enum is: String, Integer, Decimal, Float, Boolean, Date, Time,
# DateTime, DateTimeTz, Opaque.
DATATYPE_MAP = {
    "string": "String",
    "text": "String",
    "char": "String",
    "varchar": "String",
    "integer": "Integer",
    "int": "Integer",
    "long": "Integer",
    "bigint": "Integer",
    "smallint": "Integer",
    "decimal": "Decimal",
    "numeric": "Decimal",
    "money": "Decimal",
    "float": "Float",
    "double": "Float",
    "real": "Float",
    "boolean": "Boolean",
    "bool": "Boolean",
    "bit": "Boolean",
    "date": "Date",
    "time": "Time",
    "datetime": "DateTime",
    "timestamp": "DateTime",
    "datetimeoffset": "DateTimeTz",
    "timestamptz": "DateTimeTz",
}

# ---------------------------------------------------------------------------
# Aggregations
# ---------------------------------------------------------------------------

# Pyramid aggregationType -> (SQL aggregate function, uses DISTINCT).
# Standard ANSI SQL aggregate functions (written in the ANSI_SQL dialect).
AGGREGATION_MAP = {
    "sum": ("SUM", False),
    "count": ("COUNT", False),
    "distinctcount": ("COUNT", True),
    "average": ("AVG", False),
    "avg": ("AVG", False),
    "min": ("MIN", False),
    "max": ("MAX", False),
}

# ---------------------------------------------------------------------------
# Identifiers
# ---------------------------------------------------------------------------

_NON_IDENT = re.compile(r"[^0-9a-zA-Z]+")


def to_identifier(display_name: str) -> str:
    """Turn a Pyramid caption such as ``"Resolution Time (hours)"`` into a
    portable Ossie identifier such as ``resolution_time_hours``.

    Ossie identifiers follow ANSI SQL rules and SHOULD be regular (unquoted)
    identifiers for portability (expression_language.md, "Namespacing and
    Identifier Resolution"). Pyramid captions contain spaces, brackets and
    ``%`` so they must be normalised; the original caption is kept as an
    ``ai_context`` synonym and in the PYRAMID extension, so nothing is lost.
    """
    name = display_name.replace("%", " pct ").replace("#", " num ").replace("&", " and ")
    name = _NON_IDENT.sub("_", name).strip("_").lower()
    if not name:
        name = "unnamed"
    if name[0].isdigit():
        # Regular SQL identifiers cannot start with a digit.
        name = f"_{name}"
    return name[:MAX_IDENTIFIER_LENGTH]

