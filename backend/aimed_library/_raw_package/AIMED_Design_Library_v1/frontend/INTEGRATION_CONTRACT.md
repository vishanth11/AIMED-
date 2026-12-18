# Frontend integration contract

## 1. Library gallery
Use `catalog/device_catalog.json` as the seed catalog. Render cards with `id`, `name`, `category`, `design_level`, `short_description`, `thumbnail`, `sources`, and `capability`. Add filter chips for: Device, Memory, Chip, Package; material; physics domain; architecture family; and readiness status. Search name, description, tags, and IDs.

## 2. Selecting a built-in template
1. Open the template detail page.
2. Display schematic thumbnail and operating principle.
3. Render `geometry_blueprint.shapes` in the visual editor (normalized coordinates); show regions/blocks, terminal anchors, material slots, geometry parameters, candidate physics, couplings, equation-discovery targets, sources, limitations and capability flags.
4. `Use this design` clones a template into a user-owned draft using `examples/aimed_sic_mosfet_unparameterized.json` as the shape of an instance.
5. Require a name and unique `design_id`; never modify the shared catalog record.

## 3. Add Design entry points
Provide a primary **Add Design** button on the gallery and a secondary **Import Design** button. Offer four paths:
- **Start from a template** — clone any built-in profile, then edit regions and parameters.
- **Draw a new design** — add geometry primitives/layers, assign material slots, terminals and interfaces.
- **Import a layout/CAD/mesh** — upload supported file types; parse and preview before accepting.
- **Create a chip floorplan** — add compute, memory, interconnect, I/O and package blocks.

## 4. Import workflow (must be staged)
`Upload -> identify format -> parse -> preview -> set units/origin -> map layers -> assign semantic roles -> assign materials -> define doping/regions -> define terminals/contacts -> select physics -> set boundary conditions -> mesh -> inspect mesh -> save draft -> validate -> simulation eligibility check`.

Never treat a GDS/OASIS/LEF/DEF mask layout as a ready-to-run semiconductor TCAD structure. A physical layout typically lacks vertical cross-section, process stack, doping, material assignment, contacts, interface models and boundary conditions. Require explicit user mapping and process/PDK context.

Suggested adapters (server side):
- KLayout for GDSII, OASIS, DXF, CIF, LEF/DEF layout inspection/conversion (verify actual build/version and format subset).
- Gmsh/OpenCASCADE for geometry and STEP/IGES import, partitioning and mesh generation.
- meshio for supported mesh interchange formats.
- SVG/PNG/JPEG are reference images only; raster images require manual vectorization/region definition and must never be silently converted into validated geometry.

## 5. Validation gates
- Geometry: closed/non-self-intersecting regions where required, no unintended overlaps/gaps, valid units, valid dimensions, consistent topology.
- Materials: every simulation region has a material or explicitly allowed void/ambient; property records have units, source, conditions and validity range.
- Physics: selected PDEs/constitutive laws compatible with device, dimensions and materials.
- Contacts/BCs: all required terminals and boundaries assigned.
- Mesh: valid elements, refinement at junctions/interfaces/high-field regions, convergence study planned.
- Solver: adapter implemented, compatible equations and parameters, solver tests pass.
- Evidence: status is `user_defined_unverified`, `reviewed`, `numerically_verified` or `experimentally_validated`; never infer validation from upload.

## 6. Frontend readiness badge rules
`CATALOG TEMPLATE` = metadata and schematic only.
`GEOMETRY READY` = geometry populated and geometry checks pass.
`PHYSICS CONFIGURED` = physical equations and required inputs mapped.
`SOLVER READY` = matching solver adapter exists and preflight passes.
`NUMERICALLY VERIFIED` = mesh refinement/convergence and known benchmark tests pass.
`EXPERIMENTALLY VALIDATED` = independent measurement comparison is documented.
`DISCOVERY READY` = identifiability, data design, reference truth or independent evaluation and discovery tests are configured.

These states are separate booleans/derived statuses; do not collapse them into one green check.
