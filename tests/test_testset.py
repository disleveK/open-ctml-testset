"""Checks that the test set is internally consistent.

The hand-written answers below are each patient's intended result on the
trial it was built for. They are checked against the evaluator, so a change
to a trial file or a patient that breaks the intended design is caught.
"""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import evaluate  # noqa: E402

# (patient, target trial) -> (match on CTML criteria only, match with prior treatment)
INTENDED = {
    "SYN-01": (True, True),
    "SYN-02": (False, False),
    "SYN-03": (False, False),
    "SYN-04": (False, False),
    "SYN-05": (True, True),
    "SYN-06": (False, False),
    "SYN-07": (False, False),
    "SYN-08": (True, True),
    "SYN-09": (True, True),
    "SYN-10": (False, False),
    "SYN-11": (False, False),
    "SYN-12": (True, True),
    "SYN-13": (True, False),  # only prior treatment excludes her
    "SYN-14": (False, False),
    "SYN-15": (True, True),
    "SYN-16": (True, True),
    "SYN-17": (False, False),
    "SYN-18": (True, False),  # only prior treatment excludes her
}


@pytest.fixture(scope="module")
def data():
    return evaluate.load()


def test_counts(data):
    trials, patients, _ = data
    assert len(trials) == 5
    assert len(patients) == 18
    assert len({p["patient_id"] for p in patients}) == 18


@pytest.mark.parametrize("patient_id", sorted(INTENDED))
def test_patient_lands_where_designed(data, patient_id):
    trials, patients, annotations = data
    p = next(x for x in patients if x["patient_id"] == patient_id)
    trial = trials[p["target"]]
    ctml_only = evaluate.trial_matches(trial, p)
    full = ctml_only and evaluate.prior_treatment_ok(annotations.get(p["target"]), p)
    assert (ctml_only, full) == INTENDED[patient_id], p["tests"]


def test_every_trial_has_a_positive_and_a_negative(data):
    trials, patients, annotations = data
    rows = evaluate.expected_rows(trials, patients, annotations, True)
    for nct in trials:
        answers = {r["expected_match"] for r in rows if r["nct_id"] == nct}
        assert answers == {"yes", "no"}, nct


def test_generated_files_are_current():
    for script in ("evaluate.py", "export_json.py"):
        result = subprocess.run([sys.executable, str(ROOT / "tools" / script), "--check"], capture_output=True, text=True)
        assert result.returncode == 0, result.stdout
