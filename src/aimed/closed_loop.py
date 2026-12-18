"""Module 3.2 / Phase 8: Closed-loop AIMED workflow with early stopping, dedup, and save/resume."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import numpy as np

from .active_oed import build_candidate_pool, find_disagreement_sensor, rank_candidate_experiments
from .data import OperatingCondition, select_sensor_coords
from .discovery import discover_coupling
from .identifiability import analyze_identifiability
from .models import run_simulation


def run_closed_loop(
    cfg: dict[str, Any],
    max_iters: int = 4,
    noise_level: float = 0.01,
    target_rel_se: float = 0.18,
    checkpoint_path: str | Path | None = None,
    use_pysr: bool = False,
) -> list[dict[str, Any]]:
    """Execute Discover -> Identifiability -> UQ -> OED -> Model A Simulation -> Rediscover loop."""
    rng = np.random.default_rng(int(cfg["seed"]) + 77)
    sensors = select_sensor_coords(int(cfg["solver"]["nx"]), int(cfg["solver"]["ny"]), n_sensors=4)

    init_conds = [
        OperatingCondition(vds_V=4.0, vgs_V=12.0, tamb_K=300.0, side_mode="free", top_traction_MPa=0.0),
        OperatingCondition(vds_V=8.0, vgs_V=12.0, tamb_K=300.0, side_mode="free", top_traction_MPa=0.0),
        OperatingCondition(vds_V=12.0, vgs_V=12.0, tamb_K=300.0, side_mode="free", top_traction_MPa=0.0),
    ]

    def sim_model_a(cond_list: list[OperatingCondition], id_sc=None, ts_sc=None, disp_sc=None):
        res_a = run_simulation("FULL", cond_list, cfg, sensor_coords=sensors)
        id_a = np.stack([o.current_id.cpu().numpy() for o in res_a.outputs])
        ts_a = np.stack([o.temp_sensors.cpu().numpy() for o in res_a.outputs])
        dp_a = np.stack([o.surface_disp_y.cpu().numpy() for o in res_a.outputs])
        if id_sc is None:
            id_sc = float(np.sqrt(np.mean(id_a ** 2)) + 1e-8)
            ts_sc = float(np.sqrt(np.mean(ts_a ** 2)) + 1e-8)
            disp_sc = float(np.sqrt(np.mean(dp_a ** 2)) + 1e-8)
        obs_id = id_a + rng.normal(0.0, noise_level * id_sc, size=id_a.shape)
        obs_ts = ts_a + rng.normal(0.0, noise_level * ts_sc, size=ts_a.shape)
        obs_dp = dp_a + rng.normal(0.0, noise_level * disp_sc, size=dp_a.shape)
        return obs_id, obs_ts, obs_dp, {"id": id_sc, "ts": ts_sc, "disp": disp_sc}

    obs_id, obs_ts, obs_dp, scales = sim_model_a(init_conds)
    conds = list(init_conds)
    seen_conds = {(c.vds_V, c.tamb_K, c.side_mode, c.top_traction_MPa) for c in conds}
    candidates = build_candidate_pool(cfg)
    history: list[dict[str, Any]] = []
    start_iter = 0

    if checkpoint_path is not None and Path(checkpoint_path).exists():
        saved = json.loads(Path(checkpoint_path).read_text(encoding="utf-8"))
        history = saved.get("history", [])
        start_iter = len(history)

    for it in range(start_iter, max_iters):
        train_idx = np.arange(len(conds))
        ds = {
            "observables": {
                "conditions": conds,
                "sensors": sensors,
                "noise_level": noise_level,
                "train_idx": train_idx,
                "val_idx": train_idx,
                "test_idx": train_idx,
                "obs_id": obs_id,
                "obs_ts": obs_ts,
                "obs_disp": obs_dp,
                "scales": scales,
            },
            "evaluation_only": {},
        }
        disc = discover_coupling(
            cfg,
            ds,
            schedule="joint",
            stage_a_steps=2,
            stage_b_steps=5,
            lr=0.8,
            loss_weights=(0.05, 0.005, 1e-5),
            use_pysr=use_pysr,
        )
        p_est = (disc.coeffs["a1"], disc.coeffs["a2"], disc.coeffs["a3"])
        ident = analyze_identifiability(cfg, ds["observables"], train_idx, params=p_est)
        max_rel_se = float(max(ident.cramer_rao_rel_se.values()))
        converged_stop = (ident.overall_status == "Identifiable") and (max_rel_se <= target_rel_se)

        chosen_label = None
        stop_reason = "converged_identifiable" if converged_stop else None
        if not converged_stop and it < max_iters - 1:
            # Filter duplicate conditions
            avail = [
                c for c in candidates
                if (c.condition.vds_V, c.condition.tamb_K, c.condition.side_mode, c.condition.top_traction_MPa) not in seen_conds
                or c.kind == "add_sensor"
            ]
            if not avail:
                stop_reason = "candidate_pool_exhausted"
            else:
                ranked = rank_candidate_experiments(cfg, ds["observables"], train_idx, avail, params=p_est)
                best_row = ranked[0]
                if not best_row["informative"]:
                    stop_reason = "no_informative_candidate"
                else:
                    best = best_row["candidate"]
                    chosen_label = best.label
                    candidates = [c for c in candidates if c.label != best.label]
                    seen_conds.add((best.condition.vds_V, best.condition.tamb_K, best.condition.side_mode, best.condition.top_traction_MPa))
                    if best.kind == "add_sensor":
                        pt = find_disagreement_sensor(cfg, best.condition)
                        if pt not in sensors:
                            sensors = sensors + [pt]
                            _, obs_ts, _, scales_new = sim_model_a(conds, scales["id"], None, scales["disp"])
                            scales["ts"] = scales_new["ts"]
                    new_id, new_ts, new_dp, _ = sim_model_a([best.condition], scales["id"], scales["ts"], scales["disp"])
                    conds.append(best.condition)
                    obs_id = np.concatenate([obs_id, new_id], axis=0)
                    obs_ts = np.concatenate([obs_ts, new_ts], axis=0)
                    obs_dp = np.concatenate([obs_dp, new_dp], axis=0)

        entry = {
            "iteration": it,
            "n_experiments": len(train_idx),
            "n_sensors": len(sensors),
            "coeffs": disc.coeffs,
            "expr": str(disc.pysindy_expr),
            "pysr_expr": str(disc.pysr_expr) if disc.pysr_expr is not None else None,
            "overall_identifiability": ident.overall_status,
            "term_status": ident.term_status,
            "condition_number": ident.condition_number,
            "cramer_rao_se": ident.cramer_rao_se,
            "max_rel_se": max_rel_se,
            "recommended_next": chosen_label,
            "stop_reason": stop_reason,
        }
        history.append(entry)

        if checkpoint_path is not None:
            Path(checkpoint_path).parent.mkdir(parents=True, exist_ok=True)
            Path(checkpoint_path).write_text(json.dumps({"history": history}, indent=2), encoding="utf-8")

        if stop_reason is not None:
            break

    return history
