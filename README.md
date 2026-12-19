# Data and code for: From Point-Matching to Convergent Evidence — Diagnosing, Correcting, and Adjudicating an LLM-Based Synthetic Population for Nuclear Shadow Evacuation Planning

Byoung-Jik Kim (Changwon National University, corresponding: bjkim@changwon.ac.kr), Gyeong-Yeong Kim, Ji-Eun Lim, Yi-Won Jung, Jeong-Won Lee (Pebblous Inc.)

Manuscript submitted to *International Journal of Disaster Risk Reduction* (2026). Project: IITP/MSIT RS-2024-00361319 (lead institution ETRI).

## Contents

| Folder | What it holds | Produced by |
|---|---|---|
| `01_code_run2_260901_1/` | As-run code of the second-generation corrected run (Run 2, B-0901): synthetic-population generator, sampling, prompt construction (`survey.py`), survey runner, response validation, derived attributes, partner's three-layer statistics check; `data/reference_marginals.csv`; package README/CHANGES/REPORT | Pebblous Inc. |
| `02_code_run3_260910_AB/` | As-run code of the sensitivity re-run pair (Run 3, A-0910 / B-0910) with harmonized prompt text; `data/sample_ids_2000.txt` (the 2,000 persona identifiers shared by Runs 2 and 3) | Pebblous Inc. |
| `03_responses/` | Persona-level response files (JSON, N = 2,000 each) for Run 2 (validation arm B), Run 3 validation arm B, and Run 3 simulation arm A. Each record carries the persona identifier, the prompted attributes (`_persona`), the randomized condition order, all item answers under S0–S4 and N0–N2, and derived attributes | Pebblous Inc. (generated with claude-sonnet-4-6, temperature 0.7) |
| `04_records/` | Supplementary material of the manuscript (freeze memorandum of 27 August 2026, correction specification, adjudication records, N2 pairwise table, C4 supplement specification, run provenance, manipulation-check quantities, P6 paired contrasts) and the source-record check log (SC-01–SC-12, Korean) | Changwon National University |
| `05_analysis/` | Analysis scripts that reproduce the exploratory supplements (C4 covariate adjustment, N2 descriptives, within-run paired message contrasts, response-level A2 re-check) and Figures 4–5, with their saved outputs | Changwon National University |
| `06_figures/` | Figures 1–5 of the manuscript (PDF/PNG) | Changwon National University |

## What is not deposited, and how to obtain or regenerate it

- **Synthetic population file** (`synthetic_population_30km.xlsx`, 10,500 personas × 46 attributes). Held by Pebblous Inc. and not deposited at the partner's request. It is **regenerated exactly** by `01_code_run2_260901_1/generate_synthetic_population.py` (seed 42, `data/reference_marginals.csv`): on 2 November 2026 the regenerated table was compared cell by cell with the file used in Runs 2 and 3 and found identical (10,500 × 46). The same file was used, unchanged (md5-verified), for Run 3.
- **Run 1 (B-0729) and A-0729 files.** Produced on the first-generation population before the corrections; not part of this deposit. Their adjudication is recorded in `04_records/` (S3.1).
- **2024 Busan Metropolitan Government survey microdata.** Owned by the Busan Metropolitan Government and not redistributable; aggregate figures are reported in full in the manuscript. Requests go to the Nuclear Safety Division, Busan Metropolitan Government.
- **LLM calls.** Re-running the survey requires an Anthropic API key (`ANTHROPIC_API_KEY`) and will not reproduce the deposited responses exactly (temperature 0.7); the deposited JSON files are the responses actually adjudicated.

## What this deposit reproduces, and what it does not

| Reproducible from this deposit | Not reproducible (files not deposited) |
|---|---|
| Run 2 and Run 3 entries of the P3 battery (Tables 8.3, 8.4 Run 2–3 rows, 8.4b, 8.5, 8.6 Run 2–3 columns, 8.7 Run 2–3 rows, 8.7b); Section 8.2 response-level A2 shares; SI Tables S4, S8; Figures 4(b) and 5 (Figure 5 is drawn from the recorded table values) | Run 1 (B-0729) and A-0729 quantities (Table 8.2, Run 1 rows/columns, Figure 4(a) 0729 pair); first-generation (v2) results of Section 5 and Figures 1–3; SI S3.1 first adjudication values. These are recorded in the manuscript and SI; files available from the corresponding author on reasonable request subject to agreement of the implementation partner |

Environment used for the regeneration check: Python 3, numpy, pandas, openpyxl (versions in `05_analysis/requirements.txt`).

## Reproducing the reported quantities

1. Regenerate the population: `cd 01_code_run2_260901_1 && python generate_synthetic_population.py` → `data/synthetic_population_30km.xlsx`.
2. Point the scripts in `05_analysis/` at that file and at the three JSON files in `03_responses/` (paths are set at the top of each script).
3. `p6_paired_contrasts_a2_recheck_2026-10-15.py` reproduces Table 8.7b and the Section 8.2 A2 shares; `c4_adjustment_2026-10-14.py` and `c4_followup_n2_descriptives_2026-10-15.py` reproduce Table 8.4b and the N2 descriptives (Table 8.5, SI S4); `make_figures_4_5.py` reproduces Figures 4 and 5 from the values recorded in the manuscript tables.
4. The frozen P3 battery (C1–C4, N1, N2) is computed on the S0 answers of F6 and F7 in the validation-arm JSON files, merged with the population attributes by `person_id`, using the thresholds in `04_records/` S1.

## License and citation

Records, analysis scripts and figures (folders 04–06): CC BY 4.0. Code (folders 01–02): MIT License. Response files (folder 03): CC BY 4.0. Folders 01–03 are shared with the agreement of Pebblous Inc., whose members are co-authors of the manuscript. A `LICENSE` file is included in each folder. Please cite the manuscript and this deposit (DOI to be assigned by Zenodo).
