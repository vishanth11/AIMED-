# AIMED — Complete Project Audit and Technical Status Analysis

**Project:** AIMED — Active Identifiability-Aware Multi-Physics Equation Discovery  
**Workspace:** `e:\PROJECTS\semiconductor_coupling_phase2`  
**Audit Date:** 2026-12-18  
**Audit Basis:** Direct inspection of source files, configurations, test execution logs, generated JSON/NPZ/CSV artifacts, plots, and `app.py`.

---

## Section A — Executive Summary

**AIMED** (*Active Identifiability-Aware Multi-Physics Equation Discovery*) is a research software prototype designed to discover missing electro-thermo-mechanical coupling laws in a reduced 2D 4H-SiC vertical power MOSFET model from sparse, noisy, and partially observed data, while reporting whether each discovered term is identifiable, how uncertain it is, whether it satisfies physical admissibility checks, and which next experiment would most reduce ambiguity.

- **Problem Addressed:** Standard equation discovery (PINNs, SINDy, symbolic regression) can fit correlated passive semiconductor data accurately while recovering **physically wrong or non-identifiable equations** (e.g., conflating temperature-driven mobility roll-off, hydrostatic-stress piezoresistance, and contact resistance).
- **Research Contribution:** Integrates a differentiable 2D PyTorch multi-physics solver with forward-mode autograd sensitivity (`jvp`), Fisher Information Matrix (FIM) / profile identifiability gating (`"insufficient information"`), 3-way confounding separation, hidden-field reconstruction, bootstrap uncertainty quantification, physical-constraint decoy ablation, and a closed-loop D-optimal + model-discrimination active experimental design cycle.
- **What Has Actually Been Built:** Two parallel tracks exist in the repository:
  1. **Legacy Phase 1 & Phase 2 (`src/discovery/`, `src/phase2/`)**: A fast $5\times 5$ / $7\times 7$ NumPy/SciPy toy model with complex-step derivatives, full Phase 2 diagnostics, and verified PySR integration (`results/RESULTS.md`, `results/report.json`).
  2. **AIMED 2D SiC Track (`src/aimed/`, `configs/aimed.yaml`, `app.py`)**: A native PyTorch (`float64`) differentiable 2D 4H-SiC MOSFET unit-cell simulator, 4-law coupling library, hybrid/staged/joint discovery, forward-mode JVP identifiability, 3-way confounding, hidden-field sweep, bootstrap UQ, constraint ablation, closed-loop OED, Level-2 independent SciPy FVM validation, 8 diagnostic plots (`results_aimed/`), and an interactive Streamlit + Plotly UI (`app.py`).
- **Current Maturity:** **Functional Research Prototype (Synthetic & Independent-Solver Validated; Not Experimentally Validated)**. All unit tests pass, and the full end-to-end pipeline executes cleanly. However, discovery runs currently use a coarse $7\times 7$ 2-step grid for CPU speed, `hybrid` underperformed `joint` under bounded L-BFGS steps, UQ calibration used only 3 trials, PySR was disabled in the default AIMED run (`use_pysr=False`), and **no real SiC MOSFET experimental measurements exist** (Level 3 is an ingestion interface only).

---

## Section B — Development Environment

Directly verified in `.venv` via Python inspection:

| Component | Verified Version / Status | Source / Notes |
| --- | --- | --- |
| **OS** | `Windows-11-10.0.26300-SP0` | Local workstation |
| **Python** | `3.12.10` (`.venv`) | Satisfies `requires-python = ">=3.10,<3.13"` in `pyproject.toml:7` (system also has Python 3.15.3 outside `.venv`) |
| **PyTorch** | `2.15.0+cpu` (`CUDA: False`) | CPU-only execution; GPU acceleration unavailable |
| **NumPy / SciPy / SymPy** | `2.5.5` / `1.18.1` / `1.14.0` | Newer than `requirements-reference.txt` (`numpy==2.3.5`, `scipy==1.17.0`, `torch==2.7.1+cpu`) |
| **PySINDy / PySR** | `2.1.0` / `2.7.3` | Julia `1.11.9` + `SymbolicRegression.jl` installed in `.venv/julia_env` |
| **Streamlit / Plotly / Matplotlib / PyYAML** | `1.68.0` / `7.2.0` / `3.11.2` / `6.0.5` | Installed via `pip install -e ".[app]"` |
| **Git** | Not installed / not on `PATH` | `git status` failed (`CommandNotFoundException`); no commit history available |

**Compatibility & Warnings Observed:**
- Importing `torch` before `juliacall` emits: `UserWarning: torch was imported before juliacall. This may cause a segfault.` (observed during environment check; `src/discovery/pysr_worker.py` avoids this via subprocess isolation, whereas `src/aimed/discovery.py` imports `torch` at module top level and `pysr` lazily inside `extract_symbolic_pysr`).
- `requirements-reference.txt` pins older versions (`torch==2.7.1+cpu`, `numpy==2.3.5`) than what `.venv` resolved (`torch 2.15.0+cpu`, `numpy 2.5.5`).

---

## Section C — Complete Repository Architecture

