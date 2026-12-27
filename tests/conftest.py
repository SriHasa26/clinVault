"""Synthetic fixtures only. Every name, ID and value here is invented."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from datetime import date
from pathlib import Path

import duckdb
import pytest

from clinic.pipeline import RunConfig, run_pipeline
from clinic.privacy import pseudonym

KEY = b"synthetic-test-key-0123456789abcdef"
AS_OF = date(2025, 1, 1)

HEADERS = {
    "patients": (
        "Id,BIRTHDATE,DEATHDATE,SSN,DRIVERS,PASSPORT,PREFIX,FIRST,LAST,SUFFIX,MAIDEN,MARITAL,"
        "RACE,ETHNICITY,GENDER,BIRTHPLACE,ADDRESS,CITY,STATE,COUNTY,ZIP,LAT,LON,"
        "HEALTHCARE_EXPENSES,HEALTHCARE_COVERAGE"
    ).split(","),
    "conditions": "START,STOP,PATIENT,ENCOUNTER,CODE,DESCRIPTION".split(","),
    "medications": (
        "START,STOP,PATIENT,PAYER,ENCOUNTER,CODE,DESCRIPTION,BASE_COST,PAYER_COVERAGE,DISPENSES,"
        "TOTALCOST,REASONCODE,REASONDESCRIPTION"
    ).split(","),
    "observations": "DATE,PATIENT,ENCOUNTER,CODE,DESCRIPTION,VALUE,UNITS,TYPE".split(","),
}
MET_500_ER = "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet"


def pid(n: int) -> str:
    return f"00000000-0000-4000-8000-{n:012d}"


def patient(n: int = 1, **over: str) -> dict[str, str]:
    row = {
        "Id": pid(n), "BIRTHDATE": "1970-06-15", "SSN": f"999-00-{n:04d}",
        "DRIVERS": f"S999{n:05d}", "PASSPORT": f"X{n:08d}X", "FIRST": f"Zelmar{n}",
        "LAST": f"Quorvin{n}", "GENDER": "F", "ADDRESS": f"{n} Vexley Junction",
        "CITY": "Faketown", "ZIP": "00000",
    }
    return {**row, **over}


def condition(n: int = 1, **over: str) -> dict[str, str]:
    row = {"START": "2010-01-05", "PATIENT": pid(n), "ENCOUNTER": f"enc-{n}",
           "CODE": "44054006", "DESCRIPTION": "Diabetes"}
    return {**row, **over}


def medication(n: int = 1, **over: str) -> dict[str, str]:
    row = {"START": "2011-03-01T09:00:00Z", "PATIENT": pid(n), "PAYER": "payer-1",
           "ENCOUNTER": f"enc-{n}", "CODE": "860975", "DESCRIPTION": MET_500_ER}
    return {**row, **over}


def observation(n: int = 1, **over: str) -> dict[str, str]:
    row = {"DATE": "2012-04-01T09:00:00Z", "PATIENT": pid(n), "ENCOUNTER": f"enc-{n}",
           "CODE": "4548-4", "DESCRIPTION": "Hemoglobin A1c/Hemoglobin.total in Blood",
           "VALUE": "6.1", "UNITS": "%", "TYPE": "numeric"}
    return {**row, **over}


def write_csv(path: Path, header: list[str], rows: Iterable[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, header, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_dataset(folder: Path, **tables: list[dict[str, str]]) -> Path:
    """Write all four files. An omitted table gets one valid row for patient 1."""
    folder.mkdir(parents=True, exist_ok=True)
    defaults = {"patients": [patient()], "conditions": [condition()],
                "medications": [medication()], "observations": [observation()]}
    for name, header in HEADERS.items():
        write_csv(folder / f"{name}.csv", header, tables.get(name, defaults[name]))
    return folder


class Release:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
        with (path / "audit_log.csv").open(encoding="utf-8", newline="") as handle:
            self.audit = list(csv.DictReader(handle))

    def rows(self, sql: str, params: list | None = None) -> list[tuple]:
        with duckdb.connect(str(self.path / "clinic.duckdb"), read_only=True) as con:
            return con.execute(sql, params or []).fetchall()

    def events(self, source: str) -> list[tuple[int, str]]:
        """(record_number, rule_id) pairs logged for one source file."""
        return sorted((int(a["record_number"]), a["rule_id"])
                      for a in self.audit if a["source_file"] == f"{source}.csv")

    def token(self, n: int) -> str:
        return pseudonym(KEY, "patient", pid(n))


def run_dataset(data: Path, out: Path, key: bytes = KEY, shift: bool = False) -> Release:
    """Shifting is off unless a test asks, so cleaning tests can assert exact dates."""
    result = run_pipeline(RunConfig(data_dir=data, out_dir=out, key=key, as_of=AS_OF,
                                    shift_dates=shift))
    return Release(result.release_dir)


@pytest.fixture
def run(tmp_path: Path):
    """Build a synthetic dataset, run the pipeline, return the published release."""

    def _run(**tables: list[dict[str, str]]) -> Release:
        return run_dataset(write_dataset(tmp_path / "data", **tables), tmp_path / "out")

    return _run
