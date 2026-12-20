"""Typed configuration translator from validated UserDeviceDesign objects to AIMED 2D solver configs."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any

from aimed.config import load_config


ALLOWED_SIC_SIMULATION_REGIONS: frozenset[str] = frozenset({
    "source",
    "n_source",
    "p_body",
    "channel",
    "oxide",
    "gate",
    "n_drift",
    "substrate",
    "drain",
    "body_contact",
})


@dataclass(frozen=True)
class SimulationConfigSpec:
    """Validated, unit-explicit configuration bridging UserDeviceDesign to SiCMOSFETSimulator."""

    design_id: str
    design_version: int
    architecture_template_id: str
    model_type: str
    solver_adapter_id: str
    supported_geometry_um: dict[str, float]
    resolved_materials: dict[str, dict[str, Any]]
    resolved_doping_cm3: dict[str, float | None]
    resolved_boundary_conditions: dict[str, Any]
    unsupported_features_notes: list[str]
    aimed_cfg: dict[str, Any]
    config_hash: str

    def to_record(self) -> dict[str, Any]:
        payload = asdict(self)
        payload.pop("aimed_cfg", None)
        payload["solver_settings"] = self.aimed_cfg.get("solver", {})
        payload["device_scales"] = self.aimed_cfg.get("device", {})
        payload["material_sic"] = self.aimed_cfg.get("material_sic", {})
        return payload


def _canonical_hash(obj: Any) -> str:
    encoded = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_simulation_config(
    design: dict[str, Any],
    experiment_config: dict[str, Any] | None = None,
    solver_capabilities: dict[str, Any] | None = None,
    material_service: Any = None,
    physics_service: Any = None,
) -> SimulationConfigSpec:
    """Validate and translate an AIMED UserDeviceDesign into a reproducible 2D solver configuration."""
    exp = experiment_config or {}
    caps = solver_capabilities or {}

    if design.get("design_level") == "chip":
        raise ValueError("Unsupported architecture: chip floorplans cannot run inside the 2D semiconductor device PDE solver.")
    tpl = design.get("architecture_template_id")
    if tpl != "sic_planar_mosfet":
        raise ValueError(f"Unsupported architecture {tpl!r}: only 'sic_planar_mosfet' has a verified 2D PDE solver adapter.")
    if caps and not caps.get("solver_adapter_implemented", True):
        raise ValueError(f"Solver adapter disabled or unavailable for {tpl!r}.")

    bp = design.get("geometry_blueprint", {})
    coord_unit = bp.get("coordinate_space", {}).get("unit")
    if not bp.get("physical_scale_defined", False) or coord_unit == "normalized_coordinate":
        raise ValueError("Cannot build solver config from unscaled schematic geometry: set explicit micron scale first.")

    # Approach B guard: reject arbitrary custom regions or non-rectangular polygon topologies that the orthogonal FDM grid cannot mesh
    region_ids = {r.get("region_id", "") for r in design.get("regions", [])}
    unknown_regions = sorted(rid for rid in region_ids if rid and rid not in ALLOWED_SIC_SIMULATION_REGIONS)
    if unknown_regions:
        raise ValueError(
            f"Unsupported arbitrary geometry regions {unknown_regions} for fixed-topology SiCMOSFETSimulator. "
            "Remove custom regions outside the SiC planar MOSFET stack before solving."
        )
    polygon_shapes = [s.get("shape_id") for s in bp.get("shapes", []) if s.get("kind") == "polygon"]
    if polygon_shapes:
        raise ValueError(
            f"Unsupported arbitrary polygon shapes {polygon_shapes}: the 2D orthogonal finite-volume SiC solver currently supports rectangular parametric stacks only."
        )

    params = design.get("geometry", {}).get("parameters", {})
    cell_pitch = params.get("cell_pitch_um")
    drift_thick = params.get("drift_thickness_um")
    if cell_pitch is None or drift_thick is None or float(cell_pitch) <= 0 or float(drift_thick) <= 0:
        raise ValueError("Positive physical dimensions 'cell_pitch_um' and 'drift_thickness_um' are required.")

    gate_len = params.get("gate_length_um")
    p_body_depth = params.get("p_body_depth_um")
    oxide_nm = params.get("oxide_thickness_nm")
    drift_dop = params.get("drift_doping_cm3", params.get("drift_doping_cm^-3"))

    cfg = deepcopy(load_config())
    cfg["device"]["lx_um"] = float(cell_pitch)
    cfg["device"]["ly_um"] = float(drift_thick)
    ch_w_frac = float(cfg["device"]["channel_width_frac"])
    if gate_len is not None and float(gate_len) > 0:
        ch_w_frac = max(0.15, min(0.85, float(gate_len) / float(cell_pitch)))
        cfg["device"]["channel_width_frac"] = ch_w_frac

    ch_d_frac = float(cfg["device"]["channel_depth_frac"])
    if p_body_depth is not None and float(p_body_depth) > 0:
        ch_d_frac = max(0.05, min(0.45, float(p_body_depth) / float(drift_thick)))
        cfg["device"]["channel_depth_frac"] = ch_d_frac

    if drift_dop is not None and float(drift_dop) > 0:
        cfg["device"]["drift_dop_cm3"] = float(drift_dop)

    # Resolve assigned materials & provenance-checked SiC properties
    resolved_mats: dict[str, dict[str, Any]] = {}
    resolved_doping: dict[str, float | None] = {
        "drift_doping_cm3": float(drift_dop) if drift_dop is not None else float(cfg["device"]["drift_dop_cm3"]),
        "p_body_doping_cm3": params.get("p_body_doping_cm3"),
        "n_source_doping_cm3": params.get("n_source_doping_cm3"),
    }
    tamb_K = float(exp.get("tamb_K", 300.0))

    for reg in design.get("regions", []):
        rid = reg["region_id"]
        mid = reg.get("material_id")
        if not mid:
            raise ValueError(f"Region {rid!r} has no assigned material_id.")
        resolved_mats[rid] = {"material_id": mid, "role": reg.get("role")}

    if material_service is not None:
        semi_reg = next((r for r in design.get("regions", []) if r["region_id"] in ("n_drift", "channel")), None)
        if semi_reg is None or not semi_reg.get("material_id"):
            raise ValueError("Semiconductor region ('n_drift' or 'channel') lacks a material assignment.")
        mid = semi_reg["material_id"]
        mu = material_service.lookup_property_value(mid, "electron_mobility", tamb_K)
        k = material_service.lookup_property_value(mid, "thermal_conductivity", tamb_K)
        eps = material_service.lookup_property_value(mid, "permittivity", tamb_K)
        if not (mu["available"] and k["available"] and eps["available"]):
            raise ValueError(f"Missing required properties (electron_mobility/thermal_conductivity/permittivity) on {mid!r}.")
        cfg["material_sic"]["mu0_cm2_Vs"] = float(mu["value"])
        cfg["material_sic"]["k0_W_mK"] = float(k["value"])
        cfg["material_sic"]["eps_r"] = float(eps["value"])
        resolved_mats["_active_semiconductor_properties"] = {
            "material_id": mid,
            "temperature_K": tamb_K,
            "electron_mobility": {"value": float(mu["value"]), "unit": mu["unit"], "source": mu["source"]},
            "thermal_conductivity": {"value": float(k["value"]), "unit": k["unit"], "source": k["source"]},
            "permittivity": {"value": float(eps["value"]), "unit": eps["unit"], "source": eps["source"]},
        }

    if physics_service is not None:
        phys_rep = physics_service.check_compatibility(design)
        if not phys_rep["compatible"]:
            raise ValueError(f"Physics incompatibility: {'; '.join(phys_rep['errors'])}")

    mesh = design.get("mesh", {})
    nx = int(exp.get("nx", mesh.get("nx", cfg["solver"]["nx"])))
    ny = int(exp.get("ny", mesh.get("ny", cfg["solver"]["ny"])))
    steps = int(exp.get("steps", mesh.get("steps", 3)))
    picard_iters = int(exp.get("picard_iters", mesh.get("picard_iters", 2)))
    if nx < 7 or ny < 7:
        raise ValueError(f"Computational mesh too coarse ({nx}x{ny}); minimum 7x7 required.")
    cfg["solver"]["nx"] = nx
    cfg["solver"]["ny"] = ny
    cfg["solver"]["steps"] = steps
    cfg["solver"]["picard_iters"] = picard_iters

    bc = design.get("boundary_conditions", {})
    side_mode = str(exp.get("side_mode", bc.get("mechanical_side_mode", "free")))
    if side_mode not in ("free", "clamped"):
        raise ValueError(f"Invalid mechanical_side_mode {side_mode!r}; expected 'free' or 'clamped'.")
    biot = float(exp.get("biot_heatsink", bc.get("biot_heatsink", cfg["boundary_conditions"]["biot_heatsink"])))
    top_traction_MPa = float(exp.get("top_traction_MPa", bc.get("top_traction_MPa", 0.0)))
    cfg["boundary_conditions"]["mechanical_side_mode"] = side_mode
    cfg["boundary_conditions"]["biot_heatsink"] = biot
    cfg["boundary_conditions"]["top_traction_MPa"] = top_traction_MPa

    model_type = str(exp.get("model_type", "FULL")).upper()
    vds_V = float(exp.get("vds_V", 10.0))
    vgs_V = float(exp.get("vgs_V", 12.0))

    notes: list[str] = []
    if oxide_nm is not None:
        notes.append(f"oxide_thickness_nm={float(oxide_nm):g} nm recorded; gate oxide electrostatics are modeled implicitly via channel overdrive threshold vth0_V rather than meshed separately.")

    supported_geom_um = {
        "cell_pitch_um": float(cell_pitch),
        "drift_thickness_um": float(drift_thick),
        "gate_length_um": float(gate_len) if gate_len is not None else float(cell_pitch) * ch_w_frac,
        "p_body_depth_um": float(p_body_depth) if p_body_depth is not None else float(drift_thick) * ch_d_frac,
        "channel_width_frac": ch_w_frac,
        "channel_depth_frac": ch_d_frac,
    }
    if oxide_nm is not None:
        supported_geom_um["oxide_thickness_nm"] = float(oxide_nm)

    resolved_bcs = {
        "vds_V": vds_V,
        "vgs_V": vgs_V,
        "tamb_K": tamb_K,
        "mechanical_side_mode": side_mode,
        "top_traction_MPa": top_traction_MPa,
        "biot_heatsink": biot,
        "terminals": [{"terminal_id": t.get("terminal_id"), "boundary_condition": t.get("boundary_condition")} for t in design.get("terminals", [])],
    }

    hash_payload = {
        "design_id": design["design_id"],
        "design_version": int(design.get("version", 1)),
        "model_type": model_type,
        "supported_geometry_um": supported_geom_um,
        "resolved_materials": resolved_mats,
        "resolved_doping_cm3": resolved_doping,
        "resolved_bcs": resolved_bcs,
        "solver": cfg["solver"],
    }

    return SimulationConfigSpec(
        design_id=design["design_id"],
        design_version=int(design.get("version", 1)),
        architecture_template_id=tpl,
        model_type=model_type,
        solver_adapter_id="aimed_2d_sic_mosfet_v1",
        supported_geometry_um=supported_geom_um,
        resolved_materials=resolved_mats,
        resolved_doping_cm3=resolved_doping,
        resolved_boundary_conditions=resolved_bcs,
        unsupported_features_notes=notes,
        aimed_cfg=cfg,
        config_hash=_canonical_hash(hash_payload),
    )
