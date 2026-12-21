"""Synthetic generator and post-fit reference evaluation. The fitter imports neither."""

import numpy as np

REFERENCE = (1., -.45, .35, -.12)
SCENARIOS = {
    "identifiable": "Independent temperature and stress",
    "confounded": "Perfect confounding: s = 2θ",
    "near": "Near confounding: s ≈ 2θ",
    "insufficient": "Three training observations",
    "noisy": "Independent inputs with elevated observation noise",
    "incorrect": "Additive candidate library with weak in-domain excitation",
}
DEFAULT = {"scenario": "identifiable", "n": 96, "temperature": .45, "stress": .8, "noise": .006,
           "seed": 42, "library": "quadratic", "algorithm": "stlsq"}


def config_from(body):
    cfg = {key: body.get(key, value) for key, value in DEFAULT.items()}
    if (cfg["scenario"] not in SCENARIOS or cfg["library"] not in {"additive", "interaction", "quadratic"}
            or cfg["algorithm"] not in {"stlsq", "pysindy", "pysr", "library"}):
        raise ValueError("Unknown benchmark, library or discovery algorithm.")
    for key in ("n", "seed"):
        value = cfg[key]
        if not isinstance(value, (int, float)) or value != int(value):
            raise ValueError(f"{key} must be an integer.")
        cfg[key] = int(value)
    for key in ("temperature", "stress", "noise"):
        cfg[key] = float(cfg[key])
    if not (12 <= cfg["n"] <= 512 and 0 <= cfg["seed"] < 2**32
            and .02 <= cfg["temperature"] <= .8 and .05 <= cfg["stress"] <= 1
            and 0 <= cfg["noise"] <= .2):
        raise ValueError("Configuration is outside the supported synthetic benchmark domain.")
    if cfg["scenario"] == "insufficient":
        cfg["n"] = 3
    if cfg["scenario"] == "noisy":
        cfg["noise"] = max(.04, cfg["noise"])
    if cfg["scenario"] == "incorrect":
        cfg["library"] = "additive"
    return cfg


def observe(x, rng, noise):
    t, s = x.T
    a, b, c, d = REFERENCE
    return a + b*t + c*s + d*t*s + rng.normal(0, noise, len(t))


def dataset(cfg):
    fit_rng, validation_rng, test_rng = (np.random.default_rng(seed) for seed in np.random.SeedSequence(cfg["seed"]).spawn(3))

    def samples(rng, n, independent=False):
        t = rng.uniform(0, cfg["temperature"], n)
        s = rng.uniform(-cfg["stress"], cfg["stress"], n)
        if not independent and cfg["scenario"] in {"confounded", "near"}:
            t = rng.uniform(0, min(cfg["temperature"], .48 * cfg["stress"]), n)
            s = 2*t
            if cfg["scenario"] == "near":
                s += rng.uniform(-.015, .015, n) * cfg["stress"]
        if not independent and cfg["scenario"] == "incorrect":
            s *= .08
        x = np.column_stack([t, s])
        return x, observe(x, rng, cfg["noise"])

    return samples(fit_rng, cfg["n"]), samples(validation_rng, 64), samples(test_rng, 80, independent=True)
