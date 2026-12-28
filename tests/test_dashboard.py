import json

from test_api import build, client_for
from clinic import evidence
from clinic.verification import current_release, load_manifest


def test_shell_without_data(tmp_path):
    with client_for(tmp_path) as c:
        assert "/static/app.js" in c.get("/").text
        for name in ("app.js", "ui.js", "studio.js", "pages.js", "styles.css", "logo.svg"):
            assert c.get("/static/" + name).status_code == 200
        for name in ("api.py", "manifest.json", "clinic.duckdb", "%2e%2e/api.py"):
            assert c.get("/static/" + name).status_code == 404
        assert c.get("/docs").status_code == 200
        assert c.get("/ready").status_code == 503


def test_dashboard_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr("clinic.__main__.state_dir", lambda: tmp_path)
    _, out = build(tmp_path)
    manifest = load_manifest(current_release(out))
    path = tmp_path / "defenses.json"
    with client_for(out) as c:
        assert c.get("/quality").json()["accounting"] is None
        result = c.get("/research-question?receipt=true").json()["result"]
        assert evidence.digest(json.loads(result["canonical_payload"])) == result["receipt"]["checksum"]
        assert c.get("/defenses").json() == {"state": "missing"}
        checks = dict.fromkeys(evidence.CHECKS, True)
        evidence.save(path, manifest, checks, True, 1.0)
        assert all(c.get("/defenses").json()["checks"])
        evidence.save(path, dict(manifest, as_of="different"), checks, True, 1.0)
        assert c.get("/defenses").json() == {"state": "stale"}
        checks["small refused"] = "private"
        evidence.save(path, manifest, checks, True, 1.0)
        assert c.get("/defenses").json() == {"state": "invalid"}
        assert c.post("/defenses").status_code == 405
        assert c.post("/query?receipt=true", json={"diagnoses":["123456"]}).json().keys() == {"released","reason"}
