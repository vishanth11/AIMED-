"""Module 2.4 / Phase 3 Work Package A:
Decomposed Uncertainty Quantification, Configurable Bootstrap Modes,
PySR Seed Stability, Ordinary/Normalized/Cross-Conformal Calibration,
and Statistical Acceptance Rules.
"""

from __future__ import annotations

import math
import time
from typing import Any
import numpy as np
from scipy.stats import norm, t as student_t
import torch

from .data import generate_calibration_dataset, generate_dataset
from .discovery import (
    discover_coupling,
    extract_symbolic_pysr,
    extract_symbolic_pysr_detailed,
)
from .metrics import evaluate_regime_nrmse, extract_active_terms
from .simulator import SiCMOSFETSimulator


PHASE3_ACCEPTANCE_STATUSES = (
    "CALIBRATED_UNDER_TESTED_DISTRIBUTION",
    "UNDER_COVERING",
    "OVER_COVERING",
    "INSUFFICIENT_EVIDENCE",
    "FAILED",
    "NOT_EVALUATED",
)


def wilson_confidence_interval(hits: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Compute exact 95% Wilson score confidence interval for binomial coverage."""
    if total <= 0:
        return (0.0, 1.0)
    p = hits / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (max(0.0, float(center - half)), min(1.0, float(center + half)))


def classify_calibration_status(
    hits_by_level: dict[str, int],
    trials_by_level: dict[str, int],
    min_trials: int = 10,
    tol_90: float = 0.08,
) -> dict[str, Any]:
    """Backward-compatible wrapper preserving earlier status labels plus Phase 3 mapping."""
    p3 = classify_phase3_acceptance(hits_by_level, trials_by_level, min_obs=min_trials, tol_90=tol_90)
    status_map = {
        "NOT_EVALUATED": "CALIBRATION_UNAVAILABLE",
        "INSUFFICIENT_EVIDENCE": "INSUFFICIENT_EVALUATION",
        "CALIBRATED_UNDER_TESTED_DISTRIBUTION": "CALIBRATED",
        "UNDER_COVERING": "UNDER_COVERING",
        "OVER_COVERING": "OVER_COVERING",
        "FAILED": "CALIBRATION_UNAVAILABLE",
    }
    return {**p3, "phase3_status": p3["status"], "status": status_map.get(p3["status"], p3["status"])}


def classify_phase3_acceptance(
    hits_by_level: dict[str, int],
    obs_by_level: dict[str, int],
    min_obs: int = 20,
    tol_90: float = 0.08,
    max_width_to_signal: float | None = None,
    width_to_signal_90: float | None = None,
) -> dict[str, Any]:
    """Strict statistical acceptance rule across 50/80/90/95% levels and interval sharpness."""
    n_90 = int(obs_by_level.get("90", 0))
    if n_90 <= 0:
        return {"status": "NOT_EVALUATED", "reason": "Zero calibration/test observations evaluated."}
    if n_90 < min_obs:
        emp_90 = hits_by_level["90"] / n_90
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "empirical_90": float(emp_90),
            "wilson_ci_90": wilson_confidence_interval(hits_by_level["90"], n_90),
            "reason": f"Only {n_90} observations evaluated (< {min_obs} required for statistically defensible calibration designation).",
        }

    emp_90 = hits_by_level["90"] / n_90
    lo_90, hi_90 = wilson_confidence_interval(hits_by_level["90"], n_90)
    in_ci = lo_90 <= 0.90 <= hi_90
    within_tol = abs(emp_90 - 0.90) <= tol_90

    per_level: dict[str, Any] = {}
    for lvl in ("50", "80", "90", "95"):
        nt = int(obs_by_level.get(lvl, 0))
        ht = int(hits_by_level.get(lvl, 0))
        nom = float(lvl) / 100.0
        emp = ht / nt if nt > 0 else 0.0
        ci = wilson_confidence_interval(ht, nt)
        per_level[lvl] = {
            "nominal": nom,
            "empirical": float(emp),
            "miss_rate": float(1.0 - emp),
            "wilson_ci_95": ci,
            "n_obs": nt,
            "nominal_within_ci": bool(ci[0] <= nom <= ci[1]),
        }

    sharpness_ok = True
    if max_width_to_signal is not None and width_to_signal_90 is not None:
        sharpness_ok = width_to_signal_90 <= max_width_to_signal

    all_close = all(v["nominal_within_ci"] or abs(v["empirical"] - v["nominal"]) <= 0.12 for v in per_level.values())
    if not sharpness_ok:
        status = "OVER_COVERING"
        reason = f"Intervals achieve coverage via excessive width (width/signal={width_to_signal_90:.3f} > {max_width_to_signal:.3f})."
    elif (in_ci or within_tol) and all_close:
        status = "CALIBRATED_UNDER_TESTED_DISTRIBUTION"
        reason = (
            f"Empirical coverage matches nominal targets under tested distribution "
            f"(90% emp={emp_90:.3f}, Wilson CI=[{lo_90:.3f}, {hi_90:.3f}])."
        )
    elif emp_90 < 0.90 and (not in_ci or emp_90 < 0.90 - tol_90):
        status = "UNDER_COVERING"
        reason = f"Empirical 90% coverage ({emp_90:.3f}, CI=[{lo_90:.3f}, {hi_90:.3f}]) is below target 0.900."
    elif emp_90 > 0.90 and (not in_ci or emp_90 > 0.90 + tol_90):
        status = "OVER_COVERING"
        reason = f"Empirical 90% coverage ({emp_90:.3f}, CI=[{lo_90:.3f}, {hi_90:.3f}]) exceeds target 0.900."
    else:
        status = "UNDER_COVERING" if emp_90 < 0.90 else "OVER_COVERING"
        reason = f"Empirical coverage deviates from nominal across tested levels (90% emp={emp_90:.3f})."

    return {
        "status": status,
        "empirical_90": float(emp_90),
        "wilson_ci_90": (lo_90, hi_90),
        "per_level": per_level,
        "sharpness_ok": sharpness_ok,
        "reason": reason,
    }


def _predict_ensemble_observables(
    cfg: dict[str, Any],
    obs: dict[str, Any],
    indices: np.ndarray,
    models: list[Any],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    """Evaluate coupling ensemble across time horizons & conditions -> (mean_mat, std_mat, y_mat, preds_mat, max_picard)."""
    sim = SiCMOSFETSimulator(cfg)
    conds = obs["conditions"]
    sensors = obs["sensors"]
    n_idx = len(indices)
    steps = int(cfg["solver"]["steps"])
    preds = np.zeros((len(models), n_idx, steps), dtype=float)
    max_picard = 0.0

    with torch.no_grad():
        for m_idx, mdl in enumerate(models):
            def _law(th, sh, _em, _mdl=mdl):
                return torch.clamp(_mdl(th, sh), min=1e-3)

            for row_i, cond_i in enumerate(indices):
                c = conds[int(cond_i)]
                out = sim.simulate(
                    vds_V=c.vds_V,
                    vgs_V=c.vgs_V,
                    tamb_K=c.tamb_K,
                    coupling_fn=_law,
                    sensor_coords=sensors,
                    side_mode=c.side_mode,
                    top_traction_MPa=c.top_traction_MPa,
                )
                preds[m_idx, row_i, :] = out.current_id.detach().cpu().numpy()
                max_picard = max(max_picard, float(out.diagnostics.get("picard_residual", 0.0)))

    y_true = np.stack([np.asarray(obs["obs_id"][int(i)], dtype=float) for i in indices], axis=0)
    mean_mat = np.mean(preds, axis=0)
    std_mat = np.std(preds, axis=0, ddof=1) if len(models) > 1 else np.zeros((n_idx, steps), dtype=float)
    return mean_mat, std_mat, y_true, preds, max_picard


def run_bootstrap_ensemble(
    cfg: dict[str, Any],
    dataset: dict[str, Any],
    n_members: int = 5,
    use_pysr_seeds: bool = False,
    pysr_iterations: int = 15,
    schedule: str = "joint",
    bootstrap_mode: str = "ordinary",
    return_models: bool = False,
) -> dict[str, Any]:
    """Train ensemble via ordinary, residual, parametric, block, or hierarchical bootstrap (zero val/test leakage)."""
    obs = dataset["observables"]
    base_train = np.asarray(obs["train_idx"], dtype=int)
    cal_or_val = set(int(i) for i in obs.get("cal_idx", obs.get("val_idx", [])))
    test_set = set(int(i) for i in obs.get("test_idx", [])) | set(int(i) for i in obs.get("id_test_idx", []))
    assert set(int(i) for i in base_train).isdisjoint(cal_or_val), "Data leakage: train_idx overlaps cal/val_idx!"
    assert set(int(i) for i in base_train).isdisjoint(test_set), "Data leakage: train_idx overlaps test_idx!"

    rng = np.random.default_rng(int(cfg["seed"]) + 101)
    conds = obs["conditions"]
    term_counts: dict[str, int] = {}
    form_counts: dict[str, int] = {}
    coeff_samples: dict[str, list[float]] = {"a1": [], "a2": [], "a3": []}
    pysr_forms: list[str] = []
    pysr_details: list[dict[str, Any]] = []
    trained_models: list[Any] = []
    replicate_log: list[dict[str, Any]] = []
    n_failed = 0

    # For residual or parametric bootstrap, obtain base fit residuals on training set only
    base_id_hat = base_ts_hat = base_resid_id = base_resid_ts = None
    if bootstrap_mode in ("residual", "parametric"):
        base_res = discover_coupling(
            cfg,
            {"observables": obs, "evaluation_only": dataset.get("evaluation_only", {})},
            schedule=schedule,
            stage_a_steps=2,
            stage_b_steps=6,
            lr=0.8,
            loss_weights=(0.05, 0.005, 1e-5),
        )
        sim_b = SiCMOSFETSimulator(cfg)
        id_hats, ts_hats = [], []
        with torch.no_grad():
            for k in range(len(conds)):
                c = conds[k]
                out_b = sim_b.simulate(
                    vds_V=c.vds_V,
                    vgs_V=c.vgs_V,
                    tamb_K=c.tamb_K,
                    coupling_fn=lambda th, sh, em, _m=base_res.model: _m(th, sh, em, use_nn=True),
                    sensor_coords=obs["sensors"],
                    side_mode=c.side_mode,
                    top_traction_MPa=c.top_traction_MPa,
                )
                id_hats.append(out_b.current_id.cpu().numpy())
                ts_hats.append(out_b.temp_sensors.cpu().numpy())
        base_id_hat = np.stack(id_hats)
        base_ts_hat = np.stack(ts_hats)
        base_resid_id = obs["obs_id"][base_train] - base_id_hat[base_train]
        base_resid_id = base_resid_id - np.mean(base_resid_id, axis=0, keepdims=True)
        base_resid_ts = obs["obs_ts"][base_train] - base_ts_hat[base_train]
        base_resid_ts = base_resid_ts - np.mean(base_resid_ts, axis=0, keepdims=True)

    # Hierarchical strata: mechanical free vs clamped/loaded operating groups
    free_grp = np.array([i for i in base_train if conds[int(i)].side_mode == "free"], dtype=int)
    mech_grp = np.array([i for i in base_train if conds[int(i)].side_mode != "free"], dtype=int)

    for m in range(n_members):
        t0 = time.perf_counter()
        rep_seed = int(cfg["seed"]) + 17 * (m + 1)
        obs_m = dict(obs)
        if bootstrap_mode == "hierarchical" and len(free_grp) > 0 and len(mech_grp) > 0:
            s_f = rng.choice(free_grp, size=len(free_grp), replace=True)
            s_m = rng.choice(mech_grp, size=len(mech_grp), replace=True)
            boot_idx = np.sort(np.concatenate([s_f, s_m]))
        elif bootstrap_mode == "residual" and base_id_hat is not None and base_resid_id is not None:
            boot_idx = base_train.copy()
            pick = rng.integers(0, len(base_train), size=len(base_train))
            new_id = np.array(obs["obs_id"], copy=True)
            new_ts = np.array(obs["obs_ts"], copy=True)
            new_id[base_train] = base_id_hat[base_train] + base_resid_id[pick]
            new_ts[base_train] = base_ts_hat[base_train] + base_resid_ts[pick]
            obs_m["obs_id"] = new_id
            obs_m["obs_ts"] = new_ts
        elif bootstrap_mode == "parametric" and base_id_hat is not None:
            boot_idx = base_train.copy()
            nl_eff = max(float(obs.get("noise_level", 0.01)), 1e-4)
            new_id = np.array(obs["obs_id"], copy=True)
            new_ts = np.array(obs["obs_ts"], copy=True)
            new_id[base_train] = base_id_hat[base_train] + rng.normal(0.0, nl_eff * obs["scales"]["id"], size=base_id_hat[base_train].shape)
            new_ts[base_train] = base_ts_hat[base_train] + rng.normal(0.0, nl_eff * obs["scales"]["ts"], size=base_ts_hat[base_train].shape)
            obs_m["obs_id"] = new_id
            obs_m["obs_ts"] = new_ts
        else:
            # Ordinary & block bootstrap resample whole condition trajectories (all time steps per block)
            boot_idx = np.sort(rng.choice(base_train, size=len(base_train), replace=True))

        obs_m["train_idx"] = boot_idx
        ds_m = {"observables": obs_m, "evaluation_only": dataset.get("evaluation_only", {})}
        cfg_m = {**cfg, "seed": rep_seed}
        try:
            res = discover_coupling(
                cfg_m,
                ds_m,
                schedule=schedule,
                stage_a_steps=2,
                stage_b_steps=6,
                lr=0.8,
                loss_weights=(0.05, 0.005, 1e-5),
            )
            trained_models.append(res.model)
            for k in ("a1", "a2", "a3"):
                coeff_samples[k].append(res.coeffs[k])
            terms = sorted(extract_active_terms(res.pysindy_expr, tol=0.03))
            for t_name in terms:
                term_counts[t_name] = term_counts.get(t_name, 0) + 1
            form_key = " + ".join(terms)
            form_counts[form_key] = form_counts.get(form_key, 0) + 1

            train_err = float(res.loss_history[-1]) if res.loss_history else None
            val_err = (
                evaluate_regime_nrmse(cfg_m, dataset, res, split="val_idx")
                if "clean_id" in dataset.get("evaluation_only", {}) and len(obs.get("val_idx", [])) > 0
                else None
            )

            if use_pysr_seeds:
                sr = extract_symbolic_pysr_detailed(
                    res.model, res.theta_range, res.sigma_range, niterations=pysr_iterations, seed=rep_seed
                )
                pysr_details.append(sr)
                if sr.get("success") and sr.get("expr"):
                    pysr_forms.append(sr["expr"])

            replicate_log.append({
                "member": m,
                "seed": rep_seed,
                "bootstrap_mode": bootstrap_mode,
                "sample_indices": boot_idx.tolist(),
                "schedule": schedule,
                "recovered_terms": terms,
                "coeffs": res.coeffs,
                "converged": True,
                "failed": False,
                "final_loss": train_err,
                "val_nrmse": val_err,
                "runtime_s": time.perf_counter() - t0,
            })
        except Exception as exc:
            n_failed += 1
            replicate_log.append({
                "member": m,
                "seed": rep_seed,
                "bootstrap_mode": bootstrap_mode,
                "sample_indices": boot_idx.tolist(),
                "schedule": schedule,
                "converged": False,
                "failed": True,
                "error": str(exc),
                "runtime_s": time.perf_counter() - t0,
            })

    summary: dict[str, Any] = {}
    n_ok = max(1, len(trained_models))
    df_t = max(1, n_ok - 1)
    for k, vals in coeff_samples.items():
        arr = np.asarray(vals, dtype=float)
        mean_v = float(np.mean(arr)) if len(arr) else 0.0
        sd_v = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
        se_pred_v = sd_v * math.sqrt(1.0 + 1.0 / n_ok) if n_ok > 1 else sd_v
        intervals = {}
        for lvl in (0.50, 0.80, 0.90, 0.95):
            alpha = 1.0 - lvl
            q_lo, q_hi = np.quantile(arr, [0.5 * alpha, 1.0 - 0.5 * alpha]) if len(arr) else (0.0, 0.0)
            z = float(norm.ppf(1.0 - 0.5 * alpha))
            t_crit = float(student_t.ppf(1.0 - 0.5 * alpha, df=df_t))
            intervals[f"{int(lvl*100)}"] = {
                "quantile": (float(q_lo), float(q_hi)),
                "gaussian": (mean_v - z * sd_v, mean_v + z * sd_v),
                "student_t": (mean_v - t_crit * se_pred_v, mean_v + t_crit * se_pred_v),
            }
        summary[k] = {
            "mean": mean_v,
            "sd": sd_v,
            "se": sd_v,
            "samples": arr.tolist(),
            "intervals": intervals,
            "ci90": intervals["90"]["quantile"],
            "ci90_student_t": intervals["90"]["student_t"],
        }

    term_freq = {t_name: c / n_ok for t_name, c in term_counts.items()}
    out: dict[str, Any] = {
        "n_members": n_members,
        "n_valid_members": len(trained_models),
        "failure_rate": n_failed / max(1, n_members),
        "bootstrap_mode": bootstrap_mode,
        "schedule": schedule,
        "coeff_summary": summary,
        "term_frequencies": term_freq,
        "form_counts": form_counts,
        "pysr_forms": pysr_forms,
        "pysr_details": pysr_details,
        "replicate_log": replicate_log,
        "uncertainty_decomposition": {
            "measurement_uncertainty": {"noise_level": float(obs.get("noise_level", 0.0)), "id_scale": obs["scales"]["id"]},
            "parameter_uncertainty": {k: {"mean": summary[k]["mean"], "sd": summary[k]["sd"], "ci90_student_t": summary[k]["ci90_student_t"]} for k in ("a1", "a2", "a3")},
            "equation_structure_uncertainty": term_freq,
            "model_uncertainty": {"n_distinct_forms": len(form_counts), "form_counts": form_counts, "pysr_forms": pysr_forms},
        },
    }
    if return_models:
        out["_models"] = trained_models
    return out


def evaluate_pysr_seed_stability(
    model: Any,
    theta_range: tuple[float, float],
    sigma_range: tuple[float, float],
    seeds: tuple[int, ...] = (11, 22, 33),
    niterations: int = 15,
) -> dict[str, Any]:
    """Evaluate PySR symbolic extraction stability across multiple independent random seeds."""
    import sympy as sp

    runs: list[dict[str, Any]] = []
    form_counts: dict[str, int] = {}
    term_counts: dict[str, int] = {}
    versions: dict[str, Any] = {}
    search_params: dict[str, Any] = {}
    n_ok = 0

    for sd in seeds:
        detail = extract_symbolic_pysr_detailed(model, theta_range, sigma_range, niterations=niterations, seed=sd)
        runs.append(detail)
        if detail.get("success") and detail.get("expr"):
            n_ok += 1
            versions = detail.get("versions", versions)
            search_params = detail.get("search_params", search_params)
            expr = sp.sympify(detail["expr"])
            terms = sorted(extract_active_terms(expr, tol=0.02))
            for t in terms:
                term_counts[t] = term_counts.get(t, 0) + 1
            f_key = " + ".join(terms)
            form_counts[f_key] = form_counts.get(f_key, 0) + 1

    return {
        "seeds": list(seeds),
        "n_success": n_ok,
        "failure_rate": (len(seeds) - n_ok) / max(1, len(seeds)),
        "versions": versions,
        "search_params": search_params,
        "term_frequencies": {t: c / max(1, n_ok) for t, c in term_counts.items()},
        "form_counts": form_counts,
        "runs": runs,
    }


def audit_uncertainty_components() -> dict[str, Any]:
    """Explicit dependency & non-double-counting audit of the 6 uncertainty categories."""
    return {
        "categories": {
            "measurement_uncertainty": "Known/estimated additive Gaussian observation noise sigma_obs = noise_level * scale; propagates into discovery residuals and conformal denominator floor.",
            "parameter_uncertainty": "Estimated via bootstrap replicates + finite-sample Student-t(df=n-1) intervals and profile likelihood curvature around point estimates.",
            "equation_structure_uncertainty": "Measured by term-inclusion probability across bootstrap replicates and multiple PySR seeds.",
            "model_uncertainty": "Measured by distinct symbolic equation forms (form_counts) and cross-schedule spread (joint vs hybrid vs staged).",
            "numerical_uncertainty": "Measured by Picard fixed-point convergence residual and mesh-refinement discrepancy vs IndependentSiCSolver.",
            "prediction_uncertainty": "Out-of-sample conformal intervals on observables (current_id) calibrated on strictly disjoint cal_idx/val_idx.",
        },
        "double_counting_prevention": (
            "Split conformal nonconformity scores |y - y_hat| / sqrt(sigma_ens^2 + sigma_noise^2) normalize out ensemble + noise scale rather than adding parameter and prediction intervals arithmetically. Parameter intervals are never reported as observable prediction intervals."
        ),
    }


def split_conformal_prediction_calibration(
    cfg: dict[str, Any],
    dataset: dict[str, Any],
    trained_models: list[Any],
    eval_split: str = "test_idx",
    method: str = "normalized",
    min_cal_size: int = 10,
) -> dict[str, Any]:
    """Ordinary or Normalized split-conformal prediction calibration on strictly disjoint cal and eval splits."""
    obs = dataset["observables"]
    cal_idx = np.asarray(obs.get("cal_idx", obs["val_idx"]), dtype=int)
    eval_idx = np.asarray(obs[eval_split], dtype=int)
    train_idx = np.asarray(obs["train_idx"], dtype=int)

    assert set(cal_idx).isdisjoint(set(train_idx)), "Calibration split overlaps training split!"
    assert set(cal_idx).isdisjoint(set(eval_idx)), "Calibration split overlaps evaluation split!"
    assert set(train_idx).isdisjoint(set(eval_idx)), "Training split overlaps evaluation split!"

    n_cal_conds = len(cal_idx)
    if n_cal_conds < min_cal_size:
        return {
            "status": "INSUFFICIENT_CALIBRATION_DATA",
            "eval_split": eval_split,
            "method": method,
            "n_train": int(len(train_idx)),
            "n_cal": int(n_cal_conds),
            "n_eval": int(len(eval_idx)),
            "min_cal_size": min_cal_size,
            "reason": (
                f"Calibration set has only {n_cal_conds} conditions (< {min_cal_size} minimum required); "
                "finite-sample quantile ceil((n_cal+1)*(1-alpha))/n_cal saturates before distinguishing 80/90/95% levels."
            ),
            "levels": {},
        }

    noise_floor = max(float(obs.get("noise_level", 0.01)) * float(obs.get("scales", {}).get("id", 0.5)), 1e-4)
    cal_mean, cal_std, cal_true, _, cal_picard = _predict_ensemble_observables(cfg, obs, cal_idx, trained_models)
    eval_mean, eval_std, eval_true, eval_preds, eval_picard = _predict_ensemble_observables(cfg, obs, eval_idx, trained_models)

    # Condition-grouped block conformal (max horizon residual per condition preserves exchangeability across time-correlated rows)
    if method == "ordinary":
        cal_scale = np.ones_like(cal_std)
        eval_scale = np.ones_like(eval_std)
    else:
        cal_scale = np.sqrt(cal_std ** 2 + noise_floor ** 2)
        eval_scale = np.sqrt(eval_std ** 2 + noise_floor ** 2)

    cond_nonconf = np.max(np.abs(cal_true - cal_mean) / np.maximum(cal_scale, 1e-6), axis=1)
    n_cal = len(cond_nonconf)
    id_sig_scale = float(obs.get("scales", {}).get("id", 0.5))

    levels = ("50", "80", "90", "95")
    coverage_out: dict[str, Any] = {}
    hits_by_level: dict[str, int] = {}
    obs_by_level: dict[str, int] = {}
    by_horizon: dict[str, dict[str, float]] = {}

    for lvl in levels:
        alpha = 1.0 - float(lvl) / 100.0
        q_level = min(1.0, max(0.0, math.ceil((n_cal + 1) * (1.0 - alpha)) / n_cal))
        q_hat = float(np.quantile(cond_nonconf, q_level, method="higher" if hasattr(np, "quantile") else "linear"))
        half_w = q_hat * eval_scale
        lo = eval_mean - half_w
        hi = eval_mean + half_w
        covered_mat = (eval_true >= lo) & (eval_true <= hi)
        hits = int(np.sum(covered_mat))
        n_eval = int(covered_mat.size)
        hits_by_level[lvl] = hits
        obs_by_level[lvl] = n_eval
        emp = float(hits / max(1, n_eval))
        coverage_out[lvl] = {
            "nominal": float(lvl) / 100.0,
            "q_hat": q_hat,
            "hits": hits,
            "n_eval": n_eval,
            "empirical_coverage": emp,
            "miss_rate": float(1.0 - emp),
            "wilson_ci_95": wilson_confidence_interval(hits, n_eval),
            "mean_width": float(np.mean(2.0 * half_w)),
            "median_width": float(np.median(2.0 * half_w)),
            "quantile_90_width": float(np.quantile(2.0 * half_w, 0.90)),
            "width_to_signal_ratio": float(np.mean(2.0 * half_w) / max(id_sig_scale, 1e-8)),
        }
        by_horizon[lvl] = {f"step_{s+1}": float(np.mean(covered_mat[:, s])) for s in range(covered_mat.shape[1])}

    acceptance = classify_phase3_acceptance(
        hits_by_level,
        obs_by_level,
        min_obs=20,
        max_width_to_signal=0.35,
        width_to_signal_90=coverage_out["90"]["width_to_signal_ratio"],
    )

    return {
        "status": "OK",
        "eval_split": eval_split,
        "method": method,
        "n_train": int(len(train_idx)),
        "n_cal": int(n_cal),
        "n_eval": int(eval_true.size),
        "n_eval_conditions": int(len(eval_idx)),
        "n_eval_obs": int(eval_true.size),
        "numerical_solver_picard_residual": float(max(cal_picard, eval_picard)),
        "noise_floor_id_nd": float(noise_floor),
        "exchangeability_assumption_holds": eval_split in ("id_test_idx", "val_idx"),
        "levels": coverage_out,
        "by_horizon_coverage": by_horizon,
        "acceptance": acceptance,
    }


def evaluate_cross_conformal(
    cfg: dict[str, Any],
    dataset: dict[str, Any],
    eval_split: str = "id_test_idx",
    n_folds: int = 4,
    schedule: str = "joint",
) -> dict[str, Any]:
    """Cross-conformal / CV+ out-of-fold residual calibration on train_idx + cal_idx combined (never test_idx)."""
    obs = dataset["observables"]
    pool_idx = np.sort(np.concatenate([
        np.asarray(obs["train_idx"], dtype=int),
        np.asarray(obs.get("cal_idx", obs["val_idx"]), dtype=int),
    ]))
    eval_idx = np.asarray(obs[eval_split], dtype=int)
    assert set(pool_idx).isdisjoint(set(eval_idx)), "Cross-conformal pool overlaps evaluation set!"

    folds = np.array_split(pool_idx, n_folds)
    fold_models = []
    oof_resids = []
    noise_floor = max(float(obs.get("noise_level", 0.01)) * float(obs.get("scales", {}).get("id", 0.5)), 1e-4)

    for fi in range(n_folds):
        val_f = folds[fi]
        tr_f = np.sort(np.concatenate([folds[j] for j in range(n_folds) if j != fi]))
        ds_f = {"observables": {**obs, "train_idx": tr_f}, "evaluation_only": dataset.get("evaluation_only", {})}
        res_f = discover_coupling(cfg, ds_f, schedule=schedule, stage_a_steps=2, stage_b_steps=5, lr=0.8)
        fold_models.append(res_f.model)
        m_f, _, y_f, _, _ = _predict_ensemble_observables(cfg, obs, val_f, [res_f.model])
        oof_resids.append(np.max(np.abs(y_f - m_f) / noise_floor, axis=1))

    res_vec = np.concatenate(oof_resids)
    eval_m, _, eval_y, _, _ = _predict_ensemble_observables(cfg, obs, eval_idx, fold_models)
    n_oof = len(res_vec)
    levels_out: dict[str, Any] = {}
    for lvl in ("50", "80", "90", "95"):
        alpha = 1.0 - float(lvl) / 100.0
        q_lvl = min(1.0, max(0.0, math.ceil((n_oof + 1) * (1.0 - alpha)) / n_oof))
        q_hat = float(np.quantile(res_vec, q_lvl))
        hw = q_hat * noise_floor
        cov_mat = (eval_y >= eval_m - hw) & (eval_y <= eval_m + hw)
        hits = int(np.sum(cov_mat))
        n_obs = int(cov_mat.size)
        levels_out[lvl] = {
            "nominal": float(lvl) / 100.0,
            "empirical_coverage": float(hits / max(1, n_obs)),
            "wilson_ci_95": wilson_confidence_interval(hits, n_obs),
            "mean_width": float(2.0 * hw),
            "n_eval": n_obs,
        }
    return {"method": "cross_conformal", "n_folds": n_folds, "n_oof_conditions": n_oof, "eval_split": eval_split, "levels": levels_out}


def compare_interval_methods(
    cfg: dict[str, Any],
    dataset: dict[str, Any],
    ens: dict[str, Any],
    ident_report: Any = None,
) -> dict[str, Any]:
    """Produce cleanly separated Parameter-Interval vs. Prediction-Interval comparison tables."""
    param_rows = []
    for k in ("a1", "a2", "a3"):
        cs = ens["coeff_summary"][k]
        prof_iv = ident_report.profile_ci.get(k) if ident_report is not None and hasattr(ident_report, "profile_ci") else None
        param_rows.append({
            "parameter": k,
            "student_t_90": cs["intervals"]["90"]["student_t"],
            "bootstrap_quantile_90": cs["intervals"]["90"]["quantile"],
            "gaussian_90": cs["intervals"]["90"]["gaussian"],
            "profile_likelihood_95": prof_iv,
        })

    models = ens.get("_models", [])
    pred_comparison: dict[str, Any] = {}
    if models:
        eval_split = "id_test_idx" if "id_test_idx" in dataset["observables"] else "test_idx"
        ord_res = split_conformal_prediction_calibration(cfg, dataset, models, eval_split=eval_split, method="ordinary", min_cal_size=5)
        nrm_res = split_conformal_prediction_calibration(cfg, dataset, models, eval_split=eval_split, method="normalized", min_cal_size=5)
        obs = dataset["observables"]
        ev_idx = np.asarray(obs[eval_split], dtype=int)
        ev_m, ev_s, ev_y, _, _ = _predict_ensemble_observables(cfg, obs, ev_idx, models)
        nf = max(float(obs.get("noise_level", 0.01)) * obs["scales"]["id"], 1e-4)
        ens_sig = np.sqrt(ev_s ** 2 + nf ** 2)
        z90 = float(norm.ppf(0.95))
        ens_cov = float(np.mean((ev_y >= ev_m - z90 * ens_sig) & (ev_y <= ev_m + z90 * ens_sig)))
        pred_comparison = {
            "eval_split": eval_split,
            "ordinary_split_conformal": ord_res.get("levels", {}),
            "normalized_split_conformal": nrm_res.get("levels", {}),
            "ensemble_gaussian_90": {"empirical_coverage": ens_cov, "mean_width": float(np.mean(2.0 * z90 * ens_sig))},
        }

    return {
        "note": "Parameter intervals (for coefficients a1, a2, a3) and prediction intervals (for observable I_d) estimate distinct statistical quantities and are evaluated in separate tables.",
        "parameter_interval_table": param_rows,
        "prediction_interval_table": pred_comparison,
    }


def evaluate_noise_robustness_and_calibration(
    cfg: dict[str, Any],
    noise_levels: tuple[float, ...] = (0.0, 0.01, 0.05, 0.10),
    n_calibration_trials: int = 8,
    n_ensemble: int = 5,
    calibration_noise: float = 0.01,
    min_trials_for_claim: int = 10,
) -> dict[str, Any]:
    """Separately evaluate noise robustness, parameter interval coverage, and split-conformal prediction calibration."""
    robustness_rows = []
    for nl in noise_levels:
        ds = generate_dataset(cfg, coupling_name="linear_interaction", noise_level=nl, n_sensors=4, seed=cfg["seed"])
        ens = run_bootstrap_ensemble(cfg, ds, n_members=min(n_ensemble, 4))
        true_c = ds["evaluation_only"]["spec"].true_coeffs
        err_a1 = abs(ens["coeff_summary"]["a1"]["mean"] - true_c["theta"]) / abs(true_c["theta"])
        err_a2 = abs(ens["coeff_summary"]["a2"]["mean"] - true_c["sigma"]) / abs(true_c["sigma"])
        robustness_rows.append({
            "noise_level": nl,
            "a1_sd": ens["coeff_summary"]["a1"]["sd"],
            "a2_sd": ens["coeff_summary"]["a2"]["sd"],
            "a3_sd": ens["coeff_summary"]["a3"]["sd"],
            "a1_rel_error": float(err_a1),
            "a2_rel_error": float(err_a2),
        })

    levels = ("50", "80", "90", "95")
    mapping = {"a1": "theta", "a2": "sigma", "a3": "theta*sigma"}
    hits_q = {lvl: {k: 0 for k in mapping} for lvl in levels}
    hits_g = {lvl: {k: 0 for k in mapping} for lvl in levels}
    hits_t = {lvl: {k: 0 for k in mapping} for lvl in levels}
    widths_q = {lvl: {k: [] for k in mapping} for lvl in levels}
    widths_t = {lvl: {k: [] for k in mapping} for lvl in levels}
    ests = {k: [] for k in mapping}
    truth_ref: dict[str, float] = {}

    conf_hits = {lvl: 0 for lvl in levels}
    conf_n = {lvl: 0 for lvl in levels}
    conf_widths = {lvl: [] for lvl in levels}
    valid_trials = 0

    for t in range(n_calibration_trials):
        ds_t = generate_dataset(
            cfg,
            coupling_name="linear_interaction",
            noise_level=calibration_noise,
            n_sensors=4,
            seed=int(cfg["seed"]) + 500 + t,
        )
        ens_t = run_bootstrap_ensemble(cfg, ds_t, n_members=n_ensemble, return_models=True)
        if ens_t["n_valid_members"] < 2:
            continue
        valid_trials += 1

        true_c = ds_t["evaluation_only"]["spec"].true_coeffs
        for k, sym_k in mapping.items():
            truth_ref[k] = true_c[sym_k]
            ests[k].append(ens_t["coeff_summary"][k]["mean"])
            for lvl in levels:
                lo_q, hi_q = ens_t["coeff_summary"][k]["intervals"][lvl]["quantile"]
                lo_g, hi_g = ens_t["coeff_summary"][k]["intervals"][lvl]["gaussian"]
                lo_st, hi_st = ens_t["coeff_summary"][k]["intervals"][lvl]["student_t"]
                widths_q[lvl][k].append(hi_q - lo_q)
                widths_t[lvl][k].append(hi_st - lo_st)
                if lo_q <= true_c[sym_k] <= hi_q:
                    hits_q[lvl][k] += 1
                if lo_g <= true_c[sym_k] <= hi_g:
                    hits_g[lvl][k] += 1
                if lo_st <= true_c[sym_k] <= hi_st:
                    hits_t[lvl][k] += 1

        sc = split_conformal_prediction_calibration(cfg, ds_t, ens_t["_models"], eval_split="test_idx", min_cal_size=1)
        for lvl in levels:
            lv = sc["levels"][lvl]
            conf_hits[lvl] += lv["hits"]
            conf_n[lvl] += lv["n_eval"]
            conf_widths[lvl].append(lv["mean_width"])

    den = max(1, valid_trials)
    cov_q = {lvl: {k: hits_q[lvl][k] / den for k in mapping} for lvl in levels}
    cov_g = {lvl: {k: hits_g[lvl][k] / den for k in mapping} for lvl in levels}
    cov_t = {lvl: {k: hits_t[lvl][k] / den for k in mapping} for lvl in levels}
    mean_width_90 = {k: float(np.mean(widths_q["90"][k])) if widths_q["90"][k] else 0.0 for k in mapping}
    median_width_90 = {k: float(np.median(widths_q["90"][k])) if widths_q["90"][k] else 0.0 for k in mapping}
    mean_width_t_90 = {k: float(np.mean(widths_t["90"][k])) if widths_t["90"][k] else 0.0 for k in mapping}
    bias = {k: float(np.mean(ests[k]) - truth_ref[k]) if ests[k] else 0.0 for k in mapping}
    variance = {k: float(np.var(ests[k], ddof=1)) if len(ests[k]) > 1 else 0.0 for k in mapping}
    cal_err_90 = {k: abs(cov_q["90"][k] - 0.90) for k in mapping}

    param_status = {
        k: classify_calibration_status(
            {lvl: hits_t[lvl][k] for lvl in levels},
            {lvl: valid_trials for lvl in levels},
            min_trials=min_trials_for_claim,
        )
        for k in mapping
    }
    conformal_status = classify_calibration_status(conf_hits, conf_n, min_trials=max(10, min_trials_for_claim * 4))
    conformal_levels = {
        lvl: {
            "nominal": float(lvl) / 100.0,
            "empirical_coverage": float(conf_hits[lvl] / max(1, conf_n[lvl])),
            "wilson_ci_95": wilson_confidence_interval(conf_hits[lvl], conf_n[lvl]),
            "mean_width": float(np.mean(conf_widths[lvl])) if conf_widths[lvl] else 0.0,
            "median_width": float(np.median(conf_widths[lvl])) if conf_widths[lvl] else 0.0,
            "n_eval_points": int(conf_n[lvl]),
        }
        for lvl in levels
    }

    return {
        "noise_robustness": robustness_rows,
        "calibration_nominal": 0.90,
        "empirical_coverage": cov_q["90"],
        "empirical_coverage_student_t_90": cov_t["90"],
        "coverage_by_level_quantile": cov_q,
        "coverage_by_level_gaussian": cov_g,
        "coverage_by_level_student_t": cov_t,
        "mean_width_90": mean_width_90,
        "median_width_90": median_width_90,
        "mean_width_student_t_90": mean_width_t_90,
        "calibration_error_90": cal_err_90,
        "bias": bias,
        "variance": variance,
        "trials": n_calibration_trials,
        "valid_trials": valid_trials,
        "failure_rate": (n_calibration_trials - valid_trials) / max(1, n_calibration_trials),
        "n_ensemble": n_ensemble,
        "parameter_calibration_status": param_status,
        "split_conformal_prediction": {
            "calibration_split": "val_idx",
            "test_split": "test_idx",
            "exchangeability_note": (
                "Split conformal intervals target marginal 1-alpha coverage under exchangeability between calibration and test sets. "
                "Because test_idx is an unseen high-regime split (V_ds >= 16V or T_amb >= 370K), coverage under extrapolation is tested empirically rather than assumed."
            ),
            "levels": conformal_levels,
            "acceptance": conformal_status,
        },
        "uncertainty_audit": audit_uncertainty_components(),
    }


def run_phase3_calibration_benchmark(
    cfg: dict[str, Any],
    n_conformal_realizations: int = 100,
    n_cal: int = 20,
    n_ensemble: int = 4,
    noise_levels: tuple[float, ...] = (0.01, 0.05),
) -> dict[str, Any]:
    """Expanded independent Phase 3 calibration benchmark (separated ID exchangeable vs OOD extrapolation).

    Generates independent calibration datasets and runs split-conformal evaluation across
    n_conformal_realizations independent noise/split realizations.
    """
    t_start = time.perf_counter()
    ds_base = generate_calibration_dataset(cfg, noise_level=noise_levels[0], n_cal=n_cal, n_train=10, seed=int(cfg["seed"]) + 1000)
    ens_base = run_bootstrap_ensemble(cfg, ds_base, n_members=n_ensemble, bootstrap_mode="hierarchical", return_models=True)
    models = ens_base["_models"]
    obs0 = ds_base["observables"]
    ev0 = ds_base["evaluation_only"]
    id_scale = obs0["scales"]["id"]

    # Precompute deterministic ensemble model responses across the operating pool once, then evaluate
    # across n_conformal_realizations truly independent noise seeds + random train/cal/id_test splits
    all_idx = np.arange(len(obs0["conditions"]))
    mean_all, std_all, _, _, max_picard = _predict_ensemble_observables(cfg, obs0, all_idx, models)
    clean_all = ev0["clean_id"]
    # Only permute held-out non-training in-distribution indices so train_idx stays 100% disjoint from cal/id_test!
    non_train_in_dist = np.sort(np.concatenate([obs0["cal_idx"], obs0["id_test_idx"]]))
    ood_idx = obs0["ood_test_idx"]

    levels = ("50", "80", "90", "95")
    results_by_noise: dict[str, Any] = {}
    rng = np.random.default_rng(int(cfg["seed"]) + 3030)

    for nl in noise_levels:
        id_hits = {lvl: 0 for lvl in levels}
        id_n = {lvl: 0 for lvl in levels}
        id_widths: dict[str, list[float]] = {lvl: [] for lvl in levels}

        ood_hits = {lvl: 0 for lvl in levels}
        ood_n = {lvl: 0 for lvl in levels}
        ood_widths: dict[str, list[float]] = {lvl: [] for lvl in levels}

        ord_hits = {lvl: 0 for lvl in levels}
        ord_n = {lvl: 0 for lvl in levels}
        ord_widths: dict[str, list[float]] = {lvl: [] for lvl in levels}

        small_cal_checked = False
        small_cal_status = ""

        nf = max(nl * id_scale, 1e-4)
        for _r in range(n_conformal_realizations):
            noisy_r = clean_all + rng.normal(0.0, nl * id_scale, size=clean_all.shape)
            perm = rng.permutation(non_train_in_dist)
            n_cal_eff = min(n_cal, max(2, len(perm) - 4))
            cal_r = perm[:n_cal_eff]
            id_test_r = perm[n_cal_eff:]

            assert set(obs0["train_idx"]).isdisjoint(set(cal_r)), "Leakage: train overlaps cal_r"
            assert set(obs0["train_idx"]).isdisjoint(set(id_test_r)), "Leakage: train overlaps id_test_r"

            if not small_cal_checked:
                small_ds = {"observables": {**obs0, "cal_idx": cal_r[:2], "id_test_idx": id_test_r, "noise_level": nl}}
                small_chk = split_conformal_prediction_calibration(cfg, small_ds, models, eval_split="id_test_idx", min_cal_size=10)
                small_cal_status = small_chk["status"]
                small_cal_checked = True

            scale_cal = np.sqrt(std_all[cal_r] ** 2 + nf ** 2)
            scale_id = np.sqrt(std_all[id_test_r] ** 2 + nf ** 2)
            scale_ood = np.sqrt(std_all[ood_idx] ** 2 + nf ** 2)

            nc_norm = np.max(np.abs(noisy_r[cal_r] - mean_all[cal_r]) / np.maximum(scale_cal, 1e-6), axis=1)
            nc_ord = np.max(np.abs(noisy_r[cal_r] - mean_all[cal_r]), axis=1)
            nc_len = len(nc_norm)

            for lvl in levels:
                alpha = 1.0 - float(lvl) / 100.0
                q_lvl = min(1.0, max(0.0, math.ceil((nc_len + 1) * (1.0 - alpha)) / nc_len))
                q_n = float(np.quantile(nc_norm, q_lvl, method="higher" if hasattr(np, "quantile") else "linear"))
                q_o = float(np.quantile(nc_ord, q_lvl, method="higher" if hasattr(np, "quantile") else "linear"))

                hw_id = q_n * scale_id
                cov_id = (noisy_r[id_test_r] >= mean_all[id_test_r] - hw_id) & (noisy_r[id_test_r] <= mean_all[id_test_r] + hw_id)
                id_hits[lvl] += int(np.sum(cov_id))
                id_n[lvl] += int(cov_id.size)
                id_widths[lvl].append(float(np.mean(2.0 * hw_id)))

                hw_ord = q_o
                cov_ord = (noisy_r[id_test_r] >= mean_all[id_test_r] - hw_ord) & (noisy_r[id_test_r] <= mean_all[id_test_r] + hw_ord)
                ord_hits[lvl] += int(np.sum(cov_ord))
                ord_n[lvl] += int(cov_ord.size)
                ord_widths[lvl].append(float(2.0 * hw_ord))

                hw_ood = q_n * scale_ood
                cov_ood = (noisy_r[ood_idx] >= mean_all[ood_idx] - hw_ood) & (noisy_r[ood_idx] <= mean_all[ood_idx] + hw_ood)
                ood_hits[lvl] += int(np.sum(cov_ood))
                ood_n[lvl] += int(cov_ood.size)
                ood_widths[lvl].append(float(np.mean(2.0 * hw_ood)))

        id_table = {
            lvl: {
                "nominal": float(lvl) / 100.0,
                "empirical_coverage": float(id_hits[lvl] / max(1, id_n[lvl])),
                "miss_rate": float(1.0 - id_hits[lvl] / max(1, id_n[lvl])),
                "wilson_ci_95": wilson_confidence_interval(id_hits[lvl], id_n[lvl]),
                "mean_width": float(np.mean(id_widths[lvl])),
                "median_width": float(np.median(id_widths[lvl])),
                "quantile_90_width": float(np.quantile(id_widths[lvl], 0.90)),
                "n_obs": int(id_n[lvl]),
            }
            for lvl in levels
        }
        ord_table = {
            lvl: {
                "nominal": float(lvl) / 100.0,
                "empirical_coverage": float(ord_hits[lvl] / max(1, ord_n[lvl])),
                "wilson_ci_95": wilson_confidence_interval(ord_hits[lvl], ord_n[lvl]),
                "mean_width": float(np.mean(ord_widths[lvl])),
                "n_obs": int(ord_n[lvl]),
            }
            for lvl in levels
        }
        ood_table = {
            lvl: {
                "nominal": float(lvl) / 100.0,
                "empirical_coverage": float(ood_hits[lvl] / max(1, ood_n[lvl])),
                "miss_rate": float(1.0 - ood_hits[lvl] / max(1, ood_n[lvl])),
                "wilson_ci_95": wilson_confidence_interval(ood_hits[lvl], ood_n[lvl]),
                "mean_width": float(np.mean(ood_widths[lvl])),
                "median_width": float(np.median(ood_widths[lvl])),
                "n_obs": int(ood_n[lvl]),
            }
            for lvl in levels
        }

        id_acc = classify_phase3_acceptance(
            id_hits,
            id_n,
            min_obs=40,
            max_width_to_signal=0.35,
            width_to_signal_90=id_table["90"]["mean_width"] / max(id_scale, 1e-8),
        )
        ood_acc = classify_phase3_acceptance(ood_hits, ood_n, min_obs=40)

        results_by_noise[f"{nl:g}"] = {
            "noise_level": nl,
            "n_realizations": n_conformal_realizations,
            "n_cal_conditions": n_cal,
            "small_cal_guard_status": small_cal_status,
            "in_distribution_normalized_conformal": {"levels": id_table, "acceptance": id_acc},
            "in_distribution_ordinary_conformal": {"levels": ord_table},
            "out_of_distribution_extrapolation": {"levels": ood_table, "acceptance": ood_acc},
        }

    # Bootstrap mode + cross-conformal comparisons on single informative dataset
    block_ens = run_bootstrap_ensemble(cfg, ds_base, n_members=n_ensemble, bootstrap_mode="block")
    resid_ens = run_bootstrap_ensemble(cfg, ds_base, n_members=n_ensemble, bootstrap_mode="residual")
    param_ens = run_bootstrap_ensemble(cfg, ds_base, n_members=n_ensemble, bootstrap_mode="parametric")
    cross_conf = evaluate_cross_conformal(cfg, ds_base, eval_split="id_test_idx", n_folds=4)
    interval_cmp = compare_interval_methods(cfg, ds_base, ens_base)

    return {
        "runtime_s": time.perf_counter() - t_start,
        "n_conformal_realizations": n_conformal_realizations,
        "n_cal_conditions": n_cal,
        "n_id_test_conditions": int(len(obs0["id_test_idx"])),
        "n_ood_test_conditions": int(len(ood_idx)),
        "max_picard_residual": float(max_picard),
        "results_by_noise": results_by_noise,
        "cross_conformal_id": cross_conf,
        "bootstrap_modes": {
            "hierarchical": {"term_frequencies": ens_base["term_frequencies"], "failure_rate": ens_base["failure_rate"], "a1_sd": ens_base["coeff_summary"]["a1"]["sd"], "a2_sd": ens_base["coeff_summary"]["a2"]["sd"], "a3_sd": ens_base["coeff_summary"]["a3"]["sd"]},
            "block": {"term_frequencies": block_ens["term_frequencies"], "failure_rate": block_ens["failure_rate"], "a1_sd": block_ens["coeff_summary"]["a1"]["sd"], "a2_sd": block_ens["coeff_summary"]["a2"]["sd"], "a3_sd": block_ens["coeff_summary"]["a3"]["sd"]},
            "residual": {"term_frequencies": resid_ens["term_frequencies"], "failure_rate": resid_ens["failure_rate"], "a1_sd": resid_ens["coeff_summary"]["a1"]["sd"], "a2_sd": resid_ens["coeff_summary"]["a2"]["sd"], "a3_sd": resid_ens["coeff_summary"]["a3"]["sd"]},
            "parametric": {"term_frequencies": param_ens["term_frequencies"], "failure_rate": param_ens["failure_rate"], "a1_sd": param_ens["coeff_summary"]["a1"]["sd"], "a2_sd": param_ens["coeff_summary"]["a2"]["sd"], "a3_sd": param_ens["coeff_summary"]["a3"]["sd"]},
        },
        "interval_method_comparison": interval_cmp,
        "uncertainty_audit": audit_uncertainty_components(),
    }
