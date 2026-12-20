# Multi-Device Capability Registry & Solver Adapter Roadmap

**Modules:** `backend/aimed_library/services/solver_registry.py`, `routes/catalog_routes.py` (`GET /api/v1/library/devices/{device_id}/capabilities`)

## 1. 11 Independent Capability Dimensions (All 36 Catalog Templates)

Every catalog template and `UserDeviceDesign` independently exposes all 11 booleans in `compute_device_capabilities()`:

1. `documented`
2. `geometry_editable`
3. `materials_configurable`
4. `physics_defined`
5. `boundary_conditions_configurable`
6. `import_supported`
7. `mesh_supported`
8. `solver_adapter_implemented`
9. `numerically_verified`
10. `experimentally_validated`
11. `equation_discovery_supported`

Currently, **1 of 36** templates (`sic_planar_mosfet` at `design_level="device"`) returns `solver_adapter_implemented = True` (`SiCPlanarMOSFETSolverAdapter` -> `aimed_2d_sic_mosfet_v1`). The remaining **35** templates are routed to `UnsupportedDeviceSolverAdapter` and blocked cleanly with explicit domain explanations before solver execution.

## 2. Prioritized Future Solver Adapter Roadmap

1. **4H-SiC Planar MOSFET (`sic_planar_mosfet`)** — *Implemented & Verified (2D drift-conduction + Joule thermal + plane-strain thermoelasticity).*
2. **Silicon Planar MOSFET (`planar_mosfet`)** — Parameterized Si mobility/thermal calibration over 2D rectangular drift-conduction adapter.
3. **SiC Trench UMOSFET (`trench_mosfet`) & Vertical DMOS (`sic_vertical_mosfet`)** — Non-planar recessed trench gate geometry & anisotropic 4H-SiC crystal channel orientation.
4. **PIN Diode (`pin_diode`) & Schottky Diode (`schottky_diode`)** — Ambipolar carrier continuity and thermionic-emission barrier boundary conditions.
5. **IGBT (`igbt`)** — Bipolar collector hole-injection conductivity modulation solver.
6. **GaN HEMT (`gan_hemt`)** — AlGaN/GaN spontaneous + piezoelectric polarization 2DEG sheet charge model.
7. **FinFET (`finfet`) & GAA Nanosheet (`gaa_nanosheet`)** — Separate 3D multi-gate electrostatic & quantum-confinement physics modules (incompatible with 2D continuum approximation).
8. **Emerging Memory Families (Isolated Domain Modules Required):**
   - `stt_mram_mtj`: Landau-Lifshitz-Gilbert spin-transfer torque & magnetic tunnel magnetoresistance.
   - `reram_cell`: Ionic oxygen-vacancy migration & conductive filament kinetics.
   - `feram_mfm`: Landau-Khalatnikov ferroelectric polarization switching.
   - Chip / package architectures (`cpu`, `gpu`, `chiplet`, `3d_ic`): Compact thermal resistance network & floorplan power map (blocked from device PDE solver).
