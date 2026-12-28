"""Pseudonyms, column allow-list, leak scan, key handling and safe locations."""

import json
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest
from conftest import (
    KEY, condition, medication, observation, patient, pid, run_dataset, write_dataset,
)

from clinic.pipeline import PipelineError
from clinic.privacy import IdentifierIndex, load_key, pseudonym, scan_release, unsafe_reason

ALLOWED_COLUMNS = {
    "patients": ["patient_token", "sex"],
    "conditions": ["patient_token", "encounter_token", "code", "start_date", "stop_date",
                   "stop_removed", "after_death"],
    "medications": ["patient_token", "encounter_token", "rxnorm_code", "ingredients",
                    "start_date", "stop_date", "stop_removed", "after_death"],
    "drug_first_use": ["patient_token", "ingredient", "first_date", "age_years"],
    "observations": ["patient_token", "encounter_token", "code", "obs_date", "value_num",
                     "value_text", "unit", "unit_status", "after_death"],
    "concepts": ["code_system", "code", "description"],
    "dataset_info": ["date_shifted", "max_shift_days", "rule_version", "as_of"],
}
ROOT = Path(__file__).parents[1]


def identifiers(n: int) -> list[str]:
    row = patient(n)
    return [row[c] for c in ("Id", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "ADDRESS")]


def release_text(release) -> str:
    """Everything a release holds: every table value plus every side file."""
    parts = [f.read_text(encoding="utf-8") for f in release.path.iterdir()
             if f.suffix != ".duckdb"]
    for table in ALLOWED_COLUMNS:
        parts.append(str(release.rows(f"SELECT * FROM {table}")))
    return "\n".join(parts).lower()


def test_output_columns_are_an_exact_allow_list(run):
    release = run()
    found: dict[str, list[str]] = {}
    for table, column in release.rows(
            "SELECT table_name, column_name FROM information_schema.columns "
            "ORDER BY table_name, ordinal_position"):
        found.setdefault(table, []).append(column)
    assert found == ALLOWED_COLUMNS


def test_no_identifier_or_birth_date_reaches_any_output(run):
    patients = [patient(n, BIRTHDATE="1961-11-23") for n in range(1, 11)]
    leaky = f"Seen by Zelmar1 Quorvin1 at 1 Vexley Junction, SSN 999-00-0001, {pid(1)}"
    release = run(
        patients=patients,
        conditions=[condition(n, DESCRIPTION=leaky) for n in range(1, 11)],
        medications=[medication(n, REASONDESCRIPTION=leaky) for n in range(1, 11)],
        observations=[observation(n, CODE="80271-0", VALUE=leaky, TYPE="text", UNITS="")
                      for n in range(1, 11)],
    )
    text = release_text(release)
    secrets = [s for n in range(1, 11) for s in identifiers(n)]
    assert not [s for s in secrets if s.lower() in text]
    assert not [e for e in ("enc-1", "payer-1", "1961-11-23", "faketown") if e in text]
    assert release.manifest["rules"]["obs.identifier_text_redacted"] == 10
    assert release.manifest["leak_scan"]["passed"] is True
    database = (release.path / "clinic.duckdb").read_bytes().lower()
    assert not [s for s in secrets if s.lower().encode() in database]


def test_rare_descriptions_are_not_published(run):
    release = run(patients=[patient(n) for n in range(1, 11)],
                  conditions=[condition(n) for n in range(1, 11)]
                  + [condition(1, CODE="427089005", DESCRIPTION="Very rare thing")])
    assert release.rows("SELECT code, description FROM concepts WHERE code_system = 'SNOMED'") == [
        ("44054006", "Diabetes")]


def test_leak_scan_fails_on_a_planted_identifier(tmp_path):
    with duckdb.connect(str(tmp_path / "clinic.duckdb")) as con:
        con.execute("CREATE TABLE t AS SELECT 'note for Quorvin1' AS body")
    index = IdentifierIndex(names=["Quorvin1"], codes=[pid(1)], addresses=[])
    with pytest.raises(PipelineError, match="leak scan") as caught:
        scan_release(tmp_path, index)
    assert "Quorvin1" not in str(caught.value)


