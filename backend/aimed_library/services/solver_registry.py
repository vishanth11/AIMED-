"""Modular DeviceSolverAdapter registry and 11-layer capability matrix for all 36 catalog devices."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
from uuid import uuid4

import numpy as np

from aimed.data import OperatingCondition
from aimed.models import compare_model_a_vs_b, run_simulation
from aimed.simulator import SiCMOSFETSimulator

from .config_builder import SimulationConfigSpec, build_simulation_config


PHYSICS_FAMILY_NOTES: dict[str, str] = {
    "sic_planar_mosfet": "Active 2D PyTorch drift-conduction + transient Joule thermal + plane-strain thermoelastic solver.",
    "sic_vertical_mosfet": "Requires vertical JFET/drift pillar geometry mapper (not yet integrated in SiC solver adapter).",
    "planar_mosfet": "Requires calibrated Si drift-diffusion/Mobility model parameters (roadmap priority #2).",
    "trench_mosfet": "Requires non-planar recessed trench gate mesh (roadmap priority #3).",
    "pin_diode": "Requires ambipolar bipolar electron-hole continuity solver (roadmap priority #5).",
    "schottky_diode": "Requires thermionic-emission Schottky boundary solver (roadmap priority #6).",
    "igbt": "Requires bipolar conductivity-modulation collector injection model (roadmap priority #7).",
    "gan_hemt": "Requires piezoelectric polarization 2DEG sheet charge model (roadmap priority #8).",
    "finfet": "Requires 3D multi-gate electrostatic quantum-confinement physics (roadmap priority #9).",
    "gaa_nanosheet": "Requires 3D nanosheet ballistic/quantum-corrected transport (roadmap priority #10).",
    "stt_mram_mtj": "Requires Landau-Lifshitz-Gilbert spin-torque & magnetic tunnel physics (separate domain module).",
    "reram_cell": "Requires ionic oxygen-vacancy migration & filament kinetics (separate domain module).",
    "feram_mfm": "Requires Landau-Khalatnikov ferroelectric polarization switching (separate domain module).",
}


def compute_device_capabilities(
    entry: dict[str, Any],
    readiness: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute all 11 independent capability booleans without flattening into one global flag."""
    tpl_id = entry.get("architecture_template_id") or entry.get("id") or ""
    level = entry.get("design_level", "device")
    category = entry.get("category", "")
    is_sic_mosfet = tpl_id == "sic_planar_mosfet" and level == "device"
    rdy = readiness or {}

    if "mram" in tpl_id or "mtj" in tpl_id:
        domain_note = PHYSICS_FAMILY_NOTES["stt_mram_mtj"]
    elif "reram" in tpl_id:
        domain_note = PHYSICS_FAMILY_NOTES["reram_cell"]
    elif "feram" in tpl_id:
        domain_note = PHYSICS_FAMILY_NOTES["feram_mfm"]
    elif "chip" in level or "integration" in category:
        domain_note = "Chip/package floorplan architecture; requires system thermal network, never 2D device PDE solver."
    else:
        domain_note = PHYSICS_FAMILY_NOTES.get(
            tpl_id,
            f"Architecture {tpl_id!r} requires a dedicated {category.replace('_', ' ')} physics adapter.",
        )

    capabilities = {
        "documented": bool(entry.get("sources") or entry.get("operating_principle") or entry.get("physics_modules") or entry.get("physics_selection")),
        "geometry_editable": True,
        "materials_configurable": len(entry.get("material_slots", [])) > 0 or len(entry.get("regions", [])) > 0,
        "physics_defined": len(entry.get("physics_modules", entry.get("physics_selection", []))) > 0,
        "boundary_conditions_configurable": level == "device",
        "import_supported": True,  # Modular staged importer active (SVG/raster/Gmsh ASCII active; CAD/GDS reports unavailable honestly)
        "mesh_supported": is_sic_mosfet,
        "solver_adapter_implemented": is_sic_mosfet,
        "numerically_verified": bool(rdy.get("numerically_verified", False)) if rdy else is_sic_mosfet,
        "experimentally_validated": bool(rdy.get("experimentally_validated", False)),
        "equation_discovery_supported": is_sic_mosfet,
    }
    return {
        "template_id": tpl_id,
        "design_level": level,
        "capabilities": capabilities,
        "solver_adapter_id": "aimed_2d_sic_mosfet_v1" if is_sic_mosfet else None,
        "domain_note": domain_note,
    }


