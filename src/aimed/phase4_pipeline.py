"""Phase 4 Orchestrator (Work Packages A-J): Public datasets, external validation, OOD evaluation, and lab OED protocol."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .active_oed import SAFE_SIC_OPERATING_LIMITS, build_candidate_pool, compare_design_policies, rank_candidate_experiments
from .config import apply_profile, load_config
from .data import generate_dataset
from .external_adapters import ingest_all_public_datasets
from .external_datasets import EXTERNAL_DATA_ROOT, build_dataset_registry
from .external_validation import (
    evaluate_external_ood,
    evaluate_real_data_discovery,
    validate_external_electrical,
    validate_external_thermal,
)


def build_future_lab_experiment_protocol(cfg: dict[str, Any]) -> dict[str, Any]:
    """Work Package H: Practical SiC MOSFET electro-thermo-mechanical laboratory measurement plan & OED comparison."""
    qcfg = apply_profile(cfg, "quick")
    qcfg["solver"]["nx"] = 5
    qcfg["solver"]["ny"] = 5
    ds = generate_dataset(qcfg, noise_level=0.01, include_mechanical_variants=True, seed=int(cfg["seed"]))
    obs = ds["observables"]
    passive_idx = np.array([k for k, c in enumerate(obs["conditions"]) if c.side_mode == "free"][:3], dtype=int)
    candidates = build_candidate_pool(qcfg)
    ranked = rank_candidate_experiments(qcfg, obs, passive_idx, candidates, objective="d_opt")
    policies = compare_design_policies(qcfg, obs, target_rel_se=0.25)

    recommendations = []
    equipment_map = {
        "add_displacement": {
            "sensors": ["SMU / Curve Tracer (Id, Vds, Vgs)", "IR Camera + K-type Thermocouples", "DIC / Piezo Strain Gauge / Cantilever Bending Fixture"],
            "physics_reason": "Breaks collinearity between thermal heating and package thermo-mechanical stress via simultaneous clamped stress load.",
            "safety": "Keep mechanical traction <= 50 MPa (< 15% of 4H-SiC fracture toughness limit) and Tj <= 400 K (< 448 K max datasheet rating).",
            "fallback": "If DIC strain is unavailable on sealed power modules, substitute controlled die-attach CTE fixture or wafer four-point bend jig.",
        },
        "change_voltage": {
            "sensors": ["Precision Kelvin 4-wire Vds/Id SMU"],
            "physics_reason": "Sweeps self-heating Joule power (J.E) without altering package clamping geometry.",
            "safety": "Limit continuous steady-state Vds <= 16 V on reduced forward conduction cell or pulsed SOA <= 65% rated VDS.",
            "fallback": "Use short pulsed sweeps (< 100 us) to isolate isothermal Id baseline.",
        },
        "change_ambient": {
            "sensors": ["Controlled thermal chuck / liquid bath (Tamb 300-370 K) + RTD"],
            "physics_reason": "Shifts baseline lattice temperature independently of Joule power dissipation, cleanly separating a1 (theta) from self-heating cross-terms.",
            "safety": "Respect Tamb <= 390 K and allow >= 3*tau_th thermal soak before sweeping.",
            "fallback": "Modulate coolant flow / fan speed as independent thermal boundary perturbation.",
        },
        "change_mechanical": {
            "sensors": ["4-point wafer/die bending jig or fixture micrometer + load cell + strain rosette"],
            "physics_reason": "Directly excites stress term s = sigma_h / sigma_0 at nearly constant temperature, directly identifying a2 and decoupling a3.",
            "safety": "Monitor micro-cracking acoustic/resistance drift and keep <= 50 MPa.",
            "fallback": "Vary package mounting torque / substrate CTE (e.g., AlN vs Cu baseplate) across identical dies.",
        },
        "add_sensor": {
            "sensors": ["Micro-thermocouple or fiber-optic Bragg grating near channel / source bond"],
            "physics_reason": "Reduces spatial model disagreement between competing thermal boundary and mobility hypotheses.",
            "safety": "Electrically isolate sensor probe from high-voltage drain metallization.",
            "fallback": "Use on-state Vsd body-diode voltage / Vth as non-invasive TSEP proxy calibrated against chuck.",
        },
    }

    for cand in ranked:
        kind = cand["candidate"].kind
        label = cand["candidate"].label
        eq = equipment_map.get(kind, equipment_map["change_voltage"])
        recommendations.append({
            "label": label,
            "kind": kind,
            "conditions": cand["recommended_conditions"],
            "target_parameters": cand["target_parameters"],
            "predicted_d_opt_gain": cand["d_opt_gain"],
            "predicted_a_opt_reduction": cand["a_opt_reduction"],
            "predicted_e_opt_gain": cand["e_opt_gain"],
            "predicted_uncertainty_change": cand["expected_uncertainty_change"],
            **eq,
            "note": "Predicted FIM gain only; NOT yet experimentally measured.",
        })

    return {
        "safe_operating_limits_model": SAFE_SIC_OPERATING_LIMITS,
        "policy_target_steps": {k: v["n_to_target"] for k, v in policies["policies"].items()},
        "failure_case_passive_10pct_max_rel_se": policies["failure_case_passive_10pct_max_rel_se"],
        "recommendations": recommendations,
        "missing_laboratory_resources": [
            "Synchronized 4H-SiC I-V / Rds(on) bench under independent four-point bending mechanical stress excitation (sigma_h != 0)",
            "Calibrated sub-millimeter die-surface temperature (IR/micro-TC) paired with surface strain/DIC displacement on bare die or open-lid package",
            "Device geometry (drift thickness, channel width/length, gate oxide thickness) and epi doping metadata matching the electrical test fixture",
        ],
    }


def _save_phase4_plots(elec: dict[str, Any], therm: dict[str, Any], ood: dict[str, Any], plot_dir: Path) -> list[str]:
    plot_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []

    # 1. Electrical conductance vs temperature (Zenodo 7238382)
    cal = elec["calibrated_quadratic_law"]
    t_all = cal["ood_cold_minus48_25C"]["t_c"] + cal["in_dist_cal"]["t_c"] + cal["elevated_test_145_175C"]["t_c"]
    y_all = cal["ood_cold_minus48_25C"]["y_true"] + cal["in_dist_cal"]["y_true"] + cal["elevated_test_145_175C"]["y_true"]
    p_all = cal["ood_cold_minus48_25C"]["y_pred"] + cal["in_dist_cal"]["y_pred"] + cal["elevated_test_145_175C"]["y_pred"]
    order = np.argsort(t_all)
    t_s = np.array(t_all)[order]
    y_s = np.array(y_all)[order]
    p_s = np.array(p_all)[order]
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=140)
    ax.axvspan(float(np.min(t_s)), 25.0, color="#fef2f2", alpha=0.8, label="OOD Cold (< 25 C)")
    ax.axvspan(145.0, float(np.max(t_s)), color="#fffbeb", alpha=0.8, label="Elevated Test (> 145 C)")
    ax.plot(t_s, y_s, "o", ms=3.5, color="#0f172a", label="Measured G(T)/G(25C) [Zenodo 7238382]")
    ax.plot(t_s, p_s, "-", lw=2.0, color="#0284c7", label="Calibrated AIMED Conductance Law")
    ax.set_xlabel("Junction Temperature Tj (C)")
    ax.set_ylabel("Normalized Conductance G(T) / G(25C)")
    ax.set_title("External Electrical Validation & Cold OOD Regime (Zenodo 7238382)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    p1 = plot_dir / "external_electrical_conductance.png"
    fig.tight_layout()
    fig.savefig(p1)
    plt.close(fig)
    paths.append(str(p1))

    # 2. Thermal trajectory (Zenodo 20395811)
    traj = therm["trajectory_preview"]
    tt = [r["time_s"] for r in traj]
    obs_c = [r["tc_mean_K"] - 273.15 for r in traj]
    pred_c = [r["pred_tc_K"] - 273.15 for r in traj]
    cool_c = [r["t_coolant_K"] - 273.15 for r in traj]
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=140)
    ax.axvspan(0.70 * max(tt), max(tt), color="#f0f9ff", alpha=0.9, label="Held-out Unseen Test (70-100%)")
    ax.plot(tt, obs_c, "o", ms=3.5, color="#0f172a", label="Measured Module TC Mean (C)")
    ax.plot(tt, pred_c, "-", lw=2.0, color="#0d9488", label="Thermal RC Rollout Pred (C)")
    ax.plot(tt, cool_c, "--", lw=1.4, color="#64748b", label="Coolant Water Inlet (C)")
    ax.set_xlabel("Mission Profile Time (s)")
    ax.set_ylabel("Temperature (C)")
    ax.set_title("External Thermal Subsystem Validation (Zenodo 20395811)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    p2 = plot_dir / "external_thermal_trajectory.png"
    fig.tight_layout()
    fig.savefig(p2)
    plt.close(fig)
    paths.append(str(p2))

    # 3. OOD Regime Coverage & Error Comparison
    t_shift = ood["temperature_domain_shift_zenodo_7238382"]
    m_shift = ood["manufacturer_and_voltage_shift_zenodo_24149337"]
    labels = ["Temp ID\n(25-130C)", "Temp Near\n(130-175C)", "Temp Cold\nOOD (<25C)", "Mfr ID\n(4 Mfrs)", "Mfr OOD\n(Wolf/Gene)", "3.3kV Lab\nDPT OOD"]
    covs = [
        t_shift["in_distribution_25_130C"]["coverage_90"],
        t_shift["near_shift_130_175C"]["coverage_90"],
        t_shift["cold_ood_minus48_25C"]["coverage_90"],
        m_shift["id_4_manufacturers"]["coverage_90"],
        m_shift["ood_heldout_wolfspeed_genesic"]["coverage_90"],
        m_shift["ood_3300V_lab_dpt_genesic"]["coverage_90"],
    ]
    colors = ["#0d9488" if c >= 0.85 else "#dc2626" for c in covs]
    fig, ax = plt.subplots(figsize=(6.6, 4.0), dpi=140)
    ax.bar(labels, covs, color=colors, alpha=0.88)
    ax.axhline(0.90, ls="--", color="#0f172a", lw=1.3, label="Nominal 90% Target")
    ax.set_ylim(0.0, 1.08)
    ax.set_ylabel("Empirical 90% Coverage")
    ax.set_title("Out-of-Distribution Conformal Coverage Across Public Regimes")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8)
    p3 = plot_dir / "ood_regime_shift_coverage.png"
    fig.tight_layout()
    fig.savefig(p3)
    plt.close(fig)
    paths.append(str(p3))

    return paths


def run_phase4_pipeline(output_dir: str | Path = "results_phase4", external_root: Path | None = None) -> dict[str, Any]:
    """Run complete Phase 4 external data registry, adapters, validations, OOD checks, and lab protocol."""
    out = Path(output_dir)
    rep_dir = out / "reports"
    plot_dir = out / "plots"
    rep_dir.mkdir(parents=True, exist_ok=True)
    plot_dir.mkdir(parents=True, exist_ok=True)

    ext_root = external_root or EXTERNAL_DATA_ROOT
    registry = build_dataset_registry(ext_root)
    ingested = ingest_all_public_datasets(ext_root)

    z72 = ingested["zenodo_7238382"]["bundle"]
    z20 = ingested["zenodo_20395811"]["bundle"]
    z24 = ingested["zenodo_24149337"]["bundle"]

    elec_val = validate_external_electrical(z72)
    therm_val = validate_external_thermal(z20)
    ood_val = evaluate_external_ood(z72, z24)
    disc_val = evaluate_real_data_discovery(z72, z20)
    cfg = load_config()
    oed_proto = build_future_lab_experiment_protocol(cfg)
    plots = _save_phase4_plots(elec_val, therm_val, ood_val, plot_dir)

    report = {
        "run_id": "phase4_external_validation",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "evidence_levels": {
            "level1_synthetic_digital_twin": {"validated": True, "source": "results_phase3/reports/phase3_report.json"},
            "level2_independent_scipy_solver": {"validated": True, "source": "results_final/reports/final_report.json"},
            "level3a_public_electrical_subsystem": {
                "validated": elec_val["electrical_real_data_validated"],
                "dataset_id": "zenodo_7238382",
                "scope": "25-175C conductance curve reproduction + ZTC Vth analysis",
            },
            "level3b_public_thermal_subsystem": {
                "validated": therm_val["thermal_status"] == "THERMAL_SUBSYSTEM_VALIDATED",
                "status": therm_val["thermal_status"],
                "dataset_id": "zenodo_20395811",
                "scope": "3.3 kV module thermocouple vs coolant heat-load transient",
            },
            "level3c_public_ood_generalization": {
                "evaluated": True,
                "dataset_ids": ["zenodo_7238382", "zenodo_24149337"],
            },
            "level4_full_real_device_multiphysics": {
                "real_data_validated": False,
                "reason": "No public dataset provides simultaneous electrical + 2D thermal + internal mechanical stress/strain on a single SiC MOSFET die.",
            },
        },
        "real_data_validated": False,
        "electrical_real_data_validated": elec_val["electrical_real_data_validated"],
        "thermal_subsystem_status": therm_val["thermal_status"],
        "dataset_registry_summary": registry["counts"],
        "ingestion_quality": {k: v["report"] for k, v in ingested.items()},
        "electrical_validation": elec_val,
        "thermal_validation": therm_val,
        "ood_generalization": ood_val,
        "real_data_discovery": disc_val,
        "future_lab_oed_protocol": oed_proto,
        "plots": plots,
    }
    (rep_dir / "phase4_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
