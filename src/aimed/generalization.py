"""Modules 3.4 & 3.5 / Phase 9: Generalization (interpolation vs extrapolation) and scaling."""

from __future__ import annotations

import copy
from typing import Any
import numpy as np
import torch

from .data import OperatingCondition, generate_dataset, select_sensor_coords
from .discovery import discover_coupling
from .metrics import evaluate_regime_nrmse
from .models import get_model_spec, run_simulation
from .simulator import SiCMOSFETSimulator
from .validation import IndependentSiCSolver


def _batch_nrmse(cfg: dict[str, Any], conds: list[OperatingCondition], sensors: list[tuple[int, int]], law_a, law_b, law_ai) -> dict[str, float]:
    res_a = run_simulation("FULL", conds, cfg, sensor_coords=sensors)
    res_b = run_simulation("BASELINE", conds, cfg, sensor_coords=sensors)
    res_ai = run_simulation("AI_DISCOVERED", conds, cfg, discovered_law=law_ai, sensor_coords=sensors)

    ya = np.stack([o.current_id.cpu().numpy() for o in res_a.outputs])
    yb = np.stack([o.current_id.cpu().numpy() for o in res_b.outputs])
    yai = np.stack([o.current_id.cpu().numpy() for o in res_ai.outputs])
    denom = float(np.sqrt(np.mean(ya ** 2)) + 1e-8)
    return {
        "model_a_self_nrmse": 0.0,
        "model_b_nrmse": float(np.sqrt(np.mean((yb - ya) ** 2)) / denom),
        "ai_discovered_nrmse": float(np.sqrt(np.mean((yai - ya) ** 2)) / denom),
    }


def evaluate_generalization(cfg: dict[str, Any]) -> dict[str, Any]:
    """Evaluate interpolation vs extrapolation, geometry/BC/sensor/mesh/float32/solver transfer."""
    ds = generate_dataset(cfg, coupling_name="linear_interaction", noise_level=0.005, n_sensors=4)
    res = discover_coupling(
        cfg, ds, schedule="joint", stage_a_steps=2, stage_b_steps=8, lr=0.8, loss_weights=(0.05, 0.005, 1e-5)
    )
    # Evaluate the discovered symbolic/algebraic coupling law (without bounded Tanh NN drift at OOD)
    law_ai = lambda th, sh, em: res.model(th, sh, em, use_nn=False)
    spec_a = get_model_spec("FULL", cfg)
    spec_b = get_model_spec("BASELINE", cfg)

    sensors = ds["observables"]["sensors"]
    conds = ds["observables"]["conditions"]

    # 1. Interpolation (validation split) vs Extrapolation (high-V, high-T, combined)
    interp_nrmse = evaluate_regime_nrmse(cfg, ds, res, split="val_idx")
    high_v_conds = [OperatingCondition(vds_V=18.0, vgs_V=12.0, tamb_K=310.0, side_mode="free")]
    high_t_conds = [OperatingCondition(vds_V=8.0, vgs_V=12.0, tamb_K=400.0, side_mode="free")]
    combined_conds = [OperatingCondition(vds_V=18.0, vgs_V=12.0, tamb_K=390.0, side_mode="clamped", top_traction_MPa=45.0)]

    extrap_high_v = _batch_nrmse(cfg, high_v_conds, sensors, spec_a.mu_fn, spec_b.mu_fn, law_ai)
    extrap_high_t = _batch_nrmse(cfg, high_t_conds, sensors, spec_a.mu_fn, spec_b.mu_fn, law_ai)
    extrap_combined = _batch_nrmse(cfg, combined_conds, sensors, spec_a.mu_fn, spec_b.mu_fn, law_ai)

    # 2. Geometry & BC transfer
    cfg_xfer = copy.deepcopy(cfg)
    cfg_xfer["device"]["lx_um"] = 26.0
    cfg_xfer["device"]["channel_width_frac"] = 0.35
    cfg_xfer["boundary_conditions"]["biot_heatsink"] = 0.35
    sensors_x = select_sensor_coords(int(cfg_xfer["solver"]["nx"]), int(cfg_xfer["solver"]["ny"]), n_sensors=4)
    xfer_conds = [
        OperatingCondition(vds_V=10.0, vgs_V=12.0, tamb_K=330.0, side_mode="clamped", top_traction_MPa=30.0),
        OperatingCondition(vds_V=14.0, vgs_V=12.0, tamb_K=360.0, side_mode="free", top_traction_MPa=0.0),
    ]
    geom_bc_transfer = _batch_nrmse(cfg_xfer, xfer_conds, sensors_x, spec_a.mu_fn, spec_b.mu_fn, law_ai)

    # 3. Sensor layout transfer (top_only vs spread)
    ds_top = generate_dataset(cfg, coupling_name="linear_interaction", noise_level=0.01, n_sensors=3, layout="top_only")
    sensor_transfer_nrmse = evaluate_regime_nrmse(cfg, ds_top, res, split="test_idx")

    # 4. Mesh transfer (finer grid)
    cfg_fine = copy.deepcopy(cfg)
    cfg_fine["solver"]["nx"] = int(cfg["solver"]["nx"]) + 4
    cfg_fine["solver"]["ny"] = int(cfg["solver"]["ny"]) + 4
    sensors_f = select_sensor_coords(cfg_fine["solver"]["nx"], cfg_fine["solver"]["ny"], n_sensors=4)
    mesh_transfer = _batch_nrmse(cfg_fine, [conds[int(k)] for k in ds["observables"]["test_idx"]], sensors_f, spec_a.mu_fn, spec_b.mu_fn, law_ai)

    # 5. Independent solver transfer
    ind_solver = IndependentSiCSolver(cfg, nx=int(cfg["solver"]["nx"]), ny=int(cfg["solver"]["ny"]))
    test_c = [conds[int(k)] for k in ds["observables"]["test_idx"]]
    ya_ind = np.array([ind_solver.simulate_id(c, lambda th, sh: spec_a.mu_fn(torch.as_tensor(th), torch.as_tensor(sh), torch.ones_like(torch.as_tensor(th))).numpy()) for c in test_c])
    yai_ind = np.array([ind_solver.simulate_id(c, lambda th, sh: law_ai(torch.as_tensor(th), torch.as_tensor(sh), torch.ones_like(torch.as_tensor(th))).detach().numpy()) for c in test_c])
    ind_transfer_nrmse = float(np.sqrt(np.mean((yai_ind - ya_ind) ** 2)) / (np.sqrt(np.mean(ya_ind ** 2)) + 1e-8))

    high_regime_test_nrmse = evaluate_regime_nrmse(cfg, ds, res, split="test_idx")

    return {
        "interpolation_val_nrmse": interp_nrmse,
        "high_regime_nrmse": high_regime_test_nrmse,
        "extrapolation_high_v": extrap_high_v,
        "extrapolation_high_t": extrap_high_t,
        "extrapolation_combined": extrap_combined,
        "geometry_bc_transfer": geom_bc_transfer,
        "geometry_bc_transfer_nrmse": geom_bc_transfer["ai_discovered_nrmse"],
        "sensor_layout_transfer_nrmse": sensor_transfer_nrmse,
        "mesh_refinement_transfer": mesh_transfer,
        "independent_solver_transfer_nrmse": ind_transfer_nrmse,
    }


