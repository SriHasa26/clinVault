"""The research question and the query engine, with hand-specified expected members.

Both engines are checked against the same expectations: the SQL engine on the
warehouse, and the standard-library reference reading the CSV files.
"""

import ast
import sys
from pathlib import Path

import duckdb
import pytest
from conftest import (
    AS_OF, KEY, condition, medication, observation, patient, pid, run_dataset, write_dataset,
)
from pydantic import ValidationError

from clinic.privacy import pseudonym
from clinic.research import RESEARCH_QUESTION, Query, members
from clinic.verification import compare
from verify import reference

MET_TAB = "metformin hydrochloride 500 MG Oral Tablet"


def a1c(n, value="6.1", date="2012-04-01", unit="%", **over):
    return observation(n, VALUE=value, UNITS=unit, DATE=f"{date}T09:00:00Z", **over)


# number -> (qualifies, what differs from the qualifying default)
CASES = {
    1: (True, {}),
    2: (True, {"birth": "2000-06-15", "meds": [{"START": "2018-06-15T00:00:00Z"}],
               "labs": [{"date": "2019-01-01"}]}),                       # 18th birthday
    3: (False, {"birth": "2000-06-15", "meds": [{"START": "2018-06-14T23:59:59Z"}],
                "labs": [{"date": "2019-01-01"}]}),                      # one day short
    4: (False, {"birth": "2000-02-29", "meds": [{"START": "2018-02-28T00:00:00Z"}],
                "labs": [{"date": "2019-01-01"}]}),                      # leap day, still 17
    5: (True, {"birth": "2000-02-29", "meds": [{"START": "2018-03-01T00:00:00Z"}],
               "labs": [{"date": "2019-01-01"}]}),                       # leap day, 18
    6: (False, {"birth": ""}),                                           # age unknown
    7: (False, {"birth": "2000-01-01", "meds": [                         # first use at 17
        {"START": "2019-01-01T00:00:00Z"}, {"START": "2017-01-01T00:00:00Z"}],
        "labs": [{"date": "2020-01-01"}]}),
    8: (True, {"diagnosis": {"START": "2020-01-01"}}),                   # diagnosed later
    9: (False, {"labs": [{"date": "2011-02-28"}]}),                      # HbA1c before
    10: (False, {"labs": [{"date": "2011-03-01"}]}),                     # same day
    11: (False, {"labs": [{"value": "5.7"}]}),
    12: (True, {"labs": [{"value": "5.71"}]}),
    13: (True, {"labs": [{"value": "39", "unit": "mmol/mol"}]}),         # 5.71972 %
    14: (False, {"labs": [{"value": "38", "unit": "mmol/mol"}]}),        # 5.62824 %
    15: (True, {"labs": [{}, {"date": "2013-01-01"}, {"value": "7"}]}),  # counted once
    16: (False, {"labs": [{"unit": "mg/dL"}]}),
    17: (False, {"meds": [{"CODE": "1", "DESCRIPTION": "Phenformin 50 MG"}]}),
    18: (False, {"diagnosis": {"CODE": "15777000", "DESCRIPTION": "Prediabetes"}}),
    19: (True, {"meds": [{"CODE": "1", "DESCRIPTION": "Glucophage 850 MG"}]}),
    20: (True, {"meds": [{"CODE": "861007", "DESCRIPTION": MET_TAB,
                          "STOP": "1990-01-01T00:00:00Z"}]}),            # bad stop, start kept
    21: (True, {"death": "2012-01-01"}),                                 # HbA1c after death
    22: (False, {"meds": []}),
    23: (False, {"labs": []}),
    24: (False, {"meds": [{"START": "1969-01-01T00:00:00Z"}]}),          # before birth
}
EXPECTED = {n for n, (qualifies, _) in CASES.items() if qualifies}


def build_cases(folder: Path) -> Path:
    tables = {"patients": [], "conditions": [], "medications": [], "observations": []}
    for n, (_, case) in CASES.items():
        tables["patients"].append(patient(
            n, BIRTHDATE=case.get("birth", "1970-06-15"), DEATHDATE=case.get("death", "")))
        tables["conditions"].append(condition(n, **case.get("diagnosis", {})))
        tables["medications"] += [medication(n, **m) for m in case.get("meds", [{}])]
        tables["observations"] += [a1c(n, **lab) for lab in case.get("labs", [{}])]
    return write_dataset(folder, **tables)


