"""Read-only adapters for saved research outputs and the standalone AIMED benchmark solver."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np
from starlette.requests import Request
from starlette.routing import Route

from aimed.config import apply_profile, load_config
from aimed.data import OperatingCondition
from aimed.models import run_simulation

from .aimed_library.routes.responses import fail, ok


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

BENCHMARK_REPORT_INDEX: dict[str, dict[str, Any]] = {
    "aimed_standard": {
        "run_id": "aimed_standard",
        "label": "AIMED · saved standard-profile pipeline",
        "profile": "standard",
        "source_file": "results_final/reports/final_report.json",
        "synthetic": True,
    },
    "aimed_quick": {
        "run_id": "aimed_quick",
        "label": "AIMED · saved quick-profile pipeline",
        "profile": "quick",
        "source_file": "results_quick_run/reports/final_report.json",
        "synthetic": True,
    },
    "phase3_research": {
        "run_id": "phase3_research",
        "label": "AIMED Phase 3 · Calibration, Robustness & OED Benchmark",
        "profile": "research",
        "source_file": "results_phase3/reports/phase3_report.json",
        "synthetic": True,
    },
}


def _read_result(relative_path: str) -> dict[str, Any] | None:
    path = REPOSITORY_ROOT / relative_path
    if not path.is_file():
        return None
    with path.open(encoding="utf-8") as result_file:
        return json.load(result_file)


async def list_benchmark_runs(_request: Request):
    """Explicit registry of saved synthetic benchmark runs (standard vs quick)."""
    runs: list[dict[str, Any]] = []
    for run_id, meta in BENCHMARK_REPORT_INDEX.items():
        rep = _read_result(meta["source_file"])
        if rep is None:
            runs.append({**meta, "available": False})
            continue
        m = rep.get("metadata", {})
        runs.append({
            **meta,
            "available": True,
            "seed": m.get("seed"),
            "nx": m.get("nx"),
            "ny": m.get("ny"),
            "steps": m.get("steps"),
            "runtime_s": m.get("runtime_s"),
            "use_pysr": m.get("use_pysr"),
            "best_schedule": rep.get("best_schedule"),
        })
    return ok({"runs": runs}, "Saved benchmark registry retrieved")


async def discovery_result(request: Request):
    benchmark = request.path_params["benchmark"]
    method = request.query_params.get("method", "pysindy").lower()

    if benchmark == "phase1":
        source = "data/phase1_reference_report.json"
        report = _read_result(source)
        if report is None:
            return ok(
                {"available": False, "benchmark": "Phase 1", "source_file": source,
                 "unavailable_reason": f"Saved result is missing: {source}"},
                "Phase 1 discovery result unavailable",
            )
        try:
            noise_index = int(request.query_params.get("noise_index", "0"))
        except ValueError:
            return fail("INVALID_NOISE_INDEX", "noise_index must be an integer from 0 to 2.", 400)
        noise_results = report.get("noise", [])
        if noise_index < 0 or noise_index >= len(noise_results):
            return fail("INVALID_NOISE_INDEX", "noise_index must select an available saved Phase 1 noise case.", 400)
        case = noise_results[noise_index]
        if method == "pysr":
            method_name = "PySR"
            equation = case.get("pysr", {}).get("expression")
            metric = case.get("pysr", {}).get("equation", {}).get("curve_relative_rmse")
        elif method == "pysindy":
            method_name = case.get("extraction", {}).get("engine", "PySINDy")
            equation = case.get("equation", {}).get("expression")
            metric = case.get("equation", {}).get("curve_relative_rmse")
        else:
            return fail("INVALID_DISCOVERY_METHOD", "method must be pysindy or pysr.", 400)
        if not equation:
            return ok(
                {"available": False, "benchmark": "Phase 1", "source_file": source,
                 "method": method_name, "noise_level": case.get("noise"),
                 "unavailable_reason": f"No {method_name} equation is saved for this noise case."},
                "Phase 1 equation unavailable",
            )
        return ok(
            {
                "available": True,
                "benchmark": "Phase 1 · stress-mobility benchmark",
                "source_file": source,
                "method": method_name,
                "noise_level": case.get("noise"),
                "planted_equation": case.get("equation", {}).get("true_expression"),
                "recovered_equation": equation,
                "validation_metric": metric,
                "validation_metric_name": "Curve relative RMSE",
            },
            "Saved Phase 1 equation retrieved",
        )

    if benchmark == "phase2":
        source = "results/report.json"
        if _read_result(source) is None:
            return ok(
                {"available": False, "benchmark": "Phase 2", "source_file": source,
                 "unavailable_reason": f"Saved result is missing: {source}"},
                "Phase 2 discovery result unavailable",
            )
        return ok(
            {
                "available": False,
                "benchmark": "Phase 2 · identifiability and intervention benchmark",
                "source_file": source,
                "unavailable_reason": "The saved Phase 2 report contains identifiability, intervention, and validation analysis, but no standalone recovered-equation record.",
            },
            "No standalone Phase 2 equation is saved",
        )

    if benchmark == "aimed":
        run_id = request.query_params.get("run_id", "aimed_standard")
        schedule = request.query_params.get("schedule", "hybrid").lower()
        run_meta = BENCHMARK_REPORT_INDEX.get(run_id, BENCHMARK_REPORT_INDEX["aimed_standard"])
        source = run_meta["source_file"]
        report = _read_result(source)
        if report is None:
            return ok(
                {"available": False, "benchmark": "AIMED", "run_id": run_id, "source_file": source,
                 "unavailable_reason": f"Saved result is missing: {source}"},
                "AIMED discovery result unavailable",
            )
        all_scheds = report.get("stage1_all_schedules", {})
        method_results = all_scheds.get(schedule) if schedule in all_scheds else report.get("stage1_hybrid", {})
        if method == "pysr":
            method_name = "PySR"
            equation = method_results.get("pysr_expr")
        elif method == "pysindy":
            method_name = "PySINDy"
            equation = method_results.get("pysindy_expr")
        else:
            return fail("INVALID_DISCOVERY_METHOD", "method must be pysindy or pysr.", 400)
        if not equation or not report.get("true_expr"):
            return ok(
                {"available": False, "benchmark": "AIMED", "run_id": run_id, "source_file": source,
                 "method": method_name,
                 "unavailable_reason": f"The saved AIMED report does not contain a {method_name} equation and planted reference."},
                "AIMED equation unavailable",
            )
        meta = report.get("metadata", {})
        return ok(
            {
                "available": True,
                "benchmark": run_meta["label"],
                "run_id": run_meta["run_id"],
                "profile": meta.get("profile", run_meta["profile"]),
                "grid": f"{meta.get('nx', '?')}x{meta.get('ny', '?')}",
                "steps": meta.get("steps"),
                "seed": meta.get("seed"),
                "schedule": schedule,
                "best_schedule": report.get("best_schedule"),
                "source_file": source,
                "method": method_name,
                "noise_level": None,
                "noise_level_note": "Noise level is not recorded with this saved equation.",
                "planted_equation": report["true_expr"],
                "recovered_equation": equation,
                "train_nrmse": method_results.get("train_nrmse"),
                "validation_metric": method_results.get("test_nrmse"),
                "validation_metric_name": "Held-out normalized RMSE",
            },
            "Saved AIMED equation retrieved",
        )

    return fail("UNKNOWN_BENCHMARK", "benchmark must be phase1, phase2, or aimed.", 404)


async def research_evidence(request: Request):
    run_id = request.query_params.get("run_id", "aimed_standard")
    run_meta = BENCHMARK_REPORT_INDEX.get(run_id, BENCHMARK_REPORT_INDEX["aimed_standard"])
    phase1_source = "data/phase1_reference_report.json"
    phase2_source = "results/report.json"
    aimed_source = run_meta["source_file"]
    phase1 = _read_result(phase1_source)
    phase2 = _read_result(phase2_source)
    aimed = _read_result(aimed_source)

    phase1_validation = []
    if phase1 is not None:
        for case in phase1.get("noise", []):
            phase1_validation.append(
                {
                    "noise_level": case.get("noise"),
                    "train_count": case.get("train_count"),
                    "normalized_rmse": case.get("training", {}).get("validation_normalized_rmse"),
                }
            )

    aimed_validation = []
    if aimed is not None:
        validation = aimed.get("validation", {})
        for key, label in (
            ("level1_twin_unseen_nrmse", "Level 1 · twin unseen NRMSE"),
            ("level1_model_b_unseen_nrmse", "Level 1 · Model B unseen NRMSE"),
            ("level2_independent_solver_unseen_nrmse", "Level 2 · independent solver unseen NRMSE"),
        ):
            if key in validation:
                aimed_validation.append({"label": label, "normalized_rmse": validation[key]})

    phase2_evidence: dict[str, Any] | None = None
    if phase2 is not None:
        phase2_evidence = {
            "confounding": phase2.get("confounding"),
            "profiles": [
                {
                    "observation": profile.get("kind"),
                    "parameter": profile.get("parameter"),
                    "estimate": profile.get("estimate"),
                    "interval": profile.get("interval"),
                    "noise_level": profile.get("noise"),
                }
                for profile in phase2.get("profiles", [])
            ],
            "diagnostics": phase2.get("structural"),
            "constraint_checks": [
                {
                    "name": item.get("name"),
                    "accepted_full": item.get("accepted_full"),
                    "nrmse": item.get("nrmse"),
                    "checks": item.get("checks"),
                }
                for item in phase2.get("constraints", {}).get("ablation", [])
            ],
            "regime": phase2.get("regime"),
        }

    return ok(
        {
            "sources": {
                "phase1": {"label": "Phase 1 · original stress-mobility benchmark", "file": phase1_source, "synthetic": True, "available": phase1 is not None},
                "phase2": {"label": "Phase 2 · identifiability and intervention benchmark", "file": phase2_source, "synthetic": True, "available": phase2 is not None},
                "aimed": {"label": run_meta["label"], "run_id": run_meta["run_id"], "file": aimed_source, "synthetic": True, "available": aimed is not None},
            },
            "phase1_validation": phase1_validation,
            "phase2": phase2_evidence,
            "phase2_validation_unavailable_reason": (
                "The saved Phase 2 report includes a Phase 1 comparison, not a standalone Phase 2 held-out validation table."
                if phase2 is not None else f"Saved result is missing: {phase2_source}"
            ),
            "aimed_validation": aimed_validation,
            "aimed_level3": (aimed or {}).get("validation", {}).get("level3"),
            "aimed_reliability": (
                {
                    "run_id": run_meta["run_id"],
                    "metadata": aimed.get("metadata"),
                    "structural": aimed.get("structural"),
                    "identifiability_comparison": aimed.get("identifiability_comparison"),
                    "ensemble": {
                        "n_members": aimed.get("ensemble", {}).get("n_members"),
                        "term_frequencies": aimed.get("ensemble", {}).get("term_frequencies"),
                        "form_counts": aimed.get("ensemble", {}).get("form_counts"),
                        "pysr_forms": aimed.get("ensemble", {}).get("pysr_forms"),
                    },
                    "uncertainty": {
                        "trials": aimed.get("uncertainty", {}).get("trials"),
                        "n_ensemble": aimed.get("uncertainty", {}).get("n_ensemble"),
                        "calibration_nominal": aimed.get("uncertainty", {}).get("calibration_nominal"),
                        "empirical_coverage_quantile_90": aimed.get("uncertainty", {}).get("empirical_coverage"),
                        "coverage_by_level_quantile": aimed.get("uncertainty", {}).get("coverage_by_level_quantile"),
                        "coverage_by_level_gaussian": aimed.get("uncertainty", {}).get("coverage_by_level_gaussian"),
                        "calibration_honesty_note": "90% quantile intervals in this saved standard run under-cover (50%–58.3% quantile, 66.7%–83.3% Gaussian across 12 trials); Student-t and split-conformal calibration are implemented in src/aimed/uncertainty.py.",
                    },
                    "top_recommended_experiment": aimed.get("top_recommended_experiment"),
                    "closed_loop": aimed.get("closed_loop"),
                    "generalization": {
                        k: v for k, v in (aimed.get("generalization") or {}).items()
                        if isinstance(v, (int, float, str, bool))
                    },
                }
                if aimed is not None
                else None
            ),
        },
        "Saved synthetic research evidence retrieved",
    )


async def benchmark_simulation(request: Request):
    body = await request.json()
    if not isinstance(body, dict):
        return fail("INVALID_SIMULATION_INPUT", "Request body must be a JSON object.", 400)

    numeric_limits = {
        "vds_V": (0.0, 24.0),
        "vgs_V": (0.0, 24.0),
        "tamb_K": (250.0, 600.0),
        "top_traction_MPa": (0.0, 100.0),
    }
    values: dict[str, float] = {}
    for name, (minimum, maximum) in numeric_limits.items():
        value = body.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return fail("INVALID_SIMULATION_INPUT", f"{name} must be a finite number.", 400)
        if value < minimum or value > maximum:
            return fail("INVALID_SIMULATION_INPUT", f"{name} must be between {minimum:g} and {maximum:g}.", 400)
        values[name] = float(value)

    side_mode = body.get("side_mode")
    if side_mode not in ("free", "clamped"):
        return fail("INVALID_SIMULATION_INPUT", "side_mode must be free or clamped.", 400)

    config = apply_profile(load_config(), "quick")
    condition = OperatingCondition(
        vds_V=values["vds_V"],
        vgs_V=values["vgs_V"],
        tamb_K=values["tamb_K"],
        side_mode=side_mode,
        top_traction_MPa=values["top_traction_MPa"],
    )
    result = run_simulation("FULL", condition, config)
    output = result.outputs[0]
    fields = [
        [
            output.jx[index].detach().cpu().tolist(),
            output.theta[index].detach().cpu().tolist(),
            output.sigma_h[index].detach().cpu().tolist(),
        ]
        for index in range(len(output.current_id))
    ]
    steps = len(output.current_id)
    end_time = float(config["solver"]["end_time_nd"])
    time_axis = [end_time * (index + 1) / steps for index in range(steps)]
    width = float(config["device"]["lx_um"]) / float(config["device"]["ly_um"])
    axis = np.linspace(0.0, width, int(config["solver"]["nx"])).tolist()

    payload = {
        "id": f"aimed-{uuid4().hex[:12]}",
        "dataset": "AIMED synthetic SiC MOSFET benchmark",
        "mode": result.model_type,
        "units": "Nondimensional solver fields; time is nondimensional.",
        "condition_units": ["V", "V", "K", "MPa"],
        "condition": [values["vds_V"], values["vgs_V"], values["tamb_K"], values["top_traction_MPa"]],
        "noise": 0.0,
        "placement": "solver default (4 sensors)",
        "axis": axis,
        "time": time_axis,
        "fields": fields,
        "observed": [
            [
                float(output.current_id[index].item()),
                *[float(value) for value in output.temp_sensors[index].detach().cpu().tolist()],
            ]
            for index in range(steps)
        ],
        "sensors": [[int(row), int(column)] for row, column in result.sensor_coords],
        "equation": str(result.spec.sympy_expr),
        "solver": {
            "profile": result.metadata["profile"],
            "runtime_s": result.runtime_s,
            "diagnostics": output.diagnostics,
            "boundary_residuals": output.boundary_residuals,
        },
    }
    return ok(payload, "AIMED synthetic benchmark simulation completed")


async def phase3_research_evidence(_request: Request):
    """Serve saved Phase 3 reliability, calibration, robustness, OED, and Level-3 readiness evidence."""
    source = "results_phase3/reports/phase3_report.json"
    report = _read_result(source)
    if report is None:
        return ok(
            {
                "available": False,
                "source_file": source,
                "unavailable_reason": "Phase 3 benchmark report has not been generated yet.",
            },
            "Phase 3 benchmark report unavailable",
        )
    return ok(
        {
            "available": True,
            "source_file": source,
            **report,
        },
        "Phase 3 research evidence retrieved",
    )


ROUTES = [
    Route("/api/v1/research/runs", list_benchmark_runs, methods=["GET"]),
    Route("/api/v1/research/discovery/{benchmark}", discovery_result, methods=["GET"]),
    Route("/api/v1/research/evidence", research_evidence, methods=["GET"]),
    Route("/api/v1/research/phase3", phase3_research_evidence, methods=["GET"]),
    Route("/api/v1/simulation/benchmark", benchmark_simulation, methods=["POST"]),
]
