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
    ctml_only = evaluate.trial_matches(trial, p, prior_treatment=False)
    full = evaluate.trial_matches(trial, p, prior_treatment=True)
    assert (ctml_only, full) == INTENDED[patient_id], p["tests"]


def test_prior_treatment_nodes_agree_with_annotations(data):
    # The prior_treatment nodes in the trial files give the same answers as the fuller rules
    # in annotations/prior_treatment.yaml, which also carry the treatment setting.
    trials, patients, annotations = data
    for nct, trial in trials.items():
        for p in patients:
            from_ctml = evaluate.trial_matches(trial, p, prior_treatment=True)
            from_rules = (evaluate.trial_matches(trial, p, prior_treatment=False)
                          and evaluate.prior_treatment_ok(annotations.get(nct), p))
            assert from_ctml == from_rules, (nct, p["patient_id"])


def test_every_annotated_trial_has_prior_treatment_in_ctml(data):
    trials, _, annotations = data

    def kinds(node):
        (kind, body), = node.items()
        yield kind
        if kind in ("and", "or"):
            for child in body:
                yield from kinds(child)

    for nct in annotations:
        arms = [a for s in trials[nct]["treatment_list"]["step"] for a in s["arm"]]
        assert all("prior_treatment" in set(kinds(a["match"][0])) for a in arms), nct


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


def test_trial_id_matches_nct_id(data):
    # CTIMS requires trial_id and drops nct_id when it imports a CTML file.
    trials, _, _ = data
    for nct, trial in trials.items():
        assert trial.get("trial_id") == trial["nct_id"] == nct


def test_drug_lists_cover_the_patients(data):
    # Every patient drug in a class used by a rule must be in that rule's MSK-CHORD agent list.
    _, patients, annotations = data
    for nct, rules in annotations.items():
        for rule in rules.get("requires", []) + rules.get("excludes", []):
            if "agents" not in rule:
                continue
            for p in patients:
                for t in p.get("prior_treatments", []):
                    if t["agent_class"] == rule["agent_class"]:
                        assert t["agent"] in rule["agents"], (nct, p["patient_id"], t["agent"])
                        assert t["agent"] == t["agent"].upper()
