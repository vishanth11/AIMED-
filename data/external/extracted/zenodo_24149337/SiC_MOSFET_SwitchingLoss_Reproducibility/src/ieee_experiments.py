#!/usr/bin/env python3
"""Additional experiments for the IEEE Access manuscript.

Builds on reproduce.py (same data, features, XGBoost settings and CP rule) and adds:
  A. Protocol ladder for five learners (Ridge, RF, ET, XGBoost, MLP) with 10 seeds each,
     including device-held-out evaluation.
  B. Statistical support for the physics-aware feature gain (curve-cluster bootstrap of the
     paired MAE difference, device-level Wilcoxon test, seed-level repeats).
  C. One-shot anchored transfer: every datasheet reports E_on/E_off at one nominal test
     condition. Methods that use only this single target-device point are compared with
     zero-shot learning, a datasheet V*I scaling rule, and a fitted power-law scaling law.
  D. Conformal prediction variants: absolute, relative and log-ratio scores; source-only,
     target-only and pooled calibration; curve-level (max-per-curve) calibration;
     conformalized quantile regression (CQR).
All per-seed / per-fold records are written to results/paper/.
"""
import argparse, json, platform, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupShuffleSplit, LeaveOneGroupOut, train_test_split
from xgboost import XGBRegressor
import sklearn, xgboost

from reproduce import (RAW_FEATURES, PHYS_SET, TARGET, SEED0, MANUFACTURERS,
                       get_model, mvals, calc_q, xgb_model)

warnings.filterwarnings('ignore')
SEEDS = list(range(SEED0, SEED0 + 10))
ALPHA = 0.10
REUSE_A = False
EPS = 1.0  # µJ floor used only to keep relative/log scores finite


# ---------------------------------------------------------------- learners
def make_mlp(seed):
    return MLPRegressor(hidden_layer_sizes=(64, 32), activation='relu', alpha=1e-3,
                        learning_rate_init=1e-3, max_iter=4000, tol=1e-6,
                        n_iter_no_change=50, random_state=int(seed))


def fit_predict(train, test, features, model, seed, target=TARGET, return_model=False):
    """Median imputation fitted on train only; Ridge and MLP are standardised; the MLP
    target is standardised as well (inverse-transformed for prediction)."""
    imp = SimpleImputer(strategy='median', keep_empty_features=True)
    Xtr = imp.fit_transform(train[features]); Xte = imp.transform(test[features])
    ytr = train[target].to_numpy(float)
    xs = ys = None
    if model in ('Ridge', 'MLP'):
        xs = StandardScaler().fit(Xtr); Xtr = xs.transform(Xtr); Xte = xs.transform(Xte)
    if model == 'MLP':
        mu, sd = ytr.mean(), ytr.std()
        est = make_mlp(seed).fit(Xtr, (ytr - mu) / sd)
        pred = est.predict(Xte) * sd + mu
    else:
        est = get_model(model, seed).fit(Xtr, ytr)
        pred = est.predict(Xte)
    if return_model:
        return pred, est, imp, xs
    return pred


def split_iter(cohort, protocol, seed):
    n = len(cohort)
    if protocol == 'row_random':
        tr, te = train_test_split(np.arange(n), test_size=.2, random_state=seed)
        yield 'all', tr, te
    elif protocol == 'curve_group':
        tr, te = next(GroupShuffleSplit(test_size=.2, random_state=seed).split(cohort, groups=cohort.curve_id))
        yield 'all', tr, te
    elif protocol == 'device_ood':
        for tr, te in LeaveOneGroupOut().split(cohort, groups=cohort.device_key):
            yield cohort.device_key.iloc[te[0]], tr, te
    elif protocol == 'manufacturer_ood':
        for tr, te in LeaveOneGroupOut().split(cohort, groups=cohort.manufacturer):
            yield cohort.manufacturer.iloc[te[0]], tr, te


