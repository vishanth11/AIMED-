"""Observation-only sparse and structured regression for the P0 live benchmark."""

import numpy as np
import sympy as sp
from scipy.stats import chi2

from discovery.extract import isolated_pysr, stlsq_fallback

THETA, STRESS = sp.symbols("theta sigma")
TERMS = (sp.Integer(1), THETA, STRESS, THETA*STRESS, THETA**2, STRESS**2)
NAMES = ("1", "theta", "s", "theta*s", "theta^2", "s^2")
LIBRARIES = {"additive": 3, "interaction": 4, "quadratic": 6}
RANK_RTOL = 1e-10


def basis(x):
    t, s = x.T
    return np.column_stack([np.ones(len(t)), t, s, t*s, t*t, s*s])


def fisher(matrix, sigma):
    """Unregularized weighted SVD with a fixed relative Jacobian tolerance."""
    weighted = matrix / sigma
    _, sv, vt = np.linalg.svd(weighted, full_matrices=len(weighted) < weighted.shape[1])
    rank = int(np.sum(sv > RANK_RTOL * sv[0]))
    p = matrix.shape[1]
    singular = np.pad(sv, (0, p-len(sv)))
    eigen = singular**2
    info = weighted.T @ weighted
    null = vt[rank:]
    resolved = np.linalg.norm(null, axis=0) < 1e-8
    inv = (vt[:rank].T / sv[:rank]**2) @ vt[:rank]
    sd = np.sqrt(inv.diagonal())
    reg = eigen[0] * 1e-8
    correlation = [[float(inv[i, j] / (sd[i]*sd[j])) if resolved[i] and resolved[j] else None
                    for j in range(p)] for i in range(p)]
    return {
        "rank": rank, "size": p, "rank_relative_tolerance": RANK_RTOL,
        "singular_values": singular.tolist(), "eigenvalues": eigen.tolist(), "matrix": info.tolist(),
        "sensitivity_norms": np.linalg.norm(weighted, axis=0).tolist(),
        "condition": float(eigen[0] / eigen[-1]) if rank == p else None,
        "ridge": float(reg), "regularized_condition": float((eigen[0] + reg) / (eigen[-1] + reg)),
        "null_space": null.tolist(), "correlation": correlation,
        "standard_errors": [float(sd[i]) if resolved[i] else None for i in range(p)],
    }


def rms(y, prediction):
    return float(np.sqrt(np.mean((y - prediction)**2)))


