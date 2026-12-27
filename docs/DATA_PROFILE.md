# Data profile

Measured on 28 Dec 2026 from the official download. Reproduce with:

```
.venv\Scripts\python.exe -I scripts\profile_data.py --data ..\coherent-clinical-data-csv
```

A full run took about 8 minutes on the development laptop. Aggregates only; patient
counts below 10 are written as `<10`.

## Files

Row counts exclude the header. They match the problem statement, and a streaming
count with Python's `csv` module found no row with a wrong field count.

| File | Rows | Columns | SHA-256 (first 16 hex) |
|---|---|---|---|
| patients.csv | 3,539 | 25 | `74d1c883ff5642b6` |
| conditions.csv | 35,874 | 6 | `f2bf7d3ac48c8ef1` |
| medications.csv | 371,210 | 13 | `24b77210359a7a68` |
| observations.csv | 1,480,409 | 8 | `ef55fdfdb58fa4c7` |

## Schemas

Types are what DuckDB infers from the whole file. The pipeline will **not** use them:
everything is loaded as text and converted explicitly.

| File | Columns (inferred type) |
|---|---|
| patients | Id, SSN, DRIVERS, PASSPORT, PREFIX, FIRST, LAST, SUFFIX, MAIDEN, MARITAL, RACE, ETHNICITY, GENDER, BIRTHPLACE, ADDRESS, CITY, STATE, COUNTY, ZIP (text); BIRTHDATE, DEATHDATE (date); LAT, LON, HEALTHCARE_EXPENSES, HEALTHCARE_COVERAGE (number) |
| conditions | START, STOP (date); PATIENT, ENCOUNTER, DESCRIPTION (text); CODE (integer) |
| medications | START, STOP (timestamp with zone); PATIENT, PAYER, ENCOUNTER, DESCRIPTION, REASONDESCRIPTION (text); CODE, DISPENSES, REASONCODE (integer); BASE_COST, PAYER_COVERAGE, TOTALCOST (number) |
| observations | DATE (timestamp with zone); PATIENT, ENCOUNTER, CODE, DESCRIPTION, VALUE, UNITS, TYPE (text) |

## Blank values

| File | Column: blank rows |
|---|---|
| patients | DEATHDATE 2,000; SUFFIX 3,477; MAIDEN 2,424; ZIP 1,660; MARITAL 292; PASSPORT 104; PREFIX 60; DRIVERS 55 |
| conditions | STOP 22,007 |
| medications | STOP 11,819; REASONCODE and REASONDESCRIPTION 83,270 |
| observations | ENCOUNTER 69,531; UNITS 51,831 (all on `text` rows) |

No required field (patient, code, start date) is blank. No value has leading or
trailing spaces.

## Relationships

- `patients.Id` is unique and never blank.
- **Unknown patient references: 0** in all three event files.
- Patients with no rows: conditions `<10`, medications 92, observations `<10`.

## Duplicates

| Kind | Found | Decision |
|---|---|---|
| Exact duplicate rows, observations | 1,249 groups, 1,249 extra rows | Keep one, log the rest. Mostly 7 metabolic-panel codes, 177 extra rows each |
| Exact duplicate rows, other files | 0 | |
| Medications sharing patient + code + start | 8,455 groups, 8,548 extra rows | **Keep.** STOP differs in every group, so they are not duplicates |
| Observations sharing patient + code + timestamp, different value | 7,241 groups | **Keep.** Largest: LOINC 5767-9 (4,733) is one code used for two tests, "Appearance of Urine" and "Odor of Urine" |
| HbA1c sharing patient + timestamp | 1 group, same value | Exact duplicate handling covers it |

## Dates

| Column | Format | Invalid | Year range |
|---|---|---|---|
| BIRTHDATE | `YYYY-MM-DD` | 0 | 1911 to 2003 |
| DEATHDATE | `YYYY-MM-DD` | 0 | 1916 to 2021 |
| conditions START / STOP | `YYYY-MM-DD` | 0 | 1912 to 2021 |
| medications START / STOP | `YYYY-MM-DDTHH:MM:SSZ` | 0 | 1912 to 2021 |
| observations DATE | `YYYY-MM-DDTHH:MM:SSZ` | 0 | 1911 to 2021 |

The latest event date in the data is 2021-07-24.

| Logic check | Rows | Notes |
|---|---|---|
| Stop before start (medications) | 70 | 2, 5 or 6 days early. None is metformin |
| Stop before start (conditions) | 0 | |
| Start before birth | 0 | |
| Medication after death | 141 | All exactly 1 day after |
| Observation after death | 2,081 | 1 to 319 days, median 7. 1,502 are death-certificate codes |
| Death before birth | 0 | |

### Time zone trap

