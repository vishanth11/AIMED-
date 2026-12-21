"""Human-gated experimental workflow and append-only decision history."""

import hashlib
import json
from datetime import datetime
from uuid import uuid4

import numpy as np
from starlette.routing import Route
from starlette.concurrency import run_in_threadpool

from .aimed_library.routes.responses import fail, ok
from .auth import get_current_user
from .experimental_design import analyze, design, measurements

BASE = "/api/v1/experimental-design"
EVIDENCE_STATUS = {
    "RECOMMENDED": "AWAITING_APPROVAL",
    "AWAITING_MEASUREMENT": "AWAITING_MEASUREMENT",
    "DATA_UPLOADED": "MEASUREMENT_UPLOADED",
    "VALIDATED": "MEASUREMENT_VALIDATED",
    "ANALYZED": "REAL_EXPERIMENT_ANALYZED",
}


def timeline(conn, owner, campaign):
    rows = conn.execute(
        "SELECT sequence, state, operator, created_at, payload FROM design_loop_events "
        "WHERE owner = ? AND campaign = ? ORDER BY sequence", (owner, campaign),
    )
    events = [{**dict(row), "payload": json.loads(row["payload"])} for row in rows]
    if not events:
        return events
    simulated = events[0]["payload"]["source"] == "SIMULATED"
    for event in events:
        state = event["state"]
        event["evidence_status"] = "SIMULATED" if simulated else EVIDENCE_STATUS.get(state, state)
    return events


def attachment(body):
    raw = body["csv"]
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 500_000:
        raise ValueError("Supply a UTF-8 measurement CSV under 500 kB.")
    for key in ("sensor", "calibration", "dataset_id"):
        if not isinstance(body[key], str) or not body[key].strip():
            raise ValueError(f"Missing {key}.")
    source = body["source"]
    if source not in {"SIMULATED", "OPERATOR_SUPPLIED_MEASUREMENT"}:
        raise ValueError("Declare measurement provenance.")
    provenance = {}
    if source == "OPERATOR_SUPPLIED_MEASUREMENT":
        for key in ("specimen_id", "experiment_id", "condition_ref", "raw_parent_ref", "acquired_at"):
            value = body.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Physical measurement metadata requires {key}.")
            provenance[key] = value.strip()
        if datetime.fromisoformat(provenance["acquired_at"]).utcoffset() is None:
            raise ValueError("Physical measurement acquisition time must include its time zone.")
    return {key: body[key] for key in ("csv", "sensor", "calibration", "dataset_id", "source")} | {
        "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
    } | provenance


