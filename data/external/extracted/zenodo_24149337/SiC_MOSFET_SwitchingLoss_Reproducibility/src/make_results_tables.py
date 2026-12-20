#!/usr/bin/env python3
"""Archive-ready result tables (CSV + one Excel workbook) generated from results/base and results/paper.

Every value is computed by this script from the pipeline outputs; nothing is entered by hand.
Writes results/tables/T01-T14 *.csv and results/tables/SiC_SwitchingLoss_Results_Tables.xlsx.
"""
import argparse, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
root = ap.parse_args().root
B, P, D = root / 'results' / 'base', root / 'results' / 'paper', root / 'data'
O = root / 'results' / 'tables'; O.mkdir(parents=True, exist_ok=True)
SEEDS = list(range(20261013, 20261023))
LEARN = {'Ridge': 'Ridge', 'RandomForest': 'Random Forest', 'ExtraTrees': 'Extra Trees', 'XGBoost': 'XGBoost (physics-aware features)',
         'XGBoost_raw': 'XGBoost (raw features)', 'MLP': 'MLP'}
PROT = {'row_random': 'row-random', 'curve_group': 'curve-grouped', 'device_ood': 'device-held-out', 'manufacturer_ood': 'manufacturer-held-out'}
METH = {'zero_shot_XGB': 'zero-shot XGBoost', 'scaling_rule_VI': 'one-shot V·I rule', 'scaling_law_fitted': 'one-shot fitted scaling law',
        'anchored_XGB_rescaled': 'one-shot anchored XGBoost (rescaled)', 'anchored_XGB_ratio': 'one-shot anchored XGBoost (ratio target)'}
T = {}  # name -> (title, dataframe, note)

