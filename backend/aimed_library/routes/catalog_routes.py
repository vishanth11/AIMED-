"""Catalog, physics, PDK, source, and SVG asset endpoints."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from ..importers.base import sanitize_svg_content
from .responses import ctx, fail, ok


async def list_devices(request: Request):
    c = ctx(request)
    qp = request.query_params
    data = c.catalog_svc.list_devices(
        query=qp.get("q", ""),
        category=qp.get("category"),
        design_level=qp.get("design_level") or qp.get("level"),
        material=qp.get("material"),
        physics=qp.get("physics"),
        readiness=qp.get("readiness"),
        source=qp.get("source"),
        limit=int(qp.get("limit", 50)),
        offset=int(qp.get("offset", 0)),
    )
    return ok(data, "Device catalog retrieved")


async def search_devices(request: Request):
    return await list_devices(request)


async def list_categories(request: Request):
    return ok(ctx(request).catalog_svc.list_categories(), "Device categories retrieved")


async def get_device(request: Request):
    did = request.path_params["device_id"]
    item = ctx(request).catalog_svc.get_device(did)
    if item is None:
        return fail("TEMPLATE_NOT_FOUND", f"Device template {did!r} not found", 404)
    return ok(item, "Device template retrieved")


async def get_device_geometry(request: Request):
    did = request.path_params["device_id"]
    item = ctx(request).catalog_svc.get_device_geometry(did)
    if item is None:
        return fail("TEMPLATE_NOT_FOUND", f"Device template {did!r} not found", 404)
    return ok(item, "Device geometry retrieved")


async def get_device_physics(request: Request):
    did = request.path_params["device_id"]
    item = ctx(request).catalog_svc.get_device_physics(did)
    if item is None:
        return fail("TEMPLATE_NOT_FOUND", f"Device template {did!r} not found", 404)
    return ok(item, "Device physics retrieved")


async def get_device_materials(request: Request):
    did = request.path_params["device_id"]
    item = ctx(request).catalog_svc.get_device_materials(did)
    if item is None:
        return fail("TEMPLATE_NOT_FOUND", f"Device template {did!r} not found", 404)
    return ok(item, "Device material slots retrieved")


async def get_device_sources(request: Request):
    did = request.path_params["device_id"]
    item = ctx(request).catalog_svc.get_device_sources(did)
    if item is None:
        return fail("TEMPLATE_NOT_FOUND", f"Device template {did!r} not found", 404)
    return ok(item, "Device sources retrieved")


async def get_device_capabilities(request: Request):
    did = request.path_params["device_id"]
    item = ctx(request).catalog_svc.get_device_capabilities(did)
    if item is None:
        return fail("TEMPLATE_NOT_FOUND", f"Device template {did!r} not found", 404)
    return ok(item, "Device solver and validation capabilities retrieved")


async def list_physics(request: Request):
    return ok({"modules": ctx(request).physics_svc.list_catalog_physics()}, "Physics catalog retrieved")


async def list_pdks(request: Request):
    return ok({"pdks": ctx(request).catalog_repo.list_pdks()}, "PDK catalog retrieved")


async def list_sources(request: Request):
    return ok({"sources": ctx(request).catalog_repo.list_sources()}, "Source register retrieved")


async def serve_svg_asset(request: Request):
    fname = request.path_params["filename"]
    path = ctx(request).catalog_repo.resolve_svg_path(fname)
    if path is None:
        return fail("ASSET_NOT_FOUND", f"SVG asset {fname!r} not found", 404)
    clean = sanitize_svg_content(path.read_text(encoding="utf-8"))
    return Response(clean, media_type="image/svg+xml")


ROUTES = [
    Route("/api/v1/library/devices", list_devices, methods=["GET"]),
    Route("/api/v1/library/devices/search", search_devices, methods=["GET"]),
    Route("/api/v1/library/categories", list_categories, methods=["GET"]),
    Route("/api/v1/library/devices/{device_id}", get_device, methods=["GET"]),
    Route("/api/v1/library/devices/{device_id}/geometry", get_device_geometry, methods=["GET"]),
    Route("/api/v1/library/devices/{device_id}/physics", get_device_physics, methods=["GET"]),
    Route("/api/v1/library/devices/{device_id}/materials", get_device_materials, methods=["GET"]),
    Route("/api/v1/library/devices/{device_id}/sources", get_device_sources, methods=["GET"]),
    Route("/api/v1/library/devices/{device_id}/capabilities", get_device_capabilities, methods=["GET"]),
    Route("/api/v1/library/physics", list_physics, methods=["GET"]),
    Route("/api/v1/library/pdks", list_pdks, methods=["GET"]),
    Route("/api/v1/library/sources", list_sources, methods=["GET"]),
    Route("/assets/aimed-design-library/svg/{filename}", serve_svg_asset, methods=["GET"]),
]