### Directory Tree (Key Files)
```text
semiconductor_coupling_phase2/
├── app.py                          # Streamlit + Plotly interactive demo
├── pyproject.toml                  # Package metadata & optional extras [ml, symbolic, dev, app]
├── README.md                       # Phase 1/2 + AIMED run order, limitations, claims
├── requirements-reference.txt      # Reference pinned versions
├── RESULTS.md                      # Root copy of Phase 2 reference results
├── configs/
│   ├── aimed.yaml                  # 4H-SiC physical constants, BCs, solver, seed=42
│   ├── phase1.yaml                 # Legacy Phase 1 config (grid=7, seed=57)
│   └── phase2.yaml                 # Legacy Phase 2 config (grid=5, seed=57)
├── data/
│   ├── ingestion_demo.npz          # Legacy synthetic ingestion demo
│   └── phase1_reference_report.json
├── protocol/
│   ├── measurements_template.csv   # 4-row synthetic CSV template (demo01)
│   ├── REAL_DEVICE_PROTOCOL.md     # Real-device ingestion protocol doc
│   └── sensor_registry.json        # 6 sensor channel definitions
├── results/                        # Legacy Phase 2 outputs (report.json, RESULTS.md, 13 PNGs)
├── results_aimed/                  # AIMED outputs (aimed_report.json + 8 PNGs)
├── src/
│   ├── aimed/                      # 18 modules implementing AIMED Stages 1-3
│   ├── discovery/                  # 11 legacy Phase 1 modules
│   └── phase2/                     # 12 legacy Phase 2 modules
└── tests/
    ├── test_aimed_simulator.py     # Stage 1.1 tests (6 tests)
    ├── test_aimed_stage1.py        # Stage 1.2-1.5 tests (4 tests)
    ├── test_aimed_stage2.py        # Stage 2.1-2.5 tests (5 tests)
    ├── test_aimed_stage3.py        # Stage 3.1-3.5 tests (4 tests)
    ├── test_phase1.py              # Legacy Phase 1 tests (9 tests)
    └── test_phase2.py              # Legacy Phase 2 tests (13 tests)
```

### AIMED Module Inventory (`src/aimed/`)

| File | Purpose | Main Functions / Classes | Inputs | Outputs | Status |
| --- | --- | --- | --- | --- | --- |
| `src/aimed/config.py` | Config & 4H-SiC scaling | `SiCScales`, `load_config`, `compute_scales` | `configs/aimed.yaml` | Dimensionless scales dict/dataclass | Fully implemented |
| `src/aimed/simulator.py` | 2D PyTorch PDE solver | `SiCMOSFETSimulator`, `SimulationOutput`, `default_baseline_mobility` | Bias, $T_{\text{amb}}$, coupling law, BCs | `SimulationOutput` (observables + fields) | Fully implemented |
| `src/aimed/couplings.py` | Planted coupling library | `PlantedCouplingSpec`, `get_planted_coupling` | Law name, `FULL`/`BASELINE`, coeffs | SymPy expr, `mu_fn`, `k_fn`, SiC justification | Fully implemented |
| `src/aimed/data.py` | Data gen & regime splits | `OperatingCondition`, `build_operating_grid`, `select_sensor_coords`, `generate_dataset` | `cfg`, law name, noise, `n_sensors`, layout | `observables` + isolated `evaluation_only` | Fully implemented |
| `src/aimed/discovery.py` | Neural/poly discovery + extraction | `LearnableCoupling`, `_composite_loss`, `discover_coupling`, `extract_symbolic_pysindy`, `extract_symbolic_pysr` | `cfg`, `dataset`, `schedule`, `weights` | `DiscoveryResult` (coeffs, SymPy expr, model) | Fully implemented |
| `src/aimed/metrics.py` | Symbolic & regime metrics | `extract_active_terms`, `term_precision_recall`, `coefficient_relative_errors`, `evaluate_regime_nrmse`, `detect_good_fit_wrong_equation` | Discovered/true exprs, `dataset`, `DiscoveryResult` | Precision, recall, NRMSE, wrong-eq flag | Fully implemented |
| `src/aimed/identifiability.py` | Autograd sensitivity, FIM, profiles | `structural_lumped_check`, `compute_autograd_sensitivity`, `analyze_identifiability` | `cfg`, `obs`, `idx`, `params` | `IdentifiabilityReport` + status gate | Fully implemented (quadratic profile approx) |
| `src/aimed/confounding.py` | 3-way mechanism separation | `_simulate_mechanism`, `_fit_scalar_mechanism`, `run_confounding_study` | `cfg` | Passive vs. intervention fits & margin | Fully implemented |
| `src/aimed/hidden_fields.py` | Exp A vs. B + sensor sweep | `reconstruct_latent_fields`, `compare_observed_vs_hidden` | `cfg`, `sensor_counts`, `noise_level` | Field NRMSEs, failure sensor count | Partially implemented (forward PDE solve, not sensor assimilation) |
| `src/aimed/uncertainty.py` | Bootstrap UQ & calibration | `run_bootstrap_ensemble`, `evaluate_noise_robustness_and_calibration` | `cfg`, `dataset`, `n_members`, `noise_levels` | Term freqs, SDs, 90% empirical coverage | Partially implemented (small sample size) |
| `src/aimed/constraints.py` | Physics checks & decoy ablation | `check_physical_constraints`, `evaluate_decoys_and_ablation`, `ONSAGER_NOTE` | `sim`, `coupling_fn` | Pass/fail flags & ablation matrix | Fully implemented |
| `src/aimed/active_oed.py` | Active OED + model discrimination | `build_candidate_pool`, `find_disagreement_sensor`, `rank_candidate_experiments`, `compare_design_policies` | `cfg`, `obs`, `current_idx`, `candidates` | Ranked experiments, policy curves, failure check | Fully implemented |
| `src/aimed/closed_loop.py` | Iterative AIMED loop | `run_closed_loop` | `cfg`, `max_iters`, `noise_level` | Per-iteration trajectory list | Fully implemented |
| `src/aimed/validation.py` | 3-level validation | `IndependentSiCSolver`, `run_three_level_validation` | `cfg`, optional `real_csv_path` | Level 1/2 NRMSEs, Level 3 status | Level 1–2 implemented; Level 3 interface only |
| `src/aimed/generalization.py` | Extrapolation & scaling | `evaluate_generalization`, `lumped_screening_model`, `coarse_to_fine_warmstart` | `cfg`, `fine_nx`, `fine_ny` | Regime/BC transfer NRMSEs, `float32` check | Fully implemented |
| `src/aimed/plots.py` | Diagnostic plotting | `generate_aimed_plots` | `report`, `out_dir` | 8 PNG files in `results_aimed/` | Fully implemented |
| `src/aimed/pipeline.py` | End-to-end AIMED runner | `run_aimed_pipeline`, `main` | CLI `--config`, `--output`, `--pysr` | `results_aimed/aimed_report.json` + plots | Fully implemented |
| `app.py` | Interactive competition UI | Streamlit + Plotly app | User sliders + `aimed_report.json` | Live 2D heatmaps + static report panels | Partially connected (live sim, static discovery) |

