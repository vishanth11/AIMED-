#!/usr/bin/env python3
"""Evaluate the released models on NEW devices (e.g., in-house double-pulse-test measurements).

Input: a CSV following data/templates/new_device_measurements_TEMPLATE.csv. Each device needs
  * one row with role = datasheet_anchor  (the E_on/E_off of the device's datasheet table and its
    test condition; this is the only target information used by the one-shot scaling law), and
  * one or more rows with role = measured  (the switching energies to be predicted, e.g. DPT results).
Static parameters (rds_on_typ_mohm, ciss_pF, coss_pF, crss_pF, qg_nC, qgd_nC, rg_internal_ohm,
voltage_rating_V) are copied from the device datasheet and repeated on every row of the device.

What it does (no model is refitted on the new data):
  1. zero-shot XGBoost trained on the full 1200 V cohort (physics-aware features);
  2. one-shot fitted scaling law (Eq. 1) with coefficients fitted on the full 1200 V cohort;
  3. 90% split-conformal intervals (log score, curve-level calibration): the law is refitted on 70% of the
     1200 V curves, the threshold comes from the other 30% (never used for that fit), and the interval is
     centred on this split-fitted law; the point prediction in step 2 uses the law fitted on all curves;
  4. per-point predictions, intervals and coverage, plus per-device and pooled error metrics.
Outputs go to results/new_devices/.

Usage:  python src/validate_new_devices.py data/my_dpt_measurements.csv
Self-check without new data (uses the 650 V-class / 1700 V datasheet points as stand-ins):
        python src/validate_new_devices.py --selfcheck
"""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupShuffleSplit

from reproduce import PHYS_SET, TARGET, SEED0, xgb_model, calc_q, mvals
from ieee_experiments import choose_anchor, add_anchor_features, ANCHOR_FEATS, curve_level_q, scores, interval

ALPHA = 0.10
REQ = ['device_key', 'manufacturer', 'role', 'VDD_V', 'ID_A', 'temperature_C', 'Rg_ext_ohm', 'VGS_on_V', 'VGS_off_V',
       'Eon_uJ', 'Eoff_uJ', 'rds_on_typ_mohm', 'ciss_pF', 'coss_pF', 'crss_pF', 'qg_nC', 'qgd_nC', 'rg_internal_ohm', 'voltage_rating_V']


def add_features(d):
    d = d.copy()
    d[TARGET] = d.Eon_uJ + d.Eoff_uJ
    d['VxI_kW'] = d.VDD_V * d.ID_A / 1000
    d['QgV_uJ'] = d.qg_nC * d.VDD_V / 1000
    d['QgdV_uJ'] = d.qgd_nC * d.VDD_V / 1000
    d['ECoss_linear_uJ'] = .5 * d.coss_pF * 1e-6 * d.VDD_V ** 2
    d['Rg_total_ohm'] = d.Rg_ext_ohm + d.rg_internal_ohm
    d['Rds_I2_W'] = d.rds_on_typ_mohm / 1000 * d.ID_A ** 2
    d['VDD_over_Vrating'] = d.VDD_V / d.voltage_rating_V
    return d


def fit_reference(c):
    """Models and conformal thresholds fitted on the 1200 V cohort only."""
    imp = SimpleImputer(strategy='median', keep_empty_features=True).fit(c[PHYS_SET])
    xg = xgb_model(SEED0).fit(imp.transform(c[PHYS_SET]), c[TARGET])
    a = choose_anchor(c); dc = add_anchor_features(c, a)
    trn = dc[~dc.is_anchor]
    lin = LinearRegression().fit(trn[ANCHOR_FEATS], trn.log_ratio)
    # curve-level conformal threshold for the scaling law (calibration curves held out from the fit)
    tr, cal = next(GroupShuffleSplit(n_splits=1, test_size=.3, random_state=SEED0).split(trn, groups=trn.curve_id))
    lin_c = LinearRegression().fit(trn.iloc[tr][ANCHOR_FEATS], trn.iloc[tr].log_ratio)
    cc = trn.iloc[cal]
    pc = cc.ref_E * np.exp(lin_c.predict(cc[ANCHOR_FEATS]))
    q_sl, n_sl = curve_level_q(scores('log', cc[TARGET].to_numpy(), pc.to_numpy()), cc.curve_id)
    return imp, xg, lin, lin_c, q_sl, n_sl


