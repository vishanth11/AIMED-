"""Staged design import pipeline with secure upload handling and draft creation."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
from typing import Any
import uuid

from ..repositories.catalog_repo import CatalogRepository
from ..repositories.design_repo import DesignRepository
from .adapters import get_adapter_for_extension
from .base import ImportSecurityError, SUPPORTED_FORMATS, sanitize_filename


class ImportService:
    """Executes staged upload -> inspect -> parse -> preview -> map -> save draft workflow."""

    def __init__(
        self,
        catalog_repo: CatalogRepository,
        design_repo: DesignRepository,
        storage_dir: Path,
        max_upload_bytes: int = 10 * 1024 * 1024,
    ) -> None:
        self.catalog = catalog_repo
        self.designs = design_repo
        self.storage_dir = storage_dir
        self.max_upload_bytes = max_upload_bytes

    def upload_and_inspect(self, raw_filename: str, content: bytes, owner_id: str) -> dict[str, Any]:
        clean_name = sanitize_filename(raw_filename)
        if len(content) == 0:
            raise ImportSecurityError("Uploaded file is empty.")
        if len(content) > self.max_upload_bytes:
            raise ImportSecurityError(f"File exceeds size limit ({len(content)} > {self.max_upload_bytes} bytes).")

        ext = Path(clean_name).suffix.lstrip(".").lower()
        if ext not in SUPPORTED_FORMATS:
            raise ImportSecurityError(f"Unsupported format '.{ext}'.")

        adapter = get_adapter_for_extension(ext)
        user_dir = (self.storage_dir / sanitize_filename(owner_id)).resolve()
        user_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex[:10]}_{clean_name}"
        dest = (user_dir / stored_name).resolve()
        if user_dir not in dest.parents:
            raise ImportSecurityError("Invalid storage destination path.")

        dest.write_bytes(content)
        sha256 = hashlib.sha256(content).hexdigest()

        try:
            inspect_info = adapter.inspect(dest)
            parsed = adapter.parse(dest)
            val = adapter.validate(parsed)
        except Exception as exc:
            job = self.designs.upsert_import_job({
                "owner_id": owner_id,
                "filename": clean_name,
                "detected_format": ext,
                "adapter_name": adapter.name,
                "stage": "PARSING",
                "status": "failed",
                "parsed_preview": {},
                "errors": [str(exc)],
                "warnings": [],
            })
            raise ImportSecurityError(f"Import job {job['job_id']} failed: {exc}") from exc

        asset_kind = "reference_image" if ext in ("svg", "png", "jpg", "jpeg", "pdf") else ("mesh" if ext == "msh" else "layout_or_cad")
        asset = self.designs.add_asset({
            "owner_id": owner_id,
            "design_id": None,
            "filename": clean_name,
            "format": ext,
            "asset_kind": asset_kind,
            "storage_path": str(dest),
            "size_bytes": len(dest.read_bytes()),
            "sha256": sha256,
            "metadata": inspect_info,
        })

        status = "adapter_unavailable" if parsed.get("status") == "adapter_unavailable" else "parsed_preview_ready"
        job = self.designs.upsert_import_job({
            "owner_id": owner_id,
            "asset_id": asset["asset_id"],
            "filename": clean_name,
            "detected_format": ext,
            "adapter_name": adapter.name,
            "stage": "PREVIEW",
            "status": status,
            "parsed_preview": parsed,
            "mapping_config": {"unit_scale": None, "layer_map": []},
            "errors": [] if status != "adapter_unavailable" else [parsed.get("reason", "Adapter unavailable")],
            "warnings": val.get("warnings", []),
        })
        return {"job": job, "asset": asset}

    def update_import_mapping(
        self,
        job_id: str,
        owner_id: str,
        unit_scale: float | None = None,
        layer_map: list[dict[str, Any]] | None = None,
        design_level: str | None = None,
    ) -> dict[str, Any]:
        job = self.designs.get_import_job(job_id)
        if job is None:
            raise KeyError(f"Unknown import job_id: {job_id}")
        if job["owner_id"] != owner_id:
            raise PermissionError("Forbidden access to import job.")
        if unit_scale is not None and float(unit_scale) <= 0.0:
            raise ValueError("unit_scale must be strictly positive.")
        if design_level is not None and design_level not in ("device", "chip"):
            raise ValueError("design_level must be 'device' or 'chip'.")

        mapping = {
            **job.get("mapping_config", {}),
            "unit_scale": float(unit_scale) if unit_scale is not None else job.get("mapping_config", {}).get("unit_scale"),
            "layer_map": layer_map if layer_map is not None else job.get("mapping_config", {}).get("layer_map", []),
            "design_level": design_level or job.get("mapping_config", {}).get("design_level", "device"),
        }
        return self.designs.upsert_import_job({
            **job,
            "stage": "MAPPING",
            "mapping_config": mapping,
        })

    def finalize_import_draft(
        self,
        job_id: str,
        owner_id: str,
        name: str,
        unit_scale: float | None = None,
        layer_map: list[dict[str, Any]] | None = None,
        design_level: str = "device",
    ) -> dict[str, Any]:
        job = self.designs.get_import_job(job_id)
        if job is None:
            raise KeyError(f"Unknown import job_id: {job_id}")
        if job["owner_id"] != owner_id:
            raise PermissionError("Forbidden access to import job.")
        if job["status"] == "adapter_unavailable":
            raise ValueError(f"Cannot finalize draft: parser adapter is unavailable for format '.{job['detected_format']}'.")
        stored_map = job.get("mapping_config", {})
        if unit_scale is None:
            unit_scale = stored_map.get("unit_scale")
        if layer_map is None and stored_map.get("layer_map"):
            layer_map = stored_map.get("layer_map")
        if not layer_map and job["detected_format"] in ("gds", "gds2", "oas", "oasis", "lef", "def", "dxf", "cif"):
            raise ValueError("Layout imports require explicit layer_map and process stack mapping before saving.")

        adapter = get_adapter_for_extension(job["detected_format"])
        geom_bp = adapter.extract_geometry(job["parsed_preview"])
        now = datetime.now(timezone.utc).isoformat()
        blank = self.catalog.get_example("blank_custom_design.json")

        regions = []
        for lm in (layer_map or []):
            regions.append({
                "region_id": lm["region_id"],
                "label": lm.get("label", lm["region_id"]),
                "role": lm.get("role", "semiconductor"),
                "material_id": lm.get("material_id"),
                "doping": lm.get("doping"),
                "metadata": {"source_layer": lm.get("source_layer")},
            })

        did = f"imp-design-{uuid.uuid4().hex[:8]}"
        src_type = "imported_cad" if job["detected_format"] in ("step", "stp", "iges", "igs", "msh") else "imported_layout"
        asset = self.designs.get_asset(job["asset_id"])
        draft = {
            **blank,
            "design_id": did,
            "name": name,
            "description": f"Imported from {job['filename']} ({job['detected_format']})",
            "design_level": design_level,
            "source_type": src_type,
            "regions": regions,
            "geometry_blueprint": geom_bp,
            "imported_assets": [{
                "filename": job["filename"],
                "format": job["detected_format"],
                "sha256": asset["sha256"] if asset else "",
                "unit_scale": unit_scale,
                "layer_map": layer_map or [],
            }],
            "provenance": {
                "created_by": owner_id,
                "created_at": now,
                "source_references": [],
                "evidence_status": "user_defined_unverified",
                "review_notes": [f"Imported via {job['adapter_name']}; physical validation pending."],
            },
            "validation_status": "incomplete",
        }
        saved = self.designs.create_design(draft, owner_id=owner_id, change_note=f"Finalized from import job {job_id}")
        self.designs.upsert_import_job({
            **job,
            "design_id": saved["design_id"],
            "stage": "SAVE_USER_DESIGN_DRAFT",
            "status": "completed",
            "mapping_config": {"unit_scale": unit_scale, "layer_map": layer_map or []},
        })
        return saved
