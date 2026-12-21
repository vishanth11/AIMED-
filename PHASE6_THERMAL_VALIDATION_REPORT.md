# Phase 6 thermal experimental validation

## Public mission-profile comparison

Zenodo 20395811 provides 23 module thermocouple positions and coolant channels. The local adapter reports 1 Hz electrical data and higher-rate thermal XLSX records. Calibration certificates, individual sensor response functions, independent converter runs and die-plane registration are unavailable. The mean of the recorded module sensors is the comparison observable. [Traction converter dataset](https://zenodo.org/records/20395811)

We reprocessed the local source with the existing adapter and replayed the Phase 5 model family. One chronological run supplied 311 training, 62 model-selection, 62 interval-calibration and 187 test rows over 0–621 s. The recorded module mean ranged from 300.383 to 318.085 K. The archive adapter matches nearest timestamps within 2.5 s. This tolerance does not establish physical sensor response time. Models were selected on the second segment before test scoring. Coolant and drive channels are measured inputs. The first measured rise initializes the rollout, and no test temperature updates are used.

| Model | Selection RMSE K | Test RMSE K | MAE K | Max error K | Bias K | Test range NRMSE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 one-state Joule | 3.515 | 3.621 | 3.088 | 6.653 | +1.671 | 0.2382 |
| M2 one-state with switching proxy | 3.515 | 3.620 | 3.088 | 6.653 | +1.671 | 0.2382 |
| M3 two-state package | 3.489 | 3.704 | 3.139 | 7.012 | +1.781 | 0.2437 |

M3 wins model selection by 0.025 K and performs slightly worse on the final segment. This gives weak evidence for a second state. A ±2-sample current timing perturbation changed M1 test RMSE to 3.629–3.663 K. The baseline is preserved. The drive proxies do not independently identify power dissipation, interface resistance, anisotropic conductivity or a sensor delay. Rise-above-coolant RMSE is identical in kelvin because both prediction and observation subtract the same measured coolant temperature. Uncertainty results and residual dependence are reported separately. [Machine-readable results](results_phase6/validation.json)

## Spatial measurement pathway

The Thermal Lab accepts an operator-declared affine position registration and clock offset with a CSV of calibrated point observations. It evaluates the solver at the registered coordinates by trilinear interpolation, rejects extrapolation and requires a matching device and an explicitly equivalent observable plane. The screen and export show the measured temperature, simulated/interpolated prediction, uncertainty attached to the measurement, residual, coordinate and time. Data and submission metadata are append-only in SQLite. Sparse comparisons support only the sampled locations. Predicted coverage, hotspot-distance error and full-field uncertainty remain unavailable without appropriate evidence.

For IR thermography, characterize spectral emissivity and optics, the imaged surface and exposure/filtering. For thermoreflectance, calibrate the coefficient on each relevant exposed material and record optical footprint and timing. For TSEP, use an independent controlled calibration and document the electrically weighted junction observable. For contact sensors, register the contact position and characterize response and thermal loading. Record achieved, instrument-specific resolution and uncertainties. Imaging from a different plane requires a validated observation operator. [NIST IR emissivity study](https://www.nist.gov/publications/temperature-resolved-infrared-spectral-normal-emissivity-sic-and-pt-10rh-temperatures) · [NIST thermoreflectance program](https://www.nist.gov/programs-projects/thermoreflectance-thermal-property-measurements-heterogeneously-integrated)
