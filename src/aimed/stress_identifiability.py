"""Phase 5D-5F (Work Packages E, F, H, I, J): Stress coupling identifiability, EIV UQ discovery, mechanical OED & validation."""

from __future__ import annotations

import math
from typing import Any
import numpy as np
import sympy as sp

from .mechanical_reconstruction import reconstruct_stress_field


CANDIDATE_FEATURE_LIBRARY: list[dict[str, Any]] = [
    {"name": "1", "units": "dimensionless", "domain": "all", "justification": "Baseline normalized mobility at T0, s=0", "penalty": 0.0},
    {"name": "theta", "units": "dimensionless ((T-T0)/T0)", "domain": "[25C, 175C]", "justification": "Acoustic/polar-optical phonon scattering in 4H-SiC", "penalty": 0.01},
    {"name": "theta^2", "units": "dimensionless", "domain": "[25C, 175C]", "justification": "Nonlinear phonon exponent Taylor term", "penalty": 0.02},
    {"name": "s", "units": "dimensionless (sigma_h/sigma0)", "domain": "[-1, 1]", "justification": "4H-SiC piezoresistive valley-splitting mobility modulation (DOI: 10.1063/5.0006830)", "penalty": 0.015},
    {"name": "theta*s", "units": "dimensionless", "domain": "4H-SiC T-stress", "justification": "Temperature-dependent piezoresistance coupling pi(T) (DOI: 10.1109/JEDS.2022.3150915)", "penalty": 0.03},
    {"name": "s^2", "units": "dimensionless", "domain": "high stress", "justification": "Nonlinear higher-order piezoresistance", "penalty": 0.04},
]


def _profile_bounds_linear(X: np.ndarray, y: np.ndarray, sig_eff: np.ndarray, j_col: int, est: np.ndarray, chi2_best: float) -> tuple[float, float] | None:
    """Compute exact weighted-least-squares profile likelihood 95% confidence bounds (delta chi2 = 3.84)."""
    n, p = X.shape
    w = 1.0 / np.maximum(sig_eff ** 2, 1e-10)
    W = np.diag(w)
    F = X.T @ W @ X
    try:
        cov = np.linalg.inv(F)
    except np.linalg.LinAlgError:
        return None
    se = math.sqrt(max(float(cov[j_col, j_col]), 0.0))
    span = max(3.5 * se, 0.25)
    grid = np.linspace(float(est[j_col]) - span, float(est[j_col]) + span, 41)
    other = [k for k in range(p) if k != j_col]
    inside = []
    for g in grid:
        y_rem = y - g * X[:, j_col]
        if other:
            Xo = X[:, other]
            b_o = np.linalg.lstsq((Xo.T * w) @ Xo + 1e-12 * np.eye(len(other)), (Xo.T * w) @ y_rem, rcond=None)[0]
            res = y_rem - Xo @ b_o
        else:
            res = y_rem
        chi2 = float(np.sum((res ** 2) * w))
        if chi2 - chi2_best <= 3.841:
            inside.append(float(g))
    if not inside:
        return (float(est[j_col] - 1.96 * se), float(est[j_col] + 1.96 * se))
    return (min(inside), max(inside))


