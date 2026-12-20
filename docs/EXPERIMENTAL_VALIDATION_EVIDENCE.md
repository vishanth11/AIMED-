# AIMED Phase 4 — Consolidated Experimental Validation Evidence Matrix (`EXPERIMENTAL_VALIDATION_EVIDENCE.md`)

**Generated:** 2026-12-20
**Canonical Run ID:** `phase4_external_validation`
**Machine-Readable Report:** [phase4_report.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/reports/phase4_report.json)

---

## 1. Separated Validation Evidence Hierarchy (Non-Interchangeable)

| Evidence Level | Scope & Dataset | Status Flag | Exact Key Result | Report Path |
|---|---|---|---|---|
| **Level 1 — Synthetic Digital Twin** | Coupled 2D 4H-SiC PyTorch PDE (`100` realizations, ID vs OOD conformal, OED) | **VALIDATED (`True`)** | ID 90% cov `97.44%`, OOD 90% cov `87.63%`, `D-opt` in `2` exps | [phase3_report.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/reports/phase3_report.json) |
| **Level 2 — Independent Numerical Solver** | `IndependentSiCSolver` harmonic FVM + SciPy Navier-Cauchy elasticity | **VALIDATED (`True`)** | Cross-solver regime parity preserved untouched | [final_report.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_final/reports/final_report.json) |
| **Level 3A — Public Electrical Subsystem** | `zenodo_7238382` ($R_{ds(on)}(T_j)$, $V_{th}(T_j)$, $I_d(V_{gs})$) | **`electrical_real_data_validated = True`** (`25–175°C` static curve only) | Warm zero-shot `1-0.45θ` `RMSE=0.0827`; calibrated `145–175°C` `RMSE=0.0170` (`rel_rmse=2.6%`); cold OOD `<25°C` `RMSE=0.1413` (`0%` linear cov) | [phase4_report.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/reports/phase4_report.json) |
| **Level 3B — Public Thermal Subsystem** | `zenodo_20395811` (3.3 kV traction converter `fr06final`, `622` synced steps) | **`thermal_status = THERMAL_PARTIAL`** | Held-out `70–100%` `RMSE=3.621 K`, `NRMSE=0.2382`, $\hat{\tau}_{\text{th}}=6.20\,\text{s}$, `90% cov=85.0%` (`cond=95.35`) | [phase4_report.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/reports/phase4_report.json) |
| **Level 3C — Public OOD & Cross-Vendor Shift** | `zenodo_7238382` + `zenodo_24149337` (45 commercial parts + 3.3 kV Lab DPT) | **EVALUATED (`OUT_OF_DISTRIBUTION` Abstention Active)** | Cold detector `Prec=1.00, Rec=0.893`; `3.3 kV` Lab DPT `100%` flagged OOD (`cov=66.7%`, guarantee abstained) | [phase4_report.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/reports/phase4_report.json) |
| **Level 4 — Full Real-Device Multi-Physics** | Simultaneous electrical + 2D thermal + internal mechanical stress ($\sigma_h$) | **`real_data_validated = False` (`BLOCKED`)** | Zero public or local datasets include synchronized stress/strain excitation (`a2, a3` non-identifiable) | [REAL_DEVICE_EXPERIMENT_PROTOCOL.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/REAL_DEVICE_EXPERIMENT_PROTOCOL.md) |

---

## 2. Generated Visual Verification Plots

- [external_electrical_conductance.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/plots/external_electrical_conductance.png) — Static conductance calibration (`25–175°C`) vs sub-zero freeze-out breakdown (`-48.7–25°C`).
- [external_thermal_trajectory.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/plots/external_thermal_trajectory.png) — 621-second traction converter thermocouple vs coolant transient rollout (`THERMAL_PARTIAL`).
- [ood_regime_shift_coverage.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/plots/ood_regime_shift_coverage.png) — Empirical `90%` conformal coverage drop across temperature, manufacturer, and `3.3 kV` voltage shifts.
