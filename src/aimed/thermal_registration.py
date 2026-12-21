"""Comparison of spatial solver predictions with registered point observations."""

import csv
import io

import numpy as np
from scipy.interpolate import RegularGridInterpolator

COLUMNS = ("sensor_id", "time_s", "x", "y", "temperature_K", "standard_uncertainty_K")


def comparison_metrics(measured, predicted):
    measured, predicted = np.asarray(measured), np.asarray(predicted)
    error = predicted - measured
    rmse = float(np.sqrt(np.mean(error**2)))
    span = float(np.ptp(measured))
    return {"n": len(error), "rmse_K": rmse, "mae_K": float(np.mean(abs(error))),
            "maximum_absolute_error_K": float(np.max(abs(error))), "bias_K": float(np.mean(error)),
            "nrmse_measured_range": rmse / span if span else None}


def compare_observations(config, metadata, fields):
    """Forward-sample solver fields. Never resample observations onto a full grid."""
    if config["source"] not in {"SYNTHETIC_FIXTURE", "PUBLIC_MEASUREMENT", "OPERATOR_SUPPLIED_MEASUREMENT"}:
        raise ValueError("Declare the measurement source.")
    if config["device_id"] != metadata["device_id"] or config["observable"] != "REGISTERED_DEVICE_PLANE":
        raise ValueError("A matching device and a physically equivalent registered plane are required.")
    for key in ("dataset_id", "campaign_id", "specimen_id", "experiment_id", "operator",
                "calibration_ref", "condition_ref", "registration_ref"):
        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError(f"{key} is required.")
    transform = np.asarray(config["xy_to_device_um"], dtype=float)
    time_offset = float(config["time_offset_s"])
    if (transform.shape != (2, 3) or not np.isfinite(transform).all()
            or np.linalg.matrix_rank(transform[:, :2]) < 2 or not np.isfinite(time_offset)):
        raise ValueError("An invertible affine transform and finite clock offset are required.")
    raw = config["csv"]
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 500_000:
        raise ValueError("Supply at most 500 kB of UTF-8 CSV.")
    reader = csv.DictReader(io.StringIO(raw))
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("Invalid thermal header. Expected " + ",".join(COLUMNS))
    points, values, errors, sensors = [], [], [], []
    previous = {}
    for row in reader:
        sensor = (row["sensor_id"] or "").strip()
        if None in row or not sensor or any(row[key] is None for key in COLUMNS):
            raise ValueError("Every observation must include all six columns.")
        time, x, y, temp, uncertainty = (float(row[key]) for key in COLUMNS[1:])
        if (not np.isfinite([time, x, y, temp, uncertainty]).all() or temp <= 0 or uncertainty <= 0
                or time <= previous.get(sensor, -np.inf)):
            raise ValueError("Check Kelvin, positive standard uncertainty and increasing time per sensor.")
        previous[sensor] = time
        xx, yy = transform @ [x, y, 1]
        points.append([time + time_offset, yy, xx])
        values.append(temp)
        errors.append(uncertainty)
        sensors.append(sensor)
    if not points:
        raise ValueError("No thermal observations supplied.")
    grid = [metadata[key] for key in ("time_values", "y_coordinates", "x_coordinates")]
    predicted = RegularGridInterpolator(grid, fields, bounds_error=True)(points)
    by_sensor = {}
    for sensor in previous:
        indices = np.flatnonzero(np.asarray(sensors) == sensor)
        actual, model = np.asarray(values)[indices], predicted[indices]
        by_sensor[sensor] = comparison_metrics(actual, model) | {
            "temperature_rise": comparison_metrics(actual - actual[0], model - model[0]) if len(actual) > 1 else None,
        }
    rows = [
        {"sensor_id": sensor, "time_s": t, "x_um": x, "y_um": y, "measured_K": value,
         "solver_interpolated_K": float(pred), "measurement_standard_uncertainty_K": error,
         "residual_K": float(pred - value)}
        for (t, y, x), value, pred, error, sensor in zip(points, values, predicted, errors, sensors)
    ]
    return {"scope": "REGISTERED_SPARSE_POINTS_ONLY", "source": config["source"],
            "prediction_source": "SOLVER_INTERPOLATION", "validation_status": "POINT_COMPARISON_ONLY",
            "prediction_interval_coverage": None, "hotspot_location_error": None,
            "aggregate": comparison_metrics(values, predicted), "by_sensor": by_sensor, "rows": rows}
