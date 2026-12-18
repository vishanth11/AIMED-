# ACTIVE EXPERIMENT DESIGN — OED & Closed-Loop Rediscovery

## 1. Selection Criteria (`src/aimed/active_oed.py`)
Candidates (`change_voltage`, `change_ambient`, `change_mechanical`, `add_sensor` at max model-disagreement node, `add_displacement`) are ranked by:
$$\text{score}(x) = \left[\log\det(F_{\text{cur}} + F(x) + \lambda I) - \log\det(F_{\text{cur}} + \lambda I)\right] + 0.25\log\left(1 + 100\,\text{disc}(x)\right)$$

## 2. Policy Benchmark (`results_final/active_oed/oed_results.json`, 25% Relative SE Target)
| Policy | Experiments to Target | Initial Max Rel SE (1 exp) | Final Max Rel SE |
| --- | ---: | ---: | ---: |
| **D-optimal** | **3** | 44.7% | 8.47% |
| **Model Discrimination** | **3** | 129.3% | 8.47% |
| **Random** | 4 | 14,480% | 8.47% |
| **Grid** | 9 | 15,545% | 8.47% |
| **Passive-only** | 9 (never hits `< 25%` at 10% noise) | 15,545% | 9.33% (at 1% noise) |

- **Failure Case**: At `10%` noise with passive-only (`free` BC) data, max relative SE is `93.29%` (`failure_case_identifiable = False`).

## 3. Closed-Loop Trajectory (`results_final/closed_loop/closed_loop_trajectory.json`)
Starting from 3 passive correlated experiments (`joint` + `PySR` enabled at every step, with JSON checkpointing):

| Iter | Exps | FIM Cond # | `a3` CR SE | `a3` Status | Recommended Next Experiment |
| ---: | ---: | ---: | ---: | --- | --- |
| 0 | 3 | 3040.09 | 0.2360 | `Non-identifiable` | `Add displacement + stress-coupled sweep (12V, clamped+35MPa)` |
| 1 | 4 | 7305.95 *(non-monotonic jump)* | 0.1048 | `Partially identifiable` | `Change ambient T (8V, Tamb=370K, free)` |
| 2 | 5 | 844.03 | 0.0342 | `Partially identifiable` | `Change voltage (14V, Tamb=300K, free)` |
| 3 | 6 | **754.10** | **0.0293** | `Non-identifiable` *(rel SE 60.2% as `a3` est shifted)* | — |

Notice that `a3` Cramér-Rao SE dropped **8.05x** (`0.2360 -> 0.0293`) across 4 iterations, while intermediate FIM condition number exhibited realistic non-monotonic behavior (`3040 -> 7306 -> 844 -> 754`) as the local linearization point updated.
