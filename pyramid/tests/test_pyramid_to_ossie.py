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

"""Tests for the Pyramid -> Ossie converter, run against the sample model."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml
from ossie import OssieDocument

from ossie_pyramid import convert
from ossie_pyramid.cli import main, to_yaml
from ossie_pyramid.issues import MANUAL
from ossie_pyramid.mappings import to_identifier
from ossie_pyramid.validate import validate_yaml

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SAMPLE = FIXTURES / "incident_analysis_model.json"
EXPECTED = FIXTURES / "incident_analysis_model.ossie.yaml"


@pytest.fixture(scope="module")
def pyramid():
    return json.loads(SAMPLE.read_text())


@pytest.fixture(scope="module")
def doc(pyramid):
    return convert(pyramid)[0]


def _by_name(items, name):
    return next(i for i in items if i.name == name)


def _sql(expression):
    """The ANSI_SQL expression text of an OssieExpression."""
    (entry,) = expression.dialects
    assert entry.dialect == "ANSI_SQL"
    return entry.expression


# --- the headline check: output == expected file -----------------------------------

def _strip_comments(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip() and not line.startswith("#")]


def test_output_matches_expected_file(doc):
    assert _strip_comments(to_yaml(doc, "x.json")) == _strip_comments(EXPECTED.read_text())


def test_output_is_valid_for_ossie_library(doc):
    text = to_yaml(doc, "x.json")
    assert validate_yaml(text) == []
    assert OssieDocument.from_ossie_yaml(text).version == "0.2.0.dev0"


# --- individual mapping rules --------------------------------------------------------

@pytest.mark.parametrize("caption, expected", [
    ("Incident Analysis", "incident_analysis"),
    ("Resolution Time (hours)", "resolution_time_hours"),
    ("SLA Compliance %", "sla_compliance_pct"),
    ("2024 Sales", "_2024_sales"),
])
def test_to_identifier(caption, expected):
    assert to_identifier(caption) == expected


def test_primary_key_uses_field_names(doc):
    # Source column ci_name is exposed as field configuration_item.
    assert _by_name(doc.datasets, "configuration_items").primary_key == ["configuration_item"]


def test_field_expression_reads_source_column(doc):
    fields = _by_name(doc.datasets, "incident_analysis").fields
    assert _sql(_by_name(fields, "resolution_time_hours").expression) == "resolution_hours"


def test_time_hierarchy_levels_are_time_dimensions(doc):
    fields = _by_name(doc.datasets, "incident_analysis").fields
    assert _by_name(fields, "opened_year").dimension.is_time is True     # Integer, but a time level
    assert _by_name(fields, "opened_month").dimension.is_time is True    # String, but a time level
    assert _by_name(fields, "resolved_date").dimension.is_time is True   # Date type
    assert _by_name(fields, "priority").dimension.is_time is False


def test_custom_extension_data_is_json_string(doc):
    ext = doc.datasets[0].fields[0].custom_extensions[0]
    assert ext.vendor_name == "PYRAMID"
    assert json.loads(ext.data)["columnId"] == "6c5c0e88-8bef-5819-8d10-f7d768b8c5e2"


def test_relationship(doc):
    rel = doc.relationships[0]
    assert (rel.from_dataset, rel.to, rel.from_columns, rel.to_columns) == (
        "incident_analysis", "configuration_items", ["configuration_item"], ["configuration_item"])


def test_regular_and_calculated_metrics(doc):
    assert _sql(_by_name(doc.metrics, "distinct_callers").expression) == "COUNT(DISTINCT incident_analysis.caller)"
    assert _sql(_by_name(doc.metrics, "sla_compliance_pct").expression) == (
        "1 - (SUM(incident_analysis.sla_breached)) / (COUNT(incident_analysis.incident_number))")


def test_unsupported_measure_goes_to_unmapped(pyramid):
    doc, issues = convert(pyramid)
    assert "p1_incidents_ytd" not in [m.name for m in doc.metrics]
    unmapped = json.loads(doc.custom_extensions[0].data)["unmappedMeasures"]
    assert [m["displayName"] for m in unmapped] == ["P1 Incidents YTD"]
    assert any(i.severity == MANUAL and "p1_incidents_ytd" in i.location for i in issues)


def test_nested_calculated_measure(pyramid):
    src = copy.deepcopy(pyramid)
    src["measures"].append({"measureId": "x", "displayName": "SLA Miss %", "uniqueName": "[Measures].[SLA Miss %]",
                            "dataType": "Float", "measureType": "calculated_measure",
                            "expression": "1 - [Measures].[SLA Compliance %]"})
    doc, _ = convert(src)
    assert _sql(_by_name(doc.metrics, "sla_miss_pct").expression) == (
        "1 - (1 - (SUM(incident_analysis.sla_breached)) / (COUNT(incident_analysis.incident_number)))")


# --- CLI ---------------------------------------------------------------------------------

def test_cli_writes_output_and_report(tmp_path):
    out, report = tmp_path / "m.ossie.yaml", tmp_path / "r.md"
    assert main([str(SAMPLE), "-o", str(out), "--report", str(report)]) == 0
    assert yaml.safe_load(out.read_text()) == yaml.safe_load(EXPECTED.read_text())
    assert "PASSED" in report.read_text()
