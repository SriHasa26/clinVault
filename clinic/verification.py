"""Compare the SQL engine with the independent reference, before and after shifting."""

import json
import math
import secrets
import tempfile
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb

from clinic import PipelineError, ingest
from clinic.pipeline import RunConfig, key_id, run_pipeline
from clinic.ledger import canonical, fingerprint, digest
from clinic.privacy import pseudonym
from clinic.research import RESEARCH_QUESTION, members, published_sets, releasable
from verify import reference


@dataclass(frozen=True)
class Agreement:
    only_primary: set[str]
    only_reference: set[str]

    @property
    def agreed(self) -> bool:
        return not (self.only_primary or self.only_reference)


def compare(primary: set[str], other: set[str]) -> Agreement:
    """Membership, not size: equal counts of different people do not agree."""
    return Agreement(primary - other, other - primary)


@dataclass
class Report:
    against_reference: Agreement
    shift_effect: Agreement  # shifted warehouse against unshifted
    count: int | None  # None when the privacy rules forbid releasing it
    seconds: dict[str, float] = field(default_factory=dict)

    @property
    def agreed(self) -> bool:
        return self.against_reference.agreed

    @property
    def invariant(self) -> bool:
        return self.shift_effect.agreed


def current_release(out: Path) -> Path | None:
    pointer = out / "CURRENT"
    if not pointer.exists():
        return None
    release = out / "releases" / pointer.read_text(encoding="ascii").strip()
    return release if (release / "manifest.json").exists() else None


def load_manifest(release: Path) -> dict:
    return json.loads((release / "manifest.json").read_text(encoding="utf-8"))


def read_status(out: Path, manifest: dict, database_hash=None) -> dict:
    """not_run, verified or failed, for exactly this release's contents."""
    path = out / "verification" / f"{manifest['run_id']}.json"
    if not path.exists():
        return {"status": "not_run"}
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["status"] == "failed":
            return {"status": "failed"}
        if "checksum" not in saved:
            return {"status": "not_run", "stale": True}
        checksum = saved.pop("checksum")
        if saved["status"] != "verified" or checksum != digest(saved):
            return {"status": "failed"}
        checked = datetime.fromisoformat(saved["checked_at"])
        timings = {k: float(saved["seconds"][k]) for k in ("sql_engine", "reference_engine")}
        if (checked.tzinfo is None or checked > datetime.now(timezone.utc)
                or not all(math.isfinite(n) and n >= 0 for n in timings.values())):
            return {"status": "failed"}
        database_hash = database_hash or ingest.file_sha256(
            out / "releases" / manifest["run_id"] / "clinic.duckdb")
        if (saved["outputs"] == manifest["outputs"]
                and saved.get("dataset") == fingerprint(manifest)
                and saved.get("database_hash") == database_hash
                and saved.get("query") == canonical(RESEARCH_QUESTION)
                and saved["engines_agree"] is True and saved["shift_invariant"] is True):
            return dict(status="verified", engines_agree=True, shift_invariant=True,
                        checked_at=checked.isoformat(), seconds=timings)
        return {"status": "not_run", "stale": True}
    except (ValueError, KeyError, TypeError, OSError, OverflowError):
        return {"status": "failed"}


def _sql_members(release: Path) -> tuple[set[str], list[set[str]], float]:
    with duckdb.connect(str(release / "clinic.duckdb"), read_only=True) as con:
        started = time.perf_counter()
        found = members(con, RESEARCH_QUESTION)
        seconds = time.perf_counter() - started
        return found, published_sets(con), seconds


def run_verification(out: Path, data_dir: Path, key: bytes) -> Report:
    """Verify the current release against `data_dir` and record the outcome."""
    release = current_release(out)
    if release is None:
        raise PipelineError("there is no published release to verify")
    manifest = load_manifest(release)
    if manifest["key_id"] != key_id(key):
        raise PipelineError("this key is not the key the release was built with")
    for source in manifest["sources"]:
        path = data_dir / source["file"]
        if not path.is_file() or ingest.file_sha256(path) != source["sha256"]:
            raise PipelineError(f"{source['file']} is missing or has changed since the release")
    as_of = date.fromisoformat(manifest["as_of"])
    shifted = manifest["date_shift"]["applied"]

    primary, published, sql_seconds = _sql_members(release)

    started = time.perf_counter()
    reference_ids = reference.cohort(data_dir, as_of)
    reference_seconds = time.perf_counter() - started
    from_reference = {pseudonym(key, "patient", i) for i in reference_ids}

    # Rebuild the same data the other way round, in a local folder that is removed.
    with tempfile.TemporaryDirectory() as scratch:
        other = run_pipeline(RunConfig(data_dir, Path(scratch) / "out", key, as_of,
                                       shift_dates=not shifted))
        counterpart, _, _ = _sql_members(other.release_dir)

    population = published[0]
    report = Report(
        against_reference=compare(primary, from_reference),
        shift_effect=compare(primary, counterpart),
        count=len(primary) if releasable(primary, [population]) else None,
        seconds={"sql_engine": round(sql_seconds, 4),
                 "reference_engine": round(reference_seconds, 2)},
    )
    folder = out / "verification"
    folder.mkdir(exist_ok=True)
    evidence = {
        "status": "verified" if report.agreed and report.invariant else "failed",
        "engines_agree": report.agreed,
        "shift_invariant": report.invariant,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "outputs": manifest["outputs"],
        "dataset": fingerprint(manifest),
        "database_hash": ingest.file_sha256(release / "clinic.duckdb"),
        "query": canonical(RESEARCH_QUESTION),
        "seconds": report.seconds,
    }
    target = folder / f"{manifest['run_id']}.json"
    temp = target.with_suffix(f".{secrets.token_hex(6)}.tmp")
    temp.write_text(json.dumps(dict(evidence, checksum=digest(evidence)), indent=2),
                    encoding="utf-8")
    temp.replace(target)
    return report
