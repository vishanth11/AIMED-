"""Phase 5C/5F (Work Package G): Thermal model diagnosis and hierarchical comparison on Zenodo 20395811."""

from __future__ import annotations

import math
from typing import Any
import numpy as np
from scipy.optimize import minimize

from .external_validation import _regression_metrics
from .uncertainty import wilson_confidence_interval


def _rollout_m1_1rc(irms_sq: np.ndarray, dt: np.ndarray, dT0: float, tau: float, alpha_c: float, q_bias: float) -> np.ndarray:
    n = len(irms_sq)
    p = np.zeros(n, dtype=float)
    p[0] = dT0
    tau = max(tau, 0.5)
    for k in range(n - 1):
        dec = math.exp(-dt[k] / tau)
        drive = alpha_c * irms_sq[k] + q_bias
        p[k + 1] = p[k] * dec + drive * (1.0 - dec)
    return p


def _rollout_m2_1rc_switching(
    irms_sq: np.ndarray, vdc_irms: np.ndarray, dt: np.ndarray, dT0: float, tau: float, alpha_c: float, alpha_sw: float, q_bias: float
) -> np.ndarray:
    n = len(irms_sq)
    p = np.zeros(n, dtype=float)
    p[0] = dT0
    tau = max(tau, 0.5)
    for k in range(n - 1):
        dec = math.exp(-dt[k] / tau)
        drive = alpha_c * irms_sq[k] + alpha_sw * vdc_irms[k] + q_bias
        p[k + 1] = p[k] * dec + drive * (1.0 - dec)
    return p