Converting the `Z` timestamps to India time (the development machine's zone) would move
**86,443 medication starts and 344,937 observations to the next calendar day**.

**Rule:** the calendar date is the first 10 characters of the text, checked against
`YYYY-MM-DD` and parsed as a `DATE`. Timestamps are never cast to `TIMESTAMPTZ`.

### Age trap

DuckDB's `date_sub('year', '2000-02-29', '2018-02-28')` returns **18**. By the calendar
rule the person is still 17. `date_diff('year', ...)` counts year boundaries and is also
wrong (it says 18 on the day before a June birthday).

**Rule:** `year(d) - year(b) - ((month(d), day(d)) < (month(b), day(b)))`. A 29 February
birthday therefore counts from 1 March in non-leap years. This is a stated choice.

On this download, the number of metformin starters under 18, aged 17, aged 18, or born
on 29 February is below the reporting threshold in each case. The real data does not
exercise these rules, so synthetic fixtures must.

## Diabetes (SNOMED 44054006)

Described as `Diabetes`: 382 rows, 382 patients, all with blank STOP.

Related codes that must **not** be counted: `15777000` Prediabetes (1,516 patients),
several "due to type 2 diabetes" complications, and `427089005` Diabetes from Cystic
Fibrosis. The definition uses the exact code, never a text search.

## Metformin

| RxNorm | Description | Rows | Patients |
|---|---|---|---|
| 860975 | 24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet | 28,065 | 215 |

It is the only metformin code. A search for common brand and combination names found
nothing else. All its rows carry reason code 44054006.

**Normalization strategy**

- Ingredient comes from the description: a case-insensitive whole word `metformin`
  catches every strength, form and combination product that names it.
- A short reviewed table maps brand-only names (for example Glucophage) to ingredients,
  because another folder may contain them.
- Combination products yield a list of ingredients per row.
- Keep the RxNorm code and original description. Anything unmapped is flagged.
- No RxNorm code is hardcoded in the research query.

The file has 161 codes and 164 descriptions. Codes 1000126, 1049221 and 583214 each have
two spellings that differ only in letter case. Some descriptions are brand or pack names
with no ingredient (`Camila 28 Day Pack`, `Yaz 28 Day Pack`, `Verzenio`), so the general
mapping needs a reviewed table.

## HbA1c (LOINC 4548-4)

| Property | Value |
|---|---|
| Rows | 31,234 |
| Unit | `%` only |
| Format | one decimal (`N.N`), all numeric |
| Min / median / max | 2.3 / 5.4 / 9.6 |
| Exactly 5.7 (must not count) | 168 |
| Above 5.7 | 14,212 |
| Below 4.0 (physiologically unusual) | 9,908 |

Relative to the first metformin date: 38 rows before, **17 on the same day (must not
count)**, 9,563 after. No other code looks like HbA1c.

**Normalization:** canonical unit `%`. `mmol/mol` converts with
`% = mmol/mol / 10.929 + 2.15`. Any other unit is rejected. A `%` value at or below 0 or
above 30 is rejected as a likely unit error. Low values are flagged, not removed.

## Units across other tests

| LOINC | Problem | Proposed rule |
|---|---|---|
| 2885-2 total protein | 12,773 rows labelled `g/dL` hold g/L magnitudes (60 and up) | For this code only, value of 20 or more: divide by 10 |
| 10834-0 globulin | 12,773 rows labelled `g/L` hold g/dL magnitudes (3.5 at most) | For this code only, value below 10: relabel `g/dL`, value unchanged |
| 33914-3 eGFR | `mL/min` and `mL/min/{1.73_m2}`; both descriptions are per 1.73 m² | Relabel to `mL/min/{1.73_m2}` |
| 1742-6, 1920-8, 6768-6 | `U/L` and `[iU]/L` | Synonyms, canonical `U/L` |

Every correction is counted and logged. Many codes also have two descriptions, one of
them on only 10 rows; the code is the key, not the description.

## Local observation codes

`QALY`, `DALY` and `QOLS` (23,177 rows each, no encounter) are quality-of-life measures
with local mnemonic codes, not LOINC. They are kept. The first profile missed them.

## Text observations

108,308 rows. Most are short coded answers. Two need care:

- **29303009 (ECG):** 2,144 payloads of 2,372 to 25,620 characters; half are
  base64-like. Opaque and unreviewable.
- **69453-9 (cause of death):** sensitive when combined with other fields.

A substring search found 22 ECG payloads containing some patient's first name. **None is
a whole-word match**, so they look like chance matches in long strings. The ECG payload
will be left out of the output, which also removes the risk of hidden content.

No name, address or ID string appears in any `DESCRIPTION` or `REASONDESCRIPTION` column.
This check covers names, maiden names, addresses, SSN, passport, licence and patient ID
of 4 or more characters.

## Privacy risk

**Direct identifiers, to remove:** SSN, DRIVERS, PASSPORT, PREFIX, FIRST, LAST, SUFFIX,
MAIDEN, ADDRESS, LAT, LON. **To replace with keyed tokens:** Id, PATIENT, ENCOUNTER, and
PAYER if kept.

**Quasi-identifiers, to drop or coarsen:** BIRTHDATE, DEATHDATE, ZIP, CITY, COUNTY,
BIRTHPLACE, RACE, ETHNICITY, MARITAL, healthcare cost columns, every event date.

| Combination | Patients alone in their group |
|---|---|
| birth year + gender | `<10` |
| birth year + gender + ZIP | 1,220 |
| full birth date + gender | 1,417 |

521 patients are over 89 at the latest observation date or at death. Date shifting does
**not** hide this and is not HIPAA Safe Harbor de-identification.

## Not found in this data

No malformed date, unknown patient, blank required field, HbA1c unit other than `%`,
under-threshold age edge or leap-day birthday that matters. The bad-input tests have to
create these cases.
