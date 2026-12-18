"""Verification tests for AIMED Stage 2 (True profiles, confounding, sensor assimilation, UQ, 6 decoys)."""

from __future__ import annotations

import unittest

from aimed.config import apply_profile, load_config
from aimed.confounding import run_confounding_study
from aimed.constraints import evaluate_decoys_and_ablation
from aimed.data import generate_dataset
from aimed.hidden_fields import compare_observed_vs_hidden
from aimed.identifiability import analyze_identifiability, structural_lumped_check
from aimed.uncertainty import evaluate_noise_robustness_and_calibration, run_bootstrap_ensemble


class TestAIMEDStage2(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = apply_profile(load_config(), "quick")

    def test_structural_fim_and_true_profile_likelihood(self) -> None:
        st = structural_lumped_check()
        self.assertEqual(st["passive_rank"], 2)
        self.assertEqual(st["active_rank"], 3)

        ds_passive = generate_dataset(self.cfg, noise_level=0.05, include_mechanical_variants=False)
        rep_p = analyze_identifiability(self.cfg, ds_passive["observables"], compute_true_profiles=False)
        self.assertIn(rep_p.overall_status, ("Partially identifiable", "Non-identifiable"))
        self.assertIn("insufficient information", rep_p.message)

        ds_full = generate_dataset(self.cfg, noise_level=0.005, include_mechanical_variants=True)
        rep_f = analyze_identifiability(self.cfg, ds_full["observables"], compute_true_profiles=True)
        self.assertLess(rep_f.condition_number, rep_p.condition_number)
        self.assertIn("a1", rep_f.profile_curves)
        self.assertEqual(len(rep_f.profile_curves["a1"]["grid"]), 7)

    def test_three_way_confounding_separation(self) -> None:
        res = run_confounding_study(self.cfg)
        self.assertEqual(res["intervention_winner"], "stress_mobility")
        self.assertGreater(res["intervention_separation_margin"], 0.005)

    def test_hidden_fields_exp_a_b_c(self) -> None:
        res = compare_observed_vs_hidden(self.cfg, sensor_counts=(1, 4), noise_level=0.005)
        self.assertLess(max(res["experiment_a"]["rel_errors"].values()), 1e-6)
        b_by_n = {row["n_sensors"]: row for row in res["experiment_b"]}
        self.assertEqual(b_by_n[1]["status"], "insufficient information")
        self.assertIn("Experiment C", b_by_n[1]["experiment"])
        self.assertIn("Experiment B", b_by_n[4]["experiment"])
        self.assertLess(b_by_n[4]["theta_field_nrmse"], 0.15)

    def test_uncertainty_bootstrap_multilevel_calibration(self) -> None:
        ds = generate_dataset(self.cfg, noise_level=0.01, n_sensors=4)
        ens = run_bootstrap_ensemble(self.cfg, ds, n_members=3)
        self.assertEqual(ens["n_members"], 3)
        self.assertIn("theta", ens["term_frequencies"])

        rob_cal = evaluate_noise_robustness_and_calibration(
            self.cfg, noise_levels=(0.0, 0.05), n_calibration_trials=3, n_ensemble=3
        )
        self.assertEqual(len(rob_cal["noise_robustness"]), 2)
        for lvl in ("50", "80", "90", "95"):
            self.assertIn(lvl, rob_cal["coverage_by_level_quantile"])

    def test_six_decoys_and_constraint_ablation(self) -> None:
        rep = evaluate_decoys_and_ablation(self.cfg)
        self.assertTrue(rep["truth"]["admissible_full"])
        for decoy_name in (
            "negative_mobility_decoy",
            "wrong_temp_dependence_decoy",
            "wrong_stress_interaction_decoy",
            "dimensionally_inconsistent_decoy",
            "energy_violation_decoy",
            "continuity_violation_decoy",
        ):
            self.assertFalse(rep[decoy_name]["admissible_full"], f"{decoy_name} should be rejected")
        self.assertTrue(rep["negative_mobility_decoy"]["admissible_ablate_positivity"])
        self.assertTrue(rep["wrong_temp_dependence_decoy"]["admissible_ablate_monotonicity"])
        self.assertTrue(rep["dimensionally_inconsistent_decoy"]["admissible_ablate_dimensional"])
        self.assertTrue(rep["energy_violation_decoy"]["admissible_ablate_energy"])
        self.assertTrue(rep["continuity_violation_decoy"]["admissible_ablate_continuity"])


if __name__ == "__main__":
    unittest.main()
