# Phase 5 initial audit

The latest AIMED Phase 5 research report and checklist describe controlled mechanical coupling, synchronized campaign ingestion, and public-data validation. The available public data do not contain independently excited, synchronized stress and thermal observations for full coupled validation.

- `SiCMOSFETSimulator.simulate` solves the coupled system with implicit thermal steps and Joule generation proportional to conductivity times squared potential gradient. Its `theta` tensor already stores every post-step field in [time, y, x] order. The solver starts at ambient and currently applies constant bias.
- The simulation bridge records reproducible configuration and summary data. Its summary is not a time-indexed field archive. The Virtual Lab's field viewer and Device blueprint are reusable UI references. Blueprint and solver coordinates require explicit registration before overlay.
- `active_oed.py` ranks simulated conditions and compares policies. `stress_identifiability.py` provides weighted information matrices, competing hypotheses, profile intervals, sparse discovery and EIV resampling. The mechanical OED endpoint returns saved report results independently of current uploads.
- SQLite migrations 002 and 003 cover simulation experiment records, campaigns, specimens, observations, reconstructions and validation runs. Campaign APIs ingest synchronized observations and expose separate identifiability and discovery calculations. They do not enforce a recommendation-to-measurement transition sequence.
- Use additive SQLite records for decisions, raw measurement revisions, results and thermal archive metadata. Reuse the stress discovery and FIM metrics for upload-driven ranking. Export the solver mesh and computed frames, with the exact initial condition and physical scale conversion. Expose both workflows through the existing React shell.

## Baseline checks

A root pytest invocation failed collection with 15 import errors, including an external dataset reproduction test requiring xgboost and local src-layout imports. The project-only retry with PYTHONPATH=src began running successfully. The frontend browser runner was blocked by missing Playwright. See the scientific validation report for follow-up results.
