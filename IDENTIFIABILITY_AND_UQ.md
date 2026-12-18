# IDENTIFIABILITY AND UNCERTAINTY QUANTIFICATION

## 1. Conceptual Separation (`src/aimed/identifiability.py`)
AIMED explicitly separates:
- **Structural Identifiability**: `structural_lumped_check()` evaluates symbolic Jacobian rank on a 0D reduction (`passive_rank = 2 < 3 = active_rank`), exposing exact collinearity `a1 -> a1 + c_m*delta, a2 -> a2 - delta` under passive thermal-stress correlation.
- **Practical Identifiability**: Forward-mode PyTorch `jvp` computes $S_{ij} = \partial y_i / \partial a_j$ and $F = S^T \Sigma^{-1} S$. Terms are classified as `Identifiable`, `Partially identifiable`, or `Non-identifiable` using Cramér-Rao relative SE thresholds (`0.20`, `0.60`), FIM condition limit (`1e4`), and true profile flatness flags.
- **True Nonlinear Profile Likelihood (`compute_true_profile_likelihood`)**: Fixes each parameter $a_k$ across a 7-point grid, re-optimizes $a_{-k}$ via `scipy.optimize.least_squares`, and interpolates $\Delta\chi^2 = 3.841$ 95% confidence bounds (separately stored alongside `fisher_quadratic_intervals`).

## 2. Verified Identifiability Results (`results_final/identifiability/identifiability.json`)
- **Active 4-sensor setup**: `Partially identifiable` (`condition_number = 1568.70`, eigenvalues `[353.54, 1619.39, 554598.82]`):
  - `a1`: `Identifiable` (CR SE `0.0373`, true profile `[-0.4952, -0.3555]`)
  - `a2`: `Identifiable` (CR SE `0.0139`, true profile `[0.3382, 0.3630]`)
  - `a3`: `Partially identifiable` (CR SE `0.0431`, true profile `[-0.1710, -0.0108]`)
- **2-sensor top-only (5% noise)**: `a1: Non-identifiable`, `a2: Partially identifiable`, `a3: Non-identifiable`.
- **3-Way Confounding**: `stress_mobility` (`0.46%` NRMSE) separates cleanly from `temp_mobility` (`4.54%`) and `temp_contact` (`10.63%`) under interventions (`margin = 4.08%`).

## 3. Sensor-Assimilated Hidden Fields (`results_final/hidden_fields/hidden_fields.json`)
- **Experiment A (all fields observed)**: Relative coefficient error `< 2e-15`.
- **Experiment C (`1–2` sparse top-only sensors)**: `theta` NRMSE `6.0%–6.1%`, `sigma_h` NRMSE `10.3%–11.1%`, `a3` rel error `129.6%–181.8%` $\rightarrow$ `insufficient information`.
- **Experiment B (`4–6` spread sensors + displacement)**: `a1` error `0.47%–5.56%`, `a2` error `3.42%–5.50%`, `theta` NRMSE `7.49%–8.01%`, `sigma_h` NRMSE `15.10%–16.90%`, while `a3` remains `58.1%–233.1%` (`insufficient information` for full law).

## 4. Bootstrap Uncertainty & Honest Calibration (`results_final/uncertainty/uncertainty_calibration.json`)
- **Bootstrap Ensemble (`5` members, `joint`, multi-seed PySR)**:
  - Term frequencies: `1: 1.0`, `theta: 1.0`, `sigma: 1.0`, `theta*sigma: 0.80`; 5 PySR expressions recorded.
  - Noise robustness (`0% -> 10%` noise): `a1` SD `0.0178 -> 0.2739`; `a2` SD `0.0286 -> 0.1252`; `a3` SD `0.0958 -> 0.4251`.
- **Multi-Level Calibration (`12` independent trials $\times$ `5` ensemble members, no artificial inflation)**:
  - Raw bootstrap quantile 90% coverage: `58.3%` (`a1`), `50.0%` (`a2`), `58.3%` (`a3`).
  - Normal (`mean ± z*sd`) 90% coverage: `75.0%` (`a1`), `83.3%` (`a2`), `66.7%` (`a3`); 95% coverage: `83.3%`, `91.7%`, `83.3%`.
  - *Honest assessment*: Small-sample (`M=5`) bootstrap quantiles undercover without Student-$t$ or larger ensemble sizes (`M >= 15`, `trials >= 25`).
