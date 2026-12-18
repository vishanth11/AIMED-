# Frontend/backend integration audit

## Identity and structure

The supplied `aimed-frontend` archive was preserved in this repository. Its React/TypeScript/Vite application comprises `src/main.tsx`, `Device.tsx`, `Lab.tsx`, `Studio.tsx`, `Research.tsx`, `RunComparison.tsx`, `api.ts`, `archive.ts`, `contracts.ts`, and `style.css`. `package.json` uses React 19, TypeScript, Vite, TanStack Query, Zod, KaTeX, Recharts, and Lucide. Existing navigation, visual style, viewer, synthetic benchmark, Studio, research pages, and browser archive remain present.

The backend is Starlette in `backend/app.py`, wired to SQLite through `backend/db/connection.py` and migrations in `backend/db/migrations.py`. Routes are in `backend/aimed_library/routes/{catalog_routes,material_routes,design_routes,import_routes}.py`; their services and repositories are under `backend/aimed_library/{services,repositories}`. The scientific engine is under `src/aimed/`; the separate Streamlit interface is `app.py`.

`backend/app.py` reports title `AIMED Device Design Library API`, version 1.0.0, OpenAPI 3.1.0, and registers 51 Starlette routes (including health/schema/docs), with 48 application API/asset paths. It does not match the 7-path CouplingLab API named in the archive's original `docs/BACKEND_INTEGRATION_MAP.md`. The old map is retained as historical frontend context; the definitive current mapping is `docs/AIMED_API_ENDPOINT_MAPPING.md`.

## Module review

| Module | Existing status | Frontend status | Required action |
|---|---|---|---|
| Device catalog | GET `/api/v1/library/devices` accepts q/category/design_level/material/physics/readiness/source/limit/offset and returns items/total. | Connected to library search and renders actual catalog entries and backend capability labels. | Add category/material/physics filters and device detail views. |
| Design cloning | POST `/api/v1/designs/from-template/{template_id}` accepts optional name/description/design_id. | Clone action sends request; returned backend ID is surfaced. | Persist selected design context and show a non-modal success state. |
| Design persistence | CRUD, duplicate, version and restore routes in `design_routes.py`. | `Studio.tsx` still stores sketch drafts in localStorage. | Bind editor to design IDs and version routes. |
| Geometry editor | GET/PUT geometry, region CRUD, interfaces, validation and SiC repair routes. `GeometryService` and `geometry_validator.py`. | Existing limited SVG prototype remains local. | Integrate backend design geometry and mutations. |
| Materials | Material catalog/detail/properties, assignment routes; service backed by repository. | Material catalog list now loads backend data. | Add detail/property assignment UI linked to selected design. |
| Physics | Catalog, per-template physics, design configuration and compatibility routes. | Current page is explanatory benchmark content. | Bind selection and compatibility to backend. |
| Device readiness | POST `/validate`, GET `/readiness`, POST `/simulate/preflight`; readiness validator evaluates design flags. | Not connected. | Add readiness panel and preflight before run. |
| Simulation | POST `/simulate/run` invokes `SimulationBridgeService` after readiness succeeds. Inputs include model_type, vds_V, vgs_V, tamb_K and baseline compare. | `Lab.tsx` still runs a separate nondimensional benchmark, labeled as such. | Add a distinct design simulation workflow; confirm bridge outputs and provenance before field mapping. |
| Discovery | `src/aimed/discovery.py`, `pipeline.py`, `pysr_worker.py` implement engine functions. No matching HTTP route. | Recorded/synthetic benchmark UI remains. | Add small validated backend adapter if live discovery is approved as scope; no fabricated live status. |
| Identifiability | `src/aimed/identifiability.py`, `active_oed.py`, `confounding.py` exist. No HTTP route. | Existing benchmark evidence only. | Expose backend service adapter and display actual report schema. |
| Uncertainty/validation | `src/aimed/uncertainty.py`, `validation.py`, `constraints.py`, `generalization.py`; no HTTP routes. | Existing benchmark content, not design simulation metrics. | Add routes and provenance-aware views. |
| Reports | `results_quick_run/reports/final_report.json` and pipeline outputs exist. No report endpoint. | Browser-session archive and JSON export. | Add report API or explicit local report import. |
| Import | Upload/inspect/status/finalize routes exist; import adapters under `backend/aimed_library/importers/`. | No frontend workflow. | Connect import UI, report adapter availability from backend. |
| Authentication | `backend/auth.py`; optional request identity header controlled by `AIMED_REQUIRE_AUTH`. | Client does not inject user identity. | Document dev user and implement identity when auth is enabled. |
| CORS | Wildcard origins/methods/headers in `backend/app.py`. | Vite proxy now targets configured API. | Use explicit production origins and verify deployed origin. |

## Payload and storage findings

REST handlers use `{success,data,message}` envelopes and structured errors. Catalog records use backend template IDs (`id`), `material_slots`, `physics_modules`, and nested `capability`; the library response is `{items,total,limit,offset}`. Template clone uses `{name,description,design_id?}`. Simulation inputs are `model_type`, `vds_V`, `vgs_V`, `tamb_K`, and `compare_with_baseline`; it is synchronous and gated by readiness. Exact routes and behavior are catalogued in `docs/AIMED_API_ENDPOINT_MAPPING.md`.

The supplied `src/api.ts` assumed the unrelated research routes and returned API envelopes unprocessed. It now uses the AIMED base URL, `/aimed-api` development proxy, response envelope unwrapping, HTTP methods, cancellation/timeout, and structured errors. The frontend library and material catalog pages use backend read routes. Research and lab benchmark pages have not been rewritten or relabeled as connected device results.

## Verification limits and next work

This change connects catalog/material reads and template cloning, but is not a complete end-to-end integration. The current device viewer remains a schematic, Studio remains local, and the scientific lab remains a separate synthetic benchmark. Simulation output registration, geometry persistence, discovery/reliability APIs, experiment history, and report integration remain incomplete. Backend CORS was inspected in source; live network/CORS behavior was not independently verified. The supplied archive omitted `node_modules` in the final extraction; use its lockfile to install dependencies before building.