# ---------------------------------------------------------------- A. protocol ladder
def protocol_ladder(c):
    y = c[TARGET].to_numpy(float)
    per_seed, oof_rows = [], []
    learners = [('Ridge', PHYS_SET), ('RandomForest', PHYS_SET), ('ExtraTrees', PHYS_SET),
                ('XGBoost', PHYS_SET), ('MLP', PHYS_SET), ('XGBoost_raw', RAW_FEATURES)]
    for proto in ('row_random', 'curve_group', 'device_ood', 'manufacturer_ood'):
        for name, feats in learners:
            model = 'XGBoost' if name == 'XGBoost_raw' else name
            seeds = SEEDS if not (model == 'Ridge' and proto in ('device_ood', 'manufacturer_ood')) else [SEED0]
            for seed in seeds:
                if proto in ('device_ood', 'manufacturer_ood'):
                    pred = np.full(len(c), np.nan)
                    for g, tr, te in split_iter(c, proto, seed):
                        pred[te] = fit_predict(c.iloc[tr], c.iloc[te], feats, model, seed)
                    per_seed.append({'protocol': proto, 'learner': name, 'seed': seed, **mvals(y, pred)})
                    oof_rows.append(pd.DataFrame({'protocol': proto, 'learner': name, 'seed': seed,
                                                  'row_id': c.row_id, 'pred_uJ': pred}))
                else:
                    (_, tr, te), = list(split_iter(c, proto, seed))
                    p = fit_predict(c.iloc[tr], c.iloc[te], feats, model, seed)
                    per_seed.append({'protocol': proto, 'learner': name, 'seed': seed, **mvals(y[te], p)})
    ps = pd.DataFrame(per_seed)
    summ = ps.groupby(['protocol', 'learner'], sort=False).agg(
        MAE_mean=('MAE', 'mean'), MAE_sd=('MAE', 'std'), RMSE_mean=('RMSE', 'mean'), RMSE_sd=('RMSE', 'std'),
        R2_mean=('R2', 'mean'), R2_sd=('R2', 'std'), MAPE_mean=('MAPE', 'mean'), runs=('MAE', 'size')).reset_index()
    return ps, summ, pd.concat(oof_rows, ignore_index=True)


# ---------------------------------------------------------------- B. physics vs raw statistics
def physics_gain_stats(c, oof, boot=2000):
    y = c[TARGET].to_numpy(float)
    def get(l, s=SEED0):
        d = oof[(oof.protocol == 'manufacturer_ood') & (oof.learner == l) & (oof.seed == s)]
        return d.set_index('row_id').loc[c.row_id, 'pred_uJ'].to_numpy()
    p_phys, p_raw = get('XGBoost'), get('XGBoost_raw')
    e_phys, e_raw = np.abs(y - p_phys), np.abs(y - p_raw)
    d = c.reset_index(drop=True)
    chunks = [d.index[(d.manufacturer == m) & (d.curve_id == v)].to_numpy()
              for m in MANUFACTURERS for v in d.loc[d.manufacturer == m, 'curve_id'].unique()]
    by_m = {m: [ch for ch in chunks if d.manufacturer.iloc[ch[0]] == m] for m in MANUFACTURERS}
    rng = np.random.default_rng(SEED0)
    deltas = []
    for _ in range(boot):
        ix = np.concatenate([np.concatenate([cl[j] for j in rng.integers(len(cl), size=len(cl))]) for cl in by_m.values()])
        deltas.append(e_raw[ix].mean() - e_phys[ix].mean())
    deltas = np.array(deltas)
    dev = d.assign(e_phys=e_phys, e_raw=e_raw).groupby('device_key')[['e_phys', 'e_raw']].mean()
    w = wilcoxon(dev.e_raw, dev.e_phys, alternative='two-sided')
    mfr = d.assign(e_phys=e_phys, e_raw=e_raw).groupby('manufacturer')[['e_phys', 'e_raw']].mean()
    seed_rows = []
    for s in SEEDS:
        a, b = np.abs(y - get('XGBoost', s)).mean(), np.abs(y - get('XGBoost_raw', s)).mean()
        seed_rows.append({'seed': s, 'MAE_physics': a, 'MAE_raw': b, 'gain_pct': 100 * (b - a) / b})
    sr = pd.DataFrame(seed_rows)
    out = {'MAE_raw': float(e_raw.mean()), 'MAE_physics': float(e_phys.mean()),
           'delta_MAE_uJ': float(e_raw.mean() - e_phys.mean()),
           'delta_MAE_curve_bootstrap_95CI': [float(np.quantile(deltas, .025)), float(np.quantile(deltas, .975))],
           'bootstrap_prob_delta_le_0': float(np.mean(deltas <= 0)),
           'device_wilcoxon_p': float(w.pvalue), 'devices_improved': int((dev.e_raw > dev.e_phys).sum()), 'devices': int(len(dev)),
           'manufacturers_improved': [m for m in MANUFACTURERS if mfr.loc[m, 'e_raw'] > mfr.loc[m, 'e_phys']],
           'seed_gain_pct_mean': float(sr.gain_pct.mean()), 'seed_gain_pct_sd': float(sr.gain_pct.std()),
           'seed_gain_pct_min': float(sr.gain_pct.min()), 'seed_gain_pct_max': float(sr.gain_pct.max())}
    dev = dev.reset_index().rename(columns={'e_phys': 'MAE_physics_uJ', 'e_raw': 'MAE_raw_uJ'})
    return out, sr, dev, pd.DataFrame({'delta_MAE_uJ': deltas})


