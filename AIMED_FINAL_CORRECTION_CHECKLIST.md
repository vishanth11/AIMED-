# AIMED Final Correction & Validation Checklist

Status tags used strictly: **DONE**, **PARTIAL**, **BLOCKED**, **NOT STARTED**, **NOT APPLICABLE**.

---

## SECTION A — GEOMETRY TO SOLVER
- [x] Geometry-to-solver execution path audited — **DONE** (`docs/GEOMETRY_TO_SOLVER_AUDIT.md`, `config_builder.py`, `solver_registry.py`, `simulation_bridge.py`).
- [x] Device design configuration builder implemented or corrected — **DONE** (`build_simulation_config` + `SimulationConfigSpec` in `backend/aimed_library/services/config_builder.py`, tested in `test_01_geometry_material_doping_reach_solver_and_model_ab_parity`).
- [x] Physical units handled explicitly — **DONE** (`cell_pitch_um`, `drift_thickness_um`, `gate_length_um`, `p_body_depth_um`, `oxide_thickness_nm`, `cm^-3`, `V`, `K`, `MPa`, `x_coords_um`, `y_coords_um`).
- [x] Material assignments consumed by solver — **DONE** (`mu0_cm2_Vs`, `k0_W_mK`, `eps_r` normalized inside `SiCMOSFETSimulator` and verified by changing mobility `950 -> 700` altering `I_d`).
- [x] Supported geometry parameters consumed by solver — **DONE** (`lx_um`, `ly_um`, `channel_width_frac`, `channel_depth_frac` verified by changing `20x20 um` to `32x25 um`).
- [x] Doping configuration mapped — **PARTIAL** (`drift_doping_cm3` maps to `drift_dop_cm3` and scales normalized `drift_region` conductivity; `p_body_doping_cm3` & `n_source_doping_cm3` recorded cleanly as metadata without doping-profile Poisson solver).
- [x] Boundary conditions mapped — **DONE** (`mechanical_side_mode`, `top_traction_MPa`, `biot_heatsink`, `vds_V`, `vgs_V`, `tamb_K`, terminal BCs).
- [x] Model A consumes valid device configuration — **DONE** (`test_01_geometry_material_doping_reach_solver_and_model_ab_parity`, `11/11` Playwright E2E `PASS 9`).
- [x] Model B consumes equivalent device configuration — **DONE** (`BASELINE` run in `test_01` + `compare_model_a_vs_b` fairness flag).
- [x] Unsupported geometry rejected — **DONE** (Arbitrary custom regions, polygon shapes, normalized scales, chip floorplans, non-SiC templates rejected HTTP `422` in `test_02_unsupported_arbitrary_geometry_and_non_sic_blocked`).
- [x] Changed geometry parameter regression test passed — **DONE** (`test_01_geometry_material_doping_reach_solver_and_model_ab_parity` -> OK).
- [x] Field coordinate registration verified — **DONE** (`x_coords_um`, `y_coords_um`, `region_map`, `fields` dimensions `[steps, 3, ny, nx]` verified in `test_01` and `Lab.tsx`).
- [x] Design ID/version recorded in simulation results — **DONE** (`design_id`, `design_version`, `run_id`, `experiment_id`, `config_hash` persisted in SQLite `experiment_records`).

## SECTION B — UNCERTAINTY
- [x] Existing UQ implementation audited — **DONE** (`src/aimed/uncertainty.py`, `docs/UNCERTAINTY_CALIBRATION_REPORT.md`).
- [x] Parameter versus prediction uncertainty separated — **DONE** (6-part `uncertainty_decomposition` + `split_conformal_prediction_calibration`).
- [x] Bootstrap ensemble checked — **DONE** (`run_bootstrap_ensemble` with `train_idx`-only isolation assertions).
- [x] PySR seed variability checked — **DONE** (Supported via `use_pysr_seeds=True` and preserved `results_final/` ensemble PySR forms; `test_03` & `test_uncertainty_bootstrap_multilevel_calibration` passed).
- [x] Calibration split implemented — **DONE** (`val_idx` isolated from `train_idx` and `test_idx` in `split_conformal_prediction_calibration`).
- [x] Independent test split preserved — **DONE** (`test_idx` disjoint assertions verified in `uncertainty.py` and `test_03`).
- [x] Calibration method selected and documented — **DONE** (Student-$t$ parameter intervals + normalized split-conformal prediction in `docs/UNCERTAINTY_CALIBRATION_REPORT.md`).
- [x] 50%, 80%, 90%, 95% coverage evaluated — **DONE** (12-trial benchmark in `task-1097`: Student-$t$ 90% = `100%`; split-conformal held-out `test_idx` = `52.8%` across 50/80/90/95% due to `n_cal=2` saturation and extrapolation shift).
- [x] Coverage uncertainty calculated — **DONE** (`wilson_confidence_interval` 95% CI, e.g., `[0.414, 0.639]`).
- [x] Interval width reported — **DONE** (`mean_width`, `median_width` reported in `uncertainty.py` and verified monotonic in `test_03`).
- [x] Under-coverage flag implemented — **DONE** (`classify_calibration_status` returned honest `UNDER_COVERING` on extrapolated observables).
- [x] Calibration status reported honestly — **DONE** (`Research.tsx` displays explicit under-coverage warning in `#/reliability` verified by `verify.mjs` `PASS 10`).

