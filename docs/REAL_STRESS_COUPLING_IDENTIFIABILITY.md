# Real-Data and Controlled Stress-Coupling Identifiability Analysis

## 1. Research Question

Can stress-dependent electrical transport terms ($a_2 s$ and $a_3 \theta s$) in a 4H-SiC MOSFET be uniquely distinguished from temperature-only transport ($a_1 \theta$, $\theta^2$) and contact/mounting nuisance effects ($|s|$, $R_c$)?

`analyze_stress_coupling_identifiability` in `src/aimed/stress_identifiability.py` implements an explicit Fisher Information Matrix (FIM), Cramér-Rao lower bound, profile-likelihood confidence interval, and hypothesis comparison suite across:

- `H0_temp_only`: $1 + a_1 \theta$
- `H0b_temp_quad`: $1 + a_1 \theta + a_{11} \theta^2$
- `H1_stress_only`: $1 + a_2 s$
- `H1b_additive`: $1 + a_1 \theta + a_2 s$
- `H2_interaction`: $1 + a_1 \theta + a_2 s + a_3 \theta s$
- `H_contact_nuisance`: $1 + a_1 \theta + c_0 |s|$ (symmetric clamping/contact-resistance proxy)

## 2. Three Empirical Regimes Audited in Phase 5

### Regime A — Public Experimental Dataset (`zenodo_7238382`)

- **Stress excitation**: Zero independent mechanical loading ($\text{std}(s) \le 10^{-4}$).
- **Fisher rank**: `rank = 2` (temperature-only subspace); columns for $a_2 s$ and $a_3 \theta s$ are identically zero.
- **Output status**: `INSUFFICIENT_INFORMATION`
- **Verdict code**: `STRESS_COUPLING_NOT_IDENTIFIABLE_FROM_AVAILABLE_DATA`
- **Flags**: `stress_identifiable = false`, `interaction_identifiable = false`.

### Regime B — Passive Self-Heating Confounded Synthetic Benchmark

When thermal stress rises purely via self-heating ($\Delta T \propto P_{\text{diss}}$ without independent bending load):

- **Collinearity**: $\text{corr}(\theta, s) = 0.9933$
- **Fisher condition number**: $\kappa(F) = 32990.12$ (`rank = 4`, minimum eigenvalue `3.7755`)
- **Cramér-Rao relative SE**: `rel_se(a1) = 1.093`, `rel_se(a2) = 3.450`, `rel_se(a3) = 375.347`
- **Best model by BIC**: `H0_temp_only` (`BIC = -164.77` vs `H2_interaction = -159.15`)
- **Verdict**: `NON_IDENTIFIABLE` (`stress_identifiable = false`, `interaction_identifiable = false`). Profile 95% CIs span across zero for `a1`, `a2`, and `a3`.

### Regime C — Controlled Factorial `E0–E3` Reconstruction Benchmark

When temperature (via chuck control) and mechanical four-point bending load are varied independently (`run_controlled_mechanical_synthetic_study`):

- **Collinearity**: $\text{corr}(\theta, s) = 0.1703$
- **Fisher condition number**: $\kappa(F) = 9250.72$ (minimum eigenvalue `8.0441`)
- **Cramér-Rao relative SE**: `rel_se(a1) = 0.0867`, `rel_se(a2) = 0.1551`, `rel_se(a3) = 0.8035`
- **Best model by BIC**: `H2_interaction` (`BIC = -189.02`, `RMSE = 0.00380` vs `H0_temp_only = 0.03682`, `H_contact_nuisance = 0.03571`)
- **Profile 95% CIs**:
  - `a1`: `[-0.5226, -0.3726]` (strictly negative, non-zero)
  - `a2`: `[0.2823, 0.5073]` (strictly positive, non-zero)
  - `a3`: `[-1.1066, 0.2376]` (crosses zero under realistic MC stress noise -> `stress_identifiable = true`, `interaction_identifiable = false`, `status = PARTIALLY_IDENTIFIABLE`).

## 3. Conclusion

Independent mechanical loading reduces $\text{corr}(\theta, s)$ from `0.9933` to `0.1703`, turning main-effect stress coupling $a_2$ from `NON_IDENTIFIABLE` to clearly identifiable, while honestly reporting `a3` as `PARTIALLY_IDENTIFIABLE` under realistic anisotropic reconstruction noise (`MC SD = 3.695 MPa`).
