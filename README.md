# ClinVault

Turns four raw clinical CSV files into one cleaned, pseudonymised, date-shifted DuckDB
database, and answers patient-count questions about it. The data must be synthetic.

Milestone 4 includes the persistent privacy ledger, optional research receipts and an
isolated attack laboratory. Milestone 5 serves a light-mode dashboard directly from FastAPI.

## Setup

Python 3.13.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Open the dashboard

After building the warehouse with the Run commands below, start the server from the
project root using `.venv\Scripts\python.exe -m clinic serve`. Open
[ClinVault](http://127.0.0.1:8000/) in a modern browser. No frontend build is required.
The dashboard uses local assets. Swagger remains at /docs.

Refresh evidence with these commands in another terminal.

```powershell
.venv\Scripts\python.exe -m clinic verify --data ..\coherent-clinical-data-csv
.venv\Scripts\python.exe -m clinic demo --data ..\coherent-clinical-data-csv
```

Use the header refresh button. Restart the server after publishing a new warehouse.
Open Research Studio, load the official question and execute it. Change timing to
At any time to try the temporal variant. Queries are real and safe releases enter
the shared ledger. The builder handles one diagnosis, medication and lab at a time.
Receipt downloads include the released query. Treat them as research documents.

Defense Lab reads only recorded CLI evidence. The demo replaces a small local
%LOCALAPPDATA%\\clinvault\\defenses.json report with Boolean outcomes, timing,
a dataset fingerprint and checksum. It expires after 24 hours or a dataset change.
For the same evidence scope use the same source data, as-of date, shift setting
and normalization version. Demo defaults to today with shifting enabled.

## Judge demonstration

From the project root after setup, run `.venv\Scripts\python.exe -m clinic demo`.
Use `--data PATH` for a different synthetic folder. The default is the sibling
`coherent-clinical-data-csv` directory. This builds temporary shifted and unshifted
releases, checks exact membership against independent Python, requests a receipt,
removes the timing condition and runs the synthetic defenses. A changed dataset can
legitimately yield a refusal or a safe timing variant. Exit 3 indicates a failed check.
The demo discards its key, releases and ledgers. No running server is required.

## Run

```powershell
# 1. Build a release
.venv\Scripts\python.exe -m clinic run --data ..\coherent-clinical-data-csv --create-key
# 2. Check it against the independent reference engine
.venv\Scripts\python.exe -m clinic verify --data ..\coherent-clinical-data-csv
# 3. Ask questions (serve keeps running; use a second terminal for curl)
.venv\Scripts\python.exe -m clinic serve
curl http://127.0.0.1:8000/research-question
```

`--data` is any folder holding `patients.csv`, `conditions.csv`, `medications.csv` and
`observations.csv` in the official layout. The source files are only read.

| Option | Default | Meaning |
|---|---|---|
| `--out` | `%LOCALAPPDATA%\clinvault\warehouse` | where releases are published (run, verify, serve) |
| `--key-file` | `CLINVAULT_KEY`, else `%LOCALAPPDATA%\clinvault\pseudonym.key` | secret, 32 characters or more |
| `--create-key` | off | `run`: create the key file if it does not exist |
| `--as-of` | today | `run`: later dates are impossible; recorded in the manifest |
| `--no-date-shift` | shifting on | `run`: keep exact dates (more revealing) |
| `--memory-limit`, `--threads` | 1500MB, 4 | DuckDB limits |
| `--allow-unsafe-location` | off | `run`: allow a key or output inside OneDrive or a Git repository |
| `--host`, `--port` | 127.0.0.1, 8000 | `serve` |

`verify` exits with 0 when the engines agree on the exact members and shifting changes none,
and 3 otherwise. After a failed verification the API withholds all answers. Restart `serve`
after a new `run`. Run verification again for pre-Milestone 4 releases to bind the status to the exact database and question.

To reproduce a release exactly, use the same data, key and `--as-of`. Never commit or submit
the key: it is what turns pseudonyms and date offsets back into people and dates.

## What a run publishes

`releases\<run id>\`, with the latest id in `CURRENT`:

| File | Content |
|---|---|
| `clinic.duckdb` | cleaned, pseudonymised tables |
| `audit_log.csv` | source file, record number, rule, action, reason. No source values |
| `manifest.json` | source checksums, settings, row accounting, timings, machine |
| `report.md` | the same accounting for people |

A release appears only if every stage passes, including the identifier leak scan.

## Privacy

- Names, addresses, ID numbers, birth dates and ZIP codes are not in the database. Patient
  and encounter ids are keyed hashes.
- Each patient's dates move by the same secret number of days (1 to 365, either way). Gaps
  and order are kept; comparing calendar time across patients is no longer meaningful.
- The API returns counts only and refuses small ones, including by subtraction from public
  totals or earlier answers. Keep the warehouse ledger and initialization markers together.
  See [API contracts](docs/QUERY_API.md) and the [threat model](docs/THREAT_MODEL.md).

**This is pseudonymisation, not anonymisation.** Event patterns and intervals can identify a
person who is already known to the attacker. Shifting does not hide ages over 89, and a
shifted date later than the end of the data narrows the offset. Treat the database file as
restricted.

## Documents

| File | Content |
|---|---|
| `docs/RESEARCH_CONTRACT.md` | exact meaning of the research question |
| `docs/QUERY_API.md` | routes, supported questions, refusal rules |
| `docs/UNIT_MAPPINGS.md` | unit conversions and inferred corrections |
| `docs/DATA_PROFILE.md` | what the raw data contains |

Cleaning rules are in `clinic/rules.py`, drug names in `clinic/drugs.py`.

## Tests and measurements

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m scripts.benchmark --data ..\coherent-clinical-data-csv
.venv\Scripts\python.exe scripts\cohort_sensitivity.py --release <release folder>
```

Default tests use invented fixtures. For the additional profiled-download regression
set `$env:CLINVAULT_REGRESSION_DATA='../coherent-clinical-data-csv'` before pytest.
It checks source hash prefixes, the verified answer, shift invariance and timing refusal.

## Data

Coherent Data Set, MITRE, CC BY 4.0. The data is not part of this repository.
