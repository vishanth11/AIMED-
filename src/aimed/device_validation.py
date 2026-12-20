"""Phase 3 Work Packages E & F:
Device parameter sensitivity, coordinate-field registration checks,
and reproducible benchmark runner for Fast / Research / Full Phase 3 execution profiles.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
import platform
import time
from typing import Any
import numpy as np
import torch

from .active_oed import build_candidate_pool, compare_design_policies, rank_candidate_experiments
from .closed_loop import run_closed_loop
from .config import apply_profile, load_config
from .data import OperatingCondition, generate_dataset
from .models import run_simulation
from .robustness import (
    evaluate_cross_method_benchmark,
    evaluate_good_fit_wrong_equation_suite,
    evaluate_noise_robustness_sweep,
    evaluate_sensor_sparsity_and_placement,
)
from .simulator import SiCMOSFETSimulator
from .uncertainty import run_phase3_calibration_benchmark
from .validation import ingest_real_measurements


def evaluate_device_parameter_sensitivity(cfg: dict[str, Any]) -> dict[str, Any]:
    """Compute dimensionless output sensitivity d(log Y)/d(log X) across geometry, material, doping, & BCs."""
    cond = OperatingCondition(vds_V=10.0, vgs_V=12.0, tamb_K=320.0, side_mode="free", top_traction_MPa=25.0)
    base_res = run_simulation("FULL", [cond], cfg).outputs[0]
    y_id = float(base_res.current_id[-1].item())
    y_th = float(base_res.theta[-1].max().item())
    y_sh = float(base_res.sigma_h[-1].abs().max().item())

    specs = [
        ("cell_pitch_um", ("device", "lx_um"), "geometry"),
        ("drift_thickness_um", ("device", "ly_um"), "geometry"),
        ("channel_width_frac", ("device", "channel_width_frac"), "geometry"),
        ("drift_doping_cm3", ("device", "drift_dop_cm3"), "doping"),
        ("electron_mobility", ("material_sic", "mu0_cm2_Vs"), "material"),
        ("thermal_conductivity", ("material_sic", "k0_W_mK"), "material"),
        ("biot_heatsink", ("boundary_conditions", "biot_heatsink"), "thermal_bc"),
    ]
    rows: list[dict[str, Any]] = []
    eps = 0.05
    for name, (sec, key), category in specs:
        c_p = deepcopy(cfg)
        c_m = deepcopy(cfg)
        v0 = float(cfg[sec][key])
        c_p[sec][key] = v0 * (1.0 + eps)
        c_m[sec][key] = v0 * (1.0 - eps)
        o_p = run_simulation("FULL", [cond], c_p).outputs[0]
        o_m = run_simulation("FULL", [cond], c_m).outputs[0]

        s_id = ((float(o_p.current_id[-1].item()) - float(o_m.current_id[-1].item())) / (2.0 * eps * max(abs(y_id), 1e-8)))
        s_th = ((float(o_p.theta[-1].max().item()) - float(o_m.theta[-1].max().item())) / (2.0 * eps * max(abs(y_th), 1e-8)))
        s_sh = ((float(o_p.sigma_h[-1].abs().max().item()) - float(o_m.sigma_h[-1].abs().max().item())) / (2.0 * eps * max(abs(y_sh), 1e-8)))
        rows.append({
            "parameter": name,
            "category": category,
            "baseline_value": v0,
            "norm_sens_current_id": float(s_id),
            "norm_sens_peak_theta": float(s_th),
            "norm_sens_peak_sigma_h": float(s_sh),
        })

    rows.sort(key=lambda r: abs(r["norm_sens_current_id"]), reverse=True)
    return {
        "note": "Normalized finite-difference sensitivity d(log Y)/d(log X) around nominal 4H-SiC operating point; local correlation != universal causality.",
        "baseline_observables": {"current_id_nd": y_id, "peak_theta_nd": y_th, "max_abs_sigma_h_nd": y_sh},
        "sensitivities": rows,
    }


def verify_field_coordinate_alignment(cfg: dict[str, Any]) -> dict[str, Any]:
    """Verify field tensor axes, micron coordinates, and channel/drift spatial registration."""
    sim = SiCMOSFETSimulator(cfg)
    cond = OperatingCondition(vds_V=10.0, vgs_V=12.0, tamb_K=300.0, side_mode="free", top_traction_MPa=0.0)
    out = run_simulation("FULL", [cond], cfg).outputs[0]

    lx_um = float(cfg["device"]["lx_um"])
    ly_um = float(cfg["device"]["ly_um"])
    ch_w_um = float(cfg["device"]["channel_width_frac"]) * lx_um
    ch_d_um = float(cfg["device"]["channel_depth_frac"]) * ly_um

    xs_um = sim.xx[0, :].detach().cpu().numpy() * ly_um
    ys_um = sim.yy[:, 0].detach().cpu().numpy() * ly_um
    ch_mask = sim.channel_region.detach().cpu().numpy()

    j_ch, i_ch = np.where(ch_mask)
    max_x_in_channel = float(xs_um[i_ch].max()) if i_ch.size else 0.0
    min_y_in_channel = float(ys_um[j_ch].min()) if j_ch.size else 0.0

    steps = int(cfg["solver"]["steps"])
    shape_ok = tuple(out.theta.shape) == (steps, sim.ny, sim.nx) and tuple(out.sigma_h.shape) == (steps, sim.ny, sim.nx)
    axes_monotonic = bool(np.all(np.diff(xs_um) > 0) and np.all(np.diff(ys_um) > 0))
    bounds_ok = max_x_in_channel <= ch_w_um + 1e-9 and min_y_in_channel >= (ly_um - ch_d_um) - 1e-9

    return {
        "valid": bool(shape_ok and axes_monotonic and bounds_ok),
        "field_shape": list(out.theta.shape),
        "x_range_um": [float(xs_um[0]), float(xs_um[-1])],
        "y_range_um": [float(ys_um[0]), float(ys_um[-1])],
        "channel_extent_um": {"max_x_um": max_x_in_channel, "expected_limit_um": ch_w_um, "min_y_um": min_y_in_channel, "expected_floor_um": ly_um - ch_d_um},
        "shape_ok": shape_ok,
        "axes_monotonic": axes_monotonic,
        "channel_bounds_ok": bounds_ok,
    }


def _generate_phase3_plots(report: dict[str, Any], plots_dir: Path) -> list[str]:
    plots_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []

    uq = report.get("work_package_a_uq", {})
    by_noise = uq.get("results_by_noise", {})
    if by_noise:
        first_key = next(iter(by_noise))
        lvl_map = by_noise[first_key]["in_distribution_normalized_conformal"]["levels"]
        ood_map = by_noise[first_key]["out_of_distribution_extrapolation"]["levels"]
        lvls = ["50", "80", "90", "95"]
        noms = [float(l) / 100.0 for l in lvls]
        emp_id = [lvl_map[l]["empirical_coverage"] for l in lvls]
        emp_ood = [ood_map[l]["empirical_coverage"] for l in lvls]
        widths_id = [lvl_map[l]["mean_width"] for l in lvls]

        fig, ax = plt.subplots(figsize=(6.2, 4.5))
        ax.plot([0.45, 1.0], [0.45, 1.0], "k--", label="Ideal calibration")
        ax.plot(noms, emp_id, "o-", label="ID exchangeable (split-conformal)")
        ax.plot(noms, emp_ood, "s-", label="OOD extrapolation (shift)")
        ax.set_xlabel("Nominal coverage level")
        ax.set_ylabel("Empirical coverage")
        ax.set_title(f"Reliability Diagram (noise={first_key}, n_cal={by_noise[first_key]['n_cal_conditions']})")
        ax.legend()
        ax.grid(True, alpha=0.3)
        p1 = plots_dir / "reliability_diagram.png"
        fig.tight_layout()
        fig.savefig(p1, dpi=140)
        plt.close(fig)
        paths.append(str(p1))

        fig2, ax2 = plt.subplots(figsize=(6.2, 4.5))
        ax2.plot(widths_id, emp_id, "o-", color="#2b8cbe")
        for i, l in enumerate(lvls):
            ax2.annotate(f"{l}%", (widths_id[i], emp_id[i]), xytext=(5, 4), textcoords="offset points")
        ax2.set_xlabel("Mean prediction interval width (nd)")
        ax2.set_ylabel("Empirical ID coverage")
        ax2.set_title("Sharpness vs. Calibration Coverage")
        ax2.grid(True, alpha=0.3)
        p2 = plots_dir / "coverage_vs_width.png"
        fig2.tight_layout()
        fig2.savefig(p2, dpi=140)
        plt.close(fig2)
        paths.append(str(p2))

    noise_rows = report.get("work_package_b_robustness", {}).get("noise_sweep", [])
    if noise_rows:
        nls = [100.0 * r["noise_level"] for r in noise_rows]
        te_errs = [100.0 * (r["unseen_nrmse_mean"] or 0.0) for r in noise_rows]
        recs = [100.0 * r["recall_mean"] for r in noise_rows]
        fig3, ax3 = plt.subplots(figsize=(6.5, 4.2))
        ax3.plot(nls, te_errs, "o-", label="Held-out NRMSE (%)")
        ax3.plot(nls, recs, "s--", label="Term Recall (%)")
        ax3.set_xlabel("Observation Noise (%)")
        ax3.set_ylabel("Percentage (%)")
        ax3.set_title("Discovery Noise Robustness Sweep")
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        p3 = plots_dir / "discovery_noise_robustness.png"
        fig3.tight_layout()
        fig3.savefig(p3, dpi=140)
        plt.close(fig3)
        paths.append(str(p3))

    return paths


def run_phase3_research_suite(
    output_dir: str | Path = "results_phase3",
    profile: str = "fast",
    include_pysr: bool = False,
) -> dict[str, Any]:
    """Run reproducible Phase 3 benchmark across Work Packages A–F and save JSON + plots."""
    t0 = time.perf_counter()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = apply_profile(load_config(), "quick" if profile in ("fast", "research") else "standard")

    if profile == "fast":
        n_conf, n_cal, n_ens, n_seeds = 30, 18, 3, 1
        noise_sweep_levels = (0.0, 0.01, 0.05)
    elif profile == "research":
        n_conf, n_cal, n_ens, n_seeds = 100, 20, 4, 2
        noise_sweep_levels = (0.0, 0.005, 0.01, 0.02, 0.05, 0.10)
    else:
        n_conf, n_cal, n_ens, n_seeds = 100, 22, 5, 3
        noise_sweep_levels = (0.0, 0.005, 0.01, 0.02, 0.05, 0.10)

    uq_bench = run_phase3_calibration_benchmark(
        cfg, n_conformal_realizations=n_conf, n_cal=n_cal, n_ensemble=n_ens, noise_levels=(0.01, 0.05)
    )
    noise_sweep = evaluate_noise_robustness_sweep(cfg, noise_levels=noise_sweep_levels, n_seeds=n_seeds)
    sensor_sweep = evaluate_sensor_sparsity_and_placement(cfg, noise_level=0.01)
    wrong_suite = evaluate_good_fit_wrong_equation_suite(cfg)
    cross_method = evaluate_cross_method_benchmark(cfg, include_pysr=include_pysr)

    lvl3 = ingest_real_measurements(Path("protocol/measurements_template.csv"))
    ds_oed = generate_dataset(cfg, noise_level=0.01, include_mechanical_variants=True)
    obs_oed = ds_oed["observables"]
    passive_idx = np.array([k for k, c in enumerate(obs_oed["conditions"]) if c.side_mode == "free"][:3])
    cands = build_candidate_pool(cfg)
    ranked_cands = rank_candidate_experiments(cfg, obs_oed, passive_idx, cands)
    pol_cmp = compare_design_policies(cfg, obs_oed, target_rel_se=0.25)
    closed_hist = run_closed_loop(cfg, max_iters=3, noise_level=0.01, use_pysr=False)

    dev_sens = evaluate_device_parameter_sensitivity(cfg)
    coord_align = verify_field_coordinate_alignment(cfg)

    report: dict[str, Any] = {
        "run_id": f"phase3_{profile}",
        "profile": profile,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "metadata": {
            "seed": int(cfg["seed"]),
            "nx": int(cfg["solver"]["nx"]),
            "ny": int(cfg["solver"]["ny"]),
            "steps": int(cfg["solver"]["steps"]),
            "include_pysr": bool(include_pysr),
            "python_version": platform.python_version(),
            "torch_version": torch.__version__,
            "runtime_s": 0.0,
        },
        "work_package_a_uq": uq_bench,
        "work_package_b_robustness": {
            "noise_sweep": noise_sweep,
            "sensor_sparsity_and_placement": sensor_sweep,
            "good_fit_wrong_equation_suite": wrong_suite,
            "cross_method_comparison": cross_method,
        },
        "work_package_c_level3": {k: v for k, v in lvl3.items() if k != "accepted_rows"},
        "work_package_d_oed": {
            "top_candidates": [
                {
                    "label": r["candidate"].label,
                    "kind": r["candidate"].kind,
                    "recommended_conditions": r["recommended_conditions"],
                    "target_parameters": r["target_parameters"],
                    "d_opt_gain": r["d_opt_gain"],
                    "a_opt_reduction": r["a_opt_reduction"],
                    "e_opt_gain": r["e_opt_gain"],
                    "expected_uncertainty_change": r["expected_uncertainty_change"],
                    "discrimination_score": r["discrimination_score"],
                    "reason": r["reason"],
                }
                for r in ranked_cands
            ],
            "policy_comparison": pol_cmp,
            "closed_loop_history": closed_hist,
        },
        "work_package_e_device": {
            "parameter_sensitivity": dev_sens,
            "field_coordinate_alignment": coord_align,
        },
    }
    report["plots"] = _generate_phase3_plots(report, out / "plots")
    report["metadata"]["runtime_s"] = time.perf_counter() - t0

    rep_path = out / "reports" / "phase3_report.json"
    rep_path.parent.mkdir(parents=True, exist_ok=True)
    rep_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return report
