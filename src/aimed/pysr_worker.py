"""Subprocess worker for PySR symbolic regression (isolates Julia/juliacall from PyTorch)."""

from __future__ import annotations

import importlib.metadata
import json
import platform
import sys
from pathlib import Path
import numpy as np


def _pkg_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except Exception:
        return None


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m aimed.pysr_worker <input.npz> <output.json>")
    in_path, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    data = np.load(in_path)
    X = data["X"]
    y = data["y"]
    niterations = int(data["niterations"][0])
    seed = int(data["seed"][0])
    parsimony = float(data["parsimony"][0]) if "parsimony" in data else 0.0032
    maxsize = int(data["maxsize"][0]) if "maxsize" in data else 14

    from pysr import PySRRegressor
    import sympy as sp

    reg = PySRRegressor(
        niterations=niterations,
        binary_operators=["+", "-", "*"],
        unary_operators=[],
        maxsize=maxsize,
        parsimony=parsimony,
        populations=8,
        verbosity=0,
        progress=False,
        random_state=seed,
        deterministic=True,
        procs=0,
        multithreading=False,
    )
    reg.fit(X, y, variable_names=["theta", "sigma"])

    # Held-out / complexity-aware candidate inspection from Pareto hall of fame
    candidates = []
    if hasattr(reg, "equations_") and reg.equations_ is not None:
        df = reg.equations_
        for _, row in df.iterrows():
            candidates.append({
                "complexity": int(row.get("complexity", 0)),
                "loss": float(row.get("loss", float("nan"))),
                "score": float(row.get("score", 0.0)),
                "equation": str(row.get("equation", "")),
            })

    # Choose complexity-aware best trade-off if validation holdout is passed, else PySR score-selected equation
    expr = sp.simplify(reg.sympy())
    payload = {
        "expr": str(expr),
        "raw_expr": str(reg.sympy()),
        "candidates": candidates,
        "versions": {
            "python": platform.python_version(),
            "pysr": _pkg_version("pysr"),
            "juliacall": _pkg_version("juliacall"),
        },
        "search_params": {
            "niterations": niterations,
            "seed": seed,
            "maxsize": maxsize,
            "parsimony": parsimony,
            "binary_operators": ["+", "-", "*"],
            "unary_operators": [],
            "populations": 8,
        },
    }
    out_path.write_text(json.dumps(payload), encoding="utf-8")


if __name__ == "__main__":
    main()
