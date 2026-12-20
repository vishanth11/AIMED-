"""Phase 5C (Work Package D): Unified synchronized electrical-thermal-mechanical measurement schema & registration."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
from typing import Any
import numpy as np

from .mechanical_reconstruction import CoordinateRegistration


def _opt_float(val: Any) -> float | None:
    """Parse optional float strictly; NEVER convert missing/blank to 0.0."""
    if val is None or val == "":
        return None
    if isinstance(val, str) and val.strip().lower() in ("none", "null", "na", "nan"):
        return None
    f = float(val)
    return f if math.isfinite(f) else None


@dataclass
class SynchronizedObservation:
    """Single synchronized multi-physics measurement record (nullable sensors; missing != zero)."""

    experiment_id: str
    specimen_id: str
    device_id: str
    dataset_id: str
    loading_cycle_id: str
    observation_id: str
    timestamp_s: float
    clock_source: str = "master_daq_pps"
    sampling_interval_s: float = 0.01
    sync_offset_s: float = 0.0
    acquisition_system: str = "smu_ir_dic_daq"
    # Electrical
    vds_V: float | None = None
    vgs_V: float | None = None
    id_A: float | None = None
    ig_A: float | None = None
    elec_uncertainty_A: float | None = None
    # Thermal
    tamb_K: float | None = None
    tdie_surface_K: float | None = None
    thermal_sensor_id: str | None = None
    thermal_sensor_pos_mm: tuple[float, float] | None = None
    temp_uncertainty_K: float | None = None
    # Mechanical
    applied_load_N: float | None = None
    displacement_um: float | None = None
    strain_xx: float | None = None
    strain_yy: float | None = None
    strain_xy: float | None = None
    independent_stress_MPa: float | None = None
    mech_sensor_pos_px: tuple[float, float] | None = None
    strain_uncertainty: float | None = None
    # Material, geometry & BCs
    material_id: str = "sic_4h"
    polytype: str = "4H-SiC"
    crystal_orientation: str = "c_axis_4deg_offcut"
    mechanical_bc: str = "free"
    clamping_config: str = "unclamped"
    electrical_bc: str = "kelvin_4wire"
    thermal_bc: str = "controlled_chuck"
    test_mode: str = "static"
    loading_direction: str = "unloaded"
    calibration_ref: str = "uncalibrated"
    # Reconstruction / registration provenance
    is_reconstructed: bool = False
    registered_thermal_um: tuple[float, float] | None = None
    registered_mech_um: tuple[float, float] | None = None
    registered_mech_nd: tuple[float, float] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def synchronize_and_register_observations(
    raw_rows: list[dict[str, Any]],
    registration: CoordinateRegistration | None = None,
    clock_offset_s: float = 0.0,
    max_gap_s: float = 5.0,
    interpolate_missing_thermal: bool = False,
) -> dict[str, Any]:
    """Align timestamps, detect gaps, map coordinates to device_um/solver_nd, and preserve missing vs zero."""
    reg = registration or CoordinateRegistration()
    sorted_rows = sorted(raw_rows, key=lambda r: float(r["timestamp_s"]))
    observations: list[SynchronizedObservation] = []
    missing_gaps: list[dict[str, Any]] = []
    missing_counts = {"electrical_id": 0, "thermal_tdie": 0, "mechanical_strain": 0, "displacement": 0}
    prev_t: float | None = None

    for idx, r in enumerate(sorted_rows):
        t_aligned = float(r["timestamp_s"]) + float(clock_offset_s)
        if prev_t is not None and (t_aligned - prev_t) > max_gap_s:
            missing_gaps.append({"index": idx, "from_s": prev_t, "to_s": t_aligned, "gap_s": t_aligned - prev_t})
        prev_t = t_aligned

        id_val = _opt_float(r.get("id_A"))
        tdie_val = _opt_float(r.get("tdie_surface_K"))
        exx_val = _opt_float(r.get("strain_xx"))
        disp_val = _opt_float(r.get("displacement_um"))
        if id_val is None:
            missing_counts["electrical_id"] += 1
        if tdie_val is None:
            missing_counts["thermal_tdie"] += 1
        if exx_val is None:
            missing_counts["mechanical_strain"] += 1
        if disp_val is None:
            missing_counts["displacement"] += 1

        th_mm = r.get("thermal_sensor_pos_mm")
        th_um = reg.fixture_mm_to_device_um(float(th_mm[0]), float(th_mm[1])) if th_mm else None
        px = r.get("mech_sensor_pos_px")
        m_um = reg.dic_to_device_um(float(px[0]), float(px[1])) if px else None
        m_nd = reg.device_um_to_solver_nd(*m_um) if m_um else None

        observations.append(
            SynchronizedObservation(
                experiment_id=str(r.get("experiment_id", "exp_unknown")),
                specimen_id=str(r.get("specimen_id", "spec_unknown")),
                device_id=str(r.get("device_id", "dev_unknown")),
                dataset_id=str(r.get("dataset_id", "campaign_unknown")),
                loading_cycle_id=str(r.get("loading_cycle_id", "cycle_0")),
                observation_id=str(r.get("observation_id", f"obs_{idx}")),
                timestamp_s=t_aligned,
                clock_source=str(r.get("clock_source", "master_daq_pps")),
                sampling_interval_s=float(r.get("sampling_interval_s", 0.01)),
                sync_offset_s=float(clock_offset_s),
                vds_V=_opt_float(r.get("vds_V")),
                vgs_V=_opt_float(r.get("vgs_V")),
                id_A=id_val,
                ig_A=_opt_float(r.get("ig_A")),
                elec_uncertainty_A=_opt_float(r.get("elec_uncertainty_A")),
                tamb_K=_opt_float(r.get("tamb_K")),
                tdie_surface_K=tdie_val,
                thermal_sensor_id=r.get("thermal_sensor_id"),
                thermal_sensor_pos_mm=tuple(th_mm) if th_mm else None,
                temp_uncertainty_K=_opt_float(r.get("temp_uncertainty_K")),
                applied_load_N=_opt_float(r.get("applied_load_N")),
                displacement_um=disp_val,
                strain_xx=exx_val,
                strain_yy=_opt_float(r.get("strain_yy")),
                strain_xy=_opt_float(r.get("strain_xy")),
                independent_stress_MPa=_opt_float(r.get("independent_stress_MPa")),
                mech_sensor_pos_px=tuple(px) if px else None,
                strain_uncertainty=_opt_float(r.get("strain_uncertainty")),
                material_id=str(r.get("material_id", "sic_4h")),
                polytype=str(r.get("polytype", "4H-SiC")),
                crystal_orientation=str(r.get("crystal_orientation", "c_axis_4deg_offcut")),
                mechanical_bc=str(r.get("mechanical_bc", "free")),
                clamping_config=str(r.get("clamping_config", "unclamped")),
                electrical_bc=str(r.get("electrical_bc", "kelvin_4wire")),
                thermal_bc=str(r.get("thermal_bc", "controlled_chuck")),
                test_mode=str(r.get("test_mode", "static")),
                loading_direction=str(r.get("loading_direction", "unloaded")),
                calibration_ref=str(r.get("calibration_ref", "uncalibrated")),
                is_reconstructed=False,
                registered_thermal_um=th_um,
                registered_mech_um=m_um,
                registered_mech_nd=m_nd,
            )
        )

    # Optional explicitly tagged linear interpolation for thermal channel (never fills missing mechanical!)
    if interpolate_missing_thermal and len(observations) >= 2:
        valid_t = [(o.timestamp_s, o.tdie_surface_K) for o in observations if o.tdie_surface_K is not None]
        if len(valid_t) >= 2:
            ts_v, ys_v = zip(*valid_t)
            for o in observations:
                if o.tdie_surface_K is None and ts_v[0] <= o.timestamp_s <= ts_v[-1]:
                    o.tdie_surface_K = float(np.interp(o.timestamp_s, ts_v, ys_v))
                    o.is_reconstructed = True

    canonical = json.dumps([o.to_dict() for o in observations], sort_keys=True)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    return {
        "n_observations": len(observations),
        "missing_counts": missing_counts,
        "missing_gaps": missing_gaps,
        "registration": reg.to_metadata(),
        "data_sha256": digest,
        "observations": [o.to_dict() for o in observations],
    }
