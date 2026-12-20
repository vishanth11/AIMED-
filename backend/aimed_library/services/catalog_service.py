"""Catalog search, filtering, pagination, and detail retrieval service."""

from __future__ import annotations

from typing import Any

from ..repositories.catalog_repo import CatalogRepository
from .solver_registry import compute_device_capabilities


class CatalogService:
    """Read-only cached catalog query service."""

    def __init__(self, repo: CatalogRepository) -> None:
        self.repo = repo

    def list_devices(
        self,
        query: str = "",
        category: str | None = None,
        design_level: str | None = None,
        material: str | None = None,
        physics: str | None = None,
        readiness: str | None = None,
        source: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        items = self.repo.list_templates()
        q = query.casefold().strip()
        filtered = []
        for d in items:
            if category and d.get("category") != category:
                continue
            if design_level and d.get("design_level") != design_level:
                continue
            if material:
                mat_blob = " ".join(d.get("material_slots", []) + [d.get("id", ""), d.get("name", ""), d.get("short_description", "")]).casefold()
                if material.casefold() not in mat_blob:
                    continue
            if physics:
                phys_blob = " ".join(d.get("physics_modules", []) + d.get("coupling_candidates", [])).casefold()
                if physics.casefold() not in phys_blob:
                    continue
            if readiness:
                cap = d.get("capability", {})
                if readiness not in (cap.get("catalog_status"), cap.get("solver_status"), cap.get("geometry_status")):
                    continue
            if source and source not in d.get("sources", []):
                continue
            if q:
                haystack = " ".join([
                    d.get("id", ""),
                    d.get("name", ""),
                    d.get("category", ""),
                    d.get("short_description", ""),
                    " ".join(d.get("physics_modules", [])),
                    " ".join(d.get("material_slots", [])),
                ]).casefold()
                if q not in haystack:
                    continue
            filtered.append(d)

        total = len(filtered)
        return {
            "items": filtered[offset : offset + limit],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def get_device(self, device_id: str) -> dict[str, Any] | None:
        return self.repo.get_template(device_id)

    def list_categories(self) -> list[dict[str, Any]]:
        counts: dict[str, int] = {}
        for d in self.repo.list_templates():
            c = d["category"]
            counts[c] = counts.get(c, 0) + 1
        return [{"category": k, "count": v} for k, v in sorted(counts.items())]

    def get_device_geometry(self, device_id: str) -> dict[str, Any] | None:
        d = self.get_device(device_id)
        if d is None:
            return None
        return {
            "id": d["id"],
            "geometry": d.get("geometry", {}),
            "geometry_blueprint": d.get("geometry_blueprint", {}),
            "structure": d.get("structure", {}),
        }

    def get_device_physics(self, device_id: str) -> dict[str, Any] | None:
        d = self.get_device(device_id)
        if d is None:
            return None
        all_phys = {m["id"]: m for m in self.repo.list_physics_modules()}
        return {
            "id": d["id"],
            "physics_modules": d.get("physics_modules", []),
            "physics_details": [all_phys[pid] for pid in d.get("physics_modules", []) if pid in all_phys],
            "coupling_candidates": d.get("coupling_candidates", []),
            "equation_discovery_targets": d.get("equation_discovery_targets", []),
        }

    def get_device_materials(self, device_id: str) -> dict[str, Any] | None:
        d = self.get_device(device_id)
        if d is None:
            return None
        return {
            "id": d["id"],
            "material_slots": d.get("material_slots", []),
            "regions": d.get("structure", {}).get("regions", []),
        }

    def get_device_sources(self, device_id: str) -> dict[str, Any] | None:
        d = self.get_device(device_id)
        if d is None:
            return None
        src_map = {s["id"]: s for s in self.repo.list_sources()}
        return {
            "id": d["id"],
            "source_ids": d.get("sources", []),
            "sources": [src_map[sid] for sid in d.get("sources", []) if sid in src_map],
            "pdks": self.repo.list_pdks(),
        }

    def get_device_capabilities(self, device_id: str) -> dict[str, Any] | None:
        d = self.get_device(device_id)
        if d is None:
            return None
        return compute_device_capabilities(d)
