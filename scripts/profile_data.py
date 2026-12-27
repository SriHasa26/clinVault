"""Read-only profiler for the four Coherent CSV files.

Prints aggregates only: never names, addresses, identifiers or free text.
Patient counts below 10 are shown as "<10". Everything stays in memory
(DuckDB may spill to a temporary directory that is deleted on exit).

Usage: python -I scripts/profile_data.py --data <folder> [--section all]
"""

from __future__ import annotations

import argparse
import csv
import tempfile
from pathlib import Path

import duckdb

TABLES = ("patients", "conditions", "medications", "observations")
DATE_COLUMNS = {
    "patients": ("BIRTHDATE", "DEATHDATE"),
    "conditions": ("START", "STOP"),
    "medications": ("START", "STOP"),
    "observations": ("DATE",),
}
DIABETES_SNOMED = "44054006"
HBA1C_LOINC = "4548-4"


def show(title: str, con: duckdb.DuckDBPyConnection, sql: str) -> None:
    cursor = con.execute(sql)
    names = [d[0] for d in cursor.description]
    print(f"\n### {title}\n" + " | ".join(names))
    for row in cursor.fetchall():
        print(" | ".join("" if v is None else str(v) for v in row))


def private(count_sql: str) -> str:
    """Wrap a patient-count SQL expression so small counts are hidden."""
    return (
        f"CASE WHEN ({count_sql}) BETWEEN 0 AND 9 THEN '<10' "
        f"ELSE CAST(({count_sql}) AS VARCHAR) END"
    )


def stream_counts(data: Path) -> None:
    """Count records with the standard library, independently of DuckDB."""
    print("\n## Streaming record counts (Python csv module)")
    csv.field_size_limit(2**27)
    for table in TABLES:
        with (data / f"{table}.csv").open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            width = len(next(reader))
            rows = ragged = 0
            for row in reader:
                rows += 1
                ragged += len(row) != width
        print(f"{table}: rows={rows} columns={width} wrong_field_count={ragged}")


def load(con: duckdb.DuckDBPyConnection, data: Path) -> dict[str, list[str]]:
    columns: dict[str, list[str]] = {}
    for table in TABLES:
        path = (data / f"{table}.csv").as_posix().replace("'", "''")
        show(
            f"{table}: DuckDB sniffed types",
            con,
            f"SELECT column_name, column_type FROM "
            f"(DESCRIBE SELECT * FROM read_csv('{path}', header=true, sample_size=-1))",
        )
        con.execute(
            f"CREATE TABLE {table} AS SELECT * FROM "
            f"read_csv('{path}', header=true, all_varchar=true, strict_mode=true)"
        )
        columns[table] = [r[0] for r in con.execute(f"DESCRIBE {table}").fetchall()]
    return columns


def profile_shape(con: duckdb.DuckDBPyConnection, columns: dict[str, list[str]]) -> None:
    for table, names in columns.items():
        total = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        print(f"\n## {table}: {total} rows")
        blanks = ", ".join(
            f'count(*) FILTER (WHERE "{c}" IS NULL OR trim("{c}") = \'\') AS "{c}"'
            for c in names
        )
        row = con.execute(f"SELECT {blanks} FROM {table}").fetchone()
        print("blank values:", {c: n for c, n in zip(names, row) if n})
        padded = " OR ".join(f'"{c}" <> trim("{c}")' for c in names)
        print("rows with leading/trailing spaces:",
              con.execute(f"SELECT count(*) FROM {table} WHERE {padded}").fetchone()[0])
        all_cols = ", ".join(f'"{c}"' for c in names)
        show(
            f"{table}: exact duplicate rows",
            con,
            f"SELECT count(*) AS groups, coalesce(sum(n - 1), 0) AS excess_rows FROM "
            f"(SELECT count(*) AS n FROM {table} GROUP BY {all_cols} HAVING count(*) > 1)",
        )
        for column in DATE_COLUMNS[table]:
            show(
                f"{table}.{column}: formats and validity",
                con,
                f"""SELECT regexp_replace("{column}", '[0-9]', '9', 'g') AS pattern,
                       count(*) AS rows,
                       count(*) FILTER (WHERE try_strptime("{column}"[1:10], '%Y-%m-%d') IS NULL)
                           AS invalid_calendar_date,
                       min("{column}"[1:4]) AS min_year, max("{column}"[1:4]) AS max_year
                    FROM {table} WHERE "{column}" IS NOT NULL GROUP BY 1 ORDER BY 2 DESC""",
            )


