"""Live benchmark, evaluation and experiment-design orchestration."""

import hashlib
import json

import numpy as np
import sympy as sp
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from aimed.p0_discovery import NAMES, TERMS, basis, fit_observations, predict, rms
from aimed.p0_fixture import DEFAULT, REFERENCE, SCENARIOS, config_from, dataset, observe

from .aimed_library.routes.responses import fail, ok
from .experimental_design import design

BASE = "/api/v1/research/p0"


def identifier(*arrays):
    return hashlib.sha256(b"".join(np.ascontiguousarray(a).tobytes() for a in arrays)).hexdigest()[:16]


def evaluate(fit, test):
    """Evaluate only after the fitter and candidate selection have returned."""
    x, measured = test
    truth = np.array([*REFERENCE, 0., 0.])
    reference_y = basis(x) @ truth
    for candidate in fit["candidates"]:
        predicted = predict(candidate, x)
        candidate["test_rmse"] = rms(measured, predicted) if predicted is not None else None
    model = fit["selected"]
    prediction = predict(model, x)
    coefficients = []
    support = None
    if model and fit["stress_gate_passed"]:
        actual = dict(zip(model["terms"], model["coefficients"]))
        coefficients = [
            {"term": term, "reference": float(value), "estimate": actual.get(term, 0.),
             "absolute_error": abs(actual.get(term, 0.)-value),
             "relative_error": abs((actual.get(term, 0.)-value)/value) if value else None}
            for term, value in zip(NAMES, truth)
        ]
        actual_support = {k for k, v in actual.items() if abs(v) >= .025}
        true_support = {k for k, v in zip(NAMES, truth) if v}
        support = {"exact": actual_support == true_support,
                   "false_positive": sorted(actual_support-true_support),
                   "false_negative": sorted(true_support-actual_support)}
    error = rms(reference_y, prediction) / float(np.sqrt(np.mean(reference_y**2))) if prediction is not None else None
    return {
        "reference_equation": sp.latex(sum(c*t for c, t in zip(REFERENCE, TERMS))).replace(r"\sigma", "s"),
        "coefficients": coefficients, "support": support, "relative_equation_error": error,
        "mean_absolute_coefficient_error": float(np.mean([c["absolute_error"] for c in coefficients])) if coefficients else None,
        "heldout": [{"theta": float(t), "stress": float(s), "observed": float(y), "reference": float(ref),
                     "predicted": float(prediction[i]) if prediction is not None else None,
                     "residual": float(y-prediction[i]) if prediction is not None else None}
                    for i, ((t, s), y, ref) in enumerate(zip(x, measured, reference_y))],
    }


def benchmark(cfg, train, validation, test):
    cfg_id = json.dumps(cfg, sort_keys=True).encode()
    data_id = identifier(*train, *validation, *test)
    fit = fit_observations(train, validation, noise=cfg["noise"], library=cfg["library"],
                           algorithm=cfg["algorithm"], seed=cfg["seed"], domain=(cfg["temperature"], cfg["stress"]))
    result = evaluate(fit, test)
    return {"run_id": hashlib.sha256(cfg_id + data_id.encode()).hexdigest()[:16], "dataset_id": data_id,
            "scenario": cfg["scenario"], "algorithm": cfg["algorithm"], "configuration": cfg,
            "random_seed": cfg["seed"], "validation_status": fit["status"], "provenance": "SYNTHETIC_PLANTED_LAW",
            "observations": [{"theta": float(t), "stress": float(s), "observed": float(y)}
                             for (t, s), y in zip(*train)],
            "diagnostics": fit, "evaluation": result,
            "counts": {"train": len(train[0]), "validation": len(validation[0]), "heldout": len(test[0])}}


def run(cfg, intervention=False):
    train, valid, test = dataset(cfg)
    before = benchmark(cfg, train, valid, test)
    if not intervention:
        return before
    x, y = train
    pool = [{"theta": float(t), "s_recon": float(s)} for t in np.linspace(0, cfg["temperature"], 6)
            for s in np.linspace(-cfg["stress"], cfg["stress"], 7)]
    rng = np.random.default_rng(np.random.SeedSequence([cfg["seed"], 42, 2]))
    additions = []
    for step in range(24):
        data = np.column_stack([np.arange(len(x)), x, y, np.full(len(x), max(cfg["noise"], 1e-6)), np.zeros(len(x))])
        policy = design(data, pool, seed=cfg["seed"])
        selected = policy["policy_picks"]["D"]
        candidate = next(row for row in policy["candidates"] if row["experiment_id"] == selected)
        new_point = np.array([[candidate["theta"], candidate["s_recon"]]])
        new_y = observe(new_point, rng, cfg["noise"])
        x = np.vstack([x, new_point])
        y = np.concatenate([y, new_y])
        additions.append({"step": step+1, "theta": candidate["theta"], "stress": candidate["s_recon"],
                          "information_gain": candidate["information_gain"]})
    # Selection also needs independent excitation. This fresh validation block is
    # independent of both the proposed observations and the fixed held-out test.
    vrng = np.random.default_rng(np.random.SeedSequence([cfg["seed"], 43, 2]))
    xv = np.column_stack([vrng.uniform(0, cfg["temperature"], 64), vrng.uniform(-cfg["stress"], cfg["stress"], 64)])
    after = benchmark(cfg, (x, y), (xv, observe(xv, vrng, cfg["noise"])), test)
    return {"before": before, "after": after, "recommendations": additions,
            "policy": "D-optimal campaign design on normalized θ and s",
            "provenance": "SYNTHETIC_INTERVENTION_NO_HARDWARE_EXECUTION"}


async def scenarios(_):
    return ok({"scenarios": SCENARIOS, "defaults": DEFAULT, "provenance": "SYNTHETIC_PLANTED_LAW"}, "Benchmark catalogue")


async def execute(request):
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("Supply an object with benchmark parameters.")
        cfg = config_from(body)
        return ok(await run_in_threadpool(run, cfg, request.url.path.endswith("/intervention")), "P0 analysis completed")
    except (ValueError, TypeError, OverflowError) as exc:
        return fail("INVALID_P0_CONFIGURATION", str(exc), 400)
    except RuntimeError:
        return fail("P0_DISCOVERY_FAILED", "The symbolic engine failed. Check the optional PySR/Julia environment.", 422)


ROUTES = [
    Route(BASE + "/scenarios", scenarios),
    Route(BASE + "/run", execute, methods=["POST"]),
    Route(BASE + "/intervention", execute, methods=["POST"]),
]
