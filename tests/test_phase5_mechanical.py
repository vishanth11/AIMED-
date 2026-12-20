"""Phase 5 Verification Suite: Anisotropic Stress Reconstruction, Synchronized Schema, EIV Discovery, Thermal Hierarchy, OED & Routes."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import numpy as np
from starlette.testclient import TestClient

from aimed.campaign_schema import synchronize_and_register_observations
from aimed.external_adapters import ingest_all_public_datasets
from aimed.external_datasets import EXTERNAL_DATA_ROOT
from aimed.mechanical_reconstruction import (
    CoordinateRegistration,
    build_4h_sic_constitutive_2d,
    reconstruct_stress_field,
)
from aimed.phase5_pipeline import run_phase5_pipeline
from aimed.stress_identifiability import (
    analyze_stress_coupling_identifiability,
    discover_stress_coupling_with_uq,
    rank_mechanical_oed_experiments,
    run_controlled_mechanical_synthetic_study,
)
from aimed.thermal_hierarchy import evaluate_thermal_hierarchy
from backend.app import create_app
from backend.config import get_backend_config


class TestPhase5MechanicalCoupling(unittest.TestCase):
    def test_a_anisotropic_constitutive_registration_and_stress_uq(self) -> None:
        c_vert = build_4h_sic_constitutive_2d("c_axis_vertical", "plane_strain")
        c_off = build_4h_sic_constitutive_2d("c_axis_4deg_offcut", "plane_strain")
        c_ps = build_4h_sic_constitutive_2d("c_axis_4deg_offcut", "plane_stress")
        self.assertGreater(float(c_vert["D_2d_GPa"][1, 1]), float(c_vert["D_2d_GPa"][0, 0]))  # C33 > C11
        self.assertGreater(abs(float(c_off["D_2d_GPa"][0, 2])), 0.5)  # offcut induces normal-shear coupling
        self.assertEqual(float(np.max(np.abs(c_ps["zz_coupling_GPa"]))), 0.0)

        reg = CoordinateRegistration(device_lx_um=20.0, device_ly_um=20.0, dic_origin_px=(50.0, 50.0), dic_scale_um_per_px=0.25, dic_rotation_deg=12.0)
        ux, uy = reg.dic_to_device_um(75.0, 90.0)
        px_b, py_b = reg.device_um_to_dic(ux, uy)
        self.assertAlmostEqual(px_b, 75.0, places=9)
        self.assertAlmostEqual(py_b, 90.0, places=9)

        rec_psn = reconstruct_stress_field(nx=7, ny=7, delta_T_K=75.0, applied_bending_MPa=40.0, orientation="c_axis_4deg_offcut", mode="plane_strain", n_mc=10)
        self.assertGreater(rec_psn["channel_sigma_h_std_MPa"], 0.1)
        self.assertGreater(rec_psn["plane_strain_vs_plane_stress_rmse_MPa"], 1.0)

        # Inverse surface-strain assimilation test
        exx_obs = float(np.mean(np.array(rec_psn["fields"]["exx"])[-1, 1:-1]))
        rec_inv = reconstruct_stress_field(nx=7, ny=7, delta_T_K=75.0, applied_bending_MPa=0.0, observed_surface_strain_xx=exx_obs, orientation="c_axis_4deg_offcut", mode="plane_strain", n_mc=8)
        self.assertAlmostEqual(rec_inv["inferred_bending_MPa"], 40.0, delta=0.5)
        self.assertLess(rec_inv["surface_strain_assimilation_residual"], 1e-6)

    def test_b_synchronized_campaign_schema_and_missing_vs_zero(self) -> None:
        reg = CoordinateRegistration(dic_origin_px=(0.0, 0.0), dic_scale_um_per_px=0.5)
        rows = [
            {
                "experiment_id": "E0", "specimen_id": "S1", "device_id": "D1", "dataset_id": "camp1",
                "loading_cycle_id": "c0", "observation_id": "o1", "timestamp_s": 0.0,
                "vds_V": 5.0, "id_A": 0.0, "tdie_surface_K": 300.0, "strain_xx": None,  # id=0.0 valid zero; strain=None missing!
                "mech_sensor_pos_px": [10.0, 20.0],
            },
            {
                "experiment_id": "E0", "specimen_id": "S1", "device_id": "D1", "dataset_id": "camp1",
                "loading_cycle_id": "c0", "observation_id": "o2", "timestamp_s": 8.0,
                "vds_V": 5.0, "id_A": 1.2, "tdie_surface_K": None, "strain_xx": 0.0002,
            },
        ]
        res = synchronize_and_register_observations(rows, registration=reg, clock_offset_s=0.5, max_gap_s=5.0)
        self.assertEqual(res["n_observations"], 2)
        self.assertEqual(res["observations"][0]["id_A"], 0.0)
        self.assertIsNone(res["observations"][0]["strain_xx"])
        self.assertEqual(res["missing_counts"]["mechanical_strain"], 1)
        self.assertEqual(res["missing_counts"]["thermal_tdie"], 1)
        self.assertEqual(len(res["missing_gaps"]), 1)
        self.assertEqual(res["observations"][0]["registered_mech_um"], (5.0, 10.0))

    def test_c_d_identifiability_discovery_thermal_and_oed(self) -> None:
        # Unexcited stress -> insufficient info
        th = np.linspace(0.0, 0.4, 20)
        id_zero = analyze_stress_coupling_identifiability(th, np.zeros_like(th), 1.0 - 0.6 * th)
        self.assertEqual(id_zero["status"], "INSUFFICIENT_INFORMATION")
        self.assertFalse(id_zero["stress_identifiable"])
        d_zero = discover_stress_coupling_with_uq(th, np.zeros_like(th), 1.0 - 0.6 * th)
        self.assertEqual(d_zero["status"], "STRESS_COUPLING_NOT_IDENTIFIABLE_FROM_AVAILABLE_DATA")

        # Confounded vs controlled factorial synthetic verification
        study = run_controlled_mechanical_synthetic_study(seed=42)
        self.assertFalse(study["passive_confounded_benchmark"]["interaction_identifiable"])
        fact = study["factorial_e0_e3_reconstruction_discovery"]
        self.assertTrue(fact["stress_terms_supported"])
        self.assertGreaterEqual(fact["term_frequencies"]["s"], 0.9)

        # Thermal hierarchy on real Zenodo 20395811
        z20 = ingest_all_public_datasets(EXTERNAL_DATA_ROOT)["zenodo_20395811"]["bundle"]
        th_h = evaluate_thermal_hierarchy(z20)
        self.assertEqual(len(th_h["models"]), 3)
        self.assertIn(th_h["selected_by_heldout_bic"], [m["model_id"] for m in th_h["models"]])

        # Mechanical OED safety + ranking
        oed = rank_mechanical_oed_experiments(th, np.zeros_like(th))
        self.assertTrue(oed["requires_researcher_approval"])
        unsafe = next(r for r in oed["recommended_order"] if r["candidate_id"] == "E_unsafe_overstress_check")
        self.assertFalse(unsafe["feasible"])
        self.assertIsNone(unsafe["predicted_d_opt_gain"])

    def test_e_f_backend_campaign_routes_and_no_false_validation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            app = create_app(get_backend_config(db_path=root / "p5.sqlite3", storage_dir=root / "assets"))
            try:
                c = TestClient(app)

                r_list = c.get("/api/v1/experiments/campaigns")
                self.assertEqual(r_list.status_code, 200)
                self.assertFalse(r_list.json()["data"]["real_data_validated"])

                r_new = c.post("/api/v1/experiments/campaigns", json={"name": "Lab Test 4PB", "loading_method": "four_point_bending"})
                self.assertEqual(r_new.status_code, 201)
                cid = r_new.json()["data"]["campaign_id"]

                self.assertEqual(c.post(f"/api/v1/experiments/campaigns/{cid}/specimens", json={"device_id": "SiC_die_01"}).status_code, 201)
                r_ing = c.post(f"/api/v1/experiments/campaigns/{cid}/measurements", json={"rows": [{"timestamp_s": 0.0, "vds_V": 5.0, "id_A": 1.0, "tdie_surface_K": 300.0, "strain_xx": None}]})
                self.assertEqual(r_ing.status_code, 201)

                r_str = c.post("/api/v1/experiments/stress/reconstruct", json={"campaign_id": cid, "nx": 6, "ny": 6, "bending_MPa": 35.0, "n_mc": 6})
                self.assertEqual(r_str.status_code, 200)
                s_rid = r_str.json()["data"]["run_id"]
                self.assertEqual(c.get(f"/api/v1/experiments/stress/{s_rid}").status_code, 200)

                r_id_bad = c.post("/api/v1/experiments/coupling/identifiability", json={"theta": [0.0, 0.1, 0.2], "s_recon": [0.0, 0.0, 0.0], "y_norm": [1.0, 0.9, 0.8]})
                self.assertEqual(r_id_bad.status_code, 200)
                self.assertFalse(r_id_bad.json()["data"]["stress_identifiable"])

                r_oed = c.get("/api/v1/experiments/oed/recommendations")
                self.assertEqual(r_oed.status_code, 200)
                r_rep = c.get("/api/v1/experiments/phase5/report")
                self.assertEqual(r_rep.status_code, 200)
                flags = r_rep.json()["data"]["validation_flags"]
                self.assertFalse(flags["mechanical_real_data_validated"])
                self.assertFalse(flags["coupled_real_data_validated"])
                self.assertFalse(flags["real_data_validated"])
            finally:
                app.state.ctx.conn.close()


if __name__ == "__main__":
    unittest.main()
