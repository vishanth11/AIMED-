# Add Design Backend Guide

All four UI Add Design workflows are implemented:
1. **Option A — Start from Built-in Template**: `POST /api/v1/designs/from-template/{template_id}` (`CloningService.clone_from_template`).
2. **Option B — Draw Custom Device**: `POST /api/v1/designs/custom` (`DesignService.create_custom_design`) initialized from `examples/blank_custom_design.json`, editable via `/geometry/regions` and `/geometry/interfaces`.
3. **Option C — Import Existing Design**: `POST /api/v1/imports/upload` -> `GET /api/v1/imports/{job_id}` -> `POST /api/v1/imports/{job_id}/finalize` (`ImportService`).
4. **Option D — Create Chip Floorplan**: `POST /api/v1/designs/floorplan` (`DesignService.create_chip_floorplan`) creates `design_level="chip"`, `dimension="floorplan_2D"` with block power/thermal metadata and is explicitly blocked from TCAD semiconductor simulation preflight.

Every user-owned design supports pagination, search, update (`PUT`), duplicate (`POST .../duplicate`), version snapshots (`GET/POST .../versions`), restore (`POST .../restore/{version_id}`), soft delete (`DELETE`), and strict cross-user ownership (`403 FORBIDDEN`).
