# AIMED master final research report

## A. Executive summary

AIMED studies whether changes in measured current and temperature are sufficient to distinguish missing electro-thermo-mechanical relationships in 4H-SiC MOSFETs. Terminal current can change through mobility, threshold voltage, carrier density, contacts, thermal drift and mechanical loading. Several mechanisms may predict the same observations. AIMED combines physics models, symbolic candidates, identifiability diagnostics and experiment selection to expose these ambiguities and propose measurements that would resolve them.

The strongest findings are controlled recovery of planted closures, numerical forward-model verification, explicit counterexamples where good fit coexists with the wrong mechanism, and reproducible experiment-ranking benchmarks. Public data support limited static conductance and module thermocouple comparisons. Phase 6 added a registered point comparison to the existing Thermal Lab, a full 3D elastic constitutive calculation, a corrected group bootstrap and 40 synthetic design trials. No physical 4H-SiC constitutive law was discovered. The public observations lack the independent, synchronized thermo-mechanical excitation needed to distinguish candidate stress effects.

## B. Scientific architecture

The spatial benchmark solves a quasi-static drift-conduction problem with E = −∇φ, J = σ_eff E and ∇·J = 0, with a reduced gate and mobility relation in σ_eff. The voltage gradient and effective conductivity determine Joule heating Q = J·E. The solver advances the heat equation ρcₚ ∂T/∂t = ∇·(k∇T) + Q with benchmark boundary conditions. It uses a reduced elasticity solve with ε = sym ∇u and equilibrium ∇·σ = 0. Thermoelastic stress is C:(ε − ε_th). The scalar stress input σ_h = tr(σ)/3 summarizes the tensor and can hide directional transport. Tensor operations in Phase 6 use engineering Voigt conventions and explicit proper rotations. The spatial simulator does not implement a general 3D anisotropic PDE.

Model A is the full declared reference benchmark. Model B ablates terms or physics. AI_DISCOVERED inserts an inferred coupling into a forward solve. A fitted symbolic candidate is evaluated against observed channels, unseen conditions and physical constraints. The synthetic benchmark uses θ = (T−T₀)/T₀ and s = σ_h/σ₀. A typical planted relation is f = 1 + a₁θ + a₂s + a₃θs. This expression is used to test discovery, and its coefficients have no status as measured constants.

An inverse problem minimizes observation residuals through a reduced sensor operator and constrained constitutive model. Linearized sensitivities J_ij = ∂f_i/∂p_j yield F = Jᵀ W J. Rank, eigenvalues and condition number diagnose local directions of low information. Profile likelihood, nuisance models and experiment interventions examine broader ambiguity. Sparse symbolic regression fits an interpretable library, while PySR explores expressions and SymPy represents them. The bootstrap, ensemble, conformal and OOD workflows assess uncertainty under explicit assumptions. D-, A- and E-optimality compare log det F, inverse trace and smallest eigenvalue, respectively, with numerical regularization in ranking. Model discrimination compares forecasts of rival mechanisms. The campaign workflow uses human approval, records actual uploads, validates data and repeats analysis.

## C. Development history and evidence

### Phase 1 — Reference equation recovery
The NumPy/SciPy prototype in `src/discovery` used simulated current, temperature and displacement to fit a closure, then extracted a sparse symbolic expression. The saved 0.1% noise case used 22/6/8 samples and retained all planted terms. Recovered stress and temperature coefficients were 0.34939 and −0.45017. Exact support failed in a higher-noise case recorded in the Phase 2 comparison. These are synthetic snapshots, now exposed through the research evidence API. [Phase 1 reference artifact](data/phase1_reference_report.json)

