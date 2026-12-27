"""Check the four source files and load them into DuckDB as text."""

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path

import duckdb

from clinic import PipelineError

REQUIRED: dict[str, tuple[str, ...]] = {
    "patients": ("Id", "BIRTHDATE", "DEATHDATE", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST",
                 "MAIDEN", "GENDER", "ADDRESS"),
    "conditions": ("START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"),
    "medications": ("START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"),
    "observations": ("DATE", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION", "VALUE", "UNITS",
                     "TYPE"),
}
MAX_FIELD = 16_000_000


@dataclass(frozen=True)
class SourceFile:
    table: str
    path: Path
    header: tuple[str, ...]
    records: int  # data records, header excluded, blank lines ignored
    bad_records: tuple[int, ...]  # 1-based record numbers with a wrong field count
    size: int
    sha256: str

    @property
    def name(self) -> str:
        return self.path.name


def file_sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _inspect_one(table: str, path: Path) -> SourceFile:
    """One streaming pass with the standard library, independent of DuckDB."""
    name = path.name
    if not path.is_file():
        raise PipelineError(f"{name} is missing from the data folder")
    csv.field_size_limit(MAX_FIELD)
    records, bad = 0, []
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            header = tuple(next(reader, ()))
            missing = [c for c in REQUIRED[table] if c not in header]
            if missing:
                raise PipelineError(f"{name} is missing required columns: {', '.join(missing)}")
            if len(set(header)) != len(header):
                raise PipelineError(f"{name} repeats a column name")
            for row in reader:
                if row:
                    records += 1
                    if len(row) != len(header):
                        bad.append(records)
    except UnicodeDecodeError:
        raise PipelineError(f"{name} is not valid UTF-8") from None
    except csv.Error:
        raise PipelineError(f"{name}: malformed CSV near record {records + 1}") from None
    return SourceFile(table, path, header, records, tuple(bad), path.stat().st_size,
                      file_sha256(path))


def inspect(data_dir: Path) -> dict[str, SourceFile]:
    return {table: _inspect_one(table, data_dir / f"{table}.csv") for table in REQUIRED}


def load(con: duckdb.DuckDBPyConnection, source: SourceFile) -> None:
    """Create view `raw_<table>`: record number, required columns, row hash, padded flag.

    Every column is read as text. Columns are addressed by position, so a header
    from an untrusted file never becomes part of the SQL.
    """
    positions = range(len(source.header))
    columns = ", ".join(f"'c{i}': 'VARCHAR'" for i in positions)
    picked = ", ".join(
        f'nullif(trim(c{source.header.index(c)}), \'\') AS "{c}"' for c in REQUIRED[source.table])
    whole_row = ", ".join(f"coalesce(trim(c{i}), '')" for i in positions)
    padded = " OR ".join(f"coalesce(c{i} <> trim(c{i}), false)" for i in positions)
    con.execute(
        f"""CREATE TABLE loaded_{source.table} AS
            SELECT {picked},
                   md5_number(concat_ws(chr(31), {whole_row})) AS row_hash,
                   ({padded}) AS padded
            FROM read_csv(?, columns={{{columns}}}, header=true, auto_detect=false, delim=',',
                          quote='"', escape='"', strict_mode=true, ignore_errors=true,
                          parallel=false, max_line_size={MAX_FIELD})""",
        [source.path.as_posix()])
    loaded = con.execute(f"SELECT count(*) FROM loaded_{source.table}").fetchone()[0]
    if loaded != source.records - len(source.bad_records):
        raise PipelineError(f"{source.name}: the two CSV readers disagree on the record count")
    # The k-th loaded row is the k-th record that has the right number of fields.
    if source.bad_records:
        con.execute(
            f"""CREATE TABLE positions_{source.table} AS
                SELECT row_number() OVER (ORDER BY n) - 1 AS position, n AS rec
                FROM range(1, {source.records + 1}) t(n)
                WHERE n NOT IN (SELECT unnest(?::BIGINT[]))""", [list(source.bad_records)])
        con.execute(f"""CREATE VIEW raw_{source.table} AS SELECT p.rec, l.*
                        FROM loaded_{source.table} l
                        JOIN positions_{source.table} p ON p.position = l.rowid""")
    else:
        con.execute(f"CREATE VIEW raw_{source.table} AS "
                    f"SELECT rowid + 1 AS rec, * FROM loaded_{source.table}")


def drop_raw(con: duckdb.DuckDBPyConnection, table: str) -> None:
    con.execute(f"DROP VIEW raw_{table}")
    con.execute(f"DROP TABLE loaded_{table}")
