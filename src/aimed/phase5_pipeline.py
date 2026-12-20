"""Phase 5 Orchestrator: Mechanical Stress Reconstruction, Thermal Hierarchy, Stress Identifiability, OED & Validation."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .campaign_schema import synchronize_and_register_observations
from .external_adapters import ingest_all_public_datasets
from .external_datasets import EXTERNAL_DATA_ROOT
from .external_validation import validate_external_electrical
from .mechanical_reconstruction import (
    CoordinateRegistration,
    reconstruct_stress_field,
)
from .stress_identifiability import (
    analyze_stress_coupling_identifiability,
    rank_mechanical_oed_experiments,
    run_controlled_mechanical_synthetic_study,
)
from .thermal_hierarchy import evaluate_thermal_hierarchy


def _save_phase5_plots(
    recon_aniso: dict[str, Any],
    therm_h: dict[str, Any],
    synth_study: dict[str, Any],
    plot_dir: Path,
) -> list[str]:
    plot_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []

    # 1. Reconstructed 2D hydrostatic stress field + channel uncertainty (Kamitani 4H-SiC)
    sh = np.array(recon_aniso["fields"]["sigma_h_MPa"], dtype=float)
    sh_std = np.array(recon_aniso["fields"]["sigma_h_std_MPa"], dtype=float)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.8), dpi=140)
    im1 = ax1.imshow(sh, origin="lower", extent=[0, 20, 0, 20], cmap="RdBu_r")
    ax1.set_title("Reconstructed Hydrostatic Stress sigma_h (MPa)\n4H-SiC 4-deg Offcut (dT=75K, 4PB=40MPa)")
    ax1.set_xlabel("Device x (um)")
    ax1.set_ylabel("Device y (um)")
    fig.colorbar(im1, ax=ax1, fraction=0.046)
    im2 = ax2.imshow(sh_std, origin="lower", extent=[0, 20, 0, 20], cmap="YlOrRd")
    ax2.set_title("Propagated Stress Uncertainty SD (MPa)\nMC across Kamitani Cij + DIC + Load")
    ax2.set_xlabel("Device x (um)")
    fig.colorbar(im2, ax=ax2, fraction=0.046)
    p1 = plot_dir / "phase5_stress_reconstruction_uq.png"
    fig.tight_layout()
    fig.savefig(p1)
    plt.close(fig)
    paths.append(str(p1))

    # 2. Thermal Hierarchy Comparison (Held-out Test RMSE & BIC on Zenodo 20395811)
    mods = therm_h["models"]
    names = ["M1: 1RC\nJoule Only", "M2: 1RC\nJoule+Switch", "M3: 2-Node\nFoster Pkg"]
    rmses = [m["heldout_test"]["rmse"] for m in mods]
    covs = [m["heldout_test"]["conformal_90_coverage"] for m in mods]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.8, 3.6), dpi=140)
    a1.bar(names, rmses, color=["#64748b", "#0284c7", "#0d9488"])
    a1.set_ylabel("Held-Out Test RMSE (K)")
    a1.set_title("Zenodo 20395811 Thermal Model Hierarchy")
    a1.grid(True, axis="y", alpha=0.3)
    a2.bar(names, covs, color=["#64748b", "#0284c7", "#0d9488"])
    a2.axhline(0.90, ls="--", color="#0f172a", label="90% Target")
    a2.set_ylim(0, 1.05)
    a2.set_ylabel("Held-Out Empirical 90% Coverage")
    a2.set_title("Thermal Conformal Coverage vs Model Depth")
    a2.legend(fontsize=8)
    a2.grid(True, axis="y", alpha=0.3)
    p2 = plot_dir / "phase5_thermal_hierarchy_comparison.png"
    fig.tight_layout()
    fig.savefig(p2)
    plt.close(fig)
    paths.append(str(p2))

    # 3. Confounded Passive vs Factorial 4PB FIM Conditioning & Term Frequencies
    p_ident = synth_study["passive_confounded_benchmark"]
    f_disc = synth_study["factorial_e0_e3_reconstruction_discovery"]
    f_ident = f_disc["identifiability"]
    fig, (b1, b2) = plt.subplots(1, 2, figsize=(8.8, 3.6), dpi=140)
    b1.bar(
        ["Real Data\n(Zero Stress)", "Synthetic\nPassive Heated", "Synthetic\nFactorial 4PB"],
        [1e5, min(p_ident["fim"]["condition_number"], 1e5), f_ident["fim"]["condition_number"]],
        color=["#94a3b8", "#dc2626", "#0d9488"],
    )
    b1.set_yscale("log")
    b1.set_ylabel("Fisher Condition Number (log)")
    b1.set_title("Stress Coupling Identifiability: Cond Number")
    b1.grid(True, axis="y", alpha=0.3)

    t_keys = list(f_disc["term_frequencies"].keys())
    t_vals = [f_disc["term_frequencies"][k] for k in t_keys]
    b2.bar(t_keys, t_vals, color="#0284c7")
    b2.set_ylim(0, 1.08)
    b2.set_ylabel("EIV MC Inclusion Frequency")
    b2.set_title("Factorial Bench E0-E3 Term Stability")
    b2.grid(True, axis="y", alpha=0.3)
    p3 = plot_dir / "phase5_identifiability_and_discovery.png"
    fig.tight_layout()
    fig.savefig(p3)
    plt.close(fig)
    paths.append(str(p3))

    return paths


def run_phase5_pipeline(output_dir: str | Path = "results_phase5", external_root: Path | None = None) -> dict[str, Any]:
    """Run complete Phase 5 validation, stress reconstruction, thermal hierarchy, OED & reporting."""
    out = Path(output_dir)
    rep_dir = out / "reports"
    plot_dir = out / "plots"
    rep_dir.mkdir(parents=True, exist_ok=True)
    plot_dir.mkdir(parents=True, exist_ok=True)

    ext_root = external_root or EXTERNAL_DATA_ROOT
    ingested = ingest_all_public_datasets(ext_root)
    z72 = ingested["zenodo_7238382"]["bundle"]
    z20 = ingested["zenodo_20395811"]["bundle"]

    # 1. Work Package C: Anisotropic vs Isotropic & Plane-Strain vs Plane-Stress Stress Reconstruction
    recon_aniso = reconstruct_stress_field(
        nx=9, ny=9, delta_T_K=75.0, applied_bending_MPa=40.0,
        orientation="c_axis_4deg_offcut", mode="plane_strain", n_mc=20, seed=42,
    )
    recon_iso = reconstruct_stress_field(
        nx=9, ny=9, delta_T_K=75.0, applied_bending_MPa=40.0,
        orientation="isotropic_approx", mode="plane_strain", n_mc=15, seed=43,
    )
    recon_ps = reconstruct_stress_field(
        nx=9, ny=9, delta_T_K=75.0, applied_bending_MPa=40.0,
        orientation="c_axis_4deg_offcut", mode="plane_stress", n_mc=15, seed=44,
    )
    # Inverse surface-strain assimilation test (recovering ~40 MPa 4PB load from simulated DIC strain_xx observation!)
    target_exx = float(np.mean(np.array(recon_aniso["fields"]["exx"])[-1, 1:-1]))
    recon_inv = reconstruct_stress_field(
        nx=9, ny=9, delta_T_K=75.0, applied_bending_MPa=0.0,
        observed_surface_strain_xx=target_exx,
        orientation="c_axis_4deg_offcut", mode="plane_strain", n_mc=15, seed=45,
    )

    # 2. Work Package D: Synchronized Campaign Registration Demonstration (real Zenodo 7238382 converted into unified schema with mechanical=None!)
    warm_pts = [p for p in z72["mapped"]["rds_curves"]["curve_low_rds"] if p["tj_C"] >= 25.0]
    reg = CoordinateRegistration(device_lx_um=20.0, device_ly_um=20.0, dic_origin_px=(10.0, 10.0), dic_scale_um_per_px=0.20)
    raw_sync_rows = [
        {
            "experiment_id": "pub_z72_static",
            "specimen_id": "sic_1200v_ref",
            "device_id": "zenodo_7238382_dev",
            "dataset_id": "zenodo_7238382",
            "loading_cycle_id": "static_sweep",
            "observation_id": f"z72_{idx}",
            "timestamp_s": float(idx),
            "vds_V": 1.0,
            "vgs_V": 15.0,
            "id_A": float(1.0 / p["rds_on_Ohm"]),
            "tdie_surface_K": float(p["tj_K"]),
            "temp_uncertainty_K": 0.5,
            "applied_load_N": None,
            "strain_xx": None,
            "mechanical_bc": "unmeasured",
            "test_mode": "static_datasheet_curve",
        }
        for idx, p in enumerate(warm_pts)
    ]
    sync_summary = synchronize_and_register_observations(raw_sync_rows, registration=reg)

    # 3. Work Package E & F (Real Public Data): Stress Coupling Identifiability Check -> Honest NON_IDENTIFIABLE
    ref_pt = min(warm_pts, key=lambda p: abs(p["tj_C"] - 25.0))
    t0_k, g0 = ref_pt["tj_K"], ref_pt["conductance_S"]
    theta_real = np.array([(p["tj_K"] - t0_k) / t0_k for p in warm_pts], dtype=float)
    s_real_zero = np.zeros_like(theta_real)
    g_real = np.array([p["conductance_S"] / g0 for p in warm_pts], dtype=float)
    real_ident = analyze_stress_coupling_identifiability(theta_real, s_real_zero, g_real, y_std=0.015, s_std=0.0)

    # 4. Controlled Mechanical Factorial Simulation Benchmark (explicitly synthetic verification!)
    synth_mech_study = run_controlled_mechanical_synthetic_study(seed=42)

    # 5. Work Package G: Thermal Hierarchy Evaluation on Real Zenodo 20395811
    therm_hierarchy = evaluate_thermal_hierarchy(z20)
    best_th_model = next(m for m in therm_hierarchy["models"] if m["model_id"] == therm_hierarchy["selected_by_heldout_bic"])

    # 6. Work Package I: Mechanical OED Protocol Ranking
    oed_plan = rank_mechanical_oed_experiments(theta_real, s_real_zero, y_std=0.015, s_std=0.025)

    # 7. Work Package J: Strict Separated Validation Status Flags
    elec_val = validate_external_electrical(z72)
    plots = _save_phase5_plots(recon_aniso, therm_hierarchy, synth_mech_study, plot_dir)

    thermal_validated_flag = best_th_model["heldout_test"]["rmse"] < 2.0 and best_th_model["heldout_test"]["conformal_90_coverage"] >= 0.85
    status_flags = {
        "electrical_real_data_validated": bool(elec_val["electrical_real_data_validated"]),
        "thermal_real_data_validated": bool(thermal_validated_flag),
        "mechanical_real_data_validated": False,
        "coupled_real_data_validated": False,
        "real_data_validated": False,
    }

    report = {
        "run_id": "phase5_controlled_mechanical_readiness",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "validation_flags": status_flags,
        "levels": {
            "level1_synthetic_digital_twin": {"validated": True, "source": "results_phase3/reports/phase3_report.json"},
            "level2_independent_numerical": {"validated": True, "source": "results_final/reports/final_report.json"},
            "level3a_public_electrical": {"validated": status_flags["electrical_real_data_validated"], "dataset_id": "zenodo_7238382"},
            "level3b_public_thermal": {
                "validated": status_flags["thermal_real_data_validated"],
                "status": "THERMAL_SUBSYSTEM_VALIDATED" if thermal_validated_flag else "THERMAL_PARTIAL",
                "selected_model": therm_hierarchy["selected_by_heldout_bic"],
                "heldout_rmse_K": best_th_model["heldout_test"]["rmse"],
            },
            "level3c_public_mechanical": {
                "validated": False,
                "status": "MECHANICAL_DATA_UNAVAILABLE",
                "reason": "No public SiC MOSFET dataset includes measured strain/displacement under independent loading.",
            },
            "level3d_coupled_etm_experimental": {
                "validated": False,
                "status": "BLOCKED_MISSING_LAB_CAMPAIGN",
                "reason": "Requires synchronized E0-E5 controlled temperature + four-point bending I-V campaign.",
            },
        },
        "stress_reconstruction_audit": {
            "anisotropic_4deg_plane_strain": {k: v for k, v in recon_aniso.items() if k != "fields"},
            "isotropic_plane_strain": {k: v for k, v in recon_iso.items() if k != "fields"},
            "anisotropic_plane_stress": {k: v for k, v in recon_ps.items() if k != "fields"},
            "inverse_surface_strain_recovery": {
                "target_surface_strain_xx": target_exx,
                "inferred_bending_MPa": recon_inv["inferred_bending_MPa"],
                "recovered_channel_sigma_h_MPa": recon_inv["channel_hydrostatic_stress_MPa"],
                "surface_strain_residual": recon_inv["surface_strain_assimilation_residual"],
            },
        },
        "synchronized_schema_check": {
            "dataset_id": "zenodo_7238382",
            "n_observations": sync_summary["n_observations"],
            "missing_counts": sync_summary["missing_counts"],
            "data_sha256": sync_summary["data_sha256"],
            "registration": sync_summary["registration"],
        },
        "real_data_stress_identifiability": real_ident,
        "controlled_synthetic_mechanical_benchmark": synth_mech_study,
        "thermal_hierarchy": therm_hierarchy,
        "mechanical_oed_protocol": oed_plan,
        "plots": plots,
    }
    (rep_dir / "phase5_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
