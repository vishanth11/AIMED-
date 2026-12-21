"""Upload-driven experimental design for the normalized stress coupling model."""

import csv
import io

import numpy as np

from aimed.active_oed import _fim_metrics
from aimed.stress_identifiability import discover_stress_coupling_with_uq

COLUMNS = ["time_s", "theta", "s_recon", "y_norm", "y_std", "s_std"]


def measurements(raw):
    reader = csv.DictReader(io.StringIO(raw))
    if reader.fieldnames != COLUMNS:
        raise ValueError("CSV header must be " + ",".join(COLUMNS))
    rows = []
    for row in reader:
        if None in row or any(row[k] is None for k in COLUMNS):
            raise ValueError("Every row must contain all measurement columns.")
        rows.append([float(row[k]) for k in COLUMNS])
        if len(rows) > 1000:
            raise ValueError("Upload supports at most 1000 synchronized observations.")
    data = np.asarray(rows)
    if len(data) < 5 or not np.isfinite(data).all() or np.max(np.abs(data)) > 1e12:
        raise ValueError("Supply at least five finite, bounded observations.")
    if np.any(np.diff(data[:, 0]) <= 0) or data[0, 0] < 0:
        raise ValueError("Time in seconds must be nonnegative and strictly increasing.")
    if np.any(data[:, 4] <= 0) or np.any(data[:, 5] < 0) or np.any(data[:, 1] <= -1):
        raise ValueError("Check absolute temperature and reported measurement uncertainties.")
    return data


def analyze(data, experiment_ids):
    return discover_stress_coupling_with_uq(
        data[:, 1], data[:, 2], data[:, 3], experiment_ids,
        y_std=data[:, 4], s_std=data[:, 5],
    )


def design(data, candidates, seed=42, limits=None):
    """Score one forecast independent observation per operator-supplied setting."""
    _, theta, stress, response, sy, ss = data.T
    # Centering is handled by retaining the intercept as a nuisance parameter.
    X = np.column_stack([theta, stress, theta * stress, np.ones_like(theta)])
    coef = np.linalg.lstsq(X, response, rcond=None)[0]
    variance = sy**2 + ((coef[1] + coef[2] * theta) * ss)**2 + 1e-10
    prior = X.T @ (X / variance[:, None])
    lam = max(float(np.linalg.eigvalsh(prior)[-1]) * 1e-9, 1e-8)
    baseline = _fim_metrics(prior, coef[:3], lam)
    null_coef = np.linalg.lstsq(X[:, [0, 3]], response, rcond=None)[0]
    ranked = []
    for i, setting in enumerate(candidates):
        th, s = float(setting["theta"]), float(setting["s_recon"])
        if not np.isfinite([th, s]).all() or th <= -1 or max(abs(th), abs(s)) > 1e4:
            raise ValueError("Candidate temperature or stress is outside the numerical input domain.")
        feasibility = "OPERATOR_VERIFICATION_REQUIRED"
        if limits is not None:
            in_bounds = limits["theta"][0] <= th <= limits["theta"][1] and limits["s_recon"][0] <= s <= limits["s_recon"][1]
            feasibility = "WITHIN_RECORDED_LIMITS" if in_bounds else "OUTSIDE_RECORDED_LIMITS"
        j = np.array([th, s, th * s, 1.0])
        noise = np.median(sy)**2 + ((coef[1] + coef[2] * th) * np.median(ss))**2 + 1e-10
        fim = prior + np.outer(j, j) / noise
        score = _fim_metrics(fim, coef[:3], lam)
        eig = np.linalg.eigvalsh(fim)
        ranked.append({
            "experiment_id": f"candidate-{i + 1}", "theta": th, "s_recon": s,
            **score, "information_gain": (score["logdet"] - baseline["logdet"]) / 2,
            "trace_reduction": baseline["a_opt_trace"] - score["a_opt_trace"],
            "rank": int(np.linalg.matrix_rank(fim)),
            "minimum_eigenvalue": float(eig[0]),
            "condition_number": float(eig[-1] / eig[0]) if eig[0] > lam else None,
            "discrimination": float((j @ coef - j[[0, 3]] @ null_coef)**2 / noise),
            "feasibility": feasibility,
            "measurement_requirements": COLUMNS,
            "reason": "Forecast uses the measured baseline and one independent normalized mobility observation.",
        })
    eligible = [r for r in ranked if r["feasibility"] != "OUTSIDE_RECORDED_LIMITS"]
    if not eligible:
        return {"baseline": baseline, "ridge": lam, "candidates": ranked, "policy_picks": {}}
    center = np.median(np.array([[r["theta"], r["s_recon"]] for r in eligible]), axis=0)
    policies = {
        "random": eligible[int(np.random.default_rng(seed).integers(len(eligible)))],
        "grid_center": min(eligible, key=lambda r: np.linalg.norm(np.array([r["theta"], r["s_recon"]]) - center)),
        "D": max(eligible, key=lambda r: r["logdet"]),
        "A": min(eligible, key=lambda r: r["a_opt_trace"]),
        "E": max(eligible, key=lambda r: r["e_opt_min_eig"]),
        "discrimination": max(eligible, key=lambda r: r["discrimination"]),
    }
    return {"baseline": baseline, "ridge": lam, "candidates": sorted(ranked, key=lambda r: -r["logdet"]),
            "policy_picks": {key: value["experiment_id"] for key, value in policies.items()}}
