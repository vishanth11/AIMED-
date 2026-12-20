# AIMED — Final Scientific Correction, Integration Hardening & Validation Report

**Date:** 20 December 2026  
**Scope:** Scientific audit, end-to-end device-to-solver integration, uncertainty calibration, Level-3 ingestion hardening, CAD import audit, 11-layer device capabilities, experiment reproducibility, and full test/browser verification across `src/aimed/`, `backend/`, and `aimed-frontend/`.

---

## Summary Comparison Table

| Correction | Before | After | Status | Verification Evidence |
|---|---|---|---|---|
| **1. Geometry -> Solver** | `Lab.tsx` ran standalone `/api/v1/simulation/benchmark` only; `drift_dop_cm3`/`mu0`/`k0` ignored or unrecorded; custom shapes not blocked cleanly | Typed `build_simulation_config` + `SimulationConfigSpec` + normalized `drift_dop_cm3`/`mu0`/`k0` in `SiCMOSFETSimulator`; full coordinate/region fields + arbitrary geometry `422` rejection; React `Run SiC Design (Model A vs B)` | **DONE** | `test_01`, `test_02` in `test_hardening_and_verification.py`; Playwright `PASS 9` |
| **2. UQ Calibration** | Historical `standard` 90% quantile coverage `50%–58.3%`; mixed interval types; no split conformal or acceptance rule | 6 separated UQ sources; Student-$t$ intervals (`100%` on 12 quick trials); split-conformal on disjoint `val_idx` -> `test_idx`; Wilson 95% CIs + acceptance rule (`UNDER_COVERING` on extrapolation `52.8%`) | **PARTIAL / HONEST** | `test_03`, `task-1097` (12-trial JSON), `docs/UNCERTAINTY_CALIBRATION_REPORT.md` |
| **3. Level-3 Real Data** | Basic CSV column check (`real_data_validated=False`) | Unit checks, physical range bounds, duplicates, monotonic timestamps, missing-vs-zero tracking, rejected-row log, split leakage checks, 8 status flags | **DONE (Ingestion) / BLOCKED (Hardware Data)** | `test_04`, `docs/LEVEL3_REAL_DEVICE_VALIDATION.md`; `real_data_validated` stays `False` |
| **4. CAD / EDA Import** | SVG/Raster/ASCII `.msh` active; CAD/GDS `adapter_unavailable`; `/mapping` route missing | Audited `.venv` CAD compatibility; wired `PUT /api/v1/imports/{job_id}/mapping` with validation & persistence; security tests intact | **DONE (Audit & Mapping) / BLOCKED (CAD Binaries)** | `test_05`, `test_06_imports_security_and_adapters`, `docs/CAD_EDA_IMPORT_STATUS.md` |
| **5. Multi-Device Capabilities** | Flat readiness checks; implicit solver scope | Formal `DeviceSolverAdapter` ABC + `SolverAdapterRegistry` + 11 independent capabilities at `/api/v1/library/devices/{id}/capabilities` | **DONE** | `test_02`, `docs/MULTI_DEVICE_SOLVER_ROADMAP.md` |
| **6. Frontend Consistency** | `Research.tsx` hardcoded `stage1_hybrid`; `Studio.tsx` local-only; `Lab.tsx` lacks physical um coordinates | `Research.tsx` adds run/schedule selectors & AIMED reliability table + honesty warning; `Lab.tsx` plots micron domains & `region_map`; `Studio.tsx` syncs readiness | **DONE** | `npm.cmd run build` (`521ms`), Playwright `verify.mjs` (`11/11 passed`) |
| **7. Experiment Reproducibility** | No persistent simulation run-config ledger in SQLite | Migration `002_experiment_records`, canonical SHA-256 `config_hash`, `/designs/{id}/experiments` & `/experiments/{eid}` routes | **DONE** | `test_01` in `test_hardening_and_verification.py` |
| **8. Scientific Report Audit** | Implicit file reads risking `quick` vs `standard` / `joint` vs `hybrid` confusion | `BENCHMARK_REPORT_INDEX` + `GET /api/v1/research/runs`; historical `results_final/` and `results_quick_run/` preserved untouched | **DONE** | `test_05`, `docs/SCIENTIFIC_RESULTS_AUDIT.md` |

---

## Detailed Engineering Notes (Sections 1–14)

