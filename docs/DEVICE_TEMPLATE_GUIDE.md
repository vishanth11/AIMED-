# Device Template Guide & 4H-SiC Planar MOSFET Reference

## 1. Immutable Templates vs. User Clones
- All 36 templates from `catalog/device_catalog.json` are cached read-only and mirrored in `device_templates`.
- Cloning via `POST /api/v1/designs/from-template/{template_id}` (`CloningService`) deep-copies structure, slots, physics, couplings, and normalized starter blueprint while preserving `null` dimensions and setting `evidence_status: "user_defined_unverified"` and `solver_ready: false`.

## 2. Flagship `sic_planar_mosfet` Regions, Terminals & Parameters
- **Regions (9 base + repaired `body_contact`)**: `source`, `n_source`, `p_body`, `channel`, `oxide`, `gate`, `n_drift`, `substrate`, `drain`, plus `body_contact` via `repair-sic`.
- **Terminals (4)**: `gate`, `source`, `drain`, `body`.
- **Catalog Geometry Parameters**: `cell_pitch_um`, `gate_length_um`, `oxide_thickness_nm`, `p_body_depth_um`, `drift_thickness_um`, `drift_doping_cm3`.
- **Extended Parameters (`EXTENDED_SIC_PARAMETERS`)**: `device_width_um`, `source_depth_um`, `source_width_um`, `p_body_width_um`, `p_body_doping_cm3`, `n_source_doping_cm3`, `n_substrate_doping_cm3`, `substrate_thickness_um`, `gate_thickness_um`, `contact_width_um`, `gate_to_source_spacing_um` (all initialized `null`).

## 3. Schematic Blueprint Repair (`POST /api/v1/designs/{design_id}/geometry/repair-sic`)
The starter blueprint omits a shape for `channel`, lacks a `body_contact` shape, misaligns all 4 `terminal_anchors`, and uses normalized `1000x700` coordinates. `GeometryService.repair_sic_mosfet_blueprint()` adds `channel-10` and `body_contact-11`, aligns terminal anchors to contact geometry, and converts coordinates to `um` **only** when the user provides `physical_width_um` and `physical_height_um`.