# ---------------------------------------------------------------- C. one-shot anchored transfer
def choose_anchor(c):
    """Anchor = the datasheet electrical-characteristics table point (source_quality A),
    preferring 25 °C. For a device without a table point, the point nearest the device's
    median operating condition (standardised VDD, ID, Rg_ext, T) is used."""
    rows = {}
    for dk, g in c.groupby('device_key'):
        a = g[g.source_quality == 'A']
        if len(a):
            a = a.sort_values(['temperature_C'])
            rows[dk] = (a.index[0], 'datasheet_table')
        else:
            cols = ['VDD_V', 'ID_A', 'Rg_ext_ohm', 'temperature_C']
            z = (g[cols] - g[cols].median()) / g[cols].std(ddof=0).replace(0, 1)
            rows[dk] = ((z ** 2).sum(axis=1).idxmin(), 'nearest_median_condition')
    return rows


def add_anchor_features(c, anchors):
    d = c.copy()
    # one device (ROHM SCT4036KR) lacks a datasheet internal gate resistance; for the anchor
    # ratio only, it is filled with the median internal Rg of the other 1200 V devices.
    rg_int = d.groupby('device_key').rg_internal_ohm.first()
    d['Rg_total_fill'] = d.Rg_ext_ohm + d.rg_internal_ohm.fillna(rg_int.median())
    ref = {dk: d.loc[i] for dk, (i, _) in anchors.items()}
    d['is_anchor'] = False
    for dk, (i, _) in anchors.items():
        d.loc[i, 'is_anchor'] = True
    for col, new in [('VDD_V', 'ref_V'), ('ID_A', 'ref_I'), ('Rg_total_fill', 'ref_Rg'), ('temperature_C', 'ref_T'), (TARGET, 'ref_E')]:
        d[new] = d.device_key.map(lambda k: ref[k][col])
    d['lr_V'] = np.log(d.VDD_V / d.ref_V)
    d['lr_I'] = np.log(d.ID_A / d.ref_I)
    d['lr_Rg'] = np.log(np.maximum(d.Rg_total_fill, .1) / np.maximum(d.ref_Rg, .1))
    d['dT'] = d.temperature_C - d.ref_T
    d['log_ratio'] = np.log(np.maximum(d[TARGET], EPS) / np.maximum(d.ref_E, EPS))
    return d


ANCHOR_FEATS = ['lr_V', 'lr_I', 'lr_Rg', 'dT']
COEFS = []


