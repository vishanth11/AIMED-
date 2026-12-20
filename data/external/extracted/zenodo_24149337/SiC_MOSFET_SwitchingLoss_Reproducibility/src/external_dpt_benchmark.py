#!/usr/bin/env python3
"""External check of the one-shot scaling law against PUBLISHED double-pulse-test (DPT) energies.

Data: data/external_3.3kV_DPT/ (transcribed from public studies; NOT measured by the authors).
Only source NC2021 is evaluated: GeneSiC G3R60MS33N 3.3 kV JBSFET, 27 DPT points
(VDD 500/1000/1500 V x ID 10/20/30 A x Tj 25/75/125 C, Rg,ext 33 ohm, Rg,int 1.6 ohm),
V. Krishna, M.S. thesis, North Carolina State University, 2021, Tables 2.2-2.3.
The other public records are screened out (see F_external_screening.csv).

Nothing is refitted on the external data except the explicitly labelled in-device reference
fits (which use the target device's own measurements and are not available in practice).
  * scaling-law exponents and conformal thresholds are fitted on the 1200 V datasheet cohort only;
  * the zero-shot XGBoost model is NOT evaluated: R_DS(on), C_iss, C_rss and Q_gd of the device
    are not reported in the source, and imputing them would make the test meaningless.
Outputs: results/paper/F_*.csv, F_external_summary.json
"""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupShuffleSplit

from reproduce import SEED0, MANUFACTURERS
from ieee_experiments import SEEDS
from ieee_experiments import choose_anchor, add_anchor_features, ANCHOR_FEATS, curve_level_q, scores, interval, EPS

ALPHA = 0.10
COMP = {'Esw': 'Etot_calc_uJ', 'Eon': 'Eon_uJ', 'Eoff': 'Eoff_uJ'}
EXT = {'Esw': 'Esw_uJ', 'Eon': 'Eon_uJ', 'Eoff': 'Eoff_uJ'}
PRIMARY = (1000, 20, 25)  # grid centre at room temperature, like a datasheet table entry

