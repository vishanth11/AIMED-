"""Non-statistical and replication assertions for the thesis companion code."""
import sys, unittest, json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from reproduce import calc_q

class ConformalTests(unittest.TestCase):
    def test_kth_exact(self):
        q,k,n=calc_q(np.arange(1,21),.10,'correct')
        self.assertEqual(k,19);self.assertEqual(q,19)
    def test_numpy_higher_off_by_one(self):
        q,k,n=calc_q(np.arange(1,21),.10,'legacy_higher')
        self.assertEqual(k,19);self.assertEqual(q,20)
    def test_small_calibration_infinite(self):
        q,k,n=calc_q([10,20],.10,'correct')
        self.assertEqual(k,3);self.assertTrue(np.isinf(q))
        c,k,n=calc_q([10,20],.10,'legacy_clip')
        self.assertEqual(c,20)
    def test_full_calibration_nine(self):
        q,k,n=calc_q(np.arange(9),.10,'correct')
        self.assertTrue(np.isfinite(q))
    def test_run_matches_reference(self):
        root=Path(__file__).resolve().parent.parent.parent
        s=json.loads((root/'results'/'base'/'replication_summary.json').read_text())
        self.assertAlmostEqual(s['main_mfr_OOD']['MAE'],166.35822634,places=5)
        self.assertAlmostEqual(s['source_cp']['legacy_higher']['macro_coverage_pct'],86.67471438,places=5)
        self.assertAlmostEqual(s['target_cp']['legacy_clip']['50']['macro_coverage_pct'],91.325399,places=4)
        self.assertAlmostEqual(s['source_cp']['correct']['macro_coverage_pct'],83.8398028286,places=5)
        self.assertAlmostEqual(s['target_cp']['correct']['50']['macro_coverage_pct'],89.0195013356,places=5)
        self.assertEqual(s['target_cp']['correct']['20']['infinite_runs'],22)
        self.assertEqual(s['target_cp']['correct']['30']['infinite_runs'],4)

if __name__=='__main__':unittest.main(verbosity=2)
