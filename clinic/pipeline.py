"""Run every stage, account for every row, and publish all of it or nothing."""

import json
import os
import platform
import secrets
import shutil
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb

from clinic import PipelineError, ingest, normalize
from clinic.privacy import (
    MAX_SHIFT_DAYS, IdentifierIndex, date_offset, pseudonym, scan_release,
)
from clinic.rules import RULE_VERSION, RULES, TERMINAL_ACTIONS

SOURCES = tuple(ingest.REQUIRED)


@dataclass(frozen=True)
class RunConfig:
    data_dir: Path
    out_dir: Path
    key: bytes
    as_of: date
    memory_limit: str = "1500MB"
    threads: int = 4
    shift_dates: bool = True


@dataclass(frozen=True)
class RunResult:
    release_dir: Path
    manifest: dict


class _Clock:
    def __init__(self) -> None:
        self.stage = "start"
        self.seconds: dict[str, float] = {}

    @contextmanager
    def time(self, stage: str) -> Iterator[None]:
        self.stage = stage
        started = time.perf_counter()
        yield
        self.seconds[stage] = round(time.perf_counter() - started, 2)


def run_pipeline(config: RunConfig) -> RunResult:
    data, out = config.data_dir.resolve(), config.out_dir.resolve()
    if not data.is_dir():
        raise PipelineError("the data folder does not exist")
    if out.is_relative_to(data):
        raise PipelineError("the output folder cannot be inside the data folder")
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"
    out.mkdir(parents=True, exist_ok=True)
    for stale in out.glob(".staging-*"):  # left by a killed run; may hold raw spill files
        shutil.rmtree(stale, ignore_errors=True)
    staging = out / f".staging-{run_id}"
    staging.mkdir()
    clock = _Clock()
    try:
        manifest = _build(config, data, staging, run_id, clock)
        release = out / "releases" / run_id
        release.parent.mkdir(exist_ok=True)
        os.rename(staging, release)  # the release appears complete or not at all
        pointer = out / "CURRENT.tmp"
        pointer.write_text(run_id, encoding="ascii")
        os.replace(pointer, out / "CURRENT")
        return RunResult(release, manifest)
    except BaseException as error:
        shutil.rmtree(staging, ignore_errors=True)
        _record_failure(out, run_id, clock.stage, error)
        if not isinstance(error, PipelineError):
            error.add_note(f"stage: {clock.stage}")
        raise


def _record_failure(out: Path, run_id: str, stage: str, error: BaseException) -> None:
    """Only the stage, the error type and our own safe messages are recorded."""
    folder = out / "failed"
    folder.mkdir(exist_ok=True)
    detail = {"run_id": run_id, "status": "failed", "stage": stage,
              "error_type": type(error).__name__,
              "message": str(error) if isinstance(error, PipelineError) else None}
    (folder / f"{run_id}.json").write_text(json.dumps(detail, indent=2), encoding="utf-8")


