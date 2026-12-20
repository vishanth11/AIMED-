"""Module 3.1 / Phase 3 Work Package D: Active OED (D/A/E-optimality, model discrimination,
safe 4H-SiC candidate limits, predicted vs observed gain, and policy comparison).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import numpy as np
import torch

from .data import OperatingCondition
from .identifiability import compute_autograd_sensitivity
from .simulator import SiCMOSFETSimulator


SAFE_SIC_OPERATING_LIMITS = {
    "vds_V": (0.0, 20.0),
    "vgs_V": (4.0, 18.0),
    "tamb_K": (250.0, 420.0),
    "top_traction_MPa": (0.0, 60.0),
}


@dataclass(frozen=True)
class CandidateExperiment:
    """Candidate physical experiment or sensor addition within documented operating limits."""

    label: str
    kind: str  # "change_voltage", "change_ambient", "change_mechanical", "add_sensor", "add_displacement"
    condition: OperatingCondition
    sensor_coord: tuple[int, int] | None = None


def validate_candidate_limits(cond: OperatingCondition) -> None:
    """Ensure candidate experiments stay strictly within safe 4H-SiC benchmark operating bounds."""
    for name, val in (
        ("vds_V", cond.vds_V),
        ("vgs_V", cond.vgs_V),
        ("tamb_K", cond.tamb_K),
        ("top_traction_MPa", cond.top_traction_MPa),
    ):
        lo, hi = SAFE_SIC_OPERATING_LIMITS[name]
        if not (lo <= val <= hi):
            raise ValueError(f"Candidate {name}={val} exceeds safe documented limit [{lo}, {hi}].")


def build_candidate_pool(
    cfg: dict[str, Any],
    vgs_V: float = 12.0,
) -> list[CandidateExperiment]:
    """Construct configurable candidate pool spanning electrical (Vds/Vgs), thermal, mechanical, and sensor actions."""
    nx, ny = int(cfg["solver"]["nx"]), int(cfg["solver"]["ny"])
    cands = [
        CandidateExperiment(
            label="Change voltage (14V, Tamb=300K, free)",
            kind="change_voltage",
            condition=OperatingCondition(vds_V=14.0, vgs_V=vgs_V, tamb_K=300.0, side_mode="free", top_traction_MPa=0.0),
        ),
        CandidateExperiment(
            label="Change ambient T (8V, Tamb=370K, free)",
            kind="change_ambient",
            condition=OperatingCondition(vds_V=8.0, vgs_V=vgs_V, tamb_K=370.0, side_mode="free", top_traction_MPa=0.0),
        ),
        CandidateExperiment(
            label="Change mechanical constraint (10V, Tamb=300K, clamped+50MPa)",
            kind="change_mechanical",
            condition=OperatingCondition(vds_V=10.0, vgs_V=vgs_V, tamb_K=300.0, side_mode="clamped", top_traction_MPa=50.0),
        ),
        CandidateExperiment(
            label="Add temperature sensor at max disagreement node",
            kind="add_sensor",
            condition=OperatingCondition(vds_V=12.0, vgs_V=vgs_V, tamb_K=320.0, side_mode="free", top_traction_MPa=0.0),
            sensor_coord=(ny // 2, nx // 3),
        ),
        CandidateExperiment(
            label="Add displacement + stress-coupled sweep (12V, clamped+35MPa)",
            kind="add_displacement",
            condition=OperatingCondition(vds_V=12.0, vgs_V=vgs_V, tamb_K=330.0, side_mode="clamped", top_traction_MPa=35.0),
        ),
    ]
    for c in cands:
        validate_candidate_limits(c.condition)
    return cands


def find_disagreement_sensor(cfg: dict[str, Any], cond: OperatingCondition) -> tuple[int, int]:
    """Locate the 2D grid node where temp-mobility and stress-mobility models disagree most."""
    sim = SiCMOSFETSimulator(cfg)
    with torch.no_grad():
        out_t = sim.simulate(
            vds_V=cond.vds_V,
            vgs_V=cond.vgs_V,
            tamb_K=cond.tamb_K,
            coupling_fn=lambda th, sh, em: torch.clamp(1.0 - 0.45 * th, min=0.05),
            side_mode=cond.side_mode,
            top_traction_MPa=cond.top_traction_MPa,
        )
        out_s = sim.simulate(
            vds_V=cond.vds_V,
            vgs_V=cond.vgs_V,
            tamb_K=cond.tamb_K,
            coupling_fn=lambda th, sh, em: torch.clamp(1.0 + 0.35 * sh, min=0.05),
            side_mode=cond.side_mode,
            top_traction_MPa=cond.top_traction_MPa,
        )
        diff = torch.abs(out_t.theta[-1] - out_s.theta[-1]).cpu().numpy()
    j, i = np.unravel_index(int(np.argmax(diff)), diff.shape)
    return int(j), int(i)


def _fim_metrics(F: np.ndarray, params: tuple[float, float, float], lam: float) -> dict[str, Any]:
    F_reg = F + lam * np.eye(F.shape[0])
    cov = np.linalg.pinv(F_reg, rcond=1e-12)
    eigs = np.linalg.eigvalsh(F_reg)
    rel_se = {
        k: float(math.sqrt(max(cov[idx, idx], 0.0)) / max(abs(params[idx]), 1e-8))
        for idx, k in enumerate(("a1", "a2", "a3"))
    }
    return {
        "logdet": float(np.linalg.slogdet(F_reg)[1]),
        "a_opt_trace": float(np.trace(cov)),
        "e_opt_min_eig": float(np.min(eigs)),
        "max_rel_se": float(max(rel_se.values())),
        "rel_se": rel_se,
    }


import math  # noqa: E402


def rank_candidate_experiments(
    cfg: dict[str, Any],
    obs: dict[str, Any],
    current_idx: np.ndarray,
    candidates: list[CandidateExperiment],
    params: tuple[float, float, float] = (-0.45, 0.35, -0.12),
    lam: float = 1e-4,
    disc_weight: float = 0.25,
    objective: str = "combined",
) -> list[dict[str, Any]]:
    """Rank candidates via D-optimality, A-optimality, E-optimality, and model discrimination.

    Clearly labels predicted FIM metrics separately from experimentally observed gains.
    """
    if not candidates:
        return []
    S_cur, sd_cur = compute_autograd_sensitivity(cfg, obs, current_idx, params)
    F_cur = (S_cur.T / (sd_cur ** 2)) @ S_cur
    base = _fim_metrics(F_cur, params, lam)
    target_params = [k for k, v in base["rel_se"].items() if v > 0.15] or ["a3"]

    sim = SiCMOSFETSimulator(cfg)
    ranked = []
    for cand in candidates:
        validate_candidate_limits(cand.condition)
        c_list = list(obs["conditions"]) + [cand.condition]
        c_idx = np.array([len(c_list) - 1], dtype=int)
        sensors = list(obs["sensors"])
        if cand.kind == "add_sensor":
            best_pt = find_disagreement_sensor(cfg, cand.condition)
            if best_pt not in sensors:
                sensors = sensors + [best_pt]

        obs_tmp = {**obs, "conditions": c_list, "sensors": sensors}
        S_c, sd_c = compute_autograd_sensitivity(cfg, obs_tmp, c_idx, params)
        F_c = (S_c.T / (sd_c ** 2)) @ S_c
        after = _fim_metrics(F_cur + F_c, params, lam)

        d_opt_gain = after["logdet"] - base["logdet"]
        a_opt_reduction = base["a_opt_trace"] - after["a_opt_trace"]
        e_opt_gain = after["e_opt_min_eig"] - base["e_opt_min_eig"]
        expected_unc_change = base["max_rel_se"] - after["max_rel_se"]

        with torch.no_grad():
            o1 = sim.simulate(
                vds_V=cand.condition.vds_V,
                vgs_V=cand.condition.vgs_V,
                tamb_K=cand.condition.tamb_K,
                coupling_fn=lambda th, sh, em: torch.clamp(1.0 + params[0] * th, min=0.05),
                side_mode=cand.condition.side_mode,
                top_traction_MPa=cand.condition.top_traction_MPa,
            )
            o2 = sim.simulate(
                vds_V=cand.condition.vds_V,
                vgs_V=cand.condition.vgs_V,
                tamb_K=cand.condition.tamb_K,
                coupling_fn=lambda th, sh, em: torch.clamp(1.0 + params[1] * sh, min=0.05),
                side_mode=cand.condition.side_mode,
                top_traction_MPa=cand.condition.top_traction_MPa,
            )
            disc_score = float(torch.mean(((o1.current_id - o2.current_id) / obs["scales"]["id"]) ** 2).item())

        if objective == "a_opt":
            total_score = a_opt_reduction
        elif objective == "e_opt":
            total_score = e_opt_gain
        elif objective == "d_opt":
            total_score = d_opt_gain
        else:
            total_score = d_opt_gain + disc_weight * np.log1p(100.0 * disc_score)

        ranked.append({
            "candidate": cand,
            "recommended_conditions": {
                "vds_V": cand.condition.vds_V,
                "vgs_V": cand.condition.vgs_V,
                "tamb_K": cand.condition.tamb_K,
                "side_mode": cand.condition.side_mode,
                "top_traction_MPa": cand.condition.top_traction_MPa,
            },
            "target_parameters": target_params,
            "predicted_gain_note": "Linearized FIM Cramér-Rao prediction prior to observing new data.",
            "d_opt_gain": d_opt_gain,
            "a_opt_reduction": a_opt_reduction,
            "e_opt_gain": e_opt_gain,
            "expected_rel_se_after": after["rel_se"],
            "expected_uncertainty_change": expected_unc_change,
            "discrimination_score": disc_score,
            "total_score": float(total_score),
            "informative": bool(d_opt_gain > 1e-3),
            "constraints": SAFE_SIC_OPERATING_LIMITS,
            "assumptions": "Assumes local parameter sensitivity at current estimate holds for candidate operating point.",
            "reason": (
                f"Predicted D-opt gain={d_opt_gain:.3f}, max rel-SE change={expected_unc_change:+.3f}, "
                f"model discrimination={disc_score:.4f} targeting {target_params}."
            ),
        })

    ranked.sort(key=lambda r: r["total_score"], reverse=True)
    return ranked


def compare_design_policies(
    cfg: dict[str, Any],
    obs: dict[str, Any],
    params: tuple[float, float, float] = (-0.45, 0.35, -0.12),
    target_rel_se: float = 0.25,
) -> dict[str, Any]:
    """Compare D-optimal, A-optimal, model_discrimination, random, grid, and passive policies."""
    all_idx = np.arange(len(obs["conditions"]))
    S_all, sd_all = compute_autograd_sensitivity(cfg, obs, all_idx, params)
    n_cond = len(all_idx)
    per_len = S_all.shape[0] // n_cond
    blocks = []
    disc_scores = []
    sim = SiCMOSFETSimulator(cfg)

    for k in range(n_cond):
        Sk = S_all[k * per_len : (k + 1) * per_len]
        sdk = sd_all[k * per_len : (k + 1) * per_len]
        blocks.append((Sk.T / (sdk ** 2)) @ Sk)
        c = obs["conditions"][k]
        with torch.no_grad():
            o1 = sim.simulate(c.vds_V, c.vgs_V, c.tamb_K, lambda th, sh, em: torch.clamp(1.0 + params[0] * th, min=0.05), side_mode=c.side_mode, top_traction_MPa=c.top_traction_MPa)
            o2 = sim.simulate(c.vds_V, c.vgs_V, c.tamb_K, lambda th, sh, em: torch.clamp(1.0 + params[1] * sh, min=0.05), side_mode=c.side_mode, top_traction_MPa=c.top_traction_MPa)
            disc_scores.append(float(torch.mean(((o1.current_id - o2.current_id) / obs["scales"]["id"]) ** 2).item()))

    rng = np.random.default_rng(int(cfg["seed"]) + 31)
    passive_pool = [k for k, c in enumerate(obs["conditions"]) if c.side_mode == "free"]
    policies = {}
    for pol in ("D-optimal", "A-optimal", "model_discrimination", "random", "grid", "passive"):
        if pol == "random":
            order = list(rng.permutation(n_cond))
        elif pol == "grid":
            order = list(range(n_cond))
        elif pol == "passive":
            order = list(passive_pool)
        elif pol == "model_discrimination":
            order = list(np.argsort(disc_scores)[::-1])
        elif pol == "A-optimal":
            F = np.eye(3) * 1e-6
            rem = list(range(n_cond))
            order = []
            while rem:
                scores = [np.trace(np.linalg.pinv(F + blocks[i], rcond=1e-10)) for i in rem]
                pick = rem.pop(int(np.argmin(scores)))
                order.append(pick)
                F = F + blocks[pick]
        else:
            F = np.eye(3) * 1e-6
            rem = list(range(n_cond))
            order = []
            while rem:
                scores = [np.linalg.slogdet(F + blocks[i])[1] for i in rem]
                pick = rem.pop(int(np.argmax(scores)))
                order.append(pick)
                F = F + blocks[pick]

        F_run = np.eye(3) * 1e-8
        max_rel_se_curve = []
        n_to_target = None
        for step, idx_k in enumerate(order, start=1):
            F_run = F_run + blocks[idx_k]
            cov = np.linalg.pinv(F_run, rcond=1e-10)
            rel_se = float(max(np.sqrt(max(cov[i, i], 0.0)) / abs(params[i]) for i in range(3)))
            max_rel_se_curve.append(rel_se)
            if n_to_target is None and rel_se <= target_rel_se:
                n_to_target = step
        policies[pol] = {"order": [int(x) for x in order], "max_rel_se_curve": max_rel_se_curve, "n_to_target": n_to_target}

    F_pass = sum(blocks[k] for k in passive_pool) * ((obs["noise_level"] / 0.10) ** 2)
    cov_pass = np.linalg.pinv(F_pass + np.eye(3) * 1e-8, rcond=1e-10)
    passive_10pct_rel_se = float(max(np.sqrt(max(cov_pass[i, i], 0.0)) / abs(params[i]) for i in range(3)))

    return {
        "policies": policies,
        "failure_case_passive_10pct_max_rel_se": passive_10pct_rel_se,
        "failure_case_identifiable": passive_10pct_rel_se <= target_rel_se,
    }
