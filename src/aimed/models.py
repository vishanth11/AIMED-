"""Phases 2-4: Unified Model A (Reference) and Model B (Incomplete-Physics) interface and fair comparison."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any, Callable, Sequence
import numpy as np
import sympy as sp
import torch

from .couplings import get_planted_coupling
from .data import OperatingCondition, build_operating_grid, select_sensor_coords
from .simulator import CouplingLaw, SiCMOSFETSimulator, SimulationOutput


VALID_MODEL_TYPES = (
    "FULL",
    "BASELINE",
    "TEMPERATURE_ONLY",
    "STRESS_ONLY",
    "NO_INTERACTION",
    "CONSTANT_PROPERTY",
    "AI_DISCOVERED",
)


COUPLING_GRAPH: dict[str, dict[str, Any]] = {
    "E_to_T": {
        "source": "Electrical",
        "target": "Thermal",
        "mechanism": "Joule heating Q_J = J . E",
    },
    "T_to_E": {
        "source": "Thermal",
        "target": "Electrical",
        "mechanism": "Temperature-dependent carrier mobility mu(T) and threshold shift V_th(T)",
    },
    "T_to_M": {
        "source": "Thermal",
        "target": "Mechanical",
        "mechanism": "Thermal expansion strain alpha_th * (T - T0) * I",
    },
    "M_to_E": {
        "source": "Mechanical",
        "target": "Electrical",
        "mechanism": "Hydrostatic stress piezoresistance mu(sigma_h) and thermo-mechanical cross-term theta*sigma_h",
    },
}


@dataclass(frozen=True)
class ModelSpec:
    """Explicit physical hypothesis and coupling-edge specification for Model A / Model B variants."""

    model_type: str
    name: str
    hypothesis: str
    active_edges: tuple[str, ...]
    omitted_terms: tuple[str, ...]
    sympy_expr: sp.Expr
    mu_fn: CouplingLaw
    k_fn: Callable[[torch.Tensor], torch.Tensor]


@dataclass
class ModelSimulationResult:
    """Standardized output returned by run_simulation()."""

    model_type: str
    spec: ModelSpec
    conditions: list[OperatingCondition]
    sensor_coords: list[tuple[int, int]]
    outputs: list[SimulationOutput]
    runtime_s: float
    metadata: dict[str, Any]


def get_model_spec(
    model_type: str,
    cfg: dict[str, Any],
    discovered_law: CouplingLaw | None = None,
    discovered_expr: sp.Expr | None = None,
) -> ModelSpec:
    """Construct Model A (FULL) or Model B (incomplete-physics) hypothesis from configuration."""
    mtype = model_type.upper()
    if mtype not in VALID_MODEL_TYPES:
        raise ValueError(f"Unknown model_type {model_type!r}; expected one of {VALID_MODEL_TYPES}")

    pc = cfg.get("planted_couplings", {})
    law_name = str(pc.get("default_law", "linear_interaction"))
    a1 = float(pc.get("a1", -0.45))
    a2 = float(pc.get("a2", 0.35))
    a3 = float(pc.get("a3", -0.12))
    gamma = float(pc.get("gamma", 1.8))
    kappa = float(pc.get("kappa", 1.1))
    th_s, sh_s = sp.symbols("theta sigma")

    if mtype == "FULL":
        planted = get_planted_coupling(law_name, mode="FULL", a1=a1, a2=a2, a3=a3, gamma=gamma, kappa=kappa)
        return ModelSpec(
            model_type="FULL",
            name="Model A — Reference Full Physics",
            hypothesis="Complete declared 2D electro-thermo-mechanical coupling reference.",
            active_edges=("E_to_T", "T_to_E", "T_to_M", "M_to_E"),
            omitted_terms=(),
            sympy_expr=planted.sympy_expr,
            mu_fn=planted.mu_fn,
            k_fn=planted.k_fn,
        )

    if mtype in ("BASELINE", "TEMPERATURE_ONLY"):
        # Model B (default baseline) & B1: retain temperature mobility coupling, omit stress and interaction
        return ModelSpec(
            model_type=mtype,
            name=f"Model B ({mtype}) — Temperature-Only Baseline",
            hypothesis="Retains thermal mobility dependence a1*theta; omits stress (a2*s) and interaction (a3*theta*s).",
            active_edges=("E_to_T", "T_to_E", "T_to_M"),
            omitted_terms=("sigma", "theta*sigma"),
            sympy_expr=sp.Integer(1) + a1 * th_s,
            mu_fn=lambda th, sh, em, c1=a1: torch.clamp(1.0 + c1 * th, min=0.05),
            k_fn=lambda th: torch.ones_like(th),
        )

    if mtype == "STRESS_ONLY":
        return ModelSpec(
            model_type="STRESS_ONLY",
            name="Model B2 — Stress-Only Hypothesis",
            hypothesis="Retains hydrostatic stress coupling a2*s; omits temperature mobility (a1*theta) and interaction.",
            active_edges=("E_to_T", "T_to_M", "M_to_E"),
            omitted_terms=("theta", "theta*sigma"),
            sympy_expr=sp.Integer(1) + a2 * sh_s,
            mu_fn=lambda th, sh, em, c2=a2: torch.clamp(1.0 + c2 * sh, min=0.05),
            k_fn=lambda th: torch.ones_like(th),
        )

    if mtype == "NO_INTERACTION":
        return ModelSpec(
            model_type="NO_INTERACTION",
            name="Model B3 — Additive No-Interaction Hypothesis",
            hypothesis="Retains additive thermal and stress terms; omits thermo-mechanical cross-term a3*theta*s.",
            active_edges=("E_to_T", "T_to_E", "T_to_M", "M_to_E"),
            omitted_terms=("theta*sigma",),
            sympy_expr=sp.Integer(1) + a1 * th_s + a2 * sh_s,
            mu_fn=lambda th, sh, em, c1=a1, c2=a2: torch.clamp(1.0 + c1 * th + c2 * sh, min=0.05),
            k_fn=lambda th: torch.ones_like(th),
        )

    if mtype == "CONSTANT_PROPERTY":
        return ModelSpec(
            model_type="CONSTANT_PROPERTY",
            name="Model B4 — Constant-Property Uncoupled Mobility",
            hypothesis="Removes all temperature and mechanical coupling in mobility and thermal conductivity.",
            active_edges=("E_to_T", "T_to_M"),
            omitted_terms=("theta", "sigma", "theta*sigma"),
            sympy_expr=sp.Integer(1),
            mu_fn=lambda th, sh, em: torch.ones_like(th),
            k_fn=lambda th: torch.ones_like(th),
        )

    # AI_DISCOVERED
    if discovered_law is None:
        raise ValueError("discovered_law callable must be provided when model_type='AI_DISCOVERED'")
    return ModelSpec(
        model_type="AI_DISCOVERED",
        name="AI-Discovered Candidate Model",
        hypothesis="Data-driven coupling law discovered from sparse/noisy observations.",
        active_edges=("E_to_T", "T_to_E", "T_to_M", "M_to_E"),
        omitted_terms=(),
        sympy_expr=discovered_expr if discovered_expr is not None else sp.Symbol("mu_AI"),
        mu_fn=discovered_law,
        k_fn=lambda th: torch.ones_like(th),
    )


def run_simulation(
    model_type: str,
    operating_conditions: OperatingCondition | Sequence[OperatingCondition] | None,
    configuration: dict[str, Any],
    discovered_law: CouplingLaw | None = None,
    discovered_expr: sp.Expr | None = None,
    sensor_coords: list[tuple[int, int]] | None = None,
) -> ModelSimulationResult:
    """Unified simulation interface for Model A (FULL), Model B variants, and AI-discovered models."""
    t0 = time.perf_counter()
    torch.manual_seed(int(configuration.get("seed", 42)))
    sim = SiCMOSFETSimulator(configuration)
    spec = get_model_spec(model_type, configuration, discovered_law=discovered_law, discovered_expr=discovered_expr)

    if operating_conditions is None:
        conds = [
            OperatingCondition(
                vds_V=float(configuration["operating_defaults"]["vds_V"]),
                vgs_V=float(configuration["operating_defaults"]["vgs_V"]),
                tamb_K=float(configuration["operating_defaults"]["tamb_K"]),
                side_mode=str(configuration["boundary_conditions"]["mechanical_side_mode"]),
                top_traction_MPa=float(configuration["boundary_conditions"]["top_traction_MPa"]),
            )
        ]
    elif isinstance(operating_conditions, OperatingCondition):
        conds = [operating_conditions]
    else:
        conds = list(operating_conditions)

    sensors = sensor_coords if sensor_coords is not None else select_sensor_coords(sim.nx, sim.ny, n_sensors=4)
    outputs: list[SimulationOutput] = []
    with torch.no_grad():
        for c in conds:
            out = sim.simulate(
                vds_V=c.vds_V,
                vgs_V=c.vgs_V,
                tamb_K=c.tamb_K,
                coupling_fn=spec.mu_fn,
                k_fn=spec.k_fn,
                sensor_coords=sensors,
                side_mode=c.side_mode,
                top_traction_MPa=c.top_traction_MPa,
            )
            outputs.append(out)

    runtime_s = time.perf_counter() - t0
    return ModelSimulationResult(
        model_type=spec.model_type,
        spec=spec,
        conditions=conds,
        sensor_coords=sensors,
        outputs=outputs,
        runtime_s=runtime_s,
        metadata={
            "seed": int(configuration.get("seed", 42)),
            "nx": sim.nx,
            "ny": sim.ny,
            "steps": int(configuration["solver"]["steps"]),
            "dtype": str(sim.dtype),
            "profile": configuration.get("active_profile", "custom"),
        },
    )


def compare_model_a_vs_b(
    cfg: dict[str, Any],
    model_b_type: str = "BASELINE",
    conditions: Sequence[OperatingCondition] | None = None,
    sensor_coords: list[tuple[int, int]] | None = None,
) -> dict[str, Any]:
    """Run strictly matched Model A (FULL) and Model B simulations and quantify physical discrepancy."""
    conds = list(conditions) if conditions is not None else build_operating_grid(include_mechanical_variants=True)[:6]
    sim = SiCMOSFETSimulator(cfg)
    sensors = sensor_coords if sensor_coords is not None else select_sensor_coords(sim.nx, sim.ny, n_sensors=4)

    res_a = run_simulation("FULL", conds, cfg, sensor_coords=sensors)
    res_b = run_simulation(model_b_type, conds, cfg, sensor_coords=sensors)

    # Verify strict fairness (identical grid, steps, sensors, conditions)
    fair_match = (
        res_a.metadata["nx"] == res_b.metadata["nx"]
        and res_a.metadata["ny"] == res_b.metadata["ny"]
        and res_a.metadata["steps"] == res_b.metadata["steps"]
        and res_a.sensor_coords == res_b.sensor_coords
        and res_a.conditions == res_b.conditions
    )

    id_a = np.stack([o.current_id.cpu().numpy() for o in res_a.outputs])
    id_b = np.stack([o.current_id.cpu().numpy() for o in res_b.outputs])
    th_a = np.stack([o.theta.cpu().numpy() for o in res_a.outputs])
    th_b = np.stack([o.theta.cpu().numpy() for o in res_b.outputs])
    sh_a = np.stack([o.sigma_h.cpu().numpy() for o in res_a.outputs])
    sh_b = np.stack([o.sigma_h.cpu().numpy() for o in res_b.outputs])
    phi_a = np.stack([o.phi.cpu().numpy() for o in res_a.outputs])
    phi_b = np.stack([o.phi.cpu().numpy() for o in res_b.outputs])

    def _nrmse(x: np.ndarray, ref: np.ndarray) -> float:
        return float(np.sqrt(np.mean((x - ref) ** 2)) / (np.sqrt(np.mean(ref ** 2)) + 1e-8))

    return {
        "fair_comparison_verified": fair_match,
        "model_a": {
            "type": res_a.model_type,
            "expr": str(res_a.spec.sympy_expr),
            "active_edges": res_a.spec.active_edges,
            "converged_all": all(o.diagnostics["converged"] for o in res_a.outputs),
            "mean_continuity_residual": float(np.mean([o.diagnostics["continuity_residual"] for o in res_a.outputs])),
            "mean_force_residual": float(np.mean([o.diagnostics["force_equilibrium_residual"] for o in res_a.outputs])),
            "runtime_s": res_a.runtime_s,
        },
        "model_b": {
            "type": res_b.model_type,
            "expr": str(res_b.spec.sympy_expr),
            "active_edges": res_b.spec.active_edges,
            "omitted_terms": res_b.spec.omitted_terms,
            "converged_all": all(o.diagnostics["converged"] for o in res_b.outputs),
            "mean_continuity_residual": float(np.mean([o.diagnostics["continuity_residual"] for o in res_b.outputs])),
            "mean_force_residual": float(np.mean([o.diagnostics["force_equilibrium_residual"] for o in res_b.outputs])),
            "runtime_s": res_b.runtime_s,
        },
        "discrepancy_b_vs_a": {
            "current_id_nrmse": _nrmse(id_b, id_a),
            "theta_field_nrmse": _nrmse(th_b, th_a),
            "sigma_h_field_nrmse": _nrmse(sh_b, sh_a),
            "phi_field_nrmse": _nrmse(phi_b, phi_a),
            "max_abs_id_diff": float(np.max(np.abs(id_b - id_a))),
        },
        "res_a": res_a,
        "res_b": res_b,
    }
