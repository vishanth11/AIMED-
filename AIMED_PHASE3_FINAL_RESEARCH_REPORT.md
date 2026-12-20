# AIMED Phase 3 — Final Research & Engineering Enhancement Report

**Project:** Active Identifiability-Aware Multi-Physics Equation Discovery (AIMED)
**Date:** 2026-12-20
**Repository:** `e:\PROJECTS\semiconductor_coupling_phase2`
**Environment:** Python `3.12.10` (`.venv`), PyTorch `2.15.0+cpu`, PySR `2.7.3`, JuliaCall `0.9.36`, Julia `1.11.9`, Starlette, React/Vite, Streamlit/Plotly

---

## 1. Executive Summary

Phase 3 transformed AIMED from a validated single-calibration research prototype into a reproducible multi-regime uncertainty-quantification, robustness-benchmarking, optimal-experimental-design, and Level-3 experimental-readiness platform — while strictly preserving Model A (`FULL`), Model B (`BASELINE` & ablation variants), the differentiable 2D 4H-SiC electro-thermo-mechanical solver (`SiCMOSFETSimulator`), and all historical benchmark directories (`results_final/`, `results_quick_run/`).

**Core Advances Delivered & Verified:**
1. **Before vs After Uncertainty Calibration:** Replaced the `n_cal = 2`, `12`-realization baseline (`52.8%` split-conformal coverage, `UNDER_COVERING`) with a leakage-free `100`-realization, `n_cal = 20`, multi-regime benchmark (`1,800` ID observations, `1,600` OOD observations across `50%/80%/90%/95%` confidence levels), explicit small-calibration guards (`INSUFFICIENT_CALIBRATION_DATA` when `n_cal < 10`), condition-grouped normalized split conformal (`94.44%` at `90%` nominal on ID with `17.7%` narrower width than ordinary split conformal), 4-fold cross-conformal (`94.44%` at `90%`), 4 active bootstrap modes (`hierarchical`, `block`, `residual`, `parametric`), 3-seed PySR stability (`3/3` consistent `1 + sigma - theta`), and strict separation of parameter vs observable prediction intervals.
2. **Before vs After Discovery Robustness:** Verified across 6 noise levels (`0–10%`), 5 sensor sparsity/placement configurations (`dense_6` down to `sparse_2`, `poor_top_only_2`, `oed_disagreement_3`), 4 good-fit-wrong-equation decoys (`3/4` flagged cleanly), and cross-method schedules (`joint`, `hybrid`, `staged`).
3. **Active OED & Closed-Loop Improvement:** Added safe 4H-SiC bounds (`validate_candidate_limits`), D/A/E-optimal Fisher metrics distinguishing *predicted* uncertainty change from *observed* post-experiment reduction, and closed-loop verification collapsing Fisher conditioning from `3521.64` (`max_rel_se = 0.7629`) to `929.73` (`max_rel_se = 0.1712`, `Identifiable`) in `2` active steps — achieving target precision in `2` experiments vs `8` (random) and `10` (grid/passive).
4. **Level-3 Readiness & Honest Limits:** Hardened CSV unit conversion (`mA/uA/mV/degC/Pa/GPa -> A/V/K/MPa`), SHA-256 immutable raw-file logging, and partial-modality `untestable_couplings` checks, while strictly maintaining `real_data_validated = false` until real laboratory SiC hardware measurements are provided.

---

## 2. Before vs After Comparison Table

| Dimension | Baseline Before Phase 3 | Phase 3 Verified Result | Honest Status |
|---|---|---|---|
| **Calibration Sample & Realizations** | `12` realizations, `n_cal = 2` (`quick`) | `100` independent realizations, `n_cal = 20`, `1,800` ID + `1,600` OOD obs | **DONE** |
| **90% Conformal Coverage (ID)** | `52.8%` (`UNDER_COVERING`, `n_cal=2` granularity limit) | `97.44%` (100-realization normalized, `CI=[0.966, 0.981]`, `OVER_COVERING`); `94.44%` single-run ID (`17.7%` narrower than ordinary) | **DONE / CONSERVATIVE** |
| **90% Conformal Coverage (OOD Extrap.)** | Not separately tested from ID | `87.63%` at `1%` noise (`UNDER_COVERING`), `95.94%` at `5%` noise (`OVER_COVERING`) | **DONE / REGIME SHIFT SHOWN** |
| **Small-Sample Conformal Guard** | None | Returns `INSUFFICIENT_CALIBRATION_DATA` when `n_cal < 10` | **DONE** |
| **Bootstrap Modes** | Ordinary/cluster resample only | `hierarchical`, `block`, `residual`, `parametric` (`0.0` failures) + full `replicate_log` | **DONE** |
| **PySR Multi-Seed Stability** | Single seed (`extract_symbolic_pysr`) | `3` seeds (`11, 22, 33`), `pysr 2.7.3` + `juliacall 0.9.36`, `form_counts`, `val_rmse` selection | **DONE** |
| **Robustness Benchmarks** | Single noise / sensor tests | `6`-level noise sweep (`0–10%`), `5` sensor layouts, `4` decoy scenarios, `3` schedules | **DONE** |
| **OED Criteria** | D-optimal + model discrimination | Safe bounds + D/A/E-optimal + predicted vs observed SE distinction (`2` steps vs `8/10`) | **DONE** |
| **Level-3 Hardware Data** | Basic ingestion (`real_data_validated=False`) | SHA-256 + unit normalization + partial-modality flags (`real_data_validated=False`) | **BLOCKED (No Hardware CSV)** |
| **UI & API Integration** | Historical Phase 2 `Research.tsx` | Live `GET /api/v1/research/phase3`, Research UI tables & `12/12` Playwright tests | **DONE** |

