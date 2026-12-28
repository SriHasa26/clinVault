# Acceptance criteria

Each item needs a test or a command whose output shows it. Nothing is ticked until run.
Checked through Milestone 4 (28 Dec 2026). See tests/test_firewall.py and the demo. S4 is in `QUERY_API.md`.

## Research question

- [x] R1 Diabetes is SNOMED 44054006 from any date.
- [x] R2 First metformin date is the earliest START calendar date of any metformin row.
- [x] R3 Age is completed years on that date, 18 or over; 29 February counts from 1 March.
- [x] R4 HbA1c is LOINC 4548-4, strictly above 5.7 % (5.7 does not count).
- [x] R5 The test is on a strictly later calendar day (same day does not count).
- [x] R6 Patients are counted once.
- [x] R7 SQL and independent Python answers match on the real data and on fixtures.
- [x] R8 The answer is the same with date shifting on and off.
- [x] R9 No patient ID or answer appears in source code.

## Ingestion and normalization (mandatory)

- [x] N1 All four files load with one command and a `--data` option.
- [x] N2 Every removed or rejected row has a reason; rows in = kept + removed + rejected.
- [x] N3 Rows affected are reported per rule.
- [x] N4 Dates are ISO calendar dates, unchanged under any machine time zone.
- [x] N5 Drugs have generic ingredient names; unmapped ones are reported.
- [x] N6 Each lab code has one unit; unknown units are rejected.
- [x] N7 Every record belongs to a known patient.
- [x] N8 Source files are unchanged (SHA-256 before and after).

## Privacy

- [x] P1 No name, address or original ID in the database, report, log, receipt, API
      response or error message.
- [x] P2 The same input and key give the same tokens; a different key gives different ones.
- [x] P3 Counts 0 to 9 are refused without the number, and so are complements of 1 to 9.
- [x] P4 A differencing pair is refused, including after a restart.
- [x] P5 Receipts reveal no suppressed value, directly or by subtraction.
- [x] P6 No API route returns a row.
- [x] P7 Dataset, database, key and ledger are ignored by Git.

## Bad inputs (at least three required)

- [x] B1 HbA1c in the wrong unit
- [x] B2 Impossible or malformed date
- [x] B3 Unknown patient
- [x] B4 Single-patient query
- [x] B5 Differencing pair
- [x] B6 SQL text in a query parameter
- [x] B7 Missing file or column

## Submission

- [ ] S1 Fresh venv, install and run following only the README.
- [x] S2 One `demo` command answers the question and shows the bad inputs.
- [ ] S3 One page: design, limits, what was left out, AI log.
- [x] S4 Written explanation of handling several queries that reveal one person.
- [ ] S5 Demo recording. No data or key in the submission.

## Milestone 5 dashboard

- [x] Root, local assets, API compatibility, unavailable dataset and restricted files
      checked in tests/test_dashboard.py and tests/test_api.py.
- [x] Defense evidence missing, invalid, stale and valid states checked.
- [x] Official execution, receipt checksum and download, refusal without result,
      invalid diagnosis, form restore and keyboard navigation exercised in Edge.
- [x] All six modules rendered at 390, 1024 and 1440 CSS pixels without page overflow.
- [x] Official-data regression suite passed including the 173 prior tests.
