"""Module 2.1 / Phase 6: Sensitivity, FIM, structural ODE rank, true nonlinear profile likelihoods, and gating."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import numpy as np
from scipy.optimize import least_squares
import sympy as sp
import torch

from .simulator import SiCMOSFETSimulator


@dataclass
class IdentifiabilityReport:
    """Per-coefficient and overall identifiability diagnosis."""

    fim: np.ndarray
    eigenvalues: np.ndarray
    condition_number: float
    cramer_rao_se: dict[str, float]
    cramer_rao_rel_se: dict[str, float]
    fisher_quadratic_intervals: dict[str, tuple[float, float]]
    profile_intervals: dict[str, tuple[float, float]]
    profile_rel_widths: dict[str, float]
    profile_curves: dict[str, dict[str, list[float]]] = field(default_factory=dict)
    profile_flat_flags: dict[str, bool] = field(default_factory=dict)
    term_status: dict[str, str] = field(default_factory=dict)
    overall_status: str = "Non-identifiable"
    message: str = ""
    sensitivity_matrix: np.ndarray | None = None


def structural_lumped_check() -> dict[str, Any]:
    """Symbolic Jacobian rank check on a lumped 0D electro-thermo-mechanical reduction."""
    v, th0, k_m, c_th, c_m = sp.symbols("v th0 k_m c_th c_m", positive=True)
    a1, a2, a3 = sp.symbols("a1 a2 a3")
    th_p = th0 + c_th * v ** 2
    s_p = c_m * th_p
    mu_passive = 1 + a1 * th_p + a2 * s_p + a3 * th_p * s_p
    obs_passive = [mu_passive.subs(v, val) for val in (4, 8, 12)]
    jac_passive = sp.Matrix(obs_passive).jacobian([a1, a2, a3])

    u_c = sp.Symbol("u_c")
    s_act = c_m * th_p + k_m * u_c
    mu_act = 1 + a1 * th_p + a2 * s_act + a3 * th_p * s_act
    obs_active = [
        mu_act.subs({v: 4, u_c: 0}),
        mu_act.subs({v: 12, u_c: 0}),
        mu_act.subs({v: 4, u_c: 1}),
        mu_act.subs({v: 12, u_c: 1}),
    ]
    jac_active = sp.Matrix(obs_active).jacobian([a1, a2, a3])

    return {
        "passive_rank": int(jac_passive.rank()),
        "active_rank": int(jac_active.rank()),
        "num_params": 3,
        "passive_symmetry": "a1 -> a1 + c_m*delta, a2 -> a2 - delta (collinear when s = c_m*theta)",
    }


def _forward_obs_vector(
    sim: SiCMOSFETSimulator,
    obs: dict[str, Any],
    idx: np.ndarray,
    p: torch.Tensor,
) -> torch.Tensor:
    conds = obs["conditions"]
    sensors = obs["sensors"]
    scales = obs["scales"]
    outs = []
    law = lambda th, sh, em: torch.clamp(1.0 + p[0] * th + p[1] * sh + p[2] * th * sh, min=0.05)
    for k in idx:
        c = conds[int(k)]
        out = sim.simulate(
            vds_V=c.vds_V,
            vgs_V=c.vgs_V,
            tamb_K=c.tamb_K,
            coupling_fn=law,
            sensor_coords=sensors,
            side_mode=c.side_mode,
            top_traction_MPa=c.top_traction_MPa,
        )
        outs.append((out.current_id / scales["id"]).reshape(-1))
        outs.append((out.temp_sensors / scales["ts"]).reshape(-1))
        if obs["obs_disp"] is not None:
            outs.append((out.surface_disp_y / scales["disp"]).reshape(-1))
    return torch.cat(outs)


def _target_obs_vector(obs: dict[str, Any], idx: np.ndarray) -> np.ndarray:
    scales = obs["scales"]
    outs = []
    for k in idx:
        outs.append((obs["obs_id"][int(k)] / scales["id"]).reshape(-1))
        outs.append((obs["obs_ts"][int(k)] / scales["ts"]).reshape(-1))
        if obs["obs_disp"] is not None:
            outs.append((obs["obs_disp"][int(k)] / scales["disp"]).reshape(-1))
    return np.concatenate(outs)


def compute_autograd_sensitivity(
    cfg: dict[str, Any],
    obs: dict[str, Any],
    idx: np.ndarray,
    params: tuple[float, float, float],
) -> tuple[np.ndarray, np.ndarray]:
    """Compute sensitivity matrix S_ij = dy_i / da_j via forward-mode PyTorch JVP."""
    sim = SiCMOSFETSimulator(cfg)
    noise = max(float(obs["noise_level"]), 1e-4)
    p_vec = torch.tensor(list(params), dtype=sim.dtype, requires_grad=True)

    cols = []
    for j in range(len(params)):
        v = torch.zeros_like(p_vec)
        v[j] = 1.0
        _, jvp_col = torch.autograd.functional.jvp(
            lambda p: _forward_obs_vector(sim, obs, idx, p), p_vec, v
        )
        cols.append(jvp_col.detach().cpu().numpy())
    S = np.column_stack(cols)
    sigma_obs = np.full(S.shape[0], noise, dtype=float)
    return S, sigma_obs


def _fisher_quadratic_bounds(
    fim: np.ndarray,
    params: np.ndarray,
    chi2_thresh: float = 3.841,
) -> dict[str, tuple[float, float]]:
    """Local quadratic Fisher approximation intervals."""
    names = ("a1", "a2", "a3")
    intervals: dict[str, tuple[float, float]] = {}
    cov = np.linalg.pinv(fim, rcond=1e-10)
    for i, name in enumerate(names):
        half = float(np.sqrt(max(chi2_thresh * cov[i, i], 0.0)))
        if fim[i, i] < 1e-8 or cov[i, i] > 1e4:
            intervals[name] = (-np.inf, np.inf)
        else:
            intervals[name] = (float(params[i] - half), float(params[i] + half))
    return intervals


def compute_true_profile_likelihood(
    cfg: dict[str, Any],
    obs: dict[str, Any],
    idx: np.ndarray,
    p_center: tuple[float, float, float],
    cr_se: dict[str, float],
    n_grid: int = 7,
    chi2_thresh: float = 3.841,
) -> tuple[dict[str, tuple[float, float]], dict[str, dict[str, list[float]]], dict[str, bool]]:
    """Genuine nonlinear profile likelihood: fix each parameter, re-optimize remaining parameters."""
    sim = SiCMOSFETSimulator(cfg)
    y_target = _target_obs_vector(obs, idx)
    noise = max(float(obs["noise_level"]), 1e-3)
    names = ("a1", "a2", "a3")

    def resid(p_arr: np.ndarray) -> np.ndarray:
        with torch.no_grad():
            p_t = torch.tensor(p_arr, dtype=sim.dtype)
            y_pred = _forward_obs_vector(sim, obs, idx, p_t).cpu().numpy()
        return (y_pred - y_target) / noise

    # Refine joint MLE around p_center
    mle_res = least_squares(resid, np.asarray(p_center, dtype=float), max_nfev=12, ftol=1e-5, xtol=1e-5)
    p_mle = mle_res.x
    chi2_min = float(np.sum(mle_res.fun ** 2))

    intervals: dict[str, tuple[float, float]] = {}
    curves: dict[str, dict[str, list[float]]] = {}
    flat_flags: dict[str, bool] = {}

    for i, name in enumerate(names):
        span = float(np.clip(3.2 * max(cr_se[name], 0.05), 0.18, 0.85))
        grid = np.linspace(p_mle[i] - span, p_mle[i] + span, n_grid)
        dchi2_vals: list[float] = []
        other_idx = [j for j in range(3) if j != i]
        p_init = p_mle[other_idx].copy()

        for g_val in grid:
            if abs(g_val - p_mle[i]) < 1e-9:
                dchi2_vals.append(0.0)
                continue

            def sub_resid(p_sub: np.ndarray) -> np.ndarray:
                p_full = np.empty(3, dtype=float)
                p_full[i] = g_val
                p_full[other_idx[0]] = p_sub[0]
                p_full[other_idx[1]] = p_sub[1]
                return resid(p_full)

            sub_res = least_squares(sub_resid, p_init, max_nfev=8, ftol=1e-4, xtol=1e-4)
            p_init = sub_res.x
            dchi2 = max(0.0, float(np.sum(sub_res.fun ** 2)) - chi2_min)
            dchi2_vals.append(dchi2)

        dchi2_arr = np.asarray(dchi2_vals, dtype=float)
        curves[name] = {"grid": grid.tolist(), "delta_chi2": dchi2_arr.tolist()}

        # Check left & right crossing of chi2_thresh
        mid_pos = int(np.argmin(dchi2_arr))
        left_arr = dchi2_arr[: mid_pos + 1]
        right_arr = dchi2_arr[mid_pos:]
        left_flat = bool(len(left_arr) == 0 or np.max(left_arr) < chi2_thresh)
        right_flat = bool(len(right_arr) == 0 or np.max(right_arr) < chi2_thresh)
        flat_flags[name] = left_flat or right_flat

        lo = -np.inf if left_flat else float(np.interp(chi2_thresh, left_arr[::-1], grid[: mid_pos + 1][::-1]))
        hi = np.inf if right_flat else float(np.interp(chi2_thresh, right_arr, grid[mid_pos:]))
        intervals[name] = (lo, hi)

    return intervals, curves, flat_flags


def analyze_identifiability(
    cfg: dict[str, Any],
    obs: dict[str, Any],
    idx: np.ndarray | None = None,
    params: tuple[float, float, float] = (-0.45, 0.35, -0.12),
    rel_se_identifiable: float = 0.20,
    rel_se_partial: float = 0.60,
    cond_limit: float = 1e4,
    compute_true_profiles: bool = False,
) -> IdentifiabilityReport:
    """Classify each term and overall system as Identifiable, Partially identifiable, or Non-identifiable."""
    if idx is None:
        idx = obs["train_idx"]

    S, sigma_obs = compute_autograd_sensitivity(cfg, obs, idx, params)
    W = 1.0 / (sigma_obs ** 2)
    F = (S.T * W) @ S
    evals = np.linalg.eigvalsh(F)
    evals_pos = np.maximum(evals, 1e-15)
    cond_num = float(evals_pos[-1] / evals_pos[0])

    cov = np.linalg.pinv(F, rcond=1e-10)
    names = ("a1", "a2", "a3")
    cr_se: dict[str, float] = {}
    cr_rel: dict[str, float] = {}
    for i, name in enumerate(names):
        se = float(np.sqrt(max(cov[i, i], 0.0)))
        cr_se[name] = se
        cr_rel[name] = se / max(abs(params[i]), 1e-3)

    fisher_bounds = _fisher_quadratic_bounds(F, np.asarray(params, dtype=float))
    if compute_true_profiles:
        prof_bounds, prof_curves, prof_flat = compute_true_profile_likelihood(
            cfg, obs, idx, params, cr_se
        )
    else:
        prof_bounds = fisher_bounds
        prof_curves = {}
        prof_flat = {k: not (np.isfinite(v[0]) and np.isfinite(v[1])) for k, v in fisher_bounds.items()}

    prof_rel_w: dict[str, float] = {}
    term_status: dict[str, str] = {}
    for i, name in enumerate(names):
        lo, hi = prof_bounds[name]
        w = float(hi - lo) if np.isfinite(lo) and np.isfinite(hi) else float("inf")
        prof_rel_w[name] = w / max(abs(params[i]), 1e-3) if np.isfinite(w) else float("inf")
        if cr_rel[name] <= rel_se_identifiable and np.isfinite(w) and not prof_flat[name]:
            term_status[name] = "Identifiable"
        elif cr_rel[name] <= rel_se_partial and (np.isfinite(w) or cr_rel[name] <= rel_se_partial):
            term_status[name] = "Partially identifiable"
        else:
            term_status[name] = "Non-identifiable"

    if cond_num > cond_limit or evals[0] < 1e-6 or all(v == "Non-identifiable" for v in term_status.values()):
        overall = "Non-identifiable"
        msg = "insufficient information: FIM ill-conditioned or flat profile; do not select a unique equation."
    elif all(v == "Identifiable" for v in term_status.values()):
        overall = "Identifiable"
        msg = "All coupling terms are distinguishable within specified Cramér-Rao and profile thresholds."
    else:
        overall = "Partially identifiable"
        msg = "insufficient information for full law: only a subset of coupling terms is identifiable."

    return IdentifiabilityReport(
        fim=F,
        eigenvalues=evals,
        condition_number=cond_num,
        cramer_rao_se=cr_se,
        cramer_rao_rel_se=cr_rel,
        fisher_quadratic_intervals=fisher_bounds,
        profile_intervals=prof_bounds,
        profile_rel_widths=prof_rel_w,
        profile_curves=prof_curves,
        profile_flat_flags=prof_flat,
        term_status=term_status,
        overall_status=overall,
        message=msg,
        sensitivity_matrix=S,
    )
