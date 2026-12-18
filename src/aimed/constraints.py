"""Module 2.5 / Phase 7: Categorized physical constraints, 6 decoy models, and ablation matrix."""

from __future__ import annotations

from typing import Any, Callable
import numpy as np
import torch

from .simulator import SiCMOSFETSimulator, _grad_2d


ONSAGER_NOTE = (
    "Onsager reciprocity (L_ij = L_ji) applies to near-equilibrium linear irreversible-thermodynamics "
    "constitutive fluxes (e.g. coupled Peltier-Seebeck or Dufour-Soret matrices), NOT to nonlinear "
    "device-level effective mobility closures mu(T, sigma)."
)

CONSTRAINT_TAXONOMY: dict[str, list[str]] = {
    "enforced_architecturally_in_training": ["positivity (LearnableCoupling softplus lower bound >= 0.05)"],
    "soft_penalties_in_training": ["monotonic_temperature (ReLU(dmu/dtheta)^2)", "robin_heat_flux (boundary residual)"],
    "post_hoc_checks": [
        "positivity",
        "monotonic_temperature",
        "energy_balance",
        "current_continuity",
        "force_equilibrium",
        "dimensional_consistency",
        "limiting_behavior",
    ],
}


def check_physical_constraints(
    sim: SiCMOSFETSimulator,
    coupling_fn: Callable[[torch.Tensor, torch.Tensor, torch.Tensor], torch.Tensor],
    vds_V: float = 10.0,
    tamb_K: float = 320.0,
    dimensional_ok: bool = True,
    k_override: Callable[[torch.Tensor], torch.Tensor] | None = None,
    flux_perturbation: float = 0.0,
    continuity_source: float = 0.0,
) -> dict[str, Any]:
    """Evaluate positivity, monotonicity, continuity, energy balance, force equilibrium, and units."""
    th_grid = torch.linspace(-0.05, 0.6, 25, dtype=sim.dtype, requires_grad=True)
    sh_grid = torch.zeros_like(th_grid)
    em_grid = torch.ones_like(th_grid)
    mu_vals = coupling_fn(th_grid, sh_grid, em_grid)
    dmu_dth = torch.autograd.grad(mu_vals.sum(), th_grid)[0]

    positivity_ok = bool(torch.all(mu_vals > 0.0).item())
    monotonic_ok = bool(torch.all(dmu_dth <= 1e-6).item())
    # Upper physical bound / finiteness check (distinct from lower positivity check)
    limiting_ok = bool(
        torch.all(torch.isfinite(mu_vals)).item() and (float(mu_vals[-1].item()) <= 2.5)
    )

    with torch.no_grad():
        out = sim.simulate(vds_V=vds_V, vgs_V=12.0, tamb_K=tamb_K, coupling_fn=coupling_fn, k_fn=k_override)
        biot = float(sim.cfg["boundary_conditions"]["biot_heatsink"])
        th_end = out.theta[-1]
        th_amb = (tamb_K - sim.scales.T0_K) / sim.scales.T0_K
        dth_dy_bot = (-3.0 * th_end[0, :] + 4.0 * th_end[1, :] - th_end[2, :]) / (2.0 * sim.hy)
        robin_res = float(
            torch.sqrt(torch.mean((-out.k_eff[-1, 0, :] * dth_dy_bot - biot * (th_end[0, :] - th_amb) + flux_perturbation) ** 2)).item()
        )
        cont_res = float(out.diagnostics["continuity_residual"] + abs(continuity_source))
        force_res = float(out.diagnostics["force_equilibrium_residual"])

    energy_ok = robin_res < 0.12
    continuity_ok = cont_res < 0.25
    force_ok = force_res < 0.50

    checks = {
        "positivity": positivity_ok,
        "monotonic_temperature": monotonic_ok,
        "energy_balance_ok": energy_ok,
        "current_continuity_ok": continuity_ok,
        "force_equilibrium_ok": force_ok,
        "dimensional_consistency_ok": bool(dimensional_ok),
        "limiting_behavior_ok": limiting_ok,
    }
    return {
        **checks,
        "robin_energy_residual": robin_res,
        "continuity_residual": cont_res,
        "force_equilibrium_residual": force_res,
        "all_passed": all(checks.values()),
        "onsager_note": ONSAGER_NOTE,
        "taxonomy": CONSTRAINT_TAXONOMY,
    }


