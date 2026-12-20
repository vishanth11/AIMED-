# AIMED judge readiness audit

**Verdict: READY WITH RISKS** for a scripted, synthetic research demo. Audited `main` at `1c40c19010c7f6c51ea43722b1724f9521ad12cd` (clean baseline before the one label edit). This is a targeted evidence audit, not certification of every control or every numerical regime.

## Architecture and data flow

```mermaid
flowchart LR
  UI[React/Vite pages] -->|/aimed-api proxy| API[Starlette backend/app.py]
  API --> R[research_routes.py]
  R --> Saved[Saved JSON: Phase 1, Phase 2, AIMED, Phase 3]
  R --> Solver[src/aimed/models.py and simulator.py]
  API --> D[design and material routes]
  D --> DB[(SQLite)]
  D --> Bridge[SimulationBridgeService / solver registry]
  Bridge --> Solver
  UI --> Archive[(Browser archive)]
```

`aimed-frontend/src/api.ts` unwraps `{success,data,message}` and throws for non-2xx. Vite proxy in `aimed-frontend/vite.config.ts` rewrites `/aimed-api` to the backend. Discovery, Comparison and Reliability use saved results through `backend/research_routes.py`; Virtual Lab `Run simulation` posts a fresh configuration to `/api/v1/simulation/benchmark`, which calls `run_simulation("FULL",...)`. The design bridge performs a multi-request clone/configure/run sequence and writes a database experiment record; it was **not browser tested**.

## Scientific claim to evidence

| Claim | Evidence and limit |
|---|---|
| Phase 1 planted mobility `mu/mu0 = 1 - 0.45 theta + 0.35 sigma` | `configs/phase1.yaml` beta=-0.45, eta=0.35; `src/discovery/laws.py` implements `1+beta*theta+eta*stress`. Both variables are nondimensional benchmark variables. Do not substitute physical MPa into this equation. |
| Phase 1 recovered equation | `data/phase1_reference_report.json`, noise 0.001, PySINDy/STLSQ: `0.3493930804*sigma - 0.4501672811*theta + 0.9999820427`. Saved artifact, not live discovery. |
| Noise sensitivity | Same Phase 1 JSON has 0.1%, 1%, 5% cases; Phase 3 table comes from `results_phase3/reports/phase3_report.json`. Synthetic only. |
| Phase 2 identifiability | `results/report.json` and `src/phase2/identifiability.py`: passive coefficient Jacobian rank 2, intervention rank 3 for a **lumped ODE** under stated assumptions. This is not a global PDE identifiability proof. |
| Phase 2 standalone equation | No standalone saved recovered equation; API and Discovery UI explicitly mark unavailable. |
| Independent/real validation | `results_final/reports/final_report.json` is saved synthetic/independent solver evidence. `README.md` says Level 3 real-device validation is not claimed. |
| Live Lab | `backend/research_routes.py` computes fresh 2D reduced-model fields; no neural training or symbolic regression occurs on click. |

The AIMED solver in `src/aimed/simulator.py` uses an elliptic electrical solve (`-div(sigma grad phi)=0`), backward Euler heat step with Joule source, linear elastic plane-strain stress, and Picard iteration. Drain/source Dirichlet and insulating electrical sides are described in code; thermal boundary uses a Robin/Biot sink. Effective conductivity includes gate/channel density, a mobility callback and field saturation. `theta=(T-T0)/T0`, stress is scaled, and outputs are nondimensional. A convergence flag checks the last Picard residual `<0.05` and finite current; that threshold is a practical criterion, not a proof of mesh/time convergence. The live AIMED law is a distinct hypothesis from the original Phase 1 law. No claim of real-device predictive accuracy is supported here.

## Endpoint and numerical checks

`/health` returned 200, healthy, 36 templates. `/openapi.json` exposed 70 paths across campaign, catalog, material, design, import, research, assistant and external routes. The generated spec lists only generic 200 responses, so it does not document real validation/error schemas. Backend root `/` returned 404 (expected: no root route). Direct POST `/api/v1/simulation/benchmark` with `{vds_V:8,vgs_V:12,tamb_K:300,top_traction_MPa:0,side_mode:"free"}` returned 200, a fresh `aimed-*` ID and fields. Negative drain bias and `{}` each returned 400. Further extreme, wrong-type, solver-failure and CORS cases: **NOT TESTED**. `backend/research_routes.py` validates finite numeric fields and ranges 0–24 V, 250–600 K, 0–100 MPa, and side mode free/clamped. It does not replay a cached run on this endpoint. Design run and all other endpoints: **NOT TESTED individually**.

## Browser interaction baseline

