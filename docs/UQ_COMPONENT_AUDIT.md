# AIMED Phase 3 — Uncertainty Component Audit (`UQ_COMPONENT_AUDIT.md`)

**Generated:** 2026-12-20
**Audited Codebase:** `src/aimed/uncertainty.py`, `src/aimed/discovery.py`, `src/aimed/pysr_worker.py`, `src/aimed/identifiability.py`, `src/aimed/simulator.py`, `src/aimed/validation.py`
**Reference Output:** `results_phase3/reports/phase3_report.json` (`work_package_a_uq.uncertainty_audit`), `results_phase3/reports/pysr_stability.json`

---

## 1. Taxonomy of the Six Uncertainty Components

AIMED explicitly separates six distinct sources of uncertainty instead of collapsing them into one composite score:

| Component | Physical / Statistical Meaning | Exact Mathematical Formulation in Code | Source Module |
|---|---|---|---|
| 1. **Measurement Uncertainty** | Additive zero-mean observation noise on observables (`current_id`, sensors) | `sigma_obs = noise_level * scale`, simulated via seeded `torch.Generator` Gaussian perturbation | `src/aimed/data.py`, `src/aimed/uncertainty.py` |
| 2. **Parameter Uncertainty** | Estimation variance & finite-sample spread of coupling coefficients $(a_1, a_2, a_3)$ | Bootstrap replicate SD, `Student-t(df=n_replicates-1)` symmetric half-width `t_crit * sd * sqrt(1 + 1/n)`, empirical quantiles, profile likelihood bounds | `src/aimed/uncertainty.py`, `src/aimed/identifiability.py` |
| 3. **Equation Structure Uncertainty** | Variability in which monomial basis terms (`1`, `theta`, `sigma`, `theta*sigma`, higher-order) survive sparse thresholding | Fraction of bootstrap replicates (across `hierarchical`, `block`, `residual`, `parametric` modes) and PySR seeds containing each normalized term | `src/aimed/uncertainty.py` |
| 4. **Model Uncertainty** | Structural spread across symbolic equation forms and discovery optimization schedules | Discrete distribution `form_counts` over canonicalized symbolic forms + discrepancy across `joint`, `hybrid`, `staged` schedules and STLSQ vs PySR | `src/aimed/uncertainty.py`, `src/aimed/robustness.py` |
| 5. **Numerical Uncertainty** | Solver discretization error and fixed-point convergence residual | Coupled electrical-thermal Picard fixed-point residual (`max_picard_residual = 0.02413` on `7x7` Phase 3 mesh) + `IndependentSiCSolver` mesh-refinement delta | `src/aimed/simulator.py`, `src/aimed/validation.py` |
| 6. **Prediction Uncertainty** | Finite-sample out-of-sample predictive error bounds on terminal current $I_d$ | Split conformal & cross-conformal prediction intervals `[y_hat - q_hat * scale, y_hat + q_hat * scale]` calibrated on held-out `cal_idx` and verified on disjoint `id_test_idx` / `ood_test_idx` | `src/aimed/uncertainty.py`, `src/aimed/data.py` |

---

## 2. Dependency Structure and Double-Counting Prevention

```text
Measurement Noise (sigma_obs) + Discretization Residual (Picard / Mesh)
         │
         ├──► Bootstrap Replicates ──► Parameter Uncertainty (Student-t / Quantiles / Profile)
         │                        └──► Equation Structure Uncertainty (Term Frequencies)
         │                        └──► Model Uncertainty (Form Counts / Schedule Spread)
         │
         └──► Out-of-Sample Nonconformity Score on strictly disjoint cal_idx:
                  R_i = |y_i - y_hat_i| / sqrt(sigma_ens_i^2 + sigma_noise^2)
                       │
                       └──► Quantile q_hat ──► Prediction Interval on I_d (id_test_idx / ood_test_idx)
```

### How Double-Counting Is Prevented
1. **Normalized Conformal Denominator**: Split conformal divides raw residuals $|y_i - \hat{y}_i|$ by $\sqrt{\sigma_{\text{ens}, i}^2 + \sigma_{\text{noise}}^2}$ rather than adding parameter-interval widths, ensemble standard deviations, and conformal half-widths linearly.
2. **Scale-Invariant Conformal Calibration**: Because $q_{\hat{\alpha}}$ is calibrated directly on empirical held-out errors against the composite scale, any constant inflation factor in $\sigma_{\text{ens}}$ cancels cleanly during calibration rather than compounding coverage over-conservatism twice.
3. **Strict Table Separation**: Parameter intervals (which bound latent coefficients $a_1, a_2, a_3$) and prediction intervals (which bound future observable measurements $I_d$) are computed, stored, and reported in completely separate tables (`parameter_interval_table` vs `prediction_interval_table`), never swapped or treated as equivalent.
4. **No Train-Cal-Test Contamination**: Calibration residuals are computed strictly on `cal_idx`, which is disjoint from `train_idx` (discovery/bootstrap fit) and disjoint from both `id_test_idx` and `ood_test_idx` (`results_phase3/reports/phase3_report.json`).

---

## 3. Observed Failure Modes & Honest Limitations

- **Parametric Bootstrap Optimism vs Residual Structure**: At `noise_level = 0.01`, `parametric` bootstrap yields smaller SDs (`a1_sd = 0.0365`, `a3_sd = 0.0529`) and misses `theta*sigma` half the time (`0.5`), whereas `hierarchical` (`a1_sd = 0.0789`, `a3_sd = 0.1310`) and `block` (`a1_sd = 0.0889`, `a3_sd = 0.1020`) preserve full term recall (`1.0`) and better capture cross-condition error correlation (`failure_rate = 0.0` across all 4 modes).
- **Condition-Grouped Conformal Conservatism**: Taking group-max residuals per operating condition prevents spatial/time leakage between correlated sensor channels, but with `n_cal_conditions = 20` it produces `OVER_COVERING` marginal coverage in-distribution (`0.9744` at nominal `90%`) and discrete quantile saturation between `90%` and `95%` ($\lceil 21 \times 0.90 \rceil = 19$ vs $\lceil 21 \times 0.95 \rceil = 20$).
- **Out-of-Distribution Shift at Low Noise**: At `1%` noise, normalized split conformal under-covers on OOD extrapolation (`0.8762` at nominal `90%`, status `UNDER_COVERING`), demonstrating honestly that exchangeability does not hold under voltage/thermal/stress regime extrapolation.
