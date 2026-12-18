"""Module 2.4 / Phase 7: Bootstrap + multi-seed ensemble UQ, term frequencies, and honest multi-level calibration."""

from __future__ import annotations

from typing import Any
import numpy as np
from scipy.stats import norm

from .data import generate_dataset
from .discovery import discover_coupling, extract_symbolic_pysr
from .metrics import extract_active_terms


def run_bootstrap_ensemble(
    cfg: dict[str, Any],
    dataset: dict[str, Any],
    n_members: int = 5,
    use_pysr_seeds: bool = False,
    pysr_iterations: int = 15,
    schedule: str = "joint",
) -> dict[str, Any]:
    """Train n_members models on bootstrap-resampled training conditions with distinct seeds."""
    obs = dataset["observables"]
    base_train = obs["train_idx"]
    rng = np.random.default_rng(int(cfg["seed"]) + 101)

    term_counts: dict[str, int] = {}
    form_counts: dict[str, int] = {}
    coeff_samples: dict[str, list[float]] = {"a1": [], "a2": [], "a3": []}
    pysr_forms: list[str] = []

    for m in range(n_members):
        boot_idx = np.sort(rng.choice(base_train, size=len(base_train), replace=True))
        ds_m = {
            "observables": {**obs, "train_idx": boot_idx},
            "evaluation_only": dataset["evaluation_only"],
        }
        cfg_m = {**cfg, "seed": int(cfg["seed"]) + 17 * (m + 1)}
        res = discover_coupling(
            cfg_m,
            ds_m,
            schedule=schedule,
            stage_a_steps=2,
            stage_b_steps=6,
            lr=0.8,
            loss_weights=(0.05, 0.005, 1e-5),
        )
        for k in ("a1", "a2", "a3"):
            coeff_samples[k].append(res.coeffs[k])

        terms = extract_active_terms(res.pysindy_expr, tol=0.03)
        for t in terms:
            term_counts[t] = term_counts.get(t, 0) + 1
        form_key = " + ".join(sorted(terms))
        form_counts[form_key] = form_counts.get(form_key, 0) + 1

        if use_pysr_seeds:
            expr_sr = extract_symbolic_pysr(
                res.model, res.theta_range, res.sigma_range, niterations=pysr_iterations, seed=int(cfg_m["seed"])
            )
            if expr_sr is not None:
                pysr_forms.append(str(expr_sr))

    summary: dict[str, Any] = {}
    for k, vals in coeff_samples.items():
        arr = np.asarray(vals, dtype=float)
        mean_v = float(np.mean(arr))
        sd_v = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
        intervals = {}
        for lvl in (0.50, 0.80, 0.90, 0.95):
            # Honest empirical quantile interval without artificial inflation
            alpha = 1.0 - lvl
            q_lo, q_hi = np.quantile(arr, [0.5 * alpha, 1.0 - 0.5 * alpha])
            z = float(norm.ppf(1.0 - 0.5 * alpha))
            intervals[f"{int(lvl*100)}"] = {
                "quantile": (float(q_lo), float(q_hi)),
                "gaussian": (mean_v - z * sd_v, mean_v + z * sd_v),
            }
        summary[k] = {
            "mean": mean_v,
            "sd": sd_v,
            "samples": arr.tolist(),
            "intervals": intervals,
            "ci90": intervals["90"]["quantile"],
        }

    term_freq = {t: c / n_members for t, c in term_counts.items()}
    return {
        "n_members": n_members,
        "schedule": schedule,
        "coeff_summary": summary,
        "term_frequencies": term_freq,
        "form_counts": form_counts,
        "pysr_forms": pysr_forms,
    }