ap = argparse.ArgumentParser(); ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
root = ap.parse_args().root
R2 = root / 'results' / 'paper'; R2.mkdir(parents=True, exist_ok=True)
c = pd.read_csv(root / 'data/1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
allx = pd.read_csv(root / 'data/external_3.3kV_DPT/PUBLIC_DPT_36_SOURCE_LABELED.csv')
x = allx[allx.source_id == 'NC2021'].reset_index(drop=True)
assert len(x) == 27 and x.device_id.nunique() == 1
x['Rg_total'] = x.Rg_on_ext_ohm + x.Rg_internal_ohm


# ---- screening of all public records -------------------------------------------------------------
def screen(r):
    if r.source_id == 'NC2021':
        return 'evaluated (one-shot law, conformal interval)', 'single discrete device; VDD, ID, Tj, Rg reported for every point'
    if r.source_id == 'IET2022':
        return 'excluded', 'bus voltage and load current set-points not reported (only transient peaks); module; supplier anonymised'
    return 'excluded', 'module of two series-connected 1.2 kV dies; energies estimated from post-processed waveforms; Tj not reported'
scr = allx[['record_id', 'source_id', 'rated_voltage_V', 'device_type', 'measurement_evidence']].copy()
scr[['decision', 'reason']] = [screen(r) for r in allx.itertuples()]
scr.to_csv(R2 / 'F_external_screening.csv', index=False)

# ---- scaling laws and conformal thresholds fitted on the 1200 V cohort only -----------------------
anchors = choose_anchor(c)
d = add_anchor_features(c, anchors)
ref_idx = {dk: i for dk, (i, _) in anchors.items()}
for k, col in COMP.items():
    refv = d.device_key.map(lambda dk: d.loc[ref_idx[dk], col])
    d[f'lr_{k}'] = np.log(np.maximum(d[col], EPS) / np.maximum(refv, EPS))
trn = d[~d.is_anchor]
tr, cal = next(GroupShuffleSplit(n_splits=1, test_size=.3, random_state=SEED0).split(trn, groups=trn.curve_id))
# LAW: point predictor, fitted on all non-anchor cohort points.
# LAW_SPLIT/Q: split conformal predictor. The law is fitted on the proper-training curves only, the
# threshold is computed from its scores on the calibration curves (never used for fitting), and the
# interval is centred on this SAME split-fitted law (not on LAW, whose fit includes the calibration curves).
def split_law(seed, key):
    tr_, cal_ = next(GroupShuffleSplit(n_splits=1, test_size=.3, random_state=seed).split(trn, groups=trn[key]))
    assert not set(trn.iloc[tr_].curve_id) & set(trn.iloc[cal_].curve_id)
    if key == 'device_key':
        assert not set(trn.iloc[tr_].device_key) & set(trn.iloc[cal_].device_key)
    out = {}
    for k in COMP:
        lin_s = LinearRegression().fit(trn.iloc[tr_][ANCHOR_FEATS], trn.iloc[tr_][f'lr_{k}'])
        cc = trn.iloc[cal_]
        q, n = curve_level_q(np.abs(cc[f'lr_{k}'] - lin_s.predict(cc[ANCHOR_FEATS])).to_numpy(), cc.curve_id)
        out[k] = (lin_s, q, n, cc.device_key.nunique())
    return out


LAW, LOMO = {}, []
SPLIT0 = split_law(SEED0, 'curve_id')
LAW_SPLIT = {k: v[0] for k, v in SPLIT0.items()}; Q = {k: v[1] for k, v in SPLIT0.items()}
for k in COMP:
    LAW[k] = LinearRegression().fit(trn[ANCHOR_FEATS], trn[f'lr_{k}'])
    for m in MANUFACTURERS:  # leave-one-manufacturer-out spread of the exponents
        t = trn[trn.manufacturer != m]
        l = LinearRegression().fit(t[ANCHOR_FEATS], t[f'lr_{k}'])
        LOMO.append({'component': k, 'held_out': m, 'intercept': l.intercept_, **dict(zip(ANCHOR_FEATS, l.coef_))})
LOMO = pd.DataFrame(LOMO)


def law_predict(k, a, rows, coef=None, model=None):
    lr = pd.DataFrame({'lr_V': np.log(rows.test_VDD_V / a.test_VDD_V), 'lr_I': np.log(rows.test_ID_A / a.test_ID_A),
                       'lr_Rg': np.log(rows.Rg_total / a.Rg_total), 'dT': rows.test_Tj_C - a.test_Tj_C})
    if coef is None:
        return np.asarray(a[EXT[k]] * np.exp((model or LAW[k]).predict(lr[ANCHOR_FEATS])), float)
    return a[EXT[k]] * np.exp(coef['intercept'] + lr[ANCHOR_FEATS].to_numpy() @ np.array([coef[f] for f in ANCHOR_FEATS]))


def in_device_loo(k):
    """Reference only: power law fitted on the device's own other 26 points (uses target measurements)."""
    X = np.column_stack([np.log(x.test_VDD_V), np.log(x.test_ID_A), x.test_Tj_C]); y = np.log(x[EXT[k]])
    out = np.empty(len(x))
    for i in range(len(x)):
        m = np.arange(len(x)) != i
        out[i] = np.exp(LinearRegression().fit(X[m], y[m]).predict(X[i:i + 1])[0])
    return out


LOO = {k: in_device_loo(k) for k in COMP}


def methods_for_anchor(ai):
    a = x.loc[ai]; ev = x.drop(index=ai).copy()
    ev['n_diff'] = (ev.test_VDD_V != a.test_VDD_V).astype(int) + (ev.test_ID_A != a.test_ID_A).astype(int) + (ev.test_Tj_C != a.test_Tj_C).astype(int)
    rec = []
    for k in COMP:
        y = ev[EXT[k]].to_numpy()
        P = {'anchor value unchanged': np.full(len(ev), a[EXT[k]]),
             'V-I proportional rule': a[EXT[k]] * (ev.test_VDD_V / a.test_VDD_V * ev.test_ID_A / a.test_ID_A).to_numpy(),
             'scaling law fitted on 1200 V cohort': law_predict(k, a, ev),
             'in-device power law (LOO, reference only)': LOO[k][ev.index]}
        if k == 'Esw':
            P['sum of E_on and E_off laws (1200 V)'] = law_predict('Eon', a, ev) + law_predict('Eoff', a, ev)
        for meth, p in P.items():
            for i, (yy, pp, nd, rid) in enumerate(zip(y, p, ev.n_diff, ev.record_id)):
                rec.append({'anchor': x.record_id[ai], 'component': k, 'method': meth, 'record_id': rid, 'n_diff': nd, 'y_uJ': yy, 'pred_uJ': pp})
    return pd.DataFrame(rec)


def metrics(g):
    y, p = g.y_uJ.to_numpy(), g.pred_uJ.to_numpy(); ape = np.abs(p - y) / y * 100
    return pd.Series({'N': len(g), 'MAE_uJ': np.mean(np.abs(p - y)), 'MAPE_pct': ape.mean(), 'median_APE_pct': np.median(ape),
                      'max_APE_pct': ape.max(), 'geo_mean_pred_over_meas': float(np.exp(np.mean(np.log(p / y))))})


pa = int(x.index[(x.test_VDD_V == PRIMARY[0]) & (x.test_ID_A == PRIMARY[1]) & (x.test_Tj_C == PRIMARY[2])][0])
prim = methods_for_anchor(pa)
# conformal interval of the 1200 V scaling law (log score, curve-level calibration)
law = prim.method == 'scaling law fitted on 1200 V cohort'
a_p = x.loc[pa]; ev_p = x.drop(index=pa)
for k in COMP:
    mk = law & (prim.component == k)
    centre = law_predict(k, a_p, ev_p, model=LAW_SPLIT[k])
    assert list(prim.loc[mk, 'record_id']) == list(ev_p.record_id)
    lo, hi = interval('log', centre, Q[k])
    prim.loc[mk, 'pi_centre_split_law_uJ'] = centre
    prim.loc[mk, 'pi90_low_uJ'], prim.loc[mk, 'pi90_high_uJ'] = lo, hi
prim['covered'] = (prim.y_uJ >= prim.pi90_low_uJ) & (prim.y_uJ <= prim.pi90_high_uJ)
prim.to_csv(R2 / 'F_external_points_primary_anchor.csv', index=False, float_format='%.3f')
pm = prim.groupby(['component', 'method'], sort=False).apply(lambda g: metrics(g), include_groups=False).reset_index()
pm_sub = []
for lab, f in (('differs in 1 condition', prim.n_diff == 1), ('differs in >=2 conditions', prim.n_diff >= 2)):
    t = prim[f].groupby(['component', 'method'], sort=False).apply(lambda g: metrics(g), include_groups=False).reset_index()
    t.insert(0, 'subset', lab); pm_sub.append(t)
pm.insert(0, 'subset', 'all 26 non-anchor points')
pm = pd.concat([pm] + pm_sub, ignore_index=True)
cov = prim[law].groupby('component').covered.mean()
pm.to_csv(R2 / 'F_external_metrics_primary_anchor.csv', index=False, float_format='%.3f')

# ---- every one of the 27 points as anchor ------------------------------------------------------------
allA = pd.concat([methods_for_anchor(i) for i in range(len(x))], ignore_index=True)


def anchor_coverage(models, qs):
    """Coverage of split-conformal intervals (centred on the split-fitted law) for every anchor choice."""
    rec = []
    for ai in range(len(x)):
        a = x.loc[ai]; ev = x.drop(index=ai)
        for k in COMP:
            lo, hi = interval('log', law_predict(k, a, ev, model=models[k]), qs[k])
            y = ev[EXT[k]].to_numpy()
            rec.append({'anchor': x.record_id[ai], 'V': a.test_VDD_V, 'component': k, 'coverage': float(np.mean((y >= lo) & (y <= hi)))})
    return pd.DataFrame(rec)


cov0 = anchor_coverage(LAW_SPLIT, Q)
per_anchor = allA.groupby(['component', 'method', 'anchor'], sort=False).apply(
    lambda g: pd.Series({'MAPE_pct': (np.abs(g.pred_uJ - g.y_uJ) / g.y_uJ).mean() * 100}), include_groups=False).reset_index()
per_anchor = per_anchor.merge(cov0.rename(columns={'coverage': 'coverage_90'})[['component', 'anchor', 'coverage_90']].assign(method='scaling law fitted on 1200 V cohort'),
                              on=['component', 'method', 'anchor'], how='left')

# ---- split-conformal sensitivity: 10 split seeds x calibration grouped by curve or by device ----------
cps = []
for seed in SEEDS:
    for grouping, key in (('curve', 'curve_id'), ('device', 'device_key')):
        sp = SPLIT0 if (seed == SEED0 and key == 'curve_id') else split_law(seed, key)
        cv = anchor_coverage({k: v[0] for k, v in sp.items()}, {k: v[1] for k, v in sp.items()})
        for k in COMP:
            g = cv[cv.component == k]
            cps.append({'seed': seed, 'grouping': grouping, 'component': k, 'q_log': sp[k][1], 'interval_factor': float(np.exp(sp[k][1])),
                        'cal_curves': sp[k][2], 'cal_devices': sp[k][3],
                        'coverage_primary_anchor': float(g[g.anchor == x.record_id[pa]].coverage.iloc[0]),
                        'coverage_mean_all_anchors': float(g.coverage.mean()), 'coverage_mean_500V_anchors': float(g[g.V == 500].coverage.mean())})
cps = pd.DataFrame(cps); cps.to_csv(R2 / 'F_external_cp_splits.csv', index=False, float_format='%.4f')
cps_sum = cps.groupby(['grouping', 'component']).agg(factor_min=('interval_factor', 'min'), factor_max=('interval_factor', 'max'),
                                                     cov_primary_mean=('coverage_primary_anchor', 'mean'), cov_primary_min=('coverage_primary_anchor', 'min'),
                                                     cov_all_mean=('coverage_mean_all_anchors', 'mean'), cov_all_min=('coverage_mean_all_anchors', 'min'),
                                                     cov_all_max=('coverage_mean_all_anchors', 'max')).reset_index()
cps_sum.to_csv(R2 / 'F_external_cp_splits_summary.csv', index=False, float_format='%.4f')
# difference between the split-fitted and the full-data law on the external points (all anchors)
dev_split = max(float(np.max(np.abs(law_predict(k, x.loc[ai], x.drop(index=ai), model=LAW_SPLIT[k]) /
                                   law_predict(k, x.loc[ai], x.drop(index=ai)) - 1))) for k in COMP for ai in range(len(x)))
per_anchor.to_csv(R2 / 'F_external_all_anchor_sensitivity.csv', index=False, float_format='%.3f')
summ = per_anchor.groupby(['component', 'method'], sort=False).MAPE_pct.describe(percentiles=[.25, .5, .75]).reset_index()
wide = per_anchor.pivot_table(index=['component', 'anchor'], columns='method', values='MAPE_pct').reset_index()
S = 'scaling law fitted on 1200 V cohort'
wins = {k: {'vs V-I rule': int((g[S] < g['V-I proportional rule']).sum()), 'vs anchor value unchanged': int((g[S] < g['anchor value unchanged']).sum()), 'anchors': int(len(g))}
        for k, g in wide.groupby('component')}
summ.to_csv(R2 / 'F_external_all_anchor_summary.csv', index=False, float_format='%.3f')
cov_all = per_anchor[per_anchor.method == S].groupby('component').coverage_90.agg(['mean', 'min', 'max'])
sub_all = allA[allA.method.isin([S, 'V-I proportional rule'])].assign(sub=lambda t: np.where(t.n_diff == 1, '1', '>=2')).groupby(
    ['component', 'method', 'sub']).apply(lambda g: (np.abs(g.pred_uJ - g.y_uJ) / g.y_uJ).mean() * 100, include_groups=False)

# ---- in-device exponents vs the 1200 V cohort exponents -------------------------------------------------
ex = []
for k in COMP:
    X = np.column_stack([np.ones(len(x)), np.log(x.test_VDD_V), np.log(x.test_ID_A), x.test_Tj_C]); y = np.log(x[EXT[k]].to_numpy())
    b, res, *_ = np.linalg.lstsq(X, y, rcond=None); dof = len(y) - X.shape[1]
    s2 = np.sum((y - X @ b) ** 2) / dof; se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X))); t = stats.t.ppf(.975, dof)
    for j, (nm, cn) in enumerate([('V', 'lr_V'), ('I', 'lr_I'), ('T', 'dT')], start=1):
        lm = LOMO[LOMO.component == k][cn]
        ex.append({'component': k, 'exponent': nm, 'external_in_device': b[j], 'external_ci95_low': b[j] - t * se[j], 'external_ci95_high': b[j] + t * se[j],
                   'cohort_1200V': dict(zip(ANCHOR_FEATS, LAW[k].coef_))[cn], 'cohort_LOMO_min': lm.min(), 'cohort_LOMO_max': lm.max()})
    # local voltage slope (convexity), at 25 C and 20 A
    g = x[(x.test_ID_A == 20) & (x.test_Tj_C == 25)].set_index('test_VDD_V')[EXT[k]]
    ex.append({'component': k, 'exponent': 'V local 500->1000 V (25 C, 20 A)', 'external_in_device': np.log(g[1000] / g[500]) / np.log(2)})
    ex.append({'component': k, 'exponent': 'V local 1000->1500 V (25 C, 20 A)', 'external_in_device': np.log(g[1500] / g[1000]) / np.log(1.5)})
