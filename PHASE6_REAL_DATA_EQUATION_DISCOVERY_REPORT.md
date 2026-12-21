# Phase 6 real-data equation discovery

The evaluated electrical observable is G/G₀ from a curated 1200 V-class public static resistance curve. The reference is the first training point, T₀ = 298.444 K and G₀ = 13.357 S, and θ = (T − T₀)/T₀. Models and normalized coefficients are dimensionless. Fit, model selection, calibration and warm test use contiguous disjoint temperature bands with 33/6/8/12 rows. The cold domain contains 28 rows.

| Candidate | Expression | Selection RMSE | Unit-weight Fisher condition |
| --- | --- | ---: | ---: |
| Linear | 1.015988 − 0.704993θ | 0.01824 | 150.7 |
| Quadratic | 1.000509 − 0.362004θ − 1.227816θ² | 0.00944 | 29,049 |

The selected quadratic has normalized-conductance RMSE 0.07153 above 145 °C and 0.02510 below 25 °C. Relative RMSE is 10.92% and 2.51%, respectively. Both test sets had positive predictions over the quoted points. The linear and quadratic terms have unit-weight local parameter correlation −0.967. The quadratic fit is sensitive to the temperature band and has no reliable cross-device coefficient interval. Its status is `REAL_DATA_SUBSYSTEM_CANDIDATE`. The local raw origin for the static workbook is incomplete. [Public archive](https://doi.org/10.5281/zenodo.7238382) · [Phase 6 run](results_phase6/validation.json)

The thermal candidates are empirical energy-balance responses for module thermocouples. The model amplitudes have units K per drive unit and the time constants are in seconds. The one-state baseline predicts the held-out mission segment to 3.621 K RMSE. Sensor placement, package paths, switching losses and coolant dynamics remain confounded.

The experiment Jacobian columns for stress and θ×stress cannot be independently excited with these data. `INSUFFICIENT_INFORMATION_FOR_STRESS_DISCOVERY` is the verdict. The existing STLSQ/PySINDy/SymPy and joint/hybrid workflows remain applicable to synthetic or appropriately digitized calibration problems. Phase 6 does not use PySR to assign stress-dependent coefficients from public observations. Stress EIV bootstrap now preserves group multiplicity and excludes draws without held-out groups from reported held-out errors. Intervals remain conditional on the resampling, predictor error and model assumptions.