raw = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Raw_v3.csv')
mod = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv')
coh = pd.read_csv(D / '1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
VC = {600: '650 V class', 1200: '1200 V class', 1700: '1700 V class'}

# T01 dataset inventory ---------------------------------------------------------------------------
rows = []
for (m, v), g in raw.groupby(['manufacturer', 'voltage_class_V']):
    u = mod[(mod.manufacturer == m) & (mod.voltage_class_V == v)]
    rows.append({'manufacturer': m, 'voltage_class': VC[v], 'devices': g.device_key.nunique(), 'raw_records': len(g),
                 'usable_records': len(u), 'quality_A_table': int((u.source_quality == 'A').sum()), 'quality_B_digitized': int((u.source_quality == 'B').sum()),
                 'curves': u.curve_id.nunique(), 'in_1200V_analysis_cohort': int(coh.manufacturer.eq(m).sum()) if v == 1200 else 0})
t1 = pd.DataFrame(rows)
tot = {'manufacturer': 'TOTAL', 'voltage_class': 'all', **{k: int(t1[k].sum()) for k in t1.columns if k not in ('manufacturer', 'voltage_class')}}
tot['devices'] = raw.device_key.nunique()
t1 = pd.concat([t1, pd.DataFrame([tot])], ignore_index=True)
T['T01_dataset_inventory'] = ('Dataset inventory: 6 manufacturers, 45 SiC MOSFETs (official datasheets)', t1,
                              'Quality A = value from the electrical-characteristics table; B = digitized from a datasheet graph. 650 V class is coded voltage_class_V = 600 in the data files.')

# T02 device list --------------------------------------------------------------------------------
st = mod.groupby('device_key').agg(manufacturer=('manufacturer', 'first'), part_number=('device', 'first'), voltage_rating_V=('voltage_rating_V', 'first'),
                                   rds_on_typ_mohm=('rds_on_typ_mohm', 'first'), ciss_pF=('ciss_pF', 'first'), coss_pF=('coss_pF', 'first'),
                                   crss_pF=('crss_pF', 'first'), qg_nC=('qg_nC', 'first'), qgd_nC=('qgd_nC', 'first'), rg_internal_ohm=('rg_internal_ohm', 'first'),
                                   usable_records=('row_id', 'size'), quality_A=('source_quality', lambda s: int((s == 'A').sum())), curves=('curve_id', 'nunique'))
rw = raw.groupby('device_key').agg(raw_records=('row_id', 'size'), source_url=('source_url', 'first'))
t2 = st.join(rw, how='outer').reset_index()
t2['in_1200V_cohort'] = t2.device_key.isin(coh.device_key)
t2 = t2.sort_values(['voltage_rating_V', 'manufacturer', 'device_key']).reset_index(drop=True)
T['T02_device_list'] = ('Device list with static datasheet parameters and source', t2, 'Static parameters are typical datasheet values; source_url is the official datasheet.')

# T03 learner comparison (XGBoost, Random Forest, MLP, ...) ----------------------------------------
a = pd.read_csv(P / 'A_protocol_ladder_summary.csv')
a['protocol'] = a.protocol.map(PROT); a['learner'] = a.learner.map(LEARN)
a = a.rename(columns={'MAE_mean': 'MAE_uJ_mean', 'MAE_sd': 'MAE_uJ_sd', 'RMSE_mean': 'RMSE_uJ_mean', 'RMSE_sd': 'RMSE_uJ_sd', 'MAPE_mean': 'MAPE_pct_mean', 'runs': 'seeds'})
T['T03_learner_comparison'] = ('Learner comparison under four evaluation protocols (1200 V cohort, 10 seeds)', a,
                               'Mean and SD over seeds 20261013-20261022. Fixed hyperparameters; no tuning on held-out groups. Per-seed values: results/per_seed/01_protocol_ladder_by_seed.csv.')

# T04 per-manufacturer external generalization ------------------------------------------------------
oof = pd.read_csv(P / 'A_ood_predictions_per_seed.csv'); oof = oof[oof.protocol == 'manufacturer_ood']
oof = oof.merge(coh[['row_id', 'manufacturer', 'Etot_calc_uJ']], on='row_id')
def met(g):
    y, p = g.Etot_calc_uJ.to_numpy(), g.pred_uJ.to_numpy()
    return pd.Series({'N': len(g), 'MAE': np.mean(np.abs(y - p)), 'RMSE': np.sqrt(np.mean((y - p) ** 2)),
                      'R2': 1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2), 'MAPE': 100 * np.mean(np.abs(y - p) / y)})
ps = oof.groupby(['manufacturer', 'learner', 'seed']).apply(met, include_groups=False).reset_index()
t4 = ps.groupby(['manufacturer', 'learner'], sort=False).agg(N=('N', 'first'), MAE_uJ_mean=('MAE', 'mean'), MAE_uJ_sd=('MAE', 'std'),
                                                             RMSE_uJ_mean=('RMSE', 'mean'), R2_mean=('R2', 'mean'), R2_sd=('R2', 'std'),
                                                             MAPE_pct_mean=('MAPE', 'mean'), seeds=('seed', 'nunique')).reset_index()
t4['learner'] = t4.learner.map(LEARN)
cs = pd.read_csv(P / 'C_anchored_summary.csv'); cs = cs[cs.scope != 'pooled']
cs = cs.rename(columns={'scope': 'manufacturer', 'method': 'learner', 'MAE_mean': 'MAE_uJ_mean', 'MAE_sd': 'MAE_uJ_sd', 'RMSE_mean': 'RMSE_uJ_mean', 'MAPE_mean': 'MAPE_pct_mean'})
cs['learner'] = cs.learner.map(METH) + ' (non-anchor points)'; cs['seeds'] = 10
t4 = pd.concat([t4, cs[[c for c in t4.columns if c in cs.columns]]], ignore_index=True).sort_values(['manufacturer', 'MAE_uJ_mean']).reset_index(drop=True)
T['T04_manufacturer_generalization'] = ('External generalization to each held-out manufacturer', t4,
                                        'Manufacturer-held-out (leave-one-manufacturer-out). Zero-shot learners use all points of the held-out manufacturer; one-shot rows use its 225 non-anchor points in total.')

