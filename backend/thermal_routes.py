"""Spatial transient archives backed by the existing SiC PDE solver."""

import csv
import hashlib
import io
import json
from zipfile import BadZipFile
from uuid import uuid4

import numpy as np
import torch
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, Response
from starlette.routing import Route

from aimed.config import apply_profile, compute_scales, load_config
from aimed.models import get_model_spec
from aimed.simulator import SiCMOSFETSimulator
from aimed.thermal_registration import compare_observations

from .aimed_library.routes.responses import fail, ok
from .auth import get_current_user

BASE = "/api/v1/thermal/simulations"
DEVICE = "sic_planar_mosfet"


def solve_archive(body, simulation_id, directory):
    model = body.get("model_id", "FULL")
    if model not in {"FULL", "BASELINE"} or body.get("device_id", DEVICE) != DEVICE:
        raise ValueError("Select the planar SiC benchmark and Model A or Model B.")
    cfg = apply_profile(load_config(), "quick")
    cfg["solver"]["steps"] = 24
    resolution = str(body.get("resolution", cfg["solver"]["nx"]))
    if resolution not in {"7", "11", "15"}:
        raise ValueError("Choose a 7, 11 or 15 node grid per dimension.")
    cfg["solver"]["nx"] = cfg["solver"]["ny"] = int(resolution)
    if "duration_us" in body:
        duration = float(body["duration_us"])
        if not .05 <= duration <= 10:
            raise ValueError("Duration must be between 0.05 and 10 microseconds for this lab profile.")
        cfg["solver"]["end_time_nd"] = duration * 1e-6 / compute_scales(cfg).tau0_s
    sim = SiCMOSFETSimulator(cfg)
    spec = get_model_spec(model, cfg)
    operating = dict(cfg["operating_defaults"])
    for key in ("vds_V", "vgs_V", "tamb_K"):
        operating[key] = float(body.get(key, operating[key]))
    if not (0 <= operating["vds_V"] <= 100 and 0 <= operating["vgs_V"] <= 30
            and 200 <= operating["tamb_K"] <= 500):
        raise ValueError("Inputs exceed this benchmark's numerical input domain.")
    if not isinstance(body.get("cooling", False), bool):
        raise ValueError("Cooling must be a boolean.")
    steps = cfg["solver"]["steps"]
    off = steps // 2 if body.get("cooling") else None
    with torch.no_grad():
        out = sim.simulate(**{k: operating[k] for k in ("vds_V", "vgs_V", "tamb_K")},
                           coupling_fn=spec.mu_fn, k_fn=spec.k_fn, power_off_after_step=off)
    fields = np.empty((steps + 1, sim.ny, sim.nx))
    fields[0] = operating["tamb_K"]
    fields[1:] = sim.scales.T0_K * (1 + out.theta.numpy())
    if not np.isfinite(fields).all() or np.any(fields <= 0):
        raise ValueError("Solver returned invalid absolute temperature fields.")
    length = sim.scales.L0_m * 1e6
    x = sim.xx[0].numpy() * length
    y = sim.yy[:, 0].numpy() * length
    times = np.linspace(0, cfg["solver"]["end_time_nd"] * sim.scales.tau0_s, steps + 1)
    flat = fields.reshape(len(times), -1)
    j, i = np.unravel_index(flat.argmax(axis=1), fields.shape[1:])
    meta = {
        "simulation_id": simulation_id, "device_id": DEVICE, "model_id": model,
        "source_type": "SIMULATION", "validation_status": "NOT_YET_VALIDATED",
        "temperature_unit": "K", "time_unit": "s", "x_unit": "um", "y_unit": "um",
        "x_coordinates": x.tolist(), "y_coordinates": y.tolist(), "time_values": times.tolist(),
        "shape": list(fields.shape), "operating_conditions": operating,
        "material_regions": sim.channel_region.to(torch.uint8).tolist(),
        "region_labels": {"0": "4H-SiC drift region", "1": "4H-SiC channel approximation"},
        "geometry_metadata": cfg["device"], "boundary_conditions": cfg["boundary_conditions"],
        "solver_metadata": cfg["solver"], "uncertainty_fields": None,
        "power_off_time_s": float(times[off]) if off is not None else None,
        "history": {"min": flat.min(axis=1).tolist(), "max": flat.max(axis=1).tolist(),
                    "mean": flat.mean(axis=1).tolist(), "hotspot_x": x[i].tolist(), "hotspot_y": y[j].tolist()},
    }
    directory.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(directory / f"{simulation_id}.npz", temperature_fields=fields,
                        x_coordinates=x, y_coordinates=y, time_values=times, metadata=json.dumps(meta))
    return meta


def read_fields(path, meta):
    with np.load(path, allow_pickle=False) as archive:
        for key in ("x_coordinates", "y_coordinates", "time_values"):
            if not np.array_equal(archive[key], meta[key]) or not np.all(np.diff(archive[key]) > 0):
                raise ValueError("Inconsistent archive coordinates.")
        if json.loads(str(archive["metadata"])) != meta:
            raise ValueError("Inconsistent archive metadata.")
        fields = archive["temperature_fields"]
    if list(fields.shape) != meta["shape"] or fields.dtype != np.float64 or not np.isfinite(fields).all() or np.any(fields <= 0):
        raise ValueError("Corrupted temperature archive.")
    return fields


