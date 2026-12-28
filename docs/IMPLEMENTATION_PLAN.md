# Implementation plan

Deadline: **28 Dec 2026, 7:00 PM IST**. Written at about 00:35 IST the same day.
`design.md` is the design; this file adds order, layout and what profiling changed.

## Layout

```
clinvault (clinical-platform/)
  clinic/
    __main__.py     CLI: run, serve, verify, demo
    ingest.py       read the four files as text, validate headers, hash inputs
    normalize.py    dates, duplicates, units, text values, rejection log
    rules.py        every rule id, action and reason
    drugs.py        reviewed ingredient and brand mapping
    labs.py         approved unit mappings
    pipeline.py     stages, row accounting, manifest, atomic publication
    privacy.py      HMAC tokens, date shift, column allow-list, leak scan
    research.py     Pydantic query model -> parameterised SQL, release rule
    verification.py SQL engine against reference, before and after shifting
    ledger.py       persisted differencing checks
    receipts.py     released result and checksum only
    demo.py         isolated verification and synthetic defenses
    api.py          FastAPI, counts only
  verify/
    reference.py    stdlib-only recalculation; imports nothing from clinic
  scripts/profile_data.py
  tests/            synthetic fixtures generated in temporary folders
  docs/
```

A file is created when it has real content. No base classes, plug-ins or ORM.

## Data flow

1. Load into an **in-memory** DuckDB as text. Raw identifiers are never written to disk.
2. Normalize in SQL. Every removed, rejected, corrected or flagged row gets a
   `(file, row number, rule)` log entry with no raw values.
3. Compute age at first drug exposure from original dates.
4. Tokenise and shift. Write only allow-listed columns to `clinic.duckdb`.
5. Scan every output for original identifiers. A hit deletes the output and fails.
6. Write `report.md` with rows affected per rule and reconciliation
   (rows in = kept + removed + rejected).

The key lives outside the warehouse. Persistent SQLite files live in warehouse/ledger,
with initialization markers in the warehouse root. Both default outside the repository.

## Privacy design points beyond `design.md`

- **Release rule:** refuse when a result differs by 1 to 9 patients from the population or
  from the official research answer, both public by design.
- **Receipts** omit all intermediate counts. See QUERY_API.md for the released fields.
- **Ledger** serializes membership comparisons and updates with BEGIN IMMEDIATE.
  See THREAT_MODEL.md for scope, recovery and remaining risks.
- Query parameters are bound, never concatenated into SQL.

## Order of work

| # | Milestone | Content | Target finish (IST) |
|---|---|---|---|
| 1 | Profiling and foundation | this milestone | done |
| 2 | Pipeline | ingest, normalize, de-identify, leak scan, report, `run` command | done |
| 3 | Query and proof | engine, API, small-count and complement refusal, reference engine, date shifting | done |
| 4 | Self-attack (implemented) | ledger, differencing attacker, receipts, bad inputs, `demo` command | 13:00 |
| 5 | Dashboard | Six local modules, evidence contracts and browser checks | Complete |
| 6 | Submission audit | One-page design and limits, clean-folder rehearsal | Pending approval |
| 7 | Record demo and submit | buffer included | 18:00 |

The approved Milestone 5 brief supersedes the original optional dashboard schedule.

## Decisions (approved 28 Dec; D2 conditionally, D4 with a manifest entry, D5 earlier)

| # | Question | Recommendation |
|---|---|---|
| D1 | Medication stop before start (70 rows). `design.md` says reject | Keep the row, blank the STOP, log it. The start date is still valid, and rejecting could move a first metformin date on another folder |
| D2 | Swapped protein and globulin units (25,546 rows) | Correct them with the two code-specific rules and report counts |
| D3 | ECG payloads | Exclude from output, logged as removed |
| D4 | "Future" date | Later than the date the run is told to use (`--as-of`, default today), so reruns are repeatable |
| D5 | Dashboard against `design.md` | Superseded by the approved Porcelain & Lavender interface |

## Risks

| Risk | Mitigation |
|---|---|
| Another folder has different units, drug names or bad dates | Rule-based, reject or flag unknowns, fixtures for each |
| Under 4 GB of free RAM (2 GB observed) | DuckDB memory limit and temporary spill directory |
| Profiling took about 8 minutes, so the pipeline may be slow | Time it in Milestone 2; select only needed columns |
| Project folder is inside OneDrive | Write key, database and ledger to a local path; ask the author to check sync |
| DuckDB 2.0.1 is a new major version | Pin it, test behaviour rather than assume it |

## Known limits

- The ledger compares pairs of queries; three or more combined can still isolate someone.
- A refusal can itself leak information.
- Date shifting keeps the gaps between events and does not hide age over 89.
- The independent verifier and the pipeline have the same author and the same reading of
  the question. Agreement does not prove that reading is right.
