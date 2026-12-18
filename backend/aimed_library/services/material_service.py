"""Material property service, slot compatibility, and provenance-enforced lookup."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..repositories.catalog_repo import CatalogRepository
from ..repositories.design_repo import DesignRepository
from ..repositories.material_repo import MaterialRepository
from ..validators.schema_validator import validate_material_property_schema


SLOT_ALLOWED_FAMILIES: dict[str, set[str]] = {
    "sic_4h_n": {"wide_bandgap_semiconductor"},
    "sic_4h_p": {"wide_bandgap_semiconductor"},
    "sic_4h_channel": {"wide_bandgap_semiconductor"},
    "gate_dielectric": {"dielectric", "high_k_dielectric", "dielectric_barrier"},
    "gate_material": {"conductor", "metal", "elemental_semiconductor", "wide_bandgap_semiconductor"},
    "contact_material": {"conductor", "metal", "wide_bandgap_semiconductor", "elemental_semiconductor"},
}


class MaterialService:
    """Manages materials, unit-tagged property records, and design material assignments."""

    def __init__(
        self,
        catalog_repo: CatalogRepository,
        material_repo: MaterialRepository,
        design_repo: DesignRepository,
    ) -> None:
        self.catalog = catalog_repo
        self.repo = material_repo
        self.designs = design_repo

    def list_materials(self, query: str = "", family: str | None = None) -> list[dict[str, Any]]:
        return self.repo.list_materials(query=query, family=family)

    def get_material(self, material_id: str) -> dict[str, Any] | None:
        return self.repo.get_material(material_id)

    def get_properties(self, material_id: str) -> list[dict[str, Any]]:
        return self.repo.list_properties(material_id)

    def create_material(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.repo.create_or_update_material(payload, allow_update=False)

    def update_material(self, material_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        existing = self.repo.get_material(material_id)
        if existing is None:
            raise KeyError(f"Unknown material_id: {material_id}")
        merged = {**existing, **payload, "id": material_id}
        return self.repo.create_or_update_material(merged, allow_update=True)

    def add_property(self, material_id: str, record: dict[str, Any]) -> dict[str, Any]:
        if self.repo.get_material(material_id) is None:
            raise KeyError(f"Unknown material_id: {material_id}")
        full_rec = {**record, "material_id": material_id}
        errs = validate_material_property_schema(self.catalog, full_rec)
        if errs:
            raise ValueError("; ".join(errs))
        return self.repo.add_property(material_id, full_rec)

    def assign_material_to_region(
        self, design: dict[str, Any], region_id: str, material_id: str, owner_id: str
    ) -> dict[str, Any]:
        mat = self.repo.get_material(material_id)
        if mat is None:
            raise KeyError(f"Unknown material_id: {material_id}")

        updated = deepcopy(design)
        found = False
        for reg in updated["regions"]:
            if reg["region_id"] == region_id:
                found = True
                slot = reg.get("metadata", {}).get("material_slot")
                role = reg.get("role")
                # Enforce physical compatibility (e.g. don't put dielectric in semiconductor channel/drift)
                if role == "semiconductor" and mat["family"] in ("dielectric", "high_k_dielectric", "dielectric_barrier"):
                    raise ValueError(f"Incompatible dielectric material {material_id!r} for semiconductor region {region_id!r}")
                if slot in SLOT_ALLOWED_FAMILIES and mat["family"] not in SLOT_ALLOWED_FAMILIES[slot]:
                    raise ValueError(f"Material {material_id!r} (family={mat['family']!r}) is incompatible with slot {slot!r}")
                reg["material_id"] = material_id
        if not found:
            raise KeyError(f"Unknown region_id: {region_id}")

        for greg in updated["geometry"].get("regions", []):
            if greg["region_id"] == region_id:
                greg["material_id"] = material_id
        updated.setdefault("material_assignments", {})[region_id] = material_id
        if material_id not in updated.get("material_platform", []):
            updated.setdefault("material_platform", []).append(material_id)
        return self.designs.update_design(design["design_id"], updated, owner_id, change_note=f"Assigned {material_id} to {region_id}")

    def lookup_property_value(
        self,
        material_id: str,
        property_id: str,
        temperature_K: float = 300.0,
    ) -> dict[str, Any]:
        """Lookup a property at temperature_K; never fabricates missing values."""
        props = [p for p in self.repo.list_properties(material_id) if p["property_id"] == property_id]
        if not props:
            return {"available": False, "value": None, "reason": f"No property record for {material_id}.{property_id}"}
        p = props[-1]
        val = p["value"]
        # Support explicit temperature-dependent power law model if provided
        model = p.get("model")
        if isinstance(model, dict) and model.get("kind") == "power_law" and isinstance(val, (int, float)):
            t_ref = float(model.get("T_ref_K", 300.0))
            exp = float(model.get("exponent", 0.0))
            val = float(val) * ((temperature_K / t_ref) ** exp)

        validity = p.get("validity") or {}
        t_range = validity.get("temperature_K")
        in_range = True
        if isinstance(t_range, list) and len(t_range) == 2:
            in_range = float(t_range[0]) <= temperature_K <= float(t_range[1])

        return {
            "available": True,
            "value": val,
            "unit": p["unit"],
            "in_validity_range": in_range,
            "source": p["source"],
            "review_status": p["review_status"],
        }

    def validate_design_materials(self, design: dict[str, Any]) -> dict[str, Any]:
        errors: list[str] = []
        warnings: list[str] = []
        regions = design.get("regions", [])
        if not regions:
            errors.append("No regions present to validate material assignments.")
            return {"valid": False, "errors": errors, "warnings": warnings}

        for reg in regions:
            rid = reg["region_id"]
            mid = reg.get("material_id")
            if not mid:
                errors.append(f"Region {rid!r} has no assigned material_id.")
                continue
            mat = self.repo.get_material(mid)
            if mat is None:
                errors.append(f"Region {rid!r} references missing material {mid!r}.")
                continue
            if reg.get("role") == "semiconductor":
                # Check that key transport/thermal properties exist for semiconductor simulation
                props = {p["property_id"]: p for p in self.repo.list_properties(mid)}
                for req_p in ("electron_mobility", "thermal_conductivity", "permittivity"):
                    if req_p not in props:
                        errors.append(f"Material {mid!r} (region {rid!r}) is missing required property {req_p!r} with units & provenance.")
                    elif props[req_p]["review_status"] == "unverified":
                        warnings.append(f"Property {mid}.{req_p} has review_status='unverified'.")

        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}
