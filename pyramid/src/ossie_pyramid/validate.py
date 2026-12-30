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

"""Validate a generated Ossie document with the ``ossie`` library.

1. **Library round trip.** The YAML text is parsed back with
   ``OssieDocument.from_ossie_yaml()``, which rejects anything the 0.2.0.dev0
   schema forbids (wrong version, nulls, unknown keys, wrong types, duplicate
   keys ...). Passing proves the file loads in any tool built on the library.
2. **Cross-reference checks** that the Pydantic models cannot do on their own
   (they validate each object in isolation): unique names, keys and
   relationship columns naming declared fields, metric references to
   ``dataset.field``, and custom extension data being valid JSON.
"""

from __future__ import annotations

import json
import re

from ossie import OssieDocument


def validate_yaml(text: str) -> list[str]:
    """Validate Ossie YAML text. Returns error strings (empty list == valid)."""
    try:
        doc = OssieDocument.from_ossie_yaml(text)
    except ValueError as exc:  # pydantic.ValidationError is a ValueError
        return [f"ossie library: {exc}"]
    return reference_errors(doc)


def reference_errors(doc: OssieDocument) -> list[str]:
    errors: list[str] = []
    names = [d.name.lower() for d in doc.datasets]
    if len(set(names)) != len(names):
        errors.append("duplicate dataset names")

    fields_of: dict[str, set[str]] = {}
    for ds in doc.datasets:
        fields = [f.name.lower() for f in ds.fields or []]
        if len(set(fields)) != len(fields):
            errors.append(f"dataset '{ds.name}': field names are not unique")
        fields_of[ds.name.lower()] = set(fields)
        for key in [ds.primary_key or []] + list(ds.unique_keys or []):
            errors += [f"dataset '{ds.name}': key '{c}' is not a declared field"
                       for c in key if c.lower() not in fields_of[ds.name.lower()]]

    for rel in doc.relationships or []:
        frm, to = rel.from_dataset.lower(), rel.to.lower()
        if frm not in fields_of or to not in fields_of:
            errors.append(f"relationship '{rel.name}': unknown dataset")
            continue
        if len(rel.from_columns) != len(rel.to_columns):
            errors.append(f"relationship '{rel.name}': from_columns/to_columns length mismatch")
        errors += [f"relationship '{rel.name}': '{c}' is not a field of '{rel.from_dataset}'"
                   for c in rel.from_columns if c.lower() not in fields_of[frm]]
        errors += [f"relationship '{rel.name}': '{c}' is not a field of '{rel.to}'"
                   for c in rel.to_columns if c.lower() not in fields_of[to]]

    metric_names = [m.name.lower() for m in doc.metrics or []]
    if len(set(metric_names)) != len(metric_names):
        errors.append("metric names are not unique")
    for metric in doc.metrics or []:
        for d in metric.expression.dialects or []:
            text = re.sub(r"'(?:[^']|'')*'", "''", d.expression)  # ignore string literals
            for ds, name in re.findall(r"\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b", text):
                if name.lower() not in fields_of.get(ds.lower(), set()):
                    errors.append(f"metric '{metric.name}': '{ds}.{name}' is not a declared field")

    # custom_extensions data is an opaque string in 0.2.0.dev0; ours must be JSON.
    for owner in [doc, *doc.datasets, *(f for d in doc.datasets for f in d.fields or []),
                  *(doc.relationships or []), *(doc.metrics or [])]:
        for ext in owner.custom_extensions or []:
            try:
                json.loads(ext.data)
            except json.JSONDecodeError:
                errors.append(f"'{owner.name}': custom extension data is not valid JSON")
    return errors