def test_pseudonyms_are_stable_keyed_and_consistent_across_files(tmp_path):
    data = write_dataset(tmp_path / "data")
    one = run_dataset(data, tmp_path / "a")
    two = run_dataset(data, tmp_path / "b")
    other = run_dataset(data, tmp_path / "c", key=b"a-completely-different-key-9876543210")
    tables = ("patients", "conditions", "medications", "observations", "drug_first_use")
    for table in tables:
        sql = f"SELECT DISTINCT patient_token FROM {table}"
        assert one.rows(sql) == two.rows(sql) == [(one.token(1),)]
        assert other.rows(sql) != one.rows(sql)
    assert pseudonym(KEY, "patient", "x") != pseudonym(KEY, "encounter", "x")
    assert len(one.token(1)) == 34


def test_load_key(tmp_path, monkeypatch):
    monkeypatch.delenv("CLINVAULT_KEY", raising=False)
    path = tmp_path / "k" / "pseudonym.key"
    with pytest.raises(PipelineError, match="--create-key"):
        load_key(path, create=False)
    created = load_key(path, create=True)
    assert len(created) >= 32 and load_key(path, create=True) == created
    path.write_text("short")
    with pytest.raises(PipelineError, match="32"):
        load_key(path, create=False)
    monkeypatch.setenv("CLINVAULT_KEY", "e" * 40)
    assert load_key(None, create=False) == b"e" * 40


def test_synced_and_git_locations_are_unsafe(tmp_path):
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    assert unsafe_reason(tmp_path / "repo" / "out")
    assert unsafe_reason(tmp_path / "OneDrive - Org" / "out")
    assert unsafe_reason(tmp_path / "plain" / "out") is None


def cli(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "clinic", "run", *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=120)


def test_one_command_runs_the_pipeline(tmp_path):
    data = write_dataset(tmp_path / "data")
    done = cli("--data", str(data), "--out", str(tmp_path / "out"),
               "--key-file", str(tmp_path / "secret.key"), "--create-key", "--as-of", "2025-01-01")
    assert done.returncode == 0, done.stderr
    manifest = next((tmp_path / "out" / "releases").glob("*/manifest.json"))
    assert json.loads(manifest.read_text())["as_of"] == "2025-01-01"
    printed = (done.stdout + done.stderr).lower()
    assert not [s for s in identifiers(1) if s.lower() in printed]


def test_command_errors_are_safe(tmp_path):
    data = write_dataset(tmp_path / "data")
    (data / "patients.csv").write_bytes(b"\xff\xfe broken " + pid(1).encode())
    done = cli("--data", str(data), "--out", str(tmp_path / "out"),
               "--key-file", str(tmp_path / "secret.key"), "--create-key")
    assert done.returncode != 0
    assert "patients.csv" in done.stderr
    assert pid(1) not in done.stderr and "Traceback" not in done.stderr


def test_command_refuses_output_inside_a_repository(tmp_path):
    data = write_dataset(tmp_path / "data")
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    done = cli("--data", str(data), "--out", str(repo / "out"),
               "--key-file", str(tmp_path / "secret.key"), "--create-key")
    assert done.returncode != 0 and "--allow-unsafe-location" in done.stderr
    assert not (repo / "out").exists()


def test_identifier_index_matches_words_and_addresses_only():
    index = IdentifierIndex(names=["Ann", "Zelmar1"], codes=["999-00-0001"],
                            addresses=["12 Vexley Junction Apt 4"])
    assert index.find("seen by zelmar1.")
    assert index.find("ssn:999-00-0001")
    assert index.find("lives at 12 VEXLEY Junction Apt 4 now")
    assert not index.find("Annual review, 12 visits to the junction")
    assert not index.find("zelmar1x")
