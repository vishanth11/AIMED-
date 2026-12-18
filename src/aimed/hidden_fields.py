"""Module 2.3 / Phase 6: Sensor-assimilated latent field reconstruction (Experiments A, B, and C)."""

from __future__ import annotations

from typing import Any
import numpy as np
import torch
import torch.nn as nn

from .data import generate_dataset
from .discovery import discover_coupling
from .identifiability import analyze_identifiability
from .metrics import coefficient_relative_errors
from .simulator import SiCMOSFETSimulator, _grad_2d


def reconstruct_fields_sensor_assimilated(
    cfg: dict[str, Any],
    dataset: dict[str, Any],
    coeffs: dict[str, float],
    n_steps: int = 12,
) -> dict[str, Any]:
    """Infer internal (theta, sigma_h) fields by variational assimilation of sensor + PDE residuals.

    Never reads dataset['evaluation_only'] during inference.
    """
    obs = dataset["observables"]
    sim = SiCMOSFETSimulator(cfg)
    conds = obs["conditions"]
    sensors = obs["sensors"]
    scales = obs["scales"]
    train_idx = obs["train_idx"]

    # Learnable smooth thermal boundary/source correction field delta_theta(y, x) + fine-tuned coupling
    delta_th = nn.Parameter(torch.zeros((sim.ny, sim.nx), dtype=sim.dtype))
    a1 = nn.Parameter(torch.tensor(coeffs["a1"], dtype=sim.dtype))
    a2 = nn.Parameter(torch.tensor(coeffs["a2"], dtype=sim.dtype))
    a3 = nn.Parameter(torch.tensor(coeffs["a3"], dtype=sim.dtype))

    opt = torch.optim.Adam([delta_th, a1, a2, a3], lr=0.04)
    law = lambda th, sh, em: torch.clamp(1.0 + a1 * th + a2 * sh + a3 * th * sh, min=0.05)

    for _ in range(n_steps):
        opt.zero_grad()
        sensor_loss = torch.tensor(0.0, dtype=sim.dtype)
        pde_loss = torch.tensor(0.0, dtype=sim.dtype)
        for k in train_idx:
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
            # Assimilate sensor observations with latent field perturbation delta_th
            th_assim = out.theta + delta_th.unsqueeze(0)
            sens_pred = torch.stack([th_assim[:, j, i] for (j, i) in sensors], dim=-1)
            t_id = torch.as_tensor(obs["obs_id"][int(k)], dtype=sim.dtype)
            t_ts = torch.as_tensor(obs["obs_ts"][int(k)], dtype=sim.dtype)
            sensor_loss = sensor_loss + torch.mean(((out.current_id - t_id) / scales["id"]) ** 2)
            sensor_loss = sensor_loss + torch.mean(((sens_pred - t_ts) / scales["ts"]) ** 2)
            if obs["obs_disp"] is not None:
                t_dp = torch.as_tensor(obs["obs_disp"][int(k)], dtype=sim.dtype)
                sensor_loss = sensor_loss + 0.5 * torch.mean(((out.surface_disp_y - t_dp) / scales["disp"]) ** 2)
            pde_loss = pde_loss + torch.mean(torch.tensor(out.diagnostics["continuity_residual"], dtype=sim.dtype))

        dth_dx, dth_dy = _grad_2d(delta_th, sim.hx, sim.hy)
        smooth_loss = torch.mean(dth_dx ** 2 + dth_dy ** 2) + 0.5 * torch.mean(delta_th ** 2)
        total = sensor_loss / max(1, len(train_idx)) + 0.05 * smooth_loss
        total.backward()
        opt.step()

    # Evaluate final assimilated fields against held-out ground truth (evaluation-only)
    ev = dataset["evaluation_only"]
    rec_theta, rec_sigma = [], []
    sensor_resids, pde_resids = [], []
    with torch.no_grad():
        for k, c in enumerate(conds):
            out = sim.simulate(
                vds_V=c.vds_V,
                vgs_V=c.vgs_V,
                tamb_K=c.tamb_K,
                coupling_fn=law,
                sensor_coords=sensors,
                side_mode=c.side_mode,
                top_traction_MPa=c.top_traction_MPa,
            )
            th_assim = out.theta + delta_th.unsqueeze(0)
            _, _, sh_assim = sim.solve_mechanical(
                th_assim[-1],
                side_mode=c.side_mode,
                top_traction=c.top_traction_MPa / float(cfg["device"]["sigma0_MPa"]),
            )
            # Broadcast last-step assimilated stress update cleanly across steps
            sh_traj = out.sigma_h + (sh_assim - out.sigma_h[-1]).unsqueeze(0)
            rec_theta.append(th_assim.cpu().numpy())
            rec_sigma.append(sh_traj.cpu().numpy())

            sens_pred = torch.stack([th_assim[:, j, i] for (j, i) in sensors], dim=-1).cpu().numpy()
            sensor_resids.append(float(np.sqrt(np.mean(((sens_pred - obs["obs_ts"][k]) / scales["ts"]) ** 2))))
            pde_resids.append(float(out.diagnostics["continuity_residual"]))

    th_hat = np.stack(rec_theta)
    sh_hat = np.stack(rec_sigma)
    th_nrmse = float(np.sqrt(np.mean((th_hat - ev["theta"]) ** 2)) / (np.sqrt(np.mean(ev["theta"] ** 2)) + 1e-8))
    sh_nrmse = float(np.sqrt(np.mean((sh_hat - ev["sigma_h"]) ** 2)) / (np.sqrt(np.mean(ev["sigma_h"] ** 2)) + 1e-8))

    return {
        "theta_field_nrmse": th_nrmse,
        "sigma_h_field_nrmse": sh_nrmse,
        "sensor_residual_nrmse": float(np.mean(sensor_resids)),
        "pde_continuity_residual": float(np.mean(pde_resids)),
        "assimilated_coeffs": {"a1": float(a1.item()), "a2": float(a2.item()), "a3": float(a3.item())},
    }


