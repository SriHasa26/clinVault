import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from test_api import build, client_for
from conftest import KEY

from clinic.ledger import Ledger, canonical, digest
from clinic.research import Query, RESEARCH_QUESTION
from clinic.verification import run_verification


def ledger(root, version="v1", reverse=False):
    tokens = [str(i) for i in range(100)]
    return Ledger(root, {"sources": [], "rule_version": version, "as_of": "today",
                         "key_id": "test", "date_shift": {}},
                  [list(reversed(tokens)) if reverse else tokens])


def group(start, end):
    return set(map(str, range(start, end)))


@pytest.mark.parametrize("start,end,safe", [
    (0, 20, True), (0, 21, False), (0, 19, False), (0, 30, True),
    (1, 21, False), (1, 40, False), (10, 30, True), (20, 40, True),
    (0, 91, False), (40, 49, False), (50, 50, False)])
def test_pairs_across_restart(tmp_path, start, end, safe):
    assert ledger(tmp_path).allow(group(0, 20))
    assert ledger(tmp_path, reverse=True).allow(group(start, end)) is safe


def test_isolation(tmp_path):
    assert ledger(tmp_path).allow(group(0, 20))
    assert ledger(tmp_path, "v2").allow(group(0, 21))
    assert not ledger(tmp_path).allow(group(0, 21))


def test_concurrency(tmp_path):
    stores = [ledger(tmp_path), ledger(tmp_path)]
    barrier = Barrier(2)

    def attempt(i):
        barrier.wait(timeout=10)
        return stores[i].allow(group(0, 20+i))

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [False, True]


def test_canonical():
    a, b = "123456", "654321"
    assert canonical(Query(diagnoses=[a,b,a])) == canonical(Query(diagnoses=[b,a]))


def test_receipts_and_failure(tmp_path):
    data, out = build(tmp_path)
    url = "/query?receipt=true"
    q = RESEARCH_QUESTION.model_dump()
    with client_for(out) as c:
        assert c.post(url, json=q).json()["receipt"]["verification"] == "not_run"
    run_verification(out, data, KEY)
    with client_for(out) as c:
        receipt = c.post(url, json=q).json()["receipt"]
        assert receipt.pop("checksum") == digest(receipt)
        assert receipt["verification"] == "verified"
        assert not any(s in json.dumps(receipt) for s in ("P_", "mask", "key_id", "members"))
        other = c.post(url, json={"diagnoses": q["diagnoses"]}).json()
        assert other["receipt"]["verification"] == "not_run"
        blocked = c.post(url, json={"diagnoses": ["123456"]}).json()
        assert set(blocked) == {"released", "reason"} and not blocked["released"]
        path = next((out / "ledger").glob("*.sqlite"))
        path.write_bytes(b"broken")
        assert c.post(url, json=q).status_code == 503
    path.unlink()
    with client_for(out) as c:
        assert c.get("/research-question").status_code == 503


def test_demo_isolation_and_report(tmp_path, monkeypatch, capsys):
    from clinic.demo import demonstrate
    from clinic.synthetic import write_dataset, pid

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    source = write_dataset(tmp_path / "data")
    before = [p.read_bytes() for p in sorted(source.iterdir())]
    assert demonstrate(source) == 0
    output = capsys.readouterr().out
    assert pid(1) not in output and "P_" not in output and str(tmp_path) not in output
    report = json.loads(next(line for line in output.splitlines() if line.startswith('{"defenses"')))
    assert len(report["defenses"]) >= 14
    assert all(v is True for v in report["defenses"].values())
    assert not (tmp_path / "clinvault").exists()
    assert before == [p.read_bytes() for p in sorted(source.iterdir())]


def test_identical_rebuild_reuses_history(tmp_path):
    from conftest import run_dataset
    from clinic.api import Dataset
    from contextlib import closing

    data, out = build(tmp_path, others=60)
    with closing(Dataset(out)) as first:
        path = first.ledger.path
        tokens = sorted(first.published[0] - first.published[1])
        assert first.ledger.allow(set(tokens[:20]))
    run_dataset(data, out, shift=True)
    with closing(Dataset(out)) as second:
        assert second.ledger.path == path
        assert not second.ledger.allow(set(tokens[:21]))