### Phase 2 — Identifiability and coupled numerical prototype
The original Phase 2 code in `src/phase2` studied sensor allocation, hidden variables, nuisance confounding, physical constraints and conditional uncertainty. A passive model gave structural rank 2/3, while independent stress excitation gave 3/3 in the stated symbolic setup. In one synthetic example a stress-omitting fit yielded 1.154% observation NRMSE despite the incorrect mechanism. The expanded PyTorch engine and reduced SiC models live in `src/aimed`. The historical full-engine report recorded joint unseen NRMSE 0.43%, hybrid 1.84%, and 0.55% for a 9×9 independent SciPy reference comparison. Those metrics describe distinct benchmark experiments. The historical engine verification recorded 47/47 tests. [Phase 2 results](RESULTS.md) · [Engine completion](AIMED_FINAL_COMPLETION_REPORT.md)

### Phase 3 — Robustness, uncertainty and design
Generalization and robustness studies added noise/sensor sweeps, wrong-equation decoys, bootstrap variants and grouped conformal calibration, with results in `results_phase3`. At 90% nominal, one condition-grouped synthetic method reported 94.44% ID coverage and the historical report described 17.7% narrower intervals versus ordinary split conformal. Three of four decoys were flagged in the stated benchmark. The API `GET /api/v1/research/phase3` surfaces results in Research. Historical verification recorded 69 Python tests across two runs and 12 browser checks. [Phase 3 report](AIMED_PHASE3_FINAL_RESEARCH_REPORT.md)

### Phase 4 — Public measurement boundary
External adapters in `external_adapters.py` parsed three public archives. `external_validation.py` evaluated electrical, module thermal and switching-distribution errors. The historical warm conductance fit reports 0.0170 normalized-conductance RMSE under a different split and estimator. Thermal test RMSE was approximately 3.621 K. The phase used the External Validation UI and `/api/v1/external` routes. The historical suite recorded 73 Python and 13 browser checks. The data lack independently excited stress, so constitutive discovery remained open. [Phase 4 report](AIMED_PHASE4_FINAL_RESEARCH_REPORT.md)

### Phase 5 — Reconstruction and interactive closed loop
Controlled mechanical design, reduced anisotropic reconstruction, EIV analysis, collection endpoints and Mechanical Lab were introduced. The public static curve yielded rank 2 for the evaluated temperature-only information and insufficient independent stress excitation. The Phase 5 extensions added 2D thermal replay and an Experimental Design Lab with versioned uploads. A synthetic campaign advanced from FIM rank 2 to 4 and reached partial identifiability. A 25-frame solver example peaked at 314.893 K and cooled to 310.026 K. Evidence is synthetic or software verification except for the already limited public subsystem comparisons. Historical verification included the 77-test mechanical suite report and the later 15 focused tests and four lab scenarios. [Mechanical research report](AIMED_PHASE5_FINAL_RESEARCH_REPORT.md) · [Lab completion report](PHASE5_COMPLETION_REPORT.md)

### Phase 6 — Public reanalysis and laboratory readiness
The updated thermal pipeline reserved separate chronological selection and interval calibration blocks before test scoring. M3 won selection but yielded 3.704 K test RMSE, slightly worse than the 3.621 K one-state baseline. Its 99.47% descriptive coverage comes with a 14.01 K interval and 0.953 lag-1 residual correlation. The warm static curve fit under stricter contiguous temperature blocks yielded 0.07153 RMSE. The raw provenance of the static acquisition is still incomplete and no cross-device uncertainty is implied. Full tensor constitutive and rotation checks were verified analytically. The reduced mechanical mesh study did not establish convergence. Forty paired simulated trials quantify six experiment policies. The software improvements add matched point residuals and immutable thermal submissions, group-correct stress resampling, and real-campaign provenance fields. [Phase 6 machine-readable evidence](results_phase6/validation.json) · [Completion report](PHASE6_COMPLETION_REPORT.md)

## D. Quantitative synthesis

