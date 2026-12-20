# AIMED Phase 4 — Final Verification & Implementation Checklist

**Audit Date:** 2026-12-20
**Primary Run ID:** `phase4_external_validation` ([phase4_report.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/reports/phase4_report.json))
**Rules:** Every checklist item carries exactly one explicit status (`DONE` / `PARTIAL` / `BLOCKED` / `NOT STARTED` / `NOT APPLICABLE`). No synthetic data is labeled as public experimental data, and no subsystem test sets full-device `real_data_validated = true`.

---

## A. PUBLIC DATASET RESEARCH

- [x] Strathclyde SiC dataset investigated — **`DONE`** (DataCite metadata & `CC-BY-4.0` verified for `10.15129/87b585f9-f7a5-41aa-874b-61b275fcae1e`; PurePortal returned `HTTP 403` anti-bot challenge; recorded cleanly without bypassing)
- [x] Dryad thermal datasets investigated — **`DONE`** (Dryad API v2 verified `CC0-1.0` for `10.5061/dryad.k98sf7mk9` (`109.6 MB`) & `10.5061/dryad.2rbnzs84t` (`8.60 GB`); programmatic `/download` returned `HTTP 401 Unauthorized`; recorded cleanly)
- [x] Zenodo traction converter dataset investigated — **`DONE`** (Located open-access mirror `zenodo.org/records/20395811` for `10.30420/566541021`, `CC-BY-4.0`, and acquired `Mission_profile_RAW_data.zip` `19.06 MB`)
- [x] TSEP research data availability checked — **`DONE`** (Zenodo `14886776` verified `Abstract.pdf`-only (`12.6 KB`, `license=None`); recorded `NOT_CONFIRMED` / `UNSUITABLE`)
- [x] Additional datasets searched — **`DONE`** (Discovered & acquired `zenodo_24149337` 45-device + 3.3 kV Lab DPT (`CC-BY-4.0`, `2.99 MB`) & `zenodo_7238382` SiC static/DPT (`CC-BY-4.0`, `958 KB`), plus inspected `zenodo_15348680` `3C-SiC` exclusion)
- [x] Licences verified — **`DONE`** (`CC-BY-4.0` & `CC0-1.0` verified via Zenodo/Dryad/DataCite APIs in `dataset_registry.json`)
- [x] Device compatibility assessed — **`DONE`** ([PUBLIC_DATASET_DISCOVERY_REPORT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/PUBLIC_DATASET_DISCOVERY_REPORT.md))
- [x] Measurement domains assessed — **`DONE`** (Explicit E / T / M domain mapping per dataset; zero public mechanical stress datasets)
- [x] Dataset suitability matrix produced — **`DONE`** (`src/aimed/external_datasets.py`, `data/external/registry/dataset_registry.json`)
- [x] All acquisition limitations recorded — **`DONE`** (`403`, `401`, `8.6 GB`, `Abstract.pdf`-only logged explicitly)

## B. DATASET ACQUISITION

- [x] Public raw datasets acquired where accessible — **`DONE`** (`3` open Zenodo archives downloaded into `data/external/raw/`)
- [x] Raw data preserved — **`DONE`** (Original raw ZIPs & PNGs preserved untouched under `data/external/raw/`)
- [x] File hashes generated — **`DONE`** (Full SHA-256 checksums recorded in `download_manifest.json` & `dataset_registry.json`)
- [x] Metadata extracted — **`DONE`** (`data/external/metadata/<dataset_id>.json`)
- [x] Dataset registry created — **`DONE`** (`data/external/registry/dataset_registry.json`)
- [x] Original licence retained — **`DONE`**
- [x] Processing history recorded — **`DONE`** (`data/external/processed/*_quality_report.json`)

## C. INGESTION