def analyze_stress_coupling_identifiability(
    theta: np.ndarray,
    s_recon: np.ndarray,
    y_norm: np.ndarray,
    y_std: np.ndarray | float = 0.015,
    s_std: np.ndarray | float = 0.0,
) -> dict[str, Any]:
    """Evaluate competing hypotheses H0/H1/H2/H_contact, FIM, profile likelihood, and confounding."""
    th = np.asarray(theta, dtype=float)
    s = np.asarray(s_recon, dtype=float)
    y = np.asarray(y_norm, dtype=float)
    sy = np.full_like(y, float(y_std)) if np.isscalar(y_std) else np.asarray(y_std, dtype=float)
    ss = np.full_like(s, float(s_std)) if np.isscalar(s_std) else np.asarray(s_std, dtype=float)

    n = len(th)
    has_stress_exc = float(np.std(s)) > 1e-4 and float(np.max(np.abs(s))) > 1e-4
    has_temp_exc = float(np.std(th)) > 1e-4
    corr_ts = float(np.corrcoef(th, s)[0, 1]) if (has_stress_exc and has_temp_exc) else 0.0

    # First estimate naive slope on H2 [1, theta, s, theta*s] for EIV noise propagation
    X_h2 = np.column_stack([np.ones(n), th, s, th * s])
    if not has_stress_exc:
        # Stress signal identically unexcited -> H1/H2 columns singular; report cleanly!
        X_h0 = np.column_stack([np.ones(n), th])
        c_h0 = np.linalg.lstsq(X_h0, y, rcond=None)[0]
        rmse_h0 = float(np.sqrt(np.mean((y - X_h0 @ c_h0) ** 2)))
        return {
            "status": "INSUFFICIENT_INFORMATION",
            "verdict_code": "STRESS_COUPLING_NOT_IDENTIFIABLE_FROM_AVAILABLE_DATA",
            "stress_identifiable": False,
            "interaction_identifiable": False,
            "reason": "Zero independent mechanical stress excitation (std(s) <= 1e-4); Fisher columns for a2*s and a3*theta*s are zero.",
            "corr_theta_stress": None,
            "hypotheses": {
                "H0_temp_only": {"rmse": rmse_h0, "coeffs": {"a0": float(c_h0[0]), "a1": float(c_h0[1])}},
            },
            "fim": {"rank": int(np.linalg.matrix_rank(X_h0.T @ X_h0)), "condition_number": None, "eigenvalues": []},
            "profile_ci_95": {"a1": None, "a2": None, "a3": None},
        }

    # Initial OLS slope on s for EIV variance propagation: sig_eff^2 = sy^2 + (a2 + a3*theta)^2 * ss^2
    c_init = np.linalg.lstsq(X_h2, y, rcond=None)[0]
    js_est = c_init[2] + c_init[3] * th
    sig_eff = np.sqrt(sy ** 2 + (js_est ** 2) * (ss ** 2) + 1e-10)
    w = 1.0 / (sig_eff ** 2)
    W = np.diag(w)

    # Evaluate competing models
    def fit_model(name: str, cols: list[str], Xm: np.ndarray) -> dict[str, Any]:
        F_m = Xm.T @ W @ Xm
        rhs_m = Xm.T @ W @ y
        c_m = np.linalg.lstsq(F_m, rhs_m, rcond=None)[0]
        pred_m = Xm @ c_m
        res_m = y - pred_m
        rmse_m = float(np.sqrt(np.mean(res_m ** 2)))
        chi2_m = float(np.sum((res_m ** 2) * w))
        bic_m = float(n * math.log(max(rmse_m ** 2, 1e-12)) + Xm.shape[1] * math.log(max(n, 2)))
        return {
            "name": name,
            "terms": cols,
            "coeffs": {cols[i]: float(c_m[i]) for i in range(len(cols))},
            "rmse": rmse_m,
            "chi2": chi2_m,
            "bic": bic_m,
            "_raw_c": c_m,
        }

    h0 = fit_model("H0_temp_only", ["1", "theta"], np.column_stack([np.ones(n), th]))
    h0b = fit_model("H0b_temp_quad", ["1", "theta", "theta^2"], np.column_stack([np.ones(n), th, th ** 2]))
    h1s = fit_model("H1_stress_only", ["1", "s"], np.column_stack([np.ones(n), s]))
    h1 = fit_model("H1b_additive", ["1", "theta", "s"], np.column_stack([np.ones(n), th, s]))
    h2 = fit_model("H2_interaction", ["1", "theta", "s", "theta*s"], X_h2)
    # Contact nuisance proxy model (assumes inverse contact shift proportional to |s| instead of linear s)
    h_contact = fit_model("H_contact_nuisance", ["1", "theta", "|s|"], np.column_stack([np.ones(n), th, np.abs(s)]))

    F_full = X_h2.T @ W @ X_h2
    eigs = np.linalg.eigvalsh(F_full)
    rank = int(np.linalg.matrix_rank(F_full))
    cond = float(eigs[-1] / max(eigs[0], 1e-12))
    cov_full = np.linalg.pinv(F_full)
    c_h2 = h2["_raw_c"]
    se_full = {
        k: float(math.sqrt(max(cov_full[idx, idx], 0.0)))
        for idx, k in enumerate(("a0", "a1", "a2", "a3"))
    }
    rel_se = {
        k: float(se_full[k] / max(abs(float(c_h2[idx])), 1e-6))
        for idx, k in enumerate(("a1", "a2", "a3"), start=1)
    }

    prof = {
        "a1": _profile_bounds_linear(X_h2, y, sig_eff, 1, c_h2, h2["chi2"]),
        "a2": _profile_bounds_linear(X_h2, y, sig_eff, 2, c_h2, h2["chi2"]),
        "a3": _profile_bounds_linear(X_h2, y, sig_eff, 3, c_h2, h2["chi2"]),
    }

    # Identifiability decision logic (strictly practical + structural!)
    stress_ident = rank == 4 and rel_se["a2"] < 0.35 and abs(corr_ts) < 0.90
    inter_ident = rank == 4 and rel_se["a3"] < 0.50 and cond < 5e3 and abs(corr_ts) < 0.90
    if rank < 4 or cond > 1e5 or (not stress_ident and rel_se["a1"] > 0.5):
        status = "NON_IDENTIFIABLE"
    elif stress_ident and inter_ident:
        status = "IDENTIFIABLE"
    elif stress_ident or rel_se["a1"] < 0.35:
        status = "PARTIALLY_IDENTIFIABLE"
    else:
        status = "NON_IDENTIFIABLE"

    hyps_clean = {k: {kk: vv for kk, vv in v.items() if kk != "_raw_c"} for k, v in (
        ("H0_temp_only", h0), ("H0b_temp_quad", h0b), ("H1_stress_only", h1s),
        ("H1b_additive", h1), ("H2_interaction", h2), ("H_contact_nuisance", h_contact),
    )}
    best_bic_model = min(hyps_clean.values(), key=lambda m: m["bic"])["name"]

    return {
        "status": status,
        "verdict_code": "IDENTIFIED" if status == "IDENTIFIABLE" else "STRESS_COUPLING_NOT_IDENTIFIABLE_FROM_AVAILABLE_DATA",
        "stress_identifiable": bool(stress_ident),
        "interaction_identifiable": bool(inter_ident),
        "corr_theta_stress": corr_ts,
        "best_by_bic": best_bic_model,
        "hypotheses": hyps_clean,
        "fim": {
            "rank": rank,
            "condition_number": cond,
            "eigenvalues": [float(v) for v in eigs],
            "cramer_rao_se": se_full,
            "rel_se": rel_se,
        },
        "profile_ci_95": prof,
    }


