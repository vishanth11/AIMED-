# MODEL A — Complete Reference Physics Model Documentation

## 1. Purpose
**Model A (`FULL`)** is the reference electro-thermo-mechanical 2D 4H-SiC vertical power MOSFET model within AIMED's declared reduced-physics scope. It generates ground-truth synthetic data for equation discovery, closed-loop active OED, and benchmark comparisons.

## 2. Active Coupling Graph
Model A activates all four coupling edges (`src/aimed/models.py:COUPLING_GRAPH`):
- **Electrical → Thermal (`E_to_T`)**: Joule heating $Q_J = \Pi_J \sigma_{\text{eff}} |\nabla\phi|^2$.
- **Thermal → Electrical (`T_to_E`)**: Temperature-dependent mobility $\mu(\theta)$ and threshold shift $V_{\text{th}}(\theta)$.
- **Thermal → Mechanical (`T_to_M`)**: Plane-strain thermal expansion strain $\alpha_{\text{th}} \theta \mathbf{I}$.
- **Mechanical → Electrical (`M_to_E`)**: Hydrostatic stress piezoresistive dependence $\mu(\sigma_h)$ and cross-coupling $\theta \sigma_h$.

## 3. Reference Coupling Law (Default Benchmark)
From `configs/aimed.yaml` (`planted_couplings`):
$$\frac{\mu(\theta, s)}{\mu_0} = \operatorname{clamp}\!\left(1 - 0.45\theta + 0.35 s - 0.12\theta s,\ 0.05\right), \quad \theta = \frac{T - T_0}{T_0}, \quad s = \frac{\sigma_h}{\sigma_0}$$
Other selectable laws in `src/aimed/couplings.py`: `temp_power`, `thermal_k`, `combined_sic`.

## 4. Standardized Outputs & Diagnostics
Invoked via `run_simulation("FULL", conditions, cfg)` (`src/aimed/models.py`), returning `SimulationOutput`:
- Electrical: `phi`, `ex`, `ey`, `e_mag`, `jx`, `jy`, `space_charge_nd`, `current_id`
- Thermal: `theta`, `q_joule`, `k_eff`
- Mechanical: `ux`, `uy`, `sxx`, `syy`, `sxy`, `szz` (plane strain), `sigma_h`
- Residuals: `boundary_residuals["thermal_robin"]`, `boundary_residuals["electrical_power_mismatch"]`, `diagnostics["continuity_residual"]`, `diagnostics["force_equilibrium_residual"]`, `diagnostics["picard_residual"]`, `diagnostics["converged"]`.

## 5. Verified Benchmark Run (`results_final/model_A/model_a_summary.json`)
- Profile: `standard` (`9x9`, `3` steps, `2` Picard iters, seed `42`).
- `converged`: `True`, `final_id_nd`: `0.5673`, `continuity_residual`: `0.2194`, `force_equilibrium_residual`: `0.0680`, `thermal_robin`: `0.0528`, `electrical_power_mismatch`: `0.0448`.

## 6. How to Run
```powershell
.\.venv\Scripts\python.exe -c "from aimed import load_config, apply_profile, run_simulation; cfg=apply_profile(load_config(), 'standard'); r=run_simulation('FULL', None, cfg); print(r.spec.sympy_expr, r.outputs[0].current_id[-1].item(), r.outputs[0].diagnostics)"
```
