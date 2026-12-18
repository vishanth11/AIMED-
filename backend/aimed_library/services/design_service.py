"""User device design CRUD, custom design, chip floorplan, duplication, and versioning service."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
import uuid

from ..repositories.catalog_repo import CatalogRepository
from ..repositories.design_repo import DesignRepository


class DesignService:
    """Manages user-owned semiconductor devices and chip floorplans."""

    def __init__(self, catalog_repo: CatalogRepository, design_repo: DesignRepository) -> None:
        self.catalog = catalog_repo
        self.designs = design_repo

    def create_custom_design(self, payload: dict[str, Any], owner_id: str) -> dict[str, Any]:
        """Option B: Create a blank editable custom device design."""
        now = datetime.now(timezone.utc).isoformat()
        blank = self.catalog.get_example("blank_custom_design.json")
        did = payload.get("design_id") or f"custom-{uuid.uuid4().hex[:8]}"
        geom_in = payload.get("geometry") or {}

        design = {
            **blank,
            "design_id": did,
            "name": payload["name"],
            "description": payload.get("description", "User-created custom semiconductor design"),
            "design_level": payload.get("design_level", "device"),
            "architecture_template_id": None,
            "source_type": "user_created",
            "material_platform": payload.get("material_platform", []),
            "geometry": {
                "dimension": geom_in.get("dimension", "2D"),
                "unit_system": geom_in.get("unit_system", "SI"),
                "parameters": geom_in.get("parameters", {}),
                "regions": geom_in.get("regions", []),
            },
            "regions": payload.get("regions", []),
            "terminals": payload.get("terminals", []),
            "interfaces": payload.get("interfaces", []),
            "doping_profiles": payload.get("doping_profiles", {}),
            "material_assignments": payload.get("material_assignments", {}),
            "physics_selection": payload.get("physics_selection", []),
            "couplings": payload.get("couplings", []),
            "boundary_conditions": payload.get("boundary_conditions", {}),
            "mesh": payload.get("mesh", {"strategy": "not_configured", "status": "not_generated"}),
            "solver": {"adapter": "none", "status": "not_configured"},
            "provenance": {
                "created_by": owner_id,
                "created_at": now,
                "source_references": [],
                "evidence_status": "user_defined_unverified",
                "review_notes": ["Custom design initialized; physical parameters and validation pending."],
            },
            "validation_status": "incomplete",
        }
        return self.designs.create_design(design, owner_id=owner_id, change_note="Created custom design")

    def create_chip_floorplan(self, payload: dict[str, Any], owner_id: str) -> dict[str, Any]:
        """Option D: Create a chip-level floorplan (explicitly separated from TCAD device cross-sections)."""
        now = datetime.now(timezone.utc).isoformat()
        did = payload.get("design_id") or f"chip-{uuid.uuid4().hex[:8]}"
        blocks = payload.get("blocks", [])
        connections = payload.get("connections", [])
        shapes = []
        regions = []
        for idx, blk in enumerate(blocks):
            bid = blk.get("block_id") or f"block-{idx+1}"
            shapes.append({
                "shape_id": f"shape-{bid}",
                "block_id": bid,
                "kind": "rect",
                "x": float(blk.get("x", 0.0)),
                "y": float(blk.get("y", 0.0)),
                "width": float(blk.get("width", 100.0)),
                "height": float(blk.get("height", 100.0)),
                "role": blk.get("block_type", "compute"),
            })
            regions.append({
                "region_id": bid,
                "label": blk.get("label", bid),
                "role": blk.get("block_type", "compute"),
                "material_id": blk.get("material_id"),
                "doping": None,
                "metadata": {"power_W": blk.get("power_W"), "thermal_model": blk.get("thermal_model")},
            })

        design = {
            "schema_version": "1.0.0",
            "design_id": did,
            "name": payload["name"],
            "description": payload.get("description", "Chip-level multi-block floorplan"),
            "design_level": "chip",
            "architecture_template_id": None,
            "source_type": "user_created",
            "material_platform": [],
            "geometry": {
                "dimension": "floorplan_2D",
                "unit_system": "micron_based",
                "parameters": {"die_width_um": payload.get("die_width_um"), "die_height_um": payload.get("die_height_um")},
                "regions": [],
            },
            "geometry_blueprint": {
                "coordinate_space": {"width": float(payload.get("die_width_um") or 1000.0), "height": float(payload.get("die_height_um") or 1000.0), "unit": "um" if payload.get("die_width_um") else "normalized_coordinate", "origin": "bottom_left"},
                "physical_scale_defined": bool(payload.get("die_width_um") and payload.get("die_height_um")),
                "shapes": shapes,
                "terminal_anchors": [],
                "editable": True,
                "notes": ["Chip floorplan requires system-level thermal/power model; cannot be sent directly to semiconductor TCAD solver."],
            },
            "regions": regions,
            "terminals": [],
            "interfaces": connections,
            "doping_profiles": {},
            "material_assignments": {},
            "physics_selection": payload.get("physics_selection", ["heat_transfer"]),
            "couplings": [],
            "boundary_conditions": payload.get("boundary_conditions", {}),
            "mesh": {"strategy": "not_configured", "status": "not_generated"},
            "solver": {"adapter": "none", "status": "requires_system_level_model"},
            "pdk_reference": payload.get("pdk_reference"),
            "imported_assets": [],
            "provenance": {
                "created_by": owner_id,
                "created_at": now,
                "source_references": [],
                "evidence_status": "user_defined_unverified",
                "review_notes": ["Chip-level floorplan; separated from TCAD cross-section simulation."],
            },
            "validation_status": "incomplete",
            "capabilities": {"geometry_ready": False, "physics_ready": False, "solver_ready": False, "experimentally_validated": False},
        }
        return self.designs.create_design(design, owner_id=owner_id, change_note="Created chip floorplan")

    def duplicate_design(self, design_id: str, owner_id: str, new_name: str | None = None) -> dict[str, Any]:
        orig = self.designs.get_design(design_id)
        if orig is None:
            raise KeyError(f"Unknown design_id: {design_id}")
        copy_d = deepcopy(orig)
        copy_d["design_id"] = f"{design_id}-copy-{uuid.uuid4().hex[:6]}"
        copy_d["name"] = new_name or f"{orig['name']} (Copy)"
        return self.designs.create_design(copy_d, owner_id=owner_id, change_note=f"Duplicated from {design_id}")