def _build(config: RunConfig, data: Path, staging: Path, run_id: str, clock: _Clock) -> dict:
    with clock.time("inspect_sources"):
        sources = ingest.inspect(data)
    spill = staging / "spill"
    con = duckdb.connect(config={"memory_limit": config.memory_limit, "threads": config.threads,
                                 "temp_directory": str(spill)})
    try:
        normalize.prepare(con)
        with clock.time("load"):
            for source in sources.values():
                ingest.load(con, source)
                if source.bad_records:
                    con.executemany("INSERT INTO events VALUES (?, ?, 'csv.field_count')",
                                    [(source.name, n) for n in source.bad_records])
        with clock.time("collect_identifiers"):
            identifiers = _identifiers(con)
        with clock.time("normalize"):
            normalize.patients(con, config.as_of)
            ingest.drop_raw(con, "patients")
            for table in ("conditions", "medications"):
                normalize.intervals(con, table, config.as_of)
                ingest.drop_raw(con, table)
            normalize.drug_ingredients(con)
            normalize.observations(con, config.as_of)
            ingest.drop_raw(con, "observations")
            normalize.redact_text(con, identifiers)
        with clock.time("derive_ages"):
            normalize.first_use(con)  # before any date is shifted
        if config.shift_dates:
            with clock.time("date_shift"):
                _offsets(con, config.key)
                normalize.shift_dates(con)
        with clock.time("deidentify_and_write"):
            _tokenise(con, config.key)
            concepts = normalize.concept_rows(con, identifiers)
            outputs = _write_database(con, staging / "clinic.duckdb", concepts, config)
        with clock.time("account_rows"):
            reconciliation = _reconcile(con, sources, outputs)
            rules = _write_audit(con, staging / "audit_log.csv")
    finally:
        con.close()
    shutil.rmtree(spill, ignore_errors=True)

    with clock.time("verify_sources"):
        for source in sources.values():
            if ingest.file_sha256(source.path) != source.sha256:
                raise PipelineError(f"{source.name} changed while the pipeline was running")

    manifest = {
        "run_id": run_id,
        "status": "succeeded",
        "rule_version": RULE_VERSION,
        "as_of": config.as_of.isoformat(),
        "date_shift": {"applied": config.shift_dates,
                       "max_days": MAX_SHIFT_DAYS if config.shift_dates else 0},
        "key_id": key_id(config.key),
        "config": {"memory_limit": config.memory_limit, "threads": config.threads},
        "sources": [{"file": s.name, "bytes": s.size, "records": s.records, "sha256": s.sha256}
                    for s in sources.values()],
        "reconciliation": reconciliation,
        "rules": rules,
        "outputs": outputs,
        "leak_scan": None,
        "timings_seconds": clock.seconds,
        "machine": _machine(),
    }
    with clock.time("leak_scan"):
        _write_reports(staging, manifest)
        manifest["leak_scan"] = scan_release(staging, identifiers)
    _write_reports(staging, manifest)
    return manifest


def key_id(key: bytes) -> str:
    """Says whether two runs used the same key, without revealing it."""
    return pseudonym(key, "key", "identity")[2:14]


def _offsets(con: duckdb.DuckDBPyConnection, key: bytes) -> None:
    """Offsets exist only in memory: they are never written, logged or returned."""
    ids = [r[0] for r in con.execute("SELECT patient_id FROM people").fetchall()]
    con.execute("CREATE TABLE date_offsets AS SELECT unnest($ids::VARCHAR[]) AS patient_id, "
                "unnest($days::INTEGER[]) AS days",
                {"ids": ids, "days": [date_offset(key, i) for i in ids]})


def _identifiers(con: duckdb.DuckDBPyConnection) -> IdentifierIndex:
    """Every identifier in the source, including those on rows later rejected."""
    def column(sql: str) -> list[str]:
        return [r[0] for r in con.execute(sql).fetchall() if r[0]]

    names = column("SELECT DISTINCT unnest([FIRST, LAST, MAIDEN]) FROM raw_patients")
    codes = column("SELECT DISTINCT unnest([Id, SSN, DRIVERS, PASSPORT]) FROM raw_patients")
    codes += column("""
        SELECT DISTINCT ENCOUNTER FROM (
            SELECT ENCOUNTER FROM raw_conditions UNION ALL
            SELECT ENCOUNTER FROM raw_medications UNION ALL
            SELECT ENCOUNTER FROM raw_observations)
        WHERE length(ENCOUNTER) >= 5""")
    addresses = column("SELECT DISTINCT ADDRESS FROM raw_patients")
    return IdentifierIndex(names=names, codes=codes, addresses=addresses)


def _tokenise(con: duckdb.DuckDBPyConnection, key: bytes) -> None:
    queries = {
        "patient": "SELECT DISTINCT patient_id FROM people",
        "encounter": " UNION ".join(
            f"SELECT encounter_id FROM d_{t} WHERE reject_rule IS NULL "
            "AND encounter_id IS NOT NULL" for t in SOURCES[1:]),
    }
    for kind, sql in queries.items():
        ids = [r[0] for r in con.execute(sql).fetchall()]
        con.execute(
            f"CREATE TABLE {kind}_tokens AS SELECT unnest($ids::VARCHAR[]) AS id, "
            "unnest($tokens::VARCHAR[]) AS token",
            {"ids": ids, "tokens": [pseudonym(key, kind, i) for i in ids]})


