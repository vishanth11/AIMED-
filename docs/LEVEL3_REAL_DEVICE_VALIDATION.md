# Level-3 Real Device Validation Workflow & Readiness Status

**Module:** `src/aimed/validation.py` (`ingest_real_measurements`, `evaluate_real_device_models`, `run_three_level_validation`)  
**Reference Template:** `protocol/measurements_template.csv`

## 1. Current Experimental Validation Status

**`real_data_validated = false`**

No real laboratory 4H-SiC MOSFET electrical/thermal/mechanical measurement dataset is currently bundled in the repository. Only a 4-row synthetic schema illustration (`protocol/measurements_template.csv`, `device_id="demo01"`) exists. Synthetic data and test fixtures never elevate `real_data_validated` to `True`.

## 2. Measurement CSV Schema & Validation Rules

### Required Columns
`device_id, condition_id, split, time_s, bias_V, ambient_K, channel, value, unit, sd`

Optional metadata fields: `manufacturer`, `part_number`, `architecture`, `material`, `instrument`, `source_ref`, `measurement_date`, `calibration_id`.

### Data Quality Screening (`ingest_real_measurements`)
1. **Missing vs. Zero Values:** Empty string / `NA` / `null` values are logged as rejected missing observations (`missing_observations_count`), strictly distinct from numeric `0.0`.
2. **Unit Compatibility:** Verifies `channel` against permitted units (`I`: `A/mA/uA/1`, `V`: `V/mV`, `T`: `K/C/degC`, `U`: `m/um/nm`, `S/STRESS`: `MPa/Pa/GPa/1`, `STRAIN`: `1/dimensionless/%`).
3. **Physical Range Screening:** Checks `time_s >= 0`, finite `value`, `ambient_K in [150, 900]`, positive uncertainty `sd > 0`, and positive Kelvin temperature when `channel == "T", unit == "K"`.
4. **Duplicate & Monotonicity Checks:** Flags duplicate `(device_id, condition_id, time_s, channel, sensor_id)` tuples and decreasing `time_s` within any time-series; rejected rows are preserved in `rejected_rows` with explicit failure reasons (never silently deleted).
5. **Split Leakage Prevention:** Verifies that `train`, `calibration`/`val`, and `test` splits share zero `condition_id` overlap (`split_leakage_detected`).

## 3. Eight Independent Validation Status Flags

| Status Flag | Condition Required |
|---|---|
| `dataset_available` | CSV file exists and is non-empty |
| `dataset_schema_valid` | `accepted_rows > 0` and zero train/cal/test `condition_id` overlap |
| `dataset_provenance_verified` | Non-synthetic `device_id`, `source_ref`, and `measurement_date` present |
| `device_metadata_complete` | `manufacturer`, `part_number`, `architecture`, `material`, `instrument`, `source_ref` supplied |
| `calibration_data_available` | Dedicated `calibration`/`val` split rows or `calibration_id` present |
| `independent_validation_data_available` | Non-empty `test` split disjoint from `train` |
| `model_evaluation_completed` | `evaluate_real_device_models()` finishes Model A vs. B comparison on `test` split |
| `experimental_validation_accepted` | All provenance, metadata, quality (`n_rejected == 0`), and split-isolation gates pass on non-synthetic hardware data |

## 4. What Cannot Be Completed Without Hardware Data
- Calibration of true 4H-SiC contact resistance, threshold drift, and package thermo-mechanical piezoresistance coefficients against lab measurements cannot be claimed until real IV, transient thermal ($Z_{th}$), and die-warpage/strain CSV datasets are ingested and pass `evaluate_real_device_models()`.
