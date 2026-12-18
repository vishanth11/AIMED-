"""Cached immutable catalog loader and SQLite template seeder."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
from typing import Any


class CatalogRepository:
    """Reads and caches immutable JSON catalogs without modifying source files."""

    def __init__(self, library_root: Path) -> None:
        self.root = library_root

    @lru_cache(maxsize=16)
    def _read_json(self, rel_path: str) -> Any:
        p = self.root / rel_path
        if not p.is_file():
            raise FileNotFoundError(f"Missing library catalog file: {p}")
        return json.loads(p.read_text(encoding="utf-8"))

    def get_device_catalog(self) -> dict[str, Any]:
        return deepcopy(self._read_json("catalog/device_catalog.json"))

    def list_templates(self) -> list[dict[str, Any]]:
        return deepcopy(self._read_json("catalog/device_catalog.json")["designs"])

    def get_template(self, template_id: str) -> dict[str, Any] | None:
        for item in self._read_json("catalog/device_catalog.json")["designs"]:
            if item["id"] == template_id:
                return deepcopy(item)
        return None

    def list_materials(self) -> list[dict[str, Any]]:
        return deepcopy(self._read_json("catalog/material_catalog.json")["materials"])

    def list_physics_modules(self) -> list[dict[str, Any]]:
        return deepcopy(self._read_json("catalog/physics_catalog.json")["modules"])

    def list_pdks(self) -> list[dict[str, Any]]:
        return deepcopy(self._read_json("catalog/pdk_catalog.json")["pdks"])

    def list_sources(self) -> list[dict[str, Any]]:
        return deepcopy(self._read_json("catalog/source_register.json")["sources"])

    def get_schema(self, name: str) -> dict[str, Any]:
        return deepcopy(self._read_json(f"schemas/{name}"))

    def get_example(self, name: str) -> dict[str, Any]:
        return deepcopy(self._read_json(f"templates/{name}"))

    def get_import_manifest(self) -> dict[str, Any]:
        return deepcopy(self._read_json("import_manifest.json"))

    def resolve_svg_path(self, thumbnail_url: str) -> Path | None:
        """Resolve /assets/aimed-design-library/svg/<file>.svg safely within assets/svg."""
        filename = Path(thumbnail_url).name
        if not filename.endswith(".svg"):
            return None
        candidate = (self.root / "assets" / "svg" / filename).resolve()
        svg_root = (self.root / "assets" / "svg").resolve()
        if svg_root not in candidate.parents or not candidate.is_file():
            return None
        return candidate

    def seed_database(self, conn: sqlite3.Connection) -> dict[str, int]:
        """Idempotently mirror immutable templates and material stubs into SQLite."""
        now = datetime.now(timezone.utc).isoformat()
        manifest = self.get_import_manifest()
        lib_ver = str(manifest.get("library_version", "1.0.0"))

        templates = self.list_templates()
        t_count = 0
        for d in templates:
            conn.execute(
                """
                INSERT OR IGNORE INTO device_templates (
                    template_id, name, display_name, category, design_level,
                    short_description, operating_principle, structure_json, geometry_json,
                    geometry_blueprint_json, material_slots_json, physics_modules_json,
                    coupling_candidates_json, discovery_targets_json, simulation_profile_json,
                    capability_json, sources_json, thumbnail, engineering_notes_json,
                    library_version, imported_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d["id"],
                    d["name"],
                    d.get("display_name", d["name"]),
                    d["category"],
                    d["design_level"],
                    d.get("short_description", ""),
                    d.get("operating_principle", ""),
                    json.dumps(d.get("structure", {})),
                    json.dumps(d.get("geometry", {})),
                    json.dumps(d.get("geometry_blueprint", {})),
                    json.dumps(d.get("material_slots", [])),
                    json.dumps(d.get("physics_modules", [])),
                    json.dumps(d.get("coupling_candidates", [])),
                    json.dumps(d.get("equation_discovery_targets", [])),
                    json.dumps(d.get("simulation_profile", {})),
                    json.dumps(d.get("capability", {})),
                    json.dumps(d.get("sources", [])),
                    d.get("thumbnail", ""),
                    json.dumps(d.get("engineering_notes", [])),
                    lib_ver,
                    now,
                ),
            )
            t_count += 1

        materials = self.list_materials()
        m_count = 0
        for m in materials:
            conn.execute(
                """
                INSERT OR IGNORE INTO materials (
                    material_id, name, family, crystal_structure, polytypes_json,
                    doping_types_json, property_groups_required_json, sources_json,
                    evidence_status, notes_json, is_builtin, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    m["id"],
                    m["name"],
                    m["family"],
                    None,
                    json.dumps(m.get("polytypes_or_forms", [])),
                    json.dumps([]),
                    json.dumps(m.get("property_groups_required", [])),
                    json.dumps(m.get("source_ids", [])),
                    m.get("status", "reference_record_only_no_numeric_values_bundled"),
                    json.dumps(m.get("notes", [])),
                    now,
                    now,
                ),
            )
            m_count += 1
        conn.commit()
        return {"templates_seeded": t_count, "materials_seeded": m_count}
