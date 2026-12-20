"""SQLite repository for UserDeviceDesign, Versions, Assets, ValidationRecords, and ImportJobs."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any
import uuid


class DesignRepository:
    """Transactional persistence for user-owned designs and audit records."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    @staticmethod
    def _row_to_design(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "design_id": row["design_id"],
            "owner_id": row["owner_id"],
            "name": row["name"],
            "description": row["description"],
            "architecture_template_id": row["architecture_template_id"],
            "source_type": row["source_type"],
            "design_level": row["design_level"],
            "material_platform": json.loads(row["material_platform_json"]),
            "geometry": json.loads(row["geometry_json"]),
            "geometry_blueprint": json.loads(row["geometry_blueprint_json"]),
            "regions": json.loads(row["regions_json"]),
            "terminals": json.loads(row["terminals_json"]),
            "interfaces": json.loads(row["interfaces_json"]),
            "doping_profiles": json.loads(row["doping_profiles_json"]),
            "material_assignments": json.loads(row["material_assignments_json"]),
            "physics_selection": json.loads(row["physics_config_json"]),
            "couplings": json.loads(row["coupling_config_json"]),
            "boundary_conditions": json.loads(row["boundary_conditions_json"]),
            "mesh": json.loads(row["mesh_json"]),
            "solver": json.loads(row["solver_json"]),
            "imported_assets": json.loads(row["imported_assets_json"]),
            "pdk_reference": row["pdk_reference"],
            "provenance": json.loads(row["provenance_json"]),
            "validation_status": row["validation_status"],
            "capabilities": json.loads(row["capabilities_json"]),
            "version": row["version"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def create_design(self, design: dict[str, Any], owner_id: str, change_note: str = "Initial creation") -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        did = design.get("design_id") or f"design-{uuid.uuid4().hex[:10]}"
        design = {**design, "design_id": did, "owner_id": owner_id}

        with self.conn:
            self.conn.execute(
                """
                INSERT INTO user_device_designs (
                    design_id, owner_id, name, description, architecture_template_id,
                    source_type, design_level, material_platform_json, geometry_json,
                    geometry_blueprint_json, regions_json, terminals_json, interfaces_json,
                    doping_profiles_json, material_assignments_json, physics_config_json,
                    coupling_config_json, boundary_conditions_json, mesh_json, solver_json,
                    imported_assets_json, pdk_reference, provenance_json, validation_status,
                    capabilities_json, version, created_at, updated_at, deleted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, NULL)
                """,
                (
                    did,
                    owner_id,
                    design["name"],
                    design.get("description", ""),
                    design.get("architecture_template_id"),
                    design["source_type"],
                    design["design_level"],
                    json.dumps(design.get("material_platform", [])),
                    json.dumps(design.get("geometry", {})),
                    json.dumps(design.get("geometry_blueprint", {})),
                    json.dumps(design.get("regions", [])),
                    json.dumps(design.get("terminals", [])),
                    json.dumps(design.get("interfaces", [])),
                    json.dumps(design.get("doping_profiles", {})),
                    json.dumps(design.get("material_assignments", {})),
                    json.dumps(design.get("physics_selection", [])),
                    json.dumps(design.get("couplings", [])),
                    json.dumps(design.get("boundary_conditions", {})),
                    json.dumps(design.get("mesh", {})),
                    json.dumps(design.get("solver", {})),
                    json.dumps(design.get("imported_assets", [])),
                    design.get("pdk_reference"),
                    json.dumps(design.get("provenance", {})),
                    design.get("validation_status", "incomplete"),
                    json.dumps(design.get("capabilities", {})),
                    now,
                    now,
                ),
            )
            saved = self.get_design(did)
            self._insert_version(did, 1, saved, change_note, owner_id, now)
        return saved  # type: ignore[return-value]

    def get_design(self, design_id: str, include_deleted: bool = False) -> dict[str, Any] | None:
        q = "SELECT * FROM user_device_designs WHERE design_id = ?"
        if not include_deleted:
            q += " AND deleted_at IS NULL"
        row = self.conn.execute(q, (design_id,)).fetchone()
        return self._row_to_design(row) if row is not None else None

    def list_designs(
        self,
        owner_id: str,
        search: str = "",
        design_level: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = self.conn.execute(
            "SELECT * FROM user_device_designs WHERE owner_id = ? AND deleted_at IS NULL ORDER BY updated_at DESC",
            (owner_id,),
        ).fetchall()
        q = search.casefold().strip()
        filtered = []
        for r in rows:
            d = self._row_to_design(r)
            if design_level and d["design_level"] != design_level:
                continue
            if q and q not in f"{d['design_id']} {d['name']} {d['description']}".casefold():
                continue
            filtered.append(d)
        total = len(filtered)
        return filtered[offset : offset + limit], total

    def update_design(self, design_id: str, updated: dict[str, Any], owner_id: str, change_note: str = "Updated design") -> dict[str, Any]:
        cur = self.get_design(design_id)
        if cur is None:
            raise KeyError(f"Unknown design_id: {design_id}")
        now = datetime.now(timezone.utc).isoformat()
        new_ver = int(cur["version"]) + 1
        with self.conn:
            self.conn.execute(
                """
                UPDATE user_device_designs SET
                    name=?, description=?, design_level=?, material_platform_json=?,
                    geometry_json=?, geometry_blueprint_json=?, regions_json=?, terminals_json=?,
                    interfaces_json=?, doping_profiles_json=?, material_assignments_json=?,
                    physics_config_json=?, coupling_config_json=?, boundary_conditions_json=?,
                    mesh_json=?, solver_json=?, imported_assets_json=?, pdk_reference=?,
                    provenance_json=?, validation_status=?, capabilities_json=?,
                    version=?, updated_at=?
                WHERE design_id=?
                """,
                (
                    updated.get("name", cur["name"]),
                    updated.get("description", cur["description"]),
                    updated.get("design_level", cur["design_level"]),
                    json.dumps(updated.get("material_platform", cur["material_platform"])),
                    json.dumps(updated.get("geometry", cur["geometry"])),
                    json.dumps(updated.get("geometry_blueprint", cur["geometry_blueprint"])),
                    json.dumps(updated.get("regions", cur["regions"])),
                    json.dumps(updated.get("terminals", cur["terminals"])),
                    json.dumps(updated.get("interfaces", cur["interfaces"])),
                    json.dumps(updated.get("doping_profiles", cur["doping_profiles"])),
                    json.dumps(updated.get("material_assignments", cur["material_assignments"])),
                    json.dumps(updated.get("physics_selection", cur["physics_selection"])),
                    json.dumps(updated.get("couplings", cur["couplings"])),
                    json.dumps(updated.get("boundary_conditions", cur["boundary_conditions"])),
                    json.dumps(updated.get("mesh", cur["mesh"])),
                    json.dumps(updated.get("solver", cur["solver"])),
                    json.dumps(updated.get("imported_assets", cur["imported_assets"])),
                    updated.get("pdk_reference", cur["pdk_reference"]),
                    json.dumps(updated.get("provenance", cur["provenance"])),
                    updated.get("validation_status", cur["validation_status"]),
                    json.dumps(updated.get("capabilities", cur["capabilities"])),
                    new_ver,
                    now,
                    design_id,
                ),
            )
            saved = self.get_design(design_id)
            self._insert_version(design_id, new_ver, saved, change_note, owner_id, now)
        return saved  # type: ignore[return-value]

    def soft_delete_design(self, design_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.conn:
            self.conn.execute(
                "UPDATE user_device_designs SET deleted_at = ?, updated_at = ? WHERE design_id = ?",
                (now, now, design_id),
            )

    def _insert_version(
        self, design_id: str, version_num: int, snapshot: dict[str, Any] | None, note: str, user_id: str, ts: str
    ) -> str:
        vid = f"ver-{version_num}-{uuid.uuid4().hex[:8]}"
        self.conn.execute(
            """
            INSERT INTO design_versions (version_id, design_id, version_number, snapshot_json, change_note, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (vid, design_id, version_num, json.dumps(snapshot), note, user_id, ts),
        )
        return vid

    def create_version_snapshot(self, design_id: str, user_id: str, note: str = "Manual checkpoint") -> dict[str, Any]:
        cur = self.get_design(design_id)
        if cur is None:
            raise KeyError(f"Unknown design_id: {design_id}")
        now = datetime.now(timezone.utc).isoformat()
        with self.conn:
            vid = self._insert_version(design_id, int(cur["version"]), cur, note, user_id, now)
        return {"version_id": vid, "design_id": design_id, "version_number": cur["version"], "change_note": note, "created_at": now}

    def list_versions(self, design_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT version_id, design_id, version_number, change_note, created_by, created_at FROM design_versions WHERE design_id = ? ORDER BY version_number DESC, created_at DESC",
            (design_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def restore_version(self, design_id: str, version_id: str, owner_id: str) -> dict[str, Any]:
        row = self.conn.execute(
            "SELECT snapshot_json, version_number FROM design_versions WHERE design_id = ? AND version_id = ?",
            (design_id, version_id),
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown version_id {version_id!r} for design {design_id!r}")
        snap = json.loads(row["snapshot_json"])
        return self.update_design(design_id, snap, owner_id, change_note=f"Restored from {version_id} (v{row['version_number']})")

    def save_validation_record(self, design_id: str, report: dict[str, Any]) -> str:
        vid = f"val-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO design_validation_records (
                    validation_id, design_id, overall_status, readiness_json,
                    geometry_report_json, material_report_json, physics_report_json,
                    blocking_errors_json, warnings_json, validator_version, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vid,
                    design_id,
                    report["overall_status"],
                    json.dumps(report["readiness"]),
                    json.dumps(report.get("geometry_report", {})),
                    json.dumps(report.get("material_report", {})),
                    json.dumps(report.get("physics_report", {})),
                    json.dumps(report["blocking_errors"]),
                    json.dumps(report["warnings"]),
                    report.get("validator_version", "1.0.0"),
                    now,
                ),
            )
        return vid

    def add_asset(self, asset: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        aid = asset.get("asset_id") or f"asset-{uuid.uuid4().hex[:10]}"
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO device_design_assets (
                    asset_id, design_id, owner_id, filename, format, asset_kind,
                    storage_path, size_bytes, sha256, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    aid,
                    asset.get("design_id"),
                    asset["owner_id"],
                    asset["filename"],
                    asset["format"],
                    asset["asset_kind"],
                    asset["storage_path"],
                    int(asset["size_bytes"]),
                    asset["sha256"],
                    json.dumps(asset.get("metadata", {})),
                    now,
                ),
            )
        return {**asset, "asset_id": aid, "created_at": now}

    def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM device_design_assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["metadata"] = json.loads(d.pop("metadata_json"))
        return d

    def upsert_import_job(self, job: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        jid = job.get("job_id") or f"imp-{uuid.uuid4().hex[:10]}"
        existing = self.conn.execute("SELECT created_at FROM import_jobs WHERE job_id = ?", (jid,)).fetchone()
        created = existing["created_at"] if existing else now
        with self.conn:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO import_jobs (
                    job_id, owner_id, design_id, asset_id, filename, detected_format,
                    adapter_name, stage, status, parsed_preview_json, mapping_config_json,
                    errors_json, warnings_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    jid,
                    job["owner_id"],
                    job.get("design_id"),
                    job.get("asset_id"),
                    job["filename"],
                    job["detected_format"],
                    job["adapter_name"],
                    job["stage"],
                    job["status"],
                    json.dumps(job.get("parsed_preview", {})),
                    json.dumps(job.get("mapping_config", {})),
                    json.dumps(job.get("errors", [])),
                    json.dumps(job.get("warnings", [])),
                    created,
                    now,
                ),
            )
        return {**job, "job_id": jid, "created_at": created, "updated_at": now}

    def get_import_job(self, job_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM import_jobs WHERE job_id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["parsed_preview"] = json.loads(d.pop("parsed_preview_json"))
        d["mapping_config"] = json.loads(d.pop("mapping_config_json"))
        d["errors"] = json.loads(d.pop("errors_json"))
        d["warnings"] = json.loads(d.pop("warnings_json"))
        return d

    def save_experiment_record(self, rec: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        eid = rec.get("experiment_id") or f"exp-{uuid.uuid4().hex[:10]}"
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO experiment_records (
                    experiment_id, owner_id, design_id, design_version, model_type,
                    solver_adapter_id, config_hash, config_json, result_summary_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    rec["owner_id"],
                    rec["design_id"],
                    int(rec["design_version"]),
                    rec["model_type"],
                    rec["solver_adapter_id"],
                    rec["config_hash"],
                    json.dumps(rec.get("config", {})),
                    json.dumps(rec.get("result_summary", {})),
                    now,
                ),
            )
        return {**rec, "experiment_id": eid, "created_at": now}

    def list_experiments(self, design_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM experiment_records WHERE design_id = ? ORDER BY created_at DESC",
            (design_id,),
        ).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            d["config"] = json.loads(d.pop("config_json"))
            d["result_summary"] = json.loads(d.pop("result_summary_json"))
            out.append(d)
        return out

    def get_experiment_record(self, experiment_id: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM experiment_records WHERE experiment_id = ?", (experiment_id,)
        ).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["config"] = json.loads(d.pop("config_json"))
        d["result_summary"] = json.loads(d.pop("result_summary_json"))
        return d