def evaluate(new, c, out):
    for col in REQ:
        if col not in new.columns:
            raise SystemExit(f'missing column: {col}')
    new = add_features(new)
    imp, xg, lin, lin_c, q_sl, n_sl = fit_reference(c)
    # missing internal gate resistance: use the 1200 V cohort device median for the anchor ratio only
    rg_med = float(c.groupby('device_key').rg_internal_ohm.first().median())
    new['Rg_total_fill'] = new.Rg_ext_ohm + new.rg_internal_ohm.fillna(rg_med)
    rows = []
    for dk, g in new.groupby('device_key'):
        anc = g[g.role == 'datasheet_anchor']
        meas = g[g.role == 'measured']
        if len(anc) != 1 or len(meas) == 0:
            print(f'skip {dk}: needs exactly one datasheet_anchor row and >=1 measured rows'); continue
        a = anc.iloc[0]
        m = meas.copy()
        m['pred_zero_shot_uJ'] = xg.predict(imp.transform(m[PHYS_SET]))
        rg_ref = a.Rg_total_fill
        x = pd.DataFrame({'lr_V': np.log(m.VDD_V / a.VDD_V), 'lr_I': np.log(m.ID_A / a.ID_A),
                          'lr_Rg': np.log(np.maximum(m.Rg_total_fill, .1) / max(rg_ref, .1)), 'dT': m.temperature_C - a.temperature_C})
        m['pred_scaling_law_uJ'] = (a.Eon_uJ + a.Eoff_uJ) * np.exp(lin.predict(x[ANCHOR_FEATS]))
        m['pi_centre_split_law_uJ'] = (a.Eon_uJ + a.Eoff_uJ) * np.exp(lin_c.predict(x[ANCHOR_FEATS]))
        lo, hi = interval('log', m.pi_centre_split_law_uJ.to_numpy(), q_sl)
        m['pi90_low_uJ'], m['pi90_high_uJ'] = lo, hi
        m['covered'] = (m[TARGET] >= lo) & (m[TARGET] <= hi)
        rows.append(m)
    if not rows:
        raise SystemExit('no device could be evaluated')
    res = pd.concat(rows)
    out.mkdir(parents=True, exist_ok=True)
    keep = ['device_key', 'manufacturer', 'VDD_V', 'ID_A', 'temperature_C', 'Rg_ext_ohm', 'Eon_uJ', 'Eoff_uJ', TARGET,
            'pred_zero_shot_uJ', 'pred_scaling_law_uJ', 'pi_centre_split_law_uJ', 'pi90_low_uJ', 'pi90_high_uJ', 'covered']
    res[keep].to_csv(out / 'point_predictions.csv', index=False, float_format='%.3f')
    dev = res.groupby('device_key').apply(lambda g: pd.Series({
        'N': len(g), 'MAE_zero_shot_uJ': np.mean(np.abs(g[TARGET] - g.pred_zero_shot_uJ)),
        'MAE_scaling_law_uJ': np.mean(np.abs(g[TARGET] - g.pred_scaling_law_uJ)), 'coverage_90': g.covered.mean()}), include_groups=False)
    dev.to_csv(out / 'device_metrics.csv', float_format='%.3f')
    summary = {'devices': int(res.device_key.nunique()), 'points': int(len(res)),
               'zero_shot': mvals(res[TARGET], res.pred_zero_shot_uJ), 'scaling_law': mvals(res[TARGET], res.pred_scaling_law_uJ),
               'scaling_law_PI90_coverage': float(res.covered.mean()), 'conformal_q_log': float(q_sl), 'calibration_curves': int(n_sl),
               'note': 'Models and thresholds are fitted on the 1200 V datasheet cohort; coverage on new devices is empirical.'}
    (out / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))
    return summary


def selfcheck(root):
    """Build a measurement-format file from the external-voltage datasheet points and run it."""
    full = pd.read_csv(root / 'data/all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv')
    ext = full[full.voltage_class_V != 1200].copy()
    a = choose_anchor(ext.reset_index(drop=True))
    ext = ext.reset_index(drop=True)
    ext['role'] = 'measured'
    for dk, (i, _) in a.items():
        ext.loc[i, 'role'] = 'datasheet_anchor'
    return ext[REQ]


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('csv', nargs='?', type=Path)
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    a = ap.parse_args()
    c = pd.read_csv(a.root / 'data/1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
    if a.selfcheck:
        evaluate(selfcheck(a.root), c, a.root / 'results' / 'new_devices_selfcheck')
    elif a.csv:
        evaluate(pd.read_csv(a.csv), c, a.root / 'results' / 'new_devices')
    else:
        ap.error('give a CSV file or --selfcheck')
