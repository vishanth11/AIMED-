# AIMED 2D Geometry Engine & Validation Rules

**Validator Module:** `backend/aimed_library/validators/geometry_validator.py`  
**Service Module:** `backend/aimed_library/services/geometry_service.py`

## 1. Schematic Coordinates vs. Physical Geometry

AIMED strictly distinguishes schematic UI preview geometry (`geometry_blueprint.coordinate_space.unit == "normalized_coordinate"`) from physical simulation coordinates (`"um"` or `"m"` with `physical_scale_defined: true`):

- Built-in catalog clones begin with normalized `1000 x 700` top-left drawing coordinates and `physical_scale_defined: false`.
- `validate_geometry()` never invents physical dimensions from normalized coordinates and emits a blocking `PHYSICAL_SCALE_UNDEFINED` error until an explicit physical scale mapping is supplied by the user.
- For `sic_planar_mosfet`, `POST /api/v1/designs/{design_id}/geometry/repair-sic` requires explicit `physical_width_um` and `physical_height_um` (> 0) from the user to rescale coordinates into microns with bottom-left origin.

## 2. Structured Validation Checks

`validate_geometry(design, known_materials)` returns `{valid: bool, errors: [...], warnings: [...], region_count: int, shape_count: int}` rather than a raw boolean:

| Error / Warning Code | Severity | Condition Checked |
|---|---|---|
| `FLOORPLAN_NOT_TCAD` | Warning | `design_level == "chip"` or `geometry.dimension == "floorplan_2D"` |
| `MISSING_GEOMETRY_UNITS` | Error | `geometry.unit_system` not in `("SI", "micron_based")` |
| `PHYSICAL_SCALE_UNDEFINED` | Error | `physical_scale_defined` is False or coordinate unit is `"normalized_coordinate"` |
| `INVALID_DIMENSION` | Error | Negative/zero geometry parameter or region dimension (`width`/`height <= 0`) |
| `INVALID_REGION_ID` / `DUPLICATE_REGION_ID` | Error | Empty or duplicate `region_id` in `regions` |
| `INVALID_MATERIAL_MAPPING` | Error | Region `material_id` does not exist in `materials` table |
| `MISSING_REQUIRED_REGIONS` | Error | `sic_planar_mosfet` missing any of `source, n_source, p_body, channel, oxide, gate, n_drift, substrate, drain` |
| `MISSING_CHANNEL_GEOMETRY` | Error | `sic_planar_mosfet` declares `channel` without a shape or physical region box |
| `MISSING_BODY_CONTACT_REGION` | Warning | `sic_planar_mosfet` lacks a dedicated `body_contact` region |
| `MISSING_TERMINALS` | Error | `sic_planar_mosfet` missing any of `gate, source, drain, body` |
| `INVALID_SHAPE_DIMENSION` | Error | Rectangle `width <= 0` or `height <= 0` |
| `INVALID_POLYGON` | Error | Polygon `< 3` vertices or area `<= 1e-12` |
| `SELF_INTERSECTING_POLYGON` | Error | Non-adjacent polygon edges cross (`_segments_intersect`) |
| `UNSUPPORTED_SHAPE_KIND` | Error | Shape `kind` not in `("rect", "polygon")` |
| `UNINTENDED_OVERLAP` | Error | Distinct-region shapes overlap by `> 15%` of the smaller bounding box area |
| `MINOR_SHAPE_OVERLAP` | Warning | Minor bounding-box overlap (`1e-6 < area <= 0.15 * min_area`) |
| `REGION_TOPOLOGY_GAP` | Error | Vertical gap `> 2.0` between `n_drift` and `substrate` bounding boxes |
| `TERMINAL_ANCHOR_MISMATCH` | Error | Terminal anchor `(x, y)` lies outside tolerance of its contact/region geometry |
| `EMPTY_GEOMETRY` | Error | Both `regions` and `shapes` are empty |

> Note on Shapely: `shapely` is not installed in `.venv`, so 2D polygon self-intersection, shoelace area, and bounding-box overlap/proximity checks are implemented natively in pure Python without extra external binary dependencies.

## 3. Geometry Editing Operations (`GeometryService`)

- `PUT /api/v1/designs/{design_id}/geometry` — Update unit system, parameters, or `geometry_blueprint`
- `POST /api/v1/designs/{design_id}/geometry/regions` — Add rectangle or polygon region + synchronized blueprint shape
- `PUT /api/v1/designs/{design_id}/geometry/regions/{region_id}` — Resize, translate (`dx`, `dy`), update dimensions, rename (`new_region_id`), or assign doping
- `DELETE /api/v1/designs/{design_id}/geometry/regions/{region_id}` — Remove region, geometry box, and blueprint shape
- `POST /api/v1/designs/{design_id}/geometry/interfaces` — Add interface definition (`region_a`, `region_b`, trap/thermal resistance metadata)
- `POST /api/v1/designs/{design_id}/geometry/validate` — Run validator and persist a `DesignValidationRecord`
- `POST /api/v1/designs/{design_id}/geometry/repair-sic` — Repair `sic_planar_mosfet` channel, `body_contact`, terminal anchors, and explicit physical micron scale