def fit_observations(train, validation, *, noise, library, algorithm, seed, domain):
    """Inputs contain observations and public metadata. There is no scenario or truth argument."""
    x, y = train
    xv, yv = validation
    if (x.ndim != 2 or x.shape[1] != 2 or y.shape != (len(x),) or not len(x)
            or not len(xv) or not np.isfinite(x).all() or not np.isfinite(y).all()
            or not np.isfinite(xv).all() or not np.isfinite(yv).all()):
        raise ValueError("Finite two-channel input and scalar observations are required.")
    sigma = max(noise, 1e-6)
    p = LIBRARIES[library]
    X, V = basis(x), basis(xv)
    diagnostics = fisher(X[:, :p], sigma)
    core = fisher(X[:, :4], sigma)
    supports = {"Temperature only": (0, 1), "Additive": (0, 1, 2)}
    if p >= 4:
        supports["Interaction"] = (0, 1, 2, 3)
    if p >= 6:
        supports["Quadratic alternative"] = (0, 1, 2, 3, 4)
        supports["Full quadratic"] = tuple(range(6))
    # When the design is aliased, this describes the observed manifold only.
    if core["rank"] < 4 and p >= 6:
        supports["Temperature projection"] = (0, 1, 4)
    method_note = None
    if algorithm != "library" and diagnostics["rank"] == p:
        if algorithm == "stlsq":
            coef = stlsq_fallback(X[:, :p], y, .025)
        elif algorithm == "pysindy":
            try:
                from pysindy import STLSQ
            except ImportError as exc:
                raise ValueError("Install the symbolic extras to run PySINDy.") from exc
            optimizer = STLSQ(threshold=.025, alpha=1e-8, max_iter=30)
            optimizer.fit(X[:, :p], y[:, None])
            coef = optimizer.coef_.ravel()
        else:
            expression, _ = isolated_pysr({"seed": seed, "extraction": {"pysr_iterations": 18}}, x, y)
            try:
                poly = sp.Poly(expression, THETA, STRESS)
                coef = np.array([float(poly.coeff_monomial(term)) for term in TERMS[:p]])
                allowed = {sp.Poly(term, THETA, STRESS).monoms()[0] for term in TERMS[:p]}
                if not set(poly.monoms()).issubset(allowed) or not np.isfinite(coef).all():
                    method_note = "PySR expression fell outside the selected polynomial library."
            except (sp.PolynomialError, TypeError):
                method_note = "PySR expression fell outside the selected polynomial library."
        if method_note is None:
            supports[algorithm.upper()] = tuple(sorted({0, *np.flatnonzero(np.abs(coef) >= .025)}))
    elif algorithm != "library":
        method_note = "Sparse extraction withheld because the selected library is rank deficient."
    tt, ss = np.meshgrid(np.linspace(0, domain[0], 41), np.linspace(-domain[1], domain[1], 41))
    grid = basis(np.column_stack([tt.ravel(), ss.ravel()]))
    candidates = []
    for name, indices in supports.items():
        design, valid = X[:, indices], V[:, indices]
        fi = fisher(design, sigma)
        row = {"name": name, "terms": [NAMES[i] for i in indices], "complexity": len(indices),
               "rank": fi["rank"], "coefficients": None, "expression": None, "score": None,
               "admissible": None, "validation_rmse": None, "train_rmse": None}
        if fi["rank"] == len(indices):
            coeff = np.linalg.lstsq(design, y, rcond=RANK_RTOL)[0]
            valid_error = rms(yv, valid @ coeff)
            admissible = bool(np.min(grid[:, indices] @ coeff) > 0)
            expression = sp.Add(*(sp.Float(float(c), 7)*TERMS[i] for i, c in zip(indices, coeff)))
            row.update(coefficients=coeff.tolist(), expression=sp.latex(expression).replace(r"\sigma", "s"),
                       validation_rmse=valid_error, train_rmse=rms(y, design @ coeff),
                       admissible=admissible, score=valid_error**2 + 2*sigma**2*len(indices)/len(xv))
        candidates.append(row)
    viable = [row for row in candidates if row["admissible"]]
    selected = min(viable, key=lambda row: row["score"]) if viable else None
    intervals = core["standard_errors"]
    gate = (
        core["rank"] == 4 and core["condition"] <= 1e5 and all(s is not None and 1.96*s < .15 for s in intervals[1:])
    )
    selected_stress = selected is not None and {"s", "theta*s"}.issubset(selected["terms"])
    status = ("INSUFFICIENT_INFORMATION_FOR_STRESS_DISCOVERY" if not gate else
              "CANDIDATE_EQUATION_NOT_PHYSICALLY_VALIDATED")
    # Display selected-model profile intervals only when the core has support.
    estimates = []
    if selected and gate:
        ids = [NAMES.index(term) for term in selected["terms"]]
        selected_fi = fisher(X[:, ids], sigma)
        for term, value, se in zip(selected["terms"], selected["coefficients"], selected_fi["standard_errors"]):
            half = float(np.sqrt(chi2.ppf(.95, 1))) * se
            estimates.append({"term": term, "estimate": value, "profile_ci95": [value-half, value+half]})
    t, s = x.T
    exact_path = np.max(np.abs(s - 2*t)) <= 1e-12
    witness = None
    if exact_path and core["rank"] == 3:
        intercept, combined, quadratic = np.linalg.lstsq(X[:, [0, 1, 4]], y, rcond=RANK_RTOL)[0]
        first = np.array([intercept, combined, 0., quadratic / 2])
        alternate = first + np.array([0., -.4, .2, 0.])
        witness = {"combined_linear_slope": float(combined), "representatives": [first.tolist(), alternate.tolist()],
                   "maximum_training_prediction_gap": float(np.max(np.abs(X[:, :4] @ (first-alternate))))}
    return {
        "candidates": candidates, "selected": selected, "coefficient_intervals": estimates,
        "library_fisher": diagnostics, "fisher": core, "status": status, "stress_gate_passed": gate,
        "selected_stress_interaction": selected_stress, "algorithm_note": method_note,
        "structural": "Analytically injective for the four-term linear-in-parameters law on independently varied θ and s.",
        "design_alias": "On s = 2θ, only a₁ + 2a₂ is observed in the linear effect, and θs = 2θ²." if exact_path else None,
        "alias_witness": witness,
        "practical": "Resolved under benchmark thresholds" if gate else "Unresolved under benchmark thresholds",
        "selection_rule": "Minimum validation MSE plus 2σ² times term count / validation size among positive, full-rank candidates.",
    }


def predict(model, x):
    if model is None or model["coefficients"] is None:
        return None
    return basis(x)[:, [NAMES.index(name) for name in model["terms"]]] @ model["coefficients"]
