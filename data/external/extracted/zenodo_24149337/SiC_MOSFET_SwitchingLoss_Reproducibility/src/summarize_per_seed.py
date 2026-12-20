#!/usr/bin/env python3
"""Seed-level summary tables (MAE, RMSE, R², MAPE, coverage) gathered from results/base and results/paper.

Writes results/per_seed/:
  01_protocol_ladder_by_seed.csv            five learners (+ XGBoost with raw features) x four protocols x 10 seeds
  02_physics_feature_gain_by_seed.csv       manufacturer-held-out MAE with raw vs physics-aware features
  03_oneshot_methods_by_seed.csv            zero-shot vs one-shot methods, pooled and per held-out manufacturer
  04_conformal_coverage_by_seed.csv         split-CP variants (Table VI): macro / lowest-manufacturer coverage per seed
  05_thesis_conformal_coverage_by_seed.csv  thesis replication (absolute score, source and target calibration)
  06_calibration_grouping_by_seed.csv       calibration curves drawn by curve vs by device (Section V-E)
  07_external_dpt_coverage_by_split_seed.csv  external 3.3 kV check, coverage per calibration split seed
  ALL_metrics_by_seed_long.csv              all of the above in one long table (analysis, setting, seed, metric, value)
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
root = ap.parse_args().root
B, P = root / 'results' / 'base', root / 'results' / 'paper'
O = root / 'results' / 'per_seed'; O.mkdir(parents=True, exist_ok=True)
long = []


def add_long(df, analysis, setting_cols, metric_cols):
    for _, r in df.iterrows():
        setting = ' | '.join(f'{c}={r[c]}' for c in setting_cols)
        for m in metric_cols:
            long.append({'analysis': analysis, 'setting': setting, 'seed': int(r['seed']), 'metric': m, 'value': r[m]})


a = pd.read_csv(P / 'A_protocol_ladder_per_seed.csv')[['protocol', 'learner', 'seed', 'MAE', 'RMSE', 'R2', 'MAPE']]
a = a.rename(columns={'MAE': 'MAE_uJ', 'RMSE': 'RMSE_uJ', 'MAPE': 'MAPE_pct'})
a.to_csv(O / '01_protocol_ladder_by_seed.csv', index=False, float_format='%.4f')
add_long(a, 'protocol ladder (Table II)', ['protocol', 'learner'], ['MAE_uJ', 'RMSE_uJ', 'R2', 'MAPE_pct'])

b = pd.read_csv(P / 'B_physics_gain_per_seed.csv').rename(columns={'MAE_physics': 'MAE_physics_uJ', 'MAE_raw': 'MAE_raw_uJ'})
b.to_csv(O / '02_physics_feature_gain_by_seed.csv', index=False, float_format='%.4f')
add_long(b.assign(features='raw vs physics-aware'), 'physics-aware features (Section V-B)', ['features'], ['MAE_raw_uJ', 'MAE_physics_uJ', 'gain_pct'])

c = pd.read_csv(P / 'C_anchored_metrics_per_seed.csv')[['method', 'scope', 'seed', 'N', 'MAE', 'RMSE', 'R2', 'MAPE']]
c = c.rename(columns={'scope': 'held_out_manufacturer', 'MAE': 'MAE_uJ', 'RMSE': 'RMSE_uJ', 'MAPE': 'MAPE_pct'})
c.to_csv(O / '03_oneshot_methods_by_seed.csv', index=False, float_format='%.4f')
add_long(c, 'one-shot methods (Table III)', ['method', 'held_out_manufacturer'], ['MAE_uJ', 'RMSE_uJ', 'R2', 'MAPE_pct'])

d = pd.read_csv(P / 'D_cp_variants_per_run.csv'); d['finite'] = np.isfinite(d.q)
d4 = d.groupby(['base', 'score', 'calibration', 'frac', 'seed'], sort=False).agg(
    macro_coverage=('coverage', 'mean'), min_manufacturer_coverage=('coverage', 'min'),
    median_rel_width=('median_rel_width', 'median'), infinite_interval_runs=('finite', lambda s: int((~s).sum()))).reset_index()
d4.rename(columns={'frac': 'target_calibration_fraction'}).to_csv(O / '04_conformal_coverage_by_seed.csv', index=False, float_format='%.4f')
add_long(d4, 'split conformal prediction (Table VI)', ['base', 'score', 'calibration', 'frac'], ['macro_coverage', 'min_manufacturer_coverage', 'median_rel_width'])

s = pd.read_csv(B / 'cp_source_per_run.csv'); t = pd.read_csv(B / 'cp_target_per_run.csv')
s5 = s.groupby(['policy', 'seed']).agg(macro_coverage=('coverage', 'mean'), min_manufacturer_coverage=('coverage', 'min'),
                                       mean_MPIW_uJ=('MPIW_uJ', 'mean')).reset_index().assign(calibration='source', target_fraction=0.0)
t5 = t.groupby(['policy', 'frac', 'seed']).agg(macro_coverage=('coverage', 'mean'), min_manufacturer_coverage=('coverage', 'min'),
                                               infinite_interval_runs=('infinite_interval', 'sum')).reset_index().rename(columns={'frac': 'target_fraction'}).assign(calibration='target')
e5 = pd.concat([s5, t5], ignore_index=True)[['calibration', 'policy', 'target_fraction', 'seed', 'macro_coverage', 'min_manufacturer_coverage', 'mean_MPIW_uJ', 'infinite_interval_runs']]
e5.to_csv(O / '05_thesis_conformal_coverage_by_seed.csv', index=False, float_format='%.4f')
add_long(e5, 'thesis conformal replication (absolute score)', ['calibration', 'policy', 'target_fraction'], ['macro_coverage', 'min_manufacturer_coverage'])

g = pd.read_csv(P / 'G_cp_calibration_grouping.csv')
g6 = g.groupby(['grouping', 'base', 'score', 'seed'], sort=False).agg(macro_coverage=('coverage', 'mean'), min_manufacturer_coverage=('coverage', 'min'),
                                                                     median_rel_width=('median_rel_width', 'median')).reset_index()
g6.to_csv(O / '06_calibration_grouping_by_seed.csv', index=False, float_format='%.4f')
add_long(g6, 'calibration grouping (Section V-E)', ['grouping', 'base', 'score'], ['macro_coverage', 'min_manufacturer_coverage', 'median_rel_width'])

f = pd.read_csv(P / 'F_external_cp_splits.csv')
f.to_csv(O / '07_external_dpt_coverage_by_split_seed.csv', index=False, float_format='%.4f')
add_long(f, 'external 3.3 kV DPT check (Section V-F)', ['grouping', 'component'],
         ['interval_factor', 'coverage_primary_anchor', 'coverage_mean_all_anchors', 'coverage_mean_500V_anchors'])

L = pd.DataFrame(long); L.to_csv(O / 'ALL_metrics_by_seed_long.csv', index=False, float_format='%.6g')
print('per-seed tables written to', O.relative_to(root).as_posix(), '| rows in long table:', len(L))
