# Unit mappings and their evidence

The rules are in `clinic/labs.py`. A value is accepted for a listed test only when its
unit **and** magnitude match a rule; otherwise the row is rejected and logged.

## Definitions checked

From the NLM LOINC lookup service on 28 Dec 2026:

| LOINC | Name | Property |
|---|---|---|
| 4548-4 | Hemoglobin A1c/Hemoglobin.total in Blood | mass fraction |
| 2885-2 | Protein [Mass/volume] in Serum or Plasma | mass concentration |
| 10834-0 | Globulin [Mass/volume] in Serum by calculation | mass concentration |
| 1751-7 | Albumin [Mass/volume] in Serum or Plasma | mass concentration |
| 33914-3 | Glomerular filtration rate by MDRD formula /1.73 sq M | volume rate per area |

## Three kinds of change

Each observation carries `unit_status`, so they can never be confused.

| Status | Meaning | Confidence |
|---|---|---|
| `converted` | the declared unit was believed and a standard formula applied | standard |
| `relabelled` | two labels for the same quantity; value unchanged | standard |
| `inferred` | the declared unit contradicts the magnitude, so we assumed another | **an inference, not clinically proven** |

## Changes made on the official data

| Status | Test | Found | Change | Rows |
|---|---|---|---|---|
| inferred | Total protein 2885-2 | 60 to 80 labelled `g/dL` | treated as g/L, divided by 10 | 12,773 |
| inferred | Globulin 10834-0 | 2.0 to 3.5 labelled `g/L` | treated as `g/dL` | 12,773 |
| relabelled | eGFR 33914-3 | `mL/min` | `mL/min/{1.73_m2}` | 14,640 |
| relabelled | ALT, AST, ALP | `[iU]/L` | `U/L` | 30 |
| converted | none | | | 0 |

The API adds a caveat to any released answer that filters on a test with inferred values.
The research question uses only HbA1c, which needed no correction.

### Why protein and globulin are treated as label errors

- 60 to 80 g/dL of serum protein is physically impossible. As g/L it is the usual
  reference interval.
- 2.0 to 3.5 is the usual globulin reference interval **in g/dL**. Read as g/L it would
  mean a severe deficiency on every one of 12,773 panels.
- The two occur together on the same 12,773 panels, which points to swapped labels.

### What did not support it

Globulin is defined as total protein minus albumin, so corrected values should satisfy
that identity. **They do not** (correlation 0.006 across 12,773 panels): the generator of
this synthetic data appears to draw the three values independently. The correction
therefore rests on reference intervals and co-occurrence only.

### Accepted ranges

| Test | Unit in | Range | Result | Status |
|---|---|---|---|---|
| 2885-2 | g/dL | 2 to 15 | unchanged | as reported |
| 2885-2 | g/dL | 20 to 150 | divided by 10 | inferred |
| 2885-2 | g/L | 20 to 150 | divided by 10 | converted |
| 10834-0 | g/dL | 0.5 to 10 | unchanged | as reported |
| 10834-0 | g/L | 1 to 6.5 | read as g/dL | inferred |
| 10834-0 | g/L | 15 to 100 | divided by 10 | converted |

Anything between or outside these is rejected. A real g/L globulin of 1 to 6.5 would be
misread; that is the cost of correcting this error.

## HbA1c

| Unit in | Accepted | Result |
|---|---|---|
| `%` | 0.1 to 30 | unchanged |
| `mmol/mol` | 0.1 to 300 | `0.09148 * value + 2.152` (IFCC to NGSP master equation) |

Nothing is rounded before comparison: 39 mmol/mol is 5.71972 % and **is** above 5.7 %; 38
mmol/mol is 5.62824 % and is not. Round only when showing a value. LOINC 4548-4 is defined as
a mass fraction; mmol/mol results normally carry a different code, so this conversion is
defensive. The official data holds only `%`.

## Tests without a mapping

The most common unit for that code in the dataset is accepted; rows with any other unit are
rejected as `obs.unit_conflict`. No row in the official data was affected.
