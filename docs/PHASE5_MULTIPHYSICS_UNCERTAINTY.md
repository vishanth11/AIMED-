# Phase 5 Propagated Multi-Physics Uncertainty Quantification

## 1. End-to-End Uncertainty Separation

Phase 5 separates and propagates uncertainties across four distinct physical layers instead of inflating observation noise alone:

1. **Anisotropic constitutive & plane-approximation uncertainty (`mechanical_reconstruction.py`)**:
   - Perturbs Kamitani et al. (1997) elastic constants ($C_{11} \pm 4$, $C_{12} \pm 5$, $C_{13} \pm 9$, $C_{33} \pm 4$, $C_{44} \pm 4\text{ GPa}$) across `n_mc` Monte Carlo draws.
   - Reports exact epistemic delta between `plane_strain` and `plane_stress` (`12.2580 MPa` RMSE on `c_axis_4deg_offcut`).
2. **Temporal autocorrelation & non-exchangeable thermal residuals (`thermal_hierarchy.py`)**:
   - Reports `lag1_autocorr` (`0.9518` on `zenodo_20395811`) alongside split-conformal 90% coverage (`0.8503`, 95% Wilson CI `[0.7921, 0.8943]`), explicitly flagging that serial correlation degrades naive exchangeability assumptions.
3. **Errors-in-Variables regressor uncertainty (`stress_identifiability.py`)**:
   - Propagates both electrical noise `y_std` and reconstructed hydrostatic stress uncertainty `s_std` simultaneously into sparse regression replicates.
   - Prevents false tight intervals on interaction terms like `theta*s` (`CI90 = [-0.9505, 0.7721]` despite `1.00` inclusion frequency).
4. **Epistemic structural form frequency**:
   - Distinguishes between term selection stability (`1, theta, s, theta*s: 1.00`, `theta^2: 0.88`) and parametric precision.

## 2. Safeguards Against Misleading Uncertainty Claims

- When stress excitation is absent (`zenodo_7238382`), profile bounds and Cramér-Rao errors are explicitly suppressed as `null` (`INSUFFICIENT_INFORMATION`) rather than inventing surrogate intervals.
- In conformal thermal forecasting on `zenodo_20395811`, coverage (`85.0%`) sits slightly below nominal `90%` due to temporal cooling-loop shift (`+3.43 K` tail bias) and is reported directly with its Wilson interval without post-hoc rescaling.
