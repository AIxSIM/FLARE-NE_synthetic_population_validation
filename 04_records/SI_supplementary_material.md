# Supplementary Material

*Manuscript: From Point-Matching to Convergent Evidence: Diagnosing, Correcting, and Adjudicating an LLM-Based Synthetic Population for Nuclear Shadow Evacuation Planning*

Contents: S1 Analysis-plan freeze memorandum (P3 battery) · S2 Correction specification transmitted to the implementation partner · S3 Adjudication records (Runs 1–3) · S4 N2 pairwise contrasts · S5 C4 exploratory covariate supplement — specification · S6 Run provenance and data inventory · S7 Two-sided manipulation check — quantities

# S1. Analysis-plan freeze memorandum (P3 pattern battery)

**Date of freeze:** 27 August 2026. **Data in hand at freeze:** Run 1 validation-arm responses (B-0729, received 24–25 August 2026) and the simulation-arm responses (A-0729, received 18 August 2026). **Quantities inspected before the freeze (trial pass on B-0729):** distance–F6 correlation (C2); a preliminary children contrast on F6 (C3, estimated d ≈ 0.05); the sex contrast on F7; the age correlation with F6. Not computed before the freeze: C1, C4, N1, N2.

**Core inclusion principle (fixed independent of results).** A pattern enters the Core compartment only if (i) the behavioral literature agrees on its direction and (ii) a local grounding exists — a canonical reference figure in the 2024 Busan survey or an internally coherent v2 result — or, where neither is available, the literature finding is robust enough that its absence would itself be informative, with that reason recorded.

**Application.** Distance (C1 on F7, C2 on F6): Zeigler et al. (1981) and the v2 A5 gradient. Children (C3): Huang et al. (2016); retained with the preliminary shortfall known. Public-official status (C4): Busan reference, 58.5% officials vs 53.0% residents (raw); synthetic result not inspected at freeze. Sex: demoted to Secondary because the Busan reference itself shows no reliable sex difference on B-Q11 (54.8% vs 50.3%, p ≈ 0.15). Age and household vulnerability: Secondary. Negative controls operationalizable on the v3 instrument: pet ownership ↔ F7 (N1), housing type ↔ F6 (N2). (The expectation of no association was not documented at the freeze; see main text Section 7.3.)

**Thresholds.** C1, C2: |r| ≥ 0.10 in the predicted direction. C3, C4: Cohen's d ≥ 0.10 in the predicted direction. N1, N2: largest pairwise standardized contrast across categories < 0.15.

**Layer verdict rule.** All four Core hold → Pass. Exactly one fails → Hold: cause decomposition and one corrected re-run with a separate adjudication. Two or more fail, or any negative control violated → Fail. Thresholds and compartment composition are not altered after the freeze.

**Sensitivity rule.** Each adjudication on the full N = 2,000 and on the sample with P0-ineligible personas removed; a verdict stands only if both agree.

**Post-freeze annotation (written when the re-run was agreed, before re-run data were seen).** The re-run receives a second adjudication under the same rules and does not alter the first. If C4 recovers its predicted direction after neutral wording, the diagnosis "the attribute wording injected a behavioral implication" is strengthened (branch ⒜); if not, the public-official pattern is recorded as "unstable under this model and this reference anchor" (branch ⒝).

**Relation to the draft battery (main text Table 6.3).** Threat perception and response efficacy are psychological constructs not prompted in the validation arm; their associations with outcomes would be outcome–outcome coherence, not validation. Social cues and the shelter-instruction effect are carried by the P4 shape constraints. Two draft negative controls (education → family-assembly intent; sex → knowledge accuracy) could not be operationalized: the v3 instrument has no scored knowledge items and no scalar family-attachment measure.

# S2. Correction specification transmitted to the implementation partner (27 August 2026)

| # | Location | Requirement | Acceptance criterion | Verified on Run 2 (B-0901) |
|---|---|---|---|---|
| 1 | Population generator, child assignment | Condition minor- and school-age-child assignment on householder age | Age 70+ with school-age child < 1% | 3/1,738 (0.17%); none aged 80+; no single-person households with minor children; 1 such persona in sample |
| 2 | Sampling code, zone weighting | Correct Zone-A under-sampling | Sample-to-frame SMD < 0.1 on every stratum | 93 Zone-A personas (Run 1: 26); Zone A SMD 0.199 → 0.049; root cause (Gijang-gun distance distribution Tri(3,8,16) → 65% within 10 km) identified and recalibrated by the partner to Tri(3,14,24) |
| 3 | Survey runner, call structure | One model call per condition; condition order randomized and logged | n_calls per persona recorded; order field present; first-position counts balanced | n_calls = 6 for all 2,000; `_scenario_order` recorded; first-condition counts 373–423 |
| 4 | Persona builder, occupation text | Neutral rendering of public-official status | No behavioral-implication tokens | "occupation category: {value}"; zero implication tokens |
| 5 | Package | Enclose calibration targets and a comparison script | Marginals file and check script present | `reference_marginals.csv` and three-layer check enclosed; layer 2 self-labeled "unverified — source not recorded" |

