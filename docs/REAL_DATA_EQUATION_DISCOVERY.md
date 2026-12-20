# AIMED Phase 4 — Real-Data Equation Discovery & Identifiability Report (`REAL_DATA_EQUATION_DISCOVERY.md`)

**Generated:** 2026-12-20
**Evidence Source:** `results_phase4/reports/phase4_report.json` (`real_data_discovery`)
**Implementation:** `src/aimed/external_validation.py` (`evaluate_real_data_discovery`), `src/aimed/hidden_fields.py`, `src/aimed/identifiability.py`

---

## 1. Observation Model Audit for Public SiC Datasets

| Dataset | Directly Observed | Condition Variables | Latent / Unobserved Fields | Discovery Scope Allowed |
|---|---|---|---|---|
| **`zenodo_7238382`** | $R_{ds(on)}(T_j)$, $V_{th}(T_j)$, $I_d(V_{gs})$, DPT waveforms | $T_j \in [-48.7, 175]^\circ\text{C}$ | 2D channel $\mu(x,y)$, drift doping $N_d$, internal $\sigma_h(x,y)$ | Reduced scalar conductance law $G(T)/G(T_0)$ (`[25, 175]°C` only) |
| **`zenodo_20395811`** | $I_{\text{rms}}(t)$, $u_{dc}(t)$, 23 module TCs $T_{\text{tc}}(t)$, coolant $T_{\text{cool}}(t)$ | Time-varying traction load | Internal die $T_j(x,y)$, current density $J(x,y)$, stress $\sigma_h(x,y)$ | Lumped package energy balance $\Delta T(t)$ only |
| **`zenodo_24149337`** | $V_{DD}, I_D, R_g, T_j, E_{on}, E_{off}$ across 45 parts + 3.3 kV DPT | Static switching point set | Internal chip temperature field, mechanical package stress | Cross-vendor switching scaling & OOD shift only |

---

## 2. Candidate Equations Discovered from Real Observations

1. **Electrical Conductance Law (`zenodo_7238382`, `T >= 25 °C`):**
   - **Candidate Expression:** `1.0119 - 0.6050*theta - 0.4201*theta^2`, where $\theta = (T_K - 298.44)/298.44$
   - **Fit NRMSE:** `0.01387` (`1.39%` over `[25, 175] °C`)
   - **Fisher Condition Number:** `3711.91` (`1, theta, theta^2` monomial collinearity over `150 K` window)
   - **Achievement Level:** **`REAL_DATA_SUBSYSTEM_CANDIDATE`** (not an independently validated 2D semiconductor constitutive law)
2. **Thermal Package Energy Balance (`zenodo_20395811`, `0–621 s`):**
   - **Candidate ODE:** `d(DeltaT)/dt = (1/tau_th)*(alpha_heat*I_rms^2 + q_bias - DeltaT)`
   - **Identified Parameters:** $\hat{\tau}_{\text{th}} = 6.202\,\text{s}$, $\hat{\alpha}_{\text{heat}} = 8.563 \times 10^{-6}\,\text{K}/\text{A}^2$, `fisher_condition_number = 95.35`
   - **Held-Out Test RMSE:** `3.621 K`
   - **Achievement Level:** **`THERMAL_BOUNDARY_SUBSYSTEM_IDENTIFIED`**

---

## 3. Stress-Mobility Coupling Verdict (`a2`, `a3`)

- **`a2*sigma_h`**: **`NON_IDENTIFIABLE`** — zero mechanical strain/stress excitation or displacement measurements exist in any acquired public SiC dataset (`stress_discovery_allowed = False`).
- **`a3*theta*sigma_h`**: **`NON_IDENTIFIABLE`** — impossible to decouple interaction without synchronized $(T, \sigma_h)$ sweeps.
- **Hidden-Field Reconstruction Status:** `INSUFFICIENT_INFORMATION_FOR_INTERNAL_STRESS`. AIMED explicitly refuses to fabricate stress distributions from electrical/thermocouple logs alone.
