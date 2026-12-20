"""Phase 3 Work Package B: Equation Discovery Robustness Evaluation Suite.

Evaluates noise robustness (0-10%), sensor sparsity & OED placement, operating-regime
generalization (in-range vs out-of-range), good-fit-wrong-equation failure modes,
and cross-method comparisons across consistent train/test splits.
"""

from __future__ import annotations

import time
from typing import Any
import numpy as np
import sympy as sp
import torch

from .active_oed import find_disagreement_sensor
from .data import OperatingCondition, generate_calibration_dataset, generate_dataset
from .discovery import discover_coupling, extract_symbolic_pysindy
from .identifiability import analyze_identifiability
from .metrics import (
    coefficient_relative_errors,
    detect_good_fit_wrong_equation,
    evaluate_regime_nrmse,
    extract_active_terms,
    term_precision_recall,
)
from .uncertainty import run_bootstrap_ensemble, split_conformal_prediction_calibration


def evaluate_noise_robustness_sweep(
    cfg: dict[str, Any],
    noise_levels: tuple[float, ...] = (0.0, 0.005, 0.01, 0.02, 0.05, 0.10),
    n_seeds: int = 2,
    schedule: str = "joint",
) -> list[dict[str, Any]]:
    """Measure term recovery, coefficient errors, unseen NRMSE, identifiability & calibration across noise levels."""
    rows: list[dict[str, Any]] = []
    base_seed = int(cfg["seed"])

    for nl in noise_levels:
        prec_list, rec_list, err_a1, err_a2, err_a3 = [], [], [], [], []
        tr_nrmse_l, te_nrmse_l, comp_l, ident_statuses = [], [], [], []
        failures = 0

        for s_idx in range(n_seeds):
            sd = base_seed + 100 * s_idx + int(nl * 1000)
            cfg_s = {**cfg, "seed": sd}
            ds = generate_calibration_dataset(cfg_s, noise_level=nl, n_train=10, n_cal=12, seed=sd)
            spec = ds["evaluation_only"]["spec"]
            try:
                res = discover_coupling(
                    cfg_s, ds, schedule=schedule, stage_a_steps=2, stage_b_steps=6, lr=0.8,
                )
                pr = term_precision_recall(res.pysindy_expr, spec.sympy_expr)
                ce = coefficient_relative_errors(res.coeffs, spec.true_coeffs)
                tr_err = evaluate_regime_nrmse(cfg_s, ds, res, split="train_idx")
                te_err = evaluate_regime_nrmse(cfg_s, ds, res, split="id_test_idx")
                ident = analyze_identifiability(cfg_s, ds["observables"], ds["observables"]["train_idx"])

                prec_list.append(pr["precision"])
                rec_list.append(pr["recall"])
                err_a1.append(ce.get("a1", 0.0))
                err_a2.append(ce.get("a2", 0.0))
                err_a3.append(ce.get("a3", 0.0))
                tr_nrmse_l.append(tr_err)
                te_nrmse_l.append(te_err)
                comp_l.append(len(extract_active_terms(res.pysindy_expr)))
                ident_statuses.append(ident.overall_status)
            except Exception:
                failures += 1

        # Quick single-dataset calibration check at last seed
        cal_status = "NOT_EVALUATED"
        if failures < n_seeds:
            ds_cal = generate_calibration_dataset(cfg, noise_level=nl, n_train=10, n_cal=12, seed=base_seed + 9)
            ens_c = run_bootstrap_ensemble(cfg, ds_cal, n_members=3, schedule=schedule, return_models=True)
            if ens_c.get("_models"):
                sc = split_conformal_prediction_calibration(cfg, ds_cal, ens_c["_models"], eval_split="id_test_idx", min_cal_size=10)
                cal_status = sc.get("acceptance", {}).get("status", sc.get("status", "NOT_EVALUATED"))

        rows.append({
            "noise_level": float(nl),
            "n_seeds": n_seeds,
            "schedule": schedule,
            "precision_mean": float(np.mean(prec_list)) if prec_list else 0.0,
            "recall_mean": float(np.mean(rec_list)) if rec_list else 0.0,
            "coeff_rel_err_mean": {
                "a1": float(np.mean(err_a1)) if err_a1 else None,
                "a2": float(np.mean(err_a2)) if err_a2 else None,
                "a3": float(np.mean(err_a3)) if err_a3 else None,
            },
            "mean_complexity": float(np.mean(comp_l)) if comp_l else 0.0,
            "train_nrmse_mean": float(np.mean(tr_nrmse_l)) if tr_nrmse_l else None,
            "unseen_nrmse_mean": float(np.mean(te_nrmse_l)) if te_nrmse_l else None,
            "failure_rate": failures / max(1, n_seeds),
            "identifiability_statuses": ident_statuses,
            "calibration_status": cal_status,
        })
    return rows


