#!/usr/bin/env python3
"""Collect every number quoted in the manuscript from the result files into numbers.json."""
import argparse, json
from pathlib import Path
import pandas as pd
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
root = ap.parse_args().root
R1, R2 = root / 'results' / 'base', root / 'results' / 'paper'
N = {}
f1 = lambda v: f'{v:.1f}'
f3 = lambda v: f'{v:.3f}'
pct = lambda v: f'{100 * v:.1f}'

audit = json.loads((R1 / 'data_audit.json').read_text())
N['raw'] = audit['raw_count']; N['used'] = audit['used_count']; N['devices'] = audit['devices']
N['mfrs'] = audit['manufacturers']; N['cohort'] = audit['cohort_1200']; N['cohort_dev'] = audit['cohort_1200_devices']
N['qA'] = audit['quality_1200']['A']; N['qB'] = audit['quality_1200']['B']
N['v600'] = audit['voltage_points']['600']; N['v1700'] = audit['voltage_points']['1700']
c = pd.read_csv(root / 'data/1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
N['curves'] = int(c.curve_id.nunique())
N['mfr_counts'] = c.manufacturer.value_counts().to_dict()
N['mfr_curves'] = c.groupby('manufacturer').curve_id.nunique().to_dict()
N['esw_median'] = f1(c.Etot_calc_uJ.median()); N['esw_min'] = f1(c.Etot_calc_uJ.min()); N['esw_max'] = f1(c.Etot_calc_uJ.max())

# A. ladder
s = pd.read_csv(R2 / 'A_protocol_ladder_summary.csv')
lad = {}
for _, r in s.iterrows():
    lad[f'{r.protocol}|{r.learner}'] = {'MAE': f1(r.MAE_mean), 'MAEsd': ('–' if pd.isna(r.MAE_sd) else f1(r.MAE_sd)),
                                        'R2': f3(r.R2_mean), 'R2sd': ('–' if pd.isna(r.R2_sd) else f3(r.R2_sd)),
                                        'RMSE': f1(r.RMSE_mean), 'MAPE': f1(r.MAPE_mean)}
N['ladder'] = lad
mc = pd.read_csv(R1 / 'models_comparison.csv').set_index('model')
N['seed0'] = {m: {'MAE': f1(mc.loc[m, 'MAE']), 'RMSE': f1(mc.loc[m, 'RMSE']), 'R2': f3(mc.loc[m, 'R2'])} for m in mc.index}
per = pd.read_csv(R1 / 'manufacturer_oof_per_group.csv').set_index('manufacturer')
N['per_mfr'] = {m: {'MAE': f1(per.loc[m, 'MAE']), 'R2': f3(per.loc[m, 'R2'])} for m in per.index}

# B. physics gain
meta = json.loads((R2 / 'run_metadata.json').read_text())
g = meta['physics_gain']
N['gain'] = {'raw': f1(g['MAE_raw']), 'phys': f1(g['MAE_physics']), 'delta': f1(g['delta_MAE_uJ']),
             'pct': f1(100 * g['delta_MAE_uJ'] / g['MAE_raw']), 'ci_lo': f1(g['delta_MAE_curve_bootstrap_95CI'][0]),
             'ci_hi': f1(g['delta_MAE_curve_bootstrap_95CI'][1]), 'p_le0': f'{g["bootstrap_prob_delta_le_0"]:.4f}',
             'wil_p': f'{g["device_wilcoxon_p"]:.2f}', 'dev_imp': g['devices_improved'], 'dev': g['devices'],
             'mfr_imp': g['manufacturers_improved'], 'seed_mean': f1(g['seed_gain_pct_mean']), 'seed_sd': f1(g['seed_gain_pct_sd']),
             'seed_min': f1(g['seed_gain_pct_min']), 'seed_max': f1(g['seed_gain_pct_max'])}

# C. anchored
a = pd.read_csv(R2 / 'C_anchored_summary.csv')
N['anch'] = {f'{r.method}|{r.scope}': {'MAE': f1(r.MAE_mean), 'MAEsd': f1(r.MAE_sd) if not pd.isna(r.MAE_sd) else '–',
                                       'R2': f3(r.R2_mean), 'MAPE': f1(r.MAPE_mean), 'RMSE': f1(r.RMSE_mean), 'N': int(r.N)}
             for _, r in a.iterrows()}
st = meta['anchored_vs_zero_shot']
N['anch_stats'] = {'zs': f1(st['MAE_zero_shot']), 'sl': f1(st['MAE_scaling_law']), 'red': f1(st['reduction_pct']),
                   'ci_lo': f1(st['delta_curve_bootstrap_95CI'][0]), 'ci_hi': f1(st['delta_curve_bootstrap_95CI'][1]),
                   'wil_p': f'{st["device_wilcoxon_p"]:.3f}', 'dev_imp': st['devices_improved'], 'dev': st['devices']}
ra = pd.read_csv(R2 / 'C_random_anchor_sensitivity.csv').groupby('method')[['MAE', 'R2']].agg(['mean', 'std'])
N['rand_anchor'] = {m: {'MAE': f1(ra.loc[m, ('MAE', 'mean')]), 'MAEsd': f1(ra.loc[m, ('MAE', 'std')]),
                        'R2': f'{ra.loc[m, ("R2", "mean")]:.2f}', 'R2sd': f'{ra.loc[m, ("R2", "std")]:.2f}'} for m in ra.index}
co = pd.read_csv(R2 / 'C_scaling_law_coefficients.csv')
N['coef'] = {k: {'min': f'{co[k].min():.2f}', 'max': f'{co[k].max():.2f}'} for k in ['lr_V', 'lr_I', 'lr_Rg']}
N['coef']['dT'] = {'min': f'{100 * co.dT.min():.2f}', 'max': f'{100 * co.dT.max():.2f}'}
N['coef']['intercept_absmax'] = f'{co.intercept.abs().max():.3f}'
N['coef_rows'] = [{'held_out': r.held_out, 'b0': f'{r.intercept:.3f}', 'V': f'{r.lr_V:.2f}', 'I': f'{r.lr_I:.2f}',
                   'Rg': f'{r.lr_Rg:.2f}', 'T': f'{1000 * r.dT:.2f}'} for _, r in co.iterrows()]
anc = pd.read_csv(R2 / 'C_anchor_points.csv')
N['anchors_table'] = int((anc.rule == 'datasheet_table').sum())
ev = pd.read_csv(R2 / 'C_external_voltage_anchored.csv')
N['ext_anch'] = {f'{int(r.voltage_class_V)}|{r.method}': {'MAE': f1(r.MAE), 'N': int(r.N_eval)} for _, r in ev.iterrows()}

# D. CP
cp = pd.read_csv(R2 / 'D_cp_variants_summary.csv')
cpd = {}
for _, r in cp.iterrows():
    key = f'{r.base}|{r.score}|{r.calibration}|{r.frac:.1f}'
    cpd[key] = {'cov': pct(r.macro_coverage), 'min': pct(r.min_mfr_coverage),
                'mpiw': ('∞' if not np.isfinite(r.mean_MPIW_uJ) else f'{r.mean_MPIW_uJ:.0f}'),
                'relw': ('∞' if not np.isfinite(r.median_rel_width) else f'{r.median_rel_width:.2f}'),
                'inf': int(r.infinite_runs), 'runs': int(r.runs)}
N['cp'] = cpd

# robustness from the original package outputs
sh = pd.read_csv(R1 / 'shap_global_macro.csv', index_col=0).iloc[:, 0]
N['shap'] = {k: f1(v) for k, v in sh.head(6).items()}
eo = pd.read_csv(R1 / 'eon_eoff_manufacturer_oof.csv').set_index('target')
N['eon'] = {'MAE': f1(eo.loc['Eon_uJ', 'MAE']), 'R2': f3(eo.loc['Eon_uJ', 'R2'])}
N['eoff'] = {'MAE': f1(eo.loc['Eoff_uJ', 'MAE']), 'R2': f3(eo.loc['Eoff_uJ', 'R2'])}
ex = pd.read_csv(R1 / 'external_voltage_results.csv').set_index('voltage_class_V')
N['ext'] = {str(v): {'N': int(ex.loc[v, 'N']), 'MAE': f1(ex.loc[v, 'MAE']), 'R2': f3(ex.loc[v, 'R2']), 'MAPE': f1(ex.loc[v, 'MAPE'])} for v in ex.index}
bs = pd.read_csv(R1 / 'bootstrap_summary.csv', index_col=0)
N['boot'] = {'mae_med': f1(bs.loc[0.5, 'MAE']), 'mae_lo': f1(bs.loc[0.025, 'MAE']), 'mae_hi': f1(bs.loc[0.975, 'MAE']),
             'r2_med': f3(bs.loc[0.5, 'R2']), 'r2_lo': f3(bs.loc[0.025, 'R2']), 'r2_hi': f3(bs.loc[0.975, 'R2'])}
mcz = pd.read_csv(R1 / 'digitization_MC_independent.csv')
N['mc'] = {'mae': f1(mcz.MAE.mean()), 'sd': f1(mcz.MAE.std()), 'r2': f3(mcz.R2.mean()), 'r2sd': f3(mcz.R2.std()), 'n': len(mcz)}
# SHAP rank stability (pairwise Spearman over held-out manufacturers)
from scipy.stats import spearmanr
psh = pd.read_csv(R1 / 'shap_per_manufacturer.csv', index_col=0)
rh = [spearmanr(psh.iloc[i].rank(ascending=False), psh.iloc[j].rank(ascending=False)).statistic
      for i in range(len(psh)) for j in range(i + 1, len(psh))]
N['shap_rho_mean'] = f3(np.mean(rh)); N['shap_rho_median'] = f3(np.median(rh)); N['shap_rho_min'] = f3(np.min(rh))
src = pd.read_csv(R1 / 'cp_source_summary.csv')
N['thesis_cp_source'] = f1(100 * src[src.policy == 'correct'].coverage.mean())
N['software'] = {k: meta[k] for k in ('python', 'numpy', 'pandas', 'scikit_learn', 'xgboost')}
o = pd.read_csv(R1 / 'manufacturer_oof_predictions.csv'); on = o[o.manufacturer == 'onsemi']
dev_err = on.groupby('device_key').abs_error_uJ.sum(); top = dev_err.idxmax()
other_max = c[c.manufacturer != 'onsemi'].Etot_calc_uJ.max(); ext = on[on.observed_Esw_uJ > other_max]
N['onsemi'] = {'top_device': top.replace('ONS_', ''), 'top_share': f'{100 * dev_err.max() / dev_err.sum():.0f}',
               'n_beyond': int(len(ext)), 'beyond_share': f'{100 * ext.abs_error_uJ.sum() / on.abs_error_uJ.sum():.0f}',
               'other_max': f'{other_max:.0f}'}

# E. robustness and device-level effect sizes
rb = pd.read_csv(R2 / 'E_oneshot_robustness.csv')
N['rob'] = [{'variant': r.variant, 'N': int(r.N), 'devices': int(r.devices), 'zs': f1(r.MAE_zero_shot_XGB), 'vi': f1(r.MAE_scaling_rule_VI),
             'sl': f1(r.MAE_scaling_law_fitted), 'sl_r2': f'{r.R2_scaling_law_fitted:.2f}', 'red': f1(r.reduction_pct_vs_zero_shot)} for _, r in rb.iterrows()]
N['rob_by'] = {r['variant'].split(' (')[0]: r for r in N['rob']}
sub = rb[~rb.variant.str.startswith('only points') & (rb.variant != 'all non-anchor points')]
N['rob_range'] = {'min': f1(sub.reduction_pct_vs_zero_shot.min()), 'max': f1(sub.reduction_pct_vs_zero_shot.max())}
ext_ = rb[rb.variant.str.contains('excluding E_sw|excluding top|worst')]
N['rob_ext_range'] = {'min': f1(ext_.reduction_pct_vs_zero_shot.min()), 'max': f1(ext_.reduction_pct_vs_zero_shot.max())}
jk = pd.read_csv(R2 / 'E_oneshot_device_jackknife.csv')
N['jk'] = {'min': f1(jk.reduction_pct.min()), 'max': f1(jk.reduction_pct.max()), 'min_dev': jk.loc[jk.reduction_pct.idxmin(), 'excluded_device'].split('_', 1)[1]}
es = json.loads((R2 / 'E_effect_size_summary.json').read_text())
def esf(e):
    return {'improved': e['improved'], 'n': e['devices'], 'mean': f1(e['mean_difference_uJ']),
            'mean_lo': f1(e['mean_difference_device_bootstrap_95CI'][0]), 'mean_hi': f1(e['mean_difference_device_bootstrap_95CI'][1]),
            'hl': f1(e['hodges_lehmann_uJ']), 'gm': f'{e["geometric_mean_MAE_ratio"]:.2f}',
            'gm_lo': f'{e["geometric_mean_ratio_device_bootstrap_95CI"][0]:.2f}', 'gm_hi': f'{e["geometric_mean_ratio_device_bootstrap_95CI"][1]:.2f}',
            'med_red': f1(e['median_relative_reduction_pct']), 'wil': f'{e["wilcoxon_p_two_sided"]:.3f}', 'sign': f'{e["sign_test_p_two_sided"]:.3f}'}
N['es_one'] = esf(es['oneshot']); N['es_phys'] = esf(es['physics'])
N['worst_dev'] = es['worst_zero_shot_device'].split('_', 1)[1]; N['p95'] = f'{es["top5pct_threshold_uJ"]:.0f}'
mfe = pd.read_csv(R2 / 'E_manufacturer_effects.csv')
N['mfr_eff'] = {f'{r.comparison}|{r.manufacturer}': f'{r.relative_change_pct:+.0f}' for _, r in mfe.iterrows()}
ih = pd.read_csv(R2 / 'E_cp_infinite_handling.csv')
N['cp_fin'] = {f'{r.base}|{r.score}|{r.calibration}|{r.frac:.1f}': {'all': pct(r.macro_coverage_all_runs),
               'fin': (pct(r.macro_coverage_finite_runs) if not pd.isna(r.macro_coverage_finite_runs) else '–'), 'inf': int(r.infinite_runs)}
               for _, r in ih.iterrows()}
pa = pd.read_csv(R2 / 'C_anchored_predictions_per_seed.csv'); pa = pa[~pa.is_anchor]
N['low_pred'] = {'n': int((pa.zero_shot_XGB < 1).sum()), 'total': int(len(pa))}
sc = R2.parent / 'new_devices_selfcheck' / 'summary.json'
if sc.exists():
    s_ = json.loads(sc.read_text())
    N['selfcheck'] = {'points': s_['points'], 'zs': f1(s_['zero_shot']['MAE']), 'sl': f1(s_['scaling_law']['MAE']), 'cov': pct(s_['scaling_law_PI90_coverage'])}

xs_ = R2 / 'F_external_summary.json'
if xs_.exists():
    X = json.loads(xs_.read_text())
    MK_ = {'const': 'anchor value unchanged', 'vi': 'V-I proportional rule', 'sl': 'scaling law fitted on 1200 V cohort',
           'sum': 'sum of E_on and E_off laws (1200 V)', 'loo': 'in-device power law (LOO, reference only)'}
    pmx = pd.read_csv(R2 / 'F_external_metrics_primary_anchor.csv'); pmx = pmx[pmx.subset == 'all 26 non-anchor points']
    sx = pd.read_csv(R2 / 'F_external_all_anchor_summary.csv')
    sens_ = pd.read_csv(R2 / 'F_external_all_anchor_sensitivity.csv'); sens_['V'] = sens_.anchor.str.extract(r'_(\d+)V_')[0].astype(int)
    exx = pd.read_csv(R2 / 'F_external_exponents.csv').set_index(['component', 'exponent'])
    def mget(comp, k, col='MAPE_pct'):
        r_ = pmx[(pmx.component == comp) & (pmx.method == MK_[k])]
        return f1(r_[col].iloc[0]) if len(r_) else '–'
    def sget(comp, k, col):
        r_ = sx[(sx.component == comp) & (sx.method == MK_[k])]
        return f1(r_[col].iloc[0]) if len(r_) else '–'
    def e2(comp, ex, col='external_in_device', sc=1.0, nd=2):
        v = exx.loc[(comp, ex), col]; return f'{v * sc:.{nd}f}'.replace('-', '−')
    N['xdpt'] = {
        'n': X['points'], 'neval': X['points'] - 1, 'vr': [f'{v:.2f}' for v in X['VDD_over_Vrating_range']],
        'coh_vr': [f'{v:.2f}' for v in X['cohort_VDD_over_Vrating_range']], 'coh_vmax': int(X['cohort_VDD_max_V']),
        'mape': {c: {k: mget(c, k) for k in MK_} for c in ('Esw', 'Eon', 'Eoff')},
        'mae': {c: {k: mget(c, k, 'MAE_uJ') for k in MK_} for c in ('Esw', 'Eon', 'Eoff')},
        'med': {c: {k: sget(c, k, '50%') for k in MK_} for c in ('Esw', 'Eon', 'Eoff')},
        'q1': {c: {k: sget(c, k, '25%') for k in MK_} for c in ('Esw', 'Eon', 'Eoff')},
        'q3': {c: {k: sget(c, k, '75%') for k in MK_} for c in ('Esw', 'Eon', 'Eoff')},
        'mean': {c: {k: sget(c, k, 'mean') for k in MK_} for c in ('Esw', 'Eon', 'Eoff')},
        'wins': X['all_anchor_wins'], 'cov': {c: f1(v) for c, v in X['primary_PI90_coverage'].items()},
        'ncov': {c: int(round(v / 100 * (X['points'] - 1))) for c, v in X['primary_PI90_coverage'].items()},
        'covall': {c: {k: f1(v) for k, v in d.items()} for c, d in X['all_anchor_PI90_coverage'].items()},
        'fac': {c: f'{v:.2f}' for c, v in X['conformal_interval_factor'].items()},
        'byV': {f'{c}|{k}|{v}': f1(sens_[(sens_.component == c) & (sens_.method == MK_[k]) & (sens_.V == v)].MAPE_pct.median())
                for c in ('Esw', 'Eon', 'Eoff') for k in ('vi', 'sl') for v in (500, 1000, 1500)},
        'covV500': f1(100 * sens_[(sens_.component == 'Esw') & (sens_.method == MK_['sl']) & (sens_.V == 500)].coverage_90.mean()),
        'exp': {f'{c}|{e}': {'ext': e2(c, e), 'lo': e2(c, e, 'external_ci95_low'), 'hi': e2(c, e, 'external_ci95_high'), 'coh': e2(c, e, 'cohort_1200V'),
                             'lmin': e2(c, e, 'cohort_LOMO_min'), 'lmax': e2(c, e, 'cohort_LOMO_max')} for c in ('Esw', 'Eon', 'Eoff') for e in ('V', 'I')},
        'expT': {c: {k: e2(c, 'T', col, 1000, 1) for k, col in (('ext', 'external_in_device'), ('lo', 'external_ci95_low'), ('hi', 'external_ci95_high'), ('coh', 'cohort_1200V'))} for c in ('Esw', 'Eon', 'Eoff')},
        'vloc': {c: {'lo': e2(c, 'V local 500->1000 V (25 C, 20 A)'), 'hi': e2(c, 'V local 1000->1500 V (25 C, 20 A)')} for c in ('Esw', 'Eon', 'Eoff')},
        'excluded': X['screened_out_records']}

g1p = R2 / 'G_scaling_law_independent.csv'
if g1p.exists():
    g1 = pd.read_csv(g1p)
    def cf(v, sc=1.0, nd=2):
        return '–' if pd.isna(v) else f'{v * sc:.{nd}f}'.replace('-', '−')
    N['indep'] = {f'{r.scope}|{r.coefficient}': {'est': cf(r.estimate, 1000 if r.coefficient == 'dT' else 1, 1 if r.coefficient == 'dT' else 2),
                                                 'lo': cf(r.ci95_low, 1000 if r.coefficient == 'dT' else 1, 1 if r.coefficient == 'dT' else 2),
                                                 'hi': cf(r.ci95_high, 1000 if r.coefficient == 'dT' else 1, 1 if r.coefficient == 'dT' else 2),
                                                 'ok': bool(r.identifiable), 'reps': int(r.valid_bootstrap_reps)} for r in g1.itertuples()}
    N['indep_reps_min'] = int(g1[g1.scope != 'all five (pooled)'].valid_bootstrap_reps.min())
    lom = pd.read_csv(R2 / 'C_scaling_law_coefficients.csv')
    N['lomo_range'] = {f: {'min': cf(lom[f].min(), 1000 if f == 'dT' else 1, 1 if f == 'dT' else 2), 'max': cf(lom[f].max(), 1000 if f == 'dT' else 1, 1 if f == 'dT' else 2)} for f in ('lr_V', 'lr_I', 'lr_Rg', 'dT')}
g2p = R2 / 'G_cp_calibration_grouping_summary.csv'
if g2p.exists():
    g2 = pd.read_csv(g2p)
    N['cpgroup'] = {f'{r.grouping}|{r.base}|{r.score}': {'cov': pct(r.macro_coverage), 'min': pct(r.min_mfr_coverage), 'relw': f'{r.median_rel_width:.2f}',
                                                          'ncal': int(r.median_cal_curves)} for r in g2.itertuples()}
xc = R2 / 'F_external_cp_splits_summary.csv'
if xc.exists() and 'xdpt' in N:
    xs2 = pd.read_csv(xc)
    N['xdpt']['cpsplit'] = {f'{r.grouping}|{r.component}': {'fmin': f'{r.factor_min:.2f}', 'fmax': f'{r.factor_max:.2f}', 'prim': pct(r.cov_primary_mean),
                                                            'prim_min': pct(r.cov_primary_min), 'all': pct(r.cov_all_mean), 'all_min': pct(r.cov_all_min),
                                                            'all_max': pct(r.cov_all_max)} for r in xs2.itertuples()}
    N['xdpt']['split_diff'] = f1(100 * json.loads((R2 / 'F_external_summary.json').read_text())['max_rel_diff_split_vs_full_law'])

(root / 'results' / 'numbers.json').write_text(json.dumps(N, indent=1, ensure_ascii=False), encoding='utf-8')
print('numbers.json written;', len(json.dumps(N)), 'chars')
