# AIMED Phase 4 — External Dataset Ingestion & Quality Report (`EXTERNAL_DATASET_INGESTION.md`)

**Generated:** 2026-12-20
**Adapter Implementation:** `src/aimed/external_adapters.py` (`ExperimentalDatasetAdapter`)
**Manifest & Registry:** `data/external/metadata/download_manifest.json`, `data/external/registry/dataset_registry.json`

---

## 1. Modular Adapter Architecture

All public archives remain untouched under `data/external/raw/` with SHA-256 checksums, extracted cleanly into `data/external/extracted/`, and emitted into audited structured JSON under `data/external/processed/`:

1. **`Zenodo20395811Adapter`**: Synchronizes 1 Hz CSV (`fr06final.csv`, `;`-delimited) electrical traction measurements with sub-second `.xlsx` thermocouple records (`fr06final_temperature.xlsx`, variable names confirmed via `teplota_export.m`). Converts `degC -> K` via explicit audited conversion rules (`x + 273.15`).
2. **`Zenodo7238382Adapter`**: Parses sparse column-letter XLSX sheets (`Rds_on1.xlsx`, `GateThresholdVoltage1.xlsx`, `trans1.xlsx`), separating `-40°C`, `25°C`, and `175°C` transfer columns and converting `mOhm -> Ohm` (`x * 1e-3`) and `degC -> K` (`x + 273.15`).
3. **`Zenodo24149337Adapter`**: Ingests the 45-device commercial dataset (`SiC_SwitchingLoss_45Device_Raw_v3.csv`) and independent 3.3 kV lab DPT table (`PUBLIC_LAB_DPT_3300V_27_GeneSiC_JBSFET.csv`), explicitly auditing flagged `training_use=NO` conflicts rather than silently filtering them.

---

## 2. Verified Ingestion & Data Quality Summary (`phase4_report.json`)

| Dataset ID | Files Parsed | Accepted Records | Rejected Rows Logged | Key Ranges Verified | Quality Valid |
|---|---|---|---|---|---|
| **`zenodo_20395811`** | `fr06final.csv` + `fr06final_temperature.xlsx` | `622` synchronized time steps (`0–621 s`) | `0` (`0` missing, `0` duplicates, monotonic timestamps) | `tc_mean_K = [300.38, 318.08]`, `tc_max_K = [301.33, 322.98]`, `irms_mean_A = [43.36, 986.92]` | **`True`** |
| **`zenodo_7238382`** | `Rds_on1.xlsx`, `GateThresholdVoltage1.xlsx`, `trans1.xlsx` | `579` (`258` Rds + `87` Vth + `234` transfer) | `253` (trailing blank spreadsheet cells logged explicitly) | `tj_K = [224.47, 447.82]`, `rds_Ohm = [0.0739, 0.1749]` | **`True`** |
| **`zenodo_24149337`** | `SiC_SwitchingLoss_45Device_Raw_v3.csv` + `PUBLIC_LAB_DPT_3300V_27_GeneSiC_JBSFET.csv` | `308` (`281` 45-device + `27` Lab DPT) | `2` (`TABLE_VS_FIG26` conflict records flagged `training_use=NO`) | `6` manufacturers, `voltage_classes_V = [600, 1200, 1700, 3300]` | **`True`** |

Every numeric unit transformation retains `source_column`, `original_value`, `original_unit`, `converted_value`, `converted_unit`, and `conversion_rule` in `conversion_audit`.
