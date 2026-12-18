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
| Simulation | POST `/simulate/run` invokes `SimulationBridgeService` after geometry/material/physics/boundary/mesh preflight and accepts physical `vds_V`, `vgs_V`, and `tamb_K`. | The Lab posts physical values to `/api/v1/simulation/benchmark`, which runs the existing AIMED Model A solver on its quick profile and returns normalized fields. It is explicitly synthetic and not a design simulation. | Keep design readiness and standalone benchmark routes distinct. |
| Discovery | `/api/v1/research/discovery/{phase1|phase2|aimed}` reads the original Phase 1 report, Phase 2 analysis report, and newer AIMED pipeline report. Phase 2 has no standalone recovered equation in its saved report. | Discovery shows planted and recovered equations when present, labels the method/noise/source, and explicitly reports missing equations. | Do not merge saved results or reconstruct absent Phase 2 equations. |
| Identifiability | `/api/v1/research/evidence` reads Phase 2 structural rank, profile intervals, constraints, and passive/intervention confounding metrics from `results/report.json`. | Reliability view switches between saved passive and controlled-bending comparisons. | Keep synthetic provenance and reported metric units visible. |
| Uncertainty/validation | `/api/v1/research/evidence` reads Phase 1 validation and newer AIMED Level 1/2 validation metrics from their respective result files. | Comparison view labels the benchmark and source report; Level 3 real-device validation remains explicitly unclaimed. | Do not present synthetic validation as real-device validation. |
| Reports | `results_quick_run/reports/final_report.json` and pipeline outputs exist. No report endpoint. | Browser-session archive and JSON export. | Add report API or explicit local report import. |
| Import | Upload/inspect/status/finalize routes exist; import adapters under `backend/aimed_library/importers/`. | No frontend workflow. | Connect import UI, report adapter availability from backend. |
| Authentication | `backend/auth.py`; optional request identity header controlled by `AIMED_REQUIRE_AUTH`. | Client does not inject user identity. | Document dev user and implement identity when auth is enabled. |
| CORS | Wildcard origins/methods/headers in `backend/app.py`. | Vite proxy now targets configured API. | Use explicit production origins and verify deployed origin. |

## Payload and storage findings

REST handlers use `{success,data,message}` envelopes and structured errors. Catalog records use backend template IDs (`id`), `material_slots`, `physics_modules`, and nested `capability`; the library response is `{items,total,limit,offset}`. Template clone uses `{name,description,design_id?}`. Simulation inputs are `model_type`, `vds_V`, `vgs_V`, `tamb_K`, and `compare_with_baseline`; it is synchronous and gated by readiness. Exact routes and behavior are catalogued in `docs/AIMED_API_ENDPOINT_MAPPING.md`.

The supplied `src/api.ts` assumed unrelated CouplingLab research routes and now uses the AIMED base URL, `/aimed-api` development proxy, response envelope unwrapping, HTTP methods, cancellation/timeout, and structured errors. The frontend library, materials, saved research views, and standalone simulation use registered API routes. Design-specific simulation remains gated by backend readiness.

## Verification limits and next work

The device viewer remains a schematic and Studio drafts remain local; neither is represented as a validated physical design. The standalone Lab is synthetic, and Phase 1/Phase 2/AIMED research evidence is read from saved reports without rerunning training. Run history is persisted in the browser archive. Backend CORS was inspected in source; Vite development requests use the local proxy.
