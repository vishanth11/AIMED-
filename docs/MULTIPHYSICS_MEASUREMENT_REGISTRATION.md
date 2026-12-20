# Multi-Physics Measurement Synchronization, Missingness, and Coordinate Registration

## 1. Objective

Coupled electro-thermo-mechanical experiments combine asynchronous instrument streams from source-measure units (SMUs), infrared/thermocouple loggers, digital image correlation (DIC) cameras, and load cells. `src/aimed/campaign_schema.py` establishes a strict synchronization, missingness, and spatial-registration schema so incomplete channels are never confused with zero stress or room-temperature states.

## 2. Synchronized Schema (`SynchronizedObservation`)

Each aligned observation record tracks:

- Identifiers: `specimen_id`, `experiment_id`, `timestamp_s`.
- Electrical channels: `vds_V`, `vgs_V`, `id_A`, `is_pulsed`, `pulse_width_us`.
- Thermal channels: `tdie_surface_K`, `tpackage_K`, `tambient_K`.
- Mechanical channels: `load_N`, `displacement_um`, `strain_xx`, `strain_yy`, `strain_xy`.
- Spatial & optical registration: physical coordinates mapped via `CoordinateRegistration` into `registered_mech_um` and crystal offcut orientation metadata.
- Reconstructed quantities (kept strictly separate from raw measurements): reconstructed `sigma_h` and uncertainty metadata.

## 3. Time Alignment and Missing-vs-Zero Safeguards

`synchronize_and_register_observations` enforces:

1. **Clock alignment**: Explicit `clock_offset_s` shifting across multi-instrument timelines with `max_gap_s` detection.
2. **Strict distinction of missingness**: Unmeasured channels remain `None` (`null` in JSON) and increment per-modality `missing_counts` (`electrical_id`, `thermal_tdie`, `mechanical_strain`, `displacement`). A missing `strain_xx` is never zero-filled.
3. **Zero vs absent preservation**: True physical zero readings (such as `id_A = 0.0` at off-state) are preserved numerically without triggering missingness flags.
4. **Provenance hashing**: Computes deterministic `data_sha256` digests over synchronized payloads and records invertible `CoordinateRegistration` metadata.

## 4. Schema Check on Public Electrical Dataset (`zenodo_7238382`)

Running `synchronize_and_register_observations` against `zenodo_7238382` in `results_phase5/reports/phase5_report.json` produced:

- `n_observations = 59`
- `missing_counts`:
  - `electrical_id = 0`
  - `thermal_tdie = 0`
  - `mechanical_strain = 59`
  - `displacement = 59`
- `data_sha256 = d7eed21fd3d533d9997e2290b15fdce395ec52ca15528216409496ae72271ab9`
- `registration`: `device_domain_um = [20.0, 20.0]`, `dic_scale_um_per_px = 0.2`, `invertible = true`.

This machine-readable audit proves cleanly that existing public electrical datasets contain zero mechanical strain/displacement coverage (`59/59` missing), preventing spurious `s = 0` regression claims.
