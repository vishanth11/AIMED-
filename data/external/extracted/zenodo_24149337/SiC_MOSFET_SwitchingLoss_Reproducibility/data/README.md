# Data

All switching energies in `1200V/`, `650V_1700V/` and `all_45_devices/` are taken from **official manufacturer datasheets** (Infineon, ROHM, STMicroelectronics, Wolfspeed, onsemi, GeneSiC/Navitas). They are datasheet-reported double-pulse values; no measurement was made for this study. Units: V, A, °C, Ω, pF, nC, mΩ, µJ (see `data_dictionary.csv`).

## Files

| Folder / file | Records | Notes |
|---|---|---|
| `all_45_devices/SiC_SwitchingLoss_45Device_Raw_v3.csv` | 283 | Master raw table, 45 devices, 6 manufacturers, all voltage classes |
| `all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv` | 281 | Master modeling table (usable records, static parameters, derived features) |
| `1200V/SiC_SwitchingLoss_1200V_Raw.csv` | 242 | Rows of the master raw table with `voltage_class_V = 1200` (exact subset) |
| `1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv` | 240 | Analysis cohort used by the code: 15 devices, 5 manufacturers, 62 curves; 17 quality A + 223 quality B |
| `650V_1700V/SiC_SwitchingLoss_650V_1700V_Raw.csv` | 41 | Rows of the master raw table with `voltage_class_V` = 600 (650 V rated) or 1700 (exact subset) |
| `650V_1700V/SiC_SwitchingLoss_650V_1700V_Modeling.csv` | 41 | Same rows from the master modeling table: 20 at the 650 V class, 21 at 1700 V |
| `external_3.3kV_DPT/` | 36 | Published DPT data (27 evaluated, 9 screened out); see `external_3.3kV_DPT/README.md` |
| `templates/new_device_measurements_TEMPLATE.csv` | — | Input format for `src/validate_new_devices.py` |
| `data_dictionary.csv` | — | Column definitions and units |

`src/tests/test_data_layout.py` checks that the voltage-class files are exact subsets of the master tables.

## Provenance columns (raw tables)

* `source_url` — official datasheet URL; `page_figure` — table or figure in that datasheet
* `source_quality` — **A**: value printed in the electrical-characteristics table; **B**: digitized from a datasheet graph
* `extraction_method`, `estimated_digitization_uncertainty_pct` — how a B value was read and its estimated uncertainty
* `curve_id`, `varied_parameter` — the datasheet curve a point belongs to and the swept variable
* `commutation_context` — commutating device / test circuit as stated in the datasheet
* `training_use`, `conflict_flag`, `notes` — exclusions and conflicts (two 1200 V records of Wolfspeed C3M0075120K-A at 150 °C are excluded because the table conflicts with the datasheet’s Fig. 26 trend)
* `Etot_calc_uJ` — E_on + E_off; the analysis target E_sw

## Licence

The curated tables are released under CC BY 4.0 (see `LICENSE` in this folder); datasheet values remain attributed to the datasheets named in `source_url`, and the external DPT values to their original publications.
