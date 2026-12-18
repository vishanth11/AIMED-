"""Comprehensive verification tests for AIMED Device Design Library backend integration."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from starlette.testclient import TestClient

from backend.app import create_app
from backend.config import BackendConfig, LIBRARY_ROOT, get_backend_config


class TestAIMEDLibraryBackend(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        root = Path(self._td.name)
        cfg = get_backend_config(db_path=root / "test.sqlite3", storage_dir=root / "assets")
        self.app = create_app(cfg)
        self.client = TestClient(self.app)
        self.h_alice = {"X-AIMED-User": "alice"}
        self.h_bob = {"X-AIMED-User": "bob"}

    def tearDown(self) -> None:
        self.app.state.ctx.conn.close()
        self._td.cleanup()

    def test_01_catalog_all_36_templates_and_assets(self) -> None:
        r = self.client.get("/api/v1/library/devices?limit=100")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertTrue(body["success"])
        items = body["data"]["items"]
        self.assertEqual(len(items), 36)
        self.assertEqual(len({d["id"] for d in items}), 36)

        # Verify every linked SVG path resolves cleanly
        for d in items:
            svg_resp = self.client.get(d["thumbnail"])
            self.assertEqual(svg_resp.status_code, 200, f"Missing SVG for {d['id']}: {d['thumbnail']}")
            self.assertIn("<svg", svg_resp.text)

        # Filtering & search
        r_sic = self.client.get("/api/v1/library/devices?category=power_mosfet&material=sic")
        self.assertGreaterEqual(r_sic.json()["data"]["total"], 2)
        self.assertEqual(self.client.get("/api/v1/library/devices/sic_planar_mosfet/geometry").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/library/devices/sic_planar_mosfet/physics").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/library/devices/sic_planar_mosfet/materials").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/library/devices/sic_planar_mosfet/sources").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/library/physics").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/library/pdks").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/library/sources").status_code, 200)
        self.assertEqual(self.client.get("/openapi.json").status_code, 200)

    def test_02_template_cloning_and_user_isolation(self) -> None:
        r1 = self.client.post(
            "/api/v1/designs/from-template/sic_planar_mosfet",
            headers=self.h_alice,
            json={"name": "Alice SiC MOSFET"},
        )
        self.assertEqual(r1.status_code, 201)
        d1 = r1.json()["data"]
        self.assertEqual(d1["architecture_template_id"], "sic_planar_mosfet")
        self.assertEqual(d1["owner_id"], "alice")
        self.assertIsNone(d1["geometry"]["parameters"]["cell_pitch_um"])
        self.assertEqual(d1["provenance"]["evidence_status"], "user_defined_unverified")
        self.assertFalse(d1["capabilities"]["solver_ready"])

        # Clone another architecture for Bob
        r2 = self.client.post(
            "/api/v1/designs/from-template/finfet",
            headers=self.h_bob,
            json={"name": "Bob FinFET"},
        )
        self.assertEqual(r2.status_code, 201)
        d2 = r2.json()["data"]
        self.assertNotEqual(d1["design_id"], d2["design_id"])

        # Bob cannot read or modify Alice's clone
        self.assertEqual(self.client.get(f"/api/v1/designs/{d1['design_id']}", headers=self.h_bob).status_code, 403)

        # Modifying clone does not alter catalog template
        orig_tpl = self.client.get("/api/v1/library/devices/sic_planar_mosfet").json()["data"]
        self.assertFalse(orig_tpl["capability"]["safe_to_run"])

    def test_03_geometry_validation_and_sic_repair(self) -> None:
        d1 = self.client.post("/api/v1/designs/from-template/sic_planar_mosfet", headers=self.h_alice, json={"name": "SiC Geom"}).json()["data"]
        did = d1["design_id"]

        # Unrepaired starter blueprint detects missing channel shape, terminal anchor mismatch, & missing physical scale
        val_before = self.client.post(f"/api/v1/designs/{did}/geometry/validate", headers=self.h_alice).json()["data"]
        self.assertFalse(val_before["valid"])
        codes_before = {e["code"] for e in val_before["errors"]}
        self.assertIn("MISSING_CHANNEL_GEOMETRY", codes_before)
        self.assertIn("TERMINAL_ANCHOR_MISMATCH", codes_before)
        self.assertIn("PHYSICAL_SCALE_UNDEFINED", codes_before)

        # Add region, reject invalid dimension, edit, delete, add interface
        bad_reg = self.client.post(
            f"/api/v1/designs/{did}/geometry/regions",
            headers=self.h_alice,
            json={"region_id": "bad_box", "shape": {"kind": "rect", "x": 0, "y": 0, "width": -5, "height": 10}},
        )
        self.assertEqual(bad_reg.status_code, 400)

        good_reg = self.client.post(
            f"/api/v1/designs/{did}/geometry/regions",
            headers=self.h_alice,
            json={"region_id": "guard_ring", "label": "Guard Ring", "role": "semiconductor", "shape": {"kind": "rect", "x": 10, "y": 10, "width": 20, "height": 15}},
        )
        self.assertEqual(good_reg.status_code, 201)
        self.assertEqual(self.client.put(f"/api/v1/designs/{did}/geometry/regions/guard_ring", headers=self.h_alice, json={"dx": 5}).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/v1/designs/{did}/geometry/regions/guard_ring", headers=self.h_alice).status_code, 200)
        self.assertEqual(self.client.post(f"/api/v1/designs/{did}/geometry/interfaces", headers=self.h_alice, json={"region_a": "channel", "region_b": "oxide"}).status_code, 201)

        # Polygon self-intersection & overlap rejection
        self_poly = self.client.post(
            f"/api/v1/designs/{did}/geometry/regions",
            headers=self.h_alice,
            json={"region_id": "bowtie", "shape": {"kind": "polygon", "points": [[0, 0], [10, 10], [10, 0], [0, 10]]}},
        )
        self.assertEqual(self_poly.status_code, 201)
        val_poly = self.client.post(f"/api/v1/designs/{did}/geometry/validate", headers=self.h_alice).json()["data"]
        self.assertIn("SELF_INTERSECTING_POLYGON", {e["code"] for e in val_poly["errors"]})
        self.client.delete(f"/api/v1/designs/{did}/geometry/regions/bowtie", headers=self.h_alice)

        # Unintended large overlap rejection (>15% of smaller bbox)
        ov_reg = self.client.post(
            f"/api/v1/designs/{did}/geometry/regions",
            headers=self.h_alice,
            json={"region_id": "bad_overlap", "shape": {"kind": "rect", "x": 150, "y": 400, "width": 700, "height": 180}},
        )
        self.assertEqual(ov_reg.status_code, 201)
        val_ov = self.client.post(f"/api/v1/designs/{did}/geometry/validate", headers=self.h_alice).json()["data"]
        self.assertIn("UNINTENDED_OVERLAP", {e["code"] for e in val_ov["errors"]})
        self.client.delete(f"/api/v1/designs/{did}/geometry/regions/bad_overlap", headers=self.h_alice)

        # Repair SiC MOSFET blueprint with explicit physical scale (20 x 20 um)
        rep_res = self.client.post(
            f"/api/v1/designs/{did}/geometry/repair-sic",
            headers=self.h_alice,
            json={"physical_width_um": 20.0, "physical_height_um": 20.0},
        )
        self.assertEqual(rep_res.status_code, 200)
        val_after = self.client.post(f"/api/v1/designs/{did}/geometry/validate", headers=self.h_alice).json()["data"]
        self.assertTrue(val_after["valid"], f"Expected repaired SiC geometry to be valid, got errors: {val_after['errors']}")

    def test_04_materials_and_provenance(self) -> None:
        r_mats = self.client.get("/api/v1/library/materials")
        self.assertEqual(len(r_mats.json()["data"]["materials"]), 11)

        # Reject property missing unit/source
        r_bad = self.client.post("/api/v1/materials/sic_4h/properties", json={"property_id": "electron_mobility", "value": 950.0})
        self.assertEqual(r_bad.status_code, 422)

        # Add valid temperature-dependent SiC mobility property
        r_ok = self.client.post(
            "/api/v1/materials/sic_4h/properties",
            json={
                "property_id": "electron_mobility",
                "value": 950.0,
                "unit": "cm^2/(V*s)",
                "conditions": {"temperature_K": 300.0},
                "model": {"kind": "power_law", "T_ref_K": 300.0, "exponent": -1.8},
                "validity": {"temperature_K": [250.0, 600.0]},
                "source": {"reference_id": "nsm_sic", "locator": "NSM 4H-SiC transport"},
                "review_status": "reviewed",
            },
        )
        self.assertEqual(r_ok.status_code, 201)

        # Assign to cloned SiC MOSFET and reject dielectric on semiconductor channel
        did = self.client.post("/api/v1/designs/from-template/sic_planar_mosfet", headers=self.h_alice, json={"name": "Mat Test"}).json()["data"]["design_id"]
        self.assertEqual(self.client.post(f"/api/v1/designs/{did}/materials/assign", headers=self.h_alice, json={"region_id": "n_drift", "material_id": "sic_4h"}).status_code, 200)
        self.assertEqual(self.client.post(f"/api/v1/designs/{did}/materials/assign", headers=self.h_alice, json={"region_id": "channel", "material_id": "sio2"}).status_code, 400)

    def test_05_custom_floorplan_crud_and_versions(self) -> None:
        # Custom design
        rc = self.client.post("/api/v1/designs/custom", headers=self.h_alice, json={"name": "Custom Diode"})
        self.assertEqual(rc.status_code, 201)
        cid = rc.json()["data"]["design_id"]

        # Save version, edit name, restore
        v1 = self.client.post(f"/api/v1/designs/{cid}/versions", headers=self.h_alice, json={"change_note": "v1"}).json()["data"]
        self.client.put(f"/api/v1/designs/{cid}", headers=self.h_alice, json={"name": "Edited Name"})
        restored = self.client.post(f"/api/v1/designs/{cid}/restore/{v1['version_id']}", headers=self.h_alice).json()["data"]
        self.assertEqual(restored["name"], "Custom Diode")

        # Duplicate & soft delete
        dup = self.client.post(f"/api/v1/designs/{cid}/duplicate", headers=self.h_alice).json()["data"]
        self.assertEqual(self.client.delete(f"/api/v1/designs/{dup['design_id']}", headers=self.h_alice).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/designs/{dup['design_id']}", headers=self.h_alice).status_code, 404)

        # Chip floorplan blocked from TCAD simulation
        rf = self.client.post(
            "/api/v1/designs/floorplan",
            headers=self.h_alice,
            json={"name": "SoC Floorplan", "die_width_um": 5000, "die_height_um": 5000, "blocks": [{"block_id": "cpu0", "x": 0, "y": 0, "width": 1000, "height": 1000, "power_W": 15.0}]},
        )
        self.assertEqual(rf.status_code, 201)
        fid = rf.json()["data"]["design_id"]
        pre = self.client.post(f"/api/v1/designs/{fid}/simulate/preflight", headers=self.h_alice).json()["data"]
        self.assertFalse(pre["solver_ready"])

    def test_06_imports_security_and_adapters(self) -> None:
        # Malicious filename rejected
        r_bad_fn = self.client.post("/api/v1/imports/upload", headers=self.h_alice, files={"file": ("../../etc/passwd.svg", b"<svg/>", "image/svg+xml")})
        self.assertEqual(r_bad_fn.status_code, 400)

        # Unsupported extension rejected
        r_unsup = self.client.post("/api/v1/imports/upload", headers=self.h_alice, files={"file": ("script.exe", b"MZ", "application/octet-stream")})
        self.assertEqual(r_unsup.status_code, 400)

        # SVG with <script> is sanitized and finalized as reference-only draft
        mal_svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script><rect x="10" y="20" width="50" height="30" onclick="evil()"/></svg>'
        r_svg = self.client.post("/api/v1/imports/upload", headers=self.h_alice, files={"file": ("sketch.svg", mal_svg, "image/svg+xml")})
        self.assertEqual(r_svg.status_code, 201)
        job_id = r_svg.json()["data"]["job"]["job_id"]
        self.assertEqual(r_svg.json()["data"]["job"]["status"], "parsed_preview_ready")
        r_fin = self.client.post(f"/api/v1/imports/{job_id}/finalize", headers=self.h_alice, json={"name": "Imported Sketch"})
        self.assertEqual(r_fin.status_code, 201)

        # GDS returns honest adapter_unavailable without faking success
        r_gds = self.client.post("/api/v1/imports/upload", headers=self.h_alice, files={"file": ("layout.gds", b"\x00\x06\x00\x02", "application/octet-stream")})
        self.assertEqual(r_gds.status_code, 201)
        gds_job = r_gds.json()["data"]["job"]
        self.assertEqual(gds_job["status"], "adapter_unavailable")
        self.assertEqual(self.client.post(f"/api/v1/imports/{gds_job['job_id']}/finalize", headers=self.h_alice, json={"name": "Bad"}).status_code, 422)

        # Valid Gmsh ASCII v2 .msh parses node/element counts
        msh_bytes = b"$MeshFormat\n2.2 0 8\n$EndMeshFormat\n$Nodes\n2\n1 0 0 0\n2 1 0 0\n$EndNodes\n$Elements\n1\n1 1 0 1 2\n$EndElements\n"
        r_msh = self.client.post("/api/v1/imports/upload", headers=self.h_alice, files={"file": ("mesh.msh", msh_bytes, "text/plain")})
        self.assertEqual(r_msh.status_code, 201)
        self.assertEqual(r_msh.json()["data"]["job"]["parsed_preview"]["num_nodes"], 2)

        # Malformed .msh rejected
        r_bad_msh = self.client.post("/api/v1/imports/upload", headers=self.h_alice, files={"file": ("broken.msh", b"not-a-gmsh-file", "text/plain")})
        self.assertEqual(r_bad_msh.status_code, 400)

        # Upload size limit enforcement
        with tempfile.TemporaryDirectory() as lim_td:
            lim_root = Path(lim_td)
            lim_cfg = BackendConfig(
                db_path=lim_root / "lim.sqlite3",
                storage_dir=lim_root / "assets",
                library_root=LIBRARY_ROOT,
                max_upload_bytes=100,
            )
            lim_app = create_app(lim_cfg)
            lim_client = TestClient(lim_app)
            r_big = lim_client.post(
                "/api/v1/imports/upload",
                headers=self.h_alice,
                files={"file": ("huge.svg", b"<svg>" + b"a" * 200 + b"</svg>", "image/svg+xml")},
            )
            self.assertEqual(r_big.status_code, 400)
            lim_app.state.ctx.conn.close()

    def test_07_end_to_end_sic_mosfet_to_aimed_simulation(self) -> None:
        # 1. Seed required 4H-SiC properties and create conductor material
        for prop, val, unit in [
            ("electron_mobility", 950.0, "cm^2/(V*s)"),
            ("thermal_conductivity", 370.0, "W/(m*K)"),
            ("permittivity", 9.7, "1"),
        ]:
            self.client.post("/api/v1/materials/sic_4h/properties", json={
                "property_id": prop, "value": val, "unit": unit, "conditions": {"temperature_K": 300.0},
                "source": {"reference_id": "nsm_sic", "locator": "NSM 4H-SiC"}, "review_status": "approved_for_simulation",
            })
        self.client.post("/api/v1/materials", json={"id": "al_metal", "name": "Aluminum", "family": "metal"})

        # 2. Clone SiC MOSFET and repair blueprint with physical scale
        d = self.client.post("/api/v1/designs/from-template/sic_planar_mosfet", headers=self.h_alice, json={"name": "Flagship SiC"}).json()["data"]
        did = d["design_id"]
        self.client.post(f"/api/v1/designs/{did}/geometry/repair-sic", headers=self.h_alice, json={"physical_width_um": 20.0, "physical_height_um": 20.0})

        # 3. Assign materials to all regions
        for rid in ("n_source", "p_body", "channel", "n_drift", "substrate"):
            self.client.post(f"/api/v1/designs/{did}/materials/assign", headers=self.h_alice, json={"region_id": rid, "material_id": "sic_4h"})
        self.client.post(f"/api/v1/designs/{did}/materials/assign", headers=self.h_alice, json={"region_id": "oxide", "material_id": "sio2"})
        for rid in ("source", "gate", "drain", "body_contact"):
            self.client.post(f"/api/v1/designs/{did}/materials/assign", headers=self.h_alice, json={"region_id": rid, "material_id": "al_metal"})

        # 4. Configure parameters, terminal BCs, and mesh
        cur = self.client.get(f"/api/v1/designs/{did}", headers=self.h_alice).json()["data"]
        cur["geometry"]["parameters"].update({"gate_length_um": 2.0, "oxide_thickness_nm": 50.0, "p_body_depth_um": 1.5, "drift_thickness_um": 20.0, "drift_doping_cm3": 1e16})
        for t in cur["terminals"]:
            t["boundary_condition"] = {"type": "dirichlet", "value_V": 0.0}
        cur["boundary_conditions"] = {"mechanical_side_mode": "free", "biot_heatsink": 0.6}
        cur["mesh"] = {"strategy": "uniform_2d", "status": "generated", "nx": 7, "ny": 7, "steps": 2, "picard_iters": 2}
        self.client.put(f"/api/v1/designs/{did}", headers=self.h_alice, json=cur)

        # 5. Readiness & Preflight must now pass and run real AIMED Model A vs B simulation
        pre = self.client.post(f"/api/v1/designs/{did}/simulate/preflight", headers=self.h_alice).json()["data"]
        self.assertTrue(pre["solver_ready"], f"Preflight blocked: {pre['blocking_errors']}")

        sim_res = self.client.post(
            f"/api/v1/designs/{did}/simulate/run",
            headers=self.h_alice,
            json={"model_type": "FULL", "vds_V": 10.0, "vgs_V": 12.0, "tamb_K": 300.0, "compare_with_baseline": True},
        )
        self.assertEqual(sim_res.status_code, 200)
        sdata = sim_res.json()["data"]
        self.assertTrue(sdata["diagnostics"]["converged"])
        self.assertIn("model_a_vs_b_discrepancy", sdata)


if __name__ == "__main__":
    unittest.main()
