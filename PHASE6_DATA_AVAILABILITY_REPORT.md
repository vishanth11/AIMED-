# Phase 6 data availability

[The artifact inventory](PHASE6_DATA_INVENTORY.csv) records 16 dataset entries or separately scoped subsets, source and measurement metadata, local availability, and SHA-256 digests of available artifacts. The reproduction command rehashes the original archives and checks the recorded hashes before analysis. Digests establish file identity. Source provenance and measurement quality require their own evidence.

| Dataset | Available evidence | Phase 6 use |
| --- | --- | --- |
| Zenodo 20395811 | 3.3 kV Mitsubishi FMF750DC-66A traction-module electrical and thermocouple time series, with coolant and setup figures | Chronological validation of scalar thermocouple trajectories. PNGs document setup and are not rows of measurements. |
| Zenodo 7238382 | Published static resistance/threshold/transfer workbooks and experimental switching waveforms in a mixed model archive | Temperature-conditioned electrical curve reproduction. Raw acquisition and calibration for the static curves are unverified. DPT waveforms were not substituted for the static fit. |
| Zenodo 24149337 | Curated switching-energy entries from manufacturer datasheets and a separate public 3.3 kV experimental DPT subset | Manufacturer and voltage-class shift diagnostics. Datasheet-derived rows are secondary data, not AIMED measurements. |
| Five other registry records | Metadata and suitability descriptions | Context and leads only. File-level measurement evidence unavailable locally. |
| AIMED examples | Synthetic ingestion benchmark, solver NPZ, campaign fixtures and blank template | Software and numerical evidence. |

No new laboratory measurements were supplied or executed. The missing group is specimen-identified, co-registered electrical response, die-plane thermometry, strain/displacement, load, crystal orientation and calibration across independently varied temperature and loading conditions. The workflow and acceptance gates are in [the acquisition protocol](protocol/PHASE6_ACQUISITION_PROTOCOL.md).

The three archive sources are [traction-converter mission profile](https://zenodo.org/records/20395811), [analytical switching model archive](https://doi.org/10.5281/zenodo.7238382), and [switching-loss dataset](https://doi.org/10.5281/zenodo.24149337). The public sources and local registry should be checked for the origin and rights of each underlying manufacturer-derived file.
