"""Computational 2D geometry validator returning structured errors and warnings."""

from __future__ import annotations

from typing import Any


SIC_REQUIRED_REGIONS = (
    "source",
    "n_source",
    "p_body",
    "channel",
    "oxide",
    "gate",
    "n_drift",
    "substrate",
    "drain",
)
SIC_REQUIRED_TERMINALS = ("gate", "source", "drain", "body")


def _segments_intersect(p1: tuple[float, float], p2: tuple[float, float], p3: tuple[float, float], p4: tuple[float, float]) -> bool:
    def orient(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    o1, o2 = orient(p1, p2, p3), orient(p1, p2, p4)
    o3, o4 = orient(p3, p4, p1), orient(p3, p4, p2)
    return (o1 * o2 < -1e-12) and (o3 * o4 < -1e-12)


def _polygon_self_intersects(pts: list[tuple[float, float]]) -> bool:
    n = len(pts)
    if n < 3:
        return True
    edges = [(pts[i], pts[(i + 1) % n]) for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if j == i or (i + 1) % n == j or (j + 1) % n == i:
                continue
            if _segments_intersect(edges[i][0], edges[i][1], edges[j][0], edges[j][1]):
                return True
    return False


def _polygon_area(pts: list[tuple[float, float]]) -> float:
    n = len(pts)
    return 0.5 * abs(sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)))


def _rect_bbox(shape: dict[str, Any]) -> tuple[float, float, float, float] | None:
    if shape.get("kind") == "rect":
        x, y, w, h = shape.get("x"), shape.get("y"), shape.get("width"), shape.get("height")
        if None in (x, y, w, h):
            return None
        return float(x), float(y), float(x) + float(w), float(y) + float(h)
    if shape.get("kind") == "polygon":
        pts = shape.get("points") or []
        if not pts:
            return None
        xs = [float(p[0]) for p in pts]
        ys = [float(p[1]) for p in pts]
        return min(xs), min(ys), max(xs), max(ys)
    return None


