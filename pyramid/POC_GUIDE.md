# Pyramid → Apache Ossie Converter: POC Guide and Proof of Work

| | |
|---|---|
| **Objective** | Convert a Pyramid Analytics semantic model (JSON) into the Apache Ossie semantic model format (YAML) using the official `ossie` Python library |
| **Input** | `examples/input/incident_analysis_model.json` ("Incident Analysis Model", ServiceNow ITSM) |
| **Expected output** | `examples/expected_incident_analysis.ossie.yaml` (reference file provided by the requester) |
| **Generated output** | `examples/output/incident_analysis_model.ossie.yaml` |
| **Result** | Generated YAML is **line-for-line identical** to the expected file (header comments aside), validated by the `ossie` library, and **15/15 tests pass** |
| **Target spec** | Apache Ossie `0.2.0.dev0` |
| **Repository** | <https://github.com/gautamchaitanya/pyramid-to-ossie> (private) |
| **Date** | 2026-11-20 |

---

## 1. Background

**Apache Ossie** (formerly *Open Semantic Interchange*, OSI) is a vendor-neutral YAML format
for semantic models: datasets, fields, relationships and metrics. Tools such as Snowflake,
dbt, Databricks and ThoughtSpot can exchange models through it. The project publishes:

* the spec and JSON schema: [apache/ossie](https://github.com/apache/ossie) `core-spec/`
* a Python library, `apache-ossie`, of Pydantic models that build, validate, load and save
  Ossie documents: `apache/ossie` `python/`
* vendor converters: [apache/ossie-converters](https://github.com/apache/ossie-converters)

**Pyramid Analytics** exports its models as JSON with tables, columns, hierarchies,
relationships and measures. Calculated measures are written in an MDX dialect.

This POC maps the Pyramid concepts onto Ossie and writes a valid Ossie YAML document.

---

## 2. What was done (timeline)

The POC went through three iterations as requirements were clarified. All three are
recorded here for transparency; only iteration 3 remains in the project.

### Iteration 1: research and a first converter (superseded)

* Cloned the latest `apache/ossie` (commit `344259a`, 2026-11-19) and
  `apache/ossie-converters` (commit `4141e14`, 2026-11-20). Studied:
  * `core-spec/spec.md`, `ossie-schema.json`, `expression_language.md`
  * `docs/spec_changes.md`, which records the recent breaking changes (#383, #486, #522,
    #591, #617, #691)
  * `extensions/dialects.md` and `extensions/vendors.md`
  * the Snowflake converter (`snowflake/src/ossie_snowflake/ossie_to_snowflake.py`)
* Checked Snowflake's semantic-view YAML documentation for metric rules.
* Built a converter that targeted spec `0.3.0.dev0`. It wrote `expression.sql`
  (OSSIE_SQL_2026), SNOWFLAKE and MDX dialect entries, and `nonportable_extensions`, and it
  validated against a copy of the JSON schema.
* **Feedback:** use the `ossie` library, and include no Snowflake or other extra expressions.

### Iteration 2: switched to the `ossie` library (superseded)

* Installed the `apache-ossie` library. It is not on PyPI, so it was installed from GitHub.
* Rewrote the converter to build `OssieDocument` / `OssieDataset` / `OssieField` /
  `OssieMetric` objects. Removed all Snowflake and MDX dialect output, the CLI options for
  them, and the vendored schema.
* **Feedback:** the requester supplied the **expected output file**. It uses the
  **0.2.0.dev0** format (`custom_extensions` with JSON-string `data`, and `ANSI_SQL` dialect
  expressions), not `expression.sql`.

### Iteration 3: match the expected output exactly (final)

* Analysed the expected file and found that the current library cannot write it. Library
  `0.3.0.dev0` only accepts `version: 0.3.0.dev0` and `nonportable_extensions` with object
  `data`.
* Searched the `apache/ossie` history and found the last commit whose library writes
  0.2.0.dev0: **`21e849da3bc207c03e79efa2a0f21b325fe3bf86`** (2026-11-03, PR #633). The
  next commit, `c1a3318` (PR #691), moved the version to 0.3.0.dev0.
* Pinned the library to that commit in `pyproject.toml`.
* Reworked the converter to match every rule in the expected file (section 5).
* Added a test that compares the generated YAML with the expected file line by line.
* Rewrote the README with manual run steps.

---

## 3. Final project structure

```
pyramid-to-ossie/
├── POC_GUIDE.md                       ← this document
├── README.md                          ← quick start / manual run steps
├── pyproject.toml                     ← package + pinned apache-ossie dependency
├── requirements.txt
├── src/pyramid_to_ossie/
│   ├── __init__.py        (16 lines)  package entry, exports convert()
│   ├── __main__.py         (7 lines)  enables `python -m pyramid_to_ossie`
│   ├── cli.py            (134 lines)  CLI, YAML writer, Markdown report
│   ├── converter.py      (271 lines)  Pyramid JSON → ossie.OssieDocument (core logic)
│   ├── mdx.py             (51 lines)  calculated-measure MDX → ANSI SQL
│   ├── mappings.py        (98 lines)  data-type & aggregation tables, identifier rules
│   ├── validate.py        (76 lines)  ossie-library round trip + cross-reference checks
│   └── issues.py          (25 lines)  records items needing manual attention
├── tests/test_converter.py (133 lines) 15 tests
└── examples/
    ├── input/incident_analysis_model.json         Pyramid model (input)
    ├── expected_incident_analysis.ossie.yaml      reference output (572 lines)
    └── output/
        ├── incident_analysis_model.ossie.yaml     generated output (571 lines)
        └── incident_analysis_model.report.md      conversion report
```

The one-line difference in length is the header comment. The YAML content is identical.

---

## 4. Architecture

```
 Pyramid JSON ──► converter.py ──────────────► ossie.OssieDocument ──► cli.to_yaml() ──► .ossie.yaml
                   │  1. index tables/columns     (Pydantic models,       (key order,          │
                   │  2. map measures (mdx.py)     validated on build)     one-line JSON data)  │
                   │  3. assemble document                                                      ▼
                   └─ issues.py (manual items) ─────────────────────────► report.md   validate.py
                                                                                      (OssieDocument.from_ossie_yaml
                                                                                       + reference checks)
```

1. **Index.** Every table, column and time-hierarchy level is looked up by its Pyramid
   unique name (for example `[Incident Analysis].[Opened Date]`) and given an Ossie
   identifier (`incident_analysis`, `opened_date`). Doing this first means keys,
   relationships and measures can be resolved in any order.
2. **Build.** The `ossie` library classes are created directly. Pydantic rejects a missing
   required property, a wrong data type or a wrong version as soon as the object is built.
3. **Write.** The library's `model_dump(by_alias=True, exclude_none=True)` (what its own
   `to_ossie_yaml()` uses) is written with a fixed key order. Long extension strings stay on
   one line; the library's writer would wrap them at 80 columns.
4. **Validate.** The written text is loaded back with `OssieDocument.from_ossie_yaml()`.
   Then cross-reference checks run that the per-object models cannot do: keys and
   relationship columns must name declared fields, metric `dataset.field` references must
   exist, names must be unique, and extension `data` must be valid JSON.

---

## 5. Mapping rules (Pyramid → Ossie 0.2.0.dev0)

| Pyramid element | Ossie element | Rule | Example |
|---|---|---|---|
| Model `name`, `description` | `OssieDocument.name`, `description` | Name kept as written; `version` set by the library | `Incident Analysis Model` |
| `tables[]` | `OssieDataset` | Caption → snake_case identifier; caption kept in `ai_context.synonyms` | `Incident Analysis` → `incident_analysis` |
| `databaseName` + `sourceSchema` + `sourceTable` | `source` | Joined with dots | `servicenow_itsm.itsm.incident_fact` |
| `columns[]` | `OssieField` | Name from caption; `expression` = `ANSI_SQL` source column | `Resolution Time (hours)` → `resolution_time_hours` / `resolution_hours` |
| `dataType` | `datatype` | Case-insensitive map (`integer` → `Integer`, …) | `Decimal` → `Decimal` |
| Date columns and time-hierarchy levels | `dimension.is_time: true` | Year (Integer) and Quarter/Month (String) are time grains too | `opened_year` → `is_time: true` |
| Other columns | `dimension.is_time: false` | | `priority` |
| `primaryKeyColumns` (source columns) | `primary_key` (**field** names) | Source column resolved to its field | `ci_name` → `configuration_item` |
| `relationships[]` | `OssieRelationship` | `from` = many side, `to` = one side, field names | `incident_analysis` → `configuration_items` |
| Regular measure | model `OssieMetric` | `AGG(dataset.field)`, ANSI_SQL | `COUNT(DISTINCT incident_analysis.caller)` |
| Calculated measure (arithmetic) | model `OssieMetric` | Each `[Measures].[X]` → `(its SQL)` | see below |
| Calculated measure (unsupported MDX) | model extension `unmappedMeasures` | Kept as-is, not guessed | `P1 Incidents YTD` |
| IDs, formats, folders, flags, hierarchies, join type, query settings | `custom_extensions` (`vendor_name: PYRAMID`) | Compact JSON string | `{"columnId":"…","format":"yyyy-MM-dd",…}` |

**Aggregations:** `count` → `COUNT`, `sum` → `SUM`, `average` → `AVG`,
`distinctcount` → `COUNT(DISTINCT …)`, plus `min` and `max`.

### Measures converted

| Pyramid measure | Ossie metric | ANSI_SQL expression |
|---|---|---|
| Incident Count | `incident_count` | `COUNT(incident_analysis.incident_number)` |
| SLA Breaches | `sla_breaches` | `SUM(incident_analysis.sla_breached)` |
| Avg Resolution Time (hours) | `avg_resolution_time_hours` | `AVG(incident_analysis.resolution_time_hours)` |
| Total Reassignments | `total_reassignments` | `SUM(incident_analysis.reassignment_count)` |
| Total Reopens | `total_reopens` | `SUM(incident_analysis.reopen_count)` |
| Distinct Callers | `distinct_callers` | `COUNT(DISTINCT incident_analysis.caller)` |
| SLA Compliance % | `sla_compliance_pct` | `1 - (SUM(incident_analysis.sla_breached)) / (COUNT(incident_analysis.incident_number))` |
| Reassignments per Incident | `reassignments_per_incident` | `(SUM(incident_analysis.reassignment_count)) / (COUNT(incident_analysis.incident_number))` |
| P1 Incidents YTD | *(not converted)* | Kept under `custom_extensions.unmappedMeasures` |

### Before / after example

Pyramid column:

```json
{"columnId": "5333ff66-…", "name": "Resolved Date", "sourceColumn": "resolved_date",
 "uniqueName": "[Incident Analysis].[Resolved Date]", "dataType": "Date", "format": "yyyy-MM-dd",
 "isIndexed": false, "isAggregatable": false, "displayFolder": "Time", …}
```

Ossie field:

```yaml
- name: resolved_date
  expression:
    dialects:
      - dialect: ANSI_SQL
        expression: resolved_date
  datatype: Date
  dimension:
    is_time: true
  ai_context:
    synonyms:
      - Resolved Date
  custom_extensions:
    - vendor_name: PYRAMID
      data: '{"columnId":"5333ff66-…","format":"yyyy-MM-dd","uniqueName":"[Incident Analysis].[Resolved Date]",…}'
```

---

## 6. How to run it manually

**Prerequisites:** Python 3.11+, `git`, and internet access. The `ossie` library is
installed from GitHub because it is not on PyPI.

**1. Clone the repository and go into it.**

```bash
git clone https://github.com/gautamchaitanya/pyramid-to-ossie.git
```

```bash
cd pyramid-to-ossie
```

**2. Create and activate a virtual environment.**

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

**3. Install the converter and the pinned `ossie` library.**

```bash
pip install -e ".[dev]"
```

```bash
python -c "import ossie; print(ossie.__version__)"
```

The second command should print `0.2.0.dev0`.

**4. Convert.**

```bash
pyramid-to-ossie examples/input/incident_analysis_model.json -o examples/output/incident_analysis_model.ossie.yaml --report examples/output/incident_analysis_model.report.md
```

**5. Compare with the expected file.**

```bash
diff <(grep -v '^#' examples/expected_incident_analysis.ossie.yaml | sed '/^$/d') <(grep -v '^#' examples/output/incident_analysis_model.ossie.yaml | sed '/^$/d') && echo IDENTICAL
```

**6. Run the tests.**

```bash
pytest -v
```

**7. Optional: load the result with the library.**

```bash
python -c "from ossie import OssieDocument; d = OssieDocument.from_ossie_yaml(open('examples/output/incident_analysis_model.ossie.yaml').read()); print(d.name, len(d.datasets), 'datasets', len(d.metrics), 'metrics')"
```

CLI exit codes: `0` = converted and valid, `1` = validation failed, `2` = input could not
be read or converted.

---

## 7. Proof of work: verification results

Captured on 2026-11-20 at 09:01 UTC, Linux, in the project virtual environment.

### 7.1 Environment

```
Python 3.14.4
apache-ossie 0.2.0.dev0   (git+https://github.com/apache/ossie.git@21e849da3bc207c03e79efa2a0f21b325fe3bf86#subdirectory=python)
pydantic     2.14.4
PyYAML       6.0.3
```

### 7.2 Conversion run

```
$ pyramid-to-ossie examples/input/incident_analysis_model.json -o examples/output/incident_analysis_model.ossie.yaml --report examples/output/incident_analysis_model.report.md
datasets=3 relationships=2 metrics=8
  [MANUAL] metric 'p1_incidents_ytd': not translated (unsupported expression); kept under custom_extensions.unmappedMeasures.
validation: OK (apache-ossie 0.2.0.dev0)
exit=0
```

### 7.3 Comparison with the expected output

```
$ diff <(grep -v '^#' examples/expected_incident_analysis.ossie.yaml | sed '/^$/d') \
       <(grep -v '^#' examples/output/incident_analysis_model.ossie.yaml | sed '/^$/d') && echo IDENTICAL
IDENTICAL
```

A structural comparison (`yaml.safe_load(expected) == yaml.safe_load(generated)`) also
returns `True`.

### 7.4 Library load-back

```
$ python -c "from ossie import OssieDocument; d = OssieDocument.from_ossie_yaml(open(...).read()); ..."
Incident Analysis Model 3 datasets 8 metrics
```

### 7.5 Test suite (15/15 passed)

```
tests/test_converter.py::test_output_matches_expected_file PASSED
tests/test_converter.py::test_output_is_valid_for_ossie_library PASSED
tests/test_converter.py::test_to_identifier[Incident Analysis-incident_analysis] PASSED
tests/test_converter.py::test_to_identifier[Resolution Time (hours)-resolution_time_hours] PASSED
tests/test_converter.py::test_to_identifier[SLA Compliance %-sla_compliance_pct] PASSED
tests/test_converter.py::test_to_identifier[2024 Sales-_2024_sales] PASSED
tests/test_converter.py::test_primary_key_uses_field_names PASSED
tests/test_converter.py::test_field_expression_reads_source_column PASSED
tests/test_converter.py::test_time_hierarchy_levels_are_time_dimensions PASSED
tests/test_converter.py::test_custom_extension_data_is_json_string PASSED
tests/test_converter.py::test_relationship PASSED
tests/test_converter.py::test_regular_and_calculated_metrics PASSED
tests/test_converter.py::test_unsupported_measure_goes_to_unmapped PASSED
tests/test_converter.py::test_nested_calculated_measure PASSED
tests/test_converter.py::test_cli_writes_output_and_report PASSED
============================== 15 passed in 0.44s ==============================
```

| Test | What it proves |
|---|---|
| `test_output_matches_expected_file` | Generated YAML equals the expected file line by line |
| `test_output_is_valid_for_ossie_library` | Output loads with `OssieDocument.from_ossie_yaml()`; version is 0.2.0.dev0 |
| `test_to_identifier[*]` | Captions become valid identifiers (spaces, `%`, brackets, leading digits) |
| `test_primary_key_uses_field_names` | Keys use field names, not source columns |
| `test_field_expression_reads_source_column` | Field expressions point at the physical column |
| `test_time_hierarchy_levels_are_time_dimensions` | Year/Quarter/Month/Date are time dimensions |
| `test_custom_extension_data_is_json_string` | Pyramid metadata is preserved as valid JSON |
| `test_relationship` | Relationship direction and columns are correct |
| `test_regular_and_calculated_metrics` | Aggregations and MDX arithmetic translate correctly |
| `test_unsupported_measure_goes_to_unmapped` | Unsupported MDX is preserved and flagged, not guessed |
| `test_nested_calculated_measure` | A calculated measure that references another one is inlined |
| `test_cli_writes_output_and_report` | End-to-end CLI run writes valid YAML and a report |

### 7.6 Conversion report (`examples/output/incident_analysis_model.report.md`)

* Validation: **PASSED**
* Needs manual work (1): `p1_incidents_ytd`, unsupported MDX (`YTD(...CurrentMember)`)
* Information (1): the `incident_analysis` hierarchy is kept in `custom_extensions`

---

## 8. Known limitations and next steps

| # | Limitation | Why | Suggested next step |
|---|---|---|---|
| 1 | "P1 Incidents YTD" is not converted | `YTD(<hierarchy>.CurrentMember)` depends on the query's current date member, which a static SQL metric cannot express | Agree on a business rule (for example YTD as of today with `FILTER (WHERE …)`) and extend `mdx.py` |
| 2 | Only arithmetic over `[Measures]` is translated | No general MDX→SQL translator exists | Add patterns as real models need them |
| 3 | Targets Ossie **0.2.0.dev0**, not the latest | Required to match the expected file | Moving to 0.3.0.dev0 means renaming `custom_extensions` to `nonportable_extensions` (object `data`), preferring `expression.sql`, and upgrading the library pin |
| 4 | Hierarchies are only in the vendor extension | Ossie core has no hierarchy object | Revisit when the spec adds one |
| 5 | The library is installed from a GitHub commit | `apache-ossie` is not published on PyPI | Switch to the PyPI release when one exists |
| 6 | The official `apache/ossie` `validation/validate.py` was not run here | Running downloaded repository scripts was blocked in this environment | Optional: `git clone https://github.com/apache/ossie && git -C ossie checkout 21e849d`, then `uv run ossie/validation/validate.py examples/output/incident_analysis_model.ossie.yaml` |

---

## 9. References

* Apache Ossie spec and library: <https://github.com/apache/ossie>. Library pinned at commit
  `21e849da3bc207c03e79efa2a0f21b325fe3bf86`; spec research done at `344259a`.
* Ossie spec change log: `apache/ossie` `docs/spec_changes.md`
* Ossie converters (including Snowflake): <https://github.com/apache/ossie-converters>
* Dialect registry: `apache/ossie` `extensions/dialects.md` (`ANSI_SQL`)
* Vendor registry: `apache/ossie` `extensions/vendors.md`
