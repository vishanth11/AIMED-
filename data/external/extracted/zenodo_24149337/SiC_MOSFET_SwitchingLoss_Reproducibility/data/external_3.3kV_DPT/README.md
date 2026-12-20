# External published double-pulse-test (DPT) data — 2.4/3.3 kV

**These values were transcribed from published studies. They were NOT measured by the author of the manuscript or by the device manufacturers.** In the manuscript they are used only as a retrospective external check (Section V-F).

Correct wording: "External published DPT data were transcribed from publicly accessible studies and analyzed retrospectively; these data were not acquired in our laboratory."

## Files

| File | Content |
|---|---|
| `PUBLIC_DPT_36_SOURCE_LABELED.csv` | All 36 transcribed records with source, evidence class and suitability flag (input of `src/external_dpt_benchmark.py`) |
| `PUBLIC_LAB_DPT_3300V_27_GeneSiC_JBSFET.csv` | The 27 records that are evaluated (source NC2021) |
| `PUBLIC_LAB_DPT_3300V_3_Anonymous_Modules.csv` | 3 records, screened out |
| `PUBLIC_DPT_2400V_SeriesModule_6_APPROX.csv` | 6 records, screened out |
| `sources_and_provenance.csv` | Citation and location of every source table |
| `build_external_dpt.py` | Transcription script that generated the CSV files (paths refer to the curator's environment) |

## Sources and screening

| Source | Device | Records | Decision |
|---|---|---|---|
| NC2021 — V. Krishna, *Performance Evaluation of a Novel 3.3kV JBSFET for Photovoltaic String Inverter Application*, M.S. thesis, North Carolina State University, 2021, Tables 2.2 (E_off) and 2.3 (E_on), p. 24 | GeneSiC G3R60MS33N, 3.3 kV JBSFET (single device) | 27 = 3 V_DD × 3 I_D × 3 T_j | **Evaluated.** All 54 E_on/E_off values were checked against the source tables. |
| IET2022 — R. Ding et al., IET Power Electron. 15(10), 978–988, 2022, doi:10.1049/pel2.12280, Table 1 | three anonymized 3.3 kV SiC modules | 3 | Excluded: bus-voltage and load-current set points not given (only transient peaks); module; supplier anonymized. |
| IET2025 — T. N. Ubostad et al., IET Power Electron., 2025, doi:10.1049/pel2.70048, Table 5 | 2.4 kV module of two series-connected 1.2 kV dies per switch | 6 | Excluded: not a single device; energies estimated from post-processed waveforms; T_j not given. Citation details not independently verified. |

NC2021 test conditions: V_DD = 500/1000/1500 V, I_D = 10/20/30 A, T_j = 25/75/125 °C, R_g,ext = 33 Ω, R_g,int = 1.6 Ω, V_GS = +20/−5 V, 7 mH load inductor, an identical JBSFET (held off) as the commutating device; energies are integrals of v_DS·i_D between t1 and t2, whose definition is not given in the source. Values are reported in mJ with two significant digits and were converted to µJ (× 1000); E_sw = E_on + E_off.

## Limitations

* One physical device: the 27 points are correlated test conditions, not 27 independent devices.
* Rated voltage (3.3 kV) is not the test bus voltage (0.5–1.5 kV, i.e. 15–45 % of the rating).
* The JBSFET has an integrated Schottky diode; its commutation differs from the body-diode commutation of most 1200 V datasheets in the cohort.
* R_DS(on), C_iss, C_rss and Q_gd are not reported, so zero-shot models that need them are not evaluated (no imputation).
* Waveforms, integration limits and measurement uncertainty are not available.
