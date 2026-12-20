# Uncertainty Quantification & Calibration Report

**Modules:** `src/aimed/uncertainty.py`,Integrations: `discovery.py`, `pysr_worker.py`, `identifiability.py`, `validation.py`, `backend/research_routes.py`, `aimed-frontend/src/Research.tsx`

---

## 1. Historical Baseline Issue (`results_final/reports/final_report.json`)

In the saved `standard`-profile run (`12` trials x `5` bootstrap members):
- **90% Raw Empirical Quantile Coverage (`a1 / a2 / a3`):** `58.3% / 50.0% / 58.3%`
- **90% Gaussian Interval Coverage (`a1 / a2 / a3`):** `75.0% / 83.3% / 66.7%`
- **95% Gaussian Empirical Coverage (`a1 / a2 / a3`):** `83.3% / 91.7% / 83.3%`

### Root Causes Identified
1. Computing `np.quantile` over only `5` bootstrap samples clips finite-sample tails (`1/(n+1)`) and suffers from discrete condition-resampling ties.
2. Using asymptotic Normal $z$-scores (`norm.ppf`) ignores small-sample variance estimation error (`df = n - 1`).
3. Mixing parameter intervals, term-selection uncertainty, and out-of-sample prediction uncertainty without an explicit calibration split or empirical acceptance criterion.

---

## 2. Implemented Statistical Methodology (`src/aimed/uncertainty.py`)

### 2.1 Explicit Decomposition Across Six Uncertainty Sources
`run_bootstrap_ensemble()` and `evaluate_noise_robustness_and_calibration()` now report separately:
1. `parameter_uncertainty`: Bootstrap mean, SD, empirical `quantile`, `gaussian`, and finite-sample **Student-$t$ (`df = n_valid - 1`)** predictive-mean intervals.
2. `model_selection_uncertainty`: Distinct active symbolic forms and PySR expression consensus across seeds.
3. `equation_term_uncertainty`: Per-term (`1`, `theta`, `sigma`, `theta*sigma`) selection frequencies.
4. `prediction_uncertainty`: Normalized **split-conformal prediction** intervals on observables (`current_id`), calibrated strictly on disjoint `val_idx` (`train_idx`, `val_idx`, `test_idx` leakage assertions enforced).
5. `measurement_noise`: Configured sensor/terminal Gaussian noise floor.
6. `numerical_solver_uncertainty`: Tracked `picard_residual` bound from `SiCMOSFETSimulator`.

### 2.2 Acceptance Rule & Wilson Confidence Intervals
`classify_calibration_status()` computes exact 95% **Wilson score confidence intervals** (`wilson_confidence_interval`) and designates one of 5 statuses:
- `CALIBRATED`, `UNDER_COVERING`, `OVER_COVERING`, `INSUFFICIENT_EVALUATION` (`< min_trials`), or `CALIBRATION_UNAVAILABLE`.

---

## 3. New Verification Results (`12` Independent Trials x `5` Ensemble Members, `quick` Grid)

Executed live in `task-1097` (`evaluate_noise_robustness_and_calibration(cfg, noise_levels=(0.0, 0.01), n_calibration_trials=12, n_ensemble=5, min_trials_for_claim=10)`):

- **Valid trials / failure rate:** `12/12` (`failure_rate = 0.0`)
- **Parameter 90% Coverage (`a1 / a2 / a3`):**
  - Quantile (`90%`): `83.3% / 100.0% / 91.7%`
  - Gaussian (`90%`): `91.7% / 100.0% / 100.0%`
  - **Student-$t$ (`90%`):** `100.0% / 100.0% / 100.0%` (conservative across 12 `7x7` trials; `parameter_calibration_status = CALIBRATED`)
- **Split-Conformal Prediction on Held-Out High-Regime Extrapolation (`val_idx` -> `test_idx`, `72` eval points):**
  - `50%` nominal: **`52.8%`** (`wilson_ci_95 = [41.4%, 63.9%]`, `mean_width = 0.0249`)
  - `80%` nominal: **`52.8%`** (`wilson_ci_95 = [41.4%, 63.9%]`, `mean_width = 0.0249`)
  - `90%` nominal: **`52.8%`** (`wilson_ci_95 = [41.4%, 63.9%]`, `mean_width = 0.0249`)
  - `95%` nominal: **`52.8%`** (`wilson_ci_95 = [41.4%, 63.9%]`, `mean_width = 0.0249`)
  - **Honest Acceptance Designation:** **`UNDER_COVERING`** (*Empirical 90% coverage 0.528, CI=[0.414, 0.639] is below target 0.900*).

---

## 4. Documented Limitations & Assumptions
1. **Conformal Finite-Sample Minimum $n_{\text{cal}}$:** In `data.py`, `val_idx` has `n_cal = 2` points (`10` non-test points split 75/25). Finite-sample split conformal quantile $\lceil(n_{\text{cal}}+1)(1-\alpha)\rceil / n_{\text{cal}}$ saturates at $1.0$ ($\max(R_1, R_2)$) for all levels $\ge 50\%$ unless $n_{\text{cal}} \ge 19$.
2. **Exchangeability Violation Under Extrapolation:** `test_idx` contains high-voltage ($V_{\text{ds}} \ge 16\text{ V}$) and high-temperature ($T_{\text{amb}} \ge 370\text{ K}$) conditions strictly outside the training/calibration convex hull; non-exchangeability produces honest `UNDER_COVERING` (~52.8%) on observables rather than faking calibration.
3. **`standard` (`9x9`) Pipeline:** Saved `results_final/` still reflects its pre-fix `50%–58.3%` quantile coverage and is clearly labeled as under-covering in the UI until a full `9x9` 20+ trial calibration sweep with larger `val_idx` is executed.
