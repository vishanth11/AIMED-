"""Phase 4 Verification Suite: Public Dataset Registry, Adapters, External Validation, OOD, and Routes (offline-safe)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from starlette.testclient import TestClient

from aimed.external_adapters import (
    Zenodo20395811Adapter,
    Zenodo24149337Adapter,
    Zenodo7238382Adapter,
    convert_unit_audited,
    ingest_all_public_datasets,
)
from aimed.external_datasets import EXTERNAL_DATA_ROOT, PUBLIC_CANDIDATE_DATASETS, build_dataset_registry
from aimed.external_validation import (
    evaluate_external_ood,
    evaluate_real_data_discovery,
    validate_external_electrical,
    validate_external_thermal,
)
from aimed.phase4_pipeline import run_phase4_pipeline
from backend.app import create_app
from backend.config import get_backend_config


class TestPhase4ExternalValidation(unittest.TestCase):
    def test_01_dataset_discovery_suitability_and_registry(self) -> None:
        reg = build_dataset_registry(EXTERNAL_DATA_ROOT)
        self.assertGreaterEqual(reg["counts"]["total_cataloged"], 8)
        by_id = {d["dataset_id"]: d for d in reg["datasets"]}
        self.assertEqual(by_id["zenodo_20395811"]["raw_data_access"], "downloaded")
        self.assertEqual(by_id["zenodo_7238382"]["raw_data_access"], "downloaded")
        self.assertEqual(by_id["zenodo_24149337"]["raw_data_access"], "downloaded")
        self.assertEqual(by_id["strathclyde_87b585f9"]["raw_data_access"], "blocked_http_403")
        self.assertEqual(by_id["dryad_k98sf7mk9"]["raw_data_access"], "blocked_http_401")
        self.assertEqual(by_id["zenodo_14886776"]["raw_data_access"], "abstract_only")
        self.assertFalse(by_id["zenodo_20395811"]["is_real_measured_laboratory_full_multiphysics"])

    def test_02_audited_unit_conversion_and_adapters(self) -> None:
        val_k, aud = convert_unit_audited(25.0, "degC", "K", "Tj")
        self.assertAlmostEqual(val_k, 298.15)
        self.assertEqual(aud["original_unit"], "degC")
        self.assertEqual(aud["converted_unit"], "K")
        self.assertEqual(aud["conversion_rule"], "x + 273.15")

        val_r, aud_r = convert_unit_audited(80.0, "mOhm", "Ohm", "Rds")
        self.assertAlmostEqual(val_r, 0.080)
        self.assertEqual(aud_r["conversion_rule"], "x * 1e-3")

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            z20 = Zenodo20395811Adapter().run_all(EXTERNAL_DATA_ROOT / "extracted" / "zenodo_20395811", out_dir=out_dir)
            self.assertTrue(z20["bundle"]["quality"]["valid"])
            self.assertTrue(z20["bundle"]["quality"]["timestamps_monotonic"])
            self.assertGreaterEqual(z20["bundle"]["quality"]["n_accepted"], 600)

            z72 = Zenodo7238382Adapter().run_all(EXTERNAL_DATA_ROOT / "extracted" / "zenodo_7238382", out_dir=out_dir)
            self.assertTrue(z72["bundle"]["quality"]["valid"])
            self.assertGreater(z72["bundle"]["quality"]["n_rds_points"], 200)
            self.assertGreater(z72["bundle"]["quality"]["n_rejected"], 0)  # trailing empty Excel rows logged cleanly

            z24 = Zenodo24149337Adapter().run_all(EXTERNAL_DATA_ROOT / "extracted" / "zenodo_24149337", out_dir=out_dir)
            self.assertTrue(z24["bundle"]["quality"]["valid"])
            self.assertEqual(z24["bundle"]["quality"]["n_lab_dpt_accepted"], 27)
            self.assertEqual(z24["bundle"]["quality"]["n_rejected"], 2)  # 2 rows training_use=NO logged cleanly

    def test_03_electrical_thermal_ood_and_real_discovery(self) -> None:
        ingested = ingest_all_public_datasets(EXTERNAL_DATA_ROOT)
        z72 = ingested["zenodo_7238382"]["bundle"]
        z20 = ingested["zenodo_20395811"]["bundle"]
        z24 = ingested["zenodo_24149337"]["bundle"]

        elec = validate_external_electrical(z72)
        self.assertTrue(elec["electrical_real_data_validated"])
        self.assertFalse(elec["real_data_validated"])
        self.assertLess(elec["calibrated_linear_law"]["elevated_test_145_175C"]["rmse"], 0.03)
        self.assertGreater(elec["calibrated_linear_law"]["ood_cold_minus48_25C"]["rmse"], 0.05)

        therm = validate_external_thermal(z20)
        self.assertFalse(therm["real_data_validated"])
        self.assertIn(therm["thermal_status"], ("THERMAL_SUBSYSTEM_VALIDATED", "THERMAL_PARTIAL"))
        self.assertTrue(therm["identified_parameters"]["bc_identifiable"])
        self.assertGreater(therm["splits"]["heldout_test_70_100pct"]["conformal_90_coverage"], 0.70)

        ood = evaluate_external_ood(z72, z24)
        t_ood = ood["temperature_domain_shift_zenodo_7238382"]
        self.assertEqual(t_ood["in_distribution_25_130C"]["status"], "IN_DISTRIBUTION")
        self.assertEqual(t_ood["cold_ood_minus48_25C"]["status"], "OUT_OF_DISTRIBUTION")
        self.assertFalse(t_ood["cold_ood_minus48_25C"]["conformal_guarantee_claimed"])
        self.assertGreaterEqual(t_ood["ood_detector"]["precision"], 0.9)

        m_ood = ood["manufacturer_and_voltage_shift_zenodo_24149337"]
        self.assertEqual(m_ood["id_4_manufacturers"]["status"], "IN_DISTRIBUTION")
        self.assertEqual(m_ood["ood_3300V_lab_dpt_genesic"]["status"], "OUT_OF_DISTRIBUTION")
        self.assertFalse(m_ood["ood_3300V_lab_dpt_genesic"]["conformal_guarantee_claimed"])

        disc = evaluate_real_data_discovery(z72, z20)
        self.assertFalse(disc["electrical_subsystem_discovery"]["stress_discovery_allowed"])
        self.assertFalse(disc["coupled_stress_mobility_verdict"]["real_data_validated"])

    def test_04_external_backend_routes_and_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            app = create_app(get_backend_config(db_path=root / "p4.sqlite3", storage_dir=root / "assets"))
            c = TestClient(app)

            r_list = c.get("/api/v1/external/datasets")
            self.assertEqual(r_list.status_code, 200)
            data = r_list.json()["data"]
            self.assertFalse(data["real_data_validated"])
            self.assertGreaterEqual(len(data["datasets"]), 8)

            r_det = c.get("/api/v1/external/datasets/zenodo_20395811")
            self.assertEqual(r_det.status_code, 200)
            self.assertTrue(r_det.json()["data"]["processed_available"])

            r_blk = c.post("/api/v1/external/validate", json={"dataset_id": "strathclyde_87b585f9"})
            self.assertEqual(r_blk.status_code, 422)

            r_val = c.post(
                "/api/v1/external/validate",
                json={"dataset_id": "zenodo_7238382", "train_fraction": 0.5, "cal_fraction": 0.2, "save_report": False},
            )
            self.assertEqual(r_val.status_code, 200)
            vdata = r_val.json()["data"]
            self.assertFalse(vdata["real_data_validated"])
            self.assertTrue(vdata["electrical_real_data_validated"])
            self.assertIn("OUT_OF_DISTRIBUTION", vdata["ood_warning"])

            r_rep = c.get("/api/v1/external/report")
            self.assertEqual(r_rep.status_code, 200)
            self.assertFalse(r_rep.json()["data"]["real_data_validated"])
            app.state.ctx.conn.close()


if __name__ == "__main__":
    unittest.main()
