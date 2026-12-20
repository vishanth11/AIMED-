"""Phase 4 External Experimental Dataset & Validation REST API Routes."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np
from starlette.requests import Request
from starlette.responses import FileResponse
from starlette.routing import Route

from aimed.external_datasets import EXTERNAL_DATA_ROOT, build_dataset_registry
from aimed.external_validation import (
    _fit_ridge_conformal_domain,
    _regression_metrics,
    evaluate_external_ood,
    evaluate_real_data_discovery,
    validate_external_electrical,
    validate_external_thermal,
)
from aimed.phase4_pipeline import run_phase4_pipeline
from aimed.uncertainty import wilson_confidence_interval
from .aimed_library.routes.responses import fail, ok

ROOT = Path(__file__).resolve().parents[1]


def _ensure_phase4_loaded() -> tuple[dict[str, Any], dict[str, Any]]:
    reg_path = EXTERNAL_DATA_ROOT / "registry" / "dataset_registry.json"
    rep_path = ROOT / "results_phase4" / "reports" / "phase4_report.json"
    if not reg_path.exists():
        reg = build_dataset_registry(EXTERNAL_DATA_ROOT)
    else:
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
    if not rep_path.exists():
        rep = run_phase4_pipeline("results_phase4", EXTERNAL_DATA_ROOT)
    else:
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
    return reg, rep


def _load_processed_bundle(dataset_id: str) -> dict[str, Any] | None:
    proc_path = EXTERNAL_DATA_ROOT / "processed" / f"{dataset_id}_processed.json"
    if not proc_path.exists():
        return None
    return json.loads(proc_path.read_text(encoding="utf-8"))


async def list_external_datasets(request: Request):
    """List public candidate experimental datasets, suitability matrix, and evidence categories."""
    reg, rep = _ensure_phase4_loaded()
    q = (request.query_params.get("q") or "").strip().lower()
    cls_filter = (request.query_params.get("classification") or "").strip().upper()
    items = reg.get("datasets", [])
    if q:
        items = [
            d
            for d in items
            if q in d.get("dataset_id", "").lower()
            or q in d.get("title", "").lower()
            or q in d.get("device_identity", "").lower()
            or q in d.get("repository", "").lower()
        ]
    if cls_filter:
        items = [d for d in items if (d.get("suitability", {}).get("classification", "").upper() == cls_filter)]
    return ok(
        {
            "registry_version": reg.get("registry_version"),
            "counts": reg.get("counts"),
            "honesty_statement": reg.get("honesty_statement"),
            "evidence_levels": rep.get("evidence_levels", {}),
            "real_data_validated": False,
            "electrical_real_data_validated": rep.get("electrical_real_data_validated", False),
            "thermal_subsystem_status": rep.get("thermal_subsystem_status", "THERMAL_DATA_UNAVAILABLE"),
            "datasets": items,
        },
        "External dataset registry retrieved",
    )


async def get_external_dataset_detail(request: Request):
    """Return provenance metadata, variable mapping, quality summary, and preview records for one dataset."""
    ds_id = request.path_params["dataset_id"]
    reg, _ = _ensure_phase4_loaded()
    match = next((d for d in reg.get("datasets", []) if d["dataset_id"] == ds_id), None)
    if match is None:
        return fail("NOT_FOUND", f"External dataset {ds_id!r} not found in registry.", 404)

    bundle = _load_processed_bundle(ds_id)
    qual_path = EXTERNAL_DATA_ROOT / "processed" / f"{ds_id}_quality_report.json"
    qual_rep = json.loads(qual_path.read_text(encoding="utf-8")) if qual_path.exists() else None
    preview_rows: list[dict[str, Any]] = []
    if bundle is not None:
        mapped = bundle.get("mapped", {})
        if "records" in mapped:
            preview_rows = mapped["records"][:15]
        elif "rds_curves" in mapped:
            preview_rows = mapped["rds_curves"].get("curve_low_rds", [])[:15]
        elif "devices_45" in mapped:
            preview_rows = mapped["devices_45"][:15]

    return ok(
        {
            "dataset": match,
            "processed_available": bundle is not None,
            "variable_mapping": bundle.get("metadata", {}).get("variable_mapping", {}) if bundle else {},
            "conversion_audit": bundle.get("mapped", {}).get("conversion_audit", [])[:8] if bundle else [],
            "rejected_rows": bundle.get("mapped", {}).get("rejected_rows", [])[:15] if bundle else [],
            "quality": bundle.get("quality", {}) if bundle else {},
            "quality_report": qual_rep,
            "preview_records": preview_rows,
        },
        f"Dataset detail loaded for {ds_id}",
    )


async def run_external_validation_endpoint(request: Request):
    """Execute live external validation on an ingested dataset with configurable train/cal/test split."""
    try:
        body = await request.json()
    except Exception:
        body = {}

    ds_id = str(body.get("dataset_id") or "zenodo_7238382")
    train_frac = float(body.get("train_fraction", 0.50))
    cal_frac = float(body.get("cal_fraction", 0.20))
    if not (0.20 <= train_frac <= 0.75) or not (0.10 <= cal_frac <= 0.40) or (train_frac + cal_frac >= 0.90):
        return fail("INVALID_SPLIT", "Require 0.20<=train_fraction<=0.75, 0.10<=cal_fraction<=0.40, sum < 0.90.", 400)

    bundle = _load_processed_bundle(ds_id)
    if bundle is None:
        return fail(
            "RAW_DATA_UNAVAILABLE",
            f"Raw archive for {ds_id!r} is not ingested locally (check HTTP 401/403 or abstract-only access status).",
            422,
        )

    reg, _ = _ensure_phase4_loaded()
    ds_meta = next((d for d in reg.get("datasets", []) if d["dataset_id"] == ds_id), {})
    run_id = f"extval-{ds_id}-{uuid4().hex[:8]}"

    if ds_id == "zenodo_7238382":
        res = validate_external_electrical(bundle)
        mapped = bundle["mapped"]
        pts = [p for p in mapped["rds_curves"]["curve_low_rds"] if p["tj_C"] >= 25.0]
        ref = min(pts, key=lambda p: abs(p["tj_C"] - 25.0))
        t0_k, g0 = ref["tj_K"], ref["conductance_S"]
        T_c = np.array([p["tj_C"] for p in pts], dtype=float)
        theta = (np.array([p["tj_K"] for p in pts], dtype=float) - t0_k) / t0_k
        g_norm = np.array([p["conductance_S"] / g0 for p in pts], dtype=float)
        X = np.column_stack([np.ones_like(theta), theta, theta ** 2])
        n = len(pts)
        i_tr = max(4, int(n * train_frac))
        i_cal = max(i_tr + 3, min(n - 3, int(n * (train_frac + cal_frac))))
        fit = _fit_ridge_conformal_domain(X[:i_tr], g_norm[:i_tr], X[i_tr:i_cal], g_norm[i_tr:i_cal])
        m, s, _ = fit["predict"](X[i_cal:])
        hw = fit["q90"] * np.sqrt(s ** 2 + fit["noise_floor"] ** 2)
        hits = int(np.sum((g_norm[i_cal:] >= m - hw) & (g_norm[i_cal:] <= m + hw)))
        payload = {
            "validation_run_id": run_id,
            "dataset_id": ds_id,
            "doi": ds_meta.get("doi"),
            "license": ds_meta.get("license"),
            "subsystem_scope": "ELECTRICAL_SUBSYSTEM",
            "subsystem_status": res["electrical_subsystem_status"],
            "real_data_validated": False,
            "electrical_real_data_validated": res["electrical_real_data_validated"],
            "split_summary": {"train_n": i_tr, "cal_n": i_cal - i_tr, "test_n": n - i_cal},
            "custom_split_test_metrics": {
                **_regression_metrics(g_norm[i_cal:], m),
                "coverage_90": float(hits / max(1, len(m))),
                "wilson_ci_95": wilson_confidence_interval(hits, max(1, len(m))),
                "t_c": T_c[i_cal:].tolist(),
                "y_true": g_norm[i_cal:].tolist(),
                "y_pred": m.tolist(),
            },
            "zero_shot_warm": res["zero_shot_aimed_synthetic_linear_warm_25_175C"],
            "cold_ood": res["calibrated_quadratic_law"]["ood_cold_minus48_25C"],
            "ood_warning": "Temperatures < 25 C trigger OUT_OF_DISTRIBUTION (Vth shift & cold carrier freeze-out).",
            "observations": res["observation_operator"],
            "vth_ztc_finding": res["vth_shift_and_ztc_evidence"]["physics_finding"],
        }
    elif ds_id == "zenodo_20395811":
        res = validate_external_thermal(bundle)
        payload = {
            "validation_run_id": run_id,
            "dataset_id": ds_id,
            "doi": ds_meta.get("doi"),
            "license": ds_meta.get("license"),
            "subsystem_scope": "THERMAL_SUBSYSTEM",
            "subsystem_status": res["thermal_status"],
            "real_data_validated": False,
            "identified_parameters": res["identified_parameters"],
            "splits": res["splits"],
            "trajectory_preview": res["trajectory_preview"],
            "ood_warning": "Thermocouple package temperatures (26.4-50.5C) cannot serve as 2D die junction or stress fields.",
            "observations": res["sensor_mapping_note"],
        }
    elif ds_id == "zenodo_24149337":
        z72_b = _load_processed_bundle("zenodo_7238382")
        if z72_b is None:
            return fail("MISSING_DEPENDENCY", "zenodo_7238382 bundle required for joint OOD comparison.", 500)
        ood = evaluate_external_ood(z72_b, bundle)["manufacturer_and_voltage_shift_zenodo_24149337"]
        payload = {
            "validation_run_id": run_id,
            "dataset_id": ds_id,
            "doi": ds_meta.get("doi"),
            "license": ds_meta.get("license"),
            "subsystem_scope": "EXTERNAL_GENERALIZATION_OOD",
            "subsystem_status": "OOD_DETECTOR_ACTIVE_WITH_ABSTENTION",
            "real_data_validated": False,
            "regimes": ood,
            "ood_warning": "3300V Lab DPT is flagged OUT_OF_DISTRIBUTION (conformal_guarantee_claimed=False; coverage dropped to 66.7%).",
            "observations": "Manufacturer-held-out & 3300V voltage-class extrapolation on 45 commercial SiC MOSFETs + NC State 3.3kV Lab DPT.",
        }
    else:
        return fail("UNSUPPORTED_VALIDATION", f"No subsystem validator implemented for {ds_id!r}.", 422)

    if bool(body.get("save_report", True)):
        save_dir = ROOT / "results_phase4" / "saved_validations"
        save_dir.mkdir(parents=True, exist_ok=True)
        out_file = save_dir / f"{run_id}.json"
        out_file.write_text(
            json.dumps({**payload, "saved_at": datetime.now(timezone.utc).isoformat()}, indent=2),
            encoding="utf-8",
        )
        payload["saved_report_path"] = str(out_file.relative_to(ROOT)).replace("\\", "/")

    return ok(payload, f"External validation completed for {ds_id}")


async def get_phase4_report(_request: Request):
    """Return full machine-readable Phase 4 validation report."""
    _, rep = _ensure_phase4_loaded()
    return ok(rep, "Phase 4 validation report retrieved")


async def get_phase4_plot(request: Request):
    """Serve generated Phase 4 validation plots."""
    name = Path(request.path_params["plot_name"]).name
    path = ROOT / "results_phase4" / "plots" / name
    if not path.exists() or path.suffix.lower() != ".png":
        return fail("NOT_FOUND", f"Plot {name!r} not found.", 404)
    return FileResponse(path, media_type="image/png")


ROUTES = [
    Route("/api/v1/external/datasets", list_external_datasets, methods=["GET"]),
    Route("/api/v1/external/datasets/{dataset_id}", get_external_dataset_detail, methods=["GET"]),
    Route("/api/v1/external/validate", run_external_validation_endpoint, methods=["POST"]),
    Route("/api/v1/external/report", get_phase4_report, methods=["GET"]),
    Route("/api/v1/external/plots/{plot_name}", get_phase4_plot, methods=["GET"]),
]