| Evidence | Finding | Scope |
| --- | --- | --- |
| Synthetic | Phase 1 recovered full planted support at 0.1% noise, curve relative RMSE 7.61×10⁻⁵ | Reference law, fixed benchmark |
| Synthetic | Passive structural rank 2/3 improved to 3/3 with independent excitation | Simplified symbolic model |
| Independent numerical | 0.55% held-out NRMSE vs SciPy reference and benchmark diffusion refinement tests | Numerical consistency |
| Synthetic UQ | 94.44% coverage at 90% nominal in one grouped benchmark | Synthetic ID regime |
| Public electrical | Phase 6 normalized RMSE 0.07153 warm holdout and 0.02510 cold OOD | One curated static curve, not interchangeable with switching OOD metrics |
| Public module thermal | 3.621 K baseline and 3.704 K selected model held-out RMSE | One measured mission trajectory |
| Analytical tensor | 7.11×10⁻¹⁵ MPa pure-bending constitutive check | Prescribed analytic strain, not measured field |
| Synthetic design | D/A/E and discrimination reached the FIM target in median two rounds, grid three, random 4.5 | Forty paired trials. Practical identifiability and recovery metrics differ |
| Software verification | 87 Python tests, 14 live Chrome scenarios and five in-process lab scenarios passed | Windows with verified PySR environment |
| Laboratory evidence | No controlled physical run available | Levels 4–5 remain open |

Phase 3 OOD scores are model/split dependent. A historical Phase 4 cross-manufacturer and voltage-shift experiment recorded coverage degradation and refusal to claim transfer. The Phase 6 JSON preserves that diagnostic separately. The test and scientific claims matrix identify the evidence class for each result.

## E. Dataset and literature review

