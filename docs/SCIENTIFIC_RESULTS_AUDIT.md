# Scientific Results Consistency & Benchmark Registry Audit

## 1. Audited Benchmark Reports & Registry Separation

Previously, frontend routes implicitly selected a single JSON file and defaulted AIMED equation lookup to `stage1_hybrid`, creating risk of mixing `quick` (`7x7`) and `standard` (`9x9`) metrics. `backend/research_routes.py` now maintains an explicit `BENCHMARK_REPORT_INDEX` exposed at `GET /api/v1/research/runs`:

| `run_id` | Source File | Profile | Grid / Steps | Seed | Runtime | Best Schedule | Preserved Untouched |
|---|---|---|---|---:|---:|---|---|
| `aimed_standard` | `results_final/reports/final_report.json` | `standard` | `9x9` / `3` | `42` | `2581.8s` | `joint` | Yes |
| `aimed_quick` | `results_quick_run/reports/final_report.json` | `quick` | `7x7` / `2` | `42` | `842.7s` | `joint` | Yes |
| `phase1` | `data/phase1_reference_report.json` | Legacy Phase 1 | `5x5` / `7x7` | — | — | — | Yes |
| `phase2` | `results/report.json` | Legacy Phase 2 | `5x5` / `7x7` | — | — | — | Yes |

## 2. Exact Side-by-Side Comparison (`standard` vs. `quick`)

All values below are reconstructed directly from `results_final/reports/final_report.json` and `results_quick_run/reports/final_report.json`:

| Metric | `aimed_standard` (`9x9`, `3` steps) | `aimed_quick` (`7x7`, `2` steps) |
|---|---:|---:|
| **`joint` unseen test NRMSE** | `0.427%` (`0.00427`) | `1.504%` (`0.01504`) |
| **`hybrid` unseen test NRMSE** | `1.840%` (`0.01840`) | `3.417%` (`0.03417`) |
| **`staged` unseen test NRMSE** | `14.430%` (`0.14430`) | `13.223%` (`0.13223`) |
| **Level-1 digital twin unseen NRMSE** | `0.615%` (`0.00615`) | `1.434%` (`0.01434`) |
| **Level-2 `IndependentSiCSolver` NRMSE** | `0.550%` (`0.00550`) | `2.097%` (`0.02097`) |
| **Level-3 `real_data_validated`** | `False` | `False` |
| **UQ Trials x Ensemble Members** | `12` x `5` | `4` x `3` |
| **90% Quantile Empirical Coverage (`a1 / a2 / a3`)** | `58.3% / 50.0% / 58.3%` | `50.0% / 50.0% / 50.0%` |
| **90% Gaussian Empirical Coverage (`a1 / a2 / a3`)** | `75.0% / 83.3% / 66.7%` | `75.0% / 100.0% / 100.0%` |

## 3. Root Causes of Apparent Metric Differences Resolved
1. **`joint` vs. `hybrid` Reporting:** `stage1_hybrid` (`1.84%`) was shown on `#/discovery` while `AIMED_FINAL_COMPLETION_REPORT.md` highlighted `best_schedule = joint` (`0.43%`). Both schedules are now selectable and labeled explicitly via `?schedule=joint|hybrid|staged` and `?run_id=aimed_standard|aimed_quick`.
2. **Grid Resolution Sensitivity:** Moving from `7x7` (`quick`) to `9x9` (`standard`) improves Level-2 independent solver agreement (`2.10%` -> `0.55%`) and `joint` NRMSE (`1.50%` -> `0.43%`). Never compare `quick` and `standard` metrics without explicit profile tags.
3. **Synthetic vs. Hardware Separation:** All saved pipeline reports remain strictly synthetic (`synthetic: True`, `real_data_validated: False`).
