# AIMED Modular Design Import Pipeline

**Modules:** `backend/aimed_library/importers/base.py`, `adapters.py`, `import_service.py`  
**Routes:** `backend/aimed_library/routes/import_routes.py`

## 1. Staged Workflow

`ImportService` enforces a staged workflow rather than blind upload-to-simulation conversion:

```text
UPLOAD_INIT -> VALIDATING -> PARSING -> PREVIEW (parsed_preview_ready | adapter_unavailable | failed)
   -> MAPPING (PUT /api/v1/imports/{job_id}/mapping)
   -> FINALIZE (POST /api/v1/imports/{job_id}/finalize -> creates editable UserDeviceDesign)
```

- `POST /api/v1/imports/upload` — Multipart upload, security check, storage, inspect/parse, creates `DeviceDesignAsset` + `ImportJob`
- `GET /api/v1/imports/{job_id}` — Poll job status, warnings, errors, and parsed preview
- `PUT /api/v1/imports/{job_id}/mapping` — Supply explicit `unit_scale`, `physical_width_um`, `physical_height_um`, `layer_map`, or `design_level`
- `POST /api/v1/imports/{job_id}/finalize` — Rejects `adapter_unavailable` or `failed` jobs (`422`); otherwise produces an editable `UserDeviceDesign` linked to the imported asset

## 2. Security Controls (`base.py` & `import_service.py`)

1. **Filename Sanitization:** `sanitize_filename()` strips directory paths (`Path(raw).name`), rejects `..`, control chars, empty names, and constrains safe characters.
2. **Path Traversal Protection:** Resolved storage destination is verified to reside inside the user's upload directory (`user_dir in dest.parents`).
3. **Upload Size Cap:** Configured via `BackendConfig.max_upload_bytes` (`AIMED_MAX_UPLOAD_BYTES`, default `10 MB`); empty (`0`-byte) or oversized uploads raise `ImportSecurityError` (`400`).
4. **Extension Whitelist:** Only `SUPPORTED_FORMATS` (`svg`, `png`, `jpg`, `jpeg`, `pdf`, `msh`, `gds`, `gds2`, `oas`, `oasis`, `dxf`, `cif`, `lef`, `def`, `step`, `stp`, `iges`, `igs`) are accepted; binaries like `.exe` are rejected (`400`).
5. **SVG XML Sanitization:** `sanitize_svg_content()` strips forbidden elements (`script`, `foreignObject`, `iframe`, `object`, `embed`, `link`), strips `on*` event attributes, rejects unsafe `javascript:`/`data:` `href` values, and re-serializes cleanly under the SVG namespace.
6. **Magic-Header Validation:** `RasterPdfReferenceAdapter` checks `%PDF-`, `\x89PNG\r\n\x1a\n`, and `\xff\xd8` headers.

## 3. Installed vs. Unavailable Adapters

| Format Group | Adapter Class | Behavior in Current Environment |
|---|---|---|
| `svg` | `SvgReferenceAdapter` | Active — sanitizes XML, extracts `<rect>` shapes as `reference_only` normalized schematic (`physical_scale_defined: false`). |
| `png`, `jpg`, `jpeg`, `pdf` | `RasterPdfReferenceAdapter` | Active — verifies magic headers (and PNG pixel width/height), flags as `reference_only` requiring manual vectorization. |
| `msh` (Gmsh ASCII v2/v4) | `GmshMshAdapter` | Active for ASCII — validates `$MeshFormat` and counts `$Nodes` & `$Elements`. Binary `.msh` returns `adapter_unavailable` (`gmsh`/`meshio` not installed). |
| `gds`, `gds2`, `oas`, `oasis`, `dxf`, `cif`, `lef`, `def`, `step`, `stp`, `iges`, `igs` | `LayoutCadUnavailableAdapter` | Honest `status: "adapter_unavailable"` reporting missing `klayout`/`gdstk`/`ezdxf`/`gmsh`/`OCP`; never fabricates parsed layout geometry and blocks `/finalize` (`422`). |
