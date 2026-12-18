# API Reference (`AIMED Device Design Library v1.0`)

All endpoints return:
- Success: `{"success": true, "data": ..., "message": "..."}`
- Error: `{"success": false, "error": {"code": "...", "message": "...", "details": [...]}}`

## Key Endpoints
- **Catalog**: `GET /api/v1/library/devices`, `GET /api/v1/library/devices/search`, `GET /api/v1/library/categories`, `GET /api/v1/library/devices/{device_id}`, `/geometry`, `/physics`, `/materials`, `/sources`, `GET /api/v1/library/physics`, `/pdks`, `/sources`, `GET /assets/aimed-design-library/svg/{filename}`
- **Materials**: `GET /api/v1/library/materials`, `/search`, `/{material_id}`, `/{material_id}/properties`, `POST /api/v1/materials`, `PUT /api/v1/materials/{material_id}`, `POST /api/v1/materials/{material_id}/properties`
- **Add Design & CRUD**: `POST /api/v1/designs/from-template/{template_id}`, `POST /api/v1/designs/custom`, `POST /api/v1/designs/floorplan`, `POST|GET /api/v1/designs`, `GET|PUT|DELETE /api/v1/designs/{design_id}`, `POST /api/v1/designs/{design_id}/duplicate`, `GET|POST /api/v1/designs/{design_id}/versions`, `POST /api/v1/designs/{design_id}/restore/{version_id}`
- **Geometry & Physics**: `GET|PUT /api/v1/designs/{design_id}/geometry`, `POST /regions`, `PUT|DELETE /regions/{region_id}`, `POST /interfaces`, `POST /validate`, `POST /repair-sic`, `POST /materials/assign`, `GET|PUT /physics`, `GET /physics/compatibility`
- **Validation & Simulation**: `POST /api/v1/designs/{design_id}/validate`, `GET /readiness`, `POST /simulate/preflight`, `POST /simulate/run`
- **Imports**: `POST /api/v1/imports/upload`, `GET /api/v1/imports/{job_id}`, `POST /api/v1/imports/{job_id}/finalize`
- **OpenAPI / Docs**: `GET /health`, `GET /openapi.json`, `GET /docs`

## Example Verification Requests
```powershell
curl.exe -s "http://127.0.0.1:8000/api/v1/library/devices?category=power_mosfet&material=sic"
curl.exe -s -X POST "http://127.0.0.1:8000/api/v1/designs/from-template/sic_planar_mosfet" -H "X-AIMED-User: alice" -H "Content-Type: application/json" -d "{\"name\":\"My SiC MOSFET\"}"
```
