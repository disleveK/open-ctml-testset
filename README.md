# Open CTML test set: 5 breast cancer trials and 18 synthetic patients

A small, open test set for checking clinical trial matching written in [CTML](https://github.com/dfci/matchminer-api) (Clinical Trial Markup Language), the trial format used by MatchMiner and CTIMS.

> **Demo only.** The trial files are drafts written from public ClinicalTrials.gov listings. They have not been reviewed by a trial curator and must not be used to make enrollment decisions for real patients.

## What is here

| Folder | Contents |
|---|---|
| `trials/` | CTML for five recruiting breast cancer trials from ClinicalTrials.gov, in YAML and JSON, following the matchminer-api schema |
| `patients/` | 18 synthetic patients. Each is built to sit on one side of a single eligibility criterion. **No real patient data.** |
| `expected/` | The expected match result for every trial and patient pair |
| `results/` | Results from running the set through a matching engine, with the engine and version named |

The five trials cover PIK3CA, HER2 mutation, BRCA/PALB2 and ESR1. Each trial file names its ClinicalTrials.gov NCT ID.

## Findings so far (matchengine_v1)

- Genomic, diagnosis and age criteria selected the right patients every time.
- Every error was a patient included who should not have been. All came from ER status, HER2 status and disease status: matchengine_v1 accepts these fields in a trial file but does not use them when matching. Later engine versions may behave differently; that has not been tested here yet.
- Of the five trials' 91 eligibility criteria, about 12% could be written exactly in CTML. Most of the rest (for example performance status, organ function and specific prior drugs) has no CTML field.

## Status and open questions

- Prior-treatment criteria are being added using the `Agent Class` and `Agent` fields.
- Expected answers for a few trials depend on whether a test cohort records ER status, HER2 status and disease status.
- Not yet run through MatchMiner engine version 3.

## How to use it

Load the trial files into a CTML-based matching engine, run the synthetic patients against them, and compare the matches with `expected/`. Please open an issue with your engine, its version and your results.

## License and credit

CC BY 4.0 (see `LICENSE`). Please credit "OncoSys AI, Open CTML test set".

This is an independent experiment using only public data and open-source code. It is not affiliated with or endorsed by MatchMiner, CTIMS, Dana-Farber Cancer Institute or University Health Network.
