"""Versioned SQLite schema migrations for AIMED Device Design Library."""

from __future__ import annotations

import sqlite3
from typing import Callable


MIGRATION_001_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL
);

-- A. Immutable built-in device templates
CREATE TABLE IF NOT EXISTS device_templates (
    template_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    display_name TEXT NOT NULL,
    category TEXT NOT NULL,
    design_level TEXT NOT NULL,
    short_description TEXT NOT NULL,
    operating_principle TEXT NOT NULL,
    structure_json TEXT NOT NULL,
    geometry_json TEXT NOT NULL,
    geometry_blueprint_json TEXT NOT NULL,
    material_slots_json TEXT NOT NULL,
    physics_modules_json TEXT NOT NULL,
    coupling_candidates_json TEXT NOT NULL,
    discovery_targets_json TEXT NOT NULL,
    simulation_profile_json TEXT NOT NULL,
    capability_json TEXT NOT NULL,
    sources_json TEXT NOT NULL,
    thumbnail TEXT NOT NULL,
    engineering_notes_json TEXT NOT NULL,
    library_version TEXT NOT NULL,
    imported_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_templates_category ON device_templates(category);
CREATE INDEX IF NOT EXISTS idx_templates_level ON device_templates(design_level);

-- B. User-owned editable device designs
CREATE TABLE IF NOT EXISTS user_device_designs (
    design_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    architecture_template_id TEXT,
    source_type TEXT NOT NULL,
    design_level TEXT NOT NULL,
    material_platform_json TEXT NOT NULL,
    geometry_json TEXT NOT NULL,
    geometry_blueprint_json TEXT NOT NULL,
    regions_json TEXT NOT NULL,
    terminals_json TEXT NOT NULL,
    interfaces_json TEXT NOT NULL,
    doping_profiles_json TEXT NOT NULL,
    material_assignments_json TEXT NOT NULL,
    physics_config_json TEXT NOT NULL,
    coupling_config_json TEXT NOT NULL,
    boundary_conditions_json TEXT NOT NULL,
    mesh_json TEXT NOT NULL,
    solver_json TEXT NOT NULL,
    imported_assets_json TEXT NOT NULL,
    pdk_reference TEXT,
    provenance_json TEXT NOT NULL,
    validation_status TEXT NOT NULL,
    capabilities_json TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_designs_owner ON user_device_designs(owner_id);
CREATE INDEX IF NOT EXISTS idx_designs_template ON user_device_designs(architecture_template_id);
CREATE INDEX IF NOT EXISTS idx_designs_level ON user_device_designs(design_level);

-- C. Material records
CREATE TABLE IF NOT EXISTS materials (
    material_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    family TEXT NOT NULL,
    crystal_structure TEXT,
    polytypes_json TEXT NOT NULL,
    doping_types_json TEXT NOT NULL,
    property_groups_required_json TEXT NOT NULL,
    sources_json TEXT NOT NULL,
    evidence_status TEXT NOT NULL,
    notes_json TEXT NOT NULL,
    is_builtin INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_materials_family ON materials(family);

-- D. Material property records (always enforces units and source provenance)
CREATE TABLE IF NOT EXISTS material_properties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id TEXT NOT NULL REFERENCES materials(material_id) ON DELETE CASCADE,
    property_id TEXT NOT NULL,
    value_json TEXT NOT NULL,
    unit TEXT NOT NULL,
    conditions_json TEXT NOT NULL,
    model_json TEXT,
    validity_json TEXT,
    uncertainty_json TEXT,
    source_json TEXT NOT NULL,
    review_status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_matprop_material ON material_properties(material_id);
CREATE INDEX IF NOT EXISTS idx_matprop_prop ON material_properties(property_id);

-- E. Uploaded CAD/layout/mesh/reference assets (metadata + disk URI, no raw blobs)
CREATE TABLE IF NOT EXISTS device_design_assets (
    asset_id TEXT PRIMARY KEY,
    design_id TEXT REFERENCES user_device_designs(design_id) ON DELETE CASCADE,
    owner_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    format TEXT NOT NULL,
    asset_kind TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assets_design ON device_design_assets(design_id);
CREATE INDEX IF NOT EXISTS idx_assets_owner ON device_design_assets(owner_id);

-- F. Design validation records
CREATE TABLE IF NOT EXISTS design_validation_records (
    validation_id TEXT PRIMARY KEY,
    design_id TEXT NOT NULL REFERENCES user_device_designs(design_id) ON DELETE CASCADE,
    overall_status TEXT NOT NULL,
    readiness_json TEXT NOT NULL,
    geometry_report_json TEXT NOT NULL,
    material_report_json TEXT NOT NULL,
    physics_report_json TEXT NOT NULL,
    blocking_errors_json TEXT NOT NULL,
    warnings_json TEXT NOT NULL,
    validator_version TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_val_design ON design_validation_records(design_id);

-- G. Design version history snapshots
CREATE TABLE IF NOT EXISTS design_versions (
    version_id TEXT PRIMARY KEY,
    design_id TEXT NOT NULL REFERENCES user_device_designs(design_id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL,
    snapshot_json TEXT NOT NULL,
    change_note TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_versions_design ON design_versions(design_id);

-- H. Import job state tracking
CREATE TABLE IF NOT EXISTS import_jobs (
    job_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    design_id TEXT,
    asset_id TEXT,
    filename TEXT NOT NULL,
    detected_format TEXT NOT NULL,
    adapter_name TEXT NOT NULL,
    stage TEXT NOT NULL,
    status TEXT NOT NULL,
    parsed_preview_json TEXT NOT NULL,
    mapping_config_json TEXT NOT NULL,
    errors_json TEXT NOT NULL,
    warnings_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_import_owner ON import_jobs(owner_id);
"""


MIGRATIONS: list[tuple[str, Callable[[sqlite3.Connection], None]]] = [
    ("001_initial_library", lambda conn: conn.executescript(MIGRATION_001_SQL)),
]


def apply_migrations(conn: sqlite3.Connection) -> list[str]:
    """Apply pending SQLite migrations idempotently and return newly applied versions."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL);"
    )
    existing = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()}
    applied: list[str] = []
    for version, fn in MIGRATIONS:
        if version in existing:
            continue
        fn(conn)
        conn.execute(
            "INSERT INTO schema_migrations(version, applied_at) VALUES (?, datetime('now'))",
            (version,),
        )
        conn.commit()
        applied.append(version)
    return applied
