# AIMED API endpoint mapping

Inspected from `backend/app.py` and the registered Starlette routes on 18 December 2026. The service identifies as **AIMED Device Design Library API**, version 1.0.0, OpenAPI 3.1.0. It is not the CouplingLab AI API documented in the supplied frontend's previous `BACKEND_INTEGRATION_MAP.md`. The app registers 54 Starlette routes including `/health`, `/openapi.json`, `/docs`; there are 51 application API/asset routes. The generated OpenAPI `paths` includes the 51 application paths (HEAD is omitted).

All JSON operations return `{success:true,data:<value>,message:<text>}` or `{success:false,error:{code,message,details}}`. Design routes use the configured development user unless `AIMED_REQUIRE_AUTH=true`, in which case caller identity is read by `backend/auth.py`. Frontend calls now unwrap successful envelopes, surface structured API errors, and send the HTTP verb implied by the operation. Development requests proxy `/aimed-api/*` to `VITE_AIMED_API_BASE_URL`; production uses that environment variable directly, defaulting to `http://127.0.0.1:8000`.

## Routes present in this backend

| Method and path | Handler / input | Result and frontend status |
|---|---|---|
| GET `/openapi.json`, `/health` | `backend/app.py` | API identity/schema and health; used for connection status. |
| GET `/api/v1/library/devices?q&category&design_level&material&physics&readiness&source&limit&offset` | `catalog_routes.list_devices` | `{items,total,limit,offset}`; frontend device catalog query connected. |
| GET `/api/v1/library/devices/search?q...` | `catalog_routes.search_devices` | Same catalog result. |
| GET `/api/v1/library/categories` | `catalog_routes.list_categories` | Category counts. |
| GET `/api/v1/library/devices/{device_id}` | `catalog_routes.get_device` | Template detail, or `TEMPLATE_NOT_FOUND`. |
| GET `/api/v1/library/devices/{device_id}/geometry` | `catalog_routes.get_device_geometry` | `geometry`, `geometry_blueprint`, and `structure`. |
| GET `/api/v1/library/devices/{device_id}/physics` | `catalog_routes.get_device_physics` | Modules, module detail, candidates and discovery targets. |
| GET `/api/v1/library/devices/{device_id}/materials` | `catalog_routes.get_device_materials` | Material slots and regions. |
| GET `/api/v1/library/devices/{device_id}/sources` | `catalog_routes.get_device_sources` | Sources and PDKs. |
| GET `/api/v1/library/physics`, `/api/v1/library/pdks`, `/api/v1/library/sources` | `catalog_routes` | Catalog values. |
| GET `/assets/aimed-design-library/svg/{filename}` | `catalog_routes.serve_svg_asset` | Sanitized SVG. |
| GET `/api/v1/library/materials?q&family`, `/api/v1/library/materials/search` | `material_routes.list_materials` | `{materials,total}`; frontend material catalog query connected. |
| GET `/api/v1/library/materials/{material_id}` | `material_routes.get_material` | Material record. |
| GET `/api/v1/library/materials/{material_id}/properties` | `material_routes.get_material_properties` | `{material_id,properties}`. |
| POST `/api/v1/materials` | JSON material | Create material. |
| PUT `/api/v1/materials/{material_id}` | JSON update | Update material. |
| POST `/api/v1/materials/{material_id}/properties` | JSON property | Record property. |
| POST `/api/v1/designs/from-template/{template_id}` | Optional `{name,description,design_id}` | Clone template, 201. Frontend catalog offers clone action. |
| POST `/api/v1/designs/custom`, `/api/v1/designs/floorplan` | JSON design/floorplan with required `name` | Create custom design or floorplan. |
| POST `/api/v1/designs` | Validated design JSON | Create design. |
| GET `/api/v1/designs?q&design_level&limit&offset` | Query filters | `{items,total}` for current user. |
| GET, PUT, DELETE `/api/v1/designs/{design_id}` | Design ID; PUT JSON | Read/update/soft-delete owned design. |
| POST `/api/v1/designs/{design_id}/duplicate` | Optional `{name}` | Duplicate design. |
| GET, POST `/api/v1/designs/{design_id}/versions` | POST optional `{change_note}` | List snapshots / create snapshot. |
| POST `/api/v1/designs/{design_id}/restore/{version_id}` | IDs | Restore saved snapshot. |
| GET, PUT `/api/v1/designs/{design_id}/geometry` | PUT geometry JSON | Read/replace geometry. |
| POST `/api/v1/designs/{design_id}/geometry/regions` | Region JSON | Add region. |
| PUT, DELETE `/api/v1/designs/{design_id}/geometry/regions/{region_id}` | Region ID; PUT region JSON | Edit/delete region. |
| POST `/api/v1/designs/{design_id}/geometry/interfaces` | Interface JSON | Add interface. |
| POST `/api/v1/designs/{design_id}/geometry/validate` | No body required | Geometry validation report. |
| POST `/api/v1/designs/{design_id}/geometry/repair-sic` | Optional `{physical_width_um,physical_height_um}` | Repair schematic blueprint. |
| POST `/api/v1/designs/{design_id}/materials/assign` | `{region_id,material_id}` | Assign material to region. |
| GET, PUT `/api/v1/designs/{design_id}/physics` | PUT `{physics_selection,couplings}` | Get/update physics configuration. |
| GET `/api/v1/designs/{design_id}/physics/compatibility` | Design ID | Compatibility report. |
| POST `/api/v1/designs/{design_id}/validate`; GET `/readiness` | Design ID | Ten-flag readiness evaluation. |
| POST `/api/v1/designs/{design_id}/simulate/preflight` | Design ID | Solver readiness, blocking errors and warnings. |
| POST `/api/v1/designs/{design_id}/simulate/run` | `{model_type,vds_V,vgs_V,tamb_K,compare_with_baseline}` | Synchronous `SimulationBridgeService.execute_simulation` result when geometry, materials, physics, boundary conditions, mesh, and supported template preflight passes; otherwise 422. Inputs are volts and kelvin; configuration comes from the saved device design. |
| POST `/api/v1/simulation/benchmark` | `{vds_V,vgs_V,tamb_K,top_traction_MPa,side_mode}` | Runs the standalone synthetic AIMED Model A solver on the quick profile. Voltage, temperature, traction, and boundary mode are validated in their physical input units. Output field arrays (current density, temperature rise, stress) and time are nondimensional. This endpoint is distinct from design-specific preflight/simulation. |
| GET `/api/v1/research/discovery/{phase1\|phase2\|aimed}?noise_index&method` | Saved-result selector | Reads the original Phase 1 report, Phase 2 analysis report (which has no standalone recovered equation), or the newer AIMED standard-profile report. Each response labels its source file and unavailable results. |
| GET `/api/v1/research/evidence` | No body | Reads Phase 1 validation, Phase 2 intervention/diagnostic data, and newer AIMED validation metrics from their separate saved reports; all are labeled synthetic. |
| POST `/api/v1/imports/upload` | Multipart `file` | Import inspection job. |
| GET `/api/v1/imports/{job_id}` | Job ID | Import job status. |
| POST `/api/v1/imports/{job_id}/finalize` | `{name,unit_scale,layer_map,design_level}` | Finalize import draft. |

## Research operations absent

The frontend no longer calls CouplingLab's absent `/api/scenarios`, `/api/passive/{index}`, `/api/live`, `/api/discovery/{level}`, `/api/validation/{level}`, `/api/intervention/{index}`, or `/api/diagnostics` routes. Read-only research adapters expose the repository's saved reports with source labels; they do not train new models or represent saved results as live design-solver output. The live Lab run uses the standalone synthetic AIMED benchmark solver. Design-specific simulation remains gated by the design readiness route.

The backend currently configures wildcard CORS in `backend/app.py`; this was inspected in source, not confirmed against an externally running server. Replace wildcard policy with deployment-specific origins before production deployment.
