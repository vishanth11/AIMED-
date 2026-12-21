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

MIGRATION_002_SQL = """
-- I. Reproducible experiment records bridging designs, solver configs, and result summaries
CREATE TABLE IF NOT EXISTS experiment_records (
    experiment_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    design_id TEXT NOT NULL REFERENCES user_device_designs(design_id) ON DELETE CASCADE,
    design_version INTEGER NOT NULL,
    model_type TEXT NOT NULL,
    solver_adapter_id TEXT NOT NULL,
    config_hash TEXT NOT NULL,
    config_json TEXT NOT NULL,
    result_summary_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_experiments_design ON experiment_records(design_id);
CREATE INDEX IF NOT EXISTS idx_experiments_owner ON experiment_records(owner_id);
"""

MIGRATION_003_SQL = """
-- J. Phase 5 Controlled Experimental Campaigns & Multi-Physics Traceability
CREATE TABLE IF NOT EXISTS experimental_campaigns (
    campaign_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    specimen_pathway TEXT NOT NULL,
    loading_method TEXT NOT NULL,
    material_id TEXT NOT NULL,
    crystal_orientation TEXT NOT NULL,
    is_real_hardware INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS campaign_specimens (
    specimen_id TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES experimental_campaigns(campaign_id) ON DELETE CASCADE,
    device_id TEXT NOT NULL,
    architecture TEXT NOT NULL,
    dimensions_json TEXT NOT NULL,
    orientation TEXT NOT NULL,
    calibration_ref TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS campaign_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id TEXT NOT NULL REFERENCES experimental_campaigns(campaign_id) ON DELETE CASCADE,
    specimen_id TEXT NOT NULL,
    experiment_id TEXT NOT NULL,
    data_sha256 TEXT NOT NULL,
    n_rows INTEGER NOT NULL,
    missing_counts_json TEXT NOT NULL,
    registration_json TEXT NOT NULL,
    observations_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stress_reconstructions (
    run_id TEXT PRIMARY KEY,
    campaign_id TEXT,
    orientation TEXT NOT NULL,
    mode TEXT NOT NULL,
    channel_sigma_h_MPa REAL NOT NULL,
    channel_sigma_h_std_MPa REAL NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS phase5_validation_runs (
    run_id TEXT PRIMARY KEY,
    campaign_id TEXT,
    flags_json TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


MIGRATIONS: list[tuple[str, Callable[[sqlite3.Connection], None]]] = [
    ("001_initial_library", lambda conn: conn.executescript(MIGRATION_001_SQL)),
    ("002_experiment_records", lambda conn: conn.executescript(MIGRATION_002_SQL)),
    ("003_experimental_campaigns", lambda conn: conn.executescript(MIGRATION_003_SQL)),
    ("004_phase5_labs", lambda conn: conn.executescript("""
        CREATE TABLE IF NOT EXISTS design_loop_events (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign TEXT NOT NULL,
            owner TEXT NOT NULL,
            state TEXT NOT NULL,
            operator TEXT NOT NULL,
            payload TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS design_loop_owner ON design_loop_events(owner, campaign, sequence);
        CREATE TABLE IF NOT EXISTS thermal_archives (
            id TEXT PRIMARY KEY,
            owner TEXT NOT NULL,
            metadata TEXT NOT NULL
        );
    """)),
    ("005_thermal_measurement_revisions", lambda conn: conn.executescript("""
        CREATE TABLE IF NOT EXISTS thermal_measurement_revisions (
            id TEXT PRIMARY KEY,
            simulation_id TEXT NOT NULL REFERENCES thermal_archives(id),
            owner TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            data_sha256 TEXT NOT NULL,
            submission TEXT NOT NULL,
            result TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS thermal_measurement_simulation
        ON thermal_measurement_revisions(simulation_id, owner, created_at);
    """)),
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
