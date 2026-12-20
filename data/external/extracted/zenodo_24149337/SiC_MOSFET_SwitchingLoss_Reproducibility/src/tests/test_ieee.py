"""Regression tests for the IEEE Access experiments (run after run_all.sh)."""
import json, sys, unittest
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ROOT = Path(__file__).resolve().parent.parent.parent
R2 = ROOT / 'results' / 'paper'


class IEEEResults(unittest.TestCase):
    def test_ladder_reference(self):
        s = pd.read_csv(R2 / 'A_protocol_ladder_summary.csv').set_index(['protocol', 'learner'])
        self.assertAlmostEqual(s.loc[('manufacturer_ood', 'XGBoost'), 'MAE_mean'], 166.003, places=2)
        self.assertAlmostEqual(s.loc[('row_random', 'XGBoost'), 'MAE_mean'], 58.315, places=2)
        self.assertGreater(s.loc[('manufacturer_ood', 'MLP'), 'MAE_mean'], s.loc[('manufacturer_ood', 'XGBoost'), 'MAE_mean'])

    def test_physics_gain(self):
        g = json.loads((R2 / 'run_metadata.json').read_text())['physics_gain']
        self.assertAlmostEqual(g['MAE_raw'], 194.3903, places=3)
        self.assertAlmostEqual(g['MAE_physics'], 166.3582, places=3)
        self.assertGreater(g['delta_MAE_curve_bootstrap_95CI'][0], 0)

    def test_scaling_law(self):
        a = pd.read_csv(R2 / 'C_anchored_summary.csv').set_index(['method', 'scope'])
        self.assertAlmostEqual(a.loc[('scaling_law_fitted', 'pooled'), 'MAE_mean'], 86.625, places=2)
        self.assertEqual(int(a.loc[('scaling_law_fitted', 'pooled'), 'N']), 225)
        co = pd.read_csv(R2 / 'C_scaling_law_coefficients.csv')
        self.assertTrue(((co.lr_V > 1.9) & (co.lr_V < 2.1)).all())

    def test_anchor_excluded(self):
        p = pd.read_csv(R2 / 'C_anchored_predictions_per_seed.csv')
        self.assertEqual(int(p[p.seed == p.seed.min()].is_anchor.sum()), 15)

    def test_cp_reference(self):
        r = pd.read_csv(R2 / 'D_cp_variants_per_run.csv')
        g = r[(r.base == 'scaling_law') & (r.score == 'log') & (r.calibration == 'source_curve')]
        self.assertAlmostEqual(g.groupby('manufacturer').coverage.mean().mean(), 0.9467, places=3)
        self.assertEqual(len(g), 50)
        t = r[(r.base == 'scaling_law') & (r.score == 'log') & (r.calibration == 'target_point') & np.isclose(r.frac, .2)]
        self.assertEqual(int((~np.isfinite(t.q)).sum()), 20)

    def test_robustness(self):
        r = pd.read_csv(R2 / 'E_oneshot_robustness.csv').set_index('variant')
        self.assertAlmostEqual(r.loc['only points differing from anchor in exactly 1 condition', 'reduction_pct_vs_zero_shot'], 63.49, places=1)
        self.assertLess(r.loc['only points differing from anchor in >=2 conditions', 'reduction_pct_vs_zero_shot'], 0)
        e = json.loads((R2 / 'E_effect_size_summary.json').read_text())
        self.assertEqual(e['oneshot']['improved'], 11)
        self.assertAlmostEqual(e['oneshot']['wilcoxon_p_two_sided'], 0.0730, places=3)

    def test_external_dpt(self):
        x = pd.read_csv(ROOT / 'data/external_3.3kV_DPT/PUBLIC_DPT_36_SOURCE_LABELED.csv')
        nc = x[x.source_id == 'NC2021']
        self.assertEqual(len(nc), 27)
        self.assertTrue(np.allclose(nc.Eon_uJ + nc.Eoff_uJ, nc.Esw_uJ))
        r = nc[(nc.test_VDD_V == 1500) & (nc.test_ID_A == 30) & (nc.test_Tj_C == 25)].iloc[0]
        self.assertEqual((r.Eon_uJ, r.Eoff_uJ), (5100.0, 1400.0))  # Tables 2.2/2.3 of the source, in mJ x 1000
        s = json.loads((R2 / 'F_external_summary.json').read_text())
        self.assertFalse(s['zero_shot_evaluated'])
        self.assertAlmostEqual(s['primary']['Esw']['scaling law fitted on 1200 V cohort']['MAPE_pct'], 22.4, places=1)
        self.assertEqual(s['all_anchor_wins']['Esw']['vs V-I rule'], 12)
        self.assertEqual(s['screened_out_records'], 9)

    def test_reviewer_checks(self):
        g = pd.read_csv(R2 / 'G_scaling_law_independent.csv').set_index(['scope', 'coefficient'])
        self.assertFalse(bool(g.loc[('Wolfspeed', 'lr_V'), 'identifiable']))
        self.assertAlmostEqual(g.loc[('all five (pooled)', 'lr_V'), 'estimate'], 1.990, places=2)
        c = pd.read_csv(R2 / 'G_cp_calibration_grouping.csv')
        self.assertEqual(len(c), 5 * 10 * 2 * 2 * 2)
        r = pd.read_csv(R2 / 'E_oneshot_robustness.csv').set_index('variant')
        n0 = r.loc['only points at the anchor condition (0 conditions differ)', 'N']
        n1 = r.loc['only points differing from anchor in exactly 1 condition', 'N']
        n2 = r.loc['only points differing from anchor in >=2 conditions', 'N']
        self.assertEqual(int(n0 + n1 + n2), 225)
        x = pd.read_csv(R2 / 'F_external_points_primary_anchor.csv')
        self.assertIn('pi_centre_split_law_uJ', x.columns)  # interval centred on the split-fitted law


if __name__ == '__main__':
    unittest.main(verbosity=2)
