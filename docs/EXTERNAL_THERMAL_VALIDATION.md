# AIMED Phase 4 — External Thermal Subsystem Validation Report (`EXTERNAL_THERMAL_VALIDATION.md`)

**Generated:** 2026-12-20
**Primary Dataset:** `zenodo_20395811` (3.3 kV Mitsubishi Electric `FMF750DC-66A` SiC MOSFET Traction Converter Test Rig, DOI `10.30420/566541021`, `CC-BY-4.0`)
**Evidence Source:** `results_phase4/reports/phase4_report.json` (`thermal_validation`), `results_phase4/plots/external_thermal_trajectory.png`

---

## 1. Sensor Mapping & Observation Operator

- **Measured Quantities:** Average across `23` converter module thermocouples (`U1T1..W2T4`, `tc_mean_K` spanning `300.38–318.08 K` / `27.2–44.9 °C`; hotspot `tc_max_K` reaching `322.98 K` / `49.8 °C`), water coolant inlet (`Tw_AIn, Tw_CIn`, `298.97–300.39 K`), and 3-phase RMS electrical current $I_{\text{rms}}(t)$ (`1503 V` DC link).
- **Explicit Measurement Operator Distinction:** The thermal RC energy-balance rollout maps Joule heating proxy $I_{\text{rms}}(t)^2$ against measured coolant boundary rise $\Delta T_{\text{tc}}(t) = T_{\text{tc,mean}}(t) - T_{\text{coolant}}(t)$ via:
  $$\Delta T_{k+1} = \Delta T_k e^{-\Delta t/\tau_{\text{th}}} + \left(\alpha_{\text{heat}} I_{\text{rms}, k}^2 + q_{\text{bias}}\right)\left(1 - e^{-\Delta t/\tau_{\text{th}}}\right)$$
  Because `U1T1..W2T4` measure **module/heatsink thermocouple temperatures** rather than internal 2D semiconductor die junction temperature $T_j$, this subsystem check validates package/cooling boundary dynamics rather than internal 2D wafer self-heating fields.

---

## 2. Chronological Train / Calibration / Held-Out Unseen Results

| Partition | Rows | RMSE (`K`) | MAE (`K`) | NRMSE | Bias (`K`) | 90% Conformal Coverage / Half-Width |
|---|---|---|---|---|---|---|
| **Train (`0–50%`, `0–310 s`)** | `311` | `3.965` | `3.329` | `0.2240` | `+0.019` | — |
| **Calibration (`50–70%`, `310–434 s`)** | `124` | `3.766` | `3.226` | `0.2652` | `+0.332` | — |
| **Held-Out Test (`70–100%`, `435–621 s`)** | `187` | **`3.621`** | **`3.088`** | **`0.2382`** | **`+1.671`** | **`85.03%`** (`CI=[0.792, 0.894]`), `±5.585 K` |

### Identified Boundary Parameters & Identifiability
- Thermal time constant $\hat{\tau}_{\text{th}} = 6.202\,\text{s}$
- Effective Joule heating gain $\hat{\alpha}_{\text{heat}} = 8.563 \times 10^{-6}\,\text{K}/\text{A}^2$
- Ambient/offset $q_{\text{bias}} = 6.121\,\text{K}$
- Fisher condition number: `95.35` (`bc_identifiable = True`)

---

## 3. Classification Verdict & Physical Diagnosis

- **Status Assigned:** **`THERMAL_PARTIAL`** (`real_data_validated = false`).
- **Why `THERMAL_PARTIAL` (honest assessment):** Although boundary parameters are identifiable (`cond = 95.35`) and long-horizon test tracking reproduces the cyclic mission-profile temperature cadence ([external_thermal_trajectory.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/plots/external_thermal_trajectory.png)), a single-time-constant RC conduction model leaves `3.62 K` residual RMSE (`+1.67 K` drift bias in cooling tail) because switching losses ($V_{dc} f_{sw} E_{sw}$), multi-phase spatial lag across 23 thermocouples, and variable water-flow dynamics are omitted.