def profile_keys(con: duckdb.DuckDBPyConnection) -> None:
    print("\n## Relationships and date logic")
    show("patients.Id", con,
         "SELECT count(*) AS rows, count(DISTINCT Id) AS distinct_ids, "
         "count(*) FILTER (WHERE Id IS NULL) AS blank_ids, "
         "count(*) FILTER (WHERE DEATHDATE < BIRTHDATE) AS death_before_birth FROM patients")
    con.execute(
        "CREATE VIEW people AS SELECT Id AS pid, CAST(BIRTHDATE AS DATE) AS birth, "
        "CAST(DEATHDATE AS DATE) AS death FROM patients"
    )
    for table in TABLES[1:]:
        start = "DATE" if table == "observations" else "START"
        stop_check = (
            "count(*) FILTER (WHERE TRY_CAST(t.STOP[1:10] AS DATE) "
            f"< TRY_CAST(t.{start}[1:10] AS DATE))"
            if table != "observations" else "NULL"
        )
        show(f"{table}: references and date logic", con, f"""
            SELECT count(*) FILTER (WHERE p.pid IS NULL) AS unknown_patient_rows,
                   {stop_check} AS stop_before_start,
                   count(*) FILTER (WHERE TRY_CAST(t."{start}"[1:10] AS DATE) < p.birth)
                       AS start_before_birth,
                   count(*) FILTER (WHERE TRY_CAST(t."{start}"[1:10] AS DATE) > p.death)
                       AS start_after_death,
                   min(t."{start}"[1:10]) AS first_date, max(t."{start}"[1:10]) AS last_date
            FROM {table} t LEFT JOIN people p ON t.PATIENT = p.pid""")
        show(f"{table}: patient coverage", con,
             f"SELECT {private(f'count(DISTINCT PATIENT)')} AS patients_referenced, "
             f"(SELECT count(*) FROM people WHERE pid NOT IN "
             f"(SELECT PATIENT FROM {table} WHERE PATIENT IS NOT NULL)) AS patients_without_rows "
             f"FROM {table}")
    for table, key in (
        ("conditions", "PATIENT, CODE, START"),
        ("medications", "PATIENT, CODE, START"),
        ("observations", "PATIENT, CODE, DATE"),
    ):
        value = ", count(DISTINCT VALUE) AS v" if table == "observations" else ""
        conflicting = (
            "count(*) FILTER (WHERE v > 1)" if table == "observations" else "NULL"
        )
        show(f"{table}: repeated clinical key ({key})", con,
             f"SELECT count(*) AS groups, sum(n - 1) AS excess_rows, "
             f"{conflicting} AS groups_with_different_values FROM "
             f"(SELECT count(*) AS n{value} FROM {table} GROUP BY {key} HAVING count(*) > 1)")


