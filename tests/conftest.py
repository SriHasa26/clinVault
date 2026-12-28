"""Synthetic fixtures only. Every name, ID and value here is invented."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

import duckdb
import pytest

from clinic.pipeline import RunConfig, run_pipeline
from clinic.privacy import pseudonym
from clinic.synthetic import (  # noqa: F401  (re-exported for the tests)
    HEADERS, MET_500_ER, condition, medication, observation, patient, pid, write_csv,
    write_dataset,
)

KEY = b"synthetic-test-key-0123456789abcdef"
AS_OF = date(2025, 1, 1)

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