---

## 3. Work Package A — Uncertainty Audit & Conformal Calibration

Detailed documentation: [UQ_COMPONENT_AUDIT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/UQ_COMPONENT_AUDIT.md) and [ADVANCED_UNCERTAINTY_CALIBRATION.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/ADVANCED_UNCERTAINTY_CALIBRATION.md).

- **Six Uncertainty Categories Verified (`audit_uncertainty_components`)**: `measurement_uncertainty`, `parameter_uncertainty`, `equation_structure_uncertainty`, `model_uncertainty`, `numerical_uncertainty` (`max_picard_residual = 0.02413`), and `prediction_uncertainty`. Double counting is avoided by normalized nonconformity scoring $|y - \hat{y}| / \sqrt{\sigma_{\text{ens}}^2 + \sigma_{\text{noise}}^2}$ and strictly separate parameter vs observable interval tables.
- **100-Realization Normalized Split Conformal (`results_phase3/reports/phase3_report.json`)**:
  - At `1%` noise ID (`1,800` obs): `50% -> 0.7789 (w=0.0166)`, `80% -> 0.9250 (w=0.0257)`, `90% -> 0.9744 (CI=[0.9661, 0.9808], w=0.0339)`, `95% -> 0.9744 (w=0.0339)` (`OVER_COVERING` from condition-grouped residual maxima + finite `n_cal=20` rank rounding).
  - At `1%` noise OOD (`1,600` obs): `90% -> 0.8763 (CI=[0.8592, 0.8915], w=0.1461)` (`UNDER_COVERING`, accurately flagging extrapolation distribution shift).
  - At `5%` noise: ID `90% -> 0.9750 (w=0.1553)` (`OVER_COVERING`), OOD `90% -> 0.9594 (w=0.2154)` (`OVER_COVERING`).
- **Visual Calibration Evidence**: [reliability_diagram.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/reliability_diagram.png), [coverage_vs_width.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/coverage_vs_width.png).

---

## 4. Work Package B — Equation Discovery Robustness

Detailed documentation: [EQUATION_DISCOVERY_ROBUSTNESS.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/EQUATION_DISCOVERY_ROBUSTNESS.md) and [discovery_noise_robustness.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/discovery_noise_robustness.png).

- **Noise Sweep (`0–10%`)**: Precision stays `1.0` through `5%` (`0.9` at `10%`); recall `1.0` except `0.75` at `1%`; `a2` stress error remains `< 7.7%` up to `5%` noise while `a3` interaction error climbs from `0.344` (`0%`) to `3.061` (`10%`), triggering `Partially identifiable` status whenever noise $\ge 0.5\%$ under passive excitation.
- **Schedule Benchmark**: `joint` achieves lowest ID error (`ID NRMSE = 0.00484`, `prec=1.0, rec=1.0`), `hybrid` achieves lowest OOD error (`OOD NRMSE = 0.05039`, `prec=1.0, rec=1.0`), whereas `staged` introduces spurious `theta**2` drift (`prec=0.8`, `OOD NRMSE = 0.63342`).
- **PySR Multi-Seed Stability (`pysr_stability.json`)**: `3/3` seeds (`11, 22, 33`, `pysr 2.7.3`, `juliacall 0.9.36`) return `1 + sigma - theta` (`val_rmse = 0.01369–0.01811`, `failure_rate = 0.0`), preferring parsimonious linear structure over noisy `-0.12*theta*sigma`.

---

## 5. Work Package C — Level-3 Experimental Readiness

Detailed documentation: [LEVEL3_EXPERIMENTAL_READINESS_REPORT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/LEVEL3_EXPERIMENTAL_READINESS_REPORT.md).

- Ingestion pipeline accepts unit conversions (`mA/uA -> A`, `mV -> V`, `degC -> K`, `mm -> m`, `Pa/GPa -> MPa`), SHA-256 checksums, explicit zero vs missing separation, rejected-row logs, split leakage checks, and partial-modality `untestable_couplings`.
- **Gate Verdict**: **`real_data_validated = false`** (`is_synthetic_template = true`, `experimental_validation_accepted = false`) — **BLOCKED** pending physical 4H-SiC bench data.

