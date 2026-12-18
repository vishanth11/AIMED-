# MODEL COMPARISON REPORT — Model A vs. Model B Variants

## 1. Fair Comparison Protocol (`src/aimed/models.py:compare_model_a_vs_b`)
All comparisons run under identical geometry ($20\,\mu\text{m}\times 20\,\mu\text{m}$), mesh (`9x9` standard), time steps (`3`), Picard iterations (`2`), 4H-SiC material parameters, boundary conditions, sensor layouts, and the first 6 operating conditions from `build_operating_grid(include_mechanical_variants=True)`. Every variant verified `fair_comparison_verified = True` and `converged_all = True`.

## 2. Quantitative Discrepancy (`results_final/model_comparison/model_a_vs_b.json`)

| Model B Variant | Expression | Drain Current NRMSE vs. Model A | $\theta$ Field NRMSE | $\sigma_h$ Field NRMSE | $\phi$ Field NRMSE | Max $|I_{d,B} - I_{d,A}|$ |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `NO_INTERACTION` | $1 - 0.45\theta + 0.35 s$ | **1.45%** | 0.23% | 0.20% | 0.22% | 0.0165 |
| `STRESS_ONLY` | $1 + 0.35 s$ | **6.63%** | 1.40% | 1.32% | 0.13% | 0.0619 |
| `BASELINE` / `TEMPERATURE_ONLY` | $1 - 0.45\theta$ | **17.92%** | 2.48% | 2.17% | 2.16% | 0.1776 |
| `CONSTANT_PROPERTY` | $1$ | **26.82%** | 4.18% | 3.76% | 2.08% | 0.2688 |

## 3. Physical Interpretation
- Omitting only the thermo-mechanical interaction ($\theta s$) causes a `1.45%` drain-current discrepancy on moderate conditions (growing much larger at combined high $V_{\text{ds}}, T_{\text{amb}}$).
- Omitting mechanical piezoresistive coupling (`BASELINE` / `TEMPERATURE_ONLY`) causes a `17.92%` current NRMSE on the comparison batch and `31.44%` on the unseen high-regime test split (`results_final/validation/validation_results.json`).
- Removing all mobility couplings (`CONSTANT_PROPERTY`) produces `26.82%` current NRMSE.

## 4. Visualization & Command
- Plot: `results_final/plots/model_a_vs_b_discrepancy.png`
- Command:
```powershell
.\.venv\Scripts\python.exe -c "from aimed import load_config, apply_profile, compare_model_a_vs_b; cfg=apply_profile(load_config(), 'standard'); c=compare_model_a_vs_b(cfg, 'BASELINE'); print(c['fair_comparison_verified'], c['discrepancy_b_vs_a'])"
```