Using the in-app browser at `http://localhost:5173`, Virtual Lab showed “API connected.” Clicked `Run simulation` at 8 V drain, 12 V gate, 300 K, zero traction, free sides. It showed a fresh `aimed-1911f52c687f` result, a temperature map with range 0.02077–0.04540 at nondimensional time 0.200, selector and export control. This establishes a real browser-to-backend success, not sensitivity to changed inputs. Discovery loaded Phase 1 source and metric; `Reveal discovered equation` showed separate planted and recovered equations. Selecting Phase 2 showed the explicit unavailable message. Browser console `error`/`warn` log returned empty for this session. Navigation to Comparison, Reliability, External and Mechanical Lab was performed, but immediate lazy-load snapshots did not establish their eventual data or control behavior. Mobile/tablet layouts, every button/selector, field changes, network response inspection, design bridge, replay, download, and error/loading states: **NOT TESTED**. Therefore do not use them as essential judge-demo steps.

## Bugs and changes

- **P1, fixed:** Lab labeled a completed computation “SAVED LIVE,” conflating live execution and archive status. `aimed-frontend/src/Lab.tsx` now says “COMPLETED LIVE SOLVER RUN.”
- **P1, remaining:** API OpenAPI document omits actual request/response/error contracts. Avoid using Swagger as evidence of API validation.
- **P1, remaining:** Lab field selector offers three fields, but one shared units string is displayed. Explain all fields as nondimensional; do not read temperature map as Kelvin or stress as MPa.
- **P1, remaining:** Frontend test script failed because it connects to `127.0.0.1:5173` while the observed site was at `localhost:5173`; also local Playwright Chromium binary was missing in the first scripted attempt. In-app browser testing succeeded.
- **P2:** Production build emits module directive and mixed static/dynamic import warnings; build itself succeeded before the label edit.
- Test `pytest` was unavailable in `.venv` (`No module named pytest`); `unittest` was launched and its final result must be checked separately.

## Presentation and fallback

**3 minutes:** (0:00) Open `#/discovery`, state missing transport coupling problem and synthetic scope. (0:35) Click **Reveal discovered equation**; distinguish planted `1-0.45 theta+0.35 sigma` from recovered coefficients and cite the saved source. (1:25) Select **Phase 2**; explain why controlled perturbation can break passive confounding and why there is no standalone Phase 2 equation. (2:05) Open `#/lab`; click **Run simulation** with defaults. Show fresh ID and nondimensional temperature field. (2:50) State real-device validation is pending.

**5 minutes:** Follow the same sequence, spend an extra minute explaining train/validation separation and noise limitation from the Discovery table, and an extra minute on the reduced electrical/thermal/mechanical loop and nondimensional map. Keep the numerical run at defaults. Do not claim live training, universal novelty or real-device validation.

**Fallback:** If backend fails, use the saved `data/phase1_reference_report.json` and `results/report.json` locally, or screenshots already in `results/`; explain that the UI's saved pages still require the backend to serve JSON. Do not portray static screenshots as fresh computations. Internet is not needed for the tested local Lab/Discovery path.

## Likely judge questions

1. What is discovered? A stress/temperature mobility term in a planted synthetic benchmark.
2. What was planted? `1-0.45 theta+0.35 sigma`, with nondimensional inputs.
3. What was recovered? The saved STLSQ coefficients above at 0.1% noise.
4. Is the reveal live ML? No; it reads a saved JSON artifact.
5. What runs live? A reduced 2D coupled numerical solver in the Lab.
6. Is the Lab run experimental? No, it is synthetic.
7. Why bending? It independently excites stress to separate confounded mechanisms in the Phase 2 model.
8. Is identifiability proved for the full PDE? No, the rank result is for a lumped input-output ODE.
9. Are the maps physical units? Inputs are V/K/MPa; displayed solver fields/time are nondimensional.
10. What remains before device deployment? Calibrated device geometry/materials, real measurements, uncertainty and independent experimental validation.

## Reproduce

From repository root: `.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000`. In another shell, `cd aimed-frontend; npm.cmd run dev -- --host localhost --port 5173`. Open `http://localhost:5173/#/discovery`, then `#/lab`. For checks: `.\.venv\Scripts\python.exe -m unittest discover -s tests -q`; in frontend `npm.cmd run build`. Dependency declaration is in `pyproject.toml`; `httpx` is in the `test` extra, while `pytest` is in `dev`. Fresh setup instructions are in `README.md`. No git commit was made.

## Final test status

Post-fix frontend build: PASS (TypeScript and Vite). Frontend automated test: FAIL to start due to 127.0.0.1:5173 connection refused in its Playwright run; browser binary was also absent for the separately attempted temporary script. Python unittest: STARTED, still running without summary at audit handoff; **NOT VERIFIED PASS**. Direct API probes: 1 success, 2 expected 400 validation failures. Browser: 1 successful live run, 1 Phase 1 reveal, 1 Phase 2 unavailable-state selection, 5 additional route navigations without completed page-state verification.

