# AIMED frontend/backend integration checklist

Audit date: 18 December 2026. Statuses reflect files and verification actually available. A `PARTIAL` item has evidence of some implementation but not the full acceptance criteria. `BLOCKED` means the required interface/runtime capability is absent here. `NOT STARTED` means no implementation was made in this integration pass. Full route evidence: [AIMED_API_ENDPOINT_MAPPING.md](docs/AIMED_API_ENDPOINT_MAPPING.md). Audit detail: [FRONTEND_BACKEND_INTEGRATION_AUDIT.md](docs/FRONTEND_BACKEND_INTEGRATION_AUDIT.md).

| Feature | Status | Evidence | Verification | Blocker / remaining work |
|---|---|---|---|---|
| Existing React frontend preserved | DONE | `aimed-frontend/src/` retained from supplied archive | Source inspection | — |
| Existing navigation preserved or improved | DONE | `aimed-frontend/src/main.tsx` | Source inspection | — |
| Existing design theme retained | DONE | `aimed-frontend/src/style.css` | Source inspection | — |
| Existing device viewer retained | DONE | `aimed-frontend/src/Device.tsx`, `Lab.tsx` | Source inspection | Still illustrative schematic. |
| Existing virtual lab retained and connected | PARTIAL | `aimed-frontend/src/Lab.tsx` | Source inspection | Lab remains a separate nondimensional benchmark, not the design bridge. |
| Existing Studio retained and improved | PARTIAL | `aimed-frontend/src/Studio.tsx` | Source inspection | Local prototype, not backend geometry editor. |
| Existing equation page retained | DONE | `aimed-frontend/src/Research.tsx` | Source inspection | Recorded benchmark results, not live API. |
| Existing comparison page retained | DONE | `aimed-frontend/src/RunComparison.tsx` | Source inspection | Benchmark evidence only. |
| Existing Judge Mode retained | DONE | `aimed-frontend/src/main.tsx` | Source inspection | It does not demonstrate live device simulation/discovery. |
| No unnecessary feature removals | DONE | Original page/component files retained | Archive/source comparison | — |
| Correct AIMED backend identified | DONE | `backend/app.py` | Route inventory via `.venv\Scripts\python.exe` | — |
| OpenAPI schema inspected | DONE | `backend/app.py`, `build_openapi_spec` | Registered Starlette route inventory | Schema lists routes but response schemas are generic. |
| Actual API contract documented | DONE | `docs/AIMED_API_ENDPOINT_MAPPING.md` | Cross-checked all route definitions | — |
| API base URL configured through environment variables | DONE | `aimed-frontend/src/api.ts`, `.env.example` | Source inspection | — |
| Device catalog connected | PARTIAL | `aimed-frontend/src/api.ts`, `main.tsx` | Source inspection | Search is wired; category and other filters not yet wired. |
| Device details connected | NOT STARTED | Endpoint mapped in docs | — | Detail view not implemented. |
| Template cloning connected | PARTIAL | `aimed-frontend/src/main.tsx` | Request constructed against route | Not exercised in browser; success currently uses alert. |
| Design CRUD connected | NOT STARTED | Routes mapped in docs | — | Studio still local. |
| Geometry endpoints connected | NOT STARTED | Routes mapped in docs | — | — |
| Material endpoints connected | PARTIAL | `aimed-frontend/src/api.ts`, `main.tsx` | Source inspection | Catalog list only; property/detail/assignment UI absent. |
| Physics endpoints connected | NOT STARTED | Routes mapped in docs | — | — |
| Simulation endpoints connected | NOT STARTED | Routes mapped in docs | — | Separate benchmark UI remains; bridge not wired. |
| Discovery endpoints connected | BLOCKED | No HTTP discovery routes in `backend/app.py` | Route inventory | Requires backend API adapter. |
| Reliability endpoints connected | BLOCKED | No FIM/UQ/confounding HTTP routes | Route inventory | Requires backend API adapter. |
| Result/report endpoints connected | BLOCKED | No report/result retrieval route | Route inventory | Pipeline artifacts exist on disk only. |
| CORS verified | PARTIAL | `backend/app.py` has wildcard CORS middleware | Source inspection | No live origin request; production should use explicit origins. |
| API error handling verified | PARTIAL | `api.ts` parses structured error envelope | Source inspection | No browser/API failure path exercised. |
| All 36 catalog entries load from backend | PARTIAL | Catalog route and query wired | Backend test `test_01_catalog_all_36_templates_and_assets` passed in current regression run | Browser rendering not verified. |
| Device search works | PARTIAL | `useDevices(search)` sends `q` | Source inspection | Browser test unavailable. |
| Category filters work | NOT STARTED | Backend supports category query | — | UI filter absent. |
| Material filters work | NOT STARTED | Backend supports material query | — | UI filter absent. |
| Physics filters work | NOT STARTED | Backend supports physics query | — | UI filter absent. |
| Device details work | NOT STARTED | Detail route exists | — | — |
| Preview assets load | NOT STARTED | SVG asset route exists | — | UI not connected. |
| Capability statuses are accurate | PARTIAL | Catalog displays backend catalog/solver capability labels when present | Source inspection | Browser/data verification absent. |
| Template cloning works | PARTIAL | Frontend clone request; backend clone regression test passed | Backend test `test_02_template_cloning_and_user_isolation` | UI request not run. |
| Built-in templates remain immutable | DONE | Clone service and repository behavior | Backend test `test_02_template_cloning_and_user_isolation` | — |
| Actual backend geometry is loaded | NOT STARTED | Geometry route documented | — | Device viewer still schematic. |
| All physical region IDs are rendered | NOT STARTED | Backend has regions | — | — |
| Channel region is represented | PARTIAL | Static viewer contains channel-like schematic region | Source inspection | Not bound to backend region IDs. |
| Body contact is represented where configured | PARTIAL | Existing schematic may show terminal/contact | Source inspection | Not configured from backend geometry. |
| Terminal anchors are correct | NOT STARTED | — | — | — |
| Layer selection works | PARTIAL | Existing viewer controls retained | Source inspection | Controls are over illustrative geometry. |
| Region selection works | PARTIAL | Existing viewer supports selection | Existing frontend verify test inspected, not run | No backend IDs. |
| Material coloring works | NOT STARTED | — | — | — |
| Physical coordinates are handled correctly | NOT STARTED | — | — | — |
| Unit annotations are correct | NOT STARTED | — | — | Device geometry not connected. |
| Field visualization uses actual solver output | BLOCKED | Current `Lab.tsx` uses a separate benchmark; bridge is not wired | Source inspection | Need design simulation field schema and registration. |
| Interactive 2D canvas works | PARTIAL | `aimed-frontend/src/Studio.tsx` SVG prototype | Source inspection | Local draft only. |
| Region creation works | PARTIAL | Prototype controls only | Source inspection | Not sent to geometry API. |
| Region deletion works | PARTIAL | Prototype controls only | Source inspection | Not sent to geometry API. |
| Region movement works | NOT STARTED | — | — | — |
| Region resizing works | PARTIAL | Limited prototype dimensions | Source inspection | Not backend persisted. |
| Polygon support implemented | NOT STARTED | — | — | — |
| Material assignment works | NOT STARTED | Backend route exists | — | UI absent. |
| Doping editing works | PARTIAL | Prototype draft fields | Source inspection | Not schema-driven or persisted. |
| Terminal editing works | PARTIAL | Prototype draft fields | Source inspection | Not backend persisted. |
| Interface editing works | NOT STARTED | Backend route exists | — | UI absent. |
| Undo/redo works | PARTIAL | Existing prototype retains limited history | Source inspection | Not backend-aware. |
| Geometry validation works | NOT STARTED | Backend validation route exists | — | UI absent. |
| Backend persistence works | NOT STARTED | CRUD/geometry endpoints exist | — | Studio uses localStorage. |
| Design versioning works | NOT STARTED | Backend version routes exist | — | UI absent. |
| Built-in template selection works | PARTIAL | Live catalog items now appear | Source inspection | Browser not exercised. |
| Design cloning works | PARTIAL | Clone action implemented | Backend clone test passed | Browser not exercised. |
| Draw-from-scratch workflow works | NOT STARTED | Custom design API exists | — | UI absent. |
| Import design workflow works | NOT STARTED | Backend import endpoints exist | — | UI absent. |
| Available CAD adapters are correctly reported | NOT STARTED | Import adapters exist | Backend test inspected | UI absent. |
| Unsupported formats are handled honestly | NOT STARTED | Backend import service reports adapter unavailable | Backend regression test covers GDS | UI absent. |
| Chip floorplan builder works | PARTIAL | Backend endpoint exists | Backend test `test_05_custom_floorplan_crud_and_versions` passed | Frontend absent. |
| Device geometry and chip floorplan remain separate | PARTIAL | Separate backend create routes | Source inspection | UI distinction absent. |
| Device design is connected to solver configuration | NOT STARTED | Simulation bridge exists | Backend test `test_07_end_to_end_sic_mosfet_to_aimed_simulation` passed | Frontend has no design simulation flow. |
| Electrical controls work | PARTIAL | Existing benchmark controls; bridge supports vgs/vds | Source inspection | Controls not wired to bridge. |
| Thermal controls work | PARTIAL | Existing benchmark control; bridge supports ambient temperature | Source inspection | Controls not wired to bridge. |
| Mechanical controls work where supported | NOT STARTED | Bridge input has no mechanical operating control | Source inspection | Unsupported by current HTTP request schema. |
| Material configuration is supported | PARTIAL | Material assignment API exists | Route and service inspection | Frontend assignment absent. |
| Design preflight works | NOT STARTED | Backend route exists | Backend regression test covers preflight | Frontend absent. |
| Simulation execution works | NOT STARTED | Backend synchronous bridge route exists | Backend end-to-end test passed | Frontend request absent. |
| Simulation progress is displayed | BLOCKED | Bridge is synchronous; no job/status route | Route inventory | Requires asynchronous job support for progress. |
| Solver failure is handled | PARTIAL | API error wrapper surfaces backend errors | Source inspection | No UI run integration. |
| Current-density fields load | BLOCKED | No frontend bridge or documented response field-map contract | Route/schema inspection | Confirm output and add renderer. |
| Temperature fields load | BLOCKED | Same as above | Route/schema inspection | Confirm output and add renderer. |
| Stress fields load | BLOCKED | Same as above | Route/schema inspection | Confirm output and add renderer. |
| Time-dependent visualization works where supported | BLOCKED | No time-series result endpoint | Route inventory | Requires result schema/API. |
| Field-to-geometry registration is verified | BLOCKED | No mesh-to-design mapping contract | Source inspection | Must verify before plotting fields. |
| Before/after experiment comparison works | NOT STARTED | Existing comparison is benchmark-run based | Source inspection | Persistent design run history absent. |
| Discovery target selection works | NOT STARTED | Template has discovery-target metadata | — | No live discovery route/UI. |
| Supported discovery methods are connected | BLOCKED | No HTTP discovery route | Route inventory | Add backend adapter. |
| Joint schedule works | BLOCKED | Internal pipeline exists only | Route inventory | Add backend adapter. |
| Hybrid schedule works | BLOCKED | Internal pipeline exists only | Route inventory | Add backend adapter. |
| Staged schedule works | BLOCKED | Internal pipeline exists only | Route inventory | Add backend adapter. |
| STLSQ results load | BLOCKED | No HTTP discovery route | Route inventory | — |
| PySR results load | BLOCKED | No HTTP discovery route | Route inventory | — |
| Candidate equations display correctly | PARTIAL | Recorded benchmark UI exists | Source inspection | Not live results. |
| Coefficients display correctly | PARTIAL | Recorded benchmark UI exists | Source inspection | Not live results. |
| Units are preserved | NOT STARTED | — | — | No connected equation response schema. |
| Equation before/after comparison works | PARTIAL | Existing research page compares benchmark candidates | Source inspection | Not connected to device run. |
| Missing-term highlighting works | PARTIAL | Existing benchmark visualization | Source inspection | Not live. |
| Ground-truth leakage is prevented | PARTIAL | Existing UI/export exclusion noted in supplied integration map | Source inspection | Recheck after API integration. |
| Held-out metrics display correctly | PARTIAL | Existing recorded validation UI | Source inspection | Not connected to backend API. |
| Model A connected | NOT STARTED | Backend simulation supports model types | — | Frontend not connected. |
| Model B connected | NOT STARTED | Backend simulation supports model types | — | Frontend not connected. |
| AI_DISCOVERED connected | NOT STARTED | Internal model interface exists | — | No HTTP discovery route. |
| Model comparison works | PARTIAL | Existing benchmark comparison | Source inspection | Not actual design bridge output. |
| RMSE and MAE display correctly | PARTIAL | Existing recorded benchmark UI | Source inspection | No live design result. |
| NRMSE display correctly | PARTIAL | Existing recorded benchmark UI | Source inspection | No live design result. |
| Physical constraint diagnostics work | PARTIAL | Backend internal constraint module exists | Source inspection | No HTTP API. |
| Structural rank displays correctly | PARTIAL | Existing recorded benchmark evidence | Source inspection | Not live API. |
| Fisher Information Matrix displays correctly | PARTIAL | Existing recorded benchmark evidence | Source inspection | Not live API. |
| Profile likelihood is displayed | PARTIAL | Existing recorded benchmark evidence | Source inspection | Not live API. |
| Confounding analysis is connected | BLOCKED | Internal module exists without HTTP route | Route inventory | — |
| Hidden-field reconstruction is connected | BLOCKED | Internal module exists without HTTP route | Route inventory | — |
| UQ results are connected | BLOCKED | Internal module exists without HTTP route | Route inventory | — |
| Calibration limitations are visible | PARTIAL | Existing research content | Source inspection | Revisit for live backend use. |
| Active experiment design is connected | BLOCKED | Internal module exists without HTTP route | Route inventory | — |
| Closed-loop results are connected | BLOCKED | Internal module exists without HTTP route | Route inventory | — |
| Guided introduction works | DONE | Judge mode in `main.tsx` | Source inspection | — |
| Device selection works | PARTIAL | Catalog search and clone action | Source inspection | Not in guided mode. |
| Physical experiment is demonstrated | PARTIAL | Synthetic benchmark lab | Source inspection | Clearly distinguish from device experiment. |
| Actual simulation is demonstrated | BLOCKED | Frontend not wired to design simulation | Route inventory/source review | — |
| Missing physics is explained | PARTIAL | Existing explanatory physics page | Source inspection | Not derived from backend design. |
| Real equation discovery is demonstrated | BLOCKED | No discovery HTTP route | Route inventory | — |
| Before/after equations are shown | PARTIAL | Recorded benchmark research page | Source inspection | Not live discovery. |
| Identifiability is explained | PARTIAL | Existing evidence view | Source inspection | Benchmark evidence only. |
| Uncertainty is explained | PARTIAL | Existing evidence view | Source inspection | Benchmark evidence only. |
| Validation limitations are communicated | PARTIAL | Research content | Source inspection | — |
| Navigation and pause/resume work | PARTIAL | Basic guide navigation exists | Source inspection | Pause/resume not separately verified. |
| Quick-profile report connected | NOT STARTED | Report artifact exists on disk | File inspection | No API. |
| Standard-profile report connected | NOT STARTED | Report route absent | Route inventory | Artifact/API not connected. |
| Experiment history connected | NOT STARTED | Browser-only archive exists | `archive.ts` inspection | No backend experiment store. |
| Design versions preserved | NOT STARTED | Backend snapshots exist | Route inspection | UI integration absent. |
| Result provenance displayed | NOT STARTED | — | — | No run/result UI contract. |
| Export functionality works | PARTIAL | Existing JSON export | Source inspection | Limited to frontend-local data. |
| Synthetic and experimental results are distinguished | PARTIAL | Benchmark/archive labels indicate synthetic | Source inspection | Revisit full product wording and reporting. |
| Existing 54 backend tests pass | DONE | All 54 existing repository tests passed | `.venv\Scripts\python.exe -m unittest discover -s tests -v` completed: `Ran 54 tests in 834.868s`, `OK` | — |
| New backend tests pass | NOT STARTED | No backend code changed | — | No new endpoints added. |
| Frontend unit tests pass | BLOCKED | Node/npm installed locally and dependencies installed, but supplied Playwright test could not connect to Vite at 127.0.0.1:5173 | `npm ci` succeeded; `npm test` failed on `ERR_CONNECTION_TIMED_OUT` at initial navigation | Desktop browser cannot reach the local service process from this execution environment. |
| API integration tests pass | NOT STARTED | — | — | — |
| Playwright E2E tests pass | BLOCKED | Node/npm unavailable | Frontend dependency install unavailable | — |
| Frontend production build succeeds | DONE | TypeScript check and Vite production build completed | `npm run build` with project-local Node.js v24.24.0; transformed 2,386 modules and wrote `dist/` | Non-fatal upstream “use client” directive warnings from bundling. |
| Backend starts correctly | PARTIAL | Uvicorn launched and in-process Starlette TestClient verified `/health` and `/openapi.json` (200) | `TestClient(app)` health/schema check | Direct host-level HTTP request timed out in this execution environment. |
| Streamlit still works | PARTIAL | Streamlit launched and printed URL `http://127.0.0.1:8501`; its smoke test passed in the 54-test suite | Startup command and `test_streamlit_app_smoke` | Host-level HTTP availability not confirmed. |
| Frontend starts separately | PARTIAL | Vite 8.4.4 started and reported ready at `http://127.0.0.1:5173/` | `npm run dev -- --host 127.0.0.1 --port 5173` | The desktop browser and Playwright runner timed out when connecting to the service. |
| No major console errors | NOT STARTED | — | — | No browser run. |
| No critical API errors | NOT STARTED | — | — | No browser/API run. |
| No broken navigation | NOT STARTED | Existing tests inspected, not run | — | Browser runtime unavailable. |
| Environment setup documented | PARTIAL | `.env.example`, frontend README, root README | Source inspection | Startup command added below; install instructions need Node. |

## Startup commands

```powershell
# From repository root; launches all three services and opens the frontend.
.\start-aimed.ps1
```

The project-local Node.js v24.24.0 runtime and lockfile dependencies are installed under `aimed-frontend/.tools/` and `aimed-frontend/node_modules/`. The runtime archive checksum was verified against the official release checksum.

The live API identity can be inspected at `http://127.0.0.1:8000/openapi.json`; interactive API docs are at `http://127.0.0.1:8000/docs`.
