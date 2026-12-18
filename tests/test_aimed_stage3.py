"""Verification tests for AIMED Stage 3 & App integration."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import numpy as np

from aimed.active_oed import build_candidate_pool, compare_design_policies, rank_candidate_experiments
from aimed.closed_loop import run_closed_loop
from aimed.config import apply_profile, load_config
from aimed.data import generate_dataset
from aimed.generalization import coarse_to_fine_warmstart, evaluate_generalization, lumped_screening_model
from aimed.validation import ingest_real_measurements, run_three_level_validation


class TestAIMEDStage3(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = apply_profile(load_config(), "quick")

    def test_active_oed_policies_and_failure_case(self) -> None:
        ds = generate_dataset(self.cfg, noise_level=0.01, include_mechanical_variants=True)
        obs = ds["observables"]
        passive_idx = np.array([k for k, c in enumerate(obs["conditions"]) if c.side_mode == "free"][:3])
        cands = build_candidate_pool(self.cfg)
        ranked = rank_candidate_experiments(self.cfg, obs, passive_idx, cands)
        self.assertEqual(len(ranked), 5)
        self.assertGreater(ranked[0]["d_opt_gain"], 0.0)

        pol = compare_design_policies(self.cfg, obs, target_rel_se=0.25)
        for name in ("D-optimal", "model_discrimination", "random", "grid", "passive"):
            self.assertIn(name, pol["policies"])
        self.assertFalse(pol["failure_case_identifiable"])

    def test_closed_loop_with_checkpointing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ckpt = Path(td) / "cl_ckpt.json"
            hist = run_closed_loop(self.cfg, max_iters=3, noise_level=0.01, checkpoint_path=ckpt)
            self.assertEqual(len(hist), 3)
            self.assertTrue(ckpt.exists())
            self.assertIsNotNone(hist[0]["recommended_next"])
            self.assertGreater(hist[-1]["n_experiments"], hist[0]["n_experiments"])
            self.assertLess(hist[-1]["max_rel_se"], hist[0]["max_rel_se"])
            self.assertLess(hist[-1]["condition_number"], hist[0]["condition_number"])

    def test_three_level_validation_and_csv_template(self) -> None:
        val = run_three_level_validation(self.cfg, real_csv_path=Path("protocol/measurements_template.csv"))
        self.assertLess(val["level1_twin_unseen_nrmse"], 0.06)
        self.assertLess(val["level2_independent_solver_unseen_nrmse"], 0.12)
        self.assertIn("7x7", val["level2_by_mesh"])
        self.assertIn("9x9", val["level2_by_mesh"])
        self.assertFalse(val["level3"]["real_data_validated"])

        csv_info = ingest_real_measurements("protocol/measurements_template.csv")
        self.assertTrue(csv_info["is_synthetic_template"])
        self.assertFalse(csv_info["real_data_validated"])

    def test_generalization_and_scaling(self) -> None:
        gen = evaluate_generalization(self.cfg)
        self.assertLess(gen["high_regime_nrmse"], 0.08)
        self.assertLess(gen["geometry_bc_transfer_nrmse"], 0.10)
        self.assertIn("extrapolation_high_v", gen)
        self.assertIn("independent_solver_transfer_nrmse", gen)

        scr = lumped_screening_model(np.array([4.0, 12.0]), np.array([300.0, 350.0]))
        self.assertEqual(len(scr), 2)

        c2f = coarse_to_fine_warmstart(self.cfg, fine_nx=9, fine_ny=9)
        self.assertLess(c2f["fine_grid_test_nrmse"], 0.10)
        self.assertLess(c2f["float32_vs_float64_rel_diff"], 1e-4)

    def test_streamlit_app_smoke(self) -> None:
        from streamlit.testing.v1 import AppTest

        app_file = Path(__file__).resolve().parents[1] / "app.py"
        at = AppTest.from_file(str(app_file), default_timeout=20)
        at.run()
        self.assertFalse(at.exception, f"Streamlit AppTest raised exception: {at.exception}")
        self.assertGreater(len(at.title), 0)


if __name__ == "__main__":
    unittest.main()