def lumped_screening_model(vds_V: np.ndarray, tamb_K: np.ndarray, a1: float = -0.45, a2: float = 0.35) -> np.ndarray:
    """Fast 0D lumped electro-thermal screening model for rapid candidate pre-filtering."""
    theta = (tamb_K - 300.0) / 300.0 + 0.012 * vds_V
    sigma_h = -0.25 * theta
    return (vds_V / 10.0) * np.maximum(1.0 + a1 * theta + a2 * sigma_h, 0.05)


def coarse_to_fine_warmstart(cfg: dict[str, Any], fine_nx: int = 9, fine_ny: int = 9) -> dict[str, Any]:
    """Screen/warm-start on coarse grid, then refine on finer grid; also compare float32 vs float64."""
    cfg_coarse = copy.deepcopy(cfg)
    cfg_coarse["solver"]["nx"] = 7
    cfg_coarse["solver"]["ny"] = 7
    ds_c = generate_dataset(cfg_coarse, coupling_name="linear_interaction", noise_level=0.005, n_sensors=4)
    res_c = discover_coupling(
        cfg_coarse, ds_c, schedule="joint", stage_a_steps=2, stage_b_steps=5, lr=0.8, loss_weights=(0.05, 0.005, 1e-5)
    )

    cfg_fine = copy.deepcopy(cfg)
    cfg_fine["solver"]["nx"] = fine_nx
    cfg_fine["solver"]["ny"] = fine_ny
    ds_f = generate_dataset(cfg_fine, coupling_name="linear_interaction", noise_level=0.005, n_sensors=4)
    fine_nrmse = evaluate_regime_nrmse(cfg_fine, ds_f, res_c, split="test_idx")

    cfg_f32 = copy.deepcopy(cfg_coarse)
    cfg_f32["dtype"] = "float32"
    sim32 = SiCMOSFETSimulator(cfg_f32)
    sim64 = SiCMOSFETSimulator(cfg_coarse)
    with torch.no_grad():
        id32 = sim32.simulate(8.0, 12.0, 300.0).current_id[-1].item()
        id64 = sim64.simulate(8.0, 12.0, 300.0).current_id[-1].item()

    return {
        "coarse_coeffs": res_c.coeffs,
        "fine_grid_test_nrmse": fine_nrmse,
        "float32_id_check": float(id32),
        "float64_id_check": float(id64),
        "float32_vs_float64_rel_diff": abs(float(id32) - float(id64)) / (abs(float(id64)) + 1e-12),
    }
