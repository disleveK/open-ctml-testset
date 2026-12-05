"""Run the test set through MatchMiner's open-source matchengine_v1 and compare with expected/.

Loads patients/patients.yaml into an in-memory MongoDB (mongomock), runs every arm of every trial
in trials/, and writes results/matchengine_v1.csv: for each trial and patient, the expected answer
(CTML criteria other than prior treatment), what the engine returned, and whether they agree.
v1 has no prior_treatment node, so those nodes are removed from each match tree before it runs.

The engine is unmodified. Two compatibility shims let it run on current Python and networkx, and
one workaround reads the match set when v1 raises after computing it (see below).

    pip install mongomock networkx pandas pymongo pyyaml \
        "git+https://github.com/ethansiegl/oncotreenx.git@0fad6f4091970476d328bba57740722afc88db42"
    git clone https://github.com/dfci/matchminer-api
    python tools/run_matchengine_v1.py path/to/matchminer-api
"""

from __future__ import annotations

import collections
import collections.abc
import csv
import datetime as dt
import subprocess
import sys
from pathlib import Path

for _n in ("Hashable", "Iterable", "Mapping", "Sequence", "MutableMapping", "Callable", "Set", "Sized", "Container"):
    setattr(collections, _n, getattr(collections.abc, _n))  # v1 bundles cerberus 1, which uses the old names

import networkx as nx

_successors = nx.DiGraph.successors
nx.DiGraph.successors = lambda self, n: list(_successors(self, n))  # v1 indexes successors as a list
if not hasattr(nx.Graph, "node"):
    nx.Graph.node = property(lambda self: self.nodes)  # v1 reads graph.node[...]

import mongomock
import yaml

ROOT = Path(__file__).resolve().parents[1]
API = Path(sys.argv[1]).resolve()
sys.path.append(str(API))
from matchminer.matchengine_v1.engine import MatchEngine  # noqa: E402

# Patient values in this test set -> the values matchengine_v1 stores in its database.
CNV_CALL = {"Homozygous Deletion": "Homozygous deletion", "Heterozygous Deletion": "Heterozygous deletion"}


def load_patients(db) -> list[str]:
    today = dt.datetime.today()
    patients = yaml.safe_load((ROOT / "patients" / "patients.yaml").read_text())
    for p in patients:
        pid = p["patient_id"]
        db.clinical.insert_one({
            "SAMPLE_ID": pid, "MRN": "M" + pid,
            "ONCOTREE_PRIMARY_DIAGNOSIS_NAME": p["oncotree_primary_diagnosis"],
            "BIRTH_DATE": today.replace(year=today.year - int(p["age"])) - dt.timedelta(days=30),
            "GENDER": "Female", "VITAL_STATUS": "alive",
            "ER_STATUS": p.get("er_status"), "PR_STATUS": p.get("pr_status"),
            "HER2_STATUS": p.get("her2_status"), "DISEASE_STATUS": p.get("disease_status"),
        })
        for m in p.get("mutations", []):
            db.genomic.insert_one({
                "SAMPLE_ID": pid, "CLINICAL_ID": "M" + pid, "TRUE_HUGO_SYMBOL": m["hugo_symbol"],
                "VARIANT_CATEGORY": "MUTATION", "TRUE_PROTEIN_CHANGE": m.get("protein_change"),
                "TRUE_VARIANT_CLASSIFICATION": "Missense_Mutation", "WILDTYPE": False,
            })
        for c in p.get("cnvs", []):
            db.genomic.insert_one({
                "SAMPLE_ID": pid, "CLINICAL_ID": "M" + pid, "TRUE_HUGO_SYMBOL": c["hugo_symbol"],
                "VARIANT_CATEGORY": "CNV", "CNV_CALL": CNV_CALL[c["cnv_call"]], "WILDTYPE": False,
            })
    return [p["patient_id"] for p in patients]


def without_prior_treatment(node: dict) -> dict | None:
    """Return the match tree without prior_treatment nodes, which v1 cannot read."""
    (kind, body), = node.items()
    if kind == "prior_treatment":
        return None
    if kind in ("and", "or"):
        kept = [n for n in (without_prior_treatment(c) for c in body) if n is not None]
        return {kind: kept} if kept else None
    return node


def main() -> int:
    db = mongomock.MongoClient().db
    patient_ids = load_patients(db)
    with open(ROOT / "expected" / "ctml_expected.csv", newline="") as f:
        expected = {(r["nct_id"], r["patient_id"]): r["expected_match"] == "yes" for r in csv.DictReader(f)}

    engine = MatchEngine(db)
    matched: dict[str, set[str]] = {}
    for path in sorted((ROOT / "trials").glob("*.yaml")):
        trial = yaml.safe_load(path.read_text())
        hits: set[str] = set()
        for step in trial["treatment_list"]["step"]:
            for arm in step["arm"]:
                if arm.get("arm_suspended") == "Y":
                    continue
                g = MatchEngine.create_match_tree(without_prior_treatment(arm["match"][0]))
                try:
                    found, _ = engine.traverse_match_tree(g)
                except KeyError:
                    # v1 raises after computing the match set when a matched patient has no genomic
                    # record for the last genomic node; the set is already on the root node.
                    found = g.nodes[1]["matched_sample_ids"]
                hits |= set(found)
        matched[trial["nct_id"]] = hits

    rows, agree = [], 0
    for nct in sorted(matched):
        for pid in patient_ids:
            want, got = expected[(nct, pid)], pid in matched[nct]
            agree += want == got
            rows.append([nct, pid, "yes" if want else "no", "yes" if got else "no", "yes" if want == got else "no"])

    out = ROOT / "results" / "matchengine_v1.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["nct_id", "patient_id", "expected_match", "engine_match", "agree"])
        w.writerows(rows)

    commit = subprocess.run(["git", "-C", str(API), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip() or "unknown"
    print(f"matchengine_v1 (matchminer-api {commit}): {agree} of {len(rows)} decisions agree with expected/ctml_expected.csv")
    for r in rows:
        if r[4] == "no":
            print(f"  {r[0]} {r[1]}: expected {r[2]}, engine {r[3]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