def _rollout_m3_two_node_foster(
    irms_sq: np.ndarray,
    vdc_irms: np.ndarray,
    dt: np.ndarray,
    dT0: float,
    tau_fast: float,
    tau_slow: float,
    k_fast: float,
    k_slow: float,
    k_sw: float,
    q_bias: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Two-node Foster thermal impedance: fast die/DBC branch + slower heatsink/water branch feeding measured T_tc."""
    n = len(irms_sq)
    x1 = np.zeros(n, dtype=float)
    x2 = np.zeros(n, dtype=float)
    x1[0] = 0.4 * dT0
    x2[0] = 0.6 * dT0
    tf = max(tau_fast, 0.5)
    ts = max(tau_slow, tf + 1.0)
    for k in range(n - 1):
        df = math.exp(-dt[k] / tf)
        ds = math.exp(-dt[k] / ts)
        p_tot = irms_sq[k]
        p_lin = vdc_irms[k]
        x1[k + 1] = x1[k] * df + (k_fast * p_tot + k_sw * p_lin) * (1.0 - df)
        x2[k + 1] = x2[k] * ds + (k_slow * p_tot + q_bias) * (1.0 - ds)
    return x1 + x2, x1


def evaluate_thermal_hierarchy(z20_bundle: dict[str, Any]) -> dict[str, Any]:
    """Compare M1 (1RC Joule), M2 (1RC Joule+Switching), and M3 (Two-node Foster) on chronological Zenodo 20395811."""
    recs = z20_bundle["mapped"]["records"]
    t_s = np.array([r["time_s"] for r in recs], dtype=float)
    irms = np.array([r["irms_mean_A"] for r in recs], dtype=float)
    irms_sq = irms ** 2
    vdc = np.array([r["vdc_V"] for r in recs], dtype=float)
    vdc_irms = vdc * irms
    tc_mean = np.array([r["tc_mean_K"] for r in recs], dtype=float)
    t_cool = np.array([r["t_coolant_in_K"] for r in recs], dtype=float)
    dT = tc_mean - t_cool
    dt = np.diff(t_s)

    n = len(recs)
    i_tr = int(0.50 * n)
    i_cal = int(0.70 * n)

    def eval_candidate(name: str, n_params: int, pred_delta: np.ndarray, note: str) -> dict[str, Any]:
        pred_tc = t_cool + pred_delta
        m_tr = _regression_metrics(tc_mean[:i_tr], pred_tc[:i_tr])
        m_cal = _regression_metrics(tc_mean[i_tr:i_cal], pred_tc[i_tr:i_cal])
        m_te = _regression_metrics(tc_mean[i_cal:], pred_tc[i_cal:])
        res_te = tc_mean[i_cal:] - pred_tc[i_cal:]
        lag1 = float(np.corrcoef(res_te[:-1], res_te[1:])[0, 1]) if len(res_te) > 2 else 0.0
        cal_abs = np.abs(tc_mean[i_tr:i_cal] - pred_tc[i_tr:i_cal])
        q90 = float(np.quantile(cal_abs, min(1.0, math.ceil((len(cal_abs) + 1) * 0.90) / max(1, len(cal_abs)))))
        hits = int(np.sum(np.abs(res_te) <= q90))
        cov = float(hits / max(1, len(res_te)))
        # BIC on calibration+test held-out residual MSE
        n_ho = len(res_te)
        bic = float(n_ho * math.log(max(float(np.mean(res_te ** 2)), 1e-12)) + n_params * math.log(max(n_ho, 2)))
        return {
            "model_id": name,
            "n_params": n_params,
            "physical_note": note,
            "train": m_tr,
            "calibration": m_cal,
            "heldout_test": {
                **m_te,
                "steady_tail_bias_K": float(np.mean(pred_tc[-40:] - tc_mean[-40:])),
                "lag1_autocorr": lag1,
                "conformal_90_halfwidth_K": q90,
                "conformal_90_coverage": cov,
                "wilson_ci_95": wilson_confidence_interval(hits, max(1, len(res_te))),
                "heldout_bic": bic,
            },
        }

    # M1: Baseline 1RC Joule only
    r1 = minimize(
        lambda x: 1e9 if x[0] < 1.0 or x[0] > 1000.0 or x[1] < 0 else float(np.mean((_rollout_m1_1rc(irms_sq[:i_tr], dt[:i_tr-1], dT[0], x[0], x[1], x[2]) - dT[:i_tr]) ** 2)),
        x0=np.array([6.2, 8.5e-6, 6.1]),
        method="Nelder-Mead",
        options={"maxiter": 600},
    )
    p1 = _rollout_m1_1rc(irms_sq, dt, dT[0], *r1.x)

    # M2: 1RC Conduction (I^2) + Switching Loss (Vdc * Irms)
    r2 = minimize(
        lambda x: 1e9 if x[0] < 1.0 or x[0] > 1000.0 or x[1] < 0 or x[2] < 0 else float(np.mean((_rollout_m2_1rc_switching(irms_sq[:i_tr], vdc_irms[:i_tr], dt[:i_tr-1], dT[0], x[0], x[1], x[2], x[3]) - dT[:i_tr]) ** 2)),
        x0=np.array([15.0, 2e-6, 5e-6, 3.0]),
        method="Nelder-Mead",
        options={"maxiter": 800},
    )
    p2 = _rollout_m2_1rc_switching(irms_sq, vdc_irms, dt, dT[0], *r2.x)

    # M3: Two-node Foster network (fast DBC/die branch + slow heatsink/coolant branch)
    r3 = minimize(
        lambda x: 1e9 if x[0] < 1.0 or x[1] <= x[0] + 1.0 or x[2] < 0 or x[3] < 0 or x[4] < 0 else float(np.mean((_rollout_m3_two_node_foster(irms_sq[:i_tr], vdc_irms[:i_tr], dt[:i_tr-1], dT[0], *x)[0] - dT[:i_tr]) ** 2)),
        x0=np.array([5.0, 140.0, 1e-6, 5e-6, 4e-6, 2.5]),
        method="Nelder-Mead",
        options={"maxiter": 1000},
    )
    p3, _ = _rollout_m3_two_node_foster(irms_sq, vdc_irms, dt, dT[0], *r3.x)

    models = [
        eval_candidate("M1_Lumped_1RC_Joule", 3, p1, "Single RC driven only by I_rms^2"),
        eval_candidate("M2_Lumped_1RC_Joule_Switching", 4, p2, "Single RC driven by conduction I_rms^2 + switching proxy Vdc*I_rms"),
        eval_candidate("M3_TwoNode_Foster_PackageNetwork", 6, p3, "Two-time-constant DBC/package + water-heatsink Foster RC network"),
    ]
    best = min(models, key=lambda m: m["heldout_test"]["heldout_bic"])

    return {
        "dataset_id": "zenodo_20395811",
        "models": models,
        "selected_by_heldout_bic": best["model_id"],
        "selected_params": {
            "M1": {"tau_s": float(r1.x[0]), "alpha_c": float(r1.x[1]), "q_bias": float(r1.x[2])},
            "M2": {"tau_s": float(r2.x[0]), "alpha_c": float(r2.x[1]), "alpha_sw": float(r2.x[2]), "q_bias": float(r2.x[3])},
            "M3": {"tau_fast_s": float(r3.x[0]), "tau_slow_s": float(r3.x[1]), "k_fast": float(r3.x[2]), "k_slow": float(r3.x[3]), "k_sw": float(r3.x[4]), "q_bias": float(r3.x[5])},
        },
        "package_vs_die_warning": (
            "Measured channels are module thermocouples (26.4-50.5C). Even with multi-node Foster dynamics, "
            "direct internal 2D semiconductor junction temperature Tj cannot be validated without die IR/TSEP calibration."
        ),
    }
