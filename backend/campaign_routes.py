"""Phase 5 Experimental Campaign, Stress Reconstruction, Coupling Discovery & OED API Routes."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np
from starlette.requests import Request
from starlette.routing import Route

from aimed.campaign_schema import synchronize_and_register_observations
from aimed.mechanical_reconstruction import CoordinateRegistration, reconstruct_stress_field
from aimed.phase5_pipeline import run_phase5_pipeline
from aimed.stress_identifiability import (
    analyze_stress_coupling_identifiability,
    discover_stress_coupling_with_uq,
    rank_mechanical_oed_experiments,
)
from .aimed_library.routes.responses import fail, ok

ROOT = Path(__file__).resolve().parents[1]


def _ensure_phase5_report() -> dict[str, Any]:
    rep_path = ROOT / "results_phase5" / "reports" / "phase5_report.json"
    if rep_path.exists():
        return json.loads(rep_path.read_text(encoding="utf-8"))
    return run_phase5_pipeline("results_phase5")


def _conn(request: Request):
    return request.app.state.ctx.conn


async def list_campaigns(request: Request):
    conn = _conn(request)
    rows = conn.execute("SELECT * FROM experimental_campaigns ORDER BY created_at DESC").fetchall()
    campaigns = []
    for r in rows:
        campaigns.append({
            "campaign_id": r["campaign_id"],
            "owner_id": r["owner_id"],
            "name": r["name"],
            "description": r["description"],
            "specimen_pathway": r["specimen_pathway"],
            "loading_method": r["loading_method"],
            "material_id": r["material_id"],
            "crystal_orientation": r["crystal_orientation"],
            "is_real_hardware": bool(r["is_real_hardware"]),
            "status": r["status"],
            "metadata": json.loads(r["metadata_json"]),
            "created_at": r["created_at"],
        })
    p5 = _ensure_phase5_report()
    return ok(
        {
            "campaigns": campaigns,
            "validation_flags": p5["validation_flags"],
            "real_data_validated": False,
        },
        "Experimental campaigns listed",
    )


async def create_campaign(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    name = str(body.get("name") or "").strip()
    if not name:
        return fail("INVALID_CAMPAIGN", "Campaign name is required.", 400)
    cid = f"camp-{uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    conn = _conn(request)
    conn.execute(
        """INSERT INTO experimental_campaigns
        (campaign_id, owner_id, name, description, specimen_pathway, loading_method, material_id, crystal_orientation, is_real_hardware, status, metadata_json, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            cid,
            str(body.get("owner_id") or "researcher"),
            name,
            str(body.get("description") or "4H-SiC controlled thermal & mechanical coupling campaign"),
            str(body.get("specimen_pathway") or "bare_4h_sic_mosfet_die"),
            str(body.get("loading_method") or "four_point_bending"),
            str(body.get("material_id") or "sic_4h"),
            str(body.get("crystal_orientation") or "c_axis_4deg_offcut"),
            1 if bool(body.get("is_real_hardware", False)) else 0,
            "PLANNED_AWAITING_MEASUREMENTS",
            json.dumps(body.get("metadata") or {}),
            now,
            now,
        ),
    )
    conn.commit()
    return ok({"campaign_id": cid, "name": name, "status": "PLANNED_AWAITING_MEASUREMENTS"}, "Campaign created", status_code=201)