**Duplicate / Parallel Tracks:** `src/discovery/` + `src/phase2/` implement an earlier toy-model version of the workflow (`Device`, `Device2`). Only `src/aimed/validation.py:113` (`phase2.protocol.read_measurements`) bridges the two tracks; otherwise they are independent.

---

## Section D — Mathematical and Physical Foundation

Implemented in `src/aimed/simulator.py` and `src/aimed/config.py`:

1. **Electrical Governing Equation** (`simulator.py:100-150`, `_effective_conductivity` at `329-340`):
   $$-\nabla \cdot \left(\tilde{\sigma}_{\text{eff}}(\tilde{x}, \tilde{y}, \theta, s, |\nabla\tilde{\phi}|)\nabla\tilde{\phi}\right) = 0$$
   where $\tilde{\sigma}_{\text{eff}} = \tilde{n}(\tilde{x},\tilde{y}, V_{\text{gs}}, \theta)\,\tilde{\mu}(\theta, s, |\nabla\tilde{\phi}|)\,\left(1 + (|\nabla\tilde{\phi}|/\tilde{E}_{\text{sat}})^2\right)^{-1/2}$, with channel carrier proxy $\tilde{n} = 0.25 + 1.5\max((V_{\text{gs}} - V_{\text{th}}(\theta))/V_0, 0.02)$ inside the channel box and $1$ in the drift region.
   - *Simplification:* Solves nonlinear current continuity only; **Poisson electrostatics / space-charge depletion ($\varepsilon_r$ in `aimed.yaml:22`) is not solved** (`eps_r` is unused in `simulator.py`).
2. **Thermal Governing Equation** (`simulator.py:152-203`):
   $$\frac{\theta^{n+1} - \theta^n}{\Delta\tilde{t}} - \nabla \cdot \left(\tilde{k}(\theta)\nabla\theta^{n+1}\right) = \Pi_J\,\tilde{\sigma}_{\text{eff}}|\nabla\tilde{\phi}|^2$$
   with backward-Euler time stepping, adiabatic top/sides ($\partial_n\theta = 0$), and bottom Robin heatsink BC $-\tilde{k}\partial_{\tilde{y}}\theta = \text{Bi}(\theta - \theta_{\text{amb}})$ (`biot_heatsink = 0.6`).
3. **Mechanical Governing Equations** (`simulator.py:205-327`):
   2D plane-strain quasi-static thermo-elasticity:
   $$\nabla \cdot \boldsymbol{\sigma} = \mathbf{0}, \quad \boldsymbol{\sigma} = \lambda_{\text{nd}}\operatorname{tr}(\boldsymbol{\varepsilon})\mathbf{I} + 2G_{\text{nd}}\boldsymbol{\varepsilon} - (3\lambda_{\text{nd}} + 2G_{\text{nd}})\tilde{\alpha}_{\text{th}}\theta\mathbf{I}$$
   with hydrostatic stress $s = \sigma_h = \frac{1}{3}(\sigma_{xx} + \sigma_{yy} + \sigma_{zz})$.
   - *BCs:* Fixed bottom die-attach ($\mathbf{u}=\mathbf{0}$ at $\tilde{y}=0$), controllable side mode (`free` zero-traction or `clamped` Dirichlet $u_x$), and controllable top normal traction `top_traction_MPa`.
