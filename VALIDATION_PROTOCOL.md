# VALIDATION PROTOCOL — Three-Level Validation & Generalization

## 1. Three-Level Validation (`src/aimed/validation.py`, `results_final/validation/validation_results.json`)
- **Level 1 (Digital Twin — Regime Split)**:
  - AI-discovered (`joint`): **`0.61%`** unseen test NRMSE (`16V` / `370K`).
  - Model B (`BASELINE`): **`31.44%`** unseen test NRMSE.
- **Level 2 (Independent 3-Physics NumPy/SciPy Solver — `IndependentSiCSolver`)**:
  - Uses harmonic-mean face conductivities for electrical & thermal FVM (`spsolve`) and an independent SciPy sparse 2D plane-strain Navier-Cauchy elasticity solver.
  - **`9x9` mesh**: AI vs. Model A = **`0.55%`** NRMSE (Model B = `31.88%`).
  - **`11x11` mesh**: AI vs. Model A = **`0.56%`** NRMSE (Model B = `30.50%`).
- **Level 3 (Real Semiconductor Measurements — `ingest_real_measurements`)**:
  - Validates required CSV schema (`device_id, condition_id, split, time_s, bias_V, ambient_K, channel, value, unit, sd`) against `protocol/measurements_template.csv` (4 synthetic `demo01` rows).
  - **`real_data_validated: False`** — no real SiC MOSFET hardware measurements are included in the repository.

## 2. Generalization & Scaling (`results_final/generalization/generalization_scaling.json`)

| Regime / Transfer Test | Model B NRMSE | AI-Discovered NRMSE | Notes |
| --- | ---: | ---: | --- |
| Interpolation (`val_idx`) | — | **0.27%** | In-distribution regime |
| Unseen high regime (`test_idx`) | 31.44% | **0.61%** | $V_{\text{ds}} \ge 16\,\text{V}$ or $T_{\text{amb}} \ge 370\,\text{K}$ |
| Extrapolation: High $V_{\text{ds}}$ (`18 V`) | 24.59% | **0.43%** | Out-of-range voltage |
| Extrapolation: High $T_{\text{amb}}$ (`400 K`) | 64.21% | **1.12%** | Out-of-range ambient T |
| Extrapolation: Combined (`18V, 390K, clamped+45MPa`) | 232.12% | **3.84%** | Extreme OOD combined stress + thermal |
| Geometry & BC transfer (`lx=26um, w_ch=0.35, Biot=0.35`) | 38.88% | **0.52%** | Changed geometry & heatsink BC |
| Sensor layout transfer (`top_only`) | — | **0.61%** | Unseen test split under top-only sensors |
| Mesh refinement (`13x13`) | 27.90% | **0.57%** | Finer grid transfer |
| Independent SciPy solver transfer | — | **0.63%** | Cross-solver transfer |
| Coarse-to-fine warm-start (`7x7 -> 11x11`) | — | **1.05%** | Fast screening transfer |
| `float32` vs. `float64` relative diff | — | **1.13e-6** | Numerical precision consistency |
