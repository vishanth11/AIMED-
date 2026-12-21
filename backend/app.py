"""AIMED Semiconductor Device Design Library ASGI Application (Starlette + SQLite + OpenAPI)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from .auth import AuthError
from .config import BackendConfig, get_backend_config
from .db.connection import connect_db
from .db.migrations import apply_migrations
from .logging_utils import get_logger
from .aimed_library.importers.import_service import ImportService
from .aimed_library.repositories.catalog_repo import CatalogRepository
from .aimed_library.repositories.design_repo import DesignRepository
from .aimed_library.repositories.material_repo import MaterialRepository
from .aimed_library.routes import catalog_routes, design_routes, import_routes, material_routes
from . import research_routes, assistant_routes, external_routes, campaign_routes
from . import design_loop_routes, thermal_routes, p0_routes
from .aimed_library.routes.responses import fail, ok
from .aimed_library.services.catalog_service import CatalogService
from .aimed_library.services.cloning_service import CloningService
from .aimed_library.services.design_service import DesignService
from .aimed_library.services.geometry_service import GeometryService
from .aimed_library.services.material_service import MaterialService
from .aimed_library.services.physics_service import PhysicsService
from .aimed_library.services.simulation_bridge import SimulationBridgeService


@dataclass
class AppContext:
    config: BackendConfig
    logger: Any
    conn: Any
    catalog_repo: CatalogRepository
    material_repo: MaterialRepository
    design_repo: DesignRepository
    catalog_svc: CatalogService
    cloning_svc: CloningService
    design_svc: DesignService
    geom_svc: GeometryService
    material_svc: MaterialService
    physics_svc: PhysicsService
    sim_bridge: SimulationBridgeService
    import_svc: ImportService


def build_openapi_spec(app_routes: list[Route]) -> dict[str, Any]:
    """Generate OpenAPI 3.1.0 specification from registered Starlette routes."""
    paths: dict[str, Any] = {}
    for route in app_routes:
        if not isinstance(route, Route) or route.path in ("/openapi.json", "/docs"):
            continue
        methods = [m.lower() for m in (route.methods or ["GET"]) if m != "HEAD"]
        ops: dict[str, Any] = {}
        for m in methods:
            ops[m] = {
                "summary": route.name.replace("_", " ").title(),
                "responses": {"200": {"description": "Standard AIMED JSON response envelope"}},
            }
        paths[route.path] = ops
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "AIMED Device Design Library API",
            "version": "1.0.0",
            "description": "Backend API for semiconductor device templates, materials, geometry validation, imports, design simulation, saved synthetic research evidence, and the standalone AIMED benchmark solver.",
        },
        "paths": paths,
    }


def create_app(config: BackendConfig | None = None) -> Starlette:
    cfg = config or get_backend_config()
    logger = get_logger("aimed.backend")
    conn = connect_db(cfg.db_path)
    apply_migrations(conn)

    catalog_repo = CatalogRepository(cfg.library_root)
    catalog_repo.seed_database(conn)

    material_repo = MaterialRepository(conn)
    design_repo = DesignRepository(conn)

    catalog_svc = CatalogService(catalog_repo)
    cloning_svc = CloningService(catalog_repo, design_repo)
    design_svc = DesignService(catalog_repo, design_repo)
    geom_svc = GeometryService(catalog_repo, design_repo)
    material_svc = MaterialService(catalog_repo, material_repo, design_repo)
    physics_svc = PhysicsService(catalog_repo, design_repo)
    sim_bridge = SimulationBridgeService(material_svc, physics_svc, design_repo=design_repo)
    import_svc = ImportService(catalog_repo, design_repo, cfg.storage_dir, cfg.max_upload_bytes)

    all_routes: list[Route] = [
        *design_loop_routes.ROUTES,
        *thermal_routes.ROUTES,
        *campaign_routes.ROUTES,
        *catalog_routes.ROUTES,
        *material_routes.ROUTES,
        *design_routes.ROUTES,
        *import_routes.ROUTES,
        *research_routes.ROUTES,
        *p0_routes.ROUTES,
        *assistant_routes.ROUTES,
        *external_routes.ROUTES,
    ]

    async def health(request: Request):
        manifest = catalog_repo.get_import_manifest()
        return ok({"status": "healthy", "library_version": manifest["library_version"], "templates": len(catalog_repo.list_templates())}, "AIMED backend ready")

    async def openapi_json(request: Request):
        return JSONResponse(build_openapi_spec(all_routes))

    async def docs_ui(request: Request):
        html = """<!doctype html><html><head><title>AIMED API Docs</title>
        <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css"></head>
        <body><div id="swagger-ui"></div>
        <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
        <script>SwaggerUIBundle({url: '/openapi.json', dom_id: '#swagger-ui'});</script></body></html>"""
        return HTMLResponse(html)

    all_routes.extend([
        Route("/health", health, methods=["GET"]),
        Route("/openapi.json", openapi_json, methods=["GET"]),
        Route("/docs", docs_ui, methods=["GET"]),
    ])

    async def handle_auth_error(request: Request, exc: AuthError):
        return fail(exc.code, exc.message, exc.status_code)

    app = Starlette(routes=all_routes, exception_handlers={AuthError: handle_auth_error})
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.state.ctx = AppContext(
        config=cfg,
        logger=logger,
        conn=conn,
        catalog_repo=catalog_repo,
        material_repo=material_repo,
        design_repo=design_repo,
        catalog_svc=catalog_svc,
        cloning_svc=cloning_svc,
        design_svc=design_svc,
        geom_svc=geom_svc,
        material_svc=material_svc,
        physics_svc=physics_svc,
        sim_bridge=sim_bridge,
        import_svc=import_svc,
    )
    return app


app = create_app()
