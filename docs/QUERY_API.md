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

A count is released only if it is 10 or more **and** its set of patients does not differ by 1
to 9 from either total that is public by design: the whole population, and the official
research answer. The refusal message is the same in every case and carries no number.

Why the second total matters: asking the official question without "after first use" matches
almost the same patients. Publishing both would isolate the few in between, so it is refused.

## Limits

- Only those two totals are anchors. Two other queries can still be subtracted from each
  other. The query ledger planned for Milestone 4 addresses that; three or more queries
  combined will remain a risk even then.
- A refusal is itself information. Repeated probing can learn something from which queries
  are refused.
- Counts are exact. There is no added noise, rate limit or audit of who asked.