ex = pd.DataFrame(ex); ex.to_csv(R2 / 'F_external_exponents.csv', index=False, float_format='%.4f')

r = lambda v, n=1: float(round(float(v), n))
sel = lambda comp, meth, sub='all 26 non-anchor points': pm[(pm.subset == sub) & (pm.component == comp) & (pm.method == meth)].iloc[0]
out = {'source': 'V. Krishna, M.S. thesis, NC State Univ., 2021, Tables 2.2-2.3 (published DPT; not measured by the authors)',
       'device': 'GeneSiC G3R60MS33N 3.3 kV JBSFET (single device)', 'points': int(len(x)), 'primary_anchor': x.record_id[pa],
       'VDD_over_Vrating_range': [r(x.test_VDD_V.min() / 3300, 4), r(x.test_VDD_V.max() / 3300, 4)],
       'cohort_VDD_over_Vrating_range': [r(c.VDD_over_Vrating.min(), 4), r(c.VDD_over_Vrating.max(), 4)],
       'cohort_VDD_max_V': float(c.VDD_V.max()), 'cohort_Rg_ext_max_ohm': float(c.Rg_ext_ohm.max()),
       'conformal_q_log': {k: r(Q[k], 4) for k in COMP}, 'conformal_interval_factor': {k: r(np.exp(Q[k]), 3) for k in COMP},
       'primary': {k: {m: {kk: r(v, 1) for kk, v in sel(k, m).items() if kk not in ('subset', 'component', 'method', 'N')} for m in pm[pm.component == k].method.unique()} for k in COMP},
       'primary_subsets': {k: {sub: {m: r(sel(k, m, sub).MAPE_pct) for m in [S, 'V-I proportional rule', 'anchor value unchanged']} for sub in ('differs in 1 condition', 'differs in >=2 conditions')} for k in COMP},
       'primary_PI90_coverage': {k: r(cov[k] * 100) for k in COMP},
       'all_anchor_MAPE_median': {k: {m: r(g['50%']) for m, g in summ[summ.component == k].set_index('method').iterrows()} for k in COMP},
       'all_anchor_MAPE_IQR': {k: {m: [r(g['25%']), r(g['75%'])] for m, g in summ[summ.component == k].set_index('method').iterrows()} for k in COMP},
       'all_anchor_MAPE_range': {k: {m: [r(g['min']), r(g['max'])] for m, g in summ[summ.component == k].set_index('method').iterrows()} for k in COMP},
       'all_anchor_wins': wins,
       'all_anchor_PI90_coverage': {k: {s: r(v * 100) for s, v in cov_all.loc[k].items()} for k in COMP},
       'all_anchor_subset_MAPE': {f'{k}|{m}|{s}': r(v) for (k, m, s), v in sub_all.items()},
       'exponents': {f'{a}|{b}': {kk: (r(v, 3) if pd.notna(v) else None) for kk, v in rr.items()} for (a, b), rr in ex.set_index(['component', 'exponent']).iterrows()},
       'conformal_note': 'split conformal: law fitted on proper-training curves (70%), threshold from calibration curves (30%), interval centred on the same split-fitted law',
       'max_rel_diff_split_vs_full_law': r(dev_split, 6),
       'cp_split_sensitivity': {f'{row.grouping}|{row.component}': {kk: r(v, 4) for kk, v in row.items() if kk not in ('grouping', 'component')} for _, row in cps_sum.iterrows()},
       'zero_shot_evaluated': False,
       'zero_shot_reason': 'R_DS(on), C_iss, C_rss and Q_gd not reported for the device; not imputed',
       'screened_out_records': int((scr.decision == 'excluded').sum())}
(R2 / 'F_external_summary.json').write_text(json.dumps(out, indent=2), encoding='utf-8')
print(pm[pm.subset == 'all 26 non-anchor points'].round(1).to_string())
print(summ.round(1).to_string()); print(ex.round(3).to_string()); print(json.dumps({k: out[k] for k in ('primary_PI90_coverage', 'all_anchor_wins', 'all_anchor_PI90_coverage', 'primary_subsets', 'all_anchor_subset_MAPE', 'conformal_interval_factor')}, indent=1))
