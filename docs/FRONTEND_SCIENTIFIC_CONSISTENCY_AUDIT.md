# Frontend Scientific Consistency Audit (`aimed-frontend/src/`)

**Audited Modules:** `Lab.tsx`, `Research.tsx`, `Studio.tsx`, `Device.tsx`, `RunComparison.tsx`, `contracts.ts`, `main.tsx`, `tests/verify.mjs`

## 1. Fixes Implemented

1. **Device-to-Solver Execution in Virtual Lab (`Lab.tsx`):**
   - Added **"Run SiC Design (Model A vs B)"** invoking `POST /api/v1/designs/{design_id}/simulate/run` with user-configured `cell_pitch_um`, `drift_thickness_um`, `gate_length_um`, `p_body_depth_um`, `drift_doping_cm3`, `model_type` (`FULL` vs `BASELINE` vs `NO_INTERACTION`), electrical/thermal/mechanical BCs, and `compare_with_baseline=True`.
   - `Field` now displays actual physical domain coordinates (`x_coords_um`, `y_coords_um` in `µm`), `design_id`, `design_version`, `experiment_id`, `solver_adapter_id`, and `region_map` channel/drift mesh cell counts.
   - Preserved `POST /api/v1/simulation/benchmark` (`"Run simulation"`) cleanly labeled as standalone fixed-domain synthetic solver execution.
2. **Design Studio Backend Readiness Sync (`Studio.tsx`):**
   - Preserved interactive undo/redo schematic drafting and added **"Validate in backend"** (`POST /api/v1/designs/from-template/...` + `POST /api/v1/designs/{id}/validate`), displaying all 10 independent readiness flags and blocking errors directly from backend SQLite state.
3. **Explicit Run Profile & Schedule Provenance (`Research.tsx`):**
   - `#/discovery` now separates `aimed_standard` (`9x9, 3 steps`) vs. `aimed_quick` (`7x7, 2 steps`) and allows choosing `hybrid`, `joint`, or `staged`, reporting `profile`, `grid`, `seed`, `train_nrmse`, and `validation_metric` (`test_nrmse`).
   - `#/comparison` and `#/reliability` explicitly display `SYNTHETIC ONLY · Level 3 real-device validation: not performed` and surface AIMED's structural rank (`2/3` vs `3/3`), `50/80/90/95%` empirical coverage table, active OED top recommendation, and the `UNDER-COVERING` honesty warning (`calibration_honesty_note`).
4. **Scientific Computation Separation:**
   - Zero PDE or symbolic regression computation is duplicated in TypeScript/JavaScript; all solver, geometry validation, material provenance, readiness, and assistant physics reasoning run strictly in Python.

## 2. Browser Verification (`aimed-frontend/tests/verify.mjs`)
- **11/11 Playwright live Chromium tests passing** against real `http://127.0.0.1:5173` + `http://127.0.0.1:8000` (zero mocked responses, zero console `pageerror`s) and `tsc && vite build` clean in `521ms`.
