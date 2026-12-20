#!/usr/bin/env python3
"""Additional checks prompted by anticipated reviewer questions.

G1. Independent scaling-law fits per manufacturer (each fitted ONLY on that manufacturer's
    non-anchor points), with curve-cluster bootstrap 95% intervals. The leave-one-manufacturer-out
    coefficients of Table IV share three of their four training manufacturers, so their similarity
    alone overstates manufacturer invariance. A coefficient is reported as not identifiable when the
    manufacturer's data contain fewer than two distinct values of that variable.
G2. Calibration grouping for split conformal prediction under manufacturer hold-out: calibration
    curves drawn by curve (as in Table VI, devices may also appear in proper training) versus by
    device (calibration devices never appear in proper training). Base models are always fitted on
    the proper-training part only and applied unchanged to the held-out manufacturer.
Outputs: results/paper/G_scaling_law_independent.csv, G_cp_calibration_grouping.csv,
         G_cp_calibration_grouping_summary.csv
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupShuffleSplit

from reproduce import PHYS_SET, TARGET, SEED0, MANUFACTURERS, xgb_model
from ieee_experiments import (choose_anchor, add_anchor_features, ANCHOR_FEATS, scores, interval, cover_width,
                              curve_level_q, SEEDS, ALPHA)

ap = argparse.ArgumentParser(); ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
root = ap.parse_args().root
R2 = root / 'results' / 'paper'
c = pd.read_csv(root / 'data/1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
anchors = choose_anchor(c)
d = add_anchor_features(c, anchors)
n_ = d[~d.is_anchor]
BOOT = 2000
RAW = {'lr_V': 'VDD_V', 'lr_I': 'ID_A', 'lr_Rg': 'Rg_ext_ohm', 'dT': 'temperature_C'}


# ---------------------------------------------------------------- G1 independent fits
def fit(sub):
    feats = [f for f in ANCHOR_FEATS if sub[RAW[f]].nunique() >= 2 and sub[f].std() > 1e-9]
    X = np.column_stack([np.ones(len(sub)), sub[feats].to_numpy()])
    assert np.linalg.matrix_rank(X) == X.shape[1]
    lin = LinearRegression().fit(sub[feats], sub.log_ratio)
    out = dict.fromkeys(['intercept'] + ANCHOR_FEATS, np.nan)
    out['intercept'] = lin.intercept_; out.update(dict(zip(feats, lin.coef_)))
    return out, feats


rows = []
rng = np.random.default_rng(SEED0)
for scope in MANUFACTURERS + ['all five (pooled)']:
    sub = n_ if scope.startswith('all') else n_[n_.manufacturer == scope]
    est, feats = fit(sub)
    curves = sub.curve_id.unique(); g = {cv: sub[sub.curve_id == cv] for cv in curves}
    bs = []
    for _ in range(BOOT):
        pick = rng.choice(curves, size=len(curves), replace=True)
        b = pd.concat([g[cv] for cv in pick])
        X = np.column_stack([np.ones(len(b)), b[feats].to_numpy()])
        if np.linalg.matrix_rank(X) == X.shape[1]:  # every coefficient identifiable in this resample
            lin = LinearRegression().fit(b[feats], b.log_ratio); bs.append(dict(zip(feats, lin.coef_)))
    bs = pd.DataFrame(bs)
    for f in ANCHOR_FEATS:
        ok = f in feats
        rows.append({'scope': scope, 'coefficient': f, 'estimate': est[f] if ok else np.nan,
                     'ci95_low': bs[f].quantile(.025) if ok else np.nan, 'ci95_high': bs[f].quantile(.975) if ok else np.nan,
                     'identifiable': ok, 'distinct_values': int(sub[RAW[f]].nunique()), 'points': len(sub), 'curves': len(curves),
                     'valid_bootstrap_reps': len(bs)})
G1 = pd.DataFrame(rows)
G1.to_csv(R2 / 'G_scaling_law_independent.csv', index=False, float_format='%.5f')

# ---------------------------------------------------------------- G2 calibration grouping
recs = []
for m in MANUFACTURERS:
    src = d[d.manufacturer != m].reset_index(drop=True)
    tgt = d[(d.manufacturer == m) & (~d.is_anchor)].reset_index(drop=True)
    y_t = tgt[TARGET].to_numpy(float)
    for seed in SEEDS:
        for grouping, key in (('curve', 'curve_id'), ('device', 'device_key')):
            a, b = next(GroupShuffleSplit(n_splits=1, test_size=.30, random_state=seed).split(src, groups=src[key]))
            ptr, pcal = src.iloc[a], src.iloc[b]
            assert not set(ptr.curve_id) & set(pcal.curve_id)
            if grouping == 'device':
                assert not set(ptr.device_key) & set(pcal.device_key)
            pcal = pcal[~pcal.is_anchor]; y_cal = pcal[TARGET].to_numpy(float)
            imp = SimpleImputer(strategy='median', keep_empty_features=True).fit(ptr[PHYS_SET])
            xg = xgb_model(seed).fit(imp.transform(ptr[PHYS_SET]), ptr[TARGET])
            ptr_n = ptr[~ptr.is_anchor]
            lin = LinearRegression().fit(ptr_n[ANCHOR_FEATS], ptr_n.log_ratio)
            base = {'zero_shot': (xg.predict(imp.transform(pcal[PHYS_SET])), xg.predict(imp.transform(tgt[PHYS_SET]))),
                    'scaling_law': (pcal.ref_E.to_numpy() * np.exp(lin.predict(pcal[ANCHOR_FEATS])),
                                    tgt.ref_E.to_numpy() * np.exp(lin.predict(tgt[ANCHOR_FEATS])))}
            for bname, (p_cal, p_t) in base.items():
                for kind in ('abs', 'log'):
                    q, n = curve_level_q(scores(kind, y_cal, p_cal), pcal.curve_id)
                    lo, hi = interval(kind, p_t, q)
                    cov, w, rw = cover_width(y_t, lo, hi)
                    recs.append({'manufacturer': m, 'seed': seed, 'grouping': grouping, 'base': bname, 'score': kind,
                                 'coverage': cov, 'median_rel_width': rw, 'n_cal_curves': n, 'n_cal_devices': pcal.device_key.nunique(),
                                 'q': q})
G2 = pd.DataFrame(recs); G2.to_csv(R2 / 'G_cp_calibration_grouping.csv', index=False, float_format='%.5f')
G2['finite'] = np.isfinite(G2.q)
sm = G2.groupby(['grouping', 'base', 'score', 'manufacturer'], sort=False).agg(cov=('coverage', 'mean'), relw=('median_rel_width', 'median'),
                                                                               inf=('finite', lambda s: int((~s).sum())), ncal=('n_cal_curves', 'median')).reset_index()
S = sm.groupby(['grouping', 'base', 'score'], sort=False).agg(macro_coverage=('cov', 'mean'), min_mfr_coverage=('cov', 'min'),
                                                               median_rel_width=('relw', 'median'), infinite_runs=('inf', 'sum'),
                                                               median_cal_curves=('ncal', 'median')).reset_index()
S.to_csv(R2 / 'G_cp_calibration_grouping_summary.csv', index=False, float_format='%.4f')
print(G1.round(3).to_string()); print(S.round(3).to_string())