def anchored_methods(c, anchors, seed=SEED0):
    """Return predictions (manufacturer-OOD) for all one-shot and zero-shot methods."""
    d = add_anchor_features(c, anchors)
    out = pd.DataFrame({'row_id': d.row_id, 'manufacturer': d.manufacturer, 'device_key': d.device_key,
                        'curve_id': d.curve_id, 'is_anchor': d.is_anchor, 'y_uJ': d[TARGET]})
    for m in MANUFACTURERS:
        tr = d[d.manufacturer != m]; te = d[d.manufacturer == m]
        ix = te.index
        # zero-shot XGBoost (reference)
        p0, est, imp, _ = fit_predict(tr, te, PHYS_SET, 'XGBoost', seed, return_model=True)
        out.loc[ix, 'zero_shot_XGB'] = p0
        # datasheet V*I scaling rule from the anchor
        out.loc[ix, 'scaling_rule_VI'] = te.ref_E * (te.VDD_V / te.ref_V) * (te.ID_A / te.ref_I)
        # power-law scaling law fitted on source manufacturers (log-ratio linear model)
        trn = tr[~tr.is_anchor]
        lin = LinearRegression().fit(trn[ANCHOR_FEATS], trn.log_ratio)
        COEFS.append({'held_out': m, 'seed': seed, 'intercept': lin.intercept_, **dict(zip(ANCHOR_FEATS, lin.coef_))})
        out.loc[ix, 'scaling_law_fitted'] = te.ref_E * np.exp(lin.predict(te[ANCHOR_FEATS]))
        # zero-shot XGBoost re-scaled so that it passes through the anchor point
        anc_pred = pd.Series(p0, index=ix)[te.is_anchor]
        ratio = te.device_key.map(dict(zip(te.loc[anc_pred.index, 'device_key'],
                                           np.maximum(te.loc[anc_pred.index, TARGET], EPS) / np.maximum(anc_pred.values, EPS))))
        out.loc[ix, 'anchored_XGB_rescaled'] = p0 * ratio.to_numpy()
        # anchored residual XGBoost: learns log(E/E_anchor) from device features + anchor ratios
        feats = PHYS_SET + ANCHOR_FEATS
        imp2 = SimpleImputer(strategy='median', keep_empty_features=True)
        xg = xgb_model(seed).fit(imp2.fit_transform(trn[feats]), trn.log_ratio)
        out.loc[ix, 'anchored_XGB_ratio'] = te.ref_E * np.exp(xg.predict(imp2.transform(te[feats])))
    out['anchor_rule'] = out.device_key.map(lambda k: anchors[k][1])
    return out


ANCH_METHODS = ['zero_shot_XGB', 'scaling_rule_VI', 'scaling_law_fitted', 'anchored_XGB_rescaled', 'anchored_XGB_ratio']


def anchored_summary(pred):
    ev = pred[~pred.is_anchor]
    rows = []
    for meth in ANCH_METHODS:
        rows.append({'method': meth, 'scope': 'pooled', 'N': len(ev), **mvals(ev.y_uJ, ev[meth])})
        for m in MANUFACTURERS:
            e = ev[ev.manufacturer == m]
            rows.append({'method': meth, 'scope': m, 'N': len(e), **mvals(e.y_uJ, e[meth])})
    return pd.DataFrame(rows)


def random_anchor_sensitivity(c, reps=20):
    """Anchor drawn at random from each device's points (repeat 20 times)."""
    rng = np.random.default_rng(SEED0)
    rec = []
    for r in range(reps):
        anchors = {dk: (rng.choice(g.index.to_numpy()), 'random') for dk, g in c.groupby('device_key')}
        p = anchored_methods(c, anchors, seed=SEED0)
        ev = p[~p.is_anchor]
        for meth in ANCH_METHODS:
            rec.append({'rep': r, 'method': meth, **mvals(ev.y_uJ, ev[meth])})
    return pd.DataFrame(rec)


