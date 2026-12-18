# AIMED Device Design Library v1.0.0

**Created:** 18 December 2026  
**Purpose:** A frontend-ready starter catalog for semiconductor device, memory, chip and package design templates.

## What is included

- `catalog/device_catalog.json` — 36 architecture templates with descriptions, structure regions/blocks, terminals, geometry input fields, physics domains, coupling candidates, discovery targets, source references, and capability status.
- `catalog/material_catalog.json` — material families and required property groups. Numeric values are intentionally not invented or pre-filled.
- `catalog/physics_catalog.json` — physics modules and their prerequisites.
- `catalog/pdk_catalog.json` — references to open PDK platforms (not bundled PDK contents).
- `catalog/source_register.json` — research/source registry.
- `schemas/` — JSON schemas for device designs and material-property records.
- `examples/` — unparameterized 4H-SiC MOSFET and blank custom-design records.
- `frontend/` — TypeScript contracts and UI/Add Design integration specification.
- `python/` — minimal catalog loader, template clone helper and structural checks.
- `assets/svg/` — schematic thumbnails and normalized editable geometry blueprints for every template; previews are explicitly not to scale and contain no fabrication dimensions.

## Design levels are intentionally separated

1. **Device cross-section**: MOSFET, diode, BJT, HEMT, IGBT, etc. Used for semiconductor physics/TCAD after geometry, doping, materials, contacts, boundary conditions and solver models are supplied.
2. **Memory cell/device**: SRAM, DRAM, Flash, MRAM, ReRAM, FeRAM. Requires specialized circuit/device physics; not all are conventional drift-diffusion problems.
3. **Chip floorplan**: CPU, GPU, NPU, FPGA, ASIC and SoC. These are block-level/system models, not transistor cross-sections.
4. **Package/integration**: monolithic, chiplet, 2.5D, 3D stacked and heterogeneous integration. Requires interconnect, package and multi-die thermal/mechanical models.

## Critical limitation

This is an **architecture and metadata library**, not a full TCAD database, not a collection of foundry-qualified masks, and not a set of validated commercial chip designs. The schematic SVGs are conceptual previews only. The parameter fields have `null` defaults where sourced dimensions or physical data must be provided. Do not fabricate values to make a template appear complete.

A built-in template can be selected and cloned immediately for editing. It becomes simulation-ready only after its geometry, materials, doping, physics, terminals, boundary conditions, mesh, solver adapter and benchmark evidence pass the AIMED validation gates.

## Why there are two design workflows

- **TCAD/device workflow:** create/import a 1D/2D/3D device cross-section, map physical regions and materials, define doping/contacts, mesh, solve PDEs.
- **IC/PDK workflow:** import or create a GDS/OASIS/LEF/DEF-style mask/layout, map layers to a process/PDK and cell library, then use an EDA flow for circuit/physical implementation. A layout alone is not a TCAD structure.

## Import formats and adapters

- KLayout documentation lists OASIS, GDS2, DXF, CIF and LEF/DEF among formats it can load. The available subset depends on the installed KLayout build and import options.
- Gmsh/OpenCASCADE can import STEP/IGES geometry and generate 1D/2D/3D meshes.
- Mesh formats should be routed through meshio only where the specific format and element/physical-group semantics are preserved.
- SVG/PNG/JPEG are reference material, not trusted geometry. Raster-to-CAD must be a user-reviewed reconstruction step.

## Research basis and tool choices

- DEVSIM is a finite-volume semiconductor PDE simulator with Python/Tcl scripting, user-defined PDEs, DC/AC/transient analyses and 1D/2D/3D support. Its documentation includes diode examples (including 1D/2D/3D and Gmsh) and links to BJT and 3D MOSFET examples. This is a reference solver, not yet integrated into this package.
- Gmsh provides CAD import via OpenCASCADE, geometry operations and finite-element mesh generation.
- KLayout supports chip layout inspection and conversion workflows.
- NSM Archive provides a property-reference index for SiC; actual numeric values must be pulled from underlying references and condition-checked.
- Materials Project can supplement computational material records, but calculated bulk properties must not be blindly substituted for measured device transport parameters.
- Public PDK references include SKY130, GF180MCU and IHP SG13G2/SG13CMOS5L. Current public documentation labels SKY130/GF180 as experimental preview/alpha and IHP SG13G2 as early access, SG13CMOS5L preview. Confirm current status and license notices at the source before use.

## Frontend integration

Read `frontend/INTEGRATION_CONTRACT.md` and `frontend/ADD_DESIGN_UI_SPEC.md`. Recommended navigation:

- Device Library
- Device Detail
- My Designs
- Add Design
- Import Design
- PDK References

The Add Design wizard should support: clone a template (including its normalized starter geometry); draw from scratch; import CAD/layout/mesh; or create a chip floorplan. Every path saves a user-owned draft without mutating the shared built-in catalog.

## Quick test

```bash
python python/validate_catalog.py
```

## Load from Python

```python
from python.library import load_devices, search_devices, clone_template

devices = load_devices()
print(len(devices))
print([d["name"] for d in search_devices("SiC")])
draft = clone_template("sic_planar_mosfet", "my-sic-001", "My SiC device")
```

## Suggested next implementation phase

1. Implement gallery and design detail pages from the JSON catalog.
2. Implement Add Design wizard and immutable template cloning.
3. Implement SVG schematic editor first; add dimensioned 2D cross-section editing next.
4. Implement import adapters for KLayout (GDS/OASIS/DXF/LEF/DEF) and Gmsh (STEP/IGES/mesh) with explicit layer/region/material mapping.
5. Integrate one 2D semiconductor solver path and validate a diode benchmark before enabling the first simulation-ready badges.
6. Complete the 4H-SiC MOSFET profile with cited properties and a chosen material/device model; do not claim experimental validation without independent data.

## Sources

See `catalog/source_register.json` for URLs and intended use. Key references:

- DEVSIM: https://devsim.org/introduction.html and https://devsim.net/examples.html
- Gmsh: https://gmsh.info/doc/texinfo/gmsh.html
- KLayout: https://www.klayout.org/downloads/master/doc-qt5/manual/loading.html
- NSM SiC archive: https://matprop.ru/SiC
- SkyWater SKY130: https://skywater-pdk.readthedocs.io/en/main/
- GF180MCU: https://github.com/google/gf180mcu-pdk
- IHP Open PDK: https://www.ihp-microelectronics.com/services/research-and-prototyping-service/open-source-design-enablement
- OpenROAD: https://openroad.readthedocs.io/en/latest/
- Materials Project: https://docs.materialsproject.org/
