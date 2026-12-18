"""Configuration loading, execution profiles, and 4H-SiC nondimensionalization scales."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import yaml


PARAMETER_PROVENANCE: dict[str, str] = {
    "mu0_cm2_Vs": "literature_4H_SiC_300K",
    "gamma_T": "literature_4H_SiC_phonon_exponent",
    "E_sat_V_cm": "literature_4H_SiC_saturation_field",
    "k0_W_mK": "literature_4H_SiC_300K",
    "rho_kg_m3": "literature_4H_SiC",
    "cp_J_kgK": "literature_4H_SiC",
    "E_GPa": "literature_4H_SiC_isotropic_approx",
    "nu": "literature_4H_SiC_isotropic_approx",
    "alpha_1_K": "literature_4H_SiC_300K",
    "eps_r": "literature_4H_SiC_static_permittivity",
    "vth0_V": "assumed_benchmark_mosfet",
    "vth_temp_coeff_V_K": "assumed_benchmark_mosfet",
    "biot_heatsink": "assumed_benchmark_bc",
    "joule_scale": "assumed_benchmark_coupling_scale",
    "a1": "synthetic_planted_coefficient",
    "a2": "synthetic_planted_coefficient",
    "a3": "synthetic_planted_coefficient",
}


@dataclass(frozen=True)
class SiCScales:
    """Reference physical scales for nondimensionalizing the 2D SiC MOSFET PDEs."""

    L0_m: float
    T0_K: float
    V0_V: float
    sigma0_Pa: float
    mu0_m2_Vs: float
    k0_W_mK: float
    tau0_s: float
    lambda_nd: float
    shear_nd: float
    alpha_th_nd: float
    E_sat_nd: float
    joule_scale: float
    eps_r: float
    u0_m: float


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load YAML configuration for AIMED."""
    if path is None:
        path = Path(__file__).resolve().parents[2] / "configs" / "aimed.yaml"
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def apply_profile(cfg: dict[str, Any], profile: str = "quick") -> dict[str, Any]:
    """Return a deep copy of cfg with solver/experiment settings from profiles.<profile> applied."""
    out = copy.deepcopy(cfg)
    prof = out.get("profiles", {}).get(profile)
    if prof is None:
        raise ValueError(f"Unknown execution profile: {profile!r}")
    for key in ("nx", "ny", "steps", "picard_iters"):
        if key in prof:
            out["solver"][key] = int(prof[key])
    out["active_profile"] = profile
    return out


def compute_scales(cfg: dict[str, Any]) -> SiCScales:
    """Compute dimensionless Lamé, thermal strain, displacement, and time scales from 4H-SiC constants."""
    dev = cfg["device"]
    mat = cfg["material_sic"]
    sol = cfg["solver"]

    L0_m = float(dev["ly_um"]) * 1e-6
    T0_K = float(dev["T0_K"])
    V0_V = float(dev["V0_V"])
    sigma0_Pa = float(dev["sigma0_MPa"]) * 1e6
    mu0_m2_Vs = float(mat["mu0_cm2_Vs"]) * 1e-4
    k0_W_mK = float(mat["k0_W_mK"])
    rho = float(mat["rho_kg_m3"])
    cp = float(mat["cp_J_kgK"])
    tau0_s = rho * cp * (L0_m ** 2) / k0_W_mK

    E_Pa = float(mat["E_GPa"]) * 1e9
    nu = float(mat["nu"])
    lam_Pa = E_Pa * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    G_Pa = E_Pa / (2.0 * (1.0 + nu))

    alpha_1_K = float(mat["alpha_1_K"])
    lambda_nd = lam_Pa / E_Pa
    shear_nd = G_Pa / E_Pa
    alpha_th_nd = (E_Pa / sigma0_Pa) * alpha_1_K * T0_K
    u0_m = L0_m * sigma0_Pa / E_Pa

    E_sat_V_m = float(mat["E_sat_V_cm"]) * 100.0
    E_sat_nd = E_sat_V_m * L0_m / V0_V

    return SiCScales(
        L0_m=L0_m,
        T0_K=T0_K,
        V0_V=V0_V,
        sigma0_Pa=sigma0_Pa,
        mu0_m2_Vs=mu0_m2_Vs,
        k0_W_mK=k0_W_mK,
        tau0_s=tau0_s,
        lambda_nd=lambda_nd,
        shear_nd=shear_nd,
        alpha_th_nd=alpha_th_nd,
        E_sat_nd=E_sat_nd,
        joule_scale=float(sol["joule_scale"]),
        eps_r=float(mat["eps_r"]),
        u0_m=u0_m,
    )
