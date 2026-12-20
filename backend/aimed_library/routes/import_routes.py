"""Design import upload, inspection, status, and draft-finalization routes."""

from __future__ import annotations

from starlette.requests import Request
from starlette.routing import Route

from ...auth import ensure_owner, get_current_user
from ...logging_utils import log_event
from ..importers.base import ImportSecurityError
from .responses import ctx, fail, ok


async def upload_import(request: Request):
    c = ctx(request)
    user = get_current_user(request, default_user=c.config.default_dev_user, require_header=c.config.require_auth_header)
    form = await request.form()
    try:
        upload = form.get("file")
        if upload is None:
            return fail("MISSING_FILE", "Multipart form field 'file' is required.", 400)
        raw_bytes = await upload.read()
        filename = getattr(upload, "filename", "") or "upload.bin"
        try:
            res = c.import_svc.upload_and_inspect(filename, raw_bytes, owner_id=user)
            log_event(c.logger, "import_uploaded", job_id=res["job"]["job_id"], format=res["job"]["detected_format"], status=res["job"]["status"], owner_id=user)
            return ok(res, "File inspected", status_code=201)
        except ImportSecurityError as exc:
            return fail("IMPORT_REJECTED", str(exc), 400)
    finally:
        await form.close()


async def get_import_job(request: Request):
    c = ctx(request)
    user = get_current_user(request, default_user=c.config.default_dev_user, require_header=c.config.require_auth_header)
    jid = request.path_params["job_id"]
    job = c.design_repo.get_import_job(jid)
    if job is None:
        return fail("IMPORT_JOB_NOT_FOUND", f"Import job {jid!r} not found", 404)
    ensure_owner(job["owner_id"], user)
    return ok(job, "Import job retrieved")


async def update_import_mapping_route(request: Request):
    c = ctx(request)
    user = get_current_user(request, default_user=c.config.default_dev_user, require_header=c.config.require_auth_header)
    jid = request.path_params["job_id"]
    body = await request.json() if (await request.body()) else {}
    try:
        updated = c.import_svc.update_import_mapping(
            jid,
            owner_id=user,
            unit_scale=body.get("unit_scale"),
            layer_map=body.get("layer_map"),
            design_level=body.get("design_level"),
        )
        return ok(updated, "Import mapping updated")
    except KeyError as exc:
        return fail("IMPORT_JOB_NOT_FOUND", str(exc), 404)
    except PermissionError as exc:
        return fail("FORBIDDEN", str(exc), 403)
    except ValueError as exc:
        return fail("INVALID_IMPORT_MAPPING", str(exc), 400)


async def finalize_import(request: Request):
    c = ctx(request)
    user = get_current_user(request, default_user=c.config.default_dev_user, require_header=c.config.require_auth_header)
    jid = request.path_params["job_id"]
    body = await request.json() if (await request.body()) else {}
    try:
        saved = c.import_svc.finalize_import_draft(
            jid,
            owner_id=user,
            name=body.get("name", "Imported Device Draft"),
            unit_scale=body.get("unit_scale"),
            layer_map=body.get("layer_map"),
            design_level=body.get("design_level", "device"),
        )
        return ok(saved, "Import draft finalized", status_code=201)
    except KeyError as exc:
        return fail("IMPORT_JOB_NOT_FOUND", str(exc), 404)
    except PermissionError as exc:
        return fail("FORBIDDEN", str(exc), 403)
    except ValueError as exc:
        return fail("IMPORT_FINALIZE_BLOCKED", str(exc), 422)


ROUTES = [
    Route("/api/v1/imports/upload", upload_import, methods=["POST"]),
    Route("/api/v1/imports/{job_id}", get_import_job, methods=["GET"]),
    Route("/api/v1/imports/{job_id}/mapping", update_import_mapping_route, methods=["PUT"]),
    Route("/api/v1/imports/{job_id}/finalize", finalize_import, methods=["POST"]),
]
