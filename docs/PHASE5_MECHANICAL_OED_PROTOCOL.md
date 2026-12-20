# Phase 5 Mechanical Optimal Experimental Design (OED) Protocol

## 1. Human-Gated Safety-Bounded Ranking

`rank_mechanical_oed_experiments` (`src/aimed/stress_identifiability.py`) scores physical interventions on D-optimality ($\Delta \log\det F$), A-optimality ($\text{tr}(F^{-1})$ reduction), and nuisance-model discrimination, **subject to mandatory hard safety bounds** and human confirmation (`requires_researcher_approval = true`).

All gains carry explicit pre-measurement disclaimers: *"Predicted Fisher gain prior to hardware measurement; NOT experimentally achieved."*

## 2. Ranked Candidates (`results_phase5/reports/phase5_report.json`)

| Rank | Candidate ID | Conditions | Target Params | Feasible? | Predicted D-opt Gain | Model Discrimination |
|---|---|---|---|---|---:|---:|
| 1 | `E3_factorial_highT_4pb` | Heated chuck `375 K`, 4PB `+40 MPa`, DIC + IR + Kelvin | `a1, a2, a3` | `true` (`FEASIBLE_PENDING_LAB_REVIEW`) | **+13.1675** | **0.60** |
| 2 | `E2_isothermal_4pb_load` | Isothermal `300 K`, 4PB `+/-40 MPa`, pulsed 100 us I-V | `a2` | `true` (`FEASIBLE_PENDING_LAB_REVIEW`) | +13.1069 | 0.40 |
| 3 | `E5_clamped_torque_nuisance` | Controlled clamp torque `+25 MPa`, `330 K` | `a2, h_eff, Rc` | `true` (`FEASIBLE_PENDING_LAB_REVIEW`) | +12.1768 | 0.30 |
| 4 | `E1_thermal_chuck_unloaded` | Unclamped chuck sweep `300-375 K`, `0 MPa` | `a1` | `true` (`FEASIBLE_PENDING_LAB_REVIEW`) | +0.0168 | 0.00 |
| Filtered | `E_unsafe_overstress_check` | `+95 MPa` edge bending @ `450 K` | `a3` | **`false`** (`INFEASIBLE_EXCEEDS_SAFETY_LIMIT`) | `null` | `null` |

## 3. Why `E3` and `E2` Rank Highest

Running `E1` alone gives almost zero D-optimal gain (`+0.0168`) because pure thermal excitation leaves the $a_2 s$ and $a_3 \theta s$ columns practically rank-deficient relative to $\theta$. Adding orthogonal four-point bending (`E2` isothermal, followed by `E3` elevated-temperature cross-factorial) collapses parameter variance by over three orders of magnitude (`predicted_a_opt_reduction ~ 1000.0`) while keeping peak tensile load at `<= 40 MPa`, safely below SiC flexural screening bounds. `E5` explicitly guards against misinterpreting package heatsink clamping conductance ($h_{\text{eff}}$) or contact resistance ($R_c$) shifts as intrinsic channel piezoresistance.
