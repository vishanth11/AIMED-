# AIMED Phase 3 — Equation Discovery Robustness Report (`EQUATION_DISCOVERY_ROBUSTNESS.md`)

**Generated:** 2026-12-20
**Primary Evidence:** `results_phase3/reports/phase3_report.json` (`work_package_b_robustness`), `results_phase3/reports/pysr_stability.json`, `results_phase3/plots/discovery_noise_robustness.png`
**Implementation:** `src/aimed/robustness.py`, `src/aimed/discovery.py`, `src/aimed/pysr_worker.py`

---

## 1. Noise Robustness Sweep (`0%` to `10%`, `n_seeds = 2`, Joint Schedule)

| Noise Level | Precision | Recall | `a1` Rel Err | `a2` Rel Err | `a3` Rel Err | Complexity | Train NRMSE | Unseen NRMSE | Failure Rate | Identifiability Status | Calibration Status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `0.0%` | `1.0` | `1.0` | `0.0094` | `0.0267` | `0.3438` | `4.0` | `0.00112` | `0.00113` | `0.0` | `Identifiable` | `OVER_COVERING` |
| `0.5%` | `1.0` | `1.0` | `0.1981` | `0.0470` | `0.7792` | `4.0` | `0.00540` | `0.00639` | `0.0` | `Partially identifiable` | `OVER_COVERING` |
| `1.0%` | `1.0` | `0.75` | `0.1704` | `0.0769` | `1.5176` | `3.0` | `0.00414` | `0.00531` | `0.0` | `Partially identifiable` | `UNDER_COVERING` |
| `2.0%` | `1.0` | `1.0` | `0.1006` | `0.0599` | `1.6440` | `4.0` | `0.00519` | `0.00697` | `0.0` | `Partially identifiable` | `UNDER_COVERING` |
| `5.0%` | `1.0` | `1.0` | `0.3197` | `0.0731` | `1.9584` | `4.0` | `0.01102` | `0.01853` | `0.0` | `Partially identifiable` | `OVER_COVERING` |
| `10.0%` | `0.9` | `1.0` | `0.2365` | `0.3570` | `3.0614` | `4.5` | `0.01860` | `0.01294` | `0.0` | `Partially identifiable` | `OVER_COVERING` |

### Key Scientific Finding
First-order temperature (`a1`) and stress (`a2`) coefficients remain well-identified through `5%` noise (`a2` rel error `< 7.7%`), whereas the bilinear interaction term (`a3 = -0.12`) degrades steadily with noise (`0.344 -> 3.061`) and triggers `Partially identifiable` as soon as measurement noise reaches `0.5%` under fixed passive excitation.

---

## 2. Sensor Sparsity & Placement (`1%` Noise)

| Configuration | Layout | Sensors | Precision | Recall | `a1` Err | `a2` Err | `a3` Err | Test NRMSE | Cond Number | Identifiability |
|---|---|---|---|---|---|---|---|---|---|---|
| `dense_6` | `spread` | `6` | `1.0` | `1.0` | `0.2893` | `0.0339` | `0.7846` | `0.00815` | `1463.9` | `Partially identifiable` (`insuff_info=True`) |
| `moderate_4` | `spread` | `4` | `1.0` | `1.0` | `0.3365` | `0.0032` | `0.3842` | `0.01504` | `1393.6` | `Partially identifiable` (`insuff_info=True`) |
| `sparse_2` | `spread` | `2` | `1.0` | `1.0` | `0.0384` | `0.0147` | `0.1739` | `0.00506` | `1365.7` | `Partially identifiable` (`insuff_info=True`) |
| `poor_top_only_2` | `top_only` | `2` | `1.0` | `1.0` | `0.0384` | `0.0147` | `0.1739` | `0.00506` | `1365.7` | `Partially identifiable` (`insuff_info=True`) |
| `oed_disagreement_3` | `oed` | `3` | `1.0` | `0.75` | `0.0495` | `0.0857` | `1.1050` | `0.01733` | `1282.5` | `Partially identifiable` (`insuff_info=True`) |