def discover_stress_coupling_with_uq(
    theta: np.ndarray,
    s_recon: np.ndarray,
    y_norm: np.ndarray,
    experiment_ids: list[str] | None = None,
    y_std: np.ndarray | float = 0.015,
    s_std: np.ndarray | float = 0.02,
    n_mc: int = 30,
    stlsq_thresh: float = 0.08,
    seed: int = 42,
) -> dict[str, Any]:
    """Work Package F & H: Errors-in-Variables sparse symbolic discovery propagating output & reconstructed stress UQ."""
    ident = analyze_stress_coupling_identifiability(theta, s_recon, y_norm, y_std=y_std, s_std=s_std)
    if not ident["stress_identifiable"]:
        return {
            "status": "STRESS_COUPLING_NOT_IDENTIFIABLE_FROM_AVAILABLE_DATA",
            "identifiability": ident,
            "discovered_expression": None,
            "stress_terms_supported": False,
            "term_frequencies": {},
        }

    th = np.asarray(theta, dtype=float)
    s = np.asarray(s_recon, dtype=float)
    y = np.asarray(y_norm, dtype=float)
    sy = np.full_like(y, float(y_std)) if np.isscalar(y_std) else np.asarray(y_std, dtype=float)
    ss = np.full_like(s, float(s_std)) if np.isscalar(s_std) else np.asarray(s_std, dtype=float)
    exps = experiment_ids or [f"exp_{i // 4}" for i in range(len(y))]
    unique_exps = list(dict.fromkeys(exps))
    groups = {eid: np.flatnonzero(np.asarray(exps) == eid) for eid in unique_exps}

    rng = np.random.default_rng(seed)
    term_names = ["1", "theta", "s", "theta*s", "theta^2"]
    term_counts = {k: 0 for k in term_names}
    coeff_samples: dict[str, list[float]] = {k: [] for k in term_names}
    form_counts: dict[str, int] = {}
    ho_nrmses = []

    for r in range(n_mc):
        # Group-bootstrap over experiment_ids (never split time rows arbitrarily!)
        sampled_exps = rng.choice(unique_exps, size=len(unique_exps), replace=True)
        tr_idx = np.concatenate([groups[eid] for eid in sampled_exps])
        ho_idx = np.flatnonzero(~np.isin(exps, sampled_exps))

        y_mc = y + rng.normal(0.0, sy)
        s_mc = s + rng.normal(0.0, ss)
        Phi = np.column_stack([np.ones_like(th), th, s_mc, th * s_mc, th ** 2])
        Phi_tr = Phi[tr_idx]
        y_tr = y_mc[tr_idx]

        # EIV weighted STLSQ
        c = np.linalg.lstsq(Phi_tr, y_tr, rcond=None)[0]
        for _ in range(3):
            act = np.abs(c) >= stlsq_thresh
            act[0] = True
            c_new = np.zeros_like(c)
            if np.any(act):
                c_new[act] = np.linalg.lstsq(Phi_tr[:, act], y_tr, rcond=None)[0]
            c = c_new

        # Check admissibility on the observed domain. Report held-out errors only for omitted groups.
        predicted = Phi @ c
        if float(np.min(predicted)) <= 0.0:
            continue
        if len(ho_idx):
            span = max(float(np.std(y[ho_idx])), 1e-6)
            ho_nrmses.append(float(np.sqrt(np.mean((y[ho_idx] - predicted[ho_idx]) ** 2)) / span))

        active_terms = []
        for idx, name in enumerate(term_names):
            coeff_samples[name].append(float(c[idx]))
            if abs(c[idx]) >= stlsq_thresh:
                term_counts[name] += 1
                active_terms.append(name)
        fkey = " + ".join(active_terms)
        form_counts[fkey] = form_counts.get(fkey, 0) + 1

    # Summarize ensemble coefficients and intervals
    summary_coeffs = {}
    for name in term_names:
        vals = coeff_samples[name] or [0.0]
        summary_coeffs[name] = {
            "mean": float(np.mean(vals)),
            "sd": float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0,
            "ci90": [float(np.quantile(vals, 0.05)), float(np.quantile(vals, 0.95))],
            "inclusion_freq": float(term_counts[name] / max(1, len(coeff_samples["1"]))),
        }

    th_s, s_s = sp.Symbol("theta"), sp.Symbol("s")
    syms = {"1": sp.Integer(1), "theta": th_s, "s": s_s, "theta*s": th_s * s_s, "theta^2": th_s ** 2}
    expr = sum(
        round(summary_coeffs[k]["mean"], 4) * syms[k]
        for k in term_names
        if summary_coeffs[k]["inclusion_freq"] >= 0.5
    )

    return {
        "status": "DISCOVERED_WITH_PROPAGATED_UQ" if form_counts else "NO_ADMISSIBLE_BOOTSTRAP_FIT",
        "identifiability": ident,
        "discovered_expression": str(expr) if form_counts else None,
        "stress_terms_supported": summary_coeffs["s"]["inclusion_freq"] >= 0.5,
        "coefficient_summary": summary_coeffs,
        "term_frequencies": {k: summary_coeffs[k]["inclusion_freq"] for k in term_names},
        "form_counts": form_counts,
        "heldout_group_nrmse_mean": float(np.mean(ho_nrmses)) if ho_nrmses else None,
        "heldout_bootstrap_draws": len(ho_nrmses),
        "physical_admissibility_positivity_ok": bool(form_counts),
    }


