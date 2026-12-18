"""Module 2.2: Three-way confounded-mechanism test (temp-mobility vs stress-mobility vs temp-contact)."""

from __future__ import annotations

from typing import Any
import numpy as np
import torch

from .data import OperatingCondition, select_sensor_coords
from .simulator import SiCMOSFETSimulator


def _simulate_mechanism(
    sim: SiCMOSFETSimulator,
    conds: list[OperatingCondition],
    sensors: list[tuple[int, int]],
    mech: str,
    param: float,
) -> np.ndarray:
    """Simulate terminal current for one of the three competing physical mechanisms."""
    out_ids = []
    with torch.no_grad():
        for c in conds:
            if mech == "temp_mobility":
                law = lambda th, sh, em, p=param: torch.clamp(1.0 + p * th, min=0.05)
                vds_eff = c.vds_V
            elif mech == "stress_mobility":
                law = lambda th, sh, em, p=param: torch.clamp(1.0 + p * sh, min=0.05)
                vds_eff = c.vds_V
            elif mech == "temp_contact":
                # Temperature-dependent contact resistance reduces effective channel/drain bias
                th_amb = (c.tamb_K - sim.scales.T0_K) / sim.scales.T0_K
                vds_eff = c.vds_V / (1.0 + max(-0.4, param * (th_amb + 0.05 * c.vds_V / 10.0)))
                law = lambda th, sh, em: torch.ones_like(th)
            else:
                raise ValueError(f"Unknown mechanism: {mech}")

            out = sim.simulate(
                vds_V=vds_eff,
                vgs_V=c.vgs_V,
                tamb_K=c.tamb_K,
                coupling_fn=law,
                sensor_coords=sensors,
                side_mode=c.side_mode,
                top_traction_MPa=c.top_traction_MPa,
            )
            out_ids.append(out.current_id.cpu().numpy())
    return np.stack(out_ids)


def _fit_scalar_mechanism(
    sim: SiCMOSFETSimulator,
    conds: list[OperatingCondition],
    sensors: list[tuple[int, int]],
    target_id: np.ndarray,
    mech: str,
) -> tuple[float, float]:
    """Grid + golden-section-style 1D fit for each competing mechanism."""
    grid = np.linspace(-0.7, 0.7, 15)
    best_p, best_err = 0.0, float("inf")
    scale = float(np.sqrt(np.mean(target_id ** 2)) + 1e-8)
    for p in grid:
        pred = _simulate_mechanism(sim, conds, sensors, mech, float(p))
        err = float(np.sqrt(np.mean(((pred - target_id) / scale) ** 2)))
        if err < best_err:
            best_err = err
            best_p = float(p)
    # Local refinement
    for p in np.linspace(best_p - 0.1, best_p + 0.1, 11):
        pred = _simulate_mechanism(sim, conds, sensors, mech, float(p))
        err = float(np.sqrt(np.mean(((pred - target_id) / scale) ** 2)))
        if err < best_err:
            best_err = err
            best_p = float(p)
    return best_p, best_err


def run_confounding_study(cfg: dict[str, Any]) -> dict[str, Any]:
    """Show ambiguity under passive correlated conditions and separation under T_amb / mechanical interventions."""
    sim = SiCMOSFETSimulator(cfg)
    sensors = select_sensor_coords(sim.nx, sim.ny, n_sensors=4)

    # Truth: stress-dependent mobility with a2 = 0.35
    true_mech = "stress_mobility"
    true_param = 0.35

    passive_conds = [
        OperatingCondition(vds_V=v, vgs_V=12.0, tamb_K=300.0, side_mode="free", top_traction_MPa=0.0)
        for v in (4.0, 8.0, 12.0, 16.0)
    ]
    intervention_conds = passive_conds + [
        OperatingCondition(vds_V=8.0, vgs_V=12.0, tamb_K=370.0, side_mode="free", top_traction_MPa=0.0),
        OperatingCondition(vds_V=8.0, vgs_V=12.0, tamb_K=300.0, side_mode="clamped", top_traction_MPa=50.0),
        OperatingCondition(vds_V=12.0, vgs_V=12.0, tamb_K=300.0, side_mode="clamped", top_traction_MPa=50.0),
    ]

    y_passive = _simulate_mechanism(sim, passive_conds, sensors, true_mech, true_param)
    y_interv = _simulate_mechanism(sim, intervention_conds, sensors, true_mech, true_param)

    passive_fits, interv_fits = {}, {}
    for mech in ("temp_mobility", "stress_mobility", "temp_contact"):
        p_p, e_p = _fit_scalar_mechanism(sim, passive_conds, sensors, y_passive, mech)
        p_i, e_i = _fit_scalar_mechanism(sim, intervention_conds, sensors, y_interv, mech)
        passive_fits[mech] = {"param": p_p, "nrmse": e_p}
        interv_fits[mech] = {"param": p_i, "nrmse": e_i}

    passive_winner = min(passive_fits, key=lambda k: passive_fits[k]["nrmse"])
    interv_winner = min(interv_fits, key=lambda k: interv_fits[k]["nrmse"])
    # Margin between best wrong mechanism and true mechanism
    wrong_interv_best = min(interv_fits[k]["nrmse"] for k in interv_fits if k != true_mech)

    return {
        "true_mechanism": true_mech,
        "passive": passive_fits,
        "intervention": interv_fits,
        "passive_winner": passive_winner,
        "intervention_winner": interv_winner,
        "intervention_separation_margin": float(wrong_interv_best - interv_fits[true_mech]["nrmse"]),
    }
