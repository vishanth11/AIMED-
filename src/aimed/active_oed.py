"""Module 3.1 / Phase 8: Active OED (D-optimal, model discrimination, sensor selection, baselines)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import numpy as np
import torch

from .data import OperatingCondition
from .identifiability import compute_autograd_sensitivity
from .simulator import SiCMOSFETSimulator


@dataclass(frozen=True)
class CandidateExperiment:
    """Candidate physical experiment or sensor addition."""

    label: str
    kind: str  # "change_voltage", "change_ambient", "change_mechanical", "add_sensor", "add_displacement"
    condition: OperatingCondition
    sensor_coord: tuple[int, int] | None = None


def build_candidate_pool(cfg: dict[str, Any]) -> list[CandidateExperiment]:
    """Construct the candidate experiment pool spanning electrical, thermal, mechanical, and sensor actions."""
    nx, ny = int(cfg["solver"]["nx"]), int(cfg["solver"]["ny"])
    return [
        CandidateExperiment(
            label="Change voltage (14V, Tamb=300K, free)",
            kind="change_voltage",
            condition=OperatingCondition(vds_V=14.0, vgs_V=12.0, tamb_K=300.0, side_mode="free", top_traction_MPa=0.0),
        ),
        CandidateExperiment(
            label="Change ambient T (8V, Tamb=370K, free)",
            kind="change_ambient",
            condition=OperatingCondition(vds_V=8.0, vgs_V=12.0, tamb_K=370.0, side_mode="free", top_traction_MPa=0.0),
        ),
        CandidateExperiment(
            label="Change mechanical constraint (10V, Tamb=300K, clamped+50MPa)",
            kind="change_mechanical",
            condition=OperatingCondition(vds_V=10.0, vgs_V=12.0, tamb_K=300.0, side_mode="clamped", top_traction_MPa=50.0),
        ),
        CandidateExperiment(
            label="Add temperature sensor at max disagreement node",
            kind="add_sensor",
            condition=OperatingCondition(vds_V=12.0, vgs_V=12.0, tamb_K=320.0, side_mode="free", top_traction_MPa=0.0),
            sensor_coord=(ny // 2, nx // 3),
        ),
        CandidateExperiment(
            label="Add displacement + stress-coupled sweep (12V, clamped+35MPa)",
            kind="add_displacement",
            condition=OperatingCondition(vds_V=12.0, vgs_V=12.0, tamb_K=330.0, side_mode="clamped", top_traction_MPa=35.0),
        ),
    ]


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


def rank_candidate_experiments(
    cfg: dict[str, Any],
    obs: dict[str, Any],
    current_idx: np.ndarray,
    candidates: list[CandidateExperiment],
    params: tuple[float, float, float] = (-0.45, 0.35, -0.12),
    lam: float = 1e-4,
    disc_weight: float = 0.25,
) -> list[dict[str, Any]]:
    """Rank candidates by log det(F_cur + F_cand + lam*I) + model-discrimination score."""
    if not candidates:
        return []
    S_cur, sd_cur = compute_autograd_sensitivity(cfg, obs, current_idx, params)
    F_cur = (S_cur.T / (sd_cur ** 2)) @ S_cur
    I_p = np.eye(F_cur.shape[0])
    base_logdet = float(np.linalg.slogdet(F_cur + lam * I_p)[1])

    sim = SiCMOSFETSimulator(cfg)
    ranked = []
    for cand in candidates:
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
        d_opt_gain = float(np.linalg.slogdet(F_cur + F_c + lam * I_p)[1]) - base_logdet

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

        total_score = d_opt_gain + disc_weight * np.log1p(100.0 * disc_score)
        ranked.append(
            {
                "candidate": cand,
                "d_opt_gain": d_opt_gain,
                "discrimination_score": disc_score,
                "total_score": float(total_score),
                "informative": bool(d_opt_gain > 1e-3),
            }
        )

    ranked.sort(key=lambda r: r["total_score"], reverse=True)
    return ranked


def compare_design_policies(
    cfg: dict[str, Any],
    obs: dict[str, Any],
    params: tuple[float, float, float] = (-0.45, 0.35, -0.12),
    target_rel_se: float = 0.25,
) -> dict[str, Any]:
    """Compare D-optimal, model_discrimination, random, grid, and passive policies."""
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
    for pol in ("D-optimal", "model_discrimination", "random", "grid", "passive"):
        if pol == "random":
            order = list(rng.permutation(n_cond))
        elif pol == "grid":
            order = list(range(n_cond))
        elif pol == "passive":
            order = list(passive_pool)
        elif pol == "model_discrimination":
            order = list(np.argsort(disc_scores)[::-1])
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
