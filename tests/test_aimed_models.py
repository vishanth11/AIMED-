"""Verification tests for Phases 2-4: Model A, Model B variants, and strict fair comparison."""

from __future__ import annotations

import unittest
import numpy as np
import torch

from aimed.config import apply_profile, load_config
from aimed.data import OperatingCondition
from aimed.models import COUPLING_GRAPH, compare_model_a_vs_b, run_simulation


class TestModelAAndModelB(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = apply_profile(load_config(), "quick")
        self.conds = [
            OperatingCondition(vds_V=6.0, vgs_V=12.0, tamb_K=300.0, side_mode="free", top_traction_MPa=0.0),
            OperatingCondition(vds_V=12.0, vgs_V=12.0, tamb_K=350.0, side_mode="clamped", top_traction_MPa=40.0),
        ]

    def test_model_a_complete_fields_and_diagnostics(self) -> None:
        res_a = run_simulation("FULL", self.conds, self.cfg)
        self.assertEqual(res_a.model_type, "FULL")
        self.assertEqual(set(res_a.spec.active_edges), set(COUPLING_GRAPH.keys()))
        out = res_a.outputs[1]
        self.assertTrue(out.diagnostics["converged"])
        self.assertLess(out.boundary_residuals["electrical_power_mismatch"], 0.15)
        self.assertTrue(torch.all(out.mu_eff > 0.0))
        # Plane-strain szz must be populated and non-zero under thermal + clamped stress
        self.assertGreater(torch.max(torch.abs(out.szz)).item(), 1e-4)

        # Reproducibility check
        res_a2 = run_simulation("FULL", self.conds, self.cfg)
        self.assertTrue(torch.allclose(out.current_id, res_a2.outputs[1].current_id))

    def test_model_b_variants_independent_execution(self) -> None:
        for variant in ("BASELINE", "TEMPERATURE_ONLY", "STRESS_ONLY", "NO_INTERACTION", "CONSTANT_PROPERTY"):
            res_b = run_simulation(variant, self.conds, self.cfg)
            self.assertEqual(res_b.model_type, variant)
            self.assertTrue(all(o.diagnostics["converged"] for o in res_b.outputs))
            self.assertGreater(len(res_b.spec.omitted_terms), 0)

    def test_strict_fair_comparison_a_vs_b(self) -> None:
        cmp_base = compare_model_a_vs_b(self.cfg, model_b_type="BASELINE", conditions=self.conds)
        self.assertTrue(cmp_base["fair_comparison_verified"])
        self.assertGreater(cmp_base["discrepancy_b_vs_a"]["current_id_nrmse"], 0.01)

        # Model B4 (constant property) must differ even more than B3 (no interaction)
        cmp_b3 = compare_model_a_vs_b(self.cfg, model_b_type="NO_INTERACTION", conditions=self.conds)
        cmp_b4 = compare_model_a_vs_b(self.cfg, model_b_type="CONSTANT_PROPERTY", conditions=self.conds)
        self.assertGreater(
            cmp_b4["discrepancy_b_vs_a"]["current_id_nrmse"],
            cmp_b3["discrepancy_b_vs_a"]["current_id_nrmse"],
        )

    def test_ai_discovered_model_type_interface(self) -> None:
        law = lambda th, sh, em: torch.clamp(1.0 - 0.45 * th + 0.35 * sh - 0.12 * th * sh, min=0.05)
        res_ai = run_simulation("AI_DISCOVERED", self.conds, self.cfg, discovered_law=law)
        res_a = run_simulation("FULL", self.conds, self.cfg)
        self.assertTrue(
            np.allclose(
                res_ai.outputs[0].current_id.numpy(),
                res_a.outputs[0].current_id.numpy(),
                atol=1e-12,
            )
        )


if __name__ == "__main__":
    unittest.main()
