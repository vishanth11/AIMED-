"""Module 1.2: Selectable ground-truth electro-thermo-mechanical coupling library (FULL vs BASELINE)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable
import sympy as sp
import torch


@dataclass(frozen=True)
class PlantedCouplingSpec:
    """Metadata and callable pair (FULL vs BASELINE) for a planted coupling law."""

    name: str
    sympy_expr: sp.Expr
    true_coeffs: dict[str, float]
    sic_justification: str
    mu_fn: Callable[[torch.Tensor, torch.Tensor, torch.Tensor], torch.Tensor]
    k_fn: Callable[[torch.Tensor], torch.Tensor]


def get_planted_coupling(
    name: str = "linear_interaction",
    mode: str = "FULL",
    a1: float = -0.45,
    a2: float = 0.35,
    a3: float = -0.12,
    gamma: float = 1.8,
    kappa: float = 1.1,
) -> PlantedCouplingSpec:
    """Return a FULL (planted coupling) or BASELINE (constant/un-coupled) specification."""
    theta_sym, s_sym = sp.symbols("theta sigma")

    if mode.upper() == "BASELINE":
        # Baseline removes temperature/stress coupling (constant reference mobility and k0)
        return PlantedCouplingSpec(
            name=f"{name}_BASELINE",
            sympy_expr=sp.Integer(1),
            true_coeffs={},
            sic_justification="Constant reference baseline (coupling removed).",
            mu_fn=lambda th, sh, em: torch.ones_like(th),
            k_fn=lambda th: torch.ones_like(th),
        )

    if name == "linear_interaction":
        expr = sp.Integer(1) + a1 * theta_sym + a2 * s_sym + a3 * theta_sym * s_sym
        just = (
            "Illustrative Taylor-like SiC mobility perturbation: a1*theta captures acoustic/optical "
            "phonon scattering roll-off; a2*s captures hydrostatic piezoresistive effective-mass/valley "
            "shift; a3*theta*s captures thermo-mechanical cross-coupling."
        )
        mu_fn = lambda th, sh, em: torch.clamp(1.0 + a1 * th + a2 * sh + a3 * th * sh, min=0.05)
        k_fn = lambda th: torch.ones_like(th)
        coeffs = {"1": 1.0, "theta": a1, "sigma": a2, "theta*sigma": a3}
    elif name == "temp_power":
        expr = (sp.Integer(1) + theta_sym) ** (-gamma)
        just = (
            "Standard 4H-SiC lattice-scattering power law mu(T) = mu0*(T/T0)^(-gamma), "
            "with gamma ~ 1.6-2.2 for bulk/drift electrons."
        )
        mu_fn = lambda th, sh, em: torch.pow(torch.clamp(1.0 + th, min=0.25), -gamma)
        k_fn = lambda th: torch.ones_like(th)
        coeffs = {"gamma": gamma}
    elif name == "thermal_k":
        expr = (sp.Integer(1) + theta_sym) ** (-kappa)
        just = (
            "4H-SiC phonon-phonon Umklapp thermal conductivity roll-off k(T) = k0*(T/T0)^(-kappa), "
            "with kappa ~ 1.0-1.3 near 300-600 K."
        )
        mu_fn = lambda th, sh, em: torch.pow(torch.clamp(1.0 + th, min=0.25), -gamma)
        k_fn = lambda th: torch.pow(torch.clamp(1.0 + th, min=0.25), -kappa)
        coeffs = {"gamma": gamma, "kappa": kappa}
    elif name == "combined_sic":
        expr = (sp.Integer(1) + theta_sym) ** (-gamma) * (sp.Integer(1) + a2 * s_sym + a3 * theta_sym * s_sym)
        just = (
            "Combined 4H-SiC phonon power-law mobility modulated by hydrostatic stress and "
            "thermo-mechanical interaction, paired with temperature-dependent thermal conductivity k(T)."
        )
        mu_fn = lambda th, sh, em: torch.clamp(
            torch.pow(torch.clamp(1.0 + th, min=0.25), -gamma) * (1.0 + a2 * sh + a3 * th * sh),
            min=0.05,
        )
        k_fn = lambda th: torch.pow(torch.clamp(1.0 + th, min=0.25), -kappa)
        coeffs = {"gamma": gamma, "a2": a2, "a3": a3, "kappa": kappa}
    else:
        raise ValueError(f"Unknown coupling name: {name}")

    return PlantedCouplingSpec(
        name=name,
        sympy_expr=expr,
        true_coeffs=coeffs,
        sic_justification=just,
        mu_fn=mu_fn,
        k_fn=k_fn,
    )