# T05 zero-shot vs one-shot ---------------------------------------------------------------------------
c5 = pd.read_csv(P / 'C_anchored_summary.csv'); c5 = c5[c5.scope == 'pooled'].copy(); c5['method'] = c5.method.map(METH)
rs = pd.read_csv(P / 'C_random_anchor_sensitivity.csv')
rq = rs.groupby('method').MAE.quantile([.025, .5, .975]).unstack(); rq.index = rq.index.map(METH)
c5 = c5.merge(rq.rename(columns={.025: 'random_anchor_MAE_p2.5', .5: 'random_anchor_MAE_median', .975: 'random_anchor_MAE_p97.5'}), left_on='method', right_index=True, how='left')
c5 = c5.drop(columns='scope').rename(columns={'MAE_mean': 'MAE_uJ_mean', 'MAE_sd': 'MAE_uJ_sd', 'RMSE_mean': 'RMSE_uJ_mean', 'MAPE_mean': 'MAPE_pct_mean'})
T['T05_zero_shot_vs_one_shot'] = ('Zero-shot versus one-shot (scaling law) under manufacturer hold-out, pooled over manufacturers', c5,
                                  'Same 225 non-anchor points for every method; mean/SD over 10 seeds. Random-anchor columns: 20 repetitions with a randomly chosen anchor per device.')

# T06 scaling-law coefficients ---------------------------------------------------------------------------
g1 = pd.read_csv(P / 'G_scaling_law_independent.csv').assign(fit='independent fit (one manufacturer only)')
g1.loc[g1.scope.str.startswith('all'), 'fit'] = 'pooled fit (all five manufacturers)'
lom = pd.read_csv(P / 'C_scaling_law_coefficients.csv')
lo = lom.melt(id_vars=[c for c in lom.columns if c not in ('lr_V', 'lr_I', 'lr_Rg', 'dT', 'intercept')], value_vars=['intercept', 'lr_V', 'lr_I', 'lr_Rg', 'dT'],
              var_name='coefficient', value_name='estimate')
lo = lo.rename(columns={lo.columns[0]: 'scope'}); lo['scope'] = 'held out: ' + lo['scope'].astype(str); lo['fit'] = 'leave-one-manufacturer-out fit'
t6 = pd.concat([g1, lo[['scope', 'coefficient', 'estimate', 'fit']]], ignore_index=True)
t6['coefficient'] = t6.coefficient.map({'lr_V': 'b_V (voltage exponent)', 'lr_I': 'b_I (current exponent)', 'lr_Rg': 'b_R (gate-resistance exponent)',
                                        'dT': 'b_T (per degC)', 'intercept': 'b_0 (intercept)'})
t6 = t6[['fit', 'scope', 'coefficient', 'estimate', 'ci95_low', 'ci95_high', 'identifiable', 'points', 'curves', 'valid_bootstrap_reps']]
T['T06_scaling_law_coefficients'] = ('One-shot scaling-law coefficients: independent, pooled and leave-one-out fits', t6,
                                     'ln(E/E_anchor) = b0 + bV ln(V/V_a) + bI ln(I/I_a) + bR ln(Rg/Rg_a) + bT (T - T_a). 95% intervals: 2000 curve-cluster bootstrap replicates (identifiable replicates only).')

# T07 one-shot robustness ----------------------------------------------------------------------------------
t7 = pd.read_csv(P / 'E_oneshot_robustness.csv').rename(columns={'reduction_pct_vs_zero_shot': 'MAE_reduction_pct_vs_zero_shot'})
T['T07_one_shot_robustness'] = ('Robustness of the one-shot gain (evaluation subsets, mean over 10 seeds)', t7, 'Models are not refitted; subsets only change the scored points.')

