"""Opt-in local regression on the profiled challenge download only."""
import os
from pathlib import Path

if "CLINVAULT_REGRESSION_DATA" in os.environ:
    def test_official_demo(capsys):
        import json
        from clinic.demo import demonstrate
        from clinic.ingest import file_sha256

        data = Path(os.environ["CLINVAULT_REGRESSION_DATA"])
        for name, prefix in zip(("patients", "conditions", "medications", "observations"),
                                ("74d1c883ff5642b6", "f2bf7d3ac48c8ef1",
                                 "24b77210359a7a68", "ef55fdfdb58fa4c7")):
            assert file_sha256(data / f"{name}.csv").startswith(prefix)
        assert demonstrate(data) == 0
        output = capsys.readouterr().out
        receipt = next(json.loads(line)["receipt"] for line in output.splitlines()
                       if line.startswith('{"released"'))
        assert receipt["count"] == 66 and receipt["verification"] == "verified"
        assert "Date shift membership invariant True" in output
        assert "Removing timing criterion refused" in output
