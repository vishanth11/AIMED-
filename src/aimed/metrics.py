"""Module 1.5: Core symbolic and predictive metrics + 'good fit, wrong equation' diagnostics."""

from __future__ import annotations

from typing import Any
import numpy as np
import sympy as sp
import torch

from .discovery import DiscoveryResult
from .simulator import SiCMOSFETSimulator


def extract_active_terms(expr: sp.Expr, tol: float = 0.02) -> set[str]:
    """Decompose a polynomial SymPy expression in (theta, sigma) into active basis term names."""
    theta_s, sigma_s = sp.symbols("theta sigma")
    poly = sp.Poly(sp.expand(expr), theta_s, sigma_s)
    active: set[str] = set()
    for monom, coeff in poly.terms():
        if abs(float(coeff)) < tol:
            continue
        p_th, p_sh = monom
        if p_th == 0 and p_sh == 0:
            active.add("1")
        elif p_th == 1 and p_sh == 0:
            active.add("theta")
        elif p_th == 0 and p_sh == 1:
            active.add("sigma")
        elif p_th == 1 and p_sh == 1:
            active.add("theta*sigma")
        else:
            active.add(f"theta**{p_th}*sigma**{p_sh}")
    return active


def term_precision_recall(discovered: sp.Expr, truth: sp.Expr, tol: float = 0.02) -> dict[str, float]:
    """Compute precision and recall of symbolic support against the planted truth."""
    d_terms = extract_active_terms(discovered, tol=tol)
    t_terms = extract_active_terms(truth, tol=tol)
    tp = len(d_terms & t_terms)
    precision = tp / len(d_terms) if d_terms else 0.0
    recall = tp / len(t_terms) if t_terms else 0.0
    return {"precision": float(precision), "recall": float(recall), "discovered_terms": sorted(d_terms)}


def coefficient_relative_errors(
    discovered_coeffs: dict[str, float],
    true_coeffs: dict[str, float],
) -> dict[str, float]:
    """Compute relative error for each named linear-interaction coefficient."""
    mapping = {"theta": "a1", "sigma": "a2", "theta*sigma": "a3"}
    errs: dict[str, float] = {}
    for sym_key, p_key in mapping.items():
        if sym_key in true_coeffs and abs(true_coeffs[sym_key]) > 1e-12:
            t_val = true_coeffs[sym_key]
            d_val = discovered_coeffs.get(p_key, 0.0)
            errs[p_key] = abs(d_val - t_val) / abs(t_val)
    return errs


def evaluate_regime_nrmse(
    cfg: dict[str, Any],
    dataset: dict[str, Any],
    res: DiscoveryResult,
    split: str = "test_idx",
) -> float:
    """Evaluate normalized RMS error on train, val, or unseen-regime test conditions."""
    obs = dataset["observables"]
    ev = dataset["evaluation_only"]
    sim = SiCMOSFETSimulator(cfg)
    idx = obs[split]
    conds = obs["conditions"]
    scales = obs["scales"]

    sq_errs = []
    with torch.no_grad():
        for k in idx:
            c = conds[int(k)]
            out = sim.simulate(
                vds_V=c.vds_V,
                vgs_V=c.vgs_V,
                tamb_K=c.tamb_K,
                coupling_fn=lambda th, sh, em: res.model(th, sh, em, use_nn=True),
                sensor_coords=obs["sensors"],
                side_mode=c.side_mode,
                top_traction_MPa=c.top_traction_MPa,
            )
            e_id = (out.current_id.cpu().numpy() - ev["clean_id"][int(k)]) / scales["id"]
            sq_errs.append(np.mean(e_id ** 2))
    return float(np.sqrt(np.mean(sq_errs)))


def detect_good_fit_wrong_equation(
    train_nrmse: float,
    unseen_nrmse: float,
    prec_rec: dict[str, float],
    fit_threshold: float = 0.03,
) -> dict[str, Any]:
    """Flag the failure mode where training fit is accurate but the symbolic equation is wrong."""
    wrong_eq = (prec_rec["precision"] < 1.0) or (prec_rec["recall"] < 1.0)
    good_fit = train_nrmse < fit_threshold
    return {
        "good_fit_wrong_equation": bool(good_fit and wrong_eq),
        "train_nrmse": float(train_nrmse),
        "unseen_nrmse": float(unseen_nrmse),
        "precision": prec_rec["precision"],
        "recall": prec_rec["recall"],
    }