# T08 conformal prediction ------------------------------------------------------------------------------------
d8 = pd.read_csv(P / 'D_cp_variants_summary.csv').assign(calibration_split='by curve (Table VI)')
g2 = pd.read_csv(P / 'G_cp_calibration_grouping_summary.csv')
g2 = g2.assign(calibration='source_curve', frac=0.0, runs=50,
               calibration_split=g2.grouping.map({'curve': 'by curve (sensitivity run)', 'device': 'by device (sensitivity run)'}))
t8 = pd.concat([d8, g2[['base', 'score', 'calibration', 'frac', 'macro_coverage', 'min_mfr_coverage', 'median_rel_width', 'infinite_runs', 'runs', 'calibration_split']]],
               ignore_index=True)
t8 = t8.rename(columns={'frac': 'target_calibration_fraction', 'min_mfr_coverage': 'lowest_manufacturer_coverage'})
T['T08_conformal_prediction'] = ('Split conformal prediction under manufacturer hold-out (nominal 90%)', t8,
                                 'Coverage = fraction of held-out-manufacturer points inside the interval; macro = mean over 5 manufacturers; 50 runs (5 manufacturers x 10 seeds). Base models fitted on proper-training curves only.')

# T09 SHAP ----------------------------------------------------------------------------------------------------
sg = pd.read_csv(B / 'shap_global_macro.csv', index_col=0)['MeanAbsSHAP_uJ']
sp = pd.read_csv(B / 'shap_per_manufacturer.csv').set_index('manufacturer').T
t9 = sp.assign(macro_mean=sg).sort_values('macro_mean', ascending=False).reset_index().rename(columns={'index': 'feature'})
t9.insert(1, 'rank', range(1, len(t9) + 1))
T['T09_shap_importance'] = ('Mean absolute SHAP value (µJ) of XGBoost per held-out manufacturer', t9,
                            'TreeSHAP on the held-out manufacturer of each manufacturer-held-out model; macro_mean = mean over the five manufacturers.')

# T10 external 3.3 kV DPT ---------------------------------------------------------------------------------------
xs = json.loads((P / 'F_external_summary.json').read_text())
fa = pd.read_csv(P / 'F_external_all_anchor_summary.csv')
fp = pd.read_csv(P / 'F_external_metrics_primary_anchor.csv'); fp = fp[fp.subset == 'all 26 non-anchor points']
t10 = fa.merge(fp[['component', 'method', 'MAE_uJ', 'MAPE_pct']].rename(columns={'MAE_uJ': 'fixed_anchor_MAE_uJ', 'MAPE_pct': 'fixed_anchor_MAPE_pct'}), on=['component', 'method'], how='left')
t10 = t10.rename(columns={'count': 'anchor_choices', 'mean': 'MAPE_pct_mean_over_anchors', '50%': 'MAPE_pct_median_over_anchors', '25%': 'MAPE_pct_q1', '75%': 'MAPE_pct_q3',
                          'min': 'MAPE_pct_min', 'max': 'MAPE_pct_max', 'std': 'MAPE_pct_sd'})
wins = xs['all_anchor_wins']
t10['law_better_than_VI_rule_anchors'] = [wins[c]['vs V-I rule'] if m == 'scaling law fitted on 1200 V cohort' else np.nan for c, m in zip(t10.component, t10.method)]
T['T10_external_3p3kV_DPT'] = ('External check: published DPT energies of a 3.3 kV GeneSiC JBSFET (27 points, one device)', t10,
                               'Data: V. Krishna, M.S. thesis, NC State Univ., 2021, Tables 2.2-2.3; NOT measured by the author. Each of the 27 points used as anchor in turn; fixed anchor = 1000 V, 20 A, 25 degC.')
