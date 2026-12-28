# AI usage log

Newest entries at the bottom. Record what was asked, what came back, what was wrong and
what was changed. The author should add their own review notes in their own words.

## 2026-12-28, Milestone 1 (Claude Code, Claude Sonnet 5.6)

**Before this session:** `design.md` already existed. The owner reports ChatGPT planning and architecture guidance. Exact authorship of the initial file was not separately established.

**Used for:** reading the problem statement and design, creating the venv and Git
repository, writing and running `scripts/profile_data.py`, its test, `.gitignore` and
these documents.

**Data exposure:** the assistant saw CSV headers, aggregate counts, drug names, clinical
codes and code descriptions. No patient row, name, address or ID was printed to it.

**What the assistant or tools got wrong, and the change**

| Issue | Change |
|---|---|
| First version of the profiler hid patient counts 1 to 9 but printed zero | Now hides 0 to 9, matching the planned query refusal |
| Substring leak check reported 22 identifier hits | Followed up: all inside long ECG payloads, none a whole word |
| First environment check ran on a different Python (3.14) than the one chosen | Project venv created explicitly with 3.13 |
| DuckDB `date_sub('year')` gives the wrong age around 29 February | Found by testing synthetic dates; explicit rule adopted |

**Proposed by the assistant, awaiting the author's decision:** D1 to D5 in
`IMPLEMENTATION_PLAN.md`.

**Not yet done:** no pipeline code, no research answer computed.

## 2026-12-28, Milestone 2 (Claude Code, Claude Sonnet 5.6)

**Used for:** tests first, then the pipeline in `clinic/`, running it on the official data,
cross-checking the output, and the documents.

**Author's corrections to the assistant's Milestone 1 proposals**

| Proposal | Author's decision |
|---|---|
| Correct the swapped units | Only after verifying against clinical codes; quarantine uncertain values |
| Judge future dates against `--as-of` | Also record the effective date in a manifest |
| Dashboard last, if the backend passes by 3 PM | Backend ready by 8 to 9 AM; do not leave the frontend decision that late |

**Data exposure:** the assistant saw aggregate counts, clinical codes, value ranges and
rule counts. Public drug codes, brand names and LOINC codes were sent to RxNav and the NLM
lookup service. No patient record was sent anywhere or printed.

**What the assistant got wrong, and the change**

| Issue | How it was found | Change |
|---|---|---|
| Code check rejected 69,531 valid `QALY`, `DALY` and `QOLS` rows. All 97 tests passed and row accounting balanced | The rejected count equalled the number of blank-encounter rows | Local mnemonic codes accepted; tests added |
| Proposed globulin = protein − albumin as evidence for the unit fix | Measured: correlation 0.006 | Recorded as not supporting; rule rests on reference intervals |
| First unit query used syntax DuckDB 2.0.1 does not support | First test run | Rewritten |
| Leak scan took 51 of 71 seconds | Stage timings | Addresses indexed by first word; 3 to 4 seconds |
| Test loader did not register the module before running it | Test failure | Fixed in the test |

**Added by the assistant beyond what was asked, for the author to accept or reject:**
redaction of text values shared by fewer than 10 patients, descriptions published only when
10 or more patients share them, age stored only at first drug use and capped at 90, and
refusal to write into OneDrive or a Git repository.

**Not yet done:** query API, independent verifier. The cohort figure from
`scripts/cohort_sensitivity.py` is provisional.

## 2026-12-28, Milestone 3 (Claude Code, Claude Sonnet 5.6)

**Used for:** the query engine, API, reference engine, date shifting and their tests.

**Author's decisions on Milestone 2**

| Item | Decision |
|---|---|
| Rounding converted HbA1c to one decimal | Rejected: compare at full precision, round only for display |
| Unit corrections | Separate verified conversions from inferred label corrections |
| Other six deviations | Approved |

**Mistakes made by the assistant, with the correction and the test that guards it**

| Mistake | Correction | Regression test |
|---|---|---|
| Milestone 2: code check rejected 69,531 valid `QALY`, `DALY`, `QOLS` rows while all tests passed | Local mnemonic codes accepted | `test_local_mnemonic_observation_codes_are_kept` |
| Milestone 2: converted HbA1c rounded to 1 decimal, so 39 mmol/mol (above 5.7 %) became exactly 5.7 and was not counted. A test asserted the wrong value | Master equation, no rounding | `test_units_are_normalised`, cohort cases 13 and 14 |
| Milestone 2: inferred unit corrections were labelled like ordinary conversions | `unit_status` and a separate rule id | `test_units_are_normalised` |
| First plan for complement suppression (drop one criterion) would have refused the official question | Anchor on the population and the official answer | `test_queries_close_to_the_published_answer_are_refused` |
| A tamper test altered a patient outside the cohort and so tested nothing | Alters a known member | `test_verification_status_is_reported_and_disagreement_blocks_answers` |