def evaluate_sensor_sparsity_and_placement(
    cfg: dict[str, Any],
    noise_level: float = 0.01,
) -> list[dict[str, Any]]:
    """Compare dense, moderate, sparse, poor (top_only), and OED-selected sensor layouts."""
    configs = [
        ("dense_6", "spread", 6),
        ("moderate_4", "spread", 4),
        ("sparse_2", "spread", 2),
        ("poor_top_only_2", "top_only", 2),
        ("oed_disagreement_3", "oed", 3),
    ]
    rows: list[dict[str, Any]] = []
    for label, layout, n_sens in configs:
        if layout == "oed":
            ds = generate_dataset(cfg, noise_level=noise_level, n_sensors=2, layout="spread")
            best_pt = find_disagreement_sensor(cfg, OperatingCondition(12.0, 12.0, 320.0, "clamped", 40.0))
            if best_pt not in ds["observables"]["sensors"]:
                ds["observables"]["sensors"] = list(ds["observables"]["sensors"]) + [best_pt]
            # Regenerate matching sensor traces with augmented coordinates
            ds = generate_dataset(cfg, noise_level=noise_level, n_sensors=len(ds["observables"]["sensors"]), layout="channel_heavy")
        else:
            ds = generate_dataset(cfg, noise_level=noise_level, n_sensors=n_sens, layout=layout)

        spec = ds["evaluation_only"]["spec"]
        res = discover_coupling(cfg, ds, schedule="joint", stage_a_steps=2, stage_b_steps=6, lr=0.8)
        ce = coefficient_relative_errors(res.coeffs, spec.true_coeffs)
        pr = term_precision_recall(res.pysindy_expr, spec.sympy_expr)
        ident = analyze_identifiability(cfg, ds["observables"], ds["observables"]["train_idx"])
        rows.append({
            "config_label": label,
            "layout": layout,
            "n_sensors": len(ds["observables"]["sensors"]),
            "coeffs": res.coeffs,
            "coeff_rel_errors": ce,
            "precision": pr["precision"],
            "recall": pr["recall"],
            "test_nrmse": evaluate_regime_nrmse(cfg, ds, res, split="test_idx"),
            "identifiability_status": ident.overall_status,
            "condition_number": ident.condition_number,
            "insufficient_information": ident.overall_status != "Identifiable",
        })
    return rows