### 1–4. Issues, Root Causes, Code & Scientific Changes
- **Geometry & Material Propagation:** `src/aimed/simulator.py` previously hard-set `n_field = ones` outside the channel and used implicit unit scaling for `mu0_cm2_Vs` and `k0_W_mK` inside `_effective_conductivity` and `one_step`. Normalizing relative to `4H-SiC` reference defaults (`drift_dop_cm3 / 1e16`, `mu0 / 950`, `k0 / 370`) preserves `1.0` bit-for-bit on existing benchmarks while ensuring user edits genuinely modify PDE solutions.
- **Typed Config Builder & Adapter Registry:** Added [config_builder.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/backend/aimed_library/services/config_builder.py) (`build_simulation_config`, `SimulationConfigSpec`) and [solver_registry.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/backend/aimed_library/services/solver_registry.py) (`DeviceSolverAdapter`, `SiCPlanarMOSFETSolverAdapter`, `SolverAdapterRegistry`, `compute_device_capabilities`), rejecting custom extra regions or polygons (`422`) rather than silently ignoring unsupported edits.
- **Uncertainty Calibration:** Upgraded [uncertainty.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/src/aimed/uncertainty.py) with Student-$t$ intervals, `split_conformal_prediction_calibration`, `wilson_confidence_interval`, and `classify_calibration_status`. On 12 `quick` trials (`task-1097`), parameter coverage reached `100%` (Student-$t$) while split conformal on non-exchangeable extrapolated `test_idx` (`n_cal=2`) measured `52.8%` (`CI=[41.4%, 63.9%]`) and returned an honest `UNDER_COVERING` flag.
- **Level-3 Ingestion:** Hardened [validation.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/src/aimed/validation.py) with unit checks, physical range limits, duplicate & monotonic timestamp checks, missing-vs-zero accounting, rejected-row audit log, split isolation assertions, and 8 status booleans while preserving `real_data_validated=False`.

### 5–6. API & Database Additions
- **SQLite Migration `002_experiment_records`:** Added `experiment_records` table storing canonical JSON configs, `config_hash`, `design_version`, `solver_adapter_id`, and result summaries.
- **New / Updated Endpoints:**
  - `GET /api/v1/library/devices/{device_id}/capabilities` (11-layer capability breakdown)
  - `GET /api/v1/designs/{design_id}/experiments` & `GET /api/v1/experiments/{experiment_id}`
  - `PUT /api/v1/imports/{job_id}/mapping`
  - `GET /api/v1/research/runs` and run/schedule-aware `/api/v1/research/discovery/{benchmark}` & `/evidence`
  - Updated `POST /api/v1/designs/{design_id}/simulate/run` returning `x_coords_um`, `y_coords_um`, `region_map`, `fields`, `units`, `design_version`, `experiment_id`, and `model_a_vs_b_discrepancy`.

### 7–11. Tests Executed & Verified Outcomes (Post-Edit)
- **Profile A — FAST & Unit/Integration Suite (`64/64` Python tests passing):**
  - `tests.test_hardening_and_verification` (`5`), `tests.test_aimed_library_backend` (`7`), `tests.test_research_routes` (`2`), `tests.test_assistant_routes` (`3`), `tests.test_aimed_models` (`4`), `tests.test_aimed_simulator` (`6`), `tests.test_aimed_stage1` (`5`), `tests.test_aimed_stage3` (`5`) -> **37/37 passed (`230.720s`)**.
  - `tests.test_aimed_stage2` (`5`), `tests.test_phase1` (`9`), `tests.test_phase2` (`13`) -> **27/27 passed (`301.809s`)**.
- **Profile B — Frontend Build & Live Browser Verification:**
  - `npm.cmd run build` (`tsc && vite build`): **0 errors (`521ms`)**.
  - `npm.cmd test` (`node tests/verify.mjs` against live `127.0.0.1:5173` + `127.0.0.1:8000`): **11/11 passed** (zero mocks, zero console `pageerror`s).
- **Profile C — Scientific Verification:**
  - Executed 12-trial calibration benchmark (`task-1097`, `16m52s`); historical full `quick` (`842.7s`, `results_quick_run/`) and `standard` (`2581.8s`, `results_final/`) pipeline outputs audited and preserved.

### 12–13. Remaining Limitations & External Dependencies
1. **No real SiC MOSFET hardware measurements:** `real_data_validated` remains `False` until laboratory IV / thermal / mechanical CSV measurements are provided.
2. **External CAD/EDA parsers not installed:** `klayout`, `gdstk`, `ezdxf`, `gmsh`, `OCP`, `meshio` are absent in `.venv`; binary CAD/GDS uploads report `adapter_unavailable`.
3. **Conformal extrapolation & calibration sample size:** Existing 2-point `val_idx` (`10` non-test conditions) limits conformal quantile granularity and exhibits `UNDER_COVERING` (`52.8%`) under high-voltage/high-temperature distribution shift.
4. **Device Scope:** 35 non-`sic_planar_mosfet` templates remain documented architectural/editor templates (`solver_adapter_implemented = False`).

### 14. Exact Startup Commands
```powershell
.\.venv\Scripts\Activate.ps1
.\start-aimed.ps1 -NoBrowser
# Or individually bound strictly to 127.0.0.1:
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m streamlit run app.py --server.headless true --server.address 127.0.0.1 --server.port 8501
Set-Location aimed-frontend; npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```
