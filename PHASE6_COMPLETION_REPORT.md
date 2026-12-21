# Phase 6 completion report

AIMED now has a provenance-checked inventory and reproducible Phase 6 numerical evidence, calibrated-point ingestion support in the existing Thermal Lab, full tensor constitutive calculations, a corrected group-held-out bootstrap, and a multi-round synthetic experiment-policy comparison. The master report covers Phases 1–6.

## Evidence and maturity

- Public module thermal validation remains partial. The one-state baseline achieved 3.621 K held-out RMSE. The two-state model selected on an earlier segment achieved 3.704 K. The measurements are module thermocouples.
- Curated conductance reproduction yielded 0.07153 normalized RMSE on the warm held-out band. The static acquisition provenance and cross-device generalization remain unverified.
- Mathematical stress rotation and analytical bending checks passed. A reduced displacement mesh study did not demonstrate convergence. No device-level physical stress/strain reconstruction was validated.
- Forty paired synthetic experiments compared six policies at two noise scales. Adaptive designs reached the numerical Fisher threshold faster in this benchmark. High-noise equation recovery ranged from 40% for random selection to 100% for model discrimination.
- Levels 4 and 5 remain open. The current evidence supports qualified computational methods, a demonstration and a laboratory collaboration proposal. It does not establish a new SiC constitutive law.

## Files

Requested documents created are [initial audit](PHASE6_INITIAL_AUDIT.md), [inventory CSV](PHASE6_DATA_INVENTORY.csv), [data availability](PHASE6_DATA_AVAILABILITY_REPORT.md), [thermal validation](PHASE6_THERMAL_VALIDATION_REPORT.md), [mechanical validation](PHASE6_MECHANICAL_VALIDATION_REPORT.md), [anisotropic model validation](PHASE6_ANISOTROPIC_VALIDATION_REPORT.md), [equation discovery](PHASE6_REAL_DATA_EQUATION_DISCOVERY_REPORT.md), [uncertainty](PHASE6_REAL_DATA_UNCERTAINTY_REPORT.md), [active learning](PHASE6_ACTIVE_LEARNING_VALIDATION_REPORT.md), [scientific claims](PHASE6_SCIENTIFIC_CLAIMS_MATRIX.md), [gap closure](PHASE6_GAP_CLOSURE_MATRIX.md), this completion report and the [master report](AIMED_MASTER_FINAL_RESEARCH_REPORT.md).

New implementation and evidence files are `src/aimed/constitutive.py`, `src/aimed/thermal_registration.py`, `src/aimed/phase6_validation.py`, `tests/test_phase6_validation.py`, `protocol/PHASE6_ACQUISITION_PROTOCOL.md` and `results_phase6/validation.json`. The browser scenarios wrote `thermal-lab.png`, `experimental-design-lab.png`, `synthetic-recommendation.json` and `synthetic-closed-loop.json` under `results_phase6/browser`. An early regression refreshed these generated artifacts at the Phase 5 test runner's default output path. Subsequent runs used the Phase 6 output folder. The original solver archive and source measurement files were preserved.

Existing files changed are `src/aimed/mechanical_reconstruction.py`, `src/aimed/stress_identifiability.py`, `backend/db/migrations.py`, `backend/thermal_routes.py`, `backend/design_loop_routes.py`, `aimed-frontend/src/ThermalLab.tsx`, `aimed-frontend/src/ExperimentalDesignLab.tsx`, `aimed-frontend/src/MechanicalLab.tsx`, `aimed-frontend/tests/phase5.mjs` and `pyproject.toml`. SQLite migration 005 adds append-only thermal measurement revisions. GET and POST `/api/v1/thermal/simulations/{id}/measurements` list or compare point submissions under the simulation owner. The historical Mechanical Lab now labels screening thresholds as simulated benchmark bounds.

## Reproduction

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[ml,api,test,dev,symbolic,app]"
npm.cmd ci --prefix aimed-frontend
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -c "import pysr; print(pysr.__version__)"
.\.venv\Scripts\python.exe -m aimed.phase6_validation
.\.venv\Scripts\python.exe -m pytest tests -q
.\start-aimed.ps1
```

Install the frontend lockfile using `npm.cmd ci` in `aimed-frontend`. With the backend and Vite running, run `npm.cmd test` from that directory. For the in-process lab suite, first run `npm.cmd run build`, set `$env:PHASE5_IN_PROCESS='1'` and `$env:AIMED_BROWSER_OUTPUT='../results_phase6/browser'`, and run `node tests/phase5.mjs`. The scientific runner uses seed 202606, retains per-trial profiles and code-defined splits, records scientific dependency versions and hashes the adapter outputs. It does not overwrite the public source files.

## Verification

- Before edits, the Python project suite had 81 passes and one failure. The active interpreter lacked PySR, and the existing worker consequently returned no symbolic expression.
- An isolated retry with PySR 2.7.3 and juliacall 0.9.37 failed because PythonCall 0.9.37 conflicted with SymbolicRegression 2.7.2, which requires PythonCall 0.9.36. Julia 1.11.9 was installed through juliapkg during diagnosis. PySR 2.7.3 and juliacall 0.9.36 imported and passed the previously failing extraction test. The optional dependencies are pinned to that verified pair.
- Final relevant Python tests passed 18 of 18 in 7.68 seconds. Production build passed. The legacy live browser suite passed 14 scenarios after confirming readiness through the Vite proxy. Connection refused and readiness timeout occurred when tests were started before the services were ready. The additional in-process lab suite passed five scenarios, including registered temperature upload and residuals.
- The full Python suite with the repaired symbolic environment passed **87 of 87 tests** in 542.07 seconds. The earlier post-change run in the unconfigured interpreter passed 85 of 86 tests and reproduced only the PySR extraction failure.