fx = pd.read_csv(P / 'F_external_exponents.csv'); fc = pd.read_csv(P / 'F_external_cp_splits_summary.csv')
T['T10b_external_exponents'] = ('External check: in-device power-law exponents versus the 1200 V cohort', fx, 'OLS on the 27 points (intervals treat points as independent, hence optimistic).')
T['T10c_external_conformal'] = ('External check: split-conformal coverage over 10 calibration splits', fc, 'Interval centred on the split-fitted law; calibration curves drawn by curve or by device.')

# T11 bootstrap and resampling results -----------------------------------------------------------------------------
rows = []
bs = pd.read_csv(B / 'bootstrap_summary.csv', index_col=0)
for mtr in ('MAE', 'RMSE', 'R2'):
    rows.append({'analysis': 'thesis replication: XGBoost manufacturer-held-out', 'statistic': mtr, 'estimate': bs.loc[0.5, mtr], 'ci95_low': bs.loc[0.025, mtr],
                 'ci95_high': bs.loc[0.975, mtr], 'replicates': len(pd.read_csv(B / 'bootstrap_recomputed.csv')), 'resampling_unit': 'curve (cluster bootstrap)'})
bg = pd.read_csv(P / 'B_physics_gain_bootstrap.csv').delta_MAE_uJ
rows.append({'analysis': 'physics-aware vs raw features (XGBoost, manufacturer-held-out)', 'statistic': 'MAE reduction (uJ)', 'estimate': float(bg.median()),
             'ci95_low': float(bg.quantile(.025)), 'ci95_high': float(bg.quantile(.975)), 'replicates': len(bg), 'resampling_unit': 'curve (cluster bootstrap)'})
es = json.loads((P / 'E_effect_size_summary.json').read_text())
for k, lab in (('oneshot', 'one-shot scaling law vs zero-shot XGBoost'), ('physics', 'physics-aware vs raw features')):
    e = es[k]
    rows.append({'analysis': lab, 'statistic': 'device-level geometric-mean MAE ratio', 'estimate': e['geometric_mean_MAE_ratio'],
                 'ci95_low': e['geometric_mean_ratio_device_bootstrap_95CI'][0], 'ci95_high': e['geometric_mean_ratio_device_bootstrap_95CI'][1],
                 'replicates': 5000, 'resampling_unit': 'device (15 devices)', 'improved_devices': e['improved'], 'wilcoxon_p': e['wilcoxon_p_two_sided'],
                 'sign_test_p': e['sign_test_p_two_sided']})
    rows.append({'analysis': lab, 'statistic': 'device-level mean MAE difference (uJ)', 'estimate': e['mean_difference_uJ'],
                 'ci95_low': e['mean_difference_device_bootstrap_95CI'][0], 'ci95_high': e['mean_difference_device_bootstrap_95CI'][1],
                 'replicates': 5000, 'resampling_unit': 'device (15 devices)'})
mc = pd.read_csv(B / 'digitization_MC_independent.csv')
for col, lab in (('MAE', 'MAE (uJ)'), ('R2', 'R2')):
    rows.append({'analysis': 'digitization Monte Carlo (XGBoost, manufacturer-held-out)', 'statistic': f'median {lab}', 'estimate': float(mc[col].median()),
                 'ci95_low': float(mc[col].quantile(.025)), 'ci95_high': float(mc[col].quantile(.975)), 'replicates': len(mc), 'resampling_unit': 'perturbation of digitized values'})
    rows.append({'analysis': 'digitization Monte Carlo (XGBoost, manufacturer-held-out)', 'statistic': f'mean {lab} (as quoted in the text, mean ± sd)', 'estimate': float(mc[col].mean()),
                 'sd': float(mc[col].std()), 'replicates': len(mc), 'resampling_unit': 'perturbation of digitized values'})
for meth, g in rs.groupby('method'):
    rows.append({'analysis': f'random-anchor sensitivity: {METH[meth]}', 'statistic': 'median MAE (uJ)', 'estimate': float(g.MAE.median()),
                 'ci95_low': float(g.MAE.quantile(.025)), 'ci95_high': float(g.MAE.quantile(.975)), 'replicates': len(g), 'resampling_unit': 'random anchor per device'})