# S3. Adjudication records

## S3.1 First adjudication — Run 1 (B-0729), 27 August 2026

| ID | Pattern | Main (N = 2,000) | Sensitivity (N = 1,946; 54 P0-ineligible removed) | Verdict |
|---|---|---|---|---|
| C1 | distance → F7 (−) | −0.229 | −0.223 | holds |
| C2 | distance → F6 at S0 (−) | −0.427 | −0.429 | holds |
| C3 | children → F6 (+) | +0.157 | +0.262 | holds |
| C4 | official → F6 (+) | +0.008 | −0.007 | does not hold |
| N1 | pet ↔ F7 | 0.016 | 0.025 | passes |
| N2 | housing ↔ F6 | 0.115 | 0.088 | passes |
| S-a | sex → F7 | d = −0.006 | | |
| S-b | age → F6 | r = −0.389 | | |
| S-c | vulnerable member → F6 | d = −0.524 | | |
| | Layer verdict | | | **HOLD** |

C4 decomposition at first adjudication: official personas showed lower perceived risk (F7 d = −0.655), stronger S1 compliance (F6 drop 1.760 vs 1.405), lower defection (F18 contrast −0.302), and a negative residual F6 contrast after controlling distance, age, and children (d = −0.280). Three candidate components recorded: (a) reference-anchor adequacy; (b) prompt wording ("relatively familiar with disaster-response procedures"); (c) model schema.

P4 at first adjudication (6/6): F6 ≥ 4 at S0 82.8% > 0; 82.8% < 97.9% ordered compliance; F7–F6 r = +0.778 with monotone trust shift across N0–N2; distance r = −0.427; social cue F6 2.97 < 3.95 < 4.90; S1 change −1.423. P1: 23/25 strata SMD < 0.1; distance stratum 0.101 → 0.092 after trigger-pathway reweighting with no change to estimates (r −0.427 → −0.426; S1 effect −1.423 → −1.422); Zone A 4.67% of frame vs 1.3% of sample (26 vs 93 expected) — not resolvable by reweighting.

## S3.2 Second adjudication — Run 2 (B-0901), 14 October 2026

Data integrity: population file md5 identical to the Run 3 package; condition effects identical to the partner's comparison sheet (S1 −1.051 / S2 −1.009 / S3 −0.783 / S4 −0.585); zero parsing issues; six separate calls per persona with randomized, logged order.

| ID | Pattern | Main (N = 2,000) | Sensitivity (N = 1,999) | Verdict |
|---|---|---|---|---|
| C1 | distance → F7 | −0.132 | −0.132 | holds |
| C2 | distance → F6 | −0.366 | −0.366 | holds |
| C3 | children → F6 | +0.416 | +0.415 | holds |
| C4 | official → F6 | +0.004 | +0.005 | does not hold (not recovered) |
| N1 | pet ↔ F7 | 0.002 | 0.000 | passes |
| N2 | housing ↔ F6 | 0.169 | 0.170 | violated |
| S-a | sex → F7 | d = +0.054 | | |
| S-b | age → F6 | r = −0.232 | | |
| S-c | vulnerable member → F6 | d = −0.061 | | |
| | Layer verdict | | | **FAIL (by letter)**; portfolio matrix: HOLD |

P4 (6/6): 86.1% > 0; separated from 100% compliance; F7–F6 r = +0.503, monotone trust shift; distance −0.366; social cue 2.75 < 3.91 < 4.96; S1 change −1.051. P0: 3/1,738 (0.17%) aged 70+ with school-age children in the frame; 1 in sample. P1: all strata SMD < 0.1; held-out validation against official sources pending.

## S3.3 Sensitivity re-run — Run 3 (B-0910)

C1 −0.108 · C2 −0.245 · C3 +0.739 · C4 +0.026 · N1 0.013 · N2 0.166 · sex +0.113 · age −0.352 · vulnerable −0.021. P4 6/6: 68.5% > 0; F7–F6 +0.510; distance −0.245; social cue 2.77 < 3.89 < 4.94; S1 change −0.876.

# S4. N2 — pairwise standardized contrasts between housing categories (F6 at S0)

Frozen metric: largest pairwise |d| across categories, standardized by the pairwise pooled SD. Categories (n): apartment 1,340; multi-family/row house 287; detached house 279; other 94. The adjusted column applies the same pairwise metric to the residuals of F6 regressed on age, distance (km), and minor-child status in the full sample (exploratory; outside the frozen battery).