def anchored_stats(pred, boot=2000):
    """Paired comparison: fitted scaling law vs zero-shot XGBoost on non-anchor points (seed SEED0)."""
    ev = pred[~pred.is_anchor].reset_index(drop=True)
    e0 = np.abs(ev.y_uJ - ev.zero_shot_XGB).to_numpy(); e1 = np.abs(ev.y_uJ - ev.scaling_law_fitted).to_numpy()
    by_m = {m: [ev.index[(ev.manufacturer == m) & (ev.curve_id == v)].to_numpy()
                for v in ev.loc[ev.manufacturer == m, 'curve_id'].unique()] for m in MANUFACTURERS}
    rng = np.random.default_rng(SEED0); deltas = []
    for _ in range(boot):
        ix = np.concatenate([np.concatenate([cl[j] for j in rng.integers(len(cl), size=len(cl))]) for cl in by_m.values()])
        deltas.append(e0[ix].mean() - e1[ix].mean())
    dev = ev.assign(e0=e0, e1=e1).groupby('device_key')[['e0', 'e1']].mean()
    w = wilcoxon(dev.e0, dev.e1)
    return {'MAE_zero_shot': float(e0.mean()), 'MAE_scaling_law': float(e1.mean()),
            'delta_MAE_uJ': float(e0.mean() - e1.mean()), 'reduction_pct': float(100 * (e0.mean() - e1.mean()) / e0.mean()),
            'delta_curve_bootstrap_95CI': [float(np.quantile(deltas, .025)), float(np.quantile(deltas, .975))],
            'device_wilcoxon_p': float(w.pvalue), 'devices_improved': int((dev.e0 > dev.e1).sum()), 'devices': int(len(dev))}


def external_voltage_anchored(c, full):
    """Cross-voltage stress test: models trained on the full 1200 V cohort, applied to the
    650 V-class and 1700 V devices. One-shot methods use each external device's own anchor."""
    a_c = choose_anchor(c); dc = add_anchor_features(c, a_c)
    trn = dc[~dc.is_anchor]
    lin = LinearRegression().fit(trn[ANCHOR_FEATS], trn.log_ratio)
    rows = []
    for v in (600, 1700):
        ext = full[full.voltage_class_V == v].reset_index(drop=True)
        a_e = choose_anchor(ext); de = add_anchor_features(ext, a_e)
        p0 = fit_predict(c, de, PHYS_SET, 'XGBoost', SEED0)
        de = de.assign(zero_shot_XGB=p0, scaling_law_fitted=de.ref_E * np.exp(lin.predict(de[ANCHOR_FEATS])),
                       scaling_rule_VI=de.ref_E * (de.VDD_V / de.ref_V) * (de.ID_A / de.ref_I))
        ev = de[~de.is_anchor]
        for meth in ('zero_shot_XGB', 'scaling_rule_VI', 'scaling_law_fitted'):
            rows.append({'voltage_class_V': v, 'method': meth, 'N_eval': len(ev), 'devices': int(ev.device_key.nunique()),
                         'anchors_from_table': int(sum(r == 'datasheet_table' for _, r in a_e.values())),
                         **mvals(ev[TARGET], ev[meth])})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- D. conformal variants
def scores(kind, y, p):
    p = np.maximum(p, EPS); y = np.maximum(y, EPS) if kind == 'log' else y
    if kind == 'abs':
        return np.abs(y - p)
    if kind == 'rel':
        return np.abs(y - p) / p
    if kind == 'log':
        return np.abs(np.log(y) - np.log(p))
    raise ValueError(kind)


def interval(kind, p, q):
    p = np.maximum(p, EPS)
    if not np.isfinite(q):
        return np.full_like(p, -np.inf), np.full_like(p, np.inf)
    if kind == 'abs':
        return p - q, p + q
    if kind == 'rel':
        return p * (1 - q), p * (1 + q)
    if kind == 'log':
        return p * np.exp(-q), p * np.exp(q)


def cover_width(y, lo, hi):
    cov = float(np.mean((y >= lo) & (y <= hi)))
    w = hi - lo
    fin = np.isfinite(w)
    return cov, (float(np.mean(w)) if fin.all() else np.inf), (float(np.median(w / np.maximum(y, EPS))) if fin.all() else np.inf)


def curve_level_q(sc, groups, alpha=ALPHA):
    """One score per calibration curve (max over its points); k-th order statistic over curves."""
    mx = pd.Series(sc).groupby(np.asarray(groups)).max().to_numpy()
    q, k, n = calc_q(mx, alpha, 'correct')
    return q, n


