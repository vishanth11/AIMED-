# AIMED Phase 3 — Level-3 Experimental Readiness Report (`LEVEL3_EXPERIMENTAL_READINESS_REPORT.md`)

**Generated:** 2026-12-20
**Primary Evidence:** `results_phase3/reports/phase3_report.json` (`work_package_c_level3`)
**Implementation:** `src/aimed/validation.py` (`ingest_real_measurements`)

---

## 1. Honest Experimental Validation Declaration

```json
{
  "real_data_validated": false,
  "is_synthetic_template": true,
  "experimental_validation_accepted": false,
  "status": "Synthetic template CSV only (no real hardware measurements)."
}
```

**No real 4H-SiC MOSFET hardware dataset has been supplied in this repository.** Level-3 physical hardware validation remains **`BLOCKED`** pending supply of real electrical, thermal, and mechanical measurements. The codebase explicitly prevents claiming experimental validation via machine-checked status booleans (`real_data_validated = false`, `dataset_provenance_verified = false`, `experimental_validation_accepted = false`).

---

## 2. Hardened Ingestion Architecture (`src/aimed/validation.py`)

What *is* fully built and verified for future Level-3 experimental data ingestion:
1. **Immutable Source Fingerprinting**: Computes SHA-256 checksum (`raw_sha256`, e.g., `eab853cf1e5d903f6549c6f09639f6b38e8bec93f49e3e880ddf22baf8be4410` for the synthetic template CSV) and preserves raw file bytes without modifying source data.
2. **Unit Normalization**: Automatically converts `mA`/`uA -> A`, `mV -> V`, `degC -> K`, `mm -> m`, and `Pa`/`GPa -> MPa`, writing every conversion into an audit `processing_log`.
3. **Missing vs Zero Separation & Bad Row Logging**: Distinguishes blank/`NaN` missing observations from measured zeros (`missing_observations_count`), logs malformed/non-finite rows to `rejected_rows` with exact reason codes instead of silently dropping or zero-filling.
4. **Partial-Modality & Untestable-Coupling Guard**: Inspects `modality_coverage` (`electrical`, `thermal`, `mechanical`) and records explicit `untestable_couplings` whenever thermal or mechanical sensors are absent (e.g., electrical-only curves cannot validate stress-mobility terms $a_2, a_3$).
5. **Split & Leakage Guard**: Validates disjoint `train` / `calibration` / `val` / `test` condition labels (`split_leakage_detected = false`).

---

## 3. Readiness Gate Matrix (Template Run Evidence)

| Gate Key | Value on Current CSV | Meaning |
|---|---|---|
| `dataset_available` | `true` | Valid CSV schema parsed (`4/4` accepted rows, `0` rejected) |
| `dataset_schema_valid` | `true` | Required columns and finite SI conversions passed |
| `dataset_provenance_verified` | `false` | Synthetic template only (`is_synthetic_template = true`) |
| `device_metadata_complete` | `false` | Physical wafer/package metadata not supplied |
| `calibration_data_available` | `false` | `split_counts.calibration = 0` (`1` train, `1` test only) |
| `independent_validation_data_available` | `true` | Held-out test condition row present |
| `model_evaluation_completed` | `false` | No real hardware evaluation run executed |
| `experimental_validation_accepted` | `false` | **BLOCKED until authentic SiC test data provided** |

---

## 4. Exact Minimum Dataset Required to Unblock Level-3 Validation
1. **Steady/quasi-static $I_d$–$V_{ds}$ sweeps** at multiple controlled baseplate/ambient temperatures ($T_{\text{amb}} \in [300, 425]\,\text{K}$) in calibrated amperes & volts.
2. **Surface temperature measurements** (thermocouple or IR thermography in $\text{K}$ or $^\circ\text{C}$) synchronized with electrical operating points.
3. **Controlled package stress / strain excitation** (e.g., wafer/die bending rig or packaged CTE clamp with displacement / DIC / strain-gauge in $\mu\text{m}$ or $\text{MPa}$), otherwise `a2`/`a3` remain explicitly flagged in `untestable_couplings`.
4. **Separate non-overlapping `train`, `calibration` ($\ge 10$ conditions), and `test` conditions**, plus physical chip geometry and doping metadata matching [device_catalog.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/backend/aimed_library/catalog/device_catalog.json).
