# Backend integration map

On 18 December 2026, GET /openapi.json at 127.0.0.1:8000 returned CouplingLab AI 0.1.0, OpenAPI 3.1, with seven paths. The adjacent mathathon project contains the matching FastAPI handlers. All seven routes are connected. Successful response schemas in OpenAPI are empty objects, so the frontend contracts reflect the handler outputs and the existing research client's interfaces.

| Feature | Method and route | Input | Returned data and usage |
|---|---|---|---|
| Connection | GET /openapi.json | None | Validate title and path dictionary using Zod |
| Saved conditions | GET /api/scenarios | None | Condition arrays, select replay by index |
| Replay | GET /api/passive/{index} | Integer index | Saved synthetic fields, time, axis, observations and condition metadata |
| Solver | POST /api/live | OperatingPoint with bias [0.35,1.35], ambient [-0.12,0.22], bend [-1.3,1.3], noise from 0/.001/.01/.05 and placement from empty/spread/hot/sink | Synchronous Phase 2 simulation, time-indexed current density, temperature and stress maps, observations and configuration. All quantities nondimensional |
| Discovery evidence | GET /api/discovery/{level} | Noise index 0–2 | Phase 1 candidate equations, support and coefficient errors. Display is read-only. Planted law and truth are excluded from discovery UI and exports |
| Holdout evaluation | GET /api/validation/{level} | Noise index 0–2 | Baseline, recovered and reference response arrays, residuals and normalized RMSE |
| Identifiability evidence | GET /api/intervention/{index} | Passive condition index, UI uses 0 | Intervention responses, model evidence, profile intervals and narrowing |
| Constraint diagnostics | GET /api/diagnostics | None | Constraint ablations and aging sweep. UI renders acceptance checks |

The schema declares no authentication or job queue. Invalid model inputs return 422 with detail. Unknown archive indices return 404. Missing benchmark resources can return 503. The service layer handles timeouts, cancellation and HTTP failures. Reads use TanStack Query with one retry. Solver submissions require an explicit action and have no automatic retry.

## Integration gaps

The supplied project description identifies a different Starlette service. No catalog, template details, clone, physical geometry, materials, physics catalog, import, design validation, mesh generation, SiC preflight, dimensional device solver, new discovery job, FIM or server-side report route appears in this schema. Substituting a different endpoint for these operations would misidentify the scientific data. The library therefore presents one local illustration, cloned sketches use browser storage, and Phase 1 discovery evidence stays independent of Phase 2 runs.

No separate asset path is required. The development server proxies only /research-api to the configured API. An origin probe on /openapi.json did not return Access-Control-Allow-Origin. For production, use a same-origin reverse proxy and set VITE_AIMED_API_BASE_URL to its prefix before building. Alternatively configure the backend CORS middleware with the exact deployed frontend origin, GET and POST methods and the Content-Type header. The frontend does not change backend policy.