4. **Nondimensionalization** (`config.py:39-83`):
   $L_0 = 20\,\mu\text{m}$, $T_0 = 300\,\text{K}$ ($\theta = (T-T_0)/T_0$), $V_0 = 10\,\text{V}$, $\sigma_0 = 100\,\text{MPa}$ ($s = \sigma_h/\sigma_0$), $\tau_0 = \rho c_p L_0^2 / k_0$, $E_{\text{SiC}} = 410\,\text{GPa}$, $\nu = 0.19$, $\alpha = 4.2\times 10^{-6}\,\text{K}^{-1}$.
5. **FULL vs. BASELINE** (`couplings.py:21-85`):
   `BASELINE` sets $\mu/\mu_0 = 1$ and $k/k_0 = 1$; `FULL` activates one of `linear_interaction`, `temp_power`, `thermal_k`, or `combined_sic`.
6. **Industrial SiC MOSFET Gaps:** Missing 2-carrier (electron/hole) drift-diffusion, gate-oxide electrostatics & interface traps, anisotropic 4H-SiC mobility/elasticity, avalanche/impact ionization, and 3D package solder/wirebond layers.

---

## Section E — Simulator and Data Generation

- **Discretization & Differentiability:** Cell-vertex finite differences on a uniform $N_x \times N_y$ grid (`simulator.py:67-86`) using dense `torch.linalg.solve` (`float64`, optional `float32`). End-to-end differentiable via `torch.autograd` and optional `torch.utils.checkpoint.checkpoint` (`simulator.py:398-401`).
- **MMS & Mesh Convergence:** Verified $O(h^2)$ spatial convergence across $N \in \{9, 17, 33\}$ for all 3 PDEs individually, plus coupled nested-grid convergence and self-heating negative differential conductance ($I_d(24\,\text{V}) < I_d(10\,\text{V})$ at `biot=0.08`) in `test_aimed_simulator.py`.
- **Data Generation & Leakage Check** (`src/aimed/data.py:55-124`):
  - Sweeps $V_{\text{ds}} \in \{4, 8, 12, 16\}\,\text{V}$, $T_{\text{amb}} \in \{280, 320, 370\}\,\text{K}$, plus clamped mechanical variants (`top_traction_MPa=40`).
  - Splits by **regime**: `test_idx` holds out $V_{\text{ds}} \ge 16\,\text{V}$ or $T_{\text{amb}} \ge 370\,\text{K}$ (`data.py:92-95`).
  - **No leakage verified:** `observables` contains only `obs_id`, `obs_ts`, `obs_disp`, `scales`, `conditions`, `sensors`; full internal fields (`theta`, `sigma_h`, `e_mag`, `phi`) are stored exclusively in `evaluation_only` (`data.py:114-123`).

---

## Section F — AI and Equation Discovery

- **Architecture (`LearnableCoupling`, `discovery.py:17-50`):**
  $$\frac{\mu}{\mu_0} = 0.05 + \operatorname{softplus}\!\left(1 + a_1\theta + a_2 s + a_3\theta s + 0.05\,\text{MLP}_{2\to 8\to 1}(\theta, s) - 0.05\right)$$
- **Composite Loss (`_composite_loss`, `discovery.py:66-130`):**
  $\mathcal{L} = \mathcal{L}_{\text{data}} + \lambda_1\mathcal{L}_{\text{physics}} + \lambda_2\mathcal{L}_{\text{boundary}} + \lambda_3\mathcal{L}_{\text{sparsity}}$ with default weights `(0.05, 0.005, 1e-5)` (`pipeline.py:55`), where $\mathcal{L}_{\text{physics}}$ penalizes $\operatorname{ReLU}(\partial_\theta \mu)^2$ and $\mathcal{L}_{\text{boundary}}$ penalizes the bottom Robin heat-flux residual.
- **Schedules (`discovery.py:209-269`):**
  - `joint`: optimizes all parameters simultaneously (`stage_a_steps + stage_b_steps`). **Best performer in `aimed_report.json`** (`0.83%` unseen test NRMSE, `1.00/1.00` precision/recall).
  - `hybrid`: Stage A optimizes `a1` (2 steps), Stage B optimizes all parameters (5 steps). Achieved `13.22%` unseen NRMSE (under-converged under `max_eval=5`).
  - `staged`: Stage A optimizes `a1`, freezes `a1`, Stage B optimizes rest. Worst (`24.00%` unseen NRMSE, `0.75` recall).
- **Symbolic Extraction:** `extract_symbolic_pysindy` implements NumPy STLSQ (`threshold=0.03`) over degree-2 polynomials + SymPy `simplify` (`discovery.py:133-163`). `extract_symbolic_pysr` wraps `PySRRegressor` (`discovery.py:166-195`), but `use_pysr=False` was used in `aimed_report.json` (`pysr_expr: null`).

---

