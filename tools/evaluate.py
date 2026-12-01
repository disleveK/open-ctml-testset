"""Reference evaluator: computes the expected answers for this test set.

This is NOT a matching engine. It implements only the small CTML subset used
in trials/*.yaml, so that the expected answers are derived from the trial
files instead of being typed by hand. Two answer sets are written:

- expected/ctml_expected.csv: what a correct engine should return using only
  the criteria written in CTML (diagnosis, age, ER, HER2, disease status,
  genomics).
- expected/full_expected.csv: the same, plus the prior-treatment criteria in
  annotations/prior_treatment.yaml.

    python tools/evaluate.py          # rewrite both files
    python tools/evaluate.py --check  # exit 1 if they are out of date
"""

from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def diagnosis_matches(required: str, patient: str) -> bool:
    """'Breast' covers every breast subtype; anything else must match exactly."""
    if required == "Breast":
        return patient.startswith("Breast")
    return required == patient


def age_matches(rule: str, age: float) -> bool:
    m = re.fullmatch(r"\s*(>=|<=|>|<|=)?\s*(\d+(?:\.\d+)?)\s*", str(rule))
    if not m:
        raise ValueError(f"unsupported age_numerical: {rule!r}")
    op, value = m.group(1) or "=", float(m.group(2))
    return {">=": age >= value, "<=": age <= value, ">": age > value,
            "<": age < value, "=": age == value}[op]


CLINICAL_FIELDS = {"er_status", "pr_status", "her2_status", "disease_status"}


def clinical_matches(node: dict, p: dict) -> bool:
    for key, value in node.items():
        if key == "oncotree_primary_diagnosis":
            ok = diagnosis_matches(value, p["oncotree_primary_diagnosis"])
        elif key == "age_numerical":
            ok = age_matches(value, p["age"])
        elif key in CLINICAL_FIELDS:
            # disease_status is a list in the matchminer-api schema; any listed value matches
            allowed = value if isinstance(value, list) else [value]
            ok = p.get(key) in allowed
        else:
            raise ValueError(f"unsupported clinical field: {key}")
        if not ok:
            return False
    return True


def genomic_matches(node: dict, p: dict) -> bool:
    category = node.get("variant_category", "Mutation")
    if category == "Mutation":
        return any(m["hugo_symbol"] == node["hugo_symbol"] for m in p.get("mutations", []))
    if category == "Copy Number Variation":
        return any(
            c["hugo_symbol"] == node["hugo_symbol"] and c["cnv_call"] == node["cnv_call"]
            for c in p.get("cnvs", [])
        )
    raise ValueError(f"unsupported variant_category: {category}")


def node_matches(node: dict, p: dict) -> bool:
    (kind, body), = node.items()
    if kind == "and":
        return all(node_matches(n, p) for n in body)
    if kind == "or":
        return any(node_matches(n, p) for n in body)
    if kind == "clinical":
        return clinical_matches(body, p)
    if kind == "genomic":
        return genomic_matches(body, p)
    raise ValueError(f"unsupported match node: {kind}")


def trial_matches(trial: dict, p: dict) -> bool:
    """A patient matches a trial if any arm's match tree is satisfied."""
    for step in trial["treatment_list"]["step"]:
        for arm in step["arm"]:
            if arm.get("arm_suspended") == "Y":
                continue
            if all(node_matches(n, p) for n in arm["match"]):
                return True
    return False


def _treatment_hits(rule: dict, p: dict) -> bool:
    for t in p.get("prior_treatments", []):
        if "setting" in rule and t["setting"] != rule["setting"]:
            continue
        if rule["agent_class"] in ("any systemic therapy", t["agent_class"]):
            if "agent" not in rule or rule["agent"] == t["agent"]:
                return True
    return False


def prior_treatment_ok(rules: dict | None, p: dict) -> bool:
    if not rules:
        return True
    if any(_treatment_hits(r, p) for r in rules.get("excludes", [])):
        return False
    return all(_treatment_hits(r, p) for r in rules.get("requires", []))


def load():
    trials = {f.stem: yaml.safe_load(f.read_text()) for f in sorted((ROOT / "trials").glob("*.yaml"))}
    patients = yaml.safe_load((ROOT / "patients" / "patients.yaml").read_text())
    annotations = yaml.safe_load((ROOT / "annotations" / "prior_treatment.yaml").read_text())
    return trials, patients, annotations


def expected_rows(trials, patients, annotations, with_prior_treatment: bool):
    rows = []
    for nct, trial in trials.items():
        for p in patients:
            match = trial_matches(trial, p)
            if with_prior_treatment:
                match = match and prior_treatment_ok(annotations.get(nct), p)
            rows.append({"nct_id": nct, "patient_id": p["patient_id"], "expected_match": "yes" if match else "no"})
    return rows


def to_csv(rows) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["nct_id", "patient_id", "expected_match"], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main() -> int:
    trials, patients, annotations = load()
    outputs = {
        ROOT / "expected" / "ctml_expected.csv": to_csv(expected_rows(trials, patients, annotations, False)),
        ROOT / "expected" / "full_expected.csv": to_csv(expected_rows(trials, patients, annotations, True)),
    }
    if "--check" in sys.argv:
        stale = [p.name for p, text in outputs.items() if not p.exists() or p.read_text() != text]
        if stale:
            print("out of date:", ", ".join(stale))
            return 1
        print("expected answers are up to date")
        return 0
    for path, text in outputs.items():
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        print("wrote", path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
