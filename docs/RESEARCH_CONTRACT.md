# Research contract

The common specification for both engines. `clinic/` implements it in SQL over the
warehouse; `verify/reference.py` implements it again in plain Python over the CSV files.

## Question

How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at
least one HbA1c above 5.7 % after their first metformin date?

## Which records count

- A record with the wrong number of fields is ignored. Surrounding spaces are ignored.
- A patient counts only if their rows in `patients.csv` agree on birth date, death date and sex.
- A date is the calendar date written in the first ten characters. It must be a real date, not
  before 1850, not after the as-of date, and any time part must be well formed.
- An event dated before the patient's birth date, or for an unknown patient, is ignored.
- Records dated after death are kept. Stop dates play no part in the question.

## Criteria

| Criterion | Definition |
|---|---|
| Type 2 diabetes | any condition with SNOMED code `44054006`, from any date |
| Metformin row | RxNorm code of 1 to 8 digits, and either code `860975`, `861004`, `861007`, `861010`, or the description contains, as a whole word, `metformin` or a brand: glucophage, glumetza, fortamet, riomet, janumet, jentadueto, kombiglyze, synjardy, xigduo, invokamet, segluromet, kazano, trijardy, actoplus, prandimet, glucovance, metaglip, avandamet |
| First metformin date | earliest start date over all metformin rows |
| Age | completed years on that date, at least 18. A 29 February birthday counts from 1 March in other years. Unknown birth date does not qualify |
| HbA1c | LOINC `4548-4`, numeric type, finite number. `%` from 0.1 to 30, or `mmol/mol` from 0.1 to 300 converted by `0.09148 * value + 2.152` |
| Threshold | strictly greater than 5.7 %, compared before any rounding |
| Order | observation calendar date strictly later than the first metformin date |
| Count | distinct patients |

## Notes on the HbA1c comparison

The conversion is the IFCC to NGSP master equation. Nothing is rounded, so 39 mmol/mol
(5.71972 %) is above the threshold and 38 mmol/mol (5.62824 %) is not. A reported `5.7 %` is
not above it. The SQL engine compares doubles; the reference engine compares exact decimals.
`design.md` gave the rounded form `mmol/mol / 10.929 + 2.15`, which this replaces.

## Date shifting

Shifting moves all of one patient's dates by the same number of days, after ages are derived.
No criterion compares dates of different patients, so membership must not change.
