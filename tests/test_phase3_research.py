"""Phase 3 Targeted Verification Suite (Work Packages A–G)."""

from __future__ import annotations

import csv
from pathlib import Path
import tempfile
import unittest
import numpy as np
from starlette.testclient import TestClient

from aimed.active_oed import (
    CandidateExperiment,
    build_candidate_pool,
    compare_design_policies,
    rank_candidate_experiments,
    validate_candidate_limits,
)
from aimed.config import apply_profile, load_config
from aimed.data import OperatingCondition, generate_calibration_dataset, generate_dataset
from aimed.device_validation import evaluate_device_parameter_sensitivity, verify_field_coordinate_alignment
from aimed.robustness import (
    evaluate_cross_method_benchmark,
    evaluate_good_fit_wrong_equation_suite,
    evaluate_sensor_sparsity_and_placement,
)
from aimed.uncertainty import (
    audit_uncertainty_components,
    classify_phase3_acceptance,
    evaluate_cross_conformal,
    run_bootstrap_ensemble,
    run_phase3_calibration_benchmark,
    split_conformal_prediction_calibration,
    wilson_confidence_interval,
)
from aimed.validation import ingest_real_measurements
from backend.app import create_app
from backend.config import get_backend_config


class TestPhase3ResearchSuite(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = apply_profile(load_config(), "quick")
        self.fast_cfg = apply_profile(load_config(), "quick")
        self.fast_cfg["solver"]["nx"] = 5
        self.fast_cfg["solver"]["ny"] = 5

    def test_a_bootstrap_modes_audit_and_split_leakage_guards(self) -> None:
        audit = audit_uncertainty_components()
        self.assertEqual(len(audit["categories"]), 6)

        ds_cal = generate_calibration_dataset(self.fast_cfg, noise_level=0.01, n_train=6, n_cal=12, seed=42)
        obs = ds_cal["observables"]
        self.assertTrue(set(obs["train_idx"]).isdisjoint(set(obs["cal_idx"])))
        self.assertTrue(set(obs["cal_idx"]).isdisjoint(set(obs["id_test_idx"])))
        self.assertTrue(set(obs["id_test_idx"]).isdisjoint(set(obs["ood_test_idx"])))

        # Small calibration set warning (< min_cal_size)
        ens = run_bootstrap_ensemble(self.fast_cfg, ds_cal, n_members=2, bootstrap_mode="hierarchical", return_models=True)
        self.assertEqual(len(ens["replicate_log"]), 2)
        self.assertTrue(all("seed" in r and "sample_indices" in r for r in ens["replicate_log"]))

        small_chk = split_conformal_prediction_calibration(
            self.fast_cfg,
            {"observables": {**obs, "cal_idx": obs["cal_idx"][:2]}},
            ens["_models"],
            eval_split="id_test_idx",
            min_cal_size=10,
        )
        self.assertEqual(small_chk["status"], "INSUFFICIENT_CALIBRATION_DATA")

        # Residual bootstrap mode + full calibration check
        ens_res = run_bootstrap_ensemble(self.fast_cfg, ds_cal, n_members=2, bootstrap_mode="residual")
        self.assertEqual(ens_res["bootstrap_mode"], "residual")
        self.assertEqual(ens_res["failure_rate"], 0.0)

        sc_id = split_conformal_prediction_calibration(self.fast_cfg, ds_cal, ens["_models"], eval_split="id_test_idx", min_cal_size=10)
        self.assertEqual(sc_id["status"], "OK")
        for lvl in ("50", "80", "90", "95"):
            self.assertIn("wilson_ci_95", sc_id["levels"][lvl])
            self.assertIn("mean_width", sc_id["levels"][lvl])

        cc = evaluate_cross_conformal(self.fast_cfg, ds_cal, eval_split="id_test_idx", n_folds=2)
        self.assertEqual(cc["method"], "cross_conformal")
        self.assertIn("90", cc["levels"])

        # Mini 20-realization multi-regime conformal benchmark
        bench = run_phase3_calibration_benchmark(self.fast_cfg, n_conformal_realizations=20, n_cal=12, n_ensemble=2, noise_levels=(0.01,))
        b01 = bench["results_by_noise"]["0.01"]
        self.assertEqual(b01["small_cal_guard_status"], "INSUFFICIENT_CALIBRATION_DATA")
        self.assertIn(b01["in_distribution_normalized_conformal"]["acceptance"]["status"], (
            "CALIBRATED_UNDER_TESTED_DISTRIBUTION", "OVER_COVERING", "UNDER_COVERING"
        ))

        # Acceptance classification edges
        self.assertEqual(classify_phase3_acceptance({"50": 50, "80": 80, "90": 90, "95": 95}, {"50": 100, "80": 100, "90": 100, "95": 100})["status"], "CALIBRATED_UNDER_TESTED_DISTRIBUTION")
        self.assertEqual(classify_phase3_acceptance({"50": 20, "80": 40, "90": 45, "95": 50}, {"50": 100, "80": 100, "90": 100, "95": 100})["status"], "UNDER_COVERING")
        lo, hi = wilson_confidence_interval(90, 100)
        self.assertTrue(lo < 0.90 < hi)

    def test_b_discovery_robustness_sparsity_wrong_eq(self) -> None:
        sensor_rows = evaluate_sensor_sparsity_and_placement(self.fast_cfg, noise_level=0.01)
        self.assertEqual(len(sensor_rows), 5)
        self.assertIn("dense_6", {r["config_label"] for r in sensor_rows})
        self.assertIn("oed_disagreement_3", {r["config_label"] for r in sensor_rows})

        wrong = evaluate_good_fit_wrong_equation_suite(self.fast_cfg)
        self.assertEqual(len(wrong), 4)
        self.assertTrue(any(w["good_fit_wrong_equation"] for w in wrong))

        cross = evaluate_cross_method_benchmark(self.fast_cfg, include_pysr=False)
        self.assertEqual([r["schedule"] for r in cross], ["joint", "hybrid", "staged"])
        self.assertTrue(all(not r["failed"] for r in cross))

    def test_c_level3_unit_normalization_and_partial_modalities(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "partial_si.csv"
            with p.open("w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["device_id", "condition_id", "split", "time_s", "bias_V", "ambient_K", "channel", "value", "unit", "sd"])
                w.writerow(["hw_01", "c1", "train", "0.0", "8.0", "300", "I", "500.0", "mA", "5.0"])
                w.writerow(["hw_01", "c1", "train", "0.1", "8.0", "300", "T", "35.0", "degC", "0.5"])
                w.writerow(["hw_01", "c2", "test", "0.0", "12.0", "320", "I", "0.0", "A", "0.01"])  # explicit zero!
            rep = ingest_real_measurements(p, metadata={"manufacturer": "CREE", "part_number": "SiC", "architecture": "sic_planar_mosfet", "material": "4H-SiC", "instrument": "SMU", "source_ref": "bench", "measurement_date": "2026-12-20"})
            self.assertEqual(rep["n_accepted"], 3)
            self.assertEqual(rep["accepted_rows"][0]["value"], 0.5)
            self.assertEqual(rep["accepted_rows"][1]["value"], 308.15)
            self.assertFalse(rep["modality_coverage"]["mechanical"])
            self.assertTrue(any("sigma_h" in u for u in rep["untestable_couplings"]))

    def test_d_oed_multi_criteria_and_safe_limits(self) -> None:
        ds = generate_dataset(self.cfg, noise_level=0.01, include_mechanical_variants=True)
        obs = ds["observables"]
        passive_idx = np.array([k for k, c in enumerate(obs["conditions"]) if c.side_mode == "free"][:3])
        cands = build_candidate_pool(self.cfg)
        r_d = rank_candidate_experiments(self.cfg, obs, passive_idx, cands, objective="d_opt")
        r_a = rank_candidate_experiments(self.cfg, obs, passive_idx, cands, objective="a_opt")
        self.assertIn("a_opt_reduction", r_d[0])
        self.assertIn("e_opt_gain", r_d[0])
        self.assertIn("expected_uncertainty_change", r_d[0])
        self.assertIn("target_parameters", r_d[0])
        self.assertGreater(r_a[0]["a_opt_reduction"], 0.0)

        with self.assertRaises(ValueError):
            validate_candidate_limits(OperatingCondition(vds_V=35.0, vgs_V=12.0, tamb_K=300.0))

        pol = compare_design_policies(self.cfg, obs, target_rel_se=0.25)
        self.assertIn("D-optimal", pol["policies"])
        self.assertIn("A-optimal", pol["policies"])

    def test_e_f_device_sensitivity_alignment_and_phase3_route(self) -> None:
        sens = evaluate_device_parameter_sensitivity(self.cfg)
        self.assertGreaterEqual(len(sens["sensitivities"]), 7)
        by_name = {s["parameter"]: s["norm_sens_current_id"] for s in sens["sensitivities"]}
        self.assertGreater(abs(by_name["electron_mobility"]), 0.1)
        self.assertGreater(abs(by_name["drift_doping_cm3"]), 0.1)

        align = verify_field_coordinate_alignment(self.cfg)
        self.assertTrue(align["valid"])
        self.assertTrue(align["channel_bounds_ok"])

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            app = create_app(get_backend_config(db_path=root / "p3.sqlite3", storage_dir=root / "assets"))
            c = TestClient(app)
            r_runs = c.get("/api/v1/research/runs").json()["data"]["runs"]
            self.assertIn("phase3_research", {r["run_id"] for r in r_runs})
            r_p3 = c.get("/api/v1/research/phase3")
            self.assertEqual(r_p3.status_code, 200)
            app.state.ctx.conn.close()


if __name__ == "__main__":
    unittest.main()
