"""Comprehensive verification tests for Geometry-to-Solver, UQ Calibration, Level-3 Ingestion, Capabilities, and Reproducibility."""

from __future__ import annotations

import csv
from pathlib import Path
import tempfile
import unittest
from starlette.testclient import TestClient

from aimed.config import apply_profile, load_config
from aimed.data import generate_dataset
from aimed.uncertainty import (
    classify_calibration_status,
    run_bootstrap_ensemble,
    split_conformal_prediction_calibration,
    wilson_confidence_interval,
)
from aimed.validation import evaluate_real_device_models, ingest_real_measurements
from backend.app import create_app
from backend.config import get_backend_config


class TestHardeningAndVerification(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        root = Path(self._td.name)
        cfg = get_backend_config(db_path=root / "hardening.sqlite3", storage_dir=root / "assets")
        self.app = create_app(cfg)
        self.client = TestClient(self.app)
        self.h = {"X-AIMED-User": "researcher1"}

    def tearDown(self) -> None:
        self.app.state.ctx.conn.close()
        self._td.cleanup()

    def _prepare_valid_sic_design(
        self,
        pitch_um: float = 20.0,
        drift_um: float = 20.0,
        gate_len_um: float = 4.0,
        pbody_um: float = 2.0,
        drift_dop: float = 1e16,
        mobility: float = 950.0,
    ) -> str:
        for prop, val, unit in [
            ("electron_mobility", mobility, "cm^2/(V*s)"),
            ("thermal_conductivity", 370.0, "W/(m*K)"),
            ("permittivity", 9.7, "1"),
        ]:
            self.client.post("/api/v1/materials/sic_4h/properties", json={
                "property_id": prop, "value": val, "unit": unit,
                "conditions": {"temperature_K": 300.0},
                "source": {"reference_id": "nsm_sic", "locator": "NSM 4H-SiC"},
                "review_status": "approved_for_simulation",
            })
        self.client.post("/api/v1/materials", json={"id": "al_metal", "name": "Aluminum", "family": "metal"})
        did = self.client.post(
            "/api/v1/designs/from-template/sic_planar_mosfet",
            headers=self.h,
            json={"name": f"SiC {pitch_um}x{drift_um}"},
        ).json()["data"]["design_id"]
        self.client.post(
            f"/api/v1/designs/{did}/geometry/repair-sic",
            headers=self.h,
            json={"physical_width_um": pitch_um, "physical_height_um": drift_um},
        )
        for rid in ("n_source", "p_body", "channel", "n_drift", "substrate"):
            self.client.post(f"/api/v1/designs/{did}/materials/assign", headers=self.h, json={"region_id": rid, "material_id": "sic_4h"})
        self.client.post(f"/api/v1/designs/{did}/materials/assign", headers=self.h, json={"region_id": "oxide", "material_id": "sio2"})
        for rid in ("source", "gate", "drain", "body_contact"):
            self.client.post(f"/api/v1/designs/{did}/materials/assign", headers=self.h, json={"region_id": rid, "material_id": "al_metal"})

        cur = self.client.get(f"/api/v1/designs/{did}", headers=self.h).json()["data"]
        cur["geometry"]["parameters"].update({
            "cell_pitch_um": pitch_um,
            "drift_thickness_um": drift_um,
            "gate_length_um": gate_len_um,
            "p_body_depth_um": pbody_um,
            "oxide_thickness_nm": 50.0,
            "drift_doping_cm3": drift_dop,
        })
        for t in cur["terminals"]:
            t["boundary_condition"] = {"type": "dirichlet", "value_V": 0.0}
        cur["boundary_conditions"] = {"mechanical_side_mode": "free", "top_traction_MPa": 0.0, "biot_heatsink": 0.6}
        cur["mesh"] = {"strategy": "uniform_2d", "status": "generated", "nx": 7, "ny": 7, "steps": 2, "picard_iters": 2}
        self.client.put(f"/api/v1/designs/{did}", headers=self.h, json=cur)
        return did

    def test_01_geometry_material_doping_reach_solver_and_model_ab_parity(self) -> None:
        did_base = self._prepare_valid_sic_design(pitch_um=20.0, drift_um=20.0, gate_len_um=4.0, drift_dop=1e16, mobility=950.0)
        sim_a = self.client.post(
            f"/api/v1/designs/{did_base}/simulate/run",
            headers=self.h,
            json={"model_type": "FULL", "vds_V": 10.0, "vgs_V": 12.0, "tamb_K": 300.0, "compare_with_baseline": True},
        )
        self.assertEqual(sim_a.status_code, 200)
        da = sim_a.json()["data"]
        self.assertEqual(da["design_id"], did_base)
        self.assertEqual(da["solver_adapter_id"], "aimed_2d_sic_mosfet_v1")
        self.assertEqual(len(da["x_coords_um"]), 7)
        self.assertEqual(len(da["y_coords_um"]), 7)
        self.assertAlmostEqual(da["x_coords_um"][-1], 20.0)
        self.assertAlmostEqual(da["y_coords_um"][-1], 20.0)
        self.assertEqual(len(da["fields"]), 2)
        self.assertEqual(len(da["fields"][0]), 3)
        self.assertIn("experiment_id", da)
        self.assertTrue(da["model_a_vs_b_fair_comparison"])

        # Model B executes independently on the identical design
        sim_b = self.client.post(
            f"/api/v1/designs/{did_base}/simulate/run",
            headers=self.h,
            json={"model_type": "BASELINE", "vds_V": 10.0, "vgs_V": 12.0, "tamb_K": 300.0},
        ).json()["data"]
        self.assertNotAlmostEqual(da["final_current_id_nd"], sim_b["final_current_id_nd"], places=4)

        # Verify changed geometry, doping, and mobility measurably change solver outputs
        did_mod = self._prepare_valid_sic_design(pitch_um=32.0, drift_um=25.0, gate_len_um=10.0, drift_dop=3e16, mobility=700.0)
        dm = self.client.post(
            f"/api/v1/designs/{did_mod}/simulate/run",
            headers=self.h,
            json={"model_type": "FULL", "vds_V": 10.0, "vgs_V": 12.0, "tamb_K": 300.0},
        ).json()["data"]
        self.assertAlmostEqual(dm["x_coords_um"][-1], 32.0)
        self.assertAlmostEqual(dm["y_coords_um"][-1], 25.0)
        self.assertNotAlmostEqual(da["final_current_id_nd"], dm["final_current_id_nd"], places=3)

        # Experiment record persisted & retrievable
        exps = self.client.get(f"/api/v1/designs/{did_base}/experiments", headers=self.h).json()["data"]["experiments"]
        self.assertGreaterEqual(len(exps), 2)
        rec = self.client.get(f"/api/v1/experiments/{da['experiment_id']}", headers=self.h).json()["data"]
        self.assertEqual(rec["config_hash"], da["config_hash"])

    def test_02_unsupported_arbitrary_geometry_and_non_sic_blocked(self) -> None:
        did = self._prepare_valid_sic_design()
        # Inject unsupported custom region outside SiC planar MOSFET stack
        self.client.post(
            f"/api/v1/designs/{did}/geometry/regions",
            headers=self.h,
            json={"region_id": "arbitrary_custom_box", "role": "semiconductor", "shape": {"kind": "rect", "x": 1, "y": 1, "width": 2, "height": 2}},
        )
        self.client.post(
            f"/api/v1/designs/{did}/materials/assign",
            headers=self.h,
            json={"region_id": "arbitrary_custom_box", "material_id": "sic_4h"},
        )
        blocked = self.client.post(f"/api/v1/designs/{did}/simulate/run", headers=self.h, json={"model_type": "FULL"})
        self.assertEqual(blocked.status_code, 422)

        # Verify 11-layer capability breakdown separates SiC MOSFET vs FinFET & MTJ
        cap_sic = self.client.get("/api/v1/library/devices/sic_planar_mosfet/capabilities").json()["data"]
        self.assertTrue(cap_sic["capabilities"]["solver_adapter_implemented"])
        cap_fin = self.client.get("/api/v1/library/devices/finfet/capabilities").json()["data"]
        self.assertFalse(cap_fin["capabilities"]["solver_adapter_implemented"])
        self.assertFalse(cap_fin["capabilities"]["numerically_verified"])
        cap_mram = self.client.get("/api/v1/library/devices/stt_mram_mtj/capabilities").json()["data"]
        self.assertIn("spin-torque", cap_mram["domain_note"])

    def test_03_uq_split_conformal_and_acceptance_rules(self) -> None:
        cfg = apply_profile(load_config(), "quick")
        ds = generate_dataset(cfg, noise_level=0.01, n_sensors=4, seed=42)
        ens = run_bootstrap_ensemble(cfg, ds, n_members=3, return_models=True)
        self.assertIn("uncertainty_decomposition", ens)
        sc_default = split_conformal_prediction_calibration(cfg, ds, ens["_models"], eval_split="test_idx")
        self.assertEqual(sc_default["status"], "INSUFFICIENT_CALIBRATION_DATA")
        sc = split_conformal_prediction_calibration(cfg, ds, ens["_models"], eval_split="test_idx", min_cal_size=1)
        self.assertGreater(sc["n_cal"], 0)
        self.assertGreater(sc["n_eval"], 0)
        self.assertGreaterEqual(sc["levels"]["95"]["mean_width"], sc["levels"]["80"]["mean_width"])
        self.assertGreaterEqual(sc["levels"]["80"]["mean_width"], sc["levels"]["50"]["mean_width"])

        # Acceptance rule statuses
        self.assertEqual(classify_calibration_status({"90": 0}, {"90": 0})["status"], "CALIBRATION_UNAVAILABLE")
        self.assertEqual(classify_calibration_status({"90": 4}, {"90": 5}, min_trials=10)["status"], "INSUFFICIENT_EVALUATION")
        self.assertEqual(
            classify_calibration_status({"50": 5, "80": 8, "90": 18, "95": 19}, {"50": 10, "80": 10, "90": 20, "95": 20}, min_trials=10)["status"],
            "CALIBRATED",
        )
        self.assertEqual(
            classify_calibration_status({"50": 2, "80": 6, "90": 9, "95": 12}, {"50": 20, "80": 20, "90": 20, "95": 20}, min_trials=10)["status"],
            "UNDER_COVERING",
        )
        lo, hi = wilson_confidence_interval(18, 20)
        self.assertLess(lo, 0.90)
        self.assertGreater(hi, 0.90)

    def test_04_level3_measurement_ingestion_and_quality_validation(self) -> None:
        # Bad units, missing observation (distinct from 0.0), duplicate, split overlap
        bad_csv = Path(self._td.name) / "bad_lab.csv"
        with bad_csv.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["device_id", "condition_id", "split", "time_s", "bias_V", "ambient_K", "channel", "value", "unit", "sd"])
            w.writerow(["hw_sic_01", "c1", "train", "0.0", "10", "300", "I", "0.0", "A", "0.01"])  # valid zero value!
            w.writerow(["hw_sic_01", "c1", "train", "0.1", "10", "300", "T", "", "K", "0.1"])    # missing value
            w.writerow(["hw_sic_01", "c1", "train", "0.2", "10", "300", "T", "310", "V", "0.1"]) # incompatible unit
            w.writerow(["hw_sic_01", "c1", "train", "0.0", "10", "300", "I", "0.0", "A", "0.01"]) # duplicate
            w.writerow(["hw_sic_01", "c1", "test", "0.3", "12", "320", "I", "0.5", "A", "0.01"])  # split leakage c1!
        rep = ingest_real_measurements(bad_csv, metadata={"manufacturer": "Wolfspeed", "part_number": "C3M", "architecture": "sic_planar_mosfet", "material": "4H-SiC", "instrument": "Keithley", "source_ref": "lab", "measurement_date": "2026-12-20"})
        self.assertFalse(rep["real_data_validated"])
        self.assertEqual(rep["n_accepted"], 2)
        self.assertEqual(rep["n_rejected"], 3)
        self.assertEqual(rep["missing_observations_count"], 1)
        self.assertTrue(rep["split_leakage_detected"])
        self.assertFalse(evaluate_real_device_models(rep, load_config())["completed"])

    def test_05_import_mapping_and_research_registry(self) -> None:
        r_up = self.client.post("/api/v1/imports/upload", headers=self.h, files={"file": ("s.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>', "image/svg+xml")})
        jid = r_up.json()["data"]["job"]["job_id"]
        self.assertEqual(self.client.put(f"/api/v1/imports/{jid}/mapping", headers=self.h, json={"unit_scale": -1}).status_code, 400)
        r_map = self.client.put(f"/api/v1/imports/{jid}/mapping", headers=self.h, json={"unit_scale": 0.5, "design_level": "device"})
        self.assertEqual(r_map.status_code, 200)
        self.assertEqual(r_map.json()["data"]["mapping_config"]["unit_scale"], 0.5)

        runs = self.client.get("/api/v1/research/runs").json()["data"]["runs"]
        self.assertGreaterEqual(len(runs), 2)
        d_q = self.client.get("/api/v1/research/discovery/aimed?run_id=aimed_quick&schedule=joint").json()["data"]
        d_s = self.client.get("/api/v1/research/discovery/aimed?run_id=aimed_standard&schedule=hybrid").json()["data"]
        self.assertEqual(d_q["profile"], "quick")
        self.assertEqual(d_s["profile"], "standard")
        ev = self.client.get("/api/v1/research/evidence").json()["data"]
        self.assertIn("aimed_reliability", ev)
        self.assertFalse(ev["aimed_level3"]["real_data_validated"])


if __name__ == "__main__":
    unittest.main()
