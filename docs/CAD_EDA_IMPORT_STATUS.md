# CAD / EDA Design Import Adapter Audit & Security Status

**Modules:** `backend/aimed_library/importers/base.py`, `adapters.py`, `import_service.py`, `routes/import_routes.py`

## 1. Environment & Dependency Audit (`.venv`, Python 3.12.10 Windows)

| Candidate Package | Formats | Installed in `.venv` | Windows / License / Dependency Assessment |
|---|---|---|---|
| Python stdlib `xml.etree.ElementTree` + `struct` | `.svg`, `.png`, `.jpg`/`.jpeg`, `.pdf` | **Yes (stdlib)** | Active; reference-only schematic/raster parsing (`physical_scale_defined=False`) |
| Native ASCII parser (`GmshMshAdapter`) | `.msh` (Gmsh ASCII v2/v4) | **Yes (native Python)** | Active for ASCII `.msh`; binary `.msh` cleanly returns `adapter_unavailable` |
| `ezdxf` | `.dxf` | No (`False`) | Pure Python (MIT); omitted to avoid unneeded install churn; returns `adapter_unavailable` honestly |
| `gdstk` / `klayout` | `.gds`, `.oas`, `.cif`, `.lef`, `.def` | No (`False`) | Native C++ / Qt-free wheel dependencies (`BSL-1.0` / `GPL-3.0`); returns `adapter_unavailable` |
| `gmsh` / `OCP` / `meshio` | `.step`, `.stp`, `.iges`, `.igs`, binary `.msh` | No (`False`) | Heavy OpenCASCADE native binaries (`LGPL` / `Apache-2.0`); returns `adapter_unavailable` |
| `shapely` | 2D polygon checks | No (`False`) | Covered natively in pure Python by `validators/geometry_validator.py` |

## 2. Staged Workflow & API Routes

```text
POST /api/v1/imports/upload          (upload + security checks + inspect/parse)
  -> GET /api/v1/imports/{job_id}    (preview parsed nodes/shapes or adapter_unavailable)
  -> PUT /api/v1/imports/{job_id}/mapping   (supply positive unit_scale, layer_map, design_level)
  -> POST /api/v1/imports/{job_id}/finalize (create unverified UserDeviceDesign draft; blocks 422 if adapter_unavailable)
```

## 3. Verified Security Controls
- Path-traversal filename sanitization (`../../etc/passwd.svg` -> HTTP `400`).
- Upload size cap (`BackendConfig.max_upload_bytes` / `AIMED_MAX_UPLOAD_BYTES`) and empty-file rejection (`400`).
- Extension allowlist (`.exe` rejected `400`), SVG XSS stripping (`<script>`, `on*`, unsafe `href`), raster/PDF magic-header checks, malformed `.msh` rejection (`400`), and owner-isolated storage (`403` cross-user access).
- Imported layouts never skip directly to `solver_ready=True`; they require explicit unit scale, layer-to-region mapping, material assignment, doping, and boundary conditions.
