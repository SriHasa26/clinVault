"""The research question recalculated from the original CSV files.

Written from docs/RESEARCH_CONTRACT.md. Standard library only: it imports nothing
from clinic/ and shares no SQL, mapping or helper with the pipeline.
"""

import csv
import re
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

DIABETES = "44054006"
HBA1C = "4548-4"
THRESHOLD = Decimal("5.7")
ADULT = 18
METFORMIN_CODES = {"860975", "861004", "861007", "861010"}
METFORMIN_NAMES = re.compile(
    r"\b(metformin|glucophage|glumetza|fortamet|riomet|janumet|jentadueto|kombiglyze|"
    r"synjardy|xigduo|invokamet|segluromet|kazano|trijardy|actoplus|prandimet|"
    r"glucovance|metaglip|avandamet)\b", re.IGNORECASE)
EARLIEST = date(1850, 1, 1)
CLOCK = re.compile(r"\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?")
NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")


def rows(path: Path) -> Iterator[dict[str, str]]:
    """Records with the right number of fields, values stripped."""
    csv.field_size_limit(16_000_000)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        header = next(reader)
        for values in reader:
            if len(values) == len(header):
                yield dict(zip(header, (value.strip() for value in values)))


def calendar_day(text: str, as_of: date) -> date | None:
    """The date as written, or None if malformed or outside the possible range."""
    day, separator, clock = text.partition("T" if "T" in text else " ")
    if len(day) != 10 or day[4] != "-" or day[7] != "-":
        return None
    if separator and not CLOCK.fullmatch(clock):
        return None
    try:
        parsed = date.fromisoformat(day)
    except ValueError:
        return None
    return parsed if EARLIEST <= parsed <= as_of else None


def age_on(born: date, on: date) -> int:
    try:
        anniversary = born.replace(year=on.year)
    except ValueError:  # born 29 February, and `on.year` has none
        anniversary = date(on.year, 3, 1)
    return on.year - born.year - (on < anniversary)


def percent(value: str, unit: str) -> Decimal | None:
    """An HbA1c result in NGSP percent, or None if it cannot be used."""
    if not NUMBER.fullmatch(value):
        return None
    number = Decimal(value)
    if unit == "%" and Decimal("0.1") <= number <= 30:
        return number
    if unit == "mmol/mol" and Decimal("0.1") <= number <= 300:
        return number * Decimal("0.09148") + Decimal("2.152")
    return None


def birth_dates(path: Path, as_of: date) -> dict[str, date | None]:
    """Accepted patients and their birth date, when it is usable."""
    seen: dict[str, set[tuple[str, str, str]]] = {}
    for row in rows(path):
        if row["Id"]:
            seen.setdefault(row["Id"], set()).add(
                (row["BIRTHDATE"], row["DEATHDATE"], row["GENDER"]))
    return {patient: calendar_day(next(iter(versions))[0], as_of)
            for patient, versions in seen.items() if len(versions) == 1}


def cohort(data_dir: Path, as_of: date) -> set[str]:
    """Original patient ids of everyone who meets the research question."""
    born = birth_dates(data_dir / "patients.csv", as_of)

    def event_day(row: dict[str, str], column: str) -> date | None:
        patient = row["PATIENT"]
        if patient not in born:
            return None
        day = calendar_day(row[column], as_of)
        if day is None or (born[patient] and day < born[patient]):
            return None
        return day

    diabetic = {row["PATIENT"] for row in rows(data_dir / "conditions.csv")
                if row["CODE"] == DIABETES and event_day(row, "START")}

    first_use: dict[str, date] = {}
    for row in rows(data_dir / "medications.csv"):
        code = row["CODE"]
        if not re.fullmatch(r"[0-9]{1,8}", code):
            continue
        if code not in METFORMIN_CODES and not METFORMIN_NAMES.search(row["DESCRIPTION"]):
            continue
        start = event_day(row, "START")
        if start:
            patient = row["PATIENT"]
            first_use[patient] = min(start, first_use.get(patient, start))

    adults = {patient for patient, first in first_use.items()
              if born[patient] and age_on(born[patient], first) >= ADULT}

    raised: set[str] = set()
    for row in rows(data_dir / "observations.csv"):
        if row["CODE"] != HBA1C or row["TYPE"] != "numeric":
            continue
        day = event_day(row, "DATE")
        result = percent(row["VALUE"], row["UNITS"])
        patient = row["PATIENT"]
        if day and result is not None and result > THRESHOLD \
                and patient in first_use and day > first_use[patient]:
            raised.add(patient)

    return diabetic & adults & raised
