"""Read-only HTTP interface. Every answer is an aggregate; refusals carry no number."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from time import perf_counter
import sqlite3

import duckdb
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from clinic import evidence, copilot
from clinic.ledger import Ledger, encode, fingerprint
from clinic.receipts import issue
from clinic.ingest import file_sha256
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from clinic.privacy import MIN_GROUP
from clinic.research import (
    RESEARCH_QUESTION, RESEARCH_TEXT, Drug, Lab, Query, inferred_codes, members,
    published_sets,
)
from clinic.verification import current_release, load_manifest, read_status

REFUSAL = (f"Not released: the answer would describe fewer than {MIN_GROUP} patients, "
           "directly or by comparison with prior releases.")
KNOWN_FIELDS = {"body", "diagnoses", "drug", "labs", *Drug.model_fields, *Lab.model_fields}
INFERRED_CAVEAT = ("Some values of a queried test had their unit inferred from their size, "
                   "not reported. Treat results as provisional.")


def _error(status: int, message: str, **extra: object) -> JSONResponse:
    return JSONResponse({"error": message, **extra}, status_code=status)


class LedgerUnavailable(Exception):
    pass


class Dataset:
    """One published release, opened read-only with file access disabled."""

    def __init__(self, out: Path) -> None:
        self.out = out
        release = current_release(out)
        self.manifest = load_manifest(release) if release else None
        self.con = None
        if release:
            self.con = duckdb.connect(
                str(release / "clinic.duckdb"), read_only=True,
                config={"enable_external_access": False, "threads": 2})
            self.published = published_sets(self.con)
            self.inferred = inferred_codes(self.con)
            self.database_hash = file_sha256(release / "clinic.duckdb")
            try:
                self.ledger = Ledger(out, self.manifest, self.published)
            except (OSError, sqlite3.Error, ValueError):
                self.ledger = None

    def close(self) -> None:
        if self.con:
            self.con.close()

    def verification(self) -> dict:
        return read_status(self.out, self.manifest, self.database_hash)

    def answer(self, query: Query, receipt=False) -> dict:
        started = perf_counter()
        with self.con.cursor() as cursor:
            cohort = members(cursor, query)
        try:
            if self.ledger is None:
                raise ValueError("ledger unavailable")
            allowed = self.ledger.allow(cohort)
        except (OSError, sqlite3.Error, ValueError, TypeError):
            raise LedgerUnavailable from None
        if not allowed:
            return {"released": False, "reason": REFUSAL}
        caveats = [INFERRED_CAVEAT] if any(lab.code in self.inferred for lab in query.labs) else []
        result = {"released": True, "count": len(cohort), "caveats": caveats}
        if receipt:
            result["receipt"] = issue(query, len(cohort), self.manifest,
                                      self.verification()["status"], started)
            result["canonical_payload"] = encode({
                k: v for k, v in result["receipt"].items() if k != "checksum"})
        return result

    def summary(self) -> dict:
        """Lists only what at least MIN_GROUP patients share. No per-item counts."""
        with self.con.cursor() as cursor:
            def values(sql: str) -> list[tuple]:
                return cursor.execute(sql).fetchall()

            population = len(self.published[0])
            drugs = values(
                "SELECT ingredient FROM drug_first_use GROUP BY 1 "
                f"HAVING count(DISTINCT patient_token) >= {MIN_GROUP} ORDER BY 1")
            diagnoses = values(
                "SELECT c.code, any_value(k.description) FROM conditions c LEFT JOIN concepts k "
                "ON k.code_system = 'SNOMED' AND k.code = c.code GROUP BY c.code "
                f"HAVING count(DISTINCT c.patient_token) >= {MIN_GROUP} ORDER BY c.code")
            labs = values(
                "SELECT o.code, any_value(k.description), o.unit FROM observations o "
                "LEFT JOIN concepts k ON k.code = o.code AND k.code_system <> 'RXNORM' "
                "WHERE o.value_num IS NOT NULL GROUP BY o.code, o.unit "
                f"HAVING count(DISTINCT o.patient_token) >= {MIN_GROUP} ORDER BY o.code")
        return {
            "patients": population if population >= MIN_GROUP else None,
            "date_shifted": self.manifest["date_shift"]["applied"],
            "as_of": self.manifest["as_of"],
            "diagnoses": [{"code": c, "description": d} for c, d in diagnoses],
            "drug_ingredients": [d for (d,) in drugs],
            "lab_tests": [{"code": c, "description": d, "unit": u} for c, d, u in labs],
        }

    def quality(self) -> dict:
        """The pipeline manifest, without paths, key id or small row counts."""
        m = self.manifest

        def safe(count: int) -> int | str:
            return f"<{MIN_GROUP}" if 0 < count < MIN_GROUP else count

        # Only reviewed public sources qualify for per-file accounting.
        return {
            "accounting": evidence.accounting(m), "dataset": fingerprint(m),
            "rule_version": m["rule_version"], "as_of": m["as_of"],
            "date_shift": m["date_shift"],
            "sources": [{"file": s["file"], "sha256": s["sha256"]} for s in m["sources"]],
            "row_accounting_reconciles": True,  # a release is not published otherwise
            "rows_affected_per_rule": {k: safe(v) for k, v in m["rules"].items()},
            "leak_scan_passed": m["leak_scan"]["passed"],
            "timings_seconds": m["timings_seconds"],
        }


def create_app(out: Path, allowed_hosts: list[str] | None = None) -> FastAPI:
    state: dict[str, Dataset] = {}

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        state["data"] = Dataset(out)
        yield
        state.pop("data").close()

    app = FastAPI(title="ClinVault", version="0.6.0", lifespan=lifespan, redoc_url=None,
                  description="Aggregate patient counts over a pseudonymised clinical dataset.")

    @app.middleware("http")
    async def no_stack_traces(request: Request, call_next):
        try:
            return await call_next(request)
        except Exception:  # details could quote data, so none are returned or logged
            return _error(500, "internal error")

    # Stops a web page from reaching a local server through DNS rebinding.
    app.add_middleware(TrustedHostMiddleware,
                       allowed_hosts=allowed_hosts or ["127.0.0.1", "localhost"])

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        """Say which field and what kind of problem. Never repeat what was sent."""
        problems = [{
            "field": ".".join(str(p) if isinstance(p, int) or p in KNOWN_FIELDS
                              else "unknown" for p in item["loc"]),
            "problem": item["type"],
        } for item in error.errors()[:10]]
        return _error(422, "invalid query", details=problems)

    def data() -> Dataset | None:
        dataset = state.get("data")
        return dataset if dataset and dataset.con else None

    def guarded(build):
        """Run `build` on a loaded, not-failed dataset."""
        dataset = data()
        if dataset is None:
            return _error(503, "no published dataset")
        if dataset.verification()["status"] == "failed":
            return _error(409, "independent verification failed; answers are withheld")
        try:
            return build(dataset)
        except LedgerUnavailable:
            return _error(503, "privacy history unavailable")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/ready")
    def ready():
        dataset = data()
        if dataset is None:
            return _error(503, "no published dataset")
        return {"ready": True, "date_shifted": dataset.manifest["date_shift"]["applied"]}

    @app.get("/summary")
    def summary():
        return guarded(Dataset.summary)

    @app.get("/copilot/official")
    def official_criteria():
        # The existing research-question route executes a query. Review needs only its definition.
        return {"question": RESEARCH_TEXT, "query": RESEARCH_QUESTION.model_dump()}

    @app.post("/copilot/interpret")
    def interpret(body: copilot.Question):
        return copilot.interpret(body)

    @app.post("/query")
    def query(body: Query, receipt: bool = False):
        return guarded(lambda d: d.answer(body, receipt))

    @app.get("/research-question")
    def research_question(receipt: bool = False):
        return guarded(lambda d: {
            "question": RESEARCH_TEXT,
            "query": RESEARCH_QUESTION.model_dump(),
            "result": d.answer(RESEARCH_QUESTION, receipt),
            "verification": d.verification(),
        })

    @app.get("/verification")
    def verification():
        dataset = data()
        return dataset.verification() if dataset else _error(503, "no published dataset")

    @app.get("/quality")
    def quality():
        dataset = data()
        return dataset.quality() if dataset else _error(503, "no published dataset")

    static = Path(__file__).with_name("static")
    app.mount("/static", StaticFiles(directory=static), name="static")

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(static / "index.html", headers={"Cache-Control": "no-store"})

    @app.get("/defenses", include_in_schema=False)
    def defenses():
        from clinic.__main__ import state_dir
        return evidence.load(state_dir() / "defenses.json", state["data"].manifest)

    return app