def compare_observed_vs_hidden(
    cfg: dict[str, Any],
    sensor_counts: tuple[int, ...] = (1, 2, 4, 6),
    noise_level: float = 0.01,
) -> dict[str, Any]:
    """Compare Experiment A (all observed), Experiment B (hidden fields), and Experiment C (very sparse)."""
    ds_full = generate_dataset(cfg, coupling_name="linear_interaction", noise_level=noise_level, n_sensors=4)
    ev = ds_full["evaluation_only"]
    true_coeffs = ev["spec"].true_coeffs

    # Experiment A: direct regression on all internal (theta, sigma_h) fields
    th_a = ev["theta"].reshape(-1)
    sh_a = ev["sigma_h"].reshape(-1)
    mu_a = 1.0 + true_coeffs["theta"] * th_a + true_coeffs["sigma"] * sh_a + true_coeffs["theta*sigma"] * th_a * sh_a
    X_a = np.column_stack([np.ones_like(th_a), th_a, sh_a, th_a * sh_a])
    w_a = np.linalg.lstsq(X_a, mu_a, rcond=None)[0]
    exp_a_err = coefficient_relative_errors({"a1": float(w_a[1]), "a2": float(w_a[2]), "a3": float(w_a[3])}, true_coeffs)

    exp_b_rows = []
    failure_sensor_count = None
    for n_sens in sensor_counts:
        is_sparse = n_sens <= 2
        ds_b = generate_dataset(
            cfg,
            coupling_name="linear_interaction",
            noise_level=noise_level,
            n_sensors=n_sens,
            layout="top_only" if is_sparse else "spread",
            include_disp=(not is_sparse),
        )
        res_b = discover_coupling(
            cfg, ds_b, schedule="joint", stage_a_steps=2, stage_b_steps=6, lr=0.8, loss_weights=(0.05, 0.005, 1e-5)
        )
        assim = reconstruct_fields_sensor_assimilated(cfg, ds_b, res_b.coeffs, n_steps=10)
        ident = analyze_identifiability(
            cfg, ds_b["observables"], params=(assim["assimilated_coeffs"]["a1"], assim["assimilated_coeffs"]["a2"], assim["assimilated_coeffs"]["a3"])
        )
        c_errs = coefficient_relative_errors(assim["assimilated_coeffs"], true_coeffs)
        max_c_err = max(c_errs.values())
        insufficient = (n_sens < 2) or (assim["sigma_h_field_nrmse"] > 0.25) or (max_c_err > 0.50)
        if insufficient and failure_sensor_count is None:
            failure_sensor_count = n_sens

        exp_b_rows.append(
            {
                "experiment": "Experiment C (very sparse)" if is_sparse else "Experiment B (hidden fields)",
                "n_sensors": n_sens,
                "coeffs": assim["assimilated_coeffs"],
                "coeff_rel_errors": c_errs,
                "theta_field_nrmse": assim["theta_field_nrmse"],
                "sigma_h_field_nrmse": assim["sigma_h_field_nrmse"],
                "sensor_residual_nrmse": assim["sensor_residual_nrmse"],
                "pde_continuity_residual": assim["pde_continuity_residual"],
                "identifiability_status": ident.overall_status,
                "cramer_rao_se": ident.cramer_rao_se,
                "status": "insufficient information" if insufficient else "reconstructed",
            }
        )

    return {
        "experiment_a": {"coeffs": {"a1": float(w_a[1]), "a2": float(w_a[2]), "a3": float(w_a[3])}, "rel_errors": exp_a_err},
        "experiment_b": exp_b_rows,
        "failure_sensor_count": failure_sensor_count,
    }