# The only columns that leave the in-memory database.
OUTPUT_TABLES: dict[str, str] = {
    "patients": """
        SELECT t.token AS patient_token, p.sex
        FROM people p JOIN patient_tokens t ON t.id = p.patient_id ORDER BY ALL""",
    "conditions": """
        SELECT t.token AS patient_token, e.token AS encounter_token, c.code, c.start_date,
               c.stop_date, c.stop_removed, c.after_death
        FROM d_conditions c JOIN patient_tokens t ON t.id = c.patient_id
        LEFT JOIN encounter_tokens e ON e.id = c.encounter_id
        WHERE c.reject_rule IS NULL ORDER BY ALL""",
    "medications": """
        SELECT t.token AS patient_token, e.token AS encounter_token, m.code AS rxnorm_code,
               d.ingredients, m.start_date, m.stop_date, m.stop_removed, m.after_death
        FROM d_medications m JOIN patient_tokens t ON t.id = m.patient_id
        JOIN drug_map d ON d.code = m.code AND d.description = coalesce(m.description, '')
        LEFT JOIN encounter_tokens e ON e.id = m.encounter_id
        WHERE m.reject_rule IS NULL ORDER BY ALL""",
    "drug_first_use": """
        SELECT t.token AS patient_token, f.ingredient, f.first_date, f.age_years
        FROM d_first_use f JOIN patient_tokens t ON t.id = f.patient_id ORDER BY ALL""",
    "observations": """
        SELECT t.token AS patient_token, e.token AS encounter_token, o.code, o.obs_date,
               o.value_num,
               CASE WHEN o.kind = 'text' AND r.rule_id IS NULL THEN o.text_value END AS value_text,
               o.unit_out AS unit, o.unit_status, o.after_death
        FROM d_observations o JOIN patient_tokens t ON t.id = o.patient_id
        LEFT JOIN encounter_tokens e ON e.id = o.encounter_id
        LEFT JOIN text_redactions r ON r.rec = o.rec
        WHERE o.reject_rule IS NULL ORDER BY ALL""",
}


def _write_database(con: duckdb.DuckDBPyConnection, path: Path,
                    concepts: list[tuple[str, str, str]], config: RunConfig) -> dict[str, dict]:
    literal = str(path).replace("'", "''")
    con.execute(f"ATTACH '{literal}' AS warehouse")
    for table, query in OUTPUT_TABLES.items():
        con.execute(f"CREATE TABLE warehouse.{table} AS {query}")
    con.execute("CREATE TABLE warehouse.concepts "
                "(code_system VARCHAR, code VARCHAR, description VARCHAR)")
    if concepts:
        con.executemany("INSERT INTO warehouse.concepts VALUES (?, ?, ?)", concepts)
    con.execute(
        "CREATE TABLE warehouse.dataset_info AS SELECT ?::BOOLEAN AS date_shifted, "
        "?::INTEGER AS max_shift_days, ?::VARCHAR AS rule_version, ?::DATE AS as_of",
        [config.shift_dates, MAX_SHIFT_DAYS if config.shift_dates else 0,
         RULE_VERSION, config.as_of])
    outputs = {}
    for table in (*OUTPUT_TABLES, "concepts", "dataset_info"):
        rows, fingerprint = con.execute(
            f"SELECT count(*), coalesce(sum(hash(t)), 0)::VARCHAR FROM warehouse.{table} t"
        ).fetchone()
        outputs[table] = {"rows": rows, "fingerprint": fingerprint}
    con.execute("DETACH warehouse")
    return outputs


