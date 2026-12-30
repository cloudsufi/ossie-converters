<!--
  Licensed to the Apache Software Foundation (ASF) under one
  or more contributor license agreements.  See the NOTICE file
  distributed with this work for additional information
  regarding copyright ownership.  The ASF licenses this file
  to you under the Apache License, Version 2.0 (the
  "License"); you may not use this file except in compliance
  with the License.  You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

  Unless required by applicable law or agreed to in writing,
  software distributed under the License is distributed on an
  "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
  KIND, either express or implied.  See the License for the
  specific language governing permissions and limitations
  under the License.
-->

# Pyramid Analytics → Apache Ossie converter

Converts a **Pyramid Analytics** semantic model (JSON export) into an Apache Ossie
semantic model (YAML, spec `0.2.0.dev0`), using the `apache-ossie` Python library.

This is a proof of concept and import only (Pyramid → Ossie). See the
[POC guide](docs/poc-guide.md) for the design and mapping rules in full.

## Setup and usage

Requires Python 3.11+, [uv](https://docs.astral.sh/uv/), `git` and access to github.com.
From this directory:

```bash
uv sync
uv run ossie-pyramid tests/fixtures/incident_analysis_model.json -o model.ossie.yaml --report report.md
uv run pytest
```

| Option | Meaning |
|---|---|
| `INPUT` | Pyramid model JSON file (required) |
| `-o`, `--output` | Where to write the Ossie YAML. If left out, the YAML is printed to the screen. |
| `--report` | Optional. Writes a Markdown list of anything that needs a manual look. |

Exit codes: `0` = converted and valid, `1` = validation failed, `2` = input could not be
read or converted.

## What gets converted

| Pyramid | Ossie | Notes |
|---|---|---|
| Model | `OssieDocument` | Name and description; `version` is set by the library |
| Tables | Datasets | `source` = `database.schema.table`; the caption is kept as a synonym |
| Columns | Fields | Expression = the source column (`ANSI_SQL`); date and time-hierarchy columns get `is_time: true` |
| Primary keys | `primary_key` | Written as field names, not database column names |
| Relationships | Relationships | `from` = many side, `to` = one side |
| Regular measures | Metrics | `SUM`, `COUNT`, `AVG`, `MIN`, `MAX`, `COUNT(DISTINCT …)` |
| Calculated measures | Metrics | Arithmetic over other measures, e.g. `1 - (SUM(…)) / (COUNT(…))` |
| Unsupported MDX (e.g. `YTD`) | `unmappedMeasures` | Kept as-is for manual follow-up, never guessed |
| Pyramid-only settings | `custom_extensions` (`PYRAMID`) | IDs, formats, folders, hierarchies, query settings, as JSON |

## Layout

```
pyramid/
├── src/ossie_pyramid/
│   ├── pyramid_to_ossie.py   # Pyramid JSON → OssieDocument (start here)
│   ├── mdx.py                # Calculated measures: [Measures].[X] arithmetic → ANSI SQL
│   ├── mappings.py           # Data-type and aggregation tables, caption → identifier
│   ├── validate.py           # Loads the YAML back with the library + reference checks
│   ├── issues.py             # Records what could not be converted
│   └── cli.py                # Command line and YAML writer
├── tests/
│   ├── test_pyramid_to_ossie.py
│   └── fixtures/             # Synthetic sample model and its expected Ossie output
├── docs/poc-guide.md
├── pyproject.toml
└── uv.lock
```

The sample model is synthetic. It is not an export from a real system.

## Known limitations

- **Only arithmetic over `[Measures]` is translated.** The example's "P1 Incidents YTD" uses
  `YTD(...CurrentMember)`, which has no direct SQL equivalent, so it is kept under `unmappedMeasures`.
- **Ossie 0.2.0.dev0, not the latest spec.** Chosen to match the expected output. The current
  `apache/ossie` main branch uses 0.3.0.dev0, which renames `custom_extensions` to
  `nonportable_extensions` and prefers `expression.sql`.
- **The `ossie` library is pinned to a GitHub commit**
  (`21e849da3bc207c03e79efa2a0f21b325fe3bf86`), because it is not published on PyPI.
- **Hierarchies live only in the `PYRAMID` extension**, because Ossie has no hierarchy object yet.
