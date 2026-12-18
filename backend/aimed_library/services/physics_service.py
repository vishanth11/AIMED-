"""Physics catalog integration and 5-tier compatibility checker."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..repositories.catalog_repo import CatalogRepository
from ..repositories.design_repo import DesignRepository


# Modules that have an actual numerical implementation in AIMED's 2D PyTorch solver
IMPLEMENTED_AIMED_PHYSICS: set[str] = {
    "poisson",              # Implied electrostatic space-charge diagnostic
    "electron_continuity",  # Drift-conduction current continuity
    "carrier_continuity",
    "drift_diffusion",
    "field_dependent_mobility",
    "heat_transfer",
    "joule_heating",
    "thermoelasticity",
    "thermoelasticity_optional",
}


class PhysicsService:
    """Manages per-design physics/coupling selection and checks compatibility prerequisites."""

    def __init__(self, catalog_repo: CatalogRepository, design_repo: DesignRepository) -> None:
        self.catalog = catalog_repo
        self.designs = design_repo

    def list_catalog_physics(self) -> list[dict[str, Any]]:
        mods = self.catalog.list_physics_modules()
        for m in mods:
            m["implemented_in_aimed_2d"] = m["id"] in IMPLEMENTED_AIMED_PHYSICS
        return mods

    def update_design_physics(
        self, design: dict[str, Any], physics_selection: list[str], couplings: list[str], owner_id: str
    ) -> dict[str, Any]:
        updated = deepcopy(design)
        updated["physics_selection"] = list(physics_selection)
        updated["couplings"] = list(couplings)
        return self.designs.update_design(design["design_id"], updated, owner_id, change_note="Updated physics & couplings")

    def check_compatibility(self, design: dict[str, Any]) -> dict[str, Any]:
        errors: list[str] = []
        warnings: list[str] = []
        selected = design.get("physics_selection", [])
        couplings = design.get("couplings", [])
        dim = design.get("geometry", {}).get("dimension", "2D")
        level = design.get("design_level", "device")
        ev_status = design.get("provenance", {}).get("evidence_status", "user_defined_unverified")

        if level == "chip" or dim == "floorplan_2D":
            if any(p in selected for p in ("poisson", "electron_continuity", "hole_continuity")):
                errors.append("Chip-level floorplan cannot directly run device-level Poisson/drift-diffusion PDEs.")

        # Dependency prerequisites
        if "joule_heating" in couplings and "heat_transfer" not in selected:
            errors.append("Coupling 'joule_heating' requires 'heat_transfer' in physics_selection.")
        if ("thermal_expansion" in couplings) and not any(p in selected for p in ("thermoelasticity", "thermoelasticity_optional")):
            warnings.append("Coupling 'thermal_expansion' selected without thermoelasticity module.")

        unimplemented = [p for p in selected if p not in IMPLEMENTED_AIMED_PHYSICS]
        if unimplemented:
            warnings.append(f"Selected modules not yet implemented in AIMED 2D reduced solver: {unimplemented}.")

        # 5-tier status per module
        module_tiers = []
        catalog_ids = {m["id"] for m in self.catalog.list_physics_modules()}
        for p in selected:
            impl = p in IMPLEMENTED_AIMED_PHYSICS
            module_tiers.append({
                "module": p,
                "1_documented": (p in catalog_ids) or p.endswith("_optional") or p == "electron_continuity" or p == "hole_continuity" or p == "field_dependent_mobility",
                "2_configured": True,
                "3_implemented": impl,
                "4_numerically_verified": bool(impl and ev_status in ("numerically_verified", "experimentally_validated")),
                "5_experimentally_validated": bool(impl and ev_status == "experimentally_validated"),
            })

        return {
            "compatible": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "module_tiers": module_tiers,
            "unimplemented_modules": unimplemented,
        }
