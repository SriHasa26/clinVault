"""Every cleaning rule: its id, what happens to the row, and why.

Reasons are fixed text. They never include a value from the source files.
"rejected" and "removed" are terminal: the row is not in the output.
"corrected", "redacted" and "flagged" are events on a row that is kept.
"""

RULE_VERSION = "2.0.0"
TERMINAL_ACTIONS = ("rejected", "removed")

RULES: dict[str, tuple[str, str]] = {
    "csv.field_count": ("rejected", "Record has the wrong number of fields"),
    "row.duplicate": ("removed", "Repeats an earlier row"),
    "row.trimmed": ("corrected", "Leading or trailing spaces removed"),
    "patient.missing_id": ("rejected", "Patient id is blank"),
    "patient.conflicting_id": ("rejected", "Same id with different birth, death or sex"),
    "patient.invalid_birthdate": ("corrected", "Birth date missing or impossible; age unknown"),
    "patient.invalid_deathdate": ("corrected", "Death date impossible; blanked"),
    "patient.unknown_sex": ("corrected", "Sex is not M or F; stored as U"),
    "event.missing_patient": ("rejected", "Patient reference is blank"),
    "event.missing_code": ("rejected", "Clinical code is blank"),
    "event.invalid_code": ("rejected", "Clinical code is not in the expected form"),
    "event.missing_date": ("rejected", "Start or observation date is blank"),
    "event.invalid_date": ("rejected", "Date is malformed or not a real calendar date"),
    "event.unknown_patient": ("rejected", "No accepted patient has this reference"),
    "event.before_birth": ("rejected", "Dated before the patient was born"),
    "event.after_as_of": ("rejected", "Dated after the as-of date"),
    "event.stop_invalid": ("corrected", "Stop date is malformed; blanked"),
    "event.stop_before_start": ("corrected", "Stop date is before start; blanked"),
    "event.stop_after_as_of": ("corrected", "Stop date is after the as-of date; blanked"),
    "event.after_death": ("flagged", "Dated after the recorded death date"),
    "med.unmapped_drug": ("flagged", "No generic ingredient known for this drug"),
    "obs.missing_value": ("rejected", "Value is blank"),
    "obs.unknown_type": ("rejected", "Value type is neither numeric nor text"),
    "obs.lab_expects_numeric": ("rejected", "This test must be numeric"),
    "obs.not_numeric": ("rejected", "Numeric value cannot be read"),
    "obs.invalid_unit": ("rejected", "Unit is not a unit expression"),
    "obs.unsupported_unit": ("rejected", "No approved conversion for this unit and test"),
    "obs.implausible_value": ("rejected", "Value is outside the plausible range for its unit"),
    "obs.unit_conflict": ("rejected", "Unit differs from the usual unit of an unmapped test"),
    "obs.unit_relabelled": ("corrected", "Equivalent unit label; value unchanged"),
    "obs.unit_converted": ("corrected", "Value converted from its declared unit"),
    "obs.unit_inferred": ("corrected", "Declared unit contradicted by magnitude; inferred"),
    "obs.opaque_value_redacted": ("redacted", "Opaque or very long text value removed"),
    "obs.rare_text_redacted": ("redacted", "Text value shared by fewer than 10 patients removed"),
    "obs.identifier_text_redacted": ("redacted", "Text value matching a patient identifier removed"),
}
