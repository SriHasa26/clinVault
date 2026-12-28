# ClinVault

**Dumroo Hackathon 2026 · Problem 3 · Mini Clinical Data Platform**

ClinVault converts four synthetic clinical CSVs into a private, reconciled DuckDB release. Researchers can ask structured questions and receive aggregate counts. The original files stay local.

> How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?

**66 patients** on the official download. DuckDB and an independent Python reader matched on exact membership. Applying a secret per-patient date shift changed no members. Other folders can yield a different count or a refusal.

[One-page design and AI log](CLINVAULT_DESIGN_AND_AI_LOG.pdf) · [Detailed AI log](docs/AI_LOG.md) · [Evidence matrix](docs/RELEASE_AUDIT.md) · [Demo script](DEMO_SCRIPT.md) · [Finalist preparation](FINALIST_PREPARATION.md)

The submission ZIP also includes **ClinVault_Demo.webm**, a silent, captioned screen recording. Open it in Edge or Chrome.

## Run it locally

Tested on Windows 11 with Python 3.13.2, PowerShell and Edge. Use a current browser, local disk space for two builds and a private writable temporary directory. The first install needs access to Python packages. The dashboard has no build step or remote runtime services. Extract the entire project before running commands.

Use the **Download the data** link on page 1 of the official Problem 3 brief. Extract its four-file ZIP separately. Put `coherent-clinical-data-csv` next to the project folder or change `$data` below. The folder must directly contain `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv`. Only use synthetic data. The public AWS collection is broader than the challenge download.

From the directory containing this README in PowerShell, run

```powershell
py -3.13 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
$data = "..\coherent-clinical-data-csv"
```

**One-command judge demo**

```powershell
& $py -m clinic demo --data $data
```

This builds temporary shifted and unshifted releases, checks original CSV membership, requests a receipt, removes the timing condition and runs isolated synthetic tests. Look for both agreement flags, the released count, the refused timing variant and the Boolean defense report. Different data can legitimately change the variant decision. The synthetic lab checks wrong units, invalid dates, unknown patients, duplicate observations, identifier leakage, invalid queries, concurrent requests, restart and storage failure. No HTTP route launches attacks.

**One-command pipeline, then verification and launch**

```powershell
& $py -m clinic run --data $data --create-key
& $py -m clinic verify --data $data
& $py -m clinic serve
```

