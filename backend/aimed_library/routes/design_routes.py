"""User design CRUD, template cloning, geometry editing, physics, validation, and simulation routes."""

from __future__ import annotations

from starlette.requests import Request
from starlette.routing import Route

from ...auth import AuthError, ensure_owner, get_current_user
from ...logging_utils import log_event
from ..validators.readiness_validator import evaluate_design_readiness
from ..validators.schema_validator import validate_design_schema
from .responses import ctx, fail, ok


def _user(request: Request) -> str:
    c = ctx(request)
    return get_current_user(request, default_user=c.config.default_dev_user, require_header=c.config.require_auth_header)


def _load_owned_design(request: Request):
    c = ctx(request)
    user = _user(request)
    did = request.path_params["design_id"]
    design = c.design_repo.get_design(did)
    if design is None:
        return None, user, fail("DESIGN_NOT_FOUND", f"Design {did!r} not found", 404)
    ensure_owner(design["owner_id"], user)
    return design, user, None


async def clone_template(request: Request):
    c = ctx(request)
    user = _user(request)
    tid = request.path_params["template_id"]
    body = await request.json() if (await request.body()) else {}
    try:
        created = c.cloning_svc.clone_from_template(
            tid, owner_id=user, name=body.get("name"), description=body.get("description"), design_id=body.get("design_id")
        )
        log_event(c.logger, "template_cloned", template_id=tid, design_id=created["design_id"], owner_id=user)
        return ok(created, "Template cloned into user design", status_code=201)
    except KeyError as exc:
        return fail("TEMPLATE_NOT_FOUND", str(exc), 404)
    except ValueError as exc:
        return fail("INVALID_REQUEST", str(exc), 400)


async def create_custom_design(request: Request):
    c = ctx(request)
    user = _user(request)
    body = await request.json()
    if not body.get("name"):
        return fail("INVALID_DESIGN", "Design 'name' is required.", 400)
    created = c.design_svc.create_custom_design(body, owner_id=user)
    log_event(c.logger, "custom_design_created", design_id=created["design_id"], owner_id=user)
    return ok(created, "Custom design created", status_code=201)


async def create_floorplan(request: Request):
    c = ctx(request)
    user = _user(request)
    body = await request.json()
    if not body.get("name"):
        return fail("INVALID_FLOORPLAN", "Floorplan 'name' is required.", 400)
    created = c.design_svc.create_chip_floorplan(body, owner_id=user)
    log_event(c.logger, "floorplan_created", design_id=created["design_id"], owner_id=user)
    return ok(created, "Chip floorplan created", status_code=201)


async def create_design(request: Request):
    c = ctx(request)
    user = _user(request)
    body = await request.json()
    if not body.get("name"):
        return fail("INVALID_DESIGN", "Design 'name' is required.", 400)
    schema_errs = validate_design_schema(c.catalog_repo, body)
    if schema_errs:
        return fail("SCHEMA_VALIDATION_ERROR", "Design payload failed schema validation", 422, details=schema_errs)
    created = c.design_repo.create_design(body, owner_id=user)
    log_event(c.logger, "design_created", design_id=created["design_id"], owner_id=user)
    return ok(created, "Design saved successfully", status_code=201)


async def list_designs(request: Request):
    c = ctx(request)
    user = _user(request)
    qp = request.query_params
    items, total = c.design_repo.list_designs(
        owner_id=user,
        search=qp.get("q", ""),
        design_level=qp.get("design_level"),
        limit=int(qp.get("limit", 50)),
        offset=int(qp.get("offset", 0)),
    )
    return ok({"items": items, "total": total}, "User designs retrieved")


async def get_design(request: Request):
    design, _, err = _load_owned_design(request)
    if err is not None:
        return err
    return ok(design, "Design retrieved")