- [x] Required adapters implemented — **`DONE`** (`Zenodo20395811Adapter`, `Zenodo7238382Adapter`, `Zenodo24149337Adapter` in `src/aimed/external_adapters.py` supporting `.csv`, `.xlsx`, and `.m` alignment)
- [x] Variable mapping works — **`DONE`** (Verified in `test_02_audited_unit_conversion_and_adapters`)
- [x] Units verified — **`DONE`** (`degC -> K`, `mOhm -> Ohm` audited with explicit `conversion_rule`)
- [x] Missing data handled — **`DONE`** (Missing vs zero distinguished cleanly)
- [x] Data quality report generated — **`DONE`** (`zenodo_20395811`: `622` ok/`0` rej; `zenodo_7238382`: `579` ok/`253` blank Excel rows logged; `zenodo_24149337`: `308` ok/`2` conflict rows logged)
- [x] Provenance retained — **`DONE`**
- [x] Rejected rows logged — **`DONE`**
- [x] Raw source remains unchanged — **`DONE`**

## D. ELECTRICAL VALIDATION

- [x] Compatible electrical dataset selected — **`DONE`** (`zenodo_7238382` static $R_{ds(on)}(T), V_{th}(T), I_d(V_{gs})$ + `zenodo_24149337` 45-device/Lab DPT)
- [x] Observation mapping documented — **`DONE`** ($G(T)/G(298.15\,\text{K}) = R_{ds(on)}(298.15\,\text{K})/R_{ds(on)}(T)$)
- [x] Device compatibility assessed — **`DONE`**
- [x] Independent evaluation split established — **`DONE`** (Train/Cal `[25, 145] °C`, Elevated Test `(145, 175] °C`, Cold OOD `< 25 °C`)
- [x] Model predictions generated — **`DONE`** (Zero-shot AIMED `1-0.45θ` & `(T/T0)^(-1.6)` + calibrated reduced laws)
- [x] Metrics reported — **`DONE`** (Zero-shot `RMSE=0.0827`; Elevated test `RMSE=0.0170`, `rel_rmse=2.6%`, `cov=100%`; Cold OOD `RMSE=0.1413`, `cov=0%`)
- [x] Residual analysis completed — **`DONE`** (`Vth(T)` `3.08->2.26 V` ZTC & freeze-out mechanism documented)
- [x] Electrical validation status determined honestly — **`DONE`** (`electrical_real_data_validated = true` strictly for `25–175°C` static conductance subsystem; full `real_data_validated` remains `false`)

## E. THERMAL VALIDATION

- [x] Compatible thermal dataset selected — **`DONE`** (`zenodo_20395811` 3.3 kV converter mission profile, `622` 1 Hz steps)
- [x] Sensor locations mapped — **`DONE`** (23 module thermocouples `U1T1..W2T4` vs coolant `Tw_AIn/CIn`)
- [x] Thermal boundary assumptions documented — **`DONE`** ([EXTERNAL_THERMAL_VALIDATION.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/EXTERNAL_THERMAL_VALIDATION.md))
- [x] Time-series comparison implemented — **`DONE`** (`validate_external_thermal` chronological `50% / 20% / 30%` rollout)
- [x] Thermal errors reported — **`DONE`** (Held-out test `RMSE=3.621 K`, `MAE=3.088 K`, `NRMSE=0.2382`, `90% cov=85.0%`)
- [x] Package and internal device temperatures distinguished — **`DONE`** (Module TC vs die $T_j$ noted explicitly)
- [x] Thermal subsystem status determined — **`DONE`** (**`PARTIAL`** / **`THERMAL_PARTIAL`** — 1st-order RC leaves `3.62 K` residual due to omitted switching loss & multi-phase spatial lag)

## F. OOD GENERALIZATION

- [x] OOD detector evaluated — **`DONE`** (Multi-signal corroboration: domain bound + Mahalanobis + ensemble std; `Precision=1.00, Recall=0.893` cold OOD, `100%` on `3.3 kV` Lab DPT)
- [x] ID performance measured — **`DONE`** (`zenodo_7238382`: `100%` cov, `RMSE=0.0040`; `zenodo_24149337`: `89.7%` cov, `RMSE=0.343`)
- [x] OOD performance measured — **`DONE`** (`Cold OOD <25C`: `3.6%` cov; `Mfr OOD`: `78.3%`; `3.3 kV Lab DPT`: `66.7%`)
- [x] Coverage evaluated across regimes — **`DONE`**
- [x] Under-coverage reported — **`DONE`**
- [x] Abstention policy implemented — **`DONE`** (`status = OUT_OF_DISTRIBUTION`, `conformal_guarantee_claimed = False`)
- [x] No test leakage — **`DONE`**
- [x] OOD report generated — **`DONE`** ([OOD_GENERALIZATION_VALIDATION.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/OOD_GENERALIZATION_VALIDATION.md))

