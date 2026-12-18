# Device Library Backend Architecture

## 1. Existing Project Stack
- **Python**: `3.12.10` (`.venv`)
- **HTTP / ASGI Framework**: `Starlette 1.10.0` + `Uvicorn 0.58.0` + `python-multipart 0.0.36` (matching existing `.venv` runtime; zero conflicting framework installs)
- **Database**: `SQLite 3.49.1` (`WAL` mode, foreign keys enabled, tracked via `schema_migrations`)
- **Schema Validation**: `jsonschema 4.26.0` (Draft 2020-12)
- **Physics & Discovery Engine**: Existing `src/aimed/` (`SiCMOSFETSimulator`, `models.py`, `discovery.py`)

## 2. Backend Module Layout (`backend/`)
- `backend/app.py`: ASGI app factory (`create_app`), CORS, exception handling, `/health`, `/openapi.json`, `/docs`.
- `backend/config.py`, `backend/auth.py`, `backend/logging_utils.py`: Config, `X-AIMED-User`/Bearer ownership checks, scrubbed structured JSON logging.
- `backend/db/`: `connection.py` + `migrations.py` (`001_initial_library`).
- `backend/aimed_library/`:
  - `catalog/`, `schemas/`, `templates/`, `assets/svg/`, `import_manifest.json` (36 SHA-256-verified package files).
  - `repositories/`: `CatalogRepository` (cached JSON + SQLite seeder), `MaterialRepository`, `DesignRepository`.
  - `services/`: `CatalogService`, `CloningService`, `DesignService`, `GeometryService`, `MaterialService`, `PhysicsService`, `SimulationBridgeService`.
  - `validators/`: `schema_validator.py`, `geometry_validator.py`, `readiness_validator.py`.
  - `importers/`: `base.py`, `adapters.py`, `import_service.py`.
  - `routes/`: `catalog_routes.py`, `material_routes.py`, `design_routes.py`, `import_routes.py`.