async def update_design(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json()
    updated = ctx(request).design_repo.update_design(design["design_id"], body, owner_id=user)
    return ok(updated, "Design updated successfully")


async def delete_design(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    ctx(request).design_repo.soft_delete_design(design["design_id"])
    log_event(ctx(request).logger, "design_deleted", design_id=design["design_id"], owner_id=user)
    return ok({"design_id": design["design_id"], "deleted": True}, "Design soft-deleted")


async def duplicate_design(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json() if (await request.body()) else {}
    dup = ctx(request).design_svc.duplicate_design(design["design_id"], owner_id=user, new_name=body.get("name"))
    return ok(dup, "Design duplicated", status_code=201)


async def list_versions(request: Request):
    design, _, err = _load_owned_design(request)
    if err is not None:
        return err
    return ok({"versions": ctx(request).design_repo.list_versions(design["design_id"])}, "Design versions retrieved")


async def create_version(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json() if (await request.body()) else {}
    snap = ctx(request).design_repo.create_version_snapshot(design["design_id"], user, note=body.get("change_note", "Manual snapshot"))
    return ok(snap, "Version snapshot saved", status_code=201)


async def restore_version(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    vid = request.path_params["version_id"]
    try:
        restored = ctx(request).design_repo.restore_version(design["design_id"], vid, owner_id=user)
        return ok(restored, "Design version restored")
    except KeyError as exc:
        return fail("VERSION_NOT_FOUND", str(exc), 404)


async def get_geometry(request: Request):
    design, _, err = _load_owned_design(request)
    if err is not None:
        return err
    return ok(ctx(request).geom_svc.get_geometry(design), "Geometry retrieved")


async def put_geometry(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json()
    updated = ctx(request).geom_svc.replace_geometry(design, body, owner_id=user)
    return ok(updated, "Geometry updated")


async def post_region(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json()
    try:
        updated = ctx(request).geom_svc.add_region(design, body, owner_id=user)
        return ok(updated, "Region added", status_code=201)
    except ValueError as exc:
        return fail("INVALID_GEOMETRY", str(exc), 400)


async def put_region(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    rid = request.path_params["region_id"]
    body = await request.json()
    try:
        updated = ctx(request).geom_svc.edit_region(design, rid, body, owner_id=user)
        return ok(updated, "Region updated")
    except KeyError as exc:
        return fail("REGION_NOT_FOUND", str(exc), 404)
    except ValueError as exc:
        return fail("INVALID_GEOMETRY", str(exc), 400)


async def delete_region(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    rid = request.path_params["region_id"]
    try:
        updated = ctx(request).geom_svc.delete_region(design, rid, owner_id=user)
        return ok(updated, "Region deleted")
    except KeyError as exc:
        return fail("REGION_NOT_FOUND", str(exc), 404)


async def post_interface(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json()
    updated = ctx(request).geom_svc.add_interface(design, body, owner_id=user)
    return ok(updated, "Interface added", status_code=201)


async def validate_geometry_route(request: Request):
    design, _, err = _load_owned_design(request)
    if err is not None:
        return err
    rep = ctx(request).geom_svc.validate(design)
    return ok(rep, "Geometry validated")


async def repair_sic_route(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json() if (await request.body()) else {}
    try:
        updated = ctx(request).geom_svc.repair_sic_mosfet_blueprint(
            design,
            owner_id=user,
            physical_width_um=body.get("physical_width_um"),
            physical_height_um=body.get("physical_height_um"),
        )
        return ok(updated, "SiC MOSFET schematic blueprint repaired")
    except ValueError as exc:
        return fail("INVALID_GEOMETRY", str(exc), 400)


async def assign_material_route(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json()
    try:
        updated = ctx(request).material_svc.assign_material_to_region(
            design, body["region_id"], body["material_id"], owner_id=user
        )
        log_event(ctx(request).logger, "material_assigned", design_id=design["design_id"], region_id=body["region_id"], material_id=body["material_id"])
        return ok(updated, "Material assigned to region")
    except (KeyError, ValueError) as exc:
        return fail("INVALID_MATERIAL_ASSIGNMENT", str(exc), 400)


async def get_design_physics(request: Request):
    design, _, err = _load_owned_design(request)
    if err is not None:
        return err
    return ok(
        {"design_id": design["design_id"], "physics_selection": design["physics_selection"], "couplings": design["couplings"]},
        "Design physics retrieved",
    )


async def put_design_physics(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    body = await request.json()
    updated = ctx(request).physics_svc.update_design_physics(
        design, body.get("physics_selection", []), body.get("couplings", []), owner_id=user
    )
    return ok(updated, "Design physics updated")


async def check_physics_compatibility(request: Request):
    design, _, err = _load_owned_design(request)
    if err is not None:
        return err
    return ok(ctx(request).physics_svc.check_compatibility(design), "Physics compatibility evaluated")


async def validate_design_readiness(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    c = ctx(request)
    report = evaluate_design_readiness(design, c.material_svc, c.physics_svc, simulation_preflight_fn=c.sim_bridge.preflight)
    c.design_repo.save_validation_record(design["design_id"], report)
    # Persist updated status & capability flags
    updated = {**design, "validation_status": report["overall_status"], "capabilities": {
        "geometry_ready": report["readiness"]["geometry_ready"],
        "physics_ready": report["readiness"]["physics_configured"],
        "solver_ready": report["readiness"]["solver_ready"],
        "experimentally_validated": report["readiness"]["experimentally_validated"],
    }}
    c.design_repo.update_design(design["design_id"], updated, owner_id=user, change_note="Validation record updated")
    log_event(c.logger, "design_validated", design_id=design["design_id"], status=report["overall_status"])
    return ok(report, "Design readiness evaluated")


async def get_design_readiness(request: Request):
    return await validate_design_readiness(request)


async def simulate_preflight(request: Request):
    design, _, err = _load_owned_design(request)
    if err is not None:
        return err
    c = ctx(request)
    report = evaluate_design_readiness(design, c.material_svc, c.physics_svc, simulation_preflight_fn=c.sim_bridge.preflight)
    log_event(c.logger, "simulation_preflight", design_id=design["design_id"], ready=report["readiness"]["solver_ready"])
    return ok({"design_id": design["design_id"], "solver_ready": report["readiness"]["solver_ready"], "readiness": report["readiness"], "blocking_errors": report["blocking_errors"], "warnings": report["warnings"]}, "Simulation preflight completed")


async def simulate_run(request: Request):
    design, user, err = _load_owned_design(request)
    if err is not None:
        return err
    c = ctx(request)
    report = evaluate_design_readiness(design, c.material_svc, c.physics_svc, simulation_preflight_fn=c.sim_bridge.preflight)
    if not report["readiness"]["solver_ready"]:
        return fail("SIMULATION_NOT_READY", "Design failed preflight checks and cannot run simulation.", 422, details=report["blocking_errors"])
    body = await request.json() if (await request.body()) else {}
    try:
        res = c.sim_bridge.execute_simulation(
            design,
            report,
            model_type=body.get("model_type", "FULL"),
            vds_V=float(body.get("vds_V", 10.0)),
            vgs_V=float(body.get("vgs_V", 12.0)),
            tamb_K=float(body.get("tamb_K", 300.0)),
            top_traction_MPa=float(body["top_traction_MPa"]) if body.get("top_traction_MPa") is not None else None,
            side_mode=body.get("side_mode"),
            compare_with_baseline=bool(body.get("compare_with_baseline", False)),
            owner_id=user,
        )
        return ok(res, "AIMED simulation executed successfully")
    except ValueError as exc:
        return fail("INVALID_SIMULATION_CONFIG", str(exc), 422)


async def list_design_experiments(request: Request):
    design, _, err = _load_owned_design(request)
    if err is not None:
        return err
    exps = ctx(request).design_repo.list_experiments(design["design_id"])
    return ok({"design_id": design["design_id"], "experiments": exps}, "Design experiment records retrieved")


async def get_experiment_record(request: Request):
    user = get_current_user(request, default_user=ctx(request).config.default_dev_user, require_header=ctx(request).config.require_auth_header)
    eid = request.path_params["experiment_id"]
    rec = ctx(request).design_repo.get_experiment_record(eid)
    if rec is None:
        return fail("EXPERIMENT_NOT_FOUND", f"Experiment record {eid!r} not found", 404)
    ensure_owner(rec["owner_id"], user)
    return ok(rec, "Experiment record retrieved")


ROUTES = [
    Route("/api/v1/designs/from-template/{template_id}", clone_template, methods=["POST"]),
    Route("/api/v1/designs/custom", create_custom_design, methods=["POST"]),
    Route("/api/v1/designs/floorplan", create_floorplan, methods=["POST"]),
    Route("/api/v1/designs", create_design, methods=["POST"]),
    Route("/api/v1/designs", list_designs, methods=["GET"]),
    Route("/api/v1/designs/{design_id}", get_design, methods=["GET"]),
    Route("/api/v1/designs/{design_id}", update_design, methods=["PUT"]),
    Route("/api/v1/designs/{design_id}", delete_design, methods=["DELETE"]),
    Route("/api/v1/designs/{design_id}/duplicate", duplicate_design, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/versions", list_versions, methods=["GET"]),
    Route("/api/v1/designs/{design_id}/versions", create_version, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/restore/{version_id}", restore_version, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/geometry", get_geometry, methods=["GET"]),
    Route("/api/v1/designs/{design_id}/geometry", put_geometry, methods=["PUT"]),
    Route("/api/v1/designs/{design_id}/geometry/regions", post_region, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/geometry/regions/{region_id}", put_region, methods=["PUT"]),
    Route("/api/v1/designs/{design_id}/geometry/regions/{region_id}", delete_region, methods=["DELETE"]),
    Route("/api/v1/designs/{design_id}/geometry/interfaces", post_interface, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/geometry/validate", validate_geometry_route, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/geometry/repair-sic", repair_sic_route, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/materials/assign", assign_material_route, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/physics", get_design_physics, methods=["GET"]),
    Route("/api/v1/designs/{design_id}/physics", put_design_physics, methods=["PUT"]),
    Route("/api/v1/designs/{design_id}/physics/compatibility", check_physics_compatibility, methods=["GET"]),
    Route("/api/v1/designs/{design_id}/validate", validate_design_readiness, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/readiness", get_design_readiness, methods=["GET"]),
    Route("/api/v1/designs/{design_id}/simulate/preflight", simulate_preflight, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/simulate/run", simulate_run, methods=["POST"]),
    Route("/api/v1/designs/{design_id}/experiments", list_design_experiments, methods=["GET"]),
    Route("/api/v1/experiments/{experiment_id}", get_experiment_record, methods=["GET"]),
]