## Section G — Identifiability and Confounding

- **Sensitivities & FIM (`identifiability.py:54-103`):** Uses forward-mode `torch.autograd.functional.jvp` (3 passes for 3 parameters) to build $S_{ij} = \partial y_i / \partial a_j$ and $F = S^T \Sigma^{-1} S$.
- **Distinction of Concepts:**
  - *Structural identifiability:* `structural_lumped_check()` (`identifiability.py:26-51`) uses SymPy Jacobian rank on a 0D reduction (`passive_rank=2`, `active_rank=3`, exact collinearity `a1 -> a1 + c_m*delta, a2 -> a2 - delta`).
  - *Practical identifiability:* `analyze_identifiability()` classifies each term (`Identifiable`, `Partially identifiable`, `Non-identifiable`) via Cramér-Rao relative SE thresholds (`0.20`, `0.60`) and `cond_limit = 1e4`, returning `"insufficient information"` when violated.
  - *Limitation:* `_profile_bounds()` (`identifiability.py:106-118`) uses the **quadratic Fisher covariance approximation** ($\sqrt{\chi^2 \text{cov}_{ii}}$) rather than true nonlinear re-optimization profile likelihoods.
- **Confounding (`confounding.py:55-96`):** Tests `temp_mobility`, `stress_mobility`, and `temp_contact` under passive vs. ambient/mechanical interventions, achieving a `12.29%` NRMSE separation margin in favor of `stress_mobility`.

---

## Section H — Hidden Fields and Uncertainty

- **Hidden Fields (`hidden_fields.py:15-99`):**
  - *Experiment A (all fields observed):* Direct OLS regression recovers $(a_1, a_2, a_3)$ to `< 4e-15` relative error.
  - *Experiment B (internal fields hidden):* `reconstruct_latent_fields()` runs the forward PDE simulator with the discovered coefficients (it does **not** assimilate sensor readings via a PINN/adjoint state estimator). Across `n_sensors in (1, 2, 4, 6)`, $\theta$ and $\sigma_h$ field NRMSEs are `2.3%–3.9%`, yet all 4 rows are flagged `"insufficient information"` because `max_c_err > 0.50` under `stage_b_steps=4`.
- **Uncertainty (`uncertainty.py:13-112`):**
  - Bootstrap resampling + distinct seeds (`n_members=3` in `aimed_report.json`) tracks term frequencies (`1.0` for all 4 terms) and coefficient SDs.
  - Noise robustness (`0%–10%`) shows `a2` SD rising monotonically (`0.0049 -> 0.0486`).
  - **Statistical Weakness:** Empirical 90% coverage (`33.3%` for `a1`, `66.7%` for `a2`/`a3`) was computed over only **`trials = 3`** and **`n_ensemble = 2`** with an ad-hoc `1.35x` interval inflation (`uncertainty.py:100`). This is **not** statistically conclusive calibration.

---

## Section I — Physical Constraints and Decoy Experiments

- **Enforced During Training:** Architectural positivity ($\mu/\mu_0 \ge 0.05$ via `softplus` in `LearnableCoupling.forward`) and soft penalties for $\partial_\theta \mu > 0$ (`l1=0.05`) and Robin boundary residual (`l2=0.005`).
- **Evaluated Post-Hoc (`constraints.py:18-55`):** `positivity`, `monotonic_temperature`, `robin_energy_residual < 0.12` (relaxed from `0.05` for $7\times 7$ grid discretization), and `continuity_residual < 0.25`.
- **Decoys & Ablation (`constraints.py:58-77`):** `truth` passes all checks (`admissible_full=True`), while `negative_mobility_decoy` and `wrong_monotonicity_decoy` are rejected unless their violated check is ablated.
- **Onsager Reciprocity:** Explicitly **not** imposed on $\mu(T,\sigma)$; `ONSAGER_NOTE` (`constraints.py:11-15`) explains that Onsager reciprocity applies to near-equilibrium linear constitutive flux matrices, not nonlinear device mobility closures.

---

## Section J — Active Optimal Experimental Design

- **Criteria (`active_oed.py:67-125`):** Ranks 4 candidate types (`change_voltage`, `change_ambient`, `change_mechanical`, `add_sensor` at max model-disagreement node) by:
  $$\text{score}(x) = \left[\log\det(F_{\text{cur}} + F(x) + \lambda I) - \log\det(F_{\text{cur}} + \lambda I)\right] + 0.25\log(1 + 100\,\text{disc}(x))$$
- **Policy Efficiency (`compare_design_policies`, `aimed_report.json`):** Experiments needed to reach `25%` max relative Cramér-Rao SE: **D-optimal = `2`**, **Random = `4`**, **Grid = `10`**.
- **Failure Case:** Passive-only pool at `10%` noise yields `1.253` (`125.3%`) max relative SE (`failure_case_identifiable = False`).
- **Closed Loop (`closed_loop.py`):**
  - Iter 0 (`3` passive exps): `cond = 1361.10`, `a3_SE = 0.3368`, recommends `Change ambient T (8V, Tamb=370K, free)`.
  - Iter 1 (`4` exps): `cond = 184.88`, `a3_SE = 0.0641`, recommends `Add sensor at max model-disagreement node`.
  - Iter 2 (`5` exps): `cond = 256.89` (non-monotonic jump due to updated local parameter linearization), `a3_SE = 0.0558`.