The public traction-converter package provides module thermocouples and coolant conditions on a Mitsubishi 3.3 kV module. It supports module-scale thermal comparison. The switching-model archive supplies curated conductance curves and DPT traces. Acquisition-level calibration for the static workbook is incomplete. The switching-energy archive combines manufacturer-derived data and a separate experimental GeneSiC DPT subset. Excluded sources and synthetic artifacts retain their classification and SHA-256 provenance in the inventory. [Traction converter dataset](https://zenodo.org/records/20395811) · [Static and switching archive](https://doi.org/10.5281/zenodo.7238382) · [Switching energy compilation](https://doi.org/10.5281/zenodo.24149337) · [Data inventory](PHASE6_DATA_INVENTORY.csv)

Brillouin scattering established the crystal elasticity values used as inputs. Thermoreflectance, calibrated IR, TSEP and polarized Raman are established measurement techniques and have different observation volumes and sensitivities. AIMED's contribution is the integrated inference, registered forward comparison, uncertainty diagnostics and design loop. It makes no priority claim over related methods. [4H-SiC stiffness source](https://doi.org/10.1063/1.366100) · [NIST thermoreflectance](https://www.nist.gov/programs-projects/thermoreflectance-thermal-property-measurements-heterogeneously-integrated) · [4H-SiC Raman strain](https://www.jstage.jst.go.jp/article/jsmemm/2018/0/2018_GS0201/_article/-char/en)

## F. Consolidated gaps

See [gap closure matrix](PHASE6_GAP_CLOSURE_MATRIX.md) and [scientific claims matrix](PHASE6_SCIENTIFIC_CLAIMS_MATRIX.md). Synthetic verification, independent numerical verification and qualified public subsystem evidence are supported. No Level 4 or 5 claim is established.

## G. Software and reproduction

| Directory or file | Function |
| --- | --- |
| `src/discovery`, `src/phase2` | Historical NumPy SciPy and symbolic workflows |
| `src/aimed` | Current PyTorch/SciPy solvers, model registry, discovery, UQ, design and validation |
| `backend`, `backend/db`, `backend/aimed_library` | Starlette routes, SQLite and parametric device/material library |
| `aimed-frontend/src`, `aimed-frontend/tests` | React research, design and thermal UI and Chrome test suites |
| `configs` | Phase 1, Phase 2 and current benchmark configuration and seeds |
| `data/external` | Raw archives, extracted records, registry, adapter outputs |
| `results*` | Historical report/checkpoint artifacts and separately versioned Phase 6 evidence |
| `tests`, `protocol`, `docs` | Regressions, acquisition and technical documentation |

Use Python 3.10–3.12 and the scientific, backend and optional symbolic dependency groups in `pyproject.toml`. Run `npm.cmd ci` in the frontend. Start with `.\start-aimed.ps1`, or set `PYTHONPATH=src`, start `python -m uvicorn backend.app:app --port 8000`, and start `npm.cmd run dev` in the frontend. Use `/docs` for route discovery. Key paths are `/api/v1/research/discovery/{benchmark}`, `/api/v1/experiments/campaigns`, `/api/v1/external/validate`, `/api/v1/experimental-design`, `/api/v1/thermal/simulations`, and `/api/v1/thermal/simulations/{id}/measurements`. SQLite migration 005 appends thermal measurement revisions while preserving existing tables.

With `PYTHONPATH=src`, run `python -m aimed.phase6_validation`, then `python -m pytest tests -q`. The validation command reads repository extracts, verifies archive hashes, records data transformations and software versions, and writes the JSON and CSV. It does not train a new neural checkpoint. Historical checkpoint and vended benchmark availability varies by run. Preserve original configurations, weights and split definitions when reproducing them. For browser suites run `npm.cmd run build` and `npm.cmd test` with both services running. For socket-free Phase 5/6 verification set `PHASE5_IN_PROCESS=1`, set `AIMED_BROWSER_OUTPUT=../results_phase6/browser`, then run `node tests/phase5.mjs`.

## H. Limitations and future work

- **Software.** Legacy projections and optional Julia/PySR runtime affect reproducibility. Current comparison is point-based and uses file submissions with operator-declared geometry, not automatic registration optimization.
- **Mathematical.** Local rank and regularized FIM scores cannot distinguish structural confounding or all misspecified models. Several related laws can explain the same response.
- **Physics.** The reduced unit cell does not resolve all device/package interfaces, carrier mechanisms or general rotated anisotropic mechanical fields. The full tensor constitutive helper needs measured or defensibly inferred strain as input.
- **Measurement.** No co-registered die temperature, multicomponent strain and independent electrical characterization exist in the reviewed data. Published workbook/aggregate metadata limit attribution.
- **UQ.** Single-run descriptive coverage cannot establish across-specimen reliability. Model, calibration, delay and sensor uncertainties lack independent estimates.
- **Experiments.** Execute an approved replicated campaign with independent temperatures, loading and electrical regimes and a held-out specimen, then cross-check competing physics before coupling-law claims. [Acquisition protocol](protocol/PHASE6_ACQUISITION_PROTOCOL.md)

## I. Final assessment

1. AIMED delivers a research platform linking reduced semiconductor physics, candidate-law discovery, information analysis, active design and evidence review.
2. Forward benchmark solution, sensitivities, symbolic fitting, numerical tensor transforms and append-only campaign ingestion are implemented computationally.
3. Planted equation recovery, wrong-mechanism counterexamples, thermal replay and adaptive sampling are demonstrated with synthetic or numerical data.
4. Public experiments provide partial module thermocouple validation and limited electrical subsystem comparisons.
5. AIMED has no controlled physical campaign in the available evidence.
6. A previously unknown real SiC electro-thermo-mechanical law has not been discovered.
7. Missing evidence includes raw acquisition and calibration, independent loading, sensor co-registration, orientation and independent held-out devices.
8. The strongest contributions are the reproducible simulation/identifiability workflow and evidence about when good predictions fail to distinguish constitutive mechanisms.
9. Next execute the factorial baseline, temperature, loading and combined variations with calibrated sensors and independent validation specimens under approved procedures.
10. AIMED is suitable for a computational methods paper, a competition demonstration and planning a laboratory collaboration when claims are bounded to evidence. A validated new-material-law paper requires Levels 4 and 5 evidence.