def profile_clinical(con: duckdb.DuckDBPyConnection) -> None:
    print("\n## Clinical concepts")
    show(f"SNOMED {DIABETES_SNOMED}", con, f"""
        SELECT DESCRIPTION, count(*) AS rows, {private('count(DISTINCT PATIENT)')} AS patients,
               count(*) FILTER (WHERE STOP IS NULL) AS ongoing_rows
        FROM conditions WHERE CODE = '{DIABETES_SNOMED}' GROUP BY 1""")
    show("Other condition descriptions mentioning diabetes", con, f"""
        SELECT CODE, DESCRIPTION, count(*) AS rows, {private('count(DISTINCT PATIENT)')} AS patients
        FROM conditions WHERE lower(DESCRIPTION) LIKE '%diabet%' AND CODE <> '{DIABETES_SNOMED}'
        GROUP BY 1, 2 ORDER BY 3 DESC""")
    show("Metformin-like medication rows (name and brand search)", con, f"""
        SELECT CODE, DESCRIPTION, count(*) AS rows, {private('count(DISTINCT PATIENT)')} AS patients
        FROM medications
        WHERE regexp_matches(lower(DESCRIPTION),
              'metformin|glucophage|glumetza|fortamet|riomet|janumet|jentadueto|kombiglyze|'
              'synjardy|xigduo|actoplus|invokamet|segluromet|kazano|prandimet')
        GROUP BY 1, 2 ORDER BY 3 DESC""")
    show("RxNorm code/description consistency", con, """
        SELECT count(DISTINCT CODE) AS codes, count(DISTINCT DESCRIPTION) AS descriptions,
          (SELECT count(*) FROM (SELECT CODE FROM medications GROUP BY CODE
             HAVING count(DISTINCT DESCRIPTION) > 1)) AS codes_with_many_descriptions,
          (SELECT count(*) FROM (SELECT DESCRIPTION FROM medications GROUP BY DESCRIPTION
             HAVING count(DISTINCT CODE) > 1)) AS descriptions_with_many_codes
        FROM medications""")
    show("All drug descriptions (drug names only)", con,
         "SELECT CODE, DESCRIPTION, count(*) AS rows FROM medications GROUP BY 1, 2 ORDER BY 2, 1")
    show("Lab codes that look like HbA1c", con, f"""
        SELECT CODE, DESCRIPTION, UNITS, TYPE, count(*) AS rows FROM observations
        WHERE CODE = '{HBA1C_LOINC}' OR regexp_matches(lower(DESCRIPTION), 'a1c|hemoglobin a1')
        GROUP BY ALL""")
    show("HbA1c numeric format", con, f"""
        SELECT regexp_replace(VALUE, '[0-9]+', 'N', 'g') AS shape, count(*) AS rows,
               count(*) FILTER (WHERE TRY_CAST(VALUE AS DOUBLE) IS NULL) AS non_numeric,
               min(TRY_CAST(VALUE AS DOUBLE)) AS min, median(TRY_CAST(VALUE AS DOUBLE)) AS median,
               max(TRY_CAST(VALUE AS DOUBLE)) AS max,
               count(*) FILTER (WHERE TRY_CAST(VALUE AS DOUBLE) = 5.7) AS exactly_5_7,
               count(*) FILTER (WHERE TRY_CAST(VALUE AS DOUBLE) > 5.7) AS above_5_7
        FROM observations WHERE CODE = '{HBA1C_LOINC}' GROUP BY 1 ORDER BY 2 DESC""")
    show("Observation TYPE values", con, """
        SELECT TYPE, count(*) AS rows,
          count(*) FILTER (WHERE TYPE = 'numeric' AND TRY_CAST(VALUE AS DOUBLE) IS NULL)
              AS numeric_type_but_unparseable,
          count(*) FILTER (WHERE UNITS IS NULL) AS blank_units
        FROM observations GROUP BY 1""")
    show("LOINC codes with more than one unit, type or description", con, """
        SELECT CODE, string_agg(DISTINCT coalesce(UNITS, '(blank)'), ', ') AS units,
               string_agg(DISTINCT TYPE, ', ') AS types,
               count(DISTINCT DESCRIPTION) AS descriptions, count(*) AS rows
        FROM observations GROUP BY CODE
        HAVING count(DISTINCT coalesce(UNITS, '(blank)')) > 1 OR count(DISTINCT TYPE) > 1
            OR count(DISTINCT DESCRIPTION) > 1
        ORDER BY rows DESC""")
    show("Distinct observation codes and units", con,
         "SELECT count(DISTINCT CODE) AS codes, count(DISTINCT UNITS) AS units FROM observations")


