"""Module 1.3: Operating-condition sweeps, sensor placement, noise injection, and regime splits."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import numpy as np
import torch

from .couplings import PlantedCouplingSpec, get_planted_coupling
from .simulator import SiCMOSFETSimulator


@dataclass(frozen=True)
class OperatingCondition:
    """Single electro-thermo-mechanical operating point."""

    vds_V: float
    vgs_V: float
    tamb_K: float
    side_mode: str = "free"
    top_traction_MPa: float = 0.0


def build_operating_grid(include_mechanical_variants: bool = True) -> list[OperatingCondition]:
    """Generate operating conditions spanning low/mid/high voltage, ambient T, and mechanical loads."""
    conds: list[OperatingCondition] = []
    for vds in (4.0, 8.0, 12.0, 16.0):
        for tamb in (280.0, 320.0, 370.0):
            conds.append(OperatingCondition(vds_V=vds, vgs_V=12.0, tamb_K=tamb, side_mode="free", top_traction_MPa=0.0))
    if include_mechanical_variants:
        for vds in (6.0, 12.0):
            for tamb in (300.0, 350.0):
                conds.append(
                    OperatingCondition(vds_V=vds, vgs_V=12.0, tamb_K=tamb, side_mode="clamped", top_traction_MPa=40.0)
                )
    return conds


def select_sensor_coords(nx: int, ny: int, n_sensors: int = 4, layout: str = "spread") -> list[tuple[int, int]]:
    """Choose temperature sensor indices on the 2D SiC MOSFET grid."""
    if n_sensors < 1:
        raise ValueError("n_sensors must be >= 1")
    if layout == "top_only":
        xs = np.linspace(1, nx - 2, n_sensors, dtype=int)
        return [(ny - 1, int(x)) for x in xs]
    if layout == "channel_heavy":
        pts = [(ny - 1, 1), (ny - 1, max(2, nx // 4)), (ny - 2, max(2, nx // 3)), (ny // 2, nx // 2), (1, nx // 2)]
    else:  # spread
        pts = [
            (ny - 1, nx // 4),
            (ny - 1, (3 * nx) // 4),
            (ny // 2, nx // 2),
            (1, nx // 2),
            (ny // 3, nx // 4),
            ((2 * ny) // 3, (3 * nx) // 4),
        ]
    while len(pts) < n_sensors:
        idx = len(pts)
        pts.append((1 + (idx * 3) % (ny - 2), 1 + (idx * 5) % (nx - 2)))
    return pts[:n_sensors]


def generate_dataset(
    cfg: dict[str, Any],
    coupling_name: str = "linear_interaction",
    noise_level: float = 0.01,
    n_sensors: int = 4,
    layout: str = "spread",
    include_disp: bool = True,
    include_mechanical_variants: bool = True,
    seed: int | None = None,
) -> dict[str, Any]:
    """Simulate FULL model, add calibrated Gaussian noise, split by regime, and isolate internal fields."""
    rng = np.random.default_rng(cfg["seed"] if seed is None else seed)
    sim = SiCMOSFETSimulator(cfg)
    spec: PlantedCouplingSpec = get_planted_coupling(coupling_name, mode="FULL")
    sensors = select_sensor_coords(sim.nx, sim.ny, n_sensors=n_sensors, layout=layout)
    conds = build_operating_grid(include_mechanical_variants=include_mechanical_variants)

    clean_id, clean_ts, clean_disp = [], [], []
    fields_theta, fields_sigma_h, fields_emag, fields_phi = [], [], [], []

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
            clean_id.append(out.current_id.cpu().numpy())
            clean_ts.append(out.temp_sensors.cpu().numpy())
            clean_disp.append(out.surface_disp_y.cpu().numpy())
            fields_theta.append(out.theta.cpu().numpy())
            fields_sigma_h.append(out.sigma_h.cpu().numpy())
            fields_emag.append(out.e_mag.cpu().numpy())
            fields_phi.append(out.phi.cpu().numpy())

    id_arr = np.stack(clean_id)           # [N, steps]
    ts_arr = np.stack(clean_ts)           # [N, steps, n_sensors]
    disp_arr = np.stack(clean_disp)       # [N, steps, nx]

    # Channel-wise RMS scales computed on non-test conditions
    test_mask = np.array([c.vds_V >= 16.0 or c.tamb_K >= 370.0 for c in conds], dtype=bool)
    non_test_idx = np.where(~test_mask)[0]
    test_idx = np.where(test_mask)[0]

    perm = rng.permutation(non_test_idx)
    n_val = max(2, len(perm) // 4)
    val_idx = np.sort(perm[:n_val])
    train_idx = np.sort(perm[n_val:])

    id_scale = float(np.sqrt(np.mean(id_arr[train_idx] ** 2)) + 1e-8)
    ts_scale = float(np.sqrt(np.mean(ts_arr[train_idx] ** 2)) + 1e-8)
    disp_scale = float(np.sqrt(np.mean(disp_arr[train_idx] ** 2)) + 1e-8)

    obs_id = id_arr + rng.normal(0.0, noise_level * id_scale, size=id_arr.shape)
    obs_ts = ts_arr + rng.normal(0.0, noise_level * ts_scale, size=ts_arr.shape)
    obs_disp = (
        disp_arr + rng.normal(0.0, noise_level * disp_scale, size=disp_arr.shape)
        if include_disp
        else None
    )

    observables = {
        "conditions": conds,
        "sensors": sensors,
        "noise_level": float(noise_level),
        "train_idx": train_idx,
        "val_idx": val_idx,
        "test_idx": test_idx,
        "obs_id": obs_id,
        "obs_ts": obs_ts,
        "obs_disp": obs_disp,
        "scales": {"id": id_scale, "ts": ts_scale, "disp": disp_scale},
    }
    evaluation_only = {
        "spec": spec,
        "clean_id": id_arr,
        "clean_ts": ts_arr,
        "clean_disp": disp_arr,
        "theta": np.stack(fields_theta),
        "sigma_h": np.stack(fields_sigma_h),
        "e_mag": np.stack(fields_emag),
        "phi": np.stack(fields_phi),
    }
    return {"observables": observables, "evaluation_only": evaluation_only}


def generate_calibration_dataset(
    cfg: dict[str, Any],
    coupling_name: str = "linear_interaction",
    noise_level: float = 0.01,
    n_sensors: int = 4,
    layout: str = "spread",
    n_train: int = 10,
    n_cal: int = 20,
    seed: int | None = None,
) -> dict[str, Any]:
    """Generate expanded multi-regime dataset with strictly disjoint train / cal (n_cal>=20) / id_test / ood_test splits."""
    rng = np.random.default_rng(cfg["seed"] if seed is None else seed)
    sim = SiCMOSFETSimulator(cfg)
    spec: PlantedCouplingSpec = get_planted_coupling(coupling_name, mode="FULL")
    sensors = select_sensor_coords(sim.nx, sim.ny, n_sensors=n_sensors, layout=layout)

    conds: list[OperatingCondition] = []
    is_ood: list[bool] = []
    # Rich in-distribution domain spanning voltage, ambient T, free/clamped mechanical BCs
    for vds in (4.0, 6.0, 8.0, 10.0, 12.0, 14.0):
        for tamb in (285.0, 305.0, 325.0, 345.0):
            conds.append(OperatingCondition(vds_V=vds, vgs_V=12.0, tamb_K=tamb, side_mode="free", top_traction_MPa=0.0))
            is_ood.append(False)
    for vds in (5.0, 7.0, 9.0, 11.0, 13.0):
        for tamb in (295.0, 315.0, 335.0):
            conds.append(OperatingCondition(vds_V=vds, vgs_V=12.0, tamb_K=tamb, side_mode="clamped", top_traction_MPa=35.0))
            is_ood.append(False)
    # Out-of-distribution extrapolation regime (Vds >= 16 V or Tamb >= 370 K)
    for vds in (16.0, 18.0):
        for tamb in (370.0, 390.0):
            conds.append(OperatingCondition(vds_V=vds, vgs_V=12.0, tamb_K=tamb, side_mode="free", top_traction_MPa=0.0))
            is_ood.append(True)
            conds.append(OperatingCondition(vds_V=vds, vgs_V=12.0, tamb_K=tamb, side_mode="clamped", top_traction_MPa=45.0))
            is_ood.append(True)

    clean_id, clean_ts, clean_disp = [], [], []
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
            clean_id.append(out.current_id.cpu().numpy())
            clean_ts.append(out.temp_sensors.cpu().numpy())
            clean_disp.append(out.surface_disp_y.cpu().numpy())

    id_arr = np.stack(clean_id)
    ts_arr = np.stack(clean_ts)
    disp_arr = np.stack(clean_disp)

    in_dist_all = np.where(~np.asarray(is_ood, dtype=bool))[0]
    ood_idx = np.sort(np.where(np.asarray(is_ood, dtype=bool))[0])

    perm = rng.permutation(in_dist_all)
    n_train_eff = min(n_train, max(4, len(perm) - n_cal - 4))
    n_cal_eff = min(n_cal, max(2, len(perm) - n_train_eff - 2))
    train_idx = np.sort(perm[:n_train_eff])
    cal_idx = np.sort(perm[n_train_eff : n_train_eff + n_cal_eff])
    id_test_idx = np.sort(perm[n_train_eff + n_cal_eff :])

    assert set(train_idx).isdisjoint(set(cal_idx))
    assert set(train_idx).isdisjoint(set(id_test_idx))
    assert set(cal_idx).isdisjoint(set(id_test_idx))
    assert set(ood_idx).isdisjoint(set(train_idx) | set(cal_idx) | set(id_test_idx))

    id_scale = float(np.sqrt(np.mean(id_arr[train_idx] ** 2)) + 1e-8)
    ts_scale = float(np.sqrt(np.mean(ts_arr[train_idx] ** 2)) + 1e-8)
    disp_scale = float(np.sqrt(np.mean(disp_arr[train_idx] ** 2)) + 1e-8)

    obs_id = id_arr + rng.normal(0.0, noise_level * id_scale, size=id_arr.shape)
    obs_ts = ts_arr + rng.normal(0.0, noise_level * ts_scale, size=ts_arr.shape)
    obs_disp = disp_arr + rng.normal(0.0, noise_level * disp_scale, size=disp_arr.shape)

    return {
        "observables": {
            "conditions": conds,
            "sensors": sensors,
            "noise_level": float(noise_level),
            "train_idx": train_idx,
            "val_idx": cal_idx,
            "cal_idx": cal_idx,
            "id_test_idx": id_test_idx,
            "test_idx": ood_idx,
            "ood_test_idx": ood_idx,
            "obs_id": obs_id,
            "obs_ts": obs_ts,
            "obs_disp": obs_disp,
            "scales": {"id": id_scale, "ts": ts_scale, "disp": disp_scale},
        },
        "evaluation_only": {
            "spec": spec,
            "clean_id": id_arr,
            "clean_ts": ts_arr,
            "clean_disp": disp_arr,
        },
    }