## SECTION C — REAL DEVICE VALIDATION
- [x] Existing CSV measurement protocol audited — **DONE** (`protocol/measurements_template.csv`, `docs/LEVEL3_REAL_DEVICE_VALIDATION.md`).
- [x] Real-data ingestion improved — **DONE** (`ingest_real_measurements` & `evaluate_real_device_models` in `src/aimed/validation.py`).
- [x] Units checked — **DONE** (`ALLOWED_MEASUREMENT_UNITS` verified in `test_04_level3_measurement_ingestion_and_quality_validation`).
- [x] Metadata checked — **DONE** (`device_metadata_complete` checks 6 required hardware metadata keys).
- [x] Measurement uncertainty supported — **DONE** (`sd > 0` enforced; non-positive `sd` logged in `rejected_rows`).
- [x] Provenance tracked — **DONE** (`dataset_provenance_verified` checks non-synthetic `device_id`, `source_ref`, `measurement_date`).
- [x] Data quality report implemented — **DONE** (tracks `n_accepted`, `n_rejected`, `missing_observations_count`, `rejected_rows`, timestamp monotonicity, duplicates).
- [x] Train/calibration/test separation supported — **DONE** (`split_leakage_detected` verified in `test_04`).
- [x] Independent evaluation workflow implemented — **PARTIAL** (`evaluate_real_device_models` gate implemented; end-to-end execution on real hardware is **BLOCKED** by missing lab SiC MOSFET CSV measurements).
- [x] Experimental validation status remains false until evidence exists — **DONE** (`real_data_validated = False` verified across `validation.py`, `research_routes.py`, `test_04`, `test_05`, and UI).

## SECTION D — CAD/EDA IMPORT
- [x] Import dependency audit completed — **DONE** (`docs/CAD_EDA_IMPORT_STATUS.md`, `.venv` audit output).
- [x] GDSII, OASIS, DXF, STEP, IGES support verified or blocked — **BLOCKED** (by absent external packages `klayout`, `gdstk`, `ezdxf`, `gmsh`, `OCP`; honest `adapter_unavailable` verified and tested in `test_06_imports_security_and_adapters`).
- [x] Gmsh mesh support verified — **DONE** (ASCII `.msh` v2/v4 node/element parsing tested in `test_06`; binary `.msh` honestly reports `adapter_unavailable`).
- [x] Each adapter has tests — **DONE** (`test_06_imports_security_and_adapters` + `test_05_import_mapping_and_research_registry` cover SVG XSS, raster/PDF, ASCII `.msh`, GDS `adapter_unavailable`, mapping).
- [x] Invalid file handling & security tested — **DONE** (`../../etc/passwd.svg` `400`, `.exe` `400`, malformed `.msh` `400`, oversized upload `400`, negative `unit_scale` `400`).
- [x] Unsupported format status accurate — **DONE** (`adapter_unavailable` blocks `/finalize` HTTP `422`).

## SECTION E — DEVICE ARCHITECTURE CAPABILITIES
- [x] All 36 device catalog entries preserved — **DONE** (`validate_catalog.py`: `36 templates, 11 materials`, `test_01`).
- [x] Capability metadata independently tracked — **DONE** (`compute_device_capabilities` 11 independent booleans exposed at `/api/v1/library/devices/{id}/capabilities` and verified in `test_02`).
- [x] SiC MOSFET solver capability verified — **DONE** (`solver_adapter_implemented = True`, end-to-end tests passing).
- [x] Other unsupported solvers correctly flagged — **DONE** (35 remaining architectures flagged `solver_adapter_implemented = False` with domain notes, verified on `finfet` & `stt_mram_mtj`).
- [x] Solver adapter interface implemented or audited — **DONE** (`DeviceSolverAdapter`, `SiCPlanarMOSFETSolverAdapter`, `UnsupportedDeviceSolverAdapter`, `SolverAdapterRegistry`).
- [x] Device solver roadmap documented — **DONE** (`docs/MULTI_DEVICE_SOLVER_ROADMAP.md`).

