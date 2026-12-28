"""Release rehearsal on compatible data unrelated to the challenge cohort."""
import json

from conftest import KEY, patient, condition, medication, observation, write_dataset, run_dataset
from test_api import client_for
from clinic.verification import run_verification


def test_alternate_folder_and_tampering(tmp_path):
    ids = range(700, 731)
    data = write_dataset(
        tmp_path / "another input",
        patients=[patient(i, BIRTHDATE="1993-03-01" if i != 710 else "1993-03-02")
                  for i in ids],
        conditions=[condition(i, START="2014-01-01") for i in ids],
        medications=[medication(i, START="2011-03-01T23:59:00-08:00") for i in ids],
        observations=[observation(i, VALUE="39", UNITS="mmol/mol",
                                  DATE="2011-03-02T00:01:00+09:00") for i in range(700, 711)]
        + [observation(711, DATE="2011-03-01"), observation(712, VALUE="5.7"),
           observation(713, VALUE=""), observation(714, DATE="2011-02-29"),
           observation(999), observation(711, DATE="2011-03-01")])
    out = tmp_path / "warehouse"
    release = run_dataset(data, out, shift=True)
    assert release.manifest["reconciliation"]["observations.csv"] == dict(
        source=17, kept=13, rejected=3, removed=1)
    report = run_verification(out, data, KEY)
    assert report.agreed and report.invariant and report.count == 10
    with client_for(out) as c:
        assert c.get("/summary").json()["patients"] == 31
        assert c.get("/quality").json()["accounting"] is None
        assert c.get("/research-question").json()["result"]["count"] == 10
        evidence = next((out / "verification").glob("*.json"))
        record = json.loads(evidence.read_text())
        record["checked_at"] = "private marker"
        evidence.write_text(json.dumps(record))
        assert c.get("/verification").json() == {"status": "failed"}
        assert c.get("/research-question").status_code == 409
    run_dataset(write_dataset(tmp_path / "tiny"), out, shift=True)
    with client_for(out) as c:
        assert c.get("/verification").json()["status"] == "not_run"
        assert set(c.get("/research-question").json()["result"]) == {"released", "reason"}
