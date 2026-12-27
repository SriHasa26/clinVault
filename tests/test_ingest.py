"""Loading, schema validation, malformed records, atomic publication, reruns."""

import hashlib
from pathlib import Path

import pytest
from conftest import (
    HEADERS, condition, medication, observation, patient, pid, run_dataset,
    write_csv, write_dataset,
)

from clinic.pipeline import PipelineError


def hashes(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.glob("*.csv")}


def published(out: Path) -> list[Path]:
    return list((out / "releases").glob("*")) if (out / "releases").exists() else []


def test_valid_dataset_loads_all_four_files(run):
    release = run()
    for table in ("patients", "conditions", "medications", "observations"):
        assert release.rows(f"SELECT count(*) FROM {table}") == [(1,)]
    assert release.manifest["status"] == "succeeded"
    assert release.manifest["as_of"] == "2025-01-01"
    assert (release.path.parent.parent / "CURRENT").read_text().strip() == release.path.name


def test_source_files_are_unchanged_and_fingerprinted(tmp_path):
    data = write_dataset(tmp_path / "data")
    before = hashes(data)
    release = run_dataset(data, tmp_path / "out")
    assert hashes(data) == before
    recorded = {s["file"]: s["sha256"] for s in release.manifest["sources"]}
    assert recorded == before


@pytest.mark.parametrize("name", ["patients", "conditions", "medications", "observations"])
def test_missing_file_publishes_nothing(tmp_path, name):
    data = write_dataset(tmp_path / "data")
    (data / f"{name}.csv").unlink()
    with pytest.raises(PipelineError, match=f"{name}.csv"):
        run_dataset(data, tmp_path / "out")
    assert not published(tmp_path / "out")


def test_missing_required_column_is_named(tmp_path):
    data = write_dataset(tmp_path / "data")
    header = [c for c in HEADERS["medications"] if c != "CODE"]
    write_csv(data / "medications.csv", header, [medication()])
    with pytest.raises(PipelineError, match="medications.csv.*CODE"):
        run_dataset(data, tmp_path / "out")
    assert not published(tmp_path / "out")


def test_wrong_field_count_is_rejected_and_numbering_stays_correct(tmp_path):
    data = write_dataset(tmp_path / "data")
    good = ",".join(["2010-01-05", "", pid(1), "e1", "44054006", "Diabetes"])
    bad_date = ",".join(["2010-13-45", "", pid(1), "e1", "44054006", "Diabetes"])
    lines = [",".join(HEADERS["conditions"]), good, "too,short", good + ",extra,extra", bad_date]
    (data / "conditions.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    release = run_dataset(data, tmp_path / "out")
    assert release.events("conditions") == [
        (2, "csv.field_count"), (3, "csv.field_count"), (4, "event.invalid_date")]
    assert release.manifest["reconciliation"]["conditions.csv"] == {
        "source": 4, "kept": 1, "rejected": 3, "removed": 0}


def test_broken_quoting_aborts_without_publishing(tmp_path):
    data = write_dataset(tmp_path / "data")
    text = (data / "conditions.csv").read_text(encoding="utf-8")
    (data / "conditions.csv").write_text(text + '"never closed,1,2\n', encoding="utf-8")
    with pytest.raises(PipelineError, match="conditions.csv"):
        run_dataset(data, tmp_path / "out")
    assert not published(tmp_path / "out")


def test_alternate_layout_with_bom_crlf_reordered_and_extra_columns(tmp_path):
    data = write_dataset(tmp_path / "data")
    header = ["EXTRA", *reversed(HEADERS["observations"])]
    rows = [observation(7, EXTRA="ignored", PATIENT=pid(7))]
    write_csv(data / "observations.csv", header, rows)
    write_csv(data / "patients.csv", HEADERS["patients"], [patient(), patient(7)])
    text = (data / "observations.csv").read_bytes()
    (data / "observations.csv").write_bytes(b"\xef\xbb\xbf" + text)
    release = run_dataset(data, tmp_path / "out")
    assert release.rows("SELECT value_num, unit FROM observations") == [(6.1, "%")]


def test_failed_run_keeps_previous_release(tmp_path):
    data = write_dataset(tmp_path / "data")
    first = run_dataset(data, tmp_path / "out")
    (data / "observations.csv").write_text("not,the,header\n", encoding="utf-8")
    with pytest.raises(PipelineError):
        run_dataset(data, tmp_path / "out")
    assert published(tmp_path / "out") == [first.path]
    assert (tmp_path / "out" / "CURRENT").read_text().strip() == first.path.name
    assert not list((tmp_path / "out").glob(".staging-*"))


def test_failure_after_database_is_written_leaves_no_partial_release(tmp_path, monkeypatch):
    def boom(*_args, **_kwargs):
        raise PipelineError("injected failure")

    monkeypatch.setattr("clinic.pipeline.scan_release", boom)
    with pytest.raises(PipelineError, match="injected"):
        run_dataset(write_dataset(tmp_path / "data"), tmp_path / "out")
    assert not published(tmp_path / "out")
    assert not list((tmp_path / "out").glob(".staging-*"))


def test_reruns_give_identical_results(tmp_path):
    data = write_dataset(
        tmp_path / "data",
        patients=[patient(n) for n in range(1, 13)],
        conditions=[condition(n) for n in range(1, 13)],
        medications=[medication(n) for n in range(1, 13)],
        observations=[observation(n) for n in range(1, 13)] * 2,
    )
    one = run_dataset(data, tmp_path / "out")
    two = run_dataset(data, tmp_path / "out")
    assert one.path != two.path
    assert one.manifest["outputs"] == two.manifest["outputs"]
    assert one.audit == two.audit