## SECTION F — FRONTEND INTEGRATION
- [x] Correct backend verified — **DONE** (`uvicorn backend.app:app` at `127.0.0.1:8000`, `API connected` verified).
- [x] Device geometry is backend-driven — **PARTIAL** (`#/lab` parametric SiC Design runner sends geometry/doping to `POST /designs/{id}/simulate/run` & `#/studio` syncs readiness; 3D isometric `Device.tsx` schematic viewer remains template/JSON schematic until 3D mesh geometry exists).
- [x] Material assignments are backend-driven — **PARTIAL** (`#/lab` SiC runner assigns `sic_4h`, `sio2`, `al_metal` via `/materials/assign` and `#/materials` lists backend catalog; full interactive region-by-region material property form in Studio UI not yet expanded).
- [x] Virtual Lab uses supported solver configuration — **DONE** (`Lab.tsx` `Run SiC Design (Model A vs B)` verified in `verify.mjs` `PASS 9`).
- [x] Field data mapped to geometry — **DONE** (`x_coords_um`, `y_coords_um`, `region_map` rendered in `Field`, verified in `PASS 9`).
- [x] Equation values use actual result provenance — **DONE** (`Research.tsx` displays `run_id`, `profile`, `grid`, `seed`, `schedule`, `source_file`, verified in `PASS 10`).
- [x] Reliability metrics use actual backend outputs — **DONE** (`Research.tsx` displays `aimed_reliability` rank, 50/80/90/95% table, OED, and honesty warning, verified in `PASS 10`).
- [x] Synthetic and experimental results separated — **DONE** (`SYNTHETIC ONLY · Level 3 real-device validation: not performed` enforced).
- [x] Experiment persistence verified — **DONE** (Backend SQLite `experiment_records` via `/designs/{id}/experiments` verified in `test_01`; browser local IndexedDB replay verified in `verify.mjs` `PASS 5`).
- [x] Error states & existing functionality preserved — **DONE** (`11/11` Playwright tests pass with zero console errors).

## SECTION G — SCIENTIFIC CONSISTENCY
- [x] Standard & Quick reports audited and preserved — **DONE** (`docs/SCIENTIFIC_RESULTS_AUDIT.md`; `results_final/` and `results_quick_run/` preserved untouched).
- [x] Equations & metrics traceable to run IDs — **DONE** (`BENCHMARK_REPORT_INDEX` + `/api/v1/research/runs` verified in `test_05`).
- [x] Validation claims accurate, zero ground-truth leakage, zero fabricated material/experimental values — **DONE** (Verified across code & tests).
- [x] No incorrect calibration claims & Model A/B fairness preserved — **DONE** (`fair_comparison_verified = True`, honest `UNDER_COVERING` status).

## SECTION H — TESTS AND DEPLOYMENT
- [x] Existing 54-test suite rerun + new tests passed — **DONE** (**64/64** Python tests passed: `37` in `task-1152` + `27` in `task-1180`, exit `0`).
- [x] Geometry-to-solver, UQ, Measurement ingestion, Import, and Research Registry tests passed — **DONE** (`test_hardening_and_verification.py`: `5/5` passed).
- [x] Frontend browser tests & production build passed — **DONE** (`npm.cmd run build` clean in `521ms`; `npm.cmd test`: `11/11 passed`).
- [x] Verification profiles executed: **Profile A (FAST) & Profile B (INTEGRATION) COMPLETE**; **Profile C (SCIENTIFIC)** covered via 64/64 unit/integration suite + 12-trial UQ benchmark (`task-1097`) + preserved `quick` (`842.7s`) and `standard` (`2581.8s`) pipeline runs (pipeline artifacts predated the latest backend/UI edits while physics/UQ/validation tests ran post-edit).
- [x] Backend (`127.0.0.1:8000`), React frontend (`127.0.0.1:5173`), and Streamlit (`127.0.0.1:8501`) startup verified — **DONE** (all 3 live processes verified running).