| Run | Pair | d (raw) | Pairwise pooled SD | Raw mean difference | Difference in share F6 ≥ 4 | d (adjusted) |
|---|---|---|---|---|---|---|
| Run 2 (B-0901) | other vs apartment | +0.169 | 0.369 | +0.062 | +0.059 | +0.132 |
| Run 2 | multi-family vs apartment | +0.138 | 0.365 | +0.050 | +0.051 | +0.106 |
| Run 2 | detached vs apartment | +0.097 | 0.374 | +0.036 | +0.044 | +0.004 |
| Run 2 | other vs detached | +0.073 | 0.360 | +0.026 | +0.015 | +0.129 |
| Run 2 | other vs multi-family | +0.039 | 0.316 | +0.012 | +0.009 | +0.031 |
| Run 2 | multi-family vs detached | +0.039 | 0.351 | +0.014 | +0.007 | +0.104 |
| Run 3 (B-0910) | other vs multi-family | −0.166 | 0.457 | −0.076 | −0.079 | −0.142 |
| Run 3 | multi-family vs apartment | +0.146 | 0.487 | +0.071 | +0.064 | +0.116 |
| Run 3 | multi-family vs detached | +0.115 | 0.470 | +0.054 | +0.047 | **+0.182** |
| Run 3 | other vs detached | −0.044 | 0.486 | −0.021 | −0.032 | +0.041 |
| Run 3 | detached vs apartment | +0.034 | 0.493 | +0.017 | +0.017 | −0.060 |
| Run 3 | other vs apartment | −0.009 | 0.493 | −0.005 | −0.015 | −0.019 |

Category means (SD; share ≥ 4), Run 2: other 3.904 (0.296; 0.904), multi-family 3.892 (0.322; 0.895), detached 3.878 (0.379; 0.889), apartment 3.842 (0.373; 0.845). Run 3: multi-family 3.735 (0.450; 0.739), detached 3.681 (0.489; 0.692), apartment 3.664 (0.494; 0.675), other 3.660 (0.476; 0.660). Whole-sample SD of F6 at S0: 0.364 (Run 2), 0.487 (Run 3). The largest adjusted contrast is 0.182 in Run 3 (multi-family vs detached) and 0.132 in Run 2 (other vs apartment); the main-text figure 0.182 refers to the Run 3 maximum after adjustment.

# S5. C4 exploratory covariate supplement — specification

**Occasion.** Specified on 14–15 October 2026, after both adjudications, to interpret the raw null in the corrected runs. Outside the frozen battery; exploratory.

**Models.** OLS on F6 (and F7) at S0. (i) `y ~ official`; (ii) `y ~ official + age`; (iii) `y ~ official + female + age + distance_km + vehicle + minor_children`. (iv) Model (iii) restricted to ages 20–59 (N = 1,278; 104 officials). (v) Age-standardized predicted means from `y ~ official + age` evaluated at the pooled age distribution. (vi) Runs 2 and 3 pooled with a run indicator and standard errors clustered on persona (the same 2,000 personas appear in both runs). 95% intervals are conventional OLS (cluster-robust in vi). Results are in main-text Table 8.4b.

**Composition.** Synthetic officials: n = 106 (5.3%); mean age 44.8 vs 52.2; age distribution 20s 9.4%, 30s 18.9%, 40s 28.3%, 50s 42.5%, 60s 0.9%, 70+ 0%. Non-officials: 20s 12.9%, 30s 13.9%, 40s 17.3%, 50s 19.3%, 60s 19.5%, 70+ 17.2%. Vehicle access 86.8% vs 87.3%; female 46.2% vs 49.0%.

**Simulation-arm row of main-text Table 8.4.** The −0.257 entry is the Run 3 simulation arm (A-0910; raw F6 difference −0.108, F18 raw −0.148, F7 raw +0.057, d +0.071), re-tabulated from its persona file; an earlier draft labeled it A-0729.

**Interpretation limits.** The three runs are not independent samples; p-values describe the synthetic responses, not a resident population; the composition component and the occupation component are not separately identified — the supplement does not identify an occupation-label effect or establish age-composition cancellation; a paired prompt experiment varying only the occupation label is specified for the next cycle (main text Section 10.3).

# S6. Run provenance and data inventory

| Run | Date | Population | Model / sampling | Calls per persona | Attributes prompted | Package contents |
|---|---|---|---|---|---|---|
| A-0729 | 2026-07-29 | v2 (seed 42) | claude-sonnet-4-6, T = 0.7 | 1 (fixed order) | 28 | responses (2,000), as-run survey code, run log, retest |
| B-0729 | 2026-07-29 | v2 | same | 1 (fixed order) | 19 | responses, as-run survey code, run log |
| B-0901 | 2026-09-01 | regenerated | same | 6 (randomized, logged) | 19 | responses, generator, survey code, run log, population file, calibration targets, three-layer check, report |
| A-0910 / B-0910 | 2026-09-10 | regenerated (md5 = B-0901) | same | 6 | 28 / 19 | responses (both arms), code, comparison sheets, report |

