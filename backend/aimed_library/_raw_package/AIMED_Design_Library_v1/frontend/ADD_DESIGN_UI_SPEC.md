# AIMED Device Library UI and Add Design product specification

## Gallery layout
- Header: `Device Design Library`, total template count, `Add Design` CTA.
- Search box and filters: design level, family, material platform, physics domain, readiness, source/PDK.
- Card: thumbnail, name, family, one-line description, level badge, readiness badge, `Details`, `Use design`.
- Tabs: Built-in designs / My designs / Imported / PDK references.

## Detail page
Sections: Overview; Structure; Geometry parameters; Materials; Doping/defects; Terminals & interfaces; Physics; Couplings; Discovery targets; Solver compatibility; References; Limitations; Version history.
A side panel shows `What can I do with this design?` and the exact capabilities available.

## Add Design modal / wizard
Step 1 — Choose method: Template, Draw from scratch, Import file, Create chip floorplan.
Step 2 — Identity: name, category, description, owner/workspace, tags.
Step 3 — Geometry: dimensions (1D/2D/3D/floorplan), units, layers/regions, parametric dimensions.
Step 4 — Materials: map each region to a material record; allow custom materials only with source/evidence fields.
Step 5 — Doping and defects: type, concentration/profile, species, activation and source; fields remain blank if unknown.
Step 6 — Terminals/interfaces: source/drain/gate/base/emitter/collector or custom terminal definitions; contact model and BC.
Step 7 — Physics: select compatible modules and couplings; show unmet prerequisites.
Step 8 — Import mapping (if applicable): filename, file type, database unit, layer map, cell/top-cell choice, transform and preview.
Step 9 — Save as draft; run geometry preflight. A draft can be saved even if not simulation ready.

## Chip-level floorplan editor
Allow block drag/drop for CPU cores, GPU clusters, NPU arrays, SRAM/DRAM macros, I/O, PLL, NoC, memory controller, interposer, chiplet, TSV and package/thermal elements. Each block has area, power profile, thermal model and connection ports. A chip-level floorplan is not a substitute for transistor cross-section.

## User actions
- `Use design`: clone into workspace.
- `Duplicate`: create a branch/version.
- `Edit`: change owned design only.
- `Import`: create an import draft; never overwrite a built-in template.
- `Publish to team library`: only after review, provenance check and permissions.
- `Export`: JSON/YAML configuration, SVG schematic, mesh/CAD/layout asset where supported.

## Permissions and audit
Track owner, created/updated timestamps, file hashes, imported source, license/usage notes, review history and version. Do not redistribute third-party PDK files by default; store source link and user-local installation path/reference unless redistribution rights are confirmed.