def quantile_xgb(alpha_q, seed):
    return XGBRegressor(n_estimators=250, max_depth=4, learning_rate=0.05, subsample=0.85, colsample_bytree=0.85,
                        reg_alpha=0.05, reg_lambda=1.0, objective='reg:quantileerror', quantile_alpha=alpha_q,
                        random_state=int(seed), n_jobs=1)


def cp_variants(c, anchors):
    """Manufacturer hold-out x 10 seeds. Base point predictors:
       'zero_shot' = XGBoost on PHYS_SET (no target data); 'anchored' = anchored_XGB_ratio and
       'scaling_law' = fitted power-law scaling law (both use one datasheet point of the target device)."""
    d = add_anchor_features(c, anchors)
    recs = []
    for m in MANUFACTURERS:
        src = d[d.manufacturer != m].reset_index(drop=True)
        tgt = d[(d.manufacturer == m) & (~d.is_anchor)].reset_index(drop=True)
        y_t = tgt[TARGET].to_numpy(float)
        for seed in SEEDS:
            a, b = next(GroupShuffleSplit(n_splits=1, test_size=.30, random_state=seed).split(src, groups=src.curve_id))
            ptr, pcal = src.iloc[a], src.iloc[b]
            pcal = pcal[~pcal.is_anchor]
            y_cal = pcal[TARGET].to_numpy(float)
            imp = SimpleImputer(strategy='median', keep_empty_features=True).fit(ptr[PHYS_SET])
            xg = xgb_model(seed).fit(imp.transform(ptr[PHYS_SET]), ptr[TARGET])
            base = {'zero_shot': (xg.predict(imp.transform(pcal[PHYS_SET])), xg.predict(imp.transform(tgt[PHYS_SET])))}
            ptr_n = ptr[~ptr.is_anchor]; feats = PHYS_SET + ANCHOR_FEATS
            imp2 = SimpleImputer(strategy='median', keep_empty_features=True).fit(ptr_n[feats])
            xr = xgb_model(seed).fit(imp2.transform(ptr_n[feats]), ptr_n.log_ratio)
            base['anchored'] = (pcal.ref_E.to_numpy() * np.exp(xr.predict(imp2.transform(pcal[feats]))),
                                tgt.ref_E.to_numpy() * np.exp(xr.predict(imp2.transform(tgt[feats]))))
            lin = LinearRegression().fit(ptr_n[ANCHOR_FEATS], ptr_n.log_ratio)
            base['scaling_law'] = (pcal.ref_E.to_numpy() * np.exp(lin.predict(pcal[ANCHOR_FEATS])),
                                   tgt.ref_E.to_numpy() * np.exp(lin.predict(tgt[ANCHOR_FEATS])))
            # target calibration splits shared by every variant (curve-disjoint)
            tsplits = {}
            for frac in (.2, .3, .4, .5):
                cc, tt = next(GroupShuffleSplit(n_splits=1, train_size=frac, random_state=seed).split(tgt, groups=tgt.curve_id))
                tsplits[frac] = (cc, tt)
            for bname, (p_cal, p_t) in base.items():
                for kind in ('abs', 'rel', 'log'):
                    s_cal = scores(kind, y_cal, p_cal)
                    s_t = scores(kind, y_t, p_t)
                    # source-only, point level
                    q, k, n = calc_q(s_cal, ALPHA, 'correct')
                    lo, hi = interval(kind, p_t, q)
                    cov, w, rw = cover_width(y_t, lo, hi)
                    recs.append({'manufacturer': m, 'seed': seed, 'base': bname, 'score': kind, 'calibration': 'source_point',
                                 'frac': 0.0, 'coverage': cov, 'MPIW_uJ': w, 'median_rel_width': rw, 'n_cal': n, 'q': q})
                    # source-only, curve level
                    q, n = curve_level_q(s_cal, pcal.curve_id)
                    lo, hi = interval(kind, p_t, q)
                    cov, w, rw = cover_width(y_t, lo, hi)
                    recs.append({'manufacturer': m, 'seed': seed, 'base': bname, 'score': kind, 'calibration': 'source_curve',
                                 'frac': 0.0, 'coverage': cov, 'MPIW_uJ': w, 'median_rel_width': rw, 'n_cal': n, 'q': q})
                    for frac, (cc, tt) in tsplits.items():
                        st_c = s_t[cc]
                        for cal_name, pool in (('target_point', st_c), ('pooled_point', np.concatenate([s_cal, st_c]))):
                            q, k, n = calc_q(pool, ALPHA, 'correct')
                            lo, hi = interval(kind, p_t[tt], q)
                            cov, w, rw = cover_width(y_t[tt], lo, hi)
                            recs.append({'manufacturer': m, 'seed': seed, 'base': bname, 'score': kind, 'calibration': cal_name,
                                         'frac': frac, 'coverage': cov, 'MPIW_uJ': w, 'median_rel_width': rw, 'n_cal': n, 'q': q})
            # CQR on the zero-shot learner, source calibration and target calibration
            lo_m = quantile_xgb(ALPHA / 2, seed).fit(imp.transform(ptr[PHYS_SET]), ptr[TARGET])
            hi_m = quantile_xgb(1 - ALPHA / 2, seed).fit(imp.transform(ptr[PHYS_SET]), ptr[TARGET])
            lc, hc = lo_m.predict(imp.transform(pcal[PHYS_SET])), hi_m.predict(imp.transform(pcal[PHYS_SET]))
            lt, ht = lo_m.predict(imp.transform(tgt[PHYS_SET])), hi_m.predict(imp.transform(tgt[PHYS_SET]))
            s_cal = np.maximum(lc - y_cal, y_cal - hc); s_t = np.maximum(lt - y_t, y_t - ht)
            q, k, n = calc_q(s_cal, ALPHA, 'correct')
            cov, w, rw = cover_width(y_t, lt - q, ht + q)
            recs.append({'manufacturer': m, 'seed': seed, 'base': 'zero_shot', 'score': 'cqr', 'calibration': 'source_point',
                         'frac': 0.0, 'coverage': cov, 'MPIW_uJ': w, 'median_rel_width': rw, 'n_cal': n, 'q': q})
            for frac, (cc, tt) in tsplits.items():
                for cal_name, pool in (('target_point', s_t[cc]), ('pooled_point', np.concatenate([s_cal, s_t[cc]]))):
                    q, k, n = calc_q(pool, ALPHA, 'correct')
                    cov, w, rw = cover_width(y_t[tt], lt[tt] - q, ht[tt] + q)
                    recs.append({'manufacturer': m, 'seed': seed, 'base': 'zero_shot', 'score': 'cqr', 'calibration': cal_name,
                                 'frac': frac, 'coverage': cov, 'MPIW_uJ': w, 'median_rel_width': rw, 'n_cal': n, 'q': q})
    return pd.DataFrame(recs)


