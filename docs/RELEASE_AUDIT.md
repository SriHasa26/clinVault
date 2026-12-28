# Release evidence · 28 December 2026

Scope is Dumroo Hackathon 2026, Problem 3, both pages of the supplied brief. The rubric allocates 25 points each to correctness and privacy, 20 to code quality and 15 each to originality and presentation. These are weights. No judge score is predicted. Codex audited code it also helped develop. This is a fresh execution and code review, not external certification.

## Requirement-to-evidence matrix

Paths in the implementation column are relative to clinic unless specified. Tests are under tests/.

| Requirement | Implementation | Evidence | Result | Limitation | Status |
|---|---|---|---|---|---|
| Load four files into one store | ingest.py, pipeline.py | Clean run, test_ingest.py | 1,891,032 records reconciled in DuckDB | Requires named columns and readable CSV | PASS |
| Account for every removal and rejection | pipeline._reconcile, _write_audit, rules.py | Checked all 45,990 logged events against fixed actions, reasons and record ranges | 1,249 distinct terminal removals, no official rejects | Source positions are private | PASS |
| Dates, repeats, blanks, ownership | normalize.py, ingest.py | test_normalize.py, test_release.py | Written days preserved, duplicate removed, unknown patient and impossible date rejected, missing age excluded | Calendar days drive eligibility, clock values are not used | PASS |
| Generic drugs | drugs.ingredients_for, normalize.drug_ingredients | test_labs_and_drugs.py and release rules | No unmapped official rows | Finite dictionary, unfamiliar drugs flagged | PASS |
| One unit per lab and rule impact | labs.py, normalize.observations, docs/UNIT_MAPPINGS.md | test_labs_and_drugs.py and manifest | 14,670 relabels, 25,546 inferred, zero declared conversions in download | Inference can be wrong, unmapped tests use modal unit | PASS |
| Official research criteria | research.py, normalize.first_use, verify/reference.py at project root | test_research.py, test_official.py, clean verify | 66 distinct patients, exact set agreement | Two implementations share a specification | PASS |
| Configurable data folder, different patients | __main__.py, RunConfig | test_release.py and alternate browser session | Alternate 31-person dataset returned 10. Separate small answer withheld | Public per-file totals limited to reviewed input | PASS |
| Stable replacement, no identifying outputs | privacy.py, pipeline._tokenise, normalize.redact_text | test_privacy.py, test_api.py, leak scan | 244,966 index entries checked against 374,210 values, planted identifier redacted | Detection depends on known fields and matching rules | PASS |
| Aggregate queries by diagnosis, drug or lab | api.py, research.compile_query | test_research.py, test_api.py, Studio smoke | Structured filters, no row endpoint | No arbitrary SQL or OR | PASS |
| Refuse small counts and explain combined queries | ledger.py, docs/THREAT_MODEL.md | test_firewall.py, temporal variant, concurrency and restart checks | Suppressed zero through nine, protected complements and both one-sided differences | Pairwise checks leave higher-order inference | PASS |
| Three or more executed bad inputs | demo.laboratory | CLI and recorded Defense Lab | Unknown reference, impossible date and wrong unit rejected. All 15 checks passed | Synthetic lab is bounded | PASS |
| Shift dates consistently, optional bonus | privacy.date_offset, normalize.shift_dates | test_shift.py and opposite-shift rebuild | Same member set, same per-person offset on retained dates | Birth is removed, intervals remain | PASS |
| Original feature and motivation | ledger.py, receipts.py, demo.py | Timing attack refused, browser receipt download and hash check | Near-neighbor disclosure motivated ledger, receipt omits intermediate counts | Checksums do not authenticate | PASS |
| Setup and one-command processing | README.md, pyproject.toml | Fresh Python 3.13.2 environment, wheel install and CLI run | All seven local assets present | Windows tested, other OS unverified | PASS |
| Short demonstration | demo.py, DEMO_SCRIPT.md, release video | Clean CLI, Edge workflow | Answer, membership comparison, bad inputs and refusal demonstrated | Silent captions, separate narration script | PASS |
| Single-page design, limitations, exclusions and AI usage | CLINVAULT_DESIGN_AND_AI_LOG.pdf, docs/AI_LOG.md | PDF page count and visual render | One page including actual correction history | Planning attribution supplied by owner | PASS |
| Synthetic only, no secrets or data in submission | .gitignore, release allowlist | History filename and credential-pattern review, archive inventory | No source dataset, credentials, state or ledger included | Pattern checks are not proof against every secret | PASS |

