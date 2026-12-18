"""Service boundary bridging validated UserDeviceDesign objects to the existing AIMED solver."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from aimed.config import load_config
from aimed.data import OperatingCondition
from aimed.models import compare_model_a_vs_b, run_simulation


class SimulationBridgeService:
    """Translates a validated SiC MOSFET design into AIMED simulator config and enforces preflight gates."""

    def __init__(self, material_service: Any, physics_service: Any) -> None:
        self.materials = material_service
        self.physics = physics_service

    def preflight(
        self,
        design: dict[str, Any],
        geometry_ready: bool,
        materials_ready: bool,
        physics_configured: bool,
        boundary_conditions_ready: bool,
        mesh_ready: bool,
    ) -> dict[str, Any]:
        errors: list[str] = []
        warnings: list[str] = []

        tpl = design.get("architecture_template_id")
        level = design.get("design_level")
        if level == "chip":
            errors.append("[SOLVER] Chip floorplan designs cannot be submitted to the 2D semiconductor device solver.")
        elif tpl != "sic_planar_mosfet":
            errors.append(f"[SOLVER] No compatible AIMED 2D solver adapter exists for template {tpl!r}; only 'sic_planar_mosfet' is currently integrated.")

        if not geometry_ready:
            errors.append("[SOLVER] Preflight blocked: geometry is not ready.")
        if not materials_ready:
            errors.append("[SOLVER] Preflight blocked: required material properties/assignments are missing.")
        if not physics_configured:
            errors.append("[SOLVER] Preflight blocked: physics compatibility checks did not pass.")
        if not boundary_conditions_ready:
            errors.append("[SOLVER] Preflight blocked: boundary conditions are incomplete.")
        if not mesh_ready:
            errors.append("[SOLVER] Preflight blocked: mesh is not generated.")

        phys_rep = self.physics.check_compatibility(design)
        if phys_rep["unimplemented_modules"]:
            warnings.append(
                f"Optional/unimplemented modules ({phys_rep['unimplemented_modules']}) will be omitted by reduced 2D drift-conduction solver."
            )

        return {"ready": len(errors) == 0, "errors": errors, "warnings": warnings}

    def build_aimed_config(self, design: dict[str, Any]) -> dict[str, Any]:
        """Build an AIMED YAML-compatible solver configuration strictly from design parameters & materials."""
        cfg = deepcopy(load_config())
        params = design.get("geometry", {}).get("parameters", {})
        cell_pitch = params.get("cell_pitch_um")
        drift_thick = params.get("drift_thickness_um")
        gate_len = params.get("gate_length_um")
        drift_dop = params.get("drift_doping_cm3")

        if cell_pitch is None or drift_thick is None:
            raise ValueError("Cannot build simulator config: cell_pitch_um and drift_thickness_um are required.")

        cfg["device"]["lx_um"] = float(cell_pitch)
        cfg["device"]["ly_um"] = float(drift_thick)
        if gate_len is not None:
            cfg["device"]["channel_width_frac"] = max(0.15, min(0.85, float(gate_len) / float(cell_pitch)))
        if drift_dop is not None:
            cfg["device"]["drift_dop_cm3"] = float(drift_dop)

        # Lookup 4H-SiC semiconductor properties from MaterialService (must exist!)
        semi_reg = next((r for r in design.get("regions", []) if r["region_id"] in ("n_drift", "channel")), None)
        if semi_reg and semi_reg.get("material_id"):
            mid = semi_reg["material_id"]
            mu = self.materials.lookup_property_value(mid, "electron_mobility", 300.0)
            k = self.materials.lookup_property_value(mid, "thermal_conductivity", 300.0)
            eps = self.materials.lookup_property_value(mid, "permittivity", 300.0)
            if not (mu["available"] and k["available"] and eps["available"]):
                raise ValueError(f"Missing required properties on {mid!r} for simulation.")
            cfg["material_sic"]["mu0_cm2_Vs"] = float(mu["value"])
            cfg["material_sic"]["k0_W_mK"] = float(k["value"])
            cfg["material_sic"]["eps_r"] = float(eps["value"])

        mesh = design.get("mesh", {})
        cfg["solver"]["nx"] = int(mesh.get("nx", 9))
        cfg["solver"]["ny"] = int(mesh.get("ny", 9))
        cfg["solver"]["steps"] = int(mesh.get("steps", 3))
        cfg["solver"]["picard_iters"] = int(mesh.get("picard_iters", 2))

        bc = design.get("boundary_conditions", {})
        if "mechanical_side_mode" in bc:
            cfg["boundary_conditions"]["mechanical_side_mode"] = str(bc["mechanical_side_mode"])
        if "biot_heatsink" in bc:
            cfg["boundary_conditions"]["biot_heatsink"] = float(bc["biot_heatsink"])
        return cfg

    def execute_simulation(
        self,
        design: dict[str, Any],
        readiness_report: dict[str, Any],
        model_type: str = "FULL",
        vds_V: float = 10.0,
        vgs_V: float = 12.0,
        tamb_K: float = 300.0,
        compare_with_baseline: bool = False,
    ) -> dict[str, Any]:
        """Run existing AIMED Model A / Model B simulation only if solver_ready preflight passed."""
        if not readiness_report["readiness"]["solver_ready"]:
            raise ValueError("Design failed solver_ready preflight; simulation blocked.")

        cfg = self.build_aimed_config(design)
        bc = design.get("boundary_conditions", {})
        cond = OperatingCondition(
            vds_V=float(vds_V),
            vgs_V=float(vgs_V),
            tamb_K=float(tamb_K),
            side_mode=str(bc.get("mechanical_side_mode", "free")),
            top_traction_MPa=float(bc.get("top_traction_MPa", 0.0)),
        )
        res = run_simulation(model_type, [cond], cfg)
        out = res.outputs[0]
        payload: dict[str, Any] = {
            "design_id": design["design_id"],
            "model_type": res.model_type,
            "sympy_expr": str(res.spec.sympy_expr),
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
        return payload