T['T11_bootstrap_and_resampling'] = ('Bootstrap and resampling results', pd.DataFrame(rows),
                                     'Intervals are 2.5-97.5 percentile intervals; "median" rows give the median over replicates, "mean" rows the mean with its standard deviation (sd) '
                                     'across replicates, as quoted in the manuscript. All are conditional on the five manufacturers studied. Scaling-law coefficient intervals: T06.')

# T12 seed-level variability ----------------------------------------------------------------------------------------
ps1 = pd.read_csv(root / 'results/per_seed/01_protocol_ladder_by_seed.csv')
t12a = ps1.groupby(['protocol', 'learner']).agg(seeds=('seed', 'nunique'), MAE_mean=('MAE_uJ', 'mean'), MAE_sd=('MAE_uJ', 'std'), MAE_min=('MAE_uJ', 'min'),
                                                MAE_max=('MAE_uJ', 'max'), R2_mean=('R2', 'mean'), R2_min=('R2', 'min'), R2_max=('R2', 'max')).reset_index().assign(analysis='protocol ladder')
ps3 = pd.read_csv(root / 'results/per_seed/03_oneshot_methods_by_seed.csv'); ps3 = ps3[ps3.held_out_manufacturer == 'pooled']
t12b = ps3.groupby('method').agg(seeds=('seed', 'nunique'), MAE_mean=('MAE_uJ', 'mean'), MAE_sd=('MAE_uJ', 'std'), MAE_min=('MAE_uJ', 'min'), MAE_max=('MAE_uJ', 'max'),
                                 R2_mean=('R2', 'mean'), R2_min=('R2', 'min'), R2_max=('R2', 'max')).reset_index().rename(columns={'method': 'learner'}).assign(protocol='manufacturer_ood', analysis='one-shot (pooled)')
ps4 = pd.read_csv(root / 'results/per_seed/04_conformal_coverage_by_seed.csv')
key = ps4[(ps4.target_calibration_fraction == 0)]
t12c = key.groupby(['base', 'score', 'calibration']).agg(seeds=('seed', 'nunique'), coverage_mean=('macro_coverage', 'mean'), coverage_sd=('macro_coverage', 'std'),
                                                         coverage_min=('macro_coverage', 'min'), coverage_max=('macro_coverage', 'max')).reset_index().assign(analysis='conformal (source calibration)')
t12 = pd.concat([t12a, t12b, t12c], ignore_index=True)
T['T12_seed_variability'] = ('Variability across the 10 seeds', t12, 'Seeds 20261013-20261022. Full per-seed values: results/per_seed/.')

# T13 cross-voltage stress test -----------------------------------------------------------------------------------------
ev = pd.read_csv(B / 'external_voltage_results.csv').assign(method='zero-shot XGBoost (trained on 1200 V)', N_eval=lambda x: x.N)
ea = pd.read_csv(P / 'C_external_voltage_anchored.csv'); ea['method'] = ea.method.map(METH)
t13 = pd.concat([ev.drop(columns='N'), ea], ignore_index=True); t13['voltage_class'] = t13.voltage_class_V.map(VC)
T['T13_cross_voltage_stress_test'] = ('Cross-voltage stress test: 650 V-class and 1700 V datasheet points', t13, 'Models fitted on the 1200 V cohort only; anchored rows exclude the anchor points.')

# T14 Eon / Eoff ---------------------------------------------------------------------------------------------------------
T['T14_Eon_Eoff_models'] = ('Separate E_on and E_off models (XGBoost, manufacturer-held-out)', pd.read_csv(B / 'eon_eoff_manufacturer_oof.csv'), 'Out-of-fold predictions of the leave-one-manufacturer-out models.')

# ---- write CSVs ----------------------------------------------------------------------------------------------------------
for name, (title, df, note) in T.items():
    df.to_csv(O / f'{name}.csv', index=False, float_format='%.6g')

