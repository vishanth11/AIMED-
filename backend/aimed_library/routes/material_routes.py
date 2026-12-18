"""Material library and property endpoints."""

from __future__ import annotations

from starlette.requests import Request
from starlette.routing import Route

from ...logging_utils import log_event
from .responses import ctx, fail, ok


async def list_materials(request: Request):
    qp = request.query_params
    items = ctx(request).material_svc.list_materials(query=qp.get("q", ""), family=qp.get("family"))
    return ok({"materials": items, "total": len(items)}, "Materials retrieved")


async def search_materials(request: Request):
    return await list_materials(request)


async def get_material(request: Request):
    mid = request.path_params["material_id"]
    mat = ctx(request).material_svc.get_material(mid)
    if mat is None:
        return fail("MATERIAL_NOT_FOUND", f"Material {mid!r} not found", 404)
    return ok(mat, "Material retrieved")


async def get_material_properties(request: Request):
    mid = request.path_params["material_id"]
    mat = ctx(request).material_svc.get_material(mid)
    if mat is None:
        return fail("MATERIAL_NOT_FOUND", f"Material {mid!r} not found", 404)
    return ok({"material_id": mid, "properties": ctx(request).material_svc.get_properties(mid)}, "Material properties retrieved")


async def create_material(request: Request):
    c = ctx(request)
    body = await request.json()
    try:
        mat = c.material_svc.create_material(body)
        return ok(mat, "Material created", status_code=201)
    except (ValueError, KeyError) as exc:
        return fail("INVALID_MATERIAL", str(exc), 400)


async def update_material(request: Request):
    c = ctx(request)
    mid = request.path_params["material_id"]
    body = await request.json()
    try:
        mat = c.material_svc.update_material(mid, body)
        return ok(mat, "Material updated")
    except KeyError as exc:
        return fail("MATERIAL_NOT_FOUND", str(exc), 404)
    except ValueError as exc:
        return fail("INVALID_MATERIAL", str(exc), 400)


async def add_material_property(request: Request):
    c = ctx(request)
    mid = request.path_params["material_id"]
    body = await request.json()
    try:
        prop = c.material_svc.add_property(mid, body)
        log_event(c.logger, "material_property_added", material_id=mid, property_id=prop["property_id"])
        return ok(prop, "Material property recorded", status_code=201)
    except KeyError as exc:
        return fail("MATERIAL_NOT_FOUND", str(exc), 404)
    except ValueError as exc:
        return fail("INVALID_MATERIAL_PROPERTY", str(exc), 422)


ROUTES = [
    Route("/api/v1/library/materials", list_materials, methods=["GET"]),
    Route("/api/v1/library/materials/search", search_materials, methods=["GET"]),
    Route("/api/v1/library/materials/{material_id}", get_material, methods=["GET"]),
    Route("/api/v1/library/materials/{material_id}/properties", get_material_properties, methods=["GET"]),
    Route("/api/v1/materials", create_material, methods=["POST"]),
    Route("/api/v1/materials/{material_id}", update_material, methods=["PUT"]),
    Route("/api/v1/materials/{material_id}/properties", add_material_property, methods=["POST"]),
]
