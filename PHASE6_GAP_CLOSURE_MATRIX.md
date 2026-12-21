# Phase 6 consolidated gap closure matrix

| Research gap | Evidence integrated across phases | Status and next evidence |
| --- | --- | --- |
| Physics-based forward simulation | NumPy prototype, PyTorch 2D coupled benchmark, full/incomplete models, independent SciPy solve, thermal replay | Verified numerically in benchmark scope. Calibrated geometry, transport and thermal boundaries required for named physical device |
| Equation recovery | STLSQ/PySINDy, optional PySR, joint/hybrid/staged discovery, known-law synthetic benchmarks | Demonstrated for simulated equations. Physical constitutive discovery open |
| Identifiability and confounding | Symbolic rank, FIM, profile likelihood, hidden-field and nuisance tests, public stress information insufficiency | Computational methods validated on benchmarks. Real tensor-sensitive mobility coefficients open |
| Anisotropic and mechanical reconstruction | Full tensor stress and covariance from calibrated-strain inputs, analytical and rotation checks, reduced 2D inverse model | Constitutive numerical check closed. General 3D field inversion, convergence and specimen validation open |
| Public electrical evidence | Warm static curve comparison, cold and switching OOD diagnostics | Subsystem comparison only. Original static acquisition provenance and independent device holdouts needed |
| Public thermal evidence | Recomputed module thermocouple mission-profile error, separate fit/selection/calibration/test | Partial Level 3. Internal thermal-field and across-campaign validation open |
| Uncertainty calibration | Synthetic conformal and bootstrap, split-correct descriptive real mission coverage, cold-domain guard | Real specimen-level calibration and sensor/model error budget open |
| Active learning | Human approval and uploads, 40 repetitions across six policies, acquisition protocol | Synthetic validation complete for fixed benchmark. Closed-loop physical trials open |
| Spatial measurement integration | Forward sampling of archived fields, append-only uploads, registration and residual tests | Tested with fixtures. Calibrated, matching-plane measurement upload needed |
| Controlled and full coupled validation | Provenance and acquisition protocol, identified missing measurements | Levels 4 and 5 open |
