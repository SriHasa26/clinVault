"""Cleaning rules, applied in SQL to the raw views.

For each source a `d_<table>` table holds every record with its typed values and
`reject_rule` (NULL when the record is kept). `events` collects (source, record,
rule). Original identifiers exist only in this in-memory database.
"""

from datetime import date

import duckdb

from clinic.drugs import ingredients_for
from clinic.labs import LAB_RULES, MAX_TEXT_LENGTH, OPAQUE_CODES, UNIT_PATTERN
from clinic.privacy import MIN_GROUP, IdentifierIndex

MAX_AGE = 90  # ages above this are stored as this value
CODE_PATTERNS = {
    "conditions": r"[0-9]{6,18}",  # SNOMED CT
    "medications": r"[0-9]{1,8}",  # RxNorm
    # LOINC, SNOMED CT, or a local mnemonic such as QALY, DALY and QOLS.
    "observations": r"[0-9]{1,7}-[0-9]|[0-9]{6,18}|[A-Z]{2,10}",
}
DATE_PATTERN = r"\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?"
NUMBER_PATTERN = r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?"


def prepare(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE TABLE events (source VARCHAR, rec BIGINT, rule_id VARCHAR)")
    # The calendar date exactly as written. No time zone is ever applied.
    con.execute(f"""CREATE MACRO calendar_date(s) AS CASE
        WHEN regexp_full_match(s, '{DATE_PATTERN}') AND TRY_CAST(s[1:10] AS DATE) >= DATE '1850-01-01'
        THEN TRY_CAST(s[1:10] AS DATE) END""")
    # Completed years. A 29 February birthday counts from 1 March in other years.
    con.execute("""CREATE MACRO completed_years(born, on_day) AS year(on_day) - year(born)
        - CAST((month(on_day), day(on_day)) < (month(born), day(born)) AS INTEGER)""")


def _log(con: duckdb.DuckDBPyConnection, source: str, table: str, rule_sql: str,
         where: str = "reject_rule IS NULL") -> None:
    con.execute(f"INSERT INTO events SELECT '{source}', rec, {rule_sql} FROM {table} "
                f"WHERE ({where}) AND ({rule_sql}) IS NOT NULL")


def _log_common(con: duckdb.DuckDBPyConnection, table: str) -> None:
    source = f"{table}.csv"
    _log(con, source, f"d_{table}", "reject_rule", where="true")
    _log(con, source, f"d_{table}", "CASE WHEN padded THEN 'row.trimmed' END")


def patients(con: duckdb.DuckDBPyConnection, as_of: date) -> None:
    con.execute("""
        CREATE TABLE d_patients AS
        WITH typed AS (
            SELECT rec, Id AS patient_id, DEATHDATE, row_hash, padded,
                   calendar_date(BIRTHDATE) AS born, calendar_date(DEATHDATE) AS died,
                   CASE WHEN GENDER IN ('M', 'F') THEN GENDER ELSE 'U' END AS sex,
                   GENDER IN ('M', 'F') AS sex_known,
                   concat_ws('|', coalesce(BIRTHDATE, ''), coalesce(DEATHDATE, ''),
                             coalesce(GENDER, '')) AS clinical
            FROM raw_patients),
        bounded AS (
            SELECT *, CASE WHEN born <= $as_of THEN born END AS birth FROM typed)
        SELECT rec, patient_id, birth, sex, sex_known, padded, DEATHDATE,
               CASE WHEN died >= coalesce(birth, DATE '1850-01-01') AND died <= $as_of
                    THEN died END AS death,
               CASE
                 WHEN patient_id IS NULL THEN 'patient.missing_id'
                 WHEN min(clinical) OVER same_id <> max(clinical) OVER same_id
                   THEN 'patient.conflicting_id'
                 WHEN row_number() OVER (PARTITION BY patient_id ORDER BY rec) > 1
                   THEN 'row.duplicate'
               END AS reject_rule
        FROM bounded
        WINDOW same_id AS (PARTITION BY patient_id)
    """, {"as_of": as_of})
    _log_common(con, "patients")
    for rule in (
        "CASE WHEN birth IS NULL THEN 'patient.invalid_birthdate' END",
        "CASE WHEN DEATHDATE IS NOT NULL AND death IS NULL THEN 'patient.invalid_deathdate' END",
        "CASE WHEN sex_known IS NOT TRUE THEN 'patient.unknown_sex' END",
    ):
        _log(con, "patients.csv", "d_patients", rule)
    con.execute("CREATE VIEW people AS SELECT rec, patient_id, birth, death, sex "
                "FROM d_patients WHERE reject_rule IS NULL")


def _reject_case(table: str, date_column: str, extra: str = "") -> str:
    """Checks shared by the three event files, then `extra`, then duplicates."""
    return f"""CASE
        WHEN r.PATIENT IS NULL THEN 'event.missing_patient'
        WHEN r.CODE IS NULL THEN 'event.missing_code'
        WHEN NOT regexp_full_match(r.CODE, '{CODE_PATTERNS[table]}') THEN 'event.invalid_code'
        WHEN r."{date_column}" IS NULL THEN 'event.missing_date'
        WHEN calendar_date(r."{date_column}") IS NULL THEN 'event.invalid_date'
        WHEN p.patient_id IS NULL THEN 'event.unknown_patient'
        WHEN calendar_date(r."{date_column}") < p.birth THEN 'event.before_birth'
        WHEN calendar_date(r."{date_column}") > $as_of THEN 'event.after_as_of'
        {extra}
        WHEN row_number() OVER (PARTITION BY r.row_hash ORDER BY r.rec) > 1 THEN 'row.duplicate'
    END"""


def intervals(con: duckdb.DuckDBPyConnection, table: str, as_of: date) -> None:
    """Conditions and medications: a start date and an optional stop date."""
    con.execute(f"""
        CREATE TABLE d_{table} AS
        WITH checked AS (
            SELECT r.rec, r.PATIENT AS patient_id, r.ENCOUNTER AS encounter_id, r.CODE AS code,
                   r.DESCRIPTION AS description, r.padded, r.STOP AS stop_text,
                   calendar_date(r.START) AS start_date, calendar_date(r.STOP) AS stop_raw,
                   coalesce(calendar_date(r.START) > p.death, false) AS after_death,
                   {_reject_case(table, "START")} AS reject_rule
            FROM raw_{table} r LEFT JOIN people p ON p.patient_id = r.PATIENT),
        stops AS (
            SELECT *, CASE
                WHEN stop_text IS NULL THEN NULL
                WHEN stop_raw IS NULL THEN 'event.stop_invalid'
                WHEN stop_raw < start_date THEN 'event.stop_before_start'
                WHEN stop_raw > $as_of THEN 'event.stop_after_as_of'
            END AS stop_rule FROM checked)
        SELECT *, CASE WHEN stop_rule IS NULL THEN stop_raw END AS stop_date,
               stop_rule IS NOT NULL AS stop_removed
        FROM stops
    """, {"as_of": as_of})
    _log_common(con, table)
    _log(con, f"{table}.csv", f"d_{table}", "stop_rule")
    _log(con, f"{table}.csv", f"d_{table}", "CASE WHEN after_death THEN 'event.after_death' END")


def drug_ingredients(con: duckdb.DuckDBPyConnection) -> None:
    """Attach generic ingredients to each distinct (code, description) pair."""
    pairs = con.execute(
        "SELECT DISTINCT code, coalesce(description, '') FROM d_medications "
        "WHERE reject_rule IS NULL ORDER BY ALL").fetchall()
    con.execute("CREATE TABLE drug_map (code VARCHAR, description VARCHAR, ingredients VARCHAR[])")
    if pairs:
        con.executemany("INSERT INTO drug_map VALUES (?, ?, ?)",
                        [(c, d, list(ingredients_for(c, d))) for c, d in pairs])
    con.execute("""
        INSERT INTO events SELECT 'medications.csv', m.rec, 'med.unmapped_drug'
        FROM d_medications m JOIN drug_map d
          ON d.code = m.code AND d.description = coalesce(m.description, '')
        WHERE m.reject_rule IS NULL AND len(d.ingredients) = 0""")


def observations(con: duckdb.DuckDBPyConnection, as_of: date) -> None:
    con.execute("""CREATE TABLE lab_rules (code VARCHAR, unit_in VARCHAR, low DOUBLE, high DOUBLE,
                   factor DOUBLE, shift DOUBLE, unit_out VARCHAR, decimals INTEGER,
                   status VARCHAR)""")
    con.executemany("INSERT INTO lab_rules VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [tuple(rule) for rule in LAB_RULES])
    # For tests without a mapping, the most common unit is the only one accepted.
    con.execute("""
        CREATE TABLE usual_unit AS
        SELECT code, unit FROM (
            SELECT CODE AS code, coalesce(UNITS, '') AS unit, count(*) AS uses
            FROM raw_observations WHERE TYPE = 'numeric' GROUP BY CODE, coalesce(UNITS, ''))
        QUALIFY row_number() OVER (PARTITION BY code ORDER BY uses DESC, unit) = 1""")
    opaque = ", ".join(f"'{c}'" for c in OPAQUE_CODES)
    extra = f"""
        WHEN r.VALUE IS NULL THEN 'obs.missing_value'
        WHEN r.TYPE IS NULL OR r.TYPE NOT IN ('numeric', 'text') THEN 'obs.unknown_type'
        WHEN r.TYPE = 'text' AND r.CODE IN (SELECT code FROM lab_rules)
          THEN 'obs.lab_expects_numeric'
        WHEN r.TYPE = 'numeric' AND r.number IS NULL THEN 'obs.not_numeric'
        WHEN r.TYPE = 'numeric' AND NOT regexp_full_match(r.unit, $unit_pattern)
          THEN 'obs.invalid_unit'
        WHEN r.TYPE = 'numeric' AND r.CODE IN (SELECT code FROM lab_rules) AND m.code IS NULL
          THEN CASE WHEN (r.CODE, r.unit) IN (SELECT (code, unit_in) FROM lab_rules)
                    THEN 'obs.implausible_value' ELSE 'obs.unsupported_unit' END
        WHEN r.TYPE = 'numeric' AND m.code IS NULL AND r.unit IS DISTINCT FROM u.unit
          THEN 'obs.unit_conflict'
    """
    con.execute(f"""
        CREATE TABLE d_observations AS
        WITH parsed AS (
            SELECT *, coalesce(UNITS, '') AS unit,
                   CASE WHEN regexp_full_match(VALUE, $number_pattern)
                             AND isfinite(TRY_CAST(VALUE AS DOUBLE))
                        THEN TRY_CAST(VALUE AS DOUBLE) END AS number
            FROM raw_observations)
        SELECT r.rec, r.PATIENT AS patient_id, r.ENCOUNTER AS encounter_id, r.CODE AS code,
               r.DESCRIPTION AS description, r.TYPE AS kind, r.VALUE AS text_value, r.padded,
               calendar_date(r."DATE") AS obs_date,
               coalesce(calendar_date(r."DATE") > p.death, false) AS after_death,
               CASE WHEN r.TYPE <> 'numeric' THEN NULL
                    WHEN m.code IS NULL THEN r.number
                    WHEN m.decimals IS NULL THEN r.number * m.factor + m.shift
                    ELSE round(r.number * m.factor + m.shift, m.decimals) END AS value_num,
               CASE WHEN r.TYPE <> 'numeric' THEN NULL
                    ELSE coalesce(m.unit_out, r.unit) END AS unit_out,
               CASE WHEN r.TYPE = 'numeric' THEN coalesce(m.status, 'as_reported') END
                   AS unit_status,
               CASE m.status WHEN 'converted' THEN 'obs.unit_converted'
                             WHEN 'relabelled' THEN 'obs.unit_relabelled'
                             WHEN 'inferred' THEN 'obs.unit_inferred' END AS unit_rule,
               {_reject_case("observations", "DATE", extra)} AS reject_rule
        FROM parsed r
        LEFT JOIN people p ON p.patient_id = r.PATIENT
        LEFT JOIN lab_rules m ON r.TYPE = 'numeric' AND m.code = r.CODE AND m.unit_in = r.unit
                              AND r.number BETWEEN m.low AND m.high
        LEFT JOIN usual_unit u ON u.code = r.CODE
    """, {"as_of": as_of, "unit_pattern": UNIT_PATTERN, "number_pattern": NUMBER_PATTERN})
    _log_common(con, "observations")
    _log(con, "observations.csv", "d_observations", "unit_rule")
    _log(con, "observations.csv", "d_observations",
         "CASE WHEN after_death THEN 'event.after_death' END")
    con.execute(f"""
        CREATE TABLE text_pairs AS
        SELECT code, text_value, count(DISTINCT patient_id) AS patients FROM d_observations
        WHERE reject_rule IS NULL AND kind = 'text' AND code NOT IN ({opaque})
          AND length(text_value) <= {MAX_TEXT_LENGTH}
        GROUP BY ALL""")


def redact_text(con: duckdb.DuckDBPyConnection, identifiers: IdentifierIndex) -> None:
    """Keep a text value only when it is short, common and free of identifiers."""
    common = con.execute(
        "SELECT code, text_value FROM text_pairs WHERE patients >= ?", [MIN_GROUP]).fetchall()
    con.execute("CREATE TABLE identifying_text (code VARCHAR, text_value VARCHAR)")
    hits = [row for row in common if identifiers.find(row[1])]
    if hits:
        con.executemany("INSERT INTO identifying_text VALUES (?, ?)", hits)
    opaque = ", ".join(f"'{c}'" for c in OPAQUE_CODES)
    con.execute(f"""
        CREATE TABLE text_redactions AS
        SELECT o.rec, CASE
            WHEN o.code IN ({opaque}) OR length(o.text_value) > {MAX_TEXT_LENGTH}
              THEN 'obs.opaque_value_redacted'
            WHEN t.patients < {MIN_GROUP} THEN 'obs.rare_text_redacted'
            WHEN i.code IS NOT NULL THEN 'obs.identifier_text_redacted'
        END AS rule_id
        FROM d_observations o
        LEFT JOIN text_pairs t ON t.code = o.code AND t.text_value = o.text_value
        LEFT JOIN identifying_text i ON i.code = o.code AND i.text_value = o.text_value
        WHERE o.reject_rule IS NULL AND o.kind = 'text'""")
    con.execute("INSERT INTO events SELECT 'observations.csv', rec, rule_id "
                "FROM text_redactions WHERE rule_id IS NOT NULL")


def first_use(con: duckdb.DuckDBPyConnection) -> None:
    """First date and age per patient and ingredient, from the original dates."""
    con.execute(f"""
        CREATE TABLE d_first_use AS
        WITH used AS (
            SELECT patient_id, ingredient, min(start_date) AS first_date
            FROM (SELECT m.patient_id, m.start_date, unnest(d.ingredients) AS ingredient
                  FROM d_medications m JOIN drug_map d
                    ON d.code = m.code AND d.description = coalesce(m.description, '')
                  WHERE m.reject_rule IS NULL)
            GROUP BY ALL),
        aged AS (
            SELECT u.*, completed_years(p.birth, u.first_date) AS years
            FROM used u JOIN people p USING (patient_id))
        SELECT patient_id, ingredient, first_date,
               CASE WHEN years > {MAX_AGE} THEN {MAX_AGE} ELSE years END AS age_years
        FROM aged""")


def shift_dates(con: duckdb.DuckDBPyConnection) -> None:
    """Move every retained date by the patient's offset (table `date_offsets`).

    Runs after ages, ordering checks and after-death flags, which all used the
    original dates. It acts on tables rebuilt from the source files on each run,
    so a shift can never be applied twice.
    """
    for table, columns in (
        ("d_conditions", ("start_date", "stop_date")),
        ("d_medications", ("start_date", "stop_date")),
        ("d_first_use", ("first_date",)),
        ("d_observations", ("obs_date",)),
    ):
        moved = ", ".join(f"{c} = t.{c} + o.days" for c in columns)
        con.execute(f"UPDATE {table} AS t SET {moved} FROM date_offsets o "
                    "WHERE o.patient_id = t.patient_id")


def concept_rows(con: duckdb.DuckDBPyConnection,
                 identifiers: IdentifierIndex) -> list[tuple[str, str, str]]:
    """One description per code, only if at least MIN_GROUP patients share it."""
    rows = con.execute(f"""
        WITH used AS (
            SELECT 'SNOMED' AS code_system, code, description, patient_id
            FROM d_conditions WHERE reject_rule IS NULL
            UNION ALL
            SELECT 'RXNORM', code, description, patient_id
            FROM d_medications WHERE reject_rule IS NULL
            UNION ALL
            SELECT CASE WHEN contains(code, '-') THEN 'LOINC'
                        WHEN regexp_full_match(code, '[0-9]+') THEN 'SNOMED'
                        ELSE 'LOCAL' END,
                   code, description, patient_id
            FROM d_observations WHERE reject_rule IS NULL)
        SELECT code_system, code, description, count(DISTINCT patient_id) AS patients
        FROM used WHERE description IS NOT NULL
        GROUP BY ALL HAVING count(DISTINCT patient_id) >= {MIN_GROUP}
        ORDER BY code_system, code, patients DESC, description""").fetchall()
    chosen: dict[tuple[str, str], str] = {}
    for system, code, description, _ in rows:
        if (system, code) not in chosen and not identifiers.find(description):
            chosen[(system, code)] = description
    return [(system, code, text) for (system, code), text in chosen.items()]