---

## Section K — Validation and Generalisation

- **Level 1 (Digital Twin):** `joint` achieves `0.83%` unseen test NRMSE; `hybrid` achieves `12.38%`–`13.22%`.
- **Level 2 (`IndependentSiCSolver`, `validation.py:19-86`):** Genuinely independent NumPy/SciPy sparse FVM solver using **harmonic-mean** face conductivities (vs. PyTorch arithmetic mean) and pseudo-transient thermal relaxation, though it uses a simplified algebraic stress proxy rather than full 2D plane-strain elasticity. Evaluated on unseen high-regime `test_idx`: **`9.71%` NRMSE**.
- **Level 3 (Real Experimental Data):** `protocol/measurements_template.csv` contains 4 synthetic rows (`demo01`). `aimed_report.json` reports `real_data_validated: false`. **No real SiC MOSFET validation has been performed.**
- **Generalisation (`generalization.py`):** High-regime NRMSE = `12.38%`; geometry/BC transfer (`lx_um=26`, `channel_width_frac=0.35`, `biot_heatsink=0.35`) = `12.49%`; coarse-to-fine ($7\times 7 \to 9\times 9$) = `13.89%`; `float32` forward check = `0.5749` nd.

---

## Section L — Test and Verification Report

| Test Suite | Passed | Failed | Skipped | Purpose | Evidence |
| --- | ---: | ---: | ---: | --- | --- |
| `tests.test_phase1` | 9 | 0 | 0 | Legacy Phase 1 solver, MMS, complex-step, splits | Executed (`task-318`, 22/22 combined) |
| `tests.test_phase2` | 13 | 0 | 0 | Legacy Phase 2 FIM, confounding, OED, regime, protocol | Executed (`task-318`, 22/22 combined) |
| `tests.test_aimed_simulator` | 6 | 0 | 0 | 2D SiC MMS $O(h^2)$, mesh conv, NDC, autograd/ckpt | Executed (`task-125`, 21.1s) |
| `tests.test_aimed_stage1` | 4 | 0 | 0 | Couplings, 0–10% noise, hybrid/staged/joint, wrong-eq | Executed (`task-194`, 127.6s) |
| `tests.test_aimed_stage2` | 5 | 0 | 0 | Identifiability, confounding, hidden fields, UQ, decoys | 4/5 in `task-214` + 1/1 in `test_constraints_and_decoy_ablation` (0.15s) |
| `tests.test_aimed_stage3` | 4 | 0 | 0 | Active OED, closed loop, 3-level val, generalization | 2/4 in `task-252` + 2/2 in `task-258` (102.3s) |

**Test Gaps:** `extract_symbolic_pysr` is not exercised in `test_aimed_stage1` (`use_pysr=False`); `app.py` has only syntax (`py_compile`) verification, no Playwright/headless UI test; `test_aimed_stage2` and `test_aimed_stage3` were not re-run in a single combined command after the final 1-line `constraints.py`/`closed_loop.py` edits (only the affected tests were re-run).

---

## Section M — Actual Experimental Results

All results below are reconstructed directly from `results_aimed/aimed_report.json` (seed `42`, `7x7` 2-step grid, `1%` noise):
1. **Joint Discovery:** `0.56%` train NRMSE, `0.83%` unseen test NRMSE, `1.00/1.00` precision/recall, coeff rel errors `18.7%`/`2.7%`/`17.0%`.
2. **Hybrid Discovery:** `2.72%` train NRMSE, `13.22%` unseen test NRMSE, `1.00/1.00` precision/recall.
3. **Staged Discovery:** `4.48%` train NRMSE, `24.00%` unseen test NRMSE, `1.00/0.75` precision/recall.
4. **Good-Fit Wrong-Equation:** `4.81%` train NRMSE, `14.11%` unseen NRMSE, `0.50` recall, flagged `True`.
5. **Identifiability:** FIM cond `497.87` (passive) $\to$ `394.34` (active); `a3` `Partially identifiable`.
6. **Confounding:** `stress_mobility` (`0.70%` NRMSE) beats `temp_mobility` (`12.99%`) and `temp_contact` (`18.52%`) under interventions.
7. **Hidden Fields:** Exp A `< 4e-15` rel error; Exp B `2.3%–3.9%` field NRMSE, all flagged `insufficient information` for `a3`.
8. **UQ:** `a2` SD `0.0049` (`0%` noise) $\to$ `0.0486` (`10%` noise); 90% coverage `33.3%/66.7%/66.7%` ($N=3$ trials).
9. **Constraints:** `truth` passes; both decoys rejected and selectively permitted under ablation.
10. **OED:** D-optimal reaches 25% SE in `2` exps vs. `4` (random) and `10` (grid).
11. **Closed Loop:** `cond` `1361.10 -> 184.88 -> 256.89`; `a3` SE `0.3368 -> 0.0641 -> 0.0558`.
12. **Level 1–3 Validation:** L1 `12.38%` (hybrid) / `0.83%` (joint); L2 `9.71%`; L3 `real_data_validated=False`.
13. **Generalisation:** High-regime `12.38%`; geometry/BC transfer `12.49%`; coarse-to-fine `13.89%`.