def evaluate_noise_robustness_and_calibration(
    cfg: dict[str, Any],
    noise_levels: tuple[float, ...] = (0.0, 0.01, 0.05, 0.10),
    n_calibration_trials: int = 8,
    n_ensemble: int = 5,
    calibration_noise: float = 0.01,
) -> dict[str, Any]:
    """Separately evaluate noise robustness and honest multi-level empirical calibration (50/80/90/95%)."""
    robustness_rows = []
    for nl in noise_levels:
        ds = generate_dataset(cfg, coupling_name="linear_interaction", noise_level=nl, n_sensors=4, seed=cfg["seed"])
        ens = run_bootstrap_ensemble(cfg, ds, n_members=min(n_ensemble, 4))
        true_c = ds["evaluation_only"]["spec"].true_coeffs
        err_a1 = abs(ens["coeff_summary"]["a1"]["mean"] - true_c["theta"]) / abs(true_c["theta"])
        err_a2 = abs(ens["coeff_summary"]["a2"]["mean"] - true_c["sigma"]) / abs(true_c["sigma"])
        robustness_rows.append(
            {
                "noise_level": nl,
                "a1_sd": ens["coeff_summary"]["a1"]["sd"],
                "a2_sd": ens["coeff_summary"]["a2"]["sd"],
                "a3_sd": ens["coeff_summary"]["a3"]["sd"],
                "a1_rel_error": float(err_a1),
                "a2_rel_error": float(err_a2),
            }
        )

    levels = ("50", "80", "90", "95")
    mapping = {"a1": "theta", "a2": "sigma", "a3": "theta*sigma"}
    hits_q = {lvl: {k: 0 for k in mapping} for lvl in levels}
    hits_g = {lvl: {k: 0 for k in mapping} for lvl in levels}
    widths_q = {lvl: {k: [] for k in mapping} for lvl in levels}
    ests = {k: [] for k in mapping}
    truth_ref: dict[str, float] = {}

    for t in range(n_calibration_trials):
        ds_t = generate_dataset(
            cfg,
            coupling_name="linear_interaction",
            noise_level=calibration_noise,
            n_sensors=4,
            seed=int(cfg["seed"]) + 500 + t,
        )
        ens_t = run_bootstrap_ensemble(cfg, ds_t, n_members=n_ensemble)
        true_c = ds_t["evaluation_only"]["spec"].true_coeffs
        for k, sym_k in mapping.items():
            truth_ref[k] = true_c[sym_k]
            ests[k].append(ens_t["coeff_summary"][k]["mean"])
            for lvl in levels:
                lo_q, hi_q = ens_t["coeff_summary"][k]["intervals"][lvl]["quantile"]
                lo_g, hi_g = ens_t["coeff_summary"][k]["intervals"][lvl]["gaussian"]
                widths_q[lvl][k].append(hi_q - lo_q)
                if lo_q <= true_c[sym_k] <= hi_q:
                    hits_q[lvl][k] += 1
                if lo_g <= true_c[sym_k] <= hi_g:
                    hits_g[lvl][k] += 1

    cov_q = {lvl: {k: hits_q[lvl][k] / n_calibration_trials for k in mapping} for lvl in levels}
    cov_g = {lvl: {k: hits_g[lvl][k] / n_calibration_trials for k in mapping} for lvl in levels}
    mean_width_90 = {k: float(np.mean(widths_q["90"][k])) for k in mapping}
    bias = {k: float(np.mean(ests[k]) - truth_ref[k]) for k in mapping}
    variance = {k: float(np.var(ests[k], ddof=1)) if len(ests[k]) > 1 else 0.0 for k in mapping}
    cal_err_90 = {k: abs(cov_q["90"][k] - 0.90) for k in mapping}

    return {
        "noise_robustness": robustness_rows,
        "calibration_nominal": 0.90,
        "empirical_coverage": cov_q["90"],
        "coverage_by_level_quantile": cov_q,
        "coverage_by_level_gaussian": cov_g,
        "mean_width_90": mean_width_90,
        "calibration_error_90": cal_err_90,
        "bias": bias,
        "variance": variance,
        "trials": n_calibration_trials,
        "n_ensemble": n_ensemble,
    }