async def get_campaign_detail(request: Request):
    cid = request.path_params["campaign_id"]
    conn = _conn(request)
    row = conn.execute("SELECT * FROM experimental_campaigns WHERE campaign_id = ?", (cid,)).fetchone()
    if row is None:
        return fail("NOT_FOUND", f"Campaign {cid!r} not found.", 404)
    specs = conn.execute("SELECT * FROM campaign_specimens WHERE campaign_id = ?", (cid,)).fetchall()
    obs_rows = conn.execute("SELECT id, specimen_id, experiment_id, data_sha256, n_rows, missing_counts_json, registration_json, observations_json, created_at FROM campaign_observations WHERE campaign_id = ? ORDER BY id DESC", (cid,)).fetchall()
    return ok(
        {
            "campaign": {
                "campaign_id": row["campaign_id"],
                "name": row["name"],
                "description": row["description"],
                "specimen_pathway": row["specimen_pathway"],
                "loading_method": row["loading_method"],
                "crystal_orientation": row["crystal_orientation"],
                "is_real_hardware": bool(row["is_real_hardware"]),
                "status": row["status"],
            },
            "specimens": [dict(s) for s in specs],
            "observation_batches": [
                {
                    "id": o["id"],
                    "specimen_id": o["specimen_id"],
                    "experiment_id": o["experiment_id"],
                    "data_sha256": o["data_sha256"],
                    "n_rows": o["n_rows"],
                    "missing_counts": json.loads(o["missing_counts_json"]),
                    "observations": json.loads(o["observations_json"])[:30],
                }
                for o in obs_rows
            ],
        },
        "Campaign detail loaded",
    )


async def add_campaign_specimen(request: Request):
    cid = request.path_params["campaign_id"]
    conn = _conn(request)
    if conn.execute("SELECT 1 FROM experimental_campaigns WHERE campaign_id = ?", (cid,)).fetchone() is None:
        return fail("NOT_FOUND", f"Campaign {cid!r} not found.", 404)
    try:
        body = await request.json()
    except Exception:
        body = {}
    sid = f"spec-{uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO campaign_specimens (specimen_id, campaign_id, device_id, architecture, dimensions_json, orientation, calibration_ref, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            sid,
            cid,
            str(body.get("device_id") or "sic_4h_die_01"),
            str(body.get("architecture") or "sic_planar_mosfet"),
            json.dumps(body.get("dimensions") or {"lx_um": 20.0, "ly_um": 20.0}),
            str(body.get("orientation") or "c_axis_4deg_offcut"),
            str(body.get("calibration_ref") or "uncalibrated"),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    conn.commit()
    return ok({"specimen_id": sid, "campaign_id": cid}, "Specimen registered", status_code=201)