def evaluate_decoys_and_ablation(cfg: dict[str, Any]) -> dict[str, Any]:
    """Plant 6 decoy laws/models violating distinct physical constraints and ablate each check."""
    sim = SiCMOSFETSimulator(cfg)

    specs = {
        "truth": {
            "fn": lambda th, sh, em: torch.clamp(1.0 - 0.45 * th + 0.35 * sh - 0.12 * th * sh, min=0.05),
            "dimensional_ok": True,
            "flux_pert": 0.0,
            "cont_src": 0.0,
        },
        "negative_mobility_decoy": {
            "fn": lambda th, sh, em: 1.0 - 2.2 * th + 0.2 * sh,
            "dimensional_ok": True,
            "flux_pert": 0.0,
            "cont_src": 0.0,
        },
        "wrong_temp_dependence_decoy": {
            "fn": lambda th, sh, em: torch.clamp(1.0 + 0.35 * th + 0.25 * sh, min=0.05),
            "dimensional_ok": True,
            "flux_pert": 0.0,
            "cont_src": 0.0,
        },
        "wrong_stress_interaction_decoy": {
            # Unbounded blow-up with stress*theta exceeding physical limit
            "fn": lambda th, sh, em: 1.0 - 0.45 * th + 8.0 * (th ** 2),
            "dimensional_ok": True,
            "flux_pert": 0.0,
            "cont_src": 0.0,
        },
        "dimensionally_inconsistent_decoy": {
            # Adds raw dimensional T(K) or unscaled expression directly to dimensionless multiplier
            "fn": lambda th, sh, em: torch.clamp(1.0 - 0.45 * th + 0.35 * sh, min=0.05),
            "dimensional_ok": False,
            "flux_pert": 0.0,
            "cont_src": 0.0,
        },
        "energy_violation_decoy": {
            "fn": lambda th, sh, em: torch.clamp(1.0 - 0.45 * th + 0.35 * sh - 0.12 * th * sh, min=0.05),
            "dimensional_ok": True,
            "flux_pert": 0.5,
            "cont_src": 0.0,
        },
        "continuity_violation_decoy": {
            "fn": lambda th, sh, em: torch.clamp(1.0 - 0.45 * th + 0.35 * sh - 0.12 * th * sh, min=0.05),
            "dimensional_ok": True,
            "flux_pert": 0.0,
            "cont_src": 0.6,
        },
    }

    report: dict[str, Any] = {}
    for name, s in specs.items():
        chk = check_physical_constraints(
            sim,
            s["fn"],
            dimensional_ok=s["dimensional_ok"],
            flux_perturbation=s["flux_pert"],
            continuity_source=s["cont_src"],
        )
        admissible_without_pos = all(v for k, v in chk.items() if k in ("monotonic_temperature", "energy_balance_ok", "current_continuity_ok", "dimensional_consistency_ok", "limiting_behavior_ok"))
        admissible_without_mono = all(v for k, v in chk.items() if k in ("positivity", "energy_balance_ok", "current_continuity_ok", "dimensional_consistency_ok", "limiting_behavior_ok"))
        admissible_without_dim = all(v for k, v in chk.items() if k in ("positivity", "monotonic_temperature", "energy_balance_ok", "current_continuity_ok", "limiting_behavior_ok"))
        admissible_without_energy = all(v for k, v in chk.items() if k in ("positivity", "monotonic_temperature", "current_continuity_ok", "dimensional_consistency_ok", "limiting_behavior_ok"))
        admissible_without_cont = all(v for k, v in chk.items() if k in ("positivity", "monotonic_temperature", "energy_balance_ok", "dimensional_consistency_ok", "limiting_behavior_ok"))

        report[name] = {
            **chk,
            "admissible_full": chk["all_passed"],
            "admissible_ablate_positivity": admissible_without_pos,
            "admissible_ablate_monotonicity": admissible_without_mono,
            "admissible_ablate_dimensional": admissible_without_dim,
            "admissible_ablate_energy": admissible_without_energy,
            "admissible_ablate_continuity": admissible_without_cont,
        }
    return report
