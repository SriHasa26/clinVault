"""The query API: aggregate answers only, refusals, safe errors, verification state."""

import duckdb
import pytest
from conftest import (
    KEY, condition, medication, observation, patient, pid, run_dataset, write_dataset,
)
from fastapi.testclient import TestClient

from clinic.__main__ import build_parser
from clinic.api import create_app
from clinic.privacy import pseudonym
from clinic.verification import run_verification

HBA1C = {"code": "4548-4", "unit": "%", "operator": "gt", "value": 5.7}


def build(tmp_path, qualifying=12, low=0, others=15, shift=True):
    """`qualifying` meet the question, `low` have low HbA1c, `others` only exist."""
    treated = range(1, qualifying + low + 1)
    everyone = range(1, qualifying + low + others + 1)
    data = write_dataset(
        tmp_path / "data",
        patients=[patient(n) for n in everyone],
        conditions=[condition(n) for n in treated],
        medications=[medication(n) for n in treated],
        observations=[observation(n, VALUE="6.1" if n <= qualifying else "5.0")
                      for n in treated],
    )
    run_dataset(data, tmp_path / "out", shift=shift)
    return data, tmp_path / "out"


def client_for(out) -> TestClient:
    return TestClient(create_app(out, allowed_hosts=["testserver"]))


def refused(response) -> bool:
    body = response.json()
    result = body.get("result", body)
    return response.status_code == 200 and result["released"] is False and "count" not in result


def test_research_question_is_answered_as_a_count(tmp_path):
    _, out = build(tmp_path, qualifying=12, low=15)
    with client_for(out) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/ready").json() == {"ready": True, "date_shifted": True}
        body = client.get("/research-question").json()
        assert body["result"] == {"released": True, "count": 12, "caveats": []}
        assert body["verification"]["status"] == "not_run"
        assert client.post("/query", json=body["query"]).json() == body["result"]


@pytest.mark.parametrize("sizes, expected", [
    ({"qualifying": 10, "others": 15}, 10),
    ({"qualifying": 9, "others": 30}, None),           # small count
    ({"qualifying": 11, "others": 1}, None),           # complement of the population is 1
])
def test_small_counts_and_complements_are_refused(tmp_path, sizes, expected):
    _, out = build(tmp_path, **sizes)
    with client_for(out) as client:
        response = client.get("/research-question")
        if expected is None:
            assert refused(response)
        else:
            assert response.json()["result"]["count"] == expected


def test_queries_close_to_the_published_answer_are_refused(tmp_path):
    """Dropping the lab gives 15 against a published 12, which would isolate 3 people."""
    _, out = build(tmp_path, qualifying=12, low=3, others=20)
    with client_for(out) as client:
        assert client.get("/research-question").json()["result"]["count"] == 12
        near = {"diagnoses": ["44054006"], "drug": {"ingredient": "metformin"}}
        assert refused(client.post("/query", json=near))
        same_people = {"labs": [HBA1C]}
        assert client.post("/query", json=same_people).json()["count"] == 12


def test_zero_and_small_refusals_look_the_same(tmp_path):
    _, out = build(tmp_path, qualifying=3, others=30)
    with client_for(out) as client:
        none = client.post("/query", json={"diagnoses": ["999999999"]})
        few = client.post("/query", json={"diagnoses": ["44054006"]})
        assert refused(none) and refused(few) and none.json() == few.json()


@pytest.mark.parametrize("bad", [
    {"diagnoses": ["1'; DROP TABLE patients; --"]},
    {"drug": {"ingredient": "x' UNION SELECT patient_token FROM patients --"}},
    {"labs": [{**HBA1C, "operator": ">0 OR 1=1"}]},
    {"labs": [{**HBA1C, "unit": "%' OR 1=1 --"}]},
    {"select": "*"},
    {pid(1): "x"},
    {"drug": {"ingredient": pid(1)}},
    {"labs": [{**HBA1C, "value": "five"}]},
    {},
])
def test_bad_queries_fail_without_echoing_the_input(tmp_path, bad):
    _, out = build(tmp_path)
    with client_for(out) as client:
        response = client.post("/query", json=bad)
        assert response.status_code == 422
        text = response.text.lower()
        for fragment in (pid(1), "drop table", "union", "or 1=1", "five", "select"):
            assert fragment.lower() not in text
        assert client.get("/research-question").json()["result"]["count"] == 12


