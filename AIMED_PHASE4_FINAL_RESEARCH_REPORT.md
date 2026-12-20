# AIMED Phase 4 — Public Experimental Validation & Out-of-Distribution Scientific Evaluation Report

**Project:** Active Identifiability-Aware Multi-Physics Equation Discovery (AIMED)
**Date:** 2026-12-20
**Run ID:** `phase4_external_validation` ([phase4_report.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/reports/phase4_report.json))

---

## 1. Executive Summary & Scientific Progression

Phase 4 moved AIMED from synthetic digital-twin (`Level 1`) and independent SciPy FVM (`Level 2`) verification onto real, independently licensed public Silicon Carbide (SiC) MOSFET datasets while strictly preserving scientific honesty regarding subsystem vs full multi-physics validation boundaries:

```text
Level 1: Synthetic 2D Twin (Phase 3, 100 realizations)         -> VALIDATED (True)
Level 2: Independent SciPy FVM/Elasticity (results_final)      -> VALIDATED (True)
Level 3A: Public Electrical Subsystem (Zenodo 7238382)         -> VALIDATED_STATIC_25_175C (True)
Level 3B: Public Thermal Subsystem (Zenodo 20395811)           -> THERMAL_PARTIAL (3.62 K RMSE)
Level 3C: Public OOD & Cross-Vendor Shift (Zenodo 7238382/24149337) -> EVALUATED (OUT_OF_DISTRIBUTION Abstention)
Level 4: Real Electro-Thermo-Mechanical Device (sigma_h + T + I) -> BLOCKED (real_data_validated = False)
```

---

## 2. Public Datasets Discovered, Acquired, and Excluded

Detailed suitability matrix: [PUBLIC_DATASET_DISCOVERY_REPORT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/PUBLIC_DATASET_DISCOVERY_REPORT.md).

| Dataset ID | Source / DOI | Licence | Raw Access Outcome | Local Checksummed Size | Role in Phase 4 |
|---|---|---|---|---|---|
| **`zenodo_20395811`** | Zenodo (`10.30420/566541021`) | `CC-BY-4.0` | **Downloaded** (`Mission_profile_RAW_data.zip` + figs) | `19.06 MB` | Thermal subsystem & mission profile (`622` synced 1 Hz steps) |
| **`zenodo_7238382`** | Zenodo (`10.5281/zenodo.7238382`) | `CC-BY-4.0` | **Downloaded** (`SiC_MOSFET_Model.zip`) | `958 KB` | Electrical conductance $G(T)$, $V_{th}(T)$, ZTC & cold OOD shift |
| **`zenodo_24149337`** | Zenodo (`10.5281/zenodo.24149337`) | `CC-BY-4.0` | **Downloaded** (`SiC_MOSFET_SwitchingLoss_Reproducibility_v3.3.zip`) | `2.99 MB` | 45 commercial devices (6 mfrs) + 27 3.3 kV Lab DPT OOD shift |
| **`dryad_k98sf7mk9`** | Dryad (`10.5061/dryad.k98sf7mk9`) | `CC0-1.0` | **Blocked (`HTTP 401 Unauthorized`)** | Metadata only | Indexed (`6.5 kV` immersion cooling) |
| **`dryad_2rbnzs84t`** | Dryad (`10.5061/dryad.2rbnzs84t`) | `CC0-1.0` | **Blocked (`HTTP 401`)** + `8.60 GB` | Metadata only | Indexed (`10 kV` liquid cooler) |
| **`strathclyde_87b585f9`** | Strathclyde (`10.15129/87b585f9...`) | `CC-BY-4.0` | **Blocked (`HTTP 403` anti-bot challenge)** | Metadata only | Indexed (`20 mK – 300 K` cryogenic freeze-out) |
| **`zenodo_14886776`** | Zenodo (`14886776`) | `None` | **Abstract PDF only** (`12.6 KB`) | None | Marked `UNSUITABLE` (`NOT_CONFIRMED`) |
| **`zenodo_15348680`** | Zenodo (`15348680`) | `CC-BY-4.0` | Metadata inspected | None | Excluded (`3C-SiC` film coupon, non-MOSFET) |

---

## 3. Ingestion Adapters & Quality Verification

