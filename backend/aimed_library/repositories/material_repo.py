"""SQLite repository for Materials and MaterialProperty records with units & provenance."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any


class MaterialRepository:
    """Persistent storage for material definitions and unit-tagged property records."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    @staticmethod
    def _row_to_material(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["material_id"],
            "name": row["name"],
            "family": row["family"],
            "crystal_structure": row["crystal_structure"],
            "polytypes_or_forms": json.loads(row["polytypes_json"]),
            "doping_types": json.loads(row["doping_types_json"]),
            "property_groups_required": json.loads(row["property_groups_required_json"]),
            "source_ids": json.loads(row["sources_json"]),
            "evidence_status": row["evidence_status"],
            "notes": json.loads(row["notes_json"]),
            "is_builtin": bool(row["is_builtin"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @staticmethod
    def _row_to_property(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "material_id": row["material_id"],
            "property_id": row["property_id"],
            "value": json.loads(row["value_json"]),
            "unit": row["unit"],
            "conditions": json.loads(row["conditions_json"]),
            "model": json.loads(row["model_json"]) if row["model_json"] else None,
            "validity": json.loads(row["validity_json"]) if row["validity_json"] else None,
            "uncertainty": json.loads(row["uncertainty_json"]) if row["uncertainty_json"] else None,
            "source": json.loads(row["source_json"]),
            "review_status": row["review_status"],
            "created_at": row["created_at"],
        }

    def list_materials(self, query: str = "", family: str | None = None) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM materials ORDER BY material_id").fetchall()
        q = query.casefold().strip()
        out = []
        for r in rows:
            m = self._row_to_material(r)
            if family and m["family"] != family:
                continue
            if q and q not in f"{m['id']} {m['name']} {m['family']}".casefold():
                continue
            out.append(m)
        return out

    def get_material(self, material_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM materials WHERE material_id = ?", (material_id,)).fetchone()
        if row is None:
            return None
        mat = self._row_to_material(row)
        mat["properties"] = self.list_properties(material_id)
        return mat

    def create_or_update_material(self, payload: dict[str, Any], allow_update: bool = False) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        mid = payload["id"]
        existing = self.conn.execute("SELECT is_builtin FROM materials WHERE material_id = ?", (mid,)).fetchone()
        if existing is not None:
            if not allow_update:
                raise ValueError(f"Material {mid!r} already exists")
            self.conn.execute(
                """
                UPDATE materials SET
                    name=?, family=?, crystal_structure=?, polytypes_json=?, doping_types_json=?,
                    property_groups_required_json=?, sources_json=?, evidence_status=?, notes_json=?, updated_at=?
                WHERE material_id=?
                """,
                (
                    payload["name"],
                    payload["family"],
                    payload.get("crystal_structure"),
                    json.dumps(payload.get("polytypes_or_forms", [])),
                    json.dumps(payload.get("doping_types", [])),
                    json.dumps(payload.get("property_groups_required", [])),
                    json.dumps(payload.get("source_ids", [])),
                    payload.get("evidence_status", "user_defined_unverified"),
                    json.dumps(payload.get("notes", [])),
                    now,
                    mid,
                ),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO materials (
                    material_id, name, family, crystal_structure, polytypes_json,
                    doping_types_json, property_groups_required_json, sources_json,
                    evidence_status, notes_json, is_builtin, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    mid,
                    payload["name"],
                    payload["family"],
                    payload.get("crystal_structure"),
                    json.dumps(payload.get("polytypes_or_forms", [])),
                    json.dumps(payload.get("doping_types", [])),
                    json.dumps(payload.get("property_groups_required", [])),
                    json.dumps(payload.get("source_ids", [])),
                    payload.get("evidence_status", "user_defined_unverified"),
                    json.dumps(payload.get("notes", [])),
                    now,
                    now,
                ),
            )
        self.conn.commit()
        return self.get_material(mid)  # type: ignore[return-value]

    def list_properties(self, material_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM material_properties WHERE material_id = ? ORDER BY property_id, id",
            (material_id,),
        ).fetchall()
        return [self._row_to_property(r) for r in rows]

    def add_property(self, material_id: str, record: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        cur = self.conn.execute(
            """
            INSERT INTO material_properties (
                material_id, property_id, value_json, unit, conditions_json,
                model_json, validity_json, uncertainty_json, source_json, review_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                material_id,
                record["property_id"],
                json.dumps(record["value"]),
                record["unit"],
                json.dumps(record["conditions"]),
                json.dumps(record.get("model")) if record.get("model") is not None else None,
                json.dumps(record.get("validity")) if record.get("validity") is not None else None,
                json.dumps(record.get("uncertainty")) if record.get("uncertainty") is not None else None,
                json.dumps(record["source"]),
                record.get("review_status", "unverified"),
                now,
            ),
        )
        self.conn.commit()
        row = self.conn.execute("SELECT * FROM material_properties WHERE id = ?", (cur.lastrowid,)).fetchone()
        return self._row_to_property(row)