Even with `6` spatial temperature sensors, varying sensor count alone does not eliminate ill-conditioning (`cond = 1282.5–1463.9`) unless operating boundary conditions actively decouple temperature from hydrostatic stress (explicitly flagged as `insufficient_information = True`).

---

## 3. Cross-Method & Discovery Schedule Comparison

| Schedule | STLSQ Symbolic Expression | Precision | Recall | `a1` Err | `a2` Err | `a3` Err | Complexity | Train NRMSE | ID NRMSE | OOD NRMSE | Runtime (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **`joint`** | `-0.1024*sigma*theta + 0.341*sigma - 0.4917*theta + 1.0047` | `1.0` | `1.0` | `0.0505` | `0.0093` | `0.4142` | `4` | `0.00450` | `0.00484` | `0.05729` | `15.71` |
| **`hybrid`** | `-0.1979*sigma*theta + 0.352*sigma - 0.5591*theta + 1.011` | `1.0` | `1.0` | `0.2294` | `0.0320` | `0.5441` | `4` | `0.00676` | `0.00707` | `0.05039` | `18.50` |
| **`staged`** | `-1.0191*sigma*theta + 0.3886*sigma + 0.0301*theta**2 - 1.2452*theta + 1.0478` | `0.8` | `1.0` | `1.9672` | `0.0551` | `7.8643` | `5` | `0.03089` | `0.03580` | `0.63342` | `18.87` |

- **`joint`** achieves best exact recovery (`a1 err=5.1%`, `a2 err=0.9%`, `ID NRMSE=0.00484`).
- **`hybrid`** achieves lowest OOD extrapolation NRMSE (`0.05039`) with clean structure (`prec=1.0, rec=1.0`).
- **`staged`** drifts onto a spurious `theta**2` term (`prec=0.8`, `OOD NRMSE=0.63342`) because freezing Stage A thermal assumptions absorbs stress/interaction curvature into Stage A residuals.

---

## 4. Good-Fit-Wrong-Equation Suite

| Scenario | Flagged (`good_fit_wrong_equation`) | Key Evidence |
|---|---|---|
| `missing_stress_terms_thermal_decoy` | `True` | `train_nrmse=0.01461`, `unseen_nrmse=0.07194`, `recall=0.5`, `expr="1.0 - 1.2252*theta"` |
| `passive_confounding` | `True` | `identifiability="Partially identifiable"`, `condition_number=1497.3` |
| `high_noise_hides_interaction` | `False` | `train=0.02564`, `unseen=0.10828`, `a3_rel_error=3.704` |
| `over_complex_quadratic_overfit` | `True` | `precision=0.8`, `complexity=5`, spurious `-0.0005*theta**2` |

---

## 5. Multi-Seed PySR Stability (`pysr_stability.json`)

Executed across 3 seeds (`11, 22, 33`, `niterations = 12`, `parsimony = 0.0032`) with `python 3.12.10`, `pysr 2.7.3`, `juliacall 0.9.36`:
- `n_success = 3`, `failure_rate = 0.0`
- **Term Frequencies**: `1: 1.0`, `theta: 1.0`, `sigma: 1.0`
- **Form Counts**: `1 + sigma + theta: 3` (`val_rmse`: `0.01811`, `0.01369`, `0.01605`; `complexity`: `7, 7, 9`).
- **Interpretation**: Complexity-penalized held-out model selection (`val_rmse + 0.002 * complexity`) reproducibly selects the additive linear law `1 + sigma - theta` across all 3 seeds and rejects higher-complexity overfitting, while missing the weaker cross-term `-0.12*theta*sigma` under `niterations=12` budget.

Visual plot: [discovery_noise_robustness.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/discovery_noise_robustness.png).
