# AIMED Phase 5 Final Research Report — Controlled Mechanical Coupling Discovery & Full Electro-Thermo-Mechanical Validation Readiness

## 1. Executive Summary

Phase 5 investigated the central remaining research question for AIMED:

> **Can AIMED independently identify a stress-dependent semiconductor transport relationship in a 4H-SiC MOSFET when temperature and mechanical stress are independently controlled, measured, and reconstructed with propagated uncertainty?**

Phase 5 delivered:
1. A primary literature synthesis and controlled `E0–E5` experimental protocol isolating mechanical stress from thermal drift and mounting/contact nuisances ([MECHANICAL_COUPLING_LITERATURE_REVIEW.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/MECHANICAL_COUPLING_LITERATURE_REVIEW.md), [PHASE5_CONTROLLED_COUPLING_EXPERIMENT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/protocol/PHASE5_CONTROLLED_COUPLING_EXPERIMENT.md)).
2. An anisotropic 4H-SiC constitutive elasticity and inverse surface-strain stress reconstruction engine with Monte Carlo uncertainty propagation ([mechanical_reconstruction.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/src/aimed/mechanical_reconstruction.py)).
3. A synchronized, coordinate-registered, hash-tracked multi-physics campaign ingestion schema distinguishing absent measurements (`None`) from zero readings ([campaign_schema.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/src/aimed/campaign_schema.py)).
4. A three-tier held-out thermal hierarchy diagnosis (`M1` / `M2` / `M3`) on real `zenodo_20395811` SiC module transients ([thermal_hierarchy.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/src/aimed/thermal_hierarchy.py)).
5. Fisher identifiability diagnostics, Errors-in-Variables sparse coupling discovery (`H0/H1/H2/H_contact`), and human-gated safety-bounded mechanical Optimal Experimental Design ([stress_identifiability.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/src/aimed/stress_identifiability.py), [phase5_pipeline.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/src/aimed/phase5_pipeline.py)).
6. Full backend SQLite migration + REST persistence ([migrations.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/backend/db/migrations.py), [campaign_routes.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/backend/campaign_routes.py), [app.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/backend/app.py)) and React UI route `#/mechanical-lab` ([MechanicalLab.tsx](file:///e:/PROJECTS/semiconductor_coupling_phase2/aimed-frontend/src/MechanicalLab.tsx)).

All generated Phase 5 artifacts reside cleanly under `results_phase5/` without modifying historical Phases 1–4 outputs (`results_final/`, `results_quick_run/`, `results_phase3/`, `results_phase4/`).

---

## 2. Granular Validation Status (Verified from `results_phase5/reports/phase5_report.json`)

| Validation Layer / Flag | Status | Verified Result |
|---|---|---|
| `electrical_real_data_validated` | `true` | Static electrical conductance vs temperature validated on `zenodo_7238382` |
| `thermal_real_data_validated` | `false` | `THERMAL_PARTIAL`: `M1_Lumped_1RC_Joule` selected by BIC (`496.91`), `heldout_rmse_K = 3.6207 K` |
| `mechanical_real_data_validated` | `false` | `MECHANICAL_DATA_UNAVAILABLE`: no public SiC MOSFET dataset includes measured strain/displacement under independent mechanical loading |
| `coupled_real_data_validated` | `false` | `BLOCKED_MISSING_LAB_CAMPAIGN`: requires synchronized `E0–E5` hardware measurements |
| `real_data_validated` | `false` | Full electro-thermo-mechanical experimental validation remains open pending hardware execution |

---

## 3. Key Quantitative Findings

### 3.1 Anisotropic 4H-SiC Stress Reconstruction & Inverse Surface-Strain Assimilation (`dT = 75 K`, `4PB = 40 MPa`)

Using Kamitani et al. (1997) elastic stiffness constants (DOI `10.1063/1.366100`: $C_{11}=501\pm 4$, $C_{12}=111\pm 5$, $C_{13}=52\pm 9$, $C_{33}=553\pm 4$, $C_{44}=163\pm 4\text{ GPa}$):

- **4H-SiC `c_axis_4deg_offcut` (`plane_strain`)**: channel $\sigma_h = 17.8348 \pm 3.6950\text{ MPa}$, 90% MC CI `[13.5986, 24.8609] MPa`, equilibrium residual `1.9522 MPa/um`.
- **`isotropic_approx` (`plane_strain`, `410 GPa`)**: channel $\sigma_h = 16.2248 \pm 4.9519\text{ MPa}$, 90% MC CI `[11.0385, 24.4161] MPa`.
- **4H-SiC `c_axis_4deg_offcut` (`plane_stress`)**: channel $\sigma_h = 12.1019 \pm 4.8181\text{ MPa}$, 90% MC CI `[5.9990, 18.6235] MPa`.
- **Epistemic modeling delta (`plane_strain` vs `plane_stress` RMSE)**: `12.2580 MPa` for anisotropic `c_axis_4deg_offcut` (`7.5081 MPa` for isotropic).
- **Inverse surface-strain assimilation**: given `target_surface_strain_xx = 0.00046941228408823937`, Gauss-Newton assimilation recovers `inferred_bending_MPa = 40.0`, `recovered_channel_sigma_h_MPa = 17.8348`, and `surface_strain_residual = 0.0`.

### 3.2 Synchronized Schema Check (`zenodo_7238382`)

Auditing `zenodo_7238382` through `synchronize_and_register_observations` yields:
- `n_observations = 59` (`data_sha256 = d7eed21fd3d533d9997e2290b15fdce395ec52ca15528216409496ae72271ab9`).
- `missing_counts`: `electrical_id = 0`, `thermal_tdie = 0`, `mechanical_strain = 59`, `displacement = 59`.
- `CoordinateRegistration`: `device_domain_um = [20.0, 20.0]`, `dic_scale_um_per_px = 0.2`, `invertible = true`.

### 3.3 Real Data vs Passive Self-Heating vs Controlled `E0–E3` Identifiability & EIV Discovery

1. **Real `zenodo_7238382` data**: zero independent stress excitation ($\text{std}(s) \le 10^{-4}$), `rank = 2` -> `INSUFFICIENT_INFORMATION` / `STRESS_COUPLING_NOT_IDENTIFIABLE_FROM_AVAILABLE_DATA`. Only `H0_temp_only` (`a0 = 1.0290`, `a1 = -0.8146`, `RMSE = 0.00959`) is supported.
2. **Passive confounded synthetic self-heating**: $\text{corr}(\theta, s) = 0.9933$, Fisher $\kappa(F) = 32990.12$, Cramér-Rao `rel_se(a3) = 375.35` -> `NON_IDENTIFIABLE`; `H0_temp_only` wins by BIC (`-164.77` vs `H2_interaction = -159.15`).
3. **Controlled factorial `E0–E3` synthetic verification**: $\text{corr}(\theta, s)$ drops to `0.1703`, Fisher $\kappa(F) = 9250.72$, `H2_interaction` wins by BIC (`-189.02`, `RMSE = 0.00380` vs `H0_temp_only = 0.03682` and `H_contact_nuisance = 0.03571`). Propagated EIV + STLSQ (`n_mc = 25`, `stlsq_thresh = 0.08`) yields:
   - Mean expression: `-0.2233*s*theta + 0.3318*s - 0.036*theta**2 - 0.4293*theta + 0.9994`
   - Term inclusion frequencies: `1: 1.00`, `theta: 1.00`, `s: 1.00`, `theta*s: 1.00`, `theta^2: 0.88`
   - Form frequencies: `1 + theta + s + theta*s + theta^2` (`22/25`), `1 + theta + s + theta*s` (`3/25`)
   - Profile 95% CIs confirm `a1` (`[-0.5226, -0.3726]`) and `a2` (`[0.2823, 0.5073]`) strictly identifiable (`stress_identifiable = true`), while `a3` (`[-1.1066, 0.2376]`) remains `PARTIALLY_IDENTIFIABLE` (`interaction_identifiable = false`) under MC stress uncertainty (`SD = 3.695 MPa`).

### 3.4 Thermal Model Hierarchy (`zenodo_20395811` Temporal Split: `311` Train / `124` Cal / `187` Test)

| Model | Params | Held-out RMSE (K) | Held-out NRMSE | Tail Bias (K) | Lag-1 Autocorr | 90% Conf. Cov. (Wilson 95% CI) | Held-out BIC |
|---|---:|---:|---:|---:|---:|---|---:|
| `M1_Lumped_1RC_Joule` | 3 | 3.6207 | 0.2382 | +1.6713 | 0.9518 | `0.8503` (`[0.7921, 0.8943]`) | **496.91** |
| `M2_Lumped_1RC_Joule_Switching` | 4 | 3.6205 | 0.2382 | +1.6707 | 0.9518 | `0.8503` (`[0.7921, 0.8943]`) | 502.12 |
| `M3_TwoNode_Foster_PackageNetwork` | 6 | 3.7040 | 0.2437 | +1.7813 | 0.9530 | `0.8289` (`[0.7684, 0.8761]`) | 521.11 |

Adding `M2` switching proxy or `M3` two-node package RC fails to reduce `lag1_autocorr ~ 0.952`, confirming that external coolant/thermocouple boundary drift—not missing intra-module RC poles—limits thermal accuracy on package data.

### 3.5 Safety-Bounded Mechanical OED Ranking (`requires_researcher_approval = true`)

1. `E3_factorial_highT_4pb` (`375 K`, `+40 MPa`): `feasible = true`, predicted D-opt gain `+13.1675`, model discrimination `0.60`.
2. `E2_isothermal_4pb_load` (`300 K`, `+/-40 MPa`): `feasible = true`, predicted D-opt gain `+13.1069`, model discrimination `0.40`.
3. `E5_clamped_torque_nuisance` (`330 K`, `+25 MPa`): `feasible = true`, predicted D-opt gain `+12.1768`, model discrimination `0.30`.
4. `E1_thermal_chuck_unloaded` (`300–375 K`, `0 MPa`): `feasible = true`, predicted D-opt gain `+0.0168`, model discrimination `0.00`.
5. `E_unsafe_overstress_check` (`450 K`, `+95 MPa`): `feasible = false` (`INFEASIBLE_EXCEEDS_SAFETY_LIMIT`, gains `null`).

---

## 4. Verification Summary (All Executed After Final Code Edit)

1. **Python Full Test Suite**:
   - Command: `.venv\Scripts\python.exe -m unittest discover -s tests -v`
   - Outcome: **`Ran 77 tests in 2082.931s -> OK`** (`77/77` passed, `0` failed, `0` errors, `0` skipped), including all 4 tests in [test_phase5_mechanical.py](file:///e:/PROJECTS/semiconductor_coupling_phase2/tests/test_phase5_mechanical.py).
2. **Frontend Typecheck & Production Build**:
   - Command: `npm.cmd run build` (`tsc && vite build` in `aimed-frontend/`)
   - Outcome: **`✓ built in 609ms`**, exit `0`.
3. **End-to-End Browser Verification**:
   - Command: `npm.cmd test` (`node tests/verify.mjs` against live Uvicorn `:8000` and Vite `:5173`)
   - Outcome: **`14 passed`** (`PASS 1..PASS 14`, including Check 14 for `#/mechanical-lab`), exit `0`.
4. **Phase 5 Visualization Outputs**:
   - [phase5_stress_reconstruction_uq.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase5/plots/phase5_stress_reconstruction_uq.png)
   - [phase5_thermal_hierarchy_comparison.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase5/plots/phase5_thermal_hierarchy_comparison.png)
   - [phase5_identifiability_and_discovery.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase5/plots/phase5_identifiability_and_discovery.png)

---

## 5. Remaining Hardware Gap to Close Level 3C/3D Validation

Full electro-thermo-mechanical experimental validation (`real_data_validated = true`) requires physical execution of `E0–E5` on bare 4H-SiC MOSFET dies or calibrated test coupons under heated chuck + four-point bending excitation with synchronized SMU, IR/TSEP, DIC strain, and load-cell logging ingested through `/api/v1/experiments/campaigns/{campaign_id}/measurements`.
