# pyramid-to-ossie

A proof-of-concept converter that turns a **Pyramid Analytics** semantic model (JSON export) into an
**[Apache Ossie](https://github.com/apache/ossie)** semantic model (YAML), using the official
`ossie` Python library.

The repository includes a real example: a ServiceNow "Incident Analysis Model". The converter's
output for it is **line-for-line identical** to the expected Ossie file, and a test checks this on
every run.

| | |
|---|---|
| Input | Pyramid model JSON ([example](examples/input/incident_analysis_model.json)) |
| Output | Ossie YAML, spec `0.2.0.dev0` ([example](examples/output/incident_analysis_model.ossie.yaml)) |
| Built on | `apache-ossie` Python library (Pydantic models) |
| Python | 3.11 or newer |
| Status | POC: 8 of 9 example measures convert; tests pass |

For the full story (mapping rules, design, and test evidence) see **[POC_GUIDE.md](POC_GUIDE.md)**.

---

## Quick start

You need Python 3.11+, `git`, and internet access to github.com. The `ossie` library is not on PyPI,
so `pip` installs it straight from the public `apache/ossie` repository.

**1. Clone the repository.**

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

On Windows, activate it with `.venv\Scripts\activate` instead.

**3. Install the converter and its dependencies.**

```bash
pip install -e ".[dev]"
```

Check that the `ossie` library is installed:

```bash
python -c "import ossie; print(ossie.__version__)"
```

It should print `0.2.0.dev0`.

**4. Convert the example model.**

```bash
pyramid-to-ossie examples/input/incident_analysis_model.json -o examples/output/incident_analysis_model.ossie.yaml --report examples/output/incident_analysis_model.report.md
```

Expected console output:

```
datasets=3 relationships=2 metrics=8
  [MANUAL] metric 'p1_incidents_ytd': not translated (unsupported expression); kept under custom_extensions.unmappedMeasures.
validation: OK (apache-ossie 0.2.0.dev0)
```

**5. Run the tests.**

```bash
pytest -v
```

All 15 tests should pass.

---

## Converting your own Pyramid model

Export the model from Pyramid as JSON, then point the converter at it:

```bash
pyramid-to-ossie path/to/your_model.json -o path/to/your_model.ossie.yaml --report path/to/your_model.report.md
```

| Option | Meaning |
|---|---|
| `INPUT` | Pyramid model JSON file (required) |
| `-o`, `--output` | Where to write the Ossie YAML. If you leave it out, the YAML is printed to the screen. |
| `--report` | Optional. Writes a Markdown list of anything that needs a manual look. |

Exit codes: `0` = converted and valid, `1` = validation failed, `2` = input could not be read or converted.

You can also run it without installing the command: `PYTHONPATH=src python -m pyramid_to_ossie INPUT -o OUTPUT`.

---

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

---

## Project layout

```
pyramid-to-ossie/
├── src/pyramid_to_ossie/
│   ├── converter.py   # Pyramid JSON → ossie.OssieDocument (start here)
│   ├── mdx.py         # Calculated measures: [Measures].[X] arithmetic → ANSI SQL
│   ├── mappings.py    # Data-type and aggregation tables, caption → identifier
│   ├── validate.py    # Loads the YAML back with the ossie library + reference checks
│   ├── issues.py      # Records what could not be converted
│   └── cli.py         # Command line and YAML writer
├── examples/
│   ├── input/incident_analysis_model.json          # Pyramid model (input)
│   ├── expected_incident_analysis.ossie.yaml       # Expected output (reference)
│   └── output/                                     # Generated output and report
├── tests/test_converter.py                         # 15 tests
├── POC_GUIDE.md                                    # Full guide and proof of work
├── pyproject.toml                                  # Package and pinned dependencies
└── requirements.txt
```

---

## Known limitations

- **Only arithmetic over `[Measures]` is translated.** The example's "P1 Incidents YTD" uses
  `YTD(...CurrentMember)`, which has no direct SQL equivalent, so it is kept under `unmappedMeasures`.
- **Ossie 0.2.0.dev0, not the latest spec.** Chosen to match the expected output. The current
  `apache/ossie` main branch uses 0.3.0.dev0, which renames `custom_extensions` to
  `nonportable_extensions` and prefers `expression.sql`.
- **The `ossie` library is pinned to a GitHub commit**
  (`21e849da3bc207c03e79efa2a0f21b325fe3bf86`), because it is not published on PyPI.
- **Hierarchies live only in the `PYRAMID` extension**, because Ossie has no hierarchy object yet.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `pip install` fails while fetching `apache-ossie` | Check that `git` is installed and that github.com is reachable. |
| `pyramid-to-ossie: command not found` | Activate the virtual environment (step 2), or use `PYTHONPATH=src python -m pyramid_to_ossie …`. |
| `python3 -m venv` fails on Ubuntu or Debian | Install the venv package for your Python version, for example `sudo apt install python3-venv`. |
| Python version error | Use Python 3.11 or newer (`python3 --version`). |