def profile_age(con: duckdb.DuckDBPyConnection) -> None:
    print("\n## Age and ordering edge cases")
    show("DuckDB leap-day behaviour (synthetic dates)", con, """
        SELECT birth, on_date, date_sub('year', birth, on_date) AS date_sub_years,
               date_diff('year', birth, on_date) AS date_diff_years,
               year(on_date) - year(birth)
                 - CAST((month(on_date), day(on_date)) < (month(birth), day(birth)) AS INT)
                 AS explicit_rule
        FROM (VALUES (DATE '2000-02-29', DATE '2018-02-28'),
                     (DATE '2000-02-29', DATE '2018-03-01'),
                     (DATE '2001-02-28', DATE '2020-02-28'),
                     (DATE '2000-06-15', DATE '2018-06-14'),
                     (DATE '2000-06-15', DATE '2018-06-15')) v(birth, on_date)""")
    con.execute("""
        CREATE VIEW first_met AS
        SELECT PATIENT AS pid, min(CAST(START[1:10] AS DATE)) AS first_date
        FROM medications WHERE lower(DESCRIPTION) LIKE '%metformin%' GROUP BY 1""")
    con.execute("""
        CREATE VIEW aged AS SELECT p.pid, p.birth, f.first_date,
          year(first_date) - year(birth)
            - CAST((month(first_date), day(first_date)) < (month(birth), day(birth)) AS INT) AS age
        FROM first_met f JOIN people p USING (pid)""")
    show("Metformin starters", con, f"""
        SELECT {private('count(*)')} AS starters,
               {private('count(*) FILTER (WHERE age < 18)')} AS under_18,
               {private('count(*) FILTER (WHERE age = 17)')} AS age_17,
               {private('count(*) FILTER (WHERE age = 18)')} AS age_18,
               {private('count(*) FILTER (WHERE month(birth) = 2 AND day(birth) = 29)')}
                   AS born_feb_29,
               {private('count(*) FILTER (WHERE month(birth) = month(first_date) AND day(birth) = day(first_date))')}
                   AS started_on_birthday
        FROM aged""")
    show("Patients born on 29 February (all)", con, f"""
        SELECT {private('count(*) FILTER (WHERE month(birth) = 2 AND day(birth) = 29)')} AS n
        FROM people""")
    show("HbA1c rows relative to first metformin date", con, f"""
        SELECT CASE WHEN CAST(o.DATE[1:10] AS DATE) < f.first_date THEN 'before'
                    WHEN CAST(o.DATE[1:10] AS DATE) = f.first_date THEN 'same day'
                    ELSE 'after' END AS relation, count(*) AS rows
        FROM observations o JOIN first_met f ON o.PATIENT = f.pid
        WHERE o.CODE = '{HBA1C_LOINC}' GROUP BY 1""")


def profile_privacy(con: duckdb.DuckDBPyConnection) -> None:
    print("\n## Privacy risk indicators")
    for label, key in (
        ("birth year + gender", "BIRTHDATE[1:4], GENDER"),
        ("birth year + gender + ZIP", "BIRTHDATE[1:4], GENDER, ZIP"),
        ("full birth date + gender", "BIRTHDATE, GENDER"),
    ):
        show(f"Uniqueness on {label}", con,
             f"SELECT count(*) FILTER (WHERE n = 1) AS unique_patients, "
             f"sum(n) FILTER (WHERE n < 10) AS patients_in_groups_under_10 "
             f"FROM (SELECT count(*) AS n FROM patients GROUP BY {key})")
    show("Patients older than 89 at the latest observation date", con, f"""
        WITH ref AS (SELECT max(CAST(DATE[1:10] AS DATE)) AS d FROM observations)
        SELECT {private("count(*) FILTER (WHERE date_sub('year', birth, coalesce(death, d)) > 89)")} AS n
        FROM people, ref""")
    # Do name or address values appear inside clinical text columns? Counts only.
    con.execute("""
        CREATE TABLE secrets AS SELECT DISTINCT lower(s) AS s FROM (
            SELECT unnest([FIRST, LAST, MAIDEN, ADDRESS, SSN, PASSPORT, DRIVERS, Id]) AS s
            FROM patients) WHERE s IS NOT NULL AND length(s) >= 4""")
    for table, column in (
        ("conditions", "DESCRIPTION"),
        ("medications", "DESCRIPTION"),
        ("medications", "REASONDESCRIPTION"),
        ("observations", "DESCRIPTION"),
        ("observations", "VALUE"),
    ):
        show(f"Identifier values found inside {table}.{column}", con, f"""
            SELECT count(*) AS distinct_texts_containing_identifier FROM
              (SELECT DISTINCT lower({column}) AS t FROM {table}
               WHERE {column} IS NOT NULL AND TRY_CAST({column} AS DOUBLE) IS NULL) x
            WHERE EXISTS (SELECT 1 FROM secrets s WHERE contains(x.t, s.s))""")