class DeviceSolverAdapter(ABC):
    """Modular solver adapter contract separating architecture physics from generic REST endpoints."""

    adapter_id: str = "abstract_adapter"

    @abstractmethod
    def supports(self, design: dict[str, Any]) -> bool:
        raise NotImplementedError

    @abstractmethod
    def validate_design(self, design: dict[str, Any], material_service: Any, physics_service: Any) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def build_configuration(
        self,
        design: dict[str, Any],
        experiment_config: dict[str, Any],
        material_service: Any,
        physics_service: Any,
    ) -> SimulationConfigSpec:
        raise NotImplementedError

    @abstractmethod
    def run(self, config_spec: SimulationConfigSpec, compare_with_baseline: bool = False) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def validate_results(self, results: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class SiCPlanarMOSFETSolverAdapter(DeviceSolverAdapter):
    """Verified 2D electro-thermo-mechanical adapter for 4H-SiC planar MOSFETs."""

    adapter_id = "aimed_2d_sic_mosfet_v1"

    def supports(self, design: dict[str, Any]) -> bool:
        return design.get("design_level") == "device" and design.get("architecture_template_id") == "sic_planar_mosfet"

    def validate_design(self, design: dict[str, Any], material_service: Any, physics_service: Any) -> dict[str, Any]:
        try:
            spec = build_simulation_config(
                design,
                {"model_type": "FULL"},
                solver_capabilities={"solver_adapter_implemented": True},
                material_service=material_service,
                physics_service=physics_service,
            )
            return {"valid": True, "errors": [], "config_hash": spec.config_hash}
        except ValueError as exc:
            return {"valid": False, "errors": [str(exc)], "config_hash": None}

    def build_configuration(
        self,
        design: dict[str, Any],
        experiment_config: dict[str, Any],
        material_service: Any,
        physics_service: Any,
    ) -> SimulationConfigSpec:
        caps = compute_device_capabilities(design)["capabilities"]
        return build_simulation_config(
            design,
            experiment_config,
            solver_capabilities=caps,
            material_service=material_service,
            physics_service=physics_service,
        )

    def run(self, config_spec: SimulationConfigSpec, compare_with_baseline: bool = False) -> dict[str, Any]:
        cfg = config_spec.aimed_cfg
        bcs = config_spec.resolved_boundary_conditions
        cond = OperatingCondition(
            vds_V=float(bcs["vds_V"]),
            vgs_V=float(bcs["vgs_V"]),
            tamb_K=float(bcs["tamb_K"]),
            side_mode=str(bcs["mechanical_side_mode"]),
            top_traction_MPa=float(bcs["top_traction_MPa"]),
        )
        res = run_simulation(config_spec.model_type, [cond], cfg)
        out = res.outputs[0]

        sim = SiCMOSFETSimulator(cfg)
        ny, nx = sim.ny, sim.nx
        lx_um = float(cfg["device"]["lx_um"])
        ly_um = float(cfg["device"]["ly_um"])
        x_coords_um = np.linspace(0.0, lx_um, nx).tolist()
        y_coords_um = np.linspace(0.0, ly_um, ny).tolist()
        region_map = [[1 if bool(sim.channel_region[j, i].item()) else 0 for i in range(nx)] for j in range(ny)]
        region_legend = {0: "n_drift", 1: "channel"}

        steps = len(out.current_id)
        end_time_nd = float(cfg["solver"]["end_time_nd"])
        time_nd = [end_time_nd * (k + 1) / steps for k in range(steps)]
        fields = [
            [
                out.jx[k].detach().cpu().tolist(),
                out.theta[k].detach().cpu().tolist(),
                out.sigma_h[k].detach().cpu().tolist(),
            ]
            for k in range(steps)
        ]

        run_id = f"sim-{uuid4().hex[:12]}"
        payload: dict[str, Any] = {
            "run_id": run_id,
            "design_id": config_spec.design_id,
            "design_version": config_spec.design_version,
            "solver_adapter_id": self.adapter_id,
            "config_hash": config_spec.config_hash,
            "model_type": res.model_type,
            "sympy_expr": str(res.spec.sympy_expr),
            "supported_geometry_um": config_spec.supported_geometry_um,
            "resolved_doping_cm3": config_spec.resolved_doping_cm3,
            "resolved_boundary_conditions": bcs,
            "unsupported_features_notes": config_spec.unsupported_features_notes,
            "mesh_metadata": {"nx": nx, "ny": ny, "steps": steps, "coordinate_units": "um"},
            "x_coords_um": x_coords_um,
            "y_coords_um": y_coords_um,
            "time_nd": time_nd,
            "region_map": region_map,
            "region_legend": region_legend,
            "field_names": ["current_density_jx", "temperature_rise_theta", "hydrostatic_stress_sigma_h"],
            "fields": fields,
            "units": {
                "x_coords_um": "um",
                "y_coords_um": "um",
                "time_nd": "dimensionless",
                "current_id_nd": "dimensionless",
                "temperature_K": "K",
                "sigma_h_MPa": "MPa",
                "fields": "dimensionless (jx, theta=(T-T0)/T0, sigma_h/sigma0)",
            },
            "final_current_id_nd": float(out.current_id[-1].item()),
            "peak_temperature_K": float(out.theta[-1].max().item() * cfg["device"]["T0_K"] + cfg["device"]["T0_K"]),
            "max_abs_sigma_h_MPa": float(out.sigma_h[-1].abs().max().item() * cfg["device"]["sigma0_MPa"]),
            "diagnostics": out.diagnostics,
            "boundary_residuals": out.boundary_residuals,
            "runtime_s": res.runtime_s,
        }
        if compare_with_baseline:
            cmp_ab = compare_model_a_vs_b(cfg, model_b_type="BASELINE", conditions=[cond])
            payload["model_a_vs_b_discrepancy"] = cmp_ab["discrepancy_b_vs_a"]
            payload["model_a_vs_b_fair_comparison"] = bool(cmp_ab.get("fair_comparison_verified", True))
        return payload

    def validate_results(self, results: dict[str, Any]) -> dict[str, Any]:
        diag = results.get("diagnostics", {})
        ok = bool(diag.get("converged", False)) and results.get("x_coords_um") and results.get("fields")
        return {"valid": bool(ok), "converged": bool(diag.get("converged", False))}


class UnsupportedDeviceSolverAdapter(DeviceSolverAdapter):
    """Honest fallback adapter blocking unsupported architectures cleanly."""

    adapter_id = "unsupported_architecture_adapter"

    def supports(self, design: dict[str, Any]) -> bool:
        return True

    def validate_design(self, design: dict[str, Any], material_service: Any, physics_service: Any) -> dict[str, Any]:
        cap = compute_device_capabilities(design)
        return {"valid": False, "errors": [cap["domain_note"]], "config_hash": None}

    def build_configuration(self, design: dict[str, Any], experiment_config: dict[str, Any], material_service: Any, physics_service: Any) -> SimulationConfigSpec:
        cap = compute_device_capabilities(design)
        raise ValueError(cap["domain_note"])

    def run(self, config_spec: SimulationConfigSpec, compare_with_baseline: bool = False) -> dict[str, Any]:
        raise ValueError("Unsupported device solver adapter cannot execute PDE simulations.")

    def validate_results(self, results: dict[str, Any]) -> dict[str, Any]:
        return {"valid": False, "converged": False}


class SolverAdapterRegistry:
    """Dispatches designs to verified device solver adapters or honest unsupported handlers."""

    def __init__(self) -> None:
        self._adapters: list[DeviceSolverAdapter] = [SiCPlanarMOSFETSolverAdapter()]
        self._fallback = UnsupportedDeviceSolverAdapter()

    def get_adapter(self, design: dict[str, Any]) -> DeviceSolverAdapter:
        for adapter in self._adapters:
            if adapter.supports(design):
                return adapter
        return self._fallback