**Result checks:** the Milestone 2 figure was provisional. The reference engine, written from
`RESEARCH_CONTRACT.md` and importing only the standard library, returned the same members as
the SQL engine on the official data. Both were written by the same assistant from the same
contract, so agreement does not prove the contract reads the question correctly. **The author
should check that document.**

**Choices made by the assistant, for the author to accept or reject:** the two-anchor release
rule, offsets of 1 to 365 days either way, no diagnosis-age or calendar filters, and the
author-facing form of the refusal message.

## 2026-12-28, Milestone 4 (OpenAI Codex)

Claude Code stopped after extracting the synthetic builder. Codex reviewed the
uncommitted extraction at 0ca268c, kept it and verified 155 baseline tests.
Codex wrote the ledger tests, SQLite implementation, opt-in receipts, isolated
demo, additional regressions and documentation. No new dependencies or frontend.

The previous symmetric difference could miss a small directional difference when
the other side was large. Both directions now have separate checks. The original
receipt plan included intermediate stages. We dropped them because subtraction
could expose a small change. Output metadata alone could survive edits to a
warehouse. Verification now binds the database bytes and canonical question as
well. Older successful status files need a fresh verification.

The local demo reconciled all four files and returned 66 with exact Python/SQL
agreement and identical shifted membership. The timing variant was refused and
all 15 synthetic checks passed. One run measured 17.746 s for the pipeline,
15.5 ms for SQL and 7.59 s for Python. These are single measurements.
With CLINVAULT_REGRESSION_DATA enabled, pytest passed 173 tests in 127.91 s,
zero failures or skips, one existing Starlette test-client deprecation warning.
The expected count is a test assertion only. Pairwise history still leaves the
composition and operational risks described in THREAT_MODEL.md.

## Milestone 5 · 28 December 2026 · OpenAI Codex

The author approved a six-module dashboard and specified the Porcelain & Lavender
override. Codex implemented the local HTML, CSS, SVG and JavaScript modules,
FastAPI integration, reviewed aggregate projection, CLI evidence export and tests.
The supplied material contained design text only. The shield, helix and layout
were composed locally from that direction.

The first render had inconsistent metric card heights from a sibling margin rule.
After converting the lab table to stacked mobile rows the clipped column headers
still extended the page by 39 pixels. Scoping the margins and constraining the
hidden headers fixed these. The first keyboard test targeted a text span and timed
out. Retesting the actual anchor with Enter worked. Edge showed zero page overflow
across all six routes at 390, 1024 and 1440 pixels. No console errors appeared
during the final workflow. Official execution returned 66 with matching checksum.
Removing the timing constraint withheld the count and cleared the receipt.

The official-data suite passed 175 tests in 196.17 seconds with one existing
Starlette warning. The isolated CLI recorded 15 passing checks. The lab displays
recorded matches, not a live simulation. Browser checks used local headless Edge
with Playwright and do not constitute a full accessibility audit.

## 2026-12-28, Milestone 6 (OpenAI Codex)

The owner identifies ChatGPT as the planning, architecture, milestone prompting and
reported-results review assistant. The earlier Claude Code entries describe the
initial clinical implementation. The recovery and release commits document subsequent
Codex work. Git establishes file changes, not independent proof of tool attribution.

Codex reread the brief and implementation, rehearsed a clean installation, built a
wheel, wrote an alternate-folder regression and prepared the one-page PDF,
walkthrough, evidence matrix, README and interview guide. The review found that
the old package metadata did not explicitly ship the dashboard, a test implicitly
required a Git checkout, and saved verification metadata was trusted too broadly.
The release lists packages and assets, tests an explicit temporary repository,
validates checksummed verification evidence and publishes it atomically. The CLI
now withholds answers on disagreement and avoids printing private output paths.
Server access logging was disabled to avoid copying untrusted URL text into logs.

The clean suite passed 176 tests with one existing warning. Edge exercised both
the official and alternative datasets. The silent recording uses real interface
actions and added captions. No human review or independent certification is implied.
See RELEASE_AUDIT.md for the evidence and residual risks.

## Milestone 8 · Intro controls and AI Research Copilot

Codex removed the bottom film controls and added keyboard shortcuts. The film, discovery experience, query engine, ledger and receipt issuance were unchanged. Added a local question parser, an opt-in OpenAI-compatible adapter, an interpretation-only route and a definition-only route for the official question. The UI requests confirmation before execution and clears it after edits.

Provider tests used mocked HTTP responses, including timeout, malformed output and altered criteria. No live provider key was configured. Real Edge runs used the offline path and checked confirmation, released receipts and count-free refusal against the reviewed release. The limited grammar can reject valid paraphrases. A researcher should inspect each interpretation before submitting it. The local service remains unauthenticated.