def _reconcile(con: duckdb.DuckDBPyConnection, sources: dict[str, ingest.SourceFile],
               outputs: dict[str, dict]) -> dict[str, dict[str, int]]:
    """Every source record ends in exactly one of kept, rejected or removed."""
    terminal = [rule for rule, (action, _) in RULES.items() if action in TERMINAL_ACTIONS]
    result = {}
    for table, source in sources.items():
        counts = {"rejected": 0, "removed": 0}
        rows = con.execute(
            "SELECT rule_id, count(*), count(DISTINCT rec) FROM events "
            "WHERE source = ? AND rule_id IN (SELECT unnest(?::VARCHAR[])) GROUP BY rule_id",
            [source.name, terminal]).fetchall()
        for rule, events, _ in rows:
            counts[RULES[rule][0]] += events
        distinct = con.execute(
            "SELECT count(DISTINCT rec) FROM events WHERE source = ? "
            "AND rule_id IN (SELECT unnest(?::VARCHAR[]))", [source.name, terminal]).fetchone()[0]
        kept = con.execute(
            f"SELECT count(*) FROM d_{table} WHERE reject_rule IS NULL").fetchone()[0]
        balanced = (source.records == kept + counts["rejected"] + counts["removed"]
                    and distinct == counts["rejected"] + counts["removed"]
                    and outputs[table]["rows"] == kept)
        if not balanced:
            raise PipelineError(f"row accounting does not reconcile for {source.name}")
        result[source.name] = {"source": source.records, "kept": kept, **counts}
    return result


def _write_audit(con: duckdb.DuckDBPyConnection, path: Path) -> dict[str, int]:
    """One line per event: file, record number, rule, action, fixed reason."""
    con.execute("CREATE TABLE rule_text (rule_id VARCHAR, action VARCHAR, reason VARCHAR)")
    con.executemany("INSERT INTO rule_text VALUES (?, ?, ?)",
                    [(rule, action, reason) for rule, (action, reason) in RULES.items()])
    literal = str(path).replace("'", "''")
    con.execute(f"""COPY (
        SELECT e.source AS source_file, e.rec AS record_number, e.rule_id, t.action, t.reason
        FROM events e JOIN rule_text t USING (rule_id) ORDER BY ALL
    ) TO '{literal}' (FORMAT csv, HEADER true)""")
    counted = dict(con.execute("SELECT rule_id, count(*) FROM events GROUP BY 1").fetchall())
    return {rule: counted.get(rule, 0) for rule in RULES}


def _machine() -> dict[str, object]:
    return {"platform": platform.platform(), "processor": platform.processor(),
            "logical_cpus": os.cpu_count(), "ram_gb": _ram_gb(),
            "python": platform.python_version(), "duckdb": duckdb.__version__}


def _ram_gb() -> float | None:
    try:
        if os.name == "nt":
            import ctypes

            kilobytes = ctypes.c_ulonglong()
            ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kilobytes))
            return round(kilobytes.value / 1024**2, 1)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3, 1)
    except (OSError, ValueError, AttributeError):
        return None


def _write_reports(folder: Path, manifest: dict) -> None:
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    lines = ["# ClinVault run report", "",
             f"Run `{manifest['run_id']}`, rules {manifest['rule_version']}, "
             f"as of {manifest['as_of']}.", "", "## Row accounting", "",
             "| File | Source | Kept | Rejected | Removed |", "|---|---|---|---|---|"]
    lines += [f"| {name} | {c['source']} | {c['kept']} | {c['rejected']} | {c['removed']} |"
              for name, c in manifest["reconciliation"].items()]
    lines += ["", "## Rows affected per rule", "", "| Rule | Action | Rows | Reason |",
              "|---|---|---|---|"]
    lines += [f"| {rule} | {RULES[rule][0]} | {count} | {RULES[rule][1]} |"
              for rule, count in manifest["rules"].items()]
    lines += ["", "## Output tables", "", "| Table | Rows |", "|---|---|"]
    lines += [f"| {name} | {info['rows']} |" for name, info in manifest["outputs"].items()]
    dates = ("Dates are shifted per patient. They do not support comparing calendar time "
             "across patients." if manifest["date_shift"]["applied"]
             else "Event dates are EXACT (not shifted).")
    lines += ["", dates, "The output is pseudonymised, not anonymised, and must only be queried",
              "through aggregate counts.", ""]
    (folder / "report.md").write_text("\n".join(lines), encoding="utf-8")
