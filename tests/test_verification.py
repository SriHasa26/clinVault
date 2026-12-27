"""The verify command: same data, same key, same members, before and after shifting."""

import subprocess
import sys
from pathlib import Path

import pytest
from conftest import KEY, medication, run_dataset, write_dataset

from clinic import PipelineError
from clinic.verification import read_status, run_verification

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize("shift", [False, True])
def test_engines_agree_and_shifting_does_not_change_members(tmp_path, shift):
    data = write_dataset(tmp_path / "data")
    release = run_dataset(data, tmp_path / "out", shift=shift)
    assert read_status(tmp_path / "out", release.manifest)["status"] == "not_run"
    report = run_verification(tmp_path / "out", data, KEY)
    assert report.agreed and report.invariant
    assert read_status(tmp_path / "out", release.manifest)["status"] == "verified"
    assert set(report.seconds) >= {"sql_engine", "reference_engine"}


def test_verification_refuses_the_wrong_key_or_changed_data(tmp_path):
    data = write_dataset(tmp_path / "data")
    run_dataset(data, tmp_path / "out")
    with pytest.raises(PipelineError, match="key"):
        run_verification(tmp_path / "out", data, b"a-completely-different-key-9876543210")
    write_dataset(data, medications=[medication(START="2001-01-01T00:00:00Z")])
    with pytest.raises(PipelineError, match="changed"):
        run_verification(tmp_path / "out", data, KEY)


def test_verify_command(tmp_path):
    data = write_dataset(tmp_path / "data")
    key_file = tmp_path / "secret.key"
    key_file.write_bytes(KEY)
    run_dataset(data, tmp_path / "out", shift=True)
    done = subprocess.run(
        [sys.executable, "-m", "clinic", "verify", "--data", str(data), "--out",
         str(tmp_path / "out"), "--key-file", str(key_file)],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert done.returncode == 0, done.stderr
    assert "engines agree" in done.stdout and "refused" in done.stdout  # a cohort of one
