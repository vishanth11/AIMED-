# Phase 5 Thermal Model Hierarchy Diagnosis on Real SiC Module Data (`zenodo_20395811`)

## 1. Motivation

In Phase 4, single-node lumped thermal calibration on `zenodo_20395811` (six-phase SiC power module thermocouple transient, 26.4–50.5 °C) yielded `heldout_rmse_K = 3.621 K`, `NRMSE = 23.82%`, and `THERMAL_PARTIAL` status. Phase 5 investigates via `src/aimed/thermal_hierarchy.py` (`evaluate_thermal_hierarchy`) whether adding switching-loss proxies or a two-time-constant Foster package network resolves the held-out drift bias.

## 2. Temporal Split Protocol (No Leakage)

Observations from `zenodo_20395811` are split strictly in chronological order:

- **Train**: first 50% (`n = 311`)
- **Calibration**: middle 20% (`n = 124`, split-conformal quantile estimation)
- **Held-out test**: final 30% (`n = 187`, forecasting under later mission profile)

## 3. Three-Tier Model Hierarchy Comparison

From `results_phase5/reports/phase5_report.json`:

| Model | Params | Physical Hypothesis | Train RMSE (K) | Held-out RMSE (K) | Held-out NRMSE | Held-out Bias (K) | 90% Conf. Cov. | Wilson 95% CI | Held-out BIC | Status |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---|
| `M1_Lumped_1RC_Joule` | 3 | Single RC, $I_{\text{rms}}^2$ heating | 3.9652 | 3.6207 | 0.2382 | +1.6713 | 0.8503 | `[0.7921, 0.8943]` | **496.91** | **SELECTED** |
| `M2_Lumped_1RC_Joule_Switching` | 4 | Single RC + $V_{\text{dc}} I_{\text{rms}}$ switching proxy | 3.9652 | 3.6205 | 0.2382 | +1.6707 | 0.8503 | `[0.7921, 0.8943]` | 502.12 | Evaluated |
| `M3_TwoNode_Foster_PackageNetwork` | 6 | Two-time-constant DBC/heatsink Foster RC | 4.0313 | 3.7040 | 0.2437 | +1.7813 | 0.8289 | `[0.7684, 0.8761]` | 521.11 | Evaluated |

## 4. Scientific Diagnostic Findings

1. **Lag-1 residual autocorrelation remains `~0.952` across all three tiers** (`0.9518` for M1/M2, `0.9530` for M3), and `steady_tail_bias_K` remains `+3.43 K` to `+3.73 K`.
2. Adding switching proxy `alpha_sw` (`~1.5e-15` optimal weight in M2) or an extra package RC pole (M3) **does not improve out-of-sample generalization** and increases BIC from `496.91` (`M1`) to `521.11` (`M3`).
3. This proves the bottleneck is **unmeasured ambient/coolant inlet drift and external package thermocouple coupling**, not missing intra-module RC complexity.
4. Accordingly, `thermal_real_data_validated` remains **`false`** (`THERMAL_PARTIAL`) until die-level IR / TSEP calibration (`E0–E4`) separates die $T_j$ from package/coolant boundary drift.