async def workspace(request):
    ctx = request.app.state.ctx
    conn = ctx.conn
    owner = get_current_user(request, ctx.config.default_dev_user, ctx.config.require_auth_header)
    campaign = request.path_params.get("campaign")
    if request.method == "GET" and campaign is None:
        rows = conn.execute(
            "SELECT campaign, MAX(sequence) FROM design_loop_events WHERE owner=? GROUP BY campaign ORDER BY MAX(sequence) DESC",
            (owner,),
        )
        return ok([row["campaign"] for row in rows], "Campaigns")
    history = timeline(conn, owner, campaign) if campaign else []
    if campaign and not history:
        return fail("UNKNOWN_CAMPAIGN", "Campaign not found.", 404)
    if request.method == "GET":
        return ok(history, "Campaign history")

    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("Expected a JSON object.")
        if campaign is None:
            campaign = uuid4().hex
            baseline = attachment(body)
            data = measurements(baseline["csv"])
            source = body["source"]
            device = str(body["device_id"]).strip()
            operator = str(body["operator"]).strip()
            if not device or not operator:
                raise ValueError("Device ID and operator are required.")
            limits = body.get("limits")
            if limits is not None:
                if not isinstance(limits, dict) or not str(limits.get("reference", "")).strip():
                    raise ValueError("Provide the source reference for allowable limits.")
                for variable in ("theta", "s_recon"):
                    bounds = np.asarray(limits[variable], dtype=float)
                    if bounds.shape != (2,) or not np.isfinite(bounds).all() or bounds[0] > bounds[1]:
                        raise ValueError("Each limit requires a finite ordered lower and upper bound.")
                    limits[variable] = bounds.tolist()
            initial = await run_in_threadpool(analyze, data, [baseline.get("experiment_id", baseline["dataset_id"])] * len(data))
            state = "DRAFT"
            payload = baseline | {"device_id": device, "source": source, "analysis": initial, "limits": limits}
        else:
            draft = history[0]["payload"]
            operator = str(body["operator"]).strip()
            if not operator:
                raise ValueError("Operator is required.")
            previous = history[-1]["state"]
            action = body["action"]
            if action == "recommend" and previous in {"DRAFT", "RECOMMENDED", "ANALYZED"}:
                candidates = body["candidates"]
                if not isinstance(candidates, list) or not 2 <= len(candidates) <= 100:
                    raise ValueError("Supply two to 100 operator-defined candidate conditions.")
                data = combined(history)
                payload = design(data, candidates, limits=draft.get("limits"))
                state = "RECOMMENDED"
            elif action == "reject" and previous == "RECOMMENDED":
                payload = {"reason": str(body["reason"])}
                state = "DRAFT"
            elif action == "approve" and previous == "RECOMMENDED":
                selected = next((c for c in history[-1]["payload"]["candidates"]
                                 if c["experiment_id"] == body["experiment_id"]), None)
                if selected is None or body.get("verified") is not True or not str(body.get("procedure_ref", "")).strip():
                    raise ValueError("Select a candidate and record verification against an approved procedure.")
                if selected["feasibility"] == "OUTSIDE_RECORDED_LIMITS":
                    raise ValueError("Conditions outside recorded limits cannot be approved.")
                if draft["source"] == "OPERATOR_SUPPLIED_MEASUREMENT" and not draft.get("limits"):
                    raise ValueError("Physical campaign approval requires recorded bounds and their source.")
                payload = {"candidate": selected, "procedure_ref": body["procedure_ref"],
                           "device_id": draft["device_id"], "model_version": "stress-coupling-H2-v1",
                           "matching_policies": [name for name, pick in history[-1]["payload"]["policy_picks"].items()
                                                 if pick == selected["experiment_id"]]}
                state = "APPROVED"
            elif action == "await" and previous == "APPROVED":
                state, payload = "AWAITING_MEASUREMENT", {}
            elif action == "upload" and previous in {"AWAITING_MEASUREMENT", "DATA_UPLOADED"}:
                payload = attachment(body)
                if payload["source"] != draft["source"]:
                    raise ValueError("Keep simulated and operator-supplied measurements in separate campaigns.")
                if draft.get("specimen_id") and payload.get("specimen_id") != draft["specimen_id"]:
                    raise ValueError("Start a separate campaign for a different specimen.")
                if any(e["payload"].get("sha256") == payload["sha256"] for e in history):
                    raise ValueError("These measurements already belong to this campaign.")
                if any(e["payload"].get("dataset_id") == payload["dataset_id"] for e in history):
                    raise ValueError("Use a new dataset ID for each upload revision.")
                state = "DATA_UPLOADED"
            elif action == "validate" and previous == "DATA_UPLOADED":
                upload = history[-1]["payload"]
                data = measurements(upload["csv"])
                candidate = next(e["payload"]["candidate"] for e in reversed(history) if e["state"] == "APPROVED")
                residual = np.max(np.abs(data[:, 1:3] - [candidate["theta"], candidate["s_recon"]]), axis=0)
                tolerance = np.array([float(body["theta_tolerance"]), float(body["stress_tolerance"])])
                if not np.isfinite(tolerance).all() or np.any(tolerance < 0):
                    raise ValueError("Supply finite nonnegative tolerances from the approved procedure.")
                if np.any(residual > tolerance) or body.get("quality_checked") is not True:
                    raise ValueError("Conditions exceed supplied tolerances or sensor quality review is missing.")
                payload = {"dataset_id": upload["dataset_id"], "sha256": upload["sha256"],
                           "rows": len(data), "mean_conditions": data[:, 1:3].mean(axis=0).tolist(),
                           "maximum_deviation": residual.tolist(), "tolerances": tolerance.tolist()}
                state = "VALIDATED"
            elif action == "analyze" and previous == "VALIDATED":
                data, ids = combined(history, with_ids=True)
                before = next((e["payload"]["after"] for e in reversed(history) if e["state"] == "ANALYZED"),
                              draft["analysis"])
                after = await run_in_threadpool(analyze, data, ids)
                first, last = before["identifiability"], after["identifiability"]
                approved = next(e["payload"] for e in reversed(history) if e["state"] == "APPROVED")
                payload = {"before": before, "after": after, "analysis_version": "stress-coupling-EIV-v2",
                           "fim_rank_change": last["fim"]["rank"] - first["fim"]["rank"],
                           "stress_identifiable_change": int(last["stress_identifiable"]) - int(first["stress_identifiable"]),
                           "interaction_identifiable_change": int(last["interaction_identifiable"]) - int(first["interaction_identifiable"]),
                           "source": draft["source"], "heldout_prediction": "NOT_EVALUATED",
                           "approval": approved, "measurement_validation": history[-1]["payload"],
                           "limitations": ["Normalized stress and temperature model",
                                           "Sensor quality and calibration are operator-attested"]}
                state = "ANALYZED"
            elif action == "close" and previous == "ANALYZED":
                state, payload = "CLOSED", {}
            else:
                return fail("INVALID_TRANSITION", "Action is unavailable in the current state.", 409)
        serialized = json.dumps(payload, allow_nan=False)
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        return fail("INVALID_INPUT", str(exc), 400)

    expected = history[-1]["sequence"] if history else 0
    with conn:
        cursor = conn.execute(
            "INSERT INTO design_loop_events(campaign, owner, state, operator, payload) "
            "SELECT ?,?,?,?,? WHERE (SELECT COALESCE(MAX(sequence),0) FROM design_loop_events WHERE campaign=? AND owner=?)=?",
            (campaign, owner, state, operator, serialized, campaign, owner, expected),
        )
    if not cursor.rowcount:
        return fail("CONCURRENT_UPDATE", "Campaign changed. Refresh and retry.", 409)
    return ok({"campaign": campaign, "events": timeline(conn, owner, campaign)}, state)


def combined(history, with_ids=False):
    uploads = [history[0]["payload"]]
    for index, event in enumerate(history):
        if event["state"] == "VALIDATED":
            uploads.append(history[index - 1]["payload"])
    arrays = [measurements(upload["csv"]) for upload in uploads]
    data = np.concatenate(arrays)
    if with_ids:
        return data, [upload.get("experiment_id", upload["dataset_id"]) for upload, array in zip(uploads, arrays) for _ in array]
    return data


ROUTES = [
    Route(BASE, workspace, methods=["GET", "POST"]),
    Route(BASE + "/{campaign}", workspace, methods=["GET", "POST"]),
]