Instrument: 103 coded items; 147 response fields per persona (base call 80; five condition calls). Outcome items: F6 (stated intention to evacuate without an order, five-point), F7 (perceived exposure risk), F18 (stated departure despite the S1 shelter-in-place instruction).

# S7. Two-sided manipulation check — quantities

| Quantity | A-0729 | B-0729 | A-0910 | B-0910 |
|---|---|---|---|---|
| F18 ≥ 4, shelter-distrust ≥ 4 stratum (n = 1,030) | 98.4% | 2.9% | 94.3% | 0.0% |
| F18 ≥ 4, comparison stratum | 2.4% | 1.4% | 0.0% | 0.1% |
| F6 unchanged S0 → S1, distrust ≥ 4 stratum | 61.8% | 0.5% | 85.8% | 18.3% |
| r(distrust attribute, F18) | — | +0.039 | +0.826 | −0.009 |
| r(distrust attribute, F6 under S1) | — | — | +0.711 | +0.025 |
| r(government trust, F6 under S2) | — | — | −0.564 | −0.111 |
| Attitude items near-constant (mode ≥ 95%) | — | — | 0 | 11 |
| η² of condition on F6 | 0.160 | 0.500 | 0.147 | 0.348 |
| Between-persona SD, behavioral block (S0, F6–F14) | — | — | 0.804 | 0.866 |

# S8. Within-run paired message contrasts and response-level A2 re-check (added after external review, 15 October 2026)

**Occasion.** Added after the second external review of the draft, which identified that the individual-level retest difference (0.14–0.17 scale points) had been used as if it were the standard error of a mean message contrast. Exploratory; outside the frozen battery. Persona-level files are held for Runs 2 and 3 and the Run 3 simulation arm; Run 1 persona-level responses were not re-tabulated.

**Method.** For each persona, the effect of message k is F6(Sk) − F6(S0); the paired contrast between two messages is the persona-level difference of these effects, averaged over N = 2,000 with a normal-approximation 95% interval (mean ± 1.96 × SD/√N). No weights are applied; the sample (zone-proportional × trigger-class stratification) is analyzed as drawn; no F6 value is missing in any of S0–S4 in any run; the Run 2 and Run 3 validation arms and the Run 3 simulation arm answer for the same 2,000 persona identifiers. The intervals describe sampling variability over personas within one run of one configuration, not the variability of a repeated run.

**Table S8.1. Paired contrasts (scale points; negative = first-named message lowered intention more).**

| Run | S1−S2 | S2−S3 | S3−S4 | S1−S3 | S1−S4 | S2−S4 |
|---|---|---|---|---|---|---|
| Run 2 (B-0901) | −0.042 [−0.061, −0.023] | −0.227 [−0.247, −0.206] | −0.198 [−0.219, −0.177] | −0.269 [−0.289, −0.248] | −0.467 [−0.491, −0.442] | −0.424 [−0.449, −0.400] |
| Run 3 (B-0910) | +0.050 [+0.028, +0.072] | −0.292 [−0.316, −0.268] | −0.183 [−0.205, −0.161] | −0.242 [−0.262, −0.222] | −0.425 [−0.448, −0.402] | −0.475 [−0.501, −0.449] |
| Simulation arm (A-0910) | +0.099 [+0.073, +0.124] | −0.341 [−0.364, −0.318] | +0.027 [+0.006, +0.048] | −0.242 [−0.269, −0.216] | −0.215 [−0.241, −0.190] | −0.314 [−0.336, −0.292] |

**Reading.** Within each run the S1–S2 pair is distinguishable, and its order is opposite between Runs 2 and 3. The intervals describe the responses of one run; no repeat of an unchanged configuration was run, so stochastic and configuration-driven reordering are not separated (main text Section 8.9).

**Response-level A2 re-check (Runs 2–3).** Item G1 (family members' usual weekday location; multiple choice, option 1 = "at home", option 5 = "not applicable") among the 657 single-person households in the sample: "at home" included by 37.4% (Run 2), 38.4% (Run 3), 33.8% (A-0910); "not applicable" chosen by 54.5%, 57.1%, 64.2%. Item G3 (would collect a child from school; option 1 = "would certainly go", option 4 = "not applicable") among the 1,693 personas without minor children: option 1 chosen by 21.8%, 23.2%, 20.6%; option 4 by 77.6%, 76.4%, 78.3%. Same item definitions as the v2 audit (main text Section 5.3). Script: `분석_P6쌍대차_A2재검증_2026-10-15.py`.
