#!/usr/bin/env python3
"""Robustness and device-level statistics of the one-shot gain (reviewer items A and B).

Uses the saved manufacturer-held-out predictions in results/paper/C_anchored_predictions_per_seed.csv
(models are not refitted; every variant only changes which non-anchor points are scored) and
results/paper/A_ood_predictions_per_seed.csv for the physics-feature gain.
Outputs (results/paper/):
  E_oneshot_robustness.csv        evaluation-set variants (A)
  E_oneshot_device_jackknife.csv  reduction with each device removed from evaluation (A)
  E_device_effects_oneshot.csv    per-device MAE, difference and ratio (B)
  E_device_effects_physics.csv    per-device effect of physics-aware features (B)
  E_manufacturer_effects.csv      per-manufacturer effect sizes for both comparisons (B)
  E_effect_size_summary.json      device-level summary statistics (B)
  E_cp_infinite_handling.csv      CP coverage with and without runs that produced infinite intervals
"""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon, binomtest

SEED0 = 20261013
ap = argparse.ArgumentParser(); ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
root = ap.parse_args().root
R2 = root / 'results' / 'paper'
c = pd.read_csv(root / 'data/1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
anc = pd.read_csv(R2 / 'C_anchor_points.csv')
P = pd.read_csv(R2 / 'C_anchored_predictions_per_seed.csv')
P = P[~P.is_anchor].merge(c[['row_id', 'VDD_V', 'ID_A', 'Rg_ext_ohm', 'temperature_C']], on='row_id')
METH = ['zero_shot_XGB', 'scaling_rule_VI', 'scaling_law_fitted']


def mae(d, m):
    return float(np.mean(np.abs(d.y_uJ - d[m])))


def r2(d, m):
    y = d.y_uJ.to_numpy()
    if len(y) < 2:
        return float('nan')
    return float(1 - np.sum((y - d[m]) ** 2) / np.sum((y - y.mean()) ** 2))


# ---- define evaluation subsets ------------------------------------------------------------
ar = anc.set_index('device_key')
def n_shared(row):
    a = ar.loc[row.device_key]
    return int(np.isclose(row.VDD_V, a.VDD_V)) + int(np.isclose(row.ID_A, a.ID_A)) + \
        int(np.isclose(row.Rg_ext_ohm, a.Rg_ext_ohm)) + int(np.isclose(row.temperature_C, a.temperature_C))
P['shared_conditions'] = P.apply(n_shared, axis=1)
anchor_curves = {}
for dk, a in ar.iterrows():
    d = c[c.device_key == dk]
    through = d[np.isclose(d.VDD_V, a.VDD_V) & np.isclose(d.ID_A, a.ID_A) & np.isclose(d.Rg_ext_ohm, a.Rg_ext_ohm)
                & np.isclose(d.temperature_C, a.temperature_C)].curve_id.unique()
    anchor_curves[dk] = set(through)
P['on_anchor_curve'] = [cv in anchor_curves[dk] for dk, cv in zip(P.device_key, P.curve_id)]
other_max = c.groupby('manufacturer').Etot_calc_uJ.max()
P['beyond_source_range'] = [y > other_max.drop(m).max() for y, m in zip(P.y_uJ, P.manufacturer)]
p95 = c.Etot_calc_uJ.quantile(.95)
seed0 = P[P.seed == SEED0]
dev_sl = seed0.assign(e=np.abs(seed0.y_uJ - seed0.scaling_law_fitted)).groupby('device_key').e.mean()
dev_zs = seed0.assign(e=np.abs(seed0.y_uJ - seed0.zero_shot_XGB)).groupby('device_key').e.mean()
worst_zs, worst_sl = dev_zs.idxmax(), dev_sl.idxmax()
table_devices = set(anc[anc.rule == 'datasheet_table'].device_key)

variants = {
    'all non-anchor points': lambda d: d,
    'devices with a datasheet-table anchor only (14)': lambda d: d[d.device_key.isin(table_devices)],
    'excluding curves through the anchor condition': lambda d: d[~d.on_anchor_curve],
    'only points at the anchor condition (0 conditions differ)': lambda d: d[d.shared_conditions == 4],
    'only points differing from anchor in exactly 1 condition': lambda d: d[d.shared_conditions == 3],
    'only points differing from anchor in >=2 conditions': lambda d: d[d.shared_conditions <= 2],
    f'excluding E_sw above source-manufacturer range': lambda d: d[~d.beyond_source_range],
    f'excluding top 5% E_sw (> {p95:.0f} uJ)': lambda d: d[d.y_uJ <= p95],
    f'excluding worst zero-shot device ({worst_zs})': lambda d: d[d.device_key != worst_zs],
    f'excluding worst scaling-law device ({worst_sl})': lambda d: d[d.device_key != worst_sl],
    'table anchors only + excluding both worst devices': lambda d: d[d.device_key.isin(table_devices) & ~d.device_key.isin([worst_zs, worst_sl])],
}
rows = []
for name, f in variants.items():
    for s, d in P.groupby('seed'):
        d = f(d)
        rec = {'variant': name, 'seed': s, 'N': len(d), 'devices': d.device_key.nunique()}
        for m in METH:
            rec[f'MAE_{m}'] = mae(d, m); rec[f'R2_{m}'] = r2(d, m)
        rows.append(rec)
rob = pd.DataFrame(rows)
summ = rob.groupby('variant', sort=False).mean(numeric_only=True).drop(columns='seed').reset_index()
summ['reduction_pct_vs_zero_shot'] = 100 * (summ.MAE_zero_shot_XGB - summ.MAE_scaling_law_fitted) / summ.MAE_zero_shot_XGB
summ.to_csv(R2 / 'E_oneshot_robustness.csv', index=False, float_format='%.4f')

jk = []
for dk in sorted(P.device_key.unique()):
    d = P[P.device_key != dk]
    z = np.mean([mae(g, 'zero_shot_XGB') for _, g in d.groupby('seed')]); s = np.mean([mae(g, 'scaling_law_fitted') for _, g in d.groupby('seed')])
    jk.append({'excluded_device': dk, 'MAE_zero_shot': z, 'MAE_scaling_law': s, 'reduction_pct': 100 * (z - s) / z})
jk = pd.DataFrame(jk); jk.to_csv(R2 / 'E_oneshot_device_jackknife.csv', index=False, float_format='%.4f')


# ---- device-level effect sizes ----------------------------------------------------------------
def device_effects(err_a, err_b, keys, label_a, label_b):
    d = pd.DataFrame({'device_key': keys, 'a': err_a, 'b': err_b}).groupby('device_key')[['a', 'b']].mean()
    d = d.rename(columns={'a': f'MAE_{label_a}', 'b': f'MAE_{label_b}'})
    d['difference_uJ'] = d[f'MAE_{label_a}'] - d[f'MAE_{label_b}']
    d['ratio'] = d[f'MAE_{label_b}'] / d[f'MAE_{label_a}']
    d['manufacturer'] = [c.loc[c.device_key == k, 'manufacturer'].iloc[0] for k in d.index]
    return d.reset_index()


def summarize(d, label_a, label_b, boot=5000):
    diff = d.difference_uJ.to_numpy(); ratio = d.ratio.to_numpy(); n = len(d)
    rng = np.random.default_rng(SEED0)
    bm = [np.mean(diff[rng.integers(n, size=n)]) for _ in range(boot)]
    lr = np.log(ratio)
    bg = [np.exp(np.mean(lr[rng.integers(n, size=n)])) for _ in range(boot)]
    walsh = np.sort([(diff[i] + diff[j]) / 2 for i in range(n) for j in range(i, n)])
    return {'comparison': f'{label_a} vs {label_b}', 'devices': n, 'improved': int((diff > 0).sum()),
            'mean_difference_uJ': float(diff.mean()), 'mean_difference_device_bootstrap_95CI': [float(np.quantile(bm, .025)), float(np.quantile(bm, .975))],
            'median_difference_uJ': float(np.median(diff)), 'hodges_lehmann_uJ': float(np.median(walsh)),
            'geometric_mean_MAE_ratio': float(np.exp(lr.mean())), 'geometric_mean_ratio_device_bootstrap_95CI': [float(np.quantile(bg, .025)), float(np.quantile(bg, .975))],
            'median_relative_reduction_pct': float(100 * np.median(1 - ratio)),
            'wilcoxon_p_two_sided': float(wilcoxon(diff).pvalue), 'sign_test_p_two_sided': float(binomtest(int((diff > 0).sum()), n).pvalue),
            'note': 'device bootstrap resamples the 15 devices; inference is conditional on the five manufacturers studied'}


d1 = device_effects(np.abs(seed0.y_uJ - seed0.zero_shot_XGB).to_numpy(), np.abs(seed0.y_uJ - seed0.scaling_law_fitted).to_numpy(),
                    seed0.device_key.to_numpy(), 'zero_shot', 'scaling_law')
d1.to_csv(R2 / 'E_device_effects_oneshot.csv', index=False, float_format='%.4f')
oof = pd.read_csv(R2 / 'A_ood_predictions_per_seed.csv')
oof = oof[(oof.protocol == 'manufacturer_ood') & (oof.seed == SEED0)]
y = c.set_index('row_id').Etot_calc_uJ
pr = oof[oof.learner == 'XGBoost_raw'].set_index('row_id').pred_uJ; pp = oof[oof.learner == 'XGBoost'].set_index('row_id').pred_uJ
d2 = device_effects(np.abs(y - pr.loc[y.index]).to_numpy(), np.abs(y - pp.loc[y.index]).to_numpy(),
                    c.set_index('row_id').loc[y.index, 'device_key'].to_numpy(), 'raw_features', 'physics_features')
d2.to_csv(R2 / 'E_device_effects_physics.csv', index=False, float_format='%.4f')
summary = {'oneshot': summarize(d1, 'zero_shot', 'scaling_law'), 'physics': summarize(d2, 'raw_features', 'physics_features'),
           'worst_zero_shot_device': worst_zs, 'worst_scaling_law_device': worst_sl, 'top5pct_threshold_uJ': float(p95)}
mf = []
for lab, d in (('oneshot', d1), ('physics', d2)):
    a_, b_ = d.columns[1], d.columns[2]
    g = d.groupby('manufacturer')[[a_, b_]].mean()
    for m, r in g.iterrows():
        mf.append({'comparison': lab, 'manufacturer': m, 'device_mean_MAE_before': r[a_], 'device_mean_MAE_after': r[b_],
                   'difference_uJ': r[a_] - r[b_], 'relative_change_pct': 100 * (r[b_] - r[a_]) / r[a_]})
pd.DataFrame(mf).to_csv(R2 / 'E_manufacturer_effects.csv', index=False, float_format='%.4f')
(R2 / 'E_effect_size_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')

# ---- conformal: infinite-interval handling ----------------------------------------------------
cp = pd.read_csv(R2 / 'D_cp_variants_per_run.csv'); cp['finite'] = np.isfinite(cp.q)
rows = []
for k, g in cp.groupby(['base', 'score', 'calibration', 'frac'], sort=False):
    fin = g[g.finite]
    rows.append({'base': k[0], 'score': k[1], 'calibration': k[2], 'frac': k[3], 'runs': len(g), 'infinite_runs': int((~g.finite).sum()),
                 'macro_coverage_all_runs': g.groupby('manufacturer').coverage.mean().mean(),
                 'macro_coverage_finite_runs': (fin.groupby('manufacturer').coverage.mean().mean() if len(fin) else np.nan)})
pd.DataFrame(rows).to_csv(R2 / 'E_cp_infinite_handling.csv', index=False, float_format='%.4f')
print(summ.round(2).to_string()); print(json.dumps(summary, indent=1)); print(jk.round(1).to_string())
