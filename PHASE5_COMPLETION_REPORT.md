# Phase 5 implementation and verification

Start the backend and frontend with `.\start-aimed.ps1` using the project's Python environment and installed frontend dependencies. Alternatively set `PYTHONPATH=src`, run `python -m uvicorn backend.app:app --port 8000` from the root and run `npm.cmd run dev` in `aimed-frontend`. Navigate to `/#/thermal-lab` or `/#/experimental-design`.

## Implementation inventory

- Backend additions are `backend/experimental_design.py`, `backend/design_loop_routes.py` and `backend/thermal_routes.py`. The app registers both route groups. Migration `004_phase5_labs` creates `design_loop_events` and `thermal_archives`. Earlier migrations and records are retained.
- Scientific engine modification is the backward-compatible `power_off_after_step` argument in `src/aimed/simulator.py`.
- Frontend additions are `aimed-frontend/src/ThermalLab.tsx` and `aimed-frontend/src/ExperimentalDesignLab.tsx`. The navigation shell and shared API URL helper were extended.
- Verification additions are `tests/test_phase5_labs.py`, `tests/phase5_browser_bridge.py` and `aimed-frontend/tests/phase5.mjs`.

## Routes

| Method | Route | Operation |
| --- | --- | --- |
| GET, POST | `/api/v1/experimental-design` | List campaigns or create a baseline |
| GET, POST | `/api/v1/experimental-design/{campaign}` | Read history or submit a transition |
| GET, POST | `/api/v1/thermal/simulations` | List archives or run the solver |
| GET | `/api/v1/thermal/simulations/{simulation_id}` | Read mesh, time grid, histories and metadata |
| GET | `/api/v1/thermal/simulations/{simulation_id}/frame?index=N` | Read a temperature array |
| GET | `/api/v1/thermal/simulations/{simulation_id}/point?x=I&y=J` | Read point history |
| GET | `/api/v1/thermal/simulations/{simulation_id}/csv?index=N` | Export a frame |
| GET | `/api/v1/thermal/simulations/{simulation_id}/npz` | Export the full archive |

The [initial audit](PHASE5_INITIAL_AUDIT.md), [design report](PHASE5_ACTIVE_EXPERIMENTAL_DESIGN_REPORT.md), [thermal report](PHASE5_THERMAL_VISUALIZATION_REPORT.md), [scientific validation](PHASE5_SCIENTIFIC_VALIDATION.md) and [gap closure matrix](PHASE5_GAP_CLOSURE_MATRIX.md) record the test evidence and limitations. The coupled laboratory validation objective remains open.

## Demonstration artifacts

- [Thermal lab screenshot](results_phase5/thermal/thermal-lab.png) and [solver archive](results_phase5/thermal/phase5-example.npz)
- [Experimental Design Lab screenshot](results_phase5/thermal/experimental-design-lab.png), [synthetic recommendation](results_phase5/thermal/synthetic-recommendation.json) and [synthetic closed-loop analysis](results_phase5/thermal/synthetic-closed-loop.json)