## Reconciliation and semantics

| Source | Read | Kept | Removed | Rejected |
|---|---:|---:|---:|---:|
| patients.csv | 3,539 | 3,539 | 0 | 0 |
| conditions.csv | 35,874 | 35,874 | 0 | 0 |
| medications.csv | 371,210 | 371,210 | 0 | 0 |
| observations.csv | 1,480,409 | 1,479,160 | 1,249 | 0 |
| Total | 1,891,032 | 1,889,783 | 1,249 | 0 |

All four SHA-256 values matched after the run. Other events included 70 stops before start cleared, 2,222 after-death flags retained, 2,144 opaque values and 89 rare text values blanked. Event counts overlap. Do not subtract them from retained totals. Operator manifests and reason logs are private. Quality accounting is computed for every release. Only the dashboard projection in evidence.accounting checks official hashes and small nonzero cells.

The independent CSV reader imports no production logic. It separately computes any-date SNOMED 44054006, earliest metformin START, completed age at least 18, and strictly later LOINC 4548-4 above 5.7%. It uses Decimal for values. SQL uses double precision without display rounding. Shared assumptions include the drug vocabulary, ranges and date interpretation. The alternate test uses opposite timezone offsets, exact birthdays, 39 mmol/mol, a same-day result, equality, blank, duplicate, impossible date and missing reference. Of 17 observations, 13 were retained, three rejected and one removed. A different tiny release did not inherit verification.

## Clean rehearsal

A temporary directory outside the repository and sync folder held a new venv, newly generated key, warehouse, history and evidence. The source-only copy excluded Git metadata. Dependencies installed from requirements.txt plus setuptools and wheel for packaging. pip check passed. The commands below use symbolic paths for the private temp root, data and source. The CLI ran from outside the source directory against the installed wheel. Timings include contention with the tests and are not benchmarks.

```powershell
py -3.13 -m venv "$root/venv"
$py = "$root/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt setuptools wheel
& $py -m pip check
& $py -m pip install --no-build-isolation --no-index .
$env:LOCALAPPDATA = "$root/state"
$env:CLINVAULT_REGRESSION_DATA = $data
& $py -m pytest -q
Set-Location $root
& $py -m clinic run --data $data --create-key
& $py -m clinic verify --data $data
& $py -m clinic demo --data $data
& $py -m clinic serve --port 8076
```

The official suite passed 176 tests in 268.74 seconds, with no failures or skips and one Starlette test-client deprecation warning. Run took 52.72 s, verify 86.94 s and demo 85.22 s. The demo measured SQL at 18.5 ms and Python at 12.01 s. Installation elapsed time was not separately recorded.

Edge at 1440 and 390 CSS pixels navigated all six modules without page overflow or observed console errors. The receipt hash matched, the downloaded fields contained only release evidence and the timing variant cleared count and receipt. The lab displayed 15 successful checks. The alternate UI showed 31 patients, balanced reconciliation, withheld public source totals and no suppressed count.

## Boundaries

The operator controls local files, state, clock and backup recovery. One publisher per warehouse is assumed. Do not expose the server on a network. No authentication, comprehensive inference defense or real-world clinical safety claim is provided. Browser storage is unused by application code. The operator must protect downloads. The API serves only fixed static assets and sanitized projections. A short identifier, unusual punctuation or unknown free text can evade a dictionary scan. Review new source vocabularies before release. See THREAT_MODEL.md for operational risks.
