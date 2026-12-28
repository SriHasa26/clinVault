"""The query engine: a validated question becomes parameterised SQL.

Only the shapes below can be expressed. There is no way to ask for rows, columns
or raw SQL, and every caller-supplied value is a bound parameter.
"""

from collections.abc import Iterable
from typing import Annotated, Literal

import duckdb
from pydantic import BaseModel, ConfigDict, Field, model_validator

from clinic.privacy import MIN_GROUP

Operator = Literal["gt", "ge", "lt", "le", "eq"]
Timing = Literal["any_time", "after_first_use", "on_or_after_first_use", "before_first_use"]
OPERATORS = {"gt": ">", "ge": ">=", "lt": "<", "le": "<=", "eq": "="}
TIMINGS = {"after_first_use": ">", "on_or_after_first_use": ">=", "before_first_use": "<"}

Code = Annotated[str, Field(pattern=r"^([0-9]{1,7}-[0-9]|[0-9]{6,18}|[A-Z]{2,10})$")]
Ingredient = Annotated[str, Field(pattern=r"^[a-z][a-z0-9 ]{1,59}$")]
Unit = Annotated[str, Field(pattern=r"^[A-Za-z0-9%\[\]{}()/*^_.#\-]{1,40}$")]
Age = Annotated[int, Field(ge=0, le=90)]  # 90 stands for "90 or older"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Drug(_Strict):
    """Patients ever prescribed this ingredient, optionally by age at first use."""

    ingredient: Ingredient
    min_age: Age | None = None
    max_age: Age | None = None

    @model_validator(mode="after")
    def _ages_in_order(self) -> "Drug":
        if self.min_age is not None and self.max_age is not None and self.min_age > self.max_age:
            raise ValueError("min_age is above max_age")
        return self


class Lab(_Strict):
    """At least one result of this test meets the comparison, at the given time."""

    code: Code
    unit: Unit
    operator: Operator
    value: Annotated[float, Field(allow_inf_nan=False)]
    timing: Timing = "any_time"


class Query(_Strict):
    """All criteria must hold. Diagnoses may be from any date."""

    diagnoses: Annotated[list[Code], Field(max_length=5)] = []
    drug: Drug | None = None
    labs: Annotated[list[Lab], Field(max_length=3)] = []

    @model_validator(mode="after")
    def _complete(self) -> "Query":
        if not (self.diagnoses or self.drug or self.labs):
            raise ValueError("give at least one criterion")
        if self.drug is None and any(lab.timing != "any_time" for lab in self.labs):
            raise ValueError("timing relative to first use needs a drug")
        return self


RESEARCH_TEXT = (
    "How many patients aged 18 or over when they started metformin, with type 2 diabetes, "
    "had at least one HbA1c above 5.7% after their first metformin date?")

RESEARCH_QUESTION = Query(
    diagnoses=["44054006"],
    drug=Drug(ingredient="metformin", min_age=18),
    labs=[Lab(code="4548-4", unit="%", operator="gt", value=5.7, timing="after_first_use")],
)


def compile_query(query: Query) -> tuple[str, list]:
    """SQL selecting the matching patient tokens, with its parameters."""
    clauses: list[str] = []
    values: list = []
    for code in query.diagnoses:
        clauses.append("SELECT patient_token FROM conditions WHERE code = ?")
        values.append(code)
    if drug := query.drug:
        sql = "SELECT patient_token FROM drug_first_use WHERE ingredient = ?"
        values.append(drug.ingredient)
        for bound, symbol in ((drug.min_age, ">="), (drug.max_age, "<=")):
            if bound is not None:  # an unknown age satisfies neither bound
                sql += f" AND age_years {symbol} ?"
                values.append(bound)
        clauses.append(sql)
    for lab in query.labs:
        sql = "SELECT o.patient_token FROM observations o"
        if lab.timing != "any_time":
            sql += (" JOIN drug_first_use d ON d.patient_token = o.patient_token"
                    " AND d.ingredient = ?")
            values.append(query.drug.ingredient)
        sql += f" WHERE o.code = ? AND o.unit = ? AND o.value_num {OPERATORS[lab.operator]} ?"
        values += [lab.code, lab.unit, lab.value]
        if lab.timing != "any_time":
            sql += f" AND o.obs_date {TIMINGS[lab.timing]} d.first_date"
        clauses.append(sql)
    where = " AND ".join(f"patient_token IN ({clause})" for clause in clauses)
    return f"SELECT patient_token FROM patients WHERE {where}", values


def members(con: duckdb.DuckDBPyConnection, query: Query) -> set[str]:
    """Matching pseudonyms. Internal only: never return this to a caller."""
    sql, values = compile_query(query)
    return {row[0] for row in con.execute(sql, values).fetchall()}


def releasable(cohort: set[str], published: Iterable[set[str]]) -> bool:
    """Is this count safe to publish next to the totals that are already public?

    It must describe at least MIN_GROUP patients, and must not differ from a
    published set by 1 to 9 patients, or subtraction would isolate them.
    """
    return len(cohort) >= MIN_GROUP and all(
        not 0 < len(diff) < MIN_GROUP for other in published
        for diff in (cohort - other, other - cohort))


def published_sets(con: duckdb.DuckDBPyConnection) -> list[set[str]]:
    """What is public by design: the population, and the research answer if safe."""
    population = {row[0] for row in con.execute("SELECT patient_token FROM patients").fetchall()}
    research = members(con, RESEARCH_QUESTION)
    return [population, research] if releasable(research, [population]) else [population]


def inferred_codes(con: duckdb.DuckDBPyConnection) -> set[str]:
    """Tests that contain values whose unit was inferred rather than reported."""
    return {row[0] for row in con.execute(
        "SELECT DISTINCT code FROM observations WHERE unit_status = 'inferred'").fetchall()}
