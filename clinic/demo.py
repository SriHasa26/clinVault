"""Judge demonstration. No access to the serving warehouse or its key."""
import json
import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter

from pydantic import ValidationError

from clinic.api import Dataset, LedgerUnavailable
from clinic.ledger import canonical
from clinic.pipeline import RunConfig, run_pipeline
from clinic.research import Query, RESEARCH_QUESTION, RESEARCH_TEXT
from clinic.synthetic import condition, observation, patient, pid, write_dataset
from clinic.verification import run_verification


def laboratory(root):
    out = root / "synthetic"
    sizes = {"100001": 20, "100002": 21, "100003": 49, "100004": 1}
    data = write_dataset(
        root / "inputs", patients=[patient(i) for i in range(1, 51)],
        conditions=[condition(i, CODE=code) for code, n in sizes.items()
                    for i in range(1, n+1)],
        observations=[observation(), observation(), observation(99),
                      observation(DATE="2012-02-31"), observation(UNITS="kg"),
                      observation(VALUE="bad")] + [
            observation(i, CODE="80271-0", VALUE="note " + pid(1), TYPE="text", UNITS="")
            for i in range(1, 11)])
    manifest = run_pipeline(RunConfig(data, out, secrets.token_bytes(32), date.today())).manifest
    rules = manifest["rules"]
    checks = {name: rules.get(name) == 1 for name in (
        "event.unknown_patient", "event.invalid_date", "obs.unsupported_unit",
        "obs.not_numeric", "row.duplicate")}
    checks["identifier redacted"] = (rules.get("obs.identifier_text_redacted") == 10
                                     and manifest["leak_scan"]["passed"])
    for name, payload in [
        ("SQL text rejected", {"diagnoses": ["123456' OR 1=1"]}),
        ("invalid operator rejected", {"labs": [dict(
            code="4548-4", unit="%", operator="invalid", value=5.7)]}),
    ]:
        try:
            Query.model_validate(payload)
            checks[name] = False
        except ValidationError:
            checks[name] = True

    def query(*codes):
        return Query(diagnoses=list(codes))

    def blocked(answer):
        return answer.get("released") is False and set(answer) == {"released", "reason"}

    pair = [query("100001"), query("100002")]
    barrier = Barrier(2)
    with closing(Dataset(out)) as dataset:
        checks["small refused"] = blocked(dataset.answer(query("100004")))
        checks["complement refused"] = blocked(dataset.answer(query("100003")))

        def attempt(q):
            barrier.wait(timeout=10)
            return dataset.answer(q)["released"]

        with ThreadPoolExecutor(2) as pool:
            decisions = list(pool.map(attempt, pair))
        checks["race releases exactly one"] = sum(decisions) == 1
        winner = decisions.index(True) if any(decisions) else 0
        loser = pair[1 - winner]
        checks["difference refused"] = blocked(dataset.answer(loser))
        codes = pair[winner].diagnoses + ["100003"]
        a, b = query(*codes), query(*reversed(codes))
        checks["reordered equivalent released"] = (
            canonical(a) == canonical(b) and dataset.answer(a)["released"]
            and dataset.answer(b) == dataset.answer(a))

    with closing(Dataset(out)) as restarted:
        checks["restart refuses difference"] = blocked(restarted.answer(loser))
        restarted.ledger.path.write_bytes(b"corrupt")
        try:
            restarted.answer(a)
            checks["corruption withholds answer"] = False
        except LedgerUnavailable:
            checks["corruption withholds answer"] = True
    return checks


def demonstrate(data, report_path=None):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        out = root / "judge"
        key = secrets.token_bytes(32)
        start = perf_counter()
        manifest = run_pipeline(RunConfig(data, out, key, date.today())).manifest
        print("Ready, pipeline seconds", round(perf_counter()-start, 3), flush=True)
        for name, row in manifest["reconciliation"].items():
            ok = row["source"] == sum(row[k] for k in ("kept", "removed", "rejected"))
            print(name, "source rows", row["source"] if row["source"] >= 10 else "suppressed",
                  "reconciled", ok)
            if not ok:
                return 3
        report = run_verification(out, data, key)
        print("SQL and Python membership agreement", report.agreed, report.seconds)
        print("Date shift membership invariant", report.invariant)
        if not report.agreed or not report.invariant:
            return 3
        with closing(Dataset(out)) as dataset:
            print(RESEARCH_TEXT)
            answer = dataset.answer(RESEARCH_QUESTION, receipt=True)
            print(json.dumps(answer), flush=True)
            if answer.get("count") != report.count:
                return 3
            variant = RESEARCH_QUESTION.model_dump()
            variant["labs"][0]["timing"] = "any_time"
            temporal = dataset.answer(Query.model_validate(variant))
            print("Removing timing criterion", "released" if temporal["released"] else "refused")
        started = perf_counter()
        checks = laboratory(root)
        if report_path:
            from clinic.evidence import save
            save(report_path, manifest, checks, not temporal["released"], perf_counter() - started)
        print(json.dumps({"defenses": checks}, sort_keys=True))
        print("Prescriptions do not prove adherence. Inferred units are provisional.")
        print("Pseudonyms and pairwise checks cannot prevent all linkage or combined queries.")
        return 0 if all(checks.values()) else 3
