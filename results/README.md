# Results

## matchengine_v1 (MatchMiner, open source)

Run on 2026-12-03 with `tools/run_matchengine_v1.py`, using matchminer-api commit b3f70c7. Output: `matchengine_v1.csv`.

**84 of 90 decisions agree** with `expected/ctml_expected.csv` (every criterion except prior treatment). **81 of 90** agree with `expected/full_expected.csv`, which also applies prior treatment.

Every disagreement is a patient the engine includes but should not. It never missed an eligible patient.

| Trial | Patient | What the patient tests | Why the engine included them |
|---|---|---|---|
| NCT06790693 | SYN-03 | HER2-positive | v1 ignores `her2_status` |
| NCT05455619 | SYN-03 | HER2-positive | v1 ignores `her2_status` |
| NCT06790693 | SYN-04 | ER-negative | v1 ignores `er_status` |
| NCT05455619 | SYN-04 | ER-negative | v1 ignores `er_status` |
| NCT06380751 | SYN-10 | ER-negative (BRCA1) | v1 ignores `er_status` |
| NCT05919108 | SYN-07 | Advanced, not stage I-III | v1 ignores `disease_status` |

With prior treatment applied, three more patients are included who should not be (SYN-13 and SYN-01 lack the required CDK4/6 inhibitor; SYN-18 was already treated for advanced disease). matchengine_v1 has no `prior_treatment` node. The trial files have carried prior treatment as `prior_treatment` nodes since 2026-12-05; `tools/run_matchengine_v1.py` removes those nodes before running, so the match trees v1 sees are the same as in this run.

**What v1 got right every time:** diagnosis (lobular vs ductal), age (the 17-year-old), single genes, every gene of an OR (PALB2, AKT1, PTEN), a nearby gene that should not match (ATM), and copy number (PTEN homozygous vs heterozygous deletion).

**How it was run:** the engine is unmodified. Patients are loaded into an in-memory MongoDB (mongomock) with sex set to Female, mutations as missense, and CNV calls in v1's spelling. Two shims let v1 run on current Python and networkx, and v1's error after it has computed a match set is caught and the set read from the match tree.

This matches the earlier draft of the set: v1 accepts ER, HER2 and disease status in a trial file but does not use them when matching. Newer engines (matchengine-V2, MatchMiner engine version 3) do, and are the next ones to run.
