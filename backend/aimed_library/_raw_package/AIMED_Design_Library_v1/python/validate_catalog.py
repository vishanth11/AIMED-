"""Structural sanity checks for the catalog (no solver validation implied)."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
cat=json.loads((ROOT/"catalog/device_catalog.json").read_text())
ids=[x["id"] for x in cat["designs"]]
assert len(ids)==len(set(ids)), "duplicate design IDs"
assert cat["counts"]["templates"]==len(ids)
for d in cat["designs"]:
    assert d.get("name") and d.get("design_level")
    assert "capability" in d and "safe_to_run" in d["capability"]
    assert d["capability"]["solver_status"]=="not_integrated_or_validated"
    assert d.get("sources") is not None
mat=json.loads((ROOT/"catalog/material_catalog.json").read_text())
assert len({m["id"] for m in mat["materials"]})==len(mat["materials"])
print(f"Catalog structure OK: {len(ids)} templates, {len(mat['materials'])} materials")
print("Note: this checks metadata integrity only, not geometry, physics, solver, or experimental validity.")
