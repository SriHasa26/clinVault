# Design: Mini Clinical Data Platform (Dumroo Hackathon, Problem 3)

Deadline: 28 Dec 2026, 7:00 PM IST.

## Intent
Turn four raw CSV files into one clean, private dataset that researchers can query, and place in the top 10.
Everything must be small enough for the author to explain and change live in 15 minutes.

**Theme: a platform that attacks itself.** It does not only refuse small counts. It also tries to get around
its own refusals and shows what happens.

## Scoring map
| Criterion | Points | What earns it |
|---|---|---|
| Data correctness | 25 | Explicit rules, row counts per rule, a second independent implementation |
| Privacy and safety | 25 | De-identification, leak scan, small-count refusal, query ledger, bad input tests |
| Code quality | 20 | Small modules, type hints, tests, one-command run |
| Original thinking | 15 | Differencing attacker and ledger, safe answer receipts |
| Demo and AI log | 15 | One `demo` command, `AI_LOG.md` written as we go |

## Approaches
| Option | Trade-off |
|---|---|
| **DuckDB and Python (chosen)** | Reads 1.48M rows quickly, one file, no server. Rules are readable SQL. |
| pandas | Familiar, but higher memory use and joins that are harder to review. |
| PostgreSQL in Docker | Closer to production, but judges must install and start more. |

## Pipeline
`python -m clinic run --data <folder> --out <folder>`

1. **Ingest** the raw files into an in-memory database, so identifiers are never written to disk.
2. **Normalize** (rules below). Every rejected or changed row is logged with file, row number and reason.
3. **De-identify**, then write `clinic.duckdb` and `report.md`.
4. **Scan** every output for any original name, address or ID. Any hit fails the run.

### Normalization rules
The exact rules are confirmed after profiling the real data.

- Dates: ISO format, taken as the calendar date written in the file, with no time zone conversion.
- Exact duplicate rows: keep one, log the rest.
- Blank required field (patient, code, start date): reject. Blank stop date: keep, meaning ongoing.
- Unknown patient: reject.
- Impossible date (before birth, in the future, stop before start): reject. Records dated after death are flagged, not rejected.
- Drug names: map each description to its generic ingredient; keep the RxNorm code.
- Units: one canonical unit per LOINC code with an explicit conversion table (HbA1c: `% = mmol/mol / 10.929 + 2.15`). Unknown unit: reject.
- Text lab values stay as text and are never compared as numbers.

## Privacy
- Names, addresses and ID numbers become stable tokens made with a keyed hash (HMAC). The key stays local and is never submitted.
- The rejection log and error messages use file and row number only, never a raw value that identifies someone.
- **Date shifting:** one offset per patient, applied to every date including birth and death.
- Age at each prescription is calculated from the original dates before shifting. Otherwise leap years could move a patient across the age 18 line.

## Query API
FastAPI, with its built-in `/docs` page as the interface. A query is a set of criteria: diagnosis code,
drug ingredient, lab test and threshold, "after first use of a drug", minimum age. New research questions
should need new parameters, not new code.

- Returns counts only. A count under 10, including zero, is refused without revealing the number.
- **Query ledger:** remembers which patients each answered query matched, and refuses a new query if the
  difference from an earlier one is between 1 and 9 patients. One shared ledger, saved on disk, so a restart
  does not reset it.
- **Answer receipt** includes the released answer and provenance. Intermediate counts
  are omitted because a difference between large stages may expose a small cohort.

## Proof
- **Research question:** answered through the API, then recalculated by a separate plain-Python script that
  reads the raw files and shares no code with the pipeline. The two must match.
- **Shift invariance:** the answer is identical with shifting on and off.
- **Attacks and bad inputs**, on tiny synthetic fixtures: wrong unit, impossible date, unknown patient,
  single-patient query, differencing pair. One `demo` command runs them all.

## Not building, and why
- The initial plan deferred the web interface. Milestone 5 subsequently added a local dashboard.
- Login and roles: not asked.
- Differential privacy: stronger, but hard to explain and it would change the exact count.
- An LLM for querying: adds an API key and unpredictable answers.

## Known limits
- The ledger compares pairs of queries. A chain of three or more can still isolate someone.
- A refusal can itself hint at something about earlier queries.
- Date shifting hides exact dates but keeps the gaps between events.

## Submission
Code, README with setup steps, one-page design and limits note with the AI log, short demo recording.
The data and the key are never included.