Open [ClinVault](http://127.0.0.1:8000/). Keep the terminal open. Stop with Ctrl+C. Choose Research Studio, load the official question and execute. Change timing to **At any time** and execute again. The official download produces a refusal without a count. Open Verification for the membership checks and Defense Lab for recorded outcomes.

Use the same input folder for all three data commands. Run verify and demo again to refresh evidence and use the header refresh button. Restart serve after publishing a release. The demo saves a minimal checksummed report under the local state directory. Defense Lab withholds results after 24 hours or a fingerprint mismatch. Demo uses today's cutoff and shifted dates. A custom cutoff or unshifted warehouse may therefore show stale lab evidence.

## Architecture

```text
Four CSVs ──► inspect, validate, normalize ──► derive first use and age
    │                  │                                  │
    │           row reasons and totals          shift dates, replace IDs
    │                                                     │
    │                                      reconcile, scan, publish DuckDB
    │                                                     │
    └──► independent Python reader ◄── compare sets ── SQL cohort
                                                          │
Structured FastAPI request ──► parameterized SQL ──► SQLite privacy ledger
                                                          │
                                      dashboard ◄── count + receipt or refusal
```

- `clinic/` contains ingestion, normalization, drug and unit mappings, publication, privacy, research, API, receipts and demo. `clinic/static/` contains the local interface.
- `verify/reference.py` uses only the standard library. Both engines implement the [research contract](docs/RESEARCH_CONTRACT.md).
- `tests/` includes hand-specified edge cases, integration and release tests. `scripts/` contains operator tools for profiling, timing and sensitivity checks.
- `docs/` contains the [data profile](docs/DATA_PROFILE.md), [unit decisions](docs/UNIT_MAPPINGS.md), [API](docs/QUERY_API.md) and [threat model](docs/THREAT_MODEL.md).

The pipeline treats dates as written, removes repeated rows, flags after-death events and clears invalid stops. Missing age cannot qualify. It reports rule events separately because several rules can affect one record. The manifest reconciles all compatible inputs. The public quality view limits exact row totals to the reviewed download and suppresses small nonzero rule counts. Alternative datasets still support queries and private accounting.

## API examples

Use another PowerShell window while the server runs.

```powershell
$base = "http://127.0.0.1:8000"
Invoke-RestMethod "$base/research-question?receipt=true" | ConvertTo-Json -Depth 12
$body = '{"diagnoses":["44054006"],"drug":{"ingredient":"metformin"}}'
Invoke-RestMethod "$base/query?receipt=true" -Method Post -ContentType "application/json" -Body $body
Invoke-RestMethod "$base/verification"
Invoke-RestMethod "$base/defenses"
```

The Studio has one diagnosis, drug and lab control. The API supports up to five diagnosis and three lab conditions with AND semantics. Verification applies only to the exact official query and release. Legacy verification files require a fresh verify. Failed verification blocks answers.

## Reproduce the tests

```powershell
$env:CLINVAULT_REGRESSION_DATA = (Resolve-Path $data).Path
& $py -m pytest -q
```

Set the regression variable only for the official download. Without it, tests use synthetic fixtures. An optional `& $py -m pip install .` packages the CLI and static assets. Source execution needs only requirements.txt.

## Privacy and operating limits

Removing the timing rule exposed a risk in publishing two nearby counts. The shared ledger reserves the population and safe official cohort, then refuses counts below ten and either directional difference of one through nine. A transaction serializes comparison and recording. The receipt omits intermediate counts. Its SHA-256 checksum detects edits but cannot authenticate the issuer.

Keep the default loopback binding. There is no authentication. The interface uses local assets. Optional Swagger documentation at /docs uses FastAPI's default external assets. The system is a synthetic-data prototype. Pseudonyms, date offsets and pairwise checks still permit linkage, probing and inference across multiple releases. Drug mappings are finite, prescriptions do not prove adherence and magnitude-based unit repairs remain uncertain.

State defaults to `%LOCALAPPDATA%\clinvault` on Windows. Keep the key, warehouse, ledger, markers, reports and backups private and outside synced folders. The audit log contains source record positions and fixed reasons. Never publish it. Use `--out` consistently on run, verify and serve, and `--key-file` on run and verify if overriding defaults. Do not rotate keys, change the cutoff or discard history to retry blocked queries. Pin `--as-of YYYY-MM-DD` to repeat a build with the same cutoff. Review differences across scopes before sharing results.

## Data credit

Coherent Data Set, MITRE, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as credited by the organizers. [Dataset background](https://registry.opendata.aws/synthea-coherent-data/). ClinVault normalizes, filters, pseudonymizes and shifts dates locally. No source dataset is bundled.
## Milestone 8 · AI Research Copilot

Start the existing service with `python -m clinic serve`. Open [Ask ClinVault](http://127.0.0.1:8000/#copilot). The film supports Space or K to pause and resume, arrows to seek five seconds, Home to replay and End to skip.

Copilot defaults to offline rule-based NLP. It accepts one diagnosis (type 2 diabetes, prediabetes or hypertension), one supported generic medication, age at first use and one lab comparison (HbA1c in %, total, LDL or HDL cholesterol in mg/dL). Review the displayed unit and timing. Adults means at least 18 at first use. Unspecified lab timing means any time. Use Research Studio for broader terminology. Enter aggregate questions only, without personal details.

`POST /copilot/interpret` accepts `{"question":"Count patients taking metformin"}`. It returns review, clarify or unsupported. `GET /copilot/official` supplies the official definition without calculating a result. Confirm the editable criteria to submit to the existing query and receipt endpoint. Editing resets confirmation. The UI confirmation applies to Copilot. The existing structured API remains directly callable.

### Optional provider configuration

Use a trusted OpenAI-compatible HTTPS base URL ending at the API version, with JSON object support. Set these process variables in PowerShell 7 before starting the server. Replace the example URL and model. Keep the key out of files and shell history.

```powershell
$env:CLINVAULT_LLM_BASE_URL = "https://provider.example/v1"
$env:CLINVAULT_LLM_MODEL = "your-model-id"
$env:CLINVAULT_LLM_API_KEY = Read-Host "Provider key" -MaskInput
$env:CLINVAULT_LLM_ENABLED = "true"
python -m clinic serve
```

The adapter appends `/chat/completions`. Only a vocabulary-checked question structure with symbolic slots may leave the server. Terms, codes, numbers and results stay local. The model classifies the requested filters, comparison and timing. Local validation requires agreement with the offline interpretation. Missing configuration, disagreement or provider errors fall back to offline mode. To disable, remove the environment variables and restart. No LLM is required.

Run `python -m pytest tests/test_copilot.py tests/test_api.py tests/test_dashboard.py -q` and `node --test tests/playback.test.mjs`. The optional `node tests/copilot.browser.cjs` and `node tests/copilot.browser.cjs mobile` require Playwright, Edge and the reviewed dataset running on port 8000. Each submits the official and timing-variant queries through the real ledger.