def profile_anomalies(con: duckdb.DuckDBPyConnection) -> None:
    """Explain what the first pass flagged. Run with --section anomalies."""
    print("\n## Anomaly follow-up")
    show("Which identifier field matches observation VALUE text", con, """
        WITH s AS (
          SELECT kind, lower(v) AS s FROM (UNPIVOT (SELECT FIRST, LAST, MAIDEN, ADDRESS,
              SSN, PASSPORT, DRIVERS, Id FROM patients) ON COLUMNS(*) INTO NAME kind VALUE v)
          WHERE length(v) >= 4 GROUP BY ALL),
        t AS (SELECT CODE, DESCRIPTION, lower(VALUE) AS t, count(*) AS rows FROM observations
              WHERE TYPE = 'text' GROUP BY ALL)
        SELECT t.CODE, t.DESCRIPTION, s.kind,
               count(DISTINCT t.t) AS matching_texts,
               count(DISTINCT t.t) FILTER (WHERE regexp_matches(t.t,
                   '\\b' || regexp_escape(s.s) || '\\b')) AS whole_word_matches
        FROM t JOIN s ON contains(t.t, s.s) GROUP BY ALL ORDER BY 1, 3""")
    show("Text observation codes (cardinality only)", con, """
        SELECT CODE, DESCRIPTION, count(*) AS rows, count(DISTINCT VALUE) AS distinct_values,
               max(length(VALUE)) AS max_length
        FROM observations WHERE TYPE = 'text' GROUP BY ALL ORDER BY rows DESC""")
    show("Timestamp times of day, and dates that move if converted to IST", con, """
        SELECT 'medications.START' AS col,
               count(*) FILTER (WHERE START[12:19] >= '18:30:00') AS would_move_in_ist
        FROM medications UNION ALL
        SELECT 'observations.DATE', count(*) FILTER (WHERE DATE[12:19] >= '18:30:00')
        FROM observations""")
    show("Medication stop before start: size of the gap", con, """
        SELECT date_diff('day', CAST(START[1:10] AS DATE), CAST(STOP[1:10] AS DATE)) AS days,
               count(*) AS rows,
               count(*) FILTER (WHERE lower(DESCRIPTION) LIKE '%metformin%') AS metformin_rows
        FROM medications WHERE STOP[1:10] < START[1:10] GROUP BY 1 ORDER BY 2 DESC LIMIT 8""")
    show("Records after death: days after", con, """
        WITH d AS (
          SELECT 'observations' AS src, CODE, date_diff('day', CAST(p.DEATHDATE AS DATE),
                 CAST(o.DATE[1:10] AS DATE)) AS days
          FROM observations o JOIN patients p ON p.Id = o.PATIENT
          WHERE o.DATE[1:10] > p.DEATHDATE UNION ALL
          SELECT 'medications', CODE, date_diff('day', CAST(p.DEATHDATE AS DATE),
                 CAST(m.START[1:10] AS DATE))
          FROM medications m JOIN patients p ON p.Id = m.PATIENT
          WHERE m.START[1:10] > p.DEATHDATE)
        SELECT src, count(*) AS rows, min(days) AS min_days, median(days) AS median_days,
               max(days) AS max_days,
               count(*) FILTER (WHERE CODE IN ('69453-9', '69409-1')) AS death_certificate_rows
        FROM d GROUP BY 1""")
    show("Medication rows sharing patient+code+start: what differs", con, """
        SELECT count(*) AS groups,
               count(*) FILTER (WHERE stops > 1) AS differing_stop,
               count(*) FILTER (WHERE encounters > 1) AS differing_encounter,
               count(*) FILTER (WHERE reasons > 1) AS differing_reason
        FROM (SELECT count(DISTINCT coalesce(STOP, '')) AS stops,
                     count(DISTINCT ENCOUNTER) AS encounters,
                     count(DISTINCT coalesce(REASONCODE, '')) AS reasons
              FROM medications GROUP BY PATIENT, CODE, START HAVING count(*) > 1)""")
    show("Observation exact duplicates by code", con, """
        SELECT CODE, DESCRIPTION, sum(n - 1) AS excess_rows FROM
          (SELECT CODE, DESCRIPTION, count(*) AS n FROM observations
           GROUP BY DATE, PATIENT, ENCOUNTER, CODE, DESCRIPTION, VALUE, UNITS, TYPE
           HAVING count(*) > 1) GROUP BY ALL ORDER BY 3 DESC LIMIT 8""")
    show("Same patient+code+timestamp, different values: top codes", con, """
        SELECT CODE, count(*) AS groups FROM (SELECT CODE FROM observations
          GROUP BY PATIENT, CODE, DATE HAVING count(DISTINCT VALUE) > 1)
        GROUP BY CODE ORDER BY 2 DESC LIMIT 8""")
    show("HbA1c rows sharing patient+timestamp", con, """
        SELECT count(*) AS groups, count(*) FILTER (WHERE v > 1) AS conflicting,
               count(*) FILTER (WHERE lo <= 5.7 AND hi > 5.7) AS straddling_5_7
        FROM (SELECT count(DISTINCT VALUE) AS v, min(VALUE::DOUBLE) AS lo,
                     max(VALUE::DOUBLE) AS hi FROM observations
              WHERE CODE = '4548-4' GROUP BY PATIENT, DATE HAVING count(*) > 1)""")
    show("Value ranges for codes with two units or descriptions", con, """
        SELECT CODE, DESCRIPTION, UNITS, count(*) AS rows, min(VALUE::DOUBLE) AS min,
               median(VALUE::DOUBLE) AS median, max(VALUE::DOUBLE) AS max
        FROM observations WHERE TYPE = 'numeric' AND CODE IN
          (SELECT CODE FROM observations GROUP BY CODE HAVING
             count(DISTINCT UNITS) > 1 OR count(DISTINCT DESCRIPTION) > 1)
        GROUP BY ALL ORDER BY CODE, UNITS, DESCRIPTION""")
    show("Metformin indication", con, f"""
        SELECT REASONCODE, REASONDESCRIPTION, count(*) AS rows,
               {private('count(DISTINCT PATIENT)')} AS patients
        FROM medications WHERE lower(DESCRIPTION) LIKE '%metformin%' GROUP BY ALL""")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="folder with the four CSVs")
    parser.add_argument("--section", choices=("profile", "anomalies", "all"), default="all")
    args = parser.parse_args()
    data = args.data
    if args.section != "anomalies":
        stream_counts(data)
    with tempfile.TemporaryDirectory() as spill:
        con = duckdb.connect(
            config={"memory_limit": "1GB", "threads": 4, "temp_directory": spill}
        )
        try:
            columns = load(con, data)
            if args.section != "anomalies":
                profile_shape(con, columns)
                profile_keys(con)
                profile_clinical(con)
                profile_age(con)
                profile_privacy(con)
            if args.section != "profile":
                profile_anomalies(con)
        finally:
            con.close()


if __name__ == "__main__":
    main()