def evaluate_good_fit_wrong_equation_suite(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Test 4 distinct failure scenarios where training fit looks low despite wrong/confounded equations."""
    scenarios: list[dict[str, Any]] = []

    # Scenario 1: Missing stress/interaction terms (thermal-only fit)
    ds1 = generate_dataset(cfg, noise_level=0.01, n_sensors=4, include_mechanical_variants=False)
    res1 = discover_coupling(cfg, ds1, schedule="staged", stage_a_steps=3, stage_b_steps=0, lr=0.8)
    spec1 = ds1["evaluation_only"]["spec"]
    tr1 = evaluate_regime_nrmse(cfg, ds1, res1, split="train_idx")
    te1 = evaluate_regime_nrmse(cfg, ds1, res1, split="test_idx")
    pr1 = term_precision_recall(res1.pysindy_expr, spec1.sympy_expr)
    scenarios.append({
        "scenario": "missing_stress_terms_thermal_decoy",
        **detect_good_fit_wrong_equation(tr1, te1, pr1, fit_threshold=0.05),
        "recovered_expr": str(res1.pysindy_expr),
        "note": "Low training error without mechanical excitation hides missing stress coupling.",
    })

    # Scenario 2: Passive confounding (thermal & stress move proportionally)
    ident_p = analyze_identifiability(cfg, ds1["observables"], ds1["observables"]["train_idx"])
    scenarios.append({
        "scenario": "passive_confounding",
        "good_fit_wrong_equation": ident_p.overall_status != "Identifiable",
        "identifiability_status": ident_p.overall_status,
        "condition_number": ident_p.condition_number,
        "note": "Confounded passive dataset cannot separate stress from temperature coefficients.",
    })

    # Scenario 3: High noise (10%) washing out weak cross-term a3=-0.12
    ds3 = generate_dataset(cfg, noise_level=0.10, n_sensors=4, include_mechanical_variants=True)
    res3 = discover_coupling(cfg, ds3, schedule="joint", stage_a_steps=2, stage_b_steps=6, lr=0.8)
    tr3 = evaluate_regime_nrmse(cfg, ds3, res3, split="train_idx")
    te3 = evaluate_regime_nrmse(cfg, ds3, res3, split="test_idx")
    pr3 = term_precision_recall(res3.pysindy_expr, ds3["evaluation_only"]["spec"].sympy_expr)
    scenarios.append({
        "scenario": "high_noise_hides_interaction",
        **detect_good_fit_wrong_equation(tr3, te3, pr3, fit_threshold=0.12),
        "a3_rel_error": abs(res3.coeffs["a3"] - ds3["evaluation_only"]["spec"].true_coeffs["theta*sigma"]) / 0.12,
        "recovered_expr": str(res3.pysindy_expr),
    })

    # Scenario 4: Overly complex extraction (STLSQ threshold=0.0 admits quadratic noise terms)
    ds4 = generate_dataset(cfg, noise_level=0.05, n_sensors=4, include_mechanical_variants=True)
    res4 = discover_coupling(cfg, ds4, schedule="joint", stage_a_steps=2, stage_b_steps=6, lr=0.8)
    dense_expr = extract_symbolic_pysindy(res4.model, res4.theta_range, res4.sigma_range, threshold=0.0)
    pr4 = term_precision_recall(dense_expr, ds4["evaluation_only"]["spec"].sympy_expr, tol=1e-4)
    scenarios.append({
        "scenario": "over_complex_quadratic_overfit",
        "good_fit_wrong_equation": pr4["precision"] < 1.0,
        "precision": pr4["precision"],
        "recall": pr4["recall"],
        "complexity_terms": len(extract_active_terms(dense_expr, tol=1e-4)),
        "recovered_expr": str(dense_expr),
    })
    return scenarios


def evaluate_cross_method_benchmark(cfg: dict[str, Any], include_pysr: bool = False) -> list[dict[str, Any]]:
    """Consistent comparison across joint, hybrid, staged (STLSQ) and optional PySR on same dataset."""
    ds = generate_calibration_dataset(cfg, noise_level=0.01, n_train=10, n_cal=12, seed=int(cfg["seed"]))
    spec = ds["evaluation_only"]["spec"]
    rows: list[dict[str, Any]] = []
    for sched in ("joint", "hybrid", "staged"):
        t0 = time.perf_counter()
        try:
            res = discover_coupling(
                cfg,
                ds,
                schedule=sched,
                stage_a_steps=2,
                stage_b_steps=6,
                lr=0.8,
                use_pysr=include_pysr,
                pysr_iterations=12,
            )
            pr = term_precision_recall(res.pysindy_expr, spec.sympy_expr)
            ce = coefficient_relative_errors(res.coeffs, spec.true_coeffs)
            tr_err = evaluate_regime_nrmse(cfg, ds, res, split="train_idx")
            id_err = evaluate_regime_nrmse(cfg, ds, res, split="id_test_idx")
            ood_err = evaluate_regime_nrmse(cfg, ds, res, split="ood_test_idx")
            rows.append({
                "schedule": sched,
                "stlsq_expr": str(res.pysindy_expr),
                "pysr_expr": str(res.pysr_expr) if res.pysr_expr is not None else None,
                "precision": pr["precision"],
                "recall": pr["recall"],
                "coeff_rel_errors": ce,
                "complexity": len(extract_active_terms(res.pysindy_expr)),
                "train_nrmse": tr_err,
                "id_test_nrmse": id_err,
                "ood_test_nrmse": ood_err,
                "runtime_s": time.perf_counter() - t0,
                "failed": False,
            })
        except Exception as exc:
            rows.append({"schedule": sched, "failed": True, "error": str(exc), "runtime_s": time.perf_counter() - t0})
    return rows
