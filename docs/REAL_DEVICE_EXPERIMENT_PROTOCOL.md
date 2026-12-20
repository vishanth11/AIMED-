# AIMED Phase 4 — Future Laboratory Electro-Thermo-Mechanical Experiment Protocol (`REAL_DEVICE_EXPERIMENT_PROTOCOL.md`)

**Generated:** 2026-12-20
**Evidence Source:** `results_phase4/reports/phase4_report.json` (`future_lab_oed_protocol`)
**OED Engine:** `src/aimed/active_oed.py`, `src/aimed/phase4_pipeline.py`

---

## 1. Experimental Questions & Mechanism Separation

To advance beyond Phase 4 public subsystem evidence (`real_data_validated = false`) to full electro-thermo-mechanical identification of $(a_1, a_2, a_3)$, a physical lab campaign must decouple:
1. **Temperature-driven phonon mobility ($a_1 \theta$)** vs **Self-heating bias dependence**.
2. **Piezo-resistive / hydrostatic-stress mobility ($a_2 s$)** vs **CTE thermal mismatch strain** when $T$ and $\sigma_h$ co-vary.
3. **Cross-interaction ($a_3 \theta s$)**, **contact resistance ($R_c(T)$)**, and **heatsink boundary conductance ($h_{\text{eff}}$)**.

---

## 2. OED Policy Efficiency & Safe 4H-SiC Bounds

Using AIMED's reduced 4H-SiC active OED benchmark (`SAFE_SIC_OPERATING_LIMITS`: $V_{ds} \in [0, 20]\,\text{V}$ conduction cell, $V_{gs} \in [4, 18]\,\text{V}$, $T_{\text{amb}} \in [250, 420]\,\text{K}$, mechanical traction $\le 60\,\text{MPa}$):

| Policy | Experiments to Target (`max_rel_se < 0.25`) | Notes |
|---|---|---|
| **D-optimal** | **`2`** | Maximizes $\log\det(F + \lambda I)$ across $(a_1, a_2, a_3)$ |
| **A-optimal** | **`2`** | Minimizes average parameter variance $\operatorname{tr}((F + \lambda I)^{-1})$ |
| **Model Discrimination** | `4` | Maximizes output separation between competing thermal vs stress laws |
| **Random** | `4` | Unstructured sampling |
| **Fixed Grid** | `10` | Uniform grid sweep |
| **Passive Only** | `10` (fails at `10%` noise: `max_rel_se = 1.258`) | Cannot break thermal-stress collinearity under free-side BCs |

---

## 3. Ranked Next Laboratory Experiments (Predicted FIM Gain Only — Not Yet Executed)

| Rank | Recommended Experiment | Target Terms | Predicted `D-opt` Gain | Required Bench Sensors & Equipment | Safety & Fallbacks |
|---|---|---|---|---|---|
| 1 | **`Add displacement + stress-coupled sweep (12V, clamped+35MPa)`** | `a1, a2, a3` | `+5.696` | 4-wire Kelvin SMU + IR camera / K-type TCs + DIC or piezo strain rosette + four-point bending / clamp jig | Keep $\le 50\,\text{MPa}$ (<15% SiC fracture limit) & $T_j \le 400\,\text{K}$; fallback: CTE baseplate fixture |
| 2 | **`Change voltage (14V, Tamb=300K, free)`** | `a1, a2, a3` | `+5.415` | Precision Kelvin 4-wire $V_{ds}/I_d$ SMU | Steady $V_{ds} \le 16\,\text{V}$ or pulsed SOA $< 100\,\mu\text{s}$ |
| 3 | **`Add temperature sensor at max disagreement node`** | `a1, a2, a3` | `+5.158` | Micro-TC or FBG optical fiber near channel/source bond | Galvanic isolation from drain HV; fallback: $V_{th}/V_{sd}$ TSEP proxy |
| 4 | **`Change ambient T (8V, Tamb=370K, free)`** | `a1, a2, a3` | `+5.109` | Thermal chuck / liquid bath (`300–370 K`) + RTD | Soak $\ge 3\tau_{\text{th}}$, $T_{\text{amb}} \le 390\,\text{K}$ |
| 5 | **`Change mechanical constraint (10V, Tamb=300K, clamped+50MPa)`** | `a1, a2, a3` | `+2.955` (`E-opt = +65.78`) | 4-point die bending jig + load cell + strain gauge | Monitor resistance drift; keep $\le 50\,\text{MPa}$ |

---

## 4. Missing Laboratory Resources Required to Unblock Full Validation
1. Open-lid or bare-die 4H-SiC MOSFET mounted on a **controlled four-point mechanical bending stage** synchronized with Kelvin I-V sweeps.
2. Co-registered **IR / micro-thermocouple die temperature** and **surface strain / DIC displacement** measurements.
3. Exact physical chip dimensions ($L_{\text{drift}}, W_{\text{ch}}, t_{\text{ox}}$) and epi doping ($N_d$) from wafer lot specification.
