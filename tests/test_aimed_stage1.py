"""Verification tests for AIMED Stage 1 (Modules 1.2-1.5 + PySR subprocess)."""

from __future__ import annotations

import unittest
import numpy as np
import sympy as sp
import torch

from aimed.config import apply_profile, load_config
from aimed.couplings import get_planted_coupling
from aimed.data import generate_dataset
from aimed.discovery import discover_coupling, extract_symbolic_pysr
from aimed.metrics import (
    coefficient_relative_errors,
    detect_good_fit_wrong_equation,
    evaluate_regime_nrmse,
    term_precision_recall,
)


class TestAIMEDStage1(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = apply_profile(load_config(), "quick")

    def test_couplings_full_vs_baseline(self) -> None:
        th = torch.tensor([0.0, 0.2, 0.4], dtype=torch.float64)
        sh = torch.tensor([0.0, -0.3, 0.3], dtype=torch.float64)
        em = torch.ones_like(th)

        base = get_planted_coupling("linear_interaction", mode="BASELINE")
        self.assertTrue(torch.allclose(base.mu_fn(th, sh, em), torch.ones_like(th)))

        for name in ("linear_interaction", "temp_power", "thermal_k", "combined_sic"):
            spec = get_planted_coupling(name, mode="FULL")
            self.assertGreater(len(spec.sic_justification), 20)
            vals = spec.mu_fn(th, sh, em)
            self.assertTrue(torch.all(vals > 0.0))

    def test_data_generation_noise_and_regime_split(self) -> None:
        for nl in (0.0, 0.01, 0.05, 0.10):
            ds = generate_dataset(self.cfg, coupling_name="linear_interaction", noise_level=nl, n_sensors=4)
            obs = ds["observables"]
            ev = ds["evaluation_only"]
            self.assertNotIn("theta", obs)
            self.assertNotIn("sigma_h", obs)
            self.assertIn("theta", ev)
            self.assertIn("sigma_h", ev)
            for idx in obs["test_idx"]:
                c = obs["conditions"][int(idx)]
                self.assertTrue(c.vds_V >= 16.0 or c.tamb_K >= 370.0)
            tr = obs["train_idx"]
            emp_std = float(np.std((obs["obs_id"][tr] - ev["clean_id"][tr]) / obs["scales"]["id"]))
            if nl == 0.0:
                self.assertAlmostEqual(emp_std, 0.0, places=12)
            else:
                self.assertTrue(0.5 * nl < emp_std < 1.6 * nl)

    def test_hybrid_vs_staged_vs_joint_discovery(self) -> None:
        ds = generate_dataset(self.cfg, coupling_name="linear_interaction", noise_level=0.005, n_sensors=4)
        truth = ds["evaluation_only"]["spec"].sympy_expr

        results = {}
        test_nrmse = {}
        for sched in ("joint", "hybrid", "staged"):
            res = discover_coupling(
                self.cfg,
                ds,
                schedule=sched,
                stage_a_steps=2,
                stage_b_steps=6,
                lr=0.8,
                loss_weights=(0.05, 0.005, 1e-5),
                use_pysr=False,
            )
            results[sched] = res
            self.assertLess(res.loss_history[-1], res.loss_history[0])
            test_nrmse[sched] = evaluate_regime_nrmse(self.cfg, ds, res, split="test_idx")
            th_t = torch.linspace(-0.2, 1.5, 20, dtype=torch.float64)
            sh_t = torch.linspace(-2.0, 2.0, 20, dtype=torch.float64)
            with torch.no_grad():
                self.assertTrue(torch.all(res.model(th_t, sh_t) > 0.0))

        hyb = results["hybrid"]
        pr = term_precision_recall(hyb.pysindy_expr, truth, tol=0.03)
        self.assertGreaterEqual(pr["recall"], 0.75)
        self.assertLess(test_nrmse["hybrid"], 0.06)
        self.assertLess(test_nrmse["joint"], 0.04)

    def test_pysr_subprocess_extraction(self) -> None:
        ds = generate_dataset(self.cfg, coupling_name="linear_interaction", noise_level=0.005, n_sensors=4)
        res = discover_coupling(
            self.cfg, ds, schedule="joint", stage_a_steps=2, stage_b_steps=5, use_pysr=True, pysr_iterations=10
        )
        self.assertIsNotNone(res.pysr_expr)
        # Verify simplified SymPy expression evaluates cleanly
        th_s, sh_s = sp.symbols("theta sigma")
        val = float(res.pysr_expr.subs({th_s: 0.0, sh_s: 0.0}))
        self.assertTrue(0.8 < val < 1.2)

    def test_good_fit_wrong_equation_flag(self) -> None:
        ds = generate_dataset(
            self.cfg,
            coupling_name="linear_interaction",
            noise_level=0.005,
            n_sensors=4,
            include_mechanical_variants=False,
        )
        res = discover_coupling(
            self.cfg, ds, schedule="staged", stage_a_steps=3, stage_b_steps=0, lr=0.8, use_pysr=False
        )
        train_nrmse = evaluate_regime_nrmse(self.cfg, ds, res, split="train_idx")
        test_nrmse = evaluate_regime_nrmse(self.cfg, ds, res, split="test_idx")
        theta_s = sp.Symbol("theta")
        wrong_expr = sp.Integer(1) + sp.Float(round(res.coeffs["a1"], 4)) * theta_s
        pr = term_precision_recall(wrong_expr, ds["evaluation_only"]["spec"].sympy_expr, tol=0.02)
        diag = detect_good_fit_wrong_equation(train_nrmse, test_nrmse, pr, fit_threshold=0.05)
        self.assertTrue(diag["good_fit_wrong_equation"])


if __name__ == "__main__":
    unittest.main()
