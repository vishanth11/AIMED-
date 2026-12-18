# AIMED — Final Completion Report

**Project:** Active Identifiability- and Uncertainty-Aware Discovery of Missing Electro-Thermo-Mechanical Coupling Laws in 2D SiC Semiconductor Devices Using Physics-Informed AI  
**Repository:** `e:\PROJECTS\semiconductor_coupling_phase2`  
**Final Benchmark Run:** `python -m aimed.pipeline --profile standard --output results_final --pysr` (`2581.8s`, exit code `0`)  
**Full Test Suite:** `python -m unittest discover -s tests -v` (**47/47 passed**, `568.7s`)

---

## 1. What Existed Before, What Was Repaired, and What Was Newly Built
- **Existed Before**: Legacy `src/discovery/` + `src/phase2/` $5\times 5$/$7\times 7$ NumPy toy benchmark, initial `src/aimed/` Stage 1–3 modules with scalar matrix assembly loops, `hybrid` convergence deficit (`13.22%` test NRMSE), quadratic-only profile bounds, forward-only hidden-field reconstruction, 3-trial UQ calibration, disabled PySR (`use_pysr=False`), and a partially static `app.py`.
- **Repaired**:
  1. Vectorized `SiCMOSFETSimulator` assembly + cached LU mechanical solver (`>4x` faster MMS suite), added full plane-strain $\sigma_{zz}$ & stress tensor outputs, implied Poisson space-charge diagnostic (`eps_r`), electrical power consistency check, and interior continuity/force residuals.
  2. Repaired `hybrid` and `staged` discovery via free-BC Stage A targeting + Adam warm-start + L-BFGS (`max_eval=10`) polish (`hybrid` unseen NRMSE improved from `13.22%` $\to$ `1.84%`; `joint` achieved `0.43%`).
  3. Isolated `PySR` in `src/aimed/pysr_worker.py` (eliminating `torch`-before-`juliacall` conflict) and executed it in both discovery and closed-loop OED.
  4. Removed ad-hoc `1.35x` UQ interval inflation and scaled `standard` calibration to 12 trials $\times$ 5 members across `50/80/90/95%` nominal levels.
  5. Fixed `tests/test_phase1.py` Windows `np.load` file-handle lock.
- **Newly Built**:
  - `src/aimed/models.py`: Complete **Model A (`FULL`)**, **Model B (`BASELINE`, `TEMPERATURE_ONLY`, `STRESS_ONLY`, `NO_INTERACTION`, `CONSTANT_PROPERTY`)**, `AI_DISCOVERED`, `COUPLING_GRAPH`, `run_simulation()`, and `compare_model_a_vs_b()`.
  - True nonlinear 1D re-optimized **profile likelihoods** (`identifiability.py`), variational **sensor-assimilated hidden-field reconstruction** across Experiments A/B/C (`hidden_fields.py`), **6-decoy constraint ablation** (`constraints.py`), **5-policy OED** + checkpointed **closed-loop rediscovery** (`active_oed.py`, `closed_loop.py`), **3-physics independent SciPy solver** (`IndependentSiCSolver` in `validation.py`), full **9-page live Streamlit + Plotly UI** (`app.py`), `results_final/` structured directory, and 13 documentation files.

---

## 2. Verified Numerical Results (`results_final/reports/final_report.json`)

### Model A & Model B Comparison (`standard`, `9x9`, `3` steps, `picard=2`)
- **Model A (`FULL`)**: `mu/mu0 = -0.12*sigma*theta + 0.35*sigma - 0.45*theta + 1`, `converged = True`, `final_id_nd = 0.5673`.
- **Model B Variants vs. Model A** (`fair_comparison_verified = True`):
  - `NO_INTERACTION`: `1.45%` $I_d$ NRMSE
  - `STRESS_ONLY`: `6.63%` $I_d$ NRMSE
  - `BASELINE` / `TEMPERATURE_ONLY`: `17.92%` $I_d$ NRMSE (`31.44%` on unseen high-regime `test_idx`)
  - `CONSTANT_PROPERTY`: `26.82%` $I_d$ NRMSE

### AI Discovery (`1%` noise, planted truth `1 - 0.45*theta + 0.35*sigma - 0.12*theta*sigma`)
- **`joint`**: `-0.0792*sigma*theta + 0.3463*sigma - 0.4273*theta + 1.0007` (**`0.21%` train, `0.43%` unseen test NRMSE**, `1.00/1.00` precision/recall; `a1=5.86%, a2=1.12%, a3=35.20%` rel error; PySR: `0.3396*sigma - 0.3396*theta + 0.9930`).
- **`hybrid`**: `0.1122*sigma*theta + 0.3129*sigma - 0.3484*theta + 0.9905` (**`0.88%` train, `1.84%` unseen test NRMSE**, `1.00/1.00` precision/recall; PySR: `0.3226*sigma - 0.4219*theta + 0.9969`).
- **`staged`**: `1.32%` train, `14.43%` unseen test NRMSE, `1.00/1.00` precision/recall.
- **Good-fit, wrong-equation**: `1.15%` train NRMSE, `4.62%` unseen NRMSE, `0.50` recall (`good_fit_wrong_equation = True`).

