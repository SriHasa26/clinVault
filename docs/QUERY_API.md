# Query API

`python -m clinic serve` listens on `127.0.0.1:8000`. Interactive documentation is at `/docs`
(the browser fetches that page's scripts from a public CDN). There is no login.

| Route | Returns |
|---|---|
| `GET /health`, `GET /ready` | liveness; whether a release is loaded and date-shifted |
| `GET /summary` | population, and the diagnoses, drugs and tests shared by 10 or more patients |
| `POST /query` | one count, or a refusal |
| `GET /research-question` | the official question as an ordinary query, its answer, verification state |
| `GET /verification` | `not_run`, `verified` or `failed` for this release |
| `GET /quality` | rule version, source checksums, rows per rule (1 to 9 shown as `<10`) |

## A query

```json
{
  "diagnoses": ["44054006"],
  "drug": {"ingredient": "metformin", "min_age": 18},
  "labs": [{"code": "4548-4", "unit": "%", "operator": "gt", "value": 5.7,
            "timing": "after_first_use"}]
}
```

All criteria must hold. Unknown fields are rejected.

| Field | Allowed |
|---|---|
| `diagnoses` | up to 5 codes, any date |
| `drug.ingredient` | generic name, lower case |
| `drug.min_age`, `drug.max_age` | 0 to 90 at first use; 90 means 90 or older |
| `labs` | up to 3; each needs `code`, `unit`, `operator`, `value` |
| `operator` | `gt`, `ge`, `lt`, `le`, `eq` |
| `timing` | `any_time`, `after_first_use`, `on_or_after_first_use`, `before_first_use` |

A unit that differs from the stored unit matches nothing.

## Can answer

- How many patients have a diagnosis, or several together.
- How many were ever prescribed an ingredient, by age at first use.
- How many had a result above or below a value, before or after first use of a drug.
- Any combination of the above.

## Cannot answer

| Question | Why |
|---|---|
| Anything about calendar years or periods | dates are shifted, and no date filter exists |
| "Either A or B", "without X" | only AND |
| Age at diagnosis, or age today | only age at first drug use is kept |
| Counts by sex | stored, but no filter yet |
| Averages, trends, distributions | counts only |
| Two drugs together, or a drug sequence | one drug per query |
| Time windows such as "within 90 days" | not implemented |

## When an answer is refused

A count requires at least ten patients. Against every prior release, both one-sided
differences must be empty or contain at least ten patients. The initial history includes
the population and the official answer when safe. Every refusal uses the same reason.

Why the second total matters: asking the official question without "after first use" matches
almost the same patients. Publishing both would isolate the few in between, so it is refused.

## Limits

- Pairwise comparisons leave multi-query composition risks. See THREAT_MODEL.md.
- A refusal is itself information. Repeated probing can learn something from which queries
  are refused.
- Counts are exact. There is no added noise, rate limit or audit of who asked.

## Frontend contract for Milestone 4

Use GET /summary for patients (nullable), date_shifted, as_of, diagnoses,
drug_ingredients and lab_tests. GET /quality provides row_accounting_reconciles,
leak_scan_passed, sources and rows_affected_per_rule (numbers or the string "<10").
GET /ready indicates dataset loading only. GET /verification concerns only the
official question. Treat missing or legacy evidence as unverified.

POST /query?receipt=true returns the answer directly. GET /research-question?receipt=true
wraps it under result with question, query and verification. Without the flag the
original answer shape remains unchanged.

- HTTP 200 with released=true includes count and caveats. The optional receipt contains
  id (UUID), query (defaults explicit, duplicate criteria removed, arrays sorted),
  count, dataset (SHA-256 source and settings fingerprint), normalization and policy
  versions, timestamp (UTC), duration_ms (query through privacy check), decision
  ("released"), verification ("verified" or "not_run"), provenance (engine, as_of,
  date_shifted) and checksum. Only an exact canonical official question with matching
  evidence qualifies, even if another query finds the same people.
- Checksum is SHA-256 over UTF-8 Python json.dumps of the remaining fields with
  sort_keys=True, separators=(",", ":") and default ASCII escaping. Preserve Python
  float formatting when checking. This detects accidental edits. Anyone can recompute
  it, so it provides no signature or authentication.
- HTTP 200 with released=false includes only reason alongside the flag. Clear any
  previous result. Never render a refusal as zero. HTTP 422 indicates invalid input,
  409 a failed verification and 503 unavailable data or privacy storage. Errors use
  an error string. Validation may include details with field and problem.
- The demo emits a standalone JSON line with defenses mapping fixed check labels to
  booleans. Import this line locally for a future lab view. True means the check passed.
  The temporal variant outcome is printed separately for the chosen dataset.
  No HTTP endpoint starts the destructive synthetic corruption test or resets history.

## Dashboard additions

GET /quality includes dataset and accounting. Accounting is null except for the
reviewed public source hashes and no small nonzero rule or accounting cells.
GET /verification may include stale=true or verified engine timings in seconds.
Receipt responses also carry canonical_payload, the checksum input serialized by
Python to preserve numeric formatting. The browser verifies SHA-256 and matches
fields before download. No receipt or payload is returned on refusal.

GET /defenses is read-only. State is missing, invalid, stale or current. Only
current reports include executed, seconds, refused (timing variant) and checks
in clinic.evidence.CHECKS order. The fixed list excludes user-supplied labels.
A checksum detects accidental corruption. It assumes trusted local storage.
