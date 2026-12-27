"""The profiler must never print identifiers or small patient counts."""

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "profile_data.py"

PATIENT_HEADER = (
    "Id,BIRTHDATE,DEATHDATE,SSN,DRIVERS,PASSPORT,PREFIX,FIRST,LAST,SUFFIX,MAIDEN,"
    "MARITAL,RACE,ETHNICITY,GENDER,BIRTHPLACE,ADDRESS,CITY,STATE,COUNTY,ZIP,LAT,LON,"
    "HEALTHCARE_EXPENSES,HEALTHCARE_COVERAGE"
)
SECRETS = ("fake-patient-0001", "999-00-1111", "Zzfirstname", "Zzlastname", "1 Zz Street")


def write_fixture(folder: Path) -> None:
    pid, ssn, first, last, address = SECRETS
    files = {
        "patients": [
            PATIENT_HEADER,
            f"{pid},1980-05-01,,{ssn},S1,P1,,{first},{last},,,M,white,nonhispanic,F,"
            f"Town,{address},Town,State,County,00000,1.0,2.0,0,0",
        ],
        "conditions": [
            "START,STOP,PATIENT,ENCOUNTER,CODE,DESCRIPTION",
            f"2010-01-01,,{pid},e1,44054006,Diabetes",
        ],
        "medications": [
            "START,STOP,PATIENT,PAYER,ENCOUNTER,CODE,DESCRIPTION,BASE_COST,PAYER_COVERAGE,"
            "DISPENSES,TOTALCOST,REASONCODE,REASONDESCRIPTION",
            f"2011-01-01T10:00:00Z,,{pid},pay,e1,860975,Metformin 500 MG,1,0,1,1,,",
        ],
        "observations": [
            "DATE,PATIENT,ENCOUNTER,CODE,DESCRIPTION,VALUE,UNITS,TYPE",
            f"2012-01-01T10:00:00Z,{pid},e1,4548-4,Hemoglobin A1c,6.1,%,numeric",
            f"2012-01-01T10:00:00Z,{pid},e1,1-1,Note,seen {first} {last},,text",
        ],
    }
    for name, lines in files.items():
        (folder / f"{name}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_profiler_output_is_aggregate_only(tmp_path: Path) -> None:
    write_fixture(tmp_path)
    result = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--data", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", timeout=120,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    printed = (result.stdout + result.stderr).lower()
    assert not [s for s in SECRETS if s.lower() in printed]
    assert "diabetes | 1 | <10" in printed
