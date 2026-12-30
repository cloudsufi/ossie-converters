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

"""Core conversion: Pyramid Analytics model JSON -> Apache Ossie document.

The output is built with the official ``ossie`` Python library (package
``apache-ossie`` 0.2.0.dev0, from apache/ossie ``python/``). Its Pydantic models
(``OssieDocument``, ``OssieDataset``, ``OssieField`` ...) validate every object
as it is constructed, so a missing required property, a wrong data type or a
wrong spec version fails immediately with a ``pydantic.ValidationError``.

Mapping (Pyramid -> Ossie 0.2.0.dev0)
-------------------------------------
* model                 -> OssieDocument (version, name, description)
* tables[]              -> OssieDataset (source = database.schema.table,
                           table caption kept as an ai_context synonym)
* tables[].columns[]    -> OssieField
    - expression        -> ANSI_SQL dialect expression = the source column
    - dimension.is_time -> true for date types and for every level of a
                           time hierarchy (Year / Quarter / Month), else false
    - column caption    -> ai_context synonym
* primaryKeyColumns     -> primary_key, written as *field* names
                           (source column ci_name -> field configuration_item)
* relationships[]       -> OssieRelationship (from = many side, to = one side)
* regular measures      -> model metric, ANSI_SQL ``AGG(dataset.field)``
* calculated measures   -> model metric with the referenced measures inlined
                           (see mdx.py); unsupported MDX (e.g. YTD) is not
                           guessed but kept in the model extension under
                           ``unmappedMeasures``
* Pyramid-only metadata -> OssieCustomExtension(vendor_name="PYRAMID") whose
                           ``data`` is a compact JSON string (0.2.0.dev0 format)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from ossie import (
    OssieAIContextObject,
    OssieCustomExtension,
    OssieDataset,
    OssieDataType,
    OssieDialect,
    OssieDialectExpression,
    OssieDimension,
    OssieDocument,
    OssieExpression,
    OssieField,
    OssieMetric,
    OssieRelationship,
)

from . import mdx
from .issues import APPROXIMATION, INFO, MANUAL, ConversionIssue
from .mappings import AGGREGATION_MAP, DATATYPE_MAP, VENDOR_PYRAMID, to_identifier

TEMPORAL = {OssieDataType.DATE, OssieDataType.TIME, OssieDataType.DATE_TIME, OssieDataType.DATE_TIME_TZ}

# Pyramid properties copied into the PYRAMID custom extension, in this order.
MODEL_EXT_KEYS = ["modelId", "serverId", "databaseName", "isAutoIndexing", "defaultMeasureUniqueName",
                  "measureGroups", "culture", "disableCacheMode", "nullMemberCaption", "defaultDateFormat",
                  "allMemberName", "allLevelName", "aiGeneratedData", "advancedQuerySettings"]
TABLE_EXT_KEYS = ["tableId", "uniqueName", "measureGroups", "modelingTableType", "modelingHierarchies"]
COLUMN_EXT_KEYS = ["columnId", "format", "uniqueName", "parentUniqueName", "columnType", "size", "scale",
                   "isVisible", "isSecurity", "isIndexed", "isAggregatable", "isUnicode", "displayFolder",
                   "columnCategory"]
RELATIONSHIP_EXT_KEYS = ["relationshipId", "type", "isBiDirectional"]
MEASURE_EXT_KEYS = ["measureId", "uniqueName", "format", "displayFolder", "measureGroup", "expression"]
UNMAPPED_MEASURE_KEYS = ["measureId", "displayName", "uniqueName", "description", "expression", "format",
                         "dataType", "displayFolder", "measureType", "measureGroup"]


@dataclass
class _Field:
    dataset: str                    # Ossie dataset name
    name: str                       # Ossie field name
    datatype: OssieDataType | None


def convert(pyramid: dict[str, Any]) -> tuple[OssieDocument, list[ConversionIssue]]:
    """Convert a parsed Pyramid model JSON into an ``ossie.OssieDocument``.

    Returns the document and a list of issues (things a human should check).
    """
    return _Converter(pyramid).run()


class _Converter:
    def __init__(self, pyramid: dict[str, Any]) -> None:
        self.src = pyramid
        self.issues: list[ConversionIssue] = []
        self.datasets: dict[str, str] = {}                     # "[Incident Analysis]" -> "incident_analysis"
        self.fields: dict[str, _Field] = {}                    # "[T].[Col]" -> _Field
        self.fields_by_source: dict[tuple[str, str], _Field] = {}  # (dataset, source column) -> _Field
        self.time_levels: set[str] = set()                     # columns used by a time hierarchy
        self.measures = {m["uniqueName"]: m for m in pyramid.get("measures", [])}

    def run(self) -> tuple[OssieDocument, list[ConversionIssue]]:
        # 1. Name every table and column first, so keys, relationships and
        #    measures can be resolved by Pyramid unique name.
        self._index()

        # 2. Measures. Unsupported calculated measures are collected, not guessed.
        metrics, unmapped = [], []
        for measure in self.src.get("measures", []):
            metric = self._metric(measure)
            if metric is None:
                unmapped.append(self._pick(measure, UNMAPPED_MEASURE_KEYS))
            else:
                metrics.append(metric)

        model_ext = self._pick(self.src, MODEL_EXT_KEYS)
        if unmapped:
            model_ext["unmappedMeasures"] = unmapped

        # 3. Assemble. OssieDocument fills in version "0.2.0.dev0" itself.
        document = OssieDocument(
            name=self.src["name"],
            description=self.src.get("description"),
            datasets=[self._dataset(t) for t in self.src.get("tables", [])],
            relationships=[r for r in map(self._relationship, self.src.get("relationships", [])) if r] or None,
            metrics=metrics or None,
            custom_extensions=self._extension(model_ext),
        )
        return document, self.issues

    # -- index ---------------------------------------------------------------

    def _index(self) -> None:
        for table in self.src.get("tables", []):
            ds = to_identifier(table["name"])
            self.datasets[table["uniqueName"]] = ds
            for col in table.get("columns", []):
                f = _Field(ds, to_identifier(col["name"]), self._datatype(col.get("dataType"), col["uniqueName"]))
                self.fields[col["uniqueName"]] = f
                self.fields_by_source[(ds, col["sourceColumn"].lower())] = f
            for hier in table.get("modelingHierarchies") or []:
                if (hier.get("hierarchyCategory") or "").lower() == "time":
                    self.time_levels.update(lv["sourceColumnUniqueName"] for lv in hier.get("levels", []))

    # -- datasets & fields ---------------------------------------------------

    def _dataset(self, table: dict[str, Any]) -> OssieDataset:
        ds = self.datasets[table["uniqueName"]]

        # Pyramid lists *source columns* as the key; Ossie keys name *fields*.
        primary_key = []
        for col in table.get("primaryKeyColumns") or []:
            f = self.fields_by_source.get((ds, col.lower()))
            if f is None:
                self._issue(MANUAL, f"dataset '{ds}'", f"key column '{col}' is not a field; left out of primary_key.")
            elif f.name not in primary_key:
                primary_key.append(f.name)

        if table.get("modelingHierarchies"):
            self._issue(INFO, f"dataset '{ds}'", "hierarchies kept in custom_extensions (no core Ossie equivalent).")

        return OssieDataset(
            name=ds,
            source=".".join(p for p in (self.src.get("databaseName"), table.get("sourceSchema"),
                                        table.get("sourceTable")) if p),
            primary_key=primary_key or None,
            description=table.get("description"),
            ai_context=OssieAIContextObject(synonyms=(table["name"],)),
            fields=[self._field(c) for c in table.get("columns", [])],
            custom_extensions=self._extension(self._pick(table, TABLE_EXT_KEYS)),
        )

    def _field(self, col: dict[str, Any]) -> OssieField:
        f = self.fields[col["uniqueName"]]
        if col.get("isSecurity"):
            self._issue(MANUAL, f"field '{f.dataset}.{f.name}'", "security column; re-create row-level security by hand.")
        return OssieField(
            name=f.name,
            # A field expression reads a column of the dataset's source table.
            expression=self._ansi(col["sourceColumn"]),
            datatype=f.datatype,
            # Every column is exposed as a dimension. is_time is true for date
            # types and for the levels of a time hierarchy (Year/Quarter/Month are
            # time grains although their datatype is Integer/String).
            dimension=OssieDimension(is_time=f.datatype in TEMPORAL or col["uniqueName"] in self.time_levels),
            description=col.get("description"),
            ai_context=OssieAIContextObject(synonyms=(col["name"],)),
            custom_extensions=self._extension(self._pick(col, COLUMN_EXT_KEYS)),
        )

    def _datatype(self, pyramid_type: str | None, location: str) -> OssieDataType | None:
        if not pyramid_type:
            return None
        mapped = DATATYPE_MAP.get(pyramid_type.lower())
        if mapped is None:
            self._issue(APPROXIMATION, location, f"unknown Pyramid dataType '{pyramid_type}' mapped to Opaque.")
            return OssieDataType.OPAQUE
        return OssieDataType(mapped)

    # -- relationships -------------------------------------------------------

    def _relationship(self, rel: dict[str, Any]) -> OssieRelationship | None:
        from_ds, to_ds = self.datasets.get(rel.get("fromTable", "")), self.datasets.get(rel.get("toTable", ""))
        from_f, to_f = self.fields.get(rel.get("fromColumn", "")), self.fields.get(rel.get("toColumn", ""))
        if not all((from_ds, to_ds, from_f, to_f)):
            self._issue(MANUAL, f"relationship '{rel.get('name')}'", "unresolved table/column; relationship skipped.")
            return None
        # `from` is the many side (fact), `to` the one side (dimension); the
        # column lists hold field names.
        return OssieRelationship(
            name=rel.get("name") or f"{from_ds}_to_{to_ds}",
            from_dataset=from_ds,  # serialized as `from`
            to=to_ds,
            from_columns=[from_f.name],
            to_columns=[to_f.name],
            custom_extensions=self._extension(self._pick(rel, RELATIONSHIP_EXT_KEYS)),
        )

    # -- metrics -------------------------------------------------------------

    def _metric_sql(self, unique_name: str, stack: tuple[str, ...] = ()) -> str | None:
        """ANSI SQL for a measure, or None if it cannot be translated.

        Regular measure     -> e.g. ``COUNT(DISTINCT incident_analysis.caller)``
        Calculated measure  -> its MDX with each referenced measure inlined
        """
        measure = self.measures.get(unique_name)
        if measure is None or unique_name in stack:  # unknown, or circular reference
            return None
        if "expression" in measure:
            return mdx.translate(measure["expression"], lambda ref: self._metric_sql(ref, stack + (unique_name,)))
        f = self.fields.get(measure.get("sourceColumnUniqueName", ""))
        agg = AGGREGATION_MAP.get((measure.get("aggregationType") or "").lower())
        if f is None or agg is None:
            return None
        function, distinct = agg
        return f"{function}({'DISTINCT ' if distinct else ''}{f.dataset}.{f.name})"

    def _metric(self, measure: dict[str, Any]) -> OssieMetric | None:
        name = to_identifier(measure["displayName"])
        sql = self._metric_sql(measure["uniqueName"])
        if sql is None:
            self._issue(MANUAL, f"metric '{name}'", "not translated (unsupported expression); kept under "
                                                    "custom_extensions.unmappedMeasures.")
            return None
        return OssieMetric(
            name=name,
            expression=self._ansi(sql),
            description=measure.get("description"),
            datatype=self._datatype(measure.get("dataType"), f"metric '{name}'"),
            ai_context=OssieAIContextObject(synonyms=(measure["displayName"],)),
            custom_extensions=self._extension(self._pick(measure, MEASURE_EXT_KEYS)),
        )

    # -- helpers -------------------------------------------------------------

    @staticmethod
    def _ansi(sql: str) -> OssieExpression:
        """An expression written in the ANSI_SQL dialect."""
        return OssieExpression(dialects=[OssieDialectExpression(dialect=OssieDialect.ANSI_SQL, expression=sql)])

    @staticmethod
    def _pick(source: dict[str, Any], keys: list[str]) -> dict[str, Any]:
        return {k: source[k] for k in keys if k in source}

    @staticmethod
    def _extension(data: dict[str, Any]) -> list[OssieCustomExtension] | None:
        """Pyramid-only properties. In 0.2.0.dev0 ``data`` is an opaque string,
        so the dict is stored as compact JSON."""
        if not data:
            return None
        payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
        return [OssieCustomExtension(vendor_name=VENDOR_PYRAMID, data=payload)]

    def _issue(self, severity: str, location: str, message: str) -> None:
        self.issues.append(ConversionIssue(severity, location, message))
