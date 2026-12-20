# Phase 5 Real-Data and Errors-in-Variables Sparse Equation Discovery

## 1. Real-Data Abstention Rule

Before attempting sparse symbolic discovery (`discover_stress_coupling_with_uq` in `src/aimed/stress_identifiability.py`), AIMED checks practical identifiability of stress regressors:

- On real `zenodo_7238382` measurements (25–175 °C, zero mechanical stress excitation), AIMED explicitly **abstains** from fitting stress laws and outputs:
  - `status = STRESS_COUPLING_NOT_IDENTIFIABLE_FROM_AVAILABLE_DATA`
  - Only pure thermal conductance behavior $G/G_0 = f(\theta)$ is supported (`electrical_real_data_validated = true` at static subsystem level).

## 2. Errors-in-Variables (EIV) Monte Carlo + STLSQ Discovery

Because channel hydrostatic stress $s = \sigma_h / \sigma_0$ is itself a reconstructed field with epistemic/aleatoric uncertainty, `discover_stress_coupling_with_uq` perturbs both:

1. electrical observations $y$ (`y_std`), and
2. reconstructed normalized stress regressors $s$ (`s_std`),

combined with specimen/experiment-grouped resampling and sequential thresholded least squares (`stlsq_thresh = 0.08`). Physical admissibility positivity across the observed grid is checked on every discovered expression.

## 3. Verification on Controlled Factorial `E0–E3` Synthetic Twin

With `n_mc = 25` Monte Carlo / grouped bootstrap replicates on the `E0–E3` reconstructed campaign (`results_phase5/reports/phase5_report.json`):

- **Status**: `DISCOVERED_WITH_PROPAGATED_UQ`
- **Mean expression**:

$$-0.2233\,s\theta + 0.3318\,s - 0.036\,\theta^2 - 0.4293\,\theta + 0.9994$$

- **Term inclusion frequencies**:
  - `1`: `1.00`
  - `theta`: `1.00` (`mean = -0.4293`, `sd = 0.1783`, 90% CI `[-0.6720, -0.1604]`)
  - `s`: `1.00` (`mean = 0.3318`, `sd = 0.0787`, 90% CI `[0.2238, 0.4722]`)
  - `theta*s`: `1.00` (`mean = -0.2233`, `sd = 0.6004`, 90% CI `[-0.9505, 0.7721]`)
  - `theta^2`: `0.88` (`mean = -0.0360`, `sd = 0.6071`, 90% CI `[-0.9523, 0.6883]`)
- **Form stability**:
  - `1 + theta + s + theta*s + theta^2`: `22 / 25` replicates (`88%`)
  - `1 + theta + s + theta*s`: `3 / 25` replicates (`12%`)
- **Held-out group NRMSE mean**: `0.3933`
- **Physical admissibility (positivity)**: `true`

Notice how Errors-in-Variables propagation naturally reveals wide uncertainty on `theta*s` (`CI90 = [-0.9505, 0.7721]`) and `theta^2` rather than overstating coefficient precision.