### Identifiability, Confounding, Hidden Fields & Uncertainty
- **Structural ODE Rank**: `passive_rank = 2/3` vs. `active_rank = 3/3`.
- **True Nonlinear Profile Bounds (95%)**: `a1: [-0.4952, -0.3555]`, `a2: [0.3382, 0.3630]`, `a3: [-0.1710, -0.0108]` (`Partially identifiable` on `a3`).
- **3-Way Confounding**: `stress_mobility` (`0.46%`) separated from `temp_mobility` (`4.54%`) and `temp_contact` (`10.63%`) (`margin = 4.08%`).
- **Hidden Fields**: Exp A `< 2e-15` rel error; Exp B (`4` sensors) `theta` NRMSE `7.49%`, `sigma_h` NRMSE `15.10%`, `a1` err `0.47%`, `a2` err `5.50%`, `a3` err `58.11%` (`insufficient information`); Exp C (`1` sensor) `a3` err `129.6%` (`insufficient information`).
- **Bootstrap Ensemble (`5` members, multi-seed PySR)**: Term freqs `1: 1.0, theta: 1.0, sigma: 1.0, theta*sigma: 0.80`; 5 PySR equations extracted.
- **Calibration (`12` trials $\times$ `5` members)**: Raw quantile 90% coverage `58.3%/50.0%/58.3%`; Gaussian 90% coverage `75.0%/83.3%/66.7%` (95% Gaussian `83.3%/91.7%/83.3%`).

### Active OED, Closed Loop, Independent Validation & Generalization
- **OED Policies (`25%` rel SE target)**: D-optimal = `3`, Model-discrimination = `3`, Random = `4`, Grid = `9`, Passive = `9` (10%-noise passive failure case: `93.29%` max rel SE).
- **Closed Loop (`4` iterations)**: `a3` CR SE dropped **8.05x** (`0.2360 -> 0.1048 -> 0.0342 -> 0.0293`); FIM condition number `3040.1 -> 7305.9` (non-monotonic intermediate step) `-> 844.0 -> 754.1`.
- **Level-2 Independent 3-Physics Solver (`IndependentSiCSolver`)**: **`0.55%`** unseen NRMSE on `9x9` (`0.56%` on `11x11`), vs. Model B `30.5%–31.9%`.
- **Level-3 Real Device**: `real_data_validated = False` (synthetic `demo01` CSV template only).
- **Generalization**: Interpolation `0.27%`; High-$V_{\text{ds}}$ (`18V`) `0.43%`; High-$T_{\text{amb}}$ (`400K`) `1.12%`; Combined (`18V, 390K, clamped+45MPa`) **`3.84%`** (Model B `232.12%`); Geometry/BC transfer `0.52%`; Mesh refinement `0.57%`; `float32` vs `float64` diff `1.13e-6`.

---

## 3. Exact Completion Matrix

| Component | Implementation | Testing | Integration | Evidence | Completion |
| --- | --- | --- | --- | --- | --- |
| **Model A** | `models.py`, `simulator.py` | 6 simulator + 4 model tests | `pipeline.py`, `app.py` | `results_final/model_A/`, MMS $O(h^2)$ | **COMPLETE AND VERIFIED** |
| **Model B** | `models.py` (B, B1–B4) | `test_aimed_models.py` | `pipeline.py`, `app.py` | `results_final/model_B/`, `model_a_vs_b.json` | **COMPLETE AND VERIFIED** |
| **Discovery** | `discovery.py`, `pysr_worker.py` | 5 Stage-1 tests (incl. PySR) | `pipeline.py`, `app.py` | `results_final/discovery/discovery_results.json` | **COMPLETE AND VERIFIED** |
| **Identifiability** | `identifiability.py`, `confounding.py`, `hidden_fields.py` | 3 Stage-2 tests | `pipeline.py`, `app.py` | `identifiability.json`, `hidden_fields.json` | **COMPLETE AND VERIFIED** |
| **Uncertainty** | `uncertainty.py` | `test_uncertainty_bootstrap_multilevel_calibration` | `pipeline.py`, `app.py` | `uncertainty_calibration.json` (12 trials $\times$ 5 members) | **IMPLEMENTED, NEEDS STRONGER VALIDATION** |
| **Active OED** | `active_oed.py`, `closed_loop.py` | 2 Stage-3 tests | `pipeline.py`, `app.py` | `oed_results.json`, `closed_loop_trajectory.json` | **COMPLETE AND VERIFIED** |
| **Validation** | `validation.py`, `generalization.py` | 2 Stage-3 tests | `pipeline.py`, `app.py` | L1 `0.61%`, L2 `0.55%`, L3 `real_data_validated=False` | **BLOCKED BY EXTERNAL DATA OR RESOURCES** *(Level 3 real data missing; Level 1–2 complete)* |
| **Application** | `app.py` (9 pages) | `test_streamlit_app_smoke` (`AppTest`) | Live `aimed.*` + `results_final/` | Smoke pass + syntax verified | **COMPLETE AND VERIFIED** |

---

## 4. Environment & Execution Commands
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[symbolic,ml,dev,app]"
python -m unittest discover -s tests -v
python -m aimed.pipeline --profile standard --output results_final --pysr
streamlit run app.py
```
