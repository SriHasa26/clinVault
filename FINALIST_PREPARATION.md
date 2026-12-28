# Finalist preparation · 15 minutes

Spend four minutes tracing one record, five answering a new question, four making a bounded change and two checking the result. Ask the judge to clarify timing, units and the population before editing.

## Walk through the code

1. Start at `clinic/__main__.py`. Follow run to `pipeline.run_pipeline`. It stages locally and publishes through CURRENT only after checks. Run a single publisher per warehouse. The source folder is configurable.
2. `ingest.inspect` counts CSV records and checks headers with Python. DuckDB reads strings in file order. A mismatch stops publication. `normalize.py` assigns rejection reasons, flags retained rows, standardizes dates and builds drug ingredients. Look at `pipeline._reconcile` and `_write_audit`. Only terminal events belong in the conservation equation.
3. `normalize.first_use` takes MIN by person and ingredient. Age is completed years before shifting. A leap-day birthday rolls to March 1 in non-leap years. Unknown birth date fails an age bound. Age 90 denotes 90 or older. A prescription is evidence of prescription only.
4. `privacy.pseudonym` computes a keyed HMAC-SHA256 over a domain and identifier, retaining 128 bits with a type prefix. A repeated ID links under the same secret. `date_offset` derives a separate key and chooses a signed nonzero shift of at most 365 days. Retained dates move together. Birth is dropped. Time between events survives, calendar comparisons across people do not.
5. `research.RESEARCH_QUESTION` is ordinary structured input. `compile_query` combines membership predicates with AND, using bound values and fixed operator and timing maps. SNOMED 44054006 can be recorded later. HbA1c 4548-4 must exceed 5.7% after first metformin day. The IFCC example 39 mmol/mol gives 5.71972 percent. Compare before rounding. The patient table and set semantics avoid double counting.
6. `verify/reference.py:cohort` reads raw rows, finds earliest dates, uses Decimal and intersects sets. `verification.run_verification` compares both directions after tokenizing, then rebuilds with the opposite shift setting. Agreement catches implementation drift. A shared interpretation can still be wrong.
7. `api.Dataset.answer` uses DuckDB for local analytical scans. FastAPI and Pydantic constrain inputs and provide a typed request schema. `ledger.Ledger.allow` uses SQLite for durable serialized writes. A sorted token mapping makes membership comparisons efficient. The history scope includes the source, settings, key identity, policy and mapping. BEGIN IMMEDIATE covers read, comparison and update. Withhold on storage failure.
8. `receipts.issue` records only released aggregates. Canonicalization sorts and deduplicates criteria. SHA-256 covers the compact sorted payload. The browser checks the exact serialized bytes and compares fields. This provides no signature. Only the official canonical question with matching evidence gets verified status.

## Live question drills

Use a second PowerShell terminal while serve is running. Do not promise that the policy will release a result.

```powershell
function Invoke-ResearchQuestion([string]$Body) {
  Invoke-RestMethod 'http://127.0.0.1:8000/query?receipt=true' -Method Post -ContentType 'application/json' -Body $Body
}
Invoke-ResearchQuestion '{"diagnoses":["44054006"]}'
Invoke-ResearchQuestion '{"drug":{"ingredient":"metformin","min_age":40,"max_age":65}}'
Invoke-ResearchQuestion '{"labs":[{"code":"4548-4","unit":"%","operator":"ge","value":7.0}]}'
```

Read the canonical query back. Explain what a refusal means without estimating the answer. Never disable the ledger. Ask whether the judge wants a test on invented data when a real result is unavailable.

## Safe small change

For a request to support a test on the first use day only, add a new timing literal in `research.py` and a fixed equality entry in TIMINGS. Keep the drug requirement. Add the matching option to the timing map in `static/studio.js`. Before implementation, add a failing synthetic test with observations before, on and after the date. Include a timestamp with an offset. Test both shift settings and ensure the official question stays strict. Use the ordinary API release path. Custom results remain unverified.

```powershell
.venv\Scripts\python.exe -m pytest -q tests/test_research.py tests/test_api.py tests/test_firewall.py
```

## Questions to rehearse

- **Why check both directions?** Two invented groups of equal size can exchange one member. Their counts look identical while each directional difference is small. The conservative policy refuses even that case.
- **What about concurrent requests?** The second transaction sees the first committed release. In the nested 20 and 21 synthetic case only one may pass. A lost HTTP response can still consume a release.
- **Why skip an LLM?** A finite query grammar gives reproducible semantics, testable operators and no external transfer. Natural language interpretation would add uncertainty.
- **Where could the lab be wrong?** Unit mappings are finite. Inferred protein and globulin labels can misclassify a genuine extreme value. After-death events stay flagged. Text scans cannot detect all personal information.
- **What would real deployment need?** Authentication, permissions, monitored query budgets, coordinated cross-release policies, secure backups and a separate clinical and privacy review. This prototype makes no compliance claim.
