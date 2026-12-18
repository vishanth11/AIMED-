# MODEL B — Incomplete-Physics Baseline Model Documentation

## 1. Purpose
**Model B** is a fully implemented, independently executable software and numerical model that intentionally omits selected cross-physics coupling terms relative to Model A. It quantifies the physical errors caused by incomplete constitutive assumptions and serves as the structural baseline inside which AI discovers missing physics.

## 2. Selectable Model B Hypotheses (`src/aimed/models.py`)

| Variant | Active Edges | Omitted Terms | Mobility Expression |
| --- | --- | --- | --- |
| `BASELINE` / `TEMPERATURE_ONLY` | `E_to_T`, `T_to_E`, `T_to_M` | `sigma`, `theta*sigma` | $1 - 0.45\theta$ |
| `STRESS_ONLY` | `E_to_T`, `T_to_M`, `M_to_E` | `theta`, `theta*sigma` | $1 + 0.35 s$ |
| `NO_INTERACTION` | `E_to_T`, `T_to_E`, `T_to_M`, `M_to_E` | `theta*sigma` | $1 - 0.45\theta + 0.35 s$ |
| `CONSTANT_PROPERTY` | `E_to_T`, `T_to_M` | `theta`, `sigma`, `theta*sigma` | $1$ |

## 3. Software Completeness & Isolation
- Uses the exact same `SiCMOSFETSimulator` electrical, thermal, and mechanical solvers, boundary conditions, time discretization, and mesh as Model A.
- Never reads or receives Model A evaluation-only fields (`theta`, `sigma_h`, `phi`, `e_mag`).
- Returns complete `SimulationOutput` diagnostics and convergence metrics.

## 4. Verified Benchmark Run (`results_final/model_B/model_b_summary.json`)
- Variant: `BASELINE` (`1 - 0.45*theta`), `standard` profile (`9x9`, `3` steps, seed `42`).
- `converged`: `True`, `final_id_nd`: `0.5877`, `continuity_residual`: `0.2141`, `force_equilibrium_residual`: `0.0680`.

## 5. How to Run
```powershell
.\.venv\Scripts\python.exe -c "from aimed import load_config, apply_profile, run_simulation; cfg=apply_profile(load_config(), 'standard'); r=run_simulation('BASELINE', None, cfg); print(r.spec.sympy_expr, r.outputs[0].current_id[-1].item(), r.outputs[0].diagnostics)"
```
