# AIMED Phase 3 — Device Model & Geometry Validation Report (`DEVICE_MODEL_VALIDATION_REPORT.md`)

**Generated:** 2026-12-20
**Primary Evidence:** `results_phase3/reports/phase3_report.json` (`work_package_e_device`)
**Implementation:** `src/aimed/device_validation.py`, `backend/simulation_bridge.py`

---

## 1. End-to-End Parameter Sensitivity Audit (`evaluate_device_parameter_sensitivity`)

Measured normalized finite-difference sensitivities $\partial(\log Y) / \partial(\log X)$ around the nominal 4H-SiC planar MOSFET operating point (`current_id_nd = 0.6588`, `peak_theta_nd = 0.1768`, `max_abs_sigma_h_nd = 1.2849`):

| Device Parameter | Category | Nominal Value | `d(log Id)/d(log X)` | `d(log peak T)/d(log X)` | `d(log peak |σ_h|)/d(log X)` |
|---|---|---|---|---|---|
| `electron_mobility` | Material | `950.0 cm²/(V·s)` | `+0.8712` | `+0.5671` | `+0.5472` |
| `drift_doping_cm3` | Doping | `1.0e16 cm⁻³` | `+0.7508` | `+0.6158` | `+0.4807` |
| `cell_pitch_um` | Geometry | `20.0 μm` | **`+0.7169`** | `+0.0016` | **`+0.8789`** |
| `drift_thickness_um` | Geometry | `20.0 μm` | **`-0.7169`** | `-0.0013` | **`-0.8820`** |
| `biot_heatsink` | Thermal BC | `0.6` | `+0.0190` | `-0.0246` | `-0.1087` |
| `thermal_conductivity` | Material | `370.0 W/(m·K)` | `+0.0022` | `-0.1431` | `+0.0427` |
| `channel_width_frac` | Geometry | `0.45` | **`0.0`** | **`0.0`** | **`0.0`** |

### Honest Discretization Scope Finding (`channel_width_frac`)
On the fast `7x7` research grid, `±5%` perturbation of `channel_width_frac` (`0.45`) produces `0.0` change in `Id`, `peak_theta`, and `sigma_h` because the discrete channel mask did not cross a coarse grid node threshold (`dx = 20 / 6 = 3.333 μm`). By contrast, `cell_pitch_um` (`+0.7169`) and `drift_thickness_um` (`-0.7169`) scale exact physical aspect ratios continuously and match inverse $R_{\text{on}} \propto L / W$ scaling symmetry symmetrically.

---

## 2. Field-to-Geometry Coordinate Alignment (`verify_field_coordinate_alignment`)

Verified spatial coordinate registration of returned 2D PyTorch tensors onto micron chip coordinates:
- `valid = true`
- `field_shape = [2, 7, 7]` (`[time_steps, ny, nx]`)
- `x_range_um = [0.0, 20.0]`, `y_range_um = [0.0, 20.0]` (`axes_monotonic = true`)
- `channel_extent_um`: `max_x_um = 6.6667 <= expected_limit_um = 9.0`, `min_y_um = 20.0 >= expected_floor_um = 17.0` (`channel_bounds_ok = true`).

---

## 3. Scope Guardrails Preserved
- Only `sic_planar_mosfet` has a verified coupled 2D PDE solver adapter (`DeviceSolverAdapter` / `SolverAdapterRegistry`).
- All other `35` catalog architecture templates remain catalog/schema/editor-configurable templates and return explicit structured rejection (`safe_to_run = false`) rather than silently mapping onto the SiC MOSFET PDE grid.
- All geometric/doping sensitivities document local finite-difference perturbation around a reduced-order 2D solver and are explicitly labeled `local correlation != universal causality`.