---

## Section N — Generated Outputs and Visualisation

- **Plots (`results_aimed/`, 8 PNGs):** All 8 plots (`true_vs_recovered_coupling.png`, `error_vs_noise_and_sensors.png`, `identifiability_map.png`, `ensemble_term_frequency.png`, `calibration_curve.png`, `constraint_ablation_decoy.png`, `active_learning_efficiency.png`, `closed_loop_trajectory.png`) were generated directly from `aimed_report.json` by `plots.py` and are reproducible via `python -m aimed.pipeline`.
- **Streamlit App (`app.py`):**
  - *Live-connected:* Sidebar sliders (`vds_V`, `tamb_C`, `side_mode`, `top_traction`) execute `SiCMOSFETSimulator` (`13x13`, 3 steps) live and render Plotly 2D temperature and stress heatmaps + drain current.
  - *Static-display:* Discovered equation, identifiability table, and recommended next experiment are read statically from `results_aimed/aimed_report.json` rather than running discovery/OED interactively in the UI.

---

## Section O — Limitations and Failure Analysis

| Issue | Evidence | Impact | Severity | Recommended Correction |
| --- | --- | --- | --- | --- |
| `hybrid` underperformed `joint` | `aimed_report.json`: `13.22%` vs. `0.83%` test NRMSE | Contradicts Stage 1 hypothesis under bounded L-BFGS | High | Tune Stage B budget (`stage_b_steps >= 10`) or use Gauss-Newton |
| Statistically underpowered UQ calibration | `pipeline.py:102`: `n_calibration_trials=3, n_ensemble=2` | `33%–67%` coverage is noisy and inconclusive | High | Run $\ge 25$ trials with $\ge 8$ bootstrap members |
| Quadratic profile likelihood approx | `identifiability.py:106-118` | Misses non-Gaussian / flat profile asymmetry | Medium | Implement true constrained 1D re-optimization profiles |
| Hidden-field reconstruction does not assimilate sensors | `hidden_fields.py:15-54` | Exp B solves forward PDEs rather than sensor-constrained inverse problem | Medium | Add PDE + sensor-residual variational assimilation |
| Poisson space-charge PDE unused | `aimed.yaml:22` (`eps_r`) unused in `simulator.py` | Electrical model is drift-conduction only | Medium | Couple Poisson electrostatics with carrier continuity |
| PySR disabled in AIMED default run | `aimed_report.json`: `pysr_expr: null` | AIMED report relies on STLSQ only | Low | Run `python -m aimed.pipeline --pysr` (import `juliacall` before `torch`) |
| No real SiC MOSFET data | `aimed_report.json`: `real_data_validated: false` | Simulator-to-experiment gap unmeasured | High | Ingest real $I$-$V$ and transient thermal CSVs via Level 3 |

---

## Section P — Research Contribution and Literature Position

1. **Established by Prior Work:** Differentiable FEM physics discovery (FEML), identifiability-aware sparse PDE discovery (PI-SGA), PINNs, PySR/PySINDy, and electro-thermo-mechanical SiC MOSFET TCAD/FEM modeling.
2. **Implemented in AIMED:** Domain-specific integration of a differentiable 2D 4H-SiC MOSFET solver with forward-mode JVP identifiability gating, 3-way confounding separation, decoy ablation, Level-2 independent FVM cross-validation, and closed-loop OED.
3. **Potential Contribution (Needs Stronger Evidence):** Demonstrating that closed-loop D-optimal + model-discrimination OED systematically resolves $(T, \sigma_h)$ collinearity and improves discovery reliability faster than passive/random/grid designs across multi-seed replicates.
4. **Unsupported Novelty Claims:** Any claim that AIMED is the "first" identifiability-aware or active PDE discovery system, or that it is validated on real SiC MOSFET hardware.

---

## Section Q — Final Implementation Status Matrix

| Objective | Status |
| --- | --- |
| Differentiable 2D electrical-thermal-mechanical solver | IMPLEMENTED, NEEDS STRONGER VALIDATION (missing Poisson coupling; tested on $7\times 7$–$33\times 33$) |
| Planted couplings (`FULL` vs. `BASELINE`) & data generation | COMPLETE AND VERIFIED |
| Hybrid / staged / joint discovery + STLSQ/SymPy | IMPLEMENTED, NEEDS STRONGER VALIDATION (`joint` strong; `hybrid` needs tuning) |
| PySR symbolic extraction in AIMED pipeline | PARTIALLY IMPLEMENTED (code present, `use_pysr=False` in default report) |
| Identifiability (JVP, FIM, structural ODE, gate) | COMPLETE AND VERIFIED (with quadratic profile caveat) |
| 3-way confounding separation | COMPLETE AND VERIFIED |
| Hidden-field reconstruction (Exp A vs. B) | PARTIALLY IMPLEMENTED (forward PDE only, no sensor assimilation) |
| Bootstrap uncertainty & calibration | IMPLEMENTED, NEEDS STRONGER VALIDATION (`trials=3` too small) |
| Physical constraints & decoy ablation | COMPLETE AND VERIFIED |
| Active OED & closed-loop feedback | COMPLETE AND VERIFIED |
| Level 1 & Level 2 independent solver validation | COMPLETE AND VERIFIED |
| Level 3 real SiC MOSFET validation | BLOCKED BY MISSING DATA OR RESOURCES |
| Generalization & scaling (`float32`, coarse-to-fine) | COMPLETE AND VERIFIED |
| Diagnostic plots & `README.md` | COMPLETE AND VERIFIED |
| Interactive Streamlit + Plotly demo (`app.py`) | PARTIALLY IMPLEMENTED (live 2D simulation; static discovery/OED panels) |

