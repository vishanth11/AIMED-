"""Consistency of the data folder: voltage-class files are exact subsets of the 45-device master tables."""
import unittest
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
D = ROOT / 'data'


class DataLayout(unittest.TestCase):
    def test_voltage_class_subsets(self):
        raw = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Raw_v3.csv', dtype=str)
        mod = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv', dtype=str)
        r12 = pd.read_csv(D / '1200V/SiC_SwitchingLoss_1200V_Raw.csv', dtype=str)
        r67 = pd.read_csv(D / '650V_1700V/SiC_SwitchingLoss_650V_1700V_Raw.csv', dtype=str)
        m67 = pd.read_csv(D / '650V_1700V/SiC_SwitchingLoss_650V_1700V_Modeling.csv', dtype=str)
        pd.testing.assert_frame_equal(r12.reset_index(drop=True), raw[raw.voltage_class_V == '1200'].reset_index(drop=True))
        pd.testing.assert_frame_equal(r67.reset_index(drop=True), raw[raw.voltage_class_V.isin(['600', '1700'])].reset_index(drop=True))
        pd.testing.assert_frame_equal(m67.reset_index(drop=True), mod[mod.voltage_class_V.isin(['600', '1700'])].reset_index(drop=True))
        self.assertEqual((len(raw), len(r12), len(r67)), (283, 242, 41))

    def test_cohort_in_master(self):
        c = pd.read_csv(D / '1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
        mod = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv')
        self.assertEqual(len(c), 240)
        self.assertTrue(set(c.row_id) <= set(mod[mod.voltage_class_V == 1200].row_id))
        self.assertEqual((c.device_key.nunique(), c.manufacturer.nunique(), c.curve_id.nunique()), (15, 5, 62))

    def test_per_seed_tables(self):
        P = ROOT / 'results' / 'per_seed'
        a = pd.read_csv(P / '01_protocol_ladder_by_seed.csv')
        self.assertEqual(a.seed.nunique(), 10)
        self.assertTrue({'MAE_uJ', 'RMSE_uJ', 'R2', 'MAPE_pct'} <= set(a.columns))
        d = pd.read_csv(P / '04_conformal_coverage_by_seed.csv')
        self.assertTrue(d.macro_coverage.between(0, 1).all())

    def test_result_tables(self):
        T = ROOT / 'results' / 'tables'
        names = sorted(p.stem for p in T.glob('T*.csv'))
        self.assertEqual(len(names), 16)
        inv = pd.read_csv(T / 'T01_dataset_inventory.csv').set_index('manufacturer').loc['TOTAL']
        self.assertEqual((int(inv.devices), int(inv.raw_records), int(inv.usable_records)), (45, 283, 281))
        lc = pd.read_csv(T / 'T03_learner_comparison.csv')
        self.assertTrue({'Random Forest', 'MLP', 'XGBoost (physics-aware features)'} <= set(lc.learner))
        self.assertTrue((T / 'SiC_SwitchingLoss_Results_Tables.xlsx').stat().st_size > 10000)


if __name__ == '__main__':
    unittest.main(verbosity=2)
