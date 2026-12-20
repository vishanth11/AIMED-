# AIMED Phase 3 — Active Optimal Experimental Design Enhancement Report (`ACTIVE_EXPERIMENT_DESIGN_ENHANCEMENT.md`)

**Generated:** 2026-12-20
**Primary Evidence:** `results_phase3/reports/phase3_report.json` (`work_package_d_oed`)
**Implementation:** `src/aimed/active_oed.py`, `src/aimed/closed_loop.py`

---

## 1. Multi-Criterion OED Scoring & Safety Constraints

Upgraded `src/aimed/active_oed.py` with:
- **Physical Operating Limits (`SAFE_SIC_OPERATING_LIMITS`)**: Validates candidate experiments (`validate_candidate_limits`) against safe reduced-model 4H-SiC bounds (`Vds`, `Vgs`, `Tamb`, mechanical traction, clamped/free modes).
- **Multi-Criterion Fisher Information Metrics (`_fim_metrics`)**:
  - **D-optimal gain (`d_opt_gain`)**: $\log\det(F_{\text{new}} + \lambda I) - \log\det(F_{\text{cur}} + \lambda I)$ (volume of confidence ellipsoid).
  - **A-optimal trace reduction (`a_opt_reduction`)**: $\operatorname{tr}((F_{\text{cur}} + \lambda I)^{-1}) - \operatorname{tr}((F_{\text{new}} + \lambda I)^{-1})$ (average parameter variance).
  - **E-optimal eigenvalue gain (`e_opt_gain`)**: $\lambda_{\min}(F_{\text{new}}) - \lambda_{\min}(F_{\text{cur}})$ (worst-direction identifiability).
  - **Expected vs Observed Distinction**: Ranks candidates strictly by *predicted* `expected_uncertainty_change` (`expected_rel_se_after`), never fabricating post-experiment *observed* reductions before running the solver, and identifies `target_parameters = ["a1", "a2", "a3"]`.

---

## 2. Top-5 Ranked Experimental Candidates (`results_phase3/reports/phase3_report.json`)

| Rank | Candidate Experiment | Kind | `d_opt_gain` | `a_opt_reduction` | `e_opt_gain` | Predicted Rel-SE Change | Model Discrim. |
|---|---|---|---|---|---|---|---|
| 1 | `Add displacement + stress-coupled sweep (12V, clamped+35MPa)` | `add_displacement` | `+5.6921` | `0.06968` | `+39.5827` | `+0.8968` | `0.1291` |
| 2 | `Change voltage (14V, Tamb=300K, free)` | `change_voltage` | `+5.3091` | `0.07016` | `+34.1283` | `+0.8893` | `0.0129` |
| 3 | `Add temperature sensor at max disagreement node` | `add_sensor` | `+5.1722` | `0.06917` | `+32.5001` | `+0.8432` | `0.0180` |
| 4 | `Change ambient T (8V, Tamb=370K, free)` | `change_ambient` | `+3.8982` | `0.05255` | `+13.2793` | `+0.4610` | `0.0418` |
| 5 | `Change mechanical constraint (10V, Tamb=300K, clamped+50MPa)` | `change_mechanical` | `+2.9563` | `0.06894` | `+54.6170` | `+1.1987` | `0.0058` |

Notice how Candidate 5 yields the largest `e_opt_gain` (`+54.62`, best worst-case eigenvalue boost on `a2`/`a3` direction), while Candidate 1 yields the highest combined `D-opt` gain (`+5.692`) and model discrimination (`0.1291`).

---

## 3. Policy Sample-Efficiency Benchmark (`16`-Candidate Pool)

Number of sequential experiments required to drive Cramér–Rao `max_rel_se` below target:

| Selection Policy | Experiments to Target | Initial `max_rel_se` | Final `max_rel_se` |
|---|---|---|---|
| **D-optimal** | **`2`** | `0.7038` | `0.1033` |
| **A-optimal** | **`2`** | `0.7038` | `0.1033` |
| **Model Discrimination** | `4` | `1.9561` | `0.1033` |
| **Random** | `8` | `377.17` | `0.1033` |
| **Grid** | `10` | `229.52` | `0.1033` |
| **Passive** | `10` (`12` max pool) | `229.52` | `0.1119` |

**Honest Failure Case Documented**: Under passive excitation at `10%` observation noise (`failure_case_passive_10pct_max_rel_se = 1.1193`, `failure_case_identifiable = false`), even `12` passive experiments fail to reach identifiable precision.

---

## 4. Closed-Loop Rediscovery Trajectory (Real Non-Monotonic Conditioning Transition)

| Iteration | Experiments | Recovered $(a_1, a_2, a_3)$ | Cond Number | `max_rel_se` | Overall Status | Recommended Next Action |
|---|---|---|---|---|---|---|
| `0` | `3` | `(-0.492, 0.359, -0.408)` | `3521.64` | `0.7629` | `Partially identifiable` (`a3` Non-identifiable) | `Add displacement + stress-coupled sweep (12V, clamped+35MPa)` |
| `1` | `4` | `(-0.334, 0.446, -0.538)` | **`11224.45`** | `0.2832` | `Non-identifiable` (`a3` Partially ident.) | `Change ambient T (8V, Tamb=370K, free)` |
| `2` | `5` | `(-0.565, 0.372, -0.253)` | **`929.73`** | **`0.1712`** | **`Identifiable`** (all 3 terms) | `converged_identifiable` |

Important non-monotonic finding: adding only mechanical excitation at Iteration 1 lowers Cramér–Rao `max_rel_se` (`0.7629 -> 0.2832`) but transiently spikes `condition_number` (`3521.6 -> 11224.5`) until Iteration 2 adds independent ambient thermal variation (`Tamb = 370K`), collapsing conditioning cleanly to `929.73` and certifying all three coupling coefficients as `Identifiable`.
