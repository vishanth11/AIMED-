"""Small standard-library loader for the AIMED Design Library v1."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

def load_json(relative_path: str) -> Any:
    path = ROOT / relative_path
    if not path.is_file():
        raise FileNotFoundError(f"AIMED library file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)

def load_devices() -> list[dict[str, Any]]:
    return load_json("catalog/device_catalog.json")["designs"]

def search_devices(query: str = "", level: str | None = None, category: str | None = None) -> list[dict[str, Any]]:
    q = query.casefold().strip()
    items = load_devices()
    result = []
    for item in items:
        haystack = " ".join([item.get("id", ""), item.get("name", ""), item.get("category", ""), item.get("short_description", ""), " ".join(item.get("physics_modules", [])), " ".join(item.get("material_slots", []))]).casefold()
        if q and q not in haystack:
            continue
        if level and item.get("design_level") != level:
            continue
        if category and item.get("category") != category:
            continue
        result.append(item)
    return result

def clone_template(template_id: str, new_id: str, new_name: str, created_by: str = "user") -> dict[str, Any]:
    """Return an editable draft shape. It does not claim the design is simulation-ready."""
    from copy import deepcopy
    template = next((x for x in load_devices() if x["id"] == template_id), None)
    if template is None:
        raise KeyError(f"Unknown template_id: {template_id}")
    if not new_id or not new_name:
        raise ValueError("new_id and new_name are required")
    regions = template.get("structure", {}).get("regions", [])
    terminals = template.get("structure", {}).get("terminals", [])
    return {
      "schema_version": "1.0.0", "design_id": new_id, "name": new_name,
      "description": template.get("short_description", ""),
      "design_level": template["design_level"], "architecture_template_id": template_id,
      "source_type": "builtin_template", "material_platform": [],
      "geometry": {"dimension": "2D", "unit_system": "SI", "parameters": {}, "regions": []},
      "geometry_blueprint": deepcopy(template.get("geometry_blueprint", {})),
      "regions": [{"region_id": r["id"], "label": r["label"], "role": r["role"], "material_id": None, "doping": None, "metadata": {"material_slot": r.get("material_slot")}} for r in regions],
      "terminals": [{"terminal_id": t["id"], "label": t["label"], "kind": "electrical", "boundary_condition": None} for t in terminals],
      "physics_selection": deepcopy(template.get("physics_modules", [])),
      "couplings": deepcopy(template.get("coupling_candidates", [])),
      "mesh": {"strategy": "not_configured", "status": "not_generated"},
      "solver": {"adapter": "none", "status": "not_configured"},
      "pdk_reference": None, "imported_assets": [],
      "provenance": {"created_by": created_by, "created_at": "YYYY-MM-DD", "source_references": deepcopy(template.get("sources", [])), "evidence_status": "user_defined_unverified", "review_notes": ["Template cloned; dimensions, materials, doping, contacts and boundary conditions remain to be specified."]},
      "capabilities": {"geometry_ready": False, "physics_ready": False, "solver_ready": False, "experimentally_validated": False}
    }
