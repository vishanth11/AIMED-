"""Reproducible public-subsystem reanalysis and separate synthetic policy trials."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
from zipfile import ZipFile

import numpy as np
import sympy as sp

from .external_adapters import Zenodo20395811Adapter, Zenodo7238382Adapter, Zenodo24149337Adapter
from .external_validation import _regression_metrics, evaluate_external_ood
from .stress_identifiability import analyze_stress_coupling_identifiability
from .thermal_hierarchy import evaluate_thermal_hierarchy, _rollout_m1_1rc, _rollout_m2_1rc_switching, _rollout_m3_two_node_foster
from .thermal_registration import comparison_metrics

ROOT = Path(__file__).resolve().parents[2]
SEED = 202606
ADAPTER_FILES = {
    "zenodo_20395811": ("fr06final.csv", "fr06final_temperature.xlsx"),
    "zenodo_7238382": ("Rds_on1.xlsx", "GateThresholdVoltage1.xlsx", "trans1.xlsx"),
    "zenodo_24149337": ("SiC_SwitchingLoss_45Device_Raw_v3.csv", "PUBLIC_LAB_DPT_3300V_27_GeneSiC_JBSFET.csv"),
}


def verify_adapter_inputs(root, dataset_id):
    archives = list((root / "raw" / dataset_id).glob("*.zip"))
    if len(archives) != 1:
        raise ValueError(f"Expected a unique original archive for {dataset_id}.")
    with ZipFile(archives[0]) as archive:
        hashes = {}
        for name in ADAPTER_FILES[dataset_id]:
            paths = list((root / "extracted" / dataset_id).rglob(name))
            originals = [member for member in archive.namelist() if member.rsplit("/", 1)[-1] == name]
            if len(paths) != 1 or len(originals) != 1:
                raise ValueError(f"Expected a unique archive and extracted member for {name}.")
            content = paths[0].read_bytes()
            if content != archive.read(originals[0]):
                raise ValueError(f"Adapter input differs from the original archive: {name}.")
            hashes[name] = hashlib.sha256(content).hexdigest()
    return hashes


def moving_block_interval(hits, block, seed=SEED):
    """Descriptive coverage uncertainty for serially correlated rows."""
    hits = np.asarray(hits, dtype=float)
    rng = np.random.default_rng(seed)
    n = len(hits)
    start = rng.integers(0, n - block + 1, (2000, (n + block - 1) // block))
    sample = (start[:, :, None] + np.arange(block)).reshape(len(start), -1)[:, :n]
    return np.quantile(hits[sample].mean(axis=1), [.025, .975]).tolist()


def thermal_study(bundle):
    records = bundle["mapped"]["records"]
    t, current, voltage, tc, coolant = np.array([
        [row[key] for key in ("time_s", "irms_mean_A", "vdc_V", "tc_mean_K", "t_coolant_in_K")]
        for row in records
    ]).T
    dt, delta = np.diff(t), tc - coolant
    if np.any(dt <= 0):
        raise ValueError("Mission timestamps must be strictly increasing.")
    params = evaluate_thermal_hierarchy(bundle)["selected_params"]
    m1, m2, m3 = (params[k] for k in ("M1", "M2", "M3"))
    pred = {
        "M1": _rollout_m1_1rc(current**2, dt, delta[0], m1["tau_s"], m1["alpha_c"], m1["q_bias"]),
        "M2": _rollout_m2_1rc_switching(current**2, voltage*current, dt, delta[0],
            m2["tau_s"], m2["alpha_c"], m2["alpha_sw"], m2["q_bias"]),
        "M3": _rollout_m3_two_node_foster(current**2, voltage*current, dt, delta[0],
            m3["tau_fast_s"], m3["tau_slow_s"], m3["k_fast"], m3["k_slow"], m3["k_sw"], m3["q_bias"])[0],
    }
    a, b, c = (int(len(t) * f) for f in (.50, .60, .70))
    selection_rmse = {key: comparison_metrics(delta[a:b], p[a:b])["rmse_K"] for key, p in pred.items()}
    selected = min(selection_rmse, key=selection_rmse.get)
    scores = {}
    for key, p in pred.items():
        residuals = p - delta
        calibration = np.sort(np.abs(residuals[b:c]))
        order = int(np.ceil((len(calibration) + 1) * .90))
        if order > len(calibration):
            raise ValueError("Too few calibration residuals.")
        radius = float(calibration[order - 1])
        hits = np.abs(residuals[c:]) <= radius
        stress_test = {}
        for lag in (-2, 2):
            shifted_current = current[np.clip(np.arange(len(t)) + lag, 0, len(t) - 1)]
            if key == "M1":
                shifted = _rollout_m1_1rc(shifted_current**2, dt, delta[0], m1["tau_s"], m1["alpha_c"], m1["q_bias"])
                stress_test[str(lag)] = comparison_metrics(delta[c:], shifted[c:])["rmse_K"]
        scores[key] = {
            "test_temperature": comparison_metrics(tc[c:], (p + coolant)[c:]),
            "test_rise_above_coolant": comparison_metrics(delta[c:], p[c:]),
            "nominal_coverage": .90, "empirical_coverage": float(np.mean(hits)),
            "mean_interval_width_K": 2 * radius, "width_over_test_temperature_range": 2 * radius / float(np.ptp(tc[c:])),
            "coverage_moving_block_ci95": {str(k): moving_block_interval(hits, k) for k in (5, 10, 20)},
            "residual_lag1_correlation": float(np.corrcoef(residuals[c:-1], residuals[c+1:])[0, 1]),
            "fixed_model_current_shift_rmse_K": stress_test,
        }
    return {"dataset_id": "zenodo_20395811", "observable": "mean of module thermocouples",
            "n": len(t), "time_range_s": [float(t[0]), float(t[-1])], "temperature_range_K": [float(tc.min()), float(tc.max())],
            "split_counts": [a, b-a, c-b, len(t)-c], "selected_by_selection_rmse": selected,
            "selection_rmse_K": selection_rmse, "test": scores, "train_parameters": params,
            "domain": "one mission profile",
            "interval_scope": "Descriptive dependent-series coverage; no exchangeability guarantee."}


def electrical_study(bundle):
    rows = bundle["mapped"]["rds_curves"]["curve_low_rds"]
    temp, response = np.array([[p["tj_C"], p["conductance_S"]] for p in rows]).T
    train = (temp >= 25) & (temp <= 110)
    selection = (temp > 110) & (temp <= 125)
    cal = (temp > 125) & (temp <= 145)
    test, cold = temp > 145, temp < 25
    t0 = float(temp[train][0] + 273.15)
    g0 = float(response[train][0])
    theta, y = (temp + 273.15 - t0) / t0, response / g0
    candidates, matrices = {}, {}
    for order in (1, 2):
        X = np.vander(theta, order + 1, increasing=True)
        matrices[order] = X
        c = np.linalg.lstsq(X[train], y[train], rcond=None)[0]
        expr = sum(float(v) * sp.Symbol("theta")**i for i, v in enumerate(c))
        sv = np.linalg.svd(X[train], compute_uv=False)
        inverse_information = np.linalg.pinv(X[train].T @ X[train])
        scales = np.sqrt(np.diag(inverse_information))
        candidates[order] = {"expression": str(expr), "coefficients": c.tolist(), "selection": _regression_metrics(y[selection], X[selection] @ c),
                             "design_rank": int(np.linalg.matrix_rank(X[train])), "design_singular_values": sv.tolist(),
                             "fim_eigenvalues_unit_weight": (sv[::-1] ** 2).tolist(),
                             "fim_condition_number_unit_weight": float((sv[0]/sv[-1])**2),
                             "local_parameter_correlation_unit_weight": (inverse_information / np.outer(scales, scales)).tolist()}
    selected = min(candidates, key=lambda k: candidates[k]["selection"]["rmse"])
    X = matrices[selected]
    # Selection is frozen before any held-out predictions are evaluated.
    c = np.asarray(candidates[selected]["coefficients"])
    predicted = X @ c
    residual = np.sort(np.abs(y[cal] - predicted[cal]))
    order = int(np.ceil((len(residual) + 1) * .90))
    radius = float(residual[order-1]) if order <= len(residual) else None
    metrics = {}
    for key, mask in (("warm_holdout", test), ("cold_ood", cold)):
        error = abs(y[mask] - predicted[mask])
        metrics[key] = _regression_metrics(y[mask], predicted[mask]) | {
            "positive_prediction": bool(np.all(predicted[mask] > 0)),
            "nominal_coverage": .90, "empirical_coverage": float(np.mean(error <= radius)) if radius is not None else None,
            "mean_interval_width": 2 * radius if radius is not None else None,
            "normalized_interval_width": 2 * radius / float(np.ptp(y[mask])) if radius is not None else None,
        }
    return {"dataset_id": "zenodo_7238382", "observable": "normalized curated conductance curve", "t0_K": t0, "g0_S": g0,
            "split_counts": [int(k.sum()) for k in (train, selection, cal, test, cold)],
            "candidates": candidates, "selected_order": selected, "test": metrics,
            "status": "REAL_DATA_SUBSYSTEM_CANDIDATE",
            "stress_status": "INSUFFICIENT_INFORMATION_FOR_STRESS_DISCOVERY",
            "interval_scope": "One device curve; temperatures are not independent specimen replicates."}


def policy_trials(trials=40, rounds=12, seed=SEED):
    """Paired trials for six policies using the existing campaign ranking and identifiability."""
    from backend.experimental_design import design

    pool = np.array([(t, s) for t in np.linspace(.03, .40, 5) for s in np.linspace(-.50, .50, 5)])
    candidate_grid = [{"theta": t, "s_recon": s} for t, s in pool]
    grid_order = [0, 4, 20, 24, 12, 2, 10, 14, 22, 6, 8, 16]
    truth = np.array([1., -.45, .35, -.25])
    policies = ("random", "grid", "D", "A", "E", "discrimination")
    output = []
    for trial in range(trials):
        rng = np.random.default_rng(seed + trial)
        sigma = .008 if trial % 2 == 0 else .025
        baseline_theta = np.array([.03, .08, .14, .19, .25, .30])
        baseline_stress = .30 * baseline_theta
        initial = np.column_stack([baseline_theta, baseline_stress])
        def basis(points):
            t, s = points.T
            return np.column_stack([np.ones(len(points)), t, s, t*s])
        initial_values = basis(initial) @ truth + rng.normal(0, sigma, len(initial))
        noise = rng.normal(0, sigma, (rounds, len(pool)))
        for policy in policies:
            data = np.column_stack([np.arange(len(initial)), initial, initial_values,
                                    np.full(len(initial), sigma), np.zeros(len(initial))])
            eligible = list(range(len(pool)))
            first = None
            for step in range(rounds):
                if policy == "grid":
                    ix = grid_order[step]
                else:
                    ranked = design(data, [candidate_grid[i] for i in eligible], seed=seed + trial*rounds + step)
                    ix = eligible[int(ranked["policy_picks"][policy].split("-")[-1]) - 1]
                eligible.remove(ix)
                value = float((basis(pool[ix:ix+1]) @ truth)[0] + noise[step, ix])
                data = np.vstack([data, [len(data), *pool[ix], value, sigma, 0]])
                X = basis(data[:, 1:3])
                fit = np.linalg.lstsq(X, data[:, 3], rcond=None)[0]
                rank = int(np.linalg.matrix_rank(X))
                condition = float(np.linalg.cond(X)**2) if rank == 4 else None
                if first is None and condition is not None and condition <= 5000:
                    first = step + 1
            result = analyze_stress_coupling_identifiability(data[:, 1], data[:, 2], data[:, 3], sigma, 0)
            output.append({"trial": trial, "policy": policy, "noise_sd": sigma,
                           "coefficient_rmse": float(np.sqrt(np.mean((fit[1:] - truth[1:])**2))),
                           "final_fim_condition": condition, "rounds_to_condition_5000": first,
                           "bic_recovers_planted_support": result.get("best_by_bic") == "H2_interaction",
                           "status": result["status"], "profile_ci95": result["profile_ci_95"]})
    summary = {}
    for policy in policies:
        summary[policy] = {}
        for sigma in (.008, .025):
            rows = [row for row in output if row["policy"] == policy and row["noise_sd"] == sigma]
            rmses = np.array([row["coefficient_rmse"] for row in rows])
            boot = np.random.default_rng(seed).choice(rmses, (2000, len(rows)), replace=True).mean(axis=1)
            summary[policy][str(sigma)] = {
                "mean_coefficient_rmse": float(np.mean(rmses)), "bootstrap_mean_ci95": np.quantile(boot, [.025, .975]).tolist(),
                "median_fim_condition": float(np.median([row["final_fim_condition"] for row in rows])),
                "bic_recovery_fraction": float(np.mean([row["bic_recovers_planted_support"] for row in rows])),
                "condition_target_fraction": float(np.mean([row["rounds_to_condition_5000"] is not None for row in rows])),
                "median_rounds_to_target_with_failures_at_budget_plus_one": float(np.median(
                    [row["rounds_to_condition_5000"] or rounds + 1 for row in rows])),
                "practical_identifiability_fraction": float(np.mean([row["status"] == "IDENTIFIABLE" for row in rows])),
            }
    return {"source": "SYNTHETIC_FIXTURE", "seed": seed, "trials": trials, "rounds": rounds,
            "planted_coefficients": truth.tolist(), "summary": summary, "trial_results": output}


def data_inventory(destination):
    root = ROOT / "data/external"
    info = {
        "zenodo_20395811": ("PUBLIC_EXPERIMENTAL_MEASUREMENT", "3300", "26.4–50.5 °C (module thermocouples)", "Module thermocouples and coolant"),
        "zenodo_7238382": ("PUBLIC_EXPERIMENTAL_MEASUREMENT", "1200 class (registry)", "−48.7–175 °C", "Static curve origin incomplete; DPT oscilloscope recorded"),
        "zenodo_24149337": ("DIGITIZED_LITERATURE_DATA", "650/1200/1700", "25–200 °C", "Datasheet-derived switching energies; source uncertainty varies"),
    }
    rows = []
    for file in sorted((root / "metadata").glob("*.json")):
        meta = json.loads(file.read_text(encoding="utf-8"))
        if "dataset_id" not in meta:
            continue
        key = meta["dataset_id"]
        category, voltage, temperature, sensor = info.get(
            key, ("INCOMPLETE_OR_INACCESSIBLE", "UNVERIFIED", "UNVERIFIED", "UNVERIFIED"))
        scope = meta["suitability"]
        files = [ROOT / p for p in meta["files_acquired"]]
        hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in files if p.is_file()}
        expected = meta.get("raw_checksums", {})
        for path in files:
            name = str(path.relative_to(ROOT))
            if path.name in expected and hashes.get(name) != expected[path.name]:
                raise ValueError(f"Missing or mismatched registered raw artifact: {path.name}")
        rows.append({
            "dataset_id": key, "classification": category, "source": meta["title"], "doi": meta["doi"],
            "url": meta["record_url"], "device_manufacturer_model": meta["device_identity"], "polytype": scope["material_match"],
            "voltage_rating_V": voltage, "temperature_range": temperature, "electrical": scope["electrical_measurements"],
            "thermal": scope["thermal_measurements"], "mechanical": scope["mechanical_measurements"], "sensor": sensor,
            "sampling": scope["sampling_information"], "conditions": scope["operating_conditions"],
            "calibration": "Calibration records not verified; " + scope["measurement_uncertainty"],
            "missing": "Co-registered die thermal and mechanically excited electrical data unavailable",
            "license": meta["license"], "permitted_use": "See source license and underlying artifact provenance",
            "sha256_by_artifact": json.dumps(hashes, sort_keys=True), "availability": meta["raw_data_access"],
        })
        if key in {"zenodo_7238382", "zenodo_24149337"}:
            record = rows[-1].copy()
            if key == "zenodo_24149337":
                record.update(dataset_id=key + ":lab_dpt", classification="PUBLIC_EXPERIMENTAL_MEASUREMENT",
                              voltage_rating_V="3300", temperature_range="25 / 75 / 125 °C",
                              device_manufacturer_model="GeneSiC G3R60MS33N", sensor="DPT energy summaries; raw waveforms not verified")
            else:
                record.update(dataset_id=key + ":static_curves", classification="INCOMPLETE_OR_INACCESSIBLE",
                              sensor="Published numerical workbook; original sensor and raw acquisition chain unverified")
            rows.append(record)
    for path, description in (
        ("data/ingestion_demo.npz", "Ingestion demo"),
        ("data/phase1_reference_report.json", "Phase 1 simulated benchmark"),
        ("results/benchmark_evaluation_only.npz", "Benchmark evaluation artifact"),
        ("results_phase5/thermal/phase5-example.npz", "Solver thermal example"),
        ("results_phase5/thermal/synthetic-closed-loop.json", "Synthetic campaign demonstration"),
        ("protocol/measurements_template.csv", "Blank protocol template"),
    ):
        file = ROOT / path
        if file.is_file():
            row = dict.fromkeys(rows[0], "NOT_APPLICABLE")
            row.update(dataset_id=path, classification="SYNTHETIC_MEASUREMENT" if not path.startswith("protocol/") else "INCOMPLETE_OR_INACCESSIBLE",
                       source=description, availability="local", sha256_by_artifact=json.dumps({path: hashlib.sha256(file.read_bytes()).hexdigest()}))
            rows.append(row)
    with destination.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def mechanical_checks():
    from .constitutive import hexagonal_stiffness, reconstruct_tensor, rotate_stiffness
    from .mechanical_reconstruction import FOUR_H_SIC_STIFFNESS_GPA, reconstruct_stress_field

    C = hexagonal_stiffness(*(FOUR_H_SIC_STIFFNESS_GPA[key]["value"] for key in ("C11", "C12", "C13", "C33", "C44")))
    strain = np.array([[1e-4, 2e-5, -2e-5], [2e-5, -2e-4, 3e-5], [-2e-5, 3e-5, 4e-4]])
    native = reconstruct_tensor(C, strain)["stress_MPa"]
    q, _ = np.linalg.qr(np.random.default_rng(SEED).normal(size=(3, 3)))
    q[:, 0] *= np.linalg.det(q)
    rotated = reconstruct_tensor(rotate_stiffness(C, q), q @ strain @ q.T)["stress_MPa"]
    bend = []
    compliance = np.linalg.inv(C)
    for n in (7, 11, 15):
        y = np.linspace(-1., 1., n)
        # Analytical pure bending center-span uniaxial stress sigma_xx = M*y/I.
        expected = 40 * y
        eps = expected[:, None] / 1000 * compliance[:, 0]
        strain_line = np.array([np.diag(row[:3]) for row in eps])
        computed = reconstruct_tensor(C, strain_line)
        rec = reconstruct_stress_field(nx=n, ny=n, applied_bending_MPa=40, orientation="c_axis_vertical", n_mc=4)
        bend.append({"mesh": n, "analytical_stress_max_error_MPa": float(np.max(abs(computed["stress_MPa"][:, 0, 0] - expected))),
                     "analytical_hydrostatic_max_error_MPa": float(np.max(abs(computed["hydrostatic_MPa"] - expected / 3))),
                     "reduced_solver_channel_stress_MPa": rec["channel_hydrostatic_stress_MPa"],
                     "reduced_solver_equilibrium_residual_MPa_per_um": rec["equilibrium_residual_MPa_per_um"]})
    return {"evidence": "NUMERICAL_AND_ANALYTICAL", "C_GPa": C.tolist(), "compliance_per_GPa": compliance.tolist(),
            "minimum_stiffness_eigenvalue_GPa": float(np.min(np.linalg.eigvalsh(C))),
            "rotation_max_stress_error_MPa": float(np.max(abs(rotated - q @ native @ q.T))),
            "rotated_energy_error_MPa": float(abs(np.sum(rotated * (q @ strain @ q.T)) - np.sum(native * strain))/2),
            "checks_by_mesh": bend}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results_phase6")
    parser.add_argument("--inventory", type=Path, default=ROOT / "PHASE6_DATA_INVENTORY.csv")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    inventory_rows = data_inventory(args.inventory)
    adapters = (Zenodo20395811Adapter(), Zenodo7238382Adapter(), Zenodo24149337Adapter())
    data = {}
    hashes = {}
    input_hashes = {}
    for adapter in adapters:
        input_hashes[adapter.dataset_id] = verify_adapter_inputs(ROOT / "data/external", adapter.dataset_id)
        bundle = adapter.run_all(ROOT / "data/external/extracted" / adapter.dataset_id)["bundle"]
        data[adapter.dataset_id] = bundle
        hashes[adapter.dataset_id] = hashlib.sha256(
            json.dumps(bundle["mapped"], sort_keys=True, allow_nan=False).encode()).hexdigest()
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "dependencies": {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "sympy", "torch")},
        "analysis_version": "phase6-validation-v1", "seed": SEED, "inventory_rows": inventory_rows,
        "adapter_input_sha256": input_hashes, "mapped_data_hashes": hashes,
        "thermal": thermal_study(data["zenodo_20395811"]),
        "electrical": electrical_study(data["zenodo_7238382"]),
        "ood": evaluate_external_ood(data["zenodo_7238382"], data["zenodo_24149337"]),
        "mechanical": mechanical_checks(), "active_learning": policy_trials(),
    }
    (args.out / "validation.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
