# Phase 5 thermal visualization

Open `#/thermal-lab` to run the planar 4H-SiC benchmark or select a saved run. With power-off enabled, the existing electrical solver receives zero drain bias after step 12. Its computed Joule source then vanishes and the same implicit thermal step propagates cooling. The UI displays samples at their stored times.

## Archive schema

NPZ entries include `temperature_fields[time,y,x]` as float64 kelvin, `x_coordinates` and `y_coordinates` in micrometres, strictly increasing `time_values` in seconds, and a `metadata` JSON string. Metadata stores simulation, device and model IDs, provenance, solver settings, boundaries, channel/drift region mask, grid, power-off time, history and validation state. Coordinates and times are derived from the existing nondimensional scales. Frame zero is the actual uniform initial condition. All later fields are solver outputs. Temperature data are loaded a frame at a time in the frontend and the small NPZ is decompressed per backend request.

The lab supports a fixed sequential scale or optional frame scaling, discrete stepping and playback, spatial inspection, point history, horizontal/vertical/line cuts, nodal gradients, and quadrature-based area estimates. Comparison requires identical coordinates, geometry, operating inputs, boundary and time settings. Exports include frame CSV, annotated frame PNG, full NPZ and JSON metadata or selected-point history.

The example archive contains 25 frames on a 7 × 7 mesh over 0.958 µs. Peak temperature is 314.893 K. The final peak is 310.026 K. See [example NPZ](results_phase5/thermal/phase5-example.npz) and [metadata](results_phase5/thermal/phase5-example.json).

The benchmark resolves channel and drift masks. It does not solve individual oxide or contact temperature fields. The numerical result has no experimental validation or spatial uncertainty estimate. This lab currently runs the configured planar benchmark with Model A and Model B. Custom-device archives and discovered-law execution need further integration. HDF5 and video exports are unavailable. The difference plot assumes exact mesh registration.
