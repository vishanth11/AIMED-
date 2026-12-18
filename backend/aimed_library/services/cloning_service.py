"""Template-cloning service ("Use This Design") preserving catalog immutability."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
import uuid

from ..repositories.catalog_repo import CatalogRepository
from ..repositories.design_repo import DesignRepository


EXTENDED_SIC_PARAMETERS: dict[str, dict[str, Any]] = {
    "device_width_um": {"unit": "um", "value": None},
    "source_depth_um": {"unit": "um", "value": None},
    "source_width_um": {"unit": "um", "value": None},
    "p_body_width_um": {"unit": "um", "value": None},
    "p_body_doping_cm3": {"unit": "cm^-3", "value": None},
    "n_source_doping_cm3": {"unit": "cm^-3", "value": None},
    "n_substrate_doping_cm3": {"unit": "cm^-3", "value": None},
    "substrate_thickness_um": {"unit": "um", "value": None},
    "gate_thickness_um": {"unit": "um", "value": None},
    "contact_width_um": {"unit": "um", "value": None},
    "gate_to_source_spacing_um": {"unit": "um", "value": None},
}


class CloningService:
    """Clones immutable built-in catalog templates into isolated user-owned drafts."""

    def __init__(self, catalog_repo: CatalogRepository, design_repo: DesignRepository) -> None:
        self.catalog = catalog_repo
        self.designs = design_repo

    def clone_from_template(
        self,
        template_id: str,
        owner_id: str,
        name: str | None = None,
        description: str | None = None,
        design_id: str | None = None,
    ) -> dict[str, Any]:
        template = self.catalog.get_template(template_id)
        if template is None:
            raise KeyError(f"Unknown template_id: {template_id}")

        now = datetime.now(timezone.utc).isoformat()
        new_id = design_id or f"user-{template_id.replace('_', '-')}-{uuid.uuid4().hex[:8]}"
        new_name = (name or f"My {template['name']}").strip()

        # Build parameter dictionary preserving null values (never fabricate dimensions!)
        params: dict[str, Any] = {}
        for p in template.get("geometry", {}).get("required_parameters", []):
            key = p["key"]
            unit = p.get("unit", "")
            param_key = f"{key}_{unit}" if unit and not key.endswith(unit) else key
            params[param_key] = deepcopy(p.get("default", None))

        if template_id == "sic_planar_mosfet":
            for ek, ev in EXTENDED_SIC_PARAMETERS.items():
                params.setdefault(ek, ev["value"])

        struct = template.get("structure", {})
        raw_regions = struct.get("regions", [])
        raw_terminals = struct.get("terminals", [])

        geom_regions = [
            {
                "region_id": r["id"],
                "label": r["label"],
                "material_id": None,
                "geometry": {},
                "doping": None,
                "properties": {},
            }
            for r in raw_regions
        ]
        top_regions = [
            {
                "region_id": r["id"],
                "label": r["label"],
                "role": r.get("role", "semiconductor"),
                "material_id": None,
                "doping": None,
                "metadata": {"material_slot": r.get("material_slot")},
            }
            for r in raw_regions
        ]
        terminals = [
            {
                "terminal_id": t["id"],
                "label": t["label"],
                "kind": t.get("role", "electrical"),
                "boundary_condition": None,
                "contact_type": None,
                "material_id": None,
            }
            for t in raw_terminals
        ]

        draft = {
            "schema_version": "1.0.0",
            "design_id": new_id,
            "name": new_name,
            "description": description if description is not None else template.get("short_description", ""),
            "design_level": template["design_level"],
            "architecture_template_id": template_id,
            "source_type": "builtin_template",
            "material_platform": [],
            "geometry": {
                "dimension": (template.get("simulation_profile", {}).get("dimensions_supported_by_template") or ["2D"])[0],
                "unit_system": "micron_based" if template_id == "sic_planar_mosfet" else "SI",
                "parameters": params,
                "regions": geom_regions,
            },
            "geometry_blueprint": deepcopy(template.get("geometry_blueprint", {
                "coordinate_space": {"width": 1000, "height": 700, "unit": "normalized_coordinate", "origin": "top_left"},
                "physical_scale_defined": False,
                "shapes": [],
                "terminal_anchors": [],
                "editable": True,
            })),
            "regions": top_regions,
            "terminals": terminals,
            "interfaces": [],
            "doping_profiles": {},
            "material_assignments": {},
            "physics_selection": deepcopy(template.get("physics_modules", [])),
            "couplings": deepcopy(template.get("coupling_candidates", [])),
            "boundary_conditions": {},
            "mesh": {"strategy": "unassigned", "status": "not_generated"},
            "solver": {"adapter": "none", "status": "not_configured"},
            "pdk_reference": None,
            "imported_assets": [],
            "provenance": {
                "created_by": owner_id,
                "created_at": now,
                "source_references": deepcopy(template.get("sources", [])),
                "evidence_status": "user_defined_unverified",
                "review_notes": [
                    f"Cloned from immutable template '{template_id}'.",
                    "Physical dimensions, materials, doping, contacts, and boundary conditions remain unconfigured.",
                ],
            },
            "validation_status": "incomplete",
            "capabilities": {
                "geometry_ready": False,
                "physics_ready": False,
                "solver_ready": False,
                "experimentally_validated": False,
            },
        }
        return self.designs.create_design(draft, owner_id=owner_id, change_note=f"Cloned from template {template_id}")
