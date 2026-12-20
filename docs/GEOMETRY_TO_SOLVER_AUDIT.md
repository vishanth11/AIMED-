# Geometry-to-Solver Execution Path Audit

## 1. End-to-End Traceability (`React` -> `Backend` -> `SiCMOSFETSimulator`)

1. **React UI (`aimed-frontend/src/Lab.tsx`, `Studio.tsx`, `main.tsx`):**
   - Device designs cloned/edited via `/api/v1/designs/from-template/{template_id}`, `/api/v1/designs/{id}/geometry/repair-sic`, `/api/v1/designs/{id}/materials/assign`, and `PUT /api/v1/designs/{id}`.
   - `Lab.tsx` (`Run SiC Design (Model A vs B)`) submits `model_type`, `vds_V`, `vgs_V`, `tamb_K`, `top_traction_MPa`, `side_mode`, `compare_with_baseline=True` to `POST /api/v1/designs/{design_id}/simulate/run`.
   - Separate standalone benchmark button (`Run simulation`) calls `POST /api/v1/simulation/benchmark` explicitly labeled as non-design-bound `aimed.yaml` execution.
2. **Design & Readiness Gates (`backend/aimed_library/routes/design_routes.py`, `validators/geometry_validator.py`, `validators/readiness_validator.py`):**
   - `evaluate_design_readiness()` verifies 10 independent boolean states (`geometry_ready`, `materials_ready`, `physics_configured`, `boundary_conditions_ready`, `mesh_ready`, `solver_ready`, etc.) before `simulate_run` can invoke any adapter.
3. **Typed Configuration Builder (`backend/aimed_library/services/config_builder.py`):**
   - `build_simulation_config(design, experiment_config, solver_capabilities, material_service, physics_service)` translates a validated `UserDeviceDesign` into `SimulationConfigSpec` with canonical SHA-256 `config_hash` and `design_version`.
   - Rejects unscaled schematic designs (`physical_scale_defined=False`), chip floorplans, non-SiC templates, non-template custom regions outside `ALLOWED_SIC_SIMULATION_REGIONS`, and unsupported `polygon` shapes (**Approach B** honesty guard).
4. **Solver Adapter Registry (`backend/aimed_library/services/solver_registry.py`):**
   - `SiCPlanarMOSFETSolverAdapter.run()` executes `aimed.models.run_simulation` (`FULL` = Model A, `BASELINE` / `NO_INTERACTION` / etc. = Model B) and `compare_model_a_vs_b` on identical translated `aimed_cfg`.
5. **PyTorch Differentiable 2D PDE Solver (`src/aimed/simulator.py`):**
   - `SiCMOSFETSimulator.__init__` and `_effective_conductivity` consume:
     - `lx_um` (`cell_pitch_um`), `ly_um` (`drift_thickness_um`) -> aspect ratio `lx_nd = lx_um / ly_um` and thermal time constant `tau0_s`.
     - `channel_width_frac` (`gate_length_um / cell_pitch_um`), `channel_depth_frac` (`p_body_depth_um / drift_thickness_um`) -> spatial masks `source_mask_top`, `channel_region`, `drift_region`.
     - `drift_dop_cm3` (`drift_doping_cm3 / 1e16`) -> normalized drift conductivity scaling.
     - `mu0_cm2_Vs`, `k0_W_mK`, `eps_r` -> provenance-checked `MaterialService` lookups at `tamb_K`.
     - `mechanical_side_mode`, `top_traction_MPa`, `biot_heatsink`.

## 2. Geometry & Parameter Support Matrix

| User Parameter | Unit | Solver Consumption | Notes |
|---|---|---|---|
| `cell_pitch_um` | `µm` | `device.lx_um` -> domain width | Verified end-to-end (`20 µm` -> `32 µm` alters `x_coords_um` and `I_d`) |
| `drift_thickness_um` | `µm` | `device.ly_um` -> domain height & `tau0_s` | Verified end-to-end |
| `gate_length_um` | `µm` | `device.channel_width_frac` | Clamped `[0.15, 0.85]` |
| `p_body_depth_um` | `µm` | `device.channel_depth_frac` | Clamped `[0.05, 0.45]` |
| `drift_doping_cm3` | `cm^-3` | Normalized drift conductivity ratio `dop / 1e16` | Clamped `[0.1, 10.0]`; default `1e16` preserves exact `1.0` scale |
| `oxide_thickness_nm` | `nm` | Documented implicit gate threshold parameter | Recorded in `SimulationConfigSpec.unsupported_features_notes` (gate oxide not meshed independently) |
| Custom extra regions / polygons | `µm` | **Explicitly rejected (`422`)** | Fixed-topology 2D orthogonal grid refuses arbitrary custom shapes instead of silent fallback |

## 3. Coordinate-Registered Field Output

`POST /api/v1/designs/{design_id}/simulate/run` returns:
- `run_id`, `design_id`, `design_version`, `experiment_id`, `solver_adapter_id`, `config_hash`
- `x_coords_um` (`[nx]`), `y_coords_um` (`[ny]`), `time_nd` (`[steps]`), `region_map` (`ny x nx` with `0=n_drift, 1=channel`)
- `fields` (`[steps, 3, ny, nx]` for `current_density_jx`, `temperature_rise_theta`, `hydrostatic_stress_sigma_h`)
- Explicit `units` dictionary and `ExperimentRecord` persisted in SQLite `experiment_records`.