def _bbox_overlap_area(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return ix * iy


def _point_near_bbox(px: float, py: float, b: tuple[float, float, float, float], tol: float = 20.0) -> bool:
    return (b[0] - tol <= px <= b[2] + tol) and (b[1] - tol <= py <= b[3] + tol)


def validate_geometry(design: dict[str, Any], known_materials: set[str] | None = None) -> dict[str, Any]:
    """Validate 2D regions, shapes, polygons, overlaps, gaps, units, scale, and terminal anchors."""
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    design_level = design.get("design_level", "device")
    geom = design.get("geometry", {})
    bp = design.get("geometry_blueprint", {})
    regions = design.get("regions", [])
    geom_regions = geom.get("regions", [])
    terminals = design.get("terminals", [])
    shapes = bp.get("shapes", [])

    if design_level == "chip" or geom.get("dimension") == "floorplan_2D":
        warnings.append({
            "code": "FLOORPLAN_NOT_TCAD",
            "message": "Chip floorplan geometry requires system-level thermal/power model or translation before device PDE simulation.",
        })

    # 1. Unit system and physical scale checks
    unit_sys = geom.get("unit_system")
    if unit_sys not in ("SI", "micron_based"):
        errors.append({"code": "MISSING_GEOMETRY_UNITS", "message": f"Invalid or missing geometry.unit_system: {unit_sys!r}."})

    coord_unit = bp.get("coordinate_space", {}).get("unit")
    phys_scale_defined = bool(bp.get("physical_scale_defined", False))
    if not phys_scale_defined or coord_unit == "normalized_coordinate":
        errors.append({
            "code": "PHYSICAL_SCALE_UNDEFINED",
            "message": "Geometry uses normalized schematic coordinates without an explicit physical scale mapping.",
        })

    # 2. Parameter sign checks
    params = geom.get("parameters", {})
    for pk, pv in params.items():
        if pv is not None and isinstance(pv, (int, float)) and pv <= 0:
            errors.append({"code": "INVALID_DIMENSION", "message": f"Geometry parameter {pk!r} must be positive, got {pv}."})

    # 3. Duplicate region IDs & material references
    seen_reg_ids: set[str] = set()
    for reg in regions:
        rid = reg.get("region_id", "")
        if not rid:
            errors.append({"code": "INVALID_REGION_ID", "message": "Region entry is missing region_id."})
        elif rid in seen_reg_ids:
            errors.append({"code": "DUPLICATE_REGION_ID", "message": f"Duplicate region_id {rid!r}."})
        seen_reg_ids.add(rid)
        mat_id = reg.get("material_id")
        if mat_id is not None and known_materials is not None and mat_id not in known_materials:
            errors.append({"code": "INVALID_MATERIAL_MAPPING", "message": f"Region {rid!r} references unknown material_id {mat_id!r}."})

    # Also check physical geometry regions
    for greg in geom_regions:
        g = greg.get("geometry", {})
        if isinstance(g, dict) and g:
            for dim_k in ("width", "height", "x", "y"):
                if dim_k in ("width", "height") and dim_k in g and g[dim_k] is not None and float(g[dim_k]) <= 0:
                    errors.append({"code": "INVALID_DIMENSION", "message": f"Region {greg.get('region_id')!r} has non-positive {dim_k}={g[dim_k]}."})

    # 4. Template-specific SiC MOSFET region & contact checks
    tpl_id = design.get("architecture_template_id")
    shape_region_ids = {s.get("region_id") for s in shapes if s.get("region_id")}
    if tpl_id == "sic_planar_mosfet":
        missing_regs = [r for r in SIC_REQUIRED_REGIONS if r not in seen_reg_ids]
        if missing_regs:
            errors.append({"code": "MISSING_REQUIRED_REGIONS", "message": f"Missing SiC MOSFET regions: {missing_regs}."})
        if "channel" not in shape_region_ids and not any(
            gr.get("region_id") == "channel" and gr.get("geometry") for gr in geom_regions
        ):
            errors.append({
                "code": "MISSING_CHANNEL_GEOMETRY",
                "message": "Inversion 'channel' region is declared but has no explicit geometry shape.",
            })
        if "body_contact" not in seen_reg_ids and "body_contact" not in shape_region_ids:
            warnings.append({
                "code": "MISSING_BODY_CONTACT_REGION",
                "message": "A dedicated physical 'body_contact' region should be represented for P-body bias/grounding.",
            })
        term_ids = {t.get("terminal_id") for t in terminals}
        missing_terms = [t for t in SIC_REQUIRED_TERMINALS if t not in term_ids]
        if missing_terms:
            errors.append({"code": "MISSING_TERMINALS", "message": f"Missing required SiC MOSFET terminals: {missing_terms}."})

    # 5. Shape & polygon validity + overlap/gap inspection
    shape_bboxes: list[tuple[str, str, tuple[float, float, float, float]]] = []
    for shp in shapes:
        sid = shp.get("shape_id", "unknown")
        rid = shp.get("region_id") or shp.get("block_id") or ""
        kind = shp.get("kind")
        if kind == "rect":
            w, h = float(shp.get("width", 0.0)), float(shp.get("height", 0.0))
            if w <= 0.0 or h <= 0.0:
                errors.append({"code": "INVALID_SHAPE_DIMENSION", "message": f"Rectangle {sid!r} has non-positive width/height ({w}, {h})."})
                continue
            bb = _rect_bbox(shp)
            if bb is not None:
                shape_bboxes.append((sid, rid, bb))
        elif kind == "polygon":
            pts = [(float(p[0]), float(p[1])) for p in (shp.get("points") or [])]
            if len(pts) < 3:
                errors.append({"code": "INVALID_POLYGON", "message": f"Polygon {sid!r} has fewer than 3 vertices."})
                continue
            if _polygon_self_intersects(pts):
                errors.append({"code": "SELF_INTERSECTING_POLYGON", "message": f"Polygon {sid!r} is self-intersecting."})
                continue
            if _polygon_area(pts) <= 1e-12:
                errors.append({"code": "INVALID_POLYGON", "message": f"Polygon {sid!r} has zero area."})
                continue
            bb = _rect_bbox(shp)
            if bb is not None:
                shape_bboxes.append((sid, rid, bb))
        else:
            errors.append({"code": "UNSUPPORTED_SHAPE_KIND", "message": f"Shape {sid!r} has unsupported kind {kind!r}."})

    # Check unintended overlaps between distinct non-interface shapes
    for idx_i in range(len(shape_bboxes)):
        sid_a, rid_a, bb_a = shape_bboxes[idx_i]
        for idx_j in range(idx_i + 1, len(shape_bboxes)):
            sid_b, rid_b, bb_b = shape_bboxes[idx_j]
            if rid_a == rid_b and rid_a != "":
                continue
            ov = _bbox_overlap_area(bb_a, bb_b)
            min_area = min((bb_a[2] - bb_a[0]) * (bb_a[3] - bb_a[1]), (bb_b[2] - bb_b[0]) * (bb_b[3] - bb_b[1]))
            if ov > 0.15 * max(min_area, 1e-12):
                # Flag significant unexpected overlap (small contact overlap is warned)
                errors.append({
                    "code": "UNINTENDED_OVERLAP",
                    "message": f"Shapes {sid_a!r} ({rid_a}) and {sid_b!r} ({rid_b}) overlap significantly (area={ov:.2f}).",
                })
            elif ov > 1e-6:
                warnings.append({
                    "code": "MINOR_SHAPE_OVERLAP",
                    "message": f"Minor overlap between {sid_a!r} ({rid_a}) and {sid_b!r} ({rid_b}); consider explicit interface.",
                })

    # Check vertical stack gap between drift and substrate if both exist
    drift_bbs = [bb for _, rid, bb in shape_bboxes if rid == "n_drift"]
    sub_bbs = [bb for _, rid, bb in shape_bboxes if rid == "substrate"]
    if drift_bbs and sub_bbs:
        d_bb, s_bb = drift_bbs[0], sub_bbs[0]
        if s_bb[1] - d_bb[3] > 2.0 or d_bb[1] - s_bb[3] > 2.0:
            errors.append({"code": "REGION_TOPOLOGY_GAP", "message": "Gap detected between n_drift and substrate regions."})

    # 6. Terminal anchor consistency
    anchors = bp.get("terminal_anchors", [])
    by_region = {}
    for _, rid, bb in shape_bboxes:
        by_region.setdefault(rid, []).append(bb)

    tol = 35.0 if coord_unit == "normalized_coordinate" else 1.0
    for anc in anchors:
        tid = anc.get("terminal_id")
        ax, ay = float(anc.get("x", 0.0)), float(anc.get("y", 0.0))
        if tid == "body":
            bbs = by_region.get("body_contact", []) + by_region.get("p_body", [])
            target_reg = "body_contact/p_body"
        else:
            target_reg = str(tid)
            bbs = by_region.get(target_reg, [])
        if bbs and not any(_point_near_bbox(ax, ay, bb, tol=tol) for bb in bbs):
            errors.append({
                "code": "TERMINAL_ANCHOR_MISMATCH",
                "message": f"Terminal anchor {tid!r} at ({ax}, {ay}) does not align with its contact/region geometry ({target_reg}).",
            })

    if not regions and not shapes:
        errors.append({"code": "EMPTY_GEOMETRY", "message": "Design has no defined regions or shapes."})

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "region_count": len(regions),
        "shape_count": len(shapes),
    }