def sql_members(release, query=RESEARCH_QUESTION) -> set[str]:
    with duckdb.connect(str(release.path / "clinic.duckdb"), read_only=True) as con:
        return members(con, query)


def test_reference_engine_matches_the_hand_specified_members(tmp_path):
    data = build_cases(tmp_path / "data")
    assert reference.cohort(data, AS_OF) == {pid(n) for n in EXPECTED}


@pytest.mark.parametrize("shift", [False, True])
def test_sql_engine_matches_the_hand_specified_members(tmp_path, shift):
    release = run_dataset(build_cases(tmp_path / "data"), tmp_path / "out", shift=shift)
    assert sql_members(release) == {release.token(n) for n in EXPECTED}


def test_reference_engine_uses_only_the_standard_library():
    source = Path(reference.__file__).read_text(encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= set(sys.stdlib_module_names)


def test_equal_counts_with_different_members_do_not_agree():
    agreement = compare({"a", "b"}, {"a", "c"})
    assert not agreement.agreed
    assert agreement.only_primary == {"b"} and agreement.only_reference == {"c"}
    assert compare({"a"}, {"a"}).agreed


def test_engine_supports_other_combinations(run):
    release = run(
        patients=[patient(1), patient(2), patient(3)],
        conditions=[condition(1), condition(2, CODE="59621000", DESCRIPTION="Hypertension")],
        medications=[medication(1), medication(3, CODE="1", DESCRIPTION="lisinopril 10 MG")],
        observations=[a1c(1, "8", "2012-01-01"), a1c(2, "6", "2009-01-01"),
                      a1c(3, "4", "2011-03-01")],
    )
    t = release.token

    def found(**criteria) -> set[str]:
        return sql_members(release, Query(**criteria))

    lab = {"code": "4548-4", "unit": "%"}
    assert found(diagnoses=["59621000"]) == {t(2)}
    assert found(drug={"ingredient": "lisinopril"}) == {t(3)}
    assert found(drug={"ingredient": "metformin", "max_age": 17}) == set()
    assert found(labs=[{**lab, "operator": "ge", "value": 6}]) == {t(1), t(2)}
    assert found(labs=[{**lab, "operator": "lt", "value": 6}]) == {t(3)}
    assert found(labs=[{**lab, "operator": "eq", "value": 8}]) == {t(1)}
    assert found(labs=[{**lab, "operator": "le", "value": 6}]) == {t(2), t(3)}
    on_day = {**lab, "operator": "gt", "value": 0}
    lisinopril = {"ingredient": "lisinopril"}
    assert found(drug=lisinopril, labs=[{**on_day, "timing": "after_first_use"}]) == set()
    assert found(drug=lisinopril,
                 labs=[{**on_day, "timing": "on_or_after_first_use"}]) == {t(3)}
    assert found(drug={"ingredient": "metformin"},
                 labs=[{**on_day, "timing": "before_first_use"}]) == set()
    # A unit that does not match the stored unit matches nothing.
    assert found(labs=[{"code": "4548-4", "unit": "mmol/mol", "operator": "gt",
                        "value": 0}]) == set()


@pytest.mark.parametrize("bad", [
    {},
    {"sql": "SELECT 1"},
    {"diagnoses": ["44054006'; DROP TABLE patients; --"]},
    {"drug": {"ingredient": "metformin' OR '1'='1"}},
    {"drug": {"ingredient": "metformin", "min_age": 91}},
    {"drug": {"ingredient": "metformin", "min_age": 30, "max_age": 20}},
    {"drug": {"ingredient": "metformin", "min_age": "18"}},
    {"labs": [{"code": "4548-4", "unit": "%", "operator": "> 0 OR 1=1", "value": 5}]},
    {"labs": [{"code": "4548-4", "unit": "%", "operator": "gt", "value": float("nan")}]},
    {"labs": [{"code": "4548-4", "unit": "%", "operator": "gt", "value": 5,
               "timing": "after_first_use"}]},
])
def test_invalid_queries_are_refused_by_the_schema(bad):
    with pytest.raises(ValidationError):
        Query(**bad)


def test_research_question_is_an_ordinary_query():
    assert RESEARCH_QUESTION == Query(
        diagnoses=["44054006"], drug={"ingredient": "metformin", "min_age": 18},
        labs=[{"code": "4548-4", "unit": "%", "operator": "gt", "value": 5.7,
               "timing": "after_first_use"}])
