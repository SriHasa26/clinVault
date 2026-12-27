"""The internal check that shows whether a disputed cleaning rule moves the cohort."""

import importlib.util
import sys
from pathlib import Path

import duckdb
from conftest import condition, medication, observation, patient

SCRIPT = Path(__file__).parents[1] / "scripts" / "cohort_sensitivity.py"


def load_script():
    spec = importlib.util.spec_from_file_location("cohort_sensitivity", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclass looks the module up by name
    spec.loader.exec_module(module)
    return module


def test_variants_show_which_rules_move_the_cohort(run):
    release = run(
        patients=[patient(1), patient(2, DEATHDATE="2012-01-01"), patient(3), patient(4),
                  patient(5, BIRTHDATE="2000-01-01")],
        conditions=[condition(n) for n in (1, 2, 3, 4, 5)],
        medications=[
            medication(1),
            medication(2),
            medication(3, STOP="2000-01-01T00:00:00Z"),  # bad stop, start kept
            medication(4),
            medication(5),  # aged 11 at first use
        ],
        observations=[
            observation(1),
            observation(2),  # after death
            observation(3),
            observation(4, DATE="2011-03-01T23:00:00Z"),  # same day: never counts
            observation(5),
        ],
    )
    script = load_script()
    with duckdb.connect(str(release.path / "clinic.duckdb"), read_only=True) as con:
        result = script.compare(con)
    assert result.baseline == {release.token(n) for n in (1, 2, 3)}
    assert result.changed == {
        "drop records dated after death": {release.token(2)},
        "reject medication rows with a bad stop date": {release.token(3)},
        "reject condition rows with a bad stop date": set(),
    }
