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
    receipts.py     suppressed funnel and proof data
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

The HMAC key and the ledger live outside the output folder and outside the repository.

## Privacy design points beyond `design.md`

- **Release rule:** refuse when a result differs by 1 to 9 patients from the population or
  from the official research answer, both public by design.
- **Receipts** show suppressed funnel steps, rule version, code version and input file
  hashes, so a reader can check what produced a number. They must not reveal a hidden
  step by subtraction. They are tamper-evident only if signed; they are not a
  cryptographic proof of correctness.
- **Ledger** stores patient token sets, so it is as sensitive as the database. It takes a
  lock around check-then-record.
- Query parameters are bound, never concatenated into SQL.

## Order of work

| # | Milestone | Content | Target finish (IST) |
|---|---|---|---|
| 1 | Profiling and foundation | this milestone | done |
| 2 | Pipeline | ingest, normalize, de-identify, leak scan, report, `run` command | done |
| 3 | Query and proof | engine, API, small-count and complement refusal, reference engine, date shifting | done |
| 4 | Self-attack | ledger, differencing attacker, receipts, bad inputs, `demo` command | 13:00 |
| 5 | Submission core | README, one-page design and limits, AI log, clean-folder rehearsal | 15:00 |
| 6 | Dashboard (optional) | only if 1 to 5 pass the acceptance criteria by 15:00 | 17:00 |
| 7 | Record demo and submit | buffer included | 18:00 |

The dashboard is the first thing to cut. `design.md` lists a custom UI as not scored.

## Decisions (approved 28 Dec; D2 conditionally, D4 with a manifest entry, D5 earlier)

| # | Question | Recommendation |
|---|---|---|
| D1 | Medication stop before start (70 rows). `design.md` says reject | Keep the row, blank the STOP, log it. The start date is still valid, and rejecting could move a first metformin date on another folder |
| D2 | Swapped protein and globulin units (25,546 rows) | Correct them with the two code-specific rules and report counts |
| D3 | ECG payloads | Exclude from output, logged as removed |
| D4 | "Future" date | Later than the date the run is told to use (`--as-of`, default today), so reruns are repeatable |
| D5 | Dashboard against `design.md` | Keep it last and optional |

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
