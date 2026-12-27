"""Per-patient date shifting."""

from collections import defaultdict

from conftest import (
    KEY, condition, medication, observation, patient, pid, run_dataset, write_dataset,
)

from clinic.privacy import MAX_SHIFT_DAYS, date_offset

DATE_COLUMNS = {
    "conditions": ("start_date", "stop_date"),
    "medications": ("start_date", "stop_date"),
    "drug_first_use": ("first_date",),
    "observations": ("obs_date",),
}


def dataset(folder, count=4):
    people = range(1, count + 1)
    return write_dataset(
        folder,
        patients=[patient(n, BIRTHDATE="1961-11-23", DEATHDATE="2019-08-09") for n in people],
        conditions=[condition(n, START="2004-02-29", STOP="2016-12-31") for n in people],
        medications=[medication(n, START="2008-07-19T23:00:00Z") for n in people],
        observations=[observation(n, DATE=f"{d}T09:00:00Z") for n in people
                      for d in ("1961-11-23", "2012-04-01")],
    )


def dates_by_patient(release) -> dict[str, list]:
    """Every retained date of each patient, in a fixed table and column order."""
    found = defaultdict(list)
    for table, columns in DATE_COLUMNS.items():
        for column in columns:
            for token, value in release.rows(
                    f"SELECT patient_token, {column} FROM {table} ORDER BY ALL"):
                found[token].append(value)
    return found


def test_one_offset_per_patient_across_every_table(tmp_path):
    data = dataset(tmp_path / "data")
    plain = dates_by_patient(run_dataset(data, tmp_path / "a", shift=False))
    shifted = dates_by_patient(run_dataset(data, tmp_path / "b", shift=True))
    offsets = set()
    for token, original in plain.items():
        moved = shifted[token]
        assert [d is None for d in moved] == [d is None for d in original]
        days = {(m - o).days for m, o in zip(moved, original) if o is not None}
        assert len(days) == 1, "every date of one patient moves by the same amount"
        offsets |= days
    assert all(0 < abs(d) <= MAX_SHIFT_DAYS for d in offsets) and len(offsets) > 1


def test_offsets_are_secret_derived_and_never_zero():
    values = [date_offset(KEY, pid(n)) for n in range(3000)]
    assert 0 not in values
    assert min(values) >= -MAX_SHIFT_DAYS and max(values) <= MAX_SHIFT_DAYS
    assert min(values) < 0 < max(values)
    other = b"a-completely-different-key-9876543210"
    assert [date_offset(other, pid(n)) for n in range(20)] != values[:20]


def test_reruns_do_not_shift_twice(tmp_path):
    data = dataset(tmp_path / "data")
    one = run_dataset(data, tmp_path / "out", shift=True)
    two = run_dataset(data, tmp_path / "out", shift=True)
    assert one.manifest["outputs"] == two.manifest["outputs"]
    assert dates_by_patient(one) == dates_by_patient(two)


def test_age_is_taken_from_the_original_dates(tmp_path):
    data = write_dataset(tmp_path / "data", patients=[patient(BIRTHDATE="2000-06-15")],
                         medications=[medication(START="2018-06-15T00:00:00Z")])
    release = run_dataset(data, tmp_path / "out", shift=True)
    assert release.rows("SELECT age_years FROM drug_first_use") == [(18,)]


def test_release_is_marked_and_carries_no_original_date_or_offset(tmp_path):
    release = run_dataset(dataset(tmp_path / "data", count=1), tmp_path / "out", shift=True)
    assert release.manifest["date_shift"] == {"applied": True, "max_days": MAX_SHIFT_DAYS}
    assert release.rows("SELECT date_shifted, max_shift_days FROM dataset_info") == [
        (True, MAX_SHIFT_DAYS)]
    text = "".join(f.read_text(encoding="utf-8") for f in release.path.iterdir()
                   if f.suffix != ".duckdb")
    for table in (*DATE_COLUMNS, "patients", "concepts"):
        text += str(release.rows(f"SELECT CAST(t AS VARCHAR) FROM {table} t"))
    for original in ("1961-11-23", "2004-02-29", "2016-12-31", "2008-07-19", "2012-04-01"):
        assert original not in text
    assert "offset" not in text.lower()


def test_unshifted_release_says_so(tmp_path):
    release = run_dataset(dataset(tmp_path / "data"), tmp_path / "out", shift=False)
    assert release.manifest["date_shift"] == {"applied": False, "max_days": 0}
    assert release.rows("SELECT date_shifted FROM dataset_info") == [(False,)]
