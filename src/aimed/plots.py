"""Generate all AIMED final research plots from actual run results."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def generate_aimed_plots(report: dict[str, Any], out_dir: str | Path) -> list[str]:
    """Save all required AIMED figures to out_dir and return generated file paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    # 1. True vs recovered coupling
    fig, ax = plt.subplots(figsize=(6, 4))
    th = np.linspace(-0.05, 0.45, 100)
    c_true = report["true_coeffs"]
    best_sched = report.get("best_schedule", "joint")
    c_disc = report["stage1_all_schedules"][best_sched]["coeffs"]
    for sh_val, ls in [(0.0, "-"), (-0.5, "--")]:
        y_t = 1.0 + c_true["theta"] * th + c_true["sigma"] * sh_val + c_true["theta*sigma"] * th * sh_val
        y_d = 1.0 + c_disc["a1"] * th + c_disc["a2"] * sh_val + c_disc["a3"] * th * sh_val
        ax.plot(th, y_t, ls=ls, color="black", label=f"Model A True (s={sh_val})")
        ax.plot(th, y_d, ls=ls, color="tab:blue", alpha=0.85, label=f"AI ({best_sched}, s={sh_val})")
    ax.set_xlabel("Normalized temperature theta = (T - T0)/T0")
    ax.set_ylabel("Mobility multiplier mu / mu0")
    ax.set_title("Model A vs. AI-Discovered Coupling Law")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    p1 = out / "true_vs_recovered_coupling.png"
    fig.tight_layout(); fig.savefig(p1, dpi=150); plt.close(fig)
    saved.append(str(p1))

    # 2. Model A vs Model B discrepancy across variants
    if "model_ab_variants" in report:
        fig, ax = plt.subplots(figsize=(7, 4))
        vars_d = report["model_ab_variants"]
        names = list(vars_d.keys())
        vals = [vars_d[k]["discrepancy_b_vs_a"]["current_id_nrmse"] * 100 for k in names]
        ax.bar(names, vals, color="tab:orange")
        ax.set_ylabel("Drain Current NRMSE vs. Model A (%)")
        ax.set_title("Model B Variants Discrepancy Against Model A (FULL)")
        ax.tick_params(axis="x", rotation=20)
        ax.grid(axis="y", alpha=0.3)
        p_ab = out / "model_a_vs_b_discrepancy.png"
        fig.tight_layout(); fig.savefig(p_ab, dpi=150); plt.close(fig)
        saved.append(str(p_ab))

    # 3. Error vs noise and sensor count
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    rob = report["uncertainty"]["noise_robustness"]
    ax1.plot([r["noise_level"] * 100 for r in rob], [r["a1_rel_error"] * 100 for r in rob], "o-", label="a1")
    ax1.plot([r["noise_level"] * 100 for r in rob], [r["a2_rel_error"] * 100 for r in rob], "s--", label="a2")
    ax1.set_xlabel("Noise (%)"); ax1.set_ylabel("Relative Coefficient Error (%)")
    ax1.set_title("Error vs. Noise Level"); ax1.legend(); ax1.grid(alpha=0.3)

    hb = report["hidden_fields"]["experiment_b"]
    ax2.plot([r["n_sensors"] for r in hb], [r["theta_field_nrmse"] * 100 for r in hb], "o-", label="theta NRMSE")
    ax2.plot([r["n_sensors"] for r in hb], [r["sigma_h_field_nrmse"] * 100 for r in hb], "s--", label="sigma_h NRMSE")
    ax2.set_xlabel("Sensor Count"); ax2.set_ylabel("Field Reconstruction NRMSE (%)")
    ax2.set_title("Assimilated Hidden-Field Error vs. Sensor Count"); ax2.legend(); ax2.grid(alpha=0.3)
    p2 = out / "error_vs_noise_and_sensors.png"
    fig.tight_layout(); fig.savefig(p2, dpi=150); plt.close(fig)
    saved.append(str(p2))

    # 4. Identifiability map + True profile likelihoods
    fig, ax = plt.subplots(figsize=(6, 4))
    id_map = report["identifiability_comparison"]
    labels = list(id_map.keys())
    conds = [id_map[k]["condition_number"] for k in labels]
    ax.bar(labels, conds, color=["tab:red", "tab:orange", "tab:green"][: len(labels)])
    ax.set_yscale("log")
    ax.set_ylabel("FIM Condition Number (log)")
    ax.set_title("Identifiability Map by Sensor & Intervention Setup")
    ax.grid(axis="y", alpha=0.3)
    p3 = out / "identifiability_map.png"
    fig.tight_layout(); fig.savefig(p3, dpi=150); plt.close(fig)
    saved.append(str(p3))

    prof_curves = report.get("identifiability_full_detail", {}).get("profile_curves", {})
    if prof_curves:
        fig, axes = plt.subplots(1, len(prof_curves), figsize=(4 * len(prof_curves), 3.6))
        if len(prof_curves) == 1:
            axes = [axes]
        for ax_p, (pname, pdata) in zip(axes, prof_curves.items()):
            ax_p.plot(pdata["grid"], pdata["delta_chi2"], "o-")
            ax_p.axhline(3.841, color="red", linestyle="--", label="95% threshold")
            ax_p.set_xlabel(pname); ax_p.set_ylabel("Delta chi^2")
            ax_p.set_title(f"Profile Likelihood: {pname}"); ax_p.grid(alpha=0.3)
        p_prof = out / "profile_likelihoods.png"
        fig.tight_layout(); fig.savefig(p_prof, dpi=150); plt.close(fig)
        saved.append(str(p_prof))

    # 5. Ensemble term-frequency chart
    fig, ax = plt.subplots(figsize=(6, 4))
    tf = report["ensemble"]["term_frequencies"]
    ax.bar(list(tf.keys()), [v * 100 for v in tf.values()], color="tab:purple")
    ax.set_ylabel("Appearance Frequency (%)")
    ax.set_title("Bootstrap Ensemble Term Frequency")
    ax.set_ylim(0, 105); ax.grid(axis="y", alpha=0.3)
    p4 = out / "ensemble_term_frequency.png"
    fig.tight_layout(); fig.savefig(p4, dpi=150); plt.close(fig)
    saved.append(str(p4))

    # 6. Multi-level calibration curve (50/80/90/95%)
    fig, ax = plt.subplots(figsize=(6, 4))
    cov_lvls = report["uncertainty"].get("coverage_by_level_quantile", {})
    if cov_lvls:
        noms = [50, 80, 90, 95]
        for k in ("a1", "a2", "a3"):
            vals_k = [cov_lvls[str(n)][k] * 100 for n in noms]
            ax.plot(noms, vals_k, "o-", label=k)
        ax.plot([50, 95], [50, 95], "k--", label="Ideal calibration")
        ax.set_xlabel("Nominal Coverage (%)"); ax.set_ylabel("Empirical Coverage (%)")
        ax.set_title(f"Empirical Calibration (N={report['uncertainty']['trials']} trials)")
        ax.legend(); ax.grid(alpha=0.3)
    else:
        cov = report["uncertainty"]["empirical_coverage"]
        ax.bar(list(cov.keys()), [v * 100 for v in cov.values()], color="tab:cyan")
        ax.axhline(90.0, color="black", linestyle="--")
    p5 = out / "calibration_curve.png"
    fig.tight_layout(); fig.savefig(p5, dpi=150); plt.close(fig)
    saved.append(str(p5))

    # 7. Constraint ablation & decoy rejection
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ab = report["constraints_ablation"]
    cands = list(ab.keys())
    checks = [
        "admissible_full",
        "admissible_ablate_positivity",
        "admissible_ablate_monotonicity",
        "admissible_ablate_dimensional",
        "admissible_ablate_energy",
        "admissible_ablate_continuity",
    ]
    mat = np.array([[1.0 if ab[c][k] else 0.0 for k in checks] for c in cands])
    ax.imshow(mat, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(checks)))
    ax.set_xticklabels(["Full", "No Pos", "No Mono", "No Dim", "No Energy", "No Cont"])
    ax.set_yticks(range(len(cands))); ax.set_yticklabels(cands)
    ax.set_title("Decoy Rejection & Constraint Ablation (Green=Admissible, Red=Rejected)")
    p6 = out / "constraint_ablation_decoy.png"
    fig.tight_layout(); fig.savefig(p6, dpi=150); plt.close(fig)
    saved.append(str(p6))

    # 8. Active learning efficiency
    fig, ax = plt.subplots(figsize=(6.5, 4))
    pols = report["oed"]["policies"]
    for pol, d in pols.items():
        curve = d["max_rel_se_curve"]
        ax.plot(range(1, len(curve) + 1), [v * 100 for v in curve], "o-", label=pol)
    ax.axhline(25.0, color="gray", linestyle="--", label="25% Target")
    ax.set_xlabel("Number of Experiments"); ax.set_ylabel("Max Relative Cramér-Rao SE (%)")
    ax.set_title("Active Learning Efficiency")
    ax.set_yscale("log"); ax.legend(fontsize=8); ax.grid(alpha=0.3)
    p7 = out / "active_learning_efficiency.png"
    fig.tight_layout(); fig.savefig(p7, dpi=150); plt.close(fig)
    saved.append(str(p7))

    # 9. Closed-loop trajectory
    fig, ax = plt.subplots(figsize=(6, 4))
    cl = report["closed_loop"]
    iters = [h["iteration"] for h in cl]
    cnums = [h["condition_number"] for h in cl]
    ax.plot(iters, cnums, "s-", color="tab:red", label="FIM Cond #")
    ax.set_yscale("log")
    ax.set_xlabel("Closed-Loop Iteration"); ax.set_ylabel("FIM Condition Number (log)")
    ax.set_title("Closed-Loop Conditioning Trajectory")
    ax.grid(alpha=0.3)
    p8 = out / "closed_loop_trajectory.png"
    fig.tight_layout(); fig.savefig(p8, dpi=150); plt.close(fig)
    saved.append(str(p8))

    return saved
