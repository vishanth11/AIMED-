# SiC MOSFET switching-loss prediction under manufacturer shift — reproducibility package

Companion data and code for the manuscript *“Manufacturer-Held-Out Evaluation of SiC MOSFET Switching-Loss Prediction From Datasheets: Zero-Shot Learning, One-Shot Scaling Laws, and Conformal Uncertainty”* (S. Oh, submitted to IEEE Access). Archive DOI: [10.5281/zenodo.24149337](https://doi.org/10.5281/zenodo.24149337) (version 3.3).

One command reproduces every number, table and figure of the manuscript.

## Quick start (Windows, macOS, Linux)

```bash
python -m pip install -r requirements.txt
python run_all.py                  # about 6 min on one CPU core; ends with a self-audit and 17 passing tests
python src/verify_checksums.py     # integrity check of every file in this package
```

On Linux/macOS, `bash run_all.sh` and `sha256sum -c checksums.sha256` do the same.

## Folder structure

```
SiC_MOSFET_SwitchingLoss_Reproducibility/
├─ data/
│  ├─ 1200V/                 1200 V raw records and the 1200 V analysis cohort
│  ├─ 650V_1700V/            650 V-class and 1700 V records (cross-voltage stress test)
│  ├─ external_3.3kV_DPT/    published double-pulse data of a 3.3 kV device (external check; NOT measured by the author)
│  ├─ all_45_devices/        master tables for all 45 devices (the 1200 V and 650/1700 V files are exact subsets)
│  ├─ templates/             input template for validating your own DPT measurements
│  ├─ data_dictionary.csv    column definitions and units
│  └─ README.md              data sources and provenance
├─ src/                      analysis code (XGBoost, scaling law, SHAP, conformal prediction, figures, tables, audit)
│  └─ tests/                 regression tests
├─ results/
│  ├─ tables/                archive result tables T01–T14 (CSV) and SiC_SwitchingLoss_Results_Tables.xlsx
│  ├─ per_seed/              seed-level MAE, RMSE, R², MAPE and coverage tables
│  ├─ audit/                 self-audit report of data, code, seeds, README, environment and figures
│  ├─ base/                  thesis-replication outputs (manufacturer hold-out, CP, bootstrap, SHAP, Monte Carlo)
│  ├─ paper/                 per-seed / per-fold outputs of the manuscript experiments (prefix A–G)
│  ├─ new_devices_selfcheck/ output of the new-device validator self-check
│  └─ numbers.json           every value quoted in the manuscript, generated from the files above
├─ figures/                  Fig. 1–8 of the manuscript
├─ README.md                 this file
├─ requirements.txt          Python and library versions
├─ checksums.sha256          SHA-256 of every file
├─ run_all.py / run_all.sh   full reproduction
├─ LICENSE                   licence scope: code MIT (src/LICENSE), data CC BY 4.0 (data/LICENSE)
├─ CITATION.cff, .zenodo.json
```

## Data and sources

| File | Content |
|---|---|
| `data/1200V/SiC_SwitchingLoss_1200V_Raw.csv` | 242 raw 1200 V records (15 devices, 5 manufacturers). Two records of Wolfspeed C3M0075120K-A at 150 °C are flagged `training_use = NO` because the datasheet table conflicts with its Fig. 26 trend. |
| `data/1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv` | **Analysis cohort**: 240 points, 15 devices (3 per manufacturer: Infineon, ROHM, STMicroelectronics, Wolfspeed, onsemi), 62 curves; 17 table values (quality A) and 223 points digitized from datasheet graphs (quality B), with physics-aware features |
| `data/650V_1700V/SiC_SwitchingLoss_650V_1700V_Raw.csv`, `data/650V_1700V/SiC_SwitchingLoss_650V_1700V_Modeling.csv` | 41 records: 20 of the 650 V class (coded `voltage_class_V = 600`, rated 650 V) and 21 of the 1700 V class; used only as a cross-voltage stress test |
| `data/all_45_devices/SiC_SwitchingLoss_45Device_Raw_v3.csv` | Master raw table: 283 records, 45 devices, 6 manufacturers (incl. GeneSiC/Navitas) |
| `data/all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv` | Master modeling table: 281 usable records with static parameters and derived features |
| `data/external_3.3kV_DPT/` | Published double-pulse E_on/E_off of one 3.3 kV GeneSiC G3R60MS33N JBSFET (27 points; V. Krishna, M.S. thesis, NC State University, 2021, Tables 2.2–2.3) and two screened-out sources. **Transcribed from published studies; not measured by the author.** See its README. |
| `data/templates/new_device_measurements_TEMPLATE.csv` | Template for applying the released models to your own DPT data |

Every datasheet record carries its source: `source_url` (official manufacturer datasheet), `page_figure` (table or figure), `source_quality` (A = table value, B = digitized from a graph), `estimated_digitization_uncertainty_pct`, `extraction_method`, `commutation_context` and `notes`. All values are datasheet-reported energies; no double-pulse measurement was made for this study. Details: `data/README.md`.

## Analyses and code

| Analysis | Script (`src/`) | Main outputs |
|---|---|---|
| XGBoost (and Ridge, RF, ExtraTrees, MLP) with manufacturer hold-out; thesis replication | `reproduce.py` | `results/base/` |
| Evaluation ladder: 5 learners × 4 protocols × 10 seeds; physics-feature gain | `ieee_experiments.py` (A, B) | `results/paper/A_*`, `B_*` |
| One-shot scaling law, V·I rule, anchored XGBoost, random-anchor sensitivity | `ieee_experiments.py` (C) | `results/paper/C_*` |
| Split conformal prediction: abs/rel/log/CQR scores, point/curve calibration, source/target/pooled | `ieee_experiments.py` (D), `reproduce.py` | `results/paper/D_*`, `results/base/cp_*` |
| Robustness subsets, device jackknife, device- and manufacturer-level effect sizes | `robustness_ieee.py` | `results/paper/E_*` |
| External check on published 3.3 kV DPT data (strict split CP, anchor sensitivity) | `external_dpt_benchmark.py` | `results/paper/F_*` |
| Independent per-manufacturer scaling-law fits; CP calibration grouped by curve vs device | `reviewer_checks.py` | `results/paper/G_*` |
| SHAP (TreeSHAP per held-out manufacturer), E_on/E_off models, 650/1700 V stress test, digitization Monte Carlo | `extended_validation.py` | `results/base/shap_*`, `eon_eoff_*`, `external_voltage_*`, `digitization_*` |
| Validator for new devices (your own DPT data) | `validate_new_devices.py` | `results/new_devices*/` |
| Figures, quoted numbers, seed-level tables | `make_paper_figures.py`, `collect_numbers.py`, `summarize_per_seed.py` | `figures/`, `results/numbers.json`, `results/per_seed/` |
| Archive result tables (CSV + Excel) | `make_results_tables.py` | `results/tables/` |
| Self-audit (data, code, seeds, README, environment, figures) | `audit_package.py` | `results/audit/` |
| Integrity check | `verify_checksums.py` | — |

## Result tables (`results/tables/`)

`SiC_SwitchingLoss_Results_Tables.xlsx` contains all tables below, one sheet each, with a README sheet; the same tables are provided as CSV.

| Table | Content |
|---|---|
| `T01_dataset_inventory.csv` | Records, devices, curves and quality A/B counts per manufacturer and voltage class (6 manufacturers, 45 devices) |
| `T02_device_list.csv` | The 45 devices with static datasheet parameters, record counts and datasheet URL |
| `T03_learner_comparison.csv` | Ridge, Random Forest, Extra Trees, XGBoost (raw / physics-aware features) and MLP under four protocols: MAE, RMSE, R², MAPE, mean ± SD over seeds |
| `T04_manufacturer_generalization.csv` | Accuracy on each held-out manufacturer for every learner and one-shot method |
| `T05_zero_shot_vs_one_shot.csv` | Zero-shot XGBoost versus one-shot methods (fitted scaling law, V·I rule, anchored XGBoost), incl. random-anchor sensitivity |
| `T06_scaling_law_coefficients.csv` | Scaling-law exponents: independent per-manufacturer, pooled and leave-one-out fits with bootstrap intervals |
| `T07_one_shot_robustness.csv` | One-shot gain on evaluation subsets (table anchors only, curves through the anchor removed, 0/1/≥2 differing conditions, extremes and worst devices removed) |
| `T08_conformal_prediction.csv` | Split-CP coverage and width for all score/calibration variants; calibration drawn by curve vs by device |
| `T09_shap_importance.csv` | Mean absolute SHAP value of every feature per held-out manufacturer |
| `T10_external_3p3kV_DPT.csv`, `T10b_external_exponents.csv`, `T10c_external_conformal.csv` | External check on published 3.3 kV DPT data: accuracy over all anchor choices, exponents, conformal coverage over calibration splits |
| `T11_bootstrap_and_resampling.csv` | Curve-cluster and device bootstrap intervals, digitization Monte Carlo, random-anchor sensitivity |
| `T12_seed_variability.csv` | Mean, SD, minimum and maximum over the 10 seeds |
| `T13_cross_voltage_stress_test.csv` | 650 V-class and 1700 V stress test of models fitted on 1200 V |
| `T14_Eon_Eoff_models.csv` | Separate E_on and E_off models |

## Results by seed (`results/per_seed/`)

| File | Content |
|---|---|
| `01_protocol_ladder_by_seed.csv` | MAE, RMSE, R², MAPE for each learner × protocol × seed (Table II, Fig. 2) |
| `02_physics_feature_gain_by_seed.csv` | Manufacturer-held-out MAE with raw vs physics-aware features (Section V-B) |
| `03_oneshot_methods_by_seed.csv` | MAE, RMSE, R², MAPE of zero-shot and one-shot methods, pooled and per held-out manufacturer (Table III) |
| `04_conformal_coverage_by_seed.csv` | Manufacturer-macro and lowest-manufacturer coverage, relative width, infinite-interval runs per CP variant and seed (Table VI, Fig. 7) |
| `05_thesis_conformal_coverage_by_seed.csv` | Thesis replication of CP (absolute score; exact and legacy quantile rules) |
| `06_calibration_grouping_by_seed.csv` | Coverage with calibration curves drawn by curve vs by device (Section V-E) |
| `07_external_dpt_coverage_by_split_seed.csv` | External 3.3 kV check: interval width and coverage for each calibration split (Section V-F) |
| `ALL_metrics_by_seed_long.csv` | All of the above in one long table (`analysis, setting, seed, metric, value`) |

Seeds: 20261013–20261022. Coverage values are fractions (0–1); energies in µJ. Ridge has no random component, so under device and manufacturer hold-out (leave-one-group-out) it is run once; all other settings have 10 seeds.

## Figures (`figures/`)

| File | Manuscript |
|---|---|
| `Fig1_framework.png` | Fig. 1 Study overview |
| `Fig2_protocol_ladder.png` | Fig. 2 MAE under four evaluation protocols |
| `Fig3_oneshot_by_manufacturer.png` | Fig. 3 MAE by held-out manufacturer |
| `Fig4_parity.png` | Fig. 4 Parity plots, zero-shot vs one-shot |
| `Fig5_device_paired.png` | Fig. 5 Per-device MAE |
| `Fig6_shap.png` | Fig. 6 Mean absolute SHAP values |
| `Fig7_cp_coverage_width.png` | Fig. 7 Conformal coverage–width trade-off |
| `Fig8_external_dpt.png` | Fig. 8 External check on published 3.3 kV DPT data |

The thesis-replication figures produced by `reproduce.py` are in `results/base/figures/`.

## Protocol notes

* Hyperparameters are fixed in advance; no tuning on held-out manufacturers. Imputation, scaling and model fitting use training folds only.
* Anchor points (one datasheet value per device: the table value for 14 of 15 devices, a curve point for the remaining one) are excluded from every one-shot evaluation and from conformal calibration; all one-shot comparisons use the same 225 non-anchor points.
* Split conformal prediction is applied strictly: the predictor is fitted on proper-training curves only, scores come from calibration curves never used for that fit, and the interval is centred on that same predictor. Threshold: k = ⌈(n+1)(1−α)⌉, q = k-th smallest score, q = ∞ if k > n. Coverage under manufacturer shift is reported empirically; no guarantee is claimed.
* Statistical intervals are conditional on the five manufacturers studied.
* `reproduce.py` is an independent re-implementation of the thesis analysis; the original thesis code was not recoverable.

## Integrity and audit

* `checksums.sha256` lists the SHA-256 of every file (standard `sha256sum` format); `python src/verify_checksums.py` checks them on any operating system. After a re-run, the `*_log.txt` files and `results/paper/run_metadata.json` differ (they contain run times), and the `python` field of `numbers.json` and `results/base/data_audit.json` records the Python patch version used. With the pinned packages, every numerical value, result table and the Excel workbook reproduce exactly, and the figures reproduce pixel for pixel (PNG bytes may differ with the system zlib/libpng). The archived outputs of version 3.3 were produced on Python 3.13.18; version 3.2, run on Python 3.13.16, gave identical values and pixel-identical figures.
* `results/audit/audit_report.md` is written by `src/audit_package.py` at the end of every run. It checks the source CSV files (counts, provenance fields, E_on + E_off consistency, exact voltage-class subsets, external-data labels), the code (parsing, no machine-specific paths, fixed seeds), the completeness of every seed-level table and bootstrap, the files named in the READMEs, the installed package versions and Fig. 1–8. The archived run reports 40 PASS and 1 explained WARN: four Infineon table records print an E_tot that exceeds E_on + E_off by 11–26 %; the analysis always uses E_on + E_off.

## Validating with your own double-pulse measurements

Fill `data/templates/new_device_measurements_TEMPLATE.csv` (one `datasheet_anchor` row and one or more `measured` rows per device) and run

```bash
python src/validate_new_devices.py path/to/your_measurements.csv
```

Models are not refitted; predictions, 90 % intervals and coverage are written to `results/new_devices/`.

## Limitations

Most 1200 V values are digitized from datasheet graphs; datasheet energies depend on each manufacturer’s test circuit and integration limits; the cohort has 15 devices from 5 manufacturers; the external check rests on 27 correlated points of one published device.

## Licence and citation

Code (`src/`, `run_all.py`, `run_all.sh`) is released under the MIT licence (`src/LICENSE`); data, results and figures under CC BY 4.0 (`data/LICENSE`). Datasheet values remain attributed to the manufacturers’ datasheets named in each record, and the external DPT values to their original publication.

Please cite the article and this archive: S. Oh, “SiC MOSFET switching-loss prediction under manufacturer shift: datasheet dataset, code and per-seed results,” version 3.3, Zenodo, 2026, doi: [10.5281/zenodo.24149337](https://doi.org/10.5281/zenodo.24149337) (`CITATION.cff`). The underlying master’s thesis (S. Oh, M.S. Program in AI and Big Data, aSSIST University, in Korean) is in preparation, with the degree expected in February 2027.