## G. REAL EQUATION DISCOVERY

- [x] Observation model documented — **`DONE`**
- [x] Missing latent-field requirements identified — **`DONE`** (`INSUFFICIENT_INFORMATION_FOR_INTERNAL_STRESS`)
- [x] Identifiability tested — **`DONE`** (`cond=3711.9` warm conductance; `95.35` thermal RC; stress coupling singular/`NON_IDENTIFIABLE`)
- [x] Real-data discovery evaluated where possible — **`DONE`** (`1.0119 - 0.605*theta - 0.4201*theta^2` scalar conductance candidate + thermal RC ODE)
- [x] Candidate equations retain provenance — **`DONE`**
- [x] Physical admissibility evaluated — **`DONE`** (`stress_discovery_allowed = False`)
- [x] Claims of identification are supported by evidence — **`DONE`** ([REAL_DATA_EQUATION_DISCOVERY.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/REAL_DATA_EQUATION_DISCOVERY.md))

## H. EXPERIMENTAL PROTOCOL

- [x] Required measurements documented — **`DONE`** ([REAL_DEVICE_EXPERIMENT_PROTOCOL.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/REAL_DEVICE_EXPERIMENT_PROTOCOL.md))
- [x] Candidate sensors identified — **`DONE`**
- [x] Operating constraints documented — **`DONE`** (`SAFE_SIC_OPERATING_LIMITS`)
- [x] OED recommendations evaluated — **`DONE`** (`D-opt=2`, `A-opt=2` vs `random=4`, `grid=10`, `passive=10` failing at `10%` noise)
- [x] Practical experiment plan written — **`DONE`**
- [x] Missing laboratory resources documented — **`DONE`** (Synchronized four-point bending stage + die IR/DIC + wafer geometry metadata)

## I. FRONTEND

- [x] External dataset browser implemented — **`DONE`** (`#/external` in `aimed-frontend/src/ExternalValidation.tsx`)
- [x] Dataset metadata page implemented — **`DONE`**
- [x] Variable mapping interface implemented — **`DONE`**
- [x] Validation dashboard implemented — **`DONE`** (Interactive `train_fraction`/`cal_fraction` -> `POST /api/v1/external/validate` + JSON export)
- [x] Residual visualizations implemented — **`DONE`** (Split metrics tables + OOD comparisons + saved PNGs under `results_phase4/plots/`)
- [x] OOD warnings displayed — **`DONE`** (`OUT_OF_DISTRIBUTION` alert banner & table flags)
- [x] Evidence-level distinctions visible — **`DONE`** (Separated 4-tier evidence strip)

## J. TESTS AND REPORTS

- [x] Full Python test suite (`tests/`: Phases 1–4, 73 tests) — **`DONE`** (`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`: **`73/73 passed, 0 failed, 0 skipped` in `1093.026s`** across all `13` test suites)
- [x] Frontend `12` Phase 3 checks + new Phase 4 check (`13/13`) — **`DONE`** (`npm.cmd test` -> `13 passed`)
- [x] Frontend production build — **`DONE`** (`npm.cmd run build` -> `✓ built in 676ms`, `0` errors)
- [x] Phase 4 research report generated — **`DONE`** ([AIMED_PHASE4_FINAL_RESEARCH_REPORT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/AIMED_PHASE4_FINAL_RESEARCH_REPORT.md))
- [x] Final checklist completed — **`DONE`** (`AIMED_PHASE4_FINAL_CHECKLIST.md` finalized with verified evidence)