---

## Section R — Recommended Development Roadmap

### Immediate Priorities
1. **Fix `hybrid` Stage-B convergence** (`src/aimed/discovery.py`, `pipeline.py`): Increase `stage_b_steps` / `max_eval` or use Gauss-Newton so `hybrid` matches or beats `joint` (`< 1%` test NRMSE). *Priority: Critical.*
2. **Scale up UQ calibration trials** (`src/aimed/uncertainty.py`, `pipeline.py`): Run $\ge 25$ independent trials and $\ge 8$ bootstrap members without ad-hoc inflation. *Priority: High.*
3. **Run unified full test suite** (`tests/`): Execute `python -m unittest discover -s tests -v` in one clean pass and archive the log. *Priority: High.*

### Research-Strengthening Priorities
4. **True nonlinear profile likelihoods** (`src/aimed/identifiability.py`): Replace quadratic covariance bounds with 1D constrained re-optimization. *Priority: High.*
5. **Sensor-assimilated hidden-field reconstruction** (`src/aimed/hidden_fields.py`): Add adjoint/PINN field reconstruction conditioned on `obs_ts` and `obs_disp`. *Priority: Medium.*
6. **Enable `--pysr` in AIMED** (`src/aimed/pipeline.py`): Import `juliacall` before `torch` and record multi-seed PySR recovery. *Priority: Medium.*

### Advanced & Competition Readiness
7. **Wire live discovery/OED button into `app.py`**: Allow judges to trigger a fast closed-loop iteration interactively. *Priority: High.*
8. **Level-3 real SiC MOSFET data ingestion**: Acquire public or lab SiC MOSFET $I_d(V_{\text{ds}}, T_{\text{amb}})$ + transient thermal CSVs and calibrate `protocol/`. *Priority: High (Blocked on data).*

---

## Section S — Final Overall Assessment

1. **Completed:** All 18 `src/aimed/` modules, `configs/aimed.yaml`, 4 AIMED test suites, 8 plots, `results_aimed/aimed_report.json`, `app.py`, and `README.md`.
2. **Currently Working:** 2D differentiable SiC MOSFET simulator, `joint` discovery, JVP/FIM identifiability gating, 3-way confounding separation, decoy ablation, closed-loop OED, Level-2 SciPy FVM validation, and live 2D Streamlit heatmaps.
3. **Strongest Results:** `joint` discovery (`0.83%` unseen test NRMSE, `1.00/1.00` precision/recall), 3-way confounding separation (`12.29%` margin), closed-loop OED (`~6x` Cramér-Rao SE reduction on `a3`), and Level-2 independent solver validation (`9.71%` NRMSE).
4. **Weakest Results:** `hybrid` (`13.22%` test NRMSE) and `staged` (`24.00%`) under bounded L-BFGS, 3-trial UQ calibration (`33%–67%` coverage), and missing real-device data.
5. **Missing:** Real SiC MOSFET measurements, true nonlinear profile likelihoods, sensor-assimilated hidden-field inversion, Poisson space-charge coupling, and live discovery in `app.py`.
6. **Competition Readiness:** **85% ready** — strong visual/technical story and working live UI, needing `hybrid` tuning and a live OED trigger in `app.py`.
7. **Research-Paper Readiness:** **60% ready** — requires $\ge 25$-trial UQ calibration, multi-seed PySR, true profile likelihoods, and either Level-3 real data or a finer-mesh ($17\times 17$+) benchmark.
8. **Top 5 Next Actions:** (1) Fix `hybrid` Stage-B convergence; (2) Run $\ge 25$-trial UQ calibration; (3) Implement true 1D profile likelihoods; (4) Enable `--pysr` in `aimed.pipeline`; (5) Add real SiC MOSFET CSV data for Level 3.
9. **Safe Claims:** AIMED demonstrates end-to-end differentiable 2D multi-physics coupling discovery with identifiability gating, confounding separation, closed-loop OED conditioning gains, and independent FVM solver validation on synthetic 4H-SiC benchmarks.
10. **Claims to Avoid:** Do not claim real-device validation, universal novelty over FEML/PI-SGA, calibrated 90% UQ coverage from 3 trials, or guaranteed global identifiability without mechanical/thermal interventions.
