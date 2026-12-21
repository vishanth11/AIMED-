"""Regenerate the live synthetic benchmark evidence and scientific heatmap."""

from collections import Counter
from pathlib import Path
import csv
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from backend.p0_routes import run
from .p0_fixture import REFERENCE, SCENARIOS, config_from, dataset


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def main():
    out = Path("results_p0")
    out.mkdir(exist_ok=True)
    cases = {key: run(config_from({"scenario": key})) for key in SCENARIOS}
    observations = {}
    for key, result in cases.items():
        splits = dataset(result["configuration"])
        observations[result["dataset_id"]] = {
            "scenario": key,
            "configuration": result["configuration"],
            "splits": {name: {"inputs": x.tolist(), "observed_output": y.tolist()}
                       for name, (x, y) in zip(("train", "selection", "heldout"), splits)},
        }
    save(out / "observations.json", observations)
    save(out / "reference.json", {"provenance": "SYNTHETIC_EVALUATION_ONLY",
                                 "terms": ["1", "theta", "s", "theta*s"], "coefficients": REFERENCE})
    stems = {"identifiable": "identifiable_case", "confounded": "confounded_case", "near": "nearly_confounded_case"}
    for key, stem in stems.items():
        save(out / (stem + ".json"), cases[key])
    intervention = run(config_from({"scenario": "confounded"}), intervention=True)
    save(out / "before_after.json", intervention)
    trials = []
    for scenario in ("identifiable", "near", "noisy"):
        for n in (24, 96):
            for seed in range(42, 50):
                result = run(config_from({"scenario": scenario, "seed": seed, "n": n}))
                evaluation = result["evaluation"]
                selected = result["diagnostics"]["selected"]
                trials.append({"scenario": scenario, "seed": seed, "n": n,
                               "noise": result["configuration"]["noise"],
                               "terms": selected["terms"] if selected else [],
                               "test_rmse": selected["test_rmse"] if selected else None,
                               "stress_gate_passed": result["diagnostics"]["stress_gate_passed"],
                               "coefficients": evaluation["coefficients"]})
    summary = {}
    for scenario in ("identifiable", "near", "noisy"):
        subset = [r for r in trials if r["scenario"] == scenario]
        summary[scenario] = {"support_frequency": dict(Counter(" + ".join(r["terms"]) for r in subset)),
                             "gate_passes": int(sum(r["stress_gate_passed"] for r in subset))}
    save(out / "identifiability_comparison.json", {"cases": {
        key: {"status": row["validation_status"], "fisher": row["diagnostics"]["fisher"],
              "train_rmse": row["diagnostics"]["selected"]["train_rmse"] if row["diagnostics"]["selected"] else None,
              "heldout_rmse": row["diagnostics"]["selected"]["test_rmse"] if row["diagnostics"]["selected"] else None}
        for key, row in cases.items()}, "stability": summary, "trials": trials})
    with (out / "coefficient_recovery.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["scenario", "run_id", "term", "reference", "estimate", "absolute_error", "relative_error"])
        for key, row in cases.items():
            for c in row["evaluation"]["coefficients"]:
                writer.writerow([key, row["run_id"], c["term"], c["reference"], c["estimate"],
                                 c["absolute_error"], c["relative_error"]])

    rows = [cases["identifiable"], cases["confounded"], cases["near"], intervention["after"]]
    titles = ["Independent", "Perfectly confounded", "Nearly confounded", "After D-optimal sampling"]
    fig, axes = plt.subplots(1, 4, figsize=(13, 4), layout="constrained")
    scale = max(abs(np.asarray(row["diagnostics"]["fisher"]["matrix"])).max() for row in rows)
    for ax, title, row in zip(axes, titles, rows):
        diag = row["diagnostics"]["fisher"]
        image = ax.imshow(diag["matrix"], cmap="RdBu_r", vmin=-scale, vmax=scale)
        ax.set_title(f"{title}\nRank {diag['rank']}/4")
        ax.set_xticks(range(4), ["a₀", "a₁", "a₂", "a₃"])
        ax.set_yticks(range(4), ["a₀", "a₁", "a₂", "a₃"])
    fig.colorbar(image, ax=axes, shrink=.7, label="Weighted Fisher information")
    fig.suptitle("AIMED · Synthetic normalized mobility benchmark")
    fig.savefig(out / "fim_heatmap.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
