"""Service boundary translating UserDeviceDesign objects via typed config builder and SolverAdapterRegistry."""

from __future__ import annotations

from typing import Any

from .config_builder import SimulationConfigSpec, build_simulation_config
from .solver_registry import SolverAdapterRegistry, compute_device_capabilities


class SimulationBridgeService:
    """Translates validated designs into typed AIMED solver configs and enforces preflight gates."""

    def __init__(self, material_service: Any, physics_service: Any, design_repo: Any = None) -> None:
        self.materials = material_service
        self.physics = physics_service
        self.design_repo = design_repo
        self.registry = SolverAdapterRegistry()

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

        adapter = self.registry.get_adapter(design)
        cap_info = compute_device_capabilities(design)
        if not cap_info["capabilities"]["solver_adapter_implemented"]:
            errors.append(f"[SOLVER] {cap_info['domain_note']}")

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

        if not errors:
            val = adapter.validate_design(design, self.materials, self.physics)
            if not val["valid"]:
                errors.extend(f"[SOLVER] {e}" for e in val["errors"])

        phys_rep = self.physics.check_compatibility(design)
        if phys_rep["unimplemented_modules"]:
            warnings.append(
                f"Optional/unimplemented modules ({phys_rep['unimplemented_modules']}) will be omitted by reduced 2D drift-conduction solver."
            )

        return {"ready": len(errors) == 0, "errors": errors, "warnings": warnings}

    def build_config_spec(
        self,
        design: dict[str, Any],
        experiment_config: dict[str, Any] | None = None,
    ) -> SimulationConfigSpec:
        adapter = self.registry.get_adapter(design)
        return adapter.build_configuration(design, experiment_config or {}, self.materials, self.physics)

    def build_aimed_config(self, design: dict[str, Any]) -> dict[str, Any]:
        """Backward-compatible wrapper returning raw AIMED dict."""
        return self.build_config_spec(design).aimed_cfg

    def execute_simulation(
        self,
        design: dict[str, Any],
        readiness_report: dict[str, Any],
        model_type: str = "FULL",
        vds_V: float = 10.0,
        vgs_V: float = 12.0,
        tamb_K: float = 300.0,
        top_traction_MPa: float | None = None,
        side_mode: str | None = None,
        compare_with_baseline: bool = False,
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        """Run validated design through SolverAdapterRegistry, record ExperimentRecord, and return field outputs."""
        if not readiness_report["readiness"]["solver_ready"]:
            raise ValueError("Design failed solver_ready preflight; simulation blocked.")

        adapter = self.registry.get_adapter(design)
        exp_cfg: dict[str, Any] = {
            "model_type": model_type,
            "vds_V": float(vds_V),
            "vgs_V": float(vgs_V),
            "tamb_K": float(tamb_K),
        }
        if top_traction_MPa is not None:
            exp_cfg["top_traction_MPa"] = float(top_traction_MPa)
        if side_mode is not None:
            exp_cfg["side_mode"] = str(side_mode)

        spec = adapter.build_configuration(design, exp_cfg, self.materials, self.physics)
        payload = adapter.run(spec, compare_with_baseline=compare_with_baseline)

        if self.design_repo is not None:
            exp_rec = self.design_repo.save_experiment_record({
                "owner_id": owner_id or design.get("owner_id", "demo_user"),
                "design_id": design["design_id"],
                "design_version": int(design.get("version", 1)),
                "model_type": payload["model_type"],
                "solver_adapter_id": adapter.adapter_id,
                "config_hash": spec.config_hash,
                "config": spec.to_record(),
                "result_summary": {
                    "run_id": payload["run_id"],
                    "final_current_id_nd": payload["final_current_id_nd"],
                    "peak_temperature_K": payload["peak_temperature_K"],
                    "max_abs_sigma_h_MPa": payload["max_abs_sigma_h_MPa"],
                    "diagnostics": payload["diagnostics"],
                    "model_a_vs_b_discrepancy": payload.get("model_a_vs_b_discrepancy"),
                },
            })
            payload["experiment_id"] = exp_rec["experiment_id"]

        return payload
