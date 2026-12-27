"""Lab units, text values and drug ingredient mapping."""

import pytest
from conftest import medication, observation, patient

from clinic.drugs import ingredients_for


def lab(code: str, value: str, unit: str) -> dict[str, str]:
    return observation(CODE=code, VALUE=value, UNITS=unit, DESCRIPTION="lab")


@pytest.mark.parametrize("code, value, unit, expected, status, rule", [
    ("4548-4", "5.7", "%", 5.7, "as_reported", None),
    # IFCC to NGSP master equation, never rounded: % = 0.09148 * mmol/mol + 2.152.
    ("4548-4", "39", "mmol/mol", 5.71972, "converted", "obs.unit_converted"),
    ("4548-4", "38", "mmol/mol", 5.62824, "converted", "obs.unit_converted"),
    ("4548-4", "48", "mmol/mol", 6.54304, "converted", "obs.unit_converted"),
    # The declared unit is believed and converted.
    ("2885-2", "68.6", "g/L", 6.86, "converted", "obs.unit_converted"),
    ("10834-0", "27", "g/L", 2.7, "converted", "obs.unit_converted"),
    # The declared unit contradicts the magnitude: an inference, marked as such.
    ("2885-2", "68.6", "g/dL", 6.86, "inferred", "obs.unit_inferred"),
    ("10834-0", "2.7", "g/L", 2.7, "inferred", "obs.unit_inferred"),
    # Same quantity, different label.
    ("33914-3", "71", "mL/min", 71.0, "relabelled", "obs.unit_relabelled"),
    ("1742-6", "30", "[iU]/L", 30.0, "relabelled", "obs.unit_relabelled"),
    ("2885-2", "7.1", "g/dL", 7.1, "as_reported", None),
])
def test_units_are_normalised(run, code, value, unit, expected, status, rule):
    release = run(observations=[lab(code, value, unit)])
    [(stored, stored_status)] = release.rows("SELECT value_num, unit_status FROM observations")
    assert stored == pytest.approx(expected, rel=1e-12) and stored_status == status
    assert release.events("observations") == ([(1, rule)] if rule else [])


@pytest.mark.parametrize("code, value, unit, rule", [
    ("4548-4", "6.1", "mg/dL", "obs.unsupported_unit"),
    ("4548-4", "6.1", "", "obs.unsupported_unit"),
    ("4548-4", "48", "%", "obs.implausible_value"),
    ("4548-4", "-1", "%", "obs.implausible_value"),
    ("2885-2", "17", "g/dL", "obs.implausible_value"),
    ("10834-0", "10", "g/L", "obs.implausible_value"),
    ("4548-4", "high", "%", "obs.not_numeric"),
    ("4548-4", "6,1", "%", "obs.not_numeric"),
    ("4548-4", "NaN", "%", "obs.not_numeric"),
    ("4548-4", "1e999", "%", "obs.not_numeric"),
    ("2345-7", "90", "mg/dL by Dr. Zelmar1", "obs.invalid_unit"),
])
def test_uncertain_values_are_quarantined(run, code, value, unit, rule):
    release = run(observations=[lab(code, value, unit)])
    assert release.events("observations") == [(1, rule)]
    assert release.rows("SELECT count(*) FROM observations") == [(0,)]


def test_hba1c_stored_as_text_is_rejected(run):
    release = run(observations=[observation(TYPE="text", UNITS="")])
    assert release.events("observations") == [(1, "obs.lab_expects_numeric")]


def test_minority_unit_of_an_unmapped_code_is_quarantined(run):
    release = run(observations=[
        lab("2345-7", "90", "mg/dL"), lab("2345-7", "91", "mg/dL"), lab("2345-7", "5", "mmol/L")])
    assert release.events("observations") == [(3, "obs.unit_conflict")]


def test_text_values_survive_only_when_common_and_not_opaque(run):
    patients = [patient(n) for n in range(1, 12)]
    common = [observation(n, CODE="72166-2", VALUE="Never smoker", UNITS="", TYPE="text")
              for n in range(1, 11)]
    rare = observation(11, CODE="72166-2", VALUE="One of a kind note", UNITS="", TYPE="text")
    ecg = [observation(n, CODE="29303009", VALUE="QUJD" * 20, UNITS="", TYPE="text")
           for n in range(1, 11)]
    huge = [observation(n, CODE="80271-0", VALUE="x" * 500, UNITS="", TYPE="text")
            for n in range(1, 11)]
    release = run(patients=patients, observations=common + [rare] + ecg + huge)
    kept = release.rows("SELECT code, value_text, count(*) FROM observations "
                        "GROUP BY ALL ORDER BY code, value_text NULLS LAST")
    assert kept == [("29303009", None, 10), ("72166-2", "Never smoker", 10),
                    ("72166-2", None, 1), ("80271-0", None, 10)]
    rules = release.manifest["rules"]
    assert rules["obs.opaque_value_redacted"] == 20
    assert rules["obs.rare_text_redacted"] == 1


@pytest.mark.parametrize("code, description", [
    ("860975", "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet"),
    ("861007", "metformin hydrochloride 500 MG Oral Tablet"),
    ("861004", ""),
    ("999", "Glucophage 850 MG Oral Tablet"),
    ("999", "Riomet"),
    ("999", "Janumet 50/1000"),
    ("999", "Sitagliptin 50 MG / METFORMIN hydrochloride 500 MG Oral Tablet"),
])
def test_metformin_is_recognised(code, description):
    assert "metformin" in ingredients_for(code, description)


@pytest.mark.parametrize("description", [
    "Phenformin 50 MG", "Buformin", "Metforminx 500", "Insulin Lispro", "Glucagon 1 MG",
])
def test_similar_names_are_not_metformin(description):
    assert "metformin" not in ingredients_for("999", description)


@pytest.mark.parametrize("description, expected", [
    ("Yaz 28 Day Pack", ("drospirenone", "ethinyl estradiol")),
    ("Carbamazepine[Tegretol]", ("carbamazepine",)),
    ("Acetaminophen 325 MG / oxyCODONE Hydrochloride 5 MG Oral Tablet",
     ("acetaminophen", "oxycodone")),
    ("5 ML SUFentanil 0.05 MG/ML Injection", ("sufentanil",)),
    ("Some Unknown Product", ()),
])
def test_generic_names(description, expected):
    assert ingredients_for("999", description) == expected


def test_reason_text_never_makes_a_drug_metformin_and_unmapped_is_flagged(run):
    release = run(medications=[
        medication(CODE="1", DESCRIPTION="Mystery tonic", REASONDESCRIPTION="on metformin")])
    assert release.rows("SELECT ingredients FROM medications") == [([],)]
    assert release.events("medications") == [(1, "med.unmapped_drug")]