---

## 6. Work Package D — Active Optimal Experimental Design

Detailed documentation: [ACTIVE_EXPERIMENT_DESIGN_ENHANCEMENT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/ACTIVE_EXPERIMENT_DESIGN_ENHANCEMENT.md).

- Top D-optimal experiment: `Add displacement + stress-coupled sweep (12V, clamped+35MPa)` (`d_opt_gain = +5.6921`, `a_opt_reduction = 0.0697`, `e_opt_gain = +39.583`, `discrimination = 0.1291`).
- **Policy Efficiency**: `D-optimal` and `A-optimal` reach target precision in **`2`** experiments vs `4` (`model_discrimination`), `8` (`random`), `10` (`grid`), and `10+` (`passive`), while explicitly logging `10%`-noise passive failure (`max_rel_se = 1.1193`).
- **Closed Loop**: Condition number moves `3521.64 -> 11224.45 -> 929.73` (`max_rel_se: 0.7629 -> 0.2832 -> 0.1712`), proving both active recovery (`Identifiable`) and realistic non-monotonic intermediate conditioning.

---

## 7. Work Package E & F — Device Validation & Benchmark Preservation

Detailed documentation: [DEVICE_MODEL_VALIDATION_REPORT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/DEVICE_MODEL_VALIDATION_REPORT.md) and [RESEARCH_BENCHMARK_REGISTRY.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/RESEARCH_BENCHMARK_REGISTRY.md).

- Verified parameter sensitivity on `electron_mobility (+0.8712)`, `drift_doping_cm3 (+0.7508)`, `cell_pitch_um (+0.7169)`, `drift_thickness_um (-0.7169)`, and documented coarse `7x7` discrete insensitivity for `±5%` `channel_width_frac (0.0)`.
- Verified `[2, 7, 7]` tensor coordinate bounds across `[0, 20] um` (`channel_bounds_ok = True`) and preserved `results_final/` and `results_quick_run/` completely untouched alongside `results_phase3/`.

---

## 8. Work Package G — Backend, Frontend & Live End-to-End Verification

- Added `GET /api/v1/research/phase3` (`backend/research_routes.py`) and integrated live Phase 3 conformal calibration, 6-level noise robustness, sensor sparsity, OED policy, and Level-3 status tables into `aimed-frontend/src/Research.tsx` plus 7-step Judge Mode cards (`aimed-frontend/src/main.tsx`).
- Verified React production build (`npm.cmd run build` -> `✓ built in 639ms`) and headless Chromium Playwright suite (`npm.cmd test` -> **`12/12 passed`** against live `:8000` and `:5173`).

---

## 9. Limitations & Open Blockers

1. **Level-3 Hardware Data (`BLOCKED`)**: No real 4H-SiC electrical/thermal/mechanical dataset exists in the repository; `real_data_validated` remains `False`.
2. **External CAD/EDA Binaries (`BLOCKED`)**: `klayout`, `gdstk`, `ezdxf`, `gmsh`, `OCP`, `meshio` are not installed in `.venv`; binary CAD/GDS imports remain disabled cleanly.
3. **Catalog Device Solver Scope**: `sic_planar_mosfet` has an active coupled 2D PDE adapter; the remaining 35 templates are inspectable/configurable only.
4. **Statistical Limitations**: `n_cal = 20` with condition-max conformal scores causes quantile saturation between `90%` and `95%` (`OVER_COVERING` ID at `0.9744`), and OOD shift at `1%` noise legitimately exhibits `UNDER_COVERING` (`0.8763`).

---

## 10. Verified Test & Execution Summary (Post-Final-Edit)

- **Playwright Live UI Verification (`aimed-frontend/tests/verify.mjs`)**: **`12/12 passed`** (`PASS 1`–`PASS 12` against live Uvicorn `127.0.0.1:8000` + Vite `127.0.0.1:5173`), React production build `npm.cmd run build` succeeded (`639ms`, 0 errors).
- **Python Test Suite (`69/69 passed`, `0 failed`, `0 skipped` across all 12 test modules)**:
  - Phase 3 & Hardening Run (`task-1471`, **`12/12 OK` in `1206.400s`**): `tests.test_hardening_and_verification` (`5`), `tests.test_phase3_research` (`5`), `tests.test_research_routes` (`2`).
  - Core, Library, Simulator & Legacy Suites (`task-1491`, **`57/57 OK` in `504.962s`**): `tests.test_aimed_library_backend` (`7`), `tests.test_aimed_models` (`4`), `tests.test_aimed_simulator` (`6`), `tests.test_aimed_stage1` (`5`), `tests.test_aimed_stage2` (`5`), `tests.test_aimed_stage3` (`5`), `tests.test_assistant_routes` (`3`), `tests.test_phase1` (`9`), `tests.test_phase2` (`13`).
