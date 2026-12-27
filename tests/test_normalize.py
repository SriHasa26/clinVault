"""Cleaning rules, dates, ages, duplicates and row accounting."""

from datetime import date

import pytest
from conftest import condition, medication, observation, patient, pid


@pytest.mark.parametrize("source, row, rule", [
    ("conditions", condition(PATIENT=""), "event.missing_patient"),
    ("conditions", condition(CODE=""), "event.missing_code"),
    ("conditions", condition(CODE="E11.9"), "event.invalid_code"),
    ("conditions", condition(START=""), "event.missing_date"),
    ("conditions", condition(START="2021-02-30"), "event.invalid_date"),
    ("conditions", condition(START="05/01/2010"), "event.invalid_date"),
    ("conditions", condition(START="1969-01-01"), "event.before_birth"),
    ("conditions", condition(START="2030-01-01"), "event.after_as_of"),
    ("conditions", condition(PATIENT=pid(99)), "event.unknown_patient"),
    ("medications", medication(START="soon"), "event.invalid_date"),
    ("medications", medication(PATIENT=pid(99)), "event.unknown_patient"),
    ("observations", observation(VALUE=""), "obs.missing_value"),
    ("observations", observation(TYPE="blob"), "obs.unknown_type"),
    ("observations", observation(DATE="2012-02-30T00:00:00Z"), "event.invalid_date"),
    ("observations", observation(PATIENT=pid(99)), "event.unknown_patient"),
])
def test_bad_rows_are_rejected_with_a_reason(run, source, row, rule):
    release = run(**{source: [row]})
    assert release.events(source) == [(1, rule)]
    assert release.rows(f"SELECT count(*) FROM {source}") == [(0,)]
    assert release.audit[0]["action"] == "rejected" and release.audit[0]["reason"]


def test_calendar_dates_are_kept_as_written(run):
    release = run(
        conditions=[condition(START="2020-12-31")],
        medications=[medication(START="2020-12-31T23:59:59Z", STOP="2021-01-01T00:00:00Z")],
        observations=[observation(DATE="2021-01-01T00:00:00+05:30")],
    )
    assert release.rows("SELECT start_date, stop_date FROM medications") == [
        (date(2020, 12, 31), date(2021, 1, 1))]
    assert release.rows("SELECT obs_date FROM observations") == [(date(2021, 1, 1),)]


@pytest.mark.parametrize("birth, start, age", [
    ("2000-06-15", "2018-06-14", 17),
    ("2000-06-15", "2018-06-15", 18),
    ("2000-02-29", "2018-02-28", 17),
    ("2000-02-29", "2018-03-01", 18),
    ("2000-02-29", "2020-02-29", 20),
    ("2001-02-28", "2019-02-28", 18),
    ("1915-01-01", "2020-01-01", 90),
])
def test_age_is_completed_years_capped_at_90(run, birth, start, age):
    release = run(patients=[patient(BIRTHDATE=birth)],
                  conditions=[], observations=[],
                  medications=[medication(START=f"{start}T23:00:00Z")])
    assert release.rows("SELECT age_years FROM drug_first_use") == [(age,)]


def test_first_use_is_the_earliest_start_of_any_metformin_row(run):
    release = run(medications=[
        medication(START="2015-01-01T00:00:00Z"),
        medication(START="2013-05-05T00:00:00Z", CODE="861007",
                   DESCRIPTION="metformin hydrochloride 500 MG Oral Tablet"),
    ])
    assert release.rows(
        "SELECT first_date, age_years FROM drug_first_use WHERE ingredient = 'metformin'"
    ) == [(date(2013, 5, 5), 42)]


def test_exact_duplicates_removed_but_different_stop_dates_kept(run):
    release = run(
        observations=[observation(), observation(), observation(VALUE="6.2")],
        medications=[medication(STOP="2011-04-01T00:00:00Z"),
                     medication(STOP="2011-05-01T00:00:00Z")],
    )
    assert release.events("observations") == [(2, "row.duplicate")]
    assert release.rows("SELECT count(*) FROM observations") == [(2,)]
    assert release.rows("SELECT count(*) FROM medications") == [(2,)]
    assert release.manifest["reconciliation"]["observations.csv"] == {
        "source": 3, "kept": 2, "rejected": 0, "removed": 1}


@pytest.mark.parametrize("stop, rule", [
    ("2011-02-01T00:00:00Z", "event.stop_before_start"),
    ("not-a-date", "event.stop_invalid"),
    ("2031-01-01T00:00:00Z", "event.stop_after_as_of"),
])
def test_bad_stop_date_keeps_the_start_and_blanks_the_stop(run, stop, rule):
    release = run(medications=[medication(STOP=stop)])
    assert release.events("medications") == [(1, rule)]
    assert release.rows("SELECT start_date, stop_date, stop_removed FROM medications") == [
        (date(2011, 3, 1), None, True)]


def test_records_after_death_are_flagged_and_kept(run):
    release = run(patients=[patient(DEATHDATE="2011-02-28")])
    assert (1, "event.after_death") in release.events("medications")
    assert release.rows("SELECT after_death FROM medications") == [(True,)]
    assert release.rows("SELECT count(*) FROM drug_first_use") == [(1,)]


def test_patient_problems(run):
    release = run(patients=[
        patient(1), patient(1),
        patient(2, BIRTHDATE="not-a-date", GENDER="unknown"),
        patient(3, DEATHDATE="1900-01-01"),
        patient(4), patient(4, BIRTHDATE="1980-01-01"),
        patient(5, Id=""),
    ])
    assert release.events("patients") == [
        (2, "row.duplicate"),
        (3, "patient.invalid_birthdate"), (3, "patient.unknown_sex"),
        (4, "patient.invalid_deathdate"),
        (5, "patient.conflicting_id"), (6, "patient.conflicting_id"),
        (7, "patient.missing_id"),
    ]
    assert release.rows("SELECT count(*) FROM patients") == [(3,)]


def test_several_corrections_on_one_row_count_it_once(run):
    release = run(
        patients=[patient(DEATHDATE="2011-01-01")],
        medications=[medication(STOP="2000-01-01T00:00:00Z"),
                     medication(PATIENT=" " + pid(1) + " ")],
    )
    assert release.events("medications") == [
        (1, "event.after_death"), (1, "event.stop_before_start"),
        (2, "event.after_death"), (2, "row.trimmed")]
    assert release.manifest["reconciliation"]["medications.csv"] == {
        "source": 2, "kept": 2, "rejected": 0, "removed": 0}


def test_every_file_reconciles(run):
    release = run(
        conditions=[condition(), condition(), condition(CODE=""), condition(PATIENT=pid(9))])
    for name, counts in release.manifest["reconciliation"].items():
        assert counts["source"] == counts["kept"] + counts["rejected"] + counts["removed"], name
    assert release.manifest["reconciliation"]["conditions.csv"] == {
        "source": 4, "kept": 1, "rejected": 2, "removed": 1}


@pytest.mark.parametrize("code, unit", [("QALY", "a"), ("DALY", "a"), ("QOLS", "{score}")])
def test_local_mnemonic_observation_codes_are_kept(run, code, unit):
    release = run(observations=[
        observation(CODE=code, DESCRIPTION=code, UNITS=unit, VALUE="0.5", ENCOUNTER="")])
    assert release.events("observations") == []
    assert release.rows("SELECT code, encounter_token FROM observations") == [(code, None)]


def test_unknown_birth_date_gives_unknown_age_not_ninety(run):
    release = run(patients=[patient(BIRTHDATE="")])
    assert release.rows("SELECT age_years FROM drug_first_use") == [(None,)]
