"""Multi-stage design readiness and validation pipeline."""

from __future__ import annotations

from typing import Any

from .geometry_validator import validate_geometry


def evaluate_design_readiness(
    design: dict[str, Any],
    material_service: Any,
    physics_service: Any,
    simulation_preflight_fn: Any | None = None,
) -> dict[str, Any]:
    """Compute independent boolean readiness states without collapsing into a single flag."""
    blocking_errors: list[str] = []
    warnings: list[str] = []

    known_materials = {m["id"] for m in material_service.list_materials()}
    geom_rep = validate_geometry(design, known_materials=known_materials)
    for err in geom_rep["errors"]:
        blocking_errors.append(f"[GEOMETRY:{err['code']}] {err['message']}")
    for wrn in geom_rep["warnings"]:
        warnings.append(f"[GEOMETRY:{wrn['code']}] {wrn['message']}")
    geometry_ready = bool(geom_rep["valid"])

    # Materials validation
    mat_rep = material_service.validate_design_materials(design)
    for err in mat_rep["errors"]:
        blocking_errors.append(f"[MATERIALS] {err}")
    for wrn in mat_rep["warnings"]:
        warnings.append(f"[MATERIALS] {wrn}")
    materials_ready = bool(mat_rep["valid"])

    # Physics compatibility
    phys_rep = physics_service.check_compatibility(design)
    for err in phys_rep["errors"]:
        blocking_errors.append(f"[PHYSICS] {err}")
    for wrn in phys_rep["warnings"]:
        warnings.append(f"[PHYSICS] {wrn}")
    physics_configured = len(design.get("physics_selection", [])) > 0 and bool(phys_rep["compatible"])

    # Boundary conditions
    terms = design.get("terminals", [])
    bcs_defined = len(terms) > 0 and all(t.get("boundary_condition") is not None for t in terms)
    bc_dict = design.get("boundary_conditions", {})
    if not bcs_defined:
        blocking_errors.append("[BC] One or more electrical/thermal terminals lack boundary_condition definitions.")
    if "thermoelasticity_optional" in design.get("physics_selection", []) or "thermoelasticity" in design.get("physics_selection", []):
        if not bc_dict.get("mechanical_side_mode"):
            blocking_errors.append("[BC] Mechanical constraints (mechanical_side_mode) required when thermoelasticity is selected.")
            bcs_defined = False
    boundary_conditions_ready = bool(bcs_defined)

    # Mesh readiness
    mesh = design.get("mesh", {})
    mesh_ready = (
        mesh.get("status") in ("generated", "verified")
        and int(mesh.get("nx", 0)) >= 7
        and int(mesh.get("ny", 0)) >= 7
    )
    if not mesh_ready:
        blocking_errors.append("[MESH] Valid computational mesh (status='generated', nx>=7, ny>=7) is not configured.")

    # Solver preflight
    solver_ready = False
    if simulation_preflight_fn is not None:
        preflight = simulation_preflight_fn(design, geometry_ready, materials_ready, physics_configured, boundary_conditions_ready, mesh_ready)
        solver_ready = bool(preflight["ready"])
        blocking_errors.extend(preflight.get("errors", []))
        warnings.extend(preflight.get("warnings", []))
    else:
        blocking_errors.append("[SOLVER] No compatible solver preflight configured.")

    ev_status = design.get("provenance", {}).get("evidence_status", "user_defined_unverified")
    caps = design.get("capabilities", {})
    numerically_verified = bool(ev_status in ("numerically_verified", "experimentally_validated") and caps.get("numerically_verified", False))
    experimentally_validated = bool(ev_status == "experimentally_validated" and caps.get("experimentally_validated", False))
    if not experimentally_validated:
        warnings.append("Experimental validation data are not available.")

    disc_cfg = design.get("solver", {}).get("discovery_config", {})
    discovery_ready = bool(
        solver_ready
        and len(design.get("couplings", [])) > 0
        and disc_cfg.get("target_law")
        and disc_cfg.get("sensors_configured", False)
    )
    if not discovery_ready:
        warnings.append("Discovery readiness requires solver_ready, target_law, and configured observation sensors.")

    readiness = {
        "catalog_template": design.get("source_type") == "builtin_template",
        "geometry_ready": geometry_ready,
        "materials_ready": materials_ready,
        "physics_configured": physics_configured,
        "boundary_conditions_ready": boundary_conditions_ready,
        "mesh_ready": mesh_ready,
        "solver_ready": solver_ready,
        "numerically_verified": numerically_verified,
        "experimentally_validated": experimentally_validated,
        "discovery_ready": discovery_ready,
    }

    overall_status = (
        "ready_for_discovery"
        if discovery_ready
        else ("ready_for_simulation" if solver_ready else "incomplete")
    )

    return {
        "design_id": design.get("design_id"),
        "overall_status": overall_status,
        "readiness": readiness,
        "geometry_report": geom_rep,
        "material_report": mat_rep,
        "physics_report": phys_rep,
        "blocking_errors": blocking_errors,
        "warnings": warnings,
        "validator_version": "1.0.0",
    }