# ---- workbook --------------------------------------------------------------------------------------------------------------
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

FONT = 'Arial'; HDR = PatternFill('solid', fgColor='DCE6F1')
wb = Workbook(); ws = wb.active; ws.title = 'README'
info = [('SiC MOSFET switching-loss prediction under manufacturer shift — result tables', True),
        ('Generated by src/make_results_tables.py from results/base and results/paper; every value comes from the analysis pipeline (no hand-entered numbers).', False),
        ('Energies in µJ, coverage as fractions (0–1), MAPE in %. Seeds 20261013–20261022. Statistical intervals are conditional on the five manufacturers studied.', False),
        ('External 3.3 kV DPT values are published data (V. Krishna, NC State University, 2021) and were not measured by the author.', False), ('', False)]
for i, (txt, bold) in enumerate(info, 1):
    c = ws.cell(i, 1, txt); c.font = Font(name=FONT, bold=bold, size=12 if bold else 10)
r0 = len(info) + 1
for j, h in enumerate(['Sheet', 'Content', 'Note', 'CSV file'], 1):
    c = ws.cell(r0, j, h); c.font = Font(name=FONT, bold=True); c.fill = HDR
for i, (name, (title, df, note)) in enumerate(T.items(), r0 + 1):
    for j, v in enumerate([name[:31], title, note, f'results/tables/{name}.csv'], 1):
        c = ws.cell(i, j, v); c.font = Font(name=FONT, size=10); c.alignment = Alignment(wrap_text=True, vertical='top')
for col, w in zip('ABCD', (34, 60, 80, 44)):
    ws.column_dimensions[col].width = w
for name, (title, df, note) in T.items():
    sh = wb.create_sheet(name[:31])
    sh.cell(1, 1, title).font = Font(name=FONT, bold=True, size=11)
    sh.cell(2, 1, note).font = Font(name=FONT, italic=True, size=9)
    for j, col in enumerate(df.columns, 1):
        c = sh.cell(4, j, str(col)); c.font = Font(name=FONT, bold=True, size=10); c.fill = HDR; c.alignment = Alignment(wrap_text=True, vertical='center')
    for i, row in enumerate(df.itertuples(index=False), 5):
        for j, v in enumerate(row, 1):
            if isinstance(v, (float, np.floating)):
                v = None if not np.isfinite(v) else float(v)
            elif isinstance(v, (np.integer,)):
                v = int(v)
            elif isinstance(v, (np.bool_,)):
                v = bool(v)
            c = sh.cell(i, j, v); c.font = Font(name=FONT, size=10)
            if isinstance(v, float):
                c.number_format = '0.0000' if abs(v) < 10 else '0.0'
    for j, col in enumerate(df.columns, 1):
        width = max([len(str(col))] + [len(f'{x:.4f}' if isinstance(x, float) else str(x)) for x in df.iloc[:, j - 1].head(60)])
        sh.column_dimensions[get_column_letter(j)].width = min(max(10, width + 2), 60)
    sh.freeze_panes = 'B5'
buf = io.BytesIO(); wb.save(buf)
# rewrite the zip with fixed timestamps so that the workbook is byte-reproducible
out = O / 'SiC_SwitchingLoss_Results_Tables.xlsx'
with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as zin, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zout:
    for it in zin.infolist():
        data = zin.read(it.filename)
        if it.filename == 'docProps/core.xml':
            import re
            data = re.sub(rb'<dcterms:(created|modified)([^>]*)>[^<]*</dcterms:\1>', rb'<dcterms:\1\2>2026-11-11T00:00:00Z</dcterms:\1>', data)
        zi = zipfile.ZipInfo(it.filename, date_time=(2026, 11, 11, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
        zout.writestr(zi, data)
print(f'{len(T)} tables written to {O.relative_to(root).as_posix()}')