- Implemented `ExperimentalDatasetAdapter` subclasses in `src/aimed/external_adapters.py` (`Zenodo20395811Adapter`, `Zenodo7238382Adapter`, `Zenodo24149337Adapter`) preserving raw archives untouched and recording `source_column`, `original_unit`, `converted_unit`, and `conversion_rule` for every conversion (`degC -> K`, `mOhm -> Ohm`).
- Quality counts verified: `zenodo_20395811` (`622` accepted, `0` rejected, monotonic `0–621 s`), `zenodo_7238382` (`579` accepted, `253` blank XLSX rows logged), `zenodo_24149337` (`308` accepted: `281` 45-device + `27` Lab DPT, `2` `training_use=NO` conflict rows logged). See [EXTERNAL_DATASET_INGESTION.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/EXTERNAL_DATASET_INGESTION.md).

---

## 4. Electrical, Thermal & OOD Findings

1. **Electrical Subsystem (`zenodo_7238382`):**
   - Zero-shot AIMED synthetic law `1 - 0.45*theta` yields `RMSE = 0.0827` (`rel_rmse = 10.0%`) across `[25, 175] °C`, compared to `(T/T0)^(-1.6)` (`RMSE = 0.1102`, `rel_rmse = 13.4%`).
   - Calibrating the reduced slope (`1.0243 - 0.7803*theta`) achieves **`RMSE = 0.0170` (`rel_rmse = 2.60%`, `100%` 90% coverage)** on held-out elevated `[145, 175] °C`, earning `electrical_real_data_validated = True` strictly for static warm conductance.
   - Extrapolating below `25 °C` (`-48.7 to 25 °C`) breaks down completely (`0.0%` linear coverage, `RMSE = 0.1413`) because threshold voltage shifts (`Vth: 3.08 V -> 2.26 V`) and incomplete ionization reverse the conductance slope below room temperature ([external_electrical_conductance.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/plots/external_electrical_conductance.png)).
2. **Thermal Subsystem (`zenodo_20395811`):**
   - Chronological rollout across `622 s` identifies $\hat{\tau}_{\text{th}} = 6.202\,\text{s}$, $\hat{\alpha}_{\text{heat}} = 8.563 \times 10^{-6}\,\text{K}/\text{A}^2$ (`cond = 95.35`, `bc_identifiable = True`) with held-out `70–100%` test `RMSE = 3.621 K`, `NRMSE = 0.2382`, `90% cov = 85.0%` ([external_thermal_trajectory.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/plots/external_thermal_trajectory.png)), earning **`THERMAL_PARTIAL`**.
3. **Out-of-Distribution Generalization & Abstention:**
   - Multi-signal OOD detection achieves `Precision = 1.00, Recall = 0.893` on cold freeze-out shift (`3.6%` raw coverage flagged `OUT_OF_DISTRIBUTION`) and **`100%` flagging** on the `3.3 kV` NC State Lab DPT regime (`66.7%` coverage, `29.5%` rel RMSE, guarantee explicitly abstained), while cold-domain local recalibration restores `88.9%` coverage ([ood_regime_shift_coverage.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/plots/ood_regime_shift_coverage.png)).

---

## 5. Real-Data Equation Discovery & Future OED Plan

- Real-data sparse discovery yields `1.0119 - 0.605*theta - 0.4201*theta^2` (`NRMSE = 0.0139`) on `[25, 175] °C` scalar conductance and the 1st-order thermal RC ODE on `zenodo_20395811`, but **explicitly refuses** to infer stress coupling terms $(a_2, a_3)$ because no public dataset includes strain/stress excitation (`stress_discovery_allowed = False`, `real_data_validated = False`).
- Active OED (`future_lab_oed_protocol`) identifies `Add displacement + stress-coupled sweep (12V, clamped+35MPa)` as the highest `D-opt` experiment (`+5.696`), requiring `2` active steps (`D/A-optimal`) vs `4` (`random`/`discrim`) and `10` (`grid`/`passive`), and specifies hardware four-point bending, Kelvin SMU, and DIC/IR sensor requirements in [REAL_DEVICE_EXPERIMENT_PROTOCOL.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/docs/REAL_DEVICE_EXPERIMENT_PROTOCOL.md).

---

## 6. Backend, Frontend & Verification Summary

- Backend REST API (`backend/external_routes.py`) and React External Validation page (`#/external`, `aimed-frontend/src/ExternalValidation.tsx`) integrated and built cleanly (`npm.cmd run build` -> `✓ built in 676ms`, `0` errors).
- Live Playwright E2E suite (`aimed-frontend/tests/verify.mjs`): **`13/13 passed`**.
- Full Python verification (`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`): **`73/73 passed, 0 failed, 0 skipped` in `1093.026s`** (all 69 Phase 1–3 tests + 4 new Phase 4 tests in `tests/test_phase4_external.py`).
