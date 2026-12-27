"""Approved unit mappings, one row per (test, incoming unit, plausible value range).

A value is accepted only if its unit and magnitude match a row. Everything else
for a listed test is quarantined. See docs/UNIT_MAPPINGS.md for the evidence.
"""

from typing import NamedTuple


class LabRule(NamedTuple):
    code: str
    unit_in: str
    low: float
    high: float
    factor: float
    shift: float
    unit_out: str
    decimals: int | None  # only strips floating-point noise; None keeps full precision
    status: str  # as_reported, converted, relabelled or inferred


def _same(code: str, unit: str, low: float, high: float) -> LabRule:
    return LabRule(code, unit, low, high, 1.0, 0.0, unit, None, "as_reported")


def _relabel(code: str, unit: str, unit_out: str, low: float, high: float) -> LabRule:
    """Two spellings of the same quantity."""
    return LabRule(code, unit, low, high, 1.0, 0.0, unit_out, None, "relabelled")


def _per_litre(code: str, low: float, high: float) -> LabRule:
    """The declared unit is g/L: a standard conversion."""
    return LabRule(code, "g/L", low, high, 0.1, 0.0, "g/dL", 10, "converted")


def _inferred(code: str, unit_in: str, factor: float, low: float, high: float) -> LabRule:
    """The declared unit contradicts the magnitude. An inference, not a proven fact."""
    return LabRule(code, unit_in, low, high, factor, 0.0, "g/dL", 10, "inferred")


ENZYMES = ("1742-6", "1920-8", "6768-6")  # ALT, AST, alkaline phosphatase
EGFR = "mL/min/{1.73_m2}"

LAB_RULES: list[LabRule] = [
    # HbA1c. IFCC to NGSP master equation: % = 0.09148 * mmol/mol + 2.152.
    # Never rounded, so 39 mmol/mol is 5.71972 % and is above 5.7 %.
    _same("4548-4", "%", 0.1, 30),
    LabRule("4548-4", "mmol/mol", 0.1, 300, 0.09148, 2.152, "%", None, "converted"),
    # Total protein.
    _same("2885-2", "g/dL", 2, 15),
    _inferred("2885-2", "g/dL", 0.1, 20, 150),
    _per_litre("2885-2", 20, 150),
    # Globulin.
    _same("10834-0", "g/dL", 0.5, 10),
    _inferred("10834-0", "g/L", 1.0, 1, 6.5),
    _per_litre("10834-0", 15, 100),
    # Albumin.
    _same("1751-7", "g/dL", 0.5, 8),
    _per_litre("1751-7", 10, 80),
    # eGFR is defined per 1.73 m2 (LOINC property: volume rate per area).
    _same("33914-3", EGFR, 0, 250),
    _relabel("33914-3", "mL/min", EGFR, 0, 250),
    # Enzyme activity: IU/L and U/L are used interchangeably.
    *[_same(code, "U/L", 0, 100_000) for code in ENZYMES],
    *[_relabel(code, "[iU]/L", "U/L", 0, 100_000) for code in ENZYMES],
]

OPAQUE_CODES = ("29303009",)  # ECG payloads
MAX_TEXT_LENGTH = 200
UNIT_PATTERN = r"[A-Za-z0-9%\[\]{}()/*^_.#'\-]{0,40}"
