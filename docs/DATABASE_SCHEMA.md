# Database Schema & Migrations

Migrations are managed in `backend/db/migrations.py` and tracked in `schema_migrations` (`001_initial_library`).

## Tables
1. `device_templates`: Immutable mirrored records of all 36 catalog templates (`template_id` PK, indexed on `category`, `design_level`).
2. `user_device_designs`: User-owned editable designs (`design_id` PK, indexed on `owner_id`, `architecture_template_id`, `design_level`, with `deleted_at` soft deletion and optimistic `version` counter).
3. `materials`: Material definitions (`material_id` PK, indexed on `family`).
4. `material_properties`: Unit-tagged property records (`id` PK, `material_id` FK -> `materials`, `unit`, `conditions_json`, `model_json`, `validity_json`, `source_json`, `review_status`).
5. `device_design_assets`: Uploaded file metadata (`asset_id` PK, `storage_path` on disk, `sha256`, `size_bytes`; raw binary blobs are stored on disk, not in SQLite).
6. `design_validation_records`: Timestamped multi-stage readiness & error/warning snapshots.
7. `design_versions`: Full JSON design snapshots (`version_id`, `version_number`, `change_note`) enabling save/restore.
8. `import_jobs`: Staged file-import state tracking (`PREVIEW`, `adapter_unavailable`, `completed`, `failed`).

## Running Migrations
Migrations execute automatically on `create_app()`, or manually:
```powershell
.\.venv\Scripts\python.exe -c "from backend.config import get_backend_config; from backend.db.connection import connect_db; from backend.db.migrations import apply_migrations; cfg=get_backend_config(); print(apply_migrations(connect_db(cfg.db_path)))"
```