async def ingest_campaign_measurements(request: Request):
    cid = request.path_params["campaign_id"]
    conn = _conn(request)
    if conn.execute("SELECT 1 FROM experimental_campaigns WHERE campaign_id = ?", (cid,)).fetchone() is None:
        return fail("NOT_FOUND", f"Campaign {cid!r} not found.", 404)
    try:
        body = await request.json()
    except Exception:
        body = {}
    raw_rows = body.get("rows") or []
    if not isinstance(raw_rows, list) or not raw_rows:
        return fail("INVALID_MEASUREMENTS", "Provide non-empty list of synchronized rows.", 400)
    reg = CoordinateRegistration(**(body.get("registration") or {}))
    synced = synchronize_and_register_observations(
        raw_rows,
        registration=reg,
        clock_offset_s=float(body.get("clock_offset_s", 0.0)),
    )
    conn.execute(
        "INSERT INTO campaign_observations (campaign_id, specimen_id, experiment_id, data_sha256, n_rows, missing_counts_json, registration_json, observations_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            cid,
            str(raw_rows[0].get("specimen_id") or "spec_01"),
            str(raw_rows[0].get("experiment_id") or "exp_01"),
            synced["data_sha256"],
            synced["n_observations"],
            json.dumps(synced["missing_counts"]),
            json.dumps(synced["registration"]),
            json.dumps(synced["observations"]),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    conn.commit()
    return ok(synced, "Synchronized observations ingested", status_code=201)


async def run_stress_reconstruction_route(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    res = reconstruct_stress_field(
        nx=int(body.get("nx", 9)),
        ny=int(body.get("ny", 9)),
        delta_T_K=float(body.get("delta_T_K", 75.0)),
        applied_top_traction_MPa=float(body.get("top_traction_MPa", 0.0)),
        applied_bending_MPa=float(body.get("bending_MPa", 40.0)),
        observed_surface_strain_xx=body.get("observed_surface_strain_xx"),
        side_mode=str(body.get("side_mode", "free")),
        orientation=str(body.get("orientation", "c_axis_4deg_offcut")),
        mode=str(body.get("mode", "plane_strain")),
        n_mc=int(body.get("n_mc", 15)),
    )
    rid = f"stress-{uuid4().hex[:10]}"
    conn = _conn(request)
    conn.execute(
        "INSERT INTO stress_reconstructions (run_id, campaign_id, orientation, mode, channel_sigma_h_MPa, channel_sigma_h_std_MPa, result_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            rid,
            body.get("campaign_id"),
            res["orientation"],
            res["mode"],
            res["channel_hydrostatic_stress_MPa"],
            res["channel_sigma_h_std_MPa"],
            json.dumps(res),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    conn.commit()
    return ok({"run_id": rid, **res}, "Stress field reconstructed with propagated MC uncertainty")


async def get_stress_reconstruction_route(request: Request):
    rid = request.path_params["run_id"]
    row = _conn(request).execute("SELECT * FROM stress_reconstructions WHERE run_id = ?", (rid,)).fetchone()
    if row is None:
        return fail("NOT_FOUND", f"Stress reconstruction {rid!r} not found.", 404)
    return ok({"run_id": rid, **json.loads(row["result_json"])}, "Stress reconstruction retrieved")


async def run_coupling_identifiability_route(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    th = np.asarray(body.get("theta") or [], dtype=float)
    s = np.asarray(body.get("s_recon") or [], dtype=float)
    y = np.asarray(body.get("y_norm") or [], dtype=float)
    if len(th) < 3 or len(th) != len(s) or len(th) != len(y):
        return fail("INVALID_INPUT", "theta, s_recon, and y_norm must have equal length >= 3.", 400)
    ident = analyze_stress_coupling_identifiability(th, s, y, y_std=float(body.get("y_std", 0.015)), s_std=float(body.get("s_std", 0.02)))
    return ok(ident, "Coupling identifiability assessed")


async def run_coupling_discovery_route(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    th = np.asarray(body.get("theta") or [], dtype=float)
    s = np.asarray(body.get("s_recon") or [], dtype=float)
    y = np.asarray(body.get("y_norm") or [], dtype=float)
    if len(th) < 3 or len(th) != len(s) or len(th) != len(y):
        return fail("INVALID_INPUT", "theta, s_recon, and y_norm must have equal length >= 3.", 400)
    disc = discover_stress_coupling_with_uq(
        th, s, y,
        experiment_ids=body.get("experiment_ids"),
        y_std=float(body.get("y_std", 0.015)),
        s_std=float(body.get("s_std", 0.02)),
        n_mc=int(body.get("n_mc", 20)),
    )
    return ok(disc, "Coupling discovery completed")


async def get_mechanical_oed_recommendations(request: Request):
    p5 = _ensure_phase5_report()
    return ok(p5["mechanical_oed_protocol"], "Phase 5 mechanical OED recommendations retrieved")


async def get_phase5_report_route(request: Request):
    return ok(_ensure_phase5_report(), "Phase 5 multi-physics validation report retrieved")


ROUTES = [
    Route("/api/v1/experiments/campaigns", list_campaigns, methods=["GET"]),
    Route("/api/v1/experiments/campaigns", create_campaign, methods=["POST"]),
    Route("/api/v1/experiments/campaigns/{campaign_id}", get_campaign_detail, methods=["GET"]),
    Route("/api/v1/experiments/campaigns/{campaign_id}/specimens", add_campaign_specimen, methods=["POST"]),
    Route("/api/v1/experiments/campaigns/{campaign_id}/measurements", ingest_campaign_measurements, methods=["POST"]),
    Route("/api/v1/experiments/stress/reconstruct", run_stress_reconstruction_route, methods=["POST"]),
    Route("/api/v1/experiments/stress/{run_id}", get_stress_reconstruction_route, methods=["GET"]),
    Route("/api/v1/experiments/coupling/identifiability", run_coupling_identifiability_route, methods=["POST"]),
    Route("/api/v1/experiments/coupling/discovery", run_coupling_discovery_route, methods=["POST"]),
    Route("/api/v1/experiments/oed/recommendations", get_mechanical_oed_recommendations, methods=["GET"]),
    Route("/api/v1/experiments/phase5/report", get_phase5_report_route, methods=["GET"]),
]
