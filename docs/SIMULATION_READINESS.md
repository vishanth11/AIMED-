# AIMED Multi-Stage Simulation Readiness & Solver Bridge

**Readiness Evaluator:** `backend/aimed_library/validators/readiness_validator.py` (`evaluate_design_readiness`)  
**Physics Checker:** `backend/aimed_library/services/physics_service.py` (`PhysicsService`)  
**Solver Bridge:** `backend/aimed_library/services/simulation_bridge.py` (`SimulationBridgeService`)

## 1. Ten Independent Readiness Booleans

AIMED never collapses design maturity into a single `ready=true/false` flag. `GET /api/v1/designs/{design_id}/readiness` and `POST /api/v1/designs/{design_id}/simulate/preflight` evaluate and return all 10 flags independently:

| Readiness Flag | Passing Condition |
|---|---|
| `catalog_template` | `source_type == "builtin_template"` (or clone lineage metadata) |
| `geometry_ready` | `validate_geometry(design)` reports 0 errors (`physical_scale_defined == True`, valid regions/shapes/anchors) |
| `materials_ready` | Every region has a valid `material_id` and semiconductor regions have unit/provenance-tagged `electron_mobility`, `thermal_conductivity`, `permittivity` |
| `physics_configured` | `physics_selection` non-empty and `PhysicsService.check_compatibility()` reports 0 dependency/dimension errors |
| `boundary_conditions_ready` | All terminals have `boundary_condition` defined; `mechanical_side_mode` defined if thermoelasticity is selected |
| `mesh_ready` | `mesh.status in ("generated", "verified")` and `nx >= 7`, `ny >= 7` |
| `solver_ready` | `SimulationBridgeService.preflight()` passes: `design_level != "chip"`, `architecture_template_id == "sic_planar_mosfet"`, and all 5 upstream flags above are True |
| `discovery_ready` | `solver_ready`, non-empty `couplings`, `solver.discovery_config.target_law`, and `sensors_configured` are all True |
| `numerically_verified` | `provenance.evidence_status in ("numerically_verified", "experimentally_validated")` and `capabilities.numerically_verified` |
| `experimentally_validated` | `provenance.evidence_status == "experimentally_validated"` and `capabilities.experimentally_validated` |

Every check also returns explicit `blocking_errors` and non-blocking `warnings`, and persists an audit record in `design_validation_records`.

## 2. Five-Tier Physics Status (`PhysicsService.check_compatibility`)

Each selected physics module is evaluated across five tiers:

1. `1_documented` — Exists in `physics_catalog.json` or known template physics list
2. `2_configured` — Selected on the user's `UserDeviceDesign`
3. `3_implemented` — Present in `IMPLEMENTED_AIMED_PHYSICS` (`poisson`, `electron_continuity`, `carrier_continuity`, `drift_diffusion`, `field_dependent_mobility`, `heat_transfer`, `joule_heating`, `thermoelasticity`, `thermoelasticity_optional`)
4. `4_numerically_verified` — Implemented AND backed by numerical verification evidence on the design
5. `5_experimentally_validated` — Implemented AND backed by experimental SiC dataset validation

## 3. Simulation Bridge (`SimulationBridgeService`)

Once `solver_ready` is True:

- `POST /api/v1/designs/{design_id}/simulate/run` builds an AIMED YAML-compatible config directly from `geometry.parameters` (`cell_pitch_um -> lx_um`, `drift_thickness_um -> ly_um`, `gate_length_um`, `drift_doping_cm3`), `MaterialService` property lookups at 300 K (`mu0_cm2_Vs`, `k0_W_mK`, `eps_r`), `mesh`, and `boundary_conditions`.
- Calls `aimed.models.run_simulation(model_type, [OperatingCondition(...)], cfg)` supporting `FULL` (Model A), `BASELINE` (Model B), `TEMPERATURE_ONLY`, `STRESS_ONLY`, `NO_INTERACTION`, `CONSTANT_PROPERTY`, etc.
- Optionally computes `compare_model_a_vs_b` discrepancy metrics between Model A and Model B when `compare_with_baseline: true`.
- Blocks chip floorplans (`design_level == "chip"`) and non-integrated templates (`architecture_template_id != "sic_planar_mosfet"`) from entering the 2D SiC MOSFET PDE solver.
