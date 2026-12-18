"""Reusable 2D geometry editing service and SiC MOSFET schematic blueprint repair."""

from __future__ import annotations

from copy import deepcopy
from typing import Any
import uuid

from ..repositories.catalog_repo import CatalogRepository
from ..repositories.design_repo import DesignRepository
from ..validators.geometry_validator import validate_geometry


class GeometryService:
    """Performs structured 2D geometry, region, interface, contact, and terminal operations."""

    def __init__(self, catalog_repo: CatalogRepository, design_repo: DesignRepository) -> None:
        self.catalog = catalog_repo
        self.designs = design_repo

    def get_geometry(self, design: dict[str, Any]) -> dict[str, Any]:
        return {
            "design_id": design["design_id"],
            "geometry": design["geometry"],
            "geometry_blueprint": design["geometry_blueprint"],
            "regions": design["regions"],
            "terminals": design["terminals"],
            "interfaces": design.get("interfaces", []),
        }

    def replace_geometry(self, design: dict[str, Any], payload: dict[str, Any], owner_id: str) -> dict[str, Any]:
        updated = deepcopy(design)
        if "geometry" in payload:
            updated["geometry"] = payload["geometry"]
        if "geometry_blueprint" in payload:
            updated["geometry_blueprint"] = payload["geometry_blueprint"]
        if "regions" in payload:
            updated["regions"] = payload["regions"]
        if "terminals" in payload:
            updated["terminals"] = payload["terminals"]
        if "interfaces" in payload:
            updated["interfaces"] = payload["interfaces"]
        return self.designs.update_design(design["design_id"], updated, owner_id, change_note="Updated full geometry")

    def add_region(self, design: dict[str, Any], region_payload: dict[str, Any], owner_id: str) -> dict[str, Any]:
        updated = deepcopy(design)
        rid = region_payload["region_id"]
        if any(r["region_id"] == rid for r in updated["regions"]):
            raise ValueError(f"Duplicate region_id: {rid}")

        shape = region_payload.get("shape")
        if shape:
            kind = shape.get("kind", "rect")
            if kind == "rect":
                if float(shape.get("width", 0)) <= 0 or float(shape.get("height", 0)) <= 0:
                    raise ValueError("Rectangle width and height must be positive")
            shape_rec = {"shape_id": shape.get("shape_id") or f"{rid}-{uuid.uuid4().hex[:5]}", "region_id": rid, **shape}
            updated["geometry_blueprint"].setdefault("shapes", []).append(shape_rec)

        updated["regions"].append({
            "region_id": rid,
            "label": region_payload.get("label", rid),
            "role": region_payload.get("role", "semiconductor"),
            "material_id": region_payload.get("material_id"),
            "doping": region_payload.get("doping"),
            "metadata": region_payload.get("metadata", {}),
        })
        updated["geometry"].setdefault("regions", []).append({
            "region_id": rid,
            "label": region_payload.get("label", rid),
            "material_id": region_payload.get("material_id"),
            "geometry": shape or {},
            "doping": region_payload.get("doping"),
            "properties": region_payload.get("properties", {}),
        })
        return self.designs.update_design(design["design_id"], updated, owner_id, change_note=f"Added region {rid}")

    def edit_region(self, design: dict[str, Any], region_id: str, patch: dict[str, Any], owner_id: str) -> dict[str, Any]:
        updated = deepcopy(design)
        found = False
        new_id = patch.get("new_region_id", region_id)
        for reg in updated["regions"]:
            if reg["region_id"] == region_id:
                found = True
                reg["region_id"] = new_id
                for k in ("label", "role", "material_id", "doping", "metadata"):
                    if k in patch:
                        reg[k] = patch[k]
        if not found:
            raise KeyError(f"Unknown region_id: {region_id}")

        for greg in updated["geometry"].get("regions", []):
            if greg["region_id"] == region_id:
                greg["region_id"] = new_id
                for k in ("label", "material_id", "doping", "geometry"):
                    if k in patch:
                        greg[k] = patch[k]

        for shp in updated["geometry_blueprint"].get("shapes", []):
            if shp.get("region_id") == region_id:
                shp["region_id"] = new_id
                if "dx" in patch or "dy" in patch:
                    shp["x"] = float(shp.get("x", 0.0)) + float(patch.get("dx", 0.0))
                    shp["y"] = float(shp.get("y", 0.0)) + float(patch.get("dy", 0.0))
                for k in ("x", "y", "width", "height"):
                    if k in patch and patch[k] is not None:
                        if k in ("width", "height") and float(patch[k]) <= 0:
                            raise ValueError(f"{k} must be positive")
                        shp[k] = float(patch[k])
        return self.designs.update_design(design["design_id"], updated, owner_id, change_note=f"Edited region {region_id}")

    def delete_region(self, design: dict[str, Any], region_id: str, owner_id: str) -> dict[str, Any]:
        updated = deepcopy(design)
        before = len(updated["regions"])
        updated["regions"] = [r for r in updated["regions"] if r["region_id"] != region_id]
        if len(updated["regions"]) == before:
            raise KeyError(f"Unknown region_id: {region_id}")
        updated["geometry"]["regions"] = [r for r in updated["geometry"].get("regions", []) if r["region_id"] != region_id]
        updated["geometry_blueprint"]["shapes"] = [s for s in updated["geometry_blueprint"].get("shapes", []) if s.get("region_id") != region_id]
        return self.designs.update_design(design["design_id"], updated, owner_id, change_note=f"Deleted region {region_id}")

    def add_interface(self, design: dict[str, Any], iface: dict[str, Any], owner_id: str) -> dict[str, Any]:
        updated = deepcopy(design)
        rec = {
            "interface_id": iface.get("interface_id") or f"iface-{uuid.uuid4().hex[:6]}",
            "region_a": iface["region_a"],
            "region_b": iface["region_b"],
            "kind": iface.get("kind", "material_interface"),
            "properties": iface.get("properties", {}),
        }
        updated.setdefault("interfaces", []).append(rec)
        return self.designs.update_design(design["design_id"], updated, owner_id, change_note=f"Added interface {rec['interface_id']}")

    def repair_sic_mosfet_blueprint(
        self,
        design: dict[str, Any],
        owner_id: str,
        physical_width_um: float | None = None,
        physical_height_um: float | None = None,
    ) -> dict[str, Any]:
        """Repair starter schematic defects: add channel & body_contact shapes, fix terminal anchors.

        Does NOT invent physical dimensions: physical_scale_defined becomes True ONLY if explicit
        physical_width_um and physical_height_um are supplied by the user.
        """
        updated = deepcopy(design)
        bp = updated["geometry_blueprint"]
        shapes = bp.setdefault("shapes", [])

        # 1. Add explicit inversion channel shape if missing (top of p_body under oxide)
        if not any(s.get("region_id") == "channel" for s in shapes):
            shapes.append({
                "shape_id": "channel-10",
                "region_id": "channel",
                "kind": "rect",
                "x": 315,
                "y": 215,
                "width": 370,
                "height": 40,
                "role": "channel",
            })

        # 2. Add explicit body_contact region & shape
        if not any(r["region_id"] == "body_contact" for r in updated["regions"]):
            updated["regions"].append({
                "region_id": "body_contact",
                "label": "P-body contact",
                "role": "conductor",
                "material_id": None,
                "doping": None,
                "metadata": {"material_slot": "contact_material"},
            })
            updated["geometry"]["regions"].append({
                "region_id": "body_contact",
                "label": "P-body contact",
                "material_id": None,
                "geometry": {},
                "doping": None,
                "properties": {},
            })
        if not any(s.get("region_id") == "body_contact" for s in shapes):
            shapes.append({
                "shape_id": "body_contact-11",
                "region_id": "body_contact",
                "kind": "rect",
                "x": 760,
                "y": 170,
                "width": 120,
                "height": 25,
                "role": "contact",
            })

        # 3. Align terminal anchors to actual contact geometry
        bp["terminal_anchors"] = [
            {"terminal_id": "gate", "x": 500.0, "y": 85.0, "side": "top"},
            {"terminal_id": "source", "x": 202.5, "y": 170.0, "side": "top"},
            {"terminal_id": "drain", "x": 500.0, "y": 685.0, "side": "bottom"},
            {"terminal_id": "body", "x": 820.0, "y": 170.0, "side": "top"},
        ]

        # 4. Only mark physical_scale_defined=True if user explicitly supplies physical dimensions
        if physical_width_um is not None and physical_height_um is not None:
            if physical_width_um <= 0 or physical_height_um <= 0:
                raise ValueError("Physical dimensions must be positive")
            sx = float(physical_width_um) / 1000.0
            sy = float(physical_height_um) / 700.0
            for shp in shapes:
                shp["x"] = round(float(shp["x"]) * sx, 4)
                shp["y"] = round(float(shp["y"]) * sy, 4)
                shp["width"] = round(float(shp["width"]) * sx, 4)
                shp["height"] = round(float(shp["height"]) * sy, 4)
            for anc in bp["terminal_anchors"]:
                anc["x"] = round(float(anc["x"]) * sx, 4)
                anc["y"] = round(float(anc["y"]) * sy, 4)
            bp["coordinate_space"] = {"width": float(physical_width_um), "height": float(physical_height_um), "unit": "um", "origin": "top_left"}
            bp["physical_scale_defined"] = True
            updated["geometry"]["parameters"]["cell_pitch_um"] = float(physical_width_um)

        return self.designs.update_design(design["design_id"], updated, owner_id, change_note="Repaired SiC MOSFET blueprint")

    def validate(self, design: dict[str, Any]) -> dict[str, Any]:
        known = {m["id"] for m in self.catalog.list_materials()}
        return validate_geometry(design, known_materials=known)
