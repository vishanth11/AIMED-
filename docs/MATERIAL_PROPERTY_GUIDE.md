# AIMED Material Property Guide

**Catalog Source:** `backend/aimed_library/catalog/material_catalog.json` (11 built-in materials)  
**Schema:** `backend/aimed_library/schemas/material-property.schema.json`  
**Service / Repository:** `backend/aimed_library/services/material_service.py`, `backend/aimed_library/repositories/material_repo.py`

## 1. Non-Fabrication & Provenance Policy

1. Every property record stored in SQLite `material_properties` must conform to `material-property.schema.json` and include `property_id`, `value`, `unit`, `conditions`, `source` (`reference_id`, optional `locator`/`year`/`doi`), and `review_status` (`unverified`, `literature_checked`, `approved_for_simulation`, `experimental`).
2. Catalog materials start with no fabricated default transport/thermal property numbers unless explicitly authored in `material_catalog.json` or added via `POST /api/v1/materials/{material_id}/properties`.
3. `MaterialService.lookup_property_value()` returns `{"available": False, "value": None, ...}` for missing properties rather than inventing fallback constants, and `MaterialService.validate_design_materials()` blocks `materials_ready` whenever a semiconductor region lacks `electron_mobility`, `thermal_conductivity`, or `permittivity`.

## 2. Temperature-Dependent Models & Validity Ranges

If a property record supplies `"model": {"kind": "power_law", "T_ref_K": 300.0, "exponent": -2.4}`:

$$\text{value}(T) = \text{value}(T_{\text{ref}}) \cdot \left(\frac{T}{T_{\text{ref}}}\right)^{\text{exponent}}$$

`lookup_property_value()` also evaluates `validity.temperature_K = [T_min, T_max]` and sets `"in_validity_range": True | False` explicitly in the lookup response.

## 3. SiC MOSFET Material Slots & Compatibility Enforcement

`SLOT_ALLOWED_FAMILIES` in `material_service.py` restricts region assignments:

| Slot | Allowed Material Families |
|---|---|
| `sic_4h_n`, `sic_4h_p`, `sic_4h_channel` | `wide_bandgap_semiconductor` |
| `gate_dielectric` | `dielectric`, `high_k_dielectric`, `dielectric_barrier` |
| `gate_material` | `conductor`, `metal`, `elemental_semiconductor`, `wide_bandgap_semiconductor` |
| `contact_material` | `conductor`, `metal`, `wide_bandgap_semiconductor`, `elemental_semiconductor` |

Additionally, any assignment of a dielectric family (`dielectric`, `high_k_dielectric`, `dielectric_barrier`) to a region with `role == "semiconductor"` raises a `ValueError` (`400 BAD_REQUEST` via API).

## 4. API Endpoints

- `GET /api/v1/library/materials` & `GET /api/v1/library/materials/search`
- `GET /api/v1/library/materials/{material_id}` & `/properties`
- `POST /api/v1/materials` & `PUT /api/v1/materials/{material_id}`
- `POST /api/v1/materials/{material_id}/properties` (validates against `material-property.schema.json`)
- `POST /api/v1/designs/{design_id}/materials/assign` (enforces slot & role compatibility and creates a design version snapshot)