async def thermal(request):
    ctx = request.app.state.ctx
    owner = get_current_user(request, ctx.config.default_dev_user, ctx.config.require_auth_header)
    directory = ctx.config.storage_dir / "thermal"
    sid = request.path_params.get("simulation_id")
    if request.method == "POST" and sid is None:
        try:
            body = await request.json()
            if not isinstance(body, dict):
                raise ValueError("Expected a simulation configuration object.")
            sid = uuid4().hex
            meta = await run_in_threadpool(solve_archive, body, sid, directory)
        except (ValueError, TypeError) as exc:
            return fail("INVALID_SIMULATION", str(exc), 400)
        with ctx.conn:
            ctx.conn.execute("INSERT INTO thermal_archives VALUES (?,?,?)", (sid, owner, json.dumps(meta)))
        return ok(meta, "Thermal simulation generated", status_code=201)
    if sid is None:
        rows = ctx.conn.execute("SELECT metadata FROM thermal_archives WHERE owner=? ORDER BY rowid DESC", (owner,))
        return ok([json.loads(row["metadata"]) for row in rows], "Thermal simulations")
    row = ctx.conn.execute("SELECT metadata FROM thermal_archives WHERE id=? AND owner=?", (sid, owner)).fetchone()
    if row is None:
        return fail("UNKNOWN_SIMULATION", "Thermal simulation not found.", 404)
    meta = json.loads(row["metadata"])
    action = request.path_params.get("action")
    path = directory / f"{sid}.npz"
    try:
        fields = await run_in_threadpool(read_fields, path, meta)
    except (ValueError, KeyError, OSError, EOFError, BadZipFile):
        return fail("THERMAL_ARCHIVE_INVALID", "Thermal archive failed validation.", 409)
    if request.method == "POST" and action != "measurements":
        return fail("UNKNOWN_RESOURCE", "Unknown thermal resource.", 404)
    if action == "measurements":
        if request.method == "GET":
            saved = ctx.conn.execute(
                "SELECT id, created_at, data_sha256, result FROM thermal_measurement_revisions "
                "WHERE simulation_id=? AND owner=? ORDER BY rowid DESC", (sid, owner),
            )
            return ok([dict(row) | {"result": json.loads(row["result"])} for row in saved], "Saved point comparisons")
        try:
            body = await request.json()
            if not isinstance(body, dict):
                raise ValueError("Expected a measurement submission object.")
            result = await run_in_threadpool(compare_observations, body, meta, fields)
            sha = hashlib.sha256(body["csv"].encode("utf-8")).hexdigest()
            revision = uuid4().hex
            result.update(simulation_id=sid, model_id=meta["model_id"], analysis_version="phase6-point-v1",
                          provenance={key: value for key, value in body.items() if key != "csv"})
            serialized = json.dumps(result, allow_nan=False)
            submission = json.dumps(body, allow_nan=False)
        except (ValueError, TypeError, KeyError, csv.Error) as exc:
            return fail("INVALID_THERMAL_MEASUREMENTS", str(exc), 400)
        with ctx.conn:
            ctx.conn.execute("INSERT INTO thermal_measurement_revisions "
                             "(id,simulation_id,owner,data_sha256,submission,result) VALUES (?,?,?,?,?,?)",
                             (revision, sid, owner, sha, submission, serialized))
        return ok({"id": revision, "data_sha256": sha, "result": result}, "Recorded point comparison", status_code=201)
    if action is None:
        return ok(meta, "Solver mesh and thermal metadata")
    if action == "npz":
        return FileResponse(path, filename=f"{sid}.npz", media_type="application/octet-stream")
    if action == "point":
        try:
            x, y = (int(request.query_params[k]) for k in ("x", "y"))
            if not (0 <= x < fields.shape[2] and 0 <= y < fields.shape[1]):
                raise ValueError
        except (KeyError, ValueError):
            return fail("INVALID_POINT", "Provide valid mesh indices x and y.", 400)
        return ok(fields[:, y, x].tolist(), "Point history in K")
    if action not in {"frame", "csv"}:
        return fail("UNKNOWN_RESOURCE", "Unknown thermal resource.", 404)
    try:
        index = int(request.query_params.get("index", "0"))
        if not 0 <= index < len(fields):
            raise ValueError
    except ValueError:
        return fail("INVALID_FRAME", "Time index is outside the archive.", 400)
    if action == "csv":
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(["simulation_id", "device_id", "model_id", "source_type", "validation_status",
                         "time_s", "x_um", "y_um", "temperature_K"])
        provenance = [meta[k] for k in ("simulation_id", "device_id", "model_id", "source_type", "validation_status")]
        for j, y in enumerate(meta["y_coordinates"]):
            for i, x in enumerate(meta["x_coordinates"]):
                writer.writerow([*provenance, meta["time_values"][index], x, y, fields[index, j, i]])
        return Response(stream.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{sid}-{index}.csv"'})
    return ok(fields[index].tolist(), "Temperature frame in K")


ROUTES = [
    Route(BASE, thermal, methods=["GET", "POST"]),
    Route(BASE + "/{simulation_id}", thermal, methods=["GET"]),
    Route(BASE + "/{simulation_id}/{action}", thermal, methods=["GET", "POST"]),
]
