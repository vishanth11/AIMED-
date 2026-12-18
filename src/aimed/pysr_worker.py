"""Subprocess worker for PySR symbolic regression (isolates Julia/juliacall from PyTorch)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m aimed.pysr_worker <input.npz> <output.json>")
    in_path, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    data = np.load(in_path)
    X = data["X"]
    y = data["y"]
    niterations = int(data["niterations"][0])
    seed = int(data["seed"][0])

    # Import pysr/juliacall in a clean process with zero torch imports
    from pysr import PySRRegressor
    import sympy as sp

    reg = PySRRegressor(
        niterations=niterations,
        binary_operators=["+", "-", "*"],
        unary_operators=[],
        maxsize=14,
        populations=8,
        verbosity=0,
        progress=False,
        random_state=seed,
        deterministic=True,
        procs=0,
        multithreading=False,
    )
    reg.fit(X, y, variable_names=["theta", "sigma"])
    expr = sp.simplify(reg.sympy())
    out_path.write_text(json.dumps({"expr": str(expr)}), encoding="utf-8")


if __name__ == "__main__":
    main()