def test_broken_json_and_unknown_routes_are_safe(tmp_path):
    _, out = build(tmp_path)
    with client_for(out) as client:
        broken = client.post("/query", content=b'{"a": "' + pid(1).encode(),
                             headers={"content-type": "application/json"})
        assert broken.status_code == 422 and pid(1) not in broken.text
        assert client.get(f"/patients/{pid(1)}").status_code == 404
        assert client.get("/health", headers={"host": "evil.example"}).status_code == 400


def test_no_route_returns_records_tokens_or_paths(tmp_path):
    _, out = build(tmp_path)
    app = create_app(out, allowed_hosts=["testserver"])
    routes = {r.path for r in app.routes if getattr(r, "include_in_schema", False)}
    assert routes == {"/health", "/ready", "/summary", "/query", "/research-question",
                      "/verification", "/quality", "/copilot/interpret", "/copilot/official"}
    with TestClient(app) as client:
        for path in routes - {"/query"}:
            if path == "/copilot/interpret":
                response = client.post(path, json={"question": "Count patients taking metformin"})
            else:
                response = client.get(path)
            assert response.status_code == 200
            if path.startswith("/copilot/"):
                assert not {"result", "count", "receipt"}.intersection(response.json())
            text = response.text
            assert "P_" not in text and "E_" not in text, path
            assert str(tmp_path) not in text and "clinvault" not in text.lower(), path
            assert "key_id" not in text, path


def test_summary_lists_only_what_ten_patients_share(tmp_path):
    _, out = build(tmp_path, qualifying=9, others=6)
    with client_for(out) as client:
        summary = client.get("/summary").json()
        assert summary["patients"] == 15 and summary["date_shifted"] is True
        assert summary["drug_ingredients"] == [] and summary["lab_tests"] == []


def test_summary_of_a_tiny_dataset_hides_the_population(tmp_path):
    _, out = build(tmp_path, qualifying=2, others=1)
    with client_for(out) as client:
        assert client.get("/summary").json()["patients"] is None


def test_quality_summary_hides_small_counts(tmp_path):
    data = write_dataset(tmp_path / "data",
                         patients=[patient(n) for n in range(1, 13)],
                         observations=[observation(n) for n in range(1, 13)]
                         + [observation(99)])
    run_dataset(data, tmp_path / "out", shift=True)
    with client_for(tmp_path / "out") as client:
        quality = client.get("/quality").json()
        assert quality["rows_affected_per_rule"]["event.unknown_patient"] == "<10"
        assert quality["row_accounting_reconciles"] is True
        assert "sha256" in quality["sources"][0] and "records" not in quality["sources"][0]


def test_verification_status_is_reported_and_disagreement_blocks_answers(tmp_path):
    data, out = build(tmp_path, qualifying=12, low=15)
    report = run_verification(out, data, KEY)
    assert report.agreed and report.invariant
    with client_for(out) as client:
        assert client.get("/verification").json()["status"] == "verified"
    release = out / "releases" / (out / "CURRENT").read_text()
    with duckdb.connect(str(release / "clinic.duckdb")) as con:
        member = pseudonym(KEY, "patient", pid(1))  # patient 1 is in the cohort
        con.execute("DELETE FROM conditions WHERE patient_token = ?", [member])
    broken = run_verification(out, data, KEY)
    assert not broken.agreed
    with client_for(out) as client:
        assert client.get("/verification").json()["status"] == "failed"
        for response in (client.get("/research-question"),
                         client.post("/query", json={"diagnoses": ["44054006"]})):
            assert response.status_code == 409 and "count" not in response.text


def test_api_without_a_release_is_not_ready(tmp_path):
    with client_for(tmp_path / "empty") as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
        assert client.get("/research-question").status_code == 503


def test_server_binds_locally_by_default():
    assert build_parser().parse_args(["serve"]).host == "127.0.0.1"
