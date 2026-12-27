"""Internal check: would a different cleaning choice change the research cohort?

Reads a published release. Prints counts only, hiding any from 1 to 9. A developer
tool: the official definition is clinic/research.py, and this copies it only to vary it.

Usage: python scripts/cohort_sensitivity.py --release <release folder>
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import duckdb

COHORT = """
WITH first_metformin AS (
    SELECT patient_token, min(start_date) AS first_date FROM medications
    WHERE list_contains(ingredients, 'metformin') AND {medications}
    GROUP BY patient_token),
adults AS (
    SELECT m.patient_token, m.first_date FROM first_metformin m
    JOIN drug_first_use f
      ON f.patient_token = m.patient_token AND f.ingredient = 'metformin'
    WHERE f.age_years >= 18),
diabetic AS (
    SELECT DISTINCT patient_token FROM conditions WHERE code = '44054006' AND {conditions})
SELECT DISTINCT a.patient_token FROM adults a
JOIN diabetic d ON d.patient_token = a.patient_token
JOIN observations o ON o.patient_token = a.patient_token
WHERE o.code = '4548-4' AND o.value_num > 5.7 AND o.obs_date > a.first_date
  AND {observations}
"""

VARIANTS: dict[str, dict[str, str]] = {
    "drop records dated after death": {
        "medications": "NOT after_death", "conditions": "NOT after_death",
        "observations": "NOT o.after_death"},
    "reject medication rows with a bad stop date": {"medications": "NOT stop_removed"},
    "reject condition rows with a bad stop date": {"conditions": "NOT stop_removed"},
}


@dataclass(frozen=True)
class Comparison:
    baseline: set[str]
    changed: dict[str, set[str]]  # variant -> patients who enter or leave


def cohort(con: duckdb.DuckDBPyConnection, **filters: str) -> set[str]:
    clauses = {"medications": "true", "conditions": "true", "observations": "true", **filters}
    return {row[0] for row in con.execute(COHORT.format(**clauses)).fetchall()}


def compare(con: duckdb.DuckDBPyConnection) -> Comparison:
    baseline = cohort(con)
    changed = {name: baseline ^ cohort(con, **filters) for name, filters in VARIANTS.items()}
    return Comparison(baseline, changed)


def _safe(count: int) -> str:
    return "<10" if 0 < count < 10 else str(count)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    release = parser.parse_args().release
    with duckdb.connect(str(release / "clinic.duckdb"), read_only=True) as con:
        result = compare(con)
    size = len(result.baseline)
    print(f"baseline cohort: {size if size >= 10 else 'refused'}")
    for name, patients in result.changed.items():
        print(f"{name}: {_safe(len(patients))} patients differ")


if __name__ == "__main__":
    main()