def rank_mechanical_oed_experiments(
    theta_obs: np.ndarray,
    s_obs: np.ndarray,
    y_std: float = 0.015,
    s_std: float = 0.025,
    max_safe_stress_MPa: float = 50.0,
    max_safe_temp_K: float = 400.0,
) -> dict[str, Any]:
    """Work Package I: Rank practical Phase 5 mechanical/thermal factorial candidates with safety checks."""
    th = np.asarray(theta_obs, dtype=float)
    s = np.asarray(s_obs, dtype=float)
    n = max(1, len(th))
    sig_eff2 = y_std ** 2 + (0.4 * s_std) ** 2

    if n > 0 and float(np.std(s)) > 1e-5:
        X_cur = np.column_stack([np.ones(n), th, s, th * s])
        F_cur = (X_cur.T @ X_cur) / sig_eff2
    else:
        X_cur = np.column_stack([np.ones(n), th, s, th * s])
        F_cur = (X_cur.T @ X_cur) / sig_eff2

    lam = 1e-3
    inv_cur = np.linalg.pinv(F_cur + lam * np.eye(4))
    logdet_cur = float(np.linalg.slogdet(F_cur + lam * np.eye(4))[1])
    tr_cur = float(np.trace(inv_cur))

    candidates = [
        {
            "candidate_id": "E2_isothermal_4pb_load",
            "label": "E2: Isothermal Four-Point Bending Sweep (dT=0, +/-40 MPa peak)",
            "mechanical_config": "Four-point bending jig, pulsed I-V (100 us), DIC + Kelvin 4-wire",
            "electrical": "Vds=8 V pulsed, Vgs=12 V",
            "thermal_K": 300.0,
            "peak_stress_MPa": 40.0,
            "target_params": ["a2"],
            "theta_val": 0.0,
            "s_val": 0.40,
            "required_sensors": ["Kelvin 4-wire SMU", "DIC optical strain", "Load cell", "Chuck RTD"],
            "reason": "Isolates pure mechanical stress dependence (s != 0 at theta ~ 0) without thermal drift.",
        },
        {
            "candidate_id": "E3_factorial_highT_4pb",
            "label": "E3: Cross-Factorial Elevated Chuck + 4PB (375 K, +40 MPa)",
            "mechanical_config": "Heated chuck + ceramic 4PB pushers, DIC speckle + IR map",
            "electrical": "Vds=8 V pulsed, Vgs=12 V",
            "thermal_K": 375.0,
            "peak_stress_MPa": 40.0,
            "target_params": ["a1", "a2", "a3"],
            "theta_val": (375.0 - 300.0) / 300.0,
            "s_val": 0.40,
            "required_sensors": ["Kelvin SMU", "IR Camera", "High-T DIC speckle", "Load cell"],
            "reason": "Excites both theta > 0 and s > 0 independently to identify interaction coefficient a3*theta*s.",
        },
        {
            "candidate_id": "E1_thermal_chuck_unloaded",
            "label": "E1: Unloaded Controlled Thermal Chuck Sweep (300-375 K, free)",
            "mechanical_config": "Unclamped thermal expansion on low-friction carrier",
            "electrical": "Vds=8 V pulsed, Vgs=12 V",
            "thermal_K": 375.0,
            "peak_stress_MPa": 0.0,
            "target_params": ["a1"],
            "theta_val": 0.25,
            "s_val": 0.0,
            "required_sensors": ["Kelvin SMU", "Chuck RTD", "Surface micro-TC"],
            "reason": "Refines lattice temperature mobility law a1 without mechanical contact nuisance.",
        },
        {
            "candidate_id": "E5_clamped_torque_nuisance",
            "label": "E5: Controlled Clamp Torque Intervention (+25 MPa package clamp)",
            "mechanical_config": "Torque wrench mounting intervention with thermal grease monitor",
            "electrical": "Vds=10 V, Vgs=12 V",
            "thermal_K": 330.0,
            "peak_stress_MPa": 25.0,
            "target_params": ["a2", "h_eff", "Rc"],
            "theta_val": 0.10,
            "s_val": 0.25,
            "required_sensors": ["Torque gauge", "Thermocouples", "Kelvin 4-wire Rc monitor"],
            "reason": "Tests whether apparent shift originates from heatsink contact conductance h_eff vs channel mobility.",
        },
        {
            "candidate_id": "E_unsafe_overstress_check",
            "label": "Rejected Unsafe Candidate (+95 MPa edge bending @ 450 K)",
            "mechanical_config": "Excessive four-point flexural load beyond lab proof margin",
            "electrical": "Vds=15 V DC",
            "thermal_K": 450.0,
            "peak_stress_MPa": 95.0,
            "target_params": ["a3"],
            "theta_val": 0.50,
            "s_val": 0.95,
            "required_sensors": ["N/A"],
            "reason": "Exceeds safe flexural stress / chuck thermal limits; filtered infeasible.",
        },
    ]

    ranked = []
    for c in candidates:
        feasible = (abs(c["peak_stress_MPa"]) <= max_safe_stress_MPa) and (c["thermal_K"] <= max_safe_temp_K)
        x_new = np.array([[1.0, c["theta_val"], c["s_val"], c["theta_val"] * c["s_val"]]])
        F_new = F_cur + (x_new.T @ x_new) / sig_eff2
        inv_new = np.linalg.pinv(F_new + lam * np.eye(4))
        d_gain = float(np.linalg.slogdet(F_new + lam * np.eye(4))[1] - logdet_cur)
        a_red = float(tr_cur - np.trace(inv_new))
        # Discrimination proxy: how strongly E3/E2 distinguishes H2 from H0/H_contact
        disc_score = float(abs(c["s_val"]) * (1.0 + 2.0 * abs(c["theta_val"])))
        ranked.append({
            **{k: v for k, v in c.items() if k not in ("theta_val", "s_val")},
            "feasible": feasible,
            "feasibility_status": "FEASIBLE_PENDING_LAB_REVIEW" if feasible else "INFEASIBLE_EXCEEDS_SAFETY_LIMIT",
            "predicted_d_opt_gain": d_gain if feasible else None,
            "predicted_a_opt_reduction": a_red if feasible else None,
            "predicted_model_discrimination": disc_score if feasible else None,
            "requires_researcher_approval": True,
            "prediction_disclaimer": "Predicted Fisher gain prior to hardware measurement; NOT experimentally achieved.",
        })

    feasible_rows = sorted([r for r in ranked if r["feasible"]], key=lambda r: float(r["predicted_d_opt_gain"] or 0.0), reverse=True)
    infeasible_rows = [r for r in ranked if not r["feasible"]]
    return {
        "requires_researcher_approval": True,
        "recommended_order": feasible_rows + infeasible_rows,
        "top_recommendation": feasible_rows[0] if feasible_rows else None,
    }


