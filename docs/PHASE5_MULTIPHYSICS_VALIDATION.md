# Phase 5 Multi-Physics Validation Hierarchy and Honest Status Matrix

## 1. Granular Validation Flags (`results_phase5/reports/phase5_report.json`)

AIMED Phase 5 replaces any binary all-or-nothing badge with five explicit, machine-checked status flags:

| Flag | Value | Scientific Basis |
|---|---|---|
| `electrical_real_data_validated` | **`true`** | Calibrated static 4H-SiC conductance vs temperature verified on held-out `zenodo_7238382` (25–175 °C) |
| `thermal_real_data_validated` | **`false`** | `THERMAL_PARTIAL` on `zenodo_20395811`: module thermocouples only, `heldout_rmse_K = 3.6207 K`, lag-1 autocorr `0.9518` |
| `mechanical_real_data_validated` | **`false`** | `MECHANICAL_DATA_UNAVAILABLE`: zero public SiC MOSFET dataset supplies measured surface strain/displacement under independent loading |
| `coupled_real_data_validated` | **`false`** | `BLOCKED_MISSING_LAB_CAMPAIGN`: awaiting synchronized `E0–E5` hardware measurements |
| `real_data_validated` | **`false`** | Full electro-thermo-mechanical experimental validation remains unachieved until real `E0–E5` campaign completes |

## 2. Four-Level Evidence Summary

- **Level 1 (`level1_synthetic_digital_twin`)**: `validated = true` (`results_phase3/reports/phase3_report.json`).
- **Level 2 (`level2_independent_numerical`)**: `validated = true` (`results_final/reports/final_report.json`).
- **Level 3A (`level3a_public_electrical`)**: `validated = true` (`zenodo_7238382`).
- **Level 3B (`level3b_public_thermal`)**: `validated = false` (`THERMAL_PARTIAL`, `M1_Lumped_1RC_Joule`, `heldout_rmse_K = 3.6207`).
- **Level 3C (`level3c_public_mechanical`)**: `validated = false` (`MECHANICAL_DATA_UNAVAILABLE`).
- **Level 3D (`level3d_coupled_etm_experimental`)**: `validated = false` (`BLOCKED_MISSING_LAB_CAMPAIGN`).

## 3. Verification Requirement to Flip Full Hardware Validation

To legitimately advance `mechanical_real_data_validated`, `coupled_real_data_validated`, and `real_data_validated` to `true`, a future laboratory campaign must ingest real synchronized CSV/JSON observations through `/api/v1/experiments/campaigns/{campaign_id}/measurements` across `E0–E5` with `is_real_hardware = true`, non-missing DIC strain fields, non-zero mechanical excitation (`std(s) > 0.1`, `|corr(theta, s)| < 0.6`), and independent out-of-sample cross-validation.
