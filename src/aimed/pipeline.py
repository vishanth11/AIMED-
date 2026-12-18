"""End-to-end AIMED pipeline runner saving structured outputs to results_final/."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time
from typing import Any
import sympy as sp

from .active_oed import build_candidate_pool, compare_design_policies, rank_candidate_experiments
from .closed_loop import run_closed_loop
from .config import apply_profile, load_config
from .confounding import run_confounding_study
from .constraints import evaluate_decoys_and_ablation
from .data import generate_dataset
from .discovery import discover_coupling
from .generalization import coarse_to_fine_warmstart, evaluate_generalization
from .hidden_fields import compare_observed_vs_hidden
from .identifiability import analyze_identifiability, structural_lumped_check
from .metrics import (
    coefficient_relative_errors,
    detect_good_fit_wrong_equation,
    evaluate_regime_nrmse,
    term_precision_recall,
)
from .models import compare_model_a_vs_b, run_simulation
from .plots import generate_aimed_plots
from .uncertainty import evaluate_noise_robustness_and_calibration, run_bootstrap_ensemble
from .validation import run_three_level_validation


def _json_default(obj: Any) -> Any:
    if hasattr(obj, "tolist"):
        return obj.tolist()
    if hasattr(obj, "item"):
        return obj.item()
    return str(obj)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=_json_default), encoding="utf-8")


def run_aimed_pipeline(
    cfg_path: str | Path | None = None,
    out_dir: str | Path = "results_final",
    profile: str = "standard",
    use_pysr: bool = False,
) -> dict[str, Any]:
    """Execute the complete Model A -> Model B -> Discovery -> Reliability -> OED -> Validation pipeline."""
    t_start = time.perf_counter()
    base_cfg = load_config(cfg_path)
    cfg = apply_profile(base_cfg, profile)
    prof = cfg["profiles"][profile]
    out = Path(out_dir)
    for sub in (
        "model_A", "model_B", "model_comparison", "discovery", "identifiability",
        "hidden_fields", "uncertainty", "constraints", "active_oed", "closed_loop",
        "validation", "generalization", "plots", "reports", "logs",
    ):
        (out / sub).mkdir(parents=True, exist_ok=True)

    log_lines: list[str] = []
    def log(msg: str) -> None:
        print(msg, flush=True)
        log_lines.append(msg)

    log(f"AIMED Pipeline starting (profile={profile}, nx={cfg['solver']['nx']}, steps={cfg['solver']['steps']}, use_pysr={use_pysr})")

    # 1. Model A & Model B + Fair Comparison
    log("1/7 Model A (FULL) & Model B variants fair comparison...")
    res_a = run_simulation("FULL", None, cfg)
    res_b = run_simulation("BASELINE", None, cfg)
    _write_json(out / "model_A" / "model_a_summary.json", {
        "model_type": res_a.model_type, "expr": str(res_a.spec.sympy_expr),
        "active_edges": res_a.spec.active_edges, "metadata": res_a.metadata,
        "diagnostics": res_a.outputs[0].diagnostics, "boundary_residuals": res_a.outputs[0].boundary_residuals,
        "final_id_nd": float(res_a.outputs[0].current_id[-1].item()),
    })
    _write_json(out / "model_B" / "model_b_summary.json", {
        "model_type": res_b.model_type, "expr": str(res_b.spec.sympy_expr),
        "active_edges": res_b.spec.active_edges, "omitted_terms": res_b.spec.omitted_terms,
        "metadata": res_b.metadata, "diagnostics": res_b.outputs[0].diagnostics,
        "final_id_nd": float(res_b.outputs[0].current_id[-1].item()),
    })

    ab_variants = {}
    for var in ("BASELINE", "TEMPERATURE_ONLY", "STRESS_ONLY", "NO_INTERACTION", "CONSTANT_PROPERTY"):
        c_ab = compare_model_a_vs_b(cfg, model_b_type=var)
        ab_variants[var] = {k: v for k, v in c_ab.items() if k not in ("res_a", "res_b")}
    _write_json(out / "model_comparison" / "model_a_vs_b.json", ab_variants)

    # 2. Data generation & Stage 1 Discovery
    log("2/7 Data generation & Joint/Hybrid/Staged discovery (+ PySR)...")
    ds = generate_dataset(cfg, coupling_name="linear_interaction", noise_level=0.01, n_sensors=4)
    truth_expr = ds["evaluation_only"]["spec"].sympy_expr
    true_coeffs = ds["evaluation_only"]["spec"].true_coeffs

    stage1 = {}
    for sched in ("joint", "hybrid", "staged"):
        res = discover_coupling(
            cfg,
            ds,
            schedule=sched,
            stage_a_steps=int(prof["stage_a_steps"]),
            stage_b_steps=int(prof["stage_b_steps"]),
            lr=0.8,
            loss_weights=(0.05, 0.005, 1e-5),
            use_pysr=(use_pysr and sched in ("joint", "hybrid")),
            pysr_iterations=int(prof["pysr_iterations"]),
        )
        pr = term_precision_recall(res.pysindy_expr, truth_expr, tol=0.03)
        stage1[sched] = {
            "coeffs": res.coeffs,
            "rel_errors": coefficient_relative_errors(res.coeffs, true_coeffs),
            "pysindy_expr": str(res.pysindy_expr),
            "pysr_expr": str(res.pysr_expr) if res.pysr_expr is not None else None,
            "precision": pr["precision"],
            "recall": pr["recall"],
            "n_evals": res.n_evals,
            "train_nrmse": evaluate_regime_nrmse(cfg, ds, res, "train_idx"),
            "test_nrmse": evaluate_regime_nrmse(cfg, ds, res, "test_idx"),
        }

    best_schedule = min(stage1, key=lambda s: stage1[s]["test_nrmse"])

    ds_pass = generate_dataset(cfg, noise_level=0.005, n_sensors=4, include_mechanical_variants=False)
    res_wrong = discover_coupling(cfg, ds_pass, schedule="staged", stage_a_steps=3, stage_b_steps=0, lr=0.8)
    wrong_expr = sp.Integer(1) + sp.Float(round(res_wrong.coeffs["a1"], 4)) * sp.Symbol("theta")
    wrong_diag = detect_good_fit_wrong_equation(
        evaluate_regime_nrmse(cfg, ds_pass, res_wrong, "train_idx"),
        evaluate_regime_nrmse(cfg, ds_pass, res_wrong, "test_idx"),
        term_precision_recall(wrong_expr, truth_expr, tol=0.02),
        fit_threshold=0.05,
    )
    _write_json(out / "discovery" / "discovery_results.json", {"schedules": stage1, "best_schedule": best_schedule, "good_fit_wrong_equation": wrong_diag})

    # 3. Identifiability & Confounding
    log("3/7 Identifiability (JVP FIM + true nonlinear profiles) & 3-way confounding...")
    structural = structural_lumped_check()
    ds_top2 = generate_dataset(cfg, noise_level=0.05, n_sensors=2, layout="top_only", include_mechanical_variants=False)
    rep_passive = analyze_identifiability(cfg, ds_pass["observables"])
    rep_top2 = analyze_identifiability(cfg, ds_top2["observables"])
    rep_full = analyze_identifiability(cfg, ds["observables"], compute_true_profiles=True)
    ident_cmp = {
        "passive_4sens": {"status": rep_passive.overall_status, "condition_number": rep_passive.condition_number, "term_status": rep_passive.term_status},
        "top2_5pct": {"status": rep_top2.overall_status, "condition_number": rep_top2.condition_number, "term_status": rep_top2.term_status},
        "active_4sens": {"status": rep_full.overall_status, "condition_number": rep_full.condition_number, "term_status": rep_full.term_status},
    }
    ident_detail = {
        "overall_status": rep_full.overall_status,
        "message": rep_full.message,
        "term_status": rep_full.term_status,
        "cramer_rao_se": rep_full.cramer_rao_se,
        "fisher_quadratic_intervals": rep_full.fisher_quadratic_intervals,
        "profile_intervals": rep_full.profile_intervals,
        "profile_curves": rep_full.profile_curves,
        "profile_flat_flags": rep_full.profile_flat_flags,
        "condition_number": rep_full.condition_number,
        "eigenvalues": rep_full.eigenvalues,
    }
    confounding = run_confounding_study(cfg)
    _write_json(out / "identifiability" / "identifiability.json", {"structural": structural, "comparison": ident_cmp, "full_detail": ident_detail, "confounding": confounding})

    # 4. Hidden fields, Uncertainty, Constraints
    log("4/7 Sensor-assimilated hidden fields, multi-trial UQ calibration, & 6-decoy constraints...")
    hidden = compare_observed_vs_hidden(cfg, sensor_counts=(1, 2, 4, 6), noise_level=0.01)
    _write_json(out / "hidden_fields" / "hidden_fields.json", hidden)

    ensemble = run_bootstrap_ensemble(
        cfg, ds, n_members=int(prof["ensemble_members"]), use_pysr_seeds=use_pysr, pysr_iterations=int(prof["pysr_iterations"]), schedule="joint"
    )
    uq = evaluate_noise_robustness_and_calibration(
        cfg,
        noise_levels=(0.0, 0.01, 0.05, 0.10),
        n_calibration_trials=int(prof["calibration_trials"]),
        n_ensemble=int(prof["ensemble_members"]),
    )
    _write_json(out / "uncertainty" / "uncertainty_calibration.json", {"ensemble": ensemble, "uncertainty": uq})

    constraints = evaluate_decoys_and_ablation(cfg)
    _write_json(out / "constraints" / "constraints_ablation.json", constraints)

    # 5. Active OED & Closed Loop
    log("5/7 Active OED policy comparison & closed-loop rediscovery...")
    oed = compare_design_policies(cfg, ds["observables"], target_rel_se=0.25)
    cands = build_candidate_pool(cfg)
    ranked_cands = rank_candidate_experiments(cfg, ds_pass["observables"], ds_pass["observables"]["train_idx"], cands)
    _write_json(out / "active_oed" / "oed_results.json", {
        "oed": oed,
        "ranked_from_passive": [
            {"label": r["candidate"].label, "kind": r["candidate"].kind, "d_opt_gain": r["d_opt_gain"], "discrimination_score": r["discrimination_score"], "total_score": r["total_score"]}
            for r in ranked_cands
        ],
    })

    closed_loop = run_closed_loop(
        cfg,
        max_iters=4,
        noise_level=0.01,
        checkpoint_path=out / "closed_loop" / "closed_loop_checkpoint.json",
        use_pysr=use_pysr,
    )
    _write_json(out / "closed_loop" / "closed_loop_trajectory.json", closed_loop)

    # 6. Independent Validation & Generalization
    log("6/7 3-level validation (Independent 3-physics FVM/Elasticity) & generalization...")
    validation = run_three_level_validation(cfg, real_csv_path=Path("protocol/measurements_template.csv"))
    _write_json(out / "validation" / "validation_results.json", validation)

    generalization = evaluate_generalization(cfg)
    scaling = coarse_to_fine_warmstart(cfg, fine_nx=int(cfg["solver"]["nx"]) + 2, fine_ny=int(cfg["solver"]["ny"]) + 2)
    _write_json(out / "generalization" / "generalization_scaling.json", {"generalization": generalization, "scaling": scaling})

    # 7. Assemble unified report & plots
    log("7/7 Generating diagnostic plots and final report...")
    runtime_s = time.perf_counter() - t_start
    report = {
        "metadata": {
            "profile": profile,
            "seed": int(cfg["seed"]),
            "nx": int(cfg["solver"]["nx"]),
            "ny": int(cfg["solver"]["ny"]),
            "steps": int(cfg["solver"]["steps"]),
            "picard_iters": int(cfg["solver"]["picard_iters"]),
            "use_pysr": bool(use_pysr),
            "runtime_s": runtime_s,
        },
        "true_expr": str(truth_expr),
        "true_coeffs": true_coeffs,
        "best_schedule": best_schedule,
        "stage1_hybrid": stage1["hybrid"],
        "stage1_all_schedules": stage1,
        "model_ab_variants": ab_variants,
        "good_fit_wrong_equation": wrong_diag,
        "structural": structural,
        "identifiability_comparison": ident_cmp,
        "identifiability_full_detail": ident_detail,
        "confounding": confounding,
        "hidden_fields": hidden,
        "ensemble": ensemble,
        "uncertainty": uq,
        "constraints_ablation": constraints,
        "oed": oed,
        "top_recommended_experiment": {
            "label": ranked_cands[0]["candidate"].label,
            "kind": ranked_cands[0]["candidate"].kind,
            "d_opt_gain": ranked_cands[0]["d_opt_gain"],
        },
        "closed_loop": closed_loop,
        "validation": validation,
        "generalization": generalization,
        "scaling": scaling,
    }

    plot_paths = generate_aimed_plots(report, out / "plots")
    report["plots"] = plot_paths
    _write_json(out / "reports" / "final_report.json", report)
    (out / "logs" / "pipeline.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    log(f"AIMED pipeline complete in {runtime_s:.1f}s -> {out / 'reports' / 'final_report.json'}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the complete AIMED pipeline.")
    parser.add_argument("--config", default=None)
    parser.add_argument("--output", default="results_final")
    parser.add_argument("--profile", default="standard", choices=["quick", "standard", "full"])
    parser.add_argument("--pysr", action="store_true")
    args = parser.parse_args()
    run_aimed_pipeline(args.config, args.output, profile=args.profile, use_pysr=args.pysr)


if __name__ == "__main__":
    main()