def cp_summary(r):
    r = r.copy(); r['infinite'] = ~np.isfinite(r.q)
    g = r.groupby(['base', 'score', 'calibration', 'frac', 'manufacturer'], sort=False).agg(
        coverage=('coverage', 'mean'), MPIW=('MPIW_uJ', 'mean'), relw=('median_rel_width', 'median'),
        inf=('infinite', 'sum'), runs=('coverage', 'size')).reset_index()
    out = g.groupby(['base', 'score', 'calibration', 'frac'], sort=False).agg(
        macro_coverage=('coverage', 'mean'), min_mfr_coverage=('coverage', 'min'),
        mean_MPIW_uJ=('MPIW', 'mean'), median_rel_width=('relw', 'median'),
        infinite_runs=('inf', 'sum'), runs=('runs', 'sum')).reset_index()
    return out


# ---------------------------------------------------------------- main
def main(root):
    t0 = time.time()
    out = root / 'results' / 'paper'; out.mkdir(parents=True, exist_ok=True)
    c = pd.read_csv(root / 'data/1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
    if REUSE_A and (out / 'A_ood_predictions_per_seed.csv').exists():
        oof = pd.read_csv(out / 'A_ood_predictions_per_seed.csv')
    else:
        ps, summ, oof = protocol_ladder(c)
        ps.to_csv(out / 'A_protocol_ladder_per_seed.csv', index=False, float_format='%.6f')
        summ.to_csv(out / 'A_protocol_ladder_summary.csv', index=False, float_format='%.6f')
        oof.to_csv(out / 'A_ood_predictions_per_seed.csv', index=False, float_format='%.6f')
    print('A done', round(time.time() - t0, 1))
    gain, sr, dev, boots = physics_gain_stats(c, oof)
    sr.to_csv(out / 'B_physics_gain_per_seed.csv', index=False, float_format='%.6f')
    dev.to_csv(out / 'B_physics_gain_per_device.csv', index=False, float_format='%.6f')
    boots.to_csv(out / 'B_physics_gain_bootstrap.csv', index=False, float_format='%.6f')
    print('B done', gain)
    anchors = choose_anchor(c)
    pd.DataFrame([{'device_key': k, 'anchor_row_id': c.loc[i, 'row_id'], 'rule': r, 'VDD_V': c.loc[i, 'VDD_V'],
                   'ID_A': c.loc[i, 'ID_A'], 'Rg_ext_ohm': c.loc[i, 'Rg_ext_ohm'], 'temperature_C': c.loc[i, 'temperature_C'],
                   'Esw_uJ': c.loc[i, TARGET]} for k, (i, r) in anchors.items()]).to_csv(out / 'C_anchor_points.csv', index=False)
    preds = [anchored_methods(c, anchors, s).assign(seed=s) for s in SEEDS]
    allp = pd.concat(preds, ignore_index=True)
    allp.to_csv(out / 'C_anchored_predictions_per_seed.csv', index=False, float_format='%.6f')
    cs = pd.concat([anchored_summary(p).assign(seed=s) for p, s in zip(preds, SEEDS)], ignore_index=True)
    cs.to_csv(out / 'C_anchored_metrics_per_seed.csv', index=False, float_format='%.6f')
    cs.groupby(['method', 'scope'], sort=False).agg(N=('N', 'first'), MAE_mean=('MAE', 'mean'), MAE_sd=('MAE', 'std'),
        RMSE_mean=('RMSE', 'mean'), R2_mean=('R2', 'mean'), MAPE_mean=('MAPE', 'mean')).reset_index().to_csv(
        out / 'C_anchored_summary.csv', index=False, float_format='%.6f')
    pd.DataFrame(COEFS).drop_duplicates(subset=['held_out']).to_csv(out / 'C_scaling_law_coefficients.csv', index=False, float_format='%.6f')
    astats = anchored_stats(preds[0])
    print('C stats', astats)
    rs = random_anchor_sensitivity(c)
    rs.to_csv(out / 'C_random_anchor_sensitivity.csv', index=False, float_format='%.6f')
    full = pd.read_csv(root / 'data/all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv')
    external_voltage_anchored(c, full).to_csv(out / 'C_external_voltage_anchored.csv', index=False, float_format='%.6f')
    print('C done', round(time.time() - t0, 1))
    r = cp_variants(c, anchors)
    r.to_csv(out / 'D_cp_variants_per_run.csv', index=False, float_format='%.6f')
    cp_summary(r).to_csv(out / 'D_cp_variants_summary.csv', index=False, float_format='%.6f')
    print('D done', round(time.time() - t0, 1))
    meta = {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__,
            'scikit_learn': sklearn.__version__, 'xgboost': xgboost.__version__, 'seeds': SEEDS, 'alpha': ALPHA,
            'physics_gain': gain, 'anchored_vs_zero_shot': astats, 'runtime_s': round(time.time() - t0, 1)}
    (out / 'run_metadata.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument('--reuse-A', action='store_true', help='reuse saved protocol-ladder predictions')
    a = ap.parse_args(); REUSE_A = a.reuse_A
    main(a.root)