def run_controlled_mechanical_synthetic_study(seed: int = 42) -> dict[str, Any]:
    """Bench simulation verification (explicitly tagged synthetic) showing how factorial 4PB breaks confounding.

    Compares Passive Confounded Heating vs Controlled E0-E5 Factorial 4PB + Kamitani stress reconstruction UQ.
    """
    rng = np.random.default_rng(seed)
    # 1. Passive dataset (thermal stress rises linearly with theta -> collinearity!)
    n_p = 18
    th_p = np.linspace(0.0, 0.30, n_p)
    s_p = 0.80 * th_p + rng.normal(0.0, 0.01, size=n_p)
    # Planted reference law inside synthetic verification ONLY (a1=-0.45, a2=+0.35, a3=-0.12)
    y_p = 1.0 - 0.45 * th_p + 0.35 * s_p - 0.12 * th_p * s_p + rng.normal(0.0, 0.012, size=n_p)
    passive_ident = analyze_stress_coupling_identifiability(th_p, s_p, y_p, y_std=0.012, s_std=0.025)

    # 2. Factorial E0-E3 experiment with Kamitani 4H-SiC inverse stress reconstruction from simulated DIC surface strain
    theta_levels = [0.0, 0.12, 0.25]
    bend_levels = [-40.0, 0.0, 40.0]
    th_list, s_list, s_std_list, y_list, exp_ids = [], [], [], [], []
    sigma0_MPa = 100.0
    for ti, th_v in enumerate(theta_levels):
        for bi, b_v in enumerate(bend_levels):
            # Reconstruct internal channel hydrostatic stress via anisotropic 4H-SiC inverse solver
            rec = reconstruct_stress_field(
                nx=7, ny=7, delta_T_K=th_v * 300.0, applied_bending_MPa=b_v,
                orientation="c_axis_4deg_offcut", mode="plane_strain", n_mc=15, seed=seed + ti * 10 + bi,
            )
            s_recon_nd = rec["channel_hydrostatic_stress_MPa"] / sigma0_MPa
            s_unc_nd = rec["channel_sigma_h_std_MPa"] / sigma0_MPa
            for rep_i in range(2):
                th_list.append(th_v)
                s_list.append(s_recon_nd)
                s_std_list.append(s_unc_nd)
                y_clean = 1.0 - 0.45 * th_v + 0.35 * s_recon_nd - 0.12 * th_v * s_recon_nd
                y_list.append(float(y_clean + rng.normal(0.0, 0.008)))
                exp_ids.append(f"E_T{ti}_B{bi}_r{rep_i}")

    factorial_disc = discover_stress_coupling_with_uq(
        np.array(th_list),
        np.array(s_list),
        np.array(y_list),
        experiment_ids=exp_ids,
        y_std=0.008,
        s_std=np.array(s_std_list),
        n_mc=25,
        seed=seed,
    )
    return {
        "is_synthetic_verification_only": True,
        "passive_confounded_benchmark": passive_ident,
        "factorial_e0_e3_reconstruction_discovery": factorial_disc,
    }
